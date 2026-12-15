"""Omni Office (owner 13 Dec, item 5; isometric restyle 13 Dec): the live data feed behind the office floor.

Everything comes from the existing agents, tasks and agent_log tables, so the office never shows anything that did not happen.
  feed(a, c, since)  -> desks (status, bubble, monitor, problem note), handoff arrows since task id `since`, events (new lead,
                        team win, Agent 19 assignment), counters, problems strip, day/night, whiteboard.
  panel(a, c, agent) -> the side panel: Thinking, Doing, last 20 actions, lessons, error count, model."""
import json, re, time
from datetime import datetime, timedelta, timezone

ZONES = [   # zone, label, agents (owner 13 Dec layout, omni-office-reference.png). Memory and Mail have no fixed desks:
            # agents visit the library, and Agent 09 walks to Mail / Inbox while it reads replies.
    ('memory', 'Memory / Knowledge', []),
    ('discovery', 'Lead Discovery', ['01', '02', '03', '04']),
    ('outreach', 'Outreach', ['06', '07', '08']),
    ('pipeline', 'Pipeline', ['05', '09', '10', '17']),
    ('proposals', 'Proposals', ['11', '18']),
    ('mail', 'Mail / Inbox', []),
    ('partners', 'Partnerships & Procurement', ['13', '14', '15', '16']),
    ('analytics', 'Analytics', ['12']),
    ('lounge', 'Command Lounge', ['19']),
    ('studio', 'Marketing Studio', ['20', '21', '22', '23', '25', '26', '27', '28', '24']),   # marketing department (step 1); 25 = Chief Manager, 24 audits
]
STALL = 600            # a task running longer than 10 minutes is stalled
REPEAT = 3             # failures in the last hour that count as "repeated"
MONITOR = {            # what the monitor shows, by task kind
    'map': 'map', 'campaign': 'code', 'watch': 'code', 'qualify': 'code', 'contacts': 'code', 'gate': 'chart', 'pipeline': 'envelope',
    'subject': 'envelope', 'prepare': 'envelope', 'followup': 'envelope', 'respond': 'envelope', 'meeting': 'calendar', 'book': 'calendar',
    'report': 'chart', 'accounts': 'chart', 'supplier page': 'code', 'partner page': 'code', 'bid source': 'code', 'chat': 'chart'}
# Handoffs: when a task of this kind finishes well, the case moves to the next desk (label as the owner asked).
HANDOFF = {('01', 'map'): ('02', 'ASSIGN LEAD'), ('02', 'qualify'): ('03', 'FIND CONTACT'), ('03', 'contacts'): ('04', 'QUALIFY'),
           ('04', 'gate'): ('06', 'ASSIGN LEAD'), ('06', 'pipeline'): ('07', 'DRAFT READY'), ('07', 'prepare'): ('owner', 'NEEDS APPROVAL'),
           ('09', 'respond'): ('10', 'REPLY IN'), ('13', 'supplier page'): ('15', 'ASSIGN TASK'), ('14', 'partner page'): ('18', 'ASSIGN TASK'),
           ('16', 'bid source'): ('11', 'ASSIGN TASK')}
WHY = {   # "Thinking": what the agent checks and why, by task kind (filled with the task's own source/target)
    'map': 'Searching OpenStreetMap for businesses with a website in {src}, so Agent 02 has new companies to research.',
    'qualify': 'Reading {src} to learn what the company does and whether its site shows a step we could improve.',
    'contacts': 'Ranking the contacts published on {src} to pick one real person or inbox to write to.',
    'gate': 'Checking that {src} is a real commercial business and scoring how well it fits before anyone writes to it.',
    'pipeline': 'Writing a short sales email for {src} from what Discovery verified, then sending it to the senior review.',
    'subject': 'Writing a subject line for {src} that matches the email without promising anything.',
    'prepare': 'Putting the reviewed draft for {src} in your approval queue; nothing is sent without you.',
    'respond': 'Reading a reply and preparing a suggested answer for you to approve.',
    'report': 'Counting sent emails, replies and meetings for the daily report.',
    'accounts': 'Updating account stages from meetings and replies.',
    'supplier page': 'Looking for a supplier registration page at {src}.',
    'partner page': 'Looking for a partner program at {src}.',
    'bid source': 'Checking {src} for open state or local bids.',
    'chat': 'Answering your question from the database.',
    'marketing draft': 'Creating a {src} marketing draft and submitting it for review.',
    'campaign': 'Running a search campaign: {src}.',
    'watch': 'Checking a saved source for changes: {src}.'}

