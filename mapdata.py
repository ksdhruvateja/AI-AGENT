"""Local map data for Agent 01 (owner 13 Dec). Sources in order:
1. Overture Maps Places (CDLA-Permissive-2.0 / ODbL sources), US businesses with a website, read from the public release with DuckDB and
   saved to D:\\OmniPro\\MapData\\overture\\places-<release>.parquet. Refreshed monthly (Overture releases monthly).
2. Geofabrik OpenStreetMap state extracts (ODbL), downloaded per state when needed and read with pyosmium into
   D:\\OmniPro\\MapData\\geofabrik\\<state>.parquet. Refreshed monthly.
3. Public Overpass only as a last fallback (discovery.overpass), and a failure there never blocks the queue.
Results from all sources are merged and de-duplicated by domain. Free data only, no accounts, no API keys."""
import local_paths
import json, re, time, os, threading, math, shutil
from pathlib import Path
from urllib.request import urlopen, Request

UA = {'User-Agent': 'OmniDesk-local-map-import/1.0'}
OVERTURE = 'https://overturemaps-us-west-2.s3.amazonaws.com/'
GEOFABRIK = 'https://download.geofabrik.de/north-america/us/{}-latest.osm.pbf'
REFRESH = 30 * 86400
US_BBOX = (-180.0, 17.0, -64.0, 72.0)       # 50 states incl. Alaska, Hawaii and Puerto Rico area
STATE_SLUG = {'AL': 'alabama', 'AK': 'alaska', 'AZ': 'arizona', 'AR': 'arkansas', 'CA': 'california', 'CO': 'colorado', 'CT': 'connecticut', 'DE': 'delaware',
 'DC': 'district-of-columbia', 'FL': 'florida', 'GA': 'georgia', 'HI': 'hawaii', 'ID': 'idaho', 'IL': 'illinois', 'IN': 'indiana', 'IA': 'iowa', 'KS': 'kansas',
 'KY': 'kentucky', 'LA': 'louisiana', 'ME': 'maine', 'MD': 'maryland', 'MA': 'massachusetts', 'MI': 'michigan', 'MN': 'minnesota', 'MS': 'mississippi',
 'MO': 'missouri', 'MT': 'montana', 'NE': 'nebraska', 'NV': 'nevada', 'NH': 'new-hampshire', 'NJ': 'new-jersey', 'NM': 'new-mexico', 'NY': 'new-york',
 'NC': 'north-carolina', 'ND': 'north-dakota', 'OH': 'ohio', 'OK': 'oklahoma', 'OR': 'oregon', 'PA': 'pennsylvania', 'RI': 'rhode-island', 'SC': 'south-carolina',
 'SD': 'south-dakota', 'TN': 'tennessee', 'TX': 'texas', 'UT': 'utah', 'VT': 'vermont', 'VA': 'virginia', 'WA': 'washington', 'WV': 'west-virginia',
 'WI': 'wisconsin', 'WY': 'wyoming'}
# Overture taxonomy words per segment (matched against the category, its hierarchy and alternates; checked against the 2026-11 release).
# Order matters: the first segment that matches wins (specific industries before the broad "Small business").
OVERTURE_SEG = {
 'Healthcare': r'dental|dentist|orthodont|primary_care|general_clinic|specialized_health_care|physical_medicine|physical_therap|chiropract|veterinar|optometr|vision_or_eye|pediatric_clinic|dermatolog|medical_spa|behavioral_or_mental_health|diagnostics_imaging|outpatient_care|urgent_care|podiatr|medical_service',
 'Manufacturing': r'manufactur|machine_shop|machining|metal_fabricat|fabricat|weld|foundr|tool_and_die|industrial_equipment|plastic|packaging',
 'Logistics': r'logistic|freight|trucking|courier|moving_company|movers|warehous|shipping_or_delivery|b2b_transportation|distribution_service',
 'Real estate': r'real_estate|property_management|apartment_agent|realtor',
 'Construction': r'building_or_construction|contractor|construction|hvac|plumb|electrician|roofing|builder|carpent|architect|engineering|excavat|remodel|paving|concrete',
 'Professional services': r'attorney|law_firm|legal_service|accountant|accounting|bookkeep|tax_|insurance|financial_advis|wealth_manag|financial_service|consult|b2b_office_and_professional',
 'Technology': r'it_service|software|computer|information_tech|web_design|web_develop',
 'Wholesale and retail': r'wholesale|supplier_or_distributor|distributor|hardware|building_supply',
 'Small business': r'b2b_service|corporate_or_business_office|professional_service|business_service|printing_service|design_service|media_service|technical_service',
}
SKIP = r'government|public_service|public_utility|school|college|university|hospital|military|religious|church|place_of_worship|post_office|library|civic|police|fire_station|bank_or_credit_union|atm|check_cash|pawn|payday|nonprofit|charity'

