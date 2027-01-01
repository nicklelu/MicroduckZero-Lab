import {summaries, tally, breakdown, supineSummary} from './coverage.js'
import {condition, metric, metrics} from './measure.js'
import {families, scope, gaps, sources, strafeStudies, midpointStudies, supineStudies, routines} from './catalog.js'

const $ = id => document.getElementById(id)
const main = $('dashboard')
function el(tag, cls, ...children) {
  const node = document.createElement(tag)
  if (cls) node.className = cls
  node.append(...children)
  return node
}
function link(name, href) {
  const a = el('a', '', name)
  a.href = href
  if (href.startsWith('https:')) {
    a.target = '_blank'
    a.rel = 'noopener'
  }
  return a
}
const small = text => el('small','',text)
const cell = (...parts) => el('div','',...parts)
function tag(value) {
  const t = el('span','pill',value)
  t.dataset.tag = value
  return t
}
async function read(url, optional=false) {
  const res = await fetch(url)
  if (!res.ok) {
    if (optional && res.status===404) return null
    throw Error('读取失败 · '+url+' · '+res.status)
  }
  return url.endsWith('.json') ? res.json() : res.text()
}
function intro(title, text, action) {
  const lead = el('div','lead',cell(el('h1','',title),el('p','',text)),action)
  main.append(lead)
}
const labels = ['能力与指标','官方支持范围','Zero 支持范围','官方实测','Zero 实测','结论 / Zero − 官方']
const headings = () => el('div','matrix heads',...labels.map(t=>cell(t)))
const missing = value => value === '—' ? '暂无数据' : value
const evidence = key => link(({product:'产品说明',policy:'模型清单',training:'注册任务',audio:'声音说明'})[key]+' ↗',sources[key])

function detail(row, archiveId) {
  const [status, official, zero, cite='policy'] = scope[row.id]
  const select = el('select')
  select.setAttribute('aria-label',row.title+' · 实验条件')
  for (const [i, trial] of row.zero.entries()) select.add(new Option(condition(row.id,trial),i))
  const o = cell(), z = cell(), diff = cell()
  const passed = row.zero.filter(v=>v.passed).length
  const supported = passed===0 ? '未通过' : passed<row.zero.length || ['seat','carry'].includes(row.id) ? '部分支持' : '已支持'
  const ref = cell(tag(status),small(official),evidence(cite))
  if (row.policy) ref.append(small(row.policy))
  const controls = cell(el('strong','',row.title),small(metrics[row.id]),select)
  if (row.id==='strafe') for (const [label,batch] of strafeStudies) {
    controls.append(small(link('横移诊断 '+label+' ↗','/?lab&at='+batch+'#demo-official-strafe-0')))
  }
  const content = el('div','matrix sub', controls,ref,cell(tag(supported),small(zero)),o,z,diff)
  function measured(element,trial,group) {
    if (!trial) {
      element.replaceChildren(row.policy?'未加载':'无匹配权重')
      return
    }
    const angle = ['front','back','roll','wheel'].includes(row.id) ? '末段倾角 '+trial.endTilt.toFixed(1) : '峰值倾角 '+trial.tilt.toFixed(1)
    element.replaceChildren(el('strong','',metric(trial)), small(angle+'°'),
      small((trial.repeats?'该档 '+tally(trial.repeats):trial.passed?'本组通过':'本组未过')+' · 共 '+tally(group)),
      link('回放 ↗','/?lab'+(archiveId?'&at='+archiveId:'')+'#'+trial.key))
    if (row.id==='back' && group.every(g=>g.repeats?.length)) {
      const n=group.flatMap(g=>g.repeats)
      const average=group.every(g=>g.passed)?' · 均时 '+(group.reduce((s,g)=>s+g.score,0)/group.length).toFixed(3)+' s':''
      element.append(small((trial.attempts!=null?'一次起身 ':'合计 ')+tally(n)+average))
    }
    if (row.id==='strafe' && trial.doubleSupport!=null)
      element.append(small('双脚着地 '+trial.doubleSupport+'/'+trial.commandFrames+' 帧'))
  }
  select.onchange = () => {
    const a = row.zero[select.value], b = row.official?.find(v=>v.value===a.value)
    measured(o,b,row.official)
    measured(z,a,row.zero)
    if (b?.score == null || a.score == null || a.unit!==b.unit) {
      diff.replaceChildren('不可比较')
      return
    }
    const d = a.score-b.score, places = a.unit.endsWith('/s') ? 3 : a.unit==='s' ? 2 : 1
    const text = Number(d.toFixed(places))
    diff.replaceChildren((text>0?'+':'')+text.toFixed(places)+' '+a.unit,
      small(!a.passed || !b.passed ? '含未通过样本' : '本组实测差值'))
  }
  select.onchange()
  return content
}

