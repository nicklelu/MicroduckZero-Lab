import {metric, metrics, condition, searchClip, routineRange} from './measure.js'
import {tally} from './coverage.js'
import {scope,strafeStudies,routines,routineArchive,earlyArchive,middleArchive,withRoutines,compareRoutines,previousEditions} from './catalog.js'

const $ = id => document.getElementById(id)
const terminal = ['front','back','roll','wheel']
const notes = {
  drive:'速度误差不超过 30%，停稳且未跌倒。左右摇杆可录制前后、横移和转向。当前模型中官方低速指令可能不迈步。',
  crouch:'降高至少 10 mm，保持 0.4 秒后起立并站稳。',
  seat:'高度降低至少 40 mm，保持 0.4 秒后站稳。未检查臀部接触。',
  balance:'向前或向后推 0.1 秒，峰值倾角小于 12°，末段站稳。',
  back:'从受重力沉降后的倒地姿态起身。6 秒内恢复，至少连续 0.4 秒保持直立、静止。',
  pick:'喙尖距地面不超过 5 mm，随后站起并保持平衡。未验证抓取。',
  carry:'简化双夹片以摩擦夹起 1 g 方块，带物前移超过 5 cm，末段保持两侧接触且高度超过 15 cm。',
  kickL:'指定脚接触直径 70 mm、质量 15 g 的球，前向速度超过 0.2 m/s，前移超过 20 cm 后机器人站稳。',
  kickBox:'左脚踢边长 70 mm、质量 15 g 的方块。要求触物、前移超过 20 cm、峰速超过 0.2 m/s 并站稳。Zero 选用踢物动作，官方沿用左脚踢球模型。',
  skate:'四只被动轮。推进均速误差不超过 30%，结束蹬伸后再滑行超过 5 cm，倾角小于 0.5 rad。',
  spin:'原地转动至少 330°，中心位移小于 15 cm，倾角小于 0.5 rad。无匹配官方模型。',
  roll:'不装轮组。前滚一周，转角误差小于 10°，前移超过 5 cm 并站稳。无匹配官方模型。'
}
const alias = {steer:'drive',strafe:'drive',low:'crouch',front:'back',wheel:'back',kickR:'kickL'}
const tilt = (id,r) => terminal.includes(id) ? r.endTilt : r.tilt
const node = (tag, label, cls) => {
  const el = document.createElement(tag)
  if (label != null) el.textContent = label
  if (cls) el.className = cls
  return el
}
function evidence(id, r) {
  switch (id) {
    case 'flamingo': return '左、右脚离地保持 '+r.holds.join(' / ')+' s'
    case 'happyHop': return '腾空 '+(r.jumpMs.join(' / ') || '0')+' ms · 机身抬高 '+r.riseMm+' mm'
    case 'madSpin': return '最大偏移 '+r.radiusMm+' mm'
    case 'moonwalk': return '左、右脚贴地后滑 '+r.slideMm.join(' / ')+' mm'
    case 'bow': return '保持 '+r.hold+' s · 喙尖最低 '+r.tipMm+' mm'
    case 'running': return (r.arrival ? '到达 2 m 用时 '+r.arrival.toFixed(2)+' s' : '未到达 2 m')+' · 中段腾空 '+r.flights+' 次'
  }
}