def _ddb():
    import duckdb
    c = duckdb.connect()
    ext = Path(os.environ.get('OMNI_MAPDATA', str(local_paths.MAPS))) / 'duckdb_ext'
    ext.mkdir(parents=True, exist_ok=True)
    c.execute(f"set extension_directory='{ext.as_posix()}'")
    return c

# ---------- Overture ----------
def overture_releases():
    raw = urlopen(Request(OVERTURE + '?list-type=2&prefix=release/&delimiter=/', headers=UA), timeout=60).read().decode()
    return sorted(re.findall(r'<Prefix>release/([0-9][^<]*)/</Prefix>', raw))
def overture_files(release):
    raw = urlopen(Request(OVERTURE + f'?list-type=2&prefix=release/{release}/theme=places/type=place/', headers=UA), timeout=60).read().decode()
    keys = re.findall(r'<Key>([^<]*\.parquet)</Key>', raw); sizes = [int(x) for x in re.findall(r'<Size>(\d+)</Size>', raw)]
    return [OVERTURE + k for k in keys], sum(sizes)
def overture_size(release):
    """Bytes the US import reads (row groups that overlap the US, all columns) - an upper bound, from the files' footers only."""
    urls, total = overture_files(release)
    c = _ddb(); c.execute('load httpfs')
    r = c.execute(f"""with m as (select file_name,row_group_id,any_value(row_group_num_rows) n,sum(total_compressed_size) b,
        max(case when path_in_schema='bbox, xmin' then stats_min_value end) x0,max(case when path_in_schema='bbox, xmax' then stats_max_value end) x1,
        max(case when path_in_schema='bbox, ymin' then stats_min_value end) y0,max(case when path_in_schema='bbox, ymax' then stats_max_value end) y1
        from parquet_metadata({urls!r}) group by 1,2)
        select coalesce(sum(n),0),coalesce(sum(b),0) from m where cast(x1 as double)>{US_BBOX[0]} and cast(x0 as double)<{US_BBOX[2]}
        and cast(y1 as double)>{US_BBOX[1]} and cast(y0 as double)<{US_BBOX[3]}""").fetchone()
    return dict(release=release, global_bytes=total, us_rows=int(r[0]), us_bytes=int(r[1]))
def overture_import(root, release=None, log=print):
    """US places with a website -> overture/places-<release>.parquet. Returns the manifest."""
    root = Path(root); out = root / 'overture'; out.mkdir(parents=True, exist_ok=True)
    release = release or overture_releases()[-1]
    urls, total = overture_files(release)
    dst = out / f'places-{release}.parquet'; tmp = dst.with_suffix('.part')
    t0 = time.time(); c = _ddb(); c.execute('load httpfs'); c.execute('set threads=4'); c.execute("set memory_limit='16GB'"); c.execute(f"set temp_directory='{(out / 'tmp').as_posix()}'")
    log(f'Overture {release}: reading US places with a website ({len(urls)} files, {total/1e9:.1f} GB in the global release)')
    c.execute(f"""copy (select id, names.primary as name, basic_category as category, array_to_string(taxonomy.hierarchy,'/')||' '||coalesce(taxonomy.primary,'')||' '||coalesce(array_to_string(taxonomy.alternates,' '),'') as hierarchy,
            websites[1] as website, phones[1] as phone, emails[1] as email, addresses[1].freeform as street, addresses[1].locality as city,
            addresses[1].region as state, addresses[1].postcode as postcode, round(bbox.ymin,5) as lat, round(bbox.xmin,5) as lon, confidence,
            brand.names.primary as brand, brand.wikidata as brand_wikidata, operating_status
        from read_parquet({urls!r}, hive_partitioning=false)
        where bbox.xmin>{US_BBOX[0]} and bbox.xmax<{US_BBOX[2]} and bbox.ymin>{US_BBOX[1]} and bbox.ymax<{US_BBOX[3]}
          and addresses[1].country='US' and len(websites)>0 and coalesce(operating_status,'open')='open' order by lat)
        to '{tmp.as_posix()}' (format parquet, compression zstd)""")
    n = c.execute(f"select count(*) from read_parquet('{tmp.as_posix()}')").fetchone()[0]
    os.replace(tmp, dst)
    for old in out.glob('places-*.parquet'):
        if old != dst: old.unlink()
    m = dict(source='overture', release=release, rows=int(n), bytes=dst.stat().st_size, file=str(dst), seconds=round(time.time() - t0), at=int(time.time()))
    (out / 'manifest.json').write_text(json.dumps(m, indent=1)); log(f'Overture {release}: {n} US places with a website, {dst.stat().st_size/1e6:.0f} MB, {m["seconds"]} s')
    return m
