import {mountLab} from '/lab.js'
const query = new URLSearchParams(location.search)
const lab = query.has('lab')
const root = query.has('at') ? '/history/'+encodeURIComponent(query.get('at')) : ''
const pastRounds = root && query.has('rounds')
import * as T from 'three'
import { OrbitControls } from '/orbit.js'
import { STLLoader } from '/stl.js'

const $ = id => document.getElementById(id)
const get = async path => {
  const response = await fetch(path)
  if (!response.ok) throw new Error(path + ' · HTTP ' + response.status)
  return response
}
function error(message) {
  $('error').hidden = !message
  $('error').textContent = message
}
const stage = $('scene')
const scene = new T.Scene()
const camera = new T.PerspectiveCamera(33, 1, .005, 12)
camera.up.set(0, 0, 1)
const bodies = []
let controls, renderer, dirty = true
const pos = new T.Vector3()
const base = new T.Vector3(0, 0, .123)
const views = {reset: [.37, -.5, .166], front: [.63, 0, .08], side: [0, -.63, .06]}
function view(name) {
  if (!controls) return
  camera.position.copy(controls.target).add(new T.Vector3(...views[name]))
  controls.update()
}
for (const name of Object.keys(views)) $(name).onclick = () => view(name)

async function buildScene() {
  renderer = new T.WebGLRenderer({antialias:true, alpha:true})
  renderer.setPixelRatio(Math.min(2, devicePixelRatio))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.PCFSoftShadowMap
  stage.appendChild(renderer.domElement)
  controls = new OrbitControls(camera, renderer.domElement)
  controls.addEventListener('change', () => { dirty = true })
  controls.enablePan = false
  controls.minDistance = .23
  controls.maxDistance = 2.8
  controls.maxPolarAngle = Math.PI / 2 - .02
  controls.target.copy(base)
  view('reset')
  new ResizeObserver(() => {
    dirty = true
    camera.aspect = stage.clientWidth / stage.clientHeight
    camera.updateProjectionMatrix()
    renderer.setSize(stage.clientWidth, stage.clientHeight)
  }).observe(stage)
  scene.add(new T.HemisphereLight(0xffffff, 0xb0bcc1, 1.7))
  const sun = new T.DirectionalLight(0xfff9ef, 2.25)
  sun.position.set(.4,-.35,.88)
  sun.castShadow = true
  sun.shadow.mapSize.set(1024,1024)
  Object.assign(sun.shadow.camera, {left:-.37, right:.37, top:.37, bottom:-.37, near:.01, far:2})
  sun.shadow.normalBias = .0004
  scene.add(sun, sun.target)
  const plane = new T.Mesh(new T.PlaneGeometry(12,12), new T.ShadowMaterial({opacity:.19}))
  plane.receiveShadow = true
  scene.add(plane)
  const grid = new T.GridHelper(10, 200, 0x739487, 0x94aca2)
  grid.rotation.x = Math.PI / 2
  grid.material.transparent = true
  grid.material.opacity = .36
  scene.add(grid)
  scene.fog = new T.Fog(0xe6ede9,.65,2.1)
  const finish = new T.Mesh(new T.PlaneGeometry(.008,.85), new T.MeshBasicMaterial({color:0x18986d}))
  finish.position.set(2,0,.0002)
  scene.add(finish)
  const parts = await (await get('/parts.json')).json()
  const wheels = []
  const rollerParts = lab ? await (await get('/rollers.json')).json() : []
  const loader = new STLLoader()
  const meshes = new Map()
  const numbers = str => str.split(' ').map(Number)
  async function assemble(parts, groups) {
    await Promise.all(parts.map(async part => {
    if (!meshes.has(part.mesh)) meshes.set(part.mesh, loader.loadAsync('/'+part.mesh+'.stl'))
    const geometry = await meshes.get(part.mesh)
    const color = new T.Color().setRGB(...numbers(part.color).slice(0,3), T.SRGBColorSpace)
    const mesh = new T.Mesh(geometry, new T.MeshStandardMaterial({color, roughness:.64}))
    mesh.castShadow = mesh.receiveShadow = true
    mesh.position.fromArray(numbers(part.pos))
    const [w,x,y,z] = numbers(part.quat)
    mesh.quaternion.set(x,y,z,w).normalize()
    if (!groups[part.body]) {
      groups[part.body] = new T.Group()
      scene.add(groups[part.body])
    }
    groups[part.body].name = part.name
    groups[part.body].add(mesh)
    }))
  }
  await Promise.all([assemble(parts,bodies),assemble(rollerParts,wheels)])
  function prop(geometry, color) {
    const obj = new T.Mesh(geometry,new T.MeshStandardMaterial({color,roughness:.48}))
    obj.castShadow = true
    scene.add(obj)
    return obj
  }
  const ball = prop(new T.SphereGeometry(.035,32,20),0xd34882)
  const box = prop(new T.BoxGeometry(.07,.07,.07),0xcd6336)
  const block = prop(new T.BoxGeometry(.012,.012,.012),0xd34882)
  const pads = ['upper','lower'].map(() => prop(new T.BoxGeometry(.004,.022,.008),0xf7b339))
  // Use the same geometry and recorded body transforms for stills and playback.
  const portrait = new T.OrthographicCamera(-.16,.16,.16,-.16,.005,3)
  portrait.up.copy(camera.up)
  return (frames, offset, record=trial, canvas=null) => {
    const rollers = record.scene === 'rollers'
    finish.visible = !lab
    const place = (body,index) => {
      body.visible = index > 0
      if (!body.visible) return
      const i = offset + 13 + index * 7
      body.position.fromArray(frames,i)
      body.quaternion.set(frames[i+4],frames[i+5],frames[i+6],frames[i+3]).normalize()
    }
    for (const groups of [bodies,wheels]) {
      groups.forEach((body,index) => {
        if ((groups === wheels) !== rollers) body.visible = false
        else place(body,record.bodies ? record.bodies.indexOf(body.name) : index)
      })
    }
    const indexOf = name => record.bodies?.indexOf(name) ?? -1
    place(ball,record.scene === 'ball' ? indexOf('ball') : -1)
    place(box,record.scene === 'box' ? indexOf('ball') : -1)
    place(block,indexOf('block'))
    pads.forEach((pad,i) => place(pad,indexOf(i?'lower':'upper')))
    pos.set(frames[offset+1],frames[offset+2],0)
    sun.position.copy(pos).add(new T.Vector3(.4,-.35,.88))
    sun.target.position.copy(pos)
    if (canvas) {
      const source = renderer.domElement
      const size = Math.min(source.width, source.height)
      portrait.left = -(portrait.right = .16*source.width/size)
      portrait.bottom = -(portrait.top = .16*source.height/size)
      portrait.updateProjectionMatrix()
      portrait.position.copy(pos).add(new T.Vector3(.43,-.65,.37))
      portrait.lookAt(pos.add(new T.Vector3(.01,0,.13)))
      grid.visible = false
      renderer.render(scene,portrait)
      grid.visible = true
      canvas.getContext('2d').drawImage(source,(source.width-size)/2,(source.height-size)/2,
        size,size,0,0,canvas.width,canvas.height)
      dirty = true
      return
    }
    // For straight trials, track forward only so lateral sway stays visible.
    if (selected === 'walk') pos.y = 0
    pos.add(base)
    camera.position.add(pos).sub(controls.target)
    controls.target.copy(pos)
    controls.update()
    renderer.render(scene,camera)
  }
}

