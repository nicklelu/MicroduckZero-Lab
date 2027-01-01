import test from 'node:test'
import assert from 'node:assert/strict'
import {existsSync, readFileSync, readdirSync} from 'node:fs'

const root = new URL('../', import.meta.url)
const documents = ['.', 'runtime'].flatMap(dir =>
  readdirSync(new URL(dir+'/', root))
    .filter(name => name.endsWith('.md'))
    .map(name => new URL(dir+'/'+name, root)))
const read = url => readFileSync(url, 'utf8')

test('README and owner links work without a local lab server', () => {
  for (const name of ['README.md', 'OWNERS.md']) {
    const doc = new URL(name, root)
    for (const [, href] of read(doc).matchAll(/(?:\]\(|href=["'])([^\s)"']+)/g)) {
      const {hostname} = new URL(href, doc)
      assert.doesNotMatch(hostname, /^(?:localhost\.?|127\..*|0\.0\.0\.0|\[::1\])$/, name+' links to '+href)
    }
  }
})

test('manual, owner and runtime links still resolve after heading changes', () => {
  const headings = new Map()
  for (const doc of documents) {
    const ids = new Set()
    for (const [, title] of read(doc).matchAll(/^#{1,6} (.+)$/gm)) {
      ids.add(title.toLowerCase().replace(/[^\p{L}\p{N} _-]/gu, '').replaceAll(' ', '-'))
    }
    headings.set(doc.pathname, ids)
  }
  for (const doc of documents) {
    for (const [, href] of read(doc).matchAll(/\]\(([^)\s]+)\)/g)) {
      const target = new URL(href, doc)
      if (target.protocol !== 'file:') continue
      const message = doc.pathname.split('/').pop()+' links to '+href
      assert.ok(existsSync(target), message)
      if (target.hash && target.pathname.endsWith('.md')) {
        assert.ok(headings.get(target.pathname)?.has(decodeURIComponent(target.hash.slice(1))), message)
      }
    }
  }
})

test('linked lab experiments are included in the public archive', () => {
  for (const doc of documents) {
    for (const [, href] of read(doc).matchAll(/\]\((http:\/\/127\.0\.0\.1:8765\/[^)]+)\)/g)) {
      const {searchParams, hash} = new URL(href)
      const id = searchParams.get('at') || (searchParams.has('history') && hash.slice(1))
      if (!id) continue
      const batch = new URL('training_history/batches/'+id+'/', root)
      assert.ok(existsSync(new URL('end.json', batch)), href)
      if (hash.startsWith('#demo-')) {
        const {files} = JSON.parse(read(new URL('end.json', batch)))
        assert.ok(Object.hasOwn(files, hash.slice(1)+'.bin'), href)
      }
    }
  }
})