def manifest(root, source):
    p = Path(root) / source / 'manifest.json'
    try: return json.loads(p.read_text())
    except (OSError, ValueError): return {}

# ---------- Geofabrik + pyosmium ----------
OSM_KEYS = {'office', 'craft', 'shop', 'amenity', 'healthcare', 'industrial', 'man_made'}
def geofabrik_import(root, state, log=print):
    """Download one state extract and keep places with a website and a business tag -> geofabrik/<state>.parquet."""
    import osmium
    root = Path(root); out = root / 'geofabrik'; out.mkdir(parents=True, exist_ok=True)
    slug = STATE_SLUG[state]; pbf = out / f'{slug}-latest.osm.pbf'; t0 = time.time()
    with urlopen(Request(GEOFABRIK.format(slug), headers=UA), timeout=120) as r, open(str(pbf) + '.part', 'wb') as f: shutil.copyfileobj(r, f, 1 << 20)
    os.replace(str(pbf) + '.part', pbf)
    rows = []
    fp = osmium.FileProcessor(str(pbf)).with_locations().with_filter(osmium.filter.KeyFilter('website', 'contact:website', 'url'))
    for o in fp:
        t = dict(o.tags)
        if not (OSM_KEYS & set(t)): continue
        if o.is_node(): lat, lon = o.location.lat, o.location.lon
        elif o.is_way():
            pts = [(n.lat, n.lon) for n in o.nodes if n.location.valid()]
            if not pts: continue
            lat, lon = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        else: continue
        rows.append(dict(id=f"{'node' if o.is_node() else 'way'}/{o.id}", tags=json.dumps(t), lat=round(lat, 5), lon=round(lon, 5)))
    c = _ddb(); dst = out / f'{state}.parquet'
    if rows:
        c.execute('create table t(id varchar, tags varchar, lat double, lon double)')
        c.executemany('insert into t values(?,?,?,?)', [(r['id'], r['tags'], r['lat'], r['lon']) for r in rows])
        c.execute(f"copy t to '{dst.as_posix()}' (format parquet, compression zstd)")
    pbf.unlink(missing_ok=True)                                        # the extract itself is not kept: re-downloaded at the monthly refresh
    man = manifest(root, 'geofabrik'); man.setdefault('states', {})[state] = dict(rows=len(rows), at=int(time.time()), seconds=round(time.time() - t0))
    (out / 'manifest.json').write_text(json.dumps(man, indent=1)); log(f'Geofabrik {state}: {len(rows)} places with a website, {round(time.time()-t0)} s'); print(end='', flush=True)
    return len(rows)

# ---------- merged index (both sources, one row per domain) ----------
STATE_CODE = {v.replace('-', ' '): k for k, v in STATE_SLUG.items()}
def state_code(v):
    v = str(v or '').strip().upper().removeprefix('US-')
    if len(v) == 2 and v in STATE_SLUG: return v
    return STATE_CODE.get(v.lower(), '')
