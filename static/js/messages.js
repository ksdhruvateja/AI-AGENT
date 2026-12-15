// Messages (owner 13 Dec): Team channel + one chat per agent. Escalations show task / what happened / tried / options /
// recommended / decision, with one-click option answers. "@19 status" in the Team channel asks Agent 19 for a team summary.
let MSG={thread:'team',list:null,view:null,draft:''}

const drafts=new Map(),sending=new Set()
let chatSearch='',sideTop=0,reading=null,versionChat=0,chatError='',chatPicker=false
async function msgLoad(){
  const id=MSG.thread,v=++versionChat
  try{
    const [list,view]=await Promise.all([api('messages',{sub:'threads'}),api('messages',{sub:'thread',thread:id})])
    if(v!==versionChat||MSG.thread!==id)return
    MSG.list=list;MSG.view=view;chatError=''
  }catch(e){if(v===versionChat)chatError=e.message||'Unable to load messages'}
}
async function msgOpen(t){
  MSG.thread=t;MSG.view=null;chatSearch='';chatPicker=false;reading=null
  render(true)
  await msgLoad()
  if(R==='messages'&&MSG.thread===t)render(true)
}
async function msgSend(ev){
  ev.preventDefault()
  const f=ev.target,id=f.dataset.thread,body=f.b.value.trim()
  if(!body||sending.has(id)||id!==MSG.thread)return
  sending.add(id);f.querySelector('button').disabled=true
  try{
    await api('messages',{sub:'send',thread:id,body})
    if(drafts.get(id)?.trim()===body)drafts.delete(id)
    if(MSG.thread===id){reading=null;await msgLoad()}
  }catch(e){toast(e.message)}
  finally{sending.delete(id);if(R==='messages')render(true)}
}
function searchThreads(value){
  chatSearch=value
  const rows=[...document.querySelectorAll('.mside .mthread')]
  rows.forEach(row=>row.hidden=!row.textContent.toLowerCase().includes(value.toLowerCase().trim()))
  document.querySelector('.noThreads').hidden=rows.some(row=>!row.hidden)
}
function restoreChat(){
  const list=document.querySelector('#mlist'),side=document.querySelector('.threadList')
  if(!list)return
  searchThreads(chatSearch)
  side.scrollTop=sideTop
  side.onscroll=()=>sideTop=side.scrollTop
  list.scrollTop=reading?.id===MSG.thread?reading.top:list.scrollHeight
  list.onscroll=()=>{if(list.isConnected)reading=list.scrollHeight-list.clientHeight-list.scrollTop<30?null:{id:MSG.thread,top:list.scrollTop}}
}
async function msgAnswer(id,opt){try{await api('messages',{sub:'answer',id,option:opt,text:''});toast('Answer sent · the agent continues');await msgLoad();render(true)}catch(e){toast(e.message)}}
async function msgNote(id,decision){try{await api('messages',{sub:'note',id,decision});toast(decision==='approve'?'Playbook note approved':'Rejected');await msgLoad();render(true)}catch(e){toast(e.message)}}
function msgEsc(e){if(!e)return ''
  const live=e.status==='Open'||e.status==='Forwarded'
  return `<div class="escbox ${e.route==='owner'?'owner':''}"><div class=eschead><b>Escalation #${e.id}</b><span class=badge>${esc(e.kind)}</span><span class=badge>${e.status==='Forwarded'?'Waiting for you':e.status==='Open'?'With Agent 19':esc(e.status)}</span></div>
    <dl><dt>Task</dt><dd>${esc(e.task)}</dd><dt>What happened</dt><dd>${esc(e.what)}</dd><dt>Tried</dt><dd>${esc(e.tried||'—')}</dd>
    <dt>Recommended</dt><dd>${esc(e.recommended||'—')}</dd>${e.rec19?`<dt>Agent 19</dt><dd>${esc(e.rec19)}</dd>`:''}<dt>Decision needed</dt><dd>${esc(e.decision||'—')}</dd></dl>
    ${e.log?`<details><summary>Task log</summary><pre>${esc(e.log)}</pre></details>`:''}
    ${live?`<div class="btnrow wrap">${e.options.map((o,i)=>`<button onclick="msgAnswer(${e.id},${i})">${esc(o)}</button>`).join('')}<small class=muted>or type an answer below</small></div>`:`<small class=muted>Answered by ${esc(e.answered_by)}: ${esc(e.answer)}</small>`}</div>`}
