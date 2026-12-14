// Settings -> Voices (owner 13 Dec). Voice Library: previews (same sample for every voice), tags, tuning, presets,
// defaults per company + platform + video type, agent suggestions for the owner, consent voices.
// Audio plays through one Audio object outside #view, and slider values live in VTUNE, so the 5-second refresh never cuts them off.
let VC=null,VTUNE={},VF={gender:'female',accent:'',tag:'',engine:'main',q:'',fav:false},VTRY=null,VPLAY=null
const PLAYER=new Audio()
PLAYER.onended=()=>{VPLAY=null;render(true)}
async function vcLoad(){try{VC=await api('voices',{sub:'view'})
  if(VTRY){const j=VC.jobs.find(x=>x.id===VTRY.job);if(j&&j.status!=='Running'){const f=VTRY.file;VTRY=null
    if(j.status==='Failed')toast('Voice job failed: '+j.error);else vPlay(f.replace(/\.wav$/,''),true)}}}catch(e){}}
function vPlay(key,fresh){if(VPLAY===key&&!PLAYER.paused){PLAYER.pause();VPLAY=null;render(true);return}
  PLAYER.src='/voice/'+key+'.wav?t='+(fresh?Date.now():(VC.voices.find(v=>v.key===key)||{}).preview||Date.now());VPLAY=key
  PLAYER.play().catch(()=>{VPLAY=null;toast('No preview yet. Generate the previews first.')});render(true)}
function vTune(key){const v=VC.voices.find(x=>x.key===key);return VTUNE[key]||(VTUNE[key]={speed:1,energy:0.5,pitch:0,energyOk:v&&v.energy})}
function vSet(key,k,val){vTune(key)[k]=+val;const o=document.getElementById(`vo-${k}-${key}`);if(o)o.textContent=vFmt(k,+val)}
function vFmt(k,v){return k==='speed'?v.toFixed(2)+'×':k==='pitch'?(v>0?'+':'')+v+' st':Math.round(v*100)+'%'}
async function vDo(d,msg){try{const r=await api('voices',d);if(msg)toast(msg);await vcLoad();render(true);return r}catch(e){toast(e.message)}}
async function vTry(key){const t=vTune(key);const r=await vDo({sub:'try',voice:key,speed:t.speed,energy:t.energy,pitch:t.pitch},'Rendering · the voice models take the GPU for a few seconds')
  if(r)VTRY={job:r.job,file:r.file}}
async function vTryPreset(id){const p=VC.presets.find(x=>x.id===id);if(p.preview){vPlay('preset-'+id);return}
  const r=await vDo({sub:'try',preset:id,voice:p.voice,speed:p.speed,energy:p.energy,pitch:p.pitch},'Rendering the preset sample');if(r)VTRY={job:r.job,file:r.file}}
function vShown(){const tag=VF.tag,q=VF.q.toLowerCase()
  return VC.voices.filter(v=>!v.hidden&&(!VF.gender||(v.gender_est||v.gender)===VF.gender)&&(!VF.accent||v.accent.startsWith(VF.accent))
    &&(!tag||v.tags.includes(tag)||v.auto_tags.includes(tag))&&(VF.engine==='all'||(VF.engine==='main')===!v.backup)&&(!VF.fav||v.favorite)
    &&(!q||(v.name+' '+v.tags.join(' ')+' '+v.auto_tags.join(' ')).toLowerCase().includes(q)))}
