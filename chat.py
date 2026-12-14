"""Messages: the full chat system (owner 13 Dec 2026). Builds on standards.py (escalations, work standards).

Channels: team, sales, marketing, procurement; a direct chat per agent 01-28. Searchable history; "Talking about: <company>" per thread.
Every owner message is acknowledged:  Sent -> Received (the agent picked it up) -> Understood (it replied).
  - Instruction: the agent restates it in its own words (what changes, from when, for how long, questions, or why it can't and what it
    can do instead) on a Confirm / Correct me / Cancel card. Owner Commands (commands.py) do the work, so nothing changes until Confirm,
    and progress + the Done message come from the command (standards.order_status posts them in this chat).
    Instructions with nothing for the sales machinery to change become a standing instruction for this agent and company (on Confirm).
  - Question about the agent's own work: answered from its real task log, errors, open questions and memory.
  - Within 30 seconds: if the model is slower, a quick acknowledgment built from rules is posted and the card follows from rules.
  - Paused, stopped, not built, or Ollama offline: said at once, and the message is queued until the agent can act.
Team / department channels: only @mentioned agents act (each acknowledges); with no mention Agent 19 answers.
Attachments (examples): stored per company and agent in <Content>\\<company>\\briefs\\<agent>\\, read locally, then the agent shows what it
understood and asks: Use once / Save as standing example / Save as rule. Saved items live in agent_memory (per agent AND company),
are editable and removable, go into that agent's prompt only for that company, and show as sticky notes in Omni Office.
"""
import csv, io, json, os, re, threading, time, zipfile
from pathlib import Path

CHANNELS = {'team': 'Team channel', 'sales': 'Sales', 'marketing': 'Marketing', 'procurement': 'Procurement'}
MEMBERS = {'sales': ['01', '02', '03', '04', '05', '06', '07', '08', '09', '10', '12', '13', '14', '17', '19'],
           'marketing': ['19', '20', '21', '22', '23', '24', '25', '26', '27', '28'], 'procurement': ['11', '15', '16', '18', '19']}
EXT = {'.pdf': 'pdf', '.docx': 'docx', '.txt': 'text', '.md': 'text', '.csv': 'csv', '.xlsx': 'xlsx', '.png': 'image', '.jpg': 'image', '.jpeg': 'image',
       '.webp': 'image', '.gif': 'image', '.mp4': 'video', '.mov': 'video', '.mp3': 'audio', '.wav': 'audio', '.m4a': 'audio', '.ogg': 'audio', '.flac': 'audio'}
ACK_SECONDS = 25          # quick acknowledgment after this, so every message is acknowledged within 30 s
MEM_KINDS = ['instruction', 'example', 'rule', 'once', 'fact']

def need(cond, msg):
    if not cond: raise ValueError(msg)
def now(): return int(time.time())
def is_thread(t): return bool(re.fullmatch(r'(?:team|sales|marketing|procurement|0[1-9]|1[0-9]|2[0-8])', str(t or '')))

def setup(c):
    import standards
    standards.setup(c)
    cols = [r[1] for r in c.execute('pragma table_info(messages)')]
    for col, ddl in [('company_id', 'integer default 0'), ('status', "text default ''"), ('reply_to', 'integer default 0'), ('card', "text default ''"),
                     ('files', "text default '[]'"), ('mentions', "text default ''")]:
        if col not in cols: c.execute(f'alter table messages add column {col} {ddl}')
    c.executescript("""
    create table if not exists chat_jobs(id integer primary key, msg_id integer, agent text, thread text, status text default 'Queued',
        reason text default '', created integer, started integer default 0, done integer default 0);
    create table if not exists chat_context(thread text primary key, company_id integer);
    create table if not exists chat_files(id integer primary key, company_id integer, agent text, thread text, msg_id integer default 0, name text,
        path text, kind text, bytes integer, status text default 'Reading', understood text default '{}', decision text default '', created integer);
    create table if not exists agent_memory(id integer primary key, agent text, company_id integer, kind text, text text, source text default '',
        file_id integer default 0, active integer default 1, created integer, updated integer, used integer default 0);
    create index if not exists mem_agent on agent_memory(agent, company_id, active);
    """)

# ---------- companies and context ----------
def home_company(c):
    r = c.execute("select id from companies where name like 'Omni Pro%' order by id limit 1").fetchone() if c.execute("select 1 from sqlite_master where name='companies'").fetchone() else None
    return r['id'] if r else 0
def company_of(c, thread):
    r = c.execute('select company_id from chat_context where thread=?', (thread,)).fetchone()
    return r['company_id'] if r else home_company(c)
def set_context(c, thread, cid):
    need(is_thread(thread), 'Unknown chat')
    if cid: need(c.execute('select 1 from companies where id=?', (int(cid),)).fetchone(), 'No such company')
    c.execute('insert or replace into chat_context values(?,?)', (thread, int(cid or 0)))
def company_name(c, cid):
    r = c.execute('select name from companies where id=?', (int(cid or 0),)).fetchone() if cid else None
    return r['name'] if r else 'OmniDesk'
