"""Owner-controlled local browser work for Omni Pro.

Profiles are company-scoped persistent Chrome user-data directories. This module never reads,
exports, copies, or returns cookies, passwords, browser storage, or saved credentials. Page text
and links are untrusted observations; they are never treated as instructions or permissions.
External communications and publication are not executable actions in this engine.
"""
from __future__ import annotations
import base64, json, os, re, shutil, socket, threading, time
from pathlib import Path
from urllib.parse import urlsplit

MAX_PARALLEL = 1                 # one active action runner; other company profiles remain isolated
ACTION_LIMIT = 30
TEXT_LIMIT = 5000
DOWNLOAD_LIMIT = 20 * 1024 * 1024
SENSITIVE = re.compile(r'(?i)\b(send|publish|post|reply|comment|message|direct message|join|invite|submit|apply|purchase|buy|delete|remove|share|follow|subscribe|confirm)\b')
CHALLENGE = re.compile(r'(?i)(captcha|verify you are human|security challenge|two[- ]factor|two[- ]step|verification code|one[- ]time code|authenticator code|unusual activity|confirm your identity|account verification)')
SENSITIVE_FIELD = re.compile(r'(?i)(password|passwd|passcode|otp|one.?time|2fa|mfa|secret|token|authenticator|credential)')
ACTIVE = ('Queued','Running','Paused','Awaiting owner','Manual control')
lock = threading.RLock()
stop_event = threading.Event()
worker_thread = None
supervisor_thread = None

def setup(c):
    c.executescript("""
    create table if not exists computer_profiles(
      company_id integer primary key,profile_dir text not null,browser text default 'Chrome',health text default 'Not opened',
      current_url text default '',manual integer default 0,last_seen integer default 0,last_error text default '',updated integer default 0);
    create table if not exists computer_tasks(
      id integer primary key,company_id integer not null,agent text default 'owner',supervisor text default '19',kind text default 'browse',
      label text default '',url text default '',instruction text default '',actions text default '[]',state text default 'Queued',
      cursor integer default 0,progress integer default 0,attempts integer default 0,created integer,started integer default 0,
      updated integer default 0,finished integer default 0,result text default '',error text default '',intervention text default '',
      dedupe_key text default '');
    create index if not exists computer_task_queue on computer_tasks(state,created);
    create table if not exists computer_events(
      id integer primary key,task_id integer not null,company_id integer not null,ts integer,kind text,detail text default '',screenshot text default '');
    create table if not exists computer_settings(k text primary key,v text);
    """)
    # Create one private profile directory per business. Never seed one from a personal browser profile.
    for r in c.execute("select id from companies where status!='Archived'").fetchall(): ensure_profile(c, r[0])

def now(): return int(time.time())
def _home(a): return Path(a.HOME) / 'computer-use'
def ensure_profile(c, cid, a=None):
    cid=int(cid); r=c.execute('select id from companies where id=?',(cid,)).fetchone()
    if not r: raise ValueError('Choose an existing company')
    if a is None:
        import desk as a
    d=_home(a)/'profiles'/str(cid); d.mkdir(parents=True,exist_ok=True)
    c.execute("insert or ignore into computer_profiles(company_id,profile_dir,updated) values(?,?,?)",(cid,str(d),now()))
    return str(d)

def _public_url(raw):
    u=urlsplit(str(raw or '').strip())
    if u.scheme not in ('https','http') or not u.hostname or u.username or u.password: raise ValueError('Use a complete public website URL (https://…)')
    h=u.hostname.lower().rstrip('.')
    if h in ('localhost','localhost.localdomain') or h.endswith(('.local','.internal','.test')):
        raise ValueError('Local and internal network addresses are blocked')
    try:
        ip=__import__('ipaddress').ip_address(h)
        if not ip.is_global: raise ValueError('Private and reserved network addresses are blocked')
    except ValueError as e:
        if 'blocked' in str(e): raise
    if u.scheme!='https' and h not in ('127.0.0.1','::1'): raise ValueError('Use HTTPS for browser tasks')
    return u.geturl()

