"""Agent registry, task records and controls (Phase 0).

19 agents from OMNI-PRO-AGENT-SPEC.md, mapped to the code that exists today (CLAUDE-CODE-HANDOFF.md section 3).
Existing modules record their work as tasks through task(). Agents that are not built show "Not built".
Python enforces the controls: a stopped or paused agent's work is skipped by the worker loops, and
"research only" holds outgoing mail inside desk.deliver."""
import json, re, threading, time, sqlite3
from contextlib import closing

# id, name, division, assigned model, build state, where the work runs today
REGISTRY = [
 ('01','Opportunity Hunter','Lead generation','qwen3.5:9b','Built','OpenStreetMap discovery, directories, campaigns, source watches'),
 ('02','Company Researcher','Lead generation','qwen3.5:9b','Built','company reports (facts vs assumptions), evidence reviews, research briefs'),
 ('03','Decision-Maker Finder','Lead generation','qwen3.5:9b','Built','contact ranking in Python, one active contact per company'),
 ('04','Lead Qualifier','Lead generation','qwen3.5:4b','Built','business check, Prospect and Opportunity scoring tracks'),
 ('05','Solution Architect','Solutions and sales','qwen3.5:9b','Built','solutions.design: requirements with sources, categories, architecture, risks, questions, roadmap; intelligence.strategy for drafts'),
 ('06','Email Writer','Solutions and sales','qwen3.5:9b','Built','pipeline.work drafts with size-aware tone and contact greeting, senior review, subject lines'),
 ('07','Outreach Manager','Solutions and sales','qwen3.5:4b','Built','outreach.guard rules in desk.deliver, approvals, caps, warm-up, suppression'),
 ('08','Follow-Up Manager','Solutions and sales','qwen3.5:9b','Built','outreach.followups: day 3, 7, 14 in the same thread, close day 15, reviewer-checked'),
 ('09','AI Sales Assistant','Solutions and sales','qwen3.5:9b','Built','reply desk analysis + spec response table (relations.handle), escalations, approved-information drafts'),
 ('10','Calendar Manager','Solutions and sales','qwen3.5:4b','Built','slot proposals, customer choice, reschedules, reminders, pre-meeting briefs; coordination.py bookings'),
 ('11','Proposal Generator','Proposals and intelligence','qwen3.6:27b','Built','solutions.build: 16 sections, [VERIFY], versions, DOCX/PDF, RFP reading, owner approval; proposals.py studio'),
 ('12','Performance Analyst','Proposals and intelligence','qwen3.5:9b','Built','analytics.py: spec metrics, daily/weekly/monthly reports, decline alerts, recommendations; intelligence.choose A/B'),
 ('13','Enterprise Hunter','Enterprise and partnerships','qwen3.5:9b','Built','enterprise.hunt: supplier/procurement pages and portals of enterprise-size companies Discovery found'),
 ('14','Partnership Manager','Enterprise and partnerships','qwen3.5:9b','Built','enterprise.partners: partner-program pages of same-service firms Discovery found; partnerships table'),
 ('15','Vendor Registration','Enterprise and partnerships','qwen3.5:9b','Built','procurement: checklists, missing documents, renewal alerts for SAP/Coupa/Oracle/JAGGAER/state-local portals · never submits'),
 ('16','Procurement Intelligence','Procurement and relationships','qwen3.5:9b','Built','procurement: state/local bid pages and feeds, due dates, amendments, bid/no-bid, deadline alerts · no federal · never submits'),
 ('17','Relationship Manager','Procurement and relationships','qwen3.5:9b','Built','accounts, stakeholders, commitments, next contact, attention alerts, no contradictory outreach'),
 ('18','Partnership Proposals','Procurement and relationships','qwen3.6:27b','Built','enterprise.proposal18: partnership proposal drafts, DOCX/PDF, owner decides terms · never sends'),
 ('19','Chief AI Manager','Executive','qwen3.5:9b','Built','chief.py: chat with fixed intents over read-only SQL, 4 confirmed controls, daily summary'),
]
import marketing as _mk
REGISTRY += _mk.MARKETING_AGENTS        # marketing department 20-28 (MARKETING-BUILD-PLAN.md): one office, Agent 19 over sales and marketing
NAMES = {r[0]: r[1] for r in REGISTRY}
CHANNEL_AGENT = {'Direct':'01','Enterprise':'13','Partnerships':'14','Public sector':'16'}
STALL = 600                    # no heartbeat for 10 minutes
RETRY_MAX = 3
# Spec section 8 memory categories → tables (existing ones reused, missing ones added below).
MEMORY = [
 ('Company memory','d10_prospects, finds, company_reports'),
 ('Contact memory','leads, contacts, stakeholders, accounts.preferences'),
 ('Opportunity memory','finds, work7, campaigns7, d10_candidates'),
 ('Conversation memory','conversations, mail, events'),
 ('Meeting memory','meetings, conversations.booking, commitments'),
 ('Proposal memory','drafts6, proposal_mail6, reviews8'),
 ('Partnership memory','partnerships (new)'),
 ('Procurement memory','finds (Public sector), audits5, sources5, jobs5, checks5'),
 ('Technical memory','library9 (approved services and capabilities)'),
 ('Learning memory','sent8, activity9, rejected9'),
 ('Agent memory','agents, tasks, agent_log (new)'),
 ('Error memory','errors (new), agent_log'),
 ('Financial memory','deals (new), prices9'),
 ('Document memory','library9, sources5, ResearchInbox folder'),
 ('Owner preference memory','owner_prefs (new)'),
]
local = threading.local()
def current():return getattr(local,'agent','')

