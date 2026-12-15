let rotationData, rotationSelected, dragCompany

async function rotationSave(data) {
  try {
    rotationData = await api('rotation', data)
    if (modal.open) modal.close()
    render(true)
    toast('Rotation updated')
  } catch (error) {
    const warning = modal.querySelector('[role=alert]')
    if (modal.open && warning) warning.textContent = error.message
    else toast(error.message)
  }
}

function rotationCompany(id) {
  return rotationData.companies.find(company => company.id === id)
}

function rotationMove(id, target) {
  const ids = rotationData.companies.filter(c => c.position).map(c => c.id)
  const index = ids.indexOf(id)
  if (index < 0 || target < 0 || target >= ids.length) return
  ids.splice(index, 1)
  ids.splice(target, 0, id)
  rotationSave({sub:'order', order:ids})
}

function rotationPage() {
  if (!rotationData) return '<section>Loading companies…</section>'
  const {companies, turn, history, agents} = rotationData
  const active = rotationCompany(turn.company)
  const selected = rotationCompany(rotationSelected) || active || companies[0]
  const remaining = Math.ceil(turn.left / 60)
  const label = active ? esc(active.name) : 'No active turn'
  const profile = selected ? rotationDetails(selected, agents) : ''
  const rows = companies.map((co, index) => {
    const move = co.position ? `draggable="true" ondragstart="dragCompany=${co.id}" ondragover="event.preventDefault()" ondrop="event.preventDefault();rotationMove(dragCompany,${index})"` : ''
    return `<div class="turnRow ${co.id === selected.id ? 'chosen' : ''}" ${move}>
      <button class="turnName" onclick="rotationSelected=${co.id};render(true)">
        <strong>${esc(co.name)}</strong>
        <span>${co.position ? (co.enabled ? co.hours+' h' : 'Paused')+' · '+co.team.length+' agents' : 'Set up team'}</span>
      </button>
      ${co.position ? `<button aria-label="Move up" onclick="rotationMove(${co.id},${index-1})">↑</button>
      <button aria-label="Move down" onclick="rotationMove(${co.id},${index+1})">↓</button>
      <button onclick="rotationSave({sub:'toggle',company:${co.id},enabled:${!co.enabled}})">${co.enabled?'Pause':'Resume'}</button>` : ''}
    </div>`
  }).join('')
  return `<div class="rotationPage">
    <section class="turnHero"><div><small>${turn.focus?'FOCUS':'CURRENT TURN'} · CYCLE ${turn.cycle}</small><h2>${label}</h2>
    ${active ? Math.floor(remaining/60)+' h '+remaining%60+' min remaining' : 'Choose a company and assign its team.'}</div>
    <button onclick="rotationEdit(0)">+ Add company</button></section>
    <div class="turnGrid"><section><h2>Rotation order</h2><p>Companies awaiting setup keep their existing schedules.</p>${rows || '<p>No companies yet.</p>'}</section>${profile}</div>
    <section><details><summary>Idle agent practice · ${rotationData.practice.length}</summary>
    ${rotationData.practice.map(row=>`<p><b>${esc(agents.find(a=>a[0]===row.agent)?.[1])}</b> · ${dt(row.updated)}<br>${esc(row.note)}</p>`).join('') || '<p>Unassigned agents practice when the model is free. Add public feeds under Agents → Idle-agent study.</p>'}</details></section>
    <section><details><summary>Turn history</summary>${history.map(row=>`<p>${esc(rotationCompany(row.company)?.name)} · ${row.mode} · ${dt(row.started)} — ${row.ended?dt(row.ended)+' · '+esc(row.reason):'Active'}</p>`).join('')}</details></section>
  </div>`
}

