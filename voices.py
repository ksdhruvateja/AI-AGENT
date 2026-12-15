"""Voice Library (owner 13 Dec 2026): Settings -> Voices.

Engines (all local, free, licences checked and logged in BUILD-LOG.md):
  Kokoro-82M (Apache-2.0)  main library, every English voice; speed; pitch by post-processing.
  Chatterbox (MIT)         expressive versions with energy (exaggeration); every file carries Resemble's inaudible PerTh watermark.
  Piper (GPL engine; voices CC0 / public domain / CC BY 4.0 only)  backup, single and multi-speaker English models.
Pitch is applied for every engine after rendering (ffmpeg), loudness is normalised to -16 LUFS.

Rules enforced here, not by prompts:
  - No cloning of a real person. Chatterbox references are only the built-in default voice, clips this app rendered from a
    built-in voice, or a consent recording the owner uploaded WITH written permission and then approved.
  - Agents may only SUGGEST a voice for an item; the owner approves. The default per company + platform + video type is the owner's.
  - Agent 25 checks voiceover audio (clipping, clicks, silences, volume, pace, script) before an item reaches the owner.
  - Voice and image models run in a separate process (media-env) while models.gpu_hold keeps every Ollama model unloaded.
"""
import local_paths
import array, json, os, re, subprocess, sys, tempfile, threading, time, wave
from pathlib import Path

MEDIA_PY = os.environ.get('OMNI_MEDIA_PY', str((local_paths.MODELS / 'media-env/Scripts/python.exe')))
WORKER = Path(__file__).with_name('media_worker.py')
SAMPLE = ("Hi there! I'm so glad you're here. At OmniDesk, we build custom software and smart automation "
          "that make your day easier. Let's make something amazing together!")
REF_TEXT = ("Welcome! Today I'll show you something really useful. It's quick, it's simple, and I think you're going to love it. "
            "Let's take a look at how it works, step by step.")
TAGS = ['warm', 'sweet', 'enthusiastic', 'calm', 'professional', 'young-sounding', 'mature', 'American', 'British', 'cute', 'bright', 'soft', 'deep']
VIDEO_KINDS = {'instagram': ['Reels', 'Stories'], 'facebook': ['Video', 'Reels'], 'linkedin': ['Video'],
               'youtube': ['Tutorials', 'Shorts', 'Long videos'], 'x': ['Video'], 'reddit': [], 'seo': []}
ENGINE_NOTE = {'kokoro': 'Kokoro · Apache-2.0', 'chatterbox': 'Chatterbox · MIT · inaudible watermark', 'piper': 'Piper (backup)'}

def _k(model, name, gender, accent, grade, tags=()):
    return dict(key='k-' + model, engine='kokoro', model=model, speaker=None, ref=None, name=name, gender=gender, accent=accent,
                grade=grade, tags=list(tags), license='Apache-2.0', credit='', backup=False, energy=False)
def _p(model, name, gender, accent, lic, credit='', speaker=None, key=None):
    return dict(key=key or 'p-' + model.split('-')[1], engine='piper', model=model, speaker=speaker, ref=None, name=name, gender=gender,
                accent=accent, grade='', tags=[], license=lic, credit=credit, backup=True, energy=True)
def _c(key, name, gender, accent, ref_voice, note):
    return dict(key=key, engine='chatterbox', model='chatterbox', speaker=None, ref=ref_voice, name=name, gender=gender, accent=accent,
                grade='', tags=[], license='MIT (watermarked)', credit=note, backup=False, energy=True)

