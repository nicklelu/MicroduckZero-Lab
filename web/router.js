import {initLanguage} from './i18n.js'

initLanguage()
if (document.documentElement.hasAttribute('data-replay')) {
  document.getElementById('rerun').hidden = true
  document.getElementById('replay-note').hidden = false
  document.querySelector('a[data-page="voice"]').href = '/?voice&compare'
}
const query = new URLSearchParams(location.search)
const page = query.has('history') ? 'history' : query.has('voice') ? 'voice' : query.has('lab') ? 'lab' :
  query.has('gait') || /^#(round-|push-)/.test(location.hash) ? 'gait' : 'overview'
if (page === 'gait' && !query.has('gait')) {
  query.set('gait','')
  history.replaceState(null,'','/?'+query+location.hash)
}
document.querySelector(`nav [data-page="${page}"]`).setAttribute('aria-current','page')
const viewer = ['lab','gait'].includes(page)
const main = document.getElementById(viewer ? 'viewer' : page==='voice' ? 'voice' : 'dashboard')
main.hidden = false
const past = query.get('at')
if (viewer && past) {
  document.getElementById('rerun').hidden = true
  const notice = document.getElementById('past')
  notice.hidden = false
  const link = document.createElement('a')
  link.href = '/?history#'+encodeURIComponent(past)
  link.textContent = '← 返回训练历史'
  notice.append(link,'　只读回放 · '+past)
}
if (page==='history' || page==='voice') document.getElementById('rerun').hidden = true
try {
  if (viewer) await import('./app.js')
  else if (page==='voice') await (await import('./duckvoice/lab.js')).mount(main,query)
  else await (await import('./dashboard.js')).mount(page)
} catch (e) {
  document.getElementById('status').textContent = '读取失败'
  const panel = main.shadowRoot || main
  panel.prepend('无法加载当前页面。'+e.message)
}
