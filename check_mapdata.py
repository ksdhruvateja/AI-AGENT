"""Owner 13 Dec: Agent 01 local map data. Overture Maps first, Geofabrik OpenStreetMap second, merged one row per domain;
Overpass only when there is no local index, and it never blocks the queue. Built from tiny synthetic files: no network."""
import desk as d, discovery as dv, mapdata as md, office
import tempfile, unittest, json, os, time
from pathlib import Path
from unittest.mock import patch
import duckdb

def overture(root, rows):
    (root / 'overture').mkdir(parents=True, exist_ok=True); f = root / 'overture' / 'places-test.parquet'
    c = duckdb.connect()
    c.execute("""create table t(id varchar, name varchar, category varchar, hierarchy varchar, website varchar, phone varchar, email varchar, street varchar,
        city varchar, state varchar, postcode varchar, lat double, lon double, confidence double, brand varchar, brand_wikidata varchar, operating_status varchar)""")
    c.executemany('insert into t values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
    c.execute(f"copy t to '{f.as_posix()}' (format parquet)")
    (root / 'overture' / 'manifest.json').write_text(json.dumps(dict(source='overture', release='test', file=str(f), at=int(time.time()))))
def osm(root, state, rows):
    (root / 'geofabrik').mkdir(parents=True, exist_ok=True); c = duckdb.connect()
    c.execute('create table t(id varchar, tags varchar, lat double, lon double)')
    c.executemany('insert into t values(?,?,?,?)', [(i, json.dumps(t), la, lo) for i, t, la, lo in rows])
    c.execute(f"copy t to '{(root / 'geofabrik' / (state + '.parquet')).as_posix()}' (format parquet)")
def O(i, name, cat, site, lat=42.36, lon=-71.06, conf=0.9, brand=None, state='MA', city='Boston'):
    return (i, name, cat, f'health_care/{cat}' if 'dent' in cat else cat, site, '+1 617 555 0100', '', '1 Main St', city, state, '02110', lat, lon, conf, brand, None, 'open')

class Local(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        d.HOME = Path(tmp.name) / 'Data'; d.HOME.mkdir(); d.init()
        self.root = Path(tmp.name) / 'MapData'; self.root.mkdir()
        overture(self.root, [
            O('a', 'Harbor Dental', 'dental_clinic', 'https://www.harbordental.com/'),
            O('b', 'Harbor Dental Annex', 'dental_clinic', 'http://harbordental.com/annex', lat=42.37),          # same domain -> one company
            O('c', 'City Hall Clinic', 'government_office', 'https://cityclinic.gov/'),                           # government: skipped
            O('d', 'Smile Chain', 'dental_clinic', 'https://bigsmile.com/', brand='Smile Chain'),                 # brand: skipped
            O('e', 'Yelp Page', 'dental_clinic', 'https://www.yelp.com/biz/x'),                                   # aggregator: skipped
            O('f', 'Acme Fabrication', 'manufacturer', 'https://acmefab.com', lat=42.40),
            O('g', 'Far Away Dental', 'dental_clinic', 'https://faraway.com', lat=45.0, lon=-70.0, state='ME', city='Bangor'),
            O('h', 'Low Confidence Dental', 'dental_clinic', 'https://maybe.com', conf=0.2),
            O('i', 'Texas Dental', 'dental_clinic', 'https://texasdental.com', state='Texas', lat=42.39),                     # full state name -> TX
        ] + [O(f'k{n}', f'Mega Dental {n}', 'dental_clinic', 'https://megadental.com', lat=42.3 + n / 100) for n in range(5)])  # 5 places -> chain
        osm(self.root, 'MA', [
            ('node/1', {'amenity': 'dentist', 'name': 'Harbor Dental', 'website': 'https://harbordental.com', 'addr:city': 'Boston', 'addr:state': 'MA'}, 42.361, -71.061),
            ('node/2', {'craft': 'plumber', 'name': 'Pipe Pros', 'website': 'pipepros.com', 'addr:state': 'MA', 'email': 'hi@pipepros.com'}, 42.35, -71.05),
            ('node/3', {'amenity': 'restaurant', 'name': 'Diner', 'website': 'https://diner.com'}, 42.35, -71.05),                 # no segment
            ('node/4', {'office': 'government', 'name': 'Office', 'website': 'https://office.org'}, 42.35, -71.05),
        ])
        self.stats = md.build_index(self.root, dv.OSM, dv.AGGREGATORS, dv.CHAIN, log=lambda m: None)
    def test_merge_dedup_and_filters(self):
        f = md.index_file(self.root); c = duckdb.connect(str(f), read_only=True)
        rows = {r[0]: r for r in c.execute('select domain, segment, sources, locations, state from places').fetchall()}; c.close()
        self.assertEqual(sorted(rows), ['acmefab.com', 'faraway.com', 'harbordental.com', 'pipepros.com', 'texasdental.com'])
        self.assertEqual(rows['harbordental.com'][1:4], ('Healthcare', 'Overture Maps + OpenStreetMap', 3))
        self.assertEqual(md.by_domain(self.root, 'harbordental.com')['refs'].count('/'), 3)    # 2 Overture + 1 OSM, one row
        self.assertEqual(rows['pipepros.com'][1:3], ('Construction', 'OpenStreetMap'))
        self.assertEqual(rows['acmefab.com'][1], 'Manufacturing'); self.assertEqual(rows['texasdental.com'][4], 'TX')
        self.assertEqual(self.stats['rows'], 5); self.assertTrue(f.name.startswith('places-'))
    def test_nearest_first_radius_and_skip(self):
        got = md.local_rows(self.root, 'Healthcare', 42.36, -71.06, 25000)
        self.assertEqual([r['domain'] for r in got], ['harbordental.com', 'texasdental.com'])                    # Bangor is out of reach
        self.assertEqual([r['domain'] for r in md.local_rows(self.root, 'Healthcare', 42.36, -71.06, 25000, skip=['harbordental.com'])], ['texasdental.com'])
        self.assertEqual(md.by_domain(self.root, 'www.pipepros.com')['state'], 'MA')
        self.assertIsNone(md.local_rows(self.root / 'none', 'Healthcare', 42.36, -71.06, 25000))
    def test_agent01_uses_local_data_and_never_overpass(self):
        with patch.dict(os.environ, OMNI_MAPDATA=str(self.root)), patch.object(dv, 'overpass', side_effect=AssertionError('Overpass called')):
            with d.db() as c:
                c.execute("update d10_osm set ran=0,priority=0 where segment='Healthcare' and metro='Boston MA'")
                c.execute("update d10_osm set priority=priority+10 where not (segment='Healthcare' and metro='Boston MA')")
            r = dv.osm_due(d); self.assertEqual((r['segment'], r['metro']), ('Healthcare', 'Boston MA'))
            self.assertEqual(dv.osm_run(d, r), '')
            with d.db() as c:
                cands = c.execute("select domain,via,snippet from d10_candidates order by domain").fetchall()
                row = c.execute('select ran,result from d10_osm where id=?', (r['id'],)).fetchone()
                wait = int(dv.setting(c, 'd10_osm_wait'))
            self.assertEqual([x['domain'] for x in cands], ['harbordental.com', 'texasdental.com'])
            self.assertTrue(cands[0]['via'].startswith('Map data · Healthcare · Boston'))
            self.assertIn('osm: node/1', cands[0]['snippet']); self.assertIn('state: MA', cands[0]['snippet'])
            self.assertEqual(dv.snippet_location(cands[0]['snippet'])['state'], 'MA')
            self.assertGreater(row['ran'], 0); self.assertIn('2 new company sites from local map data', row['result'])
            self.assertLessEqual(wait - d.now(), dv.LOCAL_GAP)                                                        # no 2-minute Overpass pacing
            # second pass over the same area adds nothing twice
            self.assertEqual(dv.local_run(d, r), '')
            with d.db() as c: self.assertEqual(c.execute('select count(*) from d10_candidates').fetchone()[0], 2)
    def test_more_than_the_cap_keeps_the_area_at_the_front(self):
        with patch.dict(os.environ, OMNI_MAPDATA=str(self.root)), patch.object(dv, 'OSM_TAKE', 1):
            with d.db() as c: r = c.execute("select * from d10_osm where segment='Healthcare' and metro='Boston MA'").fetchone()
            dv.local_run(d, r)
            with d.db() as c: row = c.execute('select ran,result from d10_osm where id=?', (r['id'],)).fetchone()
            self.assertEqual(row['ran'], r['ran']); self.assertIn('more waiting', row['result'])
    def test_no_index_falls_back_to_overpass_without_blocking_the_queue(self):
        empty = self.root.parent / 'Empty'; empty.mkdir()
        with patch.dict(os.environ, OMNI_MAPDATA=str(empty)), patch.object(dv, 'overpass', side_effect=ValueError('overpass-api.de ValueError HTTP 504')) as op:
            with d.db() as c: r = c.execute("select * from d10_osm order by priority,id limit 1").fetchone()
            for _ in range(4): dv.osm_run(d, dict(r, tile=1, fails=1))
            self.assertTrue(op.called)
            with d.db() as c: wait = int(dv.setting(c, 'd10_osm_wait'))
            self.assertLessEqual(wait - d.now(), dv.OSM_RETRY)                                                        # back off the failed fallback; other work runs independently
    def test_relocate_uses_local_index_first(self):
        with patch.dict(os.environ, OMNI_MAPDATA=str(self.root)), patch.object(dv, 'osm_reverse', side_effect=AssertionError('network')), \
             patch.object(dv, 'osm_element', side_effect=AssertionError('network')):
            with d.db() as c:
                c.execute("insert into d10_prospects(domain,company,metro,loc_source,city,state) values('pipepros.com','Pipe Pros','Boston MA','pending','','')")
            self.assertTrue(dv.relocate_once(d))
            with d.db() as c: p = c.execute("select state,loc_source from d10_prospects where domain='pipepros.com'").fetchone()
            self.assertEqual(p['state'], 'MA'); self.assertIn('Local map data', p['loc_source'])
    def test_reset_once_and_monthly_refresh(self):
        with d.db() as c:
            self.assertEqual(dv.setting(c, 'p10_local_map'), '1')
            self.assertEqual(c.execute('select count(*) from d10_osm where tile>0').fetchone()[0], 0)
        self.assertFalse(md.refresh_due(self.root))                                    # index built just now
        self.assertTrue(md.refresh_due(self.root, now=time.time() + 31 * 86400))
        info = md.index_info(self.root); (self.root / 'index.json').write_text(json.dumps(dict(info, at=0)))
        self.assertTrue(md.refresh_due(self.root))
        (self.root / 'refresh.lock').write_text('1'); self.assertFalse(md.refresh_due(self.root))          # a refresh is already running
        with patch.dict(os.environ, OMNI_MAPDATA=str(self.root / 'missing')), patch('subprocess.Popen') as po:
            self.assertFalse(md.tick(d)); po.assert_not_called()                        # no MapData folder: nothing starts
    def test_osm_matcher_reads_discovery_filters(self):
        m = md.osm_matcher(dv.OSM)
        self.assertEqual(m({'amenity': 'dentist'}), 'Healthcare'); self.assertEqual(m({'office': 'lawyer'}), 'Professional services')
        self.assertEqual(m({'industrial': 'anything'}), 'Manufacturing'); self.assertEqual(m({'amenity': 'cafe'}), '')
        self.assertEqual(md.reg_domain('https://www.acme.co.uk/x'), 'acme.co.uk'); self.assertEqual(md.reg_domain('not a site'), '')
        self.assertEqual(md.state_code('US-TX'), 'TX'); self.assertEqual(md.state_code('New York'), 'NY'); self.assertEqual(md.state_code('Ontario'), '')

if __name__ == '__main__': unittest.main()