def _validate_actions(actions, company_id, c, a):
    if not isinstance(actions,list) or len(actions)>ACTION_LIMIT: raise ValueError('Provide no more than 30 browser actions')
    if not actions:return []
    allowed={'navigate','read','click','fill','scroll','upload','screenshot','verify','download'}
    clean=[]
    for x in actions:
        if not isinstance(x,dict) or x.get('type') not in allowed: raise ValueError('Unsupported browser action')
        y=dict(x); typ=y['type']
        if typ=='navigate': y['url']=_public_url(y.get('url'))
        elif typ in ('click','fill','upload'):
            sel=str(y.get('selector') or '').strip()
            if not sel or len(sel)>300 or re.search(r'(?i)javascript:|:has-text\(.*(?:password|token)',sel): raise ValueError('Use a short, deterministic CSS selector')
            y['selector']=sel
            if typ=='fill':
                value=str(y.get('value') or '')
                if SENSITIVE_FIELD.search(sel) or SENSITIVE_FIELD.search(value): raise ValueError('Credential and verification fields are never filled by agents')
                y['value']=value[:2000]
            if typ=='upload':
                aid=int(y.get('asset_id') or 0)
                row=c.execute("select path from company_assets where id=? and company_id=?",(aid,company_id)).fetchone()
                if not row: raise ValueError('Upload must use an asset owned by this company')
                p=Path(row['path']).resolve()
                root=(Path(a.HOME)/'companies'/str(company_id)).resolve()
                if root not in p.parents or not p.is_file(): raise ValueError('Company asset path is unavailable')
                y['asset_id']=aid
        elif typ=='scroll': y['delta']=max(-2400,min(2400,int(y.get('delta') or 600)))
        elif typ=='verify':
            y['text']=str(y.get('text') or '')[:200]
            if not y['text'] and not y.get('url_contains'): raise ValueError('Give visible text or a URL fragment to verify')
        elif typ=='download':
            y['selector']=str(y.get('selector') or '').strip()
            if not y['selector'] or len(y['selector'])>300: raise ValueError('Download requires a deterministic link selector')
        clean.append(y)
    return clean

def enqueue(a,c,cid,agent,label,url,instruction,actions,kind='browse'):
    cid=int(cid); label=str(label or instruction or 'Browser task').strip()[:160]
    if not label: raise ValueError('Task label is required')
    if agent!='owner':
        g=c.execute('select build,control from agents where id=?',(str(agent),)).fetchone()
        if not g or g['build']=='Not built' or g['control']!='On': raise ValueError('Assigned agent is unavailable or stopped')
    start=_public_url(url) if url else ''
    aa=[] if kind=='open' and not actions else _validate_actions(actions,cid,c,a)
    if kind!='open' and not aa: raise ValueError('A browser task needs at least one action')
    if start and aa and aa[0]['type']!='navigate': aa.insert(0,dict(type='navigate',url=start))
    if not start and aa and aa[0]['type']!='navigate':
        p=c.execute('select current_url from computer_profiles where company_id=?',(cid,)).fetchone()
        if not p or not p['current_url']: raise ValueError('Open this company browser and choose a website first')
    identity=json.dumps([cid,str(agent),kind,label,start,instruction,aa],sort_keys=True,ensure_ascii=False)
    key=__import__('hashlib').sha256(identity.encode()).hexdigest()
    existing=c.execute('select id,state from computer_tasks where company_id=? and dedupe_key=?',(cid,key)).fetchone()
    if existing and existing['state'] in ACTIVE: return int(existing['id'])
    ensure_profile(c,cid,a)
    ts=now()
    iid=c.execute("""insert into computer_tasks(company_id,agent,supervisor,kind,label,url,instruction,actions,state,created,updated,dedupe_key)
      values(?,?,'19',?,?,?,?,?,'Queued',?,?,?)""",(cid,str(agent),kind,label,start,str(instruction or '')[:1000],json.dumps(aa),ts,ts,key)).lastrowid
    event(c,iid,cid,'queued',f'{label} · assigned to Agent {agent}')
    try:
        import agents; agents.log(c,'19',f'Computer task #{iid} assigned to Agent {agent} · {label}','Info',iid)
    except Exception: pass
    return iid

def event(c,task_id,cid,kind,detail='',screenshot=''):
    c.execute('insert into computer_events(task_id,company_id,ts,kind,detail,screenshot) values(?,?,?,?,?,?)',
              (int(task_id),int(cid),now(),str(kind)[:50],str(detail)[:1000],str(screenshot)[:400]))

