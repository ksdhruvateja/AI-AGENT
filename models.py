"""Model Manager (Phase 0). Every Ollama call in OmniDesk goes through run().

- Serializes calls: one model request at a time.
- Groups waiting work by model, so the model that is already loaded goes first (fewer swaps).
  Anything waiting longer than 60 seconds goes first regardless, so no agent starves.
- Large (27B) work runs only when nothing else is waiting for the GPU.
- A model that is not installed, or an out-of-memory error on a large model, falls back to 9B and is logged.
- 27B (owner 13 Dec, agents 11, 18): loaded only when one of them has work; a call over LARGE_LIMIT seconds or any
  27B failure (out of memory included) is cut off, 27B is unloaded and the same request runs on 9B. After the last waiting
  27B call, 27B is unloaded and the 4B/9B models that were loaded before are loaded again. Every 27B call is recorded.
- Reports the models Ollama has loaded (/api/ps) and the installed tags (/api/tags).
Nothing is downloaded: missing models are only reported."""
import json, threading, time, re, socket, hashlib
from urllib.request import urlopen
from urllib.error import HTTPError, URLError

OLLAMA = 'http://127.0.0.1:11434/api/'
SMALL, MEDIUM, EMBED = 'qwen3.5:4b', 'qwen3.5:9b', 'qwen3-embedding:0.6b'
LARGE = 'qwen3.6:27b'          # agents 09, 11, 18; 9B is used if it is not installed
LARGE_LIMIT = 600              # 11/18 proposals get one background attempt; then fall back to 9B
large_log = []                 # recent 27B calls (also stored by recorder)
timed_out_prompts = set()      # a proposal prompt that timed out is 9B-only on every later attempt
recorder = None                # set by desk: callable(record) stores each 27B call
FALLBACK = MEDIUM
STARVE = 60

cond = threading.Condition()
busy = None                    # ticket currently running
last = ''                      # model used by the last finished call
waiting = []
events = []                    # recent fallbacks and errors for the dashboard
stats = {}                     # model -> dict(calls, seconds, errors)
_tags = (0, set())
_ps = (0, [])
_noted = {}
logger = None                  # set by desk: callable(message, level)

def note(msg, level='Alert'):
    events.append(dict(ts=int(time.time()), msg=msg, level=level)); del events[:-30]
    if logger:
        try: logger(msg, level)
        except Exception: pass
def large(model): return bool(re.search(r'(?:^|[:\-])(?:2[0-9]|3[0-9]|[4-9][0-9])b\b', model))
def get(path, timeout=6):
    with urlopen(OLLAMA + path, timeout=timeout) as r: return json.load(r)
def installed():
    global _tags
    if time.time() - _tags[0] > 60:
        try: _tags = (time.time(), {m['name'] for m in get('tags').get('models', [])})
        except Exception: _tags = (time.time(), _tags[1])
    return _tags[1]
def loaded():
    """Models Ollama has in memory now: [{name, vram_gb, expires}]. Cached for 5 seconds."""
    global _ps
    if time.time() - _ps[0] > 5:
        try:
            _ps = (time.time(), [dict(name=m.get('name', ''), vram_gb=round(m.get('size_vram', 0) / 1e9, 1), expires=m.get('expires_at', ''))
                                 for m in get('ps', 3).get('models', [])])
        except Exception: _ps = (time.time(), None)
    return _ps[1]
def choose(model):
    """The one place that decides which model actually runs."""
    tags = installed()
    if tags and model not in tags and large(model):
        if time.time() - _noted.get(model, 0) > 6 * 3600:      # once per 6 hours, not on every call or dashboard refresh
            _noted[model] = time.time()
            note(f'{model} is not installed. Using {FALLBACK}. Ask the owner before downloading it.', 'Info')
        return FALLBACK
    return model
def pick():
    if not waiting: return None
    now = time.time()
    small = [t for t in waiting if not large(t['model'])]
    if not small: return waiting[0]                      # 27B only when no fast-model work needs the GPU
    same = [t for t in small if t['model'] == last]
    old = [t for t in small if now - t['ts'] > STARVE]
    return (old or same or small)[0]
def oom(e):
    text = str(e)
    if isinstance(e, HTTPError):
        if not hasattr(e, '_body'):                       # the body can be read once; keep it for later checks
            try: e._body = e.read().decode('utf8', 'replace')
            except Exception: e._body = ''
        text += e._body
    return bool(re.search(r'(?i)out of memory|requires more system memory|cudaMalloc|insufficient memory|not enough memory', text))