function vCard(v){const t=vTune(v.key),on=VPLAY===v.key&&!PLAYER.paused,eng=v.energy
  const sl=(k,min,max,step,dis,tip)=>`<label class=vsl title="${esc(tip||'')}"><span>${{speed:'Speed',energy:'Energy',pitch:'Pitch'}[k]}</span><input type=range min=${min} max=${max} step=${step} value=${t[k]} ${dis?'disabled':''} oninput="vSet('${v.key}','${k}',this.value)"><b id=vo-${k}-${v.key}>${vFmt(k,t[k])}</b></label>`
  return `<div class="vcard${on?' playing':''}"><div class=vhead><button class="vplay${on?' on':''}" onclick="vPlay('${v.key}')" title="10-second preview" ${v.preview?'':'disabled'}>${on?'❚❚':'▶'}</button>
    <div><b>${esc(v.name)}</b><small>${esc((v.gender_est||v.gender)==='female'?'Female':(v.gender_est||v.gender)==='male'?'Male':'Voice')} · ${esc(v.accent)}${v.grade?' · grade '+esc(v.grade):''}</small></div>
    <button class="vstar${v.favorite?' on':''}" title="Favourite" onclick="vDo({sub:'favorite',voice:'${v.key}',on:${!v.favorite}})">★</button></div>
   <div class=vtags>${v.tags.map(x=>`<span>${esc(x)}</span>`).join('')}${v.auto_tags.map(x=>`<span class=est title="Estimated from the pitch of the preview">${esc(x)}?</span>`).join('')}<button class=vedit onclick="vTags('${v.key}')">Edit tags</button></div>
   ${sl('speed',0.7,1.35,0.01)}${sl('energy',0,1,0.05,!eng,eng?'Expressiveness (Chatterbox exaggeration; Piper variation)':'Kokoro has no energy control. Use an Expressive version.')}${sl('pitch',-4,4,0.5)}
   <div class=btnrow><button onclick="vTry('${v.key}')" ${VC.installed?'':'disabled'}>Try these settings</button><button onclick="vPresetForm(0,'${v.key}')">Save as preset</button></div>
   <small class=muted>${esc(v.note)}${v.credit?' · '+esc(v.credit):''}${v.checks.some(k=>!k.ok)?' · <span class=bad>'+esc(v.checks.filter(k=>!k.ok).map(k=>k.label).join('; '))+'</span>':''}</small></div>`}