def setup(c):
    c.executescript("""
    create table if not exists agents(id text primary key,name text,division text,model text,build text,location text,control text default 'On',
      status text default 'Idle',task text default '',started integer default 0,heartbeat integer default 0,done integer default 0,failed integer default 0,
      retries integer default 0,seconds real default 0,last_success text default '',last_success_ts integer default 0,last_error text default '',
      last_error_ts integer default 0,next_action text default '');
    create table if not exists tasks(id integer primary key,agent text,kind text,ref text default '',payload text default '',state text,attempts integer default 1,
      created integer,started integer,finished integer,next_at integer default 0,source text default '',target text default '',result text default '');
    create index if not exists tasks_agent on tasks(agent,state);
    create table if not exists agent_log(id integer primary key,ts integer,agent text,level text,msg text,task integer);
    create table if not exists large_calls(id integer primary key,ts integer,agent text,model text,used text,outcome text,seconds real,load real,gen real,tokens integer,fallback real);
    create table if not exists errors(id integer primary key,ts integer,agent text,task integer,error text,recovery text default '');
    create table if not exists meetings(id integer primary key,lid integer,conversation integer,starts integer,link text,outcome text default '',commitments text default '',created integer);
    create table if not exists partnerships(id integer primary key,company text,domain text,category text,stage text default 'Identified',terms text default '',notes text default '',updated integer);
    create table if not exists deals(id integer primary key,lid integer,fid integer,value real,kind text default 'Estimate',note text default '',ts integer);
    create table if not exists owner_prefs(k text primary key,v text,updated integer);
    """)
    for r in REGISTRY:
        c.execute('insert or ignore into agents(id,name,division,model,build,location) values(?,?,?,?,?,?)',r)
        c.execute('update agents set name=?,division=?,model=?,build=?,location=? where id=?',r[1:]+(r[0],))
    c.execute("update tasks set state='Stalled',finished=?,result='Interrupted by restart' where state='Running'",(int(time.time()),))
    c.execute("update agents set status='Idle',task='' where status in ('Running','Recovering')")
    c.execute('delete from agent_log where id<(select max(id)-5000 from agent_log)')
def flag(c,k):
    r=c.execute('select v from settings where k=?',(k,)).fetchone()
    return bool(r and r[0]=='1')
def setflag(c,k,on):c.execute('insert or replace into settings values(?,?)',(k,'1' if on else '0'))
def paused(c):return flag(c,'agents_paused')
def mail_held(c):return flag(c,'mail_hold')
def allowed(a,agent):
    with a.db() as c:
        if paused(c):return False
        if agent in ('01','02','03','04','05','06','07','08','11','12','13','14','15','16','17','18'):
            import rotation
            if not rotation.home_allowed(c,agent):return False
        r=c.execute('select control,build from agents where id=?',(agent,)).fetchone()
        return bool(r and r['control']=='On' and r['build']!='Not built')
def channels(a):
    """Source-watch channels whose agent may run now."""
    return [ch for ch,ag in CHANNEL_AGENT.items() if allowed(a,ag)]
def log(c,agent,msg,level='Info',task=None):
    c.execute('insert into agent_log(ts,agent,level,msg,task) values(?,?,?,?,?)',(int(time.time()),agent,level,msg[:500],task))
