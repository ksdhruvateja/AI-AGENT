// OmniDesk legacy page code (moved unchanged from index.html on 12 Dec 2026 for the redesign).
// Renamed: render -> legacyRender, refresh -> legacyRefresh, go -> legacyGo (app.js owns routing and the refresh loop).
// legacyRender writes into #legacy inside the new layout. The token comes from the page's meta tag.
let DESK_TOKEN=document.querySelector('meta[name=desk]').content
const $=s=>document.querySelector(s),modal=$('dialog'),esc=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;'),dt=x=>x?new Date(x*1000).toLocaleString():'—',tabs=['Sales overview','All leads','Contacted','Mail queue','Inbox activity','Event log','System health','Settings','Reply desk','Research','Agents']
let S,page=0,timer,older=[],busy=false,detail=0
function toast(t){$('#toast').textContent=t;clearTimeout(timer);timer=setTimeout(()=>$('#toast').textContent='',6000)}
async function api(op,d={},opts={}){
  const body=JSON.stringify({...d,op})
  const signal=opts.signal||(opts.timeout?AbortSignal.timeout(opts.timeout):undefined)
  const post=()=>fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-Desk':DESK_TOKEN},body,signal})
  let response
  try{
    response=await post()
    if(response.status===403){
      const page=await fetch('/',{cache:'no-store',signal})
      if(!page.ok)throw Error('OmniDesk rejected this browser session. Reload the page.')
      const fresh=new DOMParser().parseFromString(await page.text(),'text/html').querySelector('meta[name=desk]')?.content
      if(!fresh||fresh===DESK_TOKEN)throw Error('OmniDesk rejected this browser session. Reload the page.')
      DESK_TOKEN=fresh
      response=await post()
    }
  }catch(error){
    if(signal?.aborted)throw Error('OmniDesk did not reply before the timeout. Check recent activity before retrying a command.')
    if(error instanceof TypeError)throw Error('This browser cannot reach the local OmniDesk server at '+location.origin+'.')
    throw error
  }
  if(response.status===403)throw Error('OmniDesk rejected this browser session. Reload the page.')
  const value=await response.json().catch(()=>null)
  if(!response.ok||value===null)throw Error(value?.error||'OmniDesk returned HTTP '+response.status+'.')
  return value
}
async function act(op,d={},close=true){try{let r=await api(op,d);if(close)modal.close();toast(op==='backup'?r:op==='import'?r+' leads imported':'Saved');await refresh();return true}catch(e){alert(e.message)}}
async function legacyRefresh(){if(busy)return;busy=true;try{S=await api('state');if(page===9)radar=await api('radar');if(page===10){AG=await api('agents',{sub:'dashboard'});OUT=await api('outreach',{sub:'status'}).catch(e=>({error:e.message}));REL=await api('relations',{sub:'status'}).catch(e=>({error:e.message}));SOL=await api('solutions',{sub:'status'}).catch(e=>({error:e.message}));ANA=await api('analytics',{}).catch(e=>({error:e.message}));ENT=await api('enterprise',{sub:'status'}).catch(e=>({error:e.message}));PROC=await api('procurement',{sub:'status'}).catch(e=>({error:e.message}));CHIEF=await api('chief',{sub:'status'}).catch(e=>({error:e.message}))};if(page===4)S.replies=await api('replies');if(!(document.activeElement&&document.activeElement.closest&&document.activeElement.closest('section form')&&document.activeElement.value))render();if(modal.open&&detail&&$('#trail')){let trail=$('#trail');trail.innerHTML=events(await api('history',{id:detail}));if($('#stage'))$('#stage').innerHTML=badge(lead(detail).status)}}catch(e){$('#alert').textContent='Live updates offline • '+e.message+' • check the server window.'}finally{busy=false}}
function legacyGo(p){page=p;if(p===9||p===10)refresh();older=[];$('#q').value='';$('#channel').value='';render()}
const lead=id=>S.leads.find(l=>l.id===id), badge=s=>'<em class="'+(['Error','Blocked','Failed','Uncertain','Bounce','Alert'].includes(s)?'warn':'')+'">'+esc(s)+'</em>',empty='<small>No records yet.</small>'
function leads(a){return a.map(l=>`<div class=line><div><b>${esc(l.company)}</b> · ${esc(l.channel)}<br><small>${esc(l.person)} · ${esc(l.email)}</small><br>${esc(l.need.slice(0,110))}</div><div>${badge(l.status)} <button onclick="openLead(${l.id})">Open →</button></div></div>`).join('')||empty}
function events(a){return a.map(x=>`<div class=line><div><small>${dt(x.ts)} · #${x.id} · ${esc(lead(x.lid)?.company||'System')}</small><pre>${esc(x.msg)}</pre></div>${badge(x.level)}</div>`).join('')||empty}
function mails(a){return a.map(m=>`<div class=line><div><b>${esc(lead(m.lid).company)}</b> · ${esc(m.subject)}<br><small>${esc(m.sender)} → ${esc(lead(m.lid).email)}<br>Queued ${dt(m.created)} · Earliest ${dt(m.due)} · Attempt completed ${dt(m.sent)}</small><details><summary>Message details</summary><pre>${esc(m.body)}</pre><small>${esc(m.mid)}</small></details></div><div>${badge(m.state)} ${m.state==='Queued'?'<button onclick="act(\'cancel\',{id:'+m.id+'})">Cancel</button>':''}</div></div>`).join('')||empty}
function legacyRender(){if(!S)return
let L=S.leads,M=S.mail,Q=M.filter(m=>m.state==='Queued'),A=M.filter(m=>m.state==='Accepted'),C=new Set(A.map(m=>m.lid)),R=L.filter(l=>l.status==='Replied'),alerts=S.events.filter(e=>e.level!=='Info'),age=Date.now()/1000-S.beat
$('nav').innerHTML=tabs.map((n,i)=>'<button class="'+(i===page?'active':'')+'" onclick="go('+i+')">'+n+'</button>').join('')
$('#title').textContent=tabs[page];$('#live').textContent='● LIVE  /  '+new Date().toLocaleTimeString()+'  /  '+(S.account||'Gmail disconnected')
$('#alert').textContent=age>90?'Worker heartbeat stale. Check the server and Gmail before restarting.':S.health.includes('paused')?S.health:alerts[0]?.ts>Date.now()/1000-60?alerts[0].msg:''
$('#toggle').textContent=S.enabled?'Pause sending':'Enable sending';$('#toggle').className=S.enabled?'warn':''
$('#filters').hidden=![1,2].includes(page)
let q=$('#q').value.toLowerCase(),ch=$('#channel').value
let html=''
if(!page)html='<div class=stats>'+[['Total leads',L.length],['People contacted',C.size],['Queued emails',Q.length],['Replied · on hold',R.length]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('')+'</div><div class=grid><div><section><h2>Needs your attention</h2>'+leads(R.slice(0,4))+mails(M.filter(m=>['Uncertain','Failed'].includes(m.state)).slice(0,3)).replace(empty,'')+'</section><section><h2>Recent leads</h2>'+leads(L.slice(0,5))+'</section></div><div><section><h2>Outreach by channel</h2>'+[...new Set(['Direct','Enterprise','Partnerships','Public sector',...L.map(l=>l.channel)])].map(c=>{let r=L.filter(l=>l.channel===c),n=r.filter(l=>C.has(l.id)).length;return '<div class=row>'+esc(c)+'<small>'+n+' of '+r.length+' contacted</small></div><progress value="'+n+'" max="'+(r.length||1)+'"></progress>'}).join('')+'</section><section><h2>Live activity</h2>'+events(S.events.slice(0,5))+'</section></div></div>'
if(page===1||page===2)html='<section>'+leads(L.filter(l=>(page===1||C.has(l.id))&&(!ch||ch===l.channel)&&JSON.stringify(l).toLowerCase().includes(q)))+'</section>'
if(page===3)html='<section><h2>'+Q.length+' queued · '+A.length+' accepted by Gmail</h2><p>Accepted means Gmail received the message for delivery. Delivery and opens are unverified.</p>'+mails(M)+'</section>'
if(page===4)html='<section><h2>Replies and suppressions</h2><button onclick="go(8)">Open reply desk →</button>'+leads(L.filter(l=>['Replied','Blocked','Bounce'].includes(l.status)))+events(S.replies||S.events.filter(e=>e.msg.startsWith('Inbox •'))).replace(empty,'')+'</section>'
if(page===5)html='<section>'+events([...S.events,...older])+'<button onclick="more()">Earlier events</button></section>'
if(page===6)html='<section><h2>Worker · '+esc(S.health)+'</h2><p>Heartbeat '+dt(S.beat)+'<br>Last successful inbox check '+dt(S.scan)+'<br>Database '+esc(S.home)+'\\desk.sqlite</p><button onclick="act(\'backup\')">Create database backup</button></section><section><h2>Recent errors and alerts</h2>'+events(alerts)+'</section>'
if(page===7)html='<section><h2>Gmail</h2><p>'+esc(S.account||'Disconnected')+'</p><button onclick="connect()">Connect Gmail</button> <button onclick="act(\'disconnect\')">Disconnect</button><p>Credentials stay in server memory for this session. Reconnect after each restart.</p></section><section><h2>Outgoing signature</h2><pre>'+esc(S.settings.name)+'\n'+esc(S.settings.postal)+'</pre><button onclick="signature()">Edit sender details</button></section>'
if(page===8)html=conversations()
if(page===9){if(['word4','premium7','threshold10'].includes(document.activeElement?.id)){draw4();return}html=researchPage()}
if(page===10)html=agentsPage()
let keep=[...document.querySelectorAll('#legacy details[open]')].map(d=>d.querySelector('summary')?.innerText.split('·')[0]||d.querySelector('small')?.textContent)
;($('#legacy')||$('#view')).innerHTML=html;if(page===9)draw4();document.querySelectorAll('#legacy details').forEach(d=>d.open=keep.includes(d.querySelector('summary')?.innerText.split('·')[0]||d.querySelector('small')?.textContent))}
async function more(){older.push(...await api('events',{before:older.at(-1)?.id||S.events.at(-1)?.id||1}));render()}
function toggleMail(){if(!S.account)return connect();if(S.enabled||confirm('Send reviewed queued emails from '+S.account+' automatically when due? Check pending recipients first.'))act('toggle',{on:!S.enabled})}
function pop(title,content){detail=0;modal.innerHTML='<div class=row><h2>'+esc(title)+'</h2><button onclick="modal.close()">Close</button></div>'+content;if(!modal.open)modal.showModal();modal.scrollTop=0}
function field(k,t,type='text',v=''){return '<label>'+t+(type==='area'?'<textarea required name='+k+'>'+esc(v)+'</textarea>':'<input required autocomplete=off name='+k+' type='+type+' value="'+esc(v)+'">')+'</label>'}
function form(op,content,label,id=0){return '<form autocomplete=off onsubmit="submitForm(event,\''+op+'\','+id+')">'+content+'<button class=blue>'+label+'</button></form>'}
async function submitForm(e,op,id){e.preventDefault();let f=e.target,d=Object.fromEntries(new FormData(f)),b=f.querySelector('.blue')
if(op==='reply'&&!confirm('Queue this reviewed reply to '+lead(S.threads.find(x=>x.id===id).lid).email+'?'))return
if(op==='queue'&&!confirm('Queue this reviewed email for '+lead(id).email+'? If enabled it can send automatically.'))return
b.disabled=true;b.textContent='Working…';if(op==='connect')f.elements.password.value=''
if(!await act(op,{...d,id})){b.disabled=false;b.textContent='Try again'}}
function connect(){pop('Connect Gmail',form('connect','<p>Use a dedicated Gmail mailbox. The worker checks the latest 50 inbox messages on first connection and new messages thereafter. Matched reply excerpts are saved locally.</p><a href="https://myaccount.google.com/apppasswords" target=_blank rel=noreferrer>Create an app password ↗</a>'+field('email','Gmail address','email')+field('password','Google app password only','password'),'Verify SMTP and IMAP'))}
function signature(){pop('Sender details',form('settings','<p>Account Owner | OmniDesk</p>'+field('postal','Valid business postal address','text',S.settings.postal),'Save'))}
function newLead(){pop('Add a lead',form('add',field('company','Organization')+field('person','Contact')+field('email','Business email','email')+'<label>Channel<select name=channel>'+$('#channel').innerHTML.replace(/<option.*?<\/option>/,'')+'</select></label>'+field('source','Source or referral')+field('need','Verified requirement','area'),'Save lead'))}
function importCSV(){pop('Import leads','<p>Columns in UTF-8 CSV</p><pre>company,person,email,channel,source,need</pre><p>Import creates leads only. Duplicate email addresses are skipped.</p><input type=file accept=".csv" onchange="this.files[0].text().then(csv=>act(\'import\',{csv}))">')}
async function scanLead(id,b){
if(!S.account)return alert('Reconnect Gmail in Settings first.')
b.disabled=true;b.textContent='Checking Gmail…'
try{alert(await api('rescan',{id}));await refresh();if(modal.open&&detail===id)await openLead(id)}catch(e){alert(e.message)}finally{b.disabled=false;b.textContent='Rescan replies'}}
async function openLead(id){let l=lead(id),m=S.mail.filter(x=>x.lid===id)
pop(l.company,`<p>${esc(l.person)} · ${esc(l.email)} · <span id=stage>${badge(l.status)}</span></p><small>Added ${dt(l.created)} • ${esc(l.channel)} • ${esc(l.source)}</small><pre>${esc(l.need)}</pre><br>
${['New','Contacted'].includes(l.status)?'<button class=blue onclick="compose('+id+')">Review outreach</button>':''}
${['Blocked','Bounce'].includes(l.status)?'':['Replied','Meeting','Won','Closed','Blocked'].map(s=>'<button onclick="mark('+id+',\''+s+'\')">'+s+'</button>').join(' ')}
<p><small>Status changes cancel pending sends. Blocked is permanent.</small></p>
${form('note',field('note','Conversation or next action'),'Add note',id)}
<button class=blue onclick="modal.close();go(8)">Reply desk →</button> <button onclick="scanLead(${id},this)">Rescan replies</button><p><small>Pauses sending. Checks up to 25 Gmail candidates for this lead, including archived mail when available. Matches may cancel queued follow-ups.</small></p><h2>Outreach history</h2>${mails(m)}<h2>Full timeline</h2><div id=trail></div>`)
detail=id;let t=$('#trail');t.innerHTML=events(await api('history',{id}))}
function mark(id,status){if(confirm('Set '+status+' and cancel queued emails?'))act('status',{id,status})}
function compose(id){let l=lead(id)
if(!S.account)return connect()
if(!S.settings.postal)return signature()
pop('Review email to '+l.email,form('queue',field('subject','Subject','text','Discussing '+l.company+'’s project priorities')+'<button type=button onclick="generate('+id+',this)">Generate with local Qwen</button>'+field('body','Message','area','Hi '+(l.person||'there')+',\n\n'+(l.status==='Contacted'?'Following up on ':'I’m reaching out about ')+l.company+'’s project. Here’s the requirement I have on file.\n\n'+l.need.trim()+'\n\nWould you be open to a short call next week to discuss scope and timing?')+'<pre>'+esc(S.settings.name)+' | OmniDesk\nBusiness solicitation • '+esc(S.settings.postal)+'\nReply unsubscribe to stop further emails.</pre><p>Only queue verified, eligible contacts. Follow-ups require a new reviewed message. Allow 3, 4 and 7 days after each prior send.</p>','Queue reviewed email',id))}
async function generate(id,b){let f=$('textarea');b.disabled=true;b.textContent='Generating…';try{f.value=await api('ai',{id})}catch(e){alert('Check Ollama and qwen3.5:9b. '+e.message)}finally{b.disabled=false;b.textContent='Generate with local Qwen'}}
function conversations(){
let meetings=S.threads.filter(x=>x.intent==='Meeting'),pending=S.threads.filter(x=>!x.delivery||x.delivery==='Cancelled')
return `<section><div class=row><div><h2>Reply desk</h2><small>${esc(S.agent)} · ${S.calendar?'Google Calendar connected':'Calendar offline'}</small></div><button onclick="mode()">${S.auto?'Disable scheduling auto-replies':'Review mode · Change'}</button></div>
<p>Auto mode only asks for a preferred time on new, clearly linked scheduling requests. Calendar invitations always require confirmation.</p>
<div class=row><button onclick="authCal(this)">Connect Google Calendar</button><button onclick="spam(this)">Check Spam · pauses sending</button></div></section>
<div class=stats>${[['Incoming',S.threads.length],['Meeting requests',meetings.length],['No reply queued',pending.length],['Spam flags',S.flags.length]].map(([a,b])=>'<article><small>'+a+'</small><strong>'+b+'</strong></article>').join('')}</div>
<section><h2>Conversations</h2>${S.threads.map(x=>`<div class=line><div><b>${esc(lead(x.lid).company)}</b> · ${badge(x.intent)} ${x.delivery?badge(x.delivery):''}<pre>${esc(x.body.slice(0,300))}</pre><small>${dt(x.received)} · ${esc(x.engine)} · ${x.linked?'Matched thread':'Verify sender and context'}</small></div><button class=blue onclick="thread(${x.id})">Review →</button></div>`).join('')||'<p>For an earlier reply, open All leads → Open → Rescan replies. New Inbox replies appear automatically.</p>'}</section>
<section><h2>Spam review</h2>${S.flags.map(f=>'<div class=line>'+esc(lead(f.lid).email)+' · '+esc(f.subject)+'</div>').join('')||empty}<small>Verify flagged senders directly in Gmail. Move legitimate replies to Inbox and rescan. No messages are sent to Spam automatically.</small></section>`}
async function mode(){if(!S.auto&&!confirm('Enable one fixed scheduling question per lead for NEW eligible replies? This can send email automatically.'))return;await act('auto',{on:!S.auto})}
async function spam(b){b.disabled=true;try{alert(await api('spam')+' new known-sender flags. Sending is paused.');await refresh()}catch(e){alert(e.message)}finally{b.disabled=false}}
async function authCal(b){if(!confirm('Requires CalendarSetup.cmd and calendar.json. Sign in as '+S.account+' in the browser. Continue?'))return;b.disabled=true;await act('authorize');b.disabled=false}
function thread(id){
let x=S.threads.find(t=>t.id===id),l=lead(x.lid)
pop('Reply to '+l.email,`<small>${esc(x.subject)} · ${dt(x.received)}</small><pre>${esc(x.body)}</pre><p>${badge(x.intent)} ${esc(x.engine)} · ${esc(l.status)}</p>
${x.booking?'<pre>'+esc(x.booking)+'</pre>':''}
${x.delivery?badge(x.delivery):''}
${l.status==='Replied'&&(!x.delivery||x.delivery==='Cancelled')?form('reply',field('body','Review message • signature appended automatically','area',x.draft)+'<pre>Account Owner | OmniDesk\nBusiness solicitation • '+esc(S.settings.postal)+'\nReply unsubscribe to stop further emails.</pre>','Queue threaded reply',id):''}
<button onclick="act('retryai',{id:${id}})">Reanalyze locally</button><div id=slots></div><p><button onclick="times(${id},this)">Next week · check calendar</button> <button onclick="bookUI(${id})">Confirmed time →</button> <button onclick="openLead(${l.id})">Lead history</button></p>`)
}
async function times(id,b){
let area=$('#slots'),draft=$('textarea')
b.disabled=true;area.textContent='Checking primary calendar…'
try{let a=await api('slots'),days=new Set(),top=a.filter(x=>{let day=x.label.slice(0,10);if(days.has(day))return false;days.add(day);return true}).slice(0,3)
area.innerHTML=top.map(x=>'<p>'+esc(x.label)+'</p>').join('')||'No available times next week.'
if(top.length&&draft){let u=document.createElement('button');u.textContent='Replace draft with these options';u.onclick=()=>draft.value='Thanks for getting back to me. Would one of these 30-minute slots work for you? All times are Central.\n\n'+top.map(x=>x.label).join('\n')+'\n\nPlease confirm a time, or suggest another day and include your time zone.';area.append(u)}
}catch(e){area.textContent=e.message}finally{b.disabled=false}}
function bookUI(id){
let x=S.threads.find(t=>t.id===id)
pop('Confirm a 30-minute meeting',`<pre>${esc(x.body)}</pre><label>Confirmed start in this computer’s time zone · ${esc(Intl.DateTimeFormat().resolvedOptions().timeZone)}<input id=when type=datetime-local step=1800></label>
<p>Google Calendar will invite ${esc(lead(x.lid).email)} and request a Meet link. This sends immediately, even if email delivery is paused. Cancels queued emails for this contact.</p><button class=blue onclick="invite(${id},this)">Check availability and invite</button>`)}
async function invite(id,b){let t=new Date($('#when').value);if(!Number.isFinite(+t)||+t<Date.now()||t.getMinutes()%30)return alert('Select a future time at :00 or :30.')
if(confirm('Has the customer explicitly confirmed '+t.toString()+'? Send invitation now?')){b.disabled=true;await act('book',{id,t:+t/1000,confirmed:true});b.disabled=false}}

let radar=null,scope='Review',sector='',words=''
const channels4=['Direct','Enterprise','Partnerships','Public sector']
function pick4(){return '<label>Channel<select name=channel>'+channels4.map(x=>'<option>'+x+'</option>').join('')+'</select></label>'}
function watchForm(){pop('Monitor a source',form('watch',pick4()+field('source','News keywords, HTTPS feed or PAGE:https://buyer.org/bids')+'<p>Search terms go to Google News. Use only public queries and approved public feeds or static listing pages. Leave out private data and access tokens.</p>','Save source'))}
function captureForm(){pop('Capture an opportunity',form('capture',pick4()+field('title','Opportunity title')+field('url','Original source (HTTPS)','url')+field('evidence','Paste permitted project requirements. Omit secrets and private account data.','area'),'Save for review'))}
async function change4(op,id,on){try{await api(op,{id,on});modal.close();radar=await api('radar');render()}catch(e){alert(e.message)}}
function sourcePanel(){
return `<section class=deep><div class=row><div><small>LOCAL RESEARCH · 4B + 9B</small><h2>Source verification</h2></div><div><button onclick="change4('sample',0)">Load demo</button> <button class=blue onclick="change4('automatic',0,${!radar.automatic})">${radar.automatic?'Stop automatic review':'Enable automatic review'}</button></div></div>
<p>Automatic review queues up to two unprocessed 60+ records per scan. News headlines need the publisher or buyer URL for full text. Only the saved snippet is used when a Google News link cannot be resolved.</p>
<small>Documents folder · ${esc(radar.inbox)} · ${radar.files.length} file(s)</small></section>`}
function sourceLink(url,label){
if(/sam[.]gov/i.test(url))return 'Excluded source'
try{let link=new URL(url);if(link.protocol==='https:')return '<a rel="noopener noreferrer" target=_blank href="'+esc(link.href)+'">'+esc(label||url)+'</a>'}catch{}
return esc(label||url)}
async function deep(id,mode,src){
if(mode==='crawl'&&!confirm('Read this public page and up to two related links on the same host? Only use sites that allow this.'))return
await act('deep',{id,mode,src})}
function evidencePanel(x){
let i=x.id,u=x.url,refs=x.docs,closed=['Closed • verify','Likely non-bid'].includes(x.audit.route)
let news=u.startsWith('https://news.google.com/')
return `<small>${esc(x.channel)} · #${i} · ${dt(x.published)}</small><h2>${esc(x.title)}</h2>
<div class=row>${badge(x.score+' / 100')} ${badge(x.task||x.audit.route||'Needs verification')} ${sourceLink(u,'Open listing ↗')}</div>
<p><small>${esc(x.why)}</small></p>
${(x.holds||[]).map(v=>'<p><em class=warn>'+esc(v)+'</em></p>').join('')}
${x.audit.due?'<p><b>Response deadline</b> '+esc(x.audit.due)+' · verify amendments</p>':''}
${x.history.length?'<p><small>Last request · '+esc(x.history[0].status)+' · '+dt(x.history[0].ts)+'</small></p>':''}
${x.task?'<button onclick="inspect4('+i+')">Refresh progress</button>':`<section class=deep><h2>Gather evidence</h2>
<label>Public page, buyer notice or direct document link<input type=url id=page5 placeholder="https://…" value="${esc(news?'':u)}"></label>
<button onclick="deep(${i},'web',$('#page5').value)">Read page</button> <button onclick="deep(${i},'crawl',$('#page5').value)">Read + related links</button>
<label>Local PDF, DOCX or TXT · ${esc(radar.inbox)}<select id=file5><option value="">Select document</option>${radar.files.map(n=>'<option>'+esc(n)+'</option>').join('')}</select></label>
<button onclick="deep(${i},'file',$('#file5').value)">Read document</button> <button class=blue onclick="deep(${i},'local','')">Analyze saved evidence</button></section>`}
<h2>Source record</h2><p><small>Expand a source to see excerpts, candidate contacts, attachments and text. Check every claim against the original.</small></p>
${refs.map((r,n)=>`<details class=doc><summary><b>S${n+1} · ${esc(r.kind)}</b> · ${r.size.toLocaleString()} characters</summary>
<p>${sourceLink(r.url)}</p><small>Saved ${dt(r.ts)} · ${esc(r.digest.slice(0,12))}</small>
<p><b>Published addresses · unverified</b><br>${esc(r.addresses.join(' · ')||'None found')}</p>
${Object.entries(r.extract).map(([k,v])=>'<b>'+esc(k)+'</b><pre>'+esc(v.join('\n…\n'))+'</pre>').join('')}
${r.links.map((v,idx)=>'<div class=line>'+sourceLink(v)+' <button data-url="'+esc(v)+'" onclick="deep('+i+',\'web\',this.dataset.url)">Read link '+(idx+1)+'</button></div>').join('')}
<details><summary>Saved text</summary><pre>${esc(r.body)}</pre></details></details>`).join('')}
<section><h2>${x.task?'Analysis in progress':'Local analysis · advisory'}</h2><small>${x.task?'Refresh progress when the current run finishes. Earlier output is hidden.':x.audit.updated?'Last result · '+dt(x.audit.updated):''}</small><pre>${x.task?'':esc(x.report||'Select Analyze saved evidence to begin.')}</pre></section>
<details class=doc><summary><b>Bid review and compliance notes</b> · ${Object.values(x.checks).filter(Boolean).length}/6</summary>
${form('verify',['Buyer','Deadline','Eligibility','Submission','Partner','Decision'].map(k=>'<label>'+k+'<textarea name="'+k+'" maxlength=1200>'+esc(x.checks[k])+'</textarea></label>').join(''),'Save notes',i)}</details>
${x.lid?'Added to CRM':x.task?'':`<button onclick="change4('archive',${i})">${x.stage==='Review'?'Archive':'Restore'}</button>`}
${closed?'<p>Promotion held. Verify whether a newer notice is open.</p>':''}`}

async function campaign(mode,id=0,value){
 if(mode==='on'&&!id&&!confirm('Schedule all campaigns every six hours? Public queries, service names and public buyer names go to Bing and DuckDuckGo. No email is queued.'))return
 await act('campaign',{mode,id,value},false)
}
function directory8(){pop('Monitor a public directory',form('campaign','<input type=hidden name=mode value=directory><label>Buyer group<select name=track>'+['Local','Organization','Enterprise','MNC','Partner','Government'].map(t=>'<option>'+t+'</option>').join('')+'</select></label>'+field('url','Public listing page you may monitor','url')+field('term','Words in a listing link, such as Roofing or Website')+'<p>Reads static links only. The buyer page must still pass qualification. Use only approved public pages without private tokens.</p>','Save directory'))}
function addCampaign(){pop('New discovery campaign',form('campaign','<input type=hidden name=mode value=add><label>Buyer group<select name=track>'+['Local','Organization','Enterprise','MNC','Partner','Government'].map(t=>'<option>'+t+'</option>').join('')+'</select></label>'+field('query','Public web search · include geography, industry and an observable workflow')+'<p>Local can suggest a project without a buyer request. Other groups need evidence of demand. New searches start off.</p>','Save campaign'))}
const mem9=(mode,d={})=>api('knowledge',{mode,...d})
const opts9=(items,current)=>items.map(k=>'<option '+(current===k?'selected':'')+'>'+esc(k)+'</option>').join('')
const roof9={title:'Roofing · one estimate request',kind:'Email',sector:'Roofing',body:`I saw that your office follows up by phone or email to schedule an appointment. If a homeowner starts on your website and calls later, it could be useful for your team to see both conversations in one place.

At OmniDesk, we build websites and custom software. One option would be to connect an AI voice agent and your estimate form to a shared CRM. A dashboard could show which requests are waiting for a callback and which inspections are booked.

Would it help to see a sample request go from the first call to a scheduled inspection?`}
const proposal9={title:'Delivery and acceptance example',kind:'Proposal',sector:'General',body:`01. Intake and assignment

A request should reach the right person with enough detail to act. During discovery we would map the current handoffs with the operations lead. Our team would then build one complete path, from form submission through assignment and confirmation.

For acceptance, the buyer’s team would test a routine request, a duplicate and an incomplete record. We would document the outcome of each test and resolve exceptions before rollout. Hosting, usage and support costs would be shown separately.`}
let library9
async function libraryPage(){
 try{
 const m=library9=await mem9('list')
 pop('Sales knowledge',`<section class=deep><h2>Write in owner’s voice</h2><p>Only enabled entries guide new drafts. Approval here never sends mail. Remove buyer names, contact details and confidential information before saving.</p>
 <button class=blue onclick="edit9()">+ Example or guidance</button> <button onclick="price9()">+ Rate reference</button>
 <p>Optional starters · <button onclick="edit9(0,roof9)">Roofing email</button> <button onclick="edit9(0,proposal9)">Proposal excerpt</button></p>
 <label>Test matching<input id=search9 placeholder="Roofing estimate callback"></label><select id=format9><option>Email</option><option>Proposal</option></select> <button id=match9>Find relevant examples</button><pre id=matched9></pre></section>
 ${m.records.map(r=>`<div class=line><div><b>#${r.id} · ${esc(r.title)}</b><br><small>${r.kind} · ${r.sector} · ${r.active?r.indexed?'Embedding ready':'Keywords only':'Disabled'}</small></div><div><button onclick="edit9(${r.id})">Edit</button> <button onclick="manage9('toggle',${r.id})">${r.active?'Disable':'Enable'}</button> <button onclick="manage9('remove',${r.id})">Delete</button></div></div>`).join('')||'<p>No approved examples yet.</p>'}
 <h2>Hourly reference rates</h2>${m.prices.map(p=>`<div class=line><div>${esc(p.service)} · $${esc(p.rate)}/hr · ${esc(p.observed)}<br>${sourceLink(p.url,p.note)}</div><button onclick="manage9('forgetprice',${p.id})">Remove</button></div>`).join('')||empty}`)
 $('#match9').onclick=async()=>{try{const x=await mem9('lookup',{query:$('#search9').value,kind:$('#format9').value});$('#matched9').textContent=[x.sector,x.method,...x.used].join(' · ')}catch(e){alert(e.message)}}
 }catch(e){alert(e.message)}
}
async function manage9(mode,id){
 if(mode!=='toggle'&&!confirm('Remove this reference? Existing drafts stay saved.'))return
 try{await mem9(mode,{id});await libraryPage()}catch(e){alert(e.message)}
}
async function edit9(id=0,seed={}){
 try{
 const m=library9=await mem9('list'),x=m.records.find(r=>r.id===id)||seed
 pop('Local sales knowledge',`<form id=entry9><label>Use as<select name=kind>${opts9(m.kinds,x.kind)}</select></label>
 <label>Industry<select name=sector>${opts9(m.sectors,x.sector)}</select></label>
 ${field('title','Short label','text',x.title||'')}${field('body','Email or proposal sample, supplier capability, or editing rule to avoid a mistake','area',x.body||'')}
 <p>Use reusable excerpts. The writer sees up to 600 characters per example and 220 per rule or capability. For “Avoid”, state what to avoid without pasting rejected copy.</p>
 <label><input type=checkbox required style="width:auto"> Approved for reuse. I removed private data and checked the facts.</label>
 <button class=blue>Save & enable locally</button> <button type=button onclick="libraryPage()">Cancel</button></form>`)
 $('#entry9').onsubmit=async e=>{e.preventDefault();let btn=e.target.querySelector('.blue');btn.disabled=true;btn.textContent='Indexing…';try{await mem9('save',{...Object.fromEntries(new FormData(e.target)),id,approved:true,fid:seed.fid,rejectBody:seed.rejectBody});await libraryPage()}catch(err){alert(err.message);btn.disabled=false}}
 }catch(e){alert(e.message)}
}
function price9(){
 pop('Rate reference',`<form id=price9><label>Comparable work<select name=service>${opts9(library9.services)}</select></label>${field('url','Public source','url')}${field('rate','USD per hour, e.g. 125.50')}${field('observed','Observation date within the past year','date')}${field('note','Role, scope and region')}<p>Use published supplier rates only. Exclude salaries, contract totals and maximums. The next run shows these alongside web evidence.</p><button class=blue>Save reference</button></form>`)
 $('#price9').onsubmit=async e=>{e.preventDefault();try{await mem9('price',Object.fromEntries(new FormData(e.target)));await libraryPage()}catch(err){alert(err.message)}}
}
function feed9(){pop('Public RSS or Atom campaign',form('campaign','<input type=hidden name=mode value=feed><label>Buyer group<select name=track>'+opts9(['Organization','Government','Enterprise','MNC','Partner','Local'])+'</select></label>'+field('url','Public HTTPS feed with direct buyer links','url')+'<p>Use authorized public sources. Up to three matching candidates per scan. No automatic sends.</p><p><small>Tip · many city, county and school sites built on CivicPlus publish bids at /RSSFeed.aspx?ModID=76&amp;CID=All-bids.xml on their own domain. Use Run once to confirm a feed works.</small></p>','Save feed'))}
function document9(title,body){
 const w=window.open('','_blank');if(!w)return alert('Allow the print window')
 const doc=w.document;doc.title=title;doc.documentElement.lang='en'
 const style=doc.createElement('style');style.textContent='@page{size:letter;margin:19mm}body{font:11pt/1.58 Georgia;color:#172c46;margin:auto;max-width:720px;padding:20px;overflow-wrap:anywhere}header{font:700 10pt Arial;letter-spacing:.15em;border-bottom:3px solid #158a90;padding-bottom:14px}h1,h2{font-family:Arial;line-height:1.18;break-after:avoid}h1{font-size:23pt}h2{font-size:14pt;color:#125672;margin-top:24px}p{white-space:pre-wrap;orphans:3;widows:3}footer{border-top:1px solid #aab;font:10pt Arial;margin-top:24px;padding-top:12px}';doc.head.append(style)
 const add=(tag,s)=>{const el=doc.createElement(tag);el.textContent=s;doc.body.append(el)}
 add('header','OmniDesk');add('h1',title)
 for(const line of body.split(/\n/)){let s=line.trim();if(s)add(s.length<100&&/^(#{1,4} |\d+[.)] |\*\*.+\*\*$)/.test(s)?'h2':'p',s.replace(/^#+ /,'').replaceAll('**',''))}
 add('footer','Account Owner   •   services@example.invalid   •   example.invalid');w.print()
}

function pilot(){
 const p=radar.pilot
 return `<section class=deep><div class=row><div><small>OmniDesk · OPPORTUNITY PIPELINE</small><h2>${p.paused?'Paused after current job':'Discovery & proposals'}</h2></div><button onclick="campaign('pause',0,${!p.paused})">${p.paused?'Resume pipeline':'Pause pipeline'}</button></div>
 <div class=row><button class=blue onclick="libraryPage()">Sales knowledge</button> <button onclick="feed9()">+ Feed campaign</button></div>
 <details><summary><b>Agent activity</b> · ${esc(p.activity[0]?.stage||'Waiting')}</summary>${p.activity.map(r=>'<div class=line><div>'+esc(r.stage)+'<br><small>'+dt(r.ts)+' · #'+r.fid+'</small></div>'+badge(r.status)+'</div>').join('')}</details>
 <p>Search → read buyer page → match service → check pricing → draft for review. Local projects are suggestions. Email stays separate.</p>
 <div class=row><div><button class=blue onclick="campaign('on')">Start all · 6h</button> <button onclick="campaign('off')">Stop searches</button> <button onclick="directory8()">+ Directory</button></div>
 <button onclick="campaign('import')">Process existing 60+</button> <button onclick="campaign('dallas')">Try Dallas prospect</button> <button onclick="campaign('oxford')">Try Oxford RFP</button></div>
 <p><button onclick="go('settings')">Proof line · ${p.proof?'set in Settings':'none'}</button> Applies to new outreach drafts only.</p>
 <p>Premium above median <select id=premium7 style="width:auto" onchange="campaign('premium',0,this.value)">${[1,2,3,4,5].map(v=>'<option value="'+v+'" '+(p.delta===v?'selected':'')+'>+$'+v+'/hour</option>').join('')}</select> · applies when adding a rate</p>
 <details ontoggle="if(this.isConnected)campaignOpen=this.open" ${campaignOpen?'open':''}><summary><b>${p.campaigns.filter(x=>x.active).length} active searches · manage campaigns</b></summary>
 <p>Search-engine campaigns (Bing and DuckDuckGo) are off by owner decision. Feed and directory campaigns run every 6 hours. Up to three new candidates per campaign per scan.</p>
 ${p.campaigns.map(w=>`<div class=line><div><b>${esc(w.track)}</b> · ${esc(w.query)}<br><small>${esc(w.result)} · ${esc(w.detail||"")} ${w.active===1&&w.due?' · next '+dt(w.due):''}</small></div><div>${/^(RSS|DIR):/.test(w.query)?`<button onclick="campaign('once',${w.id})">Run once</button> <button onclick="campaign('${w.active?'off':'on'}',${w.id})">${w.active?'Disable':'Enable 6h'}</button>`:'<small>Search engine · off</small>'}</div></div>`).join('')}</details>
 <section><h2>Outreach outcomes</h2><small>Accepted email and subsequent linked replies, meeting and win status. Edited messages are tracked separately. The first ten accepted per approach establish a baseline.</small>
${p.outcomes.map(o=>`<div class=line><b>${esc(o.track)} · ${esc(o.approach)}</b><span>${o.sent} accepted · ${o.replies} replies · ${o.meetings} meetings · ${o.wins} wins</span></div>`).join('')||'<p>No accepted pipeline emails recorded yet.</p>'}</section>
<h2>Opportunity inbox</h2><p>Showing ${p.jobs.length} recent records · ${p.jobs.filter(j=>j.state==='Waiting').length} waiting · ${p.jobs.filter(j=>j.state==='Draft ready').length} drafts ready. Waiting records are unverified.</p><div style="max-height:390px;overflow:auto">${p.jobs.map(j=>`<div class=line><div><small>${esc(j.track)} · ${esc(j.state)} · ${esc(j.stage)}${j.strack?' · '+esc(j.strack)+(j.stotal!=null?' '+j.stotal+' · '+esc(j.scls):''):''}</small><br><b>${esc(j.title)}</b></div><button onclick="insights(${j.fid})">Review fit →</button></div>`).join('')||'<small>No jobs yet. Try Oxford or run a campaign.</small>'}</div></section>`
}
let campaignOpen=false
async function pipeline(id){
 if(confirm('Read this source, research rates and draft locally? Public buyer names and service categories may be searched on Bing. Saved drafts are preserved.'))await act('pipeline',{id})
}
async function insights(id){
 try{
 let x=await api('insights',{id}),v=x.info,p=x.preview
 pop('Opportunity brief',`<div class=row><b>${esc(x.state)}</b><button onclick="pipeline(${id})">Recheck fit</button><button onclick="inspect4(${id})">Source & CRM →</button></div>
 <p><strong>${esc(x.title||'')}</strong> · ${esc(x.track||'')} · Server ${esc(x.build||'unknown')} · ${x.updated?new Date(x.updated*1000).toLocaleString():''}</p>
 ${x.build&&v.qualifier!==x.build&&!['Running','Waiting'].includes(x.state)?'<p>Earlier result. Select Recheck fit to run '+esc(x.build)+'.</p>':''}
 ${v.error?'<p>'+esc(v.error)+'</p>':''}
 ${v.buyer?`<h2>${esc(v.buyer)}</h2><b>${esc(v.service)}</b> · ${v.intent==='local'?'Unsolicited idea':esc(v.intent)}
 <blockquote>${esc(v.quote)}</blockquote><p>${esc(v.reason)}</p>${scoreBlock(v)}
 ${v.perspective?'<section class=deep><h2>Buyer perspective</h2><small>Internal hypotheses · verify with buyer</small><pre>'+esc(v.perspective)+'</pre></section>':''}
 <p>Published addresses · unverified<br>${esc((v.contacts||[]).join(', ')||'None found')} ${v.contactpage?sourceLink(v.contactpage,'Contact source'):''}</p>
  ${v.knowledge?'<section><h2>Writing references</h2>'+esc(v.knowledge.sector)+' · '+esc(v.knowledge.method)+'<p>'+esc(v.knowledge.used.join(' · ')||'No approved examples matched.')+'</p></section>':''}
 <section><h2>Industry research</h2>${(v.peers||[]).map(o=>'<blockquote>'+esc(o.quote)+'</blockquote>'+sourceLink(o.url,'Check peer source ↗')).join('')||'<small>No comparable public examples established.</small>'}
<h2>Sales strategy</h2><b>${esc(v.approach)}</b> · ${esc(v.basis)}<pre>${esc(v.strategy)}</pre>
<h2>Senior review</h2><p>${v.intent==='local'&&!v.checked83?'Earlier review. Recheck fit before using this copy.':v.issues?.length?esc(v.issues.join(' · ')):v.attempts?'Generated suggestion passed · '+v.attempts+' attempt(s). Recheck any preserved or edited copy before sending.':'No decision yet'}</p></section>
<section class=deep><h2>Rate research</h2><p>${p?'Unverified sample median $'+p.median+' + $'+x.delta+' = $'+p.rate+'/hour':'No reliable automatic estimate. Check sources and comparability.'}</p>
 <p>${esc((v.rateIssues||[]).join(' · '))}</p>
 ${(v.points||[]).map((r,k)=>`<div class=doc>${r.kind==='Market'?'<input type=checkbox class=point7 style="width:auto" value="'+k+'"> ':''}<b>${esc(r.kind)} candidate · $${esc(r.rate)}/hr</b><br>${esc(r.clip)}<br>${sourceLink(r.url,'Check original ↗')}</div>`).join('')}
 <details><summary>Research links</summary>${(v.refs||[]).map(r=>'<p>'+esc(r.kind)+' · '+sourceLink(r.url,r.title)+'</p>').join('')}</details>
 ${v.applied?'<p>Previously added $'+esc(v.applied.rate)+'/hour. Check current draft.</p>':''}
 ${v.suggestion&&p&&v.version==='8.0'?`<p>Select 3+ independent market rates. Check date, role, scope, USD, region and billing basis. Historical results remain separate.</p><button id=apply7>Add reviewed median + $${x.delta} to draft</button>`:''}</section>`:''}
 ${v.suggestion?`<h2>Generated suggestion</h2>${v.template?'<p>Backup template used. Personalize before approval.</p>':''}${v.version==='8.0'?'<button id=use72>Review new copy</button>':'<p>Earlier version. Recheck fit before using.</p>'}<pre>${esc(v.suggestion)}</pre><button class=blue onclick="studio(${id})">Open saved draft →</button>`:''}
 <button onclick="insights(${id})">Refresh</button>`)
 if($('#use72'))$('#use72').onclick=()=>studio(id,v)
 if($('#apply7'))$('#apply7').onclick=async()=>{
 const indices=Array.from(document.querySelectorAll('.point7:checked'),e=>Number(e.value))
 const points=v.points.filter((r,k)=>indices.includes(k)),rates=points.map(r=>Number(r.rate)).sort((a,b)=>a-b)
 if(new Set(points.map(r=>new URL(r.url).hostname.replace(/^www\./,''))).size!==rates.length||rates.length<3)return alert('Select at least three distinct providers.')
 const mid=(rates[Math.floor((rates.length-1)/2)]+rates[Math.floor(rates.length/2)])/2
 if(confirm('I verified these USD rates are comparable. Add $'+(mid+x.delta).toFixed(2)+'/hr to the saved draft?'))try{await api('applyrate',{id,indices,verified:true,delta:x.delta,revision:v.revision});await studio(id)}catch(e){alert(e.message)}
 }
 }catch(e){alert(e.message)}
}

async function d10(sub,d={}){try{const r=await api('campaign',{mode:'d10',sub,...d});radar=await api('radar');render();return r}catch(e){alert(e.message);throw e}}
function discovery10(){const s=radar.pilot.discovery;if(!s)return ''
const t=s.tiers||{}
return `<section class=deep><div class=row><div><small>DISCOVERY AGENT 10 · NATIONWIDE COMMERCIAL B2B</small><h2>${s.on?'Discovering prospects':'Discovery off'}</h2></div><button class="${s.on?'warn':'blue'}" onclick="d10('toggle',{on:${!s.on}})">${s.on?'Stop discovery':'Start discovery'}</button></div>
<div class=stats>${[['Qualified',t.Qualified||0],['Nurture',t.Nurture||0],['Sites waiting',s.queue],['Map areas checked',s.mapped+' / '+s.areas]].concat(s.searxOn?[['SearXNG searches',s.searched+' / '+s.queries]]:[]).map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('')}</div>
<p><small>Main source: OpenStreetMap business listings with a website, 9 industries around ${s.areas/9} US metros, one map query every 2 minutes${s.mapWait>180?' (paused '+Math.ceil(s.mapWait/60)+' min after an error)':''}. Also member directories and website lists you add${s.searxOn?', and SearXNG at '+esc(s.searx):''}. Only company websites are read. Government, education and listing sites are skipped. Prospects scoring ${s.promote}+ with a verified contact email on the company's own site and a verified quote go to the drafting pipeline. Prospect scores measure fit, not buying intent. Nothing is sent from here.</small></p>
<div class=row><div><button class=blue onclick="prospects10()">Prospects →</button> <button onclick="dirForm10()">+ Member directory</button> <button onclick="seedForm10()">Import websites</button> <button onclick="export10()">Export CSV</button></div>
<div><button onclick="searxForm10()">SearXNG (optional)${s.searxOn?' · on':''}</button> <label style="display:inline">Draft at score <select id=threshold10 style="width:auto" onchange="d10('threshold',{value:+this.value})">${[50,60,70,80,90].map(v=>'<option '+(v===s.promote?'selected':'')+'>'+v+'</option>').join('')}</select></label></div></div>
${Object.keys(s.segments).length?'<p><small>'+Object.entries(s.segments).map(([k,v])=>esc(k)+' '+v).join(' · ')+'</small></p>':''}
${s.directories.map(r=>'<div class=line><small>'+esc(r.segment)+' · '+esc(r.url)+' · '+esc(r.result)+'</small></div>').join('')}
<p><small>Business data © <a href="https://www.openstreetmap.org/copyright" target=_blank rel=noopener>OpenStreetMap contributors</a>, available under the Open Database License (ODbL).</small></p></section>`}
function row10(sub,id){d10(sub,{id}).then(()=>prospects10($('#t10').value,$('#s10').value)).catch(()=>{})}
async function prospects10(tier='Qualified',seg=''){try{const r=await api('campaign',{mode:'d10',sub:'list',tier,segment:seg})
const opt=(items,cur,all)=>'<option value="">'+all+'</option>'+items.map(x=>'<option '+(x===cur?'selected':'')+'>'+esc(x)+'</option>').join('')
pop('Prospects','<div class=row><select id=t10 style="width:auto" onchange="prospects10(this.value,$(\'#s10\').value)">'+opt(['Qualified','Nurture','Low'],tier,'All tiers')+'</select><select id=s10 style="width:auto" onchange="prospects10($(\'#t10\').value,this.value)">'+opt(r.segmentNames,seg,'All segments')+'</select><small>'+r.prospects.length+' shown · verify every detail before outreach</small></div>'+
(r.prospects.map(p=>{const em=JSON.parse(p.emails||'[]'),ppl=JSON.parse(p.people||'[]'),sig=JSON.parse(p.signals||'[]')
return '<div class=line><div style="flex:1;min-width:260px">'+badge('Prospect '+p.score+' · '+p.tier)+' <b>'+esc(p.company)+'</b> · '+sourceLink(p.website,p.domain)+'<br><small>'+esc([p.segment,p.industry,[p.city,p.state].filter(Boolean).join(', ')||p.metro||'Location unknown',p.size,p.status].filter(Boolean).join(' · '))+'</small><p>'+esc(p.reason)+'</p>'+(p.quote?'<blockquote>'+esc(p.quote)+'</blockquote>':'')+
'<small>'+esc(sig.filter(s=>s.weight>0).map(s=>s.key).join(' · '))+'<br>Active contact: '+(p.contact_email?esc([p.contact_name,p.contact_title].filter(Boolean).join(', ')||p.contact_role)+' · '+esc(p.contact_email):p.form_url?'contact form only · '+sourceLink(p.form_url,'open form ↗')+' (reach them by hand)':'none verified · call or use the contact page')+(p.unverified?' · '+p.unverified+' unverified contact(s) flagged':'')+'<br>No published buying intent · score shows fit only</small><br>'+sourceLink(p.source_url,'Evidence page ↗')+'</div><div>'+
'<button onclick="report10('+p.id+')">Report</button> '+(!p.fid&&!p.competitor&&p.contact_email?'<button onclick="row10(\'promote\','+p.id+')">Draft outreach</button> ':'')+(p.status!=='Dismissed'?'<button onclick="row10(\'dismiss\','+p.id+')">Dismiss</button>':'')+'</div></div>'}).join('')||empty))}catch(e){alert(e.message)}}
const segs10=()=>(radar.pilot.discovery?.segmentNames||['Manufacturing','Healthcare','Logistics','Real estate','Small business','Professional services','Wholesale and retail','Construction','Technology']).map(x=>'<option>'+esc(x)+'</option>').join('')
function dirForm10(){pop('Member directory','<form id=f10><label>Segment<select name=segment>'+segs10()+'</select></label>'+field('url','Public HTTPS member list, such as a chamber or trade association directory','url')+'<p>Outside company links on this page become candidates. Use pages whose terms allow reading. Listing sites like Yelp are skipped.</p><button class=blue>Save directory</button></form>')
$('#f10').onsubmit=async e=>{e.preventDefault();try{await d10('directory',Object.fromEntries(new FormData(e.target)));modal.close()}catch{}}}
function seedForm10(){pop('Import company websites','<form id=f10><label>Segment hint<select name=segment>'+segs10()+'</select></label><label>One website per line (first CSV column is used)<textarea name=text rows=10 required></textarea></label><button class=blue>Queue for qualification</button></form>')
$('#f10').onsubmit=async e=>{e.preventDefault();try{const n=await d10('seeds',Object.fromEntries(new FormData(e.target)));modal.close();toast(n+' new sites queued')}catch{}}}
function searxForm10(){pop('SearXNG (optional)','<form id=f10><label>Local SearXNG address<input autocomplete=off name=url type=text placeholder="http://127.0.0.1:8888" value="'+esc(radar.pilot.discovery.searx)+'"></label><p>Not needed: OpenStreetMap is the main source. Only if you already run SearXNG on this computer, enter its address. Leave blank and save to turn it off.</p><button class=blue>Save</button></form>')
$('#f10').onsubmit=async e=>{e.preventDefault();try{await d10('searx',Object.fromEntries(new FormData(e.target)));modal.close()}catch{}}}
async function export10(){try{const csv=await api('campaign',{mode:'d10',sub:'export'}),a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download='omni-prospects.csv';a.click()}catch(e){alert(e.message)}}

function researchPage(){
if(!radar)return '<section>Loading research…</section>'
let a=radar.finds,w=radar.watches
return `<div class=row><small>${esc(radar.current)} · Last worker check ${dt(radar.beat)}</small><div><button onclick="watchForm()">+ Source</button> <button class=blue onclick="captureForm()">+ Capture notice</button></div></div>
<div class=stats>${[['Enabled sources',w.filter(r=>r.active===1).length],['Ready for review',a.filter(x=>x.stage==='Review').length],['Score 60+ · review',a.filter(x=>x.score>=60&&x.stage==='Review').length],['Added to CRM',a.filter(x=>x.lid).length]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('')}</div>
${discovery10()}${pilot()}${sourcePanel()}<section><h2>Sources</h2><p>Run once or check every six hours while the app is running. Public search queries use Google News RSS. Results are discovery leads, including possible past awards.</p>
${w.map(r=>`<div class=line><div style="flex:1;min-width:220px"><b>${esc(r.channel)}</b> · ${badge(r.active===1?'Scheduled':r.active?'Queued':'Off')}<br><small>${esc(r.source)}</small><br>${esc(r.result)} · ${dt(r.last)} ${r.active===1?' · Next '+(r.due?dt(r.due):'soon'):''}</div><div><button onclick="change4('onescan',${r.id})">Scan now</button> <button onclick="change4('switch',${r.id},${!r.active})">${r.active?'Pause':'Enable 6h'}</button></div></div>`).join('')}</section>
<section><h2>Opportunity review</h2><p>Scores reflect words in the source. Likely closed notices and non-bids are capped at 15 when detected. Verify the buyer, deadline, submission rules and address before adding a contact. Up to 2,000 highest-ranked results shown.</p>
<div class=row><select onchange="scope=this.value;draw4()">${['Review','Added','Archived'].map(x=>'<option '+(x===scope?'selected':'')+'>'+x+'</option>').join('')}</select><select onchange="sector=this.value;draw4()"><option value="">All channels</option>${channels4.map(x=>'<option '+(x===sector?'selected':'')+'>'+x+'</option>').join('')}</select><input placeholder="Filter titles" id=word4 value="${esc(words)}" oninput="words=this.value;draw4()"></div><div id=items4></div></section>`}
function draw4(){if(!radar||!$('#items4'))return
$('#items4').innerHTML=radar.finds.filter(x=>x.stage===scope&&(!sector||x.channel===sector)&&x.title.toLowerCase().includes(words.toLowerCase())).map(x=>`<div class=line><div style="flex:1">${badge(x.score+' / 100')} <b>${esc(x.title)}</b><br><small>${esc(x.channel)} · Published ${dt(x.published)} ${x.due?"· Due "+esc(x.due):""} · ${esc(x.task||x.route||x.stage)}</small></div><button onclick="inspect4(${x.id})">Inspect →</button></div>`).join('')||'<p>No matches. Try Scan now or Capture notice.</p>'}
async function inspect4(id){
try{let x=await api('finddetail',{id})
pop('Research review',`${x.stage==='Review'&&!x.task&&!x.holds.includes('Excluded procurement')&&!x.holds.includes('Demo only')?'<button onclick="pipeline('+id+')">Run pipeline</button> ':''}${!x.task&&x.stage!=='Archived'&&!x.holds.includes('Demo only')&&!x.holds.includes('Excluded procurement')?'<button class=blue onclick="studio('+id+')">Proposal studio →</button>':''}${evidencePanel(x)}
${x.stage==='Review'&&!x.lid&&!x.task&&!x.holds.length&&!x.url.startsWith('https://training.example/')&&!['Closed • verify','Likely non-bid'].includes(x.audit.route)?form('promote',field('company','Verified organization')+field('person','Published contact or department')+field('email','Verified email','email')+field('need','Verified requirement and submission restrictions','area')+'<label><input type=checkbox required style="width:auto;display:inline"> I checked the source and contact instructions.</label>','Add lead without sending',id):''}`)}catch(e){alert(e.message)}}

async function studio(id,suggestion=null){
 try{
 const x=await api('proposal',{id})
 pop('Proposal studio',`<h2>${esc(x.title)}</h2><p>OmniDesk · Account Owner</p>
 ${x.stale?'<p>Evidence changed. Recheck the entire draft before saving.</p>':''}
 <label>Verified buyer needs, capabilities, evidence, costs and timing<textarea maxlength=2000 id=facts6 rows=5>${esc(x.facts)}</textarea></label>
 <button id=generate6>Draft locally · 9B</button>
 <label>Editable client copy<textarea id=body6 rows=17 style="height:38vh" maxlength=10000>${esc(x.body)}</textarea></label>
 <button class=blue id=save6>Save draft</button> <button id=print6>Print / PDF</button> <button id=example9>Use as example</button> <button id=reject9>Reject & add guidance</button> <button onclick="inspect4(${id})">Back to research</button>
  ${x.pipeline?'<button id=review8>Review saved copy</button><p>Save changes before review. The exact pipeline email must pass before you can approve delivery.</p>':''}<p id=result6></p>
 ${x.holds.length?'<p>Email held · '+esc(x.holds.join(', '))+'</p>':!x.email?'<p>Save first. To send by email, add a verified contact in Research review and reopen this editor.</p>':`<p>To ${esc(x.email)} · Inline email with your saved signature. No attachment.</p><label><input id=approve6 type=checkbox style="width:auto"> I verified eligibility, deadline, buyer, email permission, pricing and final text. No SAM.gov requirement.</label><button id=send6>Queue reviewed email</button>`}`)
 const b=$('#body6'),f=$('#facts6'),r=$('#result6'),ok=$('#approve6')
 if($('#review8'))$('#review8').onclick=async e=>{
 const btn=e.currentTarget;btn.disabled=true;r.textContent='Checking locally…'
 try{let saved=await api('proposal',{id});if(saved.body.trim()!==b.value.trim()||saved.facts.trim()!==f.value.trim())throw Error('Save changes first.')
 let issues=await api('reviewcopy',{id});r.textContent=issues.length?'Held · '+issues.join(' · '):'Saved copy passed. Verify all claims and recipient before approval.'}catch(err){r.textContent=err.message}finally{btn.disabled=false}}
 const data=()=>({id,body:b.value,facts:f.value,stamp:x.stamp,email:x.email,approved:!!ok?.checked})
 b.oninput=f.oninput=()=>{if(ok)ok.checked=false;r.textContent='Unsaved changes'}
 if(suggestion){b.value=suggestion.suggestion;f.value=suggestion.copyFacts;b.oninput();r.textContent='Preview only. Save draft replaces your previous saved copy.'}
 $('#generate6').onclick=async e=>{
 if(b.value&&!confirm('Replace editor text with a new draft?'))return
 const t=e.currentTarget;t.disabled=b.disabled=f.disabled=true;r.textContent='Drafting locally…'
 try{b.value=await api('compose',data());b.oninput()}catch(err){r.textContent=err.message}finally{t.disabled=b.disabled=f.disabled=false}}
 $('#save6').onclick=async()=>{try{await api('saveproposal',data());r.textContent='Saved locally'}catch(e){r.textContent=e.message}}
 $('#print6').onclick=()=>document9(x.title,b.value)
 $('#example9').onclick=()=>edit9(0,{body:b.value,kind:b.value.length>1100?'Proposal':'Email',sector:suggestion?.knowledge?.sector})
 $('#reject9').onclick=()=>{if(confirm('Save an Avoid rule to block this exact wording for this opportunity and guide future drafts. Continue? Your previous saved draft stays intact. Save edits first if needed.'))edit9(0,{kind:'Avoid',fid:id,rejectBody:b.value,sector:suggestion?.knowledge?.sector})}
 if(ok)$('#send6').onclick=async()=>{if(!ok.checked||!confirm('Queue for delivery to '+x.email+'?'))return
 try{await api('dispatch',data());ok.checked=false;r.textContent='Queued. Check Mail queue and sending status.'}catch(e){r.textContent=e.message}}
 }catch(e){alert(e.message)}
}

/* refresh loop lives in app.js */

// ---------- Agents page (Phase 0) ----------
let AG=null
const ago=t=>t?Math.max(0,Math.round(Date.now()/1000-t))+'s ago':'—',secs=v=>v==null?'—':(v<90?Math.round(v)+'s':Math.round(v/60)+'m')
function stateBadge(s){const c={'Not built':'nb','Idle':'idle','Running':'run','Recovering':'run'}[s]||(['Failed','Stalled','Stopped','Paused'].includes(s)?'warn':'');return '<em class="'+c+'">'+esc(s)+'</em>'}
async function agentDo(sub,d={},ask=''){if(ask&&!confirm(ask))return;try{const r=await api('agents',{sub,...d});AG=await api('agents',{sub:'dashboard'});render();if(sub==='retry')toast(r ? r+' tasks requeued' : 'No tasks eligible for manual retry. Check agent history for details.');else if(sub==='backup')toast('Backup created · '+r);else toast('Done')}catch(e){alert(e.message)}}
let AGERROR=''
let teamFilter='All'
function teamDirectory(){
  const rows=AG.agents
  const filters={
    All: rows,
    Running: rows.filter(a=>a.state==='Running'),
    Pending: rows.filter(a=>a.pending>0),
    'Needs attention': rows.filter(a=>['Stalled','Failed','Error'].includes(a.state)||Boolean(a.last_error)||a.state==='Recovering'),
    Marketing: rows.filter(a=>a.division==='Marketing')
  }
  const buttons=Object.entries(filters).map(([label,list])=>
    '<button type="button" aria-pressed="'+(teamFilter===label)+'" onclick="teamFilter=this.dataset.filter;render(true)" data-filter="'+label+'">'+label+' · '+list.length+'</button>').join('')
  const cards=filters[teamFilter].map(a=>{
    const detail=a.last_error||a.task||a.last_success||a.next_action||a.location
    return '<button class="teamCard" onclick="agentManage(\''+a.id+'\')">'+
      '<span class="teamHead"><strong>'+esc(a.name)+'</strong>'+stateBadge(a.state)+'</span>'+
      '<span class="teamMeta">'+esc(a.id)+' · '+esc(a.division)+'</span>'+
      '<span class="teamDetail">'+esc(detail||'No activity yet')+'</span>'+
      '<span class="teamFoot">'+Number(a.done||0)+' done · '+Number(a.pending||0)+' pending · '+Number(a.failed||0)+' past failures <b>Manage →</b></span></button>'
  }).join('')
  return '<section class="teamDirectory"><h2>Team</h2><div class="teamFilters">'+buttons+'</div><div class="teamCards">'+(cards||'<p>No agents match this filter.</p>')+'</div></section>'
}
function agentsPage(){if(!AG)return '<section><small>'+esc(AGERROR||'Loading agents…')+'</small></section>'+chiefPanel(CHIEF||{})
const m=AG.models,L=m.loaded
let h='<section class=deep><div class=row><div><small>OFFICE STATUS</small><h2>'+(AG.paused?'All agents paused':'Agents running')+' · Outgoing mail '+(AG.mailHold?'held (research only)':AG.sending?'sending enabled':'paused')+'</h2></div>'
+'<div>'+(AG.paused?'<button class=blue onclick="agentDo(\'resume\')">Resume all</button>':'<button onclick="agentDo(\'pauseall\')">Pause all</button>')
+' '+(AG.mailHold?'<button onclick="agentDo(\'mailresume\',{},\'Lift the hold on outgoing mail? Sending stays off until you enable it.\')">Lift mail hold</button>':'<button onclick="agentDo(\'researchonly\')">Research only (hold mail)</button>')
+' <button '+(AG.retryable===0?'disabled':'')+' onclick="agentDo(\'retry\')">Retry eligible ('+(AG.retryable??AG.failed)+')</button> <button onclick="agentDo(\'backup\')">Backup</button> <button onclick="restoreForm()">Restore…</button>'
+' <button class=danger onclick="agentDo(\'emergency\',{},\'EMERGENCY STOP: pause every agent, hold outgoing mail and disable sending?\')">Emergency stop</button></div></div>'
+'<p><small>Controls are enforced in Python. Pause all stops research, drafting, reply analysis and sending; the inbox is still checked so replies and unsubscribes are recorded. Research only holds outgoing mail and keeps research running.</small></p></section>'
h+=chiefPanel(CHIEF||{})+teamDirectory()+'<details class=teamDiagnostics><summary>Agent diagnostics and model activity</summary><section class=agents><h2>'+(AG.agents||[]).length+' agents</h2><table><tr><th>Agent</th><th>Status</th><th>Current task</th><th>Model assigned · loaded</th><th>Started · heartbeat</th><th>Done · pending · failed</th><th>Retries · avg</th><th>Last success</th><th>Last error</th><th>Next action</th><th>Input → output</th><th></th></tr>'
for(const a of AG.agents){const nb=a.state==='Not built'
h+='<tr class="'+(nb?'nb':'')+'"><td><b>'+a.id+' '+esc(a.name)+'</b><small>'+esc(a.division)+'</small><small>'+esc(a.location)+'</small></td><td>'+stateBadge(a.state)+'</td>'
if(nb){h+='<td colspan=9><small>Not built yet · '+esc(a.next_action)+' · no numbers shown</small></td><td><small>'+esc(a.model)+'</small></td><td></td></tr>';continue}
h+='<td>'+esc(a.task||'—')+'</td><td>'+esc(a.assigned)+(a.assigned!==a.model?'<small>assigned '+esc(a.model)+' (not installed)</small>':'')+(a.large?'<small class=big27>27B: last '+s27(a.large.last)+(a.large.lastUsed!==a.model?' → 9B':'')+' · avg '+s27(a.large.avg)+' · '+a.large.calls+' calls, '+a.large.fallbacks+' on 9B</small>':(/27b/.test(a.model)?'<small class=big27>27B: no calls yet</small>':''))+'<small>'+(a.loaded==null?'Ollama offline':a.loaded?'● loaded':'not loaded')+'</small></td>'
+'<td><small>'+dt(a.started)+'</small><small>'+ago(a.heartbeat)+'</small></td><td>'+a.done+' · '+a.pending+' · '+a.failed+'</td><td>'+a.retries+' · '+secs(a.seconds)+'</td>'
+'<td><small>'+esc(a.last_success||'—')+'</small><small>'+(a.last_success_ts?dt(a.last_success_ts):'')+'</small></td><td><small>'+esc(a.last_error||'—')+'</small><small>'+(a.last_error_ts?dt(a.last_error_ts):'')+'</small></td>'
+'<td><small>'+esc(a.next_action||'—')+'</small></td><td><small>'+esc(a.source||'—')+'</small><small>→ '+esc(a.target||'—')+'</small></td>'
+'<td>'+(a.control==='Stopped'?'<button onclick="agentDo(\'start\',{agent:\''+a.id+'\'})">Start</button>':'<button onclick="agentDo(\'stop\',{agent:\''+a.id+'\'})">Stop</button>')
+'<button onclick="agentDo(\'restart\',{agent:\''+a.id+'\'})">Restart</button><button onclick="agentDo(\'retry\',{agent:\''+a.id+'\'})">Retry</button><button onclick="agentManage(\''+a.id+'\')">Manage agent</button></td></tr>'}
if(AG.evaluation)h+='<tr><td colspan=12><b>Latest local model evaluation</b> · '+esc(AG.evaluation.model)+
  ' · '+AG.evaluation.cases.map(test=>esc(test.case)+(test.passed?' passed':' needs attention')+(test.tokens_per_second?' · '+test.tokens_per_second+' tokens/s':'')).join(' | ')+'</td></tr>'
h+='</table></section>'+discoveryReport(AG.discovery)+'<div class=grid><div><section><h2>Model manager</h2><p><small>One model call at a time. Work for the loaded model goes first; anything waiting over 60 s goes next. 27B (agents 09, 11, 18) loads only when one of them has work and runs only when nothing else needs the GPU; a 27B call over '+(m.largeLimit||120)+' s, out of memory or any 27B error falls back to 9B. After the last 27B call it is unloaded and 4B/9B are loaded again.</small></p>'
+'<p><b>Loaded now:</b> '+(L==null?'Ollama not reachable':L.length?L.map(x=>esc(x.name)+' ('+x.vram_gb+' GB)').join(', '):'none')+'<br><b>Running:</b> '+(m.running?esc(m.running.model)+' for agent '+esc(m.running.agent||'?')+' · '+m.running.seconds+'s':'idle')
+'<br><b>Waiting:</b> '+(m.queue.length?m.queue.map(q=>esc(q.model)+' ('+esc(q.agent||'?')+', '+q.waiting+'s)').join(', '):'none')+'<br><b>Installed:</b> '+esc(m.installed.join(', ')||'unknown')
+'<br><b>'+esc(m.large)+':</b> '+(m.largeInstalled?'installed':'not installed · agents 09, 11 and 18 use qwen3.5:9b. Ask before downloading (about 17 GB).')+'</p>'
+largeCallsTable(AG.largeCalls,m.largeLimit||120)+(m.events.length?'<details><summary>Recent model events</summary>'+m.events.map(e=>'<div class=line><small>'+dt(e.ts)+' · '+esc(e.msg)+'</small></div>').join('')+'</details>':'')+'</section></div>'
+'<div><section><h2>Memory map</h2>'+AG.memory.map(([k,v])=>'<div class=line><small><b>'+esc(k)+'</b> · '+esc(v)+'</small></div>').join('')+'</section></div></div>'
return (AGERROR?'<p role=alert>'+esc(AGERROR)+'</p>':'')+h+'</details>'}
const s27=v=>v==null?'—':v<90?Math.round(v)+'s':Math.floor(v/60)+'m '+String(Math.round(v%60)).padStart(2,'0')+'s'
function largeCallsTable(rows,limit){
 if(!rows||!rows.length)return '<h3>27B calls</h3><p><small>No 27B calls yet. Each call by agents 09, 11 and 18 will be listed here with its time.</small></p>'
 return '<h3>27B calls · last '+rows.length+'</h3><table class=big27t><tr><th>When</th><th>Agent</th><th>Total</th><th>Load</th><th>Writing</th><th>Tokens</th><th>Result</th></tr>'
 +rows.map(r=>'<tr><td><small>'+dt(r.ts)+'</small></td><td>'+esc(r.agent||'?')+'</td><td><b>'+s27(r.seconds)+'</b></td><td>'+(r.outcome==='ok'?s27(r.load):'—')+'</td><td>'+(r.outcome==='ok'?s27(r.gen):'—')+'</td><td>'+(r.outcome==='ok'?r.tokens:'—')+'</td><td><small>'
 +(r.outcome==='ok'?'27B ok':esc(r.outcome)+' → 9B in '+s27(r.fallback))+'</small></td></tr>').join('')+'</table><p><small>Limit '+limit+' s per 27B call. Total = load + reading the prompt + writing.</small></p>'}
async function agentHistory(id){try{const rows=await api('agents',{sub:'history',agent:id}),a=AG.agents.find(x=>x.id===id)
pop('Agent '+id+' · '+a.name,rows.map(r=>'<div class=line><div><small>'+dt(r.ts)+(r.task?' · task #'+r.task:'')+'</small><pre>'+esc(r.msg)+'</pre></div>'+badge(r.level)+'</div>').join('')||empty)}catch(e){alert(e.message)}}
function restoreForm(){pop('Restore a backup','<p>Replaces the live database with a backup made by this app. A safety copy of the current database is saved first. After restoring, every agent is paused and outgoing mail is held until you resume.</p>'
+(AG.backups.length?'<label>Backup<select id=rname>'+AG.backups.map(b=>'<option>'+esc(b)+'</option>').join('')+'</select></label><label>Type RESTORE to confirm<input id=rconfirm autocomplete=off></label><button class=danger onclick="agentDo(\'restore\',{name:$(\'#rname\').value,confirm:$(\'#rconfirm\').value}).then(()=>modal.close())">Restore</button>':'<p><small>No backups yet. Use Backup first.</small></p>'))}

// ---------- Phase 1: Agent 02 report, Agent 03 contacts, Agent 04 tracks ----------
async function report10(id){try{const r=await api('campaign',{mode:'d10',sub:'report',id}),p=r.prospect,rep=r.report
const F=rep?JSON.parse(rep.facts||'[]'):[],A=rep?JSON.parse(rep.assumptions||'[]'):[]
pop(p.company+' · company report','<p>'+badge('Prospect '+p.score+' · '+p.tier)+' <small>Prospect track: unsolicited company, no published buying intent. The score reflects fit signals only.</small></p>'
+'<section><h2>Verified facts</h2><small>Copied from public pages. Each fact links to its source and the date it was read.</small>'+(F.map(f=>'<div class=line><div><b>'+esc(f.field)+'</b><br>'+esc(f.value)+'</div><small>'+sourceLink(f.source,'Source ↗')+'<br>'+esc(f.date)+'</small></div>').join('')||empty)+'</section>'
+'<section class=deep><h2>Assumptions · verify before use</h2><small>Written by local AI from the site. Not facts.'+(rep&&rep.note?' '+esc(rep.note)+'.':'')+(rep&&rep.confidence?' Research confidence: '+esc(rep.confidence)+'.':'')+'</small>'+(A.map(x=>'<div class=line><div><b>'+esc(x.field)+'</b><br>'+esc(x.value)+'</div><small>'+esc(x.by)+'</small></div>').join('')||empty)+'</section>'
+'<section><h2>Contacts · ranked by Agent 03</h2><small>Owner or executive → operations or IT → generic inbox. One active contact per company. Only a verified email published on the company site can be active.</small>'
+(r.contacts.map(c=>'<div class=line><div>'+(c.active?'<em>Active</em> ':'')+'<b>'+esc(c.name||c.email||'Unnamed')+'</b>'+(c.title?' · '+esc(c.title):'')+'<br><small>'+esc(c.role)+' · rank '+c.rank+(c.email?' · '+esc(c.email):'')+(c.phone?' · '+esc(c.phone):'')+'</small>'+(c.issues?'<br><small>⚠ '+esc(c.issues)+'</small>':'')+'</div><small>'+(c.verified?'Verified':'Unverified')+'<br>'+sourceLink(c.source_url,'Source ↗')+'</small></div>').join('')||empty)+'</section>')}catch(e){alert(e.message)}}
function scoreBlock(v){const s=v.score;if(!s)return ''
if(s.track==='Prospect')return '<section class=deep><h2>Prospect track · '+(s.total==null?'not scored':s.total+' · '+esc(s.cls))+'</h2><small>'+esc(s.note)+'</small></section>'
return '<section class=deep><h2>Opportunity score · '+s.total+'/100 · '+esc(s.cls)+'</h2><small>Published need. Spec scoring table.</small>'+s.factors.map(f=>'<div class=line><small><b>'+esc(f.factor)+'</b> · '+esc(f.why)+'</small><b>'+f.points+' / '+f.max+'</b></div>').join('')+'</section>'}

function discoveryReport(r){if(!r)return ''
const bar=(n,max)=>'<span style="display:inline-block;height:9px;background:#3d7bd9;width:'+(max?Math.round(90*n/max):0)+'px;vertical-align:middle"></span>'
const bmax=Math.max(1,...Object.values(r.buckets)),list=(a,k)=>a.length?a.map(x=>'<div class=line><small>'+esc(x[k])+'</small><b>'+x.n+'</b></div>').join(''):'<small>None</small>'
const errs=(a,who)=>a.length?a.map(e=>'<div class=line><small>'+dt(e.ts)+(e.agent?' · agent '+esc(e.agent):'')+' · '+esc(e.error)+'</small></div>').join(''):'<small>No '+who+' errors</small>'
return '<section class=deep><h2>Discovery report · last '+r.hours+' hours</h2><p><small>Agents 01–04 · from the database · discovery '+(r.on?'on':'off')+' · '+r.queue+' sites waiting · prospect scores measure fit, not buying intent</small></p>'
+'<div class=stats>'+[['Sites found',r.found],['Checked',r.checked],['Skipped',r.skipped],['Qualified (saved)',r.qualified],['Reached drafting threshold ('+r.threshold+'+)',r.reached],['Sent to drafting',r.promoted]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('')+'</div>'
+'<div class=grid><div><h3>Score distribution</h3>'+Object.entries(r.buckets).map(([k,n])=>'<div class=line><small>'+k+'</small><span>'+bar(n,bmax)+' <b>'+n+'</b></span></div>').join('')
+'<p><small>Tiers: '+Object.entries(r.tiers).map(([k,n])=>esc(k)+' '+n).join(' · ')+'. '+r.reachedScoreOnly+' scored '+r.threshold+'+; '+r.reached+' also had a verified quote and an active contact.</small></p>'
+'<h3>Skipped, with reasons</h3>'+list(r.reasons,'reason')+'<h3>Where sites came from</h3>'+list(r.sources,'via')+'</div>'
+'<div><h3>Prospects per segment</h3>'+list(r.segments,'name')+'<h3>Prospects per city</h3>'+list(r.cities,'name')
+'<h3>Next 20 planned searches</h3>'+((r.plan||[]).map((x,i)=>'<div class=line><small>'+(i+1)+'. '+esc(x.segment)+' · '+esc(x.metro)+'</small></div>').join('')||'<small>None due</small>')+(r.recalibration&&r.recalibration.before?'<h3>Score recalibration ('+dt(r.recalibration.at)+')</h3><small>'+Object.keys(r.recalibration.before).map(k=>k+': '+r.recalibration.before[k]+' → '+r.recalibration.after[k]).join('<br>')+'<br>'+r.recalibration.rewritten+' reasons rewritten · '+r.recalibration.reached+' at 70+ after rescoring</small>':'')+'<h3>Location source</h3>'+Object.entries(r.locations||{}).map(([k,n])=>'<div class=line><small>'+esc(k)+'</small><b>'+n+'</b></div>').join('')+'<h3>OpenStreetMap errors</h3>'+errs(r.osmErrors,'OpenStreetMap')+'<h3>Ollama errors</h3>'+errs(r.ollamaErrors,'Ollama')+(r.needsAI?'<p><small>'+r.needsAI+' prospect(s) saved as Needs AI check</small></p>':'')+'</div></div></section>'}

let OUT
// ---------- Phase 2: Agents 06, 07, 08 · outreach rules enforced in Python ----------
async function outDo(sub,d={},ask=''){if(ask&&!confirm(ask))return;try{const r=await api('outreach',{sub,...d});OUT=await api('outreach',{sub:'status'});render();toast(typeof r==='string'?r:'Done')}catch(e){alert(e.message)}}
function outreachPanel(o){if(!o)return '';if(o.error)return '<section><h2>Outreach</h2><p>'+esc(o.error)+'</p></section>'
const A=o.autonomy,c=o.cap
let h='<section class=deep><div class=row><div><small>AGENTS 06 · 07 · 08 · RULES ENFORCED IN PYTHON</small><h2>Outreach · sending '+(o.sending?'enabled':'off')+' · autonomous mode '+(A.on?'ON':'off')+'</h2></div>'
+'<div><button onclick="capForm()">Daily cap '+c.owner+'</button> <button onclick="suppressForm()">+ Suppress address</button> '
+(A.on?'<button onclick="outDo(\'autonomy\',{on:false})">Turn autonomous off</button>':'<button '+(A.unlocked?'':'disabled ')+'onclick="autoForm()">Autonomous mode…</button>')+'</div></div>'
+(o.autopause?'<p class=warn><b>Auto-pause:</b> '+esc(o.autopause)+'</p>':'')
+'<div class=stats>'+[['Queued',o.queued],['Accepted by Gmail',o.accepted],['Failed or uncertain',o.failed],['Bounced',o.bounced],['Suppressed',o.suppressed],['Waiting for you',o.pending]].map(([k,v])=>'<article><small>'+k+'</small><strong>'+v+'</strong></article>').join('')+'</div>'
+'<p><small>Today '+c.used+' of '+c.cap+' (warm-up week '+c.week+': '+c.warmup+'/day, your cap '+c.owner+', Gmail limit 500) · bounce rate '+(o.bounceRate*100).toFixed(1)+'% of '+o.recipients+' recipients in 30 days (pause over 3%) · spam complaints '+o.complaints
+' · inbox checked '+(o.inboxAge==null?'never':o.inboxAge+'s ago')+' · last delivery '+(o.lastDelivery?dt(o.lastDelivery):'—')+' · next due '+(o.nextDelivery?dt(o.nextDelivery):'—')+'<br>Recipients: only the verified published contact · Monday–Friday 9am–4pm in the recipient\'s time zone · one sequence per company · day 3, 7, 14 follow-ups in the same thread, close day 15.'
+'<br>Autonomous mode unlocks after '+A.needed+' owner-approved sends ('+A.approved+' so far) and a reviewer pass rate of '+Math.round(A.needRate*100)+'% over at least '+A.needReviews+' reviews ('+Math.round(A.passRate*100)+'% over '+A.reviews+'). Sending always needs your Enable sending switch.</small></p>'
h+='<h3>Outreach waiting for approval</h3>'+(o.approvals.filter(x=>['Waiting','Approved','Blocked'].includes(x.state)).map(x=>'<div class=line><div><b>'+esc(x.company)+'</b> · '+esc(x.email)+' · '+badge(x.state)+'<br><small>Subject: '+esc(x.subject)+' · written by agent '+esc(x.agent)+(x.note?' · '+esc(x.note):'')+'</small><details><summary>Message</summary><pre>'+esc(x.body)+'</pre></details></div><div>'
+(x.state==='Waiting'?'<button class=blue onclick="approveForm('+x.id+')">Approve…</button> ':'')+'<button onclick="outDo(\'reject\',{id:'+x.id+'})">Reject</button></div></div>').join('')||'<small>Nothing waiting. Reviewed discovery drafts with a verified contact appear here.</small>')
h+='<h3>Follow-ups (Agent 08)</h3>'+(o.followups.filter(f=>!['Sent','Skipped'].includes(f.state)).map(f=>'<div class=line><div><b>'+esc(f.company)+'</b> · follow-up '+f.step+' · '+badge(f.state)+'<br><small>'+esc(JSON.parse(f.issues||'[]').join(' ')||'Passed senior review')+'</small><details><summary>Message</summary><pre>'+esc(f.body)+'</pre></details></div><div>'
+(['Reviewed','Waiting owner'].includes(f.state)?'<button class=blue onclick="outDo(\'followup\',{id:'+f.id+'},\'Queue this follow-up in the same thread?\')">Approve</button> ':'')+(f.state==='Needs revision'?'<button onclick="outDo(\'redraft\',{id:'+f.id+'})">Redraft</button> ':'')+'<button onclick="outDo(\'skipfollowup\',{id:'+f.id+'})">Skip</button></div></div>').join('')||'<small>No follow-ups pending.</small>')
h+='<details><summary><b>'+o.sequences.length+' sequences</b></summary>'+o.sequences.map(q=>'<div class=line><div><b>'+esc(q.company)+'</b> · '+esc(q.email)+' · step '+q.step+'/3 · '+badge(q.state)+'<br><small>'+esc(q.tz)+' · next '+(q.next_due?dt(q.next_due):'—')+(q.reason?' · '+esc(q.reason):'')+'</small></div>'+(q.state==='Active'?'<button onclick="outDo(\'stopseq\',{id:'+q.id+'},\'Stop this sequence?\')">Stop</button>':'')+'</div>').join('')+'</details>'
h+='<details><summary><b>Suppression list · '+o.suppressed+' (permanent)</b></summary>'+o.suppression.map(x=>'<div class=line><small>'+esc(x.email)+' · '+esc(x.reason)+' · '+esc(x.source)+' · '+dt(x.ts)+'</small></div>').join('')+'</details></section>'
return h}
function approveForm(id){const x=OUT.approvals.find(a=>a.id===id);pop('Approve outreach','<form id=ap2><p>To <b>'+esc(x.email)+'</b> (the verified published contact) · written by agent '+esc(x.agent)+' · passed the senior reviewer.</p><label>Subject<input name=subject maxlength=60 value="'+esc(x.subject)+'"></label><pre>'+esc(x.body)+'</pre><p><small>The body cannot be edited here. Queued messages still wait for business hours, the daily cap and your Enable sending switch.</small></p><button class=blue>Approve and queue</button></form>')
$('#ap2').onsubmit=e=>{e.preventDefault();modal.close();outDo('approve',{id,subject:new FormData(e.target).get('subject')})}}
function capForm(){pop('Daily sending cap','<form id=cap2><label>Most emails per day (1–500)<input name=value type=number min=1 max=500 value="'+OUT.cap.owner+'"></label><p><small>Warm-up still applies: 10 per day in week 1, plus 5 per week.</small></p><button class=blue>Save</button></form>');$('#cap2').onsubmit=e=>{e.preventDefault();modal.close();outDo('cap',{value:+new FormData(e.target).get('value')})}}
function suppressForm(){pop('Suppress an address permanently','<form id=sup2><label>Email<input name=email type=email required></label><label>Reason<input name=reason value="Owner"></label><button class=blue>Suppress</button></form>');$('#sup2').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target);modal.close();outDo('suppress',{email:f.get('email'),reason:f.get('reason')})}}
function autoForm(){pop('Autonomous outreach','<form id=au2><p>Agents 07 and 08 will queue reviewed outreach and follow-ups without waiting for you. Every rule still applies, and nothing sends until you enable sending.</p><label>Type AUTONOMOUS<input name=confirm></label><button class=blue>Turn on</button></form>');$('#au2').onsubmit=e=>{e.preventDefault();modal.close();outDo('autonomy',{on:true,confirm:new FormData(e.target).get('confirm')})}}

let REL
// ---------- Phase 3: Agents 09, 10, 17 ----------
async function relDo(sub,d={},ask=''){if(ask&&!confirm(ask))return;try{const r=await api('relations',{sub,...d});REL=await api('relations',{sub:'status'});render();toast('Done');return r}catch(e){alert(e.message)}}
function relationsPanel(r){if(!r)return '';if(r.error)return '<section><h2>Conversations</h2><p>'+esc(r.error)+'</p></section>'
let h='<section class=deep><small>AGENTS 09 · 10 · 17 · REPLIES, MEETINGS, RELATIONSHIPS</small><h2>Needs your decision · '+r.escalations.length+'</h2>'
h+=(r.escalations.map(e=>'<div class=line><div><b>'+esc(e.kind)+'</b> · '+esc(e.lc||e.company||'')+'<br><small>'+esc(e.reason)+' · '+dt(e.created)+'</small></div><button onclick="relDo(\'resolve\',{id:'+e.id+'})">Done</button></div>').join('')||'<small>Nothing escalated. NDA, pricing, contract and proposal requests always come here.</small>')
h+='<h3>Meetings (Agent 10)</h3>'+(r.meetings.map(m=>'<div class=line><div><b>'+esc(m.lc)+'</b> · '+badge(m.state)+'<br><small>'+(m.label?esc(m.label):'Proposed: '+m.options.map(esc).join(' · '))+'</small>'+(m.brief?'<details><summary>Pre-meeting brief</summary><pre>'+esc(m.brief)+'</pre></details>':'')+'</div><div>'
+(m.state==='Customer chose'?'<button class=blue onclick="relDo(\'confirm\',{id:'+m.id+',confirmed:true},\'Confirm that the customer accepted '+esc(m.label)+'?\')">Confirm time</button> ':'')
+(m.state==='Confirmed'&&m.starts*1000<Date.now()?'<button onclick="outcomeForm('+m.id+')">Record outcome</button>':'')+'</div></div>').join('')||'<small>No meetings. Interested replies get three proposed times as a reply-desk draft.</small>')
h+='<details><summary><b>Response table · last '+r.replies.length+' replies (Agent 09)</b></summary>'+r.replies.map(x=>'<div class=line><div><b>'+esc(x.company)+'</b> · '+esc(x.action9)+'<br><small>'+esc(x.done9)+' · '+dt(x.received)+'</small></div></div>').join('')
+'<p><small>'+Object.entries(r.table).map(([k,v])=>'<b>'+esc(k)+'</b>: '+esc(v)).join(' · ')+'</small></p></details>'
h+='<details><summary><b>'+r.accounts.length+' accounts (Agent 17)</b></summary>'+r.accounts.map(x=>'<div class=line><div><b>'+esc(x.name)+'</b> · '+esc(x.stage)+'<br><small>'+esc(x.summary||'')+(x.next_contact?' · next contact '+dt(x.next_contact)+' ('+esc(x.next_reason)+')':'')+'</small></div><button onclick="accountView(\''+esc(x.company)+'\')">Summary</button></div>').join('')+'</details>'
h+=(r.proposals.length?'<h3>Proposal requests for Agent 11</h3>'+r.proposals.map(p=>'<div class=line><small><b>'+esc(p.company)+'</b> · '+esc(p.state)+' · '+esc(p.need.slice(0,160))+'</small></div>').join(''):'')
return h+'</section>'}
async function accountView(company){const s=await relDo('account',{company});if(!s)return;const a=s.account
pop(a.name+' · account','<p>'+badge(a.stage)+' '+(a.next_contact?'Next contact '+dt(a.next_contact)+' · '+esc(a.next_reason):'')+'</p>'
+'<h3>Stakeholders</h3>'+s.stakeholders.map(k=>'<div class=line><small>'+esc(k.name||k.email||k.role)+' · '+esc(k.role)+' · '+esc(k.source)+(k.note?' · '+esc(k.note):'')+'</small></div>').join('')
+'<h3>Commitments</h3>'+(s.commitments.map(k=>'<div class=line><small>'+esc(k.owner)+' · '+esc(k.what)+(k.due?' · due '+dt(k.due):'')+' · '+esc(k.state)+'</small></div>').join('')||empty)
+'<h3>Conversation</h3>'+(s.conversations.map(v=>'<div class=line><small>'+dt(v.received)+' · '+esc(v.action9||v.intent)+'<br>'+esc((v.body||'').slice(0,300))+'</small></div>').join('')||empty)
+'<h3>Mail</h3>'+(s.mail.map(m=>'<div class=line><small>'+esc(m.subject)+' · '+esc(m.state)+' · written by '+esc(m.agent||'owner')+' · approved by '+esc(m.approved||'owner')+'</small></div>').join('')||empty)
+'<h3>Meetings</h3>'+(s.meetings.map(m=>'<div class=line><small>'+esc(m.state)+' · '+(m.starts?dt(m.starts):'')+' · '+esc(m.outcome||'')+'</small></div>').join('')||empty)
+(s.services.length?'<p><small>Services already discussed: '+s.services.map(esc).join(', ')+'</small></p>':''))}
function proposalModal(title,body){
  modal.innerHTML='<div class=row><h2>'+esc(title)+'</h2><button type=button onclick="modal.close()">Close</button></div>'+body
  if(!modal.open)modal.showModal()
  modal.scrollTop=0
}

function openProposalRequest(company){
  proposalModal('Draft proposal','<form id=proposalRequest><label>Company<input name=company required maxlength=200 value="'+esc(company||'')+'"></label>'+
    '<label>Project brief<textarea name=brief rows=5 maxlength=4000 placeholder="What does the customer need? Include known scope and requirements."></textarea></label>'+
    '<label>Public source URL<input name=source_url type=url placeholder="https://example.com/requirements"></label>'+
    '<button class=blue>Queue proposal</button></form>')
  $('#proposalRequest').onsubmit=async event=>{
    event.preventDefault()
    const data=Object.fromEntries(new FormData(event.currentTarget))
    const result=await solDo('request',data)
    if(result)modal.close()
  }
}
function outcomeForm(id){pop('Meeting outcome','<form id=oc3><label>Outcome<textarea name=outcome required></textarea></label><label>Commitments (one per line; start with "They" for the customer\'s)<textarea name=commitments></textarea></label><button class=blue>Save</button></form>');$('#oc3').onsubmit=e=>{e.preventDefault();const f=new FormData(e.target);modal.close();relDo('outcome',{id,outcome:f.get('outcome'),commitments:f.get('commitments')})}}

let SOL,ANA
// ---------- Phase 4: Agents 05, 11, 12 ----------
async function solDo(sub,d={},ask=''){if(ask&&!confirm(ask))return;try{toast('Working…');const r=await api('solutions',{sub,...d});SOL=await api('solutions',{sub:'status'});render();toast('Done');return r}catch(e){alert(e.message)}}
function solutionsPanel(r){if(!r)return '';if(r.error)return '<section><h2>Proposals</h2><p>'+esc(r.error)+'</p></section>'
let h='<section class=deep><small>AGENTS 05 · 11 · SOLUTIONS AND PROPOSALS</small><h2>Proposals · '+r.proposals.length+'</h2>'
h+='<form id=sol5 class=line><select name=company>'+r.companies.map(c=>'<option>'+esc(c)+'</option>').join('')+'</select><button type=button onclick="solDo(\'design\',{company:sol5.company.value})">Solution design (05)</button> <button type=button class=blue onclick="openProposalRequest(sol5.company.value)">Draft proposal (11)</button> <button type=button onclick="rfpForm(sol5.company.value)">Upload RFP</button></form>'
if(r.automatic)h+='<div class=line><div><b>Automatic prospect proposals · '+(r.automatic.enabled?'On':'Off')+'</b><br><small>Up to '+r.automatic.daily_limit+' internal drafts per 24 hours from qualified lead reports. Review drafts here.</small></div><button onclick="solDo(\'automatic\',{enabled:'+(!r.automatic.enabled)+'})">'+(r.automatic.enabled?'Pause automatic proposals':'Enable automatic proposals')+'</button></div>'
h+='<h3>Draft requests</h3>'+(r.requests||[]).map(job=>'<div class=line><div><b>#'+job.id+' · '+esc(job.company)+'</b> · '+esc(job.state)+(job.origin==='discovery'?' · Automatic prospect draft':'')+
  (job.error?'<p><b>Needs attention</b> '+esc(job.error)+' · Check the source address, or submit a brief with the project facts.</p>':'')+
  '</div>'+(job.draft?'<button onclick="propView('+job.draft+')">Open linked draft</button>':'')+'</div>').join('')
h+=r.proposals.map(p=>'<div class=line><div><b>'+esc(p.title)+'</b> v'+p.version+' · '+badge(p.state)+' · '+p.markers+' [VERIFY]<br><small>'+esc(p.engine)+' · '+dt(p.created)+(p.note?' · '+esc(p.note):'')+(p.export_error?' · Export failed: '+esc(p.export_error)+' · Retry export from this row.':'')+'</small></div><div><button onclick="propView('+p.id+')">Open</button> '+(p.downloads?.pdf?'<a href="'+esc(p.downloads.pdf)+'">PDF</a> <a href="'+esc(p.downloads.docx)+'">DOCX</a> ':'')+' <button onclick="solDo(\'export\',{id:'+p.id+'})">Refresh files</button></div></div>').join('')||'<small>No proposals yet. A "send a proposal" reply starts one automatically.</small>'
h+='<details><summary><b>Solution designs · '+r.solutions.length+'</b></summary>'+r.solutions.map(x=>'<div class=line><div><b>'+esc(x.company)+'</b> · '+esc(x.design.categories.join(', '))+' · '+esc(x.design.complexity)+' · '+esc(x.engine)+'<br><small>'+x.design.requirements.map(q=>esc(q.text)).join(' · ')+'</small>'+(x.flags.length?'<br><small class=warn>'+x.flags.map(esc).join(' · ')+'</small>':'')+'<br><small>Questions: '+x.design.questions.map(esc).join(' · ')+'</small></div></div>').join('')+'</details>'
h+='<details><summary><b>Pricing basis</b> (owner reference rates + won deals, median + premium)</summary>'+Object.entries(r.pricing).map(([s,p])=>'<div class=line><small><b>'+esc(s)+'</b>: '+(p.ok?'$'+p.rate+'/h (median $'+p.median+' of '+p.n+' + $'+p.premium+')':esc(p.why))+'</small></div>').join('')+'</details>'
h+=r.rfps.length?'<details><summary><b>RFPs read · '+r.rfps.length+'</b></summary>'+r.rfps.map(x=>'<div class=line><small><b>'+esc(x.company)+'</b> · '+esc(x.name)+' · '+x.requirements+' requirements · documents: '+(x.documents.map(esc).join(', ')||'none found')+' · dates: '+(x.deadlines.map(d=>esc(d.text)).join(', ')||'none')+'</small></div>').join('')+'</details>':''
h+='<p><small>Optional packages: '+Object.entries(r.have).map(([k,v])=>esc(k)+(v?' ✓':' ✗')).join(' · ')+'</small></p>'
return h+'</section>'}
async function propView(id){let p
try{p=await api('solutions',{sub:'view',id})}
catch(e){toast('Could not open proposal: '+e.message);return}
proposalModal(p.title+' v'+p.version+' · '+p.state,p.sections.map(([k,t])=>'<h3>'+esc(k)+'</h3><pre style="white-space:pre-wrap">'+esc(t)+'</pre><button onclick="propEdit('+id+',\''+esc(k)+'\')">Edit</button>').join('')
+'<h3>Versions</h3>'+p.history.map(v=>'<div class=line><small>v'+v.version+' · '+esc(v.state)+' · '+dt(v.created)+' · '+esc(v.note||'')+'</small></div>').join('')
+'<p><button onclick="propRevise(\''+esc(p.company)+'\')">Revise with feedback</button> '+(p.state==='Draft'?'<button class=blue onclick="solDo(\'approve\',{id:'+id+',pricing:true},\'Approve this proposal? You confirm you decided the pricing and terms. OmniDesk will not send it: export it and send it yourself.\').then(()=>modal.close())">Approve</button> <button onclick="solDo(\'reject\',{id:'+id+'}).then(()=>modal.close())">Reject</button>':'')+'</p>')}
async function propEdit(id,section){const p=await api('solutions',{sub:'view',id});const cur=(p.sections.find(s=>s[0]===section)||['',''])[1]
proposalModal('Edit · '+section,'<form id=pe><textarea name=text rows=14>'+esc(cur)+'</textarea><button class=blue>Save as new version</button></form>');$('#pe').onsubmit=async e=>{e.preventDefault();const n=await solDo('edit',{id,section,text:new FormData(e.target).get('text')});modal.close();if(n)propView(n)}}
function propRevise(company){proposalModal('Revise proposal','<form id=pr><label>Customer or owner feedback<textarea name=f required></textarea></label><button class=blue>Draft next version</button></form>');$('#pr').onsubmit=e=>{e.preventDefault();modal.close();solDo('request',{company,feedback:new FormData(e.target).get('f')})}}
function rfpForm(company){proposalModal('Upload RFP · '+company,'<form id=rf><input type=file name=f accept=".pdf,.txt"><label>or paste text<textarea name=t></textarea></label><button class=blue>Read RFP</button></form>');$('#rf').onsubmit=async e=>{e.preventDefault();const f=e.target.f.files[0];let d={company,name:f?f.name:'Pasted RFP'}
if(f){const b=new Uint8Array(await f.arrayBuffer());let s='';for(let i=0;i<b.length;i+=32768)s+=String.fromCharCode.apply(null,b.subarray(i,i+32768));d.data=btoa(s)}else d.text=e.target.t.value
modal.close();const r=await solDo('rfp',d);if(r)alert(r.requirements+' requirements, documents: '+(r.documents.join(', ')||'none')+', dates: '+r.deadlines.map(x=>x.text).join(', '))}}
function analyticsPanel(r){if(!r)return '';if(r.error)return '<section><h2>Performance</h2><p>'+esc(r.error)+'</p></section>'
const m=r.last30,f=v=>v===null||v===undefined?'—':v
let h='<section class=deep><small>AGENT 12 · PERFORMANCE (counted from the database, last 30 days)</small><h2>Performance</h2><div class=line><small>'
+[['Found',m.found],['Checked',m.checked],['Qualified',m.qualified+' ('+f(m.qualificationRate)+'%)'],['Sent',m.sent],['Replies',m.replies],['Positive',m.positive+' ('+f(m.positiveRate)+'%)'],['Meetings',m.meetings+' ('+f(m.meetingRate)+'%)'],['Proposals',m.proposals],['Won/lost',m.won+'/'+m.lost+' ('+f(m.acceptanceRate)+'%)'],['Avg deal',m.avgDeal?'$'+m.avgDeal:'—'],['Cycle',m.cycleDays?m.cycleDays+' days':'—'],['Bounce',f(m.bounceRate)+'%'],['Unsubscribes',m.unsubscribes]].map(([k,v])=>'<b>'+k+'</b> '+esc(String(v))).join(' · ')+'</small></div>'
const b=r.breakdown
h+='<details><summary><b>Sources, segments, follow-ups, agents</b></summary><small>'+b.sources.map(s=>esc(s.source)+': '+s.prospects+' prospects, '+(s.hot||0)+' hot, '+(s.drafted||0)+' drafted').join('<br>')+'<br>'+b.segments.map(s=>esc(s.segment)+': '+s.replies+'/'+s.sent+' replied').join(' · ')+'<br>'+b.followups.map(s=>'step '+s.step+': '+s.replied+'/'+s.sent).join(' · ')+'<br>'+b.agents.map(a=>'Agent '+a.agent+' '+(a.done||0)+' done / '+(a.failed||0)+' failed').join(' · ')+'<br>Objections: '+(Object.entries(b.objections).map(([k,v])=>esc(k)+' '+v).join(' · ')||'none')+'</small></details>'
h+='<details><summary><b>Reports · '+r.reports.length+'</b></summary>'+r.reports.map(x=>'<div class=line><small><b>'+esc(x.period)+'</b> '+dt(x.start)+' – '+dt(x.end)+' · '+x.data.metrics.sent+' sent · '+x.data.metrics.replies+' replies<br>'+x.data.recommendations.map(esc).join('<br>')+'</small></div>').join('')+'</details>'
return h+'</section>'}

let ENT,PROC
// ---------- Phase 5: Agents 13, 14, 15, 16, 18 ----------
async function p5(op,sub,d={},ask=''){if(ask&&!confirm(ask))return;try{const r=await api(op,{sub,...d});ENT=await api('enterprise',{sub:'status'});PROC=await api('procurement',{sub:'status'});render();toast('Done');return r}catch(e){alert(e.message)}}
function procurementPanel(r){if(!r)return '';if(r.error)return '<section><h2>Procurement</h2><p>'+esc(r.error)+'</p></section>'
const open=r.bids.filter(b=>b.status==='Open')
let h='<section class=deep><small>AGENTS 15 · 16 · STATE AND LOCAL PROCUREMENT (no federal · never submits)</small><h2>Solicitations · '+open.length+' open</h2>'
h+=open.map(b=>'<div class=line><div><b>'+esc(b.title)+'</b> · '+esc(b.agency)+' · '+badge(b.decision||'Not checked yet')+(b.owner?' · you: '+esc(b.owner):'')+'<br><small>'+(b.due?'Due '+dt(b.due):'Due date not found')+(b.amendments?' · '+b.amendments+' addenda':'')+(b.number?' · #'+esc(b.number):'')+' · '+esc(b.reasons.join(' · '))+' · <a href="'+esc(b.url)+'" target=_blank rel=noopener>open ↗</a></small></div><div>'+['Bid','No-bid','Watching'].map(x=>'<button onclick="p5(\'procurement\',\'owner\',{id:'+b.id+',decision:\''+x+'\'})">'+x+'</button>').join(' ')+'</div></div>').join('')||'<small>No open solicitations on the monitored pages right now.</small>'
h+='<details><summary><b>Bid sources · '+r.sources.length+'</b> (public state and local pages and feeds)</summary>'+r.sources.map(s=>'<div class=line><div><b>'+esc(s.name)+'</b> · '+(s.active?'on':'off')+'<br><small>'+(s.last?dt(s.last)+' · ':'not read yet · ')+esc(s.result||'')+'</small></div><button onclick="p5(\'procurement\',\'togglesource\',{id:'+s.id+'})">'+(s.active?'Turn off':'Turn on')+'</button></div>').join('')
+'<form id=ps class=line><input name=name placeholder="Name"><input name=url placeholder="https:// public bid page or RSS feed" required><input name=area placeholder="City, ST"><button class=blue>Add source</button></form></details>'
h+='<h3>Vendor registrations (Agent 15) · '+r.registrations.length+'</h3>'+(r.registrations.map(g=>'<div class=line><div><b>'+esc(g.portal)+'</b> · '+esc(g.buyer)+' · '+badge(g.state)+' · '+g.missing+' documents missing'+(g.renews?' · renews '+dt(g.renews):'')+'<br><small>'+g.checklist.map(x=>(x.have?'✓ ':'✗ ')+esc(x.name)).join(' · ')+'</small></div><div>'+['In progress','Registered','Not needed'].map(x=>'<button onclick="p5(\'procurement\',\'registration\',{id:'+g.id+',state:\''+x+'\'})">'+x+'</button>').join(' ')+'</div></div>').join('')||'<small>No portals found yet. Agents 13 and 16 add them when a buyer uses one.</small>')
h+='<details><summary><b>Texas vendor registrations · '+(r.texas||[]).filter(x=>x.state==='Registered').length+' of '+(r.texas||[]).length+' done</b> (you register; OmniDesk never does)</summary>'+(r.texas||[]).map(x=>'<div class=line><div><b><a href="'+esc(x.url)+'" target=_blank rel=noopener>'+esc(x.name)+' ↗</a></b> · '+badge(x.state)+'<br><small>'+esc(x.scope)+' · '+esc(x.fee)+' · '+esc(x.note)+'</small></div><div>'+['In progress','Registered','Not needed'].map(y=>'<button onclick="p5(\'procurement\',\'texas\',{name:this.dataset.n,state:\''+y+'\'})" data-n="'+esc(x.name)+'">'+y+'</button>').join(' ')+'</div></div>').join('')+'</details>'
h+='<details><summary><b>Your documents</b> (tick what you have; banking details are entered by you in each portal)</summary>'+r.documents.map(x=>'<div class=line><small><label><input type=checkbox '+(x.have?'checked':'')+(x.name.includes('owner enters')?' disabled':'')+' onchange="p5(\'procurement\',\'document\',{name:this.dataset.n,have:this.checked})" data-n="'+esc(x.name)+'"> '+esc(x.name)+'</label></small></div>').join('')+'</details>'
setTimeout(()=>{const f=$('#ps');if(f)f.onsubmit=e=>{e.preventDefault();const d=Object.fromEntries(new FormData(e.target));p5('procurement','source',d)}})
return h+'</section>'}
function enterprisePanel(r){if(!r)return '';if(r.error)return '<section><h2>Enterprise and partners</h2><p>'+esc(r.error)+'</p></section>'
let h='<section class=deep><small>AGENTS 13 · 14 · 18 · FROM COMPANIES DISCOVERY FOUND (no search engines)</small><h2>Enterprise buyers · '+r.enterprise.length+' · partners · '+r.partners.length+'</h2><p><small>Waiting: '+r.queue.enterprise+' enterprise, '+r.queue.partners+' partner candidates</small></p>'
h+=r.enterprise.map(x=>'<div class=line><div><b>'+esc(x.company)+'</b> · '+esc(x.state)+(x.portal?' · portal '+esc(x.portal):'')+'<br><small>'+(x.page?'<a href="'+esc(x.page)+'" target=_blank rel=noopener>supplier page ↗</a> · ':'')+esc(x.steps.slice(0,3).join(' · ')||x.note)+'</small></div></div>').join('')
h+=r.partners.map(x=>'<div class=line><div><b>'+esc(x.company)+'</b> · '+esc(x.stage)+(x.program?' · '+esc(x.program):'')+'<br><small>'+(x.page?'<a href="'+esc(x.page)+'" target=_blank rel=noopener>partner page ↗</a> · ':'')+esc((x.requirements||[]).slice(0,2).join(' · ')||x.notes||'')+'</small></div><div><button onclick="p5(\'enterprise\',\'proposal\',{domain:\''+esc(x.domain)+'\'})">Draft partnership proposal (18)</button></div></div>').join('')
h+=r.docs.length?'<h3>Partnership proposals (drafts · terms are yours to decide)</h3>'+r.docs.map(x=>'<div class=line><div><b>'+esc(x.company)+'</b> v'+x.version+' · '+esc(x.engine)+'<br><small>'+(x.files.pdf?esc(x.files.pdf):'')+'</small></div><button onclick="p5(\'enterprise\',\'export\',{id:'+x.id+'})">Export DOCX + PDF</button></div>').join(''):''
return h+'</section>'}

let CHIEF,CHIEFLAST=null,CHIEFPENDING=false,CHIEFERROR=""
// ---------- Phase 6: Agent 19 Chief AI Manager ----------
function chiefPanel(r){if(!r)return '';const error=r.error;r={chat:[],daily:[],controls:{},...r}
let h='<section class=deep><small>AGENT 19 · CHIEF AI OFFICER · live status and commands</small><h2>Ask the agents</h2>'
+'<form id=chief19 class=line><input name=q style="flex:1" placeholder="Ask about a lead, a draft or an SEO audit" autocomplete=off><button class=blue type=submit '+(CHIEFPENDING?"disabled":"")+'>Ask</button></form><p role=status>'+esc(CHIEFPENDING?"Waiting for the Chief…":CHIEFERROR||error||"")+'</p>'
if(CHIEFLAST){h+='<div class=line><div><small><b>'+esc(CHIEFLAST.q)+'</b> · '+esc(CHIEFLAST.intent)+' ('+esc(CHIEFLAST.how)+')</small><pre style="white-space:pre-wrap">'+esc(CHIEFLAST.answer)+'</pre>'
+(CHIEFLAST.action&&CHIEFLAST.action.control?'<button class=blue onclick="chiefControl()">Confirm: '+esc(CHIEFLAST.action.label||CHIEFLAST.action.control)+'</button>':'')+(CHIEFLAST.action?.route==='marketing'?'<a href="#/marketing?company='+Number(CHIEFLAST.action.company)+'&preview='+Number(CHIEFLAST.action.preview)+'">Open draft preview</a>':'')+(CHIEFLAST.action?.route==='commands'?'<button onclick="go(\'commands\')">Review work order</button>':'')+'</div></div>'}
h+='<details><summary><b>Earlier questions · '+r.chat.length+'</b></summary>'+r.chat.map(x=>'<div class=line><small>'+dt(x.ts)+' · <b>'+esc(x.question)+'</b> · '+esc(x.intent)+'<br>'+esc(x.answer.slice(0,300))+'</small></div>').join('')+'</details>'
const requests=r.work_requests||[], feeds=r.study_feeds||[], notes=r.study_notes||[]
h+='<details><summary><b>Work requests · '+requests.length+'</b></summary>'
 +(requests.length?'<ul>'+requests.map(x=>'<li>'+esc(x.agent)+' '+esc(x.name)+' · '+esc(x.status)+(x.status==='Owner input needed'?' <button class=chief-ack data-agent="'+esc(x.agent)+'">Acknowledge</button>':'')+'</li>').join('')+'</ul>':'<p>No idle agents are asking for work.</p>')+'</details>'
h+='<details><summary><b>Idle-agent study · '+notes.length+' recent notes</b></summary>'
 +'<p>Choose a public RSS or Atom feed for an agent. Leave the URL blank to remove its feed.</p>'
 +'<form id=chiefStudy class=line><select name=agent aria-label=Agent>'+((AG?.agents)||[]).map(x=>'<option value="'+esc(x.id)+'">'+esc(x.id)+' '+esc(x.name)+'</option>').join('')+'</select>'
 +'<input name=url type=url placeholder="https://example.com/feed.xml" aria-label="Study feed URL"><button>Save feed</button></form>'
 +(feeds.length?'<ul>'+feeds.map(x=>'<li>'+esc(x.agent)+' · '+esc(x.url)+'</li>').join('')+'</ul>':'')
 +(notes.length?'<ul>'+notes.map(x=>'<li>'+esc(x.agent)+' · '+esc(x.note)+' <a href="'+esc(x.url)+'" target=_blank rel="noopener noreferrer">Source</a></li>').join('')+'</ul>':'')+'</details>'
setTimeout(()=>{for(const button of document.querySelectorAll('.chief-ack'))button.onclick=async()=>{
  try{
    await api('chief',{sub:'acknowledge_work_request',agent:button.dataset.agent})
    CHIEF=await api('chief',{sub:'status'})
    render()
  }catch(error){toast(error.message)}
}})
setTimeout(()=>{const f=$('#chiefStudy');if(f)f.onsubmit=async event=>{
  event.preventDefault()
  try{
    await api('chief',{sub:'study_feed',...Object.fromEntries(new FormData(f))})
    CHIEF=await api('chief',{sub:'status'})
    toast('Study feed saved')
    render()
  }catch(error){toast(error.message)}
}})
h+='<details><summary><b>Daily summaries · '+r.daily.length+'</b></summary>'+r.daily.map(x=>'<div class=line><small><b>'+esc(x.day)+'</b><pre style="white-space:pre-wrap">'+esc(x.text)+'</pre></small></div>').join('')+'</details>'
h+='<p><small>Controls I can run after your click: '+Object.values(r.controls).map(esc).join(' · ')+'. Sending, autonomous mode, approvals and submissions stay with you.</small></p>'
return h+'</section>'}
document.addEventListener('submit',async event=>{
  const form=event.target
  if(form.id!=='chief19')return
  event.preventDefault()
  if(CHIEFPENDING)return
  const q=String(new FormData(form).get('q')||'').trim()
  if(!q)return
  CHIEFPENDING=true
  CHIEFERROR=''
  render(true)
  try{
    const result=await api('chief',{sub:'ask',q},{timeout:18000})
    CHIEFLAST={q,...result}
  }catch(error){
    CHIEFERROR=error.message
  }finally{
    CHIEFPENDING=false
    render(true)
    if(CHIEFERROR){
      const input=document.querySelector('#chief19 input')
      if(input)input.value=q
    }
  }
})
async function chiefControl(){const a=CHIEFLAST.action;if(!confirm((a.label||a.control)+'?'))return;try{const r=await api('chief',{sub:'control',control:a.control,agent:a.agent||'',question:a.question,confirm:true});CHIEFLAST.answer+='\n\nDone: '+r.label;CHIEFLAST.action=null;await refresh()}catch(e){alert(e.message)}}
async function agentManage(id){
  try{
    const x=await api('agents',{sub:'manage',agent:id})
    const a=x.agent
    const role=name=>esc(name)
    const options=AG.agents.map(row=>'<option value="'+esc(row.id)+'" '+(row.id===id?'selected':'')+'>'+esc(row.id+' '+row.name)+'</option>').join('')
    const modelOptions=(x.installed_models||[]).map(name=>'<option '+(name===x.assignment_model?'selected':'')+'>'+esc(name)+'</option>').join('')
    const workflow=+id<=4?'<a href="#/pipeline">Open lead discovery</a>':+id===5||+id===11?'<a href="#/proposals">Open proposals</a>':+id===12?'<a href="#/reports">Open reports</a>':''
    const lead=+id===19?'Owner':+id===25?'Chief AI Manager (19)':+id>=20&&+id!==24?'Marketing Chief Manager (25)':'Chief AI Manager (19)'
    modal.innerHTML='<div class=row><h2>'+esc(a.id+' · '+a.name)+'</h2><button type=button onclick="modal.close()">Close</button></div>'+
      '<p><b>Assigned model</b> '+esc(a.model)+' · <b>Status</b> '+esc(a.status)+'</p><p>'+esc(a.location)+'</p><p><b>Reports to</b> '+esc(lead)+' · '+a.done+' completed · '+a.failed+' failed'+(a.done?' · '+Number(a.seconds).toFixed(1)+' s average':'')+'</p>'+ 
      (a.last_error?'<p><b>Latest error</b> '+esc(a.last_error)+' · Inspect the execution history before retrying.</p>':'')+
      '<p>Assignments produce internal results through the local model. Built-in workflows use their existing integrations and approval controls.</p><p>'+workflow+'</p>'+ 
      '<form id=agentAssignment><label>Task brief<textarea name=brief required maxlength=5000 rows=4></textarea></label>'+
      '<label><input type=checkbox name=research_public checked> Search this agent’s public research feed when no URLs are supplied</label><label>Public source URLs (up to three)<textarea name=sources rows=2 placeholder="https://example.com/report"></textarea></label>'+
      '<label>Priority<select name=priority><option value=0>Normal</option><option value=1>High</option><option value=2>Urgent</option></select></label>'+
      '<label>Deadline<input name=deadline type=datetime-local></label><button class=blue>Assign task</button></form>'+
      '<form id=agentInstructions><label>Standing instructions for assigned work<textarea name=instructions maxlength=3000 rows=3>'+esc(x.instructions)+'</textarea></label><label>Model for assigned work<select name=model><option value="">Use assigned model</option>'+modelOptions+'</select></label><button>Save instructions and model</button></form>'+
      '<h3>Public-source memory</h3><div id=agentPublicMemory></div><h3>Assignments</h3><div id=agentWork></div><h3>Execution history</h3><div id=agentHistoryRows></div>'
    if(!modal.open)modal.showModal()
    const closeOnNavigation=()=>{if(modal.open)modal.close()}
    window.addEventListener('hashchange',closeOnNavigation,{once:true})
    modal.addEventListener('close',()=>window.removeEventListener('hashchange',closeOnNavigation),{once:true})
    const form=$('#agentAssignment')
    const work=$('#agentWork')
    const history=$('#agentHistoryRows')
    function renderDetails(data){
      work.innerHTML=data.assignments.map(j=>{
        const controls={Queued:['pause','cancel','reassign','reprioritize'],Running:['pause','cancel','reassign'],Paused:['resume','cancel','reassign','reprioritize'],Failed:['resume','reassign']}[j.state]||[]
        const date=j.deadline?new Date(j.deadline*1000-new Date(j.deadline*1000).getTimezoneOffset()*60000).toISOString().slice(0,16):''
        const select=controls.includes('reassign')?'<label>Reassign to <select name=target>'+options+'</select></label>':''
        const priority=controls.includes('reprioritize')?'<label>Priority <select name=priority>'+['Normal','High','Urgent'].map((label,n)=>'<option value='+n+' '+(n===j.priority?'selected':'')+'>'+role(label)+'</option>').join('')+'</select></label>':''
        return '<section data-task="'+j.id+'"><b>#'+j.id+' · '+esc(j.state)+'</b> · '+esc(['Normal','High','Urgent'][j.priority])+
          (j.deadline?' · Due '+esc(dt(j.deadline)):'')+'<p>'+esc(j.brief)+'</p>'+
          (j.error?'<p><b>Task error</b> '+esc(j.error)+' · Revise the brief or reassign before retrying.</p>':'')+
          (j.result?'<pre style="white-space:pre-wrap">'+esc(j.result)+'</pre>':'')+
          (controls.length?'<div class=line>'+select+priority+'<label>Deadline <input name=deadline type=datetime-local value="'+date+'"></label>'+
          controls.map(control=>'<button data-command="'+control+'">'+({reprioritize:'Update priority or deadline',cancel:'Stop'}[control]||human(control))+'</button>').join('')+'</div>':'')+'</section>'
      }).join('')||'<p>No owner assignments yet.</p>'
      $('#agentPublicMemory').innerHTML=(data.memory||[]).map(row=>'<p><b>'+esc(row.url)+'</b> · '+esc(dt(row.checked))+'<br>'+esc(row.excerpt)+'</p>').join('')||'<p>Read a public source in an assignment to start this agent’s evidence memory.</p>'
      history.innerHTML=data.history.map(j=>'<p><b>'+esc(j.kind)+'</b> · '+esc(j.state)+' · '+esc(dt(j.started))+
        ' · '+esc(j.source)+' → '+esc(j.target)+'<br>'+esc(j.result)+'</p>').join('')||'<p>No execution history recorded.</p>'
    }
    async function read(){const data=await api('agents',{sub:'manage',agent:id});if(work.isConnected)renderDetails(data)}
    function epoch(value){return value?Math.floor(new Date(value).getTime()/1000):0}
    function showError(error){toast(error.message)}
    form.onsubmit=async event=>{
      event.preventDefault()
      const data=Object.fromEntries(new FormData(form))
      try{
        await api('agents',{sub:'assign',agent:id,...data,research_public:data.research_public==='on',deadline:epoch(data.deadline)})
        form.reset()
        await read()
      }catch(error){showError(error)}
    }
    $('#agentInstructions').onsubmit=async event=>{
      event.preventDefault()
      try{
        const settings=Object.fromEntries(new FormData(event.currentTarget))
        await api('agents',{sub:'instructions',agent:id,...settings})
        toast('Instructions saved')
      }catch(error){showError(error)}
    }
    work.onclick=async event=>{
      const button=event.target.closest('[data-command]')
      if(!button)return
      const section=button.closest('[data-task]')
      const field=name=>section.querySelector('[name='+name+']')?.value
      const control=button.dataset.command
      const params={sub:'assignment_control',agent:id,id:+section.dataset.task,control}
      if(control==='reassign')params.target=field('target')
      if(['resume','reprioritize','reassign'].includes(control))params.deadline=epoch(field('deadline'))
      if(control==='reprioritize')params.priority=+field('priority')
      try{await api('agents',params);await read()}catch(error){showError(error)}
    }
    renderDetails(x)
    async function refreshAgentWork(){
      if(!work.isConnected||!modal.open)return
      try{if(!work.contains(document.activeElement))await read()}catch(error){showError(error)}
      if(work.isConnected&&modal.open)setTimeout(refreshAgentWork,4000)
    }
    setTimeout(refreshAgentWork,4000)
  }catch(error){toast(error.message)}
}

