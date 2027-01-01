// Only offer complete, sealed exports. Both sides always use the immutable
// archive, even when a subsequent build changes the files in web/duckvoice.
export function releases(rows) {
  return rows.filter(row=>row.kind==='search' && row.finished && !row.error && !row.songs &&
    (row.audio===13 && !row.english || row.audio===17 && row.english) && /^\d{8}T\d{12}Z-[a-f0-9]{12}$/.test(row.id))
    .map(row=>{
      const title=row.title.replace(/^DuckVoice Zero\s*·\s*/,'')
      const version=title.match(/^V(\d+)\b/i)?.[1]
      return {id:row.id, title, version, short:version ? 'V'+version : row.id.slice(-6)}
    })
    .sort((a,b)=>b.id.localeCompare(a.id))
}

export function selection(list, a, b) {
  if (list.length<2) throw Error('需要至少两个完整的语音版本才能对比。')
  function find(key) {
    const matches=list.filter(r=>r.id===key || (key && r.version===key))
    if (matches.length!==1) throw Error('找不到唯一的指定版本。请从训练历史核对批次。')
    return matches[0]
  }
  const base=list.some(r=>Number(r.version)>12) ? '12' : '4'
  const left=a ? find(a) : (list.find(r=>r.version===base && r!==list[0]) || list[1])
  const right=b ? find(b) : list.find(r=>r.id!==left.id)
  if (left.id===right.id) throw Error('请选择两个不同的版本。')
  return [left,right]
}

export function playlist(pair, moods, tone) {
  return moods.flatMap(([file, name])=>pair.map((r,i)=>({
    label:name+' '+('AB'[i])+' '+r.short,
    side:'AB'[i], short:r.short,
    url:'/history/'+r.id+'/'+tone+'-'+file+'.wav'
  })))
}