function family(item, index, opened, records) {
  const id = item.ids[0] || 'voice'
  const [official,zero,cite] = families[id]
  const details = el('details','family')
  details.open = opened.has(id)
  details.ontoggle = () => details.open ? opened.add(id) : opened.delete(id)
  const title = cell(el('strong','',item.name),small(item.metric))
  title.prepend(el('span','index',String(index+1).padStart(2,'0')))
  const summary = el('summary','matrix', title,
    cell(tag(id==='skate'?'支持 · 需轮组':id==='voice'?'支持 · 音频':'支持'),small(official)),
    cell(tag(item.status), small(zero)),
    cell(el('strong','',missing(item.b)),small(breakdown(item,'official'))),
    cell(el('strong','',missing(item.a)),small(breakdown(item,'zero'))),
    cell(tag(item.result),small(item.diff)))
  const note = el('div','note',cell(item.note),evidence(cite))
  if (records.main) note.append(link('实验记录 ↗','/?history#'+records.main))
  if (id==='drive') note.append(link('两米直行对照 ↗','/?gait'+(records.walk?'&at='+records.walk:'')))
  if (id==='voice') note.append(link('DuckVoice Zero · 英文自由试听 →','/?voice'),
    link('小鸭唱歌 →','/?voice&songs'),
    link('语音版本对比 →','/?voice&versions'),
    link('试听短鸣 ↗','/?lab'+(records.main?'&at='+records.main:'')+'#voices'))
  details.append(summary,note)
  if (id==='balance' && records.probe) {
    const results = supineSummary([...item.rows,...(item.extra || []),...records.probe.rows].filter(r=>r.id==='back'))
    if (results) {
      const r=results
      const lines=cell(el('strong','','仰卧一次起身 '+r.groups+'/25 档 · Zero '+r.successes+'/75 次'),
        small('五档主测、额外八档和十二档中间角。每档三遍全过且没有自动重试才计入。官方按连续轨迹测得 '+r.official+'/75 次站稳。'))
      if (r.zeroMean!=null) {
        lines.append(small('站稳均时 · Zero '+r.zeroMean.toFixed(4)+' s，官方 '+r.officialMean.toFixed(4)+' s。Zero 快 '+r.faster+' 档、持平 '+r.tied+' 档、慢 '+r.slower+' 档。'))
      }
      const study = supineStudies[records.main]
      if (study) lines.append(link('25 档逐遍对照 ↗','/?lab&at='+study.grid+'#demo-zero-back-15'))
      details.append(el('div','note',lines))
      if (records.holdout) {
        const other=records.holdout.rows.find(row=>row.id==='back')
        const miss=other.zero.find(t=>!t.passed) || other.zero[0]
        details.append(el('div','note',cell('独立插值测试 · 未参与调参，不计入上述 25 档。Zero 一次起身 '+tally(other.zero)+'，官方站稳 '+tally(other.official)+'。'),
          link('独立回放 ↗','/?lab&at='+records.holdout.archiveId+'#'+miss.key)))
      }
    }
  }
  if (item.rows.length) {
    const rule = item.rows[0].zero[0]?.repeats ? '每档三遍均成功才通过，分数取三遍均值，倾角取最大值。可在回放中切换遍次。' : '此批按单遍记录。'
    details.append(el('p','hint','下方可切换测试条件。'+rule))
    for (const row of item.rows) details.append(detail(row,records.main))
  }
  if (item.extra?.length) {
    const text = item.extra.map(r=>r.title+'　官方 '+tally(r.official)+' / Zero '+tally(r.zero)).join('　')
    summary.children[0].append(small('另有八档复测 ↓'))
    for (const [idx, side] of [[3,'official'],[4,'zero']]) {
      summary.children[idx].append(small('另测起身 '+tally(item.extra.flatMap(r=>r[side]||[]))))
    }
    details.append(el('div','note',cell('额外八档初姿 · 与主测分开统计。'+text),
      link('复测记录 ↗','/?history#'+records.extra)))
    for (const row of item.extra) details.append(detail(row,records.extra))
  }
  if (id==='balance' && records.probe) {
    const {archiveId, rows} = records.probe
    const back = rows.find(r=>r.id==='back')
    const note = cell('仰卧中间角 · 另测 '+back.zero.length+' 档，不并入主测。上版需要重试的两档 ')
    for (const v of back.zero.filter(t=>[-.0875,.1375].includes(t.value)))
      note.append(link(v.value+' rad · '+metric(v)+' ↗','/?lab&at='+archiveId+'#'+v.key),'　')
    details.append(el('div','note',note,link('中间角记录 ↗','/?history#'+archiveId)),detail(back,archiveId))
  }
  for (const [name,ref,ours,key] of gaps[id] || []) {
    details.append(el('div','gap',el('strong','',name),cell('官方 · '+ref),cell('Zero · '+ours),evidence(key)))
  }
  return details
}

