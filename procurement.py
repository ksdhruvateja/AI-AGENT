"""Phase 5 · Agents 15 and 16: vendor registration checklists and state/local procurement monitoring.

Agent 16 reads public state and local bid pages and RSS feeds that the owner lists (seeded with North Texas city and
county pages that answered and allow reading). It records each solicitation, its due date, amendments and status, and
makes a Python bid/no-bid recommendation; the owner decides. Deadlines and amendments raise alerts. Federal sources are
refused (SAM.gov, .mil, .fed.us, GSA ...). Login-only portals (BidNet, IonWave, Bonfire ...) are listed for Agent 15,
not scraped. OmniDesk never submits a bid, a registration or a contract.

Agent 15 keeps registration checklists for SAP Business Network, Coupa, Oracle, JAGGAER and state/local portals:
documents needed, which ones the owner has, what is missing, and renewal dates. It never submits anything and never
stores banking details.
"""
import json, re, time
from datetime import datetime, timezone
from urllib.parse import urlsplit
import extras

FEDERAL = r'(?i)(?:^|\.)(?:sam\.gov|beta\.sam\.gov|fbo\.gov|gsa\.gov|usaspending\.gov|grants\.gov|fedbizopps\.gov|acquisition\.gov|[a-z0-9-]+\.mil|[a-z0-9-]+\.fed\.us|unicor\.gov|dla\.mil)$'
FEDERAL_TEXT = r'(?i)\bSAM\.gov\b|\bfederal (?:contract|solicitation|agency)\b|\bDepartment of (?:Defense|the Army|the Navy|the Air Force|Veterans Affairs|Homeland Security)\b|\bGSA schedule\b'
LOGIN = [('BidNet Direct', r'bidnetdirect\.com'), ('IonWave', r'ionwave\.net'), ('Bonfire', r'bonfirehub\.com'), ('Public Purchase', r'publicpurchase\.com'),
         ('DemandStar', r'demandstar\.com'), ('Periscope / BidSync', r'periscopeholdings\.com|bidsync\.com'), ('Texas SmartBuy (ESBD / CMBL)', r'txsmartbuy\.(?:gov|com)'),
         ('OpenGov Procurement', r'procurement\.opengov\.com'), ('JAGGAER', r'jaggaer\.com'), ('Negometrix / Mercell', r'negometrix|mercell')]
SEED = [('City of Dallas · Procurement', 'https://dallascityhall.com/departments/procurement/Pages/default.aspx', 'Dallas, TX'),
        ('Tarrant County · Purchasing', 'https://www.tarrantcountytx.gov/en/purchasing.html', 'Tarrant County, TX'),
        ('City of Frisco · Bids', 'https://www.friscotexas.gov/Bids.aspx', 'Frisco, TX'), ('City of Mesquite · Bids', 'https://www.cityofmesquite.com/Bids.aspx', 'Mesquite, TX'),
        ('City of DeSoto · Bids', 'https://www.desototexas.gov/Bids.aspx', 'DeSoto, TX'), ('City of Cedar Hill · Bids', 'https://www.cedarhilltx.com/Bids.aspx', 'Cedar Hill, TX'),
        ('City of Lancaster · Bids', 'https://www.lancaster-tx.com/Bids.aspx', 'Lancaster, TX'), ('Town of Prosper · Bids', 'https://www.prospertx.gov/Bids.aspx', 'Prosper, TX'),
        ('City of Mansfield · Bids', 'https://www.mansfieldtexas.gov/Bids.aspx', 'Mansfield, TX')]
BIDWORD = r'(?i)\b(?:rfp|rfq|rfb|rfi|ifb|rfqual|bid|bids|solicitation|request for (?:proposals?|qualifications|quotes?|information)|invitation (?:to|for) bid|itb|tender)\b'
NOFIT = r'(?i)\b(?:construction|paving|roof(?:ing)?|hvac|plumbing|mowing|landscap\w*|janitorial|fuel|vehicles?|uniforms?|asphalt|concrete|water main|sewer|chemicals?|demolition|fencing)\b'
RED = [(r'(?i)bid bond|performance bond|payment bond', 'Bonding required'), (r'(?i)mandatory (?:pre-?bid|pre-?proposal|site visit)', 'Mandatory pre-bid meeting'),
       (r'(?i)\bon-?site\b.*\b(?:full[- ]time|daily)\b', 'Full-time on-site staff'), (r'(?i)\blicensed (?:engineer|architect|contractor)\b', 'Licensed engineer/contractor required')]
