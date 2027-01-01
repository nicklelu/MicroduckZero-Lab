# I have a Microduck. Where do I start?

To try installed running and action skills on your own duck, start with the [Runtime installation guide](runtime/README.md). For a first look at the movements, leave the duck switched off and use the browser lab. The lab runs on your computer and sends no commands to the robot.

| I want to… | Start here |
| --- | --- |
| Try installed motions, check handback or play songs and speech | [Install and remove the ARM64 preview](runtime/README.md) |
| Try a movement before working with hardware | [Play the recorded demo](#play-the-recorded-demo) |
| Try my own steering input | [Drive with a keyboard or gamepad](#drive-with-a-keyboard-or-gamepad) |
| Hear or save a duck voice | [Speak and sing](#speak-and-sing) |
| Pair a pad or operate my physical robot | [Official owner instructions](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md) |
| Integrate a controller into a robot | [What is missing on hardware](#what-is-missing-on-hardware) |

## Play the recorded demo

1. [Download the ZIP](https://github.com/nicklelu/MicroduckZero-Lab/archive/refs/heads/main.zip) and extract it. Find `start.py` in the extracted folder. Keep the entire folder together, including `lab/`, `model/` and `training_history/`.
2. Open a terminal in that folder. On macOS, type `cd` followed by a space, drag the folder into Terminal and press Return. On Linux, use **Open in Terminal**. On Windows, open the folder in Explorer, type `powershell` in its address bar and press Enter.
3. Run `python3 --version` (Windows: `py -3 --version`) and `curl --version` (Windows: `curl.exe --version`). If needed, [install Python 3.10 or newer](https://www.python.org/downloads/) and [curl](https://curl.se/download.html) first. The recorded demo uses Python’s standard library. The full simulator instructions below target macOS and Linux.
4. Run **`python3 start.py`** or **`py -3 start.py`**. The first run downloads meshes from Pollen Robotics and the locked Three.js package from npm. Later runs use local copies. No cloud account, Python packages or gamepad are needed.
5. A browser should show **Happy Hop** and a green **Recorded simulation** banner. The five-second clip starts automatically. Look for two jumps. Drag to rotate, scroll to zoom or scrub the timeline. Choose **Side** and **0.5×**, then press play to see both feet leave the floor.
6. Keep the terminal open. To finish, press Ctrl+C in the terminal. Run the same command to return. For Chinese, use `python3 start.py --lang zh`.

### Read your first result

Keep **No push** and **Run 1** selected. Under **Matched versions**, click **Previous** and **Enhanced** in turn. Both show two jumps and three successful runs. The enhanced duck rises **14.4 mm** compared with **10.4 mm** previously. Its peak tilt also increases from **16.17° to 17.00°**. This is how to spot a trade-off even when both versions pass. Change **Run 1** to **Run 2** or **Run 3** to inspect the individual attempts.

### Three things worth trying

The videos open online. For the interactive comparisons, use the lab you started above.

- Watch [Mad Spin](https://nicklelu.github.io/MicroduckZero-Lab/#madSpin) or [Polite Bow](https://nicklelu.github.io/MicroduckZero-Lab/#bow). In **Motion replays → Routines**, compare **Enhanced** and **Previous** to see how the motion changed. Earlier trials include failed attempts.
- Watch [the two-metre sprint](https://nicklelu.github.io/MicroduckZero-Lab/#sprint). In **Gait**, compare the controllers at the same playback speed. Slowing a recording leaves the measured time unchanged. Look at lateral drift and stopping as well as arrival time.
- Watch [a recovery from the back](https://nicklelu.github.io/MicroduckZero-Lab/#back). In **Motion replays**, pick one starting position and switch between the three runs. A group passes only when all three pass. Zero must stand on its first attempt. Official comparisons use reference policies in local simulations.

Switching views never starts training. To change the input, start a live session below. A fresh simulation may produce different results on your computer. See the [known Linux differences](README.md#how-it-works).

## Drive with a keyboard or gamepad

Stop the recorded demo with Ctrl+C. Follow the [live setup instructions](README.md#make-the-simulated-duck-respond) once on macOS or Linux. On later visits, start the live lab from the project folder.

```sh
.venv/bin/python -m lab.watch --behaviors
```

1. Open the URL printed by `lab.watch` and select **Motion replays**. The initial benchmarks take time. Wait for results and a loaded duck.
2. Connect a gamepad to the computer or use the keyboard. Keep the browser tab focused. Choose **Record gamepad · 2.5 s**. Hold W for about a second, release and wait.
3. Use W/S for forward and backward, A/D for sideways travel, Q/E for turning. A pad uses the left stick for travel and right stick for turning. The browser records **2.5 seconds**, then runs a simulation and shows a replay. The commands never reach your physical robot.
4. To compare the optional downloaded policies, follow [the separate Alpha setup](GUIDE.md#simulation-setup). Use `--rerun` to request a new batch if a complete local run already exists. New experiments create new archives.

## Speak and sing

[Hear four moods](https://nicklelu.github.io/MicroduckZero-Lab/#voice) or [play Duck in Orbit](https://nicklelu.github.io/MicroduckZero-Lab/#orbit) online. In **Voice & songs**, choose any WAV recording and select **Save WAV** to keep a copy.

In the local lab, open **Voice → Emotions** for samples or **Voice → Songs** for music. To hear your own line, install a C compiler named `cc`, choose **Custom**, type a short English phrase such as “Hello, little duck!” and change the mood or accent. The browser can retain your listening history locally.

## What is missing on hardware

With owner SSH and local robotd access, the [stock client](runtime/README.md) can request installed timed skills. Running requires a compatible skill. The client checks for the return to idle without replacing your gait. Zero’s own native controllers need a [developer integration](runtime/INTEGRATION.md) inside Pollen’s robotd. The preview provides the source and an opt-in handoff mechanism. It comes without a signed daemon image, and no motion has been tested on a physical duck. Use [Pollen’s gamepad guide](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/pair-a-gamepad.md) for stock driving.

Real deployment still needs verified calibration, odometry, timing, hardware limits and independent stopping. Keep simulation targets off the servo bus. The [ESP-IDF component](components/microduck_zero/CMakeLists.txt) is a library. This Linux ARM64 download cannot run on an ESP32.

## Troubleshooting

| Symptom | Try this |
| --- | --- |
| Cannot find start.py | Open the extracted project folder, not the ZIP or its parent. |
| Address already in use | Run `python3 start.py --port 8768` and use the URL printed by that process. |
| Browser didn’t open | Copy the complete printed link into a browser on the same computer. |
| Blank 3D view | Use a WebGL 2 browser and check that the initial downloads finished. Run the command again to verify the cached meshes. |
| A download or checksum fails | Check connectivity to GitHub and npm. Keep verification enabled. For a repeatable failure, report the filename and error. |
| No driving or rerun button | You are viewing a recorded session. Follow the live simulation steps above. |
| Duck stands still during a drive | Click **Record gamepad** first, then press W while recording. Keep the tab in front. For a pad, press a button once so the browser detects it. |
| Speech generation fails | Try a recorded sample, then check `cc --version`. Custom speech needs a compiler. |
| Archive integrity error | Keep the files unchanged. Extract a fresh copy in a separate folder and report the batch ID. |

If you need help, include your OS, Python version, browser, which mode you used and what you expected. Remove personal paths and credentials first.
