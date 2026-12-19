import {geometry,inspect} from './local.js'
import fs from 'node:fs'
import assert from 'node:assert/strict'
globalThis.self=globalThis
globalThis.fetch=()=>{throw Error('Unexpected fetch')}
const bytes=fs.readFileSync(process.argv[2])
const ab=bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)
const doc=inspect(ab)
const v=await geometry(ab)
const m=JSON.parse(fs.readFileSync(process.argv[3],'utf8'))
assert.equal(v.sceneId,m.sceneId)
assert(v.glass)
assert.throws(()=>inspect(new ArrayBuffer(0)))
const data=JSON.stringify({...doc,images:[{uri:'https://example.org/external.png'}]})
const padded=data.padEnd((data.length+3)&~3,' ')
const buf=Buffer.concat([bytes.subarray(0,20),Buffer.from(padded),bytes.subarray(20+bytes.readUInt32LE(12))])
buf.writeUInt32LE(buf.length,8);buf.writeUInt32LE(Buffer.byteLength(padded),12)
assert.throws(()=>inspect(buf.buffer.slice(buf.byteOffset,buf.byteOffset+buf.length)),/external files/)
console.log('Validated model load, camera identity and blocked external references',v.cameras)