def reg_domain(u):
    """Registrable domain of a website ('https://www.acme.co.uk/x' -> 'acme.co.uk'); '' when it is not a web address."""
    h = re.sub(r'(?i)^[a-z]+://', '', str(u or '').strip()).split('/')[0].split('?')[0].split('#')[0].split(':')[0].lower().rstrip('.')
    h = h.removeprefix('www.')
    if not re.fullmatch(r'[a-z0-9-]+(\.[a-z0-9-]+)+', h): return ''
    parts = h.split('.')
    if len(parts) > 2 and parts[-2] in ('co', 'com', 'org', 'net') and len(parts[-1]) == 2: return '.'.join(parts[-3:])
    return '.'.join(parts[-2:])
def osm_matcher(osm_filters):
    """discovery.OSM tag filters ('["office"~"^(a|b)$"]', '["craft"="x"]', '["industrial"]') -> segment of a tag dict, or ''."""
    rules = []
    for seg, fl in osm_filters.items():
        for f in fl:
            m = re.fullmatch(r'\["([^"]+)"(?:(=|~)"([^"]*)")?\]', f)
            if m: rules.append((seg, m[1], m[2], m[3]))
    def match(t):
        for seg, k, op, v in rules:
            if k not in t: continue
            if op is None or (op == '=' and t[k] == v) or (op == '~' and re.search(v, t[k])): return seg
        return ''
    return match
