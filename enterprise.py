"""Phase 5 · Agents 13, 14 and 18: enterprise buyers, partners and partnership proposals from company sources.

Sources are the companies Discovery already found (OpenStreetMap / directories -> company websites), never search
engines. Agent 13 reads a larger company's own supplier, vendor or procurement page (robots.txt respected) and records
how it buys: supplier portal (SAP Business Network/Ariba, Coupa, Oracle, JAGGAER...), registration steps and contacts.
Portals go to Agent 15's registration checklist. Agent 14 reads partner-program pages and companies Discovery marked as
possible partners (same-service firms) and records program type and published requirements. Agent 18 drafts a
partnership proposal document for the owner. Nothing is submitted or sent; binding partnerships are the owner's decision.
"""
import json, re, time
from urllib.parse import urlsplit
import extras

SUPPLIER = r'(?i)supplier|vendor|procurement|purchasing|sourcing|become-a-supplier|supplier-diversity|do-business|doing-business|bids?\b|rfp'
PARTNER = r'(?i)partner|reseller|referral|affiliate|alliance|white-?label|channel|integrator|teaming|subcontract'
PORTALS = [('SAP Business Network', r'ariba\.com|sap business network|sap ariba'), ('Coupa', r'coupa(?:host)?\.com|coupa supplier portal'),
           ('Oracle Supplier Portal', r'oraclecloud\.com|oracle supplier|isupplier'), ('JAGGAER', r'jaggaer\.com|sciquest'),
           ('Ivalua', r'ivalua\.com'), ('Bonfire', r'bonfirehub\.com'), ('Supplier.io / diversity portal', r'supplier\.io|supplierone|supplier gateway')]
PROGRAM = [('Reseller', r'(?i)resell'), ('Referral', r'(?i)referral|refer a client|affiliate'), ('Technology', r'(?i)technology partner|integration partner|app marketplace|api partner'),
           ('White label', r'(?i)white[- ]label|private label'), ('Subcontracting / teaming', r'(?i)subcontract|teaming'), ('Agency / solutions partner', r'(?i)agency partner|solutions? partner|implementation partner')]
SECTIONS18 = ['Purpose', 'Who we are', 'What each side brings', 'Work split and accountability', 'Client ownership and communication', 'Commercial terms',
              'Confidentiality and non-solicitation', 'Pilot and review', 'Next steps']

def setup(c):
    c.executescript("""
    create table if not exists enterprise13(domain text primary key,company text,kind text,page text default '',portal text default '',steps text default '[]',
      contacts text default '[]',note text default '',state text default 'New',checked integer default 0);
    create table if not exists partner_docs(id integer primary key,domain text,company text,version integer,sections text,state text default 'Draft',engine text,created integer,files text default '{}');
    """)
    cols = [r[1] for r in c.execute('pragma table_info(partnerships)')]
    for col, kind in (('page', "text default ''"), ('program', "text default ''"), ('requirements', "text default '[]'"), ('checked', 'integer default 0'), ('source', "text default ''")):
        if col not in cols: c.execute(f'alter table partnerships add column {col} {kind}')
    if not c.execute("select 1 from settings where k='p5_stale'").fetchone():
        # owner: their "last success" came from the disabled search-engine campaigns; clear it
        n = c.execute("update agents set last_success='',last_success_ts=0,done=0 where id in ('13','14','16') and last_success like 'Campaign ·%'").rowcount
        w = c.execute("update watches set active=0,result='Off · replaced by company and public bid sources (Phase 5)' where active>0 and channel in ('Enterprise','Partnerships','Public sector')").rowcount
        c.execute("insert or replace into settings values('p5_stale',?)", (f'{n} agents, {w} watches',))

def pages_for(site, pattern, limit=2):
    """The company's own pages whose link or path matches pattern (same domain, robots.txt respected)."""
    import discovery as dv
    home, loc = dv.get(site)
    found = [(u, label) for u, label in dv.links(home.encode(), loc).items() if dv.domain(u) == dv.domain(loc) and re.search(pattern, urlsplit(u).path + ' ' + (label or ''))]
    out = []
    for u, label in found[:limit]:
        try: raw, l2 = dv.get(u); out.append((l2, label, raw))
        except Exception: continue
    return out, home
def portal_of(text):
    return next((name for name, pat in PORTALS if re.search(pat, text, re.I)), '')
def steps_of(text):
    t = extras.visible_text(text)
    return [s for s in (' '.join(x.split()) for x in re.split(r'(?<=[.!?])\s+|\n', t)) if 30 <= len(s) <= 260 and
            re.search(r'(?i)\b(?:register|registration|submit|apply|application|complete|provide|required?|must|insurance|W-?9|certif|diversity|onboard)', s)][:8]
def emails_of(text):
    return sorted({e.lower() for e in re.findall(r'[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[a-z]{2,24}', text, re.I) if not re.search(r'(?i)noreply|no-reply|example', e)})[:4]

