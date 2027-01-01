import assert from 'node:assert/strict'
import test from 'node:test'
import {summaries,verdict,breakdown,supineSummary} from '../web/coverage.js'

test('supine summary pairs angles, excludes retries and never upgrades old archives',()=>{
  const group=(value,score)=>({value,score,passed:true,
    repeats:Array.from({length:3},()=>({value,passed:true,attempts:1,score}))})
  const zero=Array.from({length:25},(_,i)=>group((i-12)/80,.98))
  const official=zero.map(t=>group(t.value,t.value<0?.96:1.06)).reverse()
  const report=()=>supineSummary([{zero,official}])
  assert.equal(report().successes,75)
  assert.equal(report().faster,13)
  assert.equal(report().slower,12)
  zero[0].repeats[1].attempts=2
  assert.equal(report().groups,24)
  assert.equal(report().successes,74)
  assert.equal(report().zeroMean,undefined)
  delete zero[0].repeats[1].attempts
  assert.equal(report(),null)
  zero[0]=zero[1]
  assert.equal(report(),null)
})

test('faster but less stable is a tradeoff, unavailable comparisons cannot win',()=>{
  assert.equal(verdict([.3,-.2], true, true),'各有优劣')
  assert.equal(verdict([.3,.1], false, true),'待验证')
  assert.equal(verdict([.3,.1], true, false),'待验证')
  assert.equal(verdict([.3,.1], true, true),'已超越')
  assert.equal(verdict([0,-.1], true, true),'落后')
  assert.equal(verdict([0,0], true, true),'持平')
})

test('absent references, failed recovery and mid-batch updates',()=>{
  const run = {score:1.4,tilt:1,value:0,passed:true}
  const data={rows:[{id:'balance',zero:[run]},{id:'back',zero:[{...run,score:null,passed:false}]}]}
  assert.equal(summaries(data)[2].status,'待测试')
  data.rows.push({id:'front',zero:[run]})
  const items = summaries(data)
  assert.equal(items.length,7)
  assert.equal(items[2].status,'部分支持')
  assert.equal(items[2].a,'1/2 · 1.40 s')
  assert.equal(items[2].result,'待验证')
  assert.equal(items[2].b,'—')
  data.rows.forEach(row=>row.official=[{...run, score:1.1}])
  data.rows[1].official[0].score=4
  assert.equal(summaries(data)[2].diff,'-1 组 · 同组 +0.30 s')
  assert.equal(summaries(data)[2].result,'落后')
  data.rows[2].official[0].value=.1
  assert.equal(summaries(data)[2].result,'待验证')
  assert.equal(summaries(data)[2].diff,'无对照')
})

test('a better box result can coexist with slower ball speeds',()=>{
  const kick = {score:.6, tilt:12, passed:true, value:0}
  const rows = ['kickL','kickR','kickBox'].map(id => ({
    id, zero:[kick], official:[{...kick,score:.8,tilt:6,passed:id!=='kickBox'}]
  }))
  const item = summaries({rows})[4]
  assert.equal(item.status,'已支持')
  assert.equal(item.result,'各有优劣')
  assert.equal(breakdown(item,'official'),'球 2/2 · 方块 0/1')
  assert.equal(breakdown(item,'zero'),'球 2/2 · 方块 1/1')
  assert.match(item.note,/方块 Zero 1\/1 \/ 官方 0\/1/)
  delete rows[2].official
  assert.equal(summaries({rows})[4].result,'待验证')
  assert.equal(breakdown(summaries({rows})[4],'official'),'球 2/2')
})

test('additional recovery angles stay separate and must come from the linked batch',()=>{
  const trial={score:1,tilt:1,unit:'s',value:0,passed:true}
  const data={recoveryArchive:'linked',rows:['balance','back','front'].map(id=>({
    id,zero:[trial],official:[trial]
  }))}
  const row={id:'back',zero:[{...trial,passed:false,score:null}],official:[trial]}
  const extra={archiveId:'linked',rows:[row]}
  const item=summaries(data,null,extra)[2]
  assert.equal(item.a,'2/2 · 1.00 s')
  assert.equal(item.status,'部分支持')
  assert.deepEqual(item.extra,[row])
  assert.equal(summaries(data,null,{...extra,archiveId:'unrelated'})[2].extra,undefined)
})

import {metric,searchClip} from '../web/measure.js'

test('small nonzero official lateral velocities remain visible in both directions',()=>{
  assert.equal(metric({score:.00018296085,unit:'m/s'}),'0.183 mm/s')
  assert.equal(metric({score:-.000318,unit:'m/s'}),'-0.318 mm/s')
  assert.equal(metric({score:.06243,unit:'m/s'}),'0.062 m/s')
})

test('candidate replay selects the recorded offset and rejects a missing clip',()=>{
  const options={replay:'supine-f32-v1',width:125,frames:2}
  const data=new Float32Array(500)
  data[251]=.125
  assert.equal(searchClip(data, options, 2, 1)[1],.125)
  assert.throws(()=>searchClip(data.subarray(0,250), options, 2, 1))
  assert.throws(()=>searchClip(data, options, 2, 2))
})

test('compact supine replay uses the archived hinge angle and rotated parent position',()=>{
  const skeleton={
    parent:Array.from({length:16},(_,j)=>Math.max(0,j-1)),
    rot:Array.from({length:16},()=>[1,0,0,0]),
    pos:Array.from({length:16},()=>[1,0,0])
  }
  const options={replay:'supine-qpos-v1',width:31,frames:1,skeleton}
  const raw=new Float32Array(31)
  raw[1]=.25
  raw[11]=1
  raw[13]=1
  raw[17]=Math.PI/2
  const f=searchClip(raw,options,1,0)
  assert.equal(f[11],1)
  assert.equal(f[27],1.25)
  assert.ok(Math.abs(f[34]-1.25)<1e-6)
  assert.ok(Math.abs(f[35]-1)<1e-6)
  assert.ok(Math.abs(f[40]-Math.SQRT1_2)<1e-6)
})