export function mountLab(load, root, preview, readClip) {
  let version, data, selected, side = 'zero', first = true
  {
    document.body.classList.add('lab')
    $('experiments').hidden = true
    for (const id of ['demoBar','demoPanel','scorecard']) $(id).hidden = false
    $('title').textContent = '动作实验'
    $('stick').hidden = Boolean(root) || document.documentElement.hasAttribute('data-replay')
  }
  if (root && new URLSearchParams(location.search).has('search')) {
    mountSearch(load,root).catch(e=>{ $('loading').textContent=e.message; $('status').textContent='读取失败' })
    return
  }
  function show(row, i=0, label='zero', update=true, pass=0) {
    if (!row?.[label]?.[i]) return
    selected = row
    side = label
    const group=row[side][i]
    const r=group.repeats?.[pass] || group
    $('repeat').hidden=!group.repeats
    if (group.repeats) {
      $('repeat').replaceChildren(...group.repeats.map((v,j) => new Option(
        '第 '+(j+1)+' 遍 · '+(v.passed?'通过':'未过'),j)))
      $('repeat').value=pass
      $('repeat').onchange=()=>show(row,i,side,true,Number($('repeat').value))
    }
    if (update) history.replaceState(null,'','#'+(side==='previous'?'previous-':'')+r.key)
    $('motion').value = row.id
    $('variant').replaceChildren(...row.zero.map((v,j) => new Option(condition(row.id,v),j)))
    $('variant').value = i
    $('title').textContent = row.title
    const trick = routines[row.id]
    if (trick) {
      $('criteria').textContent = trick.rule + (['flamingo','happyHop','bow'].includes(row.id)?'中心偏移小于 9 cm。':'')+
        '全程倾角小于 0.8 rad，最后 0.4 秒保持站稳。'
    } else {
      const [support, reference, zero] = scope[row.id]
      $('criteria').textContent = '官方 · '+support+' · '+reference+'。Zero · '+zero+'。'+notes[alias[row.id] || row.id]
    }
    if (r.doubleSupport != null) {
      $('criteria').textContent += ' 指令期间双脚同时接触地面 '+r.doubleSupport+'/'+r.commandFrames+' 帧，控制延迟 '+r.delayMs+' ms。'
      if (row.id==='strafe') $('criteria').textContent += ' 测速区间侧向位移 '+r.lateralMm.toFixed(3)+' mm。'
    }
    const title = side==='previous' ? row.previousTitle : row.archiveTitle || data.title
    $('brief').textContent = (title ? title+' · ' : '') + condition(row.id,r)+'　·　'+metrics[row.id]+' '+metric(r)+'　·　'+(r.passed?'通过':'未通过')
    if (r.attempts != null) {
      $('brief').textContent += '　·　起身尝试 '+r.attempts+' 次'
      $('criteria').textContent += ' Zero 仰卧要求一次起身。自动重试后站稳仍算未过，保留总用时。官方网络没有对应的尝试计数，按连续轨迹测量。'
    }
    if (r.stableFrom != null)
      $('criteria').textContent += ' 首个持续达标采样点为 '+r.stableFrom.toFixed(2)+' s。恢复用时按原规则记为该 20 ms 采样区间的起点。'
    if (group.repeats) {
      $('brief').textContent += '　·　该档 '+tally(group.repeats)
      $('criteria').textContent += ' 每档重新初始化三遍，三遍全部成功才算通过。卡片显示三遍均值与最大倾角，上方显示所选单遍。'
    }
    $('demoCards').replaceChildren()
    const comparing = Boolean(row.previous)
    const currentBatch = data.active ? undefined : row.archiveId || data.archiveId
    const batchFor = key => key==='previous' ? row.previousArchive : currentBatch
    const currentName = previousEditions[currentBatch] ? '增强版' : '本次复测'
    $('ours').textContent = comparing ? currentName : 'Zero'
    const previousName = row.previousArchive===previousEditions[middleArchive] ? '修正前 S29' : '上一版'
    $('theirs').textContent = comparing ? previousName : '官方模型'
    $('demoPanel').querySelector('h2').textContent = comparing ? '同条件版本对比' : '同条件对照'
    for (const key of ['zero',comparing?'previous':'official']) {
      const v = row[key]?.[i], button = $(key === 'zero' ? 'ours' : 'theirs')
      button.disabled = !v
      button.setAttribute('aria-pressed',key===side)
      button.onclick = () => show(row,i,key,true,pass)
      if (!v) {
        if (trick) $('demoCards').append(node('p','本遍 · '+evidence(row.id,r)),
          node('p',trick.name+' · Zero 自编动作，暂无同条件官方对照。'))
        else $('demoCards').append(node('p',row.policy ? '未加载官方对照。' : '官方对照待验证，当前清单无匹配权重。'))
        continue
      }
      const card = node('button')
      card.setAttribute('aria-pressed',key===side)
      const name = comparing ? (key==='zero'?currentName:previousName) : (key==='zero'?'Zero · C99':v.engine)
      card.append(node('span',name+'　'+(v.passed?'✓ 通过':'未通过')+(v.repeats?' '+tally(v.repeats):'')),
        node('b',metric(v)),node('small',(terminal.includes(row.id)?'末段':'最大')+'倾角 '+tilt(row.id,v).toFixed(2)+'°　·　整组 '+tally(row[key])))
      if (comparing) {
        const run = v.repeats[pass]
        const range = node('span',routineRange(row.id,run),'motionRange')
        if (!range.textContent) {
          readClip({...run,archiveId:batchFor(key)}).then(clip=>{
            range.textContent = routineRange(row.id,run,clip) || '幅度待测'
          }).catch(()=>{ range.textContent='幅度读取失败' })
        }
        const seconds = row.id==='running' ? run.arrival : run.settleTime
        const duration = row.id==='running' ? '跑完 2 m 用时' : '回稳用时'
        card.append(range,node('small',duration+' '+(seconds==null?'—':seconds.toFixed(2)+' s')))
      }
      if (v.attempts != null) card.append(node('br'),node('small','逐遍尝试次数 '+v.repeats.map(t=>t.attempts).join(' / ')))
      if (v.transport != null) {
        const contact = 'hit' in v ? (v.hit ? '已踢中' : '未踢中') : (v.clamped ? '保持夹持' : '已松脱')
        card.append(node('br'),node('small',contact+' · 前移 '+(100*v.transport).toFixed(1)+' cm'))
      }
      card.onclick = button.onclick
      $('demoCards').append(card)
    }
    if (comparing) {
      $('brief').textContent = (side==='previous'?previousName:currentName)+' · '+$('brief').textContent
      $('demoCards').append(node('p','本遍 · '+evidence(row.id,r)),node('p',trick.name+' · 两版均为 Zero 自编动作。'))
      $('criteria').textContent += ' 幅度与用时按所选遍次实测，从动作开始计时，回稳取最后一次超出站稳范围的采样时刻。'
      if (row.id==='madSpin') $('criteria').textContent += ' 每步转角按累计转角绝对值除以交替单脚支撑次数。'
    }
    if (row.id==='strafe') {
      const probe=node('p','横移诊断 · ')
      for (const [label,batch] of strafeStudies) {
        const a=node('a',label+' ↗')
        a.href='/?lab&at='+batch+'#demo-official-strafe-'+(r.value<0?1:0)
        probe.append(a,'　')
      }
      $('demoCards').append(probe)
    }
    for (const tr of $('demoRows').children) tr.classList.toggle('current',tr.id==='case-'+row.id)
    // A finished report and its clips must come from the same immutable batch.
    load({...r,archiveId:batchFor(side)})
  }
  function link() {
    const prev = location.hash.startsWith('#previous-')
    const key = location.hash.slice(prev ? '#previous-'.length : 1)
    for (const r of data.rows) for (const k of (prev ? ['previous'] : ['zero','official'])) {
      const i = r[k]?.findIndex(v=>v.key===key || v.repeats?.some(a=>a.key===key))
      if (i>=0) { show(r,i,k,false,r[k][i].repeats?.findIndex(a=>a.key===key) || 0); return true }
    }
    return false
  }
  {
    $('motion').onchange = () => show(data.rows.find(r => r.id === $('motion').value))
    $('variant').onchange = () => show(selected,Number($('variant').value),side)
    window.addEventListener('hashchange', () => { if (data && link()) window.scrollTo(0,0) })
    $('stick').onclick = async () => {
      const button = $('stick')
      button.disabled = true
      const held = new Set()
      const down = e => held.add(e.code), up = e => held.delete(e.code)
      window.addEventListener('keydown',down)
      window.addEventListener('keyup',up)
      try {
        $('brief').textContent = '用左摇杆或 WASD 移动，右摇杆或 Q / E 转向。录制后自动回放。'
        const axes = [], t0 = performance.now()
        while (axes.length < 125) {
          await new Promise(requestAnimationFrame)
          const pad = Array.from(navigator.getGamepads?.() || []).find(p=>p?.connected)
          const axis = (i,pos,neg) => {
            const a = -(pad?.axes[i] || 0)
            return Math.abs(a)>.12 ? Math.max(-1,Math.min(a,1)) : Number(held.has('Key'+pos))-Number(held.has('Key'+neg))
          }
          const sample = [axis(1,'W','S'), axis(0,'A','D'), axis(2,'Q','E')]
          while (axes.length < 125 && axes.length*20 <= performance.now()-t0) axes.push(sample)
          button.textContent = '录制 '+(axes.length/50).toFixed(1)+' s'
        }
        const response = await fetch('/drive',{method:'POST',headers:{'X-Microduck':'run','Content-Type':'application/json'},body:JSON.stringify(axes)})
        if (!response.ok) throw Error('手柄回放生成失败')
        const frames = new Float32Array(await response.arrayBuffer())
        history.replaceState(null,'',location.pathname+location.search)
        $('title').textContent = '手柄试驾'
        $('brief').textContent = axes.some(a=>a.some(Boolean)) ? '试驾 · 2.5 秒输入，前后为准备与停车' : '未收到摇杆或键盘输入，本次保持静止。'
        $('demoCards').replaceChildren(node('p','自定义输入不计入对照成绩。选择上方动作返回实验。'))
        $('criteria').textContent = notes.drive
        $('repeat').hidden=true
        $('motion').value = ''
        $('variant').replaceChildren()
        for (const b of [$('ours'),$('theirs')]) b.disabled = true
        load({seconds:5,width:125,force:[0,0],engine:'C99',scene:'flat'},frames)
      } catch(e) { $('brief').textContent = e.message }
      finally {
        window.removeEventListener('keydown',down)
        window.removeEventListener('keyup',up)
        button.disabled = false
        button.textContent = '录制手柄 · 2.5 秒'
      }
    }
  }
  function gallery() {
    const rows = data.rows.filter(row=>routines[row.id])
    $('routines').hidden = $('toRoutines').hidden = !rows.length || data.active
    if ($('routines').hidden) return
    const archiveId = rows[0].archiveId || data.archiveId
    $('middlePush').hidden = $('earlyPush').hidden = archiveId!==routineArchive
    $('middlePush').href = '/?lab&at='+middleArchive+'#routines'
    $('earlyPush').href = '/?lab&at='+earlyArchive+'#routines'
    $('routineHistory').hidden = !archiveId
    $('routineHistory').href = '/?history#'+archiveId
    $('routineCount').textContent = tally(rows.flatMap(r=>r.zero))+' 组通过'
    $('routineGallery').replaceChildren(...rows.map(row=>{
      const {name,time} = routines[row.id]
      const r = row.zero[0]
      const card = node('button'), canvas = node('canvas')
      canvas.width = canvas.height = 360
      canvas.setAttribute('aria-hidden','true')
      const heading = node('span',row.title,'routineName')
      heading.append(node('small',name))
      const detail = node('span',metrics[row.id]+' '+metric(r),'routineMeasure')
      detail.append(node('small',condition(row.id,r)+' · '+tally(row.zero)+' 组通过'))
      card.append(heading,canvas,detail,node('span','▶  回放','routinePlay'))
      card.onclick = () => { show(row); window.scrollTo(0,0) }
      preview(canvas,{...r,archiveId},time).catch(()=>canvas.replaceWith(node('span','预览不可用')))
      return card
    }))
  }
  function table() {
    gallery()
    $('motion').replaceChildren(...data.rows.map(r => new Option(r.group+' · '+r.title,r.id)))
    $('motion').value = selected?.id || ''
    $('demoRows').replaceChildren()
    for (const row of data.rows) {
      const tr = node('tr'), name = node('td'), b = node('button',row.title+' ↗')
      tr.id = 'case-'+row.id
      tr.classList.toggle('current',selected?.id===row.id)
      b.onclick = () => { show(row); window.scrollTo(0,0) }
      name.append(b)
      tr.append(name)
      const a = row.zero[0], o = row.official?.[0]
      for (const t of [metrics[row.id], tally(row.zero), tally(row.official), metric(a),metric(o),
        tilt(row.id,a).toFixed(1)+'°', o?tilt(row.id,o).toFixed(1)+'°':'—']) tr.append(node('td',t))
      $('demoRows').append(tr)
    }
    $('demoProgress').textContent = data.rows.length+' 项动作'
    $('skew').textContent = data.voice ? '模拟起声差 '+data.voice.skewMs.toFixed(3)+' ms。含时钟估计误差，未接入网络和扬声器。' : '等待声音实验。'
  }
  async function refresh() {
    try {
      const res = await fetch(root+'/behaviors.json')
      if (!res.ok) throw Error('请用 python -m lab.watch --behaviors 启动动作实验。')
      const next = await res.json()
      if (next.error) throw Error(next.error)
      const token = [next.version,next.rows.length,next.active].join('-')
      if (token !== version) {
        const changed = data?.version !== next.version
        const oldCount = changed ? 0 : data.rows.length
        let extra
        // Supplement a pre-routines live report only. Never alter an archived view.
        if (!root && !next.active && !next.rows.some(row=>routines[row.id])) {
          const res = await fetch('/history/'+routineArchive+'/behaviors.json')
          if (res.ok) extra = await res.json()
        }
        data = withRoutines(next,extra)
        const edition = data.rows.find(row=>routines[row.id])?.archiveId || data.archiveId
        // A fresh full benchmark can also be compared to S15. Historical views
        // only use the pair explicitly published for their own batch.
        const prior = previousEditions[edition] || (!root && previousEditions[routineArchive])
        if (!data.active && prior && edition!==prior && data.rows.some(r=>routines[r.id])) {
          const older = await fetch('/history/'+prior+'/behaviors.json')
          if (older.ok) data = compareRoutines(data,await older.json())
        }
        version = token
        if (changed) {
          selected = null
          $('voices').closest('.summary').hidden = !data.voice
          if (data.voice) $('voices').src = root+'/chorus.wav?v='+data.version
        }
        table()
        $('rerun').disabled = data.active
        $('status').textContent = data.active?'更新中 · '+data.rows.length+' 项':'已完成 · '+data.rows.length+' 项'
        const incoming = data.rows.slice(oldCount).some(row =>
          [...row.zero,...(row.official || [])].some(r => '#'+r.key === location.hash || r.repeats?.some(v=>'#'+v.key===location.hash)))
        const linked = (incoming || location.hash.startsWith('#previous-')) && link()
        if (!linked && !selected && data.rows.length && (!location.hash.startsWith('#demo-') || !data.active))
          show(data.rows[0],0,'zero',false)
        if (first && location.hash === '#voices') $('voices').scrollIntoView()
        if (location.hash === '#routines') $('routines').scrollIntoView()
        first = false
      }
    } catch (e) {
      $('loading').textContent = e.message
      $('status').textContent = '读取失败'
    } finally { if (!root) setTimeout(refresh,data?.active?900:4000) }
  }
  refresh()
}