def body_of(e):
    """First 200 characters of Ollama's error body (read once and kept on the exception)."""
    if isinstance(e, HTTPError):
        if not hasattr(e, '_body'):
            try: e._body = e.read().decode('utf8', 'replace')
            except Exception: e._body = ''
        try: return ' '.join(str(json.loads(e._body).get('error', e._body)).split())[:200]
        except Exception: return ' '.join(e._body.split())[:200]
    return ' '.join(str(e).split())[:200]
def describe(e):
    """'HTTP 400 · the prompt is longer than the context length…' for every Ollama failure."""
    if isinstance(e, HTTPError): return f'HTTP {e.code} · {body_of(e) or e.reason}'
    return f'{type(e).__name__} · {body_of(e)}'
def context_too_long(e):
    return isinstance(e, HTTPError) and e.code == 400 and bool(re.search(r'(?i)longer than the context|context length|too long', body_of(e)))
def post(path, payload, timeout):
    with urlopen(OLLAMA + path, json.dumps(payload).encode(), timeout=timeout) as r: return json.load(r)
KEEP, KEEP_LARGE = '30m', '5m'
RETRY_WAITS = (5, 20)          # owner: retry a failed model call twice (5 s, 20 s) before it counts as failed
def transient(e):
    if isinstance(e, HTTPError): return e.code >= 500 or e.code == 429
    return isinstance(e, (URLError, TimeoutError, ConnectionError))
def attempt(path, payload, timeout, agent=''):
    for k, wait in enumerate((0,) + RETRY_WAITS):
        if wait:
            note(f"Ollama call for agent {agent or '?'} failed · retry {k} of {len(RETRY_WAITS)} in {wait}s", 'Info'); time.sleep(wait)
        try: return post(path, payload, timeout)
        except Exception as e:
            if oom(e) or not transient(e) or k == len(RETRY_WAITS): raise
def timed_out(e):
    if isinstance(e, (TimeoutError, socket.timeout)): return True
    return isinstance(e, URLError) and isinstance(getattr(e, 'reason', None), (TimeoutError, socket.timeout))
def unload(model):
    try: post('generate', dict(model=model, keep_alive=0), 30)
    except Exception as e: note(f'Could not unload {model}: {describe(e)}', 'Info')
def warm(names):
    """Load 4B/9B back after 27B pushed them out, so the other agents stay fast."""
    for m in names:
        try: post('generate', dict(model=m, keep_alive=KEEP), 120)
        except Exception as e: note(f'Could not reload {m}: {describe(e)}', 'Info')
def run_large(model, payload, path, timeout, agent, ticket):
    before = [m['name'] for m in (loaded() or []) if not large(m['name'])] or [SMALL, MEDIUM]
    t0 = time.time()
    rec = dict(ts=int(t0), agent=agent, model=model, used=model, outcome='ok', seconds=0.0, load=0.0, gen=0.0, tokens=0, fallback=0.0)
    gone = False                 # 27B already unloaded (after a failure), so it is not unloaded twice
    try:
        try:
            r = post(path, dict(payload, model=model, keep_alive='10m'), LARGE_LIMIT)
            rec.update(seconds=time.time() - t0, load=r.get('load_duration', 0) / 1e9, gen=r.get('eval_duration', 0) / 1e9, tokens=r.get('eval_count', 0))
            return r
        except Exception as e:
            rec['seconds'] = time.time() - t0
            rec['outcome'] = (f'over {LARGE_LIMIT}s' if timed_out(e) else 'out of memory' if oom(e) else 'error · ' + describe(e))[:160]
            if timed_out(e): timed_out_prompts.add(prompt_key(agent, payload))
            unload(model); gone = True
            note(f'{model} for agent {agent or "?"}: {rec["outcome"]} after {rec["seconds"]:.0f}s. Retried with {FALLBACK}.', 'Info')
            rec['used'] = ticket['used'] = FALLBACK
            t1 = time.time()
            try: return attempt(path, dict(payload, model=FALLBACK, keep_alive=KEEP), timeout, agent)
            finally: rec['fallback'] = time.time() - t1
    finally:
        if not any(large(t['model']) for t in waiting):          # more 27B work queued: keep it loaded for that
            if not gone: unload(model)
            warm(before)
        rec = {k: round(v, 1) if isinstance(v, float) else v for k, v in rec.items()}
        large_log.append(rec); del large_log[:-50]
        if recorder:
            try: recorder(rec)
            except Exception: pass