DOCS = {   # Agent 15 checklists · banking details are entered by the owner in the portal itself, never here
    'Common': ['W-9 (signed, current year)', 'Certificate of insurance (general liability)', 'Business registration (Texas SOS filing / assumed name)', 'EIN confirmation letter',
               'Capability statement (1-2 pages)', 'NAICS codes list', 'Three client references (with permission)'],
    'SAP Business Network': ['SAP Business Network (Ariba) supplier account invitation from the buyer', 'Company profile and commodity codes', 'Tax and remittance details (owner enters in portal)'],
    'Coupa': ['Coupa Supplier Portal invitation from the buyer', 'Remit-to address (owner enters in portal)', 'Tax forms upload (W-9)'],
    'Oracle Supplier Portal': ['Buyer\'s Oracle supplier registration link', 'Products and services categories', 'Business classifications (small/minority-owned if applicable)'],
    'JAGGAER': ['Buyer-specific JAGGAER registration link', 'Commodity codes', 'Diversity certificates if applicable'],
    'State and local': ['Texas Comptroller CMBL registration (state agencies)', 'HUB certification (optional, Texas)', 'Conflict of interest questionnaire (CIQ, local government)',
                        'Form 1295 certificate of interested parties (Texas, at contract award)', 'Signed addenda acknowledgments (per bid)'],
}
# Agent 15 · Texas vendor registrations (links checked 12 Dec 2026). OmniDesk never registers: the owner does, and marks the state here.
# Fees are not asserted unless the source says so; "check the page" means confirm the cost before registering.
TEXAS = [
    ('Texas HUB certification', 'https://comptroller.texas.gov/purchasing/vendor/hub/', 'State of Texas', 'Free (state program)',
     'Historically Underutilized Business certification, if the owner qualifies; HUBs also get CMBL access'),
    ('Texas CMBL (Centralized Master Bidders List)', 'https://comptroller.texas.gov/purchasing/vendor/cmbl/', 'State of Texas', 'Check the page (annual fee may apply; HUBs differ)',
     'State agencies send bid notices to registered vendors by NIGP class codes'),
    ('Texas ESBD (Electronic State Business Daily)', 'https://www.txsmartbuy.gov/esbd', 'State of Texas', 'Free to search, no registration needed',
     'Where state solicitations are posted; Agent 16 cannot read it (robots.txt), so check it by hand or with email alerts'),
    ('City of Dallas · Bonfire portal', 'https://dallascityhall.bonfirehub.com/portal/', 'City of Dallas', 'Free vendor account (check the page)', 'Dallas posts solicitations here'),
    ('City of Fort Worth · Bonfire portal', 'https://fortworthtexas.bonfirehub.com/portal/', 'City of Fort Worth', 'Free vendor account (check the page)', 'Fort Worth posts solicitations here'),
    ('BidNet Direct · Texas Purchasing Group', 'https://www.bidnetdirect.com/texas', 'Dallas County and other Texas local governments', 'Free registration for participating agencies (paid upgrades exist)',
     'Dallas County posts its solicitations on BidNet; set alerts to the Gmail inbox for Agent 16'),
    ('DemandStar', 'https://www.demandstar.com/', 'Local governments nationwide', 'Free for one agency (paid plans exist)', 'Choose a Texas agency you want notices from'),
    ('OpenGov Procurement · vendor account', 'https://procurement.opengov.com/signup', 'Agencies using OpenGov', 'Free vendor account (check the page)', 'One account follows every OpenGov agency'),
    ('Bonfire · vendor account', 'https://vendor.bonfirehub.com/', 'Agencies using Bonfire', 'Free vendor account (check the page)', 'One login for Bonfire agency portals'),
]
# Agent 16 · bid-alert emails in the Gmail inbox (read-only), from portals the owner registered with
ALERTS = [('BidNet Direct', r'bidnetdirect\.com|mdf\.bidnet|bidnet\.com'), ('IonWave', r'ionwave\.net'), ('Bonfire', r'bonfirehub\.com|gobonfire\.com'),
          ('OpenGov Procurement', r'opengov\.com'), ('DemandStar', r'demandstar\.com')]