# Grades are Kokoro's own (VOICES.md). Tags start with accent only; the owner tags by ear and the preview analysis adds
# pitch-based tags (young-sounding / mature, enthusiastic / calm), marked as estimated.
CATALOG = [
    _k('af_heart', 'Heart', 'female', 'American', 'A'), _k('af_bella', 'Bella', 'female', 'American', 'A-'),
    _k('af_nicole', 'Nicole', 'female', 'American', 'B-'), _k('af_aoede', 'Aoede', 'female', 'American', 'C+'),
    _k('af_kore', 'Kore', 'female', 'American', 'C+'), _k('af_sarah', 'Sarah', 'female', 'American', 'C+'),
    _k('af_alloy', 'Alloy', 'female', 'American', 'C'), _k('af_nova', 'Nova', 'female', 'American', 'C'),
    _k('af_sky', 'Sky', 'female', 'American', 'C-'), _k('af_jessica', 'Jessica', 'female', 'American', 'D'),
    _k('af_river', 'River', 'female', 'American', 'D'),
    _k('bf_emma', 'Emma', 'female', 'British', 'B-'), _k('bf_isabella', 'Isabella', 'female', 'British', 'C'),
    _k('bf_alice', 'Alice', 'female', 'British', 'D'), _k('bf_lily', 'Lily', 'female', 'British', 'D'),
    _c('c-default', 'Chatterbox Classic', 'female', 'American', None, "Chatterbox's built-in voice"),
    _c('c-heart', 'Heart · Expressive', 'female', 'American', 'k-af_heart', 'Chatterbox styled on the built-in Kokoro voice Heart'),
    _c('c-bella', 'Bella · Expressive', 'female', 'American', 'k-af_bella', 'Chatterbox styled on the built-in Kokoro voice Bella'),
    _c('c-emma', 'Emma · Expressive', 'female', 'British', 'k-bf_emma', 'Chatterbox styled on the built-in Kokoro voice Emma'),
    _c('c-nicole', 'Nicole · Expressive', 'female', 'American', 'k-af_nicole', 'Chatterbox styled on the built-in Kokoro voice Nicole'),
    _p('en_US-kristin-medium', 'Kristin', 'female', 'American', 'Public domain (LibriVox)'),
    _p('en_US-ljspeech-medium', 'Linda (LJ Speech)', 'female', 'American', 'Public domain'),
    _p('en_US-kathleen-medium', 'Kathleen', 'female', 'American', 'CC0 (base model CC BY 4.0)', 'Base model: NVIDIA Hi-Fi TTS, CC BY 4.0'),
    _p('en_GB-cori-medium', 'Cori', 'female', 'British', 'CC BY 4.0', 'Voice data: NVIDIA Hi-Fi TTS, CC BY 4.0'),
    _p('en_GB-alba-medium', 'Alba', 'female', 'British (Scottish)', 'CC BY 4.0', 'Voice data: CC BY 4.0, see model card'),
    _k('am_michael', 'Michael', 'male', 'American', 'C+'), _k('am_fenrir', 'Fenrir', 'male', 'American', 'C+'),
    _k('am_puck', 'Puck', 'male', 'American', 'C+'), _k('bm_george', 'George', 'male', 'British', 'C'),
    _k('bm_fable', 'Fable', 'male', 'British', 'C'),
    _p('en_US-norman-medium', 'Norman', 'male', 'American', 'Public domain'),
    _p('en_US-john-medium', 'John', 'male', 'American', 'Public domain'),
    _p('en_US-joe-medium', 'Joe', 'male', 'American', 'CC0'),
]
for v in CATALOG:
    v['tags'] = [v['accent'].split()[0]]
MULTI = {   # multi-speaker Piper backup models: speakers are added by the scan (gender estimated from pitch)
    'en_GB-vctk-medium': dict(name='VCTK', accent='British', license='CC BY 4.0', credit='CSTR VCTK Corpus, University of Edinburgh, CC BY 4.0', speakers=109),
    'en_GB-aru-medium': dict(name='ARU', accent='British', license='CC BY 4.0', credit='ARU speech corpus, CC BY 4.0', speakers=12),
    'en_US-libritts-high': dict(name='LibriTTS', accent='American', license='CC BY 4.0', credit='LibriTTS corpus, CC BY 4.0', speakers=904),
}
STARTERS = [('Bright Host', 'c-bella', 1.08, 0.7, 1), ('Warm Explainer', 'k-af_heart', 0.95, 0.5, 0)]

def need(cond, msg):
    if not cond: raise ValueError(msg)
def now(): return int(time.time())
def home(a, *parts):
    p = Path(a.HOME) / 'voices' / Path(*parts) if parts else Path(a.HOME) / 'voices'
    (p.parent if p.suffix else p).mkdir(parents=True, exist_ok=True); return p

def setup(c):
    c.executescript("""
    create table if not exists voice_meta(key text primary key, tags text default '[]', auto_tags text default '[]', favorite integer default 0,
        hidden integer default 0, gender_est text default '', f0 real default 0, f0_spread real default 0, preview integer default 0, checks text default '[]');
    create table if not exists voice_extra(key text primary key, engine text, model text, speaker integer, name text, gender text, accent text,
        license text, credit text, ref text default '', consent_id integer default 0, created integer);
    create table if not exists voice_presets(id integer primary key, name text unique, voice text, speed real default 1.0, energy real default 0.5,
        pitch real default 0, note text default '', starter integer default 0, preview integer default 0, created integer, updated integer);
    create table if not exists voice_defaults(company_id integer, platform text, kind text, preset_id integer, set_by text, ts integer,
        primary key(company_id, platform, kind));
    create table if not exists voice_suggestions(id integer primary key, company_id integer, content_id integer, platform text, kind text,
        preset_id integer, voice text, agent text, reason text, status text default 'Suggested', decided integer default 0, owner_note text default '', created integer);
    create table if not exists voice_consent(id integer primary key, label text, speaker text, statement text, audio text, permission text,
        status text default 'Awaiting owner', created integer, decided integer default 0, note text default '');
    create table if not exists voice_jobs(id integer primary key, kind text, label text, status text default 'Queued', total integer default 0,
        done integer default 0, error text default '', created integer, finished integer default 0);
    create table if not exists voice_pron(company_id integer primary key, say_as text, updated integer);
    """)
    cols = [r[1] for r in c.execute('pragma table_info(content)')]
    if cols and 'voice' not in cols: c.execute("alter table content add column voice text default ''")
    if not c.execute('select 1 from voice_presets where starter=1').fetchone() and not c.execute('select 1 from voice_presets').fetchone():
        for name, v, sp, en, _ in STARTERS:
            c.execute('insert into voice_presets(name,voice,speed,energy,pitch,note,starter,created,updated) values(?,?,?,?,0,?,1,?,?)',
                      (name, v, sp, en, 'Starter preset: tune it and save', now(), now()))

