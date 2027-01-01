import {metric as formatMetric} from './measure.js'
// Each entry compares a defined subset. Do not mix unmatched trials into a win.
const f = (n, digits = 2) => n == null ? '—' : n.toFixed(digits)
const mean = (a, field) => a.length ? a.reduce((v, r) => v + r[field], 0) / a.length : null
const wins = a => a.filter(r => r.passed).length
export const tally = a => a?.length ? wins(a) + '/' + a.length : '—'

// Only pair the exact grid and three complete resets. An old archive without
// attempt counts cannot establish that a rise succeeded without a retry.
export function supineSummary(rows) {
  const zero = rows.flatMap(row=>row?.zero || [])
  const ref = rows.flatMap(row=>row?.official || [])
  const angles = Array.from({length:25},(_,i)=>(i-12)/80)
  const complete = trials => trials.length===angles.length && angles.every(v=>
    trials.some(t=>t.value===v && t.repeats?.length===3 && t.repeats.every(r=>r.value===v)))
  if (!complete(zero) || !complete(ref)) return null
  const runs = zero.flatMap(t=>t.repeats)
  if (!runs.every(r=>Number.isInteger(r.attempts))) return null
  const once = r => r.passed && r.attempts===1
  const result = {
    groups:zero.filter(t=>t.repeats.every(once)).length,
    successes:runs.filter(once).length,
    official:ref.flatMap(t=>t.repeats).filter(r=>r.passed).length
  }
  if (result.groups!==25 || result.official!==75) return result
  const gaps = zero.map(t=>Math.round(1000*(t.score-ref.find(o=>o.value===t.value).score)))
  return {...result, zeroMean:mean(zero,'score'), officialMean:mean(ref,'score'),
    faster:gaps.filter(x=>x<0).length, tied:gaps.filter(x=>x===0).length,
    slower:gaps.filter(x=>x>0).length}
}
// Do not pool a hardware proxy or an unmatched extension with the paired trials.
export function breakdown(item, side) {
  const counts = (ids, title) => {
    const groups = ids.map(id => item.rows.find(r=>r.id===id)?.[side])
    return groups.every(group=>group?.length) ? title+' '+tally(groups.flat()) : ''
  }
  const parts = {
    drive: [[item.ids,'手柄']],
    crouch: [[['crouch'],'蹲伏'],[['seat'],'低坐']],
    balance: [[['balance'],'站立']],
    pick: [[['pick'],'低头'],[['carry'],'叼行']],
    kickL: [[['kickL','kickR'],'球'],[['kickBox'],'方块']],
    skate: [[['skate'],'滑行'],[['wheel'],'起身']]
  }
  return (parts[item.ids[0]] || []).map(args=>counts(...args)).filter(Boolean).join(' · ')
}
const delta = (a, b, unit, places = 2) => a == null || b == null ? '无对照' :
  (a > b ? '+' : '') + f(a-b, places) + unit

// Positive differences favour Zero. A failed or unrun reference is insufficient
// evidence for a win, even when one isolated motion is faster.
export function verdict(gains, matched, complete) {
  if (!matched || !gains.length || !gains.every(Number.isFinite)) return '待验证'
  const plus = gains.some(g => g > 1e-6)
  const minus = gains.some(g => g < -1e-6)
  if (plus && minus) return '各有优劣'
  if (minus) return '落后'
  if (!complete) return '待验证'
  return plus ? '已超越' : '持平'
}

