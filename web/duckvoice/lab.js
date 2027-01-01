import {registerLanguageRoot} from '../i18n.js'

// Mount the same controls used by the offline player in the laboratory.
// A shadow root isolates waveform controls (time, status, error, etc.) from
// the motion viewer's controls while keeping one document and one scroll area.
export async function mount(host, query) {
  const singing = query.has('songs')
  const fixed = ['compare','versions','blind','at'].some(key=>query.has(key))
  const panel = singing ? 'songs.html' : fixed ? 'index.html' : 'speak.html'
  const res = await fetch('/duckvoice/'+panel+'?panel')
  if (!res.ok) throw Error('无法读取试听界面')
  const template = document.createElement('template')
  template.innerHTML = await res.text()
  const view = template.content
  document.title = '语音试听 · Microduck Zero 仿真实验室'
  view.querySelectorAll('title,meta,link,script').forEach(node=>node.remove())
  view.querySelector('img').src='/duckvoice/cover.svg'
  const heading = document.createElement('strong')
  heading.textContent='语音试听'
  view.querySelector('.brand').replaceWith(heading)
  view.querySelector('#lab').hidden=!query.has('at')
  const root = host.attachShadow({mode:'open'})
  const styles = singing ? ['player','lab','songs'] : fixed ? ['player','lab'] : ['player','speak','lab']
  await Promise.all(styles.map(name=>load(root,'link',name+'.css')))
  root.append(view)
  registerLanguageRoot(root)
  if (singing) {
    await (await import('./songs.js')).mount(root,query,()=>{
      document.getElementById('status').textContent='历史试听'
    })
  } else {
    await load(root,'script','waveform.js')
    await load(root,'script',fixed ? 'player.js' : 'speak.js')
  }
  document.getElementById('status').textContent=query.has('at') ? '历史试听' :
    singing ? '小鸭唱歌' : fixed ? '归档与样音' : '本机合成'
}

function load(root, tag, name) {
  return new Promise((resolve,reject)=>{
    const node=document.createElement(tag)
    node.onload=resolve
    node.onerror=()=>reject(Error('加载失败 · '+name))
    if (tag==='link') {
      node.rel='stylesheet'
      node.href='/duckvoice/'+name
    } else node.src='/duckvoice/'+name
    root.append(node)
  })
}
