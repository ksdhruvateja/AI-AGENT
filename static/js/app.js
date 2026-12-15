// OmniDesk dashboard shell (redesign 12 Dec 2026). Routing, refresh loop, new pages, lead drawer.
// Legacy page code (legacy.js) still renders the Agents, Research, Reply desk, Outreach, Meetings, Proposals,
// Procurement, Partners, Settings, health and log views inside this layout, so every existing function keeps working.
const I={ // stroke icons (24x24)
 home:'<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/>',users:'<circle cx=9 cy=8 r=3.5 /><path d="M2.5 20c.8-3.6 3.4-5.5 6.5-5.5s5.7 1.9 6.5 5.5"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18.5 14.8c1.6.8 2.6 2.6 3 5.2"/>',
 funnel:'<path d="M3 4h18l-7 8v6l-4 2v-8z"/>',send:'<path d="m22 2-11 11"/><path d="M22 2 15 22l-4-9-9-4z"/>',inbox:'<path d="M3 13h5l1.5 3h5L16 13h5"/><path d="M5 5h14l2 8v6H3v-6z"/>',
 cal:'<rect x=3 y=5 width=18 height=16 rx=3 /><path d="M3 10h18M8 3v4M16 3v4"/>',doc:'<path d="M6 3h8l5 5v13H6z"/><path d="M14 3v5h5M9 13h6M9 17h6"/>',gov:'<path d="M3 21h18M5 21V10M19 21V10M9 21V10M15 21V10M2 10 12 4l10 6z"/>',
 hands:'<path d="m11 17 2 2a1.4 1.4 0 0 0 2-2"/><path d="m14 14 2.5 2.5a1.4 1.4 0 0 0 2-2l-3.9-3.9a3 3 0 0 0-4.2 0l-.9.9a1.4 1.4 0 0 1-2-2l2.8-2.8a5.4 5.4 0 0 1 7.3-.3l.5.4"/><path d="m21 3 1 11h-2M3 3 2 14l6.5 6.5a1.4 1.4 0 0 0 2-2M3 4h8"/>',
 cmd:'<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9h8M8 12h5"/>',bot:'<rect x=4 y=8 width=16 height=12 rx=3 /><path d="M12 8V4M9 14h.01M15 14h.01M2 13v3M22 13v3"/>',chart:'<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',plug:'<path d="M9 2v5M15 2v5M6 7h12v4a6 6 0 0 1-12 0zM12 17v5"/>',
 gear:'<circle cx=12 cy=12 r=3 /><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-2.8 1.2V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-2.8-1.2l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1A1.7 1.7 0 0 0 3.3 15H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.2-2.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1A1.7 1.7 0 0 0 9 4.3V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 2.8 1.2l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0 1.2 2.8H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
 mail:'<rect x=3 y=5 width=18 height=14 rx=3 /><path d="m3 7 9 6 9-6"/>',star:'<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',chat:'<path d="M21 12a8 8 0 0 1-11.6 7.1L3 21l1.9-6.4A8 8 0 1 1 21 12z"/>',
 x:'<path d="M18 6 6 18M6 6l12 12"/>',db:'<ellipse cx=12 cy=5 rx=8 ry=3 /><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',globe:'<circle cx=12 cy=12 r=9 /><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
 shield:'<path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z"/><path d="m9 12 2 2 4-4"/>',cpu:'<rect x=6 y=6 width=12 height=12 rx=2 /><path d="M9 2v4M15 2v4M9 18v4M15 18v4M2 9h4M2 15h4M18 9h4M18 15h4"/>',
 box:'<path d="m21 8-9-5-9 5 9 5z"/><path d="M3 8v8l9 5 9-5V8M12 13v8"/>',link:'<path d="M10 14a5 5 0 0 0 7 0l3-3a5 5 0 0 0-7-7l-1 1"/><path d="M14 10a5 5 0 0 0-7 0l-3 3a5 5 0 0 0 7 7l1-1"/>'}
const ico=(k,cls='')=>`<svg class="${cls}" viewBox="0 0 24 24" fill=none stroke-width=1.9 stroke-linecap=round stroke-linejoin=round>${I[k]||''}</svg>`
const ROUTES=[['home','Home','home'],['office','Omni Office','users'],['overview','Overview','home'],['rotation','Rotation','cal'],['leads','Leads','users'],['pipeline','Pipeline','funnel'],['outreach','Outreach queue','send'],['replies','Replies','inbox'],['meetings','Meetings','cal'],
 ['proposals','Proposals','doc'],['procurement','Procurement','gov'],['partners','Partners','hands'],['marketing','Marketing','star'],['computer','Computer Control','globe'],['agents','Agents','bot'],['commands','Commands','cmd'],['messages','Messages','chat'],['reports','Reports','chart'],['connections','Connections','plug'],['settings','Settings','gear']]
