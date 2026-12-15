"""Dashboard API (redesign, 12 Dec 2026). Read-only views for the new pages, built from the database: no sample numbers.

Endpoints (op='ui', sub=...): overview, leads, lead, connections, domaincheck, booking, reports, note.
Everything that changes data goes through the existing actions (outreach approve/reject, d10 promote/dismiss, agents
controls, toggle), so every safety rule stays where it already is.
"""
import json, re, os, sys, time, places
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
CT = ZoneInfo('America/Chicago')
DAY = 86400
BOOKED = "('Customer chose','Confirmed','Done','Held','Booked')"
STAGES = ['Discovered', 'Qualified', 'Drafted', 'Approved', 'Sent', 'Replied', 'Meeting', 'Proposal', 'Won']
INTENT = {'Interested': 'Interested', 'Meeting': 'Interested', 'Reschedule': 'Interested', 'Pricing': 'Interested', 'Proposal': 'Interested', 'NDA': 'Interested',
          'Contract': 'Interested', 'Referral': 'Info', 'Send info': 'Info', 'Question': 'Info', 'Later': 'Not now', 'Not interested': 'Not now', 'Away': 'Not now',
          'Cancel': 'Not now', 'Unsubscribe': 'Unsubscribe', 'Declined': 'Not now', 'Other': 'Info'}

def setup(c):
    c.executescript("""
    create table if not exists prospect_notes(id integer primary key,domain text,note text,created integer);
    create index if not exists prospect_notes_domain on prospect_notes(domain);
    """)
def setting(c, k, default=''):
    r = c.execute('select v from settings where k=?', (k,)).fetchone()
    return r[0] if r and r[0] is not None else default
def day0(ts):
    return int(datetime.fromtimestamp(ts, CT).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())
def days(now, n):
    """Start of each of the last n days (Central time), oldest first, today last."""
    t = datetime.fromtimestamp(day0(now), CT)
    return [int((t - timedelta(days=k)).timestamp()) for k in range(n - 1, -1, -1)]
def per_day(c, sql, starts, *args):
    """Counts per day for a query returning one timestamp per row."""
    out = [0] * len(starts); lo = starts[0]; hi = starts[-1] + DAY + 3601
    for (ts,) in c.execute(sql, (lo, hi) + args):
        if not ts: continue
        k = day0(ts)
        if k in starts: out[starts.index(k)] += 1
    return out
def label_intent(action9, intent):
    a = (action9 or '').split(' · ')[0].strip()
    return INTENT.get(a) or INTENT.get(intent or '') or (a or intent or 'Not analyzed')

# ---------- the unified lead list (prospects + leads added by hand) ----------
def lead_rows(c):
    """One row per company: discovered prospects, plus leads that did not come from discovery. Stage = furthest step reached."""
    th = int(setting(c, 'd10_promote', '70') or 70)
    mail = {}
    for m in c.execute('select lid,state,sent,created,approved from mail'):
        x = mail.setdefault(m['lid'], dict(sent=0, approved=0, last=0))
        if m['state'] == 'Accepted': x['sent'] = max(x['sent'], m['sent'] or 1)
        if m['approved'] or m['state'] in ('Queued', 'Accepted'): x['approved'] = 1
        x['last'] = max(x['last'], m['sent'] or m['created'] or 0)
    conv = {}
    for v in c.execute('select lid,received,intent,action9 from conversations order by received'):
        conv[v['lid']] = dict(ts=v['received'] or 0, label=label_intent(v['action9'], v['intent']))
    meet = {r['lid']: r['state'] for r in c.execute("select lid,state from meetings where state in " + BOOKED)}     # proposed times are not a meeting yet
    prop = {r[0] for r in c.execute('select lid from proposal_docs where lid is not null')} | {r[0] for r in c.execute('select lid from proposal_requests')}
    won = {r[0] for r in c.execute("select lid from deals where kind in ('Won','won') and lid is not null")} | {r[0] for r in c.execute("select id from leads where status='Won'")}
    drafted = {r[0] for r in c.execute('select fid from drafts6')} | {r[0] for r in c.execute("select fid from approvals")}
    approved = {r[0] for r in c.execute("select fid from approvals where state in ('Approved','Queued','Sent')")}
    lid_of = {r[0]: r[1] for r in c.execute('select id,lid from finds where lid is not null')}
    contact = {}
    for k in c.execute('select domain,email,role,name from contacts where active=1'): contact[k['domain']] = k['email'] or ('Contact form only' if k['role'] == 'Contact form only' else '')
    form_only = {r[0] for r in c.execute("select domain from contacts where role='Contact form only'")}
    notes = {r[0]: r[1] for r in c.execute('select domain,max(created) from prospect_notes group by domain')}

    def stage(score, fid, lid):
        s = 'Discovered'
        if score >= th: s = 'Qualified'
        if fid and fid in drafted: s = 'Drafted'
        if (fid and fid in approved) or (lid and mail.get(lid, {}).get('approved')): s = 'Approved'
        if lid and mail.get(lid, {}).get('sent'): s = 'Sent'
        if lid and lid in conv: s = 'Replied'
        if lid and lid in meet: s = 'Meeting'
        if lid and lid in prop: s = 'Proposal'
        if lid and lid in won: s = 'Won'
        return s
    out = []; seen = set()
    for p in c.execute('select * from d10_prospects'):
        lid = lid_of.get(p['fid']); seen.add(lid)
        last = max(p['updated'] or 0, p['discovered'] or 0, mail.get(lid, {}).get('last', 0), conv.get(lid, {}).get('ts', 0), notes.get(p['domain'], 0) or 0)
        out.append(dict(key='p' + str(p['id']), kind='prospect', company=p['company'] or p['domain'], domain=p['domain'], industry=p['segment'] or p['industry'] or '',
                        city=places.group(p['city'], p['state'] or ''), precise=places.clean(p['city'], p['state'] or ''), state=p['state'] or '', score=p['score'] or 0, contact=contact.get(p['domain']) or ('Contact form only' if p['domain'] in form_only else ''),
                        stage=stage(p['score'] or 0, p['fid'], lid), status=p['status'] or '', last=last, discovered=p['discovered'] or 0,
                        reply=conv[lid]['label'] if lid in conv else ('No reply yet' if lid and mail.get(lid, {}).get('sent') else 'Not contacted'), lid=lid or 0))
    for l in c.execute('select * from leads'):
        if l['id'] in seen: continue
        lid = l['id']; m = mail.get(lid, {})
        out.append(dict(key='l' + str(lid), kind='lead', company=l['company'] or l['email'], domain=(l['email'] or '').split('@')[-1], industry=l['channel'] or '', city='', state='',
                        score=None, contact=l['email'] or '', stage=stage(th, None, lid) if (m or lid in conv) else 'Discovered', status=l['status'] or '',
                        last=max(l['created'] or 0, m.get('last', 0), conv.get(lid, {}).get('ts', 0)), discovered=l['created'] or 0,
                        reply=conv[lid]['label'] if lid in conv else ('No reply yet' if m.get('sent') else 'Not contacted'), lid=lid))
    return out
