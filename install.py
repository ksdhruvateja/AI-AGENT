"""Copy an extracted distribution to a separate versioned folder on Windows."""
import os,sys,socket,subprocess,json,shutil,sqlite3,time
from pathlib import Path
from urllib.request import urlopen
from contextlib import closing

def install(src,dest,home):
    if src!=dest:
        if dest.exists() and any(dest.iterdir()):
            raise ValueError('Destination already contains files. Open '+str(dest)+' and run Install.cmd there, or choose a fresh folder.')
        dest.mkdir(parents=True,exist_ok=True)
        for f in src.iterdir():
            if f.is_file() and f.suffix in ('.py','.html','.txt','.csv','.cmd'):shutil.copy2(f,dest/f.name)
        shutil.copytree(src/'Capture',dest/'Capture')
    subprocess.run([sys.executable,'-X','utf8','check.py'],cwd=dest,check=True)
    db=home/'desk.sqlite'
    if db.exists():
        backup=home/('before-90-'+str(time.time_ns())+'.sqlite')
        with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as old,closing(sqlite3.connect(backup)) as new:
            old.backup(new)
            if new.execute('pragma integrity_check').fetchone()[0]!='ok':raise ValueError('Backup verification failed')
        print('Database backup verified:',backup)
    print('Installed:',dest)
def main():
    if sys.version_info<(3,11):raise ValueError('Requires Python 3.11 or newer.')
    import desk
    src=Path(__file__).resolve().parent
    dest=Path(r'D:\OmniPro\OmniDesk-9.0').resolve()
    try:
        with desk.ExclusiveServer(('127.0.0.1',8792),desk.Handler,bind_and_activate=False) as probe:probe.server_bind()
    except OSError:raise ValueError('Port 8792 unavailable. Stop the older OmniDesk terminal with Ctrl+C, wait and retry.')
    try:
        with urlopen('http://127.0.0.1:11434/api/tags',timeout=6) as r:models={x['name'] for x in json.load(r)['models']}
    except Exception:raise ValueError('Start Ollama from the Windows Start menu and run Install.cmd again.')
    missing={'qwen3.5:9b','qwen3.5:4b','qwen3-embedding:0.6b'}-models
    if missing:raise ValueError('Check Ollama model folder and ollama list. Missing: '+', '.join(sorted(missing)))
    print('Ollama and all three model names found.')
    install(src,dest,desk.HOME)
    print('Opening OmniDesk. Leave this window running.',flush=True)
    return subprocess.call([sys.executable,'-X','utf8','run.py'],cwd=dest)
if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:print('Setup stopped:',exc);sys.exit(1)