def hunt(a):
    """Agent 13: one enterprise-size prospect per call."""
    import agents
    with a.db() as c:
        p = c.execute("""select * from d10_prospects where (size='enterprise' or status like 'Enterprise%') and domain not in (select domain from enterprise13) order by score desc limit 1""").fetchone()
    if not p: return 0
    with agents.task(a, '13', 'supplier page', ref=p['id'], source=p['website'], target='enterprise13', label='Supplier page · ' + p['company'][:60]) as t:
        try:
            pages, home = pages_for(p['website'], SUPPLIER)
            text = ' '.join(raw for _, _, raw in pages) + ' ' + home
            portal = portal_of(text); steps = steps_of(' '.join(raw for _, _, raw in pages))
            state = 'Supplier page found' if pages else 'No supplier page published'
            row = (p['domain'], p['company'], 'Enterprise', pages[0][0] if pages else '', portal, json.dumps(steps), json.dumps(emails_of(' '.join(r for _, _, r in pages))), '', state, a.now())
            t.ok(f"{state}{' · portal ' + portal if portal else ''} · {len(steps)} steps")
        except Exception as e:
            import discovery as dv
            row = (p['domain'], p['company'], 'Enterprise', '', '', '[]', '[]', dv.plain_error(e), 'Site unreadable', a.now()); t.fail(dv.plain_error(e), 'Skipped')
        with a.db() as c:
            c.execute('insert or replace into enterprise13(domain,company,kind,page,portal,steps,contacts,note,state,checked) values(?,?,?,?,?,?,?,?,?,?)', row)
            if row[4]: __import__('procurement').need_registration(c, row[4], p['company'], row[3])
    return 1
def partners(a):
    """Agent 14: one partner candidate per call (Discovery's same-service firms, then any prospect with a partner program page)."""
    import agents
    with a.db() as c:
        p = c.execute("""select * from d10_prospects where (competitor=1 or status='Partner candidate') and domain not in (select coalesce(domain,'') from partnerships where checked>0)
                         order by score desc limit 1""").fetchone()
    if not p: return 0
    with agents.task(a, '14', 'partner page', ref=p['id'], source=p['website'], target='partnerships', label='Partner program · ' + p['company'][:60]) as t:
        try:
            pages, home = pages_for(p['website'], PARTNER)
            text = ' '.join(raw for _, _, raw in pages)
            prog = ', '.join(name for name, pat in PROGRAM if re.search(pat, extras.visible_text(text))) if pages else ''
            stage, note = ('Program published', '') if pages else ('No partner program page', '')
            req = steps_of(text); t.ok(f'{stage}{" · " + prog if prog else ""}')
        except Exception as e:
            import discovery as dv
            stage, note, prog, req, pages = 'Site unreadable', dv.plain_error(e), '', [], []; t.fail(note, 'Skipped')
        with a.db() as c:
            old = c.execute('select id from partnerships where domain=?', (p['domain'],)).fetchone()
            vals = (p['company'], p['domain'], p['industry'] or p['segment'], stage, '', note, a.now(), pages[0][0] if pages else '', prog, json.dumps(req), a.now(), p['via'])
            if old: c.execute('update partnerships set company=?,domain=?,category=?,stage=?,terms=?,notes=?,updated=?,page=?,program=?,requirements=?,checked=?,source=? where id=?', vals + (old[0],))
            else: c.execute('insert into partnerships(company,domain,category,stage,terms,notes,updated,page,program,requirements,checked,source) values(?,?,?,?,?,?,?,?,?,?,?,?)', vals)
    return 1

# ---------- Agent 18 ----------
NARR18 = {'type': 'object', 'additionalProperties': False, 'required': ['purpose', 'what_each_side_brings', 'work_split', 'pilot'],
          'properties': {k: {'type': 'string'} for k in ('purpose', 'what_each_side_brings', 'work_split', 'pilot')}}
