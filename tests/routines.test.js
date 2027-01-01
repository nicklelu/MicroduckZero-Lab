import assert from 'node:assert/strict'
import test from 'node:test'
import {withRoutines,compareRoutines} from '../web/catalog.js'
import {metric, condition, routineRange} from '../web/measure.js'
import {summaries} from '../web/coverage.js'

test('supplemental clips keep their own archive without affecting the seven comparisons',()=>{
  const old = {archiveId:'original',rows:[{id:'drive', zero:[]}]}
  const extra = {archiveId:'later',title:'S41',rows:[{id:'bow',zero:[{passed:true,score:130}]}]}
  const report = withRoutines(old,extra)
  assert.equal(old.rows.length,1)
  assert.equal(report.rows[1].archiveId,'later')
  assert.equal(report.rows[1].archiveTitle,'S41')
  assert.deepEqual(summaries(old),summaries(report))
  assert.equal(withRoutines(report,extra),report)
  assert.equal(withRoutines(old,{...extra,error:'interrupted'}),old)
  assert.equal(withRoutines({...old,active:true},extra).rows.length,1)
})

test('show turn direction and physical units rather than a spurious push or fractional hops',()=>{
  assert.equal(condition('madSpin',{value:-1}),'向右')
  assert.equal(condition('madSpin',{value:1}),'向左')
  assert.equal(condition('moonwalk',{value:-.25}),'外力 -0.25 N')
  assert.equal(metric({unit:'次',score:2}),'2 次')
})

test('compare only like-for-like pushes and keep the two editions outside official scores',()=>{
  const run = (value,time) => ({key:'same-key',value,pushStart:time,scene:'flat',repeats:[{},{},{}]})
  const current = {archiveId:'new',rows:[{id:'bow',zero:[run(.25,1.7),run(-.25,1.7)]}]}
  const prior = {archiveId:'old',title:'S29',rows:[{id:'bow',zero:[run(-.25,1.7),run(.25,1.7)]}]}
  const [pair] = compareRoutines(current,prior).rows
  assert.equal(pair.previousArchive,'old')
  assert.equal(pair.previousTitle,'S29')
  assert.equal(pair.previous[0].value,.25)
  assert.equal(pair.official,undefined)
  assert.equal(current.rows[0].previous,undefined)
  prior.rows[0].zero[0].pushStart=1.5
  assert.equal(compareRoutines(current,prior).rows[0].previous,undefined)
})

test('turn step count ignores contact chatter and running spread excludes startup and braking',()=>{
  const r = {width:125,seconds:2,score:-360,bodies:['world','ankle_right','ankle_left']}
  const clip = new Float32Array(r.width*100)
  for (const i of [2,50,52,58,62,74]) clip[i*r.width+11]=1
  for (const i of [56,60,67,89]) clip[i*r.width+12]=1
  // Four alternating pairs after the one second standing lead-in.
  assert.equal(routineRange('madSpin',r,clip),'每步转角 45.00°')
  for (const [i,x,spread] of [[10,.22,.07],[35,.84,.055],[89,1.8,.08]]) {
    clip[i*r.width+1]=x
    clip[i*r.width+27]=spread
  }
  assert.equal(routineRange('running',r,clip),'中段双踝前后最大间距 55.0 mm')
  assert.equal(routineRange('running',r,clip.subarray(125)),null)
})
