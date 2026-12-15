// Home dashboard (owner 14 Dec). Every number follows the company chips at the top: All, or one company.
// Data: api('ui',{sub:'home',company,range}) -> home.dashboard in home.py. Styles: .hm-* in app.css.
let HOMECO=Number(localStorage.getItem('omniHomeCompany'))||0
let HOMERANGE=Number(localStorage.getItem('omniHomeRange'))||14
let HOMED=null, HOMEWEEK='sent'

function hmPick(id){HOMECO=id;localStorage.setItem('omniHomeCompany',id);HOMED=null;render(true);refresh(true)}
function hmRange(n){HOMERANGE=n;localStorage.setItem('omniHomeRange',n);refresh(true)}
function hmWeek(k){HOMEWEEK=k;render(true)}
const hmMoney=v=>'$'+Math.round(v||0).toLocaleString()
const hmCents=v=>{const s=(v||0).toFixed(2).split('.');return `$${Number(s[0]).toLocaleString()}<span class=hm-faint>.${s[1]}</span>`}
const hmDelta=(v,unit='%')=>v==null?'<span class=hm-flat>no earlier data</span>':`<span class="hm-up ${v<0?'down':''}">${v<0?'↓':'↑'} ${Math.abs(v)}${unit}</span>`
const hmDate=ts=>new Date(ts*1000).toLocaleDateString([], {month:'short',day:'numeric'})

