export const metrics = {
  flamingo:'较短单脚保持', happyHop:'有效起跳', madSpin:'累计转角',
  moonwalk:'后退距离', bow:'喙尖下沉', running:'中段均速',
  drive:'前向均速', strafe:'侧向均速', steer:'转向均速', crouch:'下降高度', seat:'下降高度',
  balance:'倾角峰值', back:'恢复用时', front:'恢复用时', pick:'喙尖最低高度', carry:'方块终高',
  kickL:'球速峰值', kickR:'球速峰值', kickBox:'方块速度峰值', skate:'推进均速',
  low:'下降高度', wheel:'恢复用时', spin:'累计转角', roll:'前滚角度'
}
export function metric(r) {
  if (r?.score == null) return r ? '未恢复' : '—'
  if (r.unit==='m/s' && Math.abs(r.score)<.001 && r.score!==0)
    return (r.score*1000).toFixed(3)+' mm/s'
  const digits = r.unit === '次' ? 0 : r.unit.endsWith('/s') ? 3 : r.unit === 's' ? 2 : 1
  const n = r.score.toFixed(digits)
  return (Number(n) === 0 ? (0).toFixed(digits) : n)+' '+r.unit
}
export function condition(id,r) {
  if (['back','front','wheel'].includes(id)) return '初始偏移 '+r.value+' rad'
  if (['carry','kickL','kickR','kickBox'].includes(id)) return '前后偏移 '+(1000*r.value)+' mm'
  if (id === 'spin' || id === 'madSpin') return r.value > 0 ? '向左' : '向右'
  if (r.pushStart!=null && ['flamingo','happyHop','moonwalk','bow','running'].includes(id))
    return '回放 '+r.pushStart.toFixed(2)+' s · '+r.value+' N'
  if (['drive','strafe','steer','skate'].includes(id)) return '目标 '+r.value+' '+r.unit
  return r.value ? '外力 '+r.value+' N' : '无外力'
}

// Candidate clips are consecutive, in evaluation order. Never substitute
// a different offset when a candidate was cut short.
export function searchClip(raw, options, count, index) {
  const {frames, width, replay, skeleton} = options
  const length = width*frames
  if (raw.length !== count*length || index < 0 || index >= count) throw Error('候选回放帧数不完整')
  const clip = raw.subarray(index*length,(index+1)*length)
  if (replay==='supine-f32-v1' && width===125) return clip
  if (replay!=='supine-qpos-v1' || width!==31) throw Error('未知的回放格式')
  // Forward kinematics only. The frozen skeleton comes from this batch,
  // and all fourteen joint angles, body pose and contacts from its frames.
  const {parent,rot,pos} = skeleton
  const out = new Float32Array(frames*125)
  function product([w,x,y,z],[a,b,c,d]) {
    return [w*a-x*b-y*c-z*d, w*b+x*a+y*d-z*c, w*c-x*d+y*a+z*b, w*d+x*c-y*b+z*a]
  }
  for (let n=0;n<frames;n++) {
    const f = clip.subarray(n*31,(n+1)*31), k = n*125
    out.set(f.subarray(0,13),k)
    out[k+16]=1
    out.set(f.subarray(1,4),k+20)
    out.set(f.subarray(13,17),k+23)
    for (let j=2;j<16;j++) {
      const start=k+13+7*parent[j], target=k+13+7*j
      const q=out.subarray(start+3,start+7), half=f[15+j]/2
      const offset=product(product(q,[0,...pos[j]]),[q[0],-q[1],-q[2],-q[3]])
      for (let i=0;i<3;i++) out[target+i]=out[start+i]+offset[1+i]
      out.set(product(product(q,rot[j]),[Math.cos(half),0,0,Math.sin(half)]),target+3)
    }
  }
  return out
}

// Compare physical poses at 50 Hz, independent of player speed or capture padding.
export function routineRange(id, r, frames) {
  const mm = n => n.toFixed(1)+' mm'
  if (id==='flamingo') return '双侧较低抬脚峰值 '+mm(Math.min(...r.maxFootMm))
  if (id==='happyHop') return '机身上升 '+mm(r.riseMm)
  if (id==='moonwalk') return '左右脚贴地后滑 '+r.slideMm.map(n=>n.toFixed(1)).join(' / ')+' mm'
  if (id==='bow') return '保持鞠躬 '+r.hold.toFixed(2)+' s'
  if (!frames || frames.length!==Math.round(r.seconds*50)*r.width) return null
  if (id==='madSpin') {
    // Ignore double support and repeated contact on the same side.
    let last = 0, steps = 0
    for (let i=50*r.width;i<frames.length;i+=r.width) {
      const side = frames[i+11]-frames[i+12]
      if (side && side!==last) { steps++; last=side }
    }
    return steps ? '每步转角 '+(Math.abs(r.score)/steps).toFixed(2)+'°' : null
  }
  if (id==='running') {
    const left = r.bodies.indexOf('ankle_left'), right = r.bodies.indexOf('ankle_right')
    if (left<0 || right<0) return null
    let peak = 0
    for (let i=0;i<frames.length;i+=r.width) {
      const x = frames[i+1]-frames[1]
      if (x>=1.5) break
      if (x>=.5) peak=Math.max(peak,Math.abs(frames[i+13+7*left]-frames[i+13+7*right]))
    }
    return peak ? '中段双踝前后最大间距 '+mm(1000*peak) : null
  }
  return null
}