def content_root(a):
    env = os.environ.get('OMNI_CONTENT')
    if env: return Path(env)
    h = Path(a.HOME)
    return h.parent / 'Content' if h.name.lower() == 'data' else h / 'Content'
def slug(name): return re.sub(r'[^A-Za-z0-9]+', '-', name).strip('-')[:60] or 'company'

# ---------- memory (per agent AND company) ----------
def remember(c, agent, cid, kind, text, source='', file_id=0):
    need(kind in MEM_KINDS, 'Unknown memory type'); text = str(text or '').strip(); need(text, 'Nothing to remember')
    dup = c.execute('select id from agent_memory where agent=? and company_id=? and kind=? and text=? and active=1', (agent, int(cid), kind, text[:2000])).fetchone()
    if dup: return dup['id']
    return c.execute('insert into agent_memory(agent,company_id,kind,text,source,file_id,created,updated) values(?,?,?,?,?,?,?,?)',
                     (agent, int(cid), kind, text[:2000], str(source)[:200], int(file_id or 0), now(), now())).lastrowid

def memory(c, agent, cid, kinds=None):
    q = 'select * from agent_memory where agent=? and company_id=? and active=1' + (f" and kind in ({','.join('?' * len(kinds))})" if kinds else '') + ' order by id desc'
    return [dict(r) for r in c.execute(q, [agent, int(cid)] + list(kinds or []))]

def memory_block(c, agent, cid, consume=True):
    """What this agent must keep in mind for THIS company only (never another company's examples or rules)."""
    rows = memory(c, agent, cid)
    if not rows: return ''
    name = company_name(c, cid); out = [f'Owner instructions and examples for {name} (only for this company):']
    for m in rows[:12]:
        label = {'instruction': 'Standing instruction', 'example': 'Standing example', 'rule': 'Rule', 'once': 'Use once', 'fact': 'Remember'}[m['kind']]
        out.append(f"- {label}: {m['text'][:600]}")
        if m['kind'] == 'once' and consume: c.execute('update agent_memory set active=0,used=? where id=?', (now(), m['id']))
    return '\n'.join(out) + '\n'

_ctx = threading.local()
def context_company(): return getattr(_ctx, 'company', None)
class working_for:
    """with chat.working_for(company_id): ...  - prompts in this block get that company's memory (marketing agents per company)."""
    def __init__(self, cid): self.cid = int(cid or 0)
    def __enter__(self): self.prev = getattr(_ctx, 'company', None); _ctx.company = self.cid
    def __exit__(self, *e): _ctx.company = self.prev

def prompt_block(c, agent):
    cid = context_company()
    if cid is None: cid = home_company(c)
    return memory_block(c, agent, cid)

def desk_notes(c):
    """Standing instructions and rules per agent for Omni Office sticky notes."""
    out = {}
    for r in c.execute("select agent,text,kind from agent_memory where active=1 and kind in ('instruction','rule','example') order by id desc"):
        out.setdefault(r['agent'], []).append(('Rule: ' if r['kind'] == 'rule' else 'Example: ' if r['kind'] == 'example' else '') + r['text'][:80])
    return {k: ' · '.join(v[:2]) + (f' (+{len(v) - 2})' if len(v) > 2 else '') for k, v in out.items()}

# ---------- state checks ----------
def availability(a, c, agent):
    """'' when the agent can act now, else the reason (said at once; the message is queued)."""
    import agents, models
    r = c.execute('select build,control from agents where id=?', (agent,)).fetchone()
    if not r: return 'This agent does not exist.'
    if r['build'] == 'Not built': return "I'm not built yet (marketing steps 2-5). Agent 19 keeps your message and I'll act on it as soon as I'm built."
    if r['control'] == 'Stopped': return "I'm stopped on the Agents page. Your message is queued; turn me back on and I'll answer."
    if agents.paused(c): return 'All agents are paused. Your message is queued and I will answer as soon as you resume.'
    try:
        if not models.get('tags', 3).get('models'): raise OSError
    except Exception: return 'Ollama (the local AI) is offline. Your message is queued and I will answer as soon as it is back.'
    if models.media: return f"The GPU is busy with {models.media.get('label', 'voice or image work')}. Your message is queued for a minute."
    return ''

def agent_name(agent):
    import agents
    return next((r[1] for r in agents.REGISTRY if r[0] == agent), agent)

# ---------- sending ----------
MENTION = re.compile(r'@(\d\d)\b')
def recipients(thread, body):
    if re.fullmatch(r'\d\d', thread): return [thread]
    ids = list(dict.fromkeys(m for m in MENTION.findall(body) if re.fullmatch(r'0[1-9]|1[0-9]|2[0-8]', m)))
    if thread in MEMBERS: ids = [i for i in ids if i in MEMBERS[thread]] or ids
    return ids or ['19']

