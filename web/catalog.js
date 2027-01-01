// Documented capabilities are independent of whether we have run a local comparison.
export const sources = {
  product:'https://pollen-robotics.com/microduck/',
  policy:'https://huggingface.co/pollen-robotics/microduck-policies/blob/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc/manifest.json',
  training:'https://github.com/pollen-robotics/microduck_rl/blob/1e79c29c97d8b38aee9eefde77a545860ba7658e/src/mjlab_microduck/tasks/__init__.py',
  audio:'https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md'
}

// Each family can include a requested extension without a corresponding released model.
export const families = {
  drive: ['行走、速度跟踪、转向', '固定手柄指令', 'product'],
  crouch:['坐下、保持、站起', '蹲伏、低坐与站起', 'policy'],
  balance:['站立、倒地起身', '抗扰、仰卧与俯卧起身', 'product'],
  pick:['低头拾取、喙部控制', '低头、简化夹具叼行', 'product'],
  kickL:['左右脚踢球', '左右脚踢球、左脚踢物', 'policy'],
  skate:['轮滑、轮上蹲伏与起身', '滑行、轮上动作、平地翻滚', 'policy'],
  voice:['发声、多机合唱', '四路短鸣、定时播放与英语试听', 'audio']
}

// Evidence or limitation for each sub-action, including extensions that have no score.
export const scope = {
  drive: ['支持', '前进、后退', '手柄输入与松杆停车'],
  strafe:['支持', '左右移动', '左右横移'],
  steer: ['支持', '速度指令转向', '左右原地转向'],
  crouch:['姿态控制', '站姿高度指令，非独立蹲伏模型', '无轮蹲伏后站起'],
  seat:  ['支持', '坐立切换', '低坐，未验证臀部接地'],
  balance:['支持', '零速度站立', '前后抗扰与停稳'],
  back:  ['支持', '仰卧恢复', '首帧请求，失败后自动重试'],
  front: ['有模型', '同一起身模型测试俯卧', '首帧请求，失败后自动重试'],
  pick:  ['支持', '喙尖触地后返回', '低头并回正'],
  carry: ['缺对照', '有拾取演示，未见带载行走专用权重', '简化夹具夹持 1 g 方块', 'product'],
  kickL: ['支持', '左脚踢球', '左脚踢球'],
  kickR: ['支持', '右脚踢球', '右脚踢球'],
  kickBox:['扩展测试', '借用左脚踢球模型，无专用策略', '独立踢方块动作'],
  skate: ['需轮组', '推进和滑行', '被动轮推进和滑行'],
  low:   ['需轮组', '轮上蹲伏', '轮上蹲伏后站起'],
  wheel: ['需轮组', '轮上起身', '轮上仰卧恢复'],
  spin:  ['注册任务', 'Spin，清单无独立权重', '轮组左右原地旋转', 'training'],
  roll:  ['注册任务', 'Roulade，清单无独立权重', '无轮平地前滚翻', 'training']
}

export const gaps = {
  drive: [['连续变向','支持手柄驾驶','可录制指令，连续切换待测','product']],
  crouch:[['坐姿保持','支持坐下与坐姿保持','低坐已测，臀部接触待验证','policy']],
  balance:[['自主起身','提供自主恢复','静止倒地触发已单测，端到端待测','product'],
           ['侧倒恢复','侧倒单项待核实','未支持','product']],
  pick: [['真实夹持与寻物','有喙部操作，自动寻物待核实','未接真实下喙与目标识别','product']],
  skate:[['轮组切换','需安装轮组，提供轮滑模式','重置时选择模式，未测装卸切换','policy'],
         ['坡道轮滑','已注册 RollerSlope，无独立权重','未支持','training']],
  voice:[['发声','提供音效','已实现 C99 短鸣合成','audio'],
         ['多机合唱','提供合唱功能','模拟时钟，缺网络、互听与实机扬声器','audio']]
}

