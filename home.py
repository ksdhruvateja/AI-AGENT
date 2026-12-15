"""Home dashboard (owner 14 Dec): one page of sales analytics that follows the company picked at the top.

company=0 means all companies. Any other id shows only that company's leads, emails, replies, meetings and deals.

Company scoping
- setup() adds company_id to the sales tables that lack it. Rows that have no company yet (0) go to the home company
  (chat.home_company). Emails, replies, meetings and deals take the company of their lead, so a lead and its history
  always belong to the same company.
- Existing code that inserts rows without company_id keeps working: those rows default to 0 and are moved to the
  home company on the next setup(), which is exactly today's single-company behaviour. Code that knows the company
  should set company_id when it inserts.

All numbers come from ui.lead_rows / ui.numbers, the same definitions the Overview, KPIs and Omni Office use,
filtered to the company's rows, so the pages never disagree."""
import time
from datetime import datetime, timedelta
import ui

SALES_TABLES = ('leads', 'd10_prospects', 'finds', 'mail', 'conversations', 'meetings', 'deals', 'approvals')
BY_LEAD = ('mail', 'conversations', 'meetings', 'deals')
PALETTE = ['#161618', '#2c7a70', '#b0661c', '#4b4b96', '#a8456b', '#3f7fb0', '#6b7d2a', '#8a5a3c']
SOURCE_NAMES = {'osm': 'Maps', 'map': 'Maps', 'overpass': 'Maps', 'directory': 'Directories', 'search': 'Web search', 'watch': 'Source watches',
                'campaign': 'Campaigns', '': 'Other'}
WEEK = 7 * ui.DAY

def has(c, table, col=None):
    if not c.execute("select 1 from sqlite_master where type='table' and name=?", (table,)).fetchone(): return False
    return col is None or col in [r[1] for r in c.execute(f'pragma table_info({table})')]

def home_company(c):
    if not has(c, 'companies'): return 0
    r = c.execute("select id from companies where name like 'Omni Pro%' order by id limit 1").fetchone() or \
        c.execute("select id from companies where status!='Archived' order by id limit 1").fetchone()
    return r[0] if r else 0

def setup(c):
    for t in SALES_TABLES:
        if has(c, t) and not has(c, t, 'company_id'):
            c.execute(f'alter table {t} add column company_id integer default 0')
        if has(c, t): c.execute(f'create index if not exists {t}_company on {t}(company_id)')
    home = home_company(c)
    if not home: return
    if has(c, 'd10_prospects'): c.execute('update d10_prospects set company_id=? where coalesce(company_id,0)=0', (home,))
    if has(c, 'finds') and has(c, 'd10_prospects'):
        c.execute('update finds set company_id=coalesce((select p.company_id from d10_prospects p where p.fid=finds.id),?) where coalesce(company_id,0)=0', (home,))
    if has(c, 'leads'):
        c.execute('update leads set company_id=coalesce((select f.company_id from finds f where f.lid=leads.id and f.company_id>0),?) where coalesce(company_id,0)=0', (home,))
    for t in BY_LEAD:
        if has(c, t):
            c.execute(f'update {t} set company_id=coalesce((select l.company_id from leads l where l.id={t}.lid),?) where coalesce(company_id,0)=0', (home,))
    if has(c, 'approvals'):
        c.execute('update approvals set company_id=coalesce((select f.company_id from finds f where f.id=approvals.fid),?) where coalesce(company_id,0)=0', (home,))

# ---------- helpers ----------
def companies(c):
    if not has(c, 'companies'): return []
    import rotation
    active = rotation.state(c)['company'] if has(c,'turn_state') else 0
    out = []
    for i, r in enumerate(c.execute("select id,name from companies where status!='Archived' order by id")):
        words = [w for w in (r['name'] or '?').split() if w[:1].isalnum()]
        out.append(dict(id=r['id'], name=r['name'], short=r['name'] if len(r['name'])<=18 else ' '.join(words[:2])[:22],
                        initials=''.join(w[0] for w in words[:2]).upper() or '?', color=PALETTE[i % len(PALETTE)], working=r['id'] == active))
    return out

def row_company(c):
    """Company of every lead_rows key."""
    m = {}
    if has(c, 'd10_prospects', 'company_id'):
        for r in c.execute('select id,company_id from d10_prospects'): m['p' + str(r[0])] = r[1] or 0
    if has(c, 'leads', 'company_id'):
        for r in c.execute('select id,company_id from leads'): m['l' + str(r[0])] = r[1] or 0
    return m

def latest_deals(c, until=None):
    """Latest deal record per lead (value and kind), optionally as it stood at `until`."""
    out = {}
    q = 'select lid,value,kind,ts from deals where lid is not null' + (' and ts<?' if until else '') + ' order by ts,id'
    for r in c.execute(q, (until,) if until else ()):
        out[r['lid']] = dict(value=r['value'] or 0, kind=(r['kind'] or 'Estimate').lower(), ts=r['ts'] or 0)
    return out