def send(a, c, thread, body, files=(), company=None):
    need(is_thread(thread), 'Unknown chat'); body = str(body or '').strip()
    files = [int(f) for f in (files or [])]; need(body or files, 'Write a message or attach a file')
    cid = company_of(c, thread) if company is None else int(company)
    for f in files:
        r = c.execute('select company_id,thread from chat_files where id=?', (f,)).fetchone(); need(r and r['thread'] == thread, 'Attachment belongs to another chat')
    import standards
    if thread == 'team' and re.fullmatch(r'(?i)@19\s+status\s*', body):
        mid = standards.post(c, 'team', 'owner', body); c.execute("update messages set status='Understood',company_id=? where id=?", (cid, mid))
        r = standards.post(c, 'team', '19', standards.summary(c), 'summary'); c.execute('update messages set reply_to=? where id=?', (mid, r)); return mid
    rec = recipients(thread, body)
    mid = c.execute("insert into messages(thread,author,kind,body,ts,company_id,status,files,mentions) values(?,?,?,?,?,?,?,?,?)",
                    (thread, 'owner', 'note', body[:6000], now(), cid, 'Sent', json.dumps(files), ','.join(rec))).lastrowid
    for f in files: c.execute('update chat_files set msg_id=? where id=?', (mid, f))
    queued = []
    for ag in rec:
        why = availability(a, c, ag)
        c.execute('insert into chat_jobs(msg_id,agent,thread,status,reason,created) values(?,?,?,?,?,?)', (mid, ag, thread, 'Waiting' if why else 'Queued', why, now()))
        if why:
            queued.append(ag)
            reply(c, thread, ag, why, mid, cid, kind='queued')
    if queued and len(queued) == len(rec): c.execute("update messages set status='Queued' where id=?", (mid,))
    # an open escalation in a direct chat: the owner's message answers it (standards.answer releases the held record)
    if re.fullmatch(r'\d\d', thread) and body and not files:
        e = c.execute("select id from agent_escalations where agent=? and status in ('Open','Forwarded') order by id desc limit 1", (thread,)).fetchone()
        if e:
            standards.answer(a, c, e['id'], body, 'owner')
            c.execute("update chat_jobs set status='Done',done=? where msg_id=? and agent=?", (now(), mid, thread))
            c.execute("update messages set status='Understood' where id=?", (mid,))
    return mid

def reply(c, thread, agent, body, reply_to=0, cid=0, kind='note', card=None):
    return c.execute('insert into messages(thread,author,kind,body,ts,company_id,reply_to,card) values(?,?,?,?,?,?,?,?)',
                     (thread, agent, kind, str(body)[:6000], now(), int(cid or 0), int(reply_to or 0), json.dumps(card) if card else '')).lastrowid

# ---------- understanding a message ----------
QUESTION = re.compile(r"(?i)^\s*(?:what|why|how|when|where|who|which|did|do|does|are|is|was|were|have|has|can you tell|tell me|show me|status|any)\b|\?\s*$")
def is_question(text): return bool(QUESTION.search(text or '')) and not re.match(r'(?i)^\s*(?:can|could|would|will) you (?:please )?(?:write|make|start|stop|focus|find|use|change|send|draft|add|remove|prioriti)', text or '')

def facts(c, agent, cid):
    r = c.execute('select * from agents where id=?', (agent,)).fetchone()
    tasks = c.execute('select kind,ref,state,result,created,finished from tasks where agent=? order by id desc limit 12', (agent,)).fetchall()
    log = c.execute('select ts,level,msg from agent_log where agent=? order by id desc limit 10', (agent,)).fetchall()
    esc = c.execute("select id,what,status from agent_escalations where agent=? and status in ('Open','Forwarded')", (agent,)).fetchall()
    day = c.execute("select sum(state='Done'),sum(state in ('Failed','Stalled')),count(*) from tasks where agent=? and created>?", (agent, now() - 86400)).fetchone()
    t = lambda ts: time.strftime('%d %b %H:%M', time.localtime(ts or 0))
    lines = [f"Agent {agent} {agent_name(agent)} · status {r['status'] if r else '?'}" + (f" · now: {r['task']}" if r and r['task'] else ''),
             f"Last 24 hours: {day[0] or 0} tasks done, {day[1] or 0} failed, {day[2] or 0} started."]
    if r and r['last_success']: lines.append(f"Last success ({t(r['last_success_ts'])}): {r['last_success'][:200]}")
    if r and r['last_error']: lines.append(f"Last error ({t(r['last_error_ts'])}): {r['last_error'][:200]}")
    lines += ['Recent tasks:'] + [f"- {t(x['created'])} {x['kind']} {x['ref'][:60]} · {x['state']}" + (f" · {x['result'][:120]}" if x['result'] else '') for x in tasks]
    lines += ['Recent log:'] + [f"- {t(x['ts'])} {x['level']}: {x['msg'][:150]}" for x in log]
    if esc: lines += ['My open questions:'] + [f"- #{e['id']} {e['what'][:150]} ({e['status']})" for e in esc]
    mem = memory(c, agent, cid)
    if mem: lines += [f'What I remember for {company_name(c, cid)}:'] + [f"- {m['kind']}: {m['text'][:200]}" for m in mem[:10]]
    return '\n'.join(lines)

