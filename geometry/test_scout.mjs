import assert from 'node:assert/strict'
import fs from 'node:fs'
import {geometry} from '../scout/web/local.js'

globalThis.self=globalThis
globalThis.fetch=()=>{throw Error('Unexpected fetch')}
const data=fs.readFileSync(process.argv[2])
const v=await geometry(data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength))
assert.equal(v.glass.children.length,2)
assert.deepEqual(v.cameras.slice(0,4).map(c=>c.name),
  ['CAM_FRENTE','CAM_ESQUERDA','CAM_DIREITA','CAM_DETALHE'])
assert(Math.abs(v.cameras[0].focal-27.7)<1e-6)
assert(Math.abs(v.cameras[0].position[1]+5.68)<1e-6)
assert.equal(v.cameras[0].near,.01)

// Use a shifted portrait preset to exercise horizontal-to-AUTO conversion.
const start=20+data.readUInt32LE(12)
const doc=JSON.parse(data.subarray(20,start))
Object.assign(doc.cameras[0].extras,{shiftX:.1,shiftY:-.075,width:900,height:1600})
Object.assign(doc.cameras[0].perspective,{aspectRatio:9/16,znear:.23})
const json=Buffer.from(JSON.stringify(doc))
const copy=Buffer.concat([data.subarray(0,20),json,Buffer.alloc((-json.length)&3,32),data.subarray(start)])
copy.writeUInt32LE(copy.length,8)
copy.writeUInt32LE((json.length+3)&~3,12)
const shifted=await geometry(copy.buffer.slice(copy.byteOffset,copy.byteOffset+copy.byteLength))
assert.equal(shifted.cameras[0].shiftX,.1*9/16)
assert.equal(shifted.cameras[0].shift,-.075*9/16)
assert.equal(shifted.cameras[0].near,.23)