def open_value(deals, lids):
    return sum(d['value'] for l, d in deals.items() if l in lids and d['kind'] not in ('won', 'lost'))

def pct(a, b): return round(100.0 * a / b, 1) if b else 0.0
def change(cur, prev): return None if not prev else round((cur - prev) * 100.0 / prev, 1)

def week_starts(now, n):
    t = datetime.fromtimestamp(ui.day0(now), ui.CT)
    t -= timedelta(days=t.weekday())
    return [int((t - timedelta(weeks=k)).timestamp()) for k in range(n - 1, -1, -1)]

def count_in(c, sql, lids, t0, t1):
    return sum(1 for lid, ts in c.execute(sql) if lid in lids and ts and t0 <= ts < t1)

# ---------- the dashboard ----------
def dashboard(a, c, company=0, span=14):
    now = a.now()
    company = int(company or 0)
    span = int(span) if str(span) in ('7', '14', '30', '90') else 14
    t0 = ui.day0(now) - (span - 1) * ui.DAY; p0 = t0 - span * ui.DAY
    cos = companies(c)
    if company and not any(x['id'] == company for x in cos): company = 0
    rows_all = ui.lead_rows(c)
    who = row_company(c)
    fallback = home_company(c)
    who = {key: cid or fallback for key,cid in who.items()}
    for row in rows_all:
        if row['lid']:
            owner=who.get('l'+str(row['lid']))
            if owner:
                who[row['key']]=owner
    def scoped(cid): return [r for r in rows_all if not cid or who.get(r['key']) == cid]
    rows = scoped(company)
    n = ui.numbers(c, now, rows)
    live = n['rows']
    lids = {r['lid'] for r in live if r['lid']}
    name_of = {r['lid']: r['company'] for r in live if r['lid']}
    deals_now, deals_prev = latest_deals(c), latest_deals(c, t0)

    # headline
    value, prev_value = open_value(deals_now, lids), open_value(deals_prev, lids)
    open_deals = [(l, d) for l, d in deals_now.items() if l in lids and d['kind'] not in ('won', 'lost')]
    new_deals = sum(1 for l, d in open_deals if d['ts'] >= t0)
    prev_new = sum(1 for l, d in deals_prev.items() if l in lids and d['ts'] >= p0)
    best = max(open_deals, key=lambda x: x[1]['value'], default=None)
    sent_sql = "select lid,sent from mail where state='Accepted'"
    reply_sql = 'select lid,received from conversations'
    meet_sql = 'select lid,coalesce(updated,created) from meetings where state in ' + ui.BOOKED
    meetings, prev_meetings = count_in(c, meet_sql, lids, t0, now + 1), count_in(c, meet_sql, lids, p0, t0)
    def rate(a0, a1):
        sent = {l for l, ts in c.execute(sent_sql) if l in lids and ts and a0 <= ts < a1}
        replied = {l for l, ts in c.execute(reply_sql) if l in sent and ts}
        return pct(len(replied), len(sent))
    reply_rate, prev_rate = rate(t0, now + 1), rate(p0, t0)
    top = None
    if has(c, 'mail', 'agent'):
        counts = {}
        for lid, ag, ts in c.execute("select lid,agent,sent from mail where state='Accepted'"):
            if lid in lids and ts and ts >= t0 and ag: counts[ag] = counts.get(ag, 0) + 1
        if counts:
            ag = max(counts, key=counts.get)
            nm = c.execute('select name from agents where id=?', (ag,)).fetchone() if has(c, 'agents') else None
            top = dict(agent=ag, name=nm[0] if nm else 'Agent ' + ag, count=counts[ag])

    # share of pipeline by company (always every company, the picked one marked)
    split = []
    for x in cos:
        l2 = {r['lid'] for r in scoped(x['id']) if r['lid'] and r['status'] != 'Dismissed'}
        split.append(dict(id=x['id'], name=x['short'], initials=x['initials'], color=x['color'], value=open_value(deals_now, l2), selected=x['id'] == company))
    total = sum(s['value'] for s in split)
    for s in split: s['pct'] = pct(s['value'], total)

    # by channel and by source
    chan_of_find = {r[0]: r[1] for r in c.execute('select id,channel from finds')} if has(c, 'finds') else {}
    via_of = {'p' + str(r[0]): (r[1] or '').lower() for r in c.execute('select id,via from d10_prospects')} if has(c, 'd10_prospects') else {}
    fid_of = {'p' + str(r[0]): r[1] for r in c.execute('select id,fid from d10_prospects')} if has(c, 'd10_prospects') else {}
    lead_chan = {'l' + str(r[0]): r[1] for r in c.execute('select id,channel from leads')} if has(c, 'leads') else {}
    chans, srcs = {}, {}
    for r in live:
        ch = (chan_of_find.get(fid_of.get(r['key'])) if r['kind'] == 'prospect' else lead_chan.get(r['key'])) or 'Direct'
        v = deals_now.get(r['lid'], {}) if r['lid'] else {}
        x = chans.setdefault(ch, dict(name=ch, value=0, leads=0)); x['leads'] += 1
        if v and v['kind'] not in ('won', 'lost'): x['value'] += v['value']
        src='Added by you'
        if r['kind']=='prospect':
            origin=via_of.get(r['key'],'').split(' · ')[0].strip()
            if origin.startswith(('map data','openstreetmap','overpass','overture','geofabrik')):
                src='Maps'
            elif origin.startswith(('directory','directories')):
                src='Directories'
            elif origin.startswith(('search','web search')):
                src='Web search'
            else:
                src=SOURCE_NAMES.get(origin,origin.title()[:25] or 'Other')
        if (r['discovered'] or 0) >= t0: srcs[src] = srcs.get(src, 0) + 1
    tv = sum(x['value'] for x in chans.values()); tl = sum(x['leads'] for x in chans.values())
    channels = sorted(chans.values(), key=lambda x: (x['value'], x['leads']), reverse=True)
    for x in channels: x['pct'] = pct(x['value'], tv) if tv else pct(x['leads'], tl)
    sources = sorted((dict(name=k, n=v) for k, v in srcs.items()), key=lambda x: -x['n'])[:5]

    # weekly outreach and pipeline trend
    ws = week_starts(now, 12)
    weekly = []
    for w in ws:
        weekly.append(dict(start=w, label=datetime.fromtimestamp(w, ui.CT).strftime('%b %d'),
                           sent=count_in(c, sent_sql, lids, w, w + WEEK), replies=count_in(c, reply_sql, lids, w, w + WEEK),
                           meetings=count_in(c, meet_sql, lids, w, w + WEEK)))
    avg = {k: round(sum(x[k] for x in weekly) / len(weekly),1) for k in ('sent', 'replies', 'meetings')}
    trend = [dict(label='W ' + datetime.fromtimestamp(w, ui.CT).strftime('%V'), value=open_value(latest_deals(c, w + WEEK), lids)) for w in ws[-10:]]

    # table: companies (all) or this company's biggest open deals
    if company:
        stage_of = {r['lid']: r['stage'] for r in live if r['lid']}
        score_of = {r['lid']: r['score'] for r in live if r['lid']}
        table = dict(kind='deals', rows=[dict(name=name_of.get(l, 'Lead ' + str(l)), value=d['value'], stage=stage_of.get(l, ''), score=score_of.get(l))
                                         for l, d in sorted(open_deals, key=lambda x: -x[1]['value'])[:8]])
    else:
        tr = []
        for x in cos:
            n2 = ui.numbers(c, now, scoped(x['id']))
            l2 = {r['lid'] for r in n2['rows'] if r['lid']}
            sent = {l for l, ts in c.execute(sent_sql) if l in l2 and ts and t0<=ts<=now}
            replied = {l for l, ts in c.execute(reply_sql) if l in sent}
            lost = sum(1 for r in n2['rows'] if r['reply'] == 'Not now')
            tr.append(dict(id=x['id'], name=x['name'], initials=x['initials'], color=x['color'], pipeline=open_value(deals_now, l2),
                           leads=len(n2['rows']), qualified=n2['reached']['Qualified'], rate=pct(len(replied), len(sent)),
                           won=n2['reached']['Won'], lost=lost, working=x['working']))
        table = dict(kind='companies', rows=tr)

    picked = next((x for x in cos if x['id'] == company), None)
    working=c.execute("select count(*) from agents where status='Running'").fetchone()[0]
    if has(c,'strategy_work'):
        working+=c.execute("select count(distinct w.agent) from strategy_work w join agents a on a.id=w.agent where w.state='Running' and a.status!='Running'").fetchone()[0]
    return dict(working=working,company=company, companyName=picked['name'] if picked else 'All companies', companies=cos, span=span,
                period=dict(start=t0, end=now, prevStart=p0), headline=dict(value=value, prev=prev_value, change=change(value, prev_value), diff=value - prev_value),
                cards=dict(top=top, best=dict(name=name_of.get(best[0], ''), value=best[1]['value']) if best else None,
                           deals=dict(n=len(open_deals), new=new_deals, change=new_deals - prev_new),
                           meetings=dict(n=meetings, change=change(meetings, prev_meetings)),
                           replyRate=dict(n=reply_rate, change=round(reply_rate - prev_rate, 1))),
                split=split, channels=channels, sources=sources, weekly=weekly, average=avg, trend=trend, table=table,
                funnel=[dict(stage=s, n=n['reached'][s]) for s in ui.STAGES], now=now)