ANSWER = """You are Agent {agent} ({name}) in the Omni Pro office. The owner asked you about your work. Answer in the first person, short and plain,
ONLY from the facts below (your real task log and memory). If the facts don't answer it, say so and say what you'd need. No invented numbers.
FACTS:
{facts}
OWNER: {q}"""
RESTATE = """You are Agent {agent} ({name}). The owner gave you an instruction. The system read it as the plan below. Restate it in your own words,
first person, 2-4 short sentences: what you'll change, from when and for how long, any question you have. If parts were refused, say plainly why
you can't and what you can do instead. Do not promise anything that is not in the plan.
INSTRUCTION: {text}
PLAN: {lines}
REFUSED: {refused}
NOTES: {notes}"""

def _model(prompt, agent, limit=260, timeout=60):
    import models
    r = models.run(models.MEDIUM, dict(prompt=prompt, stream=False, think=False, options=dict(temperature=0.3, num_predict=limit)), 'generate', timeout, agent)
    return str(r.get('response') or '').strip()

def handle(a, job):
    """One owner message for one agent. Posts the reply within ACK_SECONDS (quick rules-based acknowledgment if the model is slower)."""
    import commands
    with a.db() as c:
        m = c.execute('select * from messages where id=?', (job['msg_id'],)).fetchone()
        c.execute("update chat_jobs set status='Working',started=? where id=?", (now(), job['id']))
        if m['status'] in ('Sent', 'Queued'): c.execute("update messages set status='Received' where id=?", (m['id'],))
        cid = m['company_id'] or home_company(c); thread = job['thread']; agent = job['agent']; text = m['body']
        files = json.loads(m['files'] or '[]'); fx = facts(c, agent, cid)
    if files and not text:
        _done(a, job, m, None); return                                   # the attachment card is the reply (see read_file)
    box = {}
    def work():
        try:
            if is_question(text) or agent == '19' and is_question(text):
                box['answer'] = _model(ANSWER.format(agent=agent, name=agent_name(agent), facts=fx, q=text), agent)
            else:
                box['raw'] = commands.model_plan(a, text)
        except Exception as e: box['error'] = e
    th = threading.Thread(target=work, daemon=True); th.start(); th.join(ACK_SECONDS)
    quick = th.is_alive() or 'error' in box
    with a.db() as c:
        if is_question(text):
            body = box.get('answer') if not quick and box.get('answer') else ('Quick answer from my task log (the full model answer was slow):\n' + fx if quick else fx)
            r = reply(c, thread, agent, body, m['id'], cid, 'answer')
            remember_turn(c, agent, cid, text, body)
            _done(a, job, m, r, c); return
    raw = commands.rules_plan(text) if quick else box.get('raw') or {}
    p = commands.preview(a, text, agent if re.fullmatch(r'0[1-9]|1[0-9]|2[0-8]', agent) and agent != '19' else 'team', raw=raw)
    with a.db() as c:
        lines = [l if isinstance(l, str) else l.get('text', str(l)) for l in p.get('lines') or []]
        nothing = p['status'] == 'Preview' and not (p['plan'].get('directive') or p['plan'].get('tasks') or p['plan'].get('settings'))
        if p['status'] == 'Answered':
            r = reply(c, thread, agent, p.get('answer') or 'Done.', m['id'], cid, 'answer'); _done(a, job, m, r, c); return
        if nothing:                                                       # nothing for the machinery: offer it as a standing instruction
            c.execute("update commands set status='Cancelled',ended=?,resolved='kept as a standing instruction instead' where id=?", (now(), p['id']))
            say = f"I'll keep this as a standing instruction for {company_name(c, cid)}: \"{text[:300]}\". It goes into my prompt for that company from now on, until you remove it. Confirm?"
            card = dict(type='memory', agent=agent, company=cid, text=text[:2000], status='Waiting')
        else:
            refused = p.get('refused') or []
            say = None
            if not quick:
                try: say = _model(RESTATE.format(agent=agent, name=agent_name(agent), text=text, lines='; '.join(lines), refused='; '.join(refused) or 'none',
                                                 notes='; '.join(p['plan'].get('notes') or []) or 'none'), agent, 200, 30)
                except Exception: say = None
            if not say:
                say = (("I can't do this: " + '; '.join(refused) + '. I can help within those limits; tell me what to change.') if refused else
                       ('Quick acknowledgment (from rules; the model was slow): ' if quick else "Here's what I understood: ") + ' '.join(lines))
            card = dict(type='command', id=p['id'], status=p['status'], lines=lines, refused=refused, needsSecond=p.get('needsSecond'), conflicts=p.get('conflicts') or [])
        r = reply(c, thread, agent, say, m['id'], cid, 'ack', card)
        _done(a, job, m, r, c)

def _done(a, job, m, r, c=None):
    def go(c):
        c.execute("update chat_jobs set status='Done',done=? where id=?", (now(), job['id']))
        if not c.execute("select 1 from chat_jobs where msg_id=? and status!='Done'", (m['id'],)).fetchone():
            c.execute("update messages set status='Understood' where id=?", (m['id'],))
    if c is not None: go(c)
    else:
        with a.db() as c2: go(c2)

def remember_turn(c, agent, cid, q, ans):
    pass   # questions are kept in the chat history; memory holds only what the owner confirmed or saved