directive_hook = None    # owner commands: adds the agent's standing directives to its prompt (commands.inject)
base_hook = None         # standards.hook(desk): the standards block + owner-approved notes/answers for this agent
escalation_hook = None   # standards.from_model: raises an escalation the model asked for
def run(model, payload, path='generate', timeout=90, agent=''):
    """Run one Ollama request. payload must not include 'model'; it is set here.
    Every generate/chat call starts with the owner's work standards (standards.BASE, in code: agents cannot change it),
    then the agent's active owner orders, then the caller's own playbook prompt."""
    if directive_hook:
        try: payload = directive_hook(agent, payload)
        except Exception: pass
    if path != 'embed':
        try: payload = base_hook(agent, payload)
        except Exception:
            import standards
            payload = standards.hook(None)(None, payload) if 'prompt' in payload or 'messages' in payload else payload
    r = _run(model, payload, path, timeout, agent)
    if escalation_hook and path != 'embed':
        try: escalation_hook(agent, payload, r)
        except Exception: pass
    return r
def prompt_key(agent, payload):
    material = json.dumps([agent, payload.get('prompt'), payload.get('messages')], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(material.encode('utf8')).hexdigest()
def _run(model, payload, path='generate', timeout=90, agent=''):
    model = choose(model)
    if large(model) and prompt_key(agent, payload) in timed_out_prompts:
        model = FALLBACK
    ticket = dict(model=model, agent=agent, ts=time.time())
    global busy, last
    with cond:
        waiting.append(ticket)
        while busy is not None or pick() is not ticket: cond.wait(1)
        waiting.remove(ticket); busy = ticket; ticket['started'] = time.time()
    used = ticket['used'] = model
    try:
        if large(model) and path == 'generate':
            try: return run_large(model, payload, path, timeout, agent, ticket)
            except Exception as e:
                s = stats.setdefault(ticket['used'], dict(calls=0, seconds=0.0, errors=0)); s['errors'] += 1
                note(f"Ollama call failed · {ticket['used']} · agent {agent or '?'} · {describe(e)}"); raise
            finally: used = ticket['used']
        try:
            if path == 'generate': payload = dict(payload, keep_alive=KEEP_LARGE if large(model) else KEEP)   # owner: 4B and 9B stay loaded
            return attempt(path, dict(payload, model=model), timeout, agent)
        except Exception as e:
            if large(model) and oom(e):
                note(f'{model} ran out of memory for agent {agent or "?"}. Retried with {FALLBACK}.')
                used = FALLBACK
                return post(path, dict(payload, model=FALLBACK), timeout)
            s = stats.setdefault(model, dict(calls=0, seconds=0.0, errors=0)); s['errors'] += 1
            note(f"Ollama call failed · {model} · agent {agent or '?'} · {describe(e)}")     # owner: status + first 200 characters of the error body
            raise
    finally:
        s = stats.setdefault(used, dict(calls=0, seconds=0.0, errors=0))
        s['calls'] += 1; s['seconds'] += time.time() - ticket['started']
        with cond:
            busy = None; last = used; cond.notify_all()
def report():
    with cond:
        queue = [dict(model=t['model'], agent=t['agent'], waiting=int(time.time() - t['ts'])) for t in waiting]
        running = dict(model=busy['model'], agent=busy['agent'], seconds=int(time.time() - busy.get('started',busy['ts']))) if busy else None
    return dict(loaded=loaded(), installed=sorted(installed()), running=running, queue=queue, last=last,
                stats={k: dict(v, seconds=round(v['seconds'], 1)) for k, v in stats.copy().items()}, events=events[-10:], largeLimit=LARGE_LIMIT,
                large=LARGE, largeInstalled=LARGE in installed())

# Owner 13 Dec (voices / images): the voice and image models need the GPU. gpu_hold takes the same slot an Ollama call takes,
# so no Ollama call starts while it is held, and unloads every Ollama model first so the 16 GB are free. Released on exit.
media = None                   # dict(label, ts) while voice or image models hold the GPU
from contextlib import contextmanager
@contextmanager
def gpu_hold(label, wait=600):
    global busy, media, _ps
    ticket = dict(model='(voice/image models)', agent=label, ts=time.time())
    end = time.time() + wait
    with cond:
        while busy is not None:
            if time.time() > end: raise RuntimeError('The GPU is busy with an Ollama call. Try again in a minute.')
            cond.wait(1)
        ticket['started'] = time.time()
        busy = ticket; media = dict(label=label, ts=ticket['started'])
    try:
        for m in (loaded() or []):
            unload(m['name'])
        _ps = (0, [])
        yield
    finally:
        with cond:
            busy = None; media = None; cond.notify_all()