def beat(a,agent,text=''):
    with a.db() as c:c.execute("update agents set heartbeat=?,task=case when ?='' then task else ? end where id=?",(a.now(),text,text[:200],agent))

class task:
    """with agents.task(a,'01','map',ref='...',source='...',target='...') as t: ...   t.ok('...') / t.fail('...')"""
    def __init__(self,a,agent,kind,ref='',payload='',source='',target='',label=''):
        self.a,self.agent,self.kind,self.ref=a,agent,kind,str(ref)
        self.payload,self.source,self.target=payload,source,target
        self.label=label or kind;self.outcome=None;self.msg='';self.next=''
    def ok(self,msg=''):self.outcome,self.msg='Done',msg
    def fail(self,msg,next=''):self.outcome,self.msg,self.next='Failed',msg,next
    def __enter__(self):
        a=self.a;self.t0=time.time();self.prev=current();local.agent=self.agent
        with a.db() as c:
            # A task that failed, stalled or was requeued counts towards the retry limit of the next attempt on the same record.
            prior=c.execute("select max(attempts) from tasks where agent=? and kind=? and ref=? and state in ('Failed','Retry','Stalled','Requeued')",(self.agent,self.kind,self.ref)).fetchone()[0] if self.ref else None
            self.attempts=(prior or 0)+1
            if prior:c.execute("update tasks set state='Superseded' where agent=? and kind=? and ref=? and state in ('Failed','Retry','Stalled','Requeued')",(self.agent,self.kind,self.ref))
            self.id=c.execute('insert into tasks(agent,kind,ref,payload,state,attempts,created,started,source,target) values(?,?,?,?,?,?,?,?,?,?)',
                (self.agent,self.kind,self.ref,str(self.payload)[:2000],'Running',self.attempts,a.now(),a.now(),self.source[:300],self.target[:300])).lastrowid
            c.execute("update agents set status=?,task=?,started=?,heartbeat=?,retries=retries+? where id=?",
                ('Recovering' if self.attempts>1 else 'Running',self.label[:200],a.now(),a.now(),int(self.attempts>1),self.agent))
        return self
    def __exit__(self,kind,err,tb):
        a=self.a;local.agent=self.prev
        if err is not None:self.outcome,self.msg='Failed',type(err).__name__+' '+str(err)[:200]
        state=self.outcome or 'Done';secs=time.time()-self.t0
        retry=state=='Failed' and self.kind in RETRY and self.attempts<RETRY_MAX
        with a.db() as c:
            nxt=a.now()+60*2**self.attempts if retry else 0
            c.execute('update tasks set state=?,finished=?,result=?,next_at=? where id=?',('Retry' if retry else state,a.now(),self.msg[:500],nxt,self.id))
            if state=='Done':
                c.execute("""update agents set status='Idle',task='',heartbeat=?,done=done+1,seconds=(seconds*done+?)/(done+1),last_success=?,last_success_ts=? where id=?""",
                    (a.now(),secs,(self.label+(' · '+self.msg if self.msg else ''))[:300],a.now(),self.agent))
                # A retry that eventually worked must not leave its transient failure
                # looking like a current blocker. Keep the failed task rows/counter as history.
                c.execute("update agents set last_error='',last_error_ts=0 where id=? and last_error_ts<=?", (self.agent,self.t0))
                if self.ref:
                    try:
                        import standards
                        ref=f'{self.kind}:{self.ref}'
                        pending=c.execute("select id from agent_escalations where agent=? and ref=? and route='19' and status in ('Open','Forwarded') order by id desc",
                                          (self.agent,ref)).fetchall()
                        for escalation in pending:
                            standards.answer(a,c,escalation['id'],f'The retry completed successfully: {self.msg or self.label}.',by='19')
                    except Exception:
                        # Task completion is authoritative; escalation maintenance must not
                        # turn a successful unit of work into a failed one.
                        pass
            else:
                c.execute("update agents set status=?,task='',heartbeat=?,failed=failed+1,last_error=?,last_error_ts=?,next_action=? where id=?",
                    ('Recovering' if retry else 'Failed',a.now(),(self.label+' · '+self.msg)[:300],a.now(),
                     f'Automatic retry {self.attempts+1}/{RETRY_MAX} at '+time.strftime('%H:%M',time.localtime(nxt)) if retry else self.next or 'Waiting for owner: retry or check the error',self.agent))
                c.execute('insert into errors(ts,agent,task,error,recovery) values(?,?,?,?,?)',(a.now(),self.agent,self.id,self.msg[:500],'Automatic retry scheduled' if retry else ''))
                log(c,self.agent,self.label+' failed · '+self.msg,'Error',self.id)
        return False                                # never swallow exceptions