OSM_SKIP = ('government', 'public', 'military', 'community')
def build_index(root, osm_filters, exclude_domains=(), chain_re=None, log=print):
    """Overture + every Geofabrik state -> places.duckdb (table places): one row per domain, de-duplicated across sources.
    Returns counts per source and segment. Written to a new file and swapped in, so lookups never see a half-built index."""
    root = Path(root); t0 = time.time(); m = manifest(root, 'overture')
    stamp = time.strftime('%Y%m%d-%H%M%S'); tmp = root / f'places-{stamp}.duckdb.part'; dst = root / f'places-{stamp}.duckdb'
    tmp.unlink(missing_ok=True)
    import duckdb
    c = duckdb.connect(str(tmp)); c.execute("set memory_limit='16GB'")
    c.execute('create table raw(domain varchar, website varchar, name varchar, segment varchar, city varchar, state varchar, postcode varchar, lat double, lon double, phone varchar, email varchar, ref varchar, source varchar, conf double)')
    if m and Path(m.get('file', '')).is_file():
        case = ' '.join(f"when regexp_matches(h, {json.dumps(pat).replace(chr(34), chr(39))}) then '{seg}'" for seg, pat in OVERTURE_SEG.items())
        c.execute(f"""insert into raw select null, website, name, seg, city, state, postcode, lat, lon, phone, email, 'overture/'||id, 'Overture Maps', confidence from (
            select *, case {case} else null end seg from (select *, lower(coalesce(category,'')||' '||coalesce(hierarchy,'')) h from read_parquet('{Path(m['file']).as_posix()}'))
            where brand is null and brand_wikidata is null and confidence >= 0.4 and not regexp_matches(h, '{SKIP}')) where seg is not null""")
    match = osm_matcher(osm_filters); osm_n = 0
    for f in sorted((root / 'geofabrik').glob('*.parquet')):
        st_file = f.stem; batch = []
        for i, tags, la, lo in duckdb.connect().execute('select id,tags,lat,lon from read_parquet(?)', [str(f)]).fetchall():
            t = json.loads(tags)
            if str(t.get('operator:type', '')).lower() in OSM_SKIP or t.get('office') == 'government' or 'government' in t: continue
            if t.get('brand:wikidata') or t.get('brand') or t.get('amenity') == 'hospital' or t.get('healthcare') == 'hospital': continue
            seg = match(t)
            if not seg: continue
            web = str(next((t[k] for k in ('website', 'contact:website', 'url') if t.get(k)), '')).split(';')[0].strip()
            name = ' '.join(str(t.get('name') or t.get('operator') or '').split())[:200]
            batch.append((reg_domain(web), web, name, seg, t.get('addr:city', ''), state_code(t.get('addr:state', '')) or st_file, str(t.get('addr:postcode', ''))[:10],
                          la, lo, t.get('phone') or t.get('contact:phone', ''), t.get('email') or t.get('contact:email', ''), i, 'OpenStreetMap', 0.9))
        if batch:
            import csv
            tf = root / 'osm-batch.csv'
            with open(tf, 'w', newline='', encoding='utf8') as fh: csv.writer(fh).writerows(batch)
            c.execute(f"""insert into raw select * from read_csv('{tf.as_posix()}', header=false, quote='"', escape='"', all_varchar=false,
                columns={{'domain':'varchar','website':'varchar','name':'varchar','segment':'varchar','city':'varchar','state':'varchar','postcode':'varchar',
                'lat':'double','lon':'double','phone':'varchar','email':'varchar','ref':'varchar','source':'varchar','conf':'double'}})""")
            tf.unlink()
        osm_n += len(batch)
    c.execute('create table sc(code varchar, name varchar)'); c.executemany('insert into sc values(?,?)', [(k, v.replace('-', ' ')) for k, v in STATE_SLUG.items()])
    c.execute("""update raw set state = coalesce((select code from sc where code = upper(replace(trim(raw.state), 'US-', '')) or name = lower(trim(raw.state))), '')""")
    c.execute("""update raw set domain = coalesce(nullif(regexp_extract(h, '([a-z0-9-]+\\.(?:co|com|org|net)\\.[a-z]{2})$', 1), ''), regexp_extract(h, '([a-z0-9-]+\\.[a-z0-9-]+)$', 1))
        from (select rowid r, regexp_replace(lower(regexp_extract(trim(website), '^(?:[a-zA-Z]+://)?([^/?#: ]+)', 1)), '^www\\.', '') h from raw) x where raw.rowid = x.r and raw.domain is null""")
    ex = sorted({d.lower() for d in exclude_domains})
    c.execute('create table ex(d varchar)')
    if ex: c.executemany('insert into ex values(?)', [(d,) for d in ex])
    c.execute("delete from raw where domain='' or domain is null or domain in (select d from ex) or website not like 'http%' and website not like 'www.%' and website not like '%.%'")
    if chain_re:
        names = c.execute('select distinct name from raw').fetchall(); rx = re.compile(chain_re)
        c.execute('create table chain(n varchar)'); hit = [(n,) for (n,) in names if n and rx.search(n)]
        if hit: c.executemany('insert into chain values(?)', hit)
        c.execute('delete from raw where name in (select n from chain)')
    # one row per domain: places that share a website are one company; 5+ places nationwide = a chain (skipped)
    # the best record (confidence, then one with a state, then OpenStreetMap's curated tags) gives every field, so they belong together
    c.execute("""create table places as select domain, b.website as website, b.name as name, b.segment as segment, b.city as city, b.state as state, b.postcode as postcode, b.lat as lat, b.lon as lon, b.phone as phone, b.email as email, refs, sources, locations from (
        select domain, arg_max(struct_pack(website, name, segment, city, state, postcode, lat, lon, phone, email),
                   conf + case when coalesce(state,'')<>'' then 0.01 else 0 end + case when source='OpenStreetMap' then 0.001 else 0 end) b,
               string_agg(distinct ref, ' ') refs, string_agg(distinct source, ' + ' order by source desc) sources, count(*) locations
        from raw group by domain having count(*) < 5) order by b.lat""")
    c.execute('drop table raw'); c.execute('drop table ex')
    stats = dict(rows=c.execute('select count(*) from places').fetchone()[0],
                 sources=dict(c.execute('select sources, count(*) from places group by 1').fetchall()),
                 segments=dict(c.execute('select segment, count(*) from places group by 1 order by 2 desc').fetchall()),
                 osm_rows=osm_n, overture_release=m.get('release', ''), osm_states=len(list((root / 'geofabrik').glob('*.parquet'))),
                 file=dst.name, seconds=round(time.time() - t0), at=int(time.time()))
    c.execute('checkpoint'); c.close()
    os.replace(tmp, dst)
    p = root / 'index.json.part'; p.write_text(json.dumps(stats, indent=1)); os.replace(p, root / 'index.json')   # the app switches to the new file
    for old in root.glob('places*.duckdb'):              # older index files; one still open in the app is removed at the next refresh
        if old != dst:
            try: old.unlink()
            except OSError: pass
    log(f"Local map index: {stats['rows']} company websites ({stats['sources']}) in {stats['seconds']} s")
    return stats
