"""Phase 4 · Agent 12 Performance Analyst: the spec's metrics from the database, daily/weekly/monthly reports, decline
detection and rule-based recommendations. Python only (no model): numbers are counted, never estimated.
A/B testing uses intelligence.choose (an approach wins only after 10+ accepted sends per arm, else it keeps exploring).
"""
import json, time, statistics
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
CT = ZoneInfo('America/Chicago')
POSITIVE = ('Interested', 'Meeting', 'Send info', 'Proposal', 'Pricing', 'Question', 'Referral')

def setup(c):
    c.execute('create table if not exists reports12(id integer primary key,period text,start integer,end integer,data text,created integer,unique(period,start))')
def pct(a, b): return round(100.0 * a / b, 1) if b else None
def metrics(c, start, end):
    q = lambda sql, *p: c.execute(sql, p).fetchone()[0] or 0
    found = q('select count(*) from d10_candidates where added>=? and added<?', start, end)
    checked = q("select count(*) from d10_candidates where checked>=? and checked<? and state!='New'", start, end)
    qualified = q("select count(*) from d10_prospects where discovered>=? and discovered<? and score>=50", start, end)
    sent = q("select count(*) from mail where state='Accepted' and sent>=? and sent<?", start, end)
    first = q("select count(*) from mail where state='Accepted' and sent>=? and sent<? and coalesce(step,0)=0", start, end)
    # rates count companies (leads), not messages: two replies from one company are one positive response
    contacted = q("select count(distinct lid) from mail where state='Accepted' and sent>=? and sent<?", start, end)
    replies = q("select count(distinct lid) from conversations where received>=? and received<? and intent not in ('Away')", start, end)
    positive = q(f"select count(distinct lid) from conversations where received>=? and received<? and ({' or '.join(['action9 like ?'] * len(POSITIVE))})", start, end, *[p + '%' for p in POSITIVE])
    meetings = q("select count(*) from meetings where state in ('Confirmed','Done') and updated>=? and updated<?", start, end)
    proposals = q("select count(distinct company) from proposal_docs where created>=? and created<?", start, end)
    approved = q("select count(*) from proposal_docs where state='Approved' and decided>=? and decided<?", start, end)
    won = c.execute("select * from deals where state='Won' and closed>=? and closed<?", (start, end)).fetchall()
    lost = q("select count(*) from deals where state='Lost' and closed>=? and closed<?", start, end)
    bounces = q("select count(*) from suppression where reason='Bounced' and ts>=? and ts<?", start, end)
    unsubs = q("select count(*) from suppression where reason='Unsubscribed' and ts>=? and ts<?", start, end)
    cycle = [(d['closed'] - d['opened']) / 86400 for d in won if d['opened']]
    by = lambda col: {r[0] or 'Unknown': round(r[1], 2) for r in c.execute(f"select {col},sum(value) from deals where state='Won' and closed>=? and closed<? group by 1 order by 2 desc", (start, end))}
    return dict(found=found, checked=checked, qualified=qualified, qualificationRate=pct(qualified, checked), sent=sent, firstTouch=first, replies=replies,
        contacted=contacted, positive=positive, positiveRate=pct(positive, contacted), replyRate=pct(replies, contacted), meetings=meetings, meetingRate=pct(meetings, positive), proposals=proposals, approved=approved,
        won=len(won), lost=lost, acceptanceRate=pct(len(won), len(won) + lost), avgDeal=round(statistics.mean([d['value'] for d in won]), 2) if won else None,
        cycleDays=round(statistics.mean(cycle), 1) if cycle else None, bounces=bounces, bounceRate=pct(bounces, sent), unsubscribes=unsubs,
        revenueBySource=by('source'), revenueByIndustry=by('industry'))
def breakdown(c, start, end):
    """Where replies come from: segment and lead source (discovery via), follow-up step, objections, agents."""
    seg = [dict(r) for r in c.execute("""select coalesce(p.segment,'Other') segment,count(distinct m.id) sent,
        count(distinct v.id) replies from mail m join leads l on l.id=m.lid left join d10_prospects p on p.fid in (select id from finds where lid=l.id)
        left join conversations v on v.lid=m.lid and v.received>=m.sent where m.state='Accepted' and m.sent>=? and m.sent<? group by 1 order by 2 desc""", (start, end))]
    src = [dict(r) for r in c.execute("""select coalesce(substr(p.via,1,40),'Manual or campaign') source,count(*) prospects,sum(p.score>=70) hot,sum(p.fid is not null) drafted
        from d10_prospects p where p.discovered>=? and p.discovered<? group by 1 order by 2 desc limit 12""", (start, end))]
    steps = [dict(r) for r in c.execute("""select coalesce(m.step,0) step,count(*) sent,sum(exists(select 1 from conversations v where v.lid=m.lid and v.received>m.sent)) replied
        from mail m where m.state='Accepted' and m.sent>=? and m.sent<? group by 1 order by 1""", (start, end))]
    objections = {}
    for (b,) in c.execute("select body from conversations where action9 like 'Not interested%' and received>=? and received<?", (start, end)):
        b = (b or '').lower()
        k = 'Price or budget' if any(w in b for w in ('price', 'budget', 'cost', 'expensive')) else 'Already have a vendor' if any(w in b for w in ('vendor', 'provider', 'agency', 'in-house', 'in house')) \
            else 'Timing' if any(w in b for w in ('timing', 'not now', 'later', 'busy')) else 'No need stated'
        objections[k] = objections.get(k, 0) + 1
    agents = [dict(r) for r in c.execute("""select agent,sum(state='Done') done,sum(state='Failed') failed,round(avg(case when finished>started then finished-started end),1) seconds
        from tasks where created>=? and created<? group by agent order by agent""", (start, end))]
    return dict(segments=seg, sources=src, followups=steps, objections=objections, agents=agents)