let state, trial, frames, draw, selected = 'walk', kind = 'sprint', currentKey, ticket = 0
let elapsed = 0, playing = !matchMedia('(prefers-reduced-motion: reduce)').matches
const methods = {sprint:'Zero 冲刺', zero:'Zero 稳走', alpha:'Alpha', initial:'初版', round:'优化'}
let pushKey = null
const key = () => pushKey ?? kind + '-' + (isRound() ? roundIndex : selected)
const fixed = (n, digits=2) => n.toFixed(digits)
const labels = [['前进距离','m'],['前向速度','m/s'],['横向偏移','cm'],['身体倾角','°'],['朝向','°']]
$('meters').innerHTML = labels.map(([name, unit]) => '<div>'+name+'<br><b>—</b>'+unit+'</div>').join('')
const meters = $('meters').querySelectorAll('b')
function report(r) {
  if (!r) return '等待实验数据'
  const push = r.force.some(Boolean) ? '第 '+r.pushStart+' 秒施力 0.5 N，持续 0.1 秒。' : ''
  if (r.fell) return push + (r.arrival ? fixed(r.arrival)+' 秒过线，' : '') + '第 '+fixed(r.seconds)+' 秒触发跌倒判定。'
  if ('arrival' in r) {
    return push + (r.arrival ? fixed(r.arrival)+' 秒到达 2 米。' : '未抵达 2 米。') +
      '单脚支撑占 '+fixed(r.single*100,1)+'%，左右换脚 '+r.switches+' 次。双脚腾空占 '+fixed(r.flight*100,1)+'%。最大侧偏 '+fixed(r.deviation*100,1)+' cm。' +
      (r.stopYawPeak != null ? '停车朝向峰值 '+measure(r.stopYawPeak,'°')+'。' : '')
  }
  if (selected === 'stand') return '站立 '+fixed(r.seconds,1)+' 秒，最大倾角 '+fixed(r.peakTilt,1)+'°。'
  if (selected === 'squat') return '身体下降 '+fixed(r.drop*1000,1)+' mm。'+
    (kind === 'alpha' ? 'Alpha 站立策略仅请求降低 5 mm，本项只观察。' : '目标至少 10 mm。')
  return '最终转角 '+fixed(r.yaw,1)+'°，中心移动 '+fixed(Math.hypot(r.x,r.y)*100,1)+' cm。单脚支撑 '+fixed(r.single*100,1)+'%。'
}

