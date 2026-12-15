"""Omni Office launcher (owner 13 Dec): always-on OmniDesk without admin rights.

  launcher.py --auto     Task Scheduler "Omni Office" (at logon / startup, restart on failure every minute):
                         does nothing if you pressed Stop OmniDesk; otherwise starts Ollama, then OmniDesk (run.py), and waits.
  launcher.py --open     Desktop shortcut "Omni Office": opens the dashboard; if OmniDesk is stopped, clears the stop flag,
                         starts it through the scheduled task (or directly) and opens the dashboard when it answers.
  launcher.py --icon     Puts the Omni Pro logo on the desktop shortcut (nothing else changes).
  launcher.py --install  Draws the icon, registers the scheduled task for this user and creates the desktop shortcut.
  launcher.py --status   Prints what is set up.
No services, drivers or admin rights. The task runs as you, with normal (not highest) privileges."""
import local_paths
import os, sys, time, socket, struct, zlib, subprocess, json
from pathlib import Path

APP = Path(__file__).resolve().parent
DATA = Path(os.environ.get('OMNI_DATA') or str(local_paths.DATA))
URL = 'http://127.0.0.1:8792/'
TASK = 'Omni Office'
STOPPED = DATA / 'stopped.flag'          # written by Stop OmniDesk; cleared by the shortcut or Start.cmd
ICON = DATA / 'omni-pro.ico'          # owner 13 Dec: the Omni Pro logo (new name so Windows shows it, not a cached old icon)
LOGO_ICO = APP / 'static' / 'img' / 'omni-pro.ico'
LOG = DATA / 'launcher.log'
NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

def log(msg):
    try:
        DATA.mkdir(parents=True, exist_ok=True)
        with LOG.open('a', encoding='utf8') as f: f.write(time.strftime('%Y-%m-%d %H:%M:%S ') + msg + '\n')
    except OSError: pass
def up(port=8792):
    with socket.socket() as s:
        s.settimeout(1); return s.connect_ex(('127.0.0.1', port)) == 0
def pyw():
    exe = Path(sys.executable)
    w = exe.with_name('pythonw.exe')
    return str(w if w.exists() else exe)
def ollama_up():
    sys.path.insert(0, str(APP))
    import watchdog
    try: watchdog.probe(); return True, watchdog
    except Exception: return False, watchdog
def start_ollama(wait=40):
    ok, wd = ollama_up()
    if ok: return 'Ollama already running'
    try: how = wd.launch()
    except Exception as e: return f'could not start Ollama: {type(e).__name__}'
    for _ in range(wait):
        time.sleep(1)
        if ollama_up()[0]: return how + ' · answering'
    return how + ' · not answering yet (the OmniDesk watchdog keeps trying)'

def auto():
    if STOPPED.exists():
        log('auto start skipped: OmniDesk was stopped from the dashboard (start it with the Omni Office shortcut)'); return 0
    if up():
        log('auto start skipped: OmniDesk is already running'); return 0
    env = dict(os.environ, OMNI_NO_BROWSER='1', OMNI_KEEP_AWAKE='1')
    while True:     # restart on failure every minute, until a clean stop (exit 0) or Stop OmniDesk
        log('auto start: ' + start_ollama())
        # pythonw has no console: give OmniDesk a real file for its output, or its first print() fails (Errno 22).
        with (DATA / 'console.log').open('a', encoding='utf8') as out:
            code = subprocess.call([pyw(), str(APP / 'run.py')], cwd=str(APP), env=dict(env, PYTHONIOENCODING='utf-8'),
                                   creationflags=NOWIN, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
        if code == 0 or STOPPED.exists():
            log(f'OmniDesk stopped cleanly (code {code})'); return 0
        log(f'OmniDesk exited with code {code} · restarting in 1 minute')
        for _ in range(60):
            time.sleep(1)
            if STOPPED.exists() or up(): return 0

def task_exists():
    return subprocess.run(['schtasks', '/Query', '/TN', TASK], capture_output=True, creationflags=NOWIN).returncode == 0
def open_dash():
    import webbrowser
    if up(): webbrowser.open(URL); return 0
    try: STOPPED.unlink()
    except FileNotFoundError: pass
    if task_exists(): subprocess.run(['schtasks', '/Run', '/TN', TASK], capture_output=True, creationflags=NOWIN); log('shortcut: started the Omni Office task')
    else:
        subprocess.Popen([pyw(), str(APP / 'launcher.py'), '--auto'], cwd=str(APP), creationflags=NOWIN | getattr(subprocess, 'DETACHED_PROCESS', 0), close_fds=True)
        log('shortcut: started OmniDesk directly (no scheduled task)')
    for _ in range(90):
        if up(): time.sleep(2); webbrowser.open(URL); return 0
        time.sleep(1)
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, 'OmniDesk did not start within 90 seconds. See the OmniDesk data folder for launcher.log and supervisor.log.', 'Omni Office', 0x10)
    except Exception: pass
    return 1