function messagesPage(){if(!MSG.list&&chatError)return {html:`<p role=alert>${esc(chatError)} <button onclick="msgOpen(MSG.thread)">Retry</button></p>`}
  if(!MSG.list)return {html:'<div class=empty>Loading…</div>'}
  const L=MSG.list,V=MSG.view,cur=L.threads.find(t=>t.id===MSG.thread)||L.threads[0]
  const side=L.threads.map(t=>`<button class="mthread${t.id===MSG.thread?' on':''}" onclick="msgOpen('${t.id}')"><strong aria-hidden=true>${t.id==="team"?"#":esc(t.id)}</strong><span>${esc(t.name.replace(/^\d+\s+/,''))}</span>${t.open?`<b class=qdot title="Open questions">?${t.open}</b>`:''}${t.unread?`<i>${t.unread}</i>`:''}</button>`).join('')
  const msgs=V?V.messages.map(m=>`<div class="msg ${m.author==='owner'?'me':''} k-${m.kind}"><div class=mmeta><b>${m.author==='owner'?'You':m.author==='19'?'19 Chief AI Agent':'Agent '+esc(m.author)}</b> · ${dt(m.ts)}${m.kind!=='note'?' · '+esc(m.kind):''}</div>
     ${m.kind==='escalation'?msgEsc(V.escalations[m.esc_id]):`<div class=mbody>${esc(m.body).replace(/\n/g,'<br>')}</div>`}</div>`).join('')||emptyState('No messages yet',MSG.thread==='team'?'Agent 19 posts the team summary here every evening. Type "@19 status" for one now.':'Status updates and questions from this agent appear here.'):'<div class=empty>Loading…</div>'
  const owner=L.owner.length?`<div class="card qcard"><h3>Waiting for you (${L.owner.length})</h3>${L.owner.map(q=>`<div class=qrow><span>Agent ${esc(q.agent)} · ${esc(q.kind)}: ${esc(q.what.slice(0,140))}</span><button onclick="msgOpen('${q.agent}')">Open</button></div>`).join('')}</div>`:''
  const notes=L.notes.length?`<div class=card><h3>Playbook notes suggested by Agent 19</h3><p class=muted>From the daily standards check. Approved notes are added to that agent's prompt; agents cannot change them.</p>${L.notes.map(n=>`<div class=qrow><span>Agent ${esc(n.agent)}: ${esc(n.note)}</span><span class=btnrow><button class=btn onclick="msgNote(${n.id},'approve')">Approve</button><button onclick="msgNote(${n.id},'reject')">Reject</button></span></div>`).join('')}</div>`:''

  return {html:`<div class="mwrap ${chatPicker?'showThreads':''}"><aside class=mside><div class=chatHead><strong>Conversations</strong><button class=threadToggle onclick="chatPicker=false;render(true)">Back</button></div>
  <input type=search id=threadSearch aria-label="Search conversations" placeholder="Find an agent" value="${esc(chatSearch)}" oninput="searchThreads(this.value)">
  <div class=threadList>${side}<p class=noThreads hidden>No conversations found</p></div></aside>
  <section class="card mmain"><div class=chatHead><button class=threadToggle onclick="chatPicker=true;render(true);document.querySelector('#threadSearch').focus()">Chats</button>
  <h3>${esc(cur.name)}</h3>${owner||notes?`<button onclick="const d=document.querySelector('.chatReview');d.open=true;d.scrollIntoView({block:'start'})">Review (${L.owner.length+L.notes.length})</button>`:''}</div>
  ${chatError?`<div role=alert>${esc(chatError)} <button onclick="msgOpen(MSG.thread)">Retry</button></div>`:''}
  <div class=mlist id=mlist role=log aria-label="Messages">${msgs}</div>
  <form class=msend data-thread="${esc(MSG.thread)}" onsubmit="msgSend(event)">
  <textarea id=chatDraft name=b rows=2 maxlength=2000 aria-label="Message" placeholder="${MSG.thread==='team'?'Message the team or type @19 status':'Ask about current work or recent results'}" oninput="drafts.set(this.form.dataset.thread,this.value)" onkeydown="if(event.key==='Enter'&&!event.shiftKey&&!event.isComposing){event.preventDefault();this.form.requestSubmit()}">${esc(drafts.get(MSG.thread)||'')}</textarea>
  <button class=btn ${sending.has(MSG.thread)?'disabled':''}>Send</button></form>
  <small class=chatHint>Enter to send · Shift + Enter for a new line</small></section></div>
  ${owner||notes?`<details class=chatReview><summary>Decisions & playbook notes (${L.owner.length+L.notes.length})</summary>${owner}${notes}</details>`:''}`}}

// Keep new replies visible while the owner types without replacing the composer.
function updateTranscript(){
  const list=document.querySelector('#mlist')
  if(!list||!MSG.view||document.querySelector('.msend')?.dataset.thread!==MSG.thread)return
  const template=document.createElement('template')
  template.innerHTML=messagesPage().html
  const next=template.content.querySelector('#mlist')
  if(!next||next.innerHTML===list.innerHTML)return
  const bottom=list.scrollHeight-list.scrollTop-list.clientHeight<30
  list.replaceChildren(...next.childNodes)
  if(bottom)list.scrollTop=list.scrollHeight
}
