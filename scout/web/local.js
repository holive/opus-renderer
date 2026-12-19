// Only embedded GLB 2.0 geometry. The loader never receives a file URL.
import * as T from 'three'
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js'

export function inspect(bytes){
 const d=new DataView(bytes)
 if(bytes.byteLength<28||d.getUint32(0,true)!==0x46546c67||d.getUint32(4,true)!==2||
    d.getUint32(8,true)!==bytes.byteLength||d.getUint32(16,true)!==0x4e4f534a)
   throw Error('Escolha um arquivo GLB 2.0 válido.')
 const size=d.getUint32(12,true)
 if(size>bytes.byteLength-28||d.getUint32(20+size+4,true)!==0x004e4942)
   throw Error('O GLB deve incluir a geometria no próprio arquivo.')
 const doc=JSON.parse(new TextDecoder().decode(new Uint8Array(bytes,20,size)))
 if(doc.buffers?.length!==1||doc.buffers[0].uri!=null||doc.images?.some(img=>img.uri!=null))
   throw Error('Este modelo usa arquivos externos. Exporte um GLB com tudo incorporado.')
 if(!doc.meshes?.length)throw Error('Não encontrei superfícies 3D neste GLB.')
 if(doc.extensionsUsed?.some(k=>['KHR_draco_mesh_compression','EXT_meshopt_compression','KHR_meshopt_compression'].includes(k)))
   throw Error('Exporte novamente em GLB, com a compressão de malha desativada.')
 return doc
}

export async function geometry(bytes){
 const doc=inspect(bytes)
 // Strip images and material extensions before handing the binary to Three.
 // Preserve buffer offsets by leaving the BIN chunk intact.
 delete doc.images;delete doc.textures;delete doc.samplers;delete doc.animations
 delete doc.extensions
 doc.extensionsRequired=(doc.extensionsRequired||[]).filter(k=>!k.startsWith('KHR_materials_')&&!k.startsWith('KHR_texture_'))
 doc.extensionsUsed=(doc.extensionsUsed||[]).filter(k=>!k.startsWith('KHR_materials_')&&!k.startsWith('KHR_texture_'))
 doc.materials=(doc.materials||[]).map(m=>({name:m.name||''}))
 const json=new TextEncoder().encode(JSON.stringify(doc))
 const n=(json.length+3)&~3
 const bin=new Uint8Array(bytes,20+new DataView(bytes).getUint32(12,true))
 const clean=new Uint8Array(20+n+bin.length)
 clean.set(new Uint8Array(bytes,0,20))
 const header=new DataView(clean.buffer)
 header.setUint32(8,clean.length,true);header.setUint32(12,n,true)
 clean.fill(32,20,20+n);clean.set(json,20);clean.set(bin,20+n)
 const manager=new T.LoadingManager()
 manager.setURLModifier(()=>{throw Error('Recurso externo bloqueado.')})
 const gltf=await new GLTFLoader(manager).parseAsync(clean.buffer,'')
 const root=gltf.scene
 root.rotation.x=Math.PI/2
 root.updateMatrixWorld(true)
 const bounds=new T.Box3()
 const samples=[[],[],[]],meshes=[]
 let total=0
 root.traverse(o=>{
  if(!o.isMesh||!o.geometry.attributes.position)return
  if(!o.geometry.attributes.normal)o.geometry.computeVertexNormals()
  meshes.push(o)
  total+=o.geometry.attributes.position.count
  bounds.expandByObject(o)
 })
 const size=bounds.getSize(new T.Vector3()).length()
 if(!total||!Number.isFinite(size)||!size)throw Error('Não encontrei uma malha com dimensões válidas.')
 // Trim distant scenery to put the initial camera near the actual subject.
 const step=Math.max(1,Math.floor(total/20000))
 let offset=0
 for(const m of meshes){
  const pos=m.geometry.attributes.position
  for(;offset<pos.count;offset+=step){
   const p=new T.Vector3().fromBufferAttribute(pos,offset).applyMatrix4(m.matrixWorld)
   samples[0].push(p.x);samples[1].push(p.y);samples[2].push(p.z)
  }
  offset-=pos.count
 }
 samples.forEach(a=>a.sort((x,y)=>x-y))
 const q=(axis,k)=>samples[axis][Math.floor(k*samples[axis].length)]
 const spread=Math.max(q(0,.97)-q(0,.03),(q(2,.97)-q(2,.03))*1.78)
 const outliers=spread>0&&size>2.5*spread
 const c=bounds.getCenter(new T.Vector3())
 let dist=size*1.3
 if(outliers){
   c.set((q(0,.03)+q(0,.97))/2,q(1,.5),(q(2,.03)+q(2,.97))/2)
   dist=.86*spread
 }
 const defaults={shift:0,shiftX:0,glass:false,near:Math.max(.002,Math.min(.04,dist*.005))}
 const general={...defaults,name:'Vista geral',position:[c.x,c.y-dist,c.z],target:c.toArray(),aspect:16/9,focal:26}
 const cameras=[]
 for(const [index,cam] of (gltf.cameras||[]).entries()){
  const forward=cam.getWorldDirection(new T.Vector3())
  if(!cam.isPerspectiveCamera||Math.abs(forward.z)>.999||!cam.parent)continue
  const eye=cam.getWorldPosition(new T.Vector3())
  const focal=18/(Math.tan(cam.fov*Math.PI/360)*Math.max(1,cam.aspect))
  if(focal<1||focal>1000||cam.aspect<.05||cam.aspect>20)continue
  const calibration={}
  const extra=doc.cameras[index].extras
  if(doc.asset.generator==='bob'&&extra){
   // Opus stores shifts in fractions of width. Scout uses the longer edge.
   const scale=Math.min(1,cam.aspect)
   if(Number.isFinite(extra.shiftX)&&Math.abs(extra.shiftX*scale)<=5)calibration.shiftX=extra.shiftX*scale
   if(Number.isFinite(extra.shiftY)&&Math.abs(extra.shiftY*scale)<=5)calibration.shift=extra.shiftY*scale
   if(cam.near>=.001&&cam.near<=499)calibration.near=cam.near
  }
  cameras.push({...defaults,...calibration,name:(cam.name||'Câmera').slice(0,80),position:eye.toArray(),
   target:eye.clone().addScaledVector(forward,Math.max(.1,eye.distanceTo(c))).toArray(),
   aspect:cam.aspect,focal})
 }
 const hash=await crypto.subtle.digest('SHA-256',bytes)
 const sceneId=Array.from(new Uint8Array(hash).slice(0,12),v=>v.toString(16).padStart(2,'0')).join('')
 const glass=root.getObjectByName('Glazing')
 return {root,glass,sceneId,cameras:[...cameras,general],bounds}
}