function vTags(key){const v=VC.voices.find(x=>x.key===key)
  pop('Tags for '+v.name,`<div class=vtagpick>${VC.tags.map(t=>`<label><input type=checkbox value="${t}" ${v.tags.includes(t)?'checked':''}> ${t}</label>`).join('')}</div>
   <label class=fld>Other tags (comma separated)<input id=vtagx value="${esc(v.tags.filter(t=>!VC.tags.includes(t)).join(', '))}"></label>
   <div class=btnrow><button class=btn id=vtagok>Save tags</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('vtagok').onclick=async()=>{const tags=[...document.querySelectorAll('.vtagpick input:checked')].map(i=>i.value).concat($('#vtagx').value.split(',').map(s=>s.trim()).filter(Boolean))
    popClose();await vDo({sub:'tags',voice:key,tags},'Tags saved')}}
function vPresetForm(id,key){const p=id?VC.presets.find(x=>x.id===id):Object.assign({name:'',note:''},vTune(key),{voice:key}),v=VC.voices.find(x=>x.key===p.voice)
  pop(id?'Edit preset':'Save as preset',`<p class=muted>${esc(v?v.name:p.voice)} · speed ${vFmt('speed',p.speed)} · energy ${vFmt('energy',p.energy)} · pitch ${vFmt('pitch',p.pitch)}</p>
   <label class=fld>Preset name<input id=vpn maxlength=40 value="${esc(p.name)}" placeholder="Bright Host"></label><label class=fld>Note (optional)<input id=vpnote maxlength=200 value="${esc(p.note||'')}" placeholder="Instagram Reels intros"></label>
   <div class=btnrow><button class=btn id=vpok>Save preset</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('vpok').onclick=async()=>{const r=await vDo({sub:'preset',id,name:$('#vpn').value,voice:p.voice,speed:p.speed,energy:p.energy,pitch:p.pitch,note:$('#vpnote').value},'Preset saved');if(r)popClose()}
  $('#vpn').focus()}
function vConsentForm(){pop('Add a voice from a consenting recording',`<p class=muted>Only a recording of someone who gave written permission. No real person's voice is copied without it, and the voice is used only after you approve it here.</p>
   <label class=fld>Voice name<input id=vcl maxlength=40></label><label class=fld>Speaker's full name<input id=vcs maxlength=80></label>
   <label class=fld>Recording (WAV, MP3, FLAC or M4A; 10 to 60 seconds of clear speech)<input type=file id=vca accept=".wav,.mp3,.flac,.m4a"></label>
   <label class=fld>Signed written permission (PDF or photo)<input type=file id=vcp accept=".pdf,.png,.jpg,.jpeg"></label>
   <label class=fld>Permission statement as signed<textarea id=vct rows=3 placeholder="I, ..., give OmniDesk permission to create and use a synthetic voice from my recording for its marketing videos."></textarea></label>
   <div class=btnrow><button class=btn id=vcok>Upload for my approval</button><button onclick="popClose()">Cancel</button></div>`,true)
  const read=f=>new Promise((ok,no)=>{const r=new FileReader();r.onload=()=>ok(r.result);r.onerror=no;r.readAsDataURL(f)})
  document.getElementById('vcok').onclick=async()=>{const a=$('#vca').files[0],p=$('#vcp').files[0];if(!a||!p){toast('Add the recording and the signed permission');return}
    if(a.size>2500000||p.size>2500000){toast('Each file must be under 2.5 MB');return}
    const r=await vDo({sub:'consent',label:$('#vcl').value,speaker:$('#vcs').value,statement:$('#vct').value,audio_name:a.name,audio:await read(a),perm_name:p.name,perm:await read(p)},'Uploaded · approve it below to use it');if(r)popClose()}}
async function vScript(){const c=+$('#vsco').value,topic=$('#vstopic').value,seconds=+$('#vssec').value;if(!topic.trim()){toast('Say what the video is about');return}
  toast('Writing the script…');try{const r=await api('voices',{sub:'script',company:c,topic,seconds});VC.script=r;render(true)}catch(e){toast(e.message)}}
function voicesTab(){if(!VC)return '<div class=empty>Loading…</div>'
  const job=VC.jobs[0],run=job&&job.status==='Running',missing=VC.voices.filter(v=>!v.hidden&&!v.preview).length
  const acc=[...new Set(VC.voices.map(v=>v.accent.split(' ')[0]))],shown=vShown()
  const head=`<div class="card vtop"><div><h3>Voice Library</h3><p class=muted>${VC.counts.female} female and ${VC.counts.male} male voices${VC.voices.some(v=>v.backup)?' (Piper backup voices included)':''}. Every preview reads the same sample so you can compare:</p>
     <blockquote>${esc(VC.sample)}</blockquote>
     <small class=muted>Local and free: Kokoro (Apache-2.0), Chatterbox (MIT, inaudible watermark in every file), Piper backup voices (CC0, public domain or CC BY 4.0 only). Ollama models are unloaded while the voice models use the GPU.</small></div>
    <div class=vjob>${run?`<b>Rendering ${esc(job.label)}…</b><small>The Ollama agents wait until it finishes.</small>`:job?`<small>Last job: ${esc(job.label)} · ${esc(job.status)}${job.error?' · '+esc(job.error):''}</small>`:''}
     <div class=btnrow><button class=btn onclick="vDo({sub:'previews'},'Rendering every preview (about 3 minutes)')" ${run||!VC.installed?'disabled':''}>${missing?`Generate previews (${missing} missing)`:'Regenerate all previews'}</button>
     <button onclick="vDo({sub:'analyse'},'Pitch analysed')" ${run?'disabled':''} title="Estimates gender and pitch-based tags from the previews">Analyse pitch</button></div></div></div>`
  const filt=`<div class="filters vfilt"><input placeholder="Search voices or tags" value="${esc(VF.q)}" oninput="VF.q=this.value;render(true)">
    <select onchange="VF.gender=this.value;render(true)">${[['female','Female'],['male','Male'],['','All voices']].map(([k,n])=>`<option value="${k}" ${VF.gender===k?'selected':''}>${n}</option>`).join('')}</select>
    <select onchange="VF.accent=this.value;render(true)"><option value="">Any accent</option>${acc.map(a=>`<option ${VF.accent===a?'selected':''}>${esc(a)}</option>`).join('')}</select>
    <select onchange="VF.tag=this.value;render(true)"><option value="">Any tag</option>${VC.tags.map(t=>`<option ${VF.tag===t?'selected':''}>${t}</option>`).join('')}</select>
    <select onchange="VF.engine=this.value;render(true)">${[['main','Main library'],['all','Include Piper backup'],['backup','Piper backup only']].map(([k,n])=>`<option value=${k} ${VF.engine===k?'selected':''}>${n}</option>`).join('')}</select>
    <label class=chk><input type=checkbox ${VF.fav?'checked':''} onchange="VF.fav=this.checked;render(true)"> Favourites</label><small class=muted>${shown.length} shown</small></div>`
  const grid=`<div class=vgrid>${shown.map(vCard).join('')||emptyState('No voices match','Change the filters.')}</div>`
  const pres=`<div class=card><h3>Presets</h3><p class=muted>Your tuned versions. "Bright Host" and "Warm Explainer" are starters: try them, tune the voice above and save over them.</p>
    <div class=table><table><thead><tr><th></th><th>Preset</th><th>Voice</th><th>Speed</th><th>Energy</th><th>Pitch</th><th>Note</th><th></th></tr></thead><tbody>${VC.presets.map(p=>{const v=VC.voices.find(x=>x.key===p.voice)
      return `<tr style="cursor:default"><td><button class="vplay sm${VPLAY==='preset-'+p.id&&!PLAYER.paused?' on':''}" onclick="vTryPreset(${p.id})">▶</button></td><td><b>${esc(p.name)}</b>${p.starter?' <small class=muted>starter</small>':''}</td><td>${esc(v?v.name:p.voice)}</td><td>${vFmt('speed',p.speed)}</td><td>${v&&v.energy?vFmt('energy',p.energy):'—'}</td><td>${vFmt('pitch',p.pitch)}</td><td>${esc(p.note)}</td>
       <td class=btnrow><button onclick="vPresetForm(${p.id})">Rename</button><button onclick="vDo({sub:'delete_preset',id:${p.id}},'Preset deleted')">Delete</button></td></tr>`}).join('')}</tbody></table></div></div>`
  const defs=`<div class=card><h3>Default voice per company and platform</h3><p class=muted>Agents use the default, or suggest another voice for a video. A suggestion is used only after you approve it.</p>
    ${VC.companies.map(co=>{const en=(VC.enabled[co.id]||[]).filter(p=>(VC.kinds[p]||[]).length),df=VC.defaults[co.id]||{}
      return `<h4>${esc(co.name)}</h4>${en.length?`<div class=table><table><thead><tr><th>Platform</th><th>Video type</th><th>Default voice</th></tr></thead><tbody>${en.flatMap(p=>VC.kinds[p].map(k=>`<tr style="cursor:default"><td>${esc(VC.platforms[p])}</td><td>${esc(k)}</td>
        <td><select onchange="vDo({sub:'default',company:${co.id},platform:'${p}',kind:'${k}',preset:+this.value},'Default saved')"><option value=0>Not set</option>${VC.presets.map(x=>`<option value=${x.id} ${df[p+'|'+k]===x.id?'selected':''}>${esc(x.name)}</option>`).join('')}</select></td></tr>`)).join('')}</tbody></table></div>`:'<p class=muted>No video platforms turned on for this company yet.</p>'}
       <div class="btnrow vpron"><label class=fld>Say the company name as<input id=vpr${co.id} value="${esc(VC.pron[co.id]||co.name)}"></label><button onclick="vDo({sub:'pron',company:${co.id},say_as:$('#vpr${co.id}').value},'Pronunciation saved')">Save</button>
        <button onclick="vTryText(${co.id})" ${VC.installed?'':'disabled'}>Hear it</button></div>`}).join('')||'<p class=muted>Add a company first.</p>'}</div>`
  const sug=`<div class=card><h3>Voice suggestions from agents</h3>${VC.suggestions.length?`<div class=table><table><thead><tr><th>Item</th><th>Platform</th><th>Suggested</th><th>Why</th><th></th></tr></thead><tbody>${VC.suggestions.map(s=>{const p=VC.presets.find(x=>x.id===s.preset_id),v=VC.voices.find(x=>x.key===s.voice)
      return `<tr style="cursor:default"><td>#${s.content_id} ${esc((s.caption||'').slice(0,60))}</td><td>${esc(VC.platforms[s.platform]||s.platform)}</td><td>${esc(p?p.name:v?v.name:s.voice)}</td><td>${esc(s.reason)}</td>
       <td class=btnrow><button class=btn onclick="vDo({sub:'decide',id:${s.id},decision:'approve'},'Voice approved')">Approve</button><button onclick="vDo({sub:'decide',id:${s.id},decision:'reject'},'Rejected')">Reject</button></td></tr>`}).join('')}</tbody></table></div>`:'<p class=muted>Nothing waiting. Agents 22, 23 and 28 suggest voices here once they make videos.</p>'}</div>`
  const cons=`<div class=card><h3>Consent voices</h3><p class=muted>No cloning of any real person's voice. A voice can be made only from a recording you upload with the speaker's signed written permission, and it is used only after you approve it.</p>
    ${VC.consent.length?`<div class=table><table><thead><tr><th>Voice</th><th>Speaker</th><th>Status</th><th></th></tr></thead><tbody>${VC.consent.map(k=>`<tr style="cursor:default"><td>${esc(k.label)}</td><td>${esc(k.speaker)}</td><td>${esc(k.status)}</td>
      <td class=btnrow>${k.status!=='Approved'?`<button class=btn onclick="vDo({sub:'consent_decide',id:${k.id},decision:'approve'},'Approved')">Approve</button>`:`<button onclick="vDo({sub:'consent_decide',id:${k.id},decision:'revoke'},'Revoked')">Revoke</button>`}</td></tr>`).join('')}</tbody></table></div>`:''}
    <button onclick="vConsentForm()">Add a voice from a consenting recording</button></div>`
  const sc=VC.script,scr=`<div class=card><h3>Voiceover script helper</h3><p class=muted>Writes for the ear: short sentences, contractions, enthusiasm. Agent 25 checks every script and the finished audio before you see it.</p>
    <div class="btnrow wrap"><select id=vsco>${VC.companies.map(c=>`<option value=${c.id}>${esc(c.name)}</option>`).join('')}</select><input id=vstopic placeholder="What is the video about?" style="flex:1;min-width:220px"><select id=vssec>${[15,30,45,60].map(s=>`<option value=${s} ${s===30?'selected':''}>${s} s</option>`).join('')}</select><button onclick="vScript()">Write script</button></div>
    ${sc?`<blockquote>${esc(sc.script)}</blockquote>${sc.problems.length?`<small class=bad>${esc(sc.problems.join('; '))}</small>`:'<small class=good>Reads naturally out loud.</small>'}`:''}</div>`
  return head+filt+grid+pres+defs+sug+cons+scr}
async function vTryText(cid){const key=(VC.voices.find(v=>v.key==='k-af_heart')||VC.voices[0]).key
  const r=await vDo({sub:'try',voice:key,text:$('#vpr'+cid).value+'.',speed:1,energy:0.5,pitch:0},'Rendering the company name');if(r)VTRY={job:r.job,file:r.file}}