function rotationDetails(co, agents) {
  const names = Object.fromEntries(agents.map(([id,name])=>[id,name]))
  const strategies = co.strategies.map(s=>`<div class="turnRow"><button class="turnName" onclick="rotationStrategy(${co.id},${s.id})">
    <strong>${esc(s.title)}</strong><span>${esc(s.area)} · ${s.state} · ${esc(s.target)}</span>
    <span>${esc(s.result)} ${s.started?dt(s.started):''} ${s.finished?'— '+dt(s.finished):''}</span></button></div>`).join('')
  const outputs = co.work.map(w=>`<details><summary>${esc(names[w.agent])} · ${esc(w.title)} · ${w.state}</summary><p style="white-space:pre-wrap">${esc(w.result)}</p></details>`).join('')
  return `<section><div class="row"><h2>${esc(co.name)}</h2><button onclick="rotationEdit(${co.id})">Edit profile & team</button></div>
    <p>${esc(co.description)}</p><p>${esc(co.requirements)}</p>
    <p><b>Mailbox</b> ${esc(co.mailbox||'Unset')} · <a href="#/settings" onclick="TAB.settings='logins'">Account vault</a></p>
    <p><b>Marketing</b> ${esc(co.status)} · ${esc(co.platforms.join(', '))} <a href="#/marketing?company=${co.id}">Manage platforms</a></p>
    <details><summary>${co.team.length} assigned agents</summary>${co.team.map(id=>esc(names[id])).join(' · ')}</details>
    ${co.enabled ? `<form class="line" onsubmit="event.preventDefault();rotationSave({sub:'focus',company:${co.id},hours:this.hours.value})">
    <input type=number aria-label="Focus hours" name=hours step=.25 min=.25 max=24 value="${co.hours}" required> hours <button>Focus now</button></form>` : ''}
    ${co.position ? `<div class="row"><h3>Strategies</h3><button onclick="rotationStrategy(${co.id})">+ Strategy</button></div>${strategies}
      <h3>Internal drafts</h3>${outputs||'<p>Set a strategy to Working to queue internal drafts.</p>'}` : ''}
    </section>`
}

function rotationForm(title, html, submit) {
  modal.innerHTML = `<form class="turnForm"><div class="row"><h2>${esc(title)}</h2><button type=button onclick="modal.close()">Close</button></div>
    ${html}<p role=alert></p><button class=blue>Save changes</button></form>`
  modal.querySelector('form').onsubmit = event => {
    event.preventDefault()
    submit(new FormData(event.target))
  }
  modal.showModal()
}

function rotationEdit(id) {
  const co = rotationCompany(id) || {}
  const field = (key,label,type='text',attrs='')=>`<label>${label}<input type="${type}" name="${key}" value="${esc(co[key]??'')}" ${attrs}></label>`
  const area = (key,label)=>`<label>${label}<textarea name="${key}">${esc(co[key])}</textarea></label>`
  const check = (key,label,on)=>`<label><input type=checkbox name="${key}" ${on?'checked':''}> ${label}</label>`
  const team = rotationData.agents.map(([aid,name])=>`<label><input type=checkbox name=team value="${aid}" ${co.team?.includes(aid)?'checked':''}> ${aid} · ${esc(name)}</label>`).join('')
  rotationForm(id?'Company profile':'New company',`
    ${field('name','Company name','text','required')}${field('website','Website')}${field('industry','Industry')}
    ${area('description','What does this company do?')}${area('requirements','What should the team deliver?')}
    ${area('services','Services')}${area('prices','Prices')}${area('voice','Brand voice')}${area('audience','Audience')}${area('goals','Goals')}
    <h3>Work schedule</h3><p>Working strategies generate an internal draft from each selected agent. Marketing campaigns also require an approved profile and enabled platforms.</p><label>Hours per turn<input name=hours type=number min=.25 max=24 step=.25 required value="${co.hours??1}"></label>
    ${check('enabled','Include in rotation',co.enabled)}${check('early','Pass the turn after five idle minutes',co.early??true)}
    <h3>Choose agents</h3><div class=turnTeam>${team}</div>
    <details><summary>Mail profile</summary><p>These settings are saved for planning. The existing outreach mailbox still handles delivery.</p>
    ${field('mailbox','Mail address','email')}${field('sender','Sender name')}${area('postal','Postal address')}
    <label>Daily limit<input name=cap type=number min=0 max=10000 required value="${co.cap??20}"></label>
    ${check('warmup','Warm up sending gradually',co.warmup??true)}${area('optouts','Opt-out addresses')}</details>`,
    form=>rotationSave({...Object.fromEntries(form),sub:'save',company:id,team:form.getAll('team'),
      enabled:form.has('enabled'),early:form.has('early'),warmup:form.has('warmup')}))
}

function rotationStrategy(company,id=0) {
  const s = rotationCompany(company).strategies.find(row=>row.id===id)||{}
  rotationForm('Strategy',`<label>Title<input required name=title value="${esc(s.title)}"></label>
    <label>Area<input name=area value="${esc(s.area||'Sales')}"></label>
    <label>Target<textarea name=target>${esc(s.target)}</textarea></label>
    <label>Status<select name=state>${['Planned','Working','Finished','Dropped'].map(x=>`<option ${x===s.state?'selected':''}>${x}</option>`).join('')}</select></label>
    <label>Result<textarea name=result>${esc(s.result)}</textarea></label>`,
    form=>rotationSave({...Object.fromEntries(form),company,strategy:id,sub:'strategy'}))
}
