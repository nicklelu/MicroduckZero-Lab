// The browser only plays finished C99 renders. The waveform uses their PCM.
const view = document.getElementById('voice')?.shadowRoot || document
const $ = id => view.getElementById(id)
const moods = [
  ['excited', '兴奋', '轻快，结尾短鸣'],
  ['curious', '好奇', '停一下，尾音上扬'],
  ['sad', '委屈', '拖长，带点颤音'],
  ['sleepy', '困倦', '低声，逐渐变轻']
]
const query = new URLSearchParams(location.search)
const batch = query.get('at')
const local = location.protocol === 'file:'
const base = batch ? '/history/'+encodeURIComponent(batch)+'/' : local ? './' : '/duckvoice/'
const audio = $('audio')
const tones = [...view.querySelectorAll('[data-tone]')]
let tone = 'duck', items = [], hidden = false, order = []
let active = -1, last = -1, timer, frame, token = 0
let pairing=false, catalog, pair, versions, request=0
const selectors=[$('takeA'),$('takeB')]
$('versions').hidden=local
if (tones.some(b=>b.dataset.tone===query.get('tone'))) tone=query.get('tone')
if (local) {
  $('lab').hidden = true
  $('custom').href='http://127.0.0.1:8765/?voice'
  $('songs').href='http://127.0.0.1:8765/?voice&songs'
  view.querySelector('.brand').removeAttribute('href')
}
if (batch) {
  $('lab').href = '/?history#'+encodeURIComponent(batch)
  $('lab').textContent = '返回训练历史 ↗'
  view.querySelector('.kicker span').textContent = '历史试听 · '+batch.slice(-6)
}
$('download').href = base+'four-moods.wav'

function stop() {
  token++
  clearTimeout(timer)
  cancelAnimationFrame(frame)
  audio.onended = null
  audio.pause()
  if (active>=0) {
    const item = items[active]
    item.node.classList.remove('playing')
    item.button.setAttribute('aria-label','播放'+item.label)
    paint(item)
  }
  active=-1
  last=-1
  const running=$('tracks').querySelector('.both.running')
  if (running) {
    running.classList.remove('running')
    running.textContent='连听'
    running.setAttribute('aria-label','连听'+running.dataset.name+' A、B')
  }
  $('all').classList.remove('playing')
  $('verb').textContent=pairing?'全部连听':'全部播放'
  $('status').textContent=''
}

function play(i, end=-1) {
  stop()
  const current = token, item = items[i]
  active = i
  last = end
  $('error').hidden = true
  $('status').textContent = '正在播放'+item.label
  if (end===items.length) {
    $('all').classList.add('playing')
    $('verb').textContent='停止连播'
  } else if (end>=0) {
    item.both.textContent='停止'
    item.both.setAttribute('aria-label','停止连听')
    item.both.classList.add('running')
  }
  item.node.classList.add('playing')
  item.button.setAttribute('aria-label','停止'+item.label)
  audio.src = item.url
  audio.onended = () => {
    if (current!==token) return
    if (i>=end || i+1>=items.length) return stop()
    timer = setTimeout(()=>play(i+1,end),pairing && i%2===0 ? 240 : 400)
  }
  audio.play().then(() => {
    function progress() {
      if (current!==token) return
      paint(item,audio.currentTime/audio.duration || 0)
      if (!audio.ended) frame=requestAnimationFrame(progress)
    }
    progress()
  }).catch(() => {
    if (current!==token) return
    stop()
    $('error').textContent='无法播放这段音频。请检查本机 WAV 文件后重试。'
    $('error').hidden=false
  })
}

function voiceParams() {
  const params=new URLSearchParams()
  const lang=new URLSearchParams(location.search).get('lang')
  if (lang==='en' || lang==='zh') params.set('lang',lang)
  if (batch) params.set('at',batch)
  return params
}

function renderPairs() {
  const queue=versions.playlist(pair,moods,tone)
  items=[]
  moods.forEach(([,name],i)=>{
    const row=$('pairRow').content.firstElementChild.cloneNode(true)
    row.querySelector('strong').textContent=name
    const both=row.querySelector('.both')
    both.dataset.name=name
    both.setAttribute('aria-label','连听'+name+' A、B')
    both.onclick=()=>last===2*i+1 ? stop() : play(2*i,2*i+1)
    $('tracks').append(row)
    row.querySelectorAll('.listen').forEach((button,j)=>{
      const at=2*i+j
      const clip=queue[at]
      button.setAttribute('aria-label','播放'+clip.label)
      button.querySelector('b').textContent=clip.side
      button.onclick=()=>active===at ? stop() : play(at)
      const item={...clip, node:button, button, both, canvas:button.querySelector('canvas')}
      items.push(item)
      paint(item)
      waveform(item).catch(()=>{ button.title='波形读取失败，点击重试播放' })
    })
  })
  selectors.forEach((s,i)=>s.value=pair[i].id)
  const params=voiceParams()
  params.set('a',pair[0].id)
  params.set('b',pair[1].id)
  params.set('tone',tone)
  history.replaceState(null,'','/?voice&versions&'+params)
}

async function openVersions() {
  const ticket=++request
  stop()
  $('versions').disabled=true
  try {
    const [api,res]=await Promise.all([import('./versions.js'),fetch('/history.json')])
    if (!res.ok) throw Error('未能读取版本清单。')
    const list=api.releases(await res.json())
    if (ticket!==request) return
    const first=pair?.[0].id || query.get('a') || batch
    const second=pair?.[1].id || query.get('b')
    pair=api.selection(list,first,second)
    catalog=list
    versions=api
    for (const s of selectors) {
      s.replaceChildren(...list.map(v=>new Option(v.title,v.id)))
    }
    pairing=true
    hidden=false
    render()
  } catch(e) {
    if (ticket!==request) return
    $('error').textContent='版本对比暂不可用。'+e.message
    $('error').hidden=false
  } finally {
    $('versions').disabled=false
  }
}

