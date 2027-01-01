// The local C99 executable owns pronunciation, timing and all PCM generation.
// Keep personal takes separate from the project's immutable release archive.
const view = document.getElementById('voice')?.shadowRoot || document
const $=id=>view.getElementById(id)
const moods={excited:'兴奋',curious:'好奇',sad:'委屈',sleepy:'困倦'}
const tones={light:0,duck:65,bold:100}
const names={V13:'英文拼读',V14:'连读与柔化',V15:'轻声收尾',V16:'辅音过渡'}
const audio=$('audio'), editor=$('text'), engine=$('engine'), accent=$('accent')
const wave={canvas:view.querySelector('canvas'),time:$('time')}
const moodButtons=[...view.querySelectorAll('[data-mood]')]
const toneButtons=[...view.querySelectorAll('[data-tone]')]
let versions=[], mood='curious', generation=0, playing=false, frame, timer, controller
let url, currentRow
const takes=[]
let shown=5

function storageFailure() {
  $('storage').textContent='本机存储不可用，本次试听请下载 WAV 留存'
}
const database=new Promise((resolve,reject)=>{
  const request=indexedDB.open('duckvoice-zero',1)
  request.onupgradeneeded=()=>request.result.createObjectStore('takes',{autoIncrement:true})
  request.onsuccess=()=>resolve(request.result)
  request.onerror=()=>reject(request.error)
}).catch(()=>{ storageFailure(); return null })

function loadStore(db,key) {
  return new Promise((resolve,reject)=>{
    const store=db.transaction('takes').objectStore('takes')
    const request=key ? store.get(key) : store.openCursor(null,'prev')
    request.onerror=()=>reject(request.error)
    request.onsuccess=()=>{
      const result=request.result
      if (key || !result) return resolve(result)
      const {settings,seconds,created}=result.value
      takes.push({key:result.key,settings,seconds,created})
      result.continue()
    }
  })
}
const ready=database.then(db=>db && loadStore(db)).then(listTakes).catch(storageFailure)
async function saveTake(take) {
  const db=await database
  await ready
  const {settings,seconds,created}=take
  const entry={settings,seconds,created}
  if (db) {
    try {
      entry.key=await new Promise((resolve,reject)=>{
        const tx=db.transaction('takes','readwrite')
        const req=tx.objectStore('takes').add(take)
        tx.oncomplete=()=>resolve(req.result)
        tx.onabort=()=>reject(tx.error)
      })
    } catch { storageFailure() }
  }
  if (!entry.key) entry.temporary=take
  takes.unshift(entry)
  listTakes()
}

function caption(s) { return s.version+' · '+moods[s.mood]+' · '+s.accent+'%' }
function loadSettings(s) {
  editor.value=s.text
  engine.value=s.version
  mood=s.mood
  accent.value=s.accent
  changed()
}
function listTakes() {
  $('history').replaceChildren()
  $('empty').hidden=!!takes.length
  $('older').hidden=shown>=takes.length
  for (const entry of takes.slice(0,shown)) {
    const row=$('entry').content.firstElementChild.cloneNode(true)
    const {settings,seconds,created}=entry
    row.querySelector('strong').textContent=settings.text
    row.querySelector('small').textContent=caption(settings)+' · '+seconds.toFixed(2)+' s · '+
      new Date(created).toLocaleString('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'})
    row.querySelector('.reuse').onclick=()=>{
      loadSettings(settings)
      editor.focus()
    }
    row.querySelector('.listen').onclick=()=>{
      if (currentRow===row && playing) return stop()
      loadSettings(settings)
      currentRow=row
      row.classList.add('playing')
      start([settings],entry)
    }
    $('history').append(row)
  }
}
$('older').onclick=()=>{ shown+=5; listTakes() }

function sentence() {
  return editor.value.replace(/[‘’]/g,"'").replace(/[“”]/g,'"').replace(/[–—]/g,'-').trim()
}
function refresh() {
  for (const button of moodButtons) button.setAttribute('aria-pressed',button.dataset.mood===mood)
  for (const button of toneButtons) button.setAttribute('aria-pressed',tones[button.dataset.tone]===+accent.value)
  $('amount').textContent=accent.value+'%'
  $('count').textContent=editor.value.length+' / 120'
}
function stop() {
  generation++
  controller?.abort()
  clearTimeout(timer)
  cancelAnimationFrame(frame)
  audio.onended=null
  audio.pause()
  currentRow?.classList.remove('playing')
  currentRow=null
  playing=false
  $('all').classList.remove('playing')
  $('verb').textContent=url ? '重新试听' : '合成试听'
  if (url) paint(wave)
  else if (versions.length) $('state').textContent='准备试听'
}
function clearOutput() {
  if (url) URL.revokeObjectURL(url)
  url=null
  wave.peaks=null
  paint(wave)
  $('download').hidden=$('guesses').hidden=true
  $('time').textContent=''
}
function changed() {
  clearOutput()
  stop()
  refresh()
  $('error').hidden=true
}
function fail(message) {
  stop()
  $('error').textContent=message
  $('error').hidden=false
}
function settings() { return {text:sentence(),version:engine.value,accent:+accent.value,mood} }