def index_info(root):
    try: return json.loads((Path(root) / 'index.json').read_text())
    except (OSError, ValueError): return {}
_con = {}
def index_file(root):
    """The current index file (named in index.json), or None."""
    name = index_info(root).get('file') or 'places.duckdb'
    f = Path(root) / name
    return f if f.is_file() else None
def _cursor(f):
    import duckdb
    key = str(f)
    if key not in _con:
        for k in list(_con): _con.pop(k).close()       # a refresh switched files: let go of the old one
        _con[key] = duckdb.connect(key, read_only=True)
    return _con[key].cursor()
def local_rows(root, segment, lat, lon, radius_m, skip=(), limit=200):
    """Company websites of one industry near a point from the merged index, nearest first. None when there is no index."""
    f = index_file(root)
    if not f: return None
    c = _cursor(f); y0, y1, x0, x1 = box(lat, lon, radius_m)
    skip = list(skip)
    rows = c.execute(f"""select domain, website, name, city, state, postcode, lat, lon, phone, email, refs, sources from places
        where lat between ? and ? and lon between ? and ? and segment=? {'and domain not in (select unnest(?))' if skip else ''}
        order by (lat-?)*(lat-?)+(lon-?)*(lon-?)*{math.cos(math.radians(lat))**2:.4f} limit {int(limit)}""",
        [y0, y1, x0, x1, segment] + ([skip] if skip else []) + [lat, lat, lon, lon]).fetchall()
    return [dict(domain=r[0], website=r[1], name=r[2] or '', city=r[3] or '', state=r[4] or '', postcode=r[5] or '', lat=r[6], lon=r[7],
                 phone=r[8] or '', email=r[9] or '', refs=r[10] or '', sources=r[11] or '') for r in rows]
def by_domain(root, domain):
    """The merged index row for one company website (city, state, postcode, point), or None."""
    f = index_file(root)
    if not f or not domain: return None
    rows = local_rows_where(f, 'domain = ?', [str(domain).lower().removeprefix('www.')])
    return rows[0] if rows else None
def local_rows_where(f, where, args):
    r = _cursor(f).execute(f'select domain, website, name, city, state, postcode, lat, lon, phone, email, refs, sources from places where {where} limit 1', args).fetchall()
    return [dict(domain=x[0], website=x[1], name=x[2] or '', city=x[3] or '', state=x[4] or '', postcode=x[5] or '', lat=x[6], lon=x[7],
                 phone=x[8] or '', email=x[9] or '', refs=x[10] or '', sources=x[11] or '') for x in r]
def backlog(root, metros, radius_m):
    """How many company websites per segment lie within radius of the metros (each domain counted once)."""
    f = index_file(root)
    if not f: return {}
    import duckdb
    c = duckdb.connect(str(f), read_only=True)
    c.execute('create temp table m(lat double, lon double, y0 double, y1 double, x0 double, x1 double)')
    c.executemany('insert into m values(?,?,?,?,?,?)', [(la, lo) + box(la, lo, radius_m) for la, lo in metros])
    out = dict(c.execute('select segment, count(distinct domain) from places p join m on p.lat between m.y0 and m.y1 and p.lon between m.x0 and m.x1 group by 1 order by 2 desc').fetchall())
    c.close(); return out

# ---------- queries ----------
def box(lat, lon, radius_m):
    dy = radius_m / 111320; dx = radius_m / (111320 * max(0.2, math.cos(math.radians(lat))))
    return lat - dy, lat + dy, lon - dx, lon + dx
def overture_rows(root, segment, lat, lon, radius_m, limit=400):
    m = manifest(root, 'overture')
    if not m or not Path(m.get('file', '')).is_file(): return None
    y0, y1, x0, x1 = box(lat, lon, radius_m); pat = OVERTURE_SEG.get(segment, OVERTURE_SEG['Small business'])
    c = _ddb()
    rows = c.execute(f"""select name,website,category,city,state,postcode,lat,lon,phone,email,id from read_parquet(?)
        where lat between ? and ? and lon between ? and ? and brand_wikidata is null and brand is null and confidence>=0.5
          and regexp_matches(coalesce(category,'')||' '||coalesce(hierarchy,''), ?) and not regexp_matches(coalesce(category,'')||' '||coalesce(hierarchy,''), ?)
        order by confidence desc limit {int(limit)}""", [m['file'], y0, y1, x0, x1, pat, SKIP]).fetchall()
    return [dict(name=r[0] or '', website=r[1] or '', category=r[2] or '', city=r[3] or '', state=(r[4] or '').upper()[-2:], postcode=r[5] or '',
                 lat=r[6], lon=r[7], phone=r[8] or '', email=r[9] or '', ref=f'overture/{r[10]}', source='Overture Maps') for r in rows]