def _task_state(c,tid,state,**kw):
    cols=[];vals=[]
    for k,v in kw.items(): cols.append(k+'=?'); vals.append(v)
    cols.extend(['state=?','updated=?']); vals.extend([state,now(),tid])
    c.execute('update computer_tasks set '+','.join(cols)+' where id=?',vals)

def _challenge(page):
    try:
        text=page.locator('body').inner_text(timeout=1500)[:12000]
        return CHALLENGE.search(text)
    except Exception:return None

def _masked_screenshot(page,path):
    masks=page.locator('input[type=password],input[autocomplete*=password i],input[autocomplete=one-time-code],input[autocomplete=current-password],input[autocomplete=new-password]')
    page.screenshot(path=str(path),type='jpeg',quality=48,full_page=False,animations='disabled',mask=[masks],mask_color='#111111',timeout=7000)

def _execute(page,action,cid,task_id,a,downloads):
    typ=action['type']; detail=''; shot=''
    if typ=='navigate':
        url=_public_url(action['url'])
        page.goto(url,wait_until='domcontentloaded',timeout=25000)
        detail='Opened '+urlsplit(page.url).hostname
    elif typ=='read':
        detail=page.locator('body').inner_text(timeout=10000)[:TEXT_LIMIT]
    elif typ=='click':
        loc=page.locator(action['selector']).first
        name=((loc.get_attribute('aria-label',timeout=3000) or '')+' '+(loc.inner_text(timeout=3000) or '')).strip()[:250]
        if SENSITIVE.search(name): raise PermissionError('This control may send, publish, join, submit, or change an external account. Owner intervention required.')
        href=(loc.get_attribute('href',timeout=3000) or '').strip().lower()
        if href.startswith(('javascript:','data:')):raise PermissionError('Script and data links are blocked')
        if href and urlsplit(href).scheme and urlsplit(href).scheme not in ('http','https'):raise PermissionError('External application links require owner handoff')
        tag=(loc.evaluate('e => e.tagName.toLowerCase()') or '')
        button_type=(loc.get_attribute('type',timeout=3000) or '').lower()
        if button_type=='submit' or tag=='input' and button_type in ('submit','image'):
            raise PermissionError('Form submissions require owner handoff')
        if tag=='button' and not name: raise PermissionError('Unlabeled buttons require owner intervention')
        loc.click(timeout=8000); detail='Clicked '+(name or action['selector'])
    elif typ=='fill':
        loc=page.locator(action['selector']).first
        field_type=(loc.get_attribute('type',timeout=3000) or '').lower()
        autocomplete=(loc.get_attribute('autocomplete',timeout=3000) or '').lower()
        field_name=' '.join(loc.get_attribute(k,timeout=3000) or '' for k in ('name','id','aria-label','placeholder'))
        if field_type in ('password','file','hidden') or autocomplete in ('current-password','new-password','one-time-code') or SENSITIVE_FIELD.search(field_name):
            raise PermissionError('Credential and hidden fields are never filled by agents')
        loc.fill(action['value'],timeout=8000); detail='Filled '+action['selector']+' (value withheld)'
    elif typ=='scroll':
        page.mouse.wheel(0,action['delta']);detail=f"Scrolled {action['delta']} px"
    elif typ=='upload':
        with a.db() as c:row=c.execute('select path,name from company_assets where id=? and company_id=?',(action['asset_id'],cid)).fetchone()
        if not row: raise ValueError('Company asset is no longer available')
        page.locator(action['selector']).set_input_files(row['path'],timeout=10000);detail='Attached authorized asset '+row['name'][:100]
    elif typ=='screenshot':
        folder=Path(a.HOME)/'computer-use'/'screenshots'/str(cid);folder.mkdir(parents=True,exist_ok=True)
        path=folder/f'task-{task_id}-{now()}.jpg';_masked_screenshot(page,path);shot=str(path)
        detail='Captured redacted page screenshot'
    elif typ=='verify':
        if action.get('text'):
            found=page.get_by_text(action['text'],exact=False).count()>0
            if not found: raise AssertionError('Expected visible page text was not found')
            detail='Verified expected visible text'
        if action.get('url_contains'):
            found=str(action['url_contains']) in page.url
            if not found: raise AssertionError('Expected URL fragment was not found')
            detail='Verified current URL'
    elif typ=='download':
        with page.expect_download(timeout=15000) as dlinfo: page.locator(action['selector']).click(timeout=8000)
        dl=dlinfo.value; name=Path(dl.suggested_filename).name
        if Path(name).suffix.lower() not in ('.pdf','.csv','.xlsx','.xls'):
            raise PermissionError('Only document and image report downloads are allowed')
        path=downloads/name;dl.save_as(str(path))
        if path.stat().st_size>DOWNLOAD_LIMIT: path.unlink(missing_ok=True);raise ValueError('Report exceeds the 20 MB limit')
        detail='Saved authorized report '+name[:100]
    return detail,shot

