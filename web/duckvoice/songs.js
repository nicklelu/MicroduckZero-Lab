// Only play the sealed PCM. Note times and pitches come from that very render.
const cartoons = [
  ['qua-peppa.wav','小猪佩奇','Peppa Pig Theme Song','F','4/4'],
  ['qua-bluey.wav','布鲁伊','Bluey Theme Tune','G','4/4'],
  ['qua-paw-patrol.wav','汪汪队立大功','PAW Patrol Theme Song','C','4/4'],
  ['qua-pony.wav','小马宝莉','Friendship Is Magic','G','4/4'],
  ['qua-let-it-go.wav','冰雪奇缘','Let It Go','A♭','4/4'],
  ['qua-hakuna-matata.wav','狮子王','Hakuna Matata','C','4/4']
]
const hooks = [
  ...cartoons.slice(0,5).map(([file,title,credit])=>
    [file.replace('.wav','-hook.wav'),title,credit,'C','4/4']),
  ['qua-spongebob.wav','海绵宝宝','SpongeBob SquarePants Theme','C','4/4']
]
const films = [
  ['qua-star-wars.wav','星球大战','Main Theme','B♭','4/4'],
  ['qua-jurassic.wav','侏罗纪公园','Theme from Jurassic Park','B♭','4/4'],
  ['qua-raiders.wav','夺宝奇兵','Raiders March','C','4/4'],
  ['qua-hedwig.wav','哈利·波特','Hedwig’s Theme','G','3/8'],
  ['qua-pirate.wav','加勒比海盗','He’s a Pirate','F','6/8'],
  ['qua-godfather.wav','教父','Speak Softly Love','E♭','4/4'],
  ['qua-hobbits.wav','指环王','Concerning Hobbits','D','4/4'],
  ['qua-schindler.wav','辛德勒的名单','Main Theme','F','4/4'],
  ['qua-et.wav','E.T. 外星人','Flying Theme','C','3/4'],
  ['qua-future.wav','回到未来','Main Theme','C','4/4']
]
const classics = [
  ['qua-twinkle.wav','小星星','莫扎特 · K.265'],
  ['qua-joy.wav','欢乐颂','贝多芬 · Op.125'],
  ['qua-lullaby.wav','摇篮曲','勃拉姆斯 · Op.49 No.4'],
  ['qua-orbit.wav','太空小鸭','DuckVoice Zero · 原创']
]
const songId = ([key])=>key.slice(4,-4)
const books={classics,films,cartoons,hooks}

// Each book has its own recording. The sixth cartoon is a different title.
export function matchingTrack(book,id) {
  const title=id.replace(/-hook$/,'')
  return Math.max(0,book.findIndex(song=>songId(song).replace(/-hook$/,'')===title))
}

// Each release adds a whole playlist. Retain the exact catalog of earlier
// versions so they never request songs from a later batch.
export function playlists(batch) {
  const ids=batch.songIds ?? classics.map(songId)
  if (!Array.isArray(ids) || ids.length!==batch.audio) return []
  const available=[]
  let count=0
  for (const book of Object.values(books)) {
    if (!book.every(song=>ids.includes(songId(song)))) break
    available.unshift(book)
    count+=book.length
  }
  return count===ids.length ? available : []
}

export function songBatches(rows) {
  return rows.filter(r=>r.songs && r.finished && !r.error && playlists(r).length)
    .sort((a,b)=>b.id.localeCompare(a.id))
}

export function cueAt(track, seconds) {
  if (seconds>=track.seconds) return -1
  return track.cues.findLastIndex(([start])=>start<=Math.round(seconds*track.rate))
}

export function partAt(track, seconds) {
  if (!track.sectionB) return null
  return Math.round(seconds*track.rate)<track.sectionB ? 'A' : 'B'
}

// The cartoons have no pickup and share 4/4 time. Use the C renderer's
// absolute millisecond rounding, including bars rounded just before a beat.
function barTime(track,bar) {
  return Math.round(bar*240000/track.bpm)/1000
}