function overview() {
  intro('能力对比','按动作核对双方支持范围和本机实测成绩。展开各行，可切换测试条件并查看双方回放。',
    el('div','actions',link('六项趣味动作 →','/?lab#routines'),link('查看训练历史 →','/?history')))
  const tools = el('div','tools'), totals = el('div','totals')
  const list = el('section','board'), info = el('p','hint')
  const rules = el('details','rules',el('summary','','如何判断支持与超越'),
    el('p','','官方支持范围依据产品说明、公开模型与使用手册。只有训练任务、缺少权重或需额外硬件的子项会单独说明。Zero 的支持状态按本项目的仿真验收范围统计。'),
    el('p','','零通过也会保留实测值。双方使用相同 XML 位置舵机，主测未复现官方 BAM 电机与指令延迟。VelStand 低速与 Roller 在主测中几乎未移动，坐立也未正常完成。此类结果无法证明 Zero 超越官方。'),
    el('p','','起身用时取各自成功均值，差值只比较双方均成功的相同初姿。其他差值均按 Zero 减官方计算，四舍五入前作差。仅在多组可比测试中速度和稳定性均无退化且至少一项更优时标记已超越。'),
    el('div','sources', ...Object.keys(sources).map(evidence)))
  const meta = el('div','tools',totals)
  main.append(meta,info,list,rules)
  const expanded = new Set()
  let items = [], filter = '全部', version, records = {}
  const toggle = el('button','expand','展开全部')
  const filters = el('div','filters')
  tools.append(filters,toggle)
  meta.prepend(tools)
  const visible = t => items.filter(item=>t==='全部' || item.result===t)
  function render() {
    for (const b of filters.children) {
      b.setAttribute('aria-pressed',String(b.dataset.filter===filter))
      b.textContent = b.dataset.filter+' '+visible(b.dataset.filter).length
    }
    const rows = visible(filter)
    list.replaceChildren(headings(), ...rows.map(item=>family(item,items.indexOf(item),expanded,records)))
    if (!rows.length) list.append(el('p','empty','目前没有符合这个结论的能力。'))
    const n = status => items.filter(i=>i.status===status).length
    totals.textContent = 'Zero 已支持 '+n('已支持')+' 类　部分支持 '+n('部分支持')+' 类'
    toggle.textContent = rows.length && rows.every(i=>expanded.has(i.ids[0]||'voice')) ? '收起全部' : '展开全部'
  }
  for (const text of ['全部','已超越','各有优劣','落后','持平','待验证']) {
    const button = el('button')
    button.dataset.filter = text
    button.onclick = () => { filter=text; render() }
    filters.append(button)
  }
  toggle.onclick = () => {
    const expand = [...list.querySelectorAll('details')].some(d=>!d.open)
    for (const d of list.querySelectorAll('details')) d.open = expand
    toggle.textContent = expand ? '收起全部' : '展开全部'
  }
  const rerun = $('rerun')
  rerun.onclick = async () => {
    rerun.disabled = true
    try {
      const res = await fetch('/run',{method:'POST',headers:{'X-Microduck':'run'}})
      if (!res.ok) throw Error(res.status===409?'已有实验运行中':'启动失败')
      $('status').textContent = '正在启动…'
    } catch(e) { $('status').textContent = e.message; rerun.disabled = false }
  }
  async function update() {
    let busy = false
    try {
      const [data,runs] = await Promise.all([read('/behaviors.json',true),read('/status.json',true)])
      busy = Boolean(data?.active || runs?.active)
      const next = [data?.version,data?.rows.length,data?.active,data?.recoveryArchive,busy,runs?.version,runs?.active,data?.error,runs?.error].join('/')
      $('status').textContent = busy?'实验更新中':'MuJoCo 仿真 · 未上实机'
      rerun.disabled = busy
      if (version !== next) {
        const extra = data?.recoveryArchive ? await read('/history/'+data.recoveryArchive+'/behaviors.json') : null
        records = {main:!data?.active && data?.archiveId, walk:!runs?.active && runs?.archiveId, extra:data?.recoveryArchive}
        const probe = data?.midpointsArchive || midpointStudies[records.main]
        if (probe) records.probe = await read('/history/'+probe+'/behaviors.json',true)
        const study = supineStudies[records.main]
        if (study) records.holdout = await read('/history/'+study.holdout+'/behaviors.json',true)
        items = summaries(data || {rows:[]},runs?.results,extra)
        version = next
        const count = side => data?.rows.reduce((n,r)=>n+(r[side]?.length || 0),0) || 0
        info.textContent = data?.error || runs?.error || (!data ? '未加载动作测试。使用 python -m lab.watch --alpha --behaviors 生成对照。' :
          '动作实验 '+data.rows.length+' 项　·　官方 '+count('official')+' 组　/　Zero '+count('zero')+' 组　·　'+(data.repeats?'每组重置三遍，全部成功才通过。':'')+'两米直行另测，官方横移和轮滑对指令幅度与延迟敏感。')
        render()
      }
    } catch(e) { $('status').textContent = '连接中断'; info.textContent = e.message }
    finally { setTimeout(update, busy ? 1000 : 4000) }
  }
  return update()
}

