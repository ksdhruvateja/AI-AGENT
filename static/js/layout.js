// Keep independent positions while the dashboard polls.
const viewPositions=new Map()
function arrangeWorkspace(view,route){
  const all=s=>Array.from(view.querySelectorAll(s))
  const node=(tag,cls,text)=>{
    const el=document.createElement(tag)
    el.className=cls
    if(text)el.textContent=text
    return el
  }
  const button=(text,fn)=>{
    const el=node('button','',text)
    el.type='button'
    el.onclick=fn
    return el
  }
  if(route==='messages')restoreChat()
  for(const input of all('#leads-q,#ov-q')){
    input.placeholder='Search leads'
    input.setAttribute('aria-label',input.placeholder)
    input.parentElement.append(button('Reset filters',()=>{
      clearTimeout(fTimer)
      Object.assign(qsOf(input.id.split('-')[0]),{q:'',reply:'',state:'',industry:'',stage:'',page:1})
      document.querySelector('#gsearch').value=''
      refresh(true)
    }))
  }
  const cards=all(':scope > .card')
  function sections(items){
    const choices=items.filter(x=>x[1])
    if(choices.length<2)return
    const bar=node('nav','sectionPicker')
    bar.setAttribute('aria-label','Page sections')
    const key=route+' sections '+choices.map(x=>x[0]).join()
    function show(i){
      viewPositions.set(key,i)
      choices.forEach(([,el],j)=>{
        el.classList.toggle('layoutHidden',j!==i)
        bar.children[j].setAttribute('aria-pressed',j===i)
      })
    }
    choices.forEach(([label],i)=>bar.append(button(label,()=>show(i))))
    choices[0][1].before(bar)
    show(viewPositions.get(key)||0)
  }
  if(route==='computer')sections([['Activity',cards[1]],['New task',cards[2]],['History',cards[3]]])
  if(route==='overview'){
    const grids=all(':scope > .g2')
    if(grids.length===2&&cards.length===2)sections([['Performance',grids[0]],['Opportunities',cards[0]],['Follow-up',grids[1]],['Leads',cards[1]]])
  }
  if(route==='reports')sections([['Trends',all(':scope > .g2')[0]],['Cities',cards[0]],['Agent reports',cards[1]],['Performance',all(':scope > section')[0]]])
  if(route==='connections'){
    const grid=all('.gcards')[0]
    if(grid){
      const bar=node('div','sectionPicker')
      grid.before(bar)
      const groups=['All','Email','Scheduling','Social','Tools']
      const list=[...grid.children]
      const types=list.map(x=>{
        const t=x.querySelector('.cardhead')?.textContent||''
        return /mail|spf/i.test(t)?1:/calendar|booking/i.test(t)?2:/social/i.test(t)?3:4
      })
      function filter(k){
        viewPositions.set(route,k)
        list.forEach((x,i)=>x.classList.toggle('layoutHidden',!!k&&types[i]!==k))
        Array.from(bar.children,(b,i)=>b.setAttribute('aria-pressed',k===i))
      }
      groups.forEach((g,i)=>bar.append(button(g,()=>filter(i))))
      filter(viewPositions.get(route)||0)
    }
  }
  if(route==='marketing'&&cards[1]?.querySelector('.cardhead')?.textContent.includes('Production status')){
    const status=node('details','jobSummary')
    status.append(node('summary','','Production status & recent jobs'))
    cards[1].before(status)
    status.append(cards[1])
  }

  if(route==='marketing'){
    const accounts=cards.filter(c=>c.querySelector(':scope > .mkitem'))
    sections(accounts.map(c=>[c.querySelector('.cardhead').innerText.split('\n')[0],c]))
    for(const draft of all('.mkitem')){
      const head=draft.querySelector('.mkhead')
      const preview=draft.querySelector('button[onclick^="mkPreview"]')
      if(head&&preview)head.append(preview)
      const meta=draft.querySelector('dl.mkmeta')
      if(meta){
        const details=node('details','draftInfo')
        details.append(node('summary','','Campaign details'))
        meta.before(details)
        details.append(meta)
      }
    }
  }
  if(route==='replies'){
    const group=all(':scope > div:nth-child(2) > section')
    if(group.length===3)sections([['Reply desk',group[0]],['Conversations',group[1]],['Spam review',group[2]]])
  }
  if(route==='settings'){
    const mail=all('#legacy > section')
    if(mail.length===2&&mail[0].textContent.includes('Gmail'))sections([['Gmail',mail[0]],['Signature',mail[1]]])
  }
  if(route==='rotation'){
    for(const item of all('.turnRow'))item.classList.add('companyEntry')
  }
  if(route==='home'){
    for(const chip of all('.hm-chips button'))chip.setAttribute('aria-pressed',chip.classList.contains('on'))
  }
  // Page only consecutive record groups. Never hide a form or neighboring heading.
  const tab=all('.tabs .on')[0]?.textContent||''
  let group=0
  function paginate(rows,size,host,label){
    const key=[route,tab,group++,label].join('/')
    if(rows.length<=size)return
    const state=viewPositions.get(key)||{page:0,q:''}
    viewPositions.set(key,state)
    const bar=node('div','queueTools')
    host.before(bar)
    const count=node('span','')
    count.setAttribute('aria-live','polite')
    const previous=button('Previous',()=>{state.page--;update()})
    const next=button('Next',()=>{state.page++;update()})
    const search=node('input','')
    search.type='search'
    search.placeholder='Find in '+label
    search.setAttribute('aria-label',search.placeholder)
    search.value=state.q
    search.oninput=()=>{state.q=search.value;state.page=0;update()}
    bar.append(search,count,previous,next)
    function update(){
      const q=state.q.toLowerCase().trim()
      const matches=rows.filter(row=>!q||row.textContent.toLowerCase().includes(q))
      state.page=Math.max(0,Math.min(state.page,Math.ceil(matches.length/size)-1))
      const start=size*state.page,end=Math.min(start+size,matches.length)
      const visible=new Set(matches.slice(start,end))
      rows.forEach(row=>row.classList.toggle('layoutHidden',!visible.has(row)))
      count.textContent=end?(start+1)+'–'+end+' of '+matches.length:'No matches'
      previous.disabled=!start
      next.disabled=end===matches.length
    }
    update()
  }
  const labels={outreach:'outreach',replies:'conversations',partners:'partners',meetings:'requests',proposals:'requests',procurement:'registrations',commands:'commands',messages:'decisions',marketing:'drafts',agents:'agents'}
  if(labels[route]){
    for(const cls of ['cmdrow','mkitem','teamCard','qrow','line']){
      const selector='div.'+cls+(cls==='teamCard'?',button.teamCard':'')
      for(const first of all(selector)){
        if(first.previousElementSibling?.matches(selector)||first.closest('form'))continue
        let rows=[]
        for(let el=first;el?.matches(selector);el=el.nextElementSibling) rows.push(el)
        paginate(rows,cls==='teamCard'?9:cls==='mkitem'?1:cls==='cmdrow'?4:5,cls==='teamCard'?first.parentElement:first,labels[route])
      }
    }
  }
  if(route==='reports')for(const table of all('.table table'))paginate([...table.querySelectorAll('tbody tr')],8,table.parentElement,'report rows')
  for(const tabs of all('.seg.tabs'))for(const b of tabs.querySelectorAll('button'))b.setAttribute('aria-pressed',b.classList.contains('on'))
}