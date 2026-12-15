import subprocess,sys,time,os
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
import storage
home=storage.migrate()   # %LOCALAPPDATA%\OmniDesk\Data by default (OMNI_DATA); the old folder stays as a fallback
script=Path(__file__).with_name('desk.py').resolve()
print('Starting Omni Pro at http://127.0.0.1:8792/ • Leave this window open. Ctrl+C stops the app.')
print('Logs and database:',home)
try:
    for attempt in range(4):
        started=time.monotonic()
        with (home/'supervisor.log').open('a',encoding='utf8') as f:
            child=subprocess.Popen([sys.executable,'-u',str(script)],stderr=f)
            code=child.wait()
            if code==0:break
            print(datetime.now(),'Exit',code,file=f)
        if time.monotonic()-started<2:
            print('Startup failed. Check supervisor.log and confirm no other copy is running.')
            sys.exit(1)
        (home/'restart.txt').touch()
        print('Process stopped unexpectedly. Automatic email paused.')
        if attempt<3:time.sleep(5)
    else:sys.exit(1)
except KeyboardInterrupt:
    if 'child' in globals():
        try:child.wait(timeout=25)
        except subprocess.TimeoutExpired:child.terminate()
