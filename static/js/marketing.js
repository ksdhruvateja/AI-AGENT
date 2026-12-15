// Marketing department foundation (step 1): Marketing page (company selector, daily review, calendar, platforms, audit),
// Settings → Companies (onboarding with logo, import from website, assets, approve / pause / archive) and Settings → Logins (vault).
// Forms open in pop-up cards outside #view so the 5-second refresh never clobbers what the owner is typing.
let MK=null,VAULT=null,MKF={company:0,q:'',status:'',platform:'',industry:''},MKCAL={start:0,data:null},MKTAB='review'
const PLAT_COL={instagram:'#c9a0dc',facebook:'#9fb4e6',linkedin:'#8fb3c9',x:'#9a9a9a',reddit:'#f0a98a',youtube:'#ef9a9a',seo:'#a9c4a8'}
const ST_COL={DRAFT:'grey',SUBMITTED_FOR_REVIEW:'yellow',MANAGER_REVIEW:'yellow',MODIFICATIONS_REQUIRED:'yellow',REJECTED:'red',APPROVED:'green',SCHEDULED:'green',PUBLISHING:'yellow',PUBLISHED:'green',PUBLISH_FAILED:'red'}
const human=s=>String(s||'').replaceAll('_',' ').toLowerCase().replace(/^./,m=>m.toUpperCase())

let mkOpenedRoute=''
async function mkLoad(){
  const route=location.hash
  let draft=0
  if(route!==mkOpenedRoute){
    mkOpenedRoute=route
    if(route.startsWith('#/marketing?')){
      const params=new URLSearchParams(route.slice('#/marketing?'.length))
      const company=Number(params.get('company'))
      if(Number.isSafeInteger(company)&&company>0){
        MKF.company=company
        draft=Number(params.get('preview'))
      }
    }
  }
  MK=await api('marketing',{sub:'overview',company:MKF.company,q:MKF.q,status:MKF.status,platform:MKF.platform,industry:MKF.industry})
  if(MKTAB==='calendar')await mkCalLoad()
  if(Number.isSafeInteger(draft)&&draft>0&&location.hash===route)void mkPreview(MKF.company,draft)
}
async function mkCalLoad(){if(!MKCAL.start){const d=new Date();d.setHours(0,0,0,0);d.setDate(d.getDate()-((d.getDay()+6)%7));MKCAL.start=d.getTime()/1000}
  MKCAL.data=await api('marketing',{sub:'calendar',company:MKF.company,platform:MKF.platform,status:MKF.status,start:MKCAL.start,end:MKCAL.start+35*86400})}
// mkDo displays errors and rethrows for callers that depend on its result.
function mkClick(...args){mkDo(...args).catch(()=>{})}
async function mkDo(d,msg){try{const r=await api('marketing',d);if(msg)toast(msg);await mkLoad();render(true);return r}catch(e){toast(e.message);throw e}}

// ---------- pop-up card ----------
function pop(title,body,wide){let el=document.getElementById('mkpop');if(!el){el=document.createElement('div');el.id='mkpop';el.className='cmdcard';document.body.appendChild(el)}
  el.hidden=false;el.innerHTML=`<div class="cmdbox2 ${wide?'wide':''}" role=dialog aria-label="${esc(title)}"><header><h2>${esc(title)}</h2><button class=iconbtn onclick="popClose()" aria-label="Close">×</button></header>${body}</div>`;return el}