def recommend(m, prev, b):
    """Plain rules on counted numbers. Each recommendation says which numbers it is based on."""
    out = []
    if m['sent'] >= 20 and prev and prev['positiveRate'] and (m['positiveRate'] or 0) < prev['positiveRate'] * 0.5:
        out.append(f"Positive replies fell from {prev['positiveRate']}% to {m['positiveRate'] or 0}% (on {m['sent']} sends). Review recent subjects and openers; intelligence.choose keeps the better approach.")
    if m['bounceRate'] and m['bounceRate'] > 3: out.append(f"Bounce rate {m['bounceRate']}% is over 3%: sending auto-pauses. Check contact sources.")
    if m['checked'] >= 20 and (m['qualificationRate'] or 0) < 20: out.append(f"Only {m['qualificationRate'] or 0}% of checked sites qualified: narrow the OpenStreetMap segments or cities.")
    best = [s for s in b['segments'] if s['sent'] >= 10]
    if len(best) >= 2:
        top = max(best, key=lambda s: s['replies'] / s['sent']); out.append(f"{top['segment']} replies best ({top['replies']}/{top['sent']}). Consider more discovery there.")
    for s in b['followups']:
        if s['step'] and s['sent'] >= 10 and not s['replied']: out.append(f"Follow-up step {s['step']} has no replies in {s['sent']} sends.")
    for a in b['agents']:
        if (a['failed'] or 0) >= 5 and a['failed'] > (a['done'] or 0): out.append(f"Agent {a['agent']} failed {a['failed']} times vs {a['done']} done: check its last error.")
    return out or ['Not enough data for a recommendation yet.']
def window(period, now):
    t = datetime.fromtimestamp(now, CT).replace(hour=0, minute=0, second=0, microsecond=0)
    if period == 'daily': s = t - timedelta(days=1); e = t
    elif period == 'weekly': e = t - timedelta(days=t.weekday()); s = e - timedelta(days=7)
    else: e = t.replace(day=1); s = (e - timedelta(days=1)).replace(day=1)
    return int(s.timestamp()), int(e.timestamp())
def report(c, period, now):
    s, e = window(period, now)
    m = metrics(c, s, e); b = breakdown(c, s, e)
    ps = s - (e - s); prev = metrics(c, ps, s)
    import intelligence
    ab = intelligence.stats(c)
    choice = {t: intelligence.choose(c, t) for t in sorted({r['track'] for r in ab})}
    return dict(period=period, start=s, end=e, metrics=m, previous=prev, breakdown=b, ab=ab, choice=choice, recommendations=recommend(m, prev, b))
def tick(a):
    """Generate each report once its period has closed. Returns how many were written."""
    import agents
    if not agents.allowed(a, '12'): return 0
    n = 0; now = a.now()
    for period in ('daily', 'weekly', 'monthly'):
        s, e = window(period, now)
        with a.db() as c:
            if c.execute('select 1 from reports12 where period=? and start=?', (period, s)).fetchone(): continue
        with agents.task(a, '12', 'report', source='database', target='reports12', label=period.title() + ' report') as t:
            with a.db() as c:
                r = report(c, period, now)
                c.execute('insert or ignore into reports12(period,start,end,data,created) values(?,?,?,?,?)', (period, s, e, json.dumps(r), now))
            t.ok(f"{r['metrics']['sent']} sent · {r['metrics']['replies']} replies · {len(r['recommendations'])} notes"); n += 1
    return n
def dashboard(a, c):
    now = a.now()
    today = int(datetime.fromtimestamp(now, CT).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
    return dict(today=metrics(c, today, now + 1), last30=metrics(c, now - 30 * 86400, now + 1), breakdown=breakdown(c, now - 30 * 86400, now + 1),
                reports=[dict(id=r['id'], period=r['period'], start=r['start'], end=r['end'], data=json.loads(r['data'])) for r in c.execute('select * from reports12 order by start desc,id desc limit 9')])
def action(a, d):
    with a.db() as c:
        if d.get('sub') == 'report': return report(c, d.get('period', 'daily') if d.get('period') in ('daily', 'weekly', 'monthly') else 'daily', a.now())
        return dashboard(a, c)