async function generate(s,signal) {
  const r=await fetch('/duckvoice/speak',{method:'POST',signal,
    headers:{'Content-Type':'application/json','X-Microduck':'speak'},body:JSON.stringify(s)})
  if (r.status===400 && s.version!==versions[0]) throw Error('旧版无法展开这段输入，请缩短台词或选用最新版本。')
  if (!r.ok) throw Error(r.status===400 ? '请输入英文单词、数字或常用标点。' :
    '无法启动本机 C99 合成器。请检查编译器和本机实验室。')
  const raw=await r.arrayBuffer()
  const guessed=JSON.parse(r.headers.get('X-Guessed') || '[]')
  return {settings:s,raw,guessed,seconds:(raw.byteLength-44)/48000,created:Date.now()}
}

function start(queue,entry) {
  const ticket=++generation
  controller=new AbortController()
  const signal=controller.signal
  playing=true
  $('all').classList.add('playing')
  $('verb').textContent='停止'
  $('error').hidden=true
  async function next(i) {
    if (ticket!==generation) return
    clearOutput()
    const s=queue[i]
    mood=s.mood
    engine.value=s.version
    refresh()
    $('state').textContent=(entry?'正在读取 ':'正在合成 ')+caption(s)
    try {
      const take=entry ? entry.temporary || await loadStore(await database,entry.key) :
        await generate(s,signal)
      if (ticket!==generation) return
      if (!take) throw Error('本机记录不可用，请重新合成。')
      if (!entry) saveTake(take).catch(storageFailure)
      const {raw,guessed}=take
      drawWaveform(wave,raw)
      const words=guessed.map(pos=>s.text.slice(pos).match(/^[a-z']+/i)?.[0]).filter(Boolean)
      $('guesses').textContent='按规则拼读，发音可能不准的词有 '+[...new Set(words)].join('、')
      $('guesses').hidden=!words.length
      url=URL.createObjectURL(new Blob([raw],{type:'audio/wav'}))
      $('download').href=url
      $('download').download='DuckVoice-'+s.version+'-'+s.mood+'-'+s.accent+'.wav'
      $('download').hidden=false
      $('state').textContent=caption(s)
      audio.src=url
      audio.onended=()=>{
        if (ticket!==generation) return
        if (i+1===queue.length) return stop()
        timer=setTimeout(()=>next(i+1),330)
      }
      await audio.play()
      function tick() {
        if (ticket!==generation || audio.ended) return
        paint(wave,audio.currentTime/audio.duration || 0)
        frame=requestAnimationFrame(tick)
      }
      tick()
    } catch(e) {
      if (ticket===generation) fail(e.name==='Error' ? e.message :
        '无法试听，请检查本机实验室是否运行，或下载 WAV 后播放。')
    }
  }
  next(0)
}
function listen(axis) {
  if (playing && !axis) return stop()
  stop()
  const s=settings()
  if (!/[A-Za-z0-9]/.test(s.text) || /[^a-zA-Z0-9 \t\n\r.,!?:;'"()-]/.test(s.text)) {
    editor.focus()
    return fail('请输入英文或数字。可使用逗号、句号、问号、撇号等英文标点。')
  }
  if (axis==='mood') start(Object.keys(moods).map(mood=>({...s,mood})))
  else if (axis==='version') start([...versions].reverse().map(version=>({...s,version})))
  else start([s])
}
for (const button of moodButtons) button.onclick=()=>{ mood=button.dataset.mood; changed() }
for (const button of toneButtons) button.onclick=()=>{ accent.value=tones[button.dataset.tone]; changed() }
for (const button of view.querySelectorAll('.samples button'))
  button.onclick=()=>{ editor.value=button.textContent; changed() }
editor.oninput=engine.onchange=accent.oninput=changed
editor.onkeydown=e=>{
  if ((e.metaKey || e.ctrlKey) && e.key==='Enter' && versions.length) {
    e.preventDefault()
    listen()
  }
}
$('all').onclick=()=>listen()
$('moods').onclick=()=>listen('mood')
$('engines').onclick=()=>listen('version')
window.addEventListener('resize',()=>paint(wave))
// The editor draft follows this lab tab only. Never put personal text
// into a link or create a recording merely because the user navigated.
const draftKey='duckvoice-editor'
window.addEventListener('pagehide',()=>{
  stop()
  if (!versions.length) return
  try {
    sessionStorage.setItem(draftKey,JSON.stringify({...settings(),text:editor.value}))
  } catch { /* Playback still works when browser storage is unavailable. */ }
})
function restoreDraft() {
  let s
  try { s=JSON.parse(sessionStorage.getItem(draftKey)) } catch { return }
  if (typeof s?.text==='string' && s.text.length<=editor.maxLength &&
      versions.includes(s.version) && Object.hasOwn(moods,s.mood) &&
      Number.isInteger(s.accent) && s.accent>=0 && s.accent<=100) loadSettings(s)
}
refresh()
paint(wave)
async function initialize() {
  try {
    const response=await fetch('/duckvoice/engines.json')
    if (!response.ok) throw Error()
    versions=await response.json()
    if (!versions.length) throw Error()
    engine.replaceChildren(...versions.map(v=>new Option(v+' · '+(names[v] || '英文合成'),v)))
    restoreDraft()
    for (const id of ['engine','all','moods','engines']) $(id).disabled=false
    $('state').textContent='准备试听'
  } catch {
    $('state').textContent='合成器未连接'
    fail('请通过本机实验室打开 http://127.0.0.1:8765/?voice')
  }
}
initialize()
