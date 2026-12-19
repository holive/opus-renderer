import {localPreview} from './preview.js'
import {geometry} from './local.js'
import {init,eye,aim,dir,right,up,vec} from './renderer.js'

const $=id=>document.getElementById(id)
const all=q=>Array.from(document.querySelectorAll(q))
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x))
const copy=s=>JSON.parse(JSON.stringify(s))
let info, imported, pending, busy=false
const canvas=$('view'),gate=$('gate'),stage=$('viewport'),dlg=$('modal')

const preview=localPreview({$,download,toast})
const fmt=n=>Number(n.toFixed(2)).toString().replace('.',',')
const ratios={'16:9':16/9,'4:5':.8,'1:1':1,'9:16':9/16,'2:1':2,'4:3':4/3}
function aspectName(v){return Object.keys(ratios).find(k=>Math.abs(ratios[k]-v)<.005)||fmt(v)+':1'}
let engine,s,initial,shots=[],index=0,mode='orbit',guide=0,undo=[],dirty=false
let timer,renderFrame=0,finishTimer,playTimer,playing=false,action,edit,images=new Map()
const playIcon=$('play').innerHTML
function toast(text){
 $('toast').textContent=text;$('toast').classList.add('show')
 clearTimeout(timer);timer=setTimeout(()=>$('toast').classList.remove('show'),2500)
}
function normalized(raw){
 let t=copy(raw)
 if(typeof t.name!=='string'||!t.name.trim()||t.name.length>120)throw Error('Nome de câmera inválido')
 for(const a of [t.position,t.target])if(!Array.isArray(a)||a.length!==3||!a.every(n=>Number.isFinite(n)&&Math.abs(n)<1e6))throw Error('Coordenadas inválidas')
 if(eye(t).distanceTo(aim(t))<.001||Math.abs(dir(t).z)>.9999)throw Error('Direção inválida')
 for(const [key,lo,hi] of [['focal',1,1000],['aspect',.05,20],['shift',-5,5],['shiftX',-5,5],['near',.001,499]]){
  if(!Number.isFinite(t[key])||t[key]<lo||t[key]>hi)throw Error('Parâmetro de câmera inválido')
 }
 t.level=Math.abs(t.position[2]-t.target[2])<.00001
 t.glass=!!t.glass
 return t
}
function parse(text){
 const j=JSON.parse(text)
 if(j.format!=='opus-scout/1'||j.sceneId!==info.sceneId)throw Error('Use o JSON desta cena do Opus Scout.')
 if(!Array.isArray(j.shots)||!j.shots.length||j.shots.length>100)throw Error('Escolha de 1 a 100 câmeras.')
 pending={frame:Number.isInteger(j.frame)?j.frame:info.frame,metersPerUnit:j.metersPerUnit>0&&Number.isFinite(j.metersPerUnit)?j.metersPerUnit:info.metersPerUnit}
 return j.shots.map(normalized)
}
function json(selection=shots){
 return JSON.stringify({format:'opus-scout/1',sceneId:info.sceneId,scene:info.title,frame:info.frame,
  metersPerUnit:info.metersPerUnit,units:'meters',up:'Z',sensorFit:'AUTO',sensorMM:36,far:500,
  secondsPerShot:+$('pace').value,shots:selection},null,2)
}
function download(url,name){
 const a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove()
}
function dims(r,size){
 return [Math.max(1,Math.round(size*Math.min(r,1))),Math.max(1,Math.round(size/Math.max(r,1)))]
}
function draw(quick=false){
 if(!s||!stage.clientWidth||!stage.clientHeight)return
 const width=Math.min(stage.clientWidth,stage.clientHeight*s.aspect),height=width/s.aspect
 gate.style.width=width+'px';gate.style.height=height+'px'
 const max=Math.max(width,height)
 const [w,h]=dims(s.aspect,quick?Math.min(830,max):Math.min(2320,max*clamp(devicePixelRatio,1.55,2)))
 engine.draw(s,w,h,quick)
}
function repaint(){
 if(preview&&s)preview.schedule(playing?null:json([s]))
 if(!renderFrame)renderFrame=requestAnimationFrame(()=>{renderFrame=0;draw(true)})
 clearTimeout(finishTimer);finishTimer=setTimeout(()=>draw(),150)
}
function range(id,val,label){
 const el=$(id)
 if(val>+el.max)el.max=String(Math.ceil(val*1.1))
 if(val<+el.min)el.min=String(Math.floor(val))
 el.value=val;el.style.setProperty('--f',(100*(val-el.min)/(el.max-el.min))+'%')
 $(id+'Val').textContent=label
}
function update(){
 range('focal',s.focal,fmt(s.focal)+' mm')
 range('height',s.position[2],fmt(s.position[2])+' m')
 range('near',s.near,fmt(s.near)+' m')
 range('shift',s.shift,fmt(s.shift*100)+' %')
 $('glass').setAttribute('aria-checked',preview?.enabled||s.glass)
 $('level').setAttribute('aria-checked',s.level)
 all('[data-r]').forEach(b=>b.classList.toggle('active',b.dataset.r===aspectName(s.aspect)))
 all('#primes button').forEach(b=>b.classList.toggle('active',Number(b.textContent)===s.focal))
 $('current').textContent=playing?'Prévia':dirty?'Novo enquadramento':s.name
 $('readout').textContent=fmt(s.focal)+' mm　·　'+aspectName(s.aspect)
 $('undo').disabled=!undo.length
 $('play').disabled=shots.length<2
 $('save').disabled=playing
}
function changed(){
 dirty=true;update();repaint()
}
function remember(){
 stop()
 undo.push(copy(s));if(undo.length>60)undo.shift()
}
function select(i,scroll=false){
 stop();index=i;s=copy(shots[i]);dirty=false;undo=[]
 all('.thumb').forEach((b,n)=>{b.classList.toggle('selected',n===i);if(scroll&&n===i)b.scrollIntoView({block:'nearest',inline:'nearest'})})
 update();repaint()
}
function thumb(t){
 if(!images.has(t)){
  engine.draw(t,...dims(t.aspect,350))
  images.set(t,canvas.toDataURL('image/jpeg',.88))
 }
 return images.get(t)
}
function list(scroll=false){
 const box=$('cards');box.replaceChildren()
 for(const key of images.keys())if(!shots.includes(key))images.delete(key)
 shots.forEach((t,i)=>{
  let card=document.createElement('div');card.className='card'
  card.innerHTML='<button class="thumb"><img alt=""><small></small></button><div class="row"><span></span><button class="more">'+$('dots').innerHTML+'</button></div>'
  const b=card.querySelector('.thumb'),m=card.querySelector('.more')
  b.setAttribute('aria-label',t.name);b.title=t.name+' · '+fmt(t.focal)+' mm · '+aspectName(t.aspect)
  card.querySelector('small').textContent=String(i+1).padStart(2,'0')
  card.querySelector('span').textContent=t.name
  const img=card.querySelector('img')
  img.src=thumb(t)
  if(t.aspect<1)img.style.objectFit='contain'
  m.title='Editar '+t.name;m.setAttribute('aria-label',m.title)
  b.onclick=()=>select(i);m.onclick=()=>{stop();modal('edit',i)}
  box.append(card)
 })
 $('count').textContent=shots.length

 select(index,scroll)
 draw()
}

