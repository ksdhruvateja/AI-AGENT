"""Account logins for the marketing platforms (owner request 13 Dec; MARKETING-BUILD-PLAN.md "Owner access to account logins").

Secrets live only in Windows Credential Manager (keyring package). The database keeps metadata (company, platform, site, username,
connected, last used, status, token expiry) and never a secret. Secrets never go to logs, the audit table, model prompts, task
payloads or error messages.

Reading a secret back as text needs the owner PIN every time (stored only as an scrypt hash with its own salt). Five wrong PINs
lock reveal and copy for 15 minutes. Every reveal, copy, save, rotate, disconnect and export is logged (who, when, which account,
never the secret). The browser shows a revealed secret for 30 seconds and clears a copied one from the clipboard after 30 seconds.
Export: every login in one file encrypted with AES-256-GCM under a key derived (scrypt) from an export password; PIN required.
No module other than this one imports keyring, and no agent code calls reveal() (tests scan for both)."""
import base64, hashlib, hmac, json, os, re, secrets, time

SERVICE = 'OmniDesk'
LOCK_AFTER, LOCK_SECONDS, SHOW_SECONDS = 5, 15 * 60, 30
KINDS = ['password', 'oauth', 'client_secret', 'api_key']
backend = None          # keyring module; tests put an in-memory stand-in here

def kr():
    global backend
    if backend is None:
        import keyring
        backend = keyring
    return backend

def setup(c):
    c.executescript("""
    create table if not exists credentials(id integer primary key,company_id integer not null,platform text,site text default '',username text default '',kind text default 'password',
      ref text unique,connected integer,last_used integer default 0,status text default 'Connected',token_expiry integer default 0,note text default '');
    create table if not exists vault_log(id integer primary key,ts integer,actor text,action text,credential integer default 0,company_id integer default 0,ok integer default 1,detail text default '');
    """)

def now(): return int(time.time())
def need(cond, msg):
    if not cond: raise ValueError(msg)
def setting(c, k, d=''):
    r = c.execute('select v from settings where k=?', (k,)).fetchone(); return r[0] if r and r[0] is not None else d
def put(c, k, v): c.execute('insert or replace into settings values(?,?)', (k, str(v)))
def log(c, action, cred=0, cid=0, ok=True, detail=''):
    c.execute('insert into vault_log(ts,actor,action,credential,company_id,ok,detail) values(?,?,?,?,?,?,?)', (now(), 'owner', action, cred, cid, int(ok), detail[:200]))

