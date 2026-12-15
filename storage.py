"""Data folder for OmniDesk (Phase 0).

The data folder is OMNI_DATA, default %LOCALAPPDATA%\\OmniDesk\\Data. On first start the old folder
%LOCALAPPDATA%\\OmniProDesk is copied there: desk.sqlite through SQLite's backup API, every other
file as a plain copy. Row counts of every table and an integrity check must match before the
app switches over. The old folder is never changed, so it stays as a fallback.
No side effects on import: tests point desk.HOME at a temporary folder."""
import local_paths
import os, shutil, sqlite3, time
from pathlib import Path
from contextlib import closing

DEFAULT = str(local_paths.DATA)
def target():return Path(os.environ.get('OMNI_DATA') or DEFAULT)
def legacy():return Path(os.environ.get('LOCALAPPDATA', Path.home()))/'OmniProDesk'
def current():
    """Folder to use without migrating: the new one once it holds a database, else the old one."""
    t,o=target(),legacy()
    if (t/'desk.sqlite').exists() or not (o/'desk.sqlite').exists():return t
    return o
def counts(path):
    with closing(sqlite3.connect(path)) as c:
        tables=[r[0] for r in c.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
        return {t:c.execute(f'select count(*) from "{t}"').fetchone()[0] for t in tables}
def migrate(say=print):
    """Copy the old folder to the data folder once, verify, and return the folder to use."""
    t,o=target(),legacy()
    if (t/'desk.sqlite').exists():return t
    if not (o/'desk.sqlite').exists():
        t.mkdir(parents=True,exist_ok=True);return t
    say(f'Moving data from {o} to {t} (the old folder is kept unchanged)')
    t.mkdir(parents=True,exist_ok=True)
    tmp=t/'desk.sqlite.migrating'
    tmp.unlink(missing_ok=True)
    try:
        for item in o.iterdir():
            if item.name.startswith('desk.sqlite'):continue      # the live database and its -wal/-journal files
            dest=t/item.name
            if dest.exists():continue
            if item.is_dir():shutil.copytree(item,dest)
            else:shutil.copy2(item,dest)
        with closing(sqlite3.connect(o/'desk.sqlite',timeout=30)) as src,closing(sqlite3.connect(tmp)) as dst:
            src.backup(dst)
            if dst.execute('pragma integrity_check').fetchone()[0]!='ok':raise RuntimeError('integrity check failed')
        before,after=counts(o/'desk.sqlite'),counts(tmp)
        if before!=after:raise RuntimeError('row counts differ: '+', '.join(k for k in before if before[k]!=after.get(k)))
        tmp.replace(t/'desk.sqlite')
        (t/'MIGRATED-FROM.txt').write_text(f'Copied from {o} on {time.strftime("%Y-%m-%d %H:%M:%S")}\n'
            f'{len(after)} tables, {sum(after.values())} rows, counts verified. The old folder was not changed and is a fallback.\n',encoding='utf8')
        say(f'Data moved: {len(after)} tables, {sum(after.values())} rows verified')
        return t
    except Exception as e:
        tmp.unlink(missing_ok=True)
        say(f'Data move failed ({e}). Still using {o}.')
        return o
