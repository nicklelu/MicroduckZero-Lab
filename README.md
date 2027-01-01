# Microduck Zero Lab

[Install on a duck](runtime/README.md) · [Owner’s guide](OWNERS.md) · [中文快速开始](#中文快速开始) · [Experiment manual](GUIDE.md) · [Contributing](CONTRIBUTING.md)

Make a simulated Microduck run, hop and recover from a fall. Give it an English phrase to say in four moods or hear it sing in “qua” syllables. The browser lab lets you slow down a landing, compare controllers and inspect each recorded attempt. The motion controller and voice synthesizer run in portable C99 without neural networks.

**Already own a Microduck?** [Start with running and actions](runtime/README.md). The [ARM64 preview](https://github.com/nicklelu/MicroduckZero-Lab/releases/tag/runtime-v0.1.0-preview.2) lists the duck’s configured skills, requests one timed action and checks for the usual idle gait afterwards. Stock mode needs no developer board or signing key. Running requires a compatible installed skill. The same client sings four songs and speaks English in four moods.

Stock mode keeps Pollen’s controller in charge. Zero’s own C99 sprint and routines still need the [separate developer integration](runtime/INTEGRATION.md) for hardware. Physical trials are pending. The browser lab below runs entirely on your computer.

## See your first hop

1. [Download the source ZIP](https://github.com/nicklelu/MicroduckZero-Lab/archive/refs/heads/main.zip), extract it, and open a terminal in the folder containing `start.py`. On GitHub use **Code → Download ZIP**.
2. With Python 3.10 or newer and `curl` installed, run the command below. The first launch downloads the robot meshes and Three.js, checks their hashes and caches them locally. Replay needs no MuJoCo installation, API key, GPU compute or robot.
3. The browser opens **Happy Hop** and plays two jumps. Drag the duck to rotate the camera. Choose **Side**, set **0.5×**, then press play to watch the landing again. If the browser stays closed, open [the hop directly](http://127.0.0.1:8765/?lab&lang=en#demo-zero-happyHop-0).

```sh
python3 start.py
```

Keep the terminal open. Press Ctrl+C there to stop. For a busy port, use `python3 start.py --port 8768` and follow the printed link. Use a WebGL 2 browser. See [setup and troubleshooting](OWNERS.md) for macOS, Linux and Windows.

| What to try next | What to look for |
| --- | --- |
| [Watch the sprint](http://127.0.0.1:8765/?gait&lang=en) | Compare **Zero sprint**, **Zero walk** and **Official Alpha**. Watch the braking phase after the duck crosses 2 m. |
| [See a recovery](http://127.0.0.1:8765/?lab&lang=en#demo-zero-back-0) | Pick a starting tilt, switch controllers and compare all three attempts. |
| [Hear four moods](http://127.0.0.1:8765/?voice&compare&lang=en) | Play “One more time!” with different emotions. **Custom** speech needs a local C compiler. |
| [Play a song](http://127.0.0.1:8765/?voice&songs&lang=en) | Choose **Duck in Orbit** or one of three classics. Use **Save WAV** to keep a copy. |
| [Check a result](http://127.0.0.1:8765/?history&lang=en) | Open a batch to inspect the conditions, measurements and saved replay. |

## Make the simulated duck respond

For a live simulation, stop the recorded demo with Ctrl+C. On macOS or Linux, install Python 3.12, a C compiler, Make, curl and Node.js with npm. Run these commands from the project folder. The first four commands are a one-time setup.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts
.venv/bin/python fetch_assets.py --viewer --behaviors
.venv/bin/python watch.py --behaviors
```

Open [Motion replays](http://127.0.0.1:8765/?lab&lang=en). Wait for the first simulation to load. Choose **Record gamepad · 2.5 s**, hold **W** for one second and release it. The viewer plays back the simulated response. See [keyboard and gamepad controls](OWNERS.md#drive-with-a-keyboard-or-gamepad).

## How it works

- [C99 controller](components/microduck_zero/zero.h) and [behaviors](components/microduck_zero/behavior.h) produce joint targets at 50 Hz from sensor and pose inputs. The [host adapter](policy.py) calls that same code in CPU MuJoCo.
- [DuckVoice Zero](components/microduck_zero/duckvoice.h) generates 24 kHz mono PCM with rules, an English pronunciation dictionary and a formant synthesizer. The public songbook includes three historical melodies and **Duck in Orbit**.
- [Motion experiments](CAPABILITIES.md) compare seven capability families. Optional ONNX models serve only as comparison baselines. The replay demo includes their recorded results and needs no model weights.

<a id="冲刺"></a>

In the recorded flat-ground simulation on Apple silicon, sprint round 251 reached 2 m in **6.94 s** including a one-second start delay. It passed **56/56** pushes in the primary time window and **133/168** across three additional windows. All four were used during tuning. See [conditions, failures and trade-offs](GUIDE.md#冲刺). These measurements do not establish hardware performance.

**Replaying and rerunning give different kinds of evidence.** The player reads the same saved poses on every computer. A new simulation can diverge across platforms. The [first Ubuntu x86-64 run](https://github.com/nicklelu/MicroduckZero-Lab/actions/runs/53128864971) reached 2 m in 6.96 s and passed 54/56 sprint pushes. Two walking pushes also failed, and peak walking yaw was 9.17° against a 6° target. Both platforms used MuJoCo 3.4.0. See [how to reproduce the comparison](CONTRIBUTING.md#platforms-and-performance).

<a id="训练档案"></a>

## Reproduce and contribute

Run `make test-c` for the standalone controller and voice tests. After installing the development dependencies above, run `make check PYTHON=.venv/bin/python`. See [the experiment ledger](GUIDE.md#训练档案), [tuning notes](TUNING.md), [contribution guide](CONTRIBUTING.md) and [security policy](SECURITY.md). Sealed batches are append-only. The source download includes 46 sealed batches for the demo. Each new simulation is saved separately. Some historical tuning notes describe trials outside this public collection.

## 中文快速开始

实机用户可查看 [跑步与动作、恢复控制、唱歌与语音](runtime/README.md)，下载 [ARM64 预览版和校验文件](https://github.com/nicklelu/MicroduckZero-Lab/releases/tag/runtime-v0.1.0-preview.2)。原厂模式下先运行 `~/microduck-zero stock list` 查看已配置的技能。调用已有技能无需开发板或签名密钥，官方控制器始终接管，动作结束后客户端会检查是否回到静止步态。跑步需要另有适配的已安装技能。Zero 自研 C99 冲刺仍需签名开发版。尚未完成实机验证。

解压项目，在包含 `start.py` 的目录运行 `python3 start.py --lang zh`。首次启动会联网下载模型网格和网页依赖，浏览器打开「开心跳跃」。也可以切到「步态实验」比较冲刺与稳走，或在「语音试听」听四种情绪。终端按 Ctrl+C 关闭。整个过程在电脑上完成，不会连接、刷写或控制实体小鸭。

[中文实验手册](GUIDE.md) · [七类动作对照](CAPABILITIES.md) · [训练档案](GUIDE.md#训练档案)

## License

Original project code is licensed under [Apache-2.0](LICENSE). See [NOTICE](NOTICE) and [third-party materials](THIRD_PARTY.md) for the simulator model, separate hardware terms, dependencies and audio sources. Microduck Zero is an independent project and is not endorsed by Pollen Robotics.
