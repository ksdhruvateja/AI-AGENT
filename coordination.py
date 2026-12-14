"""Optional calendar. Credentials stay in memory. All slot IDs are UTC epoch seconds."""
from datetime import datetime,timezone,timedelta
import hashlib,threading
session=None
owner=''
guard=threading.Lock()
base='https://www.googleapis.com/calendar/v3/'
def connect(home,account):
    global session,owner
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import AuthorizedSession
    flow=InstalledAppFlow.from_client_secrets_file(str(home/'calendar.json'),
        scopes=['https://www.googleapis.com/auth/'+s for s in ('calendar.freebusy','calendar.events.owned','userinfo.email')]+['openid'],autogenerate_code_verifier=True)
    cred=flow.run_local_server(host='127.0.0.1',port=0,timeout_seconds=120,login_hint=account,access_type='online')
    client=AuthorizedSession(cred)
    who=client.get('https://www.googleapis.com/oauth2/v3/userinfo',timeout=15).json()
    if not who.get('email_verified') or who.get('email','').lower()!=account:raise ValueError('Choose the same Google account as Gmail')
    session,owner=client,account
def post(path,data):
    r=session.post(base+path,json=data,timeout=20)
    r.raise_for_status()
    return r.json()
def iso(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()
def epoch(x):return datetime.fromisoformat(x).timestamp()
def free(times):
    if not times:return []
    result=post('freeBusy',dict(timeMin=iso(min(times)-900),timeMax=iso(max(times)+2700),items=[dict(id='primary')]))
    cal=result['calendars']['primary']
    if cal.get('errors'):raise ValueError('Could not verify primary calendar availability')
    return [t for t in times if not any(t-900<epoch(b['end']) and t+2700>epoch(b['start']) for b in cal['busy'])]
def slots():
    from zoneinfo import ZoneInfo
    zone=ZoneInfo('America/Chicago')
    today=datetime.now(zone)
    monday=today.date()+timedelta(days=7-today.weekday())
    times=[int(datetime(d.year,d.month,d.day,h,m,tzinfo=zone).timestamp())
           for d in (monday+timedelta(days=i) for i in range(5))
           for h in range(9,17) for m in (0,30)]
    return [dict(t=t,label=datetime.fromtimestamp(t,zone).strftime('%a %b %d, %Y at %I:%M %p %Z')) for t in free(times)]
def book(t,lead,key):
    ident=hashlib.sha256(key.encode()).hexdigest()[:40]
    return post('calendars/primary/events?sendUpdates=all&conferenceDataVersion=1',
        dict(id=ident,summary='OmniDesk and '+lead['company'],start=dict(dateTime=iso(t)),end=dict(dateTime=iso(t+1800)),
             attendees=[dict(email=lead['email'])],conferenceData=dict(createRequest=dict(requestId=ident,conferenceSolutionKey=dict(type='hangoutsMeet')))))