# Retry handlers make the underlying record eligible again. Sending (07) is never retried blindly.
def _candidate(a,c,ref):c.execute("update d10_candidates set state='New',note='Retry' where domain=?",(ref,))
def _work(a,c,ref):c.execute("update work7 set state='Waiting',updated=? where fid=?",(a.now(),int(ref)))
def _watch(a,c,ref):c.execute('update watches set due=0 where id=?',(int(ref),))
def _campaign(a,c,ref):c.execute('update campaigns7 set due=0 where id=?',(int(ref),))
def _reply(a,c,ref):c.execute("update conversations set intent='Pending' where id=? and intent not in ('Pending','Working')",(int(ref),))
def _study(a,c,ref):c.execute("update finds set task='Analyze' where id=? and task=''",(int(ref),))
# 'map' (OpenStreetMap) is not here: discovery backs off 15 minutes itself, as the Overpass policy asks.
RETRY = {'qualify':_candidate,'pipeline':_work,'watch':_watch,'campaign':_campaign,'reply':_reply,'study':_study}

def loop(a,ticks,pause=10):
    """Sales-side worker (Agents 07, 08 and later phases). Each tick checks its own agent controls."""
    while True:
        try:
            with a.db() as c:stopped=paused(c)
            if not stopped:
                for t in ticks:
                    try:t(a)
                    except Exception as e:
                        with a.db() as c:a.log(c,'Agent worker • '+t.__module__+' • '+type(e).__name__+' '+str(e)[:150],0,'Error')
        except Exception:pass
        time.sleep(pause)
_last_maintain = 0
def maintain(a,force=False):
    """Reset stalled tasks and run due automatic retries. Called by the research worker."""
    global _last_maintain
    if not force and time.time()-_last_maintain<30:return 0
    _last_maintain=time.time();n=0
    with a.db() as c:
        for t in c.execute("select t.* from tasks t join agents g on g.id=t.agent where t.state='Running' and t.started<? and g.heartbeat<?",(a.now()-STALL,a.now()-STALL)).fetchall():
            c.execute("update tasks set state=?,finished=?,result='No heartbeat for 10 minutes',next_at=? where id=?",
                ('Retry' if t['kind'] in RETRY and t['attempts']<RETRY_MAX else 'Stalled',a.now(),a.now(),t['id']))
            c.execute("update agents set status='Recovering',task='',next_action='Stalled task reset' where id=?",(t['agent'],))
            c.execute('insert into errors(ts,agent,task,error,recovery) values(?,?,?,?,?)',(a.now(),t['agent'],t['id'],'Stalled: no heartbeat for 10 minutes','Task reset'))
            log(c,t['agent'],'Stalled task reset · '+t['kind']+' '+t['ref'],'Alert',t['id']);n+=1
        if paused(c):return n
        for t in c.execute("select * from tasks where state='Retry' and next_at<=?",(a.now(),)).fetchall():
            if t['kind'] in RETRY and t['ref']:
                if has(c,'agent_escalations') and __import__('standards').held(c,t['agent'],t['kind']+':'+t['ref']):continue   # waits for its answer; the agent works on other items
                RETRY[t['kind']](a,c,t['ref'])
                c.execute("update tasks set state='Requeued' where id=?",(t['id'],))
                log(c,t['agent'],f"Automatic retry {t['attempts']+1}/{RETRY_MAX} · {t['kind']} {t['ref']}",'Info',t['id']);n+=1
    return n

def backlog(c):
    one=lambda q,*p:c.execute(q,p).fetchone()[0]
    out={'01':one("select count(*) from d10_osm where ran<?",int(time.time())-60*86400) if has(c,'d10_osm') else 0,
         '04':one("select count(*) from d10_candidates where state='New'") if has(c,'d10_candidates') else 0,
         '06':one("select count(*) from work7 where state='Waiting'"),
         '07':one("select count(*) from mail where state='Queued'"),
         '09':one("select count(*) from conversations where intent='Pending'"),
         '02':one("select count(*) from jobs5 where status='Waiting'")+one("select count(*) from finds where task='Analyze'")}
    for ch,ag in CHANNEL_AGENT.items():
        out[ag]=out.get(ag,0)+one('select count(*) from watches where active>0 and due<=? and channel=?',int(time.time()),ch)
    now=int(time.time())
    if has(c,'enterprise13'):
        out['13']+=one("select count(*) from d10_prospects where (size='enterprise' or status like 'Enterprise%') and domain not in (select domain from enterprise13)")
        out['14']+=one("select count(*) from d10_prospects where (competitor=1 or status='Partner candidate') and domain not in (select coalesce(domain,'') from partnerships where checked>0)")
    if has(c,'bids16'):out['16']+=one('select count(*) from proc_sources where active=1 and due<=?',now)+one("select count(*) from bids16 where status='Open' and checked<?",now-86400)
    if has(c,'proposal_requests'):out['11']=one("select count(*) from proposal_requests where state='Requested'")
    return out
