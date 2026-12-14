// Hand-written SVG charts (no libraries, works offline). Every chart takes real numbers; empty data draws an empty state.
// Calm palette (owner 13 Dec restyle): orange, sage, lavender, tan, grey on light grey
const C={p:'#6f6fae',pink:'#f26b3a',yellow:'#c49a5f',teal:'#6f9a80',green:'#5f8f6f',red:'#d0574a',grey:'#d9d9d9',ink:'#1f1f1f',sub:'#8b8b8b',line:'#ececec',
 orange:'#f26b3a',sage:'#7a9e86',lav:'#a9a9d6',tan:'#b99a74',mute:'#9ea4a8'}
const STAGE_COLORS=['#c4dbc8','#dcc6a8','#c9c9e6','#e8d4b4','#f26b3a','#e8a9a0','#a9c6d6','#b4b4b4','#5f8f6f']
const fmtDay=t=>new Date(t*1000).toLocaleDateString(undefined,{month:'short',day:'numeric'})
const nf=n=>n==null?'—':Number(n).toLocaleString()

function sparkline(vals,color=C.p,w=120,h=36){
  const max=Math.max(1,...vals),n=vals.length
  if(!n)return ''
  const pts=vals.map((v,i)=>[n===1?w/2:i*(w-4)/(n-1)+2,h-4-(v/max)*(h-10)])
  const d=pts.map((p,i)=>(i?'L':'M')+p[0].toFixed(1)+' '+p[1].toFixed(1)).join(' ')
  const id='g'+Math.random().toString(36).slice(2,8)
  return `<svg width=${w} height=${h} viewBox="0 0 ${w} ${h}" aria-hidden=true><defs><linearGradient id=${id} x1=0 x2=0 y1=0 y2=1><stop offset=0 stop-color="${color}" stop-opacity=.28 /><stop offset=1 stop-color="${color}" stop-opacity=0 /></linearGradient></defs>`
   +`<path d="${d} L${pts.at(-1)[0]} ${h} L${pts[0][0]} ${h}Z" fill="url(#${id})"/><path d="${d}" fill=none stroke="${color}" stroke-width=2.2 stroke-linecap=round stroke-linejoin=round /></svg>`
}
function donut(items,size=190,onclick='pickStage'){
  // items: [{label,n,color}]
  const total=items.reduce((a,b)=>a+b.n,0),r=size/2,ri=r*0.62,cx=r,cy=r
  if(!total)return `<svg class=donut width=${size} height=${size} viewBox="0 0 ${size} ${size}"><circle cx=${cx} cy=${cy} r=${(r+ri)/2} fill=none stroke="${C.line}" stroke-width=${r-ri} /><text x=${cx} y=${cy+5} text-anchor=middle font-size=13 fill="${C.sub}">No leads yet</text></svg>`
  let a0=-Math.PI/2,out=''
  const arc=(a,b)=>{const large=b-a>Math.PI?1:0,p=(ang,rad)=>[cx+rad*Math.cos(ang),cy+rad*Math.sin(ang)]
    const [x1,y1]=p(a,r),[x2,y2]=p(b,r),[x3,y3]=p(b,ri),[x4,y4]=p(a,ri)
    return `M${x1} ${y1}A${r} ${r} 0 ${large} 1 ${x2} ${y2}L${x3} ${y3}A${ri} ${ri} 0 ${large} 0 ${x4} ${y4}Z`}
  for(const it of items){if(!it.n)continue;const a1=a0+Math.max(it.n/total*2*Math.PI,0.0001)
    const full=it.n===total
    out+=full?`<circle cx=${cx} cy=${cy} r=${(r+ri)/2} fill=none stroke="${it.color}" stroke-width=${r-ri} style="cursor:pointer" onclick="${onclick}('${it.label}')"><title>${it.label}: ${it.n}</title></circle>`
      :`<path d="${arc(a0,a1-0.012)}" fill="${it.color}" onclick="${onclick}('${it.label}')"><title>${it.label}: ${it.n}</title></path>`;a0=a1}
  return `<svg class=donut width=${size} height=${size} viewBox="0 0 ${size} ${size}" role=img aria-label="Pipeline">${out}<text x=${cx} y=${cy-2} text-anchor=middle font-size=24 font-weight=800 fill="${C.ink}">${nf(total)}</text><text x=${cx} y=${cy+17} text-anchor=middle font-size=11 fill="${C.sub}">companies</text></svg>`
}
let CHARTS={}
function lineChart(id,days,series,h=230){
  // series: [{name,color,values}] · days: day-start timestamps
  CHARTS[id]={days,series}
  const W=720,H=h,L=34,R=10,T=12,B=26,max=Math.max(1,...series.flatMap(s=>s.values)),n=days.length
  const x=i=>L+(n<2?0:i*(W-L-R)/(n-1)),y=v=>T+(H-T-B)*(1-v/max)
  const steps=max<=4?max:4,grid=[...Array(steps+1)].map((_,k)=>Math.round(max*k/steps))
  let g=[...new Set(grid)].map(v=>`<line x1=${L} x2=${W-R} y1=${y(v)} y2=${y(v)} stroke="${C.line}"/><text x=${L-6} y=${y(v)+4} text-anchor=end font-size=10 fill="${C.sub}">${v}</text>`).join('')
  const every=Math.ceil(n/7);g+=days.map((d,i)=>(i%every===0&&n-1-i>=every*.6)||i===n-1?`<text x=${x(i)} y=${H-6} text-anchor=${i===n-1?'end':i===0?'start':'middle'} font-size=10 fill="${C.sub}">${fmtDay(d)}</text>`:'').join('')
  const lines=series.map(s=>{const d=s.values.map((v,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(v).toFixed(1)).join(' ');return `<path d="${d}" fill=none stroke="${s.color}" stroke-width=2.4 stroke-linecap=round stroke-linejoin=round />`}).join('')
  const empty=series.every(s=>s.values.every(v=>!v))?`<text x=${(W+L)/2} y=${H/2} text-anchor=middle font-size=13 fill="${C.sub}">No activity in this period yet</text>`:''
  return `<div class=chart id="${id}"><svg viewBox="0 0 ${W} ${H}" width=100% preserveAspectRatio=none style="height:${H}px" onmousemove="chartHover(event,'${id}')" onmouseleave="chartHover(null,'${id}')" ontouchstart="chartHover(event.touches[0],'${id}')">${g}${lines}${empty}<line class=cur x1=0 x2=0 y1=${T} y2=${H-B} stroke="${C.sub}" stroke-dasharray="3 3" opacity=0 /></svg><div class=tip></div></div>`
}
function chartHover(e,id){
  const el=document.getElementById(id);if(!el)return;const tip=el.querySelector('.tip'),cur=el.querySelector('.cur')
  if(!e){tip.style.opacity=0;cur.setAttribute('opacity',0);return}
  const {days,series}=CHARTS[id],svg=el.querySelector('svg'),r=svg.getBoundingClientRect(),W=720,L=34,R=10,n=days.length
  const vx=(e.clientX-r.left)/r.width*W,i=Math.max(0,Math.min(n-1,Math.round((vx-L)/((W-L-R)/Math.max(1,n-1)))))
  const px=L+(n<2?0:i*(W-L-R)/(n-1))
  cur.setAttribute('x1',px);cur.setAttribute('x2',px);cur.setAttribute('opacity',1)
  tip.innerHTML='<b>'+fmtDay(days[i])+'</b><br>'+series.map(s=>`<span style="color:${s.color}">●</span> ${s.name}: <b>${s.values[i]}</b>`).join('<br>')
  tip.style.left=(px/W*r.width)+'px';tip.style.top='40px';tip.style.opacity=1
}
// US state tile grid (each state one square), DC included
const TILES={AK:[0,0],ME:[10,0],VT:[9,1],NH:[10,1],WA:[0,2],ID:[1,2],MT:[2,2],ND:[3,2],MN:[4,2],IL:[5,2],WI:[6,2],MI:[7,2],NY:[8,2],RI:[9,2],MA:[10,2],
 OR:[0,3],NV:[1,3],WY:[2,3],SD:[3,3],IA:[4,3],IN:[5,3],OH:[6,3],PA:[7,3],NJ:[8,3],CT:[9,3],CA:[0,4],UT:[1,4],CO:[2,4],NE:[3,4],MO:[4,4],KY:[5,4],WV:[6,4],VA:[7,4],MD:[8,4],DE:[9,4],
 AZ:[1,5],NM:[2,5],KS:[3,5],AR:[4,5],TN:[5,5],NC:[6,5],SC:[7,5],DC:[8,5],OK:[3,6],LA:[4,6],MS:[5,6],AL:[6,6],GA:[7,6],HI:[0,7],TX:[3,7],FL:[8,7]}
function usMap(counts,onclick='pickState'){
  const max=Math.max(0,...Object.values(counts)),s=46,g=4,W=11*(s+g),H=8*(s+g)
  const col=v=>{if(!v)return '#f4f4f2';const t=Math.sqrt(v/max);const a=[226,236,228],b=[95,143,111];return 'rgb('+a.map((x,k)=>Math.round(x+(b[k]-x)*t)).join(',')+')'}
  return `<svg class=usmap viewBox="0 0 ${W} ${H}" width=100% role=img aria-label="Leads by state">`+Object.entries(TILES).map(([st,[cx,cy]])=>{const v=counts[st]||0
    return `<g onclick="${onclick}('${st}')"><rect x=${cx*(s+g)} y=${cy*(s+g)} width=${s} height=${s} rx=8 fill="${col(v)}"><title>${st}: ${v} lead${v===1?'':'s'}</title></rect>`
     +`<text x=${cx*(s+g)+s/2} y=${cy*(s+g)+s/2-1} text-anchor=middle fill="${v&&v/max>.35?'#fff':C.ink}">${st}</text><text x=${cx*(s+g)+s/2} y=${cy*(s+g)+s/2+12} text-anchor=middle font-size=9 fill="${v&&v/max>.35?'#fff':C.sub}" style="font-weight:600">${v||''}</text></g>`}).join('')+'</svg>'
}
function hbars(items,onclick){
  const max=Math.max(1,...items.map(x=>x.n))
  return '<div class=hbars>'+items.map(x=>`<button class=hb onclick="${onclick}('${x.label}')" style="display:grid;grid-template-columns:110px 1fr 50px;gap:10px;align-items:center;width:100%;border:0;background:none;padding:6px 4px;text-align:left;color:inherit"><span>${x.label}</span><span style="height:12px;border-radius:6px;background:#eeeaf9;overflow:hidden"><i style="display:block;height:100%;width:${x.n/max*100}%;background:${x.color};border-radius:6px"></i></span><b style="text-align:right">${nf(x.n)}</b></button>`).join('')+'</div>'
}

// Rounded bar chart (owner 13 Dec): one bar per day, dashed grid, hover shows the day and value
function barChart(id,days,values,color=C.orange,h=210,unit='emails'){
  const W=720,H=h,L=30,R=8,T=14,B=26,n=days.length,max=Math.max(2,...values)
  const steps=max<=4?max:4,grid=[...new Set([...Array(steps+1)].map((_,k)=>Math.round(max*k/steps)))]
  const slot=(W-L-R)/Math.max(1,n),bw=Math.max(3,Math.min(22,slot*.55)),y=v=>T+(H-T-B)*(1-v/max)
  let g=grid.map(v=>`<line x1=${L} x2=${W-R} y1=${y(v)} y2=${y(v)} stroke="#e4e4e4" stroke-dasharray="4 5"/><text x=${L-8} y=${y(v)+4} text-anchor=end font-size=11 fill="${C.sub}">${v}</text>`).join('')
  const every=Math.ceil(n/7)
  g+=days.map((d,i)=>(i%every===0&&n-1-i>=every*.6)||i===n-1?`<text x=${L+slot*i+slot/2} y=${H-6} text-anchor=middle font-size=11 fill="${C.sub}">${fmtDay(d)}</text>`:'').join('')
  const bars=values.map((v,i)=>{const x=L+slot*i+(slot-bw)/2,top=v?y(v):H-B-2,hh=Math.max(2,H-B-top)
    return `<rect x=${x.toFixed(1)} y=${top.toFixed(1)} width=${bw.toFixed(1)} height=${hh.toFixed(1)} rx=${(bw/2).toFixed(1)} fill="${v?color:'#efefef'}"><title>${fmtDay(days[i])}: ${v} ${unit}</title></rect>`}).join('')
  const empty=values.every(v=>!v)?`<text x=${(W+L)/2} y=${H/2} text-anchor=middle font-size=13 fill="${C.sub}">No emails sent in this period yet</text>`:''
  return `<div class=chart id="${id}"><svg viewBox="0 0 ${W} ${H}" width=100% style="height:${H}px" preserveAspectRatio=none role=img aria-label="Outreach activity">${g}${bars}${empty}</svg></div>`
}
// Bubble chart (owner 13 Dec): one circle per pipeline step, area = companies, packed without overlap; legend with counts
function bubbles(items,onclick='pickStage',W=300,H=230){
  const live=items.filter(x=>x.n>0),max=Math.max(1,...live.map(x=>x.n)),rmax=Math.min(W,H)*.36,rmin=13
  const placed=[],out=[]
  const sorted=[...live].sort((a,b)=>b.n-a.n)
  for(const it of sorted){const r=Math.max(rmin,rmax*Math.sqrt(it.n/max))
    let best=null
    if(!placed.length)best={x:r+8,y:H/2}
    else for(let a=0;a<Math.PI*2;a+=Math.PI/36)for(const p of placed){const d=p.r+r+5,x=p.x+Math.cos(a)*d,y=p.y+Math.sin(a)*d
      if(x-r<2||x+r>W-2||y-r<2||y+r>H-2)continue
      if(placed.some(q=>Math.hypot(q.x-x,q.y-y)<q.r+r+4))continue
      const score=Math.hypot(x-placed[0].x,y-placed[0].y);if(!best||score<best.s)best={x,y,s:score}}
    if(!best)continue
    placed.push({...it,r,x:best.x,y:best.y})}
  for(const b of placed){const big=b.r>34
    out.push(`<g style="cursor:pointer" onclick="${onclick}('${b.label}')"><circle cx=${b.x.toFixed(1)} cy=${b.y.toFixed(1)} r=${b.r.toFixed(1)} fill="${b.color}" opacity=.9><title>${b.label}: ${b.n}</title></circle>`
      +(big?`<text x=${b.x.toFixed(1)} y=${(b.y-6).toFixed(1)} text-anchor=middle font-size=12 fill="#3a3a3a">${b.label}</text>`:'')
      +`<text x=${b.x.toFixed(1)} y=${(b.y+(big?18:5)).toFixed(1)} text-anchor=middle font-size=${big?26:13} font-weight=300 fill="#2a2a2a">${nf(b.n)}</text></g>`)}
  const svg=live.length?`<svg class=bubbles viewBox="0 0 ${W} ${H}" width=100% role=img aria-label="Pipeline breakdown">${out.join('')}</svg>`:'<div class=empty><b>No companies yet</b>Discovery fills this in.</div>'
  const legend='<div class=blegend>'+items.map(x=>`<button onclick="${onclick}('${x.label}')"><i style="background:${x.color}"></i><span>${x.label}</span><b>${nf(x.n)}</b></button>`).join('')+'</div>'
  return `<div class=bubblewrap>${svg}${legend}</div>`
}
