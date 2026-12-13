import fs from 'node:fs'
import {gzipSync} from 'node:zlib'
import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import * as icons from 'lucide'
process.chdir(path.dirname(fileURLToPath(import.meta.url)))
const dir=path.resolve('dist')
const read=file=>fs.readFileSync(file,'utf8')
const info=JSON.parse(read('dist/scene.json'))
info.title=process.argv[2]||'Ambiente'
if(process.argv.includes('--kitchen')){
 info.preset='kitchen-v1'
 fs.writeFileSync('dist/scene.json',JSON.stringify({...JSON.parse(read('dist/scene.json')),preset:info.preset}))
 const view=(name,position,target,focal,aspect=16/9)=>({name,position,target,focal,aspect,near:.04,shift:0,shiftX:0,glass:false})
 info.cameras=[
 view('Perspectiva',[-2.97,-3.47,1.38],[-.51,-.34,1.38],26),
 view('Frontal',[-.16,-5.68,1.35],[-.16,-.32,1.35],27.7,2),
 view('Pela direita',[2.58,-3.38,1.5],[-.48,-.28,1.39],30,1000/752),
 view('Cristaleira',[-2.5,-1.88,1.46],[-1.06,-.35,1.37],47,1000/752),
 view('Story',[-3.087,-3.947,1.299],[-.53,-.33,1.299],28.85,9/16)]
}
const glb=fs.readFileSync('dist/scene.glb')
const font=fs.readFileSync('node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2').toString('base64')
const legal=['three','lucide','@fontsource-variable/manrope'].map(m=>read('node_modules/'+m+'/LICENSE')).join('\n')
const icon=name=>{
 const [tag,attrs,items]=icons[name]
 const str=obj=>Object.entries(obj).map(([k,v])=>k+'="'+v+'"').join(' ')
 return '<svg '+str(attrs)+' aria-hidden="true">'+items.map(([t,a])=>'<'+t+' '+str(a)+'/>').join('')+'</svg>'
}
const bundle=(await build({absWorkingDir:process.cwd(),entryPoints:['app.js'],bundle:true,format:'iife',minify:true,write:false,target:'es2020'})).outputFiles[0].text
const html=read('index.html').replaceAll(/@icon\((\w+)\)/g,(_,n)=>icon(n))
 .replace('@css',()=>read('app.css').replace('@fontdata',font))
 .replace('@info',()=>JSON.stringify(info).replaceAll('<','\\u003c'))
 .replace('@glb',()=>gzipSync(glb,{level:9}).toString('base64'))
 .replace('@license',()=>legal.replaceAll('</','<\\/'))
 .replace('@bundle',()=>bundle.replace(/<\/script/gi,'<\\/script'))
fs.writeFileSync(path.join(dir,'Opus-Scout.html'),html)
console.log('Opus Scout',info.sceneId,Math.round(html.length/1024),'KiB')
