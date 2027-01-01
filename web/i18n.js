import {messages} from './english.js'

const preference = 'microduck.lab.language'
const hasChinese = /\p{Script=Han}/u
export function preferredLanguage(query, saved) {
  const override = new URLSearchParams(query).get('lang')
  return ['zh','en'].includes(override) ? override : saved === 'en' ? 'en' : 'zh'
}

// Reports join UI labels with numbers, units, model names and separators.
// Prefer whole messages, then the longest defined labels in a compound caption.
// Leave unknown prose intact, including future experiment titles.
const keys = Object.keys(messages).sort((a,b)=>b.length-a.length)
const labels = new RegExp(keys.map(s=>s.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|'),'gu')
export function english(source) {
  if (!hasChinese.test(source)) return source
  const text = source.trim()
  const exact = messages[text]
  if (exact) return source.replace(text,()=>exact)
  if (text.startsWith('{') || text.startsWith('[')) return source
  const formatted = text
    .replace(/第 (\d+) 遍/g,'Run $1')
    .replace(/第 (\d+) 轮/g,'Round $1')
    .replace(/第 ([\d.]+) 秒施力 0.5 N，持续 0.1 秒。/g,'A 0.5 N push at $1 s lasted 0.1 s. ')
    .replace(/第 ([\d.]+) 秒触发跌倒判定。/g,'Fall detected at $1 s.')
    .replace(/([\d.]+) 秒施力/g,'Push at $1 s')
    .replace(/(起身尝试|中段腾空|有效起跳) (\d+) 次/g,'$1 $2')
    .replace(/^([+−-]?1) 组(?= |$)/,'$1 group')
    .replace(/^(\d+) 次$/,(_,n)=>n+(n==='1'?' jump':' jumps'))
    .replace(/^(\d+) (条回放|条音频|条候选|个候选|份文件|批已归档|项动作|项)$/,(_,n,k)=>
      n+' '+(n==='1'?messages[k].replace(/batches/,'batch').replace(/s$/,''):messages[k]))
    .replace(/^(\d+) 轮 \+ 基线$/,'$1 rounds + baseline')
    .replace(/本轮 (\d+) 组候选/g,'$1 candidates this round')
    .replace(/Zero 已支持 (\d+) 类　部分支持 (\d+) 类/g,'Zero · $1 supported · $2 partial')
    .replace(/动作实验 (\d+) 项　·　官方 (\d+) 组　\/　Zero (\d+) 组/g,'$1 motions · Official $2 groups / Zero $3 groups')
    .replace(/仰卧一次起身 (\d+)\/25 档 · Zero (\d+)\/75 次/g,'First-attempt face-up recovery · $1/25 angles · Zero $2/75 trials')
    .replace(/(\d+) 档、持平 (\d+) 档、慢 (\d+) 档。/g,'$1 angles, tied at $2 and slower at $3.')
    .replace(/([\d.]+) 秒过线，/g,'Crossed at $1 s. ')
    .replace(/([\d.]+) 秒到达 2 米。/g,'Reached 2 m in $1 s. ')
    .replace(/(\d+) 次。双脚腾空占/g,'$1. Air time ')
    .replace(/([\d.]+) 秒，最大倾角/g,'$1 s, peak tilt ')
    .replace(/连听(兴奋|好奇|委屈|困倦) A、B/g,'Play $1 A then B')
    .replace(labels, key=>' '+messages[key]+' ')
  if (hasChinese.test(formatted)) return source
  const clean = formatted.replaceAll('。','. ').replaceAll('、',', ').replaceAll('，',', ')
    .replace(/\s+/g,' ').replace(/ +([.,°%])/g,'$1').replace(/(\d) +\/(25|75)\b/g,'$1/$2')
    .trim()
  return source.replace(text,()=>clean)
}

// Translate only presentation nodes. The renderer keeps its original data,
// selections, playback clock and handlers. Weak keys let discarded rows go.
const original = new WeakMap()
const attributes = ['aria-label','alt','placeholder','title']
const ignore = 'script,style,textarea,[translate="no"]'
const roots = new Set()
let locale = 'zh'
let observer

function localize(node, key, value) {
  if (!value) return
  const fields = original.get(node)
  const prior = fields?.get(key)
  if (!prior && locale==='zh') return
  if (prior && prior.en===value) {
    if (locale==='en') return
    value = prior.zh
  }
  fields?.delete(key)
  if (locale==='en') {
    const en = english(value)
    if (en===value) return
    if (!fields) original.set(node,new Map())
    original.get(node).set(key,{zh:value,en})
    value = en
  }
  if (key==='text') node.data=value
  else node.setAttribute(key,value)
}
function visit(node) {
  if (node.nodeType===Node.TEXT_NODE) {
    if ((locale==='zh' || hasChinese.test(node.data)) && !node.parentElement?.closest(ignore))
      localize(node,'text',node.data)
    return
  }
  if (node.nodeType===Node.ELEMENT_NODE) {
    if (node.matches(ignore)) return
    for (const key of attributes) if (node.hasAttribute(key)) localize(node,key,node.getAttribute(key))
  }
  for (const child of node.childNodes) visit(child)
}
function observe(root) {
  visit(root)
  if (locale!=='en') return
  observer ??= new MutationObserver(changes=>{
    for (const change of changes) {
      if (change.type==='attributes') {
        const {target,attributeName:key}=change
        if (!target.closest(ignore)) localize(target,key,target.getAttribute(key))
      } else {
        for (const node of change.addedNodes) if (node.isConnected) visit(node)
      }
    }
  })
  observer.observe(root,{childList:true,subtree:true,attributeFilter:attributes})
}

// DuckVoice renders into a separate shadow tree.
export function registerLanguageRoot(root) {
  roots.add(root)
  if (locale==='en') observe(root)
}

export function initLanguage() {
  const button = document.getElementById('language')
  let saved
  try { saved = localStorage.getItem(preference) } catch { /* private browsing */ }
  roots.add(document.documentElement)
  function apply(lang) {
    observer?.disconnect()
    locale = lang
    document.documentElement.lang = lang==='en' ? 'en' : 'zh-CN'
    button.lang = lang==='en' ? 'zh-CN' : 'en'
    button.querySelector('span').textContent = lang==='en' ? '中文' : 'English'
    button.setAttribute('aria-label',lang==='en' ? '切换到中文' : 'Switch to English')
    for (const root of roots) observe(root)
  }
  const initial = preferredLanguage(location.search,saved)
  if (initial==='en') apply(initial)
  // Carry a shared link's explicit language across lab pages without changing
  // the recipient's saved preference or attaching it to downloads and citations.
  const followLink = event=>{
    if (!new URLSearchParams(location.search).has('lang')) return
    const link = event.composedPath().find(node=>node instanceof HTMLAnchorElement)
    if (!link || link.origin!==location.origin || link.pathname!=='/' ||
        !link.getAttribute('href')?.startsWith('/') || link.hasAttribute('download')) return
    const url = new URL(link.href)
    url.searchParams.set('lang',locale)
    link.href = url.pathname+url.search+url.hash
  }
  document.addEventListener('click',followLink,true)
  document.addEventListener('auxclick',followLink,true)
  button.onclick = ()=>{
    const next = locale==='en'?'zh':'en'
    const url = new URL(location.href)
    try { localStorage.setItem(preference,next) } catch { url.searchParams.set('lang',next) }
    if (url.searchParams.has('lang')) {
      url.searchParams.set('lang',next)
      history.replaceState(history.state,'',url)
    }
    apply(next)
  }
}
