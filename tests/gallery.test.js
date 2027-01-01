import assert from 'node:assert/strict'
import {readFileSync, readdirSync} from 'node:fs'
import {test} from 'node:test'
import {media, assets} from '../docs/library.js'

const root = new URL('../',import.meta.url)
const readme = readFileSync(new URL('README.md',root),'utf8')
const files = new Set(readdirSync(new URL('docs/media/',root)))

test('README links cover every gallery item and use case-correct images',()=>{
  const ids = new Set()
  for(const [id] of media.flat()){
    assert.ok(!ids.has(id),'duplicate gallery link #'+id)
    ids.add(id)
  }
  const links = [...readme.matchAll(/https:\/\/nicklelu\.github\.io\/MicroduckZero-Lab\/#([\w-]+)/g)]
  assert.deepEqual(new Set(links.map(link=>link[1])),ids,"every sample has a README link")
  for(const [,id] of links) assert.ok(ids.has(id),'unknown gallery link #'+id)
  for(const [,file] of readme.matchAll(/(?:src|srcset)="docs\/media\/([^"]+)"/g)){
    assert.ok(files.has(file),'missing README image '+file)
  }
})

test('gallery posters and captions exist and audio and video headers support browser playback',()=>{
  for(const item of media.flat()){
    const {file,poster,captions} = assets(item)
    for(const name of [file,poster,captions].filter(Boolean)){
      assert.ok(files.has(name),'missing gallery asset '+name)
    }
    const bytes = readFileSync(new URL('docs/media/'+file,root))
    if(file.endsWith('.mp4')){
      assert.equal(bytes.toString('ascii',4,8),'ftyp',file)
      const moov = bytes.indexOf('moov')
      assert.ok(moov>0 && moov<bytes.indexOf('mdat'),file+' must start without a full download')
    }else{
      assert.equal(bytes.toString('ascii',0,4),'RIFF',file)
      assert.equal(bytes.toString('ascii',8,12),'WAVE',file)
    }
    if(captions){
      const cues = readFileSync(new URL('docs/media/'+captions,root),'utf8')
      assert.match(cues,/^WEBVTT[\s\S]+ --> /)
    }
  }
})