KIND_OF = {'SAP Business Network': 'SAP Business Network', 'Coupa': 'Coupa', 'Oracle Supplier Portal': 'Oracle Supplier Portal', 'JAGGAER': 'JAGGAER'}

def setup(c):
    c.executescript("""
    create table if not exists proc_sources(id integer primary key,name text,url text unique,area text,kind text default 'page',active integer default 1,last integer default 0,result text default '',due integer default 0);
    create table if not exists bids16(id integer primary key,source integer,url text unique,title text,agency text,area text,number text default '',posted integer default 0,due integer default 0,
      status text default 'Open',amendments integer default 0,text text default '',service text default '',decision text default '',reasons text default '[]',checked integer default 0,owner text default '',created integer);
    create table if not exists registrations15(id integer primary key,portal text,buyer text,url text default '',kind text,state text default 'Not started',registered integer default 0,
      renews integer default 0,note text default '',created integer,unique(portal,buyer));
    create table if not exists tx_registrations(name text primary key,url text,scope text,fee text,note text,state text default 'Not started',updated integer default 0);
    create table if not exists vendor_docs(name text primary key,have integer default 0,expires integer default 0,note text default '',updated integer);
    """)
    for name, url, scope, fee, note in TEXAS:
        c.execute('insert into tx_registrations(name,url,scope,fee,note) values(?,?,?,?,?) on conflict(name) do update set url=excluded.url,scope=excluded.scope,fee=excluded.fee,note=excluded.note', (name, url, scope, fee, note))
    if 'via' not in {r[1] for r in c.execute('pragma table_info(bids16)')}: c.execute("alter table bids16 add column via text default ''")
    c.execute("insert or ignore into proc_sources(name,url,area,kind,active,result) values('Bid-alert emails (Gmail, read-only)','gmail:alerts','Texas','email',1,'Waiting for alert emails from BidNet, IonWave, Bonfire, OpenGov or DemandStar')")
    for name, url, area in SEED: c.execute('insert or ignore into proc_sources(name,url,area,kind) values(?,?,?,?)', (name, url, area, 'page'))
    for d in sorted({x for v in DOCS.values() for x in v}): c.execute('insert or ignore into vendor_docs(name,updated) values(?,?)', (d, 0))
def federal(url, text=''):
    h = (urlsplit(url).hostname or '').lower()
    return bool(re.search(FEDERAL, h) or (text and re.search(FEDERAL_TEXT, text)))
def need_registration(c, portal, buyer, url=''):
    kind = KIND_OF.get(portal, 'State and local')
    if c.execute('insert or ignore into registrations15(portal,buyer,url,kind,created) values(?,?,?,?,?)', (portal, buyer[:120], url[:300], kind, int(time.time()))).rowcount:
        import agents; agents.log(c, '15', f'Registration checklist added · {portal} · {buyer}')

# ---------- Agent 16 · bid-alert emails ----------
def alert_portal(sender):
    host = sender.rsplit('@', 1)[-1].lower()
    return next((name for name, pat in ALERTS if re.search(pat, host)), '')