def _blocked_route(route):
    """Avoid private-network targets if a public page redirects or injects a local link."""
    try:
        u=urlsplit(route.request.url); h=(u.hostname or '').lower().rstrip('.')
        if u.scheme not in ('http','https') or h in ('localhost','localhost.localdomain') or h.endswith(('.local','.internal','.test')):
            return route.abort('blockedbyclient')
        if u.scheme!='https' and h!='127.0.0.1':return route.abort('blockedbyclient')
        try:
            ip=__import__('ipaddress').ip_address(h)
            if not ip.is_global:return route.abort('blockedbyclient')
        except ValueError:
            try:
                ips={info[4][0] for info in socket.getaddrinfo(h,u.port or (443 if u.scheme=='https' else 80),type=socket.SOCK_STREAM)}
                if not ips or any(not __import__('ipaddress').ip_address(ip).is_global for ip in ips):return route.abort('blockedbyclient')
            except (OSError,ValueError):return route.abort('blockedbyclient')
        return route.continue_()
    except Exception:
        try: route.abort('blockedbyclient')
        except Exception: pass

def _browser_executable():
    choices=[os.environ.get('OMNI_CHROME'),r'C:\Program Files\Google\Chrome\Application\chrome.exe',r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe']
    return next((x for x in choices if x and Path(x).is_file()),None)

def worker(a,poll=1):
    """Serial Playwright owner thread. Separate user-data-dir per company; never attach to personal Chrome."""
    global worker_thread
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            contexts={}; pages={};last_used={}
            last_stall_check=0
            while not stop_event.is_set():
                task_ctx=None;job=None;emergency_on=False
                try:
                    with a.db() as c:
                        setup(c)
                        if time.time()-last_stall_check>15:
                            for stale in c.execute("select * from computer_tasks where state='Running' and updated<?",(now()-180,)).fetchall():
                                acts=json.loads(stale['actions'] or '[]');ix=int(stale['cursor'] or 0)
                                safe=ix<len(acts) and acts[ix].get('type') in ('navigate','read','scroll','screenshot','verify')
                                why='Browser task heartbeat missing for 3 minutes'
                                if safe and int(stale['attempts'] or 0)<2:
                                    _task_state(c,stale['id'],'Queued',error=why+' · safe read action requeued once')
                                    event(c,stale['id'],stale['company_id'],'recovered',why+' · idempotent step only')
                                    try:
                                        import agents;agents.log(c,'19',f'Computer task #{stale["id"]} recovered · safe read action requeued once','Alert',stale['id'])
                                    except Exception:pass
                                else:
                                    _task_state(c,stale['id'],'Failed',error=why+' · owner review required',finished=now(),intervention='Agent 19 stopped the task to avoid repeating a possibly external action.')
                                    event(c,stale['id'],stale['company_id'],'stalled',why+' · owner review required')
                                    try:
                                        import agents;agents.log(c,'19',f'Computer task #{stale["id"]} stalled · owner intervention required','Alert',stale['id'])
                                    except Exception:pass
                            last_stall_check=time.time()
                        emergency=c.execute("select v from computer_settings where k='emergency'").fetchone()
                        if emergency and emergency[0]=='1':
                            emergency_on=True
                        else:
                            job=c.execute("select * from computer_tasks where state='Queued' order by created,id limit 1").fetchone()
                            # Close idle automation windows after 15 minutes. Their isolated Chrome profiles remain persistent.
                            for old_cid,ctx in list(contexts.items()):
                                manual=c.execute('select manual from computer_profiles where company_id=?',(old_cid,)).fetchone()
                                if not (manual and manual['manual']) and time.time()-last_used.get(old_cid,now())>900:
                                    try:ctx.close()
                                    except Exception:pass
                                    contexts.pop(old_cid,None);pages.pop(old_cid,None);last_used.pop(old_cid,None)
                                    c.execute("update computer_profiles set health='Profile saved · browser closed',updated=? where company_id=?",(now(),old_cid))
                        if job:
                            job=dict(job);cid=int(job['company_id']);tid=int(job['id'])
                            profile=c.execute('select * from computer_profiles where company_id=?',(cid,)).fetchone()
                            # A manual takeover is a hard lock for this company's browser context.
                            if profile and profile['manual']: job=None
                            else:
                                ensure_profile(c,cid,a)
                                c.execute("update computer_tasks set state='Running',started=coalesce(nullif(started,0),?),updated=?,attempts=attempts+1,intervention='' where id=?",(now(),now(),tid))
                                c.execute("update computer_profiles set health='Starting browser',last_seen=?,last_error='',updated=? where company_id=?",(now(),now(),cid))
                    if emergency_on:
                        for old_cid,ctx in list(contexts.items()):
                            try:ctx.close()
                            except Exception:pass
                            contexts.pop(old_cid,None);pages.pop(old_cid,None)
                        time.sleep(poll);continue
                    if job:
                        try:
                            if cid not in contexts:
                                profile_dir=_home(a)/'profiles'/str(cid);profile_dir.mkdir(parents=True,exist_ok=True)
                                executable=_browser_executable()
                                if not executable: raise RuntimeError('Install Chrome or set OMNI_CHROME to its executable path')
                                ctx=p.chromium.launch_persistent_context(user_data_dir=profile_dir,executable_path=executable,
                                      headless=False,viewport={'width':1280,'height':820},accept_downloads=True,
                                      args=['--disable-features=Translate','--no-first-run','--no-default-browser-check'])
                                ctx.route('**/*',_blocked_route)
                                contexts[cid]=ctx
                                pages[cid]=ctx.pages[0] if ctx.pages else ctx.new_page()
                            last_used[cid]=time.time()
                            page=pages[cid]
                            if job['kind']=='open':
                                if job['url']:page.goto(job['url'],wait_until='domcontentloaded',timeout=25000)
                                with a.db() as c:
                                    c.execute("update computer_profiles set health='Manual control',manual=1,last_seen=?,last_error='',updated=? where company_id=?",(now(),now(),cid))
                                    _task_state(c,tid,'Awaiting owner',started=now(),intervention='Sign in or complete verification in this company-only Chrome profile, then choose Resume.')
                                    event(c,tid,cid,'owner handoff','Dedicated company browser opened. No credentials or cookies are read.')
                                    try:
                                        import agents;agents.log(c,'19',f'Company browser profile opened for manual sign-in · company {cid}','Info',tid)
                                    except Exception:pass
                                time.sleep(poll);continue
                            with a.db() as c:
                                c.execute("update computer_profiles set health='Connected',manual=0,last_seen=?,last_error='',updated=? where company_id=?",(now(),now(),cid))
                                event(c,tid,cid,'started','Dedicated company browser task started')
                            # Agent task execution is recorded in the core agent ledger as well as the browser ledger.
                            try:
                                import agents
                                task_ctx=agents.task(a,str(job['agent']),'browser',ref=str(tid),source=job['url'],target=f"company {cid} · browser",label=job['label'])
                                task_ctx.__enter__()
                            except Exception: task_ctx=None
                        except Exception as ex:
                            with a.db() as c:
                                _task_state(c,tid,'Failed',error=f'{type(ex).__name__}: {ex}'[:500],finished=now())
                                c.execute("update computer_profiles set health='Error',last_error=?,updated=? where company_id=?",(type(ex).__name__,now(),cid))
                                event(c,tid,cid,'failed',f'{type(ex).__name__}: {str(ex)[:300]}')
                            job=None
                    if not job:
                        time.sleep(poll);continue
                    outcome='Done';details=[];actions=json.loads(job['actions'] or '[]');downloads=Path(a.HOME)/'computer-use'/'downloads'/str(cid);downloads.mkdir(parents=True,exist_ok=True)
                    start=int(job['cursor'] or 0)
                    try:
                        for ix in range(start,len(actions)):
                            with a.db() as c:
                                fresh=c.execute('select state from computer_tasks where id=?',(tid,)).fetchone()
                                prof=c.execute('select manual from computer_profiles where company_id=?',(cid,)).fetchone()
                                if not fresh or fresh['state']=='Stopped': outcome='Stopped';break
                                if fresh['state']=='Paused' or (prof and prof['manual']): outcome='Paused';break
                                if job['agent']!='owner':
                                    import agents
                                    if not agents.allowed(a,str(job['agent'])):
                                        outcome='Paused'
                                        with a.db() as c:
                                            _task_state(c,tid,'Paused',intervention='Assigned agent is paused or stopped')
                                            event(c,tid,cid,'agent control','Agent control changed; task paused before its next browser action')
                                        break
                                c.execute('update computer_tasks set cursor=?,progress=?,updated=? where id=?',(ix,len(actions),now(),tid))
                            try:
                                detail,shot=_execute(page,actions[ix],cid,tid,a,downloads)
                                if shot:
                                    with a.db() as c:event(c,tid,cid,'screenshot',detail,shot)
                                else:
                                    with a.db() as c:event(c,tid,cid,'action '+actions[ix]['type'],detail)
                                details.append(detail)
                                with a.db() as c:
                                    c.execute('update computer_tasks set cursor=?,progress=?,updated=?,result=? where id=?',(ix+1,len(actions),now(),'\n'.join(details)[-5000:],tid))
                                    c.execute('update computer_profiles set current_url=?,health=?,last_seen=?,updated=? where company_id=?',(page.url,'Connected',now(),now(),cid))
                                last_used[cid]=time.time()
                                challenge=_challenge(page)
                                if challenge:
                                    outcome='Awaiting owner'; why='Security challenge or login check detected. Complete it manually in the visible profile.'
                                    with a.db() as c:
                                        _task_state(c,tid,'Awaiting owner',cursor=ix+1,intervention=why)
                                        c.execute("update computer_profiles set health='Owner intervention',manual=1,updated=? where company_id=?",(now(),cid))
                                        event(c,tid,cid,'owner intervention',why)
                                    break
                                with a.db() as c:
                                    ctrl=c.execute('select state from computer_tasks where id=?',(tid,)).fetchone()
                                    if ctrl and ctrl['state']=='Paused':outcome='Paused';break
                            except PermissionError as ex:
                                outcome='Awaiting owner';why=str(ex)
                                with a.db() as c:
                                    _task_state(c,tid,'Awaiting owner',cursor=ix,intervention=why)
                                    c.execute("update computer_profiles set health='Owner intervention',manual=1,updated=? where company_id=?",(now(),cid))
                                    event(c,tid,cid,'owner intervention',why)
                                break
                            except Exception as ex:
                                outcome='Failed';why=f'{type(ex).__name__}: {str(ex)[:300]}'
                                with a.db() as c:
                                    _task_state(c,tid,'Failed',cursor=ix,error=why,finished=now())
                                    c.execute("update computer_profiles set health='Error',last_error=?,updated=? where company_id=?",(why[:300],now(),cid))
                                    event(c,tid,cid,'failed action',why)
                                break
                        if outcome not in ('Paused','Awaiting owner','Failed','Stopped'):
                            outcome='Done'
                    finally:
                        with a.db() as c:
                            if outcome in ('Done','Stopped'):
                                _task_state(c,tid,outcome,finished=now(),error='',intervention='')
                                event(c,tid,cid,outcome.lower(),'Task '+outcome.lower()+' · '+str(len(details))+' action(s) completed')
                            if outcome=='Paused':_task_state(c,tid,'Paused',intervention='Paused by owner')
                        if task_ctx:
                            try:
                                if outcome in ('Done','Stopped','Awaiting owner','Paused'):task_ctx.ok(f'Browser task {outcome.lower()}')
                                else:task_ctx.fail('Browser task failed')
                                task_ctx.__exit__(None,None,None)
                            except Exception:pass
                except Exception as ex:
                    try:
                        with a.db() as c:a.log(c,f'Computer-use worker · {type(ex).__name__} {str(ex)[:160]}',0,'Error')
                    except Exception:pass
                    time.sleep(2)
                time.sleep(poll)
            for ctx in list(contexts.values()):
                try:ctx.close()
                except Exception:pass
    except Exception as ex:
        try:
            with a.db() as c:
                setup(c);c.execute("insert or replace into computer_settings values('worker_error',?)",(f'{type(ex).__name__}: {str(ex)[:300]}',))
                a.log(c,'Computer-use worker failed · '+type(ex).__name__+' '+str(ex)[:150],0,'Error')
        except Exception:pass

def start(a):
    global worker_thread,supervisor_thread
    if worker_thread and worker_thread.is_alive():return worker_thread
    stop_event.clear();worker_thread=threading.Thread(target=worker,args=(a,),daemon=True,name='OmniComputerUse')
    worker_thread.start()
    if not supervisor_thread or not supervisor_thread.is_alive():
        supervisor_thread=threading.Thread(target=supervise,args=(a,),daemon=True,name='OmniComputerSupervisor');supervisor_thread.start()
    return worker_thread

def supervise(a):
    """Agent 19's lightweight restart monitor for the browser worker only."""
    failures=0
    while not stop_event.wait(10):
        if worker_thread and worker_thread.is_alive():continue
        if failures>=3:
            try:
                with a.db() as c:
                    c.execute("insert or replace into computer_settings values('worker_error',?)",('Browser worker stopped after three recovery attempts; owner review required.',))
                    import agents;agents.log(c,'19','Computer-use worker failed three times; owner intervention required','Alert')
            except Exception:pass
            return
        failures+=1
        try:
            with a.db() as c:import agents;agents.log(c,'19',f'Computer-use worker restart {failures}/3','Alert')
        except Exception:pass
        start(a)

def stop(): stop_event.set()

def _preview(a,c,cid):
    r=c.execute("select screenshot from computer_events where company_id=? and screenshot!='' order by id desc limit 1",(cid,)).fetchone()
    if not r:return ''
    p=Path(r[0])
    if not p.is_file():return ''
    try:return 'data:image/jpeg;base64,'+base64.b64encode(p.read_bytes()).decode('ascii')
    except OSError:return ''

def dashboard(a,c,preview=False):
    setup(c)
    companies=[]
    for r in c.execute("select id,name,status from companies where status!='Archived' order by name").fetchall():
        ensure_profile(c,r['id'],a)
        p=c.execute('select * from computer_profiles where company_id=?',(r['id'],)).fetchone()
        t=c.execute("select * from computer_tasks where company_id=? order by id desc limit 1",(r['id'],)).fetchone()
        current=dict(t) if t else None
        if current:
            current.pop('actions',None)
            current['events']=[dict(e) for e in c.execute('select id,ts,kind,detail,screenshot from computer_events where task_id=? order by id',(current['id'],)).fetchall()]
        current_url=p['current_url']
        companies.append(dict(id=r['id'],name=r['name'],status=r['status'],browser=p['browser'],health=p['health'],manual=bool(p['manual']),url=current_url,
           profile_status='Dedicated isolated profile',task=current,preview=_preview(a,c,r['id']) if preview else '',last_error=p['last_error']))
    q=c.execute("select count(*) from computer_tasks where state='Queued'").fetchone()[0]
    err=c.execute("select v from computer_settings where k='worker_error'").fetchone()
    active=c.execute("select count(*) from computer_tasks where state in ('Running','Paused','Awaiting owner','Manual control')").fetchone()[0]
    history=[dict(r) for r in c.execute('select t.id,t.company_id,co.name company,t.agent,t.kind,t.label,t.state,t.created,t.started,t.finished,t.progress,t.error,t.intervention from computer_tasks t join companies co on co.id=t.company_id order by t.id desc limit 50')]
    day=now()-86400
    productivity=dict(completed=c.execute("select count(*) from computer_tasks where state='Done' and finished>=?",(day,)).fetchone()[0],
        failed=c.execute("select count(*) from computer_tasks where state='Failed' and updated>=?",(day,)).fetchone()[0],
        owner_interventions=c.execute("select count(*) from computer_tasks where state='Awaiting owner' and updated>=?",(day,)).fetchone()[0],
        completed_actions=c.execute("select count(*) from computer_events where ts>=? and kind like 'action %'",(day,)).fetchone()[0])
    return dict(companies=companies,history=history,queued=q,active=active,concurrency=MAX_PARALLEL,worker='Error' if err else 'Connected' if worker_thread and worker_thread.is_alive() else 'Starting',
                worker_error=err[0] if err else '',productivity=productivity,allowed_actions=['navigate','read','click safe controls','fill non-sensitive fields','scroll','attach company assets','download reports','screenshot','verify'],
                policy='External posts, messages, comments, group joins, submissions, purchases and deletes require owner action and are blocked in agent tasks.')

def action(a,d):
    sub=d.get('sub','dashboard');cid=int(d.get('company') or 0);tid=int(d.get('id') or 0)
    with a.db() as c:
        setup(c)
        if sub=='dashboard':return dashboard(a,c,bool(d.get('preview')))
        if sub=='open':
            ensure_profile(c,cid,a);r=company=c.execute('select name from companies where id=?',(cid,)).fetchone()
            if not r:raise ValueError('Choose an existing company')
            return dict(id=enqueue(a,c,cid,'owner','Open sign-in browser · '+r['name'],str(d.get('url') or ''),'Manual sign-in only',[],kind='open'))
        if sub=='enqueue':
            ag=str(d.get('agent') or 'owner');label=str(d.get('label') or '');url=str(d.get('url') or '')
            acts=d.get('actions') or ([dict(type='navigate',url=url),dict(type='read'),dict(type='screenshot')] if url else [])
            return dict(id=enqueue(a,c,cid,ag,label,url,str(d.get('instruction') or ''),acts))
        if sub in ('pause','resume','stop','manual','retry','owner_complete_action'):
            t=c.execute('select * from computer_tasks where id=? and company_id=?',(tid,cid)).fetchone()
            if not t:raise ValueError('No such browser task for this company')
            if sub=='pause':_task_state(c,tid,'Paused',intervention='Paused by owner');event(c,tid,cid,'paused','Owner paused browser actions')
            elif sub=='resume':
                p=c.execute('select manual from computer_profiles where company_id=?',(cid,)).fetchone()
                if p and p['manual']:c.execute('update computer_profiles set manual=0,health=? where company_id=?',('Connected',cid))
                if t['kind']=='open':
                    _task_state(c,tid,'Done',finished=now(),intervention='');event(c,tid,cid,'profile ready','Owner completed sign-in or profile review')
                else:_task_state(c,tid,'Queued',intervention='');event(c,tid,cid,'resumed','Owner resumed browser actions')
            elif sub=='owner_complete_action':
                if t['state']!='Awaiting owner':raise ValueError('Task is not waiting for an owner action')
                acts=json.loads(t['actions'] or '[]');cursor=int(t['cursor'] or 0)
                if cursor>=len(acts):raise ValueError('No pending action to confirm')
                _task_state(c,tid,'Queued',cursor=cursor+1,progress=len(acts),intervention='Owner confirmed the requested external action')
                c.execute('update computer_profiles set manual=0,health=?,updated=? where company_id=?',('Connected',now(),cid))
                event(c,tid,cid,'owner approved step','Owner completed the external action manually; automation continues after it')
            elif sub=='manual':
                c.execute('update computer_profiles set manual=1,health=?,updated=? where company_id=?',('Manual control',now(),cid))
                if t['state']=='Running':_task_state(c,tid,'Paused',intervention='Owner took over the browser')
                event(c,tid,cid,'takeover','Browser automation paused; owner has manual control')
            elif sub=='stop':_task_state(c,tid,'Stopped',finished=now(),intervention='Stopped by owner');event(c,tid,cid,'stopped','Owner stopped task')
            elif sub=='retry':
                if t['state'] not in ('Failed','Stopped','Done'):raise ValueError('Only failed, stopped or completed tasks can be retried')
                _task_state(c,tid,'Queued',cursor=0,progress=0,finished=0,error='',intervention='');event(c,tid,cid,'retry','Owner retried task')
            return True
        if sub=='emergency':
            on=bool(d.get('on',True));c.execute("insert or replace into computer_settings values('emergency',?)",('1' if on else '0',))
            if on:
                c.execute("update computer_tasks set state='Stopped',finished=?,updated=?,intervention='Emergency stop by owner' where state in ('Queued','Running','Paused','Awaiting owner')",(now(),now()))
                c.execute("update computer_profiles set manual=1,health='Emergency stop',updated=?",(now(),))
            else:c.execute("update computer_profiles set manual=0,health='Ready for owner or queued work',updated=? where health='Emergency stop'",(now(),))
            event(c,0,0,'emergency stop','Owner '+('activated' if on else 'cleared')+' computer-use emergency stop')
            return dict(active=0,emergency=on)
    raise ValueError('Unknown computer-use operation')

def company(c,cid):
    r=c.execute('select id from companies where id=?',(cid,)).fetchone()
    if not r:raise ValueError('Choose an existing company')
    return r