def has(c,t):return bool(c.execute("select 1 from sqlite_master where type='table' and name=?",(t,)).fetchone())
def status(r,pausedall):
    if r['build']=='Not built':return 'Not built'
    if r['control']=='Stopped':return 'Stopped'
    if pausedall and r['status'] not in ('Running',):return 'Paused'
    if r['status']=='Running' and time.time()-r['heartbeat']>STALL:return 'Stalled'
    return r['status']
def dashboard(a,c):
    import models
    p=paused(c);held=mail_held(c);loads=models.loaded();names=[m['name'] for m in loads] if loads is not None else None
    pend=backlog(c);rows=[]
    for r in c.execute('select * from agents order by id').fetchall():
        r=dict(r);nb=r['build']=='Not built'
        r['state']=status(r,p)
        if nb:
            for k in ('done','failed','retries','seconds','heartbeat','started','last_success','last_error','task'):r[k]=None
            r['pending']=None;r['next_action']=next(x[5] for x in REGISTRY if x[0]==r['id'])
        else:
            r['pending']=c.execute("select count(*) from tasks where agent=? and state in ('Retry','Queued')",(r['id'],)).fetchone()[0]+pend.get(r['id'],0)
            t=c.execute('select source,target,kind from tasks where agent=? order by id desc limit 1',(r['id'],)).fetchone()
            r['source'],r['target']=(t['source'],t['target']) if t else ('','')
        assigned=models.choose(r['model']) if not nb else r['model']
        r['assigned']=assigned
        r['loaded']=None if names is None else (assigned if assigned in names else '')
        rows.append(r)
    import os
    backups=sorted((p.name for p in a.HOME.glob('backup-*.sqlite')),reverse=True)[:20]
    import discovery
    big=[dict(r) for r in c.execute('select * from large_calls order by id desc limit 30')]
    per={}
    for r in c.execute("select agent,count(*) n,avg(seconds) avg,max(seconds) mx,sum(used!=model) fb,sum(outcome='ok') ok from large_calls group by agent"):
        last=c.execute('select seconds,outcome,used,model from large_calls where agent=? order by id desc limit 1',(r['agent'],)).fetchone()
        per[r['agent']]=dict(calls=r['n'],avg=round(r['avg'] or 0,1),max=round(r['mx'] or 0,1),fallbacks=r['fb'],ok=r['ok'],last=round(last['seconds'],1),lastOutcome=last['outcome'],lastUsed=last['used'])
    for r in rows:r['large']=per.get(r['id'])
    evaluation=c.execute("select v from settings where k='local_eval_result'").fetchone()
    retryable = sum(row['n'] for row in c.execute(
        "select kind,count(*) n from tasks where state in ('Failed','Stalled','Retry') and ref!='' group by kind"
    ) if row['kind'] in RETRY)
    return dict(retryable=retryable,evaluation=json.loads(evaluation[0]) if evaluation else None,agents=rows,paused=p,mailHold=held,sending=bool(a.enabled),models=models.report(),largeCalls=big,memory=MEMORY,home=str(a.HOME),backups=backups,discovery=discovery.report24(c),
        failed=c.execute("select count(*) from tasks where state in ('Failed','Stalled','Retry')").fetchone()[0])
def history(c,agent,before=0):
    return [dict(r) for r in c.execute('select * from agent_log where agent=? and (?=0 or id<?) order by id desc limit 60',(agent,before,before))]
def retry_failed(a,c,agent=''):
    n=0
    for t in c.execute("select * from tasks where state in ('Failed','Stalled','Retry') and (?='' or agent=?)",(agent,agent)).fetchall():
        if t['kind'] not in RETRY or not t['ref']:
            continue
        RETRY[t['kind']](a,c,t['ref'])
        c.execute("update tasks set state='Requeued',next_at=0 where id=?",(t['id'],))
        c.execute("update agents set status='Idle',next_action='' where id=? and status in ('Failed','Recovering')",(t['agent'],))
        n+=1
    return n
