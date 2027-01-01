import assert from 'node:assert/strict'
import test from 'node:test'
import {readFileSync} from 'node:fs'
import {english, preferredLanguage} from '../web/i18n.js'
import {messages} from '../web/english.js'
import {families, scope, gaps, routines} from '../web/catalog.js'
import {condition, metric, metrics} from '../web/measure.js'
import {summaries, verdict} from '../web/coverage.js'

test('shared lab language takes precedence over the saved choice and defaults to Chinese',()=>{
  assert.equal(preferredLanguage(''), 'zh')
  assert.equal(preferredLanguage('?gait','en'), 'en')
  assert.equal(preferredLanguage('?lab&lang=zh&at=old','en'), 'zh')
  assert.equal(preferredLanguage('?voice&versions&lang=en','zh'), 'en')
  assert.equal(preferredLanguage('?lang=invalid','en'), 'en')
})

test('lab and voice panels include English labels for text and accessible controls',()=>{
  for (const file of ['index.html','duckvoice/index.html','duckvoice/speak.html','duckvoice/songs.html']) {
    const html = readFileSync(new URL('../web/'+file,import.meta.url),'utf8')
    for (const match of html.matchAll(/>([^<>]+)<|(?:title|placeholder|aria-label|alt)="([^"]+)"/gu)) {
      const label = (match[1] || match[2]).trim()
      if (/\p{Script=Han}/u.test(label)) assert.ok(messages[label],file+' · '+label)
    }
  }
})

test('all seven capability families, support notes and criteria have English text',()=>{
  const strings = [families, scope, gaps, metrics].flatMap(dict=>Object.values(dict).flat(3))
  for (const {rule} of Object.values(routines)) strings.push(rule)
  for (const item of summaries({rows:[]})) strings.push(item.name,item.metric,item.result,item.note)
  for (const text of strings) assert.doesNotMatch(english(text),/\p{Script=Han}/u,text)
  assert.equal(english(verdict([1,-1],true,true)), 'Mixed')
  assert.equal(english(verdict([1],false,true)), 'Unverified')
  assert.equal(english(verdict([1],true,true)), 'Ahead')
})

test('run, round, candidate and push labels preserve numbers, units and the outcome',()=>{
  assert.equal(english('第 3 遍 · 未过'),'Run 3 · Failed')
  assert.equal(english('第 251 轮 · 停车复测 ✓'),'Round 251 · Braking retest ✓')
  assert.equal(english('同一时刻 · 第 203 轮'),'Same onset · Round 203')
  assert.equal(english('第 1 轮 · 候选 13 · 偏差 0.052'),'Round 1 · Candidate 13 · Error 0.052')
  const push = condition('moonwalk',{value:-.25,pushStart:1.6})
  assert.equal(english('修正前 S29 · '+push+' · 未通过 · 该档 0/3'),
    'Before fix S29 · Replay 1.60 s · -0.25 N · Failed · This group 0/3')
  assert.equal(english(metrics.strafe+' '+metric({score:-.000183,unit:'m/s'})),'Lateral speed -0.183 mm/s')
  assert.equal(english(metric({score:2,unit:'次'})),'2 jumps')
  assert.equal(english('左脚离地'),'Left lifted')
  assert.equal(english('右脚着地'),'Right planted')
})

test('preserve source log and unknown text even when they contain known UI terms',()=>{
  for (const s of ['{"reason":"失稳","score":0.25}','未知描述包含起身和动作','20261231T020319503903Z-52d9767fc8ef','Hello, little duck!']) {
    assert.equal(english(s),s)
  }
  assert.equal(english('连听好奇 A、B'),'Play Curious A then B')
  assert.equal(english('V16 · 辅音过渡'),'V16 · Consonant transitions')
})