function homePage(){
  const D=HOMED
  if(!D)return {html:'<div class=empty>Loading…</div>'}
  const H=D.headline,K=D.cards,co=D.companies
  const chips=`<button class="hm-chip ${!D.company?'on':''}" onclick="hmPick(0)"><span class=hm-av style="background:#cc3f1b">All</span>All companies</button>`
    +co.map(c=>`<button class="hm-chip ${D.company===c.id?'on':''}" onclick="hmPick(${c.id})" title="${esc(c.name)}"><span class=hm-av style="background:${c.color}">${esc(c.initials)}</span>${esc(c.short)}${c.working?'<i class=hm-live title="The agents are working for this company now"></i>':''}</button>`).join('')
  const ranges=[7,14,30,90].map(n=>`<button class="${D.span===n?'on':''}" onclick="hmRange(${n})">${n} days</button>`).join('')

  const hero=`<div class=hm-hero>
    <div class=hm-big><span class=hm-lbl>Pipeline value${D.company?' · '+esc(D.companyName):''}</span>
      <div class=hm-num><b>${hmCents(H.value)}</b>${H.change==null?'':`<span class="hm-tag solid">${H.change<0?'↓':'↑'} ${Math.abs(H.change)}%</span>`}<span class=hm-tag>${H.diff<0?'−':'+'}${hmMoney(Math.abs(H.diff))}</span></div>
      <small>vs ${hmMoney(H.prev)} at ${hmDate(D.period.start)} · open deals only</small></div>
    <div class=hm-cards>
      <div class=hm-kc><small>Top agent</small><b>${K.top?nf(K.top.count):'—'}</b><span>${K.top?`<i class=hm-ag>${esc(K.top.agent)}</i>${esc(K.top.name)}`:'No attributed emails'}</span></div>
      <div class="hm-kc dark"><small>Best deal</small><b>${K.best?hmMoney(K.best.value):'—'}</b><span>${K.best?esc(K.best.name):'No open deals'}</span></div>
      <div class=hm-ks><small>Deals</small><i>${nf(K.deals.n)}</i><span>${K.deals.change>=0?'↑':'↓'} ${Math.abs(K.deals.change)}</span></div>
      <div class="hm-ks sel"><small>Meetings</small><i>${nf(K.meetings.n)}</i><span>${K.meetings.change==null?(K.meetings.n?'new':'—'):(K.meetings.change<0?'↓ ':'↑ ')+Math.abs(K.meetings.change)+'%'}</span></div>
      <div class=hm-ks><small>Reply rate</small><i>${K.replyRate.n}%</i><span>${K.replyRate.change<0?'↓':'↑'} ${Math.abs(K.replyRate.change)} pp</span></div>
    </div></div>`

  const split=D.split.length?`<div class=hm-split>${D.split.map(s=>`<button class="hm-seg ${s.selected?'on':''} ${D.company&&!s.selected?'dim':''}" style="flex:${Math.max(s.pct,1)} 1 0px" onclick="hmPick(${s.id})"><span class=hm-av style="background:${s.color}">${esc(s.initials)}</span><b>${hmMoney(s.value)}</b><small>${s.pct}%</small></button>`).join('')}<button class=hm-dark onclick="go('pipeline')">Details</button></div>`:''

  const chanIco={Direct:['D','#fde8e0','#a8320f'],Enterprise:['E','#ecebf8','#36366f'],Partnerships:['P','#e1f0ee','#1a4d46'],'Public sector':['B','#f8ecdf','#6b3b0c']}
  const channels=`<div class=hm-tile><div class=hm-th><b>By channel</b></div>${D.channels.length?D.channels.slice(0,5).map(c=>{const i=chanIco[c.name]||[c.name[0],'#f1f0ee','#3c3c44']
    return `<div class=hm-row><i class=hm-ico style="background:${i[1]};color:${i[2]}">${esc(i[0])}</i><span>${esc(c.name)}</span><b>${D.channels.some(row=>row.value)?hmMoney(c.value):nf(c.leads)+' leads'}</b><small>${c.pct}%</small></div>`}).join(''):'<div class=hm-none>No leads yet</div>'}</div>`
  const maxS=Math.max(1,...D.sources.map(s=>s.n))
  const sources=`<div class=hm-tile><div class=hm-th><b>Leads found · last ${D.span} days</b></div><div class=hm-bars>${D.sources.length?D.sources.map((s,k)=>`<div class="hm-bar ${k===D.sources.length-1&&D.sources.length>2?'hatch':''}" style="height:${Math.max(18,s.n*100/maxS)}%" title="${esc(s.name)}: ${s.n}"><i class=hm-ico>${esc(s.name[0])}</i><small>${s.n}</small></div>`).join(''):'<div class=hm-none>No new leads in this period</div>'}</div>
    <div class=hm-legend>${D.sources.map(s=>`<span><b>${esc(s.name[0])}</b> ${esc(s.name)}</span>`).join('')}</div></div>`

  const W=D.weekly,key=HOMEWEEK,maxW=Math.max(1,...W.map(w=>w[key])),bw=16,gap=8,cw=W.length*(bw+gap)
  const peaks=[...W.map((w,i)=>[w[key],i])].sort((a,b)=>b[0]-a[0]).slice(0,3).map(x=>x[1])
  const wbars=W.map((w,i)=>{const h=Math.round(w[key]*120/maxW),x=10+i*(bw+gap),y=150-h
    return `<rect x="${x}" y="${y}" width="${bw}" height="${Math.max(h,2)}" rx="4" fill="${i%3===0?'url(#hmh)':i%3===1?'#d8d7d3':'#e3e2df'}"><title>${esc(w.label)}: ${w[key]}</title></rect>`
      +(peaks.includes(i)&&w[key]?`<rect x="${x-10}" y="${y-22}" width="36" height="17" rx="5" fill="#cc3f1b"/><text x="${x+8}" y="${y-10}" fill="#fff" font-size="10" font-weight="600" text-anchor="middle">${w[key]}</text>`:'')}).join('')
  const wlabels=W.filter((w,i)=>i%3===1).map((w,j)=>`<text x="${10+(j*3+1)*(bw+gap)+bw/2}" y="168" font-size="10" fill="#6e6e74" text-anchor="middle">${esc(w.label)}</text>`).join('')
  const outreach=`<div class=hm-tile><div class=hm-th><i class=hm-ico style="background:#fde8e0;color:#a8320f">↗</i><span class=hm-sub>Outreach<b>${esc(D.companyName)}</b></span>
     <div class=hm-seg3>${[['sent','Emails'],['replies','Replies'],['meetings','Meetings']].map(([k,n])=>`<button class="${key===k?'on':''}" onclick="hmWeek('${k}')">${n}</button>`).join('')}</div></div>
    <div class=hm-out><div class=hm-avg><small>Average weekly</small><span>Sent<b>${nf(D.average.sent)}</b></span><span>Replies<b>${nf(D.average.replies)}</b> / ${nf(D.average.sent)}</span><span>Meetings<b>${nf(D.average.meetings)}</b> / ${nf(D.average.replies)}</span></div>
    <svg viewBox="0 0 ${cw+20} 176" class=hm-svg role="img" aria-label="${key} per week, last 12 weeks"><defs><pattern id=hmh width=6 height=6 patternUnits=userSpaceOnUse patternTransform="rotate(45)"><rect width=6 height=6 fill="#efefed"/><line x1=0 y1=0 x2=0 y2=6 stroke="#dcdbd7" stroke-width=2 /></pattern></defs>${wbars}${wlabels}</svg></div></div>`

  const T=D.trend,maxT=Math.max(1,...T.map(t=>t.value)),minT=Math.min(...T.map(t=>t.value),maxT),rng=Math.max(1,maxT-minT)
  const tp=T.map((t,i)=>`${10+i*(480/Math.max(1,T.length-1))},${86-(t.value-minT)*66/rng}`).join(' ')
  const trend=`<svg viewBox="0 0 500 112" class=hm-svg role="img" aria-label="Open pipeline value, last 10 weeks">
    <defs><linearGradient id=hmlg x1=0 x2=1><stop offset=0 stop-color="#e0503a"/><stop offset=".45" stop-color="#e8b33a"/><stop offset=1 stop-color="#3f9a5c"/></linearGradient></defs>
    ${T.map((t,i)=>i%3===0?`<line x1="${10+i*(480/Math.max(1,T.length-1))}" y1="6" x2="${10+i*(480/Math.max(1,T.length-1))}" y2="92" stroke="#ecdcd4" stroke-dasharray="2 4"/><text text-anchor="${i===T.length-1?'end':'start'}" x="${14+i*(480/Math.max(1,T.length-1))}" y="14" font-size="10" fill="#6e6e74">${esc(t.label)}</text>`:'').join('')}
    <polyline fill=none stroke="#a8320f" stroke-width="1.8" stroke-linejoin=round points="${tp}"/><rect x=10 y=98 width=480 height=4 rx=2 fill="url(#hmlg)"/></svg>`
  const byValue=D.channels.some(c=>c.value)
  const channelValue=c=>byValue?hmMoney(c.value):nf(c.leads)+' leads'
  const channelTotal=byValue?hmMoney(H.value):nf(D.channels.reduce((sum,c)=>sum+c.leads,0))+' leads'
  const focus=`<div class=hm-focus><div class=hm-th><b>Work by channel · ${esc(D.companyName)}</b><span class="hm-tag solid">${channelTotal}</span></div>
    <div class=hm-wbc>${D.channels[0]?`<div class=hm-wbig><span>${esc(D.channels[0].name)}</span><div><b>${D.channels[0].pct}%</b> <i>${channelValue(D.channels[0])}</i></div></div>`:''}
      <div class=hm-wlist>${D.channels.slice(1,4).map(c=>`<div><span>${esc(c.name)}</span><b>${c.pct}% <i>${channelValue(c)}</i></b></div>`).join('')}</div></div>
    <b class=hm-small>Pipeline trend</b>${trend}</div>`

  const tb=D.table
  const table=tb.kind==='companies'
    ?`<table class=hm-table><thead><tr><th style="width:30%">Company</th><th style="width:18%">Pipeline</th><th style="width:22%">Leads · qualified</th><th style="width:12%">Reply rate</th><th style="width:18%">Won · not now</th></tr></thead><tbody>${tb.rows.map(r=>`<tr onclick="hmPick(${r.id})" title="Show only ${esc(r.name)}">
        <td><span class=hm-co><span class=hm-av style="background:${r.color}">${esc(r.initials)}</span>${esc(r.name)}${r.working?'<i class=hm-live></i>':''}</span></td><td>${hmMoney(r.pipeline)}</td>
        <td><i class="hm-pill dark">${nf(r.qualified)}</i> <i class=hm-pill>${nf(r.leads)}</i></td><td>${r.rate}%</td><td><i class="hm-pill dark">${nf(r.won)}</i> ${nf(r.lost)}</td></tr>`).join('')||'<tr><td colspan=5 class=hm-none>Add companies in Settings to compare them here.</td></tr>'}</tbody></table>`
    :`<table class=hm-table><thead><tr><th style="width:40%">Biggest open deals</th><th style="width:20%">Value</th><th style="width:25%">Stage</th><th style="width:15%">Score</th></tr></thead><tbody>${tb.rows.map(r=>`<tr>
        <td><b>${esc(r.name)}</b></td><td>${hmMoney(r.value)}</td><td><i class=hm-pill>${esc(r.stage)}</i></td><td>${r.score==null?'—':`<i class="hm-pill dark">${r.score}</i>`}</td></tr>`).join('')||'<tr><td colspan=4 class=hm-none>No open deals for this company yet.</td></tr>'}</tbody></table>`

  return {html:`<div class=hm>
    <div class=hm-top><div class=hm-chips>${chips}</div><div class=hm-range>${ranges}</div></div>
    <h1 class=hm-title>${D.company?esc(D.companyName):'Sales overview'}</h1>
    ${hero}${split}
    <div class=hm-grid><div class=hm-left><div class=hm-two>${channels}${sources}</div>${outreach}</div>
      <div class=hm-right><div class=hm-tableWrap>${table}</div>${focus}</div></div></div>`}
}
const navigationGroups = [
  ['Workspace', ['home','overview','replies','messages']],
  ['Companies', ['rotation']],
  ['Sales', ['leads','pipeline','outreach','meetings','proposals']],
  ['Marketing', ['marketing','reports']],
  ['Agents', ['office','agents','commands','computer']],
  ['Business development', ['procurement','partners']],
  ['System', ['connections','settings']]
]
let navigationSnapshot = null
let navigationKey = ''