async function mountSearch(load,root) {
  const [report, journal] = await Promise.all(['search.json','trials.jsonl'].map(async name=>{
    const response=await fetch(root+'/'+name)
    if (!response.ok) throw Error('无法读取搜索档案')
    return response.text()
  }))
  const {options,title}=JSON.parse(report)
  const entries=journal.trim().split('\n').map(line=>JSON.parse(line)).filter(r=>r.object)
  const format = r => {
    if (options.replay==='routines-v1') {
      const run = r.result
      return routines[run.action].name+' · '+condition(run.action,run)+' · '+(run.passed?'通过':'未通过')
    }
    const [,g,j] = r.key.match(/^try-(\d+)-(\d+)\.bin$/)
    return '第 '+g+' 轮 · 候选 '+(+j+1)+' · '+(options.align?'偏差 '+r.result.loss.toFixed(3):tally(r.result.metrics))
  }
  const candidates=$('motion'), offsets=$('variant')
  candidates.setAttribute('aria-label','选择轮次与候选')
  const routine = options.replay==='routines-v1'
  candidates.replaceChildren(...entries.map((r,i)=>new Option((routine?(i+1)+'. ':'')+format(r),r.key)))
  document.querySelector('#demoBar .tabs').hidden=true
  $('demoPanel').querySelector('h2').textContent='本次筛选'
  $('voices').closest('.summary').hidden=true
  $('scorecard').hidden=true
  $('title').textContent=title
  $('status').textContent=entries.length+' 个候选 · 已归档'
  if (routine) {
    offsets.hidden = true
    $('status').textContent=entries.length+' 次筛选 · 已归档'
    const showTrial = entry => {
      if (!entry) throw Error('本批没有这条动作记录')
      const {key,result:r} = entry
      candidates.value=key
      history.replaceState(null,'','#'+key)
      $('brief').textContent=format(entry)+' · '+metrics[r.action]+' '+metric(r)
      const hypothesis = node('span',options.hypothesis+'。')
      hypothesis.translate = false
      hypothesis.lang = 'zh-CN'
      const original = node('details')
      original.append(node('summary','原始假设'),hypothesis)
      $('criteria').textContent='本轮是单遍筛选，正式复测单独归档。'
      const detail=node('details')
      detail.append(node('summary','查看参数'),node('p',JSON.stringify({...options.base,...r.params})))
      detail.style.overflowWrap='anywhere'
      $('demoCards').replaceChildren(node('p',r.reason+' · 最大倾角 '+r.tilt.toFixed(1)+'°'),
        node('p',evidence(r.action,r)),original)
      if (r.params) $('demoCards').append(detail)
      return load({...r,key:key.slice(0,-4)})
    }
    candidates.onchange=()=>showTrial(entries[candidates.selectedIndex])
    return showTrial(location.hash?entries.find(r=>r.key===location.hash.slice(1)):entries[0])
  }
  const seconds=options.frames/options.hz
  let ticket=0
  async function show(entry,index) {
    const request=++ticket
    const {key,result}=entry
    candidates.value=key
    offsets.replaceChildren(...result.metrics.map((r,i)=>new Option(condition('back',r),i)))
    offsets.value=index
    history.replaceState(null,'','#'+key+'-'+index)
    const r=result.metrics[index]
    const message=options.align?'仅看预摆轨迹':r.passed?'窗口内站稳 '+r.score.toFixed(2)+' s':'窗口内未站稳'
    $('brief').textContent=format(entry)+'　·　'+message+(r.attempts!=null?'　·　起身尝试 '+r.attempts+' 次':'')
    const detail=node('details')
    detail.append(node('summary','查看候选参数'),node('p',JSON.stringify(result.params)))
    detail.style.overflowWrap='anywhere'
    $('demoCards').replaceChildren(node('p',result.reason+' · 代价 '+result.loss.toFixed(4)),
      node('p','末段最大倾角 '+r.endTilt.toFixed(2)+'° · 最终朝向 '+r.yaw.toFixed(2)+'°'),detail)
    $('criteria').textContent='仿真窗口 '+seconds.toFixed(2)+' s。仅显示实际跑过的条件，提前淘汰的候选可能只测了一个角度。正式成绩请看完整对照实验。'
    try {
      const response=await fetch(root+'/'+key)
      if (!response.ok) throw Error('读取候选回放失败')
      const raw=new Float32Array(await response.arrayBuffer())
      if (ticket===request) await load({search:true,seconds,width:125,engine:'C99',scene:'flat',force:[0,0]},
        searchClip(raw,options,result.metrics.length,index))
    } catch(e) {
      if (ticket===request) { $('loading').hidden=false; $('loading').textContent=e.message }
    }
  }
  const selected=()=>entries[candidates.selectedIndex]
  candidates.onchange=()=>show(selected(),0)
  offsets.onchange=()=>show(selected(),offsets.selectedIndex)
  const [key,index]=location.hash.slice(1).split(/(?<=\.bin)-/)
  const first=key ? entries.find(r=>r.key===key) : entries.reduce((a,b)=>a.result.loss<b.result.loss?a:b)
  if (!first?.result.metrics[index||0]) throw Error('本批没有这个候选或初姿')
  await show(first,Number(index||0))
}
