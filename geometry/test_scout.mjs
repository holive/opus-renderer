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