# ---------- catalogue ----------
def voice(c, key):
    for v in CATALOG:
        if v['key'] == key: return dict(v)
    r = c.execute('select * from voice_extra where key=?', (str(key),)).fetchone()
    need(r, 'No such voice')
    if r['consent_id']:
        k = c.execute('select status from voice_consent where id=?', (r['consent_id'],)).fetchone()
        need(k and k['status'] == 'Approved', 'This consent voice is not approved')
    return dict(key=r['key'], engine=r['engine'], model=r['model'], speaker=r['speaker'], ref=r['ref'] or None, name=r['name'], gender=r['gender'],
                accent=r['accent'], grade='', tags=[(r['accent'] or 'American').split()[0]], license=r['license'], credit=r['credit'],
                backup=r['engine'] == 'piper', energy=r['engine'] != 'kokoro', consent=bool(r['consent_id']))

def library(c):
    out = []
    extra = [r['key'] for r in c.execute('select key from voice_extra')]
    for key in [v['key'] for v in CATALOG] + extra:
        try: v = voice(c, key)
        except ValueError: continue
        m = c.execute('select * from voice_meta where key=?', (key,)).fetchone()
        if m:
            own = json.loads(m['tags'] or '[]')
            v.update(tags=own or v['tags'], auto_tags=json.loads(m['auto_tags'] or '[]'), favorite=bool(m['favorite']), hidden=bool(m['hidden']),
                     gender_est=m['gender_est'], f0=m['f0'], preview=m['preview'], checks=json.loads(m['checks'] or '[]'))
        else:
            v.update(auto_tags=[], favorite=False, hidden=False, gender_est='', f0=0, preview=0, checks=[])
        v['note'] = ENGINE_NOTE[v['engine']]
        out.append(v)
    return out

def counts(lib):
    vis = [v for v in lib if not v.get('hidden')]
    return dict(female=sum(1 for v in vis if (v.get('gender_est') or v['gender']) == 'female'),
                male=sum(1 for v in vis if (v.get('gender_est') or v['gender']) == 'male'), total=len(vis))

def set_meta(c, key, **kw):
    voice(c, key)
    c.execute('insert or ignore into voice_meta(key) values(?)', (key,))
    for k, v in kw.items():
        need(k in ('tags', 'auto_tags', 'favorite', 'hidden', 'gender_est', 'f0', 'f0_spread', 'preview', 'checks'), 'Unknown field')
        c.execute(f'update voice_meta set {k}=? where key=?', (json.dumps(v) if isinstance(v, list) else v, key))

def set_tags(c, key, tags):
    tags = [t for t in dict.fromkeys(str(t).strip() for t in (tags or [])) if t][:12]
    need(all(re.fullmatch(r"[A-Za-z][A-Za-z \-']{0,23}", t) for t in tags), 'Tags are short words')
    set_meta(c, key, tags=tags); return tags

# ---------- presets, defaults, suggestions ----------
def clamp(v, lo, hi, d):
    try: return max(lo, min(hi, float(v)))
    except (TypeError, ValueError): return d

def save_preset(c, name, key, speed=1.0, energy=0.5, pitch=0.0, note='', pid=0):
    name = re.sub(r'\s+', ' ', str(name or '')).strip()[:40]; need(name, 'Name the preset, e.g. "Bright Host"')
    v = voice(c, key)
    vals = (name, key, clamp(speed, 0.7, 1.35, 1.0), clamp(energy, 0.0, 1.0, 0.5) if v['energy'] else 0.5, clamp(pitch, -4, 4, 0.0), str(note)[:200], now())
    clash = c.execute('select id from voice_presets where name=? and id!=?', (name, int(pid or 0))).fetchone(); need(not clash, 'A preset with this name exists')
    if pid:
        need(c.execute('select 1 from voice_presets where id=?', (int(pid),)).fetchone(), 'No such preset')
        c.execute('update voice_presets set name=?,voice=?,speed=?,energy=?,pitch=?,note=?,updated=?,starter=0,preview=0 where id=?', vals + (int(pid),)); return int(pid)
    return c.execute('insert into voice_presets(name,voice,speed,energy,pitch,note,updated,created) values(?,?,?,?,?,?,?,?)', vals + (now(),)).lastrowid

def presets(c):
    return [dict(r) for r in c.execute('select * from voice_presets order by starter desc, name')]

def preset(c, pid):
    r = c.execute('select * from voice_presets where id=?', (int(pid or 0),)).fetchone(); need(r, 'No such preset'); return r

def delete_preset(c, pid):
    preset(c, pid)
    need(not c.execute('select 1 from voice_defaults where preset_id=?', (int(pid),)).fetchone(), 'This preset is a default for a company. Change the default first.')
    c.execute('delete from voice_presets where id=?', (int(pid),))

def set_default(c, cid, platform, kind, pid, actor='owner'):
    need(actor == 'owner', 'Only the owner sets default voices')
    import marketing as mk
    mk.company(c, cid); need(kind in VIDEO_KINDS.get(platform, []), 'Unknown platform or video type')
    if not pid:
        c.execute('delete from voice_defaults where company_id=? and platform=? and kind=?', (int(cid), platform, kind))
    else:
        preset(c, pid)
        c.execute('insert or replace into voice_defaults values(?,?,?,?,?,?)', (int(cid), platform, kind, int(pid), actor, now()))
    mk.audit(c, actor, 'default voice', cid, f'{platform} {kind}', '', f'preset {pid or "none"}')

