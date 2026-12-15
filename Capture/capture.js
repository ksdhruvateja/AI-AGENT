const info=document.querySelector('p'),button=document.querySelector('button')
async function capture(){
 const [tab]=await chrome.tabs.query({active:true,currentWindow:true})
 const url=new URL(tab.url)
 if(url.protocol!=='https:'||/sam\.gov/i.test(url.href)||url.username||url.password)throw Error('Choose an eligible HTTPS notice.')
 const [{result:text}]=await chrome.scripting.executeScript({target:{tabId:tab.id},func:()=>window.getSelection().toString().trim()})
 if(!text||text.length>7000)throw Error('Highlight 1–7000 characters of permitted project text first.')
 const safe=url.origin+url.pathname
 info.textContent='Review source path and selection for confidential information. '+safe+' — '+text
 button.disabled=false
 button.onclick=async()=>{
 try{
 const [desk]=await chrome.tabs.query({url:'http://127.0.0.1/*'}).then(a=>a.filter(t=>t.url==='http://127.0.0.1:8792/'))
 if(!desk)throw Error('Open OmniDesk in this browser first.')
 const [{result}]=await chrome.scripting.executeScript({target:{tabId:desk.id},args:[safe,tab.title,text],func:(url,title,text)=>{
 const form=document.querySelector('dialog[open] form')
 if(!form?.elements.evidence||form.elements.evidence.value||form.elements.url.value||form.elements.title.value)return false
 Object.assign(form.elements.evidence,{value:text});form.elements.url.value=url;form.elements.title.value=title;return true
 }})
 if(!result)throw Error('Open Research → + Capture notice with empty fields first.')
 await chrome.tabs.update(desk.id,{active:true})
 }catch(e){info.textContent=e.message}
 }
}
capture().catch(e=>info.textContent=e.message)
