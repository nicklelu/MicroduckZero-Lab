# Microduck Zero experiment manual

[Quick start](#quick-start) · [Simulation setup](#simulation-setup) · [Capabilities](CAPABILITIES.md) · [Experiment ledger](#experiment-ledger) · [Gait results](#gait-results) · [Tuning notes](TUNING.md)

Microduck Zero uses C99 for control and Python with CPU MuJoCo for simulation, optimization and testing. At 50 Hz, Zero reads orientation, angular velocity and joint positions. Periodic functions coordinate the legs, and feedback at the hips and ankles keeps the duck balanced. Navigation and braking use heading and global position from the simulator. The optional Alpha baseline loads its own ONNX model.

## Quick start

**Watch without installing anything.** Open the [2 m Zero vs. Alpha comparison](https://nicklelu.github.io/MicroduckZero-Lab/#race) or the [motion, voice and song highlights](https://nicklelu.github.io/MicroduckZero-Lab/#highlights). Jump directly to [Running](https://nicklelu.github.io/MicroduckZero-Lab/#running), [Happy Hop](https://nicklelu.github.io/MicroduckZero-Lab/#happyHop), [four moods](https://nicklelu.github.io/MicroduckZero-Lab/#voice) or [Duck in Orbit](https://nicklelu.github.io/MicroduckZero-Lab/#orbit).

**Explore a replay.** [Download and extract the project](README.md#see-your-first-hop). Run `python3 start.py --lang en` from the folder containing `start.py`. The first launch downloads the meshes and web dependencies, then opens Happy Hop. Select **Gait** to compare walking and sprinting, or **Voice** to hear four moods. Press Ctrl+C in the terminal to stop. This runs locally without connecting to, flashing or controlling a physical duck.

**Use a physical duck.** Read [what works on hardware](OWNERS.md) and the [installation and controller guide](runtime/README.md). Download the [ARM64 preview and checksums](https://github.com/nicklelu/MicroduckZero-Lab/releases/tag/runtime-v0.1.0-preview.2). On stock firmware, run `~/microduck-zero stock list` after installation. Pollen’s controller stays in charge and the client checks for the idle gait after each action. Installed skills need no developer board or signing key. Running requires a compatible installed skill. Zero’s own C99 sprint requires a signed development build. Hardware trials are pending.

## Explore an experiment

**Local lab links** in this manual use the default port `8765`. Start the lab on the same computer before opening them. To explore without a server, [watch the recordings](https://nicklelu.github.io/MicroduckZero-Lab/#highlights) or [read the gait results](#gait-results).

For new simulations, complete [simulation setup](#simulation-setup) first. If the optional comparison models and full-body assets are already installed, run the following command.

```sh
.venv/bin/python -m lab.watch --alpha --behaviors
```

Open the [local lab](http://127.0.0.1:8765/?lang=en). The server listens only on the local machine. Press Ctrl+C to stop it. If complete results exist, the lab reads them at startup. **Run again** or `--rerun` starts a separate batch with the controller currently on disk.

Use the language switch in the upper right to change all five views without interrupting motion or audio. The browser remembers your selection. On the machine running the lab, open an [English](http://127.0.0.1:8765/?lang=en) or [Chinese](http://127.0.0.1:8765/?lang=zh) link, such as [Happy Hop in English](http://127.0.0.1:8765/?lab&lang=en#demo-zero-happyHop-0). Archived notes, search hypotheses, exports and user input retain their original wording.

### Compare controllers and actions

- [Capabilities](http://127.0.0.1:8765/?lang=en) shows seven families, the scope of each controller, both measurements, the difference and the verdict. Expand a family and choose the same starting pose or push for both sides to compare scores, tilt, passes and replays. Small screens use two columns.
- [History](http://127.0.0.1:8765/?history&lang=en) groups earlier results, read-only replays, individual records and contemporaneous notes by batch. Filter by experiment type or inspect the parameters and review for each round.
- [Motion replays](http://127.0.0.1:8765/?lab&lang=en) covers 24 actions and four synchronized chirp channels. In new batches each controller resets independently for three attempts per condition. **All three must pass.** Select an attempt beside the condition, then switch controllers to compare that attempt. Older batches retain their single trials.
- **Record gamepad** captures 2.5 seconds of stick or keyboard input before simulating it locally. Use WASD to move and Q/E to turn. This preview does not count toward training or official comparisons.
- [Routines](http://127.0.0.1:8765/?lab&lang=en#routines) shows Flamingo Cycle, Happy Hop, Mad Spin, Moonwalk, Polite Bow and Running. Select a condition and attempt, then switch between **Enhanced** and **Previous** to compare range and duration. Slow down any attempt. Each card uses actual recorded poses. These six original Zero routines have separate scores.

The [capability report](CAPABILITIES.md) explains sources, model versions, simulation assumptions and acceptance criteria. “Official” in the lab means the downloaded weights ran in the same local scene. The simulation does not reproduce the BAM motors or the full delay model. Comparisons such as low-speed VelStand and Roller still need validation.

### Inspect a gait

1. [Gait](http://127.0.0.1:8765/?gait&lang=en) opens on Zero sprint. In [Tuning rounds](http://127.0.0.1:8765/?lang=en#round-251), choose a round or compare the baseline, walk, sprint and fastest trial. Each round includes the full straight-line run for one selected parameter set, including falls. Use **Front** for lateral motion. **Braking** starts 0.4 seconds before arrival at half speed.
2. Under **Zero sprint**, select **View all trials** and pick a push direction and onset. **Same onset** switches between versions. With a backward push at 3.72 s, [round 203](http://127.0.0.1:8765/?lang=en#push-203-back-6) fell at 5.36 s. [Round 251](http://127.0.0.1:8765/?lang=en#push-251-back-6) reached 2 m at 7.02 s and stopped stably.
3. Change tasks in the results list or the top menu on narrow screens. Each replay becomes available as soon as its trial finishes, while the others continue. Drag the model to orbit, scroll to zoom and drag the timeline to pause and seek. **Before push** starts 0.5 s before the force at 0.25× speed.
4. The 3D player reads each rigid-body pose exported by MuJoCo. Switch the chart between body heading and roll, or foot reference heights. Foot contact comes from the sole collision meshes touching the ground, independently of the height plot.

Selected parameter sets are appended in order to [gait_rounds.json](gait_rounds.json). With no active batch, run `.venv/bin/python -m lab.rounds --force --pushes` to rebuild all replays. The rebuild saves new results and retains the original searches.

## DuckVoice Zero

Open [Voice](http://127.0.0.1:8765/?voice&lang=en), type up to 120 English characters and choose **Excited**, **Curious**, **Sad** or **Sleepy**. Press **Speak**, Command+Enter or Ctrl+Enter. The Light, Standard and Strong accent presets correspond to 0%, 65% and 100%. The slider accepts intermediate values.

- **Play all moods** holds the sentence, version and accent fixed. **Play each version** holds the sentence, mood and accent fixed and synthesizes with each C99 version from V13 through V16. The page flags words pronounced by spelling rules. V16 contains 397 dictionary entries. Proper names, abbreviations and irregular words may sound wrong. Digits are read individually. Some long mixed letter and digit strings exceed V13–V15 capacity. Try V16 if prompted.
- Changing views in the same tab preserves the custom draft, version, accent and mood. **Listening history** saves text, settings and WAVs in this browser’s IndexedDB. Select a recording to play the original or **Use settings** to edit it. Changing browsers or ports or clearing site data can make these entries unavailable. Save important WAVs separately. Personal text stays out of the project archive.
- [Versions](http://127.0.0.1:8765/?voice&versions&lang=en) defaults to V12 and the latest sealed version. V1–V12 support only “One more time!” Every version retains its hand-timed phrasing. **Play both** plays the original A and B WAVs for the same mood and accent. From V13 onward, each batch in [History](http://127.0.0.1:8765/?history&lang=en) also includes “Hello, little duck!” in four moods with the standard accent.
- [Emotions](http://127.0.0.1:8765/?voice&compare&lang=en) and [Blind test](http://127.0.0.1:8765/?voice&blind&lang=en) also work by opening [index.html](web/duckvoice/index.html) locally. When the browser blocks local file reads, a progress line replaces the waveform. Custom synthesis and version comparisons require the local server.

### Speech synthesis

[duckvoice.c](components/microduck_zero/duckvoice.c) and [english.h](components/microduck_zero/english.h) derive phonemes, stress and timing from rules and a dictionary. The synthesizer models glottal airflow, breathing, formants and reed vibration. Neighboring phonemes influence word transitions and consonant releases. Pure C99 produces the audio without neural networks, recorded voices or duck calls, system speech or cloud services.

Python handles local requests, verifies the archived source manifest and compiles the [C99 exporter](examples/duckvoice_demo.c) on demand. It takes text on standard input, writes WAV on standard output and reports starting offsets for guessed words on standard error.

```sh
make .cache/duckvoice_demo
printf '%s' "Hello, how are you?" | .cache/duckvoice_demo --speak curious 65 > .cache/hello.wav
```

For embedded use, compile `duckvoice.c` and link `libm`. Following [duckvoice.h](components/microduck_zero/duckvoice.h), create `static duckvoice_text s` and call `duckvoice_text_start(&s, "Hello!", DUCKVOICE_CURIOUS, .65f)`. On success (0), call `duckvoice_text_render(&s, pcm, 240)` repeatedly. Submit only the returned number of samples. A return of 0 means finished. For the fixed phrase use `duckvoice_start` and `duckvoice_render`.

Output is signed 16-bit mono PCM at 24 kHz. A 240-sample block lasts 10 ms. The core allocates no heap memory. With the local Xtensa ESP32 toolchain, V16 used 7560 bytes for English state and 3544 bytes for fixed-phrase state, excluding the output buffer and stack. Board timing, speaker output and beak synchronization remain untested.

After changing the timbre, run `make duckvoice-demo` to export the 12 fixed-phrase samples and their compilation. Run `.venv/bin/python -m lab.check_duckvoice "Version name" "Hypothesis for this round"` to generate four English comparison samples and seal a new batch. Validation checks silence, clipping, duplicate audio and agreement with the compilation. After reviewing the source, add the batch ID and SHA-256 of its `start.json` to `ENGINES` in [duckvoice_host.py](lab/duckvoice_host.py), newest first. Restart the lab to enable generation. Archiving a batch alone never executes its code.

### Singing in “qua”

In [Voice → Songs](http://127.0.0.1:8765/?voice&songs&lang=en), select a song, play the list or download a WAV. The public collection contains Q1 and Q2. Other songs and trials mentioned in the tuning notes remain in the original archive.

#### Classics and originals

The three historical tunes use the following public-domain editions. The project uses no recordings or modern arrangements.

- **Twinkle, Twinkle, Little Star** simplifies the melody of Mozart’s [K.265/300e theme](https://imslp.org/wiki/12_Variations_on_%27Ah%2C_vous_dirai-je_maman%27%2C_K.265/300e_%28Mozart%2C_Wolfgang_Amadeus%29). Breitkopf & Härtel, 1878, plate W.A.M. 265, IMSLP #24784.
- **Ode to Joy** uses the first eight bars of the finale theme from Beethoven’s [Symphony No. 9, Op. 125](https://imslp.org/wiki/Symphony_No.9%2C_Op.125_%28Beethoven%2C_Ludwig_van%29), in D major. Breitkopf & Härtel, circa 1864, plate B.9, IMSLP #516486.
- **Brahms’ Lullaby** uses the vocal line from [Op. 49 No. 4](https://imslp.org/wiki/5_Lieder%2C_Op.49_%28Brahms%2C_Johannes%29), transposed to C major with ties consolidated and grace notes omitted. Breitkopf & Härtel, 1926–27, volume 24, plate J.B.148, IMSLP #81910.
- **Duck in Orbit** is an original short piece in 6/8.

#### Generate and archive songs

Create `static duckvoice_song s`. Call `duckvoice_song_start(&s, DUCKVOICE_ORBIT)` and, on success, call `duckvoice_song_render(&s, pcm, 240)` until it returns 0. Each return value is the number of samples written. Call start again to replay or change songs. The Q6 ESP32-S3 cross-build used 3584 bytes per state plus output buffer and stack. Speaker playback on the device remains unverified.

Use `--list-songs` for IDs and substitute an ID for `orbit`. The JSON on standard error includes tempo in quarter notes per minute, sample rate, each note’s starting sample and MIDI pitch. Pitch 0 marks a rest. `sectionB` is the start sample for section B, or 0 for a single section. When changing parameters or scores, use the final command from the first round onward to archive the full set and timelines. Give each round a fresh version name and its actual hypothesis. The lab reads playlists from complete sealed batches.

```sh
make .cache/duckvoice_demo
.cache/duckvoice_demo --list-songs
.cache/duckvoice_demo --song orbit > .cache/orbit.wav 2> .cache/orbit.json
.venv/bin/python -m lab.check_duckvoice --songs "DuckVoice Zero · Version name" "Hypothesis for this round"
```

## Experiment ledger

[history_store.py](lab/history_store.py) writes each batch from `lab.experiments`, `lab.benchmarks` and `lab.rounds` to [training_history/](training_history/). For each trial it saves the replay before appending a log entry. It seals the results at the end of the batch. Rerunning a trial, rebuilding a cache or clearing a display copy leaves the originals intact. Identical data share one compressed object keyed by SHA-256. History offers no delete action.

| Location | Contents |
| --- | --- |
| `batches/<batch-id>/start.json` | Source, time, version, options and a file index for controllers, tests, scenes, parameters and notes |
| `trials.jsonl` | One entry per trial with measurements, replay references and timestamps |
| `end.json` | Results, errors and log checksums |
| `receipts/` | Independent checks of batch completeness |
| `objects/` | Compressed, recoverable contents |
| `runs/` | Working copy for the current display |

The original migration preserved 335 tuning files in `materials-*.zip`. Those bundles belong to the original archive. The public checkout includes a selection of sealed batches. On the first launch or before a retest, the importer picks up legacy results. Their import time, notes and source reflect the migration date. Missing historical candidates or trajectories cannot be recovered. A forced stop leaves the written records in place and verification reports the unsealed batch.

Run `.venv/bin/python -m lab.history_store verify` to check sealed batches, logs, trajectory lengths and digests. Preserve the originals if verification fails. After `from lab import history_store`, read the exact bytes of a file with `history_store.read_object(history_store.STORE, digest)`. Commit and push the full `training_history/` for your project with the code and back it up on another device. Local checks cannot protect against disk failure or removal of the entire directory. Never prune the archive, reorder old rounds or leave the only copy in a cache.

In the [supine search example](http://127.0.0.1:8765/?lab&search&lang=en&at=20261231T000843099775Z-c39e8d8820ea), select a round, candidate and starting angle to inspect parameters, cost and failed replays. From B8 onward, every candidate retains all trajectories actually run. Early rejection can leave a partial set. A short, single-pass screen does not qualify as three-repeat acceptance. Compact replays save torso pose, joint angles and contacts at 50 Hz and reconstruct the rigid bodies from the skeleton saved with the batch.

### Record a new search

Use the following interface in the main process. Supply the seed, hypothesis, ranges, criteria and version through `options`. Log each candidate as soon as it finishes, including failures and rejections. Use serializable Python scalars and `None` for missing data. Each invocation gets a new batch ID even if the script and title are unchanged.

```python
from lab.history_store import search

with search(title, script=__file__, options={"seed": seed, "hypothesis": hypothesis,
                                           "ranges": ranges, "cases": cases}) as ledger:
    for generation, candidate, params, metrics, reason in results:
        ledger.append(f"{generation}-{candidate}", {
            "params": params, "metrics": metrics, "reason": reason,
        })
```

## Simulation setup

Run these commands from the project root. The [lab package](lab/) contains the simulation scripts and both dependency lists. For a fresh checkout, install a C99 compiler (`cc` by default, configurable with `CC`), Python 3.12, curl and npm. The viewer uses a local Three.js installation. Enable WebGL 2 in your browser.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r lab/requirements.txt
.venv/bin/python -m lab.fetch_assets --viewer
npm ci --ignore-scripts
.venv/bin/python -m lab.watch
```

This minimal launch runs the gait experiments. To compare all seven families with the official models, stop the running server and use the following commands. For Zero-only full-body tests, skip the optional Alpha dependencies and remove `--alpha` from both commands while keeping `--behaviors`.

```sh
.venv/bin/python -m pip install -r lab/requirements-alpha.txt
.venv/bin/python -m lab.fetch_assets --viewer --alpha --behaviors
.venv/bin/python -m lab.watch --alpha --behaviors
```

For headless Zero gait simulation and regression tests, install the base Python dependencies and run the commands below. With no flags, the asset fetcher downloads only four collision meshes, skipping visual meshes and ONNX.

```sh
.venv/bin/python -m lab.fetch_assets
.venv/bin/python -m lab.experiments
.venv/bin/python -m unittest -v
```

With all assets installed, retest full-body motion and check the viewer’s scoring. Official comparisons also seal the eight extra recovery angles and twelve intermediate supine angles separately. The lab links and reports each batch by ID.

```sh
.venv/bin/python -m lab.benchmarks --alpha
node --test tests/*.test.js
```

### Retest the six routines

The following commands seal the [six routines](CAPABILITIES.md#six-routines) in three batches. The main test has 17 groups. Pushing 200 ms earlier gives 10 groups, and pushing 100 ms earlier gives another 10. Each group starts from a reset three times. Any failure produces a nonzero exit code.

```sh
.venv/bin/python -m lab.check_routines 'Main' 'Verify all six routines and braking with fixed parameters' --verify
.venv/bin/python -m lab.check_routines 'Early push' 'Move the push 200 ms earlier' --verify --push-shift=-10
.venv/bin/python -m lab.check_routines 'Intermediate push' 'Reproduce the forward push that destabilized Moonwalk' --verify --push-shift=-5
```

If the main batch predates the routines, the lab adds S41 to the display. After a full rerun, the new main test takes priority and earlier batches stay intact. S41, S42 and S43 match the conditions of S15, S16 and S29 respectively. S29 retains the Moonwalk loss of balance.

The [routine tuner](lab/tune_routines.py) exposes adjustable C parameters only in a temporary host library. For each nonzero push, `paired` tests 200 ms early and then the scheduled onset. `triple` adds a 100 ms early trial first. The first failure rejects the candidate. Each tested trajectory is archived. Formal retests use read-only parameters in a normal build.

```sh
.venv/bin/python -m lab.tune_routines 'Bow balance' 'Compare two backward hip shifts' bow '{"bow_shift":[0.35,0.36]}' '[0.25,-0.25,0]' paired
```

### Retest supine recovery and drive commands

Each command writes a separate archive and preserves the current main test. The first three cover the original five angles, eight extra angles and twelve intermediate angles. The fourth combines all 25. The last compares drive commands with 0, 20 and 40 ms control delays applied equally to both sides.

```sh
.venv/bin/python -m lab.check_recovery 'Supine · original five' back
.venv/bin/python -m lab.check_recovery 'Supine · eight extra' back --extended
.venv/bin/python -m lab.check_recovery 'Supine · twelve intermediate' back --midpoints
.venv/bin/python -m lab.check_recovery 'Supine · three attempts at each of 25 angles' back --all-angles
.venv/bin/python -m lab.check_drive
```

[Supine acceptance](CAPABILITIES.md#supine-recovery-by-attempt) tracks first-attempt success separately. Every Zero trial checks `attempts` in the C99 state. A recovery that stabilizes after an automatic retry stays in the archive as a failure. The original timer scores the last out-of-bounds sample. `stableFrom` records the first sample that remains in bounds. Only trajectory data are available to score the official model.

For an offline feedback search or a damped least-squares search, respectively, run one of the following commands.

```sh
.venv/bin/python -m lab.tune_supine 'Supine · tuck feedback' --adjust tuck --cases=-.0875 --seed 860
.venv/bin/python -m lab.tune_extension 'Supine · landing speed margin' --stage settle --cases=.0625,.15,-.15,.125,.025,-.075,-.0875,-.025 --tick 49 --frames 75 --step .0006 --rounds 7
```

The second starts from the current code parameters and records every perturbation and trial update. Keep short-window screening results separate from acceptance scores. Write selected parameters back to [landing.h](components/microduck_zero/landing.h) and repeat the closed-loop tests above.

## Shared C99 motion controller

- [zero.h](components/microduck_zero/zero.h) defines fixed-size inputs, outputs, joint order and per-robot state. [zero.c](components/microduck_zero/zero.c) handles startup, gait, crouching, posture feedback, heading correction, balance after pushes, turning and braking. It requires no dynamic allocation, operating system calls or simulator.
- `zero_step` runs the mode chosen at reset. `ZERO_WALK` uses `zero_default_gait` and `ZERO_SPRINT` uses `zero_sprint_gait`. During search and retesting, `zero_step_gait` takes fixed `zero_gait` parameters in `ZERO_WALK` mode. Turns retain their original parameters.
- [policy.py](lab/policy.py) compiles the same code into a local shared library and calls it through ctypes. A new process recompiles after source or header changes. **Run again** launches a new process and reports build failures. The original Python implementation remains only in the [migration tests](tests/python_reference.py). C99 also reproduces the initial foot-dragging gait.
- [sim.py](lab/sim.py) supplies sensor data, applies test pushes, advances physics and records results. [baseline.py](lab/baseline.py) loads ONNX and generates comparison commands only when Alpha is explicitly enabled.
- [behavior.c](components/microduck_zero/behavior.c) handles gamepad velocity and action requests, sitting, standing, recovery, beak motion, kicking, skating and rolling. [voice.c](components/microduck_zero/voice.c) schedules chirps for each robot. Both compile with the gait core. See the [runtime interfaces](CAPABILITIES.md#runtime-interfaces).
- [benchmarks.py](lab/benchmarks.py) runs and measures the full-body scenes. [reference.py](lab/reference.py) loads matching ONNX weights only for official comparisons.

### Host and ESP32 integration

Run these commands from the repository root. Standalone C tests need no Python.

```sh
make test-c
make esp32-object ESP_CC=xtensa-esp32-elf-gcc
```

The second command needs the matching Espressif toolchain. If you have a local cache, you can use `ESP_CC=.cache/esp/xtensa-esp-elf/bin/xtensa-esp32-elf-gcc`. The outputs are `.cache/zero-esp32.o`, `.cache/behavior-esp32.o`, `.cache/voice-esp32.o` and `.cache/duckvoice-esp32.o`.

Copy [components/microduck_zero](components/microduck_zero) into the `components/` directory of an ESP-IDF project and declare `REQUIRES microduck_zero` in the calling component. [CMakeLists.txt](components/microduck_zero/CMakeLists.txt) registers the sources using the [ESP-IDF component build system](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/api-guides/build-system.html). Standalone C projects can compile `zero.c`, `behavior.c` and `voice.c` directly, link the math library and disable floating-point contraction and fast-math.

1. Supply standing joint angles in radians in the 14-joint header order. Start a task with `zero_reset(&state, ZERO_WALK, home)`. Give each robot its own `zero_state`.
2. At the start of each cycle, supply joint angles, body angular velocity (rad/s), the unit gravity vector in the body frame, planar position relative to the start (m) and heading (rad). The axes point forward, left and up. Simulation supplies position and heading. Hardware requires platform-level pose estimation.
3. Call `zero_step(&state, &input, 20000, &output)`. The third argument is the next time step in microseconds. Tuning used 50 Hz. Sprint starts shortening steps about 28 cm before the finish. Braking begins at 2 m or at the turn deceleration angle. About 2 seconds later `output.finished` is set. Standing and crouching hold their poses until the caller ends the task.
4. Read `output.target` only on a return value of 0. On error, discard the output and let the platform handle it. The platform owns sensors, the bus, zero and direction calibration, limits, loss-of-communication protection and safe shutdown. Target angles include simulation servo compensation and have no hardware calibration yet.

### Validation scope

Host checks included standalone C99 programs, frame-by-frame comparisons on identical inputs and closed-loop simulation. The migration tests used the original straight-line parameters across nine Zero experiments and the initial gait, with an absolute joint-target tolerance of 1e-12 rad. New gaits have separate closed-loop checks for speed, sway, braking, push resistance and replay consistency.

Espressif Xtensa GCC 14.2.0 produced 32-bit objects for the classic ESP32. Double precision matches the host baseline. The tests have yet to link complete ESP-IDF firmware, measure board execution within a 20 ms cycle or drive a physical robot.

## Gait results

[Watch the sprint](https://nicklelu.github.io/MicroduckZero-Lab/#sprint) · [Compare Zero and Alpha](https://nicklelu.github.io/MicroduckZero-Lab/#race) · [Inspect the recorded trials](training_history/batches/20261230T234034763190Z-77daf784a766/trials.jsonl)

The reference runs used MuJoCo 3.4.0 with a 5 ms physics step and a 20 ms control cycle. All gait trials started from the model’s STAND keyframe. The clock includes 1 second of standing before startup. After arrival, roughly 2 more seconds of observation check for a stable stop.

| Level ground | Time to 2 m | Lateral position SD | Peak heading error | Peak roll | Peak heading error during braking | Max lateral drift | Single support |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Zero before tuning | 29.64 s | 11.62 mm | 30.95° | 6.47° | 8.68° | 4.12 cm | 91.6% |
| Zero walk, round 52 | 16.86 s | 6.62 mm | 4.80° | 2.84° | 3.88° | 1.53 cm | 92.1% |
| Zero sprint, round 203 | 7.04 s | 4.96 mm | 16.12° | 5.08° | 11.29° | 1.29 cm | 89.7% |
| Zero sprint, round 251 (current) | 6.94 s | 4.45 mm | 16.12° | 4.62° | 8.78° | 1.18 cm | 90.2% |
| Fastest on level ground, round 178 | 6.78 s | 31.29 mm | 14.75° | 4.91° | 15.60° | 9.00 cm | 86.0% |
| Alpha walking | 16.82 s | 10.82 mm | 5.82° | 3.60° | 3.61° | 3.71 cm | 93.2% |

### Sprint

With the [local lab](#quick-start) running, compare [round 178](http://127.0.0.1:8765/?lang=en#round-178) and [round 251](http://127.0.0.1:8765/?lang=en#round-251).

Rounds 53–116 increased cadence and stride and added coordinated leg extension twice per cycle. Rounds 117–177 tuned stride and foot placement in the deceleration zone for a stable stop. Round 178 retains the flat-ground time record. Rounds 179–204 introduced light pushes and selected round 203 as the comparison.

Rounds 205–253 addressed forward lean and persistent yaw after a push. The current controller uses round 251. Near the finish, it gradually reduces lift and extension while increasing hip and ankle pitch feedback. It adjusts steering feedback when filtered heading error exceeds about 8.25°. The controller has no access to test direction or push onset.

Middle-metre speed uses the time between the torso’s first crossings of 0.5 m and 1.5 m, linearly interpolated between samples. Both sprints reached 0.416 m/s, the walk 0.135 m/s and Alpha 0.132 m/s. At the viewer’s 50 Hz sampling rate both feet were airborne in 3.8% of gait frames for round 251. At the 5 ms physics step, contact data showed 34 distinct flight phases.

Each trial starts from rest. Each window has 14 onsets spaced 20 ms apart. Pushes apply 0.5 N to the torso for 0.1 s in each of four world-frame directions, forward, backward, left and right. The straight-line and stable-stop criteria apply. The viewer and automated regression cover the first row. All four windows informed parameter selection.

| Push onset | Round 203 passes | Round 251 passes |
| --- | ---: | ---: |
| 3.60–3.86 s (primary test) | 42/56 | 56/56 |
| 3.20–3.46 s | 34/56 | 40/56 |
| 4.00–4.26 s | 35/56 | 43/56 |
| 4.40–4.66 s | 37/56 | 50/56 |

In the primary test, round 251’s latest arrival was 7.04 s and maximum lateral drift was 8.59 cm. Heading error still peaked at 35.0° during braking. Straight-line acceptance has no heading limit. The three additional windows totaled 133/168, with 35 falls.

### Walk

The baseline used the original 2.4 Hz alternating gait. Rounds 1–14 adjusted heading and roll feedback. Rounds 15–30 established alternating support before stepping forward. Rounds 31–48 varied cadence and stride. After 6-second screening trials, nine rounds fell in full retests. Round 48 took only 13.60 s on level ground but passed 12 of 16 light pushes. Round 49 balanced speed and push resistance. The last three rounds refined braking and settling. Round 52 used a 2.9627 Hz gait, switched support 89 times and finished at 2.026 m.

Lateral position standard deviation, absolute peak heading error and roll, and single-support fraction use samples after 1.6 s and before the first crossing of 2 m. Peak braking heading error starts at arrival. Maximum lateral drift spans the full run. Single support means exactly one foot touches the ground. Changes of support side count after omitting frames with both feet down or airborne. This count cannot rule out stance-foot slip. The lab retains the initial two-foot dragging example.

Zero stood for 60 s, crouched about 12.9 mm and stood up, turned left 91.7° and right 90.2°. The four viewer push tasks for walk and Alpha applied a horizontal force of 0.5 N to the torso for 0.1 s at 8 s along each world-frame direction. The walk regression tested onsets every 20 ms from 8.00 through 8.32 s. All 68 combinations reached 2 m and stopped stably. Maximum heading errors were 16.8° during walking and 14.5° during braking.

### How to interpret the scores

- See [experiments.py](lab/experiments.py) for the exact conditions. A trial ends early if tilt exceeds 0.8 rad or the torso drops below 7 cm. A stable stop requires final tilt below 0.1 rad and torso speed below 5 cm/s over the last 0.4 s.
- Straight travel requires a final position of 1.98–2.10 m, peak lateral drift under 10 cm, single support for more than half the measured frames and at least 12 support changes. Turns allow 15° angular error and 8 cm displacement and require alternating steps.
- The local baseline uses Pollen Robotics’ Alpha walking and stand weights. Requests are 0.3 m/s for walking and ±1.5 rad/s for turns in place. The controllers start braking at different angles. Alpha stand requests only a 5 mm drop and is excluded from the 10 mm crouch assessment. Commands, steering corrections and simulator settings affect the comparison.
- The runs use fixed ground and initial conditions. Sensor noise, friction variation and hardware performance remain unverified. See [platform differences](CONTRIBUTING.md#platforms-and-performance) before comparing a new run.

## Model sources

The XML and STL files come from a [pinned revision of Pollen Robotics’ microduck_rl](https://github.com/pollen-robotics/microduck_rl/tree/1e79c29c97d8b38aee9eefde77a545860ba7658e/src/mjlab_microduck/robot/microduck). See [model/LICENSE](model/LICENSE) and [separate hardware terms](THIRD_PARTY.md). Simulation skips visual-only geometry. The viewer loads it separately. Optional weights come from [Pollen Robotics’ microduck-policies](https://huggingface.co/pollen-robotics/microduck-policies). Downloads are verified with SHA-256. Meshes and weights stay in the local cache. The additional full-body collision, passive wheel and ball XML files come from the same pinned revision.