def defaults(c, cid):
    return {f"{r['platform']}|{r['kind']}": r['preset_id'] for r in c.execute('select * from voice_defaults where company_id=?', (int(cid),))}

def suggest(c, cid, content_id, pid=0, key='', reason='', agent=''):
    """Agents only suggest. Nothing is used until the owner approves (or it is already the owner's default)."""
    import marketing as mk
    x = mk.item(c, cid, content_id)
    if pid: preset(c, pid)
    else: voice(c, key)
    need(str(reason).strip(), 'Say why this voice fits')
    c.execute("update voice_suggestions set status='Replaced' where content_id=? and status='Suggested'", (x['id'],))
    return c.execute('insert into voice_suggestions(company_id,content_id,platform,kind,preset_id,voice,agent,reason,created) values(?,?,?,?,?,?,?,?,?)',
                     (int(cid), x['id'], x['platform'], x['ctype'], int(pid or 0), str(key or ''), str(agent)[:10], str(reason)[:300], now())).lastrowid

def decide_suggestion(c, sid, decision, note='', actor='owner'):
    need(actor == 'owner', 'Only the owner approves voices')
    need(decision in ('approve', 'reject'), 'Approve or reject')
    import marketing as mk
    s = c.execute("select * from voice_suggestions where id=? and status='Suggested'", (int(sid),)).fetchone(); need(s, 'Nothing waiting')
    c.execute('update voice_suggestions set status=?,decided=?,owner_note=? where id=?', ('Approved' if decision == 'approve' else 'Rejected', now(), str(note)[:300], s['id']))
    if decision == 'approve':
        c.execute('update content set voice=? where id=? and company_id=?', (f"preset:{s['preset_id']}" if s['preset_id'] else f"voice:{s['voice']}", s['content_id'], s['company_id']))
    mk.audit(c, actor, f'voice {decision}d', s['company_id'], f"item {s['content_id']}", note)

def kind_of(platform, ctype):
    kinds = VIDEO_KINDS.get(platform, [])
    m = {'reel': 'Reels', 'story': 'Stories', 'short': 'Shorts', 'video': 'Long videos' if platform == 'youtube' else 'Video'}
    k = m.get(ctype, '')
    return k if k in kinds else (kinds[0] if kinds else '')

def approved_voice(c, x):
    """The voice the owner approved for this item: an approved suggestion, else the company + platform + type default. None = not approved."""
    if x['voice'] and c.execute("select 1 from voice_suggestions where content_id=? and status='Approved'", (x['id'],)).fetchone():
        return x['voice']
    pid = defaults(c, x['company_id']).get(f"{x['platform']}|{kind_of(x['platform'], x['ctype'])}")
    return f'preset:{pid}' if pid else None

# ---------- consent voices ----------
def add_consent(a, c, label, speaker, statement, audio_name, audio, perm_name, perm):
    """A voice made from a recording needs the speaker's written permission (document) AND the owner's approval."""
    label = str(label or '').strip()[:40]; speaker = str(speaker or '').strip()[:80]; statement = str(statement or '').strip()
    need(label and speaker, 'Name the voice and the speaker')
    need(len(statement) >= 40 and re.search(r'(?i)\b(consent|permission|agree)', statement), 'Type the written permission statement the speaker signed')
    need(Path(audio_name).suffix.lower() in ('.wav', '.mp3', '.flac', '.m4a'), 'Recording must be WAV, MP3, FLAC or M4A')
    need(Path(perm_name).suffix.lower() in ('.pdf', '.png', '.jpg', '.jpeg'), 'Permission must be a signed PDF or photo')
    need(len(audio) > 20000 and len(perm) > 1000, 'Upload both the recording and the signed permission')
    cid = c.execute('insert into voice_consent(label,speaker,statement,created) values(?,?,?,?)', (label, speaker, statement[:2000], now())).lastrowid
    d = home(a, 'consent', str(cid))
    ap = d / ('recording' + Path(audio_name).suffix.lower()); ap.write_bytes(audio)
    pp = d / ('permission' + Path(perm_name).suffix.lower()); pp.write_bytes(perm)
    c.execute('update voice_consent set audio=?,permission=? where id=?', (str(ap), str(pp), cid))
    import marketing as mk; mk.audit(c, 'owner', 'consent voice uploaded', 0, label, '', speaker)
    return cid

def decide_consent(c, cid, decision, note='', actor='owner'):
    need(actor == 'owner', 'Only the owner approves consent voices')
    r = c.execute('select * from voice_consent where id=?', (int(cid),)).fetchone(); need(r, 'No such recording')
    need(decision in ('approve', 'revoke'), 'Approve or revoke')
    key = f'consent-{r["id"]}'
    if decision == 'approve':
        need(r['status'] in ('Awaiting owner', 'Revoked'), 'Already approved')
        c.execute("update voice_consent set status='Approved',decided=?,note=? where id=?", (now(), str(note)[:300], r['id']))
        c.execute('insert or replace into voice_extra(key,engine,model,speaker,name,gender,accent,license,credit,ref,consent_id,created) values(?,?,?,?,?,?,?,?,?,?,?,?)',
                  (key, 'chatterbox', 'chatterbox', None, r['label'] + ' (consent)', 'unknown', 'American', 'Owner-held consent',
                   f"Recorded by {r['speaker']} with written permission", r['audio'], r['id'], now()))
    else:
        c.execute("update voice_consent set status='Revoked',decided=?,note=? where id=?", (now(), str(note)[:300], r['id']))
    import marketing as mk; mk.audit(c, actor, f'consent voice {decision}d', 0, r['label'], note)

