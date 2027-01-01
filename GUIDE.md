# Microduck Zero 实验手册

用 C99 控制 Microduck，用 Python 和 CPU 版 MuJoCo 做仿真、优化和测试。Zero 每秒读取 50 次姿态、角速度和关节位置，以周期函数协调双腿，通过髋关节和踝关节反馈维持平衡。导航和停车使用仿真提供的朝向及全局位置。可选的 Alpha 对照单独加载 ONNX。

[首次使用](#中文快速开始) · [实机与仿真的区别](OWNERS.md) · [实机语音安装与控制切换](runtime/README.md)

## 中文快速开始

无需安装即可观看 [Zero 与 Alpha 的两米仿真对比](https://nicklelu.github.io/MicroduckZero-Lab/#race) 和 [动作、语音与歌曲合集](https://nicklelu.github.io/MicroduckZero-Lab/#highlights)。也可以直接看 [跑步](https://nicklelu.github.io/MicroduckZero-Lab/#running)、[开心跳跃](https://nicklelu.github.io/MicroduckZero-Lab/#happyHop)，或试听 [四种情绪](https://nicklelu.github.io/MicroduckZero-Lab/#voice) 和 [小鸭唱歌](https://nicklelu.github.io/MicroduckZero-Lab/#orbit)。

实机用户可查看 [跑步与动作、恢复控制、唱歌与语音](runtime/README.md)，下载 [ARM64 预览版和校验文件](https://github.com/nicklelu/MicroduckZero-Lab/releases/tag/runtime-v0.1.0-preview.2)。原厂模式下先运行 `~/microduck-zero stock list` 查看已配置的技能。调用已有技能无需开发板或签名密钥，官方控制器始终接管，动作结束后客户端会检查是否回到静止步态。跑步需要另有适配的已安装技能。Zero 自研 C99 冲刺仍需签名开发版。尚未完成实机验证。

解压项目，在包含 `start.py` 的目录运行 `python3 start.py --lang zh`。首次启动会联网下载模型网格和网页依赖，浏览器打开「开心跳跃」。也可以切到「步态实验」比较冲刺与稳走，或在「语音试听」听四种情绪。终端按 Ctrl+C 关闭。整个过程在电脑上完成，不会连接、刷写或控制实体小鸭。

[七类动作对照](CAPABILITIES.md) · [训练档案](#训练档案)

## 查看实验

已配置好的目录可以直接运行以下命令。

```sh
.venv/bin/python watch.py --alpha --behaviors
```

打开 [本机实验室](http://127.0.0.1:8765/)。网页只监听本机。按 Ctrl+C 关闭服务。

点右上角的 **English / 中文** 即可切换五个栏目的语言。正在播放的动作和语音会继续播放。浏览器保存手动选择的语言。分享链接时可用 [English](http://127.0.0.1:8765/?lang=en) 或 [中文](http://127.0.0.1:8765/?lang=zh) 指定语言，例如 [Happy Hop](http://127.0.0.1:8765/?lab&lang=en#demo-zero-happyHop-0)。原始调参笔记、搜索假设、导出文件和用户输入保留原文。

- 首页[能力对比](http://127.0.0.1:8765/)按七类并排列出官方支持范围、Zero 支持范围、双方实测、差值和结论。展开后选择同一初姿或推力，查看双方的分数、倾角、通过数和回放。小屏按两列显示。
- [训练历史](http://127.0.0.1:8765/?history)按批次查看旧结果、只读回放、逐条记录和当时的笔记。可筛选实验类型，也可直接查看每轮参数和复盘。
- [动作回放](http://127.0.0.1:8765/?lab)可逐组查看 24 项动作，试听四路同步短鸣。新批次每档双方各自重新初始化三遍，三遍全过才算该档通过。在实验条件旁选择遍次，切换 Zero 和官方可对照同一遍。旧批次保留原来的单遍记录。手柄试驾会录制 2.5 秒摇杆或键盘输入，随后在本机模拟。键盘用 WASD 移动、Q / E 转向。试驾仅作即时预览，不计入训练或官方对照。
- [趣味动作](http://127.0.0.1:8765/?lab#routines)提供火烈鸟循环、开心跳跃、疯狂旋转、倒退太空步、礼貌鞠躬和跑步的仿真卡片。选好条件和遍次后，可切换「增强版」与「上一版」对照幅度和用时，也能逐遍慢放。每张卡片由对应录像的真实姿态渲染。六项使用 Zero 自编动作，单独统计。
- [动作与行为对照说明](CAPABILITIES.md)记录官方资料、模型版本、仿真假设和判定条件。网页的“官方”指下载的权重在相同本地场景中的结果。当前未复现 BAM 电机和延迟，VelStand 低速和 Roller 等对照仍需验证。
- 已有完整结果时，启动只读取当前数据。点「重新实验」或启动时加 `--rerun` 会以磁盘上的控制代码新建批次。
- [步态实验](http://127.0.0.1:8765/?gait)默认展示 Zero 冲刺。在[优化历程](http://127.0.0.1:8765/#round-251)选择任一轮，或点「优化前」「稳走」「冲刺」「最快纪录」对比。每轮展示一个入选参数组的完整直行测试，包括摔倒的回放。点「正面」观察横向位移，点「查看停车」从到达前 0.4 秒开始半速播放。
- 在「Zero 冲刺」点「逐组查看」，按方向和施力时刻选择轻推回放。点「同一时刻」可切换新旧版本。例如第 3.72 秒向后推，[第 203 轮](http://127.0.0.1:8765/#push-203-back-6)在 5.36 秒摔倒，[第 251 轮](http://127.0.0.1:8765/#push-251-back-6)在 7.02 秒到达两米并停稳。
- 在实验记录里切换任务。窄屏也可用顶部下拉菜单。每一项算完即可回放，其他任务继续运行。
- 拖动模型旋转视角，滚轮缩放，拖动时间轴暂停定位。推力实验可点「跳到受推前」，从施力前 0.5 秒开始以 0.25 倍速观察。
- 3D 回放逐帧使用 MuJoCo 导出的刚体位姿。曲线可切换机身朝向与侧倾、足部参考点高度。脚底是否着地单独根据足底碰撞网格和地面的接触记录判断。
- [gait_rounds.json](gait_rounds.json) 按顺序追加入选参数。若需重建所有回放，可在没有批次运行时执行 `.venv/bin/python rounds.py --force --pushes`。重建会另存结果，原始搜索记录继续保留。

## DuckVoice Zero

在实验室顶部选择[语音试听](http://127.0.0.1:8765/?voice)，输入最多 120 个英文字符，选择兴奋、好奇、委屈或困倦，点「合成试听」或按 ⌘ / Ctrl + Enter。轻、标准、浓三档口音对应 0%、65%、100%，也能直接拖动滑块。

- 「连听四种情绪」固定句子、版本和口音。「逐版连听」固定句子、情绪和口音，依次用 V13 到 V16 的 C99 源码合成。页面会标出靠拼读规则猜读的词。V16 的词典包含 397 项。专名、缩写和不规则词可能读错，数字逐位读。V13 至 V15 无法容纳少数极长的字母数字混排，遇到提示可换 V16。
- 同一标签页在实验室各栏目间切换时，保留自由试听的草稿、版本、口音和情绪。「试听记录」把已合成的台词、设置和 WAV 放在当前浏览器的 IndexedDB，点击记录直接重播原音，点「载入设置」可改写。更换浏览器或端口、清理网站数据会影响访问，重要音频请另存 WAV。个人输入不进入项目档案。
- [版本对比](http://127.0.0.1:8765/?voice&versions)默认比较 V12 和最新封存版。V1 至 V12 只支持固定句 “One more time!”。所有版本保留这句的手工时序。「连听」按相同情绪、相同口音先后播放 A 和 B 的原始 WAV。V13 起，在[训练历史](http://127.0.0.1:8765/?history)的每批记录中还能找到 “Hello, little duck!” 四种情绪的标准口音样音。
- [固定句情绪对照](http://127.0.0.1:8765/?voice&compare)和[随机盲听](http://127.0.0.1:8765/?voice&blind)也可直接打开 [index.html](web/duckvoice/index.html) 使用。浏览器限制本地文件读取时，波形改为进度线。自由试听和版本对比需要本机实验室。

[duckvoice.c](components/microduck_zero/duckvoice.c) 和 [english.h](components/microduck_zero/english.h) 用规则和词典生成音素、重音和时序，模拟声门气流、呼吸、共振峰和簧片颤动。词间连读和辅音释放会根据相邻音素调整。全程纯 C99，不使用神经网络、人声或鸭叫录音、系统语音和云端服务。Python 接收本机请求，校验封存的源码清单，按需编译并调用 [C99 导出程序](examples/duckvoice_demo.c)。台词从标准输入读取，标准输出为 WAV，标准错误流给出猜读单词的起始位置。

```sh
make .cache/duckvoice_demo
printf '%s' "Hello, how are you?" | .cache/duckvoice_demo --speak curious 65 > .cache/hello.wav
```

嵌入式调用方编译 `duckvoice.c` 并链接 `libm`。按 [duckvoice.h](components/microduck_zero/duckvoice.h) 创建 `static duckvoice_text s`，调用 `duckvoice_text_start(&s, "Hello!", DUCKVOICE_CURIOUS, .65f)`，返回 0 后循环调用 `duckvoice_text_render(&s, pcm, 240)`。每次只提交实际返回的采样数，0 表示结束。固定短句可直接用 `duckvoice_start` 和 `duckvoice_render`。格式为 24 kHz 单声道有符号 16 位 PCM，240 点为 10 ms。核心不分配堆内存。V16 在本机 Xtensa ESP32 工具链下的英文状态占 7560 字节，固定句状态占 3544 字节，均不含输出缓冲和调用栈。尚未实测板上耗时、扬声器或鸭嘴同步。

改音色后先运行 `make duckvoice-demo` 导出固定句的 12 条样音和一条合集，再运行 `.venv/bin/python check_duckvoice.py "版本名" "本轮假设"`，同时生成英文对照句的四条样音并追加封存。归档校验静音、削波、重复样音和合集一致性。审核源码后，把批次 ID 和该批次 `start.json` 的 SHA-256 加到 [duckvoice_host.py](duckvoice_host.py) 的 `ENGINES`，最新版本放在最前面。重启本机实验室即可从该版生成新句子。新增档案本身不会触发源码执行。

### 只唱「qua」

在[语音试听 → 唱歌](http://127.0.0.1:8765/?voice&songs)选曲、连播或下载 WAV。公开版保留 Q1 和 Q2 两轮录音。调参笔记中的其余曲目和对应实验仅保留在原始档案。

#### 经典与原创

原有的三首名曲均依据下列公版谱，未使用录音或现代编曲。

- 《小星星》取自莫扎特 [K.265/300e 主题](https://imslp.org/wiki/12_Variations_on_%27Ah%2C_vous_dirai-je_maman%27%2C_K.265/300e_%28Mozart%2C_Wolfgang_Amadeus%29)的简化主旋律，Breitkopf & Härtel 1878 年版，版号 W.A.M. 265，IMSLP #24784。
- 《欢乐颂》取自贝多芬[第九交响曲 Op.125](https://imslp.org/wiki/Symphony_No.9%2C_Op.125_%28Beethoven%2C_Ludwig_van%29)终乐章主题的前八小节，采用 D 大调。Breitkopf & Härtel 约 1864 年版，版号 B.9，IMSLP #516486。
- 《摇篮曲》取自勃拉姆斯 [Op.49 第四首](https://imslp.org/wiki/5_Lieder%2C_Op.49_%28Brahms%2C_Johannes%29)的声乐谱，移至 C 大调，合并延音，略去倚音。Breitkopf & Härtel 1926–27 年版，第 24 卷，版号 J.B.148，IMSLP #81910。
- 《太空小鸭》（Duck in Orbit）为本项目原创的 6/8 拍短曲。

#### 生成和归档

嵌入式端创建 `static duckvoice_song s`，调用 `duckvoice_song_start(&s, DUCKVOICE_ORBIT)`，成功后循环调用 `duckvoice_song_render(&s, pcm, 240)` 到返回 0。返回值为本次写入的采样数。再次调用 start 可重播或换曲。ESP32-S3 交叉编译测得Q6 每个状态 3584 字节，另需输出缓冲和栈。尚未在实体扬声器上验证。

用 `--list-songs` 列出全部曲目 ID。将 `orbit` 换成相应 ID 即可导出其他曲目。标准错误流的 JSON 含四分音符速度、采样率和每个音的起始采样点与 MIDI 音高，音高为 0 表示休止。`sectionB` 保存 B 段起始采样点，0 表示不分段。修改参数或曲谱时，从首轮起用最后一条命令追加封存整套曲目及时间轴，每轮使用新的版本名和实际假设。实验室从完整的封存批次读取歌单。

```sh
make .cache/duckvoice_demo
.cache/duckvoice_demo --list-songs
.cache/duckvoice_demo --song orbit > .cache/orbit.wav 2> .cache/orbit.json
.venv/bin/python check_duckvoice.py --songs "DuckVoice Zero · 版本名" "本轮假设"
```

<a id="experiment-ledger"></a>

## 训练档案

[history_store.py](history_store.py) 将 `experiments.py`、`benchmarks.py` 和 `rounds.py` 的每个批次写入 [training_history/](training_history/)。同一批次先落盘回放、再追加逐条日志，最后封存结果。重跑、缓存重建或清理当前展示目录都不会改写原档。重复数据按 SHA-256 共用同一份压缩文件。历史页面不提供删除操作。

- `batches/<批次号>/start.json` 记录来源、时间、版本、实验选项、控制器、测试脚本、场景、参数和笔记的文件索引。`trials.jsonl` 逐条记录指标、回放索引和时间。`end.json` 记录结果、错误与日志校验值。`receipts/` 可独立核对批次是否完整。`objects/` 保存可解压的内容，`materials-*.zip` 封存了迁移时尚存的 335 份调参材料。
- `runs/` 只负责显示当前进度。旧版数据在首次启动或复测前自动导入。导入时间、笔记和源码反映迁移时的状态。旧记录中没有保存的候选和轨迹无法恢复。被强制终止的未封存批次保留已经落盘的记录，完整性检查会报告异常。
- 运行 `.venv/bin/python history_store.py verify` 核对封存批次、日志、轨迹长度和内容摘要。校验失败时保留原件。需要读取某个原文件时，用 `history_store.read_object(history_store.STORE, 摘要)` 获取原始字节。
- 整个 `training_history/` 需要和代码一起提交、推送并在另一设备备份。本地只追加和校验不能防止磁盘损坏或人为移除整个目录。不要清理归档、重排旧轮次或把唯一记录留在缓存里。
- [仰卧搜索示例](http://127.0.0.1:8765/?lab&search&at=20261231T000843099775Z-c39e8d8820ea)可选择轮次、候选和初始角度，查看参数、代价与失败回放。从 B8 起每个候选都保存实际跑过的轨迹。部分候选提前淘汰，短窗口单遍筛选不作为三遍正式验收。紧凑回放按 50 Hz 保存躯干位姿、关节角与接触，使用该批骨架还原刚体位姿。

新搜索脚本在主进程使用以下接口。将种子、假设、范围、判据和版本等传给 `options`，每个候选完成后就记录，包括失败与被淘汰的样本。使用可序列化的 Python 标量，缺失值用 `None`。即使复用同一脚本和标题，每次启动也会分配新的批次号。

```python
from history_store import search

with search(title, script=__file__, options={"seed": seed, "hypothesis": hypothesis,
                                           "ranges": ranges, "cases": cases}) as ledger:
    for generation, candidate, params, metrics, reason in results:
        ledger.append(f"{generation}-{candidate}", {
            "params": params, "metrics": metrics, "reason": reason,
        })
```

## 从新检出的仓库启动

需要 C99 编译器（默认 `cc`，可设置 `CC`）、Python 3.12、curl 和 npm。网页使用本地安装的 Three.js。建议浏览器开启 WebGL 2。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python fetch_assets.py --viewer
npm ci --ignore-scripts
.venv/bin/python watch.py
```

上面的精简启动方式只重跑步态。要生成七类对照并加载官方模型，先停止已有服务，再运行以下命令。只跑 Zero 全身动作时，在下载和启动两条命令中保留 `--behaviors` 并去掉 `--alpha`。

```sh
.venv/bin/python -m pip install -r requirements-alpha.txt
.venv/bin/python fetch_assets.py --viewer --alpha --behaviors
.venv/bin/python watch.py --alpha --behaviors
```

只跑无界面的 Zero 仿真和回归测试时，安装基础 Python 依赖后执行以下命令即可。无参数的下载脚本只取 4 个碰撞网格，省去外观网格和 ONNX。

```sh
.venv/bin/python fetch_assets.py
.venv/bin/python experiments.py
.venv/bin/python -m unittest -v
```

已装好完整资源时，以下命令独立复测全身动作并检查页面判定。启用官方对照时还会分别封存起身额外八档与仰卧十二档中间角。各批次单独统计，页面按批次编号链接。

```sh
.venv/bin/python benchmarks.py --alpha
node --test tests/*.test.js
```

单独复测[六项趣味动作](CAPABILITIES.md#六项趣味动作)时，三条命令分别封存主测 17 组、提前 200 ms 施力的 10 组和提前 100 ms 施力的 10 组。每组重置三遍，有一遍失败即返回非零退出码。当前主测若早于六项动作，页面从 S41 补充展示。完整重跑后优先使用新主测，旧批次保持原样。S41、S42、S43 分别与同条件的 S15、S16、S29 配对，S29 保留了太空步失衡的回放。

```sh
.venv/bin/python check_routines.py '主测' '锁定参数核对六项动作和停车' --verify
.venv/bin/python check_routines.py '早推' '检查施力提前 200 ms 的影响' --verify --push-shift=-10
.venv/bin/python check_routines.py '中间时刻' '复现太空步前推时曾经失衡的条件' --verify --push-shift=-5
```

[调参脚本](tune_routines.py)只在主机临时库中开放 C 参数。每个非零推力在 `paired` 下依次测提前 200 ms、原定两个时刻，`triple` 会先加测提前 100 ms。首个失败后淘汰该候选，逐条封存已测轨迹。正式复测使用正常编译的只读参数。

```sh
.venv/bin/python tune_routines.py '鞠躬重心' '比较两档髋部后移' bow '{"bow_shift":[0.35,0.36]}' '[0.25,-0.25,0]' paired
```

单独验证仰卧、诊断不同指令和延迟时，以下命令会写入独立档案，保留当前主测。前三行分别测原五档、额外八档和十二档中间角。第四行合并为同一批 25 档。最后一行对双方统一施加 0、20、40 ms 控制延迟。

```sh
.venv/bin/python check_recovery.py '仰卧 · 原五档' back
.venv/bin/python check_recovery.py '仰卧 · 额外八档' back --extended
.venv/bin/python check_recovery.py '仰卧 · 十二档中间角' back --midpoints
.venv/bin/python check_recovery.py '仰卧 · 25 档逐档三遍' back --all-angles
.venv/bin/python check_drive.py
```

[仰卧验收结果](CAPABILITIES.md#仰卧逐遍复测)单独统计是否一次成功。Zero 每遍都检查 C99 状态中的 `attempts`，自动重试后站稳的轨迹保留且不通过。原计时按最后一个超限采样点计分，`stableFrom` 另记首次持续达标的采样点。官方模型仅按轨迹计分。

离线搜索可用 `.venv/bin/python tune_supine.py '仰卧 · 收腿反馈' --adjust tuck --cases=-.0875 --seed 860`，或用 `.venv/bin/python tune_extension.py '仰卧 · 落地速度余量' --stage settle --cases=.0625,.15,-.15,.125,.025,-.075,-.0875,-.025 --tick 49 --frames 75 --step .0006 --rounds 7` 进行阻尼最小二乘搜索。后者从当前代码参数起步，记录每次扰动和试探更新的回放。短窗口筛选结果不得作为验收成绩。入选参数需写回 [landing.h](components/microduck_zero/landing.h) 并通过上述闭环复测。

## 同一份 C99 运动控制核心

- [zero.h](components/microduck_zero/zero.h) 定义固定大小的输入、输出、关节序和每台机器人的独立状态。[zero.c](components/microduck_zero/zero.c) 负责起步、步态、下蹲、姿态反馈、航向修正、受推时的平衡反馈、转弯与停车。没有动态内存、操作系统调用或仿真器依赖。
- `zero_step` 根据重置时选择的模式运行。稳走 `ZERO_WALK` 使用 `zero_default_gait`，冲刺 `ZERO_SPRINT` 使用 `zero_sprint_gait`。搜索与复测通过 `zero_step_gait` 在 `ZERO_WALK` 模式传入固定的 `zero_gait` 参数，转弯保留原参数。
- [policy.py](policy.py) 把同一源码编译为本地动态库，通过 ctypes 调用。源码或头文件发生变化后，新进程会重新编译。网页的「重新实验」会启动新进程。编译失败时会报告错误。原 Python 实现只保留在 [迁移对照测试](tests/python_reference.py) 中。初版蹭地步态也由 C99 回放。
- [sim.py](sim.py) 提供传感器数据、施加测试推力、推进物理并记录结果。只有明确开启 Alpha 对照时，[baseline.py](baseline.py) 才加载 ONNX 并生成对应的实验指令。

- [behavior.c](components/microduck_zero/behavior.c) 接收手柄速度和动作请求，控制坐立、起身、喙部、踢球、轮滑和翻滚。[voice.c](components/microduck_zero/voice.c) 为每台机器人生成定时短鸣。两者与步态核心一起编译，接口见[动作说明](CAPABILITIES.md#运行接口)。
- [benchmarks.py](benchmarks.py) 执行全身场景和测量。[reference.py](reference.py) 仅在启用官方对照时加载匹配的 ONNX。

### 在主机和 ESP32 上复用

在仓库根目录运行这些命令。独立 C 测试无需安装 Python。

```sh
make test-c
make esp32-object ESP_CC=xtensa-esp32-elf-gcc
```

本机已缓存的编译器也可通过 `ESP_CC=.cache/esp/xtensa-esp-elf/bin/xtensa-esp32-elf-gcc` 选用。第二条命令生成 `.cache/zero-esp32.o`、`.cache/behavior-esp32.o`、`.cache/voice-esp32.o` 和 `.cache/duckvoice-esp32.o`，需要安装或指定对应的 Espressif 工具链。

将 [components/microduck_zero](components/microduck_zero) 放入 ESP-IDF 工程的 `components/`，从调用方组件声明 `REQUIRES microduck_zero`。目录中的 [CMakeLists.txt](components/microduck_zero/CMakeLists.txt) 按 [ESP-IDF 组件规范](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/build-system.html) 注册源文件。独立 C 工程可直接编译 `zero.c`、`behavior.c`、`voice.c`，链接数学库并关闭浮点融合与 fast-math。

1. 平台层按头文件的 14 关节顺序提供站姿角度，单位为弧度。任务开始时调用 `zero_reset(&state, ZERO_WALK, home)`。每个机器人使用独立的 `zero_state`。
2. 每周期开始时填入关节角、机体角速度（rad/s）、机体坐标系内的单位重力方向、相对起点的平面位置（m）和航向（rad）。坐标轴为前、左、上。位置与朝向目前由仿真提供，实机需要平台层的位姿估计。
3. 调用 `zero_step(&state, &input, 20000, &output)`。第三个参数是即将推进的时间，单位为微秒。步态在 50 Hz 下调试。冲刺在终点前约 28 cm 开始缩步。直行到 2 m 或达到转弯减速角后进入停车阶段，约 2 秒后置 `output.finished`。站立和下蹲完成后持续保持姿势，由调用方结束任务。
4. 返回值为 0 时读取 `output.target`。错误时丢弃输出并交由平台层处理。平台负责传感器、总线、零点与方向标定、限位、失联保护和安全停机。当前输出包含为仿真舵机补偿的目标角，未经实机标定。

### 验证范围

- 主机上执行了独立 C99 程序、同输入逐帧对照和闭环仿真。迁移对照使用优化前的直行参数，覆盖 Zero 九项实验和初版步态，关节目标绝对误差容限为 1e-12 rad。新步态单独检查闭环速度、摆动、停车、抗扰和回放一致性。
- 用 Espressif Xtensa GCC 14.2.0 为经典 ESP32 编译了 32 位目标文件。保留 double 精度以匹配主机基准。尚未链接完整 ESP-IDF 固件、上板测量 20 ms 周期内的耗时或驱动真机。

## 这轮实验

本机使用 MuJoCo 3.4.0、5 ms 物理步长、20 ms 控制周期。所有实验从模型的 STAND 关键帧开始。表中的时间从仿真开始计，包含 1 秒起步前站立。走到目标后还观察约 2 秒，检查能否停稳。

| 平地直行 | 到达 2 m | 横向位置标准差 | 朝向峰值 | 侧倾峰值 | 停车朝向峰值 | 最大侧偏 | 单脚支撑 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 优化前的 Zero | 29.64 s | 11.62 mm | 30.95° | 6.47° | 8.68° | 4.12 cm | 91.6% |
| Zero 稳走 第 52 轮 | 16.86 s | 6.62 mm | 4.80° | 2.84° | 3.88° | 1.53 cm | 92.1% |
| Zero 冲刺 第 203 轮 | 7.04 s | 4.96 mm | 16.12° | 5.08° | 11.29° | 1.29 cm | 89.7% |
| Zero 冲刺 第 251 轮（当前） | 6.94 s | 4.45 mm | 16.12° | 4.62° | 8.78° | 1.18 cm | 90.2% |
| 平地最快 第 178 轮 | 6.78 s | 31.29 mm | 14.75° | 4.91° | 15.60° | 9.00 cm | 86.0% |
| Alpha walking | 16.82 s | 10.82 mm | 5.82° | 3.60° | 3.61° | 3.71 cm | 93.2% |

<a id="sprint"></a>

### 冲刺

第 53 至 116 轮逐步提高步频和步幅，加入每个周期两次的双腿协同蹬伸。第 117 至 177 轮调整减速区的步幅和落脚点，使机器人过线后能停稳。[第 178 轮](http://127.0.0.1:8765/#round-178)保留平地计时纪录。第 179 至 204 轮加入轻推筛选，选出第 203 轮作为本次对照。

第 205 至 253 轮针对受推后的前倾和持续偏航调整控制器。当前采用[第 251 轮](http://127.0.0.1:8765/#round-251)。接近终点时逐渐减小抬腿和蹬伸幅度，加强髋、踝的俯仰反馈。滤波后的航向误差超过约 8.25° 时调整转向反馈。控制器不读取测试方向或施力时刻。

以躯干首次通过 0.5 m 和 1.5 m 标线的时间差计算中段均速，采样间线性插值。两版冲刺均为 0.416 m/s，稳走为 0.135 m/s，Alpha 为 0.132 m/s。按网页 50 Hz 采样，第 251 轮有 3.8% 的步态帧双脚离地。按 5 ms 物理步长检查地面接触，记录到 34 次独立腾空。

每组从静止单独起跑。每个时间段取 14 个施力起点，间隔 20 ms，分别沿世界坐标系前后左右向躯干施加 0.5 N 推力，持续 0.1 秒。沿用直行及停稳标准。网页和自动回归测试覆盖第一行，另三个时段也用于筛选参数。

| 施力起点 | 第 203 轮通过数 | 第 251 轮通过数 |
| --- | ---: | ---: |
| 3.60 至 3.86 s（固定测试） | 42/56 | 56/56 |
| 3.20 至 3.46 s | 34/56 | 40/56 |
| 4.00 至 4.26 s | 35/56 | 43/56 |
| 4.40 至 4.66 s | 37/56 | 50/56 |

第 251 轮在固定测试中最晚 7.04 秒到达，最大侧偏 8.59 cm。停车时朝向偏差峰值仍达 35.0°，直行通过标准未限制朝向。额外三个时段合计通过 133/168，仍有 35 次摔倒。

### 稳走

「优化前」对应原有的 2.4 Hz 交替步态。第 1 至 14 轮调整航向和侧倾反馈，第 15 至 30 轮先建立交替支撑再迈步，第 31 至 48 轮调整步频、步幅。这些轮次先用 6 秒短试验筛选，完整复测中有 9 轮摔倒。第 48 轮平地只用 13.60 秒，但 16 组轻推只通过 12 组。第 49 轮兼顾抗扰与速度，最后 3 轮优化减速与停稳。第 52 轮使用 2.9627 Hz 步态，换脚 89 次，最终位置 2.026 m。

横向位置标准差、朝向和侧倾的绝对峰值、单脚支撑比例都取第 1.6 秒后至首次到达 2 米前的数据。停车朝向峰值从到达起算，最大侧偏覆盖全程。单脚支撑要求恰好一只脚接触地面，忽略双脚同时着地或离地的帧后，支撑侧变化记为换脚。网页另保留了初版双脚蹭地的反例。换脚指标仍不能排除支撑脚滑移。

Zero 在这轮站立了 60 秒，下蹲约 12.9 mm 后起立，左转 91.7°，右转 90.2°。稳走与 Alpha 的四个网页轻推任务在第 8 秒向躯干施加 0.5 N 水平力，持续 0.1 秒，方向为世界坐标系前后左右。稳走回归测试从 8.00 到 8.32 秒每隔 20 ms 取一个施力起点，68 个组合均到达两米并停稳。受推试验中，行走和停车阶段最大的朝向偏差分别为 16.8°、14.5°。

### 如何判读

- 具体条件见 `experiments.py`。倾角超过 0.8 rad 或躯干低于 7 cm 时提前结束。停稳要求末帧倾角低于 0.1 rad，最后 0.4 秒躯干速度低于 5 cm/s。
- 直行要求最终位置在 1.98 至 2.10 m 内，最大侧偏小于 10 cm，单脚支撑超过一半，换脚至少 12 次。转弯允许 15° 角度误差和 8 cm 位移，同时要求交替迈步。
- 选用 Pollen Robotics 的 Alpha walking 和 stand 权重进行本地对照。步行请求 0.3 m/s，原地转向请求 ±1.5 rad/s。两个控制器有不同的转弯减速提前量。Alpha stand 只请求降低 5 mm，故不计入 10 mm 下蹲考核。结果受此处的指令、转向修正和仿真设置影响。
- 这些是固定地面、固定初始条件的仿真结果。尚未验证传感器噪声、摩擦变化或真实硬件。

## 模型来源

XML 和 STL 取自 [Pollen Robotics microduck_rl 的固定版本](https://github.com/pollen-robotics/microduck_rl/tree/1e79c29c97d8b38aee9eefde77a545860ba7658e/src/mjlab_microduck/robot/microduck)，原许可见 [model/LICENSE](model/LICENSE)。仿真加载时跳过纯外观几何体，网页另行载入它们。可选权重来自 [Pollen Robotics microduck-policies](https://huggingface.co/pollen-robotics/microduck-policies)。下载时检查 SHA-256，网格和权重留在本机缓存。额外的全身碰撞、被动轮组和球体 XML 来自同一固定版本。
