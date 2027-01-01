import {test} from 'node:test'
import assert from 'node:assert/strict'
import {releases, selection, playlist} from '../web/duckvoice/versions.js'
import {cartoonBar, cueAt, matchingTrack, partAt, playlists, songBatches} from '../web/duckvoice/songs.js'

test('comparison starts on the rendered bar, including rounded A/B boundaries',()=>{
  for (const [bars,tempos] of [[16,[125,132,144,124,102,116]],[8,[144,156,152,132,112,148]]]) {
    for (const bpm of tempos) {
      const track={bpm,seconds:Math.round(bars*240000/bpm)/1000}
      for (let i=1;i<bars;i++) {
        const start=Math.round(240000*i/bpm)/1000
        assert.equal(cartoonBar(track,start-1/24000),i-1)
        assert.equal(cartoonBar(track,start),i)
      }
      assert.equal(cartoonBar(track,track.seconds-1/24000),bars-1)
      assert.equal(cartoonBar(track,track.seconds),0)
    }
  }
})

test('the song player only offers sealed song batches, separate from speech',()=>{
  const q1={...record(1),songs:true,audio:4}, q2={...q1,id:record(2).id}
  const mixed=[record(16),q1,q2,{...q2,audio:3},{...q2,finished:null},{...q2,error:'aborted'}]
  assert.deepEqual(songBatches(mixed),[q2,q1])
  assert.deepEqual(releases(mixed).map(r=>r.short),['V16'])
})

test('the complete film catalog coexists with the legacy four-song versions',()=>{
  const older={...record(2),songs:true,audio:4,songIds:['twinkle','joy','lullaby','orbit']}
  const songIds=[...older.songIds,'star-wars','jurassic','raiders','hedwig','pirate',
    'godfather','hobbits','schindler','et','future']
  const film={...record(3),songs:true,audio:14,songIds}
  assert.deepEqual(songBatches([older,film,{...film,audio:4},
    {...film,songIds:songIds.slice(1)}, {...film,error:'interrupted'}]),[film,older])
  const cartoons=['peppa','bluey','paw-patrol','pony','let-it-go','hakuna-matata']
  const latest={...record(7),songs:true,audio:20,songIds:[...songIds,...cartoons]}
  const invalid={...latest,songIds:[...songIds,...cartoons.slice(1),'bluey']}
  assert.deepEqual(songBatches([older,invalid,film,latest,{...latest,audio:19}]),[latest,film,older])
  assert.deepEqual(playlists(latest).map(book=>book.length),[6,10,4])
  assert.deepEqual(playlists(latest)[0].map(([file])=>file),cartoons.map(id=>'qua-'+id+'.wav'))
  const themes=['peppa-hook','bluey-hook','paw-patrol-hook','pony-hook','let-it-go-hook','spongebob']
  const short={...latest,id:record(10).id,audio:26,songIds:[...latest.songIds,...themes]}
  const [excerpts,full]=playlists(short)
  assert.deepEqual(playlists(short).map(book=>book.length),[6,6,10,4])
  assert.deepEqual(excerpts.map(([file])=>file),themes.map(id=>'qua-'+id+'.wav'))
  assert.ok(excerpts.every(song=>song[3]==='C' && song[4]==='4/4'))
  assert.equal(matchingTrack(excerpts,'bluey'),1)
  assert.equal(matchingTrack(full,'paw-patrol-hook'),2)
  assert.equal(matchingTrack(full,'spongebob'),0)
  assert.equal(matchingTrack(excerpts,'hakuna-matata'),0)
  assert.deepEqual(playlists({...short,songIds:short.songIds.slice(0,-1),audio:25}),[])
  assert.deepEqual(playlists(film).map(book=>book.length),[10,4])
  assert.deepEqual(playlists(older).map(book=>book.length),[4])
  const track={sectionB:424296,rate:24000}
  assert.equal(partAt(track,17.678),'A')
  assert.equal(partAt(track,17.679),'B')
  assert.equal(partAt({rate:24000},2),null)
})

test('lyrics follow the rendered sample clock across rests, reverse seeks and the end',()=>{
  const song={rate:24000,seconds:1,cues:[[0,60],[4392,0],[8784,60]]}
  assert.equal(cueAt(song,4391/24000),0)
  assert.equal(cueAt(song,4392/24000),1)
  assert.equal(cueAt(song,.5),2)
  assert.equal(cueAt(song,0),0)
  assert.equal(cueAt(song,1),-1)
})

const record=n=>({kind:'search', title:'DuckVoice Zero · V'+n+' 试听', audio:13,
  id:'20261231T005500000000Z-'+String(n).padStart(12,'0'), finished:true, error:null})
const list=releases([record(4),record(12),record(1),record(10),{...record(13),audio:12},
  {...record(14),error:'interrupted'}, {...record(15),finished:null}, {...record(16),kind:'behaviors'}])

test('compare V4 with the newest sealed voice, skipping partial and non-voice records',()=>{
  assert.deepEqual(list.map(r=>r.short),['V12','V10','V4','V1'])
  assert.deepEqual(selection(list).map(r=>r.short),['V4','V12'])
  assert.throws(()=>selection(list,'4','4'))
  assert.throws(()=>selection(list,'4','99'))
  assert.throws(()=>selection(list.slice(0,1)))
})

test('A/B changes versions only, preserves accent and pairs the same mood before advancing',()=>{
  const pair=selection(list,record(10).id,'1')
  const queue=playlist(pair,[['excited','兴奋'],['sad','委屈']],'bold')
  assert.deepEqual(queue.map(r=>r.url),[
    '/history/'+record(10).id+'/bold-excited.wav',
    '/history/'+record(1).id+'/bold-excited.wav',
    '/history/'+record(10).id+'/bold-sad.wav',
    '/history/'+record(1).id+'/bold-sad.wav'
  ])
})

test('English releases are selectable only after all four extra recordings are sealed',()=>{
  const english={...record(16),audio:17,english:'Hello, little duck!'}
  const available=releases([record(4),record(12),english,
    {...english,...record(17)}, {...english,...record(18),audio:16},
    {...english,...record(19),audio:17,error:'interrupted'}])
  assert.deepEqual(available.map(r=>r.version),['16','12','4'])
  assert.deepEqual(selection(available).map(r=>r.short),['V12','V16'])
  assert.deepEqual(selection(available,'12','16').map(r=>r.short),['V12','V16'])
})
