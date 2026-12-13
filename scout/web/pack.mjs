import fs from 'node:fs'

import {build} from 'esbuild'
import {fileURLToPath} from 'node:url'
import path from 'node:path'
import * as icons from 'lucide'
process.chdir(path.dirname(fileURLToPath(import.meta.url)))
const dir=path.resolve('../dist/public')
const read=file=>fs.readFileSync(file,'utf8')
fs.mkdirSync(dir,{recursive:true})
const font=fs.readFileSync('../node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2').toString('base64')
const legal=['three','lucide','@fontsource-variable/manrope'].map(m=>read('../node_modules/'+m+'/LICENSE')).join('\n')
const icon=name=>{
 const [tag,attrs,items]=icons[name]
 const str=obj=>Object.entries(obj).map(([k,v])=>k+'="'+v+'"').join(' ')
 return '<svg '+str(attrs)+' aria-hidden="true">'+items.map(([t,a])=>'<'+t+' '+str(a)+'/>').join('')+'</svg>'
}
const bundle=(await build({absWorkingDir:process.cwd(),entryPoints:['app.js'],bundle:true,format:'iife',minify:true,write:false,target:'es2020'})).outputFiles[0].text
const html=read('index.html').replaceAll(/@icon\((\w+)\)/g,(_,n)=>icon(n))
 .replace('@css',()=>read('../app.css').replace('@fontdata',font)+read('public.css'))
 .replace('@license',()=>legal.replaceAll('</','<\\/'))
 .replace('@bundle',()=>bundle.replace(/<\/script/gi,'<\\/script'))
if(/@icon\(|@bundle|@glb|@info|<script id="model"|<script id="scene"|\.blend\.gz|Cozinha 01|kitchen-v1|holive|opus-renderer/i.test(html))throw Error('Build failed isolation check')
fs.writeFileSync(path.join(dir,'index.html'),html)
console.log('Opus Scout Web',Math.round(html.length/1024),'KiB')
