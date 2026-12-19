// A local Python session is the only host allowed to receive camera data.
// The public, self-contained viewer has connect-src 'none' and no session.
export function localPreview({$,download,toast}){
 const token=new URLSearchParams(location.search).get('v2')
 const policy=document.querySelector('meta[http-equiv="Content-Security-Policy"]')
 if(location.protocol!=='http:'||location.hostname!=='127.0.0.1'||!token||
    !policy?.content.includes("connect-src 'self'"))return null

 const toggle=$('v2'),save=$('png'),glass=$('glass'),status=$('v2Status')
 const clayTitle=save.title
 const request=(path,options={})=>fetch(path,{
  ...options,mode:'same-origin',redirect:'error',credentials:'omit',cache:'no-store',
  signal:AbortSignal.timeout?.(120000),
  headers:{'X-Opus-Token':token,...options.headers}
 })
 let enabled=true,current=null,timer,image,running=false
 function display(text,busy){
  status.hidden=!text
  status.textContent=text
  toggle.setAttribute('aria-busy',String(busy))
  save.disabled=busy
  save.title=busy?'Aguarde a imagem final':enabled?'Baixar imagem V2':clayTitle
 }
 function clear(){
  clearTimeout(timer)
  if(image){
   image.remove()
   URL.revokeObjectURL(image.src)
   image=null
  }
 }
 async function render(job){
  if(job!==current||running)return
  running=true
  try{
   for(const quality of ['draft','final']){
    const response=await request('/preview',{method:'POST',
     headers:{'Content-Type':'application/json'},body:JSON.stringify({...job.data,quality})})
    if(!response.ok||response.headers.get('Content-Type')?.split(';')[0]!=='image/png'){
     throw Error('Invalid preview')
    }
    const blob=await response.blob()
    if(job!==current)return
    const next=new Image()
    next.id='v2Image'
    next.alt='Render V2 do enquadramento atual'
    next.src=URL.createObjectURL(blob)
    try{await next.decode()}
    finally{if(job!==current||!next.naturalWidth)URL.revokeObjectURL(next.src)}
    if(job!==current)return
    clear()
    image=next
    $('guides').before(next)
    if(quality==='draft')display('V2 · Refinando…',true)
    else{
     display('',false)
     save.title+=' · '+next.naturalWidth+' × '+next.naturalHeight
    }
   }
  }catch{
   if(job===current){
    toggle.click()
    toast('V2 indisponível. Confira o servidor local e ative V2 para tentar de novo.')
   }
  }finally{
   running=false
   // Coalesce camera edits while the CPU is rendering. Never queue a gesture.
   if(current&&job!==current&&current.ready)render(current)
  }
 }
 function schedule(json){
  const source=enabled?json:null
  if(current?.source===source)return
  clear()
  current=null
  if(!source){
   display('',enabled)
   return
  }
  const job=current={source,data:JSON.parse(source),ready:false}
  display('V2 · Preparando…',true)
  timer=setTimeout(()=>{job.ready=true;render(job)},240)
 }
 function activate(refresh){
  toggle.hidden=false
  $('v2Help').hidden=false
  function sync(){
   toggle.classList.toggle('active',enabled)
   toggle.setAttribute('aria-pressed',String(enabled))
   toggle.title=enabled?'Voltar à vista em clay':'Renderizar com materiais no V2'
   glass.disabled=enabled
   glass.title=enabled?'O V2 sempre inclui os vidros':''
   refresh()
  }
  toggle.onclick=()=>{enabled=!enabled;sync()}
  sync()
 }
 return {
  schedule,activate,
  get enabled(){return enabled},
  async scene(){
   const res=await request('/scene.glb')
   if(!res.ok)throw Error('Use o endereço atual do servidor V2.')
   return new File([await res.blob()],'Ambiente.glb',{type:'model/gltf-binary'})
  },
  save(){if(image&&!save.disabled)download(image.src,'Opus-V2.png')}
 }
}