def alert_items(body, html):
    """Solicitations in an alert email: (url, title, nearby text). Links to bid pages with a bid-like title."""
    import discovery as dv
    out = []
    if html:
        text = dv.text_of(body)
        for u, label in dv.links(body.encode(), 'https://alerts.invalid/').items():
            label = ' '.join((label or '').split())
            if not u.startswith('http') or len(label) < 8 or re.search(r'(?i)unsubscribe|log ?in|sign ?in|privacy|manage|preferences|view (?:in|this) (?:browser|email)|help|contact', label + ' ' + u): continue
            if re.search(BIDWORD, label) or re.search(r'(?i)bid|solicitation|opportunit|rfp|rfq|project|tender', u):
                i = text.find(label); out.append((u, label, text[i:i + 600] if i >= 0 else label))
    else:
        lines = [x.strip() for x in body.splitlines()]
        for k, line in enumerate(lines):
            for u in re.findall(r'https?://[^\s<>"]+', line):
                if re.search(r'(?i)unsubscribe|login|signin|preferences', u): continue
                before = line.replace(u, '').strip(' :-·|<>') or next((x for x in reversed(lines[max(0, k - 3):k]) if x), '')
                if before and (re.search(BIDWORD, before) or re.search(r'(?i)bid|solicitation|opportunit|rfp|rfq', u)):
                    out.append((u.rstrip('.,)>'), before[:300], '\n'.join(lines[max(0, k - 3):k + 6])))
    seen = set(); res = []
    for u, t, near in out:
        if u not in seen: seen.add(u); res.append((u, t, near))
    return res[:40]
def alert_mail(a, c, sender, subject, body, html, now):
    """Called for each inbox message. Returns the number of solicitations saved, or -1 when it is not a bid alert."""
    import agents
    portal = alert_portal(sender)
    if not portal: return -1
    if not agents.allowed(a, '16'): return 0
    src = c.execute("select id from proc_sources where url='gmail:alerts'").fetchone()
    if not src: return 0
    new = 0
    for u, title, near in alert_items(body, html):
        if federal(u, title + ' ' + near): continue
        info = detail(near)
        service, decision, reasons = decide(title, near, info['due'], now)
        agency = re.search(r'(?im)^\s*(?:agency|organization|issued by|buyer|entity)\s*[:\-]\s*(.{3,80})$', near)
        cur = c.execute('insert or ignore into bids16(source,url,title,agency,area,number,due,status,service,decision,reasons,checked,created,via) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (src['id'], u[:500], title[:300], (agency[1].strip() if agency else portal), 'Texas', info['number'], info['due'], 'Closed' if decision == 'Closed' else 'Open',
                         service, decision, json.dumps(reasons + [f'From a {portal} alert email · details are behind the portal login']), now, now, 'email'))
        new += cur.rowcount
    need_registration(c, portal, 'Bid alerts (' + portal + ')')
    msg = f'{portal} alert · {subject[:80]} · {new} new'
    c.execute('update proc_sources set last=?,result=? where id=?', (now, msg, src['id']))
    c.execute("insert into tasks(agent,kind,ref,state,created,started,finished,source,target,result) values('16','alert email','','Done',?,?,?,?,'bids16',?)", (now, now, now, 'Gmail · ' + sender[:80], msg))
    c.execute("update agents set last_success=?,last_success_ts=?,done=done+1 where id='16'", (msg, now))
    return new

# ---------- Agent 16 ----------
def items_from(raw, loc, source):
    """Solicitations listed on a page or feed: (url, title). Login portals are returned separately."""
    import discovery as dv
    portals = sorted({name for name, pat in LOGIN if re.search(pat, raw, re.I)})
    if re.search(r'(?i)<rss|<feed', raw[:500]):
        out = []
        for it in re.findall(r'(?is)<(?:item|entry)\b.*?</(?:item|entry)>', raw):
            t = re.search(r'(?is)<title[^>]*>(.*?)</title>', it); l = re.search(r'(?is)<link[^>]*>(.*?)</link>|<link[^>]*href="([^"]+)"', it)
            title = re.sub(r'<!\[CDATA\[|\]\]>|<[^>]+>', '', t[1] if t else '').strip(); link = ((l[1] or l[2]) if l else '').strip()
            if title and link and re.search(BIDWORD, title): out.append((link, title))
        return out, portals
    out = []
    for u, label in dv.links(raw.encode(), loc).items():
        label = ' '.join((label or '').split())
        if re.search(r'(?i)bids\.aspx\?bidid=\d+', u): out.append((u, label or 'Bid'))
        elif dv.domain(u) == dv.domain(loc) and re.search(BIDWORD, label) and re.search(r'(?i)\d|\.pdf$', label + u) and not re.search(r'(?i)tabulation|award|archive|closed|results', label + u):
            out.append((u, label))
    return out[:40], portals