document.addEventListener('keydown',event=>{
  if(event.key!=='Escape'||!document.querySelector('#mkpop:not([hidden])')||document.querySelector('dialog[open]'))return
  event.stopImmediatePropagation()
  popClose()
},true)
function popClose(){const el=document.getElementById('mkpop');if(el){el.hidden=true;el.innerHTML=''}}
function askReason(title,label,cb,required=true){pop(title,`<label class=fld>${esc(label)}<textarea id=popreason rows=3 maxlength=500></textarea></label><div class=btnrow><button class=btn id=popok>OK</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('popok').onclick=()=>{const v=document.getElementById('popreason').value.trim();if(required&&!v){toast('Please give a reason');return};popClose();cb(v)};document.getElementById('popreason').focus()}

// ---------- Marketing page ----------
function companyBar(){const C=MK?MK.companies:[]
  return `<div class=filters><input placeholder="Search companies" value="${esc(MKF.q)}" onchange="MKF.q=this.value;mkLoad().then(()=>render(true)).catch(e=>toast(e.message))" aria-label="Search companies">
   <select onchange="MKF.company=+this.value;mkLoad().then(()=>render(true)).catch(e=>toast(e.message))" aria-label="Company"><option value=0>All companies (${C.length})</option>${C.map(c=>`<option value=${c.id} ${MKF.company===c.id?'selected':''}>${esc(c.name)} · ${esc(c.status)}</option>`).join('')}</select>
   <select onchange="MKF.platform=this.value;mkLoad().then(()=>render(true)).catch(e=>toast(e.message))" aria-label="Platform"><option value="">All platforms</option>${Object.entries(MK?MK.platforms:{}).map(([k,n])=>`<option value=${k} ${MKF.platform===k?'selected':''}>${n}</option>`).join('')}</select>
   <select onchange="MKF.status=this.value;mkLoad().then(()=>render(true)).catch(e=>toast(e.message))" aria-label="Status"><option value="">Waiting and scheduled</option>${(MK?MK.statuses:[]).map(s=>`<option value=${s} ${MKF.status===s?'selected':''}>${human(s)}</option>`).join('')}</select>
   <button class="${MK&&MK.pausedAll?'btn':''}" onclick="mkPauseAll()">${MK&&MK.pausedAll?'Resume all publishing':'Pause all publishing'}</button></div>`}
function mkPauseAll(){const on=!MK.pausedAll;askReason(on?'Pause all social publishing':'Resume publishing','Reason (kept in the audit trail)',r=>mkDo({sub:'pause',scope:'all',on,reason:r},on?'All publishing paused':'Publishing resumed'),false)}

function marketingPage(){
  if(!MK)return {html:'<div class=empty>Loading…</div>'}
  if(!MK.companies.length)return {html:card('Which companies should Omni Office manage?',emptyState('No companies yet','Add your first company in Settings → Companies: name, website, logo (required), brand colors, voice and platforms. Agents start only after you approve the profile.')+`<div class=btnrow><button class=btn onclick="TAB.settings='companies';go('settings')">Add a company</button></div>`)}
  const tabs=`<div class="seg tabs">${[['review','Daily review'],['calendar','Calendar'],['insights','SEO & insights'],['audience','Audience & characters'],['platforms','Platforms'],['team','Team'],['audit','Audit trail']].map(([k,n])=>`<button class="${MKTAB===k?'on':''}" onclick="MKTAB='${k}';mkLoad().then(()=>render(true)).catch(e=>toast(e.message))">${n}</button>`).join('')}</div>`
  const S=MK.summary,k=[['Generated (24 h)',S.generated],['Approved',S.approved],['Published',S.published],['Waiting for you',S.awaiting],['Need changes',S.modifications],['Rejected',S.rejected],['Failed',S.failed]]
  const kp=`<div class=mkkpis>${k.map(([n,v])=>`<div><small>${n}</small><b>${v}</b></div>`).join('')}</div>`+(S.companies_without_content&&S.companies_without_content.length?`<p class=muted>No content today: ${S.companies_without_content.map(esc).join(', ')}</p>`:'')
  const body=MKTAB==='review'?reviewView():MKTAB==='calendar'?calendarView():MKTAB==='insights'?insightsView():MKTAB==='audience'?audienceView():MKTAB==='platforms'?platformsView():MKTAB==='team'?teamView():auditView()
  return {html:companyBar()+tabs+card('Today',kp)+(MKTAB==='review'?productionStatusView():'')+body}}

function productionStatusView(){const co=MK.companies.find(x=>x.id===MKF.company),H=MK.hierarchy||{},agents=[...(H.specialists||[]),H.chief,H.monitor].filter(Boolean),jobs=(MK.jobs||[]).filter(j=>!co||j.company_id===co.id)
 const rows=agents.map(a=>`<tr><td><b>${esc(a.id)} ${esc(a.name)}</b></td><td>${esc(a.control==='Stopped'?'Paused':a.status||'Unknown')}${a.task?' · '+esc(a.task):''}</td><td>${a.queue||0}</td><td>${a.last_success?esc(a.last_success):'No completed task recorded'}</td></tr>`).join('')
 const jr=jobs.map(j=>`<tr><td>#${j.id} · ${esc(j.company)}</td><td>${esc(j.agent)} · ${esc(MK.platforms[j.platform]||j.platform)} ${esc(j.format||'draft')}</td><td>${esc(j.status)}${j.content_id?` · <button onclick="mkPreview(${j.company_id},${j.content_id})">Open preview #${j.content_id}</button>`:''}${j.content_status?' · '+esc(j.content_status):''}${j.manager_note?' · '+esc(j.manager_note):''}${j.error?' · '+esc(j.error):''}</td><td>${dt(j.finished||j.started||j.created)}</td></tr>`).join('')
 const enabled=co?Object.entries(co.platforms).filter(([,p])=>p.enabled).map(([p])=>MK.platforms[p]).join(', ')||'no platforms enabled':'Select a company above'
 const active=jobs.filter(j=>['Queued','Running'].includes(j.status))
 const reason=co&&co.status==='Active'?(active.length?`${active.map(j=>'Job #'+j.id+' '+j.status.toLowerCase()).join(', ')}. Review each draft as it becomes ready.`:'No generation task is running. Request a draft or set up a recurring brief.'):'Activate and select a company before asking its marketing agents to create drafts.'
 return card('Production status',`<p><b>${co?esc(co.name):'No company selected'}</b> · ${esc(co?co.status+' · '+co.assets.length+' media assets · '+enabled:enabled)}</p><p class=muted>${esc(reason)} Use Local Reel settings to generate video automatically from new scripts.</p><div class=btnrow><button class=btn onclick="mkDraftForm(${co?co.id:0})" ${co&&co.status==='Active'?'':'disabled'}>Create a post or Reel draft</button><button onclick="MKTAB='team';render(true)">Open agent status</button><button onclick="mkLocalPreferences(${co?co.id:0})" ${co?'':'disabled'}>Local Reel settings</button><button onclick="mkTeach(${co?co.id:0})">Teach agent</button><button onclick="mkRoutine(${co?co.id:0})">Automatic drafts</button></div><h4>Recent generation jobs</h4>${jr?`<div class=table><table><thead><tr><th>Job</th><th>Assigned to</th><th>Status / result</th><th>Updated</th></tr></thead><tbody>${jr}</tbody></table></div>`:'<p class=muted>No marketing generation jobs have been requested yet.</p>'}<h4>Marketing agents · live status</h4><div class=table><table><thead><tr><th>Agent</th><th>State / current work</th><th>Queued</th><th>Last completed task</th></tr></thead><tbody>${rows}</tbody></table></div>`)}

function pill(label,val,good){return `<span class="mkpill ${good===true?'ok':good===false?'no':''}"><small>${label}</small>${esc(val)}</span>`}
function insightsView(){const cid=MKF.company,opts=Object.entries(MK.platforms).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join('')
 return card('Specialist workspace',`<p class=muted>Drafts enter the normal Chief Manager and owner approval queue. SEO crawl is read-only. Platform analytics are marked with their source.</p>
  <div class=btnrow><button class=btn onclick="mkDraftForm(${cid})" ${cid?'':'disabled'}>Create a platform draft</button><button onclick="mkClick({sub:'queue_seo',company:${cid}},'SEO audit queued')" ${cid?'':'disabled'}>Run SEO audit</button><button onclick="mkClick({sub:'monitor',company:${cid}},'Evidence review recorded')" ${cid?'':'disabled'}>Run independent monitor</button></div>
  <h3>SEO audits</h3>${(MK.seoJobs||[]).map(j=>'<p><b>Job #'+j.id+'</b> · '+esc(MK.companies.find(c=>c.id===j.company)?.name||'')+' · '+esc(j.state)+(j.error?' · '+esc(j.error):'')+'</p>').join('')}
  ${MK.seo.length?MK.seo.map(x=>'<details><summary>'+esc(x.url)+' · '+x.score+'/100 technical checks · '+x.findings.pages+' pages · '+dt(x.created)+'</summary><p>'+esc(x.findings.source)+'</p>'+
    (x.findings.findings.length?'<ul>'+x.findings.findings.map(page=>'<li>'+esc(page.url)+' · '+esc(page.issues.join('; '))+'</li>').join('')+'</ul>':'<p>No issues found in the sampled checks.</p>')+'</details>').join(''):'<p class=muted>No audits recorded.</p>'}
  <h3>Unified performance</h3>${MK.analytics.length?`<div class=table><table><thead><tr><th>Day</th><th>Platform</th><th>Followers</th><th>Impressions</th><th>Engagements</th><th>Clicks</th><th>Leads</th></tr></thead><tbody>${MK.analytics.map(x=>`<tr><td>${esc(x.day)}</td><td>${esc(MK.platforms[x.platform]||x.platform)}</td><td>${x.followers}</td><td>${x.impressions}</td><td>${x.engagements}</td><td>${x.clicks}</td><td>${x.leads}</td></tr>`).join('')}</tbody></table></div>`:'<p class=muted>No metrics yet. Add owner-verified numbers with the entry form below.</p>'}
  <div class=btnrow><button onclick="mkMetricForm(${cid})" ${cid?'':'disabled'}>Record verified metrics</button></div>
  <h3>YouTube monetization tracker</h3>${MK.youtube_eligibility?`<p>Expanded YPP: ${MK.youtube_eligibility.expanded?'threshold met':'not yet eligible'} · Ads revenue: ${MK.youtube_eligibility.ads?'threshold met':'not yet eligible'} · ${esc(MK.youtube_eligibility.as_of)}</p><small>${esc(MK.youtube_eligibility.source)}</small>`:'<p class=muted>Select a company to track owner-verified YouTube Studio numbers.</p>'}<button onclick="mkYtMetricForm(${cid})" ${cid?'':'disabled'}>Update YouTube progress</button>
  <h3>Independent checks</h3>${MK.monitors.length?MK.monitors.slice(0,12).map(x=>`<p>${esc(x.severity)} · ${esc(x.subject)} · ${esc(x.evidence)}</p>`).join(''):'<p class=muted>No monitoring records.</p>'}
  <h3>AI brand ambassador</h3>${(MK.ambassadors||[]).filter(x=>x.company_id===cid).map(x=>`<p>${x.enabled?'Enabled':'Off'} · ${esc(x.persona)} · ${x.look_approved?'look approved':''}</p>`).join('')||'<p class=muted>Off by default. No realistic synthetic person is used without an owner approved look and scope.</p>'}<button onclick="mkAmbassadorForm(${cid})" ${cid?'':'disabled'}>Configure owner-approved look</button>`)}
function audienceView(){const cid=MKF.company,P=(MK.personas||[]).filter(x=>x.company_id===cid),R=(MK.research||[]).filter(x=>x.company_id===cid),C=(MK.characters||[]).filter(x=>x.company_id===cid),Q=(MK.quality||[]).filter(x=>x.company_id===cid)
 const personaRows=P.map(x=>`<tr><td>${esc(x.name)}</td><td>${esc(x.customer)}</td><td>${esc(x.problem)}</td><td>${esc(x.goal)}</td><td>${esc(x.evidence)}</td><td>${esc(x.hypotheses)}</td></tr>`).join('')
 const researchRows=R.map(x=>`<tr><td>${esc(x.kind)}</td><td>${esc(x.topic)}</td><td>${esc(x.finding)}</td><td>${esc(x.source||'—')}</td><td>${x.checked?'Source recorded':'Hypothesis'}</td></tr>`).join('')
 const charRows=C.map(x=>`<tr><td>${esc(x.name)} · ${x.adult_age}+</td><td>${esc(x.personality)}</td><td>${esc(x.appearance)}</td><td>${esc(x.voice_profile)}</td><td>${x.reference_approved?'Reference approved':'Reference pending'}</td><td>${esc(x.disclosure)} · ${x.active?'Enabled':'Inactive'}</td></tr>`).join('')
 const qc=Q.map(x=>`<tr><td>${x.content_id||x.asset_id||'—'}</td><td>${x.overall}/100</td><td>${x.calibrated?'Calibrated':'Calibration pending'}</td><td>${x.hard_failures.map(esc).join(', ')||'None recorded'}</td><td>${dt(x.created)}</td></tr>`).join('')
 return `${card('Research & buyer personas',`<p class=muted>Verified facts require a source; hypotheses remain explicitly labeled and are never treated as customer evidence. Research records are per company.</p><div class=btnrow><button class=btn onclick="mkPersonaForm(${cid})" ${cid?'':'disabled'}>Add / update persona</button><button onclick="mkResearchForm(${cid})" ${cid?'':'disabled'}>Add research finding</button></div>${personaRows?`<div class=table><table><thead><tr><th>Persona</th><th>Customer</th><th>Problem</th><th>Goal</th><th>Evidence</th><th>Hypotheses</th></tr></thead><tbody>${personaRows}</tbody></table></div>`:emptyState('No buyer personas recorded','Add a persona for this company; separate verified evidence from hypotheses.')}${researchRows?`<h3>Company research log</h3><div class=table><table><thead><tr><th>Class</th><th>Topic</th><th>Finding</th><th>Source</th><th>State</th></tr></thead><tbody>${researchRows}</tbody></table></div>`:''}`)}${card('Fictional adult character registry',`<p class=muted>Choose a fictional adult presenter in Local Reel settings. The video worker reuses the same reference portrait for that presenter.</p><button class=btn onclick="mkCharacterForm(${cid})" ${cid?'':'disabled'}>Register fictional character</button>${charRows?`<div class=table><table><thead><tr><th>Character</th><th>Personality</th><th>Appearance</th><th>Voice profile</th><th>Reference</th><th>Use</th></tr></thead><tbody>${charRows}</tbody></table></div>`:emptyState('No characters registered','Characters stay inactive until reference, voice, disclosure and commercial-use review is complete.')}`)}${card('Independent content quality calibration',`<p class=muted>Scores are owner-entered and averaged equally; this is a calibration record, not an automated perception model. A pass requires average ≥90, human calibration checked, and no critical failure. This never bypasses the normal publication approval.</p><button onclick="mkQualityForm(${cid})" ${cid?'':'disabled'}>Record independent review</button>${qc?`<div class=table><table><thead><tr><th>Item</th><th>Score</th><th>Calibration</th><th>Critical failures</th><th>When</th></tr></thead><tbody>${qc}</tbody></table></div>`:emptyState('No quality reviews','Record a review for content or an asset.')}`)}`}
function mkPersonaForm(cid){const fields=[['name','Persona name'],['customer','Who is the customer?'],['problem','Problem experienced'],['goal','Desired outcome'],['hesitations','Objections / hesitations'],['trust_factors','Reasons to trust'],['motivators','Action motivators'],['evidence','Verified basis / sources'],['hypotheses','Unverified hypotheses']];pop('Buyer persona',fields.map(([k,n])=>`<label class=fld>${n}<textarea id=mp_${k} rows=2></textarea></label>`).join('')+'<button class=btn id=mpsave>Save company persona</button>',true);$('#mpsave').onclick=()=>{const d={sub:'persona_save',company:cid};fields.forEach(([k])=>d[k]=$('#mp_'+k).value);popClose();mkDo(d,'Persona saved')} }
function mkResearchForm(cid){pop('Company research note',`<label class=fld>Type<select id=mrkind><option value=hypothesis>Hypothesis</option><option value=verified>Verified finding</option></select></label><label class=fld>Topic<input id=mrtopic maxlength=160></label><label class=fld>Finding<textarea id=mrfinding rows=4 maxlength=1800></textarea></label><label class=fld>Source URL or internal record<input id=mrsource maxlength=500 placeholder="https://… or owner:review dated …"></label><button class=btn id=mrsave>Save</button>`);$('#mrsave').onclick=()=>{const d={sub:'research_note',company:cid,kind:$('#mrkind').value,topic:$('#mrtopic').value,finding:$('#mrfinding').value,source:$('#mrsource').value};popClose();mkDo(d,'Research note saved')} }
function mkCharacterForm(cid){const fields=[['name','Character name'],['adult_age','Age (18–100)','number'],['personality','Personality'],['appearance','Appearance / continuity notes'],['voice_profile','Voice profile (licensed asset only)'],['communication','Communication style'],['interests','Interests'],['fashion','Fashion preferences'],['brand','Brand association'],['audience','Target audience'],['reference','Reference / visual description']];pop('Fictional adult character',`<p class=muted>Character will be saved inactive. No real-person resemblance or voice imitation.</p>${fields.map(([k,n,t])=>`<label class=fld>${n}<input id=mc_${k} ${t==='number'?'type=number min=18 max=100':''}></label>`).join('')}<label><input id=mc_refok type=checkbox> I approve this original fictional character reference</label><button class=btn id=mcsave>Save inactive character</button>`,true);$('#mcsave').onclick=()=>{const d={sub:'character_save',company:cid,reference_approved:$('#mc_refok').checked};fields.forEach(([k])=>d[k]=$('#mc_'+k).value);popClose();mkDo(d,'Character saved inactive')} }
function mkQualityForm(cid,contentId=0){const cats=['visual_realism','voice_naturalness','facial_consistency','lip_sync','emotional_connection','storytelling','hook','audience_relevance','brand_consistency','cta','factual_accuracy','originality','technical','platform_compliance','commercial_rights'];pop('Quality review',`<p class=muted>Enter scores based on inspected evidence; do not guess. Average is calculated by the app.</p><label class=fld>Content ID (optional)<input id=mqcontent type=number min=0 value="${contentId||''}"></label><label class=fld>Asset ID (optional)<input id=mqasset type=number min=0></label><div class=grid2>${cats.map(k=>`<label class=fld>${human(k)}<input id=mq_${k} type=number min=0 max=100 value=0></label>`).join('')}</div><label class=fld>Critical failures<textarea id=mqfail placeholder="One per line. Include factual, licensing, identity or anatomical failures."></textarea></label><label><input id=mqcal type=checkbox> Human calibration completed against documented criteria</label><button class=btn id=mqsave>Save quality review</button>`,true);$('#mqsave').onclick=()=>{const d={sub:'quality_review',company:cid,content_id:+$('#mqcontent').value,asset_id:+$('#mqasset').value,human_calibrated:$('#mqcal').checked,hard_failures:$('#mqfail').value.split(/\n/).filter(Boolean),scores:{}};cats.forEach(k=>d.scores[k]=+$('#mq_'+k).value);popClose();mkDo(d,'Quality review recorded')} }
function mkDraftForm(cid){if(!cid){toast('Select one company first');return}const co=MK.companies.find(x=>x.id===cid),enabled=Object.entries(co?.platforms||{}).filter(([,p])=>p.enabled).map(([k])=>k);if(!enabled.length){toast('Enable a platform for this company first');return}const opts=enabled.map(k=>`<option value="${k}">${esc(MK.platforms[k])}</option>`).join('');pop('Create a post or video script',`<label class=fld>Platform<select id=mdplat onchange="mkDraftFormats()">${opts}</select></label><label class=fld>Format<select id=mdformat></select></label><label class=fld>Brief<textarea id=mdbrief maxlength=2000 placeholder="Goal, topic, audience and verified facts or sources"></textarea></label><p class=muted>Starts a tracked task for the matching specialist. Companies with automatic local video enabled render the draft after writing the script. Otherwise use Generate video locally on the draft. Instagram visual posts need approved company media. Nothing is published.</p><div class=btnrow><button class=btn id=mdgo>Create draft</button><button onclick="popClose()">Cancel</button></div>`);mkDraftFormats();document.getElementById('mdgo').onclick=async()=>{const button=document.getElementById('mdgo'),platform=document.getElementById('mdplat').value,format=document.getElementById('mdformat').value,brief=document.getElementById('mdbrief').value;button.disabled=true;button.textContent='Queueing…';try{const job=await api('marketing',{sub:'draft',company:cid,platform,format,brief});toast(`Agent ${job.agent} queued · Job #${job.id}`);await mkLoad();render(true);popClose()}catch(e){toast(e.message);button.disabled=false;button.textContent='Create draft'}}}
function mkDraftFormats(){const p=document.getElementById('mdplat')?.value,s=document.getElementById('mdformat');if(!s)return;const opts=p==='instagram'?['reel','story','carousel','post']:p==='youtube'?['short','video','post']:p==='reddit'?['post','comment','reply']:p==='x'?['post','thread']:['post','carousel','story'];s.innerHTML=opts.map(x=>`<option value="${x}">${x[0].toUpperCase()+x.slice(1)}</option>`).join('')}
function mkMetricForm(cid){if(!cid){toast('Select one company first');return}pop('Record platform metrics',`<label class=fld>Platform<select id=mmplat>${Object.entries(MK.platforms).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join('')}</select></label><label class=fld>Day<input id=mmday type=date value="${new Date().toISOString().slice(0,10)}"></label>${['followers','impressions','engagements','clicks','leads'].map(k=>`<label class=fld>${k}<input id=mm_${k} type=number min=0 value=0></label>`).join('')}<label class=fld>Source<input id=mmsource placeholder="Platform export / owner report"></label><div class=btnrow><button class=btn id=mmgo>Save verified metrics</button></div>`);document.getElementById('mmgo').onclick=()=>{const d={sub:'metrics',company:cid,platform:document.getElementById('mmplat').value,day:document.getElementById('mmday').value,source:document.getElementById('mmsource').value};for(const k of ['followers','impressions','engagements','clicks','leads'])d[k]=Number(document.getElementById('mm_'+k).value);popClose();mkDo(d,'Metrics recorded')}}
function mkYtMetricForm(cid){if(!cid){toast('Select one company first');return}pop('YouTube Partner Program metrics',`<p class=muted>Enter values from YouTube Studio. This records metrics only; it does not apply for monetization.</p><label class=fld>As of<input id=ytday type=date value="${new Date().toISOString().slice(0,10)}"></label>${[['subscribers','Subscribers'],['watch_hours_365','Qualified public watch hours (365 days)'],['shorts_views_90','Qualified Shorts views (90 days)'],['uploads_90','Public uploads (90 days)']].map(([k,n])=>`<label class=fld>${n}<input id=yt_${k} type=number min=0 value=0></label>`).join('')}<label class=fld>Source<input id=ytsource placeholder="YouTube Studio Earn tab"></label><div class=btnrow><button class=btn id=ytgo>Save progress</button></div>`);document.getElementById('ytgo').onclick=()=>{const d={sub:'youtube_metrics',company:cid,day:document.getElementById('ytday').value,source:document.getElementById('ytsource').value};for(const k of ['subscribers','watch_hours_365','shorts_views_90','uploads_90'])d[k]=Number(document.getElementById('yt_'+k).value);popClose();mkDo(d,'YouTube progress saved')}}
function mkAmbassadorForm(cid){if(!cid){toast('Select one company first');return}const cur=(MK.ambassadors||[]).find(x=>x.company_id===cid)||{};pop('AI brand ambassador',`<p class=muted>Off by default. The owner must approve an adult, non-impersonating synthetic look and its use before any agent can use it.</p><label><input id=maon type=checkbox ${cur.enabled?'checked':''}> Enable for this company</label><label class=fld>Type<select id=mapersona>${['female','male','mixed','mascot'].map(x=>`<option ${cur.persona===x?'selected':''}>${x}</option>`).join('')}</select></label><label class=fld>Approved look reference<input id=maref value="${esc(cur.look_ref||'')}" placeholder="Owner-approved reference description"></label><label class=fld>Approved use scope<input id=mascope value="${esc(cur.use_scope||'')}" placeholder="Platforms and content types"></label><label><input id=maapproved type=checkbox ${cur.look_approved?'checked':''}> I approve this exact look and scope</label><div class=btnrow><button class=btn id=masave>Save owner decision</button></div>`);document.getElementById('masave').onclick=()=>{const enabled=document.getElementById('maon').checked,persona=document.getElementById('mapersona').value,look_ref=document.getElementById('maref').value,use_scope=document.getElementById('mascope').value,look_approved=document.getElementById('maapproved').checked;popClose();mkDo({sub:'ambassador',company:cid,enabled,persona,look_ref,use_scope,look_approved,reason:'Owner confirmed in Marketing Studio'},'Ambassador preference saved')}}
function reviewView(){const L=MK.review
  if(!L.length)return card('Drafts and approvals',emptyState('No reviewable content yet','Generation jobs and agent state are shown in Production status above. Finished drafts appear here with Agent, Chief Manager and owner approval status.'))
  const groups={};for(const x of L){const g=x.company+' · '+(MK.platforms[x.platform]||x.platform);(groups[g]=groups[g]||[]).push(x)}
  return Object.entries(groups).map(([g,xs])=>card(esc(g),xs.map(itemCard).join(''),`<small>${xs.length} item${xs.length>1?'s':''}</small>`)).join('')}
function itemCard(x){const id=x.id,c=x.company_id,ready=x.error&&x.error.startsWith('Ready to post')
  const account=MK.companies.find(co=>co.id===c)?.publishing?.[x.platform]
  const media=x.media.length?`<div class=mkmedia>${x.media.length} media file${x.media.length>1?'s':''} from the company library</div>`:''
  return `<div class="mkitem plat-${x.platform}"><div class=mkhead><span class="badge ${ST_COL[x.status]||'grey'}">${x.status==='MANAGER_REVIEW'&&/Approved/.test(x.manager_status)?'Waiting for your approval':human(x.status)}</span><b>#${id} v${x.version}</b><span>${esc(x.ctype)}${x.campaign?' · '+esc(x.campaign):''}</span><small>${x.scheduled?'Scheduled '+dt(x.scheduled):'No time set'}</small></div>
   <div class=mkstatus>${pill('Agent '+esc(x.agent||''),x.prep_status,x.prep_status==='Ready')}${pill('Chief Manager',x.manager_status,/Approved|Overridden/.test(x.manager_status)?true:/Modif/.test(x.manager_status)?false:null)}${pill('You',x.admin_status,/Approved|Delegated/.test(x.admin_status)?true:/Reject/.test(x.admin_status)?false:null)}</div>
   <div class="mkpreview p-${x.platform}"><div class=mkcap>${esc(x.caption)||'<i>No caption</i>'}</div>${media}${x.hashtags?`<div class=mktags>${esc(x.hashtags)}</div>`:''}${x.cta?`<div class=mkcta>${esc(x.cta)}</div>`:''}</div>
   <dl class=mkmeta>${x.objective?`<dt>Objective</dt><dd>${esc(x.objective)}</dd>`:''}${x.audience?`<dt>Audience</dt><dd>${esc(x.audience)}</dd>`:''}${x.reason?`<dt>Why this</dt><dd>${esc(x.reason)}</dd>`:''}${x.revision?`<dt>Requested</dt><dd>${esc(x.revision)}</dd>`:''}</dl>
   ${x.checks.length?`<details><summary>Chief Manager checks (${x.checks.filter(k=>k.ok).length}/${x.checks.length})</summary><ul class=mkchecks>${x.checks.map(k=>`<li class="${k.ok?'':'no'}">${esc(k.label)}</li>`).join('')}</ul></details>`:''}
   ${x.localVideo?`<p>Local video · ${esc(x.localVideo.state)} ${esc(x.localVideo.error||'')}</p>`:''}
   ${x.publishingSteps?.length?'<ul class=mkchecks>'+x.publishingSteps.map(step=>'<li>'+esc(step)+'</li>').join('')+'</ul>':''}
   <p class=muted>${x.gate?'Not publishable yet: '+esc(x.gate):'All approvals met for this exact version'}${ready?' · '+esc(x.error):''}</p>
   <div class="btnrow wrap"><button onclick="mkPreview(${c},${id})">Open preview</button>
    <button class=btn onclick="mkApprove(${c},${id})" ${x.managerApproved&&account&&!x.autoPublishError&&!['PUBLISHED','PUBLISHING','PUBLISH_FAILED'].includes(x.status)?'':'disabled'}>Auto approve</button><button onclick="mkEdit(${c},${id})">Edit</button>
    ${account?`<span>${x.autoPublishError?esc(x.autoPublishError):'Publishes to '+esc(account.account)}</span>`:['linkedin','instagram','facebook','x','youtube','reddit'].includes(x.platform)?`<button onclick="socialConnect(${c},'${x.platform}')">Connect publishing account</button>`:''}
    <button onclick="mkRevise(${c},${id},'regenerate')">Regenerate</button><button onclick="mkRevise(${c},${id},'unique')">Make more unique</button><button onclick="mkRevise(${c},${id},'image')">Change image</button>
    <button onclick="mkRevise(${c},${id},'video')">Change video</button><button onclick="mkTone(${c},${id})">Change tone</button><button onclick="mkRevise(${c},${id},'angle')">Change angle</button>
    <button onclick="askReason('Reject #${id}','Why? The agents learn from it.',r=>mkDo({sub:'decide',company:${c},id:${id},decision:'reject',reason:r},'Rejected'))">Reject</button>
    ${['reel','short','video'].includes(x.ctype)?`<button onclick="mkLocalReel(${c},${id})">Generate video locally</button>`:''}
    <button onclick="mkQualityForm(${c},${id})">Record quality review</button>
    <button onclick="mkManagerReview(${c},${id})">Request manager review</button>
    <button onclick="mkResched(${c},${id},${x.scheduled||0})">Reschedule</button><button onclick="mkClick({sub:'pause',scope:'item',company:${c},id:${id},on:${!x.paused}},'${x.paused?'Resumed':'Paused'}')">${x.paused?'Resume':'Pause'}</button>
    ${ready&&!x.gate?`<button onclick="mkPosted(${c},${id})">Mark posted</button>`:''}</div></div>`}
async function mkManagerReview(c,id){
  const result=await mkDo({sub:'decide',company:c,id,decision:'review'}).catch(()=>null)
  if(!result)return
  toast(result.approved?'Manager approved · waiting for your approval':'Manager requested changes · see the checks on the draft')
}
function mkLocalReel(company,id){
  const chars=(MK.characters||[]).filter(ch=>ch.company_id===company)
  const preferred=MK.reelSettings?.[company]?.character
  pop('Generate video locally',`<label class=fld>Presenter<select id=localPresenter><option value=0>Company visuals</option>${chars.map(ch=>`<option value=${ch.id} ${ch.id===preferred?'selected':''}>${esc(ch.name)}</option>`).join('')}</select></label>
    ${MK.videoRuntime?'':'<p>The job will wait until the local video model is installed.</p>'}
    <button class=btn id=localRender>Queue video</button>`)
  document.getElementById('localRender').onclick=()=>{const character=+$('#localPresenter').value;popClose();mkDo({sub:'render_reel',company,id,character},'Local video queued')}
}
function mkLocalPreferences(company){
  const chars=(MK.characters||[]).filter(ch=>ch.company_id===company)
  const current=MK.reelSettings?.[company]
  pop('Local Reel generation',`<label class=fld>Presenter<select id=localPresenter><option value=0>Company visuals</option>${chars.map(ch=>`<option value=${ch.id} ${ch.id===current?.character?'selected':''}>${esc(ch.name)}</option>`).join('')}</select></label>
    <label><input type=checkbox id=localAuto ${current?.automatic?'checked':''}> Generate video automatically for new video drafts</label>
    <button class=btn id=localSave>Save</button>`)
  document.getElementById('localSave').onclick=()=>{const character=+$('#localPresenter').value,automatic=$('#localAuto').checked;popClose();mkDo({sub:'reel_settings',company,character,automatic},'Local Reel settings saved')}
}
async function mkPreview(company,id){
  try{
    const x=await api('marketing',{sub:'preview',company,id})
    const rendering=['Queued','Waiting for model','Waiting for presenter model','Rendering'].includes(x.localVideo?.state)
    const files=x.attachments.filter(file=>!rendering||file.type!=='video').map(({name,type,url})=>{
      const label=esc(name)
      if(type==='video')return `<figure><video controls playsinline preload="metadata" src="${esc(url)}" style="width:100%;max-height:55vh"></video><figcaption>${label}</figcaption></figure>`
      if(type==='image')return `<figure><img src="${esc(url)}" alt="${label}" style="max-width:100%;max-height:55vh"><figcaption>${label}</figcaption></figure>`
      if(type==='audio')return `<figure><audio controls preload="metadata" src="${esc(url)}"></audio><figcaption>${label}</figcaption></figure>`
      return `<p>${label} · Preview unavailable for this file type</p>`
    }).join('')
    const reel=x.ctype==='reel'||x.ctype==='short'||x.ctype==='video'
    const missing=reel&&!rendering&&!x.attachments.some(file=>file.type==='video')
    const local=x.localVideo?.state==='Done'&&x.attachments.some(file=>file.type==='video')?x.localVideo:null
    const dialog=pop(`Preview · ${x.company} · ${MK.platforms[x.platform]||x.platform} #${x.id}`,`
      ${files}${local?`<p id=previewWatched>${local.watched?'Video watched':'Play the video through to the end, then record your quality review for the Chief Manager.'}</p>`:''}${missing?'<p>No video is attached. This draft contains the script and production brief below.</p>':''}
      ${rendering?'<p>The local agents are rendering the new video. Reopen this preview when the render is ready.</p>':''}
      ${x.localVideo?.state==='Failed'?'<p>The latest render failed. Any video shown here belongs to an earlier render.</p>':''}
      ${x.renderEngine?'<p class=muted>Generated on this computer · '+esc(x.renderEngine)+'</p>':''}
      ${x.publish_title?'<h3>'+esc(x.publish_title)+'</h3>':''}
      <div class="mkpreview p-${esc(x.platform)}"><div class=mkcap style="white-space:pre-wrap">${esc(x.social_caption||x.caption||'')}</div>
      ${x.social_caption?'<details><summary>Spoken script</summary><p style="white-space:pre-wrap">'+esc(x.caption)+'</p></details>':''}
      ${x.hashtags?`<div class=mktags>${esc(x.hashtags)}</div>`:''}${x.cta?`<div class=mkcta>${esc(x.cta)}</div>`:''}</div>`,true)
    if(local){
      const review=document.createElement('button')
      review.textContent='Record quality review'
      review.disabled=!local.watched
      review.onclick=()=>mkQualityForm(company,id)
      dialog.querySelector('#previewWatched')?.after(review)
    }
    if(local&&!local.watched)dialog.querySelector('video')?.addEventListener('ended',async()=>{
      try{
        await api('marketing',{sub:'reel_watched',company,id,job:local.id})
        const label=dialog.querySelector('#previewWatched')
        if(label){
          label.textContent='Video watched'
          if(label.nextElementSibling?.tagName==='BUTTON')label.nextElementSibling.disabled=false
        }
        await mkLoad();render(true)
      }catch(e){toast(e.message)}
    },{once:true})
  }catch(e){toast(e.message)}
}
function mkApprove(c,id){return mkDo({sub:'decide',company:c,id,decision:'auto_approve'},'You approved this version for automatic publishing')}
function socialConnect(cid,platform){
  const help={
    linkedin:'For a personal profile, use a LinkedIn token with OpenID profile access and w_member_social. For a Page, use a token with approved organization administration and w_organization_social access.',
    instagram:'Use a Facebook Page access token for a Page linked to the professional Instagram account. The Meta app needs Instagram content publishing permission.',
    facebook:'Use a Page token with pages_manage_posts and pages_read_engagement. Automatic publishing supports Page text posts, single photos, and Reels.',
    x:'Use an X user OAuth token with users.read, tweet.read and tweet.write. Automatic publishing supports a single text post.',
    youtube:'Use a Google OAuth token with youtube.readonly and youtube.upload from an authorized API project. The connected channel must permit public API uploads.',
    reddit:'Use an approved Reddit Data API user token with identity, read and submit permissions. Automatic publishing supports text posts to the one community you enter.'
  }[platform]
  const target=platform==='linkedin'?'<label class=fld>LinkedIn Page ID (leave blank for your member profile)<input id=socialOrg inputmode=numeric pattern="[0-9]*"></label>':platform==='reddit'?'<label class=fld>Subreddit<input id=socialOrg placeholder="r/community"></label>':''
  pop('Connect '+MK.platforms[platform],`<p>${help}</p>${target}<label class=fld>Provider access token<input id=socialToken type=password autocomplete=off></label>${pinField()}
    <button class=btn id=socialSave>Verify and connect account</button><button onclick="vPin(false)">Set owner PIN</button>`)
  const button=document.getElementById('socialSave')
  button.onclick=async()=>{
    button.disabled=true
    try{
      const result=await api('vault',{sub:'connect_social',company:cid,platform,organization:$('#socialOrg')?.value||'',token:$('#socialToken').value,pin:$('#vpin').value})
      popClose();toast('Connected '+result.account);await mkLoad();render(true)
    }catch(e){toast(e.message);button.disabled=false}
  }
}
function socialControls(c,platform,state){
  if(!state.enabled)return 'Enable this platform for the company first'
  if(!['instagram','linkedin','facebook','x','youtube','reddit'].includes(platform))return 'Automatic publishing unavailable'
  const linked=c.publishing?.[platform]
  return linked
    ? `<b>${esc(linked.account)}</b> <button onclick="socialConnect(${c.id},'${platform}')">Connect another account</button> <button onclick="socialDisconnect(${linked.id})">Disconnect</button>`
    : `<button class=btn onclick="socialConnect(${c.id},'${platform}')">Connect ${esc(MK.platforms[platform])}</button>`
}
function socialDisconnect(id){
  pop('Disconnect publishing account',`${pinField()}<button class=btn id=socialDisconnect>Disconnect</button>`)
  document.getElementById('socialDisconnect').onclick=async()=>{
    try{
      await api('vault',{sub:'disconnect',id,pin:$('#vpin').value})
      popClose();toast('Publishing account disconnected');await mkLoad();render(true)
    }catch(e){toast(e.message)}
  }
}
function mkRevise(c,id,kind,detail){askReason({regenerate:'Regenerate',unique:'Make more unique',image:'Change image',video:'Change video',angle:'Change content angle'}[kind]||kind,'Anything specific? (optional)',r=>mkDo({sub:'revise',company:c,id,kind,detail:r},'Sent back to the specialist'),false)}
function mkTone(c,id){pop('Change tone',`<div class="btnrow wrap">${MK.tones.map(t=>`<button onclick="popClose();mkClick({sub:'revise',company:${c},id:${id},kind:'tone',detail:'${t}'},'Tone change requested')">${t}</button>`).join('')}</div>`)}
function mkEdit(c,id){const x=MK.review.find(r=>r.id===id);if(!x)return
  const attached=new Map(x.media.map(media=>[Number(typeof media==='object'?media?.asset||media?.id:media),media]))
  const company=MK.companies.find(row=>row.id===c)
  const assets=(company?.assets||[]).filter(asset=>asset.kind!=='guideline'||attached.has(asset.id))
  const mediaOptions=assets.map(asset=>`<label><input type=checkbox name=editMedia value="${asset.id}" ${attached.has(asset.id)?'checked':''}> ${esc(asset.name)} · ${esc(asset.kind)}</label>`).join('')
  pop('Edit #'+id,`<p class=muted>Saving creates version ${x.version+1}. Approvals of the current version stop counting and the new version goes back to the Chief Manager.</p>
   <label class=fld>Caption<textarea id=ecap rows=6 maxlength=6000>${esc(x.caption)}</textarea></label>${['reel','short','video'].includes(x.ctype)?'<label class=fld>Social caption<textarea id=esocial rows=3 maxlength=1400>'+esc(x.social_caption||'')+'</textarea></label>':''}<label class=fld>Hashtags<input id=etag value="${esc(x.hashtags)}"></label>
   <label class=fld>Call to action<input id=ecta value="${esc(x.cta)}"></label>
   ${mediaOptions?`<fieldset class=fld><legend>Company media</legend>${mediaOptions}</fieldset>`:'<p class=muted>Add media under Settings → Companies.</p>'}
   <div class=btnrow><button class=btn id=esave>Save new version</button><button onclick="popClose()">Cancel</button></div>`,true)
  document.getElementById('esave').onclick=()=>{const ch={caption:$('#ecap').value,hashtags:$('#etag').value,cta:$('#ecta').value}
    if($('#esocial'))ch.social_caption=$('#esocial').value
    if(assets.length){
      const selected=new Set([...document.querySelectorAll('#mkpop input[name=editMedia]:checked')].map(box=>Number(box.value)))
      ch.media=[...attached].filter(([id])=>selected.has(id)).map(([,media])=>media)
      ch.media.push(...[...selected].filter(id=>!attached.has(id)))
    }
    popClose();mkDo({sub:'edit',company:c,id,changes:ch},'Saved a new version')}}
function mkResched(c,id,ts){const v=ts?new Date(ts*1000-new Date().getTimezoneOffset()*60000).toISOString().slice(0,16):''
  pop('Reschedule #'+id,`<label class=fld>Date and time<input type=datetime-local id=etime value="${v}"></label><div class=btnrow><button class=btn id=esave>Save</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('esave').onclick=()=>{const t=$('#etime').value;if(!t){toast('Pick a time');return};popClose();mkDo({sub:'edit',company:c,id,changes:{scheduled:Math.round(new Date(t).getTime()/1000)}},'Rescheduled')}}
function mkPosted(c,id){pop('Mark #'+id+' as posted',`<label class=fld>Live post URL<input id=eurl placeholder="https://"></label><div class=btnrow><button class=btn id=esave>Mark posted</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('esave').onclick=()=>{const u=$('#eurl').value.trim();popClose();mkDo({sub:'posted',company:c,id,url:u},'Marked as published')}}

function calendarView(){const D=MKCAL.data;if(!D)return card('Calendar','<div class=empty>Loading…</div>')
  const days=[...Array(35)].map((_,i)=>MKCAL.start+i*86400),today=new Date();today.setHours(0,0,0,0)
  const cell=t=>{const end=t+86400,its=D.items.filter(x=>x.scheduled>=t&&x.scheduled<end),rec=D.recurring.filter(x=>x.at>=t&&x.at<end),d=new Date(t*1000)
    return `<div class="calday ${t*1000===today.getTime()?'today':''}" ondragover="event.preventDefault()" ondrop="mkDrop(event,${t})"><small>${d.toLocaleDateString([], {weekday:'short',month:'short',day:'numeric'})}</small>
     ${its.map(x=>`<div class="calchip ${x.conflict?'conflict':''}" draggable=true ondragstart="event.dataTransfer.setData('text',JSON.stringify([${x.company_id},${x.id},${x.scheduled}]))" style="border-left-color:${PLAT_COL[x.platform]||'#ccc'}" title="${esc(x.company)} · ${esc(x.caption)}"><b>${new Date(x.scheduled*1000).toLocaleTimeString([], {hour:'numeric',minute:'2-digit'})}</b> ${esc(MK.platforms[x.platform]||x.platform)} · ${human(x.status)}${x.conflict?' · clash':''}</div>`).join('')}
     ${rec.map(x=>`<div class="calchip rec" style="border-left-color:${PLAT_COL[x.platform]||'#ccc'}">${esc(x.campaign)} · ${esc(MK.platforms[x.platform]||x.platform)}</div>`).join('')}</div>`}
  const nav=`<div class=btnrow><button onclick="MKCAL.start-=28*86400;mkCalLoad().then(()=>render(true))">← Earlier</button><button onclick="MKCAL.start=0;mkCalLoad().then(()=>render(true))">This week</button><button onclick="MKCAL.start+=28*86400;mkCalLoad().then(()=>render(true))">Later →</button></div>`
  return card('Calendar · all companies and platforms',nav+`<div class=calgrid>${days.map(cell).join('')}</div><p class=muted>Drag an item to another day to reschedule it (the time stays the same). Moving approved content keeps its approvals; any content change needs review again. Dashed items are recurring campaign slots.</p>`)}
function mkDrop(e,day){e.preventDefault();let v;try{v=JSON.parse(e.dataTransfer.getData('text'))}catch(x){return}const [c,id,ts]=v,old=new Date(ts*1000),d=new Date(day*1000);d.setHours(old.getHours(),old.getMinutes(),0,0)
  mkDo({sub:'edit',company:c,id,changes:{scheduled:Math.round(d.getTime()/1000)}},'Rescheduled').then(()=>mkCalLoad()).then(()=>render(true)).catch(()=>{})}

function platformsView(){const C=MKF.company?MK.companies.filter(c=>c.id===MKF.company):MK.companies.filter(c=>c.status!=='Archived')
  return C.map(c=>card(esc(c.name)+` <span class="badge ${c.status==='Active'?'green':c.status==='Paused'?'yellow':'grey'}">${esc(c.status)}</span>`,`<div class=table><table><thead><tr><th>Platform</th><th>Managed</th><th>Final approval</th><th>Publishing account</th><th>Publishing</th></tr></thead><tbody>${Object.entries(MK.platforms).map(([p,n])=>{const s=c.platforms[p]||{}
    return `<tr style="cursor:default"><td><b>${n}</b></td><td>${s.enabled?'Yes':'No'}</td><td>${s.enabled?'Chief Manager, then you':'—'}</td><td>${socialControls(c,p,s)}</td><td>${s.enabled?`<button onclick="mkClick({sub:'pause',scope:'platform',company:${c.id},platform:'${p}',on:${!s.paused}},'${s.paused?'Resumed':'Paused'}')">${s.paused?'Paused · resume':'Running · pause'}</button>`:'—'}</td></tr>`}).join('')}</tbody></table></div>`)).join('')||card('Platforms',emptyState('No companies',''))}
function mkDelegate(c,p,on){const co=MK.companies.find(x=>x.id===c)
  if(!on)return askReason('Turn delegation off','Reason (optional). Pending items return to your queue.',r=>mkDo({sub:'delegate',company:c,platform:p,on:false,reason:r},'Delegation off'),false)
  pop('Delegate final approval?',`<p><b>${esc(co.name)} · ${esc(MK.platforms[p])}</b> will publish items the Chief Manager approves, at their scheduled time, without your final approval.</p><p>Chief Manager review stays mandatory. This is recorded as a standing owner approval and you can turn it off at any time.</p>
   <label class=cmd2><input type=checkbox id=dl2> Yes, delegate final approval for this company and platform only.</label><div class=btnrow><button class=btn id=dlok>Delegate</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('dlok').onclick=()=>{if(!$('#dl2').checked){toast('Tick the box to confirm');return};popClose();mkDo({sub:'delegate',company:c,platform:p,on:true,confirm:true,reason:'owner delegated in the dashboard'},'Delegated')}}
function teamView(){const H=MK.hierarchy,a=x=>x?`<div class="mkagent b-${(x.build||'').replace(' ','').toLowerCase()}"><b>${esc(x.id)} ${esc(x.name)}</b><small>${esc(x.build)} · ${esc(x.control==='Stopped'?'Paused':x.status)}${x.task?' · '+esc(x.task):''} · ${x.queue||0} queued · ${x.done||0} done · ${x.failed||0} failed</small>${x.last_success?`<small>Last: ${esc(x.last_success)}</small>`:'<small>No completed task recorded</small>'}</div>`:''
  return card('Chain of command',`<div class=mktree><div class=mkagent><b>You</b> Super Administrator<small>final approval after Chief Manager review</small></div><i>↓</i>${a(H.caio)}<i>↓</i>${a(H.chief)}<i>↓</i><div class=mkrow>${H.specialists.map(a).join('')}</div><p class=muted>${a(H.monitor)} audits the specialists and the Chief Manager and reports to Agent 19 and you. It never approves its own audits.</p></div>`)}
function auditView(){return card('Audit trail',MK.audit.length?`<div class=table><table><thead><tr><th>When</th><th>Who</th><th>What</th><th>Target</th><th>Reason</th></tr></thead><tbody>${MK.audit.map(r=>`<tr style="cursor:default"><td>${dt(r.ts)}</td><td>${esc(r.actor)}</td><td>${esc(r.action)}</td><td>${esc(r.target)}</td><td>${esc(r.reason||r.detail)}</td></tr>`).join('')}</tbody></table></div>`:emptyState('Nothing yet',''))}

// ---------- Settings → Companies ----------
function companiesTab(){if(!MK)return '<div class=empty>Loading…</div>'
  const L=MK.companies
  return card('Companies',`<p class=muted>Every company gets the same agents, platforms, approvals, calendar, memory and reports. Agents start on a company only after you approve its profile.</p>`+
   (L.length?L.map(c=>`<div class=corow>${c.logoData?`<img src="${c.logoData}" alt="" class=colog>`:'<div class="colog none">No logo</div>'}<div class=cobody><b>${esc(c.name)}</b> <span class="badge ${c.status==='Active'?'green':c.status==='Archived'?'grey':'yellow'}">${esc(c.status)}</span><small>${esc(c.website)} · ${esc(c.industry)}</small>
     <div class=cocols>${c.colors.map(x=>`<i style="background:${x}" title="${x}"></i>`).join('')}</div><small>${Object.entries(c.platforms).filter(([k,v])=>v.enabled).map(([k])=>MK.platforms[k]).join(', ')||'No platforms chosen'}${c.missing.length?' · missing: '+c.missing.join(', '):''}</small></div>
     <div class="btnrow wrap"><button onclick="coForm(${c.id})">Edit</button>${c.status==='Awaiting approval'?`<button class=btn onclick="coApprove(${c.id})" ${c.missing.length?'title="Add the missing items first"':''}>Approve profile</button>`:''}
     ${c.status==='Active'?`<button onclick="askReason('Pause ${esc(c.name)}','Reason (stops all agents for this company)',r=>mkDo({sub:'company_state',company:${c.id},state:'Paused',reason:r},'Company paused'),false)">Pause</button>`:''}
     ${c.status==='Paused'?`<button onclick="mkClick({sub:'company_state',company:${c.id},state:'Active'},'Company resumed')">Resume</button>`:''}
     ${c.status!=='Archived'?`<button onclick="askReason('Archive ${esc(c.name)}','Reason (data is kept; all work stops)',r=>mkDo({sub:'company_state',company:${c.id},state:'Archived',reason:r},'Archived'),false)">Archive</button>`:`<button onclick="mkClick({sub:'company_state',company:${c.id},state:'Awaiting approval'},'Restored · approve the profile to start again')">Restore</button>`}</div></div>`).join(''):emptyState('No companies yet','Add one below.'))+
   `<div class=btnrow><button class=btn onclick="coForm(0)">+ Add company</button></div>`)}
function coApprove(id){const c=MK.companies.find(x=>x.id===id);if(c.missing.length){toast('Add first: '+c.missing.join(', '));coForm(id);return}mkDo({sub:'approve_company',company:id},'Profile approved · agents may now work for '+c.name)}
const COF=[['name','Company name'],['website','Website'],['industry','Industry'],['description','Description','t'],['services','Products and services','t'],['audience','Target audience','t'],['locations','Locations / markets'],['voice','Brand voice'],['fonts','Fonts'],['competitors','Competitors','t'],['contact','Contact details'],['goals','Marketing goals','t'],['preferences','Content preferences','t']]
function coForm(id,pre){const c=id?MK.companies.find(x=>x.id===id):null,v=Object.assign({},c||{},pre||{}),cols=(pre&&pre.colors)||(c?c.colors:[])
  const en=c?c.platforms:{}
  pop(c?'Edit '+c.name:'Add company',`${!c?`<div class=btnrow><input id=coimp placeholder="https://company-website.com" value="${esc(v.website||'')}"><button onclick="coImport()">Import from website</button></div><p class=muted>An agent reads the public site (robots.txt respected) and fills the form. Nothing is saved until you press Save.</p>`:''}
   ${v.note?`<p class=muted>${esc(v.note)}</p>`:''}
   <div class=cogrid>${COF.map(([k,n,t])=>`<label class=fld>${n}${t?`<textarea id=co_${k} rows=2>${esc(v[k]||'')}</textarea>`:`<input id=co_${k} value="${esc(v[k]||'')}">`}</label>`).join('')}</div>
   <label class=fld>Brand colors <small>picked from the logo; edit freely</small><div id=cocolors class=cocols>${cols.map((x,i)=>`<input type=color value="${x}" data-i=${i}>`).join('')}<button type=button onclick="coAddColor()">+</button></div></label>
   <fieldset class=coplat><legend>Platforms to manage</legend>${Object.entries(MK.platforms).map(([k,n])=>`<label><input type=checkbox value=${k} ${en[k]&&en[k].enabled?'checked':''}> ${n}</label>`).join('')}</fieldset>
   ${c?`<fieldset class=coplat><legend>Logo, photos, videos and brand guidelines</legend><div class=btnrow><select id=upkind><option value=logo>Logo</option><option value=photo>Photo</option><option value=video>Video</option><option value=guideline>Brand guidelines</option><option value=stock>Licensed stock</option><option value=music>Licensed music</option></select>
     <input type=file id=upfile multiple><input id=uplic placeholder="License (required for stock and music)"><button onclick="coUpload(${c.id})">Upload</button></div>
     <ul class=coassets>${c.assets.map(a=>`<li>${esc(a.kind)} · ${esc(a.name)} · ${Math.round(a.bytes/1024)} KB${a.license?' · '+esc(a.license):''}</li>`).join('')||'<li class=muted>No files yet. The logo is required before any visual content.</li>'}</ul></fieldset>`:'<p class=muted>Save first, then upload the logo (required), photos, videos and brand guidelines.</p>'}
   <div class=btnrow><button class=btn id=cosave>Save</button><button onclick="popClose()">Cancel</button></div>`,true)
  document.getElementById('cosave').onclick=async()=>{const p={id:id||0,source:v.source||'owner'};for(const [k] of COF)p[k]=$('#co_'+k).value
    p.colors=[...document.querySelectorAll('#cocolors input[type=color]')].map(x=>x.value);p.platforms=[...document.querySelectorAll('.coplat input[type=checkbox]:checked')].map(x=>x.value)
    try{const r=await mkDo({sub:'save',profile:p},'Saved · waiting for your approval');if(!id){await mkLoad();coForm(r.id)}else popClose()}catch(e){}}}
function coAddColor(){const w=document.getElementById('cocolors');const i=document.createElement('input');i.type='color';i.value='#888888';w.insertBefore(i,w.lastElementChild)}
async function coImport(){const u=$('#coimp').value.trim();if(!u){toast('Type the website address');return};toast('Reading the website… this takes up to two minutes')
  try{const p=await api('marketing',{sub:'import',url:u});p.source='import';toast('Pre-filled from '+p.pages.length+' pages · review everything before saving');coForm(0,p)}catch(e){toast(e.message)}}
async function coUpload(cid){const files=[...$('#upfile').files],kind=$('#upkind').value,lic=$('#uplic').value;if(!files.length){toast('Choose a file');return}
  for(const f of files){const q=new URLSearchParams({company:cid,kind,name:f.name,license:lic})
    const r=await fetch('/upload?'+q,{method:'POST',headers:{'X-Desk':DESK_TOKEN},body:f});const v=await r.json().catch(()=>({error:'Upload failed'}));if(!r.ok){toast(v.error);return}}
  toast('Uploaded '+files.length+' file'+(files.length>1?'s':''));await mkLoad();coForm(cid)}

// ---------- Settings → Logins ----------
let REVEAL={}
function loginsTab(){if(!VAULT)return '<div class=empty>Loading…</div>'
  if(!VAULT.hasPin)return card('Account logins',`<p>Set an owner PIN or passphrase first. It is stored only as an scrypt hash and is asked every time a password is shown, copied, changed or exported.</p><div class=btnrow><button class=btn onclick="vPin()">Set owner PIN</button></div>`)
  const co=Object.fromEntries((MK?MK.companies:[]).map(c=>[c.id,c.name]))
  const rows=VAULT.accounts.map(a=>`<tr style="cursor:default"><td>${esc(co[a.company_id]||'#'+a.company_id)}</td><td>${esc(a.platform)}</td><td>${esc(a.site)}</td><td>${esc(a.username)}</td><td>${dt(a.connected)}</td><td>${a.last_used?dt(a.last_used):'—'}</td><td>${esc(a.status)}${a.kind==='oauth'&&a.token_expiry?' · token until '+dt(a.token_expiry):''}</td>
   <td><span id=rv${a.id} class=revealed>${REVEAL[a.id]?esc(REVEAL[a.id]):''}</span><div class="btnrow wrap">${a.status!=='Disconnected'?`<button onclick="vReveal(${a.id},'reveal')">Reveal</button><button onclick="vReveal(${a.id},'copy')">Copy</button>`:''}<button onclick="vAdd(${a.id})">Replace</button>${a.status!=='Disconnected'?`<button onclick="vDisc(${a.id})">Disconnect</button>`:''}</div></td></tr>`).join('')
  return card('Account logins',`<p class=muted>Passwords and tokens live only in Windows Credential Manager. Reveal shows a password for 30 seconds; Copy clears the clipboard after 30 seconds. Every action is logged. ${VAULT.locked?'<b>Locked for '+Math.ceil(VAULT.locked/60)+' more minutes after 5 wrong PINs.</b>':''}</p>`+
    (rows?`<div class=table><table><thead><tr><th>Company</th><th>Platform</th><th>Site</th><th>User</th><th>Connected</th><th>Last used</th><th>Status</th><th></th></tr></thead><tbody>${rows}</tbody></table></div>`:emptyState('No accounts yet','Store account credentials here. Connect supported publishing accounts in Marketing → Platforms.'))+
    `<div class=btnrow><button class=btn onclick="vAdd(0)">+ Add account</button><button onclick="vExport()">Export encrypted backup</button><button onclick="vPin(true)">Change PIN</button></div>`)
   +card('Login activity',VAULT.log.length?`<div class=table><table><thead><tr><th>When</th><th>Action</th><th>Account</th><th>Result</th></tr></thead><tbody>${VAULT.log.map(r=>`<tr style="cursor:default"><td>${dt(r.ts)}</td><td>${esc(r.action)}</td><td>${r.credential||''}</td><td>${r.ok?'ok':'refused'} ${esc(r.detail)}</td></tr>`).join('')}</tbody></table></div>`:emptyState('Nothing yet',''))}
async function vLoad(){VAULT=await api('vault',{sub:'list'})}
function pinField(){return `<label class=fld>Owner PIN<input type=password id=vpin autocomplete=off></label>`}
function vPin(change){pop(change?'Change owner PIN':'Set owner PIN',`${change?`<label class=fld>Current PIN<input type=password id=vold autocomplete=off></label>`:''}<label class=fld>New PIN or passphrase (6+ characters)<input type=password id=vnew autocomplete=new-password></label><label class=fld>Repeat<input type=password id=vnew2 autocomplete=new-password></label><div class=btnrow><button class=btn id=vok>Save</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('vok').onclick=async()=>{if($('#vnew').value!==$('#vnew2').value){toast('The two PINs differ');return}
    try{await api('vault',{sub:'setpin',new:$('#vnew').value,pin:change?$('#vold').value:''});popClose();toast('PIN saved');await vLoad();render(true)}catch(e){toast(e.message)}}}
function vReveal(id,mode){pop(mode==='copy'?'Copy password':'Reveal password',pinField()+`<div class=btnrow><button class=btn id=vok>${mode==='copy'?'Copy':'Reveal'}</button><button onclick="popClose()">Cancel</button></div>`)
  const go=async()=>{try{const r=await api('vault',{sub:mode,id,pin:$('#vpin').value});popClose()
      if(mode==='copy'){await navigator.clipboard.writeText(r.secret);toast('Copied · the clipboard is cleared in 30 seconds');setTimeout(()=>navigator.clipboard.writeText('').catch(()=>{}),r.seconds*1000)}
      else{REVEAL[id]=r.secret;render(true);setTimeout(()=>{delete REVEAL[id];const el=document.getElementById('rv'+id);if(el)el.textContent='';render(true)},r.seconds*1000)}
      await vLoad()}catch(e){toast(e.message);await vLoad();render(true)}}
  document.getElementById('vok').onclick=go;$('#vpin').onkeydown=e=>{if(e.key==='Enter')go()};$('#vpin').focus()}
function vAdd(id){const a=id?VAULT.accounts.find(x=>x.id===id):{},C=MK?MK.companies:[]
  pop(id?'Replace password':'Add account',`<label class=fld>Company<select id=vco ${id?'disabled':''}>${C.map(c=>`<option value=${c.id} ${a.company_id===c.id?'selected':''}>${esc(c.name)}</option>`).join('')}</select></label>
   <label class=fld>Platform<select id=vpl ${id?'disabled':''}>${Object.entries(MK?MK.platforms:{}).map(([k,n])=>`<option value=${k} ${a.platform===k?'selected':''}>${n}</option>`).join('')}<option value=hostinger>Hostinger (website files)</option><option value=google>Google (Search Console / GA4)</option><option value=pexels>Pexels (stock photos API key)</option><option value=unsplash>Unsplash (Access Key)</option><option value=pixabay>Pixabay (stock photos API key)</option></select></label>
   <label class=fld>Type<select id=vki>${VAULT.kinds.map(k=>`<option ${a.kind===k?'selected':''}>${k}</option>`).join('')}</select></label>
   <label class=fld>Site<input id=vsite value="${esc(a.site||'')}"></label><label class=fld>Username or email<input id=vuser value="${esc(a.username||'')}" autocomplete=off></label>
   <label class=fld>Password, token or secret<input type=password id=vsec autocomplete=new-password></label>${pinField()}<small class=muted>Pexels, Unsplash and Pixabay: choose the platform, type api_key, and paste the key as the secret (username can be the account email).</small><div class=btnrow><button class=btn id=vok>Save to Credential Manager</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('vok').onclick=async()=>{try{await api('vault',{sub:'save',id,company:+$('#vco').value,platform:$('#vpl').value,kind:$('#vki').value,site:$('#vsite').value,username:$('#vuser').value,secret:$('#vsec').value,pin:$('#vpin').value});popClose();toast('Saved in Windows Credential Manager');await vLoad();render(true)}catch(e){toast(e.message)}}}
function vDisc(id){pop('Disconnect account',`<p>The secret is deleted from Credential Manager; the account record stays in the list as Disconnected.</p>`+pinField()+`<div class=btnrow><button class=btn id=vok>Disconnect</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('vok').onclick=async()=>{try{await api('vault',{sub:'disconnect',id,pin:$('#vpin').value});popClose();toast('Disconnected');await vLoad();render(true)}catch(e){toast(e.message)}}}
function vExport(){pop('Export encrypted backup',`<p class=muted>One file with every login, encrypted with AES-256 under an export password. Keep the password somewhere safe; without it the file cannot be opened.</p>${pinField()}<label class=fld>Export password (10+ characters)<input type=password id=vexp autocomplete=new-password></label><div class=btnrow><button class=btn id=vok>Export</button><button onclick="popClose()">Cancel</button></div>`)
  document.getElementById('vok').onclick=async()=>{try{const r=await api('vault',{sub:'export',pin:$('#vpin').value,password:$('#vexp').value});popClose()
    const bin=Uint8Array.from(atob(r.data),ch=>ch.charCodeAt(0)),a=document.createElement('a');a.href=URL.createObjectURL(new Blob([bin],{type:'application/octet-stream'}));a.download=r.name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)
    toast('Exported '+r.count+' accounts');await vLoad();render(true)}catch(e){toast(e.message)}}}

async function mkTeach(company){
  if(!company){toast('Select a company first');return}
  try{
    const {lessons}=await api('marketing',{sub:'agent_lessons',company})
    const list=lessons.map(lesson=>'<li><strong>'+esc(MK.platforms[lesson.platform]||'All platforms')+'</strong> · '+esc(lesson.note)+' <button data-lesson="'+lesson.id+'">Archive</button></li>').join('')
    const options=Object.entries(MK.platforms).map(([key,label])=>'<option value="'+esc(key)+'">'+esc(label)+'</option>').join('')
    const dialog=pop('Teach agent','<p class=muted>These notes guide this company’s specialists and local video planner.</p><form><label class=fld>Platform<select name=platform><option value="">All platforms</option>'+options+'</select></label><label class=fld>Lesson<textarea name=note required maxlength=800 rows=4></textarea></label><button class=btn>Save lesson</button></form><h3>Active memory</h3>'+(list?'<ul>'+list+'</ul>':'<p class=muted>No lessons saved yet.</p>'),true)
    for(const button of dialog.querySelectorAll('[data-lesson]'))button.onclick=async()=>{
      try{
        await api('marketing',{sub:'archive_lesson',company,id:+button.dataset.lesson})
        await mkTeach(company)
      }catch(error){toast(error.message)}
    }
    dialog.querySelector('form').onsubmit=async event=>{
      event.preventDefault()
      const form=new FormData(event.currentTarget)
      try{
        await api('marketing',{sub:'teach_agent',company,platform:form.get('platform'),note:form.get('note')})
        toast('Lesson saved')
        await mkTeach(company)
      }catch(error){toast(error.message)}
    }
  }catch(error){toast(error.message)}
}

async function mkRoutine(company){
  const co=MK.companies.find(row=>row.id===company)
  if(!co){toast('Select a company first');return}
  const formats={instagram:['post','reel'],facebook:['post','reel'],linkedin:['post'],x:['post','thread'],reddit:['post'],youtube:['short','video'],seo:['seo-change']}
  const platforms=Object.keys(formats).filter(key=>co.platforms[key]?.enabled)
  if(!platforms.length){toast('Enable a marketing platform first');return}
  try{
    const {routines}=await api('marketing',{sub:'routines',company})
    const options=platforms.map(key=>'<option value="'+key+'">'+esc(MK.platforms[key])+'</option>').join('')
    const active=routines.map(row=>'<li>'+esc(MK.platforms[row.platform])+' · '+esc(row.format)+' · every '+row.interval_days+' days <button data-platform="'+esc(row.platform)+'">Remove</button><p>'+esc(row.brief)+'</p></li>').join('')
    const el=pop('Automatic drafts · '+co.name,'<p class=muted>The first draft queues when this platform has no draft waiting for review. Every draft still needs Chief Manager and owner approval.</p><form><label class=fld>Platform<select name=platform>'+options+'</select></label><label class=fld>Format<select name=format></select></label><label class=fld>Days between drafts<input name=interval type=number value=7 min=1 max=30 required></label><label class=fld>Recurring brief<textarea name=brief maxlength=1500 required rows=4></textarea></label><button class=btn>Save routine</button></form>'+(active?'<h3>Saved routines</h3><ul>'+active+'</ul>':''),true)
    const form=el.querySelector('form')
    const platform=form.elements.platform
    const setFormats=()=>{form.elements.format.innerHTML=formats[platform.value].map(format=>'<option>'+format+'</option>').join('')}
    platform.onchange=setFormats
    setFormats()
    form.onsubmit=async event=>{
      event.preventDefault()
      try{
        await api('marketing',{sub:'save_routine',company,...Object.fromEntries(new FormData(form))})
        toast('Routine saved')
        await mkRoutine(company)
      }catch(error){toast(error.message)}
    }
    for(const button of el.querySelectorAll('[data-platform]'))button.onclick=async()=>{
      try{
        await api('marketing',{sub:'remove_routine',company,platform:button.dataset.platform})
        await mkRoutine(company)
      }catch(error){toast(error.message)}
    }
  }catch(error){toast(error.message)}
}
