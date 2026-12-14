"""Ollama watchdog (owner fix 13 Dec).

Checks http://127.0.0.1:11434 every 10 seconds. After 60 seconds unreachable it tries to start Ollama:
the Ollama tray app if it is not running, otherwise `ollama serve`. It waits up to 20 seconds, checks again
and logs every attempt. Attempts repeat every 2 minutes (first 3) and then every 10 minutes until Ollama answers.
Nothing is downloaded or installed; only the Ollama that is already on this computer is started."""
import os, subprocess, threading, time
from pathlib import Path
from urllib.request import urlopen

URL = 'http://127.0.0.1:11434/api/version'
DOWN_AFTER = 60          # seconds unreachable before the first start attempt
EVERY = 10               # check interval
WAIT = 20                # seconds to wait after starting
GAPS = (120, 120, 600)   # wait between attempts: 2 min, 2 min, then every 10 min
APPDIR = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Ollama'

state = dict(online=None, since=None, checked=0, attempts=0, last=0, lastResult='', version='')
_lock = threading.Lock()
logger = None            # desk sets: callable(message, level)

def probe():
    with urlopen(URL, timeout=3) as r:
        import json; return json.load(r).get('version', '')
def running(name):
    out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {name}', '/NH'], capture_output=True, text=True,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout
    return name.lower() in out.lower()
def desktop_session():
    """False when running before anyone logs in (Windows session 0, e.g. the 'at startup' task): the tray app needs a desktop."""
    try:
        import ctypes, os
        sid = ctypes.c_ulong()
        if ctypes.windll.kernel32.ProcessIdToSessionId(os.getpid(), ctypes.byref(sid)): return sid.value != 0
    except Exception: pass
    return True
def launch():
    """Start Ollama once. Returns how it was started."""
    flags = getattr(subprocess, 'DETACHED_PROCESS', 0) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0) | getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    app, exe = APPDIR / 'ollama app.exe', APPDIR / 'ollama.exe'
    if app.exists() and not running('ollama app.exe') and desktop_session():
        subprocess.Popen([str(app)], cwd=str(APPDIR), creationflags=flags, close_fds=True,
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 'started the Ollama app'
    cmd = str(exe) if exe.exists() else 'ollama'
    subprocess.Popen([cmd, 'serve'], creationflags=flags, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return 'ran "ollama serve"'
def log(msg, level='Info'):
    if logger:
        try: logger(msg, level)
        except Exception: pass
def check(now=None):
    """One check. Returns True when Ollama answers."""
    now = time.time() if now is None else now
    try:
        v = probe()
    except Exception as e:
        with _lock:
            if state['online'] is not False:
                state.update(online=False, since=state['since'] or now)
                log(f'Ollama watchdog • Ollama is not answering ({type(e).__name__}) • will try to start it after 60 seconds', 'Alert')
            state['checked'] = now
        return False
    with _lock:
        was = state['online']
        state.update(online=True, checked=now, version=v)
        if was is False:
            gone = int(now - (state['since'] or now))
            log(f'Ollama watchdog • Ollama is back online after {gone // 60} min {gone % 60} s • {state["attempts"]} start attempt(s)')
        state.update(since=None, attempts=0, last=0)
    return True
def due(now=None):
    now = time.time() if now is None else now
    with _lock:
        if state['online'] is not False or now - (state['since'] or now) < DOWN_AFTER: return False
        if not state['attempts']: return True
        return now - state['last'] >= GAPS[min(state['attempts'] - 1, len(GAPS) - 1)]
def attempt(manual=False, wait=WAIT, sleep=time.sleep):
    """Try to start Ollama, wait, check again and log the result."""
    with _lock:
        state['attempts'] += 1; state['last'] = time.time(); n = state['attempts']
    who = 'Start button' if manual else f'attempt {n}'
    try:
        how = launch()
    except Exception as e:
        msg = f'could not start Ollama: {type(e).__name__} {str(e)[:120]}'
        state['lastResult'] = msg; log(f'Ollama watchdog • {who} • {msg}', 'Error'); return False
    for _ in range(max(1, wait // 2)):
        sleep(2)
        if check(): break
    ok = bool(state['online'])
    state['lastResult'] = f'{how} • ' + ('online' if ok else 'still offline')
    log(f'Ollama watchdog • {who} • {how} • ' + (f'Ollama answered (version {state["version"]})' if ok else 'still not answering, will try again'),
        'Info' if ok else 'Alert')
    return ok
def status():
    with _lock:
        return dict(online=state['online'] is not False, since=int(state['since']) if state['since'] else None,
                    attempts=state['attempts'], last=int(state['last']), lastResult=state['lastResult'], version=state['version'])
def start_now():
    """Start button: run one attempt in the background so the page does not wait."""
    if check(): return dict(status(), message='Ollama is already running')
    threading.Thread(target=attempt, kwargs=dict(manual=True), daemon=True).start()
    return status()
def loop():
    while True:
        try:
            check()
            if due(): attempt()
        except Exception as e:
            log(f'Ollama watchdog • check failed • {type(e).__name__}', 'Error')
        time.sleep(EVERY)