def geofabrik_rows(root, state, filters_re, lat, lon, radius_m, limit=400):
    f = Path(root) / 'geofabrik' / f'{state}.parquet'
    if not f.is_file(): return None
    y0, y1, x0, x1 = box(lat, lon, radius_m); c = _ddb(); out = []
    for i, tags, la, lo in c.execute('select id,tags,lat,lon from read_parquet(?) where lat between ? and ? and lon between ? and ?', [str(f), y0, y1, x0, x1]).fetchall():
        t = json.loads(tags)
        if not filters_re(t): continue
        out.append(dict(tags=t, id=i, lat=la, lon=lo))
        if len(out) >= limit: break
    return out
def stale(root, source, state=None):
    m = manifest(root, source)
    if state: m = (m.get('states') or {}).get(state) or {}
    return not m or time.time() - m.get('at', 0) > REFRESH

# ---------- monthly refresh (runs as its own process so the app never waits for downloads) ----------
def refresh_due(root, now=None):
    now = now or time.time(); info = index_info(root)
    lock = Path(root) / 'refresh.lock'
    if lock.is_file() and now - lock.stat().st_mtime < 12 * 3600: return False       # a refresh is running
    return not info or now - info.get('at', 0) > REFRESH
def tick(a):
    """Agent loop hook: start the monthly refresh (Overture release, Geofabrik states, merged index) in the background."""
    import subprocess, sys, discovery
    root = Path(discovery.map_root(a))
    if not root.is_dir() or not refresh_due(root): return False       # no MapData folder (tests, a fresh copy): nothing to refresh
    (root / 'refresh.lock').write_text(str(int(time.time())))
    log = open(root / 'refresh.log', 'a', encoding='utf8')
    subprocess.Popen([sys.executable, str(Path(__file__).with_name('mapdata.py')), 'refresh', str(root)], cwd=str(Path(__file__).parent),
                     stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    with a.db() as c: a.log(c, 'Local map data · monthly refresh started (Overture Maps + OpenStreetMap state extracts) · Agent 01 keeps using the current index')
    return True

if __name__ == '__main__':
    import sys
    root = sys.argv[2] if len(sys.argv) > 2 else str(local_paths.MAPS)
    if sys.argv[1] == 'size': print(json.dumps(overture_size(overture_releases()[-1])))
    elif sys.argv[1] == 'overture': print(json.dumps(overture_import(root)))
    elif sys.argv[1] == 'state': print(geofabrik_import(root, sys.argv[3]))
    elif sys.argv[1] == 'refresh':                                     # monthly: newest Overture release, stale states, then a new merged index
        import discovery
        if stale(root, 'overture') or manifest(root, 'overture').get('release') != overture_releases()[-1]: overture_import(root)
        for st in STATE_SLUG:
            if stale(root, 'geofabrik', st):
                try: geofabrik_import(root, st)
                except Exception as e: print(f'Geofabrik {st}: failed {type(e).__name__} {e}'[:300], flush=True)
        build_index(root, discovery.OSM, discovery.AGGREGATORS, discovery.CHAIN)
        (Path(root) / 'refresh.lock').unlink(missing_ok=True)
    elif sys.argv[1] == 'index':
        import discovery
        print(json.dumps(build_index(root, discovery.OSM, discovery.AGGREGATORS, discovery.CHAIN), indent=1))
    elif sys.argv[1] == 'states':                                       # every state not refreshed in the last 30 days, one at a time (polite to Geofabrik)
        for st in STATE_SLUG:
            if stale(root, 'geofabrik', st):
                try: geofabrik_import(root, st)
                except Exception as e: print(f'Geofabrik {st}: failed {type(e).__name__} {e}'[:300], flush=True)