def central(now):
    """Central time without tzdata: second Sunday of March to first Sunday of November is CDT (UTC-5), else CST (UTC-6)."""
    u = datetime.fromtimestamp(now, timezone.utc)
    def nth_sunday(y, m, n):
        d = datetime(y, m, 1, tzinfo=timezone.utc); d += timedelta(days=(6 - d.weekday()) % 7); return d + timedelta(weeks=n - 1)
    start = nth_sunday(u.year, 3, 2) + timedelta(hours=8); end = nth_sunday(u.year, 11, 1) + timedelta(hours=7)
    return u + timedelta(hours=-5 if start <= u < end else -6)
def daypart(now):
    h = central(now).hour
    return 'night' if h < 6 or h >= 20 else 'dusk' if h >= 18 or h < 7 else 'day'
def day_start(now):
    t = central(now); return int(now - (t.hour * 3600 + t.minute * 60 + t.second))

def short(t, n=60):
    t = ' '.join(str(t or '').split()); return t if len(t) <= n else t[:n - 1] + '…'
NAMES = {}
def site(src):
    m = re.search(r'https?://(?:www\.)?([^/\s]+)', src or '')
    if m: return m[1]
    m = re.match(r'drafts6 #(\d+)', src or '')
    if m and int(m[1]) in NAMES: return NAMES[int(m[1])]
    return short(src, 40)
def remember_names(c):
    """Draft numbers (fid) -> company, so 'drafts6 #50' reads as the company name."""
    try:
        for fid, name in c.execute('select fid,company from d10_prospects where fid is not null'): NAMES[fid] = short(name, 34)
    except Exception: pass