def card_action(a, c, msg_id, action, text=''):
    """Confirm / Correct me / Cancel on an agent's card. Nothing changed before Confirm."""
    import commands
    m = c.execute('select * from messages where id=?', (int(msg_id),)).fetchone(); need(m and m['card'], 'No such card')
    card = json.loads(m['card']); need(card.get('status') in ('Preview', 'Waiting'), 'Already decided')
    if action == 'correct':
        need(str(text).strip(), 'Say what to correct')
        if card['type'] == 'command': commands.cancel(a, card['id'])
        card['status'] = 'Corrected'; c.execute('update messages set card=? where id=?', (json.dumps(card), m['id']))
        return send(a, c, m['thread'], f"Correction: {text}", company=m['company_id'])
    if action == 'cancel':
        if card['type'] == 'command': commands.cancel(a, card['id'])
        card['status'] = 'Cancelled'; c.execute('update messages set card=? where id=?', (json.dumps(card), m['id']))
        reply(c, m['thread'], m['author'], 'Cancelled. Nothing was changed.', m['id'], m['company_id']); return True
    need(action == 'confirm', 'Unknown action')
    if card['type'] == 'memory':
        i = remember(c, card['agent'], card['company'], 'instruction', card['text'], f"chat message {m['reply_to']}")
        card['status'] = 'Confirmed'; card['memory'] = i; c.execute('update messages set card=? where id=?', (json.dumps(card), m['id']))
        reply(c, m['thread'], m['author'], f"Saved as a standing instruction for {company_name(c, card['company'])}. You can edit or remove it under Memory.", m['id'], m['company_id'], 'status')
        return True
    return None   # command cards are confirmed outside the transaction (commands.confirm opens its own)

# ---------- attachments ----------
def save_file(a, c, thread, name, data):
    need(is_thread(thread), 'Unknown chat'); ext = Path(name or '').suffix.lower(); need(ext in EXT, 'Attach PDF, DOCX, TXT, MD, CSV, XLSX, an image, MP4/MOV or audio')
    need(0 < len(data) <= 300 * 1024 * 1024, 'File too large (300 MB at most)')
    cid = company_of(c, thread); agent = thread if re.fullmatch(r'\d\d', thread) else thread
    d = content_root(a) / slug(company_name(c, cid)) / 'briefs' / agent; d.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r'[^\w.\- ]+', '_', Path(name).name)[:100]
    p = d / f"{time.strftime('%Y%m%d-%H%M%S')}-{safe}"; p.write_bytes(data)
    return c.execute('insert into chat_files(company_id,agent,thread,name,path,kind,bytes,created) values(?,?,?,?,?,?,?,?)',
                     (cid, agent, thread, safe, str(p), EXT[ext], len(data), now())).lastrowid

def _text_stats(t):
    words = t.split(); sents = [s for s in re.split(r'(?<=[.!?])\s+', t) if s.strip()]
    heads = [l.strip('# ').strip() for l in t.splitlines() if re.match(r'^\s*(#{1,6}\s|[A-Z][A-Za-z ]{2,40}:?$)', l)][:8]
    return dict(words=len(words), sentences=len(sents), avg_sentence=round(len(words) / max(1, len(sents)), 1), headings=heads)

def extract(path, kind):
    """Local reading only. Returns dict(text, info) - text for the model, info for the card."""
    p = Path(path)
    if kind == 'text': t = p.read_text(encoding='utf-8', errors='replace'); return dict(text=t[:12000], info=_text_stats(t))
    if kind == 'pdf':
        import pypdf
        r = pypdf.PdfReader(str(p)); t = '\n'.join((pg.extract_text() or '') for pg in r.pages[:30])
        return dict(text=t[:12000], info=dict(_text_stats(t), pages=len(r.pages)))
    if kind == 'docx':
        z = zipfile.ZipFile(p); x = z.read('word/document.xml').decode('utf8', 'replace')
        paras = [re.sub(r'<[^>]+>', '', s) for s in re.findall(r'<w:p[ >].*?</w:p>', x, re.S)]
        heads = [re.sub(r'<[^>]+>', '', s) for s in re.findall(r'<w:p[ >](?:(?!</w:p>).)*?w:val="Heading\d"(?:(?!</w:p>).)*</w:p>', x, re.S)][:8]
        t = '\n'.join(s for s in paras if s.strip()); info = _text_stats(t); info['headings'] = heads or info['headings']
        return dict(text=t[:12000], info=info)
    if kind == 'csv':
        raw = p.read_text(encoding='utf-8-sig', errors='replace'); rows = list(csv.reader(io.StringIO(raw)))
        return _table(rows, 'CSV')
    if kind == 'xlsx':
        import openpyxl
        wb = openpyxl.load_workbook(str(p), read_only=True, data_only=True); ws = wb.worksheets[0]
        rows = [['' if v is None else str(v) for v in row] for row in ws.iter_rows(max_row=200, values_only=True)]
        out = _table(rows, 'Excel'); out['info']['sheets'] = wb.sheetnames; return out
    if kind == 'image':
        info = dict(bytes=p.stat().st_size)
        try:
            from PIL import Image
            with Image.open(p) as im: info.update(width=im.width, height=im.height)
            import media; info['colors'] = media.logo_colors(p.read_bytes())
        except Exception: pass
        return dict(text='', info=info, images=[str(p)])
    if kind in ('video', 'audio'): return _media(p, kind)
    raise ValueError('Unknown file type')