let archive = {rounds:[], selected:null}, roundIndex = null
const linkedRound = () => location.hash.match(/^#round-(\d+)$/)?.[1]
const linkedPush = () => location.hash.slice(1)
window.addEventListener('hashchange', () => {
  if (lab || location.hash === '#coverage') return
  if (archive.pushes?.results[linkedPush()]) showPush(linkedPush())
  else showRound(Number(linkedRound()))
})
const isRound = () => kind === 'round'
const recordForView = () => pushKey ? archive.pushes?.results[pushKey] :
  isRound() ? archive.rounds[roundIndex] : state.results[key()]
const roundLabel = i => i === 0 ? '优化前' : '第 '+i+' 轮'
const measure = (n, unit, places=1) => n == null ? '—' : fixed(n, places)+unit
const stageHelp = {
  '优化前':'原 C99 步态，作为本次优化的起点。',
  '航向反馈':'调整髋关节转向与姿态反馈，抑制走偏。',
  '分段起步':'先建立左右交替支撑，再逐渐加大步幅。',
  '步频与步幅':'在减小摆动的基础上增加步频和前后摆腿幅度。',
  '速度与抗扰':'对比不同步幅和反馈增益，并测试四个方向的推力。',
  '减速停稳':'先收短步幅，再结束抬脚，减少停车时的扭动。',
  '停车抗扰':'调整减速时长和髋关节角度，降低受推后停车时的朝向偏差。',
  '全周期复测':'用四个方向、17 个受推时刻筛选停车参数。此处回放无推力直行。',
  '冲刺提速':'扩大步幅和步频，测试快速直行。',
  '双腿蹬伸':'两腿在每次支撑时协同伸展，尝试腾空。',
  '极限步幅':'增加摆腿幅度，测试高速下的平衡极限。',
  '落脚制动':'过线前将脚落在身体前方，减小前冲。',
  '加速与减速':'同时调整起步、加速和过线后的停稳表现。',
  '高速冲刺':'在能停稳的参数中寻找更短的两米用时。',
  '冲刺调速':'微调步频、步幅与姿态反馈。',
  '平地计时':'对比能停稳的候选，单独保留两米用时最短的一组。',
  '冲刺抗扰':'加入不同方向的轻推测试，此处回放无推力冲刺。',
  '冲刺复测':'比较多个受推时刻的恢复能力，此处回放无推力冲刺。',
  '前倾修正':'测试前倾超过阈值时的髋踝补偿。',
  '减速平衡':'逐渐调整抬腿幅度、蹬伸和姿态反馈，减小过线前的前倾。',
  '持续偏航修正':'在偏航持续偏大时改变转向反馈。',
  '偏航与抗扰':'比较不同偏航阈值对受推恢复的影响。',
  '停车姿态':'调整左右脚收步时机和停车时的髋关节角度。',
  '偏航复测':'比较不同受推窗口下的转向和落脚表现。',
  '停车复测':'保持冲刺中段速度，调整停车阶段的步幅和支撑。'
}
function clearPush() {
  if (pushKey) history.replaceState(null, '', location.pathname + location.search)
  pushKey = null
}
function showPush(id) {
  if (!archive.pushes?.results[id]) return
  kind = 'sprint'
  pushKey = id
  selected = id.split('-')[2]
  history.replaceState(null, '', '#'+id)
  select()
  window.scrollTo(0,0)
}
function pushMenu() {
  const data = archive.pushes
  $('pushPanel').hidden = !data || kind !== 'sprint'
  $('seePushes').disabled = !data
  $('swapPush').hidden = !pushKey
  if (!data) {
    $('sweepScore').textContent = '正在准备轻推回放…'
    return
  }
  if (kind !== 'sprint') return
  const {baseline,current,steps,directions,results} = data
  const total = steps.length * directions.length
  const count = profile => Object.keys(results).filter(id => id.startsWith('push-'+profile+'-') && results[id].passed).length
  const caption = '第 '+baseline+' 轮 '+count(baseline)+'/'+total+'　→　第 '+current+' 轮 '+count(current)+'/'+total
  $('sweepScore').textContent = $('pushCaption').textContent = caption
  if (pushKey) {
    const [,profile,dir,offset] = pushKey.split('-')
    const other = Number(profile) === current ? baseline : current
    $('swapPush').textContent = '同一时刻 · 第 '+other+' 轮'
    $('swapPush').onclick = () => showPush('push-'+other+'-'+dir+'-'+offset)
  }
  const grid = $('pushGrid')
  grid.replaceChildren()
  const head = grid.createTHead().insertRow()
  for (const label of ['方向','轮次', ...steps.map(t => fixed(t)+' s')]) {
    const cell = document.createElement('th')
    cell.textContent = label
    head.append(cell)
  }
  for (const dir of directions) {
    const group = grid.createTBody()
    for (const profile of [baseline,current]) {
      const row = group.insertRow()
      if (profile === baseline) {
        const label = row.insertCell()
        label.textContent = state.names[dir]
        label.rowSpan = 2
      }
      row.insertCell().textContent = '#'+profile
      steps.forEach((t,i) => {
        const id = 'push-'+profile+'-'+dir+'-'+i
        const r = results[id]
        const button = document.createElement('button')
        button.textContent = r.passed ? '✓' : '×'
        button.title = [roundLabel(profile), state.names[dir], fixed(t)+' 秒', r.passed?'通过':r.fell?'摔倒':'未通过'].join(' · ')
        button.setAttribute('aria-label',button.title)
        button.setAttribute('aria-pressed',String(pushKey === id))
        button.classList.toggle('miss',!r.passed)
        button.onclick = () => showPush(id)
        row.insertCell().append(button)
      })
    }
  }
}
$('seePushes').onclick = () => $('pushPanel').scrollIntoView({block:'start'})
function showRound(i) {
  if (!archive.rounds[i]) return
  clearPush()
  kind = 'round'
  selected = 'walk'
  roundIndex = i
  history.replaceState(null,'','#round-'+i)
  select()
}
$('roundPicker').onchange = e => showRound(Number(e.target.value))
$('before').onclick = () => showRound(0)
$('best').onclick = () => showRound(archive.selected)
$('sprintRound').onclick = () => showRound(archive.sprint)
$('prev').onclick = () => showRound(roundIndex-1)
$('next').onclick = () => showRound(roundIndex+1)

function fillRounds() {
  const entries = archive.rounds
  const fastest = entries.reduce((best,r) => r.passed && (!best || r.arrival < best.arrival) ? r : best,null)
  $('fastest').disabled = !fastest
  $('fastest').onclick = () => showRound(fastest?.index)
  $('timeline').disabled = !entries.length
  $('roundCount').textContent = entries.length < archive.total
    ? '回放生成中 '+entries.length+'/'+archive.total : (entries.length-1)+' 轮 + 基线'
  const list = $('roundList')
  $('roundPicker').replaceChildren()
  list.replaceChildren()
  for (const r of entries) {
    const picked = r.index === archive.selected || r.index === archive.sprint
    $('roundPicker').add(new Option(roundLabel(r.index)+(r.index ? ' · '+r.stage : '')+(picked?' ✓':''),r.index))
    const btn = document.createElement('button')
    btn.className = 'roundRow'+(picked?' adopted':'')
    btn.setAttribute('aria-label',roundLabel(r.index)+(r.index?' '+r.stage:'')+(picked?' 已采用':''))
    btn.dataset.index = r.index
    const outcome = r.fell ? '摔倒' : r.passed ? measure(r.arrival,' s',2) : '未通过'
    const cells = [r.index ? '#'+String(r.index).padStart(2,'0') : '优化前',
                   measure(r.yawPeak,'°'),measure(r.swayMm,' mm'),outcome]
    cells.forEach((v,j) => {
      const cell = document.createElement('span')
      cell.textContent = v
      if (j === 3 && !r.passed) cell.className = 'orange'
      btn.append(cell)
    })
    btn.onclick = () => {
      showRound(r.index)
      if (innerWidth <= 960) window.scrollTo(0,0)
    }
    list.prepend(btn)
  }
}
function roundMenu() {
  const r = archive.rounds[roundIndex]
  $('roundPicker').value = roundIndex
  $('prev').disabled = roundIndex === 0
  $('next').disabled = roundIndex === archive.rounds.length-1
  $('best').disabled = archive.selected == null
  $('sprintRound').disabled = archive.sprint == null
  $('roundState').textContent = [r.passed ? '直行通过' : r.fell ? '摔倒' : '未通过',
     roundIndex === archive.selected ? '稳走已采用' : roundIndex === archive.sprint ? '冲刺已采用' : '',
     r.candidates > 1 ? '本轮 '+r.candidates+' 组候选' : ''].filter(Boolean).join(' · ')
  for (const b of $('roundList').children) {
    const current = Number(b.dataset.index) === roundIndex
    b.setAttribute('aria-pressed', String(current))
    if (current) {
      const list = $('roundList')
      const dy = b.getBoundingClientRect().top-list.getBoundingClientRect().top
      if (dy < 0 || dy+b.offsetHeight > list.clientHeight) list.scrollTop += dy - list.clientHeight/2
    }
  }
  $('stage').textContent = roundLabel(roundIndex)+(roundIndex?' · '+r.stage:'')
  $('roundReport').textContent = (stageHelp[r.stage] || '')+report(r)
  $('params').replaceChildren()
  for (const [name,value] of Object.entries(r.params)) {
    const item = document.createElement('span')
    const num = document.createElement('b')
    num.textContent = value
    item.append(name,num)
    $('params').append(item)
  }
}
function comparison() {
  const walk = selected === 'walk'
  $('compare').hidden = !walk
  $('race').hidden = !walk
  if (!walk) return
  const rows = [['优化前',archive.rounds[0],isRound() && !roundIndex]]
  if (isRound() && roundIndex && roundIndex !== archive.selected && roundIndex !== archive.sprint)
    rows.push([roundLabel(roundIndex),recordForView(),true])
  rows.push(['Zero 冲刺',state.results['sprint-walk'],kind === 'sprint' || isRound() && roundIndex === archive.sprint])
  rows.push(['Zero 稳走',state.results['zero-walk'],kind === 'zero' || isRound() && roundIndex === archive.selected])
  rows.push(['官方 Alpha',state.results['alpha-walk'],kind === 'alpha'])
  if (kind === 'initial') rows.push(['初版步态',recordForView(),true])
  $('comparisons').replaceChildren()
  $('bars').replaceChildren()
  const maxSpeed = Math.max(...rows.map(([,r]) => r?.middleSpeed || 0))
  for (const [name,r,current] of rows) {
    if (!r) continue
    if (r.middleSpeed && !isRound()) {
      const bar = document.createElement('div')
      const speed = document.createElement('b')
      speed.textContent = measure(r.middleSpeed,' m/s',3)
      bar.style.setProperty('--ratio', 100*r.middleSpeed/maxSpeed+'%')
      if (current) bar.style.setProperty('--bar','var(--green)')
      bar.append(name,speed)
      $('bars').append(bar)
    }
    const tr = document.createElement('tr')
    if (current) tr.className = 'current'
    const cells = [name,measure(r.arrival,' s',2),r.arrival ? fixed(2/r.arrival,3)+' m/s' : '—',
      measure(r.middleSpeed,' m/s',3),measure(r.flight*100,'%'),
      measure(r.swayMm,' mm'),measure(r.yawPeak,'°'),measure(r.rollPeak,'°'),measure(r.stopYawPeak,'°'),
      measure(r.deviation*100,' cm'),measure(r.single*100,'%')]
    for (const value of cells) {
      const cell = document.createElement('td')
      cell.textContent = value
      tr.append(cell)
    }
    $('comparisons').append(tr)
  }
}
async function refreshRounds() {
  try {
    const next = await (await get(root+'/rounds.json')).json()
    if (next.error && !root) throw new Error(next.error)
    if (!state || pushKey && !next.pushes || isRound() && !next.rounds[roundIndex] && roundIndex < next.total) return
    if (next.rounds.length !== archive.rounds.length || next.selected !== archive.selected ||
        next.sprint !== archive.sprint || next.total !== archive.total || next.version !== archive.version ||
        Boolean(next.pushes) !== Boolean(archive.pushes)) {
      const changed = next.version !== archive.version
      archive = next
      fillRounds()
      pushMenu()
      if (archive.rounds.length) {
        if (archive.pushes?.results[linkedPush()]) {
          showPush(linkedPush())
        } else if (roundIndex === null && archive.rounds[linkedRound()]) {
          showRound(Number(linkedRound()))
        } else if (isRound() && !archive.rounds[roundIndex]) {
          showRound(archive.rounds.length-1)
        } else if (isRound() && changed) {
          select()
        } else if (isRound()) {
          roundMenu()
          comparison()
        } else comparison()
      }
    }
  } catch (e) {
    $('timeline').title = '回放暂不可用 · '+e.message
  } finally { if (!root) setTimeout(refreshRounds, archive.rounds.length < archive.total ? 900 : 5000) }
}

function menu() {
  document.body.classList.toggle('review', isRound())
  $('experiments').hidden = isRound() || Boolean(pastRounds)
  $('archive').hidden = $('roundbar').hidden = !isRound()
  if (isRound()) roundMenu()
  pushMenu()
  comparison()
  const done = Object.keys(state.results).length
  const busy = !!state.active && !root
  const [method, task] = state.active?.split('-') || []
  $('status').textContent = (state.error ? '中断' : busy ? methods[method]+' · '+state.names[task] : '已完成')+' '+done+'/'+state.total
  $('progress').style.width = 100*done/state.total+'%'
  $('updated').textContent = '本轮开始于 '+new Date(state.version).toLocaleTimeString('zh-CN')
  $('rerun').disabled = busy || Boolean(root)
  $('title').textContent = state.names[selected]
  for (const b of $('policies').children) {
    const k = b.dataset.kind
    b.setAttribute('aria-pressed', String(k === kind))
    b.hidden = Boolean(pastRounds && k !== 'round')
    b.disabled = k === 'alpha' && !state.alpha || k === 'round' && !archive.rounds.length
    b.onclick = () => {
      if (k === 'round') return showRound((kind === 'sprint' ? archive.sprint : roundIndex) ?? archive.selected ?? archive.rounds.length-1)
      if (isRound()) history.replaceState(null, '', location.pathname + location.search)
      clearPush()
      kind = k
      if (kind === 'initial' || kind === 'sprint' && !state.sprintCases.includes(selected)) selected = 'walk'
      select()
    }
  }
  const entries = Object.entries(state.names).filter(([id]) =>
    kind === 'sprint' ? state.sprintCases.includes(id) : kind !== 'initial' || id === 'walk')
  const passed = entries.filter(([id]) => state.results[kind+'-'+id]?.passed).length
  const scored = entries.filter(([id]) => state.results[kind+'-'+id]?.passed !== null).length
  $('tally').textContent = passed+' / '+scored+' 通过'
  const picker = $('picker')
  picker.replaceChildren(...entries.map(([id, name]) => new Option(name, id)))
  picker.value = selected
  picker.onchange = () => { clearPush(); selected = picker.value; select() }
  picker.disabled = entries.length < 2
  $('cases').replaceChildren()
  entries.forEach(([id, label], i) => {
    const k = kind+'-'+id
    const result = state.results[k]
    const btn = document.createElement('button')
    btn.setAttribute('aria-pressed', String(!pushKey && id === selected))
    const num = document.createElement('small')
    num.textContent = String(i+1).padStart(2,'0')
    const score = document.createElement('span')
    score.className = result ? result.passed ? 'green' : 'orange' : ''
    score.textContent = result ? result.passed === null ? '仅观察' : result.passed ? '✓ 通过' : '未通过'
      : state.active === k ? '运行中' : '等待'
    btn.append(num, label, score)
    btn.onclick = () => {
      clearPush()
      selected = id
      select()
      if (innerWidth <= 890) window.scrollTo(0,0)
    }
    $('cases').append(btn)
  })
  const result = recordForView()
  const description = report(result)
  $('report').textContent = description
  $('sprintNote').hidden = kind !== 'sprint' || Boolean(root && !pastRounds)
  $('jump').hidden = !result?.force.some(Boolean)
  $('brake').hidden = !result?.arrival
  $('brief').textContent = pushKey ? roundLabel(pushKey.split('-')[1])+' · '+state.names[selected]+' · '+fixed(result.pushStart)+' 秒施力 · '+(result.passed?'通过':result.fell?'摔倒':'未通过')
    : result && 'arrival' in result && result.arrival
    ? '到达 '+fixed(result.arrival)+' s　·　中段 '+measure(result.middleSpeed,' m/s',3)+'　·　横摆 '+measure(result.swayMm,' mm')+'　·　朝向峰值 '+measure(result.yawPeak,'°')+'　·　侧倾峰值 '+measure(result.rollPeak,'°')
    : description
}
// The player, the thumbnails and the version comparison share one clip reader.
const clipCache = new Map()
function readClip(record) {
  const folder = record.archiveId ? '/history/'+encodeURIComponent(record.archiveId) : root
  const path = folder+'/'+record.key+'.bin'
  const archived = folder.startsWith('/history/')
  if (archived && clipCache.has(path)) return clipCache.get(path)
  const request = get(path).then(res=>res.arrayBuffer()).then(buffer=>{
    const data = new Float32Array(buffer)
    if (data.length !== Math.round(record.seconds*50)*record.width) throw Error('回放帧数不完整')
    return data
  })
  if (archived) {
    if (clipCache.size>=12) clipCache.delete(clipCache.keys().next().value)
    clipCache.set(path,request)
    request.catch(()=>clipCache.delete(path))
  }
  return request
}

async function select(demo, customFrames) {
  if (!lab) menu()
  const id = ++ticket
  const record = lab ? demo : recordForView()
  if (lab) selected = 'demo'
  else currentKey = state.version + key()
  frames = null
  trial = null
  for (const id of ['play','scrub']) $(id).disabled = true
  for (const b of meters) b.textContent = '—'
  $('chart').getContext('2d').clearRect(0,0,$('chart').width,$('chart').height)
  $('time').textContent = '0.00'
  $('duration').textContent = '—'
  $('scrub').value = 0
  $('left').parentElement.style.visibility = 'hidden'
  const label = lab ? (record?.search ? '仰卧筛选' : customFrames ? '手柄' : record?.engine==='C99' ? 'Zero' : '官方') : pushKey ? roundLabel(pushKey.split('-')[1]) : isRound() ? roundLabel(roundIndex) : methods[kind]
  $('mode').textContent = [label, record?.engine, '仿真回放'].filter(Boolean).join(' · ')
  $('loading').hidden = false
  $('loading').textContent = record ? '加载回放…' : '等待本轮实验完成…'
  if (renderer) renderer.domElement.style.visibility = 'hidden'
  $('force').hidden = true
  if (!record) return
  try {
    const data = customFrames || await readClip(lab ? record : {...record,key:key()})
    if (data.length !== Math.round(record.seconds*50)*record.width) throw Error('回放帧数不完整')
    if (id !== ticket) return
    trial = record
    frames = data
    elapsed = pushKey ? Math.max(0,trial.pushStart-.5) : 0
    $('scrub').max = trial.seconds
    $('duration').textContent = fixed(trial.seconds)+' s'
    if (draw) ready()
    else $('loading').textContent = '读取机器人模型…'
  } catch (e) { error(e.message) }
}
function ready() {
  dirty = true
  $('loading').hidden = true
  renderer.domElement.style.visibility = 'visible'
  $('left').parentElement.style.visibility = 'visible'
  for (const id of ['play','scrub']) $(id).disabled = false
  play(!matchMedia('(prefers-reduced-motion: reduce)').matches)
}
async function refresh() {
  try {
    const next = await (await get(root+'/status.json')).json()
    if (!state || state.version !== next.version || state.active !== next.active || state.error !== next.error) {
      state = next
      if (!state.alpha && kind === 'alpha') kind = 'zero'
      if (currentKey !== state.version+key() || !frames && recordForView()) await select()
      else menu()
    }
    error(state.error)
  } catch (e) {
    $('status').textContent = '连接中断'
    error('无法读取实验进度，请确认本地服务正在运行。')
    if (state) state.active = 'disconnected'
  } finally { if (!root) setTimeout(refresh, state?.active ? 250 : 1200) }
}
$('rerun').onclick = async () => {
  $('rerun').disabled = true
  $('status').textContent = '正在启动…'
  try {
    const res = await fetch('/run', {method:'POST', headers:{'X-Microduck':'run'}})
    if (!res.ok) throw new Error('无法启动实验 · '+res.status)
  } catch(e) { error(e.message); $('rerun').disabled = false }
}
function play(value) {
  if (value && trial && elapsed >= trial.seconds) elapsed = 0
  playing = value
  $('play').textContent = playing ? 'Ⅱ' : '▶'
}
play(playing)
$('play').onclick = () => play(!playing)
$('jump').onclick = () => {
  if (!trial) return
  elapsed = Math.max(0,trial.pushStart - .5)
  $('speed').value = '.25'
  play(true)
}
$('brake').onclick = () => {
  if (!trial?.arrival) return
  elapsed = Math.max(0, trial.arrival - .4)
  $('speed').value = '.5'
  play(true)
}
$('scrub').oninput = e => { play(false); elapsed = +e.target.value; dirty = true }
$('signal').onchange = () => { dirty = true }
function chart(frame) {
  const canvas = $('chart')
  const ctx = canvas.getContext('2d')
  const w = canvas.clientWidth, h = canvas.clientHeight
  if (canvas.width !== w * 2) {canvas.width = w * 2; canvas.height = h * 2}
  ctx.setTransform(2,0,0,2,0,0)
  ctx.clearRect(0,0,w,h)
  const x = i => 42+(w-44)*(i-frame+150)/300
  const body = $('signal').value === 'body'
  const extent = ['left','right'].includes(selected) ? 120 : 35
  const y = n => body ? h/2 - n*(h-22)/(2*extent) : h-10-n*(h-22)/20
  const labels = body ? ['● 朝向','● 侧倾'] : ['● 左脚','● 右脚']
  $('curveA').textContent = labels[0]
  $('curveB').textContent = labels[1]
  canvas.setAttribute('aria-label', body ? '机身朝向和侧倾角度' : '双脚参考点高度，单位毫米')
  for (let mm of body ? [-extent,0,extent] : [0,10,20]) {
    ctx.fillStyle = '#74807b'
    ctx.fillText(mm+(body?'°':' mm'),0,y(mm)+3)
    ctx.fillStyle = '#e4e8e4'
    ctx.fillRect(42,y(mm),w-42,1)
  }
  for (let foot=0; foot<2; foot++) {
    ctx.beginPath()
    ctx.strokeStyle = ['#008569','#e79027'][foot]
    ctx.lineWidth = 1.7
    for(let i=Math.max(0, frame-150); i<=Math.min(frame+150,frames.length/trial.width-1); i++) {
      const j = i*trial.width
      let value = frames[j+9+foot]*1000
      if (body) {
        const w=frames[j+23], qx=frames[j+24], qy=frames[j+25], qz=frames[j+26]
        const roll=Math.atan2(2*(w*qx+qy*qz),1-2*(qx*qx+qy*qy))
        value=(foot ? roll : frames[j+4])*180/Math.PI
      }
      ctx.lineTo(x(i),y(value))
    }
    ctx.stroke()
  }
  ctx.fillStyle='#213931'
  ctx.fillRect(x(frame),0,1,h)
}
let last = performance.now()
function tick(now) {
  const dt = Math.min(.25, (now-last)/1000)
  last = now
  if (frames && draw && (playing || dirty)) {
    if (playing) elapsed = Math.min(trial.seconds, elapsed+dt*Number($('speed').value))
    if (elapsed >= trial.seconds) play(false)
    const frame = Math.max(0,Math.min(frames.length/trial.width-1, Math.round(elapsed*50)-1))
    const i = frame*trial.width
    draw(frames,i)
    $('time').textContent = fixed(elapsed)
    $('scrub').value = elapsed
    const values = [frames[i+1],frames[i+6],frames[i+2]*100,frames[i+5]*180/Math.PI,frames[i+4]*180/Math.PI]
    meters.forEach((b,j) => b.textContent = fixed(values[j],j===0?3:j===1?2:1))
    ;['left','right'].forEach((name,j) => {
      const down = frames[i+11+j] === 1
      $(name).classList.toggle('ground',down)
      $(name).textContent = ['左脚','右脚'][j]+(down?'着地':'离地')
    })
    $('airborne').hidden = !!(frames[i+11] || frames[i+12])
    $('force').hidden = !trial.force.some(Boolean) || elapsed < trial.pushStart || elapsed > trial.pushStart + .1
    if (!$('force').hidden) $('force').textContent = $('title').textContent+' · '+Math.hypot(...trial.force)+' N × 0.1 s'
    chart(frame)
    dirty = false
  }
  requestAnimationFrame(tick)
}
const model = buildScene()
async function preview(canvas, record, seconds) {
  const [render,clip] = await Promise.all([model,readClip(record)])
  if (!canvas.isConnected) return
  render(clip, (Math.round(seconds*50)-1)*record.width, record, canvas)
  // Restore the live frame synchronously, even when paused.
  if (frames) draw(frames, Math.max(0,Math.round(elapsed*50)-1)*trial.width)
}
if (lab) mountLab(select, root, preview, readClip)
else if (pastRounds) {
  // An archived sweep has its own baseline and champions. Never mix in live scores.
  archive = await (await get(root+'/rounds.json')).json()
  const results = {}
  for (const [name, i] of [['sprint-walk',archive.sprint], ['zero-walk',archive.selected]])
    if (archive.rounds[i]) results[name] = archive.rounds[i]
  const names = {walk:'直行 2 米',forward:'向前推',back:'向后推',sideL:'向左推',sideR:'向右推'}
  state = {version:0, results, names, total:Object.keys(results).length,sprintCases:[],alpha:false}
  fillRounds()
  if (archive.pushes?.results[linkedPush()]) showPush(linkedPush())
  else showRound(Number(linkedRound() ?? archive.sprint ?? 0))
  if (archive.pushes && !pushKey) {
    const jump = document.createElement('a')
    jump.href = '#'+Object.keys(archive.pushes.results)[0]
    jump.textContent = '查看轻推对照'
    $('past').append('　', jump)
  }
  $('updated').textContent = ''
  $('status').textContent = archive.rounds.length+' 条步态记录'
} else if (root) refresh()
else refresh().then(refreshRounds)
model.then(fn => {
  draw = fn
  if (frames) ready()
  requestAnimationFrame(tick)
}).catch(e => { $('loading').textContent = '3D 模型加载失败 · '+e.message })