def status_of(r, ctx):
    """Map one agent row to an office status: offline, paused, failing, waiting, working or idle, with a plain-English note."""
    if r['build'] == 'Not built': return 'idle', 'Not built yet'
    if not ctx['ollama']: return 'offline', 'Ollama is offline · the watchdog is starting it'
    if ctx['paused'] or r['control'] in ('Stopped', 'Paused'): return 'paused', 'Paused by you' if r['control'] in ('Stopped', 'Paused') else 'All agents paused'
    run = ctx['running'].get(r['id'])
    if run and ctx['now'] - (run['started'] or ctx['now']) > STALL:
        return 'failing', f"Stalled · {short(run['label'] or run['kind'], 40)} has run {int((ctx['now'] - run['started']) // 60)} min"
    fails = ctx['fails'].get(r['id'], 0)
    if r['status'] in ('Failed', 'Recovering') or fails >= REPEAT:
        note = r['next_action'] or short(r['last_error'], 80) or f'{fails} failures in the last hour'
        if 'OpenStreetMap' in note or 'map server' in (r['last_error'] or ''):
            import discovery     # the real waits, read from the settings discovery uses (no fixed number)
            nxt = (ctx['c'].execute("select v from settings where k='d10_osm_wait'").fetchone() or ['0'])[0]
            mins = max(0, (int(float(nxt or 0)) - ctx['now'] + 59) // 60)
            note = (f'Map servers overloaded · next map search in {mins} min' if mins else 'Map servers overloaded · next map search now') + \
                   f' · the failing industry waits {discovery.OSM_BUSY // 60} min'
        return 'failing', note
    if r['id'] in ctx['over']: return 'failing', ctx['over'][r['id']]
    if r['id'] in ctx['waiting'] or (r['next_action'] or '').startswith('Waiting for owner'):
        return 'waiting', ctx['waiting'].get(r['id']) or r['next_action']
    if run or r['status'] == 'Running': return 'working', ''
    return 'idle', ''

def context(a, c, now):
    import agents, watchdog
    running = {}
    for t in c.execute("select * from tasks where state='Running' order by id desc").fetchall():
        running.setdefault(t['agent'], dict(t, label=f"{t['kind']} · {site(t['source'])}"))
    fails = dict(c.execute("select agent,count(*) from tasks where state='Failed' and finished>? group by agent", (now - 3600,)).fetchall())
    appr = c.execute("select count(*) from approvals where state='Waiting'").fetchone()[0]
    meet = c.execute("select count(*) from meetings where state='Proposed'").fetchone()[0]
    waiting = {}
    if appr: waiting['07'] = f'{appr} drafts waiting for your approval'
    if meet: waiting['10'] = f'{meet} meeting times to confirm'
    over = {}
    cap = int((c.execute("select v from settings where k='out_cap'").fetchone() or ['10'])[0] or 10)
    sent = c.execute("select count(*) from mail where state='Accepted' and sent>=?", (day_start(now),)).fetchone()[0]
    if sent > cap: over['07'] = f'Over the daily quota: {sent} sent, limit {cap}'
    return dict(c=c, now=now, running=running, fails=fails, waiting=waiting, over=over, paused=agents.paused(c),
                ollama=watchdog.status()['online'], cap=cap, sent=sent)

def bubble(r, run, st):
    if st == 'offline': return 'zzz'
    if st == 'paused': return 'PAUSED'
    if run:
        if run['kind'] in ('qualify', 'contacts', 'gate', 'supplier page', 'partner page', 'bid source'): return short(f"Reading {site(run['source'])}…", 34)
        if run['kind'] == 'pipeline': return short(f"Drafting for {site(run['source'])}…", 34)
        if run['kind'] == 'map': return short('Searching the map…', 34)
        return short(f"{run['kind'].capitalize()}…", 34)
    m = re.search(r'Prospect (?:\w+ )?(\d+)|score (\d+)|Qualified (\d+)', r['last_success'] or '')
    if m and r['id'] in ('02', '04'): return f'Scoring {next(g for g in m.groups() if g)} / 100'
    return short((r['last_success'] or '').split(' · ')[0], 30) if st == 'idle' and r['last_success'] else ''

def handoffs(c, since):
    out = []
    for t in c.execute("select id,agent,kind,result,finished,source from tasks where id>? and state='Done' order by id limit 80", (since,)).fetchall():
        nxt = HANDOFF.get((t['agent'], t['kind']))
        if not nxt: continue
        res = t['result'] or ''
        if t['kind'] == 'map' and not re.search(r'[1-9]\d* new', res): continue
        if t['kind'] in ('qualify', 'gate') and re.search(r'(?i)skip|not a|directory|nonprofit|government', res): continue
        if t['kind'] == 'pipeline' and 'Draft ready' not in res: continue
        if t['kind'] == 'gate' and not re.search(r'(?i)qualified|promot|draft', res): continue
        out.append(dict(id=t['id'], frm=t['agent'], to=nxt[0], label=nxt[1], ts=t['finished'], what=site(t['source'])))
    return out

def events(c, since, since_ts):
    ev = []
    for t in c.execute("select id,result,finished from tasks where id>? and agent='01' and kind='map' and state='Done'", (since,)).fetchall():
        m = re.search(r'([1-9]\d*) new', t['result'] or '')
        if m: ev.append(dict(kind='newlead', agent='01', n=int(m[1]), id=t['id'], ts=t['finished']))
    for r in c.execute("select id,company,ts from deals where kind in ('Won','won') and ts>?", (since_ts,)).fetchall():
        ev.append(dict(kind='win', company=r['company'] or 'a client', id=r['id'], ts=r['ts']))
    for r in c.execute("select id,msg,ts,agent from agent_log where ts>? and agent='19' and msg like '%assign%'", (since_ts,)).fetchall():
        m = re.search(r'\b(0[1-9]|1[0-9])\b', r['msg'].split('assign', 1)[-1])
        if m: ev.append(dict(kind='assign', to=m[1], label='NEW ORDERS' if 'Owner command' in r['msg'] else 'ASSIGN TASK', id=r['id'], ts=r['ts']))
    return ev

def counters(c, now):
    """Same shared definition as the dashboard (ui.numbers): companies, dismissed leads excluded."""
    import ui
    n = ui.numbers(c, now); d0 = day_start(now)
    one = lambda q, *p: c.execute(q, p).fetchone()[0]
    return [dict(key='leads', label='Leads today', n=ui.counted_since(n, 'Discovered', d0)),
            dict(key='drafts', label='Drafts waiting', n=one("select count(*) from approvals where state='Waiting'")),
            dict(key='sent', label='Emailed today', n=ui.counted_since(n, 'Sent', d0)),
            dict(key='replies', label='Replied', n=n['reached']['Replied']),
            dict(key='meetings', label='Meetings', n=n['reached']['Meeting']),
            dict(key='wins', label='Wins', n=n['reached']['Won'])]

def studio(a,c):
    import agents, rotation, standards, ui
    now=a.now()
    day=ui.day0(now)
    report=agents.dashboard(a,c)
    questions=standards.questions(c)
    counts={r[0]:r[1] for r in c.execute("select agent,count(*) from tasks where state='Done' and finished>=? group by agent",(day,))}
    active={r[0]:r[1] for r in c.execute("select w.agent,s.title from strategy_work w join company_strategy s on s.id=w.strategy and s.company=w.company where w.state='Running'")}
    for row in report['agents']:
        row.update(today=counts.get(row['id'],0),question=questions.get(row['id'],''))
        if row['id'] in active:
            row.update(state='Running',task=active[row['id']])
    turn=rotation.state(c)
    company=c.execute('select name from companies where id=?',(turn['company'],)).fetchone()
    daily=[0]*7
    for ts, in c.execute("select sent from mail where state='Accepted' and sent>=?",(day-6*86400,)):
        daily[min(6,(ts-day)//86400+6)]+=1
    return dict(agents=report['agents'],paused=report['paused'],company=company[0] if company else '',
                left=turn['left'],counts={r['key']:r['n'] for r in counters(c,now)},daily=daily)

def feed(a, c, since=0, since_ts=0, now=None):
    now = int(now or time.time())
    remember_names(c)
    ctx = context(a, c, now)
    desks = []
    for zone, label, ids in ZONES:
        for i in ids:
            r = c.execute('select * from agents where id=?', (i,)).fetchone()
            if not r: continue
            st, note = status_of(r, ctx)
            run = ctx['running'].get(i)
            kind = run['kind'] if run else (c.execute('select kind from tasks where agent=? order by id desc limit 1', (i,)).fetchone() or [''])[0]
            desks.append(dict(id=i, name=r['name'], zone=zone, status=st, note=note, bubble=bubble(r, run, st),
                              monitor='dark' if st == 'offline' else MONITOR.get(kind, 'code'), errors=r['failed'] or 0, done=r['done'] or 0,
                              kind=run['kind'] if run else ''))
    try:
        import commands; notes = commands.desk_notes(c)        # owner commands: active directive as a sticky note on each desk
    except Exception: notes = {}
    for dk in desks: dk['directive'] = notes.get(dk['id'], '')
    try:
        import standards; qs = standards.questions(c)                # owner 13 Dec: "?" on the desk of an agent waiting for an answer
    except Exception: qs = {}
    for dk in desks: dk['question'] = qs.get(dk['id'], '')
    top = c.execute('select max(id) from tasks').fetchone()[0] or 0
    hs = handoffs(c, since) if since else []
    ev = events(c, since, since_ts) if since else []
    chief = c.execute("select msg from agent_log where agent='19' and msg like 'Daily summary%' order by id desc limit 1").fetchone()
    return dict(now=now, daypart=daypart(now), central=central(now).strftime('%H:%M'), zones=[dict(key=z, label=l, agents=ids) for z, l, ids in ZONES],
                desks=desks, handoffs=hs, events=ev, top=top, counters=counters(c, now),
                problems=[dict(id=d['id'], name=d['name'], note=d['note']) for d in desks if d['status'] in ('failing', 'offline')],
                whiteboard=dict(sent=ctx['sent'], cap=ctx['cap'], drafts=next(x['n'] for x in counters(c, now) if x['key'] == 'drafts')),
                chief=chief[0] if chief else 'No daily summary yet')

def panel(a, c, agent):
    r = c.execute('select * from agents where id=?', (agent,)).fetchone()
    if not r: raise ValueError('Unknown agent')
    remember_names(c)
    run = c.execute("select * from tasks where agent=? and state='Running' order by id desc limit 1", (agent,)).fetchone()
    last = c.execute('select * from tasks where agent=? order by id desc limit 20', (agent,)).fetchall()
    cur = run or (last[0] if last else None)
    think = (WHY.get(cur['kind'], 'Working on: {src}.').format(src=site(cur['source']) or 'its queue') if cur else 'Nothing in its queue right now.')
    if cur and not run:
        if cur['kind'] == 'marketing draft' and cur['state'] == 'Done':
            think = f"Idle · completed the last request: {short(cur['result'], 110)}. No task is queued."
        else:
            think = 'Idle now. Last task: ' + think[0].lower() + think[1:]
    doing = None
    if run:
        import research
        step = research.current if agent == '06' and getattr(research, 'current', '') else ''
        doing = dict(task=f"{run['kind']} · {site(run['source'])}", input=short(run['source'], 80), output=run['target'] or '',
                     step=step, seconds=int(time.time() - (run['started'] or time.time())))
    lessons = []
    try:
        lessons = [dict(r2) for r2 in c.execute('select id,kind,lesson,created from agent_memory where agent=? order by id desc limit 10', (agent,))]
    except Exception: pass          # agent memory arrives with item 3
    big = None
    try:
        b = c.execute('select count(*) n,avg(seconds) a from large_calls where agent=?', (agent,)).fetchone()
        l = c.execute('select seconds,outcome from large_calls where agent=? order by id desc limit 1', (agent,)).fetchone()
        if b['n']: big = dict(calls=b['n'], avg=round(b['a'], 1), last=round(l['seconds'], 1), outcome=l['outcome'])
    except Exception: pass
    return dict(id=agent, name=r['name'], model=r['model'], large=big, status=r['status'], control=r['control'], thinking=think, doing=doing,
                actions=[dict(id=t['id'], kind=t['kind'], state=t['state'], what=site(t['source']), result=short(t['result'], 90), ts=t['finished'] or t['started']) for t in last],
                lessons=lessons, errors=r['failed'] or 0, done=r['done'] or 0, lastError=short(r['last_error'], 160), next=r['next_action'] or '')