// Sealed, matched diagnostics. Never substitute these for the zero-delay benchmark.
export const strafeStudies = [
  ['0 ms', '20261231T001156412240Z-cb9331826603'],
  ['20 ms','20261231T001211582597Z-5f37be849d02'],
  ['40 ms','20261231T001228834157Z-add74ebd8ace']
]

// The extra probe was sealed before the corresponding main benchmark.
export const midpointStudies = {
  '20261231T001627617776Z-01e127a6f8f3':'20261231T001602518157Z-087c1c527094'
}

// Keep the independent interpolation test separate from the tuning grid.
export const supineStudies = {
  '20261231T003044094854Z-26f04a49c44e': {
    grid:'20261231T002910039814Z-a762d1509ee4',
    holdout:'20261231T002956454883Z-4a722515bc58'
  }
}

// Flat-foot routines are a separate set of demonstrations, outside the seven comparisons.
// Preview time includes the lead-in, in seconds of recorded simulation.
export const routineArchive = '20261231T020319503903Z-52d9767fc8ef'
export const earlyArchive = '20261231T020320016427Z-4dc45ce9e1db'
export const middleArchive = '20261231T020320433494Z-676e04a8fda9'
export const routines = {
  flamingo: {name:'Flamingo Cycle', time:1.46, rule:'左右交替单脚支撑，各抬脚超过 14 mm 并连续保持至少 0.30 秒。双脚不能同时离地。'},
  happyHop: {name:'Happy Hop', time:1.62, rule:'连续两次蹬地起跳。每次双脚腾空至少 40 ms，机身上升和双脚离地均超过 4 mm。'},
  madSpin: {name:'Mad Spin', time:6.42, rule:'不装轮组，向指定方向旋转一周。角度误差不超过 30°，中心偏移小于 12 cm。'},
  moonwalk: {name:'Moonwalk Backward', time:2.46, rule:'倒退至少 12 cm。双脚各贴地后滑超过 5 cm，各摆动至少三次，抬脚低于 25 mm。侧移小于 6 cm，朝向偏差小于 20°。'},
  bow: {name:'Polite Bow', time:1.92, rule:'双脚着地，喙尖下沉超过 75 mm 并保持至少 0.4 秒。喙尖始终高于 25 mm，抬头后高度误差小于 10 mm。'},
  running: {name:'Running', time:3.10, rule:'跑过 2 m 后停稳。中间 1 m 均速至少 0.30 m/s，至少三次腾空。侧移小于 12 cm，朝向偏差小于 20°。'}
}

export function withRoutines(main, extra) {
  if (main.active || main.rows.some(r=>routines[r.id]) || !extra?.archiveId || extra.active || extra.error)
    return main
  const added = extra.rows.filter(r=>routines[r.id]).map(r=>({...r, archiveId:extra.archiveId, archiveTitle:extra.title}))
  return {...main, rows:[...main.rows,...added]}
}

// Only attach a prior version with matching conditions and independent resets.
// Keep original archive IDs on both sides, even though their clip keys coincide.
export function compareRoutines(report, previous) {
  if (!previous?.archiveId || previous.error || previous.active || report.active) return report
  const rows = report.rows.map(row=>{
    if (!routines[row.id] || row.official || (row.archiveId || report.archiveId)===previous.archiveId) return row
    const old = previous.rows.find(r=>r.id===row.id)
    if (!old || old.zero.length!==row.zero.length) return row
    const groups = row.zero.map(r=>old.zero.find(v=>v.value===r.value && v.pushStart===r.pushStart &&
      v.scene===r.scene && v.repeats?.length===3 && r.repeats?.length===3))
    if (groups.some(g=>!g)) return row
    return {...row,previous:groups,previousArchive:previous.archiveId,previousTitle:previous.title}
  })
  return {...report,rows}
}

export const previousEditions = {
  [routineArchive]: '20261231T014708099090Z-f1375d9ea21d',
  [earlyArchive]: '20261231T014708159568Z-f2469f1029fd',
  [middleArchive]: '20261231T015909185699Z-fe3178cb89ae'
}