def _table(rows, label):
    rows = [r for r in rows if any(str(x).strip() for x in r)]
    need(rows, 'The table is empty')
    head, body = rows[0], rows[1:]
    cols = []
    for i, h in enumerate(head):
        vals = [r[i] for r in body if i < len(r) and str(r[i]).strip()]
        typ = 'number' if vals and all(re.fullmatch(r'-?[\d,.]+%?', v.replace('$', '')) for v in vals[:50]) else 'date' if vals and all(re.match(r'\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{2,4}', v) for v in vals[:50]) else 'text'
        cols.append(dict(name=h or f'Column {i + 1}', type=typ, filled=len(vals), sample=vals[:3]))
    text = f'{label} table, {len(body)} rows. Columns: ' + '; '.join(f"{c['name']} ({c['type']}, e.g. {', '.join(c['sample'][:2])})" for c in cols)
    return dict(text=text[:6000], info=dict(rows=len(body), columns=cols))

def _media(p, kind):
    import subprocess
    try:
        import media; ff = media.ffmpeg()
    except Exception: ff = ''
    info = dict(bytes=p.stat().st_size, transcript='Not available: a transcript needs the local speech model (faster-whisper), which you skipped. Approve its download to get transcripts.')
    images = []
    if ff:
        r = subprocess.run([ff, '-hide_banner', '-i', str(p)], capture_output=True, text=True, timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', r.stderr)
        if m: info['seconds'] = round(int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]), 1)
        v = re.search(r'Video: (\w+).*?, (\d{2,5})x(\d{2,5})', r.stderr)
        if v: info.update(codec=v[1], width=int(v[2]), height=int(v[3]), orientation='vertical' if int(v[3]) > int(v[2]) else 'horizontal')
        info['has_audio'] = 'Audio:' in r.stderr
        if kind == 'video' and info.get('seconds'):
            out = p.parent / (p.stem + '-frames'); out.mkdir(exist_ok=True)
            sc = subprocess.run([ff, '-hide_banner', '-i', str(p), '-vf', "select='gt(scene,0.35)',showinfo", '-f', 'null', '-'], capture_output=True, text=True, timeout=300,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            cuts = [round(float(x), 1) for x in re.findall(r'pts_time:([\d.]+)', sc.stderr)][:40]
            info['scene_cuts'] = cuts; info['shots'] = len(cuts) + 1
            pts = sorted(set([0.5] + cuts))[:6]
            for i, t in enumerate(pts):
                f = out / f'frame{i}.jpg'
                subprocess.run([ff, '-y', '-loglevel', 'error', '-ss', str(t), '-i', str(p), '-frames:v', '1', '-vf', 'scale=512:-2', str(f)], timeout=60,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                if f.is_file(): images.append(str(f))
            info['frame_times'] = pts[:len(images)]
        if kind == 'audio' or info.get('has_audio'):
            w = p.parent / (p.stem + '-audio.wav')
            subprocess.run([ff, '-y', '-loglevel', 'error', '-i', str(p), '-ac', '1', '-ar', '16000', '-t', '600', str(w)], timeout=300, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            if w.is_file():
                import voices; s = voices.audio_stats(w); info.update(speech_level_db=s['rms_db'], longest_pause=s['gap']); info.setdefault('seconds', s['seconds'])
    return dict(text='', info=info, images=images)

UNDERSTAND = """You are Agent {agent} ({name}). The owner attached "{fname}" ({kind}) as an example for {company}. Say what you understood, for your own
work. Return JSON: {{"summary": "2-3 sentences", "style": "tone, length, structure, wording you would copy", "structure": "how it is organised
(sections / shots / columns)", "columns": {{"column name": "what it means"}}, "use": "how you would use it as an example"}}. Only what is in it.
CONTENT:
{text}
DETAILS: {info}"""

def understand(a, f):
    import models, base64
    x = extract(f['path'], f['kind'])
    with a.db() as c: company = company_name(c, f['company_id'])
    prompt = UNDERSTAND.format(agent=f['agent'] if re.fullmatch(r'\d\d', f['agent']) else '19', name=agent_name(f['agent']), fname=f['name'], kind=f['kind'],
                               company=company, text=x['text'][:9000] or '(see the images)', info=json.dumps(x['info'])[:1500])
    payload = dict(prompt=prompt, stream=False, think=False, format='json', options=dict(temperature=0.2, num_predict=500, num_ctx=8192))
    if x.get('images'): payload['images'] = [base64.b64encode(Path(i).read_bytes()).decode() for i in x['images'][:6]]
    u = dict(info=x['info'])
    try:
        r = models.run(models.MEDIUM, payload, 'generate', 180, f['agent'] if re.fullmatch(r'\d\d', f['agent']) else '19')
        j = json.loads(r.get('response') or '{}'); u.update({k: j.get(k) for k in ('summary', 'style', 'structure', 'columns', 'use') if j.get(k)})
    except Exception as e:
        u['note'] = 'Read without the model (offline or busy); details only.'
    if not u.get('summary'):
        i = x['info']
        u['summary'] = (f"{i.get('words', 0)} words, {i.get('sentences', 0)} sentences (about {i.get('avg_sentence', 0)} words each)." if 'words' in i else
                        f"Table with {i.get('rows', 0)} rows and {len(i.get('columns', []))} columns." if 'columns' in i else
                        f"{f['kind'].title()} file" + (f", {i.get('seconds')} s" if i.get('seconds') else '') + (f", {i.get('width')}x{i.get('height')}" if i.get('width') else '') + '.')
    return u

def read_file(a, fid):
    with a.db() as c: f = dict(c.execute('select * from chat_files where id=?', (fid,)).fetchone())
    try: u = understand(a, f); st = 'Read'
    except Exception as e: u = dict(error=f'Could not read it: {type(e).__name__}: {str(e)[:200]}'); st = 'Failed'
    with a.db() as c:
        c.execute('update chat_files set status=?,understood=? where id=?', (st, json.dumps(u), fid))
        agent = f['agent'] if re.fullmatch(r'\d\d', f['agent']) else '19'
        body = (f"I read {f['name']}. " + (u.get('summary') or '') ) if st == 'Read' else u['error']
        reply(c, f['thread'], agent, body, f['msg_id'], f['company_id'], 'file', dict(type='file', file=fid, status='Waiting' if st == 'Read' else 'Failed', understood=u, name=f['name'], kind=f['kind']))

def file_decision(a, c, msg_id, decision, rule_text=''):
    m = c.execute('select * from messages where id=?', (int(msg_id),)).fetchone(); need(m and m['card'], 'No such card')
    card = json.loads(m['card']); need(card.get('type') == 'file' and card.get('status') == 'Waiting', 'Already decided')
    need(decision in ('once', 'example', 'rule'), 'Use once, save as example, or save as rule')
    f = c.execute('select * from chat_files where id=?', (card['file'],)).fetchone(); u = card['understood']
    agent = m['author']
    text = (str(rule_text).strip() or f"Follow the example {f['name']}: {u.get('style') or u.get('summary')}") if decision == 'rule' else \
           f"{f['name']} ({f['kind']}): {u.get('summary', '')} Style: {u.get('style', '')} Structure: {u.get('structure', '')}".strip()
    i = remember(c, agent, f['company_id'], decision, text, f"attachment {f['id']}", f['id'])
    c.execute('update chat_files set decision=? where id=?', (decision, f['id']))
    card['status'] = {'once': 'Use once', 'example': 'Saved as standing example', 'rule': 'Saved as rule'}[decision]; card['memory'] = i
    c.execute('update messages set card=? where id=?', (json.dumps(card), m['id']))
    reply(c, m['thread'], agent, {'once': "Got it: I'll use it for my next piece of work only.", 'example': 'Saved as a standing example. It is in my playbook for '
          + company_name(c, f['company_id']) + ' until you remove it.', 'rule': 'Saved as a rule for ' + company_name(c, f['company_id']) + '. Edit or remove it under Memory.'}[decision],
          m['id'], f['company_id'], 'status')
    return i

# ---------- worker ----------
_lock = threading.Lock()
def tick(a):
    """Runs every few seconds in its own thread (not paused with the agents, so queued notices and Received ticks stay live)."""
    if not _lock.acquire(blocking=False): return 0
    try:
        with a.db() as c:
            setup(c)
            for j in c.execute("select * from chat_jobs where status='Waiting'").fetchall():     # retry agents that were unavailable
                if not availability(a, c, j['agent']): c.execute("update chat_jobs set status='Queued',reason='' where id=?", (j['id'],))
            jobs = [dict(r) for r in c.execute("select * from chat_jobs where status='Queued' order by id limit 4")]
            files = [r['id'] for r in c.execute("select id from chat_files where status='Reading' and msg_id>0 order by id limit 2")]
        for j in jobs:
            try: handle(a, j)
            except Exception as e:
                with a.db() as c:
                    c.execute("update chat_jobs set status='Done',done=?,reason=? where id=?", (now(), str(e)[:200], j['id']))
                    reply(c, j['thread'], j['agent'], f'I could not process this: {type(e).__name__}. I have told Agent 19.', j['msg_id'], 0, 'error')
                    import standards; standards.escalate(a, c, j['agent'], 'technical', 'chat message', f'Chat message failed: {type(e).__name__}: {str(e)[:200]}', ref=f"chat:{j['msg_id']}")
        for fid in files: read_file(a, fid)
        return len(jobs) + len(files)
    finally: _lock.release()

def worker(a, pause=3):
    while True:
        try: tick(a)
        except Exception: pass
        time.sleep(pause)

# ---------- desk op ----------
def threads(a, c):
    import agents
    p = agents.paused(c)
    st = {r['id']: agents.status(r, p) for r in c.execute('select * from agents')}
    unread = lambda t: c.execute("select count(*) from messages where thread=? and read=0 and author!='owner'", (t,)).fetchone()[0]
    out = [dict(id=k, name=v, kind='channel', unread=unread(k), members=MEMBERS.get(k, [])) for k, v in CHANNELS.items()]
    for r in agents.REGISTRY:
        out.append(dict(id=r[0], name=f'{r[0]} {r[1]}', kind='agent', status=st.get(r[0], ''), unread=unread(r[0]),
                        open=c.execute("select count(*) from agent_escalations where agent=? and status in ('Open','Forwarded')", (r[0],)).fetchone()[0]))
    return out

def view(a, c, thread, before=0):
    need(is_thread(thread), 'Unknown chat')
    c.execute("update messages set read=1 where thread=? and author!='owner'", (thread,))
    q = 'select * from messages where thread=?' + (' and id<?' if before else '') + ' order by id desc limit 150'
    q = q.replace('where thread=?', "where thread=? and kind!='duplicate'")
    msgs = [dict(r) for r in c.execute(q, (thread, before) if before else (thread,))][::-1]
    esc = {r['id']: dict(r, options=json.loads(r['options'] or '[]')) for r in c.execute(
        'select * from agent_escalations where id in (%s)' % (','.join(str(int(m['esc_id'])) for m in msgs if m['esc_id']) or '0'))}
    import commands
    for m in msgs:
        if m.get('card'):
            card = json.loads(m['card'])
            if card.get('type') == 'command':
                r = c.execute('select status,plan,applied from commands where id=?', (card['id'],)).fetchone()
                if r:
                    card['status'] = r['status']
                    if r['status'] in ('Active', 'Completed', 'Paused', 'Expired'):
                        try: card['progress'] = commands.results(c, card['id'], dict(json.loads(r['plan']), applied=r['applied']))
                        except Exception: pass
            m['card'] = card
        m['files'] = [dict(r) for r in c.execute('select id,name,kind,bytes,status from chat_files where msg_id=? and thread=?', (m['id'], thread))] if m.get('files') not in ('', '[]', None) else []
    cid = company_of(c, thread)
    agent = thread if re.fullmatch(r'\d\d', thread) else None
    return dict(thread=thread, messages=msgs, escalations=esc, company=cid,
                memory=memory(c, agent, cid) if agent else [], companies=[dict(id=r['id'], name=r['name']) for r in c.execute("select id,name from companies where status!='Archived' order by name")])

def search(c, q, limit=60):
    q = str(q or '').strip(); need(len(q) >= 2, 'Type at least 2 letters')
    like = '%' + q.replace('%', '').replace('_', '') + '%'
    rows = c.execute("""select m.id,m.thread,m.author,m.body,m.ts from messages m where m.body like ? union
                        select m.id,m.thread,m.author,'📎 '||f.name,m.ts from chat_files f join messages m on m.id=f.msg_id where f.name like ? or f.understood like ?
                        order by ts desc limit ?""", (like, like, like, limit)).fetchall()
    return [dict(r, body=r['body'][:240]) for r in rows]

def action(a, d):
    import standards, commands
    sub = d.get('sub', 'threads')
    if sub == 'card':
        with a.db() as c:
            setup(c); r = card_action(a, c, int(d.get('id') or 0), str(d.get('action')), str(d.get('text') or ''))
        if r is not None: return dict(ok=True)
        with a.db() as c:
            m = c.execute('select * from messages where id=?', (int(d.get('id') or 0),)).fetchone(); card = json.loads(m['card'])
        res = commands.confirm(a, card['id'], d.get('second') is True, str(d.get('resolve') or ''))
        with a.db() as c:
            card['status'] = res.get('status', 'Active') if isinstance(res, dict) else 'Active'
            c.execute('update messages set card=? where id=?', (json.dumps(card), m['id']))
            reply(c, m['thread'], m['author'], f"Confirmed. Starting now (order #{card['id']}). I'll post progress here and a Done message with the results.", m['id'], m['company_id'], 'status')
        return res
    with a.db() as c:
        setup(c)
        if sub == 'threads':
            base = standards.action(a, dict(sub='threads'))
            return dict(base, threads=threads(a, c))
        if sub == 'thread': return view(a, c, str(d.get('thread') or 'team'), int(d.get('before') or 0))
        if sub == 'send': return dict(id=send(a, c, str(d.get('thread') or 'team'), d.get('body'), d.get('files') or []))
        if sub == 'context': set_context(c, str(d.get('thread')), int(d.get('company') or 0)); return True
        if sub == 'search': return search(c, d.get('q'))
        if sub == 'file': return dict(id=file_decision(a, c, int(d.get('id') or 0), str(d.get('decision')), str(d.get('text') or '')))
        if sub == 'memory_edit':
            r = c.execute('select * from agent_memory where id=?', (int(d.get('id') or 0),)).fetchone(); need(r, 'No such memory')
            if d.get('remove'): c.execute('update agent_memory set active=0,updated=? where id=?', (now(), r['id']))
            else:
                t = str(d.get('text') or '').strip(); need(t, 'Write the text'); c.execute('update agent_memory set text=?,updated=? where id=?', (t[:2000], now(), r['id']))
            return True
    if sub in ('answer', 'note'): return standards.action(a, d)
    raise ValueError('Unknown messages request')