# ---------- rendering (GPU) ----------
_run_lock = threading.Lock()

def _ffmpeg():
    try:
        import media; return media.ffmpeg()
    except Exception: return ''

def post_process(src, dst, pitch=0.0):
    """Pitch (semitones, all engines) + loudness to -16 LUFS. Without ffmpeg the raw file is kept."""
    ff = _ffmpeg()
    if not ff:
        Path(dst).write_bytes(Path(src).read_bytes()); return
    sr = wave.open(str(src)).getframerate()
    f = 2 ** (float(pitch or 0) / 12)
    chain = (f'asetrate={int(sr * f)},aresample={sr},atempo={1 / f:.5f},' if abs(f - 1) > 1e-3 else '') + 'loudnorm=I=-16:TP=-1.5:LRA=11'
    subprocess.run([ff, '-y', '-loglevel', 'error', '-i', str(src), '-af', chain, '-ar', str(sr), '-ac', '1', str(dst)],
                   check=True, timeout=120, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))

def run_worker(jobs, timeout=1800):
    """Runs media_worker.py in media-env. Separate so tests replace it."""
    need(Path(MEDIA_PY).is_file(), 'Voice models are not installed (media-env missing)')
    with tempfile.NamedTemporaryFile('w', suffix='.json', delete=False, encoding='utf-8') as f:
        json.dump(dict(jobs=jobs), f); jf = f.name
    try:
        p = subprocess.run([MEDIA_PY, '-I', str(WORKER), jf], capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        res = [json.loads(l) for l in p.stdout.splitlines() if l.startswith('{')]
        if not res: raise RuntimeError((p.stderr or 'The voice worker stopped')[-300:])
        return res
    finally:
        os.unlink(jf)

def _job(v, text, out, speed, energy, ref_path=None):
    j = dict(op='tts', engine=v['engine'], model=v['model'], speaker=v['speaker'], text=text, out=str(out), speed=speed)
    if v['engine'] != 'kokoro': j['energy'] = energy
    if ref_path: j['ref'] = str(ref_path)
    return j

def render(a, items, label='voices'):
    """items: [dict(key, text, out, speed, energy, pitch)] -> [dict(out, ok, error, stats)]. Holds the GPU (Ollama unloaded) for the batch."""
    import models
    raw_dir = home(a, 'raw'); jobs, plan = [], []
    with a.db() as c:
        refs = {}
        for it in items:
            v = voice(c, it['key'])
            ref = None
            if v['engine'] == 'chatterbox' and v['ref']:
                if str(v['ref']).startswith('k-'):            # styled on a built-in Kokoro voice: render its reference clip first
                    ref = home(a, 'refs') / f"{v['ref']}.wav"
                    if not ref.is_file() and v['ref'] not in refs:
                        refs[v['ref']] = ref; jobs.append(_job(voice(c, v['ref']), REF_TEXT, ref, 1.0, 0.5))
                else:
                    ref = Path(v['ref'])                         # approved consent recording (voice() refused it otherwise)
            raw = raw_dir / (Path(it['out']).stem + '.raw.wav')
            jobs.append(_job(v, it['text'], raw, clamp(it.get('speed'), 0.7, 1.35, 1.0), clamp(it.get('energy'), 0, 1, 0.5), ref))
            plan.append((it, raw))
    with _run_lock, models.gpu_hold(label):
        res = {r['out']: r for r in run_worker(jobs)}
    out = []
    for it, raw in plan:
        r = res.get(str(raw)) or dict(ok=False, error='No result')
        if r.get('ok'):
            try:
                post_process(raw, it['out'], it.get('pitch', 0)); r = dict(ok=True, stats=audio_stats(it['out']))
            except Exception as e: r = dict(ok=False, error=f'Post-processing failed: {type(e).__name__}')
            finally:
                try: os.unlink(raw)
                except OSError: pass
        out.append(dict(r, out=str(it['out'])))
    return out

def start_job(a, kind, label, items, after=None):
    with a.db() as c:
        need(not c.execute("select 1 from voice_jobs where status in ('Queued','Running')").fetchone(), 'A voice job is already running')
        jid = c.execute('insert into voice_jobs(kind,label,status,total,created) values(?,?,?,?,?)', (kind, label, 'Running', len(items), now())).lastrowid
    def go():
        err = ''
        try:
            res = render(a, items, label)
            if after: after(res)
            bad = [r for r in res if not r.get('ok')]
            err = f"{len(bad)} of {len(res)} failed: {bad[0].get('error', '')}"[:300] if bad else ''
        except Exception as e:
            err = f'{type(e).__name__}: {e}'[:300]
        with a.db() as c:
            c.execute('update voice_jobs set status=?,done=total,error=?,finished=? where id=?', ('Failed' if err and 'failed' not in err else ('Done with problems' if err else 'Done'), err, now(), jid))
    threading.Thread(target=go, daemon=True).start()
    return jid

def preview_path(a, key): return home(a, 'previews') / f'{key}.wav'
def preset_path(a, pid): return home(a, 'presets') / f'preset-{int(pid)}.wav'
def try_path(a): return home(a, 'try') / 'try.wav'

def previews_job(a, keys=None):
    with a.db() as c:
        keys = keys or [v['key'] for v in library(c) if not v.get('hidden')]
        items = [dict(key=k, text=SAMPLE, out=str(preview_path(a, k)), speed=1.0, energy=0.5, pitch=0) for k in keys]
    def after(res):
        with a.db() as c:
            for it, r in zip(items, res):
                if r.get('ok'): set_meta(c, it['key'], preview=now(), checks=audio_check(r['out'], SAMPLE, 'OmniDesk'))
    return start_job(a, 'previews', f'{len(items)} voice previews', items, after)

def analyse_job(a):
    """Pitch analysis of the previews in media-env (numpy): gender estimate + pitch-based tags, marked as estimated."""
    with a.db() as c:
        keys = [r['key'] for r in c.execute('select key from voice_meta where preview>0')]
    files = [str(preview_path(a, k)) for k in keys]
    import models
    with models.gpu_hold('voice analysis', wait=60):
        res = run_worker([dict(op='analyse', out=f) for f in files], timeout=600)
    with a.db() as c:
        for k, r in zip(keys, res):
            if r.get('ok') and r.get('f0'):
                f0, sp = r['f0'], r.get('spread', 0)
                v = voice(c, k)                                     # documented gender wins; the estimate is only for unknown speakers
                fem = v['gender'] == 'female' or (v['gender'] in ('unknown', '') and f0 >= 160)
                hi, lo = (205, 155) if fem else (128, 110)          # pitch tags relative to the voice's own range
                tags = (['young-sounding'] if f0 >= hi else ['mature'] if f0 <= lo else []) + (['enthusiastic'] if sp >= 3.6 else ['calm'] if sp <= 2.3 else [])
                set_meta(c, k, f0=f0, f0_spread=sp, gender_est=('female' if f0 >= 160 else 'male') if v['gender'] in ('unknown', '') else '', auto_tags=tags)
    return len(res)

def scan_multi(a, model, limit=24):
    """Adds speakers of a multi-speaker Piper model as backup voices; gender is estimated from pitch after previewing."""
    need(model in MULTI, 'Unknown multi-speaker model')
    m = MULTI[model]
    with a.db() as c:
        for s in range(min(limit, m['speakers'])):
            c.execute('insert or ignore into voice_extra(key,engine,model,speaker,name,gender,accent,license,credit,created) values(?,?,?,?,?,?,?,?,?,?)',
                      (f'p-{model.split("-")[1]}-{s}', 'piper', model, s, f"{m['name']} speaker {s}", 'unknown', m['accent'], m['license'], m['credit'], now()))
    return previews_job(a, [f'p-{model.split("-")[1]}-{s}' for s in range(min(limit, m['speakers']))])

# ---------- Agent 25 checks (stdlib, no models) ----------
def audio_stats(path):
    w = wave.open(str(path)); sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
    need(sw == 2, 'Only 16-bit audio is checked'); data = array.array('h', w.readframes(n)); w.close()
    if sys.byteorder == 'big': data.byteswap()
    if ch > 1: data = data[::ch]
    if not data: return dict(seconds=0.0, peak_db=-120.0, rms_db=-120.0, clip=0.0, clicks=0, cut=False, lead=0.0, trail=0.0, gap=0.0)
    import math
    win = max(1, sr // 50)                                    # 20 ms windows
    levels = []
    for i in range(0, len(data), win):
        seg = data[i:i + win]; levels.append(math.sqrt(sum(x * x for x in seg) / len(seg)) / 32768 if seg else 0)
    db = [20 * math.log10(l) if l > 1e-6 else -120 for l in levels]
    voiced = [l for l, d in zip(levels, db) if d > -40]
    rms = math.sqrt(sum(l * l for l in voiced) / len(voiced)) if voiced else 0
    loud = [i for i, d in enumerate(db) if d > -45]
    gap = run = 0
    for d in db[loud[0]:loud[-1] + 1] if loud else []:
        run = run + 1 if d <= -45 else 0; gap = max(gap, run)
    peak = max(abs(min(data)), abs(max(data)))
    # Pops: a big jump while the audio is quiet (TTS glitches and digital clicks); speech consonants happen in loud windows.
    clicks = 0
    for k in range(len(levels)):
        seg = data[k * win:(k + 1) * win + 1]
        if len(seg) > 10 and sorted(abs(x) for x in seg)[int(len(seg) * 0.9)] < 600:   # quiet window (90% of samples under about -35 dBFS)
            base, nb = k * win, max(8, sr // 200)                                # a pop is quiet 5 ms before AND after (a word starting is not)
            if any(abs(seg[j + 1] - seg[j]) > 8000 and max(map(abs, data[max(0, base + j - nb):base + j] or [0])) < 2500
                   and max(map(abs, data[base + j + 3:base + j + 3 + nb] or [0])) < 2500 for j in range(len(seg) - 1)): clicks += 1
    cut = db[-1] > -30 if db else False                      # audio stops mid-sound
    return dict(seconds=round(len(data) / sr, 2), peak_db=round(20 * math.log10(max(peak, 1) / 32768), 1), rms_db=round(20 * math.log10(rms), 1) if rms else -120.0,
                clip=round(sum(1 for x in data if abs(x) >= 32600) / len(data), 5), clicks=clicks, cut=cut,
                lead=round((loud[0] if loud else len(db)) / 50, 2), trail=round((len(db) - 1 - loud[-1]) / 50 if loud else 0, 2), gap=round(gap / 50, 2))

def script_check(text):
    """Problems that make a voiceover sound written instead of spoken. Empty list = reads naturally."""
    t = str(text or '').strip(); p = []
    if not t: return ['No script']
    sents = [s for s in re.split(r'(?<=[.!?])\s+', t) if s.strip()]
    lens = [len(s.split()) for s in sents]
    if lens and sum(lens) / len(lens) > 14: p.append('Sentences are long for speaking (average over 14 words)')
    if lens and max(lens) > 22: p.append('One sentence is too long to say in one breath (over 22 words)')
    if len(t.split()) > 25 and not re.search(r"(?i)\b\w+'(?:s|re|ll|ve|d|m|t)\b", t): p.append('No contractions (say "we\'re", "it\'s", "you\'ll")')
    if re.search(r'https?://|www\.|\S+@\S+\.\w+', t): p.append('A web or email address is written out; say it the way you speak it')
    if re.search(r'[#*•|\[\]{}<>]|^\s*[-\d]+[.)]\s', t, re.M): p.append('Symbols, bullets or hashtags would be read aloud')
    if re.search(r'[\U0001F300-\U0001FAFF\u2600-\u27BF]', t): p.append('Emoji would be read aloud or skipped')
    if not re.search(r"!|\b(?:love|amazing|excited|easy|great|let's|you'll|imagine|ready)\b", t, re.I): p.append('Little enthusiasm in the wording')
    return p

def audio_check(path, script, company_name, say_as=''):
    s = audio_stats(path); words = len(str(script or '').split())
    wpm = words / (s['seconds'] / 60) if s['seconds'] > 0.5 else 0
    sc = script_check(script)
    name_ok = bool(company_name) and (company_name.lower() in str(script).lower() or (say_as and say_as.lower() in str(script).lower()))
    return [dict(ok=s['seconds'] > 0.5, label=f"Audio plays ({s['seconds']} s)"),
            dict(ok=s['clip'] < 0.0005 and s['peak_db'] <= -0.3, label=f"No clipping (peak {s['peak_db']} dBFS)"),
            dict(ok=s['clicks'] == 0 and not s['cut'], label=f"No pops or glitches ({s['clicks']} found)" + (' · audio is cut off at the end' if s['cut'] else '')),
            dict(ok=s['gap'] < 1.6 and s['lead'] < 1.2 and s['trail'] < 1.5, label=f"No long silences (longest pause {s['gap']} s)"),
            dict(ok=-26 <= s['rms_db'] <= -12, label=f"Volume level ({s['rms_db']} dBFS speech level)"),
            dict(ok=105 <= wpm <= 210 if words >= 8 else True, label=f"Speaking pace ({round(wpm)} words a minute)"),
            dict(ok=not sc, label='Script sounds natural spoken' + (': ' + '; '.join(sc) if sc else '')),
            dict(ok=name_ok, label=('Company name said as "' + (say_as or company_name) + '"' if name_ok else 'Company name missing from the script')
                 + ' · listening check needs the speech model (not installed)')]

# ---------- scripts ----------
SCRIPT_PROMPT = """Write a voiceover script to be SPOKEN aloud for a short marketing video. Rules: short sentences (under 14 words), contractions
(we're, it's, you'll), warm and enthusiastic wording, talk to one viewer as "you". No lists, symbols, hashtags, emoji or web addresses
written out (say "example dot com"). Only facts from the company profile; no promises or numbers that are not in it.
Return only the script text.
Company: {name}. What they do: {services}. Audience: {audience}. Say the company name as: {say}.
Video: {topic}. Length: about {seconds} seconds ({words} words). Tone: {tone}."""

def write_script(a, cid, topic, seconds=30, tone='enthusiastic'):
    import marketing as mk, models
    with a.db() as c:
        co = mk.company(c, cid); pr = c.execute('select say_as from voice_pron where company_id=?', (int(cid),)).fetchone()
    say = (pr and pr['say_as']) or co['name']; seconds = int(clamp(seconds, 5, 600, 30))
    prompt = SCRIPT_PROMPT.format(name=co['name'], services=co['services'][:400], audience=co['audience'][:300], say=say, topic=str(topic)[:300],
                                  seconds=seconds, words=int(seconds * 2.4), tone=str(tone)[:40])
    text, problems = '', ['not written']
    for _ in range(2):
        r = models.run(models.MEDIUM, dict(prompt=prompt + ('' if not text else f'\nFix these problems in the last try: {"; ".join(problems)}'),
                                           stream=False, think=False, options=dict(temperature=0.6, num_predict=600)), 'generate', 120, '25')
        text = re.sub(r'^\s*(?:script:|here.{0,40}:)\s*', '', str(r.get('response', '')).strip(), flags=re.I).strip().strip('"')
        problems = script_check(text)
        if not problems: break
    return dict(script=text, problems=problems)

# ---------- desk op ----------
def view(a, c, cid=0):
    lib = library(c)
    import marketing as mk
    cos = [dict(id=r['id'], name=r['name']) for r in c.execute("select id,name from companies where status!='Archived' order by name")]
    return dict(voices=lib, counts=counts(lib), presets=presets(c), tags=TAGS, sample=SAMPLE, kinds=VIDEO_KINDS, platforms=mk.PLATFORM_NAMES,
                companies=cos, defaults={co['id']: defaults(c, co['id']) for co in cos},
                enabled={co['id']: [r['platform'] for r in c.execute('select platform from company_platforms where company_id=? and enabled=1', (co['id'],))] for co in cos},
                pron={r['company_id']: r['say_as'] for r in c.execute('select * from voice_pron')},
                suggestions=[dict(r) for r in c.execute("select s.*,c.caption from voice_suggestions s left join content c on c.id=s.content_id where s.status='Suggested' order by s.id desc limit 50")],
                consent=[dict(id=r['id'], label=r['label'], speaker=r['speaker'], status=r['status'], created=r['created']) for r in c.execute('select * from voice_consent order by id desc')],
                jobs=[dict(r) for r in c.execute('select * from voice_jobs order by id desc limit 5')],
                multi={k: dict(name=v['name'], speakers=v['speakers'], license=v['license']) for k, v in MULTI.items()},
                installed=Path(MEDIA_PY).is_file(), gpu=(__import__('models').media or None))

def action(a, d):
    sub = d.get('sub', 'view')
    if sub == 'previews': return dict(job=previews_job(a, d.get('keys') or None))
    if sub == 'analyse': return dict(analysed=analyse_job(a))
    if sub == 'scan': return dict(job=scan_multi(a, str(d.get('model')), int(clamp(d.get('limit'), 1, 60, 24))))
    if sub == 'try':
        with a.db() as c:
            setup(c); key = d.get('voice') or preset(c, d.get('preset'))['voice']; voice(c, key)
        out = try_path(a) if not d.get('preset') else preset_path(a, d.get('preset'))
        items = [dict(key=key, text=str(d.get('text') or SAMPLE)[:600], out=str(out), speed=d.get('speed', 1), energy=d.get('energy', 0.5), pitch=d.get('pitch', 0))]
        pid = d.get('preset')
        def after(res):
            if pid and res and res[0].get('ok'):
                with a.db() as c: c.execute('update voice_presets set preview=? where id=?', (now(), int(pid)))
        return dict(job=start_job(a, 'try', 'Try a voice', items, after), file=out.name)
    if sub == 'script': return write_script(a, int(d.get('company') or 0), d.get('topic', ''), d.get('seconds', 30), d.get('tone', 'enthusiastic'))
    with a.db() as c:
        setup(c)
        if sub == 'view': return view(a, c)
        if sub == 'tags': return set_tags(c, str(d.get('voice')), d.get('tags'))
        if sub == 'favorite': set_meta(c, str(d.get('voice')), favorite=1 if d.get('on') else 0); return True
        if sub == 'hide': set_meta(c, str(d.get('voice')), hidden=1 if d.get('on') else 0); return True
        if sub == 'preset': return dict(id=save_preset(c, d.get('name'), str(d.get('voice')), d.get('speed', 1), d.get('energy', 0.5), d.get('pitch', 0), d.get('note', ''), int(d.get('id') or 0)))
        if sub == 'delete_preset': delete_preset(c, int(d.get('id') or 0)); return True
        if sub == 'default': set_default(c, int(d.get('company') or 0), str(d.get('platform')), str(d.get('kind')), int(d.get('preset') or 0)); return True
        if sub == 'decide': decide_suggestion(c, int(d.get('id') or 0), str(d.get('decision')), d.get('note', '')); return True
        if sub == 'pron':
            import marketing as mk; mk.company(c, int(d.get('company') or 0)); say = str(d.get('say_as') or '').strip()[:80]
            c.execute('insert or replace into voice_pron values(?,?,?)', (int(d.get('company')), say, now())); return True
        if sub == 'consent':
            import base64
            return dict(id=add_consent(a, c, d.get('label'), d.get('speaker'), d.get('statement'), str(d.get('audio_name') or ''),
                                       base64.b64decode(str(d.get('audio') or '').split(',')[-1] or b''), str(d.get('perm_name') or ''),
                                       base64.b64decode(str(d.get('perm') or '').split(',')[-1] or b'')))
        if sub == 'consent_decide': decide_consent(c, int(d.get('id') or 0), str(d.get('decision')), d.get('note', '')); return True
    raise ValueError('Unknown voices request')

def audio_file(a, name):
    """GET /voice/<name>.wav: previews, preset samples and the latest try only (no other files)."""
    m = re.fullmatch(r'(k-[a-z_]+|c-[a-z]+|p-[a-z]+(?:-\d+)?|consent-\d+|preset-\d+|try)\.wav', name or '')
    if not m: return None
    stem = m[1]
    p = try_path(a) if stem == 'try' else preset_path(a, stem[7:]) if stem.startswith('preset-') else preview_path(a, stem)
    return p if p.is_file() else None