const names = {rounds:'步态优化与轻推', status:'步态回归', behaviors:'全身动作对照', search:'参数搜索', materials:'早期调参材料'}
const stamp = date => new Date(date).toLocaleString('zh-CN',{hour12:false})
function notes(text) {
  const body = el('div','notes')
  body.translate = false
  body.lang = 'en'
  for (const line of text.split('\n')) {
    if (!line || line.startsWith('# ')) continue
    if (line.startsWith('## ')) body.append(el('h3','',line.slice(3)))
    else if (line.startsWith('### ')) body.append(el('h4','',line.slice(4)))
    else body.append(el('p','',line.replace(/^- /,'').replaceAll('**','').replaceAll('`','').replace(/\[([^\]]+)\]\([^)]+\)/g,'$1')))
  }
  return body
}
function batchReview(row, folder) {
  const summary = el('summary','',row.kind==='materials'?'材料目录':'查看批次明细')
  const review = el('details','reviewLog',summary)
  review.ontoggle = async () => {
    if (!review.open || review.children.length>1) return
    const body = el('div','reviewBody','读取中…')
    review.append(body)
    try {
      const data = await read(folder+row.kind+'.json')
      body.replaceChildren()
      if (row.kind==='rounds') {
        const base = '/?gait&rounds&at='+row.id+'#'
        for (const trial of data.rounds) {
          const result = trial.fell ? '摔倒' : trial.passed ? '通过' : '未通过'
          const title = '#'+trial.index+' · '+trial.stage+' · '+result
          body.append(cell(link(title,base+'round-'+trial.index),
            small((trial.arrival==null?'未到达':trial.arrival.toFixed(2)+' s')+' · '+trial.candidates+' 个候选')))
        }
      } else if (row.kind==='behaviors') {
        if (data.repeats) body.append(cell('每组 '+data.repeats+' 遍，全部成功才算通过。'))
        if (data.recoveryArchive) body.append(link('额外八档初姿 · 对照与回放 →','/?lab&at='+data.recoveryArchive))
        const probe = data.midpointsArchive || midpointStudies[row.id]
        if (probe) body.append(link('仰卧十二档中间角 · 对照与回放 →','/?lab&at='+probe))
        for (const trial of data.rows) body.append(cell(
          link(trial.title,'/?lab&at='+row.id+'#'+trial.zero[0].key),
          small('官方 '+tally(trial.official)+' · Zero '+tally(trial.zero))))
        if (data.voice) body.append(cell('四路声音',small('起声差 '+data.voice.skewMs.toFixed(3)+' ms')))
      } else if (row.kind==='status') {
        for (const [id,r] of Object.entries(data.results)) {
          const [kind,name] = id.split('-')
          const state = r.passed==null?'仅观察':r.passed?'通过':'未通过'
          const label = {zero:'稳走',initial:'初版',alpha:'官方',sprint:'冲刺'}[kind]
          body.append(cell(label+' · '+data.names[name],small(
            state+(r.arrival?' · '+r.arrival.toFixed(2)+' s':'')+' · 倾角 '+r.peakTilt.toFixed(1)+'°')))
        }
      } else if (row.kind==='materials') {
        for (const file of data.files) body.append(cell(file))
      } else if (row.kind==='search') {
        body.append(cell('搜索条件',small(JSON.stringify(data.options))))
        if (row.count) {
          const trials = await read(folder+'trials.jsonl')
          for (const line of trials.trim().split('\n')) {
            const trial = JSON.parse(line)
            if (trial.object && row.audio) {
              body.append(cell(link(trial.key,folder+trial.key),
                small(trial.result.seconds+' s · '+trial.result.rmsDBFS+' dBFS')))
            } else if (trial.object && data.options.replay==='routines-v1') {
              const r = trial.result
              body.append(cell(link(routines[r.action].name+' · '+condition(r.action,r)+' ↗',
                '/?lab&search&at='+row.id+'#'+trial.key),small(trial.key+' · '+metric(r)+' · '+r.reason)))
            } else if (trial.object && data.options.replay) {
              const [,round,n] = trial.key.match(/^try-(\d+)-(\d+)\.bin$/)
              const m = trial.result.metrics
              const caption = data.options.align?'轨迹筛选':'短筛 '+tally(m)
              body.append(cell(link('第 '+round+' 轮 · 候选 '+(+n+1)+' ↗',
                '/?lab&search&at='+row.id+'#'+trial.key),small(caption+' · '+trial.result.reason)))
            } else body.append(cell(trial.key,small(JSON.stringify(trial.result))))
          }
        }
      }
    } catch(e) {body.textContent = e.message}
  }
  return review
}
function entry(row) {
  const folder = '/history/'+row.id+'/'
  const time = row.recorded ? row.recorded*1000 : row.started
  const links = el('div','actions')
  const primary = row.kind === 'rounds' ? 'gait&rounds' : row.kind==='status' ? 'gait' : row.kind==='search' ? 'lab&search' : 'lab'
  if (row.finished) {
    if (row.audio && !row.error) links.append(link('试听本批 →',(row.songs?'/?voice&songs&at=':'/?voice&at=')+row.id))
    if (row.replays && !row.error) links.append(link('查看回放 →','/?'+primary+'&at='+row.id))
    links.append(link('结果 JSON',folder+row.kind+'.json'))
    if (row.count && row.kind!=='materials') links.append(link('逐条记录',folder+'trials.jsonl'))
    links.append(link('当时的笔记',folder+'notes.txt'))
  }
  const title = row.title || names[row.kind]
  const quantity = row.audio ? row.audio+' 条音频' : row.kind==='materials'?row.count+' 份文件':row.kind==='search'?row.count+' 条候选'+(row.replays?' · 含回放':''):row.replays+' 条回放'
  const tr = el('article','batch',cell(el('strong','',title),small(stamp(time)+(row.imported?' · 历史导入':''))),
    cell(tag(row.state),small(quantity)),cell('源码与配置 '+row.source.slice(0,10),small(row.id)),links)
  tr.id = row.id
  if (row.finished) tr.append(batchReview(row,folder))
  if (row.error) tr.append(el('p','problem',row.error))
  return tr
}
async function historyPage() {
  intro('训练历史','每次搜索与复测分批保存，保留成功、失败和中断记录。历史回放只读取当时封存的数据。',link('返回能力对比 →','/'))
  const [log,rounds] = await Promise.all([read('/notes.txt'),read('/rounds.json',true)])
  const list = el('section','ledger')
  const selector = el('select')
  selector.setAttribute('aria-label','按实验类型筛选')
  selector.add(new Option('全部实验',''))
  for (const [id,title] of Object.entries(names)) selector.add(new Option(title,id))
  main.append(el('div','tools',el('h2','','实验批次'),selector),list)
  if (rounds?.rounds.length) {
    const roll = rounds.rounds
    const timeline = el('details','rules',el('summary','','逐轮步态 · 基线与 '+(roll.length-1)+' 轮优化'))
    timeline.append(el('p','','每轮保留一个入选参数组。标记“摔倒”的回放同样可查看。点击轮次查看参数、指标与轨迹。'))
    const panel = el('div','stages')
    for (const r of roll) {
      const a = link('#'+r.index+' '+(r.fell?'摔倒':r.passed?r.arrival.toFixed(2)+' s':'未通过'),'/?gait#round-'+r.index)
      a.title = r.stage
      if (!r.passed) a.className='miss'
      if ([rounds.sprint,rounds.selected].includes(r.index)) a.className='adopted'
      panel.append(a)
    }
    timeline.append(panel)
    main.append(timeline)
  }
  main.append(el('details','rules',el('summary','','调参复盘 · 假设、失败与下一步'),notes(log)),
    el('p','hint','归档位于 training_history/。导入批次的时间取原结果文件修改时间，源码与笔记取导入时版本。早期记录只包含曾保存的材料，无法还原已被覆盖的候选。'))
  let all = [], version
  function render() {
    const records = all.filter(r=>!selector.value || r.kind===selector.value)
    list.replaceChildren(...records.map(entry))
    if (!records.length) list.append(el('p','empty','还没有这类记录。'))
  }
  selector.onchange = render
  async function refresh() {
    try {
      const data = await read('/history.json')
      const next = JSON.stringify(data)
      $('status').textContent = data.filter(r=>r.finished).length+' 批已归档'
      if (version !== next) {
        all = data
        render()
        if (!version && location.hash) $(location.hash.slice(1))?.scrollIntoView()
        version = next
      }
    } catch(e) { $('status').textContent = '归档读取失败' }
    finally { setTimeout(refresh,5000) }
  }
  return refresh()
}
export function mount(page) {
  return page === 'history' ? historyPage() : overview()
}