const LEGACY_ROUTE={0:'overview',1:'leads',2:'leads',3:'outreach',4:'replies',5:'settings',6:'settings',7:'settings',8:'replies',9:'pipeline',10:'agents'}
const LEGACY_TAB={4:'inbox',5:'log',6:'health',7:'settings',8:'desk',9:'research'}
let R=(location.hash.match(/^#\/(\w+)/)||[])[1]||'home',TAB={},OV=null,LEADS=null,OVL=null,CONN=null,REP=null,DRAWER=null,DKEY='',again=false
let LQ={q:'',stage:'',state:'',industry:'',reply:'',sort:'last',dir:'desc',page:1,size:10},LQO={sort:'last',dir:'desc',page:1,size:8,q:'',stage:'',state:'',industry:'',reply:''}
let REPRANGE=30,REPPERIOD='daily',GVAL='',RANGE=+(localStorage.getItem('omniRange')||30)
let CU=null,CUPREVIEW=false,CUCOMP=0
if(!ROUTES.some(r=>r[0]===R))R='home'

// ---------- navigation ----------
function go(r,tab){if(typeof r==='number'){tab=LEGACY_TAB[r];r=LEGACY_ROUTE[r]||'overview'}
  if(tab)TAB[r]=tab;menu(false);if(location.hash!=='#/'+r)location.hash='#/'+r;else{R=r;render(true);refresh(true)};window.scrollTo(0,0)}
window.addEventListener('hashchange',()=>{const r=(location.hash.match(/^#\/(\w+)/)||[])[1]||'home';if(r&&ROUTES.some(x=>x[0]===r)){menu(false);R=r;window.scrollTo(0,0);render(true);refresh(true)}})
function menu(on){
  $('.topbar .menu').setAttribute('aria-expanded',String(on))
  $('#side').classList.toggle('open',on)
  $('#scrim').classList.toggle('on',on)
  $('#side').inert=!on&&matchMedia('(max-width:900px)').matches
  $('.main').inert=on
  if(on)$('#sidenav [aria-current=page]')?.focus()
  else if($('#side').inert && $('#side').contains(document.activeElement))$('.topbar .menu').focus()
}
const mobileNavigation=matchMedia('(max-width:900px)')
mobileNavigation.addEventListener('change',()=>menu(false))
menu(false)
function tabBar(route,items){const cur=TAB[route]||items[0][0];return '<div class="seg tabs">'+items.map(([k,n])=>`<button class="${k===cur?'on':''}" onclick="TAB['${route}']='${k}';render(true);refresh(true)">${n}</button>`).join('')+'</div>'}
const curTab=(route,def)=>TAB[route]||def

// ---------- data ----------
async function refresh(force){
  if(busy){again=true;return}busy=true
  try{
    S=await api('state')
    OV=await api('ui',{sub:'overview',range:RANGE})
    if(R==='home'){
      const company=HOMECO,range=HOMERANGE
      const dashboard=await api('ui',{sub:'home',company,range})
      if(company===HOMECO && range===HOMERANGE){
        HOMED=dashboard
        navigationSnapshot={companies:dashboard.companies,working:dashboard.working,time:Date.now()}
      }
    }
    if(R!=='home' && (!navigationSnapshot || Date.now()-navigationSnapshot.time>=30000)){
      loadNavigation().then(()=>dashboardNav(R)).catch(()=>{})
    }
    if(R==='office') await Office.load()
    if(R==='rotation')rotationData=await api('rotation')
    if(R==='overview')OVL=await api('ui',{sub:'leads',...LQO})
    if(R==='leads')LEADS=await api('ui',{sub:'leads',...LQ})
    if(R==='commands')CMDS=await api('commands',{sub:'list'})
    if(R==='messages')await msgLoad()
    if(R==='computer')CU=await api('computer',{sub:'dashboard',preview:CUPREVIEW})
    if(R==='marketing'||R==='settings'&&['companies','logins'].includes(curTab('settings','settings')))await mkLoad()
    if(R==='settings'&&curTab('settings','settings')==='logins')await vLoad()
    if(R==='settings'&&curTab('settings','settings')==='voices')await vcLoad()
    if(R==='connections')CONN=await api('ui',{sub:'connections'})
    if(R==='reports'){REP=await api('ui',{sub:'reports'});ANA=await api('analytics',{}).catch(e=>({error:e.message}))}
    if(R==='pipeline'&&curTab('pipeline','stages')==='research')radar=await api('radar')
    if(R==='outreach')OUT=await api('outreach',{sub:'status'}).catch(e=>({error:e.message}))
    if(R==='meetings')REL=await api('relations',{sub:'status'}).catch(e=>({error:e.message}))
    if(R==='proposals')SOL=await api('solutions',{sub:'status'}).catch(e=>({error:e.message}))
    if(R==='procurement')PROC=await api('procurement',{sub:'status'}).catch(e=>({error:e.message}))
    if(R==='partners')ENT=await api('enterprise',{sub:'status'}).catch(e=>({error:e.message}))
    if(R==='agents'){
      const [agentsResult,chiefResult]=await Promise.allSettled([
        api('agents',{sub:'dashboard'},{timeout:8000}),api('chief',{sub:'status'},{timeout:8000})
      ])
      if(agentsResult.status==='fulfilled'){AG=agentsResult.value;AGERROR=''}
      else AGERROR='Agent status is temporarily unavailable: '+agentsResult.reason.message
      if(chiefResult.status==='fulfilled')CHIEF=chiefResult.value
      else if(!CHIEF)CHIEF={error:chiefResult.reason.message}
    }
    if(R==='replies'&&curTab('replies','desk')==='inbox')S.replies=await api('replies')
    if(DKEY&&!typingIn($('#drawer')))await loadDrawer(DKEY,true)
    render(force)
  }catch(e){$('#alert').textContent='Live updates offline • '+e.message+' • check the server window.'}
  finally{busy=false;if(again){again=false;setTimeout(()=>refresh(true),0)}}
}
setInterval(()=>{if(!document.hidden)refresh()},5000)

// ---------- render ----------
function typingIn(el){const a=document.activeElement;return !!(a&&el&&el.contains(a)&&/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)&&a.type!=='checkbox'&&a.type!=='radio')}
function render(force){
  if(!S||!OV)return
  shell()
  if(!force&&R==='messages'&&document.activeElement?.id==='chatDraft'){
    updateTranscript()
    return
  }
  if(!force&&(typingIn($('#view'))||document.querySelector('#view form:focus-within')))return   // never clobber typing
  const a=document.activeElement,aid=a&&a.id&&$('#view').contains(a)?a.id:'',sel=aid&&a.selectionStart!=null?[a.selectionStart,a.selectionEnd]:null
  const keep=[...document.querySelectorAll('#view details[open]')].map(d=>d.querySelector('summary')?.innerText.split('·')[0])
  const legacy=PAGES[R]()
  if(legacy!==false&&legacy!=null){$('#view').innerHTML=legacy.html;if(legacy.page!=null){page=legacy.page;legacyRender()}}
  if(R==='home'){
    const labels=[...document.querySelectorAll('.hm-table th')].map(h=>h.textContent)
    document.querySelectorAll('.hm-table tbody tr').forEach(row=>{
      Array.from(row.cells).forEach((cell,i)=>cell.dataset.label=labels[i])
      if(row.onclick){
        row.tabIndex=0
        row.onkeydown=e=>{if(e.key==='Enter')row.click()}
      }
    })
  }
  document.querySelectorAll('.leadRecords').forEach(list=>{
    const headers=Array.from(list.querySelectorAll('th'),th=>th.firstChild.textContent)
    list.querySelectorAll('tbody tr').forEach(row=>{
      row.tabIndex=0
      row.onkeydown=e=>{if(e.key==='Enter')row.click()}
      Array.from(row.cells).forEach((cell,i)=>cell.dataset.field=headers[i])
    })
  })
  if(typeof Office!=='undefined'&&document.getElementById('office'))Office.mount()
  arrangeWorkspace($('#view'),R)
  document.querySelectorAll('#view details').forEach(d=>{if(keep.includes(d.querySelector('summary')?.innerText.split('·')[0]))d.open=true})
  const current=$('#sidenav [aria-current=page]')
  const title=current?.firstChild.textContent||ROUTES.find(r=>r[0]===R)[1]
  $('#title').textContent=title
  document.title=title+' · OmniDesk'
  $('#live').textContent='Live · '+new Date().toLocaleTimeString([], {hour:'numeric',minute:'2-digit',second:'2-digit'})
  if(aid){const b=document.getElementById(aid);if(b){b.focus();if(sel&&b.setSelectionRange)try{b.setSelectionRange(...sel)}catch(e){}}}
}
function shell(){
  document.body.dataset.screen=R
  const st=OV.status
  dashboardNav(R)
  $('#sdot').className='sdot '+(st.mailHeld||st.agentsPaused?'err':st.sending?'on':'off');$('#sdot').title='Sending '+(st.sending?'on':'off')+(st.agentsPaused?' · agents paused':'')
  if($('#range').value!=String(RANGE))$('#range').value=String(RANGE)
  $('#statuscard').innerHTML=`<div class=st><span class=lbl>Sending</span><button class="pill ${st.sending?'on':'off'}" onclick="toggleMail()" title="Sending is ${st.sending?'on':'off'}">${st.sending?'ON':'OFF'}</button></div>`
   +`<div class=st><span class=lbl>Discovery</span><button class="pill ${st.discovery?'on':'off'}" onclick="toggleDiscovery()" title="Discovery is ${st.discovery?'on':'off'}">${st.discovery?'ON':'OFF'}</button></div>`
   +`<div class=st><span class=lbl>Autonomous</span><button class="pill ${st.autonomous?'warn':'off'}" onclick="go('outreach')" title="Autonomous outreach: change it on the Outreach page">${st.autonomous?'ON':'OFF'}</button></div>`
   +(st.mailHeld?'<div class=st><span class=lbl>Mail hold</span><span class="pill err">HELD</span></div>':'')+(st.agentsPaused?'<div class=st><span class=lbl>Agents</span><span class="pill err">PAUSED</span></div>':'')
   +`<button class=estop onclick="emergency()" title="Emergency stop">Emergency stop</button>`
   +`<button class=stopapp onclick="stopApp()" title="Stop OmniDesk cleanly">Stop OmniDesk</button>`
  $('#ownername').textContent=st.owner;$('#ownerav').textContent=st.owner.split(/\s+/).map(w=>w[0]).join('').slice(0,2).toUpperCase()
  const n=OV.alerts.length;$('#belldot').hidden=!n;$('#belldot').textContent=n>9?'9+':n
  const age=Date.now()/1000-S.beat,O=S.ollama
  $('#alert').innerHTML=(O&&!O.online?`<div class=offline><div><b>Ollama offline since ${hm(O.since)}</b><small>Agents that write, score or review are waiting. ${O.attempts?`Automatic start attempts: ${O.attempts}${O.lastResult?' · last: '+esc(O.lastResult):''}`:'OmniDesk starts it automatically after 60 seconds.'}</small></div><button class=btn onclick="startOllama(this)">Start Ollama</button></div>`:'')
   +(age>90?'<div>Worker heartbeat stale. Check the server and Gmail before restarting.</div>':'')
  if(!$('#bellmenu').hidden)bellMenu()
}
function statusMenu(){const m=$('#statusmenu');m.hidden=!m.hidden}
document.addEventListener('click',e=>{const m=$('#statusmenu');if(m&&!m.hidden&&!m.contains(e.target)&&!$('#ownerav').contains(e.target))m.hidden=true})
function setRange(v){RANGE=v;localStorage.setItem('omniRange',v);refresh(true)}
function bell(){const m=$('#bellmenu');m.hidden=!m.hidden;if(!m.hidden)bellMenu()}
function bellMenu(){const c=OV.action.counts
  $('#bellmenu').innerHTML='<div class=cardhead><h2>Alerts · last 24 hours</h2><button onclick="bell()">Close</button></div>'
   +(c.approvals+c.escalations+c.meetings+c.failed?`<div class=it><b>Needs your action:</b> ${c.approvals} drafts · ${c.escalations} escalations · ${c.meetings} meetings to confirm · ${c.failed} failed tasks</div>`:'')
   +(OV.alerts.map(a=>`<div class=it><small>${dt(a.ts)}</small><br>${esc(a.msg)}</div>`).join('')||'<div class=empty><b>No alerts</b>Nothing needed your attention in the last 24 hours.</div>')}
document.addEventListener('click',e=>{const m=$('#bellmenu');if(!m.hidden&&!m.contains(e.target)&&!$('#bell').contains(e.target))m.hidden=true})
let gTimer;$('#gsearch').addEventListener('input',e=>{clearTimeout(gTimer);gTimer=setTimeout(()=>{LQ.q=e.target.value.trim();LQ.page=1;if(R!=='leads')go('leads');else refresh(true)},250)})

// ---------- controls ----------
let PROOF=null
function proofCard(){if(PROOF===null){PROOF='';api('ui',{sub:'proof'}).then(r=>{PROOF=r.text;render(true)}).catch(()=>{})}
  return card('Verified proof statement',`<p class=muted>One sentence about Omni Pro that you have verified, for example a real client count. It is added after the services line in every new email. Leave it empty for no proof line.</p>
   <textarea id=prooftext rows=2 maxlength=240 placeholder="Empty: emails carry no proof line">${esc(PROOF)}</textarea><div class=btnrow><button class=btn onclick="saveProof()">Save</button></div>`)}
async function saveProof(){try{const r=await api('ui',{sub:'proof',text:$('#prooftext').value});PROOF=r.text;toast(PROOF?'Proof statement saved':'Proof line removed')}catch(e){alert(e.message)}}
function hm(ts){return ts?new Date(ts*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'—'}
async function startOllama(b){b.disabled=true;b.textContent='Starting…'
  try{const r=await api('ollama',{sub:'start'});toast(r.message||'Starting Ollama · this takes up to 20 seconds')}catch(e){alert(e.message)}finally{setTimeout(()=>refresh(true),3000)}}
async function stopApp(){if(!confirm('Stop OmniDesk now? Any email being sent finishes first. Automatic restart pauses until you start it again with the Omni Office desktop shortcut.'))return
  try{await api('shutdown',{});document.body.innerHTML='<div class=stopped><h1>OmniDesk stopped cleanly</h1><p>Automatic restart is paused. Start it again with the Omni Office shortcut on your desktop.</p></div>'}catch(e){alert(e.message)}}
async function toggleDiscovery(){const on=!OV.status.discovery;if(!confirm((on?'Turn discovery ON? Agents 01-04 start finding and researching companies again.':'Turn discovery OFF? No new companies are searched or researched until you turn it back on.')))return
  try{await api('campaign',{mode:'d10',sub:'toggle',on});toast('Discovery '+(on?'on':'off'));refresh(true)}catch(e){alert(e.message)}}
async function emergency(){if(!confirm('EMERGENCY STOP\n\nAll agents pause, outgoing mail is held and sending is switched off. Running steps finish, nothing new starts.\n\nStop everything now?'))return
  try{await api('agents',{sub:'emergency'});toast('Emergency stop: everything paused');refresh(true)}catch(e){alert(e.message)}}

// ---------- owner commands (13 Dec) ----------
let CMDS=null,LASTCMD={text:'',scope:'team'}
function cmdBox(scope,ph){return `<form class=cmdbox onsubmit="cmdSend(event,'${scope}')"><span class=cmdico>${ico('cmd')}</span><input name=t maxlength=600 placeholder="${esc(ph)}" autocomplete=off aria-label="${esc(ph)}"><button class=btn>Preview</button></form>`}
async function cmdSend(e,scope){e.preventDefault();const f=e.target,t=f.t.value.trim();if(!t)return;const b=f.querySelector('button');b.disabled=true;b.textContent='Reading…'
  try{const r=await api('commands',{sub:'preview',text:t,scope});LASTCMD={text:t,scope};f.t.value='';cmdShow(r)}catch(x){toast(x.message)}finally{b.disabled=false;b.textContent='Preview'}}
function cmdCard(){let el=document.getElementById('cmdcard');if(!el){el=document.createElement('div');el.id='cmdcard';el.className='cmdcard';document.body.appendChild(el)};return el}
function cmdClose(){const el=document.getElementById('cmdcard');if(el)el.hidden=true}
function cmdShow(r){const el=cmdCard();el.hidden=false
  const ok=r.status==='Preview',ans=r.status==='Answered'
  el.innerHTML=`<div class=cmdbox2 role=dialog aria-label="Command preview"><header><div><small>Command #${r.id} · ${esc(r.status)}</small><h2>${ans?'Agent 19 answers':ok?"I'll do this:":'I can\'t do this'}</h2></div><button class=iconbtn onclick="cmdClose()" aria-label="Close">×</button></header>
   ${ans?`<p class=cmdans>${esc(r.answer||'')}</p>`:'<ul class=cmdlines>'+r.lines.map(l=>`<li class="${l.startsWith('Not allowed')?'no':''}">${esc(l)}</li>`).join('')+'</ul>'}
   ${r.agents&&r.agents.length&&!ans?`<p class=muted>Agents: ${r.agents.map(esc).join(', ')}</p>`:''}
   ${r.conflicts&&r.conflicts.length?`<div class=cmdconf><b>This conflicts with an earlier command:</b>${r.conflicts.map(c=>`<p>#${c.id} “${esc(c.text)}” · ${esc(c.why)}</p>`).join('')}<p>Which one wins?</p></div>`:''}
   ${r.needsSecond?'<label class=cmd2><input type=checkbox id=cmd2> Yes, raise the daily email quota. Warm-up, the domain checks and your approvals still apply.</label>':''}
   <div class=btnrow>${ok?(r.conflicts&&r.conflicts.length?`<button class=btn onclick="cmdConfirm(${r.id},'new')">New command wins · Confirm</button><button onclick="cmdConfirm(${r.id},'old')">Keep the earlier one</button>`:`<button class=btn onclick="cmdConfirm(${r.id})">Confirm</button>`)
     +`<button onclick="cmdEdit(${r.id})">Edit</button><button onclick="cmdAct(${r.id},'cancel');cmdClose()">Cancel</button>`:'<button onclick="cmdClose()">Close</button>'}</div></div>`
  el.dataset.text=''}
async function cmdConfirm(id,resolve){const two=document.getElementById('cmd2');if(two&&!two.checked){toast('Tick the box to confirm the higher quota');return}
  try{const r=await api('commands',{sub:'confirm',id,second:!!(two&&two.checked),resolve:resolve||''});cmdClose();toast(r.status==='Scheduled'?'Command scheduled':r.status==='Cancelled'?'Kept the earlier command':'Command confirmed · Agent 19 is handing out new orders');refresh(true)}catch(x){toast(x.message)}}
async function cmdEdit(id){await cmdAct(id,'cancel');cmdClose();const f=[...document.querySelectorAll('.cmdbox')].find(x=>x.getAttribute('onsubmit').includes("'"+LASTCMD.scope+"'"))||document.querySelector('.cmdbox');if(f){f.t.value=LASTCMD.text;f.t.focus()}}
async function cmdAct(id,sub){try{const r=await api('commands',{sub,id});if(sub!=='cancel')toast({undo:'Undone · previous settings restored',pause:'Command paused',resume:'Command resumed',complete:'Marked complete'}[sub]||'Done');if(r&&r.notes&&r.notes.length)toast(r.notes.join('; '));refresh(true)}catch(x){toast(x.message)}}
function cmdRow(c){const R=c.results,st=c.status,act=['Active','Paused','Scheduled'].includes(st)
  return `<div class="cmdrow st-${st.toLowerCase()}"><div class=cmdhead><span class="badge ${st==='Active'?'green':st==='Refused'||st==='Expired'?'red':st==='Paused'||st==='Scheduled'?'yellow':'grey'}">${esc(st)}</span><b>#${c.id}</b><span class=cmdtext>“${esc(c.text)}”</span><small>${dt(c.ts)}${c.scope!=='team'?' · to agent '+c.scope:''}${c.ends_at?' · until '+dt(c.ends_at):''}</small></div>
   <ul class=cmdlines>${c.lines.map(l=>`<li class="${l.startsWith('Not allowed')?'no':''}">${esc(l)}</li>`).join('')}</ul>
   ${c.note&&st==='Answered'?`<p class=cmdans>${esc(c.note)}</p>`:''}
   ${R?`<div class=cmdres>${R.progress!=null?`<div class=bar><i style="width:${Math.round(R.progress*100)}%"></i></div>`:''}<small>${esc(R.summary)}</small></div>`:''}
   ${c.influenced&&c.influenced.length?`<details><summary>Influenced (${c.influenced.length})</summary><ul>${c.influenced.map(x=>`<li>Agent ${esc(x.agent)} · ${esc(x.title)}</li>`).join('')}</ul></details>`:''}
   ${c.resolved?`<small class=muted>${esc(c.resolved)}</small>`:''}
   ${act?`<div class=btnrow>${st==='Active'?`<button onclick="cmdAct(${c.id},'pause')">Pause</button>`:st==='Paused'?`<button onclick="cmdAct(${c.id},'resume')">Resume</button>`:''}<button onclick="cmdAct(${c.id},'undo')">Undo</button>${st!=='Scheduled'?`<button onclick="cmdAct(${c.id},'complete')">Mark complete</button>`:''}</div>`:''}</div>`}

// ---------- shared pieces ----------
const card=(title,body,extra='',cls='')=>`<div class="card ${cls}"><div class=cardhead><h2>${title}</h2>${extra}</div>${body}</div>`
const emptyState=(t,s)=>`<div class=empty><b>${t}</b>${s||''}</div>`
const stageColor=s=>STAGE_COLORS[OV?OV.pipeline.findIndex(x=>x.stage===s):0]||C.p
const scoreColor=n=>n>=70?C.green:n>=55?C.p:n>=40?C.yellow:C.pink
const replyBadge=r=>`<span class="badge ${({'Interested':'green','Info':'teal','Not now':'yellow','Unsubscribe':'red','No reply yet':'grey','Not contacted':'grey'})[r]||''}">${esc(r)}</span>`
const since=t=>{if(!t)return '—';const s=Date.now()/1000-t;return s<90?'just now':s<3600?Math.round(s/60)+' min ago':s<86400?Math.round(s/3600)+' h ago':Math.round(s/86400)+' d ago'}
function deltaPill(k){if(!k.week&&!k.prev)return '<span class="delta flat">no change</span>';if(k.change==null)return '<span class="delta up">new this week</span>'
  return `<span class="delta ${k.change>0?'up':k.change<0?'down':'flat'}">${k.change>0?'▲':k.change<0?'▼':''} ${Math.abs(k.change)}%</span>`}
function leadTable(D,qs,name){
  if(!D)return '<div class=empty>Loading…</div>'
  const cols=[['company','Company'],['industry','Industry'],['city','City / state'],['score','Score'],['contact','Contact'],['stage','Stage'],['last','Last activity'],['reply','Reply']]
  const head=cols.map(([k,n])=>`<th class=sort onclick="sortBy('${name}','${k}')">${n}${qs.sort===k?'<span class=ar>'+(qs.dir==='asc'?'▲':'▼')+'</span>':''}</th>`).join('')
  const rows=D.rows.map(r=>`<tr onclick="openDrawer('${r.key}')"><td><span class=co>${esc(r.company)}</span><small>${esc(r.domain)}</small></td><td>${esc(r.industry)||'—'}</td><td>${esc([r.city,r.state].filter(Boolean).join(', '))||'<small>unknown</small>'}</td>`
   +`<td>${r.score==null?'<small>added by hand</small>':`<div class=scorebar><div class=bar><i style="width:${r.score}%;background:${scoreColor(r.score)}"></i></div><b>${r.score}</b></div>`}</td>`
   +`<td>${r.contact?esc(r.contact):'<small>none found</small>'}</td><td><span class=stagepill style="background:${stageColor(r.stage)}">${esc(r.stage)}</span></td><td>${since(r.last)}</td><td>${replyBadge(r.reply)}</td></tr>`).join('')
  return (D.total?`<div class="table leadRecords"><table><thead><tr>${head}</tr></thead><tbody>${rows}</tbody></table></div>`:emptyState('No leads match','Change the filters or wait for discovery to find companies.'))
   +`<div class=pager><small>${D.total?((D.page-1)*D.size+1)+'–'+Math.min(D.total,D.page*D.size)+' of '+nf(D.total):'0'} companies</small><div class=filters>`
   +`<button ${D.page<=1?'disabled':''} onclick="pageTo('${name}',${D.page-1})">‹ Prev</button><small>Page ${D.page} of ${D.pages}</small><button ${D.page>=D.pages?'disabled':''} onclick="pageTo('${name}',${D.page+1})">Next ›</button></div></div>`
}
function qsOf(name){return name==='ov'?LQO:LQ}
function sortBy(name,k){const q=qsOf(name);q.dir=q.sort===k&&q.dir==='desc'?'asc':'desc';q.sort=k;q.page=1;refresh(true)}
function pageTo(name,p){qsOf(name).page=p;refresh(true)}
function setFilter(name,k,v){const q=qsOf(name);q[k]=v;q.page=1;refresh(true)}
let fTimer;function filterText(name,v){clearTimeout(fTimer);fTimer=setTimeout(()=>setFilter(name,'q',v),300)}
function filterBar(D,name){const q=qsOf(name);if(!D)return ''
  const sel=(k,label,opts)=>`<select id="${name}-${k}" onchange="setFilter('${name}','${k}',this.value)"><option value="">${label}</option>${opts.map(o=>`<option ${q[k]===o?'selected':''}>${esc(o)}</option>`).join('')}</select>`
  return `<div class=filters><input id="${name}-q" placeholder="Filter…" value="${esc(q.q)}" oninput="filterText('${name}',this.value)">${sel('stage','All stages',D.stages)}${sel('state','All states',D.states)}${sel('industry','All industries',D.industries)}`
   +sel('reply','Any reply',['Interested','Info','Not now','Unsubscribe','No reply yet','Not contacted'])+(name==='leads'?`<select onchange="LQ.size=+this.value;LQ.page=1;refresh(true)">${[10,25,50,100].map(n=>`<option ${LQ.size===n?'selected':''} value=${n}>${n} per page</option>`).join('')}</select>`:'')
   +((q.q||q.stage||q.state||q.industry||q.reply)?`<button onclick="Object.assign(qsOf('${name}'),{q:'',stage:'',state:'',industry:'',reply:'',page:1});${name==='leads'?"$('#gsearch').value='';":''}refresh(true)">Clear</button>`:'')+'</div>'}
function pickStage(s){LQ={...LQ,stage:s,page:1,state:'',q:''};go('leads')}
function pickState(s){LQ={...LQ,state:s,page:1,stage:'',q:''};go('leads')}

// ---------- pages ----------
const PAGES={
home:homePage,
overview(){
  const pills=[C.orange,C.sage,C.lav,C.tan,C.mute]
  const k=OV.kpis.map((x,i)=>`<div class=kpi><div class=kl><span>${esc(x.label)}</span><i class=kpill style="background:${pills[i]}"></i></div><div class=num>${nf(x.total)}</div>`
    +`<small class=knote>${x.week?'+'+nf(x.week)+' new this week':'No change this week'}${x.prev?' · '+deltaPill(x):''}</small></div>`).join('')
  const A=OV.activity,sent=A.sent.reduce((a,b)=>a+b,0)
  const bars=barChart('act'+OV.range,A.days,A.sent,C.orange,210)
  const pipe=OV.pipeline.map((p,i)=>({label:p.stage,n:p.n,now:p.now,color:STAGE_COLORS[i]}))
  const opp=OV.opportunities.length?`<div class=table><table class=opps><thead><tr><th>Company</th><th>City</th><th>Score</th><th>Stage</th><th>Contact</th></tr></thead><tbody>`
    +OV.opportunities.map(o=>`<tr onclick="openDrawer('${o.key}')"><td><span class=co>${esc(o.company)}</span></td><td>${esc([o.city,o.state].filter(Boolean).join(', '))||'<small>unknown</small>'}</td><td><b class=score style="color:${scoreColor(o.score)}">${o.score}</b></td>`
    +`<td><span class=stagepill style="background:${stageColor(o.stage)}">${esc(o.stage)}</span></td><td>${o.contact?esc(o.contact):'<small>none found yet</small>'}</td></tr>`).join('')+'</tbody></table></div>'
    :emptyState('No opportunities yet','Leads that score 60 or more appear here, newest first.')
  const avc=[C.orange,C.sage,C.lav,C.tan,C.mute]
  const inbox=OV.replies.length?'<div class=inbox>'+OV.replies.map((m,i)=>`<div class=msg><div class=av2 style="background:${avc[i%5]}">${esc((m.company||'?').slice(0,2).toUpperCase())}</div><div class=body><b>${esc(m.company)}</b><small>${esc(m.subject)}</small><small>${esc(m.excerpt)}</small></div><div style="text-align:right">${replyBadge(m.intent)}<br><small>${since(m.ts)}</small><button style="margin-top:4px" onclick="${m.lid?`openDrawerLead(${m.lid})`:`go(8)`}">Open</button></div></div>`).join('')+'</div>'
    :emptyState('No replies yet','Replies appear here when a contacted company answers.')
  const act=OV.action,acts=act.items.length?'<div class=actions>'+act.items.map(x=>`<div class=it><span class=badge>${esc(x.kind)}</span><div><b>${esc(x.title)}</b></div>${actionButton(x)}</div>`).join('')+'</div>':emptyState('Nothing needs you right now','Drafts to approve, escalations, meetings to confirm and failed tasks appear here.')
  const states=Object.keys(OV.states).length?usMap(OV.states):emptyState('No locations yet','')
  const na=OV.action.counts.approvals
  const apr=`<a class=approvebar href="#/outreach"><em>${na?`<b>${nf(na)}</b> ${na===1?'email':'emails'} waiting for your approval`:'No emails waiting for your approval'}</em><span>Open approvals →</span></a>`
  return {html:`${cmdBox('team','Tell the team…')}${apr}<div class=kpis>${k}</div>
   <div class=g2>${card(`Outreach activity · last ${OV.range} days`,bars,`<small>${nf(sent)} emails sent</small>`)}${card('Pipeline breakdown',bubbles(pipe),'<small>companies that reached each step</small>')}</div>
   ${card('Recent opportunities',opp,`<button onclick="LQ={...LQ,sort:'score',dir:'desc',page:1};go('leads')">All leads →</button>`)}
   <div class=g2><div>${card('Needs your action',acts,`<span class=badge>${act.items.length}</span>`,'actioncard')}${card('Replies inbox',inbox,`<button onclick="go(8)">Reply desk →</button>`)}</div>${card('Leads by state',states,'<small>click a state</small>')}</div>
   ${card('Leads',filterBar(OVL,'ov')+leadTable(OVL,LQO,'ov'),`<button onclick="go('leads')">All leads →</button>`)}`}
},
leads(){return {html:card('All leads · '+(LEADS?nf(LEADS.total):'…'),filterBar(LEADS,'leads')+'<div style="height:10px"></div>'+leadTable(LEADS,LQ,'leads'),'<div class=filters><button onclick="newLead()">+ Add lead</button><button onclick="importCSV()">Import CSV</button></div>')}},
pipeline(){const t=curTab('pipeline','stages'),head=tabBar('pipeline',[['stages','Stages'],['research','Research and sources']])
  if(t==='research')return {html:head+'<div id=legacy></div>',page:9}
  const P=OV.pipeline,tot=P[0].n            // n = companies that reached the step (same numbers as the KPIs); now = still at it
  const reached=P.map(p=>p.n)
  const rows=P.map((p,i)=>`<tr onclick="pickStage('${p.stage}')"><td><span class=stagepill style="background:${STAGE_COLORS[i]}">${p.stage}</span></td><td><b>${nf(p.now)}</b></td><td>${nf(reached[i])}</td><td>${i&&reached[i-1]?Math.round(reached[i]*100/reached[i-1])+'%':'—'}</td></tr>`).join('')
  return {html:head+`<div class=g2>${card('Companies at each stage',hbars(P.map((p,i)=>({label:p.stage,n:p.now,color:STAGE_COLORS[i]})),'pickStage'))}${card('Conversion',`<div class=table><table><thead><tr><th>Stage</th><th>Now at stage</th><th>Reached it</th><th>From previous</th></tr></thead><tbody>${rows}</tbody></table></div><small>${nf(tot)} companies in total (dismissed ones excluded)</small>`)}</div>`}},
outreach(){return {html:outreachPanel(OUT)+'<div id=legacy></div>',page:3}},
replies(){const t=curTab('replies','desk');return {html:tabBar('replies',[['desk','Reply desk'],['inbox','Inbox activity']])+'<div id=legacy></div>',page:t==='inbox'?4:8}},
meetings(){return {html:REL?relationsPanel(REL):'<div class=empty>Loading…</div>'}},
proposals(){return {html:SOL?solutionsPanel(SOL):'<div class=empty>Loading…</div>'}},
procurement(){return {html:PROC?procurementPanel(PROC):'<div class=empty>Loading…</div>'}},
partners(){return {html:ENT?enterprisePanel(ENT):'<div class=empty>Loading…</div>'}},
computer(){return {html:computerUsePage()}},
rotation(){return {html:rotationPage()}},
office(){if(document.getElementById('office')&&R==='office')return false;return {html:'<div id=office></div>'}},
agents(){return {html:'<div id=legacy></div>',page:10}},
reports(){return {html:reportsPage()}},
connections(){return {html:connectionsPage()}},
commands(){const L=CMDS?CMDS.commands:null
  return {html:cmdBox('team','Tell the team…')+card('Owner commands',L===null?'<div class=empty>Loading…</div>':L.length?L.map(cmdRow).join(''):emptyState('No commands yet','Type an instruction above, for example: Focus on dental clinics in Texas this week.'),'<small>newest first · every change can be undone</small>')}},
marketing(){return marketingPage()},
messages(){return messagesPage()},
settings(){const t=curTab('settings','settings'),bar=tabBar('settings',[['settings','Settings'],['companies','Companies'],['logins','Logins'],['voices','Voices'],['health','System health'],['log','Event log']])
  if(t==='companies')return {html:bar+companiesTab()};if(t==='logins')return {html:bar+loginsTab()};if(t==='voices')return {html:bar+voicesTab()}
  return {html:bar+(t==='settings'?proofCard():'')+'<div id=legacy></div>',page:{settings:7,health:6,log:5}[t]}}
}
function actionButton(x){
  if(x.approval)return `<button onclick="go('outreach')">Review</button>`
  if(x.question)return `<button onclick="MSG.thread='${x.agent}';go('messages')">Answer</button>`
  if(x.escalation)return `<button onclick="go('meetings')">Decide</button>`
  if(x.meeting)return `<button onclick="go('meetings')">Confirm</button>`
  if(x.failed)return `<button onclick="go('agents')">Open</button>`
  return `<button onclick="go('proposals')">Open</button>`}

// ---------- reports ----------
function reportsPage(){if(!REP)return '<div class=empty>Loading…</div>'
  const S2=REP.series,n=REPRANGE,cut=a=>a.slice(-n),days=cut(S2.days)
  const head=`<div class=filters><div class=seg>${[7,30,90].map(d=>`<button class="${REPRANGE===d?'on':''}" onclick="REPRANGE=${d};render(true)">${d} days</button>`).join('')}</div><button onclick="csvSeries()">Export CSV</button></div>`
  const c1=lineChart('rep1',days,[{name:'Sent',color:C.p,values:cut(S2.sent)},{name:'Replies',color:C.pink,values:cut(S2.replies)},{name:'Meetings',color:C.teal,values:cut(S2.meetings)}])
  const c2=lineChart('rep2',days,[{name:'Found',color:C.yellow,values:cut(S2.found)},{name:'Qualified',color:C.green,values:cut(S2.qualified)}])
  const leg=(a)=>'<div class=legend>'+a.map(([n,c])=>`<span><i style="background:${c}"></i>${n}</span>`).join('')+'</div>'
  const rs=REP.reports.filter(r=>r.period===REPPERIOD),cols=['found','qualified','sent','replies','positive','meetings','proposals','won','lost','bounces']
  const tbl=rs.length?`<div class=table><table><thead><tr><th>Period</th>${cols.map(c=>`<th>${c[0].toUpperCase()+c.slice(1)}</th>`).join('')}<th>Created</th></tr></thead><tbody>${rs.map(r=>`<tr style="cursor:default"><td><b>${new Date(r.start*1000).toLocaleDateString()}</b>${r.end-r.start>86400*1.5?' – '+new Date((r.end-1)*1000).toLocaleDateString():''}</td>${cols.map(c=>`<td>${nf((r.data.metrics||r.data)[c])}</td>`).join('')}<td><small>${dt(r.created)}</small></td></tr>`).join('')}</tbody></table></div>`
    :emptyState('No '+REPPERIOD+' reports yet','Agent 12 writes daily, weekly and monthly reports automatically.')
  const B=REP.backlog,bl=B?`<small class=sub>${nf(B.searches)} map searches left (${nf(B.queries)} queries) · ${nf(B.waiting)} sites waiting${B.days!=null?' · about '+B.days+' days':' · speed not measured yet'}</small>`:''
  const CT=REP.cities||[],cityTbl=CT.length?`<div class=table><table><thead><tr><th>City</th><th>Leads</th><th>Precise places</th></tr></thead><tbody>${CT.map(r=>`<tr style="cursor:default"><td><b>${esc(r.place)}</b></td><td>${r.n}</td><td><small>${r.places.map(p=>esc(p.place)+' ('+p.n+')').join(' · ')||'—'}</small></td></tr>`).join('')}</tbody></table></div>`:emptyState('No locations yet','Cities appear as Discovery saves companies.')
  return `<div class=g2>${card('Outreach',c1+leg([['Sent',C.p],['Replies',C.pink],['Meetings',C.teal]]),head)}${card('Discovery',c2+leg([['Found',C.yellow],['Qualified',C.green]]),bl)}</div>`
   +card('Leads by city',cityTbl,'<small class=sub>New York City neighborhoods grouped under their borough</small>')
   +card('Agent 12 reports',tbl,`<div class=filters><div class=seg>${['daily','weekly','monthly'].map(p=>`<button class="${REPPERIOD===p?'on':''}" onclick="REPPERIOD='${p}';render(true)">${p[0].toUpperCase()+p.slice(1)}</button>`).join('')}</div><button ${rs.length?'':'disabled'} onclick="csvReports()">Export CSV</button></div>`)
   +(typeof ANA!=='undefined'&&ANA?analyticsPanel(ANA):'')
}
function download(name,rows){const csv=rows.map(r=>r.map(v=>{v=v==null?'':String(v);return /[",\n]/.test(v)?'"'+v.replaceAll('"','""')+'"':v}).join(',')).join('\r\n')
  const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv'}));a.download=name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}
function csvSeries(){const s=REP.series,k=['found','qualified','sent','replies','meetings'];download('omnidesk-daily-'+REPRANGE+'d.csv',[['date',...k],...s.days.slice(-REPRANGE).map((d,i)=>[new Date(d*1000).toISOString().slice(0,10),...k.map(x=>s[x].slice(-REPRANGE)[i])])])}
function csvReports(){const rs=REP.reports.filter(r=>r.period===REPPERIOD);const m=r=>r.data.metrics||r.data;const keys=[...new Set(rs.flatMap(r=>Object.keys(m(r)).filter(k=>typeof m(r)[k]!=='object')))]
  download('omnidesk-'+REPPERIOD+'-reports.csv',[['start','end',...keys],...rs.map(r=>[new Date(r.start*1000).toISOString().slice(0,10),new Date(r.end*1000).toISOString().slice(0,10),...keys.map(k=>m(r)[k])])])}

// ---------- connections ----------
const CONN_ICON={gmail:'mail',dns:'shield',calendar:'cal',booking:'link',ollama:'cpu',osm:'globe',venv:'box',playwright:'globe',social:'plug',data:'db'}
function connectionsPage(){if(!CONN)return '<div class=empty>Loading…</div>'
  const pill=s=>`<span class="pill ${s==='Connected'?'ok':s==='Error'?'err':'warn'}">${s}</span>`
  return '<div class=gcards>'+CONN.cards.map(c=>{let more='',btn=''
    if(c.key==='gmail')btn=`<button class=btn onclick="connect()">${S.account?'Reconnect':'Connect'}</button>${S.account?' <button onclick="act(\'disconnect\')">Disconnect</button>':''}`
    if(c.key==='dns'){const k=c.check;more=k?'<div class=checks>'+['spf','dkim','dmarc'].map(x=>`<div>${k[x].ok?'✅':'❌'} <b>${x.toUpperCase()}</b> · <small>${esc(k[x].detail)}</small>${k[x].fix?`<br><small class=fix><b>Fix:</b> ${esc(k[x].fix)}</small>`:''}</div>`).join('')+(k.note?`<small>${esc(k.note)}</small>`:'')+'</div>':''
      btn=`<div class=filters><input id=dnsdomain placeholder="yourdomain.com" value="${esc((S.account||'').split('@')[1]||(k&&k.domain)||c.domain||'')}"><button class=btn onclick="domainCheck(this)">Run check</button></div><small>Sending can only be switched on after a passing check from the last 24 hours.</small>`}
    if(c.key==='calendar')btn=`<button onclick="authCal(this)">Authorize</button>`
    if(c.key==='booking')btn=`<div class=filters><input id=bookurl placeholder="https://…" value="${esc(c.url||'')}"><button class=btn onclick="saveBooking()">Save</button></div>`
    if(c.key==='ollama'){more='<div class=checks>'+c.models.map(m=>`<div>${m.state==='Not installed'?'⚪':m.state==='Loaded'?'🟢':'🟣'} <b>${esc(m.name)}</b> · ${esc(m.state)} <small>${esc(m.use)}</small></div>`).join('')+'</div>';btn='<button onclick="testConn(this)">Test</button>'}
    if(c.key==='venv')more='<div class=checks>'+Object.entries(c.packages).map(([k,v])=>`<div>${v?'✅':'⚪'} ${esc(k)}</div>`).join('')+'</div>'
    if(c.key==='social')more='<div class=checks>'+((c.platforms||[]).map(p=>`<div>${p.api_connected?'✅':'⚪'} <b>${esc(p.company)}</b> · ${esc(p.name)} · ${p.enabled?'enabled':'disabled'} · ${esc(p.connector_state)}</div>`).join('')||'<div>No company platforms configured.</div>')+'</div>'
    if(c.key==='data'){more=(c.backups||[]).length?'<div class=checks>'+c.backups.map(b=>`<div><small>${dt(b.ts)} · ${(b.size/1048576).toFixed(1)} MB · ${esc(b.path)}</small></div>`).join('')+'</div>':'';btn=`<button class=btn onclick="act('backup')">Back up now</button>`}
    if(c.key==='osm'||c.key==='playwright')btn='<button onclick="testConn(this)">Check again</button>'
    return `<div class="card conn"><div class=top><div class=ico>${ico(CONN_ICON[c.key]||'plug')}</div><h2>${esc(c.name)}</h2>${pill(c.state)}</div><div class=det>${esc(c.detail)}</div>${more}<div class=btnrow>${btn}</div></div>`}).join('')+'</div>'}
async function domainCheck(b){const d=$('#dnsdomain').value.trim();b.disabled=true;b.textContent='Checking DNS…'
  try{const r=await api('ui',{sub:'domaincheck',domain:d});toast('Domain check '+(r.ok?'passed':'failed')+' for '+r.domain)}catch(e){alert(e.message)}finally{refresh(true)}}
async function saveBooking(){try{await api('ui',{sub:'booking',url:$('#bookurl').value.trim()});toast('Booking link saved');refresh(true)}catch(e){alert(e.message)}}
async function testConn(b){b.disabled=true;b.textContent='Checking…';await refresh(true)}

// ---------- lead drawer ----------
function openDrawerLead(lid){const r=(OVL?.rows||[]).concat(LEADS?.rows||[]).find(x=>x.lid===lid);openDrawer(r?r.key:'l'+lid)}
async function openDrawer(key){DKEY=key;$('#drawer').innerHTML='<header><h2>Loading…</h2><button class=iconbtn onclick="closeDrawer()">'+ico('x')+'</button></header>';$('#drawer').classList.add('open');await loadDrawer(key)}
function closeDrawer(){DKEY='';DRAWER=null;$('#drawer').classList.remove('open')}
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&DKEY&&!document.querySelector('dialog[open]'))closeDrawer()})
async function loadDrawer(key,quiet){try{const d=await api('ui',{sub:'lead',key});if(DKEY!==key)return;DRAWER=d;drawDrawer(quiet)}catch(e){if(!quiet)$('#drawer').innerHTML='<header><h2>'+esc(e.message)+'</h2><button class=iconbtn onclick="closeDrawer()">'+ico('x')+'</button></header>'}}
const STEPS=['Discovered','Researched','Scored','Drafted','Reviewed','Approved','Sent','Replied','Meeting','Proposal']
function drawDrawer(quiet){const d=DRAWER,p=d.prospect||{},body=$('#drawer .dbody'),top=body?body.scrollTop:0
  const row=(LEADS?.rows||[]).concat(OVL?.rows||[]).find(r=>r.key===d.key),stage=row?row.stage:''
  const link=u=>u?`<a href="${esc(u)}" target=_blank rel=noopener>${esc(u.replace(/^https?:\/\//,'').slice(0,60))} ↗</a>`:'—'
  let h=`<header><div style="flex:1;min-width:0"><h2>${esc(d.company)}</h2><small>${esc(p.domain||'')}${stage?' · ':''}</small>${stage?`<span class=badge>${esc(stage)}</span>`:''}</div><button class=iconbtn onclick="closeDrawer()" aria-label=Close>${ico('x')}</button></header><div class=dbody>`
  if(d.kind==='prospect'){
    h+=`<dl class=kv><dt>Website</dt><dd>${link(p.website)}</dd><dt>Industry</dt><dd>${esc(p.segment||'')}${p.industry?' · '+esc(p.industry):''}</dd><dt>Location</dt><dd>${esc([p.city,p.state,p.postcode].filter(Boolean).join(', ')||'unknown')} <small>${esc(p.loc_source||'')}</small></dd>`
     +`<dt>Size</dt><dd>${esc(p.size||'unknown')}</dd><dt>Status</dt><dd>${esc(p.status||'')} · ${esc(p.tier||'')}</dd><dt>Found</dt><dd>${dt(p.discovered)} · ${esc(p.via||'')}</dd><dt>Source</dt><dd>${link(p.source_url)}</dd></dl>`
    h+=`<h3>Why it could fit</h3><p>${esc(p.reason||'—')}</p>`+(p.quote?`<p><small>From their site:</small><br>“${esc(p.quote)}”</p>`:'')
    const s=d.score;h+=`<h3>Score · ${p.score}</h3><div class=parts>`+s.parts.map(x=>`<div class=p><span>${esc(x.label)}</span><b style="text-align:right">${x.points} / ${x.max}</b><div class=bar><i style="width:${x.max?x.points/x.max*100:0}%"></i></div></div>`).join('')+'</div>'
     +(s.caps.length?`<small>${s.caps.map(esc).join(' · ')}</small><br>`:'')+(s.total!==s.saved?`<small>By today's rules: ${s.total} (saved score ${s.saved}; it updates on the next rescore)</small>`:'')
  }else h+=`<dl class=kv><dt>Contact</dt><dd>${esc(d.lead.person||'')} · ${esc(d.lead.email)}</dd><dt>Channel</dt><dd>${esc(d.lead.channel)}</dd><dt>Status</dt><dd>${esc(d.lead.status)}</dd><dt>Need</dt><dd>${esc(d.lead.need)}</dd></dl><div class=btnrow><button onclick="openLead(${d.lid})">Lead history and emails</button></div>`
  h+='<h3>Contacts</h3>'+(d.contacts.length?d.contacts.map(k=>`<div class=line><div><b>${esc(k.email||k.role)}</b>${k.active?' <span class="badge green">active</span>':''}${k.verified?' <span class="badge teal">verified</span>':''}<br><small>${esc([k.name,k.title,k.role].filter(Boolean).join(' · '))}${k.phone?' · '+esc(k.phone):''}</small>${k.source_url?'<br><small>'+link(k.source_url)+'</small>':''}</div></div>`).join(''):'<small>No contact found yet.</small>')
  if(d.facts.length)h+='<h3>Company facts</h3>'+d.facts.map(f=>`<div class=line><div><small>${esc(f.field||'')}</small><br>${esc(typeof f.value==='string'?f.value:JSON.stringify(f.value))}${f.source?'<br><small>'+link(f.source)+'</small>':''}</div></div>`).join('')
  if(d.assumptions.length)h+=`<details><summary><b>Assumptions · ${d.assumptions.length}</b> (not checked facts)</summary>`+d.assumptions.map(f=>`<div class=line><small>${esc(f.field||'')}: ${esc(typeof f.value==='string'?f.value:JSON.stringify(f.value))}</small></div>`).join('')+'</details>'
  const ap=d.approval
  h+='<h3>Draft email</h3>'+(d.draft?`${ap?`<small>Subject: <b>${esc(ap.subject)}</b> · approval ${esc(ap.state)}</small>`:''}<div class=draft>${esc(d.draft)}</div>`:'<small>No draft yet.</small>')
  h+=`<div class=btnrow><button class=btn ${ap&&ap.state==='Waiting'?'':'disabled title="Nothing is waiting for approval"'} onclick="drawerApprove()">Approve</button>`
   +`<button ${p.fid?'':'disabled title="No draft yet"'} onclick="studio(${p.fid||0})">Edit in studio</button><button ${ap&&['Waiting','Blocked'].includes(ap.state)?'':'disabled title="Nothing to reject"'} onclick="drawerReject()">Reject</button></div>`
  const done=new Set(d.timeline.map(t=>t.step.split(' ')[0]).map(s=>s==='Approval'?'Approved':s==='Mail'?'Approved':s))
  h+='<h3>Timeline</h3><ul class=tl>'+d.timeline.map(t=>`<li><b>${esc(t.step)}</b> <small>${dt(t.ts)}</small><br><small>${esc(t.note||'')}</small></li>`).join('')
   +STEPS.filter(s=>!done.has(s)).map(s=>`<li class=todo>${s}</li>`).join('')+'</ul>'
  h+='<h3>Notes</h3><form onsubmit="drawerNote(event)"><textarea id=drawernote placeholder="Add a note for yourself"></textarea><div class=btnrow><button class=btn>Save note</button></div></form>'
   +d.notes.map(n=>`<div class=line><div><small>${dt(n.created)}</small><br>${esc(n.note)}</div></div>`).join('')
  const th=d.threads[0]
  h+=`<h3>Actions</h3><div class=btnrow><button class=btn ${d.kind==='prospect'&&!p.fid&&p.status!=='Dismissed'?'':'disabled title="Already in the outreach pipeline"'} onclick="drawerDraft()">Draft outreach</button>`
   +`<button ${th?'':'disabled title="Book after the company replies"'} onclick="bookUI(${th?th.id:0})">Book meeting</button><button ${d.kind==='prospect'&&p.status!=='Dismissed'?'':'disabled'} onclick="drawerDismiss()">Dismiss</button></div></div>`
  const keepNote=$('#drawernote')?.value||''
  $('#drawer').innerHTML=h;if(keepNote)$('#drawernote').value=keepNote;$('#drawer .dbody').scrollTop=quiet?top:0}
async function drawerApprove(){const a=DRAWER.approval;if(!confirm('Approve and queue this reviewed email to '+(DRAWER.contacts.find(k=>k.active)?.email||'the active contact')+'?\n\nIt only goes out when sending is switched on.'))return
  try{toast(await api('outreach',{sub:'approve',id:a.id}));await loadDrawer(DKEY);refresh(true)}catch(e){alert(e.message)}}
async function drawerReject(){const note=prompt('Why reject this draft? (saved with it)','');if(note===null)return
  try{await api('outreach',{sub:'reject',id:DRAWER.approval.id,note});toast('Rejected');await loadDrawer(DKEY);refresh(true)}catch(e){alert(e.message)}}
async function drawerDraft(){try{await api('campaign',{mode:'d10',sub:'promote',id:DRAWER.prospect.id});toast('Sent to the drafting pipeline');await loadDrawer(DKEY);refresh(true)}catch(e){alert(e.message)}}
async function drawerDismiss(){if(!confirm('Dismiss '+DRAWER.company+'? It leaves the lists and is never contacted.'))return
  try{await api('campaign',{mode:'d10',sub:'dismiss',id:DRAWER.prospect.id});toast('Dismissed');closeDrawer();refresh(true)}catch(e){alert(e.message)}}
async function drawerNote(e){e.preventDefault();const t=$('#drawernote').value.trim();if(!t)return
  try{await api('ui',{sub:'note',key:DKEY,note:t});$('#drawernote').value='';await loadDrawer(DKEY);toast('Note saved')}catch(err){alert(err.message)}}

refresh(true)