# ---------- icon: an original 16x16 pixel-art office (purple tile, desk, monitor, person), drawn here ----------
ART = ["................",
       ".PPPPPPPPPPPPPP.",
       ".PPPPPPPPPPPPPP.",
       ".PPWWWWWWWPPPPP.",
       ".PPWCCCCCWPPPPP.",
       ".PPWCGCCCWPPPPP.",
       ".PPWCCCCCWPPSSP.",
       ".PPWWWWWWWPPSSP.",
       ".PPPPPWPPPPPBBP.",
       ".PPPPWWWPPPPBBP.",
       ".PYYYYYYYYYYYYP.",
       ".PYYYYYYYYYYYYP.",
       ".PPYPPPPPPPPYPP.",
       ".PPYPPPPPPPPYPP.",
       ".PPPPPPPPPPPPPP.",
       "................"]
COLORS = {'.': (0, 0, 0, 0), 'P': (108, 78, 255, 255), 'W': (240, 240, 248, 255), 'C': (40, 44, 70, 255), 'G': (90, 220, 150, 255),
          'S': (255, 205, 170, 255), 'B': (52, 64, 120, 255), 'Y': (196, 140, 80, 255)}
def png(size):
    k = size // 16
    rows = b''.join(b'\x00' + b''.join(bytes(COLORS[ART[y // k][x // k]]) for x in range(size)) for y in range(size))
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows, 9)) + chunk(b'IEND', b'')
def write_icon(path=ICON):
    if LOGO_ICO.exists():                # the Omni Pro logo icon shipped with the app (16 to 256 px)
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(LOGO_ICO.read_bytes()); return path
    sizes = [16, 32, 48, 64, 128, 256]
    imgs = [png(s) for s in sizes]
    head = struct.pack('<HHH', 0, 1, len(sizes)); off = 6 + 16 * len(sizes); dirs = b''
    for s, im in zip(sizes, imgs):
        dirs += struct.pack('<BBBBHHII', s % 256, s % 256, 0, 0, 1, 32, len(im), off); off += len(im)
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(head + dirs + b''.join(imgs)); return path

def ps(script):
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', script], capture_output=True, text=True, creationflags=NOWIN)
    return r.returncode, (r.stdout + r.stderr).strip()
def register():
    """Logon trigger for this user (no admin needed). A startup trigger and 'run whether logged on or not' need admin rights
    or your Windows password, so they are tried and reported, never forced."""
    act = f"New-ScheduledTaskAction -Execute '{pyw()}' -Argument '\"{APP / 'launcher.py'}\" --auto' -WorkingDirectory '{APP}'"
    st = ("New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable "
          "-RestartInterval (New-TimeSpan -Minutes 1) -RestartCount 9999 -ExecutionTimeLimit (New-TimeSpan -Seconds 0) -MultipleInstances IgnoreNew")
    user = f"$env:USERDOMAIN + '\\' + $env:USERNAME"
    results = {}
    code, out = ps(f"$u={user}; $p=New-ScheduledTaskPrincipal -UserId $u -LogonType S4U -RunLevel Limited; "
                   f"$t=@((New-ScheduledTaskTrigger -AtLogOn -User $u),(New-ScheduledTaskTrigger -AtStartup)); "
                   f"Register-ScheduledTask -TaskName '{TASK}' -Action ({act}) -Trigger $t -Settings ({st}) -Principal $p -Force | Out-Null; 'ok'")
    results['startup+loggedoff'] = 'ok' if code == 0 and out.endswith('ok') else out[-300:]
    if results['startup+loggedoff'] != 'ok':
        code, out = ps(f"$u={user}; $p=New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Limited; "
                       f"Register-ScheduledTask -TaskName '{TASK}' -Action ({act}) -Trigger (New-ScheduledTaskTrigger -AtLogOn -User $u) -Settings ({st}) -Principal $p -Force | Out-Null; 'ok'")
        results['logon'] = 'ok' if code == 0 and out.endswith('ok') else out[-300:]
    return results
def shortcut():
    code, out = ps("$d=[Environment]::GetFolderPath('Desktop'); $s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Omni Office.lnk')); "
                   f"$s.TargetPath='{pyw()}'; $s.Arguments='\"{APP / 'launcher.py'}\" --open'; $s.WorkingDirectory='{APP}'; "
                   f"$s.IconLocation='{ICON},0'; $s.Description='Omni Office: start OmniDesk and Ollama, open the dashboard'; $s.Save(); Join-Path $d 'Omni Office.lnk'")
    return out if code == 0 else 'failed: ' + out[-300:]
def install():
    out = dict(icon=str(write_icon()), task=register(), shortcut=shortcut())
    log('install: ' + json.dumps(out)); return out
def status():
    code, out = ps(f"$t=Get-ScheduledTask -TaskName '{TASK}' -ErrorAction SilentlyContinue; if($t){{ $t.Principal.LogonType; ($t.Triggers | % {{ $_.CimClass.CimClassName }}) -join ','; $t.Settings.RestartInterval; $t.Settings.RestartCount; $t.State }}")
    return dict(task=out.splitlines() if out else 'not registered', running=up(), stopped=STOPPED.exists(), icon=ICON.exists())

if __name__ == '__main__':
    arg = (sys.argv[1:] or ['--open'])[0]
    if arg == '--auto': sys.exit(auto())
    if arg == '--install': print(json.dumps(install(), indent=1)); sys.exit(0)
    if arg == '--icon': print(json.dumps(dict(icon=str(write_icon()), shortcut=shortcut()), indent=1)); sys.exit(0)
    if arg == '--status': print(json.dumps(status(), indent=1)); sys.exit(0)
    sys.exit(open_dash())
