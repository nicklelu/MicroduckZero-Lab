import {media, assets} from './library.js'
const $ = s => document.querySelector(s)
const root = 'media/'
const tabs = [...document.querySelectorAll('nav button')]
const video = $('video'), audio = $('audio'), start = $('#start')
const tracks = $('#tracks')
let selected
function showGroup(group) {
  tabs.forEach((tab,i) => tab.setAttribute('aria-pressed',i===group))
  const focus = tracks.contains(document.activeElement)
  tracks.replaceChildren(...media[group].map(item => {
    const [id,name,detail,time,,sound] = item
    const a = document.createElement('a')
    a.href = '#'+id
    a.className = sound ? 'track audio' : 'track'
    a.setAttribute('aria-current',id===selected)
    a.innerHTML = '<span class="still"><img alt=""></span><span><b></b><small></small></span><time></time>'
    a.querySelector('img').src = root+assets(item).poster
    a.querySelector('b').textContent = name
    a.querySelector('small').textContent = detail
    a.querySelector('time').textContent = time
    a.onclick = e => {
      if(e.ctrlKey || e.metaKey || e.shiftKey || e.altKey || e.button) return
      e.preventDefault()
      if(id!==selected) history.pushState(null,'','#'+id)
      load(true)
      if (innerWidth<=900) $('#stage').scrollIntoView({block:'start'})
    }
    return a
  }))
  if (focus) tracks.querySelector('[aria-current=true]')?.focus({preventScroll:true})
}
function play(player) {
  player.play().catch(() => {
    if (!player.hidden && player===($('#record').hidden?video:audio)) {
      start.hidden = player!==video || !player.paused
    }
  })
}
function load(userClick=false) {
  const key = location.hash.slice(1)
  const row = media.flat().find(t=>t[0]===key) || media[0][0]
  const group = media.findIndex(items=>items.includes(row))
  const [id,title,,,description,sound] = row
  selected = id
  const {file,poster,captions} = assets(row)
  const player = sound ? audio : video
  audio.pause()
  video.pause()
  video.controls = false
  video.querySelectorAll('track').forEach(t=>t.remove())
  $('#message').textContent = ''
  $('#record').hidden = !sound
  video.hidden = !!sound
  start.hidden = !!sound
  document.title = title+' · Microduck Zero'
  $('h1').textContent = title
  $('#label').textContent = id==='race' ? 'MuJoCo simulation · 2 m' : id==='highlights' ? 'MuJoCo & DuckVoice' : group===2 ? 'DuckVoice Zero · C99' : 'MuJoCo simulation · C99'
  $('#summary').textContent = description
  $('#download').href = root+file
  $('#download').textContent = sound ? 'Save WAV ↓' : 'Save MP4 ↓'
  player.setAttribute('aria-label',title)
  const jump = $('#jump')
  jump.hidden = id!=='race' && id!=='highlights'
  jump.textContent = id==='race' ? 'Skip to the sprint · 0:25' : 'Skip to the sound · 0:30'
  jump.onclick = () => {
    video.currentTime = id==='race' ? 25.5 : 30.23
    play(video)
  }
  if(!sound) video.poster = root+poster
  if(captions) {
    const t = document.createElement('track')
    t.kind='captions'
    t.label='English'
    t.srclang='en'
    t.src=root+captions
    video.append(t)
  }
  player.src = root+file
  player.load()
  showGroup(group)
  if(userClick || (key && !sound && !captions && !matchMedia('(prefers-reduced-motion: reduce)').matches)) play(player)
}
tabs.forEach((tab,i) => tab.onclick = ()=>showGroup(i))
start.onclick=()=>play(video)
video.onplay=()=>{ start.hidden=true; video.controls=true }
video.onended=()=>{ start.hidden=false; video.controls=false }
for (const p of [audio,video]) p.onerror=()=>{
  if (p===($('#record').hidden?video:audio)) $('#message').textContent='Playback failed. Use the save link to open the file locally.'
}
window.onhashchange=()=>load()
load()
