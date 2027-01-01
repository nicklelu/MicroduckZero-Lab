export const media = [
  [
    ['race','Zero vs. Alpha','Walk and sprint · Narrated','0:50','Over two metres, Zero walks first, then sprints. Pollen’s Alpha walks in both trials. Each clock includes one second at rest.'],
    ['highlights','Highlights','Motion, voice & songs','0:51','Eleven simulated motions, four moods and a song. Audio starts at 0:30.'],
    ['walk','Walk','2 m in 16.86 s','0:19','Follow the steady gait from a standing start to a stop beyond the green line.'],
    ['running','Running','2 m in 6.30 s','0:12','Look for the four brief moments when both feet leave the ground in the middle metre.'],
    ['sprint','Sprint','2 m in 6.94 s','0:09','Watch the steps shorten as the duck brakes at the finish line. This gait was tuned for speed and resistance to pushes.']
  ],
  [
    ['happyHop','Happy Hop','Two jumps','0:05','Both feet leave the ground for 60 ms on the first hop and 80 ms on the second.'],
    ['flamingo','Flamingo Cycle','Single-leg balance','0:06','The duck shifts its weight from foot to foot, holding each lift for over a third of a second.'],
    ['madSpin','Mad Spin','Full turn','0:10','Tiny steps turn the duck through 360.5° while its centre stays within 4 cm of the start.'],
    ['moonwalk','Moonwalk','Backward slide','0:06','The feet slide back in turn. The duck travels just over 16 cm backwards.'],
    ['bow','Polite Bow','Head and body','0:05','Both feet stay planted as the tip of the beak drops by 15 cm.'],
    ['kickL','Ball kick','Left foot','0:05','The left foot sends a 15 g ball forward. Watch the supporting foot through the kick.'],
    ['roll','Forward roll','One rotation','0:05','The duck folds forward, rolls over its head and comes back up on both feet.'],
    ['back','Get up','Supine recovery','6.5 s','Watch the duck roll up from its back and regain a steady stance.']
  ],
  [
    ['voice','One more time!','Four moods · Video','0:08','Hear the same sentence in four moods, in order from excited to curious, sad and sleepy.'],
    ['orbit','Duck in Orbit','Original song · Video','0:13','A DuckVoice Zero original in 6/8. Follow each “qua” on the lab’s song player.'],
    ['excited','Excited','Voice · WAV','1.26 s','“One more time!” Listen for a short chirp at the end.','duck-excited'],
    ['curious','Curious','Voice · WAV','1.36 s','“One more time!” A small pause, then a rising finish.','duck-curious'],
    ['sad','Sad','Voice · WAV','1.75 s','“One more time!” The vowels stretch and tremble.','duck-sad'],
    ['sleepy','Sleepy','Voice · WAV','2.38 s','“One more time!” A low voice that fades away.','duck-sleepy'],
    ['song','Duck in Orbit','Original · WAV','0:13','An original 6/8 tune sung entirely in “qua” syllables.','qua-orbit'],
    ['twinkle','Twinkle, Twinkle, Little Star','Mozart · WAV','0:20','A single-voice setting of the theme from Mozart’s K. 265.','qua-twinkle'],
    ['joy','Ode to Joy','Beethoven · WAV','0:15','The duck sings the opening of the theme from Beethoven’s Ninth Symphony.','qua-joy'],
    ['lullaby','Brahms’ Lullaby','Brahms · WAV','0:27','A gentle setting of Brahms’ Op. 49 No. 4.','qua-lullaby']
  ]
]
export function assets([id,,,,,sound]) {
  const file = sound ? sound+'.wav' : id+'.mp4'
  const poster = sound ? 'cover.svg' : ({voice:'voice-lab',orbit:'song-lab'}[id] || id)+'.jpg'
  const captions = ['race','highlights','voice','orbit'].includes(id) ? id+'.vtt' : null
  return {file, poster, captions}
}