def hold_mail(a,c,on,why):
    setflag(c,'mail_hold',on)
    if on:
        a.enabled=False;a.auto_since=0
        c.execute("update mail set state='Cancelled' where robot=1 and state='Queued'")
    a.log(c,'Outgoing mail '+('held · '+why if on else 'hold lifted · sending stays off until you enable it'),0,'Alert' if on else 'Info')
def restore(a,name):
    """Replace the live database with a backup made by this app. A safety backup is taken first.
    After a restore all agents are paused and outgoing mail is held until the owner resumes."""
    import research
    a.require(re.fullmatch(r'backup-\d+\.sqlite',name or ''),'Choose a backup from the list')
    src=a.HOME/name;a.require(src.exists(),'Backup not found')
    with closing(sqlite3.connect(src)) as s:a.require(s.execute('pragma integrity_check').fetchone()[0]=='ok','Backup failed its integrity check')
    with a.lock,research.gate:
        safety=a.HOME/('before-restore-'+str(time.time_ns())+'.sqlite')
        with a.db() as c,closing(sqlite3.connect(safety)) as dst:c.backup(dst)
        with closing(sqlite3.connect(src)) as s,closing(sqlite3.connect(a.HOME/'desk.sqlite',timeout=30)) as live:s.backup(live)
        a.enabled=False;a.auto_since=0
        with a.db() as c:
            a.schema(c);research.setup(c);setup(c)
            import rotation
            rotation.setup(c)
            setflag(c,'agents_paused',True);setflag(c,'mail_hold',True)
            a.log(c,'Database restored from '+name+' · safety copy '+safety.name+' · agents paused and mail held',0,'Alert')
    return safety.name
def action(a,d):
    sub=d.get('sub','');ag=str(d.get('agent',''))
    if sub in ('manage','assign','instructions','assignment_control'):
        import agent_assignments
        return agent_assignments.action(a,d)
    if sub=='dashboard':
        with a.db() as c:return dashboard(a,c)
    if sub=='history':
        with a.db() as c:return history(c,ag,int(d.get('before',0)))
    if sub=='restore':
        a.require(d.get('confirm')=='RESTORE','Type RESTORE to confirm')
        return restore(a,d.get('name'))
    if sub=='backup':return a.action(dict(op='backup'))
    with a.lock,a.db() as c:
        if ag:a.require(ag in NAMES,'Unknown agent')
        if sub in ('start','stop','restart'):
            a.require(c.execute('select build from agents where id=?',(ag,)).fetchone()[0]!='Not built','This agent is not built yet')
            if sub=='stop':c.execute("update agents set control='Stopped',next_action='Stopped by owner' where id=?",(ag,))
            else:
                c.execute("update agents set control='On',status='Idle',task='',next_action='' where id=?",(ag,))
                if sub=='restart':
                    for t in c.execute("select * from tasks where agent=? and state='Running'",(ag,)).fetchall():
                        if t['kind'] in RETRY and t['ref']:RETRY[t['kind']](a,c,t['ref'])
                        c.execute("update tasks set state='Stalled',finished=?,result='Reset by restart' where id=?",(a.now(),t['id']))
            log(c,ag,'Owner: '+sub,'Info');a.log(c,f'Agent {ag} {NAMES[ag]} · {sub}')
        elif sub=='retry':
            n=retry_failed(a,c,ag);a.log(c,f'Retry failed tasks · {n} requeued'+(f' · agent {ag}' if ag else ''));return n
        elif sub=='pauseall':setflag(c,'agents_paused',True);a.log(c,'All agents paused by owner',0,'Alert')
        elif sub=='resume':setflag(c,'agents_paused',False);a.log(c,'Agents resumed by owner')
        elif sub=='researchonly':hold_mail(a,c,True,'research only')
        elif sub=='mailresume':hold_mail(a,c,False,'')
        elif sub=='emergency':
            setflag(c,'agents_paused',True);hold_mail(a,c,True,'emergency stop')
            a.log(c,'EMERGENCY STOP · all agents paused, outgoing mail held and sending disabled. Running steps finish, nothing new starts.',0,'Alert')
        else:a.require(False,'Unknown agents action')
    return True