function changePair(a,b) {
  pair=[a,b]
  render()
}
selectors.forEach((s,i)=>s.onchange=()=>{
  const next=catalog.find(v=>v.id===s.value)
  if (next===pair[1-i]) changePair(pair[1],pair[0])
  else if (i===0) changePair(next,pair[1])
  else changePair(pair[0],next)
})
$('swap').onclick=()=>changePair(pair[1],pair[0])

function render() {
  stop()
  $('error').hidden = true
  $('tracks').replaceChildren()
  $('compare').setAttribute('aria-pressed',String(!hidden && !pairing))
  $('versions').setAttribute('aria-pressed',String(pairing))
  $('pair').hidden=$('pairHint').hidden=!pairing
  view.querySelector('.kicker span').textContent=pairing ? '版本对比' :
    batch ? '历史试听 · '+batch.slice(-6) : '英语试听'
  $('blind').setAttribute('aria-pressed',String(hidden))
  $('phrase').textContent = hidden ? '你听出了什么？' : 'One more time!'
  if (hidden) $('phrase').removeAttribute('lang')
  else $('phrase').lang = 'en'
  $('quiz').hidden = $('shuffle').hidden = !hidden
  $('download').hidden = hidden || pairing
  $('result').hidden = true
  $('tracks').classList.toggle('blind',hidden)
  for (const b of tones) b.setAttribute('aria-pressed',String(b.dataset.tone===tone))
  if (pairing) return renderPairs()
  if (!local) {
    const params=voiceParams()
    const mode=hidden ? 'blind' : 'compare'
    if (tone!=='duck') params.set('tone',tone)
    history.replaceState(null,'','/?voice&'+mode+(params.size?'&'+params:''))
  }
  items = order.map((id, i) => {
    const [key, name, hint] = moods[id]
    const url = base+tone+'-'+key+'.wav'
    const node = $('row').content.firstElementChild.cloneNode(true)
    const label = hidden ? '片段 '+('ABCD'[i]) : name
    node.querySelector('strong').textContent=label
    node.querySelector('small').textContent=hidden?'':hint
    const save = node.querySelector('.save')
    save.hidden = hidden
    if (!hidden) {
      save.href=url
      save.setAttribute('aria-label','下载'+name+'版 WAV')
    }
    const choice = node.querySelector('select')
    choice.hidden = !hidden
    choice.setAttribute('aria-label',label+'的情绪')
    moods.forEach((m,j)=>choice.add(new Option(m[1],String(j))))
    const button = node.querySelector('.listen')
    button.setAttribute('aria-label','播放'+label)
    button.onclick = () => active===i ? stop() : play(i)
    $('tracks').append(node)
    const item = {node,label,button,url,choice,canvas:node.querySelector('canvas'),time:node.querySelector('.duration')}
    paint(item)
    if (!hidden) waveform(item).catch(()=>{ item.time.textContent='—' })
    return item
  })
}

function mode(blind) {
  ++request
  pairing=false
  hidden = blind
  $('answer').value=''
  const ids = [0,1,2,3]
  if (blind) {
    do {
      for (let i=ids.length-1;i>0;i--) {
        const j = Math.floor(Math.random()*(i+1))
        ;[ids[i],ids[j]]=[ids[j],ids[i]]
      }
    } while (ids.join()===order.join() || ids.join()==='0,1,2,3')
  }
  order = ids
  render()
}
$('all').onclick = () => last===items.length ? stop() : play(0,items.length)
$('versions').onclick = openVersions
$('blind').onclick = () => { if (!hidden) mode(true) }
$('compare').onclick = () => mode(false)
$('shuffle').onclick = () => mode(true)
$('reveal').onclick = () => {
  const score = items.filter((item,i)=>item.choice.value===String(order[i])).length
  const labels = order.map((id,i)=>'ABCD'[i]+' · '+moods[id][1])
  const words = $('answer').value.trim()
  const hit = words.toLowerCase().replace(/[^a-z ]/g,'').replace(/ +/g,' ').trim()==='one more time'
  $('result').textContent = '情绪答对 '+score+'/4　'+labels.join('　')+
    '。台词是 “One more time!”'+(words && hit ? '　英文听对了。' : '')
  if (words && !hit) {
    const answer = document.createElement('span')
    answer.translate = false
    answer.textContent = words
    $('result').append('　你写的是 “',answer,'”。')
  }
  $('result').hidden=false
  items.forEach((item,i)=>{
    item.choice.disabled=true
    item.node.querySelector('small').textContent=moods[order[i]][1]
  })
  $('quiz').hidden=true
}
for (const b of tones) b.onclick = () => {
  if (tone===b.dataset.tone) return
  const guesses = hidden ? items.map(item=>item.choice.value) : []
  const replay = active, end = last
  const revealed = !$('result').hidden
  tone = b.dataset.tone
  render()
  if (hidden) items.forEach((item,i)=>item.choice.value=guesses[i])
  if (revealed) $('reveal').click()
  if (replay>=0) play(replay,end)
}
window.addEventListener('resize',()=>items.forEach(item=>paint(item)))
window.addEventListener('pagehide',stop)
if (!local && query.has('versions')) {
  $('all').disabled=true
  openVersions().finally(()=>{
    $('all').disabled=false
    if (!items.length) {
      const error=$('error').textContent
      mode(false)
      $('error').textContent=error
      $('error').hidden=false
    }
  })
} else mode(query.has('blind'))
