// Omni Office (owner 13 Dec, isometric restyle after omni-office-reference.png): a cutaway office drawn as layered SVG.
// Layers: room (walls, floor, zones, furniture, glass) and agents sorted back to front, then overlays for name tags,
// bubbles, status marks, zone labels, handoff arrows, walkers, confetti and day/night. Live data every 4 s from the
// office feed (real tasks only). No images except the local logo, no libraries, no network beyond /api.
const Office=(()=>{
const K=22,GX=28,GY=31,WH=170,OX=712,OY=200,VW=1358,VH=890      // GY 31: Marketing Studio row along the front (agents 20-28)
const iso=(gx,gy,h=0)=>[OX+(gx-gy)*K,OY+(gx+gy)*K/2-h]
const pt=p=>p[0].toFixed(1)+','+p[1].toFixed(1)
const poly=(ps,fill,extra='')=>`<polygon points="${ps.map(pt).join(' ')}" fill="${fill}" ${extra} />`
const lerp=(a,b,t)=>[a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t]
const C={wallL:'#f7ede3',wallR:'#f2e4d7',floor:'#f6eae1',desk:'#fbf4ec',deskS:'#ead9c7',
 orange:'#ec8a62',peach:'#f6c3a8',lav:'#c9c3ea',sage:'#a9c4a8',sageD:'#6f9a7a',tan:'#d8b994',ink:'#3a3230',glass:'rgba(214,232,240,.32)',glassE:'rgba(255,255,255,.85)'}
const ZONE={memory:{r:[0.6,0.6,8,7.6],tint:'#f1e4d2',acc:C.tan,icon:'book'},discovery:{r:[0.6,8.6,8,15.6],tint:'#e5eedf',acc:C.sage,icon:'search'},
 outreach:{r:[0.6,16.6,8,23.4],tint:'#eee8f5',acc:C.lav,icon:'send'},pipeline:{r:[9,16.6,15,23.4],tint:'#e8f0e4',acc:C.sage,icon:'filter'},
 proposals:{r:[16,16.6,20.6,23.4],tint:'#f9e5da',acc:C.peach,icon:'doc'},mail:{r:[21.6,16.6,27.4,23.4],tint:'#f7f0dc',acc:'#ecd9a4',icon:'mail'},
 partners:{r:[21.6,8.6,27.4,15.6],tint:'#ebe8f6',acc:C.lav,icon:'hand'},analytics:{r:[21.6,0.6,27.4,7.6],tint:'#f9e1d4',acc:C.orange,icon:'chart'},
 lounge:{r:[9.5,3,20.5,14.5],tint:'#f6dfd0',acc:C.orange,icon:'spark'},studio:{r:[0.6,24.8,27.4,30.4],tint:'#fbe9ef',acc:'#e9a8bf',icon:'spark'}}
const HOME={'01':'discovery','02':'discovery','03':'discovery','04':'discovery','06':'outreach','07':'outreach','08':'outreach','05':'pipeline','09':'pipeline','10':'pipeline','17':'pipeline',
 '11':'proposals','18':'proposals','13':'partners','14':'partners','15':'partners','16':'partners','12':'analytics','19':'lounge',
 '20':'studio','21':'studio','22':'studio','23':'studio','24':'studio','25':'studio','26':'studio','27':'studio','28':'studio'}
// Desk seats: gx, gy, orientation ('y': desk along x with the person on +y; 'x': desk along y with the person on +x; 'sofa')
const SEAT={'01':[1.6,9.4,'y'],'02':[4.6,9.4,'y'],'03':[1.6,12.6,'y'],'04':[4.6,12.6,'y'],
 '06':[1.6,17.6,'y'],'07':[4.6,17.6,'y'],'08':[1.6,20.8,'y'],
 '05':[9.8,17.6,'y'],'09':[12.4,17.6,'y'],'10':[9.8,20.8,'y'],'17':[12.4,20.8,'y'],
 '11':[16.6,17.6,'y'],'18':[16.6,20.8,'y'],
 '13':[22.4,9.2,'x'],'14':[22.4,12.4,'x'],'15':[25.2,9.2,'x'],'16':[25.2,12.4,'x'],
 '12':[23.0,3.4,'x'],'19':[14.2,12.55,'sofa'],
 '20':[1.3,25.6,'y'],'21':[4.25,25.6,'y'],'22':[7.2,25.6,'y'],'23':[10.15,25.6,'y'],'25':[13.1,25.6,'y'],'26':[16.05,25.6,'y'],'27':[19,25.6,'y'],'28':[21.95,25.6,'y'],'24':[24.9,25.6,'y']}
const MAILSEAT=[23.2,18.2,'x']          // Agent 09 sits here while it reads replies
const ICON={book:'M3 4h6v16H3zM11 4h6v16h-6zM19 6l2 14',search:'M10 4a6 6 0 1 1 0 12a6 6 0 0 1 0-12zM15 15l5 5',send:'M3 11l18-7-7 18-2-8z',
 filter:'M3 5h18l-7 8v6l-4 2v-8z',doc:'M6 3h9l4 4v14H6zM9 12h7M9 16h7',mail:'M3 6h18v12H3zM3 6l9 7 9-7',hand:'M3 12l4-4 5 3 5-3 4 4-9 7z',
 chart:'M4 20V10M10 20V4M16 20v-7M3 20h18',spark:'M12 3l2.2 6.8L21 12l-6.8 2.2L12 21l-2.2-6.8L3 12l6.8-2.2z'}
const SKIN=['#f3cfb3','#e3b08a','#c98e65','#a8714b','#7d5236','#f0c4a0'],HAIR=['#2f241e','#5a3a24','#8a5a3a','#1e1a18','#b0753d','#3b2b26']
const TOP=['#f3e6d8','#a9c4a8','#c9c3ea','#ec8a62','#6f9a7a','#d8b994','#9fa8c8','#f6c3a8','#7d8ca3']
let svg,feed=null,top=0,topTs=0,raf=0,last=0,timer=0,sel=null,mounted=false,zoom=0
const arrows=[],walkers=[],sparks=[],confetti=[]
const esc2=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'})[c])
function shade(hex,p){const n=parseInt(hex.slice(1),16),f=v=>Math.max(0,Math.min(255,v+p));return '#'+[f(n>>16),f((n>>8)&255),f(n&255)].map(v=>v.toString(16).padStart(2,'0')).join('')}
// ---------- shapes ----------
function box(gx,gy,w,d,h,z,top,left,right){ // top face plus the two faces the viewer sees (+y front-left, +x front-right)
  const a=iso(gx,gy,z+h),b=iso(gx+w,gy,z+h),c=iso(gx+w,gy+d,z+h),e=iso(gx,gy+d,z+h)
  return poly([e,c,iso(gx+w,gy+d,z),iso(gx,gy+d,z)],left)+poly([b,c,iso(gx+w,gy+d,z),iso(gx+w,gy,z)],right)+poly([a,b,c,e],top)}
function shadow(gx,gy,rx=1.2,ry=.7,o=.12){const [x,y]=iso(gx,gy);return `<ellipse cx=${x.toFixed(1)} cy=${y.toFixed(1)} rx=${(rx*K*1.3).toFixed(1)} ry=${(ry*K*.65).toFixed(1)} fill="#7a5a40" opacity=${o} />`}
function plant(gx,gy,s=1,pot='#fffaf4'){const [x,y]=iso(gx,gy,16*s);let g=shadow(gx,gy,.6*s,.4*s)+box(gx-.35*s,gy-.35*s,.7*s,.7*s,16*s,0,pot,'#efe4d8','#e6d8ca')
  const L=[[-10,-14,13,6,-30],[9,-16,13,6,30],[0,-26,7,15,0],[-14,-4,12,5,-50],[13,-6,12,5,45],[-5,-20,10,5,-12],[6,-22,10,5,14]]
  g+=L.map(([dx,dy,rx,ry,r],i)=>{const cx=(x+dx*s).toFixed(1),cy=(y+dy*s).toFixed(1);return `<ellipse cx=${cx} cy=${cy} rx=${(rx*s).toFixed(1)} ry=${(ry*s).toFixed(1)} transform="rotate(${r} ${cx} ${cy})" fill="${i%2?'#7fa77f':'#5e8c63'}"/>`}).join('')
  return g}
function hanging(gx,gy,h){const [x,y]=iso(gx,gy,h);return `<line x1=${x} y1=${y-30} x2=${x} y2=${y} stroke="#cdb7a0"/>`+[[-9,8,-30],[9,10,30],[0,14,0],[-4,18,-10],[5,20,12]].map(([dx,dy,r])=>`<ellipse cx=${x+dx} cy=${y+dy} rx=9 ry=4 transform="rotate(${r} ${x+dx} ${y+dy})" fill="#6f9a72"/>`).join('')+`<path d="M${x-8} ${y-2}h16l-3 9h-10z" fill="#fffaf4"/>`}
function lamp(gx,gy,h=135){const [x,y]=iso(gx,gy,h),cy=Math.max(4,y-70);return `<g class=lamp><line x1=${x} y1=${cy} x2=${x} y2=${y-8} stroke="#cbb39a" stroke-width=1.2 /><circle class=glow cx=${x} cy=${y} r=34 fill="url(#lampglow)"/><circle cx=${x} cy=${y} r=8 fill="#fff6e6" stroke="#ecd6bb"/></g>`}
function glass(a,b,h=58){const ta=iso(a[0],a[1],h),tb=iso(b[0],b[1],h);return poly([iso(...a),iso(...b),tb,ta],C.glass,`stroke="${C.glassE}" stroke-width=1.2`)+`<line x1=${ta[0]} y1=${ta[1]} x2=${tb[0]} y2=${tb[1]} stroke="#fff" stroke-width=2.5 />`}
function chair(gx,gy,col){return shadow(gx,gy,.5,.35,.1)+box(gx-.35,gy-.35,.7,.7,6,12,col,shade(col,-14),shade(col,-24))+box(gx-.35,gy+.25,.7,.12,18,18,col,shade(col,-14),shade(col,-24))}
// ---------- desk + person ----------
function deskSvg(id,[gx,gy,o]){
  if(o==='sofa')return ''
  const w=o==='y'?2.2:1.1,d=o==='y'?1.1:2.2
  let g=shadow(gx+w/2,gy+d/2,1.5,.8,.1)+box(gx,gy,w,d,3,30,C.desk,C.deskS,'#e2cfbb')+box(gx+.05,gy+.05,.12,.12,30,0,'#e6d3bf','#dcc6af','#d3bca4')
  g+=o==='y'?box(gx+w-.75,gy+.15,.6,.8,28,0,'#f4e8dc','#ead9c7','#e2cfbb'):box(gx+.15,gy+d-.75,.8,.6,28,0,'#f4e8dc','#ead9c7','#e2cfbb')   // drawer pedestal
  const sx=o==='y'?gx+.5:gx+.25,sy=o==='y'?gy+.3:gy+.5          // monitor: the screen faces the person
  const sc=o==='y'?[iso(sx,sy,64),iso(sx+1.2,sy,64),iso(sx+1.2,sy,40),iso(sx,sy,40)]:[iso(sx,sy,64),iso(sx,sy+1.2,64),iso(sx,sy+1.2,40),iso(sx,sy,40)]
  g+=box(o==='y'?sx+.5:sx-.05,o==='y'?sy-.05:sy+.5,.2,.15,7,33,'#d9d4d0','#cfc9c4','#c4beb9')
  g+=poly(sc,'#3d3a44','stroke="#3d3a44" stroke-width=3 stroke-linejoin=round')
  const inner=[lerp(sc[0],sc[2],.06),lerp(sc[1],sc[3],.06),lerp(sc[2],sc[0],.06),lerp(sc[3],sc[1],.06)]
  g+=`<g class=scr>${poly(inner,'#e9ecf6','class=scrbg')}`
  for(let k=0;k<3;k++){const t=.25+k*.22,a=lerp(inner[0],inner[3],t),b=lerp(inner[1],inner[2],t),m=lerp(a,b,.5+k*.13),s=lerp(a,b,.1)
    g+=`<line class="ln l${k}" x1=${s[0].toFixed(1)} y1=${s[1].toFixed(1)} x2=${m[0].toFixed(1)} y2=${m[1].toFixed(1)} stroke="#9aa6d6" stroke-width=2 stroke-linecap=round />`}
  g+='</g>'
  const kb=o==='y'?[gx+.7,gy+.75]:[gx+.65,gy+.7];g+=box(kb[0],kb[1],o==='y'?.8:.3,o==='y'?.25:.8,1.5,33,'#f2efe9','#dcd7cf','#d3cdc4')
  const m=o==='y'?[gx+.2,gy+.75]:[gx+.65,gy+1.85];g+=box(m[0],m[1],.18,.18,7,33,parseInt(id,10)%2?C.orange:'#fffaf4','#e8dccd','#ddcfbe')
  return `<g class=desk data-id="${id}">${g}</g>`}
function look(id){const n=parseInt(id,10)||19;return{skin:SKIN[(n*7)%SKIN.length],hair:HAIR[(n*5)%HAIR.length],top:TOP[n%TOP.length],long:n%3===1,bun:n%5===2}}
function personAt(id,gx,gy,o,seatH=30){ // seated, seen from behind and the side, facing the desk; arms type when working
  const L=look(id),[bx,y]=iso(gx,gy),dir=o==='x'?-1:1,by=y-seatH
  let g=`<rect x=${bx-6+dir*4} y=${by-4} width=12 height=6 rx=3 fill="#5b5562"/>`
  g+=`<path d="M${bx-9} ${by-2} q0 -22 9 -24 q9 2 9 24 z" fill="${L.top}"/>`
  g+=`<path class="arm l" d="M${bx+dir*2} ${by-20} l${dir*10} 7" stroke="${shade(L.top,-18)}" stroke-width=4.5 stroke-linecap=round />`
  g+=`<path class="arm r" d="M${bx-dir*4} ${by-19} l${dir*12} 5" stroke="${shade(L.top,-10)}" stroke-width=4.5 stroke-linecap=round />`
  const hy=by-31
  g+=`<circle cx=${bx} cy=${hy} r=7.5 fill="${L.skin}"/>`
  g+=L.long?`<path d="M${bx-7.8} ${hy+1} a7.8 7.8 0 0 1 15.6 0 v9 q-7.8 4 -15.6 0z" fill="${L.hair}"/>`:`<path d="M${bx-7.8} ${hy+1} a7.8 7.8 0 0 1 15.6 0 q-1 3 -3 4 h-9.6 q-2 -1 -3 -4z" fill="${L.hair}"/>`
  if(L.bun)g+=`<circle cx=${bx-dir} cy=${hy-8} r=3.6 fill="${L.hair}"/>`
  return g}
function agentSvg(id,seat,key){const [gx,gy,o]=seat
  const px=o==='sofa'?gx:o==='y'?gx+1.1:gx+1.8,py=o==='sofa'?gy:o==='y'?gy+1.8:gy+1.1
  const p=(o==='sofa'?'':chair(px,py,ZONE[HOME[id]]?.acc||C.sage))+personAt(id,px,py,o==='sofa'?'y':o,o==='sofa'?17:30)
  const [hx,hy]=iso(px,py)
  return `<g class="ag st-idle" id="${key}" data-id="${id}"><title></title><ellipse class=halo cx=${hx.toFixed(1)} cy=${hy.toFixed(1)} rx=${K*1.2} ry=${K*.6} />${p}</g>`}
function seatOf(id){const d=feed?.desks.find(x=>x.id===id);return id==='09'&&d&&d.kind==='respond'?MAILSEAT:SEAT[id]}
function floorOf(id){if(id==='owner')return iso(15,3);const s=seatOf(id);if(!s)return iso(15,9);const [gx,gy,o]=s
  return o==='sofa'?iso(gx,gy):iso(o==='y'?gx+1.1:gx+1.8,o==='y'?gy+1.8:gy+1.1)}
function headOf(id){if(id==='owner')return iso(15,0,120);const [x,y]=floorOf(id);return [x,y-(seatOf(id)?.[2]==='sofa'?48:61)]}
// ---------- room ----------
function room(){
  const parts=[]   // [depth, svg] drawn back to front
  let s=`<defs><radialGradient id=lampglow><stop offset=0 stop-color="#fff1cf" stop-opacity=.85 /><stop offset=1 stop-color="#fff1cf" stop-opacity=0 /></radialGradient>
   <filter id=soft x=-20% y=-30% width=140% height=180%><feDropShadow dx=0 dy=3 stdDeviation=3 flood-color="#7a5a40" flood-opacity=.18 /></filter></defs>`
  s+=poly([iso(0,GY),iso(GX,GY),iso(GX,GY,-18),iso(0,GY,-18)],'#efe2d6')+poly([iso(GX,0),iso(GX,GY),iso(GX,GY,-18),iso(GX,0,-18)],'#e7d7c8')
  s+=poly([iso(0,0),iso(GX,0),iso(GX,GY),iso(0,GY)],C.floor)
  s+=poly([iso(0,0),iso(0,GY),iso(0,GY,WH),iso(0,0,WH)],C.wallL)+poly([iso(0,0),iso(GX,0),iso(GX,0,WH),iso(0,0,WH)],C.wallR)
  s+=poly([iso(0,0,WH),iso(0,GY,WH),iso(-.5,GY,WH),iso(-.5,-.5,WH),iso(GX,-.5,WH),iso(GX,0,WH)],'#fffaf5')
  s+=poly([iso(0,GY),iso(-.5,GY),iso(-.5,GY,WH),iso(0,GY,WH)],'#eadbcc')+poly([iso(GX,0),iso(GX,-.5),iso(GX,-.5,WH),iso(GX,0,WH)],'#e3d2c2')
  s+=poly([iso(1.5,0,8),iso(20.5,0,8),iso(20.5,0,WH-6),iso(1.5,0,WH-6)],'#efdcc7')      // warm wood feature wall
  for(let gx=2;gx<20.5;gx+=.55){const a=iso(gx,0,10),b=iso(gx,0,WH-8);s+=`<line x1=${a[0].toFixed(1)} y1=${a[1].toFixed(1)} x2=${b[0].toFixed(1)} y2=${b[1].toFixed(1)} stroke="#e6cfb6" />`}
  s+=poly([iso(21.4,0,8),iso(GX,0,8),iso(GX,0,WH-6),iso(21.4,0,WH-6)],'#f0b49a')       // peach accent wall in Analytics
  for(const [k,z] of Object.entries(ZONE)){const [a,b,c,d]=z.r
    if(k==='lounge'){const [x,y]=iso((a+c)/2,(b+d)/2);s+=`<ellipse cx=${x} cy=${y} rx=${K*6.6} ry=${K*3.3} fill="${z.tint}"/><ellipse cx=${x} cy=${y} rx=${K*5.4} ry=${K*2.7} fill="none" stroke="#efcdb8" stroke-width=2 />`;continue}
    s+=poly([iso(a,b),iso(c,b),iso(c,d),iso(a,d)],z.tint)}
  const shelf=(gx0,gy0,alongY,n)=>{let g='';const cols=['#c98e65','#a9c4a8','#c9c3ea','#ec8a62','#d8b994','#9fa8c8']
    for(let i=0;i<n;i++){const gx=alongY?gx0:gx0+i*1.3,gy=alongY?gy0+i*1.3:gy0
      g+=box(gx,gy,alongY?.55:1.25,alongY?1.25:.55,120,0,'#f3e2cf','#e4c9ad','#dcc0a2')
      for(let r=0;r<5;r++){const z=14+r*22;for(let b=0;b<6;b++){if((i*7+r*3+b)%9===0)continue;const t=b/6,hh=14+(b%3)*2
        const p=alongY?[gx+.56,gy+.1+t*1.05]:[gx+.1+t*1.05,gy+.56],q=alongY?[p[0],p[1]+.14]:[p[0]+.14,p[1]]
        g+=poly([iso(...p,z),iso(...q,z),iso(...q,z+hh),iso(...p,z+hh)],cols[(i+r+b)%6])}}}
    return g}
  parts.push([1,shelf(0,1,true,5)]);parts.push([1.2,shelf(1.6,0,false,2)])
  parts.push([7,box(3.2,3.6,1.6,1.6,14,0,'#f4e4d4','#e8d3be','#ddc6af')+box(3.5,3.9,.5,.4,4,14,'#c98e65','#b47a53','#a86f49')+chair(5.6,4.6,C.tan)]);parts.push([8.6,plant(6.8,1.8,1.1)])
  // wall pieces: sign (logo + Omni Office), wall screen (live numbers), analytics charts, a pinboard in Lead Discovery
  const wall=(gx,h,body,left)=>{const [x,y]=left?iso(0,gx,h):iso(gx,0,h);return `<g transform="matrix(1,${left?-.5:.5},0,1,${x.toFixed(1)},${y.toFixed(1)})">${body}</g>`}
  s+=wall(4.5,WH-14,`<rect x=0 y=0 width=${K*7.8} height=62 rx=14 fill="#f8ecde" filter="url(#soft)"/><image href="/static/img/logo-64.png" x=12 y=12 width=38 height=38 /><text x=60 y=36 font-size=23 font-weight=300 fill="${C.ink}">Omni Office</text><text x=61 y=51 font-size=7.5 letter-spacing=2.4 fill="#9a8574">OmniDesk</text>`)
  s+=wall(12.8,WH-30,`<rect x=0 y=0 width=${K*8} height=112 rx=12 fill="#f3f0fb" stroke="#fff" stroke-width=4 filter="url(#soft)"/><g id=wsnums></g>`)
  s+=wall(22.2,WH-38,`<rect x=0 y=0 width=${K*5.2} height=78 rx=10 fill="#fff" filter="url(#soft)"/><g id=anachart></g>`)
  s+=wall(9.2,WH-46,`<rect x=0 y=0 width=${K*4.6} height=56 rx=8 fill="#fffaf4" stroke="#ecdccb"/>`+[0,1,2,3,4].map(i=>`<rect x=${10+i*18} y=${10+(i%2)*14} width=13 height=13 rx=2 fill="${[C.sage,C.lav,C.peach,'#fff3c4',C.tan][i]}"/>`).join(''),true)
  s+=wall(17.6,WH-46,`<rect x=0 y=0 width=${K*4} height=50 rx=8 fill="#fffaf4" stroke="#ecdccb"/><path d="M12 36l14-10 14 6 16-16 16 8" fill=none stroke="${C.lav}" stroke-width=3 stroke-linecap=round stroke-linejoin=round />`,true)
  // glass partitions on the booth fronts
  parts.push([20.6,glass([0.6,16.2],[8,16.2])]);parts.push([28.4,glass([8.4,16.6],[8.4,23.6])]);parts.push([35,glass([15.5,16.6],[15.5,23.6])])
  parts.push([40,glass([21.1,16.6],[21.1,23.6])]);parts.push([29.8,glass([21.1,8.6],[21.1,15.8])]);parts.push([29.2,glass([21.6,8.2],[27.4,8.2])])
  parts.push([28.6,glass([21.1,0.6],[21.1,7.6],96)]);parts.push([8.2,glass([0.6,8.2],[4,8.2])]);parts.push([40.2,glass([9,16.2],[20.6,16.2],40)]);for(let x=0.6;x<27.3;x+=2.98)parts.push([x+1.5+24.4,glass([x,24.4],[Math.min(27.4,x+2.98),24.4],34)])      // low glass between Pipeline and the Marketing Studio, in short pieces so depth order stays right
  // lounge: curved sofa, pouf, round table, plants
  parts.push([12+12.2,box(11.8,12.2,5.2,.95,12,4,'#f0a07e','#e18a66','#d77c58')]);parts.push([30,box(11.8,12.85,5.2,.4,26,4,'#ec9471','#dc8360','#d27653')])      // sofa facing the screen; back drawn in front of Agent 19
  parts.push([18.9+7.6,box(18.2,6.6,.95,4.6,12,4,'#f0a07e','#e18a66','#d77c58')+box(18.85,6.6,.4,4.6,26,4,'#ec9471','#dc8360','#d27653')])         // side sofa
  parts.push([11.2+9.4,box(10.6,8.8,1.1,1.1,10,0,'#e8c27a','#d9b06a','#cfa45e')])                                                                    // pouf
  {const [x,y]=iso(15.2,9.2);parts.push([24.3,`<ellipse cx=${x} cy=${y+2} rx=46 ry=22 fill="#7a5a40" opacity=.1 /><path d="M${x-42} ${y-16} v12 a42 20 0 0 0 84 0 v-12z" fill="#e8dccd"/><ellipse cx=${x} cy=${y-16} rx=42 ry=20 fill="#fbf6f0" stroke="#efe5d9"/>`+box(14.7,8.6,.5,.4,5,16,'#c9c3ea','#b5aedb','#aaa2d2')])}
  for(const [gx,gy,sc] of [[10.2,4.2,1],[20,5,1.1],[8.4,8.6,1],[1.2,15.2,.9],[7.6,23.2,.9],[14.6,22.8,.8],[20.2,22.8,.9],[27.2,16,.9],[27.2,8.4,1],[27,1.6,1.1],[8.2,1.6,.9],[18.8,13.6,.8]])parts.push([gx+gy,plant(gx,gy,sc)])
  // Mail / Inbox desk with trays; Agent 09 sits here while it reads replies
  parts.push([MAILSEAT[0]+MAILSEAT[1]+.5,deskSvg('mail',MAILSEAT)+box(MAILSEAT[0]+.2,MAILSEAT[1]+1.4,.6,.5,4,33,'#f1e3b8','#e5d39f','#dcc78c')+box(MAILSEAT[0]+.2,MAILSEAT[1]+1.4,.6,.5,4,38,'#fffaf0','#ece2c8','#e2d6b8')])
  parts.push([44.4,chair(25.6,18.8,'#ecd9a4')])
  for(const [id,seat] of Object.entries(SEAT)){const [gx,gy,o]=seat;if(o!=='sofa')parts.push([gx+gy+.5,deskSvg(id,seat)]);parts.push([gx+gy+(o==='sofa'?.4:2.6),agentSvg(id,seat,'p-'+id)])}
  parts.push([MAILSEAT[0]+MAILSEAT[1]+2.6,agentSvg('09',MAILSEAT,'p-09m')])
  parts.sort((a,b)=>a[0]-b[0]);s+=parts.map(p=>p[1]).join('')
  for(const [gx,gy] of [[4,4],[4,12],[4,20],[12,20],[18,20],[24.5,20],[24.5,12],[24.5,4],[14,8],[17,10]])s+=lamp(gx,gy,gx>13&&gx<18?150:132)
  s+=hanging(1.2,1.2,150)+hanging(21,1.0,150)
  return s}
function labels(){let s=''
  for(const [k,z] of Object.entries(ZONE)){const lab=feed?.zones.find(x=>x.key===k)?.label;if(!lab)continue
    const [a,b,c]=z.r,[x,y]=k==='lounge'?iso(15.4,14.9,2):k==='memory'?iso(4.6,4,132):k==='analytics'?iso(24.6,4.2,118):iso((a+c)/2,b+.2,92)
    const w=lab.length*6.7+44,lo=k==='lounge'
    s+=`<g class=zlabel transform="translate(${(x-w/2).toFixed(1)} ${(y-15).toFixed(1)})"><rect width=${w.toFixed(1)} height=30 rx=15 fill="${lo?'#e9906c':'#fffaf6'}" stroke="${lo?'#f6c6ad':'#f0e2d4'}" filter="url(#soft)"/>`
     +`<g transform="translate(11 7) scale(.68)"><path d="${ICON[z.icon]}" fill=none stroke="${lo?'#fff':'#4a3f3a'}" stroke-width=2 stroke-linejoin=round stroke-linecap=round /></g>`
     +`<text x=32 y=19.5 font-size=12 fill="${lo?'#fff':C.ink}">${esc2(lab)}</text></g>`}
  return s}
// ---------- live parts ----------
function wallscreen(){const g=svg.querySelector('#wsnums');if(!g||!feed)return
  const tiles=feed.counters.slice(0,6),W=K*8,tw=(W-20)/3
  let s=tiles.map((t,i)=>{const x=10+(i%3)*tw,y=10+Math.floor(i/3)*40;return `<rect x=${x.toFixed(1)} y=${y} width=${(tw-6).toFixed(1)} height=34 rx=7 fill="#fff"/><text x=${(x+7).toFixed(1)} y=${y+13} font-size=7.5 fill="#8b8296">${esc2(t.label)}</text><text x=${(x+7).toFixed(1)} y=${y+29} font-size=14 font-weight=300 fill="${C.ink}">${t.n}</text>`}).join('')
  const w=feed.whiteboard,k=Math.min(1,w.cap?w.sent/w.cap:0)
  s+=`<text x=10 y=101 font-size=7.5 fill="#8b8296">Sent today ${w.sent} of ${w.cap}</text><rect x=92 y=95 width=${(W-104).toFixed(1)} height=7 rx=3.5 fill="#e4def3"/><rect x=92 y=95 width=${((W-104)*k).toFixed(1)} height=7 rx=3.5 fill="${C.orange}"/>`
  g.innerHTML=s
  const a=svg.querySelector('#anachart');if(a){const v=feed.counters.map(x=>x.n),m=Math.max(1,...v),Wc=K*5.2,bw=(Wc-20)/v.length
    a.innerHTML=`<text x=8 y=14 font-size=7.5 fill="#8b8296">Live counters</text>`+v.map((n,i)=>{const h=Math.max(2,44*n/m);return `<rect x=${(10+i*bw).toFixed(1)} y=${(68-h).toFixed(1)} width=${(bw-5).toFixed(1)} height=${h.toFixed(1)} rx=3 fill="${[C.sage,C.lav,C.orange,C.tan,C.peach,C.sageD][i%6]}"><title>${esc2(feed.counters[i].label)}: ${n}</title></rect>`}).join('')}}
function update(){if(!feed||!svg)return
  let marks=''
  for(const d of feed.desks){const away=d.id==='09'&&d.kind==='respond'
    for(const key of d.id==='09'?['p-09','p-09m']:['p-'+d.id]){const g=document.getElementById(key);if(!g)continue
      g.style.display=(key==='p-09m'?away:key==='p-09'?!away:true)?'':'none';g.setAttribute('class','ag st-'+d.status+(sel===d.id?' sel':''))
      g.querySelector('title').textContent=`${d.id} ${d.name} · ${d.note||d.bubble||d.status}`}
    const dk=svg.querySelector(`.desk[data-id="${d.id}"]`);if(dk)dk.setAttribute('class','desk st-'+(away?'idle':d.status))
    const md=svg.querySelector('.desk[data-id="mail"]');if(md&&d.id==='09')md.setAttribute('class','desk st-'+(away?d.status:'idle'))
    const [x,y]=headOf(d.id)
    const mark={waiting:['?','#e8b04a'],failing:['!','#d0574a'],offline:['zzz','#9a9aa4'],paused:['II','#9a9aa4']}[d.status]
    marks+=`<g class=mk data-id="${d.id}"><g class=tag transform="translate(${(x-13).toFixed(1)} ${(y-30).toFixed(1)})"><rect width=26 height=15 rx=7.5 /><circle cx=6.5 cy=7.5 r=2.6 class="dot ${d.status}"/><text x=11 y=11 font-size=8.5>${d.id}</text></g>`
    if(mark)marks+=`<g class="bad ${d.status}" transform="translate(${(x+18).toFixed(1)} ${(y-34).toFixed(1)})"><circle r=${mark[0].length>1?11:9} fill="${mark[1]}"/><text y=4 text-anchor=middle font-size=${mark[0].length>1?8:12} font-weight=700 fill="#fff">${mark[0]}</text></g>`
    if(d.question)marks+=`<g class=qmark transform="translate(${(x+22).toFixed(1)} ${(y-40).toFixed(1)})"><circle r=11 /><text y=5 text-anchor=middle>?</text><title>Waiting for an answer ${esc2(d.question)}</title></g>`
    if(d.directive)marks+=`<g class=sticky transform="translate(${(x-38).toFixed(1)} ${(y-8).toFixed(1)}) rotate(-6)"><rect width=18 height=16 rx=2 /><path d="M4 6h10M4 10h7"/><title>Standing order ${esc2(d.directive)}</title></g>`
    const b=d.bubble||d.note||''
    if(b){const w=Math.min(200,b.length*5.4+18),bx=Math.max(4,Math.min(VW-w-4,x-w/2))
      marks+=`<g class="bub${d.status==='working'?' on':''}" transform="translate(${bx.toFixed(1)} ${(y-62).toFixed(1)})"><rect width=${w.toFixed(1)} height=20 rx=10 /><path d="M${(x-bx-4).toFixed(1)} 19.5l4 6 4-6z"/><text x=9 y=13.5 font-size=9.5>${esc2(b.length>36?b.slice(0,35)+'…':b)}</text></g>`}
    marks+='</g>'}
  svg.querySelector('#marks').innerHTML=marks
  svg.setAttribute('class','offsvg '+(feed.daypart||'day'))
  wallscreen()}
// ---------- overlay animation ----------
function tick(t){if(!mounted||!document.body.contains(svg)){stop();return}
  raf=requestAnimationFrame(tick);if(t-last<30)return;last=t
  const fx=svg.querySelector('#fx')
  if(!arrows.length&&!walkers.length&&!sparks.length&&!confetti.length){if(fx.childElementCount)fx.innerHTML='';return}
  let s=''
  for(let i=arrows.length-1;i>=0;i--){const a=arrows[i],k=(t-a.t0)/2800;if(k>1){arrows.splice(i,1);continue}if(k<0)continue
    const p=headOf(a.frm),q=headOf(a.to),m=[(p[0]+q[0])/2,Math.min(p[1],q[1])-70],len=Math.hypot(q[0]-p[0],q[1]-p[1])+90,o=k>.85?(1-k)/.15:1
    s+=`<g class=arrow opacity=${o.toFixed(2)}><path d="M${pt(p)} Q${pt(m)} ${pt(q)}" fill=none stroke="${C.orange}" stroke-width=2.5 stroke-linecap=round stroke-dasharray="${len.toFixed(0)}" stroke-dashoffset="${(len*(1-Math.min(1,k*2.2))).toFixed(1)}"/>`
    if(k>.45)s+=`<circle cx=${q[0].toFixed(1)} cy=${q[1].toFixed(1)} r=4 fill="${C.orange}"/>`
    const lw=a.label.length*6+16;s+=`<g transform="translate(${(m[0]-lw/2).toFixed(1)} ${(m[1]+14).toFixed(1)})"><rect width=${lw} height=18 rx=9 fill="${C.orange}"/><text x=8 y=12.5 font-size=9 font-weight=600 fill="#fff" letter-spacing=.5>${esc2(a.label)}</text></g></g>`}
  for(let i=walkers.length-1;i>=0;i--){const w=walkers[i],k=(t-w.t0)/5200;if(k>1){walkers.splice(i,1);continue}if(k<0)continue
    const p=floorOf(w.frm),q=floorOf(w.to),e=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2,x=p[0]+(q[0]-p[0])*e,y=p[1]+(q[1]-p[1])*e+14,sw=Math.sin(t/90)*5,L=look(w.frm)
    s+=`<g class=walker><ellipse cx=${x.toFixed(1)} cy=${y.toFixed(1)} rx=9 ry=3.5 fill="#7a5a40" opacity=.15 /><path d="M${(x-2).toFixed(1)} ${(y-24).toFixed(1)} l${(-sw*.6).toFixed(1)} 24 M${(x+2).toFixed(1)} ${(y-24).toFixed(1)} l${(sw*.6).toFixed(1)} 24" stroke="#5b5562" stroke-width=5 stroke-linecap=round />`
     +`<path d="M${(x-8).toFixed(1)} ${(y-22).toFixed(1)} q0 -22 8 -24 q8 2 8 24z" fill="${L.top}"/><circle cx=${x.toFixed(1)} cy=${(y-53).toFixed(1)} r=7.5 fill="${L.skin}"/><path d="M${(x-7.8).toFixed(1)} ${(y-52).toFixed(1)} a7.8 7.8 0 0 1 15.6 0 q-3 -4 -7.8 -4 q-5 0 -7.8 4z" fill="${L.hair}"/>`
     +`<rect x=${(x+6).toFixed(1)} y=${(y-38+sw*.3).toFixed(1)} width=11 height=13 rx=2 fill="#fffaf0" stroke="#e1c79a"/></g>`
    const lw=w.label.length*6+16;s+=`<g transform="translate(${(x-lw/2).toFixed(1)} ${(y-88).toFixed(1)})"><rect width=${lw} height=17 rx=8.5 fill="#fff" filter="url(#soft)"/><text x=8 y=12 font-size=9 font-weight=600 fill="${C.ink}" letter-spacing=.5>${esc2(w.label)}</text></g>`}
  for(let i=sparks.length-1;i>=0;i--){const p=sparks[i],k=(t-p.t0)/2600;if(k>1){sparks.splice(i,1);continue}if(k<0)continue;const [x,y]=headOf(p.at)
    s+=`<g opacity=${(1-k).toFixed(2)} transform="translate(${(x-38).toFixed(1)} ${(y-74-k*40).toFixed(1)})"><rect width=76 height=20 rx=10 fill="${C.sageD}"/><text x=38 y=14 text-anchor=middle font-size=10 font-weight=700 fill="#fff">${esc2(p.label)}</text></g>`}
  for(let i=confetti.length-1;i>=0;i--){const c=confetti[i];c.y+=c.v;c.x+=Math.sin((t+c.s)/260)*.9;if(c.y>VH){confetti.splice(i,1);continue}
    if(c.y>-10)s+=`<rect x=${c.x.toFixed(1)} y=${c.y.toFixed(1)} width=5 height=8 rx=1.5 fill="${c.col}" transform="rotate(${((t+c.s)/6)%360|0} ${c.x.toFixed(1)} ${c.y.toFixed(1)})"/>`}
  fx.innerHTML=s}
function stop(){cancelAnimationFrame(raf);clearInterval(timer);mounted=false}
// ---------- data ----------
async function pull(){try{const f=await api('office',{since:top,sinceTs:topTs});const now=performance.now()
    if(top){f.handoffs.slice(-6).forEach((h,i)=>{arrows.push({...h,t0:now+i*900});if(walkers.length<3&&h.to!=='owner')walkers.push({frm:h.frm,to:h.to,label:h.label,t0:now+i*900})})
      for(const e of f.events){if(e.kind==='newlead')sparks.push({at:'01',label:'NEW LEAD!',t0:now})
        else if(e.kind==='assign')walkers.push({frm:'19',to:e.to,label:e.label||'ASSIGN TASK',t0:now})
        else if(e.kind==='win')win(e.company)}}
    const first=!feed;top=f.top;topTs=f.now;feed=f;if(first&&svg)svg.querySelector('#labels').innerHTML=labels();update();chrome()}
  catch(e){const p=document.getElementById('offprob');if(p){p.hidden=false;p.textContent='Live feed offline · '+e.message}}}
function win(company){const cols=[C.orange,C.sage,C.lav,C.peach,C.tan,'#f5d76e'];for(let i=0;i<150;i++)confetti.push({x:Math.random()*VW,y:-Math.random()*VH*.8,v:1.2+Math.random()*2.2,s:Math.random()*1000,col:cols[i%cols.length]})
  const b=document.getElementById('offwin');if(b){b.hidden=false;b.textContent='Team win · '+company;setTimeout(()=>{b.hidden=true},9000)}}
function chrome(){if(!feed)return
  const k=document.getElementById('offcount');if(k)k.innerHTML=feed.counters.map(x=>`<span><b>${x.n}</b> ${esc(x.label)}</span>`).join('')
  const p=document.getElementById('offprob');if(p){p.hidden=!feed.problems.length;p.innerHTML='<b>Problems</b>'+feed.problems.map(x=>`<button onclick="Office.select('${x.id}')">${x.id} ${esc(x.name)} · ${esc(x.note)}</button>`).join('')}
  const tm=document.getElementById('offtime');if(tm)tm.textContent=feed.central+' Central · '+feed.daypart
  const list=document.getElementById('offlist');if(list)list.innerHTML=feed.zones.filter(z=>z.agents.length).map(z=>`<h3>${esc(z.label)}</h3>`+z.agents.map(id=>{const d=feed.desks.find(x=>x.id===id);if(!d)return''
    return `<button class="offcard st-${d.status}" onclick="Office.select('${d.id}')"><i>${d.status==='failing'?'!':d.status==='waiting'?'?':d.status==='offline'?'zzz':d.status==='paused'?'II':d.status==='working'?'●':'○'}</i><span><b>${d.id} ${esc(d.name)}</b><small>${esc(d.note||d.bubble||d.status)}</small></span></button>`}).join('')).join('')
  if(sel)panel(sel,true)}
// ---------- side panel ----------
function panelIsBeingEdited(el){const a=document.activeElement;return !!(a&&el&&el.contains(a)&&(/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)||a.isContentEditable))}
async function panel(id,quiet){sel=id;const el=document.getElementById('offpanel');if(!el)return
  // The live office feed refreshes every four seconds. Never replace a side panel
  // while its command field has focus: doing so discards text the owner is typing.
  if(quiet&&panelIsBeingEdited(el))return
  if(!quiet){el.hidden=false;el.innerHTML='<div class=empty>Loading…</div>';update();if(innerWidth<761)el.scrollIntoView({behavior:'smooth',block:'start'})}
  try{const p=await api('office',{sub:'panel',agent:id});if(sel!==id||(quiet&&panelIsBeingEdited(el)))return
    const dk=feed?.desks.find(x=>x.id===id)||{}
    el.innerHTML=`<header><div><small>${esc(dk.status||'')}</small><h2>${p.id} ${esc(p.name)}</h2></div><button class=iconbtn onclick="Office.close()" title="Close">×</button></header>
     ${dk.note?`<div class="offnote st-${dk.status}">${esc(dk.note)}</div>`:''}
     <h4>Thinking</h4><p>${esc(p.thinking)}</p>
     <h4>Doing</h4>${p.doing?`<p><b>${esc(p.doing.task)}</b>${p.doing.step?'<br><small>Step: '+esc(p.doing.step)+'</small>':''}<br><small>${esc(p.doing.input)} → ${esc(p.doing.output)} · ${p.doing.seconds}s</small></p>`:'<p class=muted>Not running a task right now.</p>'}
     <div class=offstats><span>Model <b>${esc(p.model)}</b></span>${p.large?`<span>27B last <b>${Math.round(p.large.last)}s</b>${p.large.outcome==='ok'?'':' → 9B'} · avg ${Math.round(p.large.avg)}s</span>`:''}<span>Done <b>${p.done}</b></span><span>Failed attempts <b>${p.errors}</b></span></div>
     ${dk.question?`<div class=offquestion><b>?</b> Waiting for an answer ${esc(dk.question)} <a href="#/messages" onclick="MSG.thread='${p.id}'">Open chat</a></div>`:''}${dk.directive?`<div class=offsticky>Standing order ${esc(dk.directive)}</div>`:''}${typeof cmdBox==='function'?cmdBox(p.id,'Tell '+p.id+' '+p.name+'…'):''}
     <div class=btnrow><button onclick="Office.ctl('${p.id}','stop')">Pause</button><button onclick="Office.ctl('${p.id}','start')">Resume</button><button onclick="Office.ctl('${p.id}','retry')">Retry</button><button onclick="go('agents')">Open its playbook</button></div>
     <h4>Last 20 actions</h4><ol class=offacts>${p.actions.map(a=>`<li><small>${a.ts?new Date(a.ts*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):''}</small> ${esc(a.kind)} · ${esc(a.what)} <span class="st ${a.state}">${esc(a.state)}</span><br><small>${esc(a.result)}</small></li>`).join('')||'<li class=muted>No actions yet</li>'}</ol>
     <h4>Lessons</h4>${p.lessons.length?'<ul>'+p.lessons.map(l=>`<li>${esc(l.lesson)}</li>`).join('')+'</ul>':'<p class=muted>No lessons recorded yet.</p>'}
     ${p.lastError?`<h4>Last error</h4><p><small>${esc(p.lastError)}</small></p>`:''}`}catch(e){if(!quiet)el.innerHTML='<div class=empty>'+esc(e.message)+'</div>'}}
async function ctl(id,sub){try{await api('agents',{sub,agent:id});toast(sub==='stop'?'Agent paused':sub==='start'?'Agent resumed':'Failed tasks requeued');pull()}catch(e){alert(e.message)}}
// ---------- zoom: phones scroll and zoom the floor, with agent cards below ----------
function setZoom(z){zoom=z;if(!svg)return;const f=document.getElementById('offscroll')
  if(!z){svg.style.width='100%';svg.style.minWidth=innerWidth<761?'820px':'0'}else{svg.style.width=Math.round(VW*z*(innerWidth<761?.68:1))+'px';svg.style.minWidth='0'}
  const lab=document.getElementById('offzl');if(lab)lab.textContent=z?Math.round(z*100)+'%':'Fit'
  if(f&&f.scrollWidth>f.clientWidth)f.scrollLeft=(f.scrollWidth-f.clientWidth)/2}
function size(){setZoom(zoom)}
// ---------- mount ----------
function mount(){const host=document.getElementById('office');if(!host)return
  if(mounted&&document.body.contains(svg))return
  host.innerHTML=`<div class=offtop><div class=offtitle><img src="/static/img/logo-64.png" alt=""><b>Omni Office</b><small id=offtime></small></div><div id=offcount class=offcount></div></div>
   ${typeof cmdBox==='function'?cmdBox('team','Tell the team…'):''}<div id=offprob class=offprob hidden></div><div id=offwin class=offwin hidden></div>
   <div class=offbody><div id=offfloor class=offfloor><div class=offzoom><button onclick="Office.zoom(-1)" aria-label="Zoom out">−</button><button id=offzl onclick="Office.zoom(0)" aria-label="Fit">Fit</button><button onclick="Office.zoom(1)" aria-label="Zoom in">+</button></div>
    <div id=offscroll class=offscroll><svg id=offsvg class=offsvg viewBox="0 0 ${VW} ${VH}" role=img aria-label="Omni Office: an isometric office with one desk per agent"><g id=room>${room()}</g><polygon id=shade points="${[iso(-.5,-.5,WH),iso(GX,-.5,WH),iso(GX,-.5,0),iso(GX,GY,-18),iso(0,GY,-18),iso(-.5,GY,0),iso(-.5,GY,WH)].map(pt).join(' ')}" pointer-events=none /><g id=marks></g><g id=labels></g><g id=fx></g></svg></div>
    <div id=offlist class=offlist></div></div><aside id=offpanel class=offpanel hidden></aside></div>`
  svg=document.getElementById('offsvg')
  svg.addEventListener('click',e=>{const g=e.target.closest('[data-id]');if(g&&/^\d\d$/.test(g.dataset.id))panel(g.dataset.id)})
  svg.addEventListener('mouseover',e=>{const g=e.target.closest('[data-id]');svg.querySelectorAll('.mk.hov').forEach(x=>x.classList.remove('hov'));if(g){const m=svg.querySelector(`.mk[data-id="${g.dataset.id}"]`);if(m)m.classList.add('hov')}})
  window.addEventListener('resize',size);setZoom(0)
  mounted=true;top=0;feed=null;pull();clearInterval(timer);timer=setInterval(()=>{if(!document.hidden)pull()},4000);raf=requestAnimationFrame(tick)}
return{mount,select:id=>panel(id),close:()=>{sel=null;const el=document.getElementById('offpanel');if(el)el.hidden=true;update()},ctl,
  zoom:d=>{const steps=[0,1,1.5,2,3];let i=Math.max(0,steps.indexOf(zoom));i=d===0?0:Math.max(0,Math.min(steps.length-1,i+d));setZoom(steps[i])},
  _room:room,_seats:()=>({SEAT,HOME,MAILSEAT,zones:Object.keys(ZONE)}),_win:win,_replay:n=>{top=Math.max(1,top-n);return pull()},
  _state:()=>({arrows:arrows.length,sparks:sparks.length,walkers:walkers.length,desks:feed?feed.desks.length:0,people:svg?[...svg.querySelectorAll('.ag')].filter(g=>g.style.display!=='none').length:0})}
})()