export function summaries(data, runs, extra=null) {
  const by = Object.fromEntries(data.rows.map(r => [r.id, r]))
  const items = []
  function add(name, ids, partial, metric, a, b, diff, note, result = '待验证') {
    const rows = ids.map(id => by[id]).filter(Boolean)
    const z = rows.flatMap(r => r.zero)
    const ready = rows.length === ids.length
    const status = !ready ? '待测试' : !wins(z) ? '未支持' :
      partial || wins(z) !== z.length ? '部分支持' : '已支持'
    items.push({name, ids, status, count:tally(z), metric, a, b, diff, note,
      result:ready ? result : '待验证', rows})
  }
  const sprint = runs?.['sprint-walk'], alpha = runs?.['alpha-walk']
  const walk = r => r?.passed ? f(r.arrival)+' s · '+f(r.yawPeak,1)+'°' : '—'
  const all = ids => ids.every(id => by[id]?.zero.every(r => r.passed))
  const matched = ids => ids.every(id => by[id]?.official?.length && by[id].official.length === by[id].zero.length &&
    by[id].zero.every((r,i) => r.value === by[id].official[i].value && r.unit === by[id].official[i].unit))
  const motion = ['drive','strafe','steer']
  const recovered = ['back','front']
  const kicks = ['kickL','kickR']
  const collect = (ids, side) => ids.flatMap(id => by[id]?.[side] ?? [])
  const grab = (id, side) => by[id]?.[side]?.[0]
  const score = (id, side) => grab(id,side)?.score
  const paired = sprint?.passed && alpha?.passed
  const gaitVerdict = paired ? verdict([alpha.arrival-sprint.arrival, alpha.yawPeak-sprint.yawPeak,
    alpha.rollPeak-sprint.rollPeak, alpha.swayMm-sprint.swayMm], true, false) : '待验证'
  add('行走与速度跟踪', motion, false, '2 米用时 · 朝向峰值', walk(sprint), walk(alpha),
    paired ? delta(sprint.arrival,alpha.arrival,' s')+' · '+delta(sprint.yawPeak,alpha.yawPeak,'°',1) : '无对照',
    '两米直行比较 Alpha 与 Zero 冲刺。手柄另测 VelStand，低速下几乎不迈步，连续变向待测。', gaitVerdict)

  const seat = side => score('seat',side) == null ? '—' : f(score('seat',side),1)+' mm'
  add('蹲伏与坐立', ['crouch','seat'], true, '低坐下降量',seat('zero'),seat('official'),
    delta(score('seat','zero'),score('seat','official'),' mm',1),'低坐可切换。未验证臀部接地，下降深度不代表速度。')

  const [z, o] = ['zero','official'].map(side => collect(recovered,side))
  const balanced = ['balance',...recovered]
  const recovery = a => a.length ? tally(a)+' · '+f(mean(a.filter(r => r.passed),'score'))+' s' : '—'
  const common = z.map((r,i) => [r,o[i]]).filter(([a,b]) => a.passed && b?.passed)
  const gap = common.map(([a,b]) => b.score-a.score)
  const pairedTime = gap.length ? ' · 同组 '+delta(mean(common.map(pair=>pair[0]),'score'),
    mean(common.map(pair=>pair[1]),'score'),' s') : ''
  const poses = ['zero','official'].map(side => mean(collect(['balance'],side),'tilt'))
  const result = verdict([wins(z)-wins(o), ...gap, poses[1]-poses[0]],
    matched(balanced) && common.length > 0, all(balanced) && wins(o) === o.length)
  add('站立与起身', balanced, true, '五档起身 · 成功均时',recovery(z),recovery(o),
    matched(recovered) ? delta(wins(z), wins(o),' 组',0)+pairedTime : '无对照',
    '仰卧 '+tally(by.back?.zero)+'，俯卧 '+tally(by.front?.zero)+'。另测站立抗扰 '+tally(by.balance?.zero)+'。', ['已超越','持平'].includes(result)?'待验证':result)

  const tip = side => score('pick',side) == null ? '—' : f(score('pick',side),1)+' mm'
  add('喙部抓取', ['pick','carry'],true,'标准组喙尖最低高度',tip('zero'),tip('official'),
    delta(score('pick','zero'),score('pick','official'),' mm',1),
    '简化夹具叼行 '+tally(by.carry?.zero)+'。缺真实下喙、寻物和匹配抓取模型。')

  const [ours, ref] = ['zero','official'].map(side => collect(kicks,side))
  const ball = a => a.length ? f(mean(a,'score'),3)+' m/s · '+f(mean(a,'tilt'),1)+'°' : '—'
  const object = [...kicks,'kickBox']
  const gains = ref.length ? [wins(ours)-wins(ref), mean(ours,'score')-mean(ref,'score'),
    mean(ref,'tilt')-mean(ours,'tilt'),wins(by.kickBox?.zero ?? [])-wins(by.kickBox?.official ?? [])] : []
  add('踢球与踢物',object,false,'球速与倾角的峰值均值',ball(ours),ball(ref),
    ref.length ? delta(mean(ours,'score'),mean(ref,'score'),' m/s',3)+' · '+delta(mean(ours,'tilt'),mean(ref,'tilt'),'°',1) : '无对照',
    '踢球 '+tally(ours)+'，方块 Zero '+tally(by.kickBox?.zero)+' / 官方 '+tally(by.kickBox?.official)+'。官方沿用踢球模型。',
    verdict(gains,matched(object) && ref.every(r=>r.passed),all(object) && by.kickBox?.official?.every(r=>r.passed)))

  const blades = side => {
    const speed = score('skate',side)
    if (speed == null) return '—'
    return formatMetric({score:speed,unit:'m/s'})
  }
  add('轮滑与特技',['skate','low','wheel','spin','roll'],true,'轮滑均速 · 目标 0.30 m/s',
    blades('zero'),blades('official'),delta(score('skate','zero'),score('skate','official'),' m/s',3),
    '轮上起身 '+tally(by.wheel?.zero)+'，旋转 '+tally(by.spin?.zero)+'，无轮前滚翻 '+tally(by.roll?.zero)+'。坡道和配件切换待测。')
  items.push({name:'发声与合唱',status:data.voice?'部分支持':'待测试', count:data.voice?'4 路':'—',
    metric:'四路起声时间差', a:data.voice?f(data.voice.skewMs,3)+' ms':'—', b:'—',diff:'无对照',
    result:'待验证',note:'模拟时钟与短鸣。缺真机互听、网络同步和扬声器延迟。',rows:[],ids:[]})
  // Separate the selection grid from additional angles. Do not count repeated
  // measurements or unrelated historical runs as independent confirmations.
  if (extra && extra.archiveId===data.recoveryArchive && !extra.error && !extra.active) {
    for (const item of items) {
      item.extra = extra.rows.filter(row=>item.ids.includes(row.id))
      if (item.extra.some(row=>row.zero.some(trial=>!trial.passed))) {
        if (item.status==='已支持') item.status='部分支持'
        if (['已超越','持平'].includes(item.result)) item.result='待验证'
      }
    }
  }
  return items
}
