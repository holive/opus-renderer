// Compare the viewer's actual camera math with cameras reloaded from a Blender file.
import fs from 'node:fs'
import {PerspectiveCamera, Vector3} from 'three'
import {pose} from './renderer.js'
const data=JSON.parse(fs.readFileSync(process.argv[2],'utf8'))
const tests=data.shots.map((s,i)=>{
 const c=new PerspectiveCamera(50,1,.01,500)
 pose(c,s)
 const samples=[]
 for(const x of [-.9,-.4,.13,.81])for(const y of [-.8,-.34,.46,.94]){
  const p=new Vector3(x,y,.94).unproject(c)
  const ndc=p.clone().project(c)
  samples.push([p.toArray(),(ndc.x+1)/2,(ndc.y+1)/2])
 }
 return {i:i+1,samples}
})
fs.writeFileSync(process.argv[3],JSON.stringify(tests))