async function loadNavigation(){
  if(navigationSnapshot && Date.now()-navigationSnapshot.time < 30000)return
  const info=await api('ui',{sub:'home',company:0,range:14})
  navigationSnapshot={companies:info.companies,working:info.working,time:Date.now()}
}

function companyHome(id){
  menu(false)
  HOMECO=id
  localStorage.setItem('omniHomeCompany',id)
  HOMED=null
  go('home')
}

function dashboardNav(route){
  const info=navigationSnapshot||HOMED
  const companies=info?.companies||[]
  const nav=$('#sidenav')
  const key=JSON.stringify([route,companies,HOMECO,OV.action.counts.approvals])
  if(navigationKey!==key){
    const scroll=nav.querySelector('.designLinks')?.scrollTop||0
    const previous=nav.querySelector('[aria-current=page]')?.dataset.route
    const selected=nav.contains(document.activeElement)?document.activeElement.dataset.route:null
    const rail=[['home','Home','home'],['replies','Inbox','inbox'],['leads','Sales','users'],['marketing','Marketing','send'],['office','Omni Office','gov'],['settings','Settings','gear']]
    const shortcuts=rail.map(([id,title,icon])=>`<button class="${id===route?'on':''}" aria-label="${title}" title="${title}" onclick="go('${id}')">${ico(icon)}</button>`).join('')
    const labels={replies:'Inbox',rotation:'Company rotation',marketing:'Marketing studio',computer:'Computer control',procurement:'Bids & procurement'}
    const links=navigationGroups.map(([name,ids])=>{
      const companyLinks=name==='Companies'?companies.map(c=>`<button class="companyJump ${route==='home'&&HOMECO===c.id?'picked':''}" onclick="companyHome(${c.id})"><i style="background:${c.working?'#2f8a55':'#ccc'}"></i>${esc(c.name)}</button>`).join(''):''
      const pages=ids.map(id=>{
        const name=labels[id]||ROUTES.find(r=>r[0]===id)[1]
        const count=id==='outreach'?OV.action.counts.approvals:0
        return `<a href="#/${id}" data-route="${id}" ${route===id?'aria-current="page"':''}>${esc(name)}${count?`<b title="Awaiting approval">${count}</b>`:''}</a>`
      }).join('')
      return `<div class="navGroup"><strong>${name}</strong>${companyLinks}${pages}</div>`
    }).join('')
    nav.innerHTML=`<div class="designRail">${shortcuts}</div><div class="designLinks"><div class="navBrand">Omni Pro<button type="button" aria-label="Close navigation" onclick="menu(false)">×</button></div>${links}</div>`
    nav.querySelector('.designLinks').scrollTop=scroll
    navigationKey=key
    if(selected)nav.querySelector('[data-route="'+selected+'"]')?.focus({preventScroll:true})
    if(previous!==route){
      const current=nav.querySelector('[aria-current=page]')
      const list=nav.querySelector('.designLinks')
      if(current&&list){
        const top=current.offsetTop
        if(top<list.scrollTop+list.querySelector(".navBrand").offsetHeight || top+current.offsetHeight>list.scrollTop+list.clientHeight)
          list.scrollTop=Math.max(0,top-list.clientHeight/2)
      }
    }
  }
  if(!$('#homeTools'))$('.topbar').insertAdjacentHTML('beforeend',`<div id="homeTools"><button onclick="go('office')" id="teamLive"></button><button aria-label="Add company" title="Add company" onclick="openHomeCompany()">+</button></div>`)
  $('#teamLive').textContent=info?'●  '+info.working+' agents working':'Omni Office'
}

$('#sidenav').addEventListener('click',event=>{
  const link=event.target.closest('a[data-route]')
  if(!link||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return
  event.preventDefault()
  if(link.dataset.route==='home'){
    companyHome(0)
    return
  }
  go(link.dataset.route)
})
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&$('#side').classList.contains('open')){
    menu(false)
    $('.menu').focus()
  }
})
async function openHomeCompany(){
  try{
    rotationData=await api('rotation')
    go('rotation')
    rotationEdit(0)
  }catch(error){toast(error.message)}
}
