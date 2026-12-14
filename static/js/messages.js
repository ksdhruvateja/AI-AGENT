// Messages (owner 13 Dec): Team channel + one chat per agent. Escalations show task / what happened / tried / options /
// recommended / decision, with one-click option answers. "@19 status" in the Team channel asks Agent 19 for a team summary.
let MSG={thread:'team',list:null,view:null,draft:''}
async function msgLoad(){try{MSG.list=await api('messages',{sub:'threads'});MSG.view=await api('messages',{sub:'thread',thread:MSG.thread})}catch(e){}}
async function msgOpen(t){MSG.thread=t;MSG.view=null;await msgLoad();render(true)}
async function msgSend(ev){ev.preventDefault();const f=ev.target,body=f.b.value.trim();if(!body)return
  try{await api('messages',{sub:'send',thread:MSG.thread,body});f.b.value='';await msgLoad();render(true)}catch(e){toast(e.message)}}
async function msgAnswer(id,opt){try{await api('messages',{sub:'answer',id,option:opt,text:''});toast('Answer sent · the agent continues');await msgLoad();render(true)}catch(e){toast(e.message)}}
async function msgNote(id,decision){try{await api('messages',{sub:'note',id,decision});toast(decision==='approve'?'Playbook note approved':'Rejected');await msgLoad();render(true)}catch(e){toast(e.message)}}
function msgEsc(e){if(!e)return ''
  const live=e.status==='Open'||e.status==='Forwarded'
  return `<div class="escbox ${e.route==='owner'?'owner':''}"><div class=eschead><b>Escalation #${e.id}</b><span class=badge>${esc(e.kind)}</span><span class=badge>${e.status==='Forwarded'?'Waiting for you':e.status==='Open'?'With Agent 19':esc(e.status)}</span></div>
    <dl><dt>Task</dt><dd>${esc(e.task)}</dd><dt>What happened</dt><dd>${esc(e.what)}</dd><dt>Tried</dt><dd>${esc(e.tried||'—')}</dd>
    <dt>Recommended</dt><dd>${esc(e.recommended||'—')}</dd>${e.rec19?`<dt>Agent 19</dt><dd>${esc(e.rec19)}</dd>`:''}<dt>Decision needed</dt><dd>${esc(e.decision||'—')}</dd></dl>
    ${e.log?`<details><summary>Task log</summary><pre>${esc(e.log)}</pre></details>`:''}
    ${live?`<div class="btnrow wrap">${e.options.map((o,i)=>`<button onclick="msgAnswer(${e.id},${i})">${esc(o)}</button>`).join('')}<small class=muted>or type an answer below</small></div>`:`<small class=muted>Answered by ${esc(e.answered_by)}: ${esc(e.answer)}</small>`}</div>`}
function messagesPage(){if(!MSG.list)return {html:'<div class=empty>Loading…</div>'}
  const L=MSG.list,V=MSG.view,cur=L.threads.find(t=>t.id===MSG.thread)||L.threads[0]
  const side=L.threads.map(t=>`<button class="mthread${t.id===MSG.thread?' on':''}" onclick="msgOpen('${t.id}')"><span>${esc(t.name)}</span>${t.open?`<b class=qdot title="Open questions">?${t.open}</b>`:''}${t.unread?`<i>${t.unread}</i>`:''}</button>`).join('')
  const msgs=V?V.messages.map(m=>`<div class="msg ${m.author==='owner'?'me':''} k-${m.kind}"><div class=mmeta><b>${m.author==='owner'?'You':m.author==='19'?'19 Chief AI Agent':'Agent '+esc(m.author)}</b> · ${dt(m.ts)}${m.kind!=='note'?' · '+esc(m.kind):''}</div>
     ${m.kind==='escalation'?msgEsc(V.escalations[m.esc_id]):`<div class=mbody>${esc(m.body).replace(/\n/g,'<br>')}</div>`}</div>`).join('')||emptyState('No messages yet',MSG.thread==='team'?'Agent 19 posts the team summary here every evening. Type "@19 status" for one now.':'Status updates and questions from this agent appear here.'):'<div class=empty>Loading…</div>'
  const owner=L.owner.length?`<div class="card qcard"><h3>Waiting for you (${L.owner.length})</h3>${L.owner.map(q=>`<div class=qrow><span>Agent ${esc(q.agent)} · ${esc(q.kind)}: ${esc(q.what.slice(0,140))}</span><button onclick="msgOpen('${q.agent}')">Open</button></div>`).join('')}</div>`:''
  const notes=L.notes.length?`<div class=card><h3>Playbook notes suggested by Agent 19</h3><p class=muted>From the daily standards check. Approved notes are added to that agent's prompt; agents cannot change them.</p>${L.notes.map(n=>`<div class=qrow><span>Agent ${esc(n.agent)}: ${esc(n.note)}</span><span class=btnrow><button class=btn onclick="msgNote(${n.id},'approve')">Approve</button><button onclick="msgNote(${n.id},'reject')">Reject</button></span></div>`).join('')}</div>`:''
  return {html:`<div class=mwrap><aside class=mside>${side}</aside><section class="card mmain"><div class=mtitle><h3>${esc(cur.name)}</h3><small class=muted>${MSG.thread==='team'?'Agent 19 posts the team summary every evening at 18:00. Type "@19 status" for one now.':'Ask “What are you doing?”, “What did you finish?” or “Are you idle?” for a live, task-database answer. Assign work through the agent instruction preview or its Marketing draft action.'}</small></div>
    <div class=mlist id=mlist>${msgs}</div><form class=msend onsubmit="msgSend(event)"><input name=b maxlength=2000 autocomplete=off placeholder="${MSG.thread==='team'?'Message the team, or @19 status':'Ask about current work, completed work, or idle status'}"><button class=btn>Send</button></form></section></div>${owner}${notes}`}}