export function cartoonBar(track,seconds) {
  if (seconds>=track.seconds) return 0
  const nearest=Math.round(seconds*track.bpm/240)
  return barTime(track,nearest)>seconds ? nearest-1 : nearest
}

// Keep the same vertical range for the strip and the miniature score.
function height(track,note) {
  return note ? 12*(note-track.low)/Math.max(1,track.high-track.low) : 0
}

function clock(time) {
  const seconds=Math.floor(time)
  return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0')
}

function melody(node,track) {
  track.cues.forEach(([start,note],i)=>{
    const bar=document.createElement('i')
    const end=track.cues[i+1]?.[0] ?? track.seconds*track.rate
    bar.style.flexGrow=end-start
    bar.style.setProperty('--pitch',height(track,note))
    if (!note) bar.style.visibility='hidden'
    node.append(bar)
  })
}

export async function mount(root,query,onArchive) {
  const $=id=>root.getElementById(id)
  const audio=$('audio'), edition=$('edition'), seek=$('seek')
  let songs=[], tracks=[], current=0, queue=false, frame, lastCue
  let catalog, available, request=0, src
  let pinnedBar=null
  const takes=[...$('takes').querySelectorAll('button')]
  const buttons=[]
  function repeat(enabled) {
    audio.loop=enabled
    $('repeat').setAttribute('aria-pressed',String(enabled))
    if (enabled) queue=false
    controls()
  }
  function fail(message) {
    $('error').textContent=message
    $('error').hidden=false
  }
  function controls() {
    const playing=!audio.paused && !audio.ended
    $('turntable').classList.toggle('running',playing)
    $('play').classList.toggle('playing',playing)
    $('play').setAttribute('aria-label',playing?'暂停':'播放')
    $('all').classList.toggle('playing',queue && playing)
    $('verb').textContent=queue && playing?'停止全部':'全部播放'
    buttons.forEach((button,i)=>{
      button.classList.toggle('playing',i===current && playing)
      button.setAttribute('aria-current',String(i===current))
      button.setAttribute('aria-label',(i===current && playing?'暂停':'播放')+' '+songs[i][1])
    })
  }
  function sync(t=seek.disabled ? 0 : audio.currentTime) {
    const track=tracks[current]
    if (!$('takes').hidden) {
      const number=String(1+(pinnedBar ?? cartoonBar(track,t))).padStart(2,'0')
      if ($('bar').textContent!==number) $('bar').textContent=number
    }
    seek.value=t
    if ($('elapsed').textContent!==clock(t)) $('elapsed').textContent=clock(t)
    const cue=cueAt(track,t)
    if (cue===lastCue) return
    lastCue=cue
    const part=partAt(track,t)
    for (const letter of ['A','B']) {
      $('part'+letter).setAttribute('aria-current',String(part===letter))
    }
    const from=cue<0 ? track.cues.length-1 : cue
    const line=track.cues.slice(from-from%8,from-from%8+8)
    $('lyrics').replaceChildren(...line.map(([,note],i)=>{
      const label=document.createElement('span')
      label.textContent=note?'qua':'·'
      label.style.setProperty('--pitch',height(track,note))
      if (note && i===cue%8) label.className='active'
      return label
    }))
  }
  function tick() {
    sync()
    if (!audio.paused && !audio.ended) frame=requestAnimationFrame(tick)
  }
  function play() {
    $('error').hidden=true
    audio.play().catch(e=>{
      if (e.name!=='AbortError') fail('无法试听，请检查本机实验室是否运行，或下载 WAV 后播放。')
    })
  }
  async function select(index,autoplay,bar=null) {
    const token=++request
    audio.pause()
    cancelAnimationFrame(frame)
    $('error').hidden=true
    current=index
    const track=tracks[current]
    pinnedBar=bar
    const start=barTime(track,bar ?? 0)
    const id=songId(songs[current])
    // Compare only like scores. Q10 and Q11 differ solely on Peppa's short take.
    const comparison=songs===cartoons ? 'cartoons' : id==='peppa-hook' ? 'hooks' : null
    for (const b of takes) b.hidden=!b.value || b.dataset.book!==comparison
    $('takes').hidden=takes.filter(b=>!b.hidden).length<2
    if (location.hash || index || !$('books').hidden) history.replaceState(null,'','#'+id)
    lastCue=null
    $('title').textContent=songs[current][1]
    const [,,,tonic,meter]=songs[current]
    $('tempo').textContent=(tonic?'1='+tonic+' · '+meter+' · ':'')+track.bpm+' BPM'
    $('partA').hidden=$('partB').hidden=!track.sectionB
    $('duration').textContent=clock(track.seconds)
    seek.max=track.seconds
    $('download').href=track.url
    $('download').download=edition.selectedOptions[0].textContent+'-'+songs[current][0]
    sync(start)
    controls()
    const list=$('tracks'), button=buttons[current]
    if (button.offsetTop<list.scrollTop || button.offsetTop+button.offsetHeight>list.scrollTop+list.clientHeight)
      list.scrollTop=button.offsetTop
    // Fetch only the selected WAV. Local blob playback supports seeking
    // even though the archive serves complete objects without HTTP ranges.
    for (const key of ['play','partA','partB','seek']) $(key).disabled=true
    try {
      const response=await fetch(track.url)
      if (!response.ok) throw Error()
      const blob=await response.blob()
      if (request!==token) return
      if (src) URL.revokeObjectURL(src)
      src=URL.createObjectURL(blob)
      audio.src=src
      audio.currentTime=start
    } catch {
      if (request===token) fail('无法试听，请检查本机实验室是否运行，或下载 WAV 后播放。')
      return
    }
    for (const key of ['play','partA','partB','seek']) $(key).disabled=false
    if (autoplay) play()
  }
  function toggle() {
    if (!audio.paused) audio.pause()
    else play()
  }
  async function load(batch) {
    const folder='/history/'+batch.id+'/'
    const res=await fetch(folder+'trials.jsonl')
    if (!res.ok) throw Error()
    const rows=(await res.text()).trim().split('\n').map(line=>JSON.parse(line))
    const result=new Map()
    for (const [key] of playlists(batch).flat()) {
      const row=rows.find(r=>r.key===key && r.object)
      if (!row?.result.cues?.length) throw Error()
      const notes=row.result.cues.map(([,n])=>n).filter(Boolean)
      result.set(key,{...row.result,url:folder+key,low:Math.min(...notes),high:Math.max(...notes)})
    }
    return result
  }

  function setEdition(batch,data) {
    catalog=data
    available=playlists(batch)
    $('books').hidden=available.length<2
    for (const [id,book] of Object.entries(books)) $(id).hidden=!available.includes(book)
    $('cartoons').querySelector('span').textContent=available.includes(hooks)?'动画长版':'动画主题曲'
    edition.value=batch.id
    $('lab').href=$('archive').href='/?history#'+batch.id
    for (const button of takes) button.setAttribute('aria-pressed',String(button.value===batch.id))
  }
  async function compare(batch) {
    const bar=pinnedBar ?? cartoonBar(tracks[current],audio.currentTime)
    queue=false
    audio.pause()
    if (batch.id!==edition.value) {
      const token=++request
      for (const key of ['play','partA','partB','seek']) $(key).disabled=true
      try {
        const data=await load(batch)
        if (token!==request) return
        setEdition(batch,data)
        const url=new URL(location.href)
        url.searchParams.set('at',batch.id)
        history.replaceState(null,'',url)
        $('lab').hidden=false
        onArchive?.()
      } catch {
        if (token===request) {
          for (const key of ['play','partA','partB','seek']) $(key).disabled=false
          fail('无法读取这版歌单，请从训练历史核对批次。')
        }
        return
      }
      return openBook(songs,current,bar)
    }
    return select(current,true,bar)
  }

  try {
    const response=await fetch('/history.json')
    const batches=songBatches(await response.json())
    const batch=query.has('at') ? batches.find(r=>r.id===query.get('at')) : batches[0]
    if (!batch) throw Error()
    const version=r=>r.title.match(/\bQ\d+\b/)?.[0] || r.id.slice(-6)
    edition.replaceChildren(...batches.map(r=>new Option(version(r),r.id)))
    for (const button of takes) {
      const book=books[button.dataset.book]
      const take=batches.find(r=>version(r)===button.dataset.take && playlists(r).includes(book))
      if (take) {
        button.value=take.id
        button.onclick=()=>compare(take)
      }
    }
    setEdition(batch,await load(batch))
    edition.disabled=false
    edition.onchange=()=>{
      const url=new URL(location.href)
      url.searchParams.set('at',edition.value)
      const target=playlists(batches.find(r=>r.id===edition.value))
      if (songs===hooks && !target.includes(hooks) && target.includes(cartoons))
        url.hash=songId(cartoons[matchingTrack(cartoons,songId(songs[current]))])
      location.assign(url)
    }
  } catch {
    fail('无法读取这版歌单，请从训练历史核对批次。')
    return
  }

  function addTrack([,title,credit],i) {
    const button=$('track').content.firstElementChild.cloneNode(true)
    button.querySelector('strong').textContent=title
    button.querySelector('small').textContent=credit
    button.querySelector('.duration').textContent=clock(tracks[i].seconds)
    melody(button.querySelector('.notes'),tracks[i])
    button.onclick=()=>{
      queue=false
      if (i===current && !$('play').disabled) toggle()
      else select(i,true)
    }
    buttons.push(button)
    $('tracks').append(button)
  }
  function openBook(book,first=0,bar=null) {
    queue=false
    if (songs!==book && audio.loop) repeat(false)
    songs=book
    tracks=songs.map(([key])=>catalog.get(key))
    for (const [id,list] of Object.entries(books))
      $(id).setAttribute('aria-pressed',String(book===list))
    $('source').hidden=book===classics
    $('repeat').hidden=book!==hooks
    $('partA').textContent=book===hooks?'前四小节':'A 段'
    $('partB').textContent=book===hooks?'后四小节':'B 段'
    $('partA').setAttribute('aria-label',book===hooks?'从第 1 小节播放':'从 A 段播放')
    $('partB').setAttribute('aria-label',book===hooks?'从第 5 小节播放':'从 B 段播放')
    buttons.length=0
    $('tracks').replaceChildren()
    $('tracks').scrollTop=0
    songs.forEach(addTrack)
    return select(first,bar!==null,bar)
  }
  for (const [id,book] of Object.entries(books)) {
    $(id).append(' '+book.length)
    $(id).onclick=()=>{if (songs!==book) openBook(book,matchingTrack(book,songId(songs[current])))}
  }
  for (const id of ['all','previous','next']) $(id).disabled=false
  audio.onplay=()=>{controls(); cancelAnimationFrame(frame); tick()}
  audio.onpause=()=>{cancelAnimationFrame(frame); controls(); sync()}
  audio.onseeked=()=>sync()
  audio.onended=()=>{
    if (queue && current+1<tracks.length) select(current+1,true)
    else {queue=false; controls(); sync()}
  }
  audio.onerror=()=>fail('无法试听，请检查本机实验室是否运行，或下载 WAV 后播放。')
  function jump(seconds) {
    pinnedBar=null
    audio.currentTime=seconds
    sync(seconds)
  }
  seek.oninput=()=>jump(Number(seek.value))
  $('partA').onclick=()=>{jump(0); play()}
  $('partB').onclick=()=>{jump(tracks[current].sectionB/tracks[current].rate); play()}
  $('play').onclick=toggle
  $('repeat').onclick=()=>repeat(!audio.loop)
  $('previous').onclick=()=>select((current+tracks.length-1)%tracks.length,true)
  $('next').onclick=()=>select((current+1)%tracks.length,true)
  $('all').onclick=()=>{
    if (queue && !audio.paused) {
      queue=false
      audio.pause()
    } else {
      if (audio.loop) repeat(false)
      queue=true
      select(0,true)
    }
  }
  const requested=location.hash.slice(1)
  const book=available.find(list=>list.some(song=>songId(song)===requested)) ?? available[0]
  await openBook(book,Math.max(0,book.findIndex(song=>songId(song)===requested)))
}