# ---------- PIN ----------
def _hash(pin, salt): return hashlib.scrypt(pin.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
def has_pin(c): return bool(setting(c, 'vault_pin'))
def set_pin(c, pin, old=''):
    pin = str(pin or '')
    need(re.fullmatch(r'.{6,64}', pin) and not re.fullmatch(r'(\d)\1+|123456|654321|000000', pin), 'Choose a PIN or passphrase of at least 6 characters (not 123456 or one repeated digit)')
    if has_pin(c): check_pin(c, old)
    salt = os.urandom(16); put(c, 'vault_pin', json.dumps(dict(salt=salt.hex(), hash=_hash(pin, salt).hex(), n=2 ** 14)))
    log(c, 'PIN ' + ('changed' if old else 'set')); return True
def locked_until(c): return int(setting(c, 'vault_lock', '0') or 0)
def pin_result(c, pin, what='', cred=0):
    """Checks the PIN and records the outcome in c. Returns '' when correct, else the reason. Never raises, so the caller's
    transaction commits the wrong-PIN count and the lockout (a raise would roll them back)."""
    if not has_pin(c): return 'Set an owner PIN first'
    t = now(); lk = locked_until(c)
    if lk > t: log(c, (what + ' refused' if what else 'refused') + ' (locked)', cred, ok=False); return f'Too many wrong PINs. Locked for {max(1, (lk - t + 59) // 60)} more minutes.'
    rec = json.loads(setting(c, 'vault_pin'))
    if hmac.compare_digest(_hash(str(pin or ''), bytes.fromhex(rec['salt'])).hex(), rec['hash']):
        put(c, 'vault_fail', 0); return ''
    n = int(setting(c, 'vault_fail', '0') or 0) + 1; put(c, 'vault_fail', n); log(c, (what + ' refused' if what else 'wrong PIN') + ' (wrong PIN)', cred, ok=False)
    if n >= LOCK_AFTER: put(c, 'vault_lock', t + LOCK_SECONDS); put(c, 'vault_fail', 0); log(c, 'locked 15 minutes', ok=False)
    return 'Wrong PIN' + (' · locked for 15 minutes' if n >= LOCK_AFTER else f' · {LOCK_AFTER - n} tries left')

def check_pin(c, pin):
    """For direct callers inside one transaction (tests, set_pin). The request path uses verify(), which commits failures."""
    why = pin_result(c, pin); need(not why, why); return True

def verify(a, pin, what, cred=0):
    """PIN check in its own committed transaction; raises after the record is saved."""
    with a.db() as c: setup(c); why = pin_result(c, pin, what, cred)
    need(not why, why)

# ---------- accounts ----------
def row(c, i):
    r = c.execute('select * from credentials where id=?', (int(i or 0),)).fetchone(); need(r, 'No such account'); return r
def listing(c, cid=0):
    sql = 'select id,company_id,platform,site,username,kind,connected,last_used,status,token_expiry,note from credentials' + (' where company_id=?' if cid else '') + ' order by company_id,platform'
    return [dict(r) for r in c.execute(sql, ([int(cid)] if cid else []))]

def save(c, cid, platform, site, username, secret, kind='password', token_expiry=0, cred_id=0):
    """Add an account or replace its secret (rotate). The secret goes straight to Credential Manager. PIN checked by verify() first."""
    need(kind in KINDS, 'Unknown account type')
    need(c.execute('select 1 from companies where id=?', (int(cid),)).fetchone(), 'No such company')
    secret = str(secret or ''); need(secret, 'Enter the password, token or secret')
    if cred_id:
        r = row(c, cred_id); need(r['company_id'] == int(cid), 'Account belongs to another company')
        need(r['note'] != 'OmniDesk publishing account', 'Reconnect this account from Marketing > Platforms')
        kr().set_password(SERVICE, r['ref'], secret)
        c.execute("update credentials set site=?,username=?,status='Connected',token_expiry=?,connected=? where id=?", (site[:200], username[:200], int(token_expiry or 0), now(), r['id']))
        log(c, 'replaced secret', r['id'], cid); return r['id']
    ref = f'company{int(cid)}:{platform}:{secrets.token_hex(6)}'
    kr().set_password(SERVICE, ref, secret)
    i = c.execute('insert into credentials(company_id,platform,site,username,kind,ref,connected,token_expiry) values(?,?,?,?,?,?,?,?)',
                  (int(cid), str(platform)[:40], site[:200], username[:200], kind, ref, now(), int(token_expiry or 0))).lastrowid
    log(c, 'added account', i, cid); return i

def reveal(c, cred_id, mode='reveal'):
    """Owner only, after verify() accepted the PIN for this request. Returns the secret for the browser to show for 30 s (or copy, cleared after 30 s)."""
    need(mode in ('reveal', 'copy'), 'Unknown request')
    r = row(c, cred_id)
    secret = kr().get_password(SERVICE, r['ref'])
    need(secret is not None, 'This secret is missing from Windows Credential Manager. Replace it.')
    log(c, mode, r['id'], r['company_id'])
    return dict(secret=secret, seconds=SHOW_SECONDS, id=r['id'])

def disconnect(c, cred_id):
    r = row(c, cred_id)
    try: kr().delete_password(SERVICE, r['ref'])
    except Exception: pass
    c.execute("update credentials set status='Disconnected',token_expiry=0 where id=?", (r['id'],)); log(c, 'disconnected', r['id'], r['company_id']); return True

def publishing_token(credential):
    if credential['note'] != 'OmniDesk publishing account' or credential['status'] != 'Connected':
        raise ValueError('This account is unavailable for publishing')
    secret = kr().get_password(SERVICE, credential['ref'])
    need(secret, 'The publishing token is missing from Windows Credential Manager')
    return secret

def touch(c, cred_id):
    """Called by the gateway when it uses a connection (marks last used; never returns the secret)."""
    c.execute('update credentials set last_used=? where id=?', (now(), int(cred_id)))

# ---------- encrypted export ----------
def export(c, password):
    """All logins in one AES-256-GCM file. Key = scrypt(export password, random salt). Returns the file bytes (base64) for the browser to save."""
    password = str(password or '')
    need(len(password) >= 10, 'The export password needs at least 10 characters')
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    items = []
    for r in c.execute("select * from credentials where status!='Disconnected'"):
        items.append(dict(company_id=r['company_id'], platform=r['platform'], site=r['site'], username=r['username'], kind=r['kind'], secret=kr().get_password(SERVICE, r['ref']) or ''))
    salt, nonce = os.urandom(16), os.urandom(12)
    key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, dklen=32, maxmem=2 ** 26)
    body = AESGCM(key).encrypt(nonce, json.dumps(dict(exported=now(), items=items)).encode(), b'OmniDesk vault export v1')
    blob = b'OMNIVAULT1' + salt + nonce + body
    log(c, 'exported', 0, 0, True, f'{len(items)} accounts')
    return dict(name=f'omnidesk-logins-{time.strftime("%Y%m%d")}.vault', data=base64.b64encode(blob).decode(), count=len(items))

def read_export(blob, password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    need(blob[:10] == b'OMNIVAULT1', 'Not an OmniDesk vault file')
    salt, nonce, body = blob[10:26], blob[26:38], blob[38:]
    key = hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, dklen=32, maxmem=2 ** 26)
    return json.loads(AESGCM(key).decrypt(nonce, body, b'OmniDesk vault export v1'))

def action(a, d):
    sub = d.get('sub', 'list'); pin = str(d.get('pin') or '')
    if sub == 'connect_social':
        import social_publish
        return social_publish.connect(a,int(d.get('company') or 0),str(d.get('platform') or ''),str(d.get('token') or ''),pin,str(d.get('organization') or '').strip())
    if sub in ('save', 'reveal', 'copy', 'disconnect', 'export'): verify(a, pin, sub, int(d.get('id') or 0))      # PIN every time, failures committed
    with a.db() as c:
        setup(c)
        if sub == 'list':
            return dict(accounts=listing(c, int(d.get('company') or 0)), hasPin=has_pin(c), locked=max(0, locked_until(c) - now()),
                        log=[dict(r) for r in c.execute('select * from vault_log order by id desc limit 50')], kinds=KINDS)
        if sub == 'setpin': return set_pin(c, str(d.get('new') or ''), pin)
        if sub == 'save': return dict(id=save(c, int(d.get('company') or 0), str(d.get('platform') or ''), str(d.get('site') or ''), str(d.get('username') or ''),
                                              str(d.get('secret') or ''), str(d.get('kind') or 'password'), int(d.get('expiry') or 0), int(d.get('id') or 0)))
        if sub in ('reveal', 'copy'): return reveal(c, int(d.get('id') or 0), sub)
        if sub == 'disconnect': return disconnect(c, int(d.get('id') or 0))
        if sub == 'export': return export(c, str(d.get('password') or ''))
    need(False, 'Unknown request')
