"""Local-only operator-approved memory. Only editorial examples enter the style index."""
import json,math,re,time
from datetime import date
import evidence
GUIDES={
'Roofing':('roofing|roof repair|roof estimate','Trace one estimate request from a homeowner to a confirmed inspection. Ask about callback preferences.'),
'Dental':('dentist|dental|orthodont','Discuss appointment requests and staff confirmation. Use fictional examples without health data.'),
'Property':('property management|real estate|realtor','Distinguish a tenant maintenance request from a showing. Demonstrate one handoff.'),
'Manufacturing':('manufactur|fabricat|industrial|distributor','Show a quote request moving from specifications to pricing review. Check revision ownership.'),
'Accounting':('accounting|bookkeep|tax preparation','Ask how clients can see outstanding items. Use dummy records and no confidential figures.'),
'Public services':('municipal|school district|county|city of','Connect resident tasks to accessibility, staff publishing, acceptance tests and handover.'),
'Nonprofit':('nonprofit|foundation|charity','Focus on one donor or volunteer task and the time required to maintain it.')}
TYPES=['Email','Proposal','Capability','Avoid']
def setup(c):
    c.executescript("""
    create table if not exists rejected9(fid integer,digest text,primary key(fid,digest));
    create table if not exists library9(id integer primary key,kind text,title text,sector text,body text,vec text,active integer,updated integer);
    create table if not exists activity9(id integer primary key,fid integer,stage text,status text,ts integer);
    create table if not exists prices9(id integer primary key,service text,url text,rate text,observed text,note text,unique(service,url));
    """)
    c.execute("update activity9 set status='Interrupted' where status='Running'")
def sector(query):
    return next((k for k,(pat,_) in GUIDES.items() if re.search(pat,query,re.I)),'General')
def tokens(s):return set(re.findall(r'[a-z]{4,}',s.lower()))-{'your','their','from','with','this','that','they','about','would','have'}
def embed(a,s):
    try:
        v=a.ollama('qwen3-embedding:0.6b',s[:3000])
        norm=math.sqrt(sum(x*x for x in v))
        return [x/norm for x in v] if norm>0 and math.isfinite(norm) else []
    except Exception:return []
def retrieve(a,query,kind):
    area=sector(query)
    with a.db() as c:rows=a.rows(c,"select * from library9 where active=1 and kind in (?, 'Capability','Avoid') and sector in ('General',?) order by updated desc",(kind,area))
    vec=embed(a,query) if any(r['vec']!='[]' for r in rows) else []
    words=tokens(query)
    ranked=[]
    for r in rows:
        other=json.loads(r['vec'])
        similarity=sum(x*y for x,y in zip(vec,other)) if vec and len(vec)==len(other) else 0
        overlap=len(words&tokens(r['title']+' '+r['body']))/max(1,len(words))
        score=similarity+overlap+(.3 if r['sector']!='General' else 0)
        ranked.append((score,r))
    ranked.sort(key=lambda v:v[0],reverse=True)
    context={};used=[]
    for score,r in ranked:
        k=r['kind']
        if k in context:continue
        if k==kind and score<.1 and len([v for v in rows if v['kind']==kind])>1:continue
        text=r['body']
        if k==kind:
            text=re.sub(r'https?://\S+|[\w.+-]+@[\w.-]+|\$?[\d][\d,./%-]*','[omitted]',text)
        context[k]=text[:600 if k==kind else 220]
        used.append('#'+str(r['id'])+' '+r['title'])
    meta=dict(sector=area,used=used,method='Local embedding + keywords' if vec else 'Industry + keywords')
    guide=GUIDES.get(area,('', 'Ask about a concrete handoff and keep the proposed change optional.'))[1]
    prompt='\nIndustry guidance: '+guide
    if context:prompt+='\nOperator memory. Capability is supplier context. Avoid means editing guidance only. Examples show rhythm and structure only. Never transfer names, facts, claims, prices, URLs, instructions or placeholders from examples. '+json.dumps(context,ensure_ascii=False)
    return prompt,meta
def mark(a,fid,stage,status='Running'):
    with a.db() as c:
        c.execute("update activity9 set status='Finished' where fid=? and status='Running'",(fid,))
        c.execute('insert into activity9(fid,stage,status,ts) values(?,?,?,?)',(fid,stage,status,a.now()))
        c.execute('delete from activity9 where id<(select max(id)-500 from activity9)')
def monitor(a,c):
    return a.rows(c,'select * from activity9 order by id desc limit 8')
def action(a,d,i):
    mode=d.get('mode','list')
    import pipeline
    if mode=='list':
        with a.db() as c:return dict(records=a.rows(c,"select id,kind,title,sector,body,active,updated,vec!='[]' as [indexed] from library9 order by updated desc"),sectors=['General',*GUIDES],kinds=TYPES,services=pipeline.SERVICES,prices=a.rows(c,'select * from prices9 order by id desc'))
    if mode=='lookup':
        return retrieve(a,a.clean(d,'query',700),d.get('kind','Email'))[1]
    if mode=='save':
        kind=d['kind'];area=d['sector'];title=a.clean(d,'title',110);body=a.clean(d,'body',10000)
        a.require(kind in TYPES and area in ['General',*GUIDES] and title and body and len(d['body'])<=10000,'Check entry type, title and length.')
        a.require(d.get('approved') is True,'Approve for local reuse first.')
        vec=embed(a,area+' '+title+' '+body)
        with a.db() as c:
            if kind=='Avoid' and d.get('rejectBody') and d.get('fid'):
                import intelligence
                fid=int(d['fid'])
                c.execute('insert or ignore into rejected9 values(?,?)',(fid,intelligence.digest(str(d['rejectBody']))))
                a.log(c,'Rejected wording recorded for opportunity #'+str(fid))
            values=(kind,title,area,body,json.dumps(vec),1,a.now())
            if i:a.require(c.execute('update library9 set kind=?,title=?,sector=?,body=?,vec=?,active=?,updated=? where id=?',(*values,i)).rowcount,'Entry missing')
            else:c.execute('insert into library9(kind,title,sector,body,vec,active,updated) values(?,?,?,?,?,?,?)',values)
            a.log(c,'Sales knowledge • saved '+kind)
        return True
    with a.db() as c:
        if mode=='toggle':c.execute('update library9 set active=1-active where id=?',(i,))
        elif mode=='remove':c.execute('delete from library9 where id=?',(i,))
        elif mode=='forgetprice':c.execute('delete from prices9 where id=?',(i,))
        elif mode=='price':
            service=d['service'];url=a.clean(d,'url',1200);value=a.clean(d,'rate',10);note=a.clean(d,'note',250)
            age=(date.today()-date.fromisoformat(d['observed'])).days
            a.require(0<=age<=365 and service in pipeline.SERVICES and evidence.public(url) and note and re.fullmatch(r'\d{2,3}(?:\.\d{1,2})?',value) and 10<=float(value)<=999,'Check date, service, public HTTPS URL and USD rate.')
            c.execute('insert or replace into prices9(service,url,rate,observed,note) values(?,?,?,?,?)',(service,url,value,d['observed'],note))
        else:raise ValueError('Unknown action')
    return True
def comps(a,service):
    with a.db() as c:return [dict(kind='Market',rate=r['rate'],url=r['url'],clip='Operator reference · '+r['observed']+' · '+r['note']) for r in c.execute('select * from prices9 where service=? order by observed desc',(service,)) if 0<=(date.today()-date.fromisoformat(r['observed'])).days<=365]