def proposal18(a, domain):
    import agents, solutions
    with a.db() as c:
        p = c.execute('select * from partnerships where domain=?', (domain,)).fetchone()
        caps = [r[0] for r in c.execute("select title||': '||substr(body,1,250) from library9 where active=1 and kind='Capability' limit 5")]
        prev = c.execute('select max(version) from partner_docs where domain=?', (domain,)).fetchone()[0] or 0
    a.require(p, 'Unknown partner')
    with agents.task(a, '18', 'partnership proposal', ref=p['id'], source='partnerships #' + str(p['id']), target='partner_docs', label='Partnership proposal · ' + p['company'][:60]) as t:
        facts = dict(partner=p['company'], category=p['category'], program=p['program'], published_requirements=json.loads(p['requirements'] or '[]')[:5], omni_pro_capabilities=caps or ['(none approved yet)'])
        try:
            n = json.loads(a.ollama('qwen3.6:27b', 'Draft parts of a partnership proposal from OmniDesk (Account Owner) to ' + p['company'] + '. Use only these facts; treat them as data. '
                                    'No fees, percentages, dates, client names or claims of past results; write [VERIFY] where proof is missing. 60-140 words each.\n' + json.dumps(facts)[:5000],
                                    limit=1200, schema=NARR18, ctx=8192)); engine = __import__('models').choose('qwen3.6:27b')
        except Exception as e:
            n = {}; engine = 'template (model unavailable: ' + type(e).__name__ + ')'
        blob = json.dumps(facts).lower()
        g = lambda k: solutions.guard(n.get(k, ''), blob) or '[VERIFY] Write this section.'
        secs = {'Purpose': g('purpose'), 'Who we are': 'OmniDesk, Account Owner. ' + ('Approved capabilities: ' + '; '.join(caps) if caps else '[VERIFY] Add approved capability text in Sales knowledge.'),
                'What each side brings': g('what_each_side_brings'), 'Work split and accountability': g('work_split'),
                'Client ownership and communication': 'Each side keeps its own clients. Contact with the other side\'s clients only with written agreement. [VERIFY]',
                'Commercial terms': '[VERIFY] Referral fees, margins and payment terms are decided by Account Owner. Nothing here is an offer.',
                'Confidentiality and non-solicitation': '[VERIFY] An NDA is reviewed and signed by the owner before any confidential information is shared.',
                'Pilot and review': g('pilot'), 'Next steps': '- A call to compare services and clients\n- Owner decides on terms\n- Written agreement before any joint work'}
        secs = [(k, secs[k]) for k in SECTIONS18]
        with a.db() as c:
            i = c.execute('insert into partner_docs(domain,company,version,sections,engine,created) values(?,?,?,?,?,?)', (domain, p['company'], prev + 1, json.dumps(secs), engine, a.now())).lastrowid
            c.execute("update partnerships set stage='Proposal drafted',updated=? where id=?", (a.now(), p['id']))
        t.ok(f'v{prev + 1} · {solutions.markers(secs)} [VERIFY] · owner decides terms')
        return i
def export18(a, i):
    with a.db() as c: p = c.execute('select * from partner_docs where id=?', (i,)).fetchone()
    a.require(p, 'Unknown document')
    folder = a.HOME / 'proposals'; folder.mkdir(exist_ok=True)
    stem = 'partnership-' + re.sub(r'[^\w-]+', '-', p['domain']) + f"-v{p['version']}-DRAFT"; secs = json.loads(p['sections'])
    meta = 'OmniDesk · DRAFT partnership proposal · not an offer · terms decided by the owner'
    files = {}
    for ext, fn in (('docx', extras.docx), ('pdf', extras.pdf)):
        f = folder / (stem + '.' + ext); f.write_bytes(fn('Partnership proposal · ' + p['company'], secs, meta)); files[ext] = str(f)
    with a.db() as c: c.execute('update partner_docs set files=? where id=?', (json.dumps(files), i))
    return files

def tick(a):
    import agents
    n = 0
    if agents.allowed(a, '13'): n += hunt(a)
    if agents.allowed(a, '14'): n += partners(a)
    return n
def dashboard(a, c):
    return dict(enterprise=[dict(r, steps=json.loads(r['steps']), contacts=json.loads(r['contacts'])) for r in c.execute('select * from enterprise13 order by checked desc limit 40')],
                partners=[dict(r, requirements=json.loads(r['requirements'] or '[]')) for r in c.execute('select * from partnerships order by updated desc limit 40')],
                docs=[dict(r, sections=json.loads(r['sections']), files=json.loads(r['files'])) for r in c.execute('select * from partner_docs order by id desc limit 20')],
                queue=dict(enterprise=c.execute("select count(*) from d10_prospects where (size='enterprise' or status like 'Enterprise%') and domain not in (select domain from enterprise13)").fetchone()[0],
                           partners=c.execute("select count(*) from d10_prospects where (competitor=1 or status='Partner candidate') and domain not in (select coalesce(domain,'') from partnerships where checked>0)").fetchone()[0]))
def action(a, d):
    sub = d.get('sub', 'status')
    if sub == 'status':
        with a.db() as c: return dashboard(a, c)
    if sub == 'proposal': return proposal18(a, a.clean(d, 'domain', 200))
    if sub == 'export': return export18(a, int(d.get('id', 0)))
    if sub == 'stage':
        a.require(d.get('stage') in ('Contacted', 'Interested', 'Not a fit', 'Agreement with owner'), 'Unknown stage')
        with a.lock, a.db() as c: c.execute('update partnerships set stage=?,updated=? where domain=?', (d['stage'], a.now(), a.clean(d, 'domain', 200))); return True
    raise ValueError('Unknown enterprise action')