SORTS = {'company', 'industry', 'state', 'score', 'stage', 'last', 'reply', 'contact', 'city'}
def leads(c, d):
    rows = lead_rows(c)
    q = str(d.get('q', '')).lower().strip(); stage = d.get('stage', ''); state = str(d.get('state', '')).upper(); ind = d.get('industry', ''); reply = d.get('reply', '')
    if q: rows = [r for r in rows if q in ' '.join(str(r[k]) for k in ('company', 'domain', 'industry', 'city', 'state', 'contact')).lower()]
    if stage: rows = [r for r in rows if r['stage'] == stage]
    if state: rows = [r for r in rows if r['state'] == state]
    if ind: rows = [r for r in rows if r['industry'] == ind]
    if reply: rows = [r for r in rows if r['reply'] == reply]
    if not d.get('dismissed'): rows = [r for r in rows if r['status'] != 'Dismissed']
    key = d.get('sort') if d.get('sort') in SORTS else 'last'; rev = d.get('dir', 'desc') != 'asc'
    if key == 'stage': rows.sort(key=lambda r: STAGES.index(r['stage']), reverse=rev)
    else:
        has = [r for r in rows if r[key] not in (None, '')]; rows = sorted(has, key=lambda r: r[key].lower() if isinstance(r[key], str) else r[key], reverse=rev) + [r for r in rows if r[key] in (None, '')]
    size = max(5, min(100, int(d.get('size', 25) or 25))); total = len(rows); pages = max(1, -(-total // size)); page = max(1, min(pages, int(d.get('page', 1) or 1)))
    all_rows = lead_rows(c)
    return dict(rows=rows[(page - 1) * size: page * size], total=total, page=page, pages=pages, size=size, sort=key, dir='desc' if rev else 'asc',
                industries=sorted({r['industry'] for r in all_rows if r['industry']}), states=sorted({r['state'] for r in all_rows if r['state']}), stages=STAGES)

# ---------- the one shared definition of every dashboard number (owner 13 Dec) ----------
KPI_STAGE = dict(found='Discovered', qualified='Qualified', sent='Sent', replies='Replied', meetings='Meeting', wins='Won')
def numbers(c, now, rows=None):
    """Counts companies (not emails), dismissed leads excluded, from lead_rows. A company 'reached' a step if its furthest step is
    that step or a later one. KPIs, the pipeline chart and Omni Office all read these numbers, so they always agree."""
    rows = lead_rows(c) if rows is None else rows
    live = [r for r in rows if r['status'] != 'Dismissed']
    at = {s: 0 for s in STAGES}
    for r in live: at[r['stage']] += 1
    reached = {s: sum(at[t] for t in STAGES[i:]) for i, s in enumerate(STAGES)}
    lids = {r['lid'] for r in live if r['lid']}
    first = dict(
        Sent={k: v for k, v in c.execute("select lid,min(sent) from mail where state='Accepted' group by lid") if k in lids},
        Replied={k: v for k, v in c.execute('select lid,min(received) from conversations group by lid') if k in lids},
        Meeting={k: v for k, v in c.execute('select lid,min(coalesce(updated,created)) from meetings where state in ' + BOOKED + ' group by lid') if k in lids},
        Won={k: v for k, v in c.execute("select lid,min(ts) from deals where kind in ('Won','won') and lid is not null group by lid") if k in lids})
    def when(r, stage):
        """When this company reached the step (for 'new this week' and 'today')."""
        if STAGES.index(r['stage']) < STAGES.index(stage): return None
        if stage in ('Discovered', 'Qualified'): return r['discovered'] or 0
        return first.get(stage, {}).get(r['lid']) or 0
    return dict(rows=live, at=at, reached=reached, when=when)
def counted_since(n, stage, t0, t1=None):
    return sum(1 for r in n['rows'] if (w := n['when'](r, stage)) and w >= t0 and (t1 is None or w < t1))

# ---------- overview ----------
def kpis(c, now, n=None):
    th = int(setting(c, 'd10_promote', '70') or 70)
    st = days(now, 14)
    n = n or numbers(c, now)
    series = {k: [counted_since(n, KPI_STAGE[k], s, s + DAY) for s in st] for k in ('found', 'qualified', 'sent', 'replies', 'meetings')}
    totals = {k: n['reached'][KPI_STAGE[k]] for k in series}
    out = []
    for k, label in (('found', 'Leads found'), ('qualified', f'Qualified ({th}+)'), ('sent', 'Companies emailed'), ('replies', 'Companies replied'), ('meetings', 'Meetings booked')):
        cur, prev = sum(series[k][7:]), sum(series[k][:7])
        out.append(dict(key=k, label=label, total=totals[k], week=cur, prev=prev, change=None if prev == 0 else round((cur - prev) * 100 / prev),
                        spark=series[k][7:], days=st[7:]))
    return out
def needs_action(c, now):
    items = []
    for r in c.execute("select a.id,a.subject,a.created,a.fid,p.company from approvals a left join d10_prospects p on p.fid=a.fid where a.state='Waiting' order by a.id desc limit 6"):
        items.append(dict(kind='Draft to approve', title=r['company'] or r['subject'], ts=r['created'], key=None, approval=r['id'], fid=r['fid']))
    for r in c.execute("select id,kind,reason,company,created from escalations where state='Open' order by id desc limit 8"):
        items.append(dict(kind='Escalation · ' + r['kind'], title=(r['company'] or '') + ' · ' + (r['reason'] or '')[:120], ts=r['created'], escalation=r['id']))
    if c.execute("select 1 from sqlite_master where name='agent_escalations'").fetchone():      # owner 13 Dec: agent questions for the owner
        for r in c.execute("select id,agent,kind,what,forwarded from agent_escalations where status='Forwarded' order by id desc limit 8"):
            items.append(dict(kind=f"Agent {r['agent']} asks · {r['kind']}", title=r['what'][:140], ts=r['forwarded'], question=r['id'], agent=r['agent']))
    for r in c.execute("select m.id,m.starts,m.company,l.company lc from meetings m left join leads l on l.id=m.lid where m.state='Customer chose' order by m.starts limit 5"):
        items.append(dict(kind='Meeting to confirm', title=(r['company'] or r['lc'] or '') + ' · ' + datetime.fromtimestamp(r['starts'] or now, CT).strftime('%a %b %d %I:%M %p CT'), ts=r['starts'], meeting=r['id']))
    failed = c.execute("select count(*) from tasks where state='Failed' and created>?", (now - DAY,)).fetchone()[0]
    if failed: items.append(dict(kind='Failed tasks', title=f'{failed} failed in the last 24 hours · retry from the Agents page', ts=now, failed=failed))
    drafts = c.execute("select count(*) from proposal_docs where state='Draft'").fetchone()[0]
    if drafts: items.append(dict(kind='Proposal drafts', title=f'{drafts} proposal draft(s) waiting for your review', ts=now))
    return dict(items=items, counts=dict(approvals=c.execute("select count(*) from approvals where state='Waiting'").fetchone()[0],
                                         escalations=c.execute("select count(*) from escalations where state='Open'").fetchone()[0] + (c.execute("select count(*) from agent_escalations where status='Forwarded'").fetchone()[0] if c.execute("select 1 from sqlite_master where name='agent_escalations'").fetchone() else 0),
                                         meetings=c.execute("select count(*) from meetings where state='Customer chose'").fetchone()[0], failed=failed, proposals=drafts))
def status(a, c):
    import agents
    return dict(sending=bool(a.enabled), discovery=setting(c, 'd10_on') == '1', autonomous=setting(c, 'out_auto') == '1', mailHeld=agents.mail_held(c),
                agentsPaused=agents.paused(c), account=a.account or '', owner=setting(c, 'name') or 'Account Owner', company='OmniDesk')
def overview(a, c, span=30):
    now = a.now()
    rows = lead_rows(c)
    n = numbers(c, now, rows)
    opps = sorted((r for r in n['rows'] if (r['score'] or 0) >= 60), key=lambda r: (r['discovered'] or 0, r['score'] or 0), reverse=True)[:8]
    opportunities = [dict(key=r['key'], company=r['company'], city=r['city'], state=r['state'], score=r['score'], stage=r['stage'], contact=r['contact'],
                          discovered=r['discovered']) for r in opps]
    span = int(span) if str(span) in ('7', '30', '90') else 30      # owner 13 Dec: date-range pill (7, 30 or 90 days)
    st = days(now, span)
    activity = dict(days=st, sent=per_day(c, "select sent from mail where sent>=? and sent<? and state='Accepted'", st),
                    replies=per_day(c, 'select received from conversations where received>=? and received<?', st),
                    meetings=per_day(c, "select coalesce(updated,created) from meetings where coalesce(updated,created)>=? and coalesce(updated,created)<? and state in " + BOOKED, st))
    states = {}
    for r in rows:
        if r['state'] and r['status'] != 'Dismissed': states[r['state']] = states.get(r['state'], 0) + 1
    replies = [dict(id=v['id'], lid=v['lid'], company=v['company'] or v['email'] or '', subject=v['subject'] or '', excerpt=(v['body'] or '')[:160], ts=v['received'],
                    intent=label_intent(v['action9'], v['intent']))
               for v in c.execute('select v.*,l.company,l.email from conversations v left join leads l on l.id=v.lid order by v.received desc,v.id desc limit 6')]
    alerts = [dict(ts=e['ts'], msg=e['msg'][:200]) for e in c.execute("select ts,msg from events where level='Alert' and ts>? order by id desc limit 12", (now - DAY,))]
    return dict(range=span, kpis=kpis(c, now, n), pipeline=[dict(stage=s, n=n['reached'][s], now=n['at'][s]) for s in STAGES], opportunities=opportunities, activity=activity, states=states, replies=replies,
                action=needs_action(c, now), status=status(a, c), alerts=alerts, now=now)

# ---------- lead detail ----------
def score_parts(c, p):
    """The Agent 04 score, part by part, with the same rules as discovery.score."""
    import discovery as dv
    sig = [s for s in json.loads(p['signals'] or '[]') if s.get('key') != 'No chat or AI assistant']
    r = c.execute('select facts from company_reports where domain=?', (p['domain'],)).fetchone()
    facts = json.loads(r['facts'] or '[]') if r else []
    blob = ' '.join([p['company'] or '', p['industry'] or '', p['quote'] or ''] + [s.get('evidence', '') for s in sig] + [str(f.get('value', '')) for f in facts if f.get('field') != 'Why it could fit'])
    seg = p['segment'] if p['segment'] in dv.SEGMENTS else 'Small business'
    fit = bool(re.search(dv.SEGMENTS[seg][1], blob, re.I))
    verified = bool(c.execute('select 1 from contacts where domain=? and active=1 and verified=1', (p['domain'],)).fetchone())
    keys = {s['key'] for s in sig}; P = dv.POINTS
    intake = keys & set(dv.INTAKE_KEYS)
    extra = min(P['extra_max'], sum(dv.EXTRA.get(k, 0) for k in keys) + (4 if len(intake) > 1 else 0))
    parts = [('Industry fit (' + seg + ')', P['fit'] if fit else 0, P['fit']), ('Published email (verified contact)', P['email'] if verified else 0, P['email']),
             ('Intake step on the site (' + (', '.join(sorted(intake)) or 'none found') + ')', P['intake'] if intake else 0, P['intake']),
             ('Quote from their own site', P['quote'] if p['quote'] else 0, P['quote']), ('Phone number', P['phone'] if json.loads(p['phones'] or '[]') else 0, P['phone']),
             ('Location', P['location'] if p['state'] else 0, P['location']), ('Named people', P['people'] if json.loads(p['people'] or '[]') else 0, P['people']),
             ('Other signals (' + (', '.join(sorted(k for k in keys if k in dv.EXTRA)) or 'none') + ')', extra, P['extra_max'])]
    total = sum(x[1] for x in parts); caps = []
    if not fit and total > P['no_fit_cap']: caps.append(f"No industry fit: capped at {P['no_fit_cap']}"); total = P['no_fit_cap']
    if (not p['quote'] or p['status'] == 'Needs AI check') and total > 55: caps.append('No quote from their own site (or AI check pending): capped at 55'); total = 55
    return dict(parts=[dict(label=a, points=b, max=m) for a, b, m in parts], caps=caps, total=total, saved=p['score'])
def timeline(c, p, lid):
    t = [dict(step='Discovered', ts=p['discovered'], note=(p['via'] or 'OpenStreetMap') + ' · ' + (p['source_url'] or p['website'] or ''))]
    r = c.execute('select created,model,confidence from company_reports where domain=?', (p['domain'],)).fetchone()
    if r: t.append(dict(step='Researched', ts=r['created'], note=f"Agent 02 · {r['model'] or ''} · confidence {r['confidence'] or '—'}"))
    t.append(dict(step='Scored', ts=p['updated'], note=f"{p['score']} · {p['tier']} · {p['status']}"))
    if p['fid']:
        w = c.execute('select state,updated from work7 where fid=?', (p['fid'],)).fetchone()
        if c.execute('select 1 from drafts6 where fid=?', (p['fid'],)).fetchone(): t.append(dict(step='Drafted', ts=w['updated'] if w else None, note='Agent 06 · ' + (w['state'] if w else '')))
        rv = c.execute('select result from reviews8 where fid=?', (p['fid'],)).fetchone()
        if rv: t.append(dict(step='Reviewed', ts=w['updated'] if w else None, note='Passed review' if rv[0] == '[]' else 'Review notes: ' + rv[0][:160]))
        for ap in c.execute('select state,created,decided,note from approvals where fid=? order by id', (p['fid'],)):
            t.append(dict(step='Approval ' + ap['state'].lower(), ts=ap['decided'] or ap['created'], note=ap['note'] or ''))
    if lid:
        for m in c.execute('select state,created,sent,subject,approved from mail where lid=? order by id', (lid,)):
            if m['state'] == 'Accepted': t.append(dict(step='Sent', ts=m['sent'], note=m['subject'] + ' · approved by ' + (m['approved'] or 'owner (before approvals existed)')))
            else: t.append(dict(step='Mail ' + m['state'].lower(), ts=m['created'], note=m['subject']))
        for v in c.execute('select received,intent,action9 from conversations where lid=? order by received', (lid,)):
            t.append(dict(step='Replied', ts=v['received'], note=label_intent(v['action9'], v['intent']) + ' · ' + (v['action9'] or '')))
        for m in c.execute('select state,starts,created from meetings where lid=? order by id', (lid,)):
            t.append(dict(step='Meeting ' + m['state'].lower(), ts=m['created'], note=datetime.fromtimestamp(m['starts'], CT).strftime('%a %b %d %I:%M %p CT') if m['starts'] else ''))
        for d in c.execute('select title,version,state,created from proposal_docs where lid=? order by id', (lid,)):
            t.append(dict(step='Proposal', ts=d['created'], note=f"{d['title']} v{d['version']} · {d['state']}"))
    return t
def lead(a, c, key):
    a.require(re.fullmatch(r'[pl]\d+', str(key or '')), 'Unknown lead')
    i = int(key[1:])
    if key[0] == 'l':
        l = c.execute('select * from leads where id=?', (i,)).fetchone(); a.require(l, 'Unknown lead')
        return dict(key=key, kind='lead', company=l['company'], lead=dict(l), contacts=[dict(email=l['email'], name=l['person'], role='Added by hand', active=1)],
                    facts=[dict(field='Need', value=l['need'], source='')], assumptions=[], score=None, draft=None, approval=None,
                    timeline=[dict(step='Added', ts=l['created'], note=l['source'] or '')] + timeline_lead(c, i), notes=notes(c, (l['email'] or '').split('@')[-1]), lid=i, threads=threads(c, i))
    p = c.execute('select * from d10_prospects where id=?', (i,)).fetchone(); a.require(p, 'Unknown lead')
    lid = (c.execute('select lid from finds where id=?', (p['fid'],)).fetchone() or [None])[0] if p['fid'] else None
    r = c.execute('select * from company_reports where domain=?', (p['domain'],)).fetchone()
    draft = c.execute('select body from drafts6 where fid=?', (p['fid'],)).fetchone() if p['fid'] else None
    ap = c.execute('select * from approvals where fid=? order by id desc limit 1', (p['fid'],)).fetchone() if p['fid'] else None
    return dict(key=key, kind='prospect', company=p['company'], prospect={k: p[k] for k in p.keys() if k not in ('signals',)},
                signals=json.loads(p['signals'] or '[]'), facts=json.loads(r['facts'] or '[]') if r else [], assumptions=json.loads(r['assumptions'] or '[]') if r else [],
                contacts=[dict(x) for x in c.execute('select name,title,email,phone,role,rank,source_url,verified,active from contacts where domain=? order by active desc,rank', (p['domain'],))],
                score=score_parts(c, p), draft=draft['body'] if draft else None, approval=dict(ap) if ap else None, timeline=timeline(c, p, lid),
                notes=notes(c, p['domain']), lid=lid or 0, threads=threads(c, lid) if lid else [])
def timeline_lead(c, lid):
    fake = dict(discovered=None, via='', source_url='', website='', domain='', score='', tier='', status='', updated=None, fid=None)
    return [x for x in timeline(c, fake, lid) if x['step'] not in ('Discovered', 'Scored')]
def threads(c, lid):
    return [dict(id=v['id'], received=v['received'], subject=v['subject'], intent=label_intent(v['action9'], v['intent']), booking=v['booking'] or '')
            for v in c.execute('select * from conversations where lid=? order by received desc', (lid,))]
def notes(c, domain):
    return [dict(x) for x in c.execute('select id,note,created from prospect_notes where domain=? order by id desc', (domain,))]

# ---------- connections ----------
CONSUMER = {'gmail.com', 'googlemail.com'}
def domain_check(domain, txt=None):
    """SPF, DKIM (selector google) and DMARC for a Google Workspace sending domain. Network: three DNS TXT lookups."""
    import extras
    txt = txt or extras.txt
    domain = str(domain or '').lower().strip()
    if not re.fullmatch(r'[a-z0-9-]+(\.[a-z0-9-]+)+', domain): raise ValueError('Enter the sending domain, e.g. omnipro.net')
    out = dict(domain=domain, ts=int(time.time()))
    if domain in CONSUMER:
        out.update(spf=dict(ok=True, detail='Gmail address: Google signs and authorizes it'), dkim=dict(ok=True, detail='Gmail address: Google signs it'),
                   dmarc=dict(ok=True, detail='Gmail address: Google publishes DMARC'), ok=True, note='A Google Workspace address on your own domain is better for outreach.')
        return out
    def look(name):
        try: return txt(name), ''
        except Exception as e: return [], type(e).__name__ + ' ' + str(e)[:80]
    spf, e1 = look(domain); spf = [r for r in spf if r.lower().startswith('v=spf1')]
    out['spf'] = dict(ok=bool(spf) and any('_spf.google.com' in r for r in spf) and len(spf) == 1,
                      detail=(spf[0] if len(spf) == 1 else f'{len(spf)} SPF records (must be exactly one)' if spf else 'No SPF record' + (' · ' + e1 if e1 else '')) +
                      ('' if not spf or any('_spf.google.com' in r for r in spf) else ' · does not include _spf.google.com'))
    dk, e2 = look('google._domainkey.' + domain)
    out['dkim'] = dict(ok=any('v=dkim1' in r.lower().replace(' ', '') or 'p=' in r for r in dk), detail='google._domainkey published' if dk else 'No DKIM record for selector "google"' + (' · ' + e2 if e2 else ''))
    dm, e3 = look('_dmarc.' + domain); dm = [r for r in dm if r.lower().startswith('v=dmarc1')]
    pol = re.search(r'(?i)\bp=(\w+)', dm[0]).group(1).lower() if dm and re.search(r'(?i)\bp=(\w+)', dm[0]) else ''
    out['dmarc'] = dict(ok=bool(dm), detail=(dm[0][:120] if dm else 'No DMARC record' + (' · ' + e3 if e3 else '')), policy=pol)
    if not out['spf']['ok']:   # owner fix 13 Dec: the exact record to publish (one SPF record, existing senders kept)
        keep = [t for t in (spf[0].split()[1:] if len(spf) == 1 else []) if t.startswith(('include:', 'ip4:', 'ip6:', 'a', 'mx')) and t != 'include:_spf.google.com']
        out['spf']['fix'] = f'TXT @ ({domain}): ' + ' '.join(['v=spf1', 'include:_spf.google.com'] + keep + ['~all']) + (' (replace the existing SPF record; keep only one)' if spf else '')
    if not out['dkim']['ok']:
        out['dkim']['fix'] = ('Google Admin console → Apps → Google Workspace → Gmail → Authenticate email → choose ' + domain +
                              ' → Generate new record (2048-bit, prefix "google") → add the TXT record it shows at google._domainkey.' + domain +
                              ' → wait until DNS shows it (up to 48 h) → Start authentication')
    out['ok'] = out['spf']['ok'] and out['dkim']['ok'] and out['dmarc']['ok']
    return out
def domain_ok(c, account, now=None):
    """Sending may be switched on only with a passing check of the account's domain from the last 24 hours."""
    now = now or int(time.time())
    dom = (account or '').split('@')[-1].lower()
    if not dom: return False, 'Connect Gmail first'
    try: r = json.loads(setting(c, 'domain_check', '{}') or '{}')
    except ValueError: r = {}
    if r.get('domain') != dom: return False, f'Run the domain check for {dom} on the Connections page first'
    if now - int(r.get('ts', 0)) > DAY: return False, f'The domain check for {dom} is older than 24 hours. Run it again on the Connections page'
    if not r.get('ok'): return False, 'Domain check failed: ' + ', '.join(k.upper() for k in ('spf', 'dkim', 'dmarc') if not r.get(k, {}).get('ok')) + ' · fix DNS, then check again'
    return True, ''
def backups(a):
    found = []
    for folder in (Path(a.HOME), Path(a.HOME).parent / 'Backups'):
        try:
            for f in folder.glob('*.sqlite'):
                if f.name != 'desk.sqlite': found.append((f.stat().st_mtime, str(f), f.stat().st_size))
        except OSError: pass
    found.sort(reverse=True)
    return [dict(ts=int(t), path=p, size=s) for t, p, s in found[:3]]
def connections(a, c):
    import models, extras, marketing, gateway
    now = a.now(); cards = []
    def card(key, name, state, detail, action='', extra=None):
        cards.append(dict(key=key, name=name, state=state, detail=detail, action=action, **(extra or {})))
    gmail_err = c.execute("select ts,msg from events where level='Error' and msg like 'connect •%' order by id desc limit 1").fetchone()
    if a.account and now - (a.scan or 0) < 600: card('gmail', 'Google Workspace mail (SMTP / IMAP)', 'Connected', f'{a.account} · last inbox check {int(now - a.scan)} s ago', 'connect')
    elif a.account: card('gmail', 'Google Workspace mail (SMTP / IMAP)', 'Error', f'{a.account} · inbox not checked for {int((now - (a.scan or now)) / 60)} min', 'connect')
    else: card('gmail', 'Google Workspace mail (SMTP / IMAP)', 'Error' if gmail_err and now - gmail_err['ts'] < 3600 else 'Needs setup',
               (gmail_err['msg'][:140] if gmail_err and now - gmail_err['ts'] < 3600 else 'Not connected. Credentials stay in memory, so connect again after each restart.'), 'connect')
    try: chk = json.loads(setting(c, 'domain_check', '{}') or '{}')
    except ValueError: chk = {}
    dom = (a.account or '').split('@')[-1] or chk.get('domain', '')
    if chk.get('domain') and chk.get('domain') == dom:
        card('dns', 'SPF · DKIM · DMARC', 'Connected' if chk.get('ok') else 'Error',
             f"{chk['domain']} · checked {int((now - chk['ts']) / 60)} min ago" + ('' if now - chk['ts'] < DAY else ' (older than 24 h: check again)'), 'domaincheck', dict(check=chk))
    else: card('dns', 'SPF · DKIM · DMARC', 'Needs setup', 'Not checked yet' + (f' for {dom}' if dom else ' · connect Gmail or enter the domain'), 'domaincheck', dict(domain=dom))
    card('calendar', 'Google Calendar', 'Connected' if a.calendar_ok() else 'Needs setup',
         'Connected for ' + a.account if a.calendar_ok() else 'Not connected. Run CalendarSetup.cmd once, then Authorize from the Reply desk.', 'calendar')
    url = setting(c, 'booking_url')
    card('booking', 'Booking page link', 'Connected' if url else 'Needs setup', url or 'Add the link people can use to book a time with you', 'booking', dict(url=url))
    try: inst = models.installed(); loaded = {m['name'] for m in (models.loaded() or [])}; err = ''
    except Exception as e: inst, loaded, err = set(), set(), type(e).__name__
    mods = []
    for name, use in (('qwen3.5:4b', 'Agents 04, 07, 10'), ('qwen3.5:9b', 'Agent 09 replies, most agents, 11/18 fallback'), ('qwen3-embedding:0.6b', 'Memory search'), ('qwen3.6:27b', 'Agents 11 and 18 proposals · 600 s only when GPU queue is idle, then 9B')):
        mods.append(dict(name=name, use=use, state='Loaded' if name in loaded else 'Installed' if name in inst else 'Not installed'))
    card('ollama', 'Ollama (local AI)', 'Error' if err else 'Connected' if {'qwen3.5:4b', 'qwen3.5:9b'} <= set(inst) else 'Needs setup',
         ('Ollama not reachable · ' + err) if err else f'{len(inst)} models installed · {len(loaded)} loaded', '', dict(models=mods))
    last = c.execute("select state,result,finished from tasks where agent='01' and kind='map' and state in ('Done','Failed') order by id desc limit 1").fetchone()
    wait = int(setting(c, 'd10_osm_wait', '0') or 0)
    card('osm', 'OpenStreetMap (Overpass)', 'Connected' if last and last['state'] == 'Done' else 'Error' if last else 'Needs setup',
         (f"Last map search {int((now - (last['finished'] or now)) / 60)} min ago · {(last['result'] or '')[:80]}" if last else 'No map search yet') +
         (f' · next allowed in {int((wait - now) / 60) + 1} min' if wait > now else ''), '')
    st = extras.status(); venv = sys.prefix != sys.base_prefix
    have = sum(1 for v in st.values() if v)
    card('venv', 'Python packages (venv)', 'Connected' if venv and have == len(st) else 'Needs setup',
         f"{sys.prefix if venv else 'System Python (venv not used)'} · {have} of {len(st)} optional packages", '', dict(packages=st))
    try:
        import computer_use
        browser = computer_use._browser_executable()
        worker = 'Connected' if computer_use.worker_thread and computer_use.worker_thread.is_alive() else 'Standby'
    except Exception: browser, worker = '', 'Needs setup'
    card('playwright', 'Company-isolated browser automation', 'Connected' if st.get('playwright') and browser else 'Needs setup',
         (f'{Path(browser).name} · Playwright installed · worker {worker}' if browser else ('System Chrome or Edge not found' if st.get('playwright') else 'Playwright package missing')), '')
    social=[]
    for r in c.execute('select co.id,co.name,co.status,cp.platform,cp.enabled from companies co left join company_platforms cp on cp.company_id=co.id order by co.id,cp.platform'):
        p=r['platform'] or ''
        if p: social.append(dict(company_id=r['id'],company=r['name'],company_status=r['status'],platform=p,name=marketing.PLATFORM_NAMES.get(p,p),enabled=bool(r['enabled']),api_connected=p in gateway.CONNECTORS,
                                 connector_state='Read-only site audit' if p=='seo' else 'API ready' if p in gateway.CONNECTORS else 'No API connection'))
    enabled=[x for x in social if x['enabled'] and x['platform']!='seo']
    api_ready=bool(enabled) and all(x['api_connected'] for x in enabled)
    card('social', 'Social platform APIs and inbox access', 'Connected' if api_ready else 'Needs setup',
         ('Official API connectors registered for every enabled company platform.' if api_ready else
          ('No social platforms are enabled.' if not enabled else 'Company platform preferences are enabled, but no official publishing, comments or direct-message API connectors are registered. Account list and platform authorization are still required.')),
         '', dict(platforms=social))
    b = backups(a); db = Path(a.HOME) / 'desk.sqlite'
    card('data', 'Data folder and backups', 'Connected' if b and now - b[0]['ts'] < 7 * DAY else 'Needs setup',
         f"{db} · {round(db.stat().st_size / 1048576, 1) if db.exists() else 0} MB · last backup " + (datetime.fromtimestamp(b[0]['ts'], CT).strftime('%b %d %I:%M %p') if b else 'none'),
         'backup', dict(backups=b))
    return dict(cards=cards, now=now)

# ---------- reports ----------
def reports(a, c):
    rows = [dict(id=r['id'], period=r['period'], start=r['start'], end=r['end'], created=r['created'], data=json.loads(r['data'] or '{}'))
            for r in c.execute('select * from reports12 order by start desc,id desc limit 90')]
    now = a.now(); st = days(now, 90)
    series = dict(days=st, found=per_day(c, 'select discovered from d10_prospects where discovered>=? and discovered<?', st),
                  qualified=per_day(c, 'select discovered from d10_prospects where discovered>=? and discovered<? and score>=?', st, int(setting(c, 'd10_promote', '70') or 70)),
                  sent=per_day(c, "select sent from mail where sent>=? and sent<? and state='Accepted'", st),
                  replies=per_day(c, 'select received from conversations where received>=? and received<?', st),
                  meetings=per_day(c, "select coalesce(updated,created) from meetings where coalesce(updated,created)>=? and coalesce(updated,created)<? and state in " + BOOKED, st))
    import chief
    try: backlog = chief.backlog_eta(c, now)
    except Exception: backlog = None
    return dict(reports=rows, series=series, cities=cities(c), backlog=backlog)

def cities(c, n=20):
    """Leads by city for reports: 'City, ST', New York City neighborhoods grouped under their borough (precise places listed)."""
    out = {}
    for r in c.execute("select city,state from d10_prospects where status!='Dismissed' and coalesce(city,'')!=''"):
        k = places.label(r['city'], r['state'] or '')
        e = out.setdefault(k, dict(place=k, n=0, places={}))
        e['n'] += 1
        p = places.clean(r['city'], r['state'] or '')
        if places.group(r['city'], r['state'] or '') != p: e['places'][p] = e['places'].get(p, 0) + 1
    rows = sorted(out.values(), key=lambda e: (-e['n'], e['place']))[:n]
    for e in rows: e['places'] = sorted(({'place': k, 'n': v} for k, v in e['places'].items()), key=lambda x: -x['n'])
    return rows

def action(a, d):
    sub = d.get('sub', 'overview')
    if sub == 'domaincheck':
        dom = str(d.get('domain') or (a.account or '').split('@')[-1])
        r = domain_check(dom)                                                         # network outside the lock
        with a.lock, a.db() as c:
            c.execute("insert or replace into settings values('domain_check',?)", (json.dumps(r),))
            a.log(c, f"Domain check {r['domain']}: " + ('passed' if r['ok'] else 'failed · ' + ', '.join(k.upper() for k in ('spf', 'dkim', 'dmarc') if not r[k]['ok'])), 0, 'Info' if r['ok'] else 'Alert')
        return r
    with a.lock, a.db() as c:
        if sub == 'home':
            import home
            return home.dashboard(a,c,d.get('company',0),d.get('range',14))
        if sub == 'overview': return overview(a, c, d.get('range', 30))
        if sub == 'leads': return leads(c, d)
        if sub == 'lead': return lead(a, c, d.get('key'))
        if sub == 'connections': return connections(a, c)
        if sub == 'reports': return reports(a, c)
        if sub == 'note':
            r = lead(a, c, d.get('key')); text = a.clean(d, 'note', 2000); a.require(text, 'Write a note')
            dom = r['prospect']['domain'] if r['kind'] == 'prospect' else (r['lead']['email'] or '').split('@')[-1]
            c.execute('insert into prospect_notes(domain,note,created) values(?,?,?)', (dom, text, a.now())); return True
        if sub == 'booking':
            u = a.clean(d, 'url', 300)
            a.require(not u or re.fullmatch(r'https://[^\s<>"]+', u), 'Use an https:// link')
            c.execute("insert or replace into settings values('booking_url',?)", (u,)); return True
        if sub == 'proof':      # owner 13 Dec: Settings -> Verified proof statement (empty = no proof line in any email)
            if 'text' in d:
                t = ' '.join(str(d.get('text') or '').split())
                a.require(len(t) <= 240, 'Keep the proof statement under 240 characters')
                a.require(not re.search(r'https?://|www\.', t), 'No links in the proof statement')
                c.execute("insert or replace into settings values('proof_statement',?)", (t,))
                a.log(c, 'Settings • verified proof statement ' + ('saved: ' + t if t else 'cleared (no proof line)'))
            r = c.execute("select v from settings where k='proof_statement'").fetchone()
            return dict(text=r[0] if r else '')
    raise ValueError('Unknown dashboard request')