function modal(kind,i=0){
 action=kind;edit=i
 const editMode=kind==='edit',input=editMode||kind==='save'
 $('helpText').hidden=kind!=='help';$('inputBox').hidden=!input
 $('shotName').disabled=!input
 $('editTools').hidden=$('exportOne').hidden=$('replace').hidden=!editMode
 $('earlier').disabled=i===0;$('later').disabled=i===shots.length-1
 $('remove').disabled=shots.length===1
 $('caption').textContent=({edit:'Editar ângulo',save:'Salvar ângulo',help:'Como usar o Scout',remove:'Excluir ângulo?',load:'Importar câmeras?'})[kind]
 $('question').textContent=kind==='remove'?shots[i].name:kind==='load'?'A seleção importada substituirá a lista atual neste navegador.':''
 $('ok').textContent=({remove:'Excluir',help:'Entendi',load:'Importar',save:'Salvar',edit:'Concluir'})[kind]
 if(input)$('shotName').value=editMode?shots[i].name:'Ângulo '+String(shots.length+1).padStart(2,'0')
 if(!dlg.open)dlg.showModal()
 if(input)$('shotName').select()
}
let incoming
$('close').onclick=()=>dlg.close()
$('save').onclick=()=>{if(shots.length>=100)return toast('Limite de 100 câmeras.');modal('save')}
$('help').onclick=()=>{stop();modal('help')}
$('remove').onclick=()=>modal('remove',edit)
function apply(kind){
 const name=$('shotName').value.trim()
 if(!name&&!$('shotName').disabled){$('shotName').focus();return}
 if(kind==='save'){shots.push({...copy(s),name});index=shots.length-1}
 else if(kind==='load'){shots=incoming;Object.assign(info,pending);index=0}
 else if(kind==='remove'){shots.splice(edit,1);index=Math.min(edit,shots.length-1)}
 else if(kind==='replace'){shots[edit]={...copy(s),name};index=edit}
 else if(kind==='edit'){shots[edit].name=name;index=edit}
 else if(kind==='earlier'||kind==='later'){
  index=edit+(kind==='earlier'?-1:1);shots[edit].name=name
  shots.splice(index,0,shots.splice(edit,1)[0])
 }
 dlg.close()
 if(kind!=='help')list(true)
}
for(const id of ['earlier','later','replace'])$(id).onclick=()=>apply(id)
$('form').onsubmit=e=>{e.preventDefault();apply(action)}
function exportFile(selection,name){
 const url=URL.createObjectURL(new Blob([json(selection)],{type:'application/json'}))
 download(url,name);setTimeout(()=>URL.revokeObjectURL(url),3000)
}
$('exportOne').onclick=()=>{
 exportFile([shots[edit]],'Opus-Camera-'+String(edit+1).padStart(2,'0')+'.json')
 dlg.close();toast('Câmera exportada')
}
$('export').onclick=()=>{
 stop()
 exportFile(shots,'Opus-Cameras.json')
 toast(dirty?'Exportei os ângulos salvos. A vista atual ainda não foi salva.':'Câmeras exportadas · '+shots.length)
}
$('load').onclick=()=>{stop();$('file').click()}
$('file').onchange=async e=>{
 const file=e.target.files[0];if(!file)return
 try{
  if(file.size>2e6)throw Error('Arquivo grande demais')
  incoming=parse(await file.text());modal('load')
 }catch(e){toast(e instanceof SyntaxError?'JSON inválido':e.message)}
 $('file').value=''
}
$('png').onclick=()=>{
 if(preview?.enabled)return preview.save()
 stop();engine.draw(s,...dims(s.aspect,1920))
 download(canvas.toDataURL('image/png'),'Opus-Vista.png');draw()
}
$('home').onclick=()=>{remember();s=copy(initial);changed()}
$('reset').onclick=()=>select(index)
$('undo').onclick=()=>{stop();if(undo.length){s=undo.pop();changed()}}
$('grid').onclick=()=>{
 guide=(guide+1)%3;$('guides').className=['','thirds','center'][guide]
 $('grid').classList.toggle('active',!!guide)
 toast(['Sem guias','Regra dos terços','Centro'][guide])
}
function expand(){
 document.body.classList.toggle('zoom')
 if(document.body.classList.contains('zoom'))document.documentElement.requestFullscreen?.().catch(()=>{})
 else if(document.fullscreenElement)document.exitFullscreen()
}
$('full').onclick=expand
document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement)document.body.classList.remove('zoom')})
$('glass').onclick=()=>{remember();s.glass=!s.glass;changed()}
$('level').onclick=()=>{
 remember();s.level=!s.level
 if(s.level){
  const d=dir(s);s.shift=clamp(s.shift+d.z/Math.hypot(d.x,d.y)*s.focal/36,-.6,.6)
  s.target[2]=s.position[2]
 }
 changed()
}
all('[data-r]').forEach(b=>b.onclick=()=>{remember();s.aspect=ratios[b.dataset.r];changed()})
all('#primes button').forEach(b=>b.onclick=()=>{remember();s.focal=Number(b.textContent);changed()})
for(const id of ['height','focal','near','shift']){
 $(id).onpointerdown=remember
 $(id).oninput=e=>{
  stop();const v=+e.target.value
  if(id==='height'){s.target[2]+=v-s.position[2];s.position[2]=v}
  else s[id]=v
  changed()
 }
}
all('[data-mode]').forEach(b=>b.onclick=()=>{
 mode=b.dataset.mode
 canvas.className=mode
 all('[data-mode]').forEach(x=>x.classList.toggle('active',x===b))
 $('pad').hidden=mode!=='walk'||!matchMedia('(pointer:coarse)').matches
 $('tip').textContent={orbit:'Arraste para orbitar · Duplo clique para focar',pan:'Arraste para mover · Roda para aproximar',walk:'Arraste para olhar · WASD para caminhar'}[mode]
})
function move(v){
 s.position=eye(s).add(v).toArray();s.target=aim(s).add(v).toArray()
}
function drag(dx,dy,pan){
 const scale=36/(s.focal*Math.max(gate.clientWidth,gate.clientHeight))
 const forward=dir(s),side=right(s),dist=eye(s).distanceTo(aim(s))
 if(pan||mode==='pan'){
  move(side.clone().multiplyScalar(-dx).addScaledVector(side.cross(forward),dy).multiplyScalar(dist*scale))
 }else{
  const orbit=mode==='orbit',yaw=-dx*scale*(orbit?1.9:1)
  let pitch=Math.asin(forward.z)
  if(s.level){
   if(orbit)move(up.clone().multiplyScalar(dy*scale*dist))
   else s.shift=clamp(s.shift-dy*scale*s.focal/36,-.6,.6)
  }else pitch=clamp(pitch-dy*scale,-1.49,1.49)
  let d=forward.setZ(0).normalize().applyAxisAngle(up,yaw).multiplyScalar(Math.cos(pitch)).setZ(Math.sin(pitch))
  if(orbit)s.position=aim(s).addScaledVector(d,-dist).toArray()
  else s.target=eye(s).addScaledVector(d,dist).toArray()
 }
 changed()
}
function zoom(k){
 const d=eye(s).distanceTo(aim(s))
 if(mode==='walk')move(dir(s).multiplyScalar(-k*1.9))
 else s.position=aim(s).addScaledVector(dir(s),-clamp(d*Math.exp(k),.045,120)).toArray()
 changed()
}
const pointers=new Map()
canvas.oncontextmenu=e=>e.preventDefault()
canvas.onpointerdown=e=>{
 if(!s)return
 if(!pointers.size)remember()
 canvas.setPointerCapture(e.pointerId);pointers.set(e.pointerId,[e.clientX,e.clientY])
}
canvas.onpointermove=e=>{
 if(!pointers.has(e.pointerId))return
 const a=pointers.get(e.pointerId),b=[e.clientX,e.clientY],dx=b[0]-a[0],dy=b[1]-a[1]
 pointers.set(e.pointerId,b)
 if(pointers.size===1)drag(dx,dy,e.buttons!==1||e.shiftKey)
 else{
  const c=Array.from(pointers.values()).find(q=>q!==b)
  const length=q=>Math.max(1,Math.hypot(q[0]-c[0],q[1]-c[1]))
  drag(dx/2,dy/2,true);zoom(Math.log(length(a)/length(b)))
 }
}
canvas.onlostpointercapture=canvas.onpointercancel=canvas.onpointerup=e=>pointers.delete(e.pointerId)
let wheeled=-500
canvas.onwheel=e=>{
 e.preventDefault();if(performance.now()-wheeled>350)remember();wheeled=performance.now()
 zoom(clamp(e.deltaY*(e.deltaMode?.036:.0012),-.36,.36))
}
canvas.ondblclick=e=>{
 const r=canvas.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top
 const hit=engine.pick(s,2*x/r.width-1,1-2*y/r.height)
 if(!hit)return
 remember()
 if(s.level)hit.z=s.position[2]
 else if(Math.abs(hit.clone().sub(eye(s)).normalize().z)>.9999)return
 if(hit.distanceTo(eye(s))<.04)return
 s.target=hit.toArray();changed()
 const node=$('focus');node.style.cssText='display:block;left:'+x+'px;top:'+y+'px'
 setTimeout(()=>node.style.display='none',500)
}
const keys=new Set()
let lastTime
function step(t){
 if(!keys.size)return
 const rate=Math.min(.09,(t-lastTime)/1000)*1.25;lastTime=t
 const delta=vec([0,0,0])
 for(const k of keys){
  const side=right(s),front=dir(s).setZ(0).normalize()
  delta.addScaledVector({w:front,s:front,a:side,d:side,q:up,e:up}[k],'saq'.includes(k)?-rate:rate)
 }
 move(delta);changed();requestAnimationFrame(step)
}
function press(k){if(!keys.size){remember();lastTime=performance.now();requestAnimationFrame(step)}keys.add(k)}
function key(e){return ({ArrowUp:'w',ArrowDown:'s',ArrowLeft:'a',ArrowRight:'d'})[e.key]||e.key.toLowerCase()}
window.onkeydown=e=>{
 if(!s||dlg.open)return
 if(e.target.matches('input,select')&&e.key.startsWith('Arrow'))return
 const k=key(e)
 if(e.metaKey||e.ctrlKey){if(k==='z'){e.preventDefault();$('undo').click()}return}
 if(k==='escape'){stop();document.body.classList.remove('zoom');return}
 if(e.repeat)return
 if(k.length===1&&'wasdqe'.includes(k)){e.preventDefault();press(k);return}
 if(k==='o'||k==='h')document.querySelector('[data-mode='+(k==='h'?'pan':'orbit')+']').click()
 const btn=({g:'grid',f:'full',r:'home','?':'help'})[k]
 if(btn)$(btn).click()
}
window.onkeyup=e=>keys.delete(key(e))
window.onblur=()=>keys.clear()
all('[data-move]').forEach(b=>{
 b.onpointerdown=e=>{b.setPointerCapture(e.pointerId);press(b.dataset.move)}
 b.onlostpointercapture=b.onpointerup=b.onpointercancel=()=>keys.delete(b.dataset.move)
})
function stop(){
 if(!playing)return
 cancelAnimationFrame(playTimer);playing=false
 $('play').innerHTML=playIcon;dirty=true;update();repaint()
}
$('play').onclick=()=>{
 if(playing)return stop()
 const start=performance.now(),duration=1000*Number($('pace').value)
 remember();playing=true;preview?.schedule(null)
 $('play').innerHTML=$('stop').innerHTML+'Pausar'
 function tick(t){
  const phase=Math.max(0,(t-start)/duration)
  let i=Math.floor(phase)
  if(i>=shots.length-1){select(shots.length-1,true);return}
  const a=shots[i],b=shots[i+1],u=(phase-i)**2*(3-2*(phase-i))
  s=copy(a)
  for(const k of ['near','focal','shift','shiftX'])s[k]=a[k]+(b[k]-a[k])*u
  s.position=eye(a).lerp(eye(b),u).toArray()
  const da=dir(a),db=dir(b)
  const yaw=Math.atan2(da.x*db.y-da.y*db.x,da.x*db.x+da.y*db.y)
  const pitch=Math.asin(da.z)*(1-u)+Math.asin(db.z)*u
  const d=da.setZ(0).normalize().applyAxisAngle(up,yaw*u).multiplyScalar(Math.cos(pitch)).setZ(Math.sin(pitch))
  const dist=eye(a).distanceTo(aim(a))*(1-u)+eye(b).distanceTo(aim(b))*u
  s.target=eye(s).addScaledVector(d,dist).toArray()
  s.level=a.level&&b.level;if(index!==i){index=i;all('.thumb').forEach((b,n)=>b.classList.toggle('selected',n===i))}update();draw(true);playTimer=requestAnimationFrame(tick)
 }
 playTimer=requestAnimationFrame(tick)
}
async function start(){
 $('title').textContent=info.title;document.title=info.title+' · Opus Scout'
 engine=await init(canvas,imported)
 $('glass').hidden=!info.glass
 shots=info.cameras.slice(0,100).map(normalized)
 initial=copy(shots[0])
 document.body.classList.add('ready')
 list();preview?.activate(()=>{update();repaint()});$('loading').hidden=true;new ResizeObserver(()=>repaint()).observe(stage)
}
async function openFile(file){
 if(busy||(!file&&!preview)||document.body.classList.contains('ready'))return
 busy=true;$('choose').disabled=true;$('feedback').textContent='Abrindo modelo…'
 try{
  if(preview)file=await preview.scene()
  if(!/\.glb$/i.test(file.name))throw Error('Selecione um arquivo .glb. O JSON de câmeras pode ser aberto depois.')
  if(file.size>100000000)throw Error('O limite é 100 MB. Remova as texturas e exporte novamente.')
  if(!window.isSecureContext||!crypto.subtle)throw Error('Use uma conexão HTTPS ou abra o HTML localmente.')
  imported=await geometry(await file.arrayBuffer())
  info={title:file.name.slice(0,-4),sceneId:imported.sceneId,frame:null,metersPerUnit:1,
        cameras:imported.cameras,glass:!!imported.glass}
  await start()
 }catch(err){
  document.body.classList.remove('ready')
  s=null
  $('feedback').textContent=err instanceof SyntaxError?'GLB inválido. Exporte o arquivo novamente.':
    err.message?.includes('WebGL')?'Ative a aceleração gráfica e use um navegador com WebGL 2.':
    /^(Escolha|Este |Exporte|O |Não |Selecione|Use |Recurso)/.test(err.message)?err.message:
    'Não consegui abrir o modelo. Exporte como GLB sem compressão e tente novamente.'
 }finally{
  busy=false;$('choose').disabled=false;$('modelFile').value=''
 }
}
if(preview){
 $('newFile').hidden=true
 $('drop').querySelector('h2').textContent='Render V2'
 $('drop').querySelector('p').textContent='Modelo do servidor local'
 $('choose').textContent='Tentar novamente'
 $('choose').onclick=()=>openFile()
 openFile()
}else $('choose').onclick=()=>$('modelFile').click()
$('modelFile').onchange=e=>openFile(e.target.files[0])
$('newFile').onclick=()=>{if(confirm('Abrir outro modelo? Exporte as câmeras antes de sair para não perder seus ângulos.'))location.reload()}
window.ondragover=e=>{e.preventDefault();$('drop').classList.add('over')}
window.ondragleave=e=>{if(!e.relatedTarget)$('drop').classList.remove('over')}
window.ondrop=e=>{
 e.preventDefault();$('drop').classList.remove('over')
 if(!document.body.classList.contains('ready'))openFile(e.dataTransfer.files[0])
 else if(!preview)toast('Use o botão de pasta para trocar de modelo.')
}
