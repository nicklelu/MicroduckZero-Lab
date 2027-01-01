function paint(item, fraction = 0) {
  const canvas = item.canvas
  const w = canvas.clientWidth, h = canvas.clientHeight
  if (!w || !h) return
  const scale = window.devicePixelRatio || 1
  if (canvas.width !== Math.round(w*scale) || canvas.height !== Math.round(h*scale)) {
    canvas.width = Math.round(w*scale)
    canvas.height = Math.round(h*scale)
  }
  const ctx = canvas.getContext('2d')
  ctx.setTransform(scale,0,0,scale,0,0)
  ctx.clearRect(0,0,w,h)
  if (!item.peaks) {
    ctx.fillStyle = '#cfdbcf'
    ctx.fillRect(0,h/2,w,3)
    ctx.fillStyle = '#165741'
    ctx.fillRect(0,h/2,w*fraction,3)
    return
  }
  const count = item.peaks.length
  for (let i=0;i<count;i++) {
    const height = Math.max(2, h*item.peaks[i])
    ctx.fillStyle = i/count<fraction ? '#116441' : '#93ae9e'
    ctx.beginPath()
    ctx.roundRect(i*w/count,(h-height)/2,Math.max(1.3,w/count*.59),height,2)
    ctx.fill()
  }
}

async function waveform(item) {
  // Local files may play but cannot be fetched from a file: origin.
  if (location.protocol === 'file:') {
    const meta = new Audio()
    meta.onloadedmetadata = () => item.time.textContent = meta.duration.toFixed(2)+' s'
    meta.preload = 'metadata'
    meta.src = item.url
    return
  }
  const r = await fetch(item.url)
  if (!r.ok) throw Error('WAV unavailable')
  drawWaveform(item,await r.arrayBuffer())
}

function drawWaveform(item,raw) {
  // The C exporter always emits a canonical 44-byte PCM16 header.
  const pcm = new DataView(raw,44)
  const n = pcm.byteLength/2
  if (item.time) item.time.textContent = (n/24000).toFixed(2)+' s'
  item.peaks = Array.from({length:72},(_,i) => {
    let sum=0
    const start=Math.floor(n*i/72), end=Math.floor(n*(i+1)/72)
    for (let j=start;j<end;j++) sum+=(pcm.getInt16(j*2,true)/32768)**2
    return Math.min(1,2.35*Math.sqrt(sum/(end-start)))
  })
  paint(item)
}