def detail(text):
    """Due date, number, status and amendment count from a solicitation's own page text."""
    due = 0
    m = re.search(r'(?is)(?:closing|closes|due|deadline|submission|opening)[^\n]{0,40}?((?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.? \d{1,2},? 20\d\d(?:[^\n]{0,20}?\d{1,2}:\d\d ?[ap]\.?m\.?)?|\d{1,2}/\d{1,2}/20\d\d)', text)
    if m:
        got = extras.find_dates(m[1])
        if got: due = int(got[0][1].timestamp())
    num = re.search(r'(?i)\b(?:bid|rfp|rfq|rfb|solicitation|ifb)\s*(?:no\.?|number|#)?\s*[:#]?\s*([A-Z0-9][A-Z0-9-]{3,20})\b', text)
    status = 'Closed' if re.search(r'(?i)\bstatus:?\s*(?:closed|awarded|cancel+ed)\b', text) else 'Open'
    return dict(due=due, number=num[1] if num else '', status=status, amendments=len(re.findall(r'(?i)\baddend(?:um|a)\b(?:\s*(?:no\.?|#)?\s*\d+)?', text)) and len(set(re.findall(r'(?i)addend(?:um|a)\s*(?:no\.?|#)?\s*(\d+)', text))) or len(re.findall(r'(?i)\baddendum\b', text)) // 2)
def decide(title, text, due, now):
    """Bid/no-bid recommendation (rules). The owner decides."""
    import pipeline as pl
    blob = title + '\n' + text[:6000]
    service = next((pl.SERVICES[i] for i, pat in enumerate(pl.FIT) if re.search(pat, blob, re.I)), '')
    if not service and re.search(r'(?i)\b(?:software|website|web site|portal|crm|erp|database|application|automation|chatbot|it services|digital)\b', blob): service = 'review'
    reasons = []
    if federal('https://x/', blob): return '', 'Excluded · federal', ['Federal solicitation (state and local only)']
    if not service: reasons.append('Not an Omni Pro service' + (' (' + re.search(NOFIT, blob)[0].lower() + ')' if re.search(NOFIT, blob) else ''))
    days = (due - now) / 86400 if due else None
    if days is not None and days < 0: return service, 'Closed', ['Due date has passed']
    if days is not None and days < 7: reasons.append(f'Only {int(days)} days left')
    if not due: reasons.append('Due date not found on the page · check the documents')
    reasons += [why for pat, why in RED if re.search(pat, blob)]
    if not service: return '', 'No-bid', reasons
    if any(r.startswith(('Only', 'Bonding', 'Licensed')) for r in reasons): return service, 'Review', reasons
    return service, 'Bid · owner decides', reasons or ['Fits ' + (service if service != 'review' else 'IT services') + ' with time to respond']
def scan(a, s):
    """Read one source; store new solicitations; refresh known open ones. Returns result text."""
    import discovery as dv
    if federal(s['url']): raise ValueError('Federal source refused (state and local only)')
    raw, loc = dv.get(s['url'])
    found, portals = items_from(raw, loc, s)
    now = a.now(); new = 0
    with a.db() as c:
        for p in portals: need_registration(c, p, s['area'] or s['name'], s['url'])
        for u, title in found:
            if federal(u, title): continue
            if c.execute('insert or ignore into bids16(source,url,title,agency,area,created) values(?,?,?,?,?,?)', (s['id'], u, title[:300], s['name'].split('·')[0].strip(), s['area'], now)).rowcount: new += 1
    open_ = len(found)
    msg = f'{open_} listed · {new} new' + (' · login portals: ' + ', '.join(portals) if portals else '')
    if not found and re.search(r'(?i)no open bid|no current (?:bids|solicitations)|there are no', dv.text_of(raw)): msg = 'Page says there are no open bids' + (' · login portals: ' + ', '.join(portals) if portals else '')
    return msg
def check_bid(a, b):
    import discovery as dv, agents, relations
    raw, loc = dv.get(b['url']) if not b['url'].lower().endswith('.pdf') else (b['title'], b['url'])
    text = dv.text_of(raw) if not b['url'].lower().endswith('.pdf') else raw
    if federal(b['url'], text): status, service, decision, reasons, info = 'Excluded', '', 'Excluded · federal', ['Federal'], dict(due=0, number='', amendments=0)
    else:
        info = detail(text); status = info['status']
        service, decision, reasons = decide(b['title'], text, info['due'], a.now())
    with a.db() as c:
        if b['checked'] and info['amendments'] > b['amendments']:
            relations.escalate(a, c, 0, -400000 - b['id'] * 10 - info['amendments'], 'Bid amendment', f"{b['title'][:120]} · addendum {info['amendments']} posted · {b['url']}", b['agency'])
        c.execute('update bids16 set due=?,number=?,status=?,amendments=?,text=?,service=?,decision=?,reasons=?,checked=? where id=?',
                  (info['due'] or b['due'], info['number'] or b['number'], status, info['amendments'], text[:20000], service, decision, json.dumps(reasons), a.now(), b['id']))
    return decision
def calendar(a):
    """Alerts 7 days and 2 days before each due date of a bid the owner has not declined."""
    import relations
    now = a.now()
    with a.lock, a.db() as c:
        for b in c.execute("select * from bids16 where status='Open' and due>? and owner!='No-bid' and decision not like 'No-bid%' and decision not like 'Excluded%'", (now,)).fetchall():
            for days in (7, 2):
                if b['due'] - now <= days * 86400:
                    relations.escalate(a, c, 0, -500000 - b['id'] * 10 - days, 'Bid deadline', f"{b['title'][:120]} due {datetime.fromtimestamp(b['due']).strftime('%b %d %I:%M %p')} · {b['decision']} · {b['url']}", b['agency'])
def renewals(a):
    import relations
    now = a.now()
    with a.lock, a.db() as c:
        for r in c.execute('select * from registrations15 where renews>0 and renews-?<30*86400', (now,)).fetchall():
            relations.escalate(a, c, 0, -600000 - r['id'], 'Registration renewal', f"{r['portal']} · {r['buyer']} renews {datetime.fromtimestamp(r['renews']).strftime('%b %d, %Y')}", r['buyer'])
        for d in c.execute('select * from vendor_docs where have=1 and expires>0 and expires-?<30*86400', (now,)).fetchall():
            relations.escalate(a, c, 0, -700000 - abs(hash(d['name'])) % 99999, 'Document expiring', f"{d['name']} expires {datetime.fromtimestamp(d['expires']).strftime('%b %d, %Y')}", '')
def tick(a):
    import agents, discovery as dv
    n = 0
    if agents.allowed(a, '16'):
        with a.db() as c:
            s = c.execute("select * from proc_sources where active=1 and kind!='email' and due<=? order by due,id limit 1", (a.now(),)).fetchone()
            b = c.execute("select * from bids16 where status='Open' and via!='email' and (checked=0 or checked<?) order by checked,id limit 1", (a.now() - 86400,)).fetchone()
        if s:
            with agents.task(a, '16', 'bid source', ref=s['id'], source=s['url'], target='bids16', label='Bid page · ' + s['name'][:60]) as t:
                try: msg = scan(a, s); t.ok(msg)
                except Exception as e: msg = 'Failed · ' + dv.plain_error(e); t.fail(msg, 'Retry in 12 hours')
                with a.db() as c: c.execute('update proc_sources set last=?,result=?,due=? where id=?', (a.now(), msg, a.now() + 12 * 3600, s['id']))
            n += 1
        elif b:
            with agents.task(a, '16', 'solicitation', ref=b['id'], source=b['url'], target='bids16', label='Bid/no-bid · ' + b['title'][:60]) as t:
                try: t.ok(check_bid(a, b))
                except Exception as e:
                    with a.db() as c: c.execute('update bids16 set checked=?,reasons=? where id=?', (a.now(), json.dumps(['Detail page unreadable · ' + dv.plain_error(e)]), b['id']))
                    t.fail(dv.plain_error(e), 'Retry tomorrow')
            n += 1
        calendar(a)
    if agents.allowed(a, '15'): renewals(a)
    return n
def checklist(c, r):
    have = {d['name']: d for d in c.execute('select * from vendor_docs')}
    need = DOCS['Common'] + DOCS.get(r['kind'], [])
    return [dict(name=n, have=bool(have.get(n) and have[n]['have']), expires=have[n]['expires'] if n in have else 0, owner_only='owner enters' in n) for n in need]
def dashboard(a, c):
    regs = [dict(r, checklist=checklist(c, r)) for r in c.execute('select * from registrations15 order by state,portal')]
    for r in regs: r['missing'] = sum(1 for x in r['checklist'] if not x['have'] and not x['owner_only'])
    return dict(sources=[dict(r) for r in c.execute('select * from proc_sources order by id')],
                bids=[dict(r, reasons=json.loads(r['reasons']), text=None) for r in c.execute("select * from bids16 order by case when status='Open' then 0 else 1 end,due,id desc limit 60")],
                registrations=regs, texas=[dict(r) for r in c.execute('select * from tx_registrations order by rowid')], documents=[dict(r) for r in c.execute('select * from vendor_docs order by name')],
                calendar=[dict(id=r['id'], title=r['title'], due=r['due'], decision=r['decision']) for r in c.execute("select * from bids16 where status='Open' and due>? order by due limit 20", (a.now(),))])
def action(a, d):
    sub = d.get('sub', 'status')
    with a.lock, a.db() as c:
        if sub == 'status': return dashboard(a, c)
        if sub == 'source':
            u = a.clean(d, 'url', 400); a.require(u.startswith('https://'), 'Use an https:// address of a public state or local bid page or RSS feed')
            a.require(not federal(u), 'Federal sources are not allowed (state and local only)')
            c.execute('insert or ignore into proc_sources(name,url,area,kind) values(?,?,?,?)', (a.clean(d, 'name', 120) or urlsplit(u).hostname, u, a.clean(d, 'area', 80), 'page')); return True
        if sub == 'togglesource': c.execute('update proc_sources set active=1-active where id=?', (int(d.get('id', 0)),)); return True
        if sub == 'owner':
            a.require(d.get('decision') in ('Bid', 'No-bid', 'Watching'), 'Decision is Bid, No-bid or Watching')
            c.execute('update bids16 set owner=? where id=?', (d['decision'], int(d.get('id', 0)))); return True
        if sub == 'registration':
            a.require(d.get('state') in ('Not started', 'In progress', 'Registered', 'Not needed'), 'Unknown state')
            c.execute('update registrations15 set state=?,registered=case when ?="Registered" then ? else registered end,renews=?,note=? where id=?',
                      (d['state'], d['state'], a.now(), int(d.get('renews') or 0), a.clean(d, 'note', 300), int(d.get('id', 0)))); return True
        if sub == 'texas':
            a.require(d.get('state') in ('Not started', 'In progress', 'Registered', 'Not needed'), 'Unknown state')
            a.require(c.execute('update tx_registrations set state=?,updated=? where name=?', (d['state'], a.now(), a.clean(d, 'name', 120))).rowcount, 'Unknown registration'); return True
        if sub == 'togglesource' and c.execute("select 1 from proc_sources where id=? and kind='email'", (int(d.get('id', 0)),)).fetchone():
            c.execute('update proc_sources set active=1-active where id=?', (int(d.get('id', 0)),)); return True
        if sub == 'addregistration':
            need_registration(c, a.clean(d, 'portal', 80), a.clean(d, 'buyer', 120), a.clean(d, 'url', 300)); return True
        if sub == 'document':
            name = a.clean(d, 'name', 120); a.require(c.execute('select 1 from vendor_docs where name=?', (name,)).fetchone(), 'Unknown document')
            a.require('owner enters' not in name or not d.get('have'), 'Banking and remittance details are entered by you in the portal, never stored in OmniDesk')
            c.execute('update vendor_docs set have=?,expires=?,note=?,updated=? where name=?', (int(bool(d.get('have'))), int(d.get('expires') or 0), a.clean(d, 'note', 200), a.now(), name)); return True
    raise ValueError('Unknown procurement action')
