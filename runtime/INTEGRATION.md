# Zero motion on a development Microduck

[Owner installation](README.md) · [Pollen source reviewed](https://github.com/pollen-robotics/microduck/tree/40f02ee9a4d21d5dd97a4194ff83a688341cf137) · [CI](https://github.com/nicklelu/MicroduckZero-Lab/actions/workflows/runtime.yml)

**Status** — Experimental developer integration. No physical robot has been qualified. For installed skills on a stock duck, use [stock mode](README.md#3-running-and-actions). This page covers Zero’s own native motion controller. The downloadable client cannot authorize native Zero motion or install this adapter.

## Build and check without a robot

From the Lab root on macOS or Linux with a C99 compiler, Make, Python 3.10+ and recent stable Rust (2024 edition with let chains), run the following. The MuJoCo test also needs the [lab dependencies and model assets](../README.md#make-the-simulated-duck-respond).

```sh
make -C runtime all test
.venv/bin/python runtime/test_motion.py
```

To build the standalone Linux ARM64 client, use `make -C runtime arm64` with Zig 0.14.1. Output goes to `.cache/runtime/microduck-zero-aarch64`. The owner installer only accepts the published artifact. The binary statically links musl. See the release’s `RUNTIME-NOTICES.txt` for third-party notices.

## Integrate into robotd

For an authorized developer with an existing upstream source tree, use a separate clean copy at revision `40f02ee9a4d21d5dd97a4194ff83a688341cf137`. From the Lab root, set the path and run the following.

```sh
upstream=/path/to/clean/microduck
git -C "$upstream" rev-parse HEAD
git -C "$upstream" status --short
python3 runtime/prepare_robotd.py "$upstream"
cd "$upstream"
git status --short
git diff -- robotd/src/main.rs robotd/src/intents.rs
cargo build --locked -p robotd
```

Check the revision and a clean status **before** running the script. It checks the exact hashes of four integration files, copies the C sources, header tables, Rust bridge and Cargo build script into `robotd`, and edits its main loop and stop handler. Inspect the new untracked files too. The script refuses mismatched hooks and existing output paths. It runs locally and never contacts the board.

The upstream `cargo board -p robotd` alias targets ARM64 Linux with a glibc 2.31 floor. The build script uses Zig for that cross target and the native C toolchain for a native build. Set `ZERO_CC` and `ZERO_AR` to executable paths for a different target toolchain. Follow [Pollen’s developer build and signing procedure](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/dev-push.md) only with the correct authorized development board, signing access and recovery plan. A production duck rejects development updates. This project ships no daemon, signing material or replacement firmware.

## What owns the motors

- Pollen’s control loop keeps sampling, running its selected policy and applying its existing safety checks. The optional Rust adapter accepts local action IDs through `/run/robotd/microduck-zero-v1.sock` (0660). Keep the directory service-owned and restrict its group to trusted operators. No network listener, joint command endpoint or second motor-bus writer is added.
- [motion.c](motion.c) calls the same C99 code as the lab at 20 ms intervals. It uses 14 of 15 model-frame joints, gyro in rad/s, body gravity and start-relative odometry in metres and radians. The stock mouth target at index 9, gain and final safety application stay with the daemon. Zero needs no neural network. The concurrently running stock policy can use one.
- The bridge accepts one foreground session after 25 consecutive eligible intervals. It needs an enabled, ready 50 Hz walking-mode daemon, a successful idle walk or stand frame, fresh sensors, upright start, neutral inputs and no conflicting activity. A policy owning the mouth, a busy or seated controller and wheel mode block entry. Never defeat these checks to force a trial.
- The client responds to local challenges. A missed 140 ms reply deadline, interval outside 8–35 ms, disconnect, stop request, loss of eligibility or invalid frame drops Zero output. A bus-write error requests cancellation on the next tick. A working daemon loop is required. The heartbeat checks the **local process**. A lost Wi-Fi connection can leave the remote process alive.
- Normal completion fades targets back over about 300 ms. An abort yields immediately, which can cause a sudden change in posture. A handback establishes control ownership only. Verify the resulting stance and stop path independently.

## Qualify one action at a time

Keep the default empty `MICRODUCK_ZERO_ALLOW` in the trusted **daemon** environment. A client environment setting cannot grant permission. Before powering actuators, verify device identity, joint order, signs, offsets, gravity, limits, odometry, loop timing, fault handling, a physical stop independent of SSH and the ability to return to a known-good Pollen image. Have the hardware integrator use an appropriate restrained test fixture with a clear exclusion area. Do not test with the robot in your hands.

On a qualified development setup, first confirm the official controller is healthy. In the duck’s shell, exercise shadow mode.

```sh
robotctl health
~/microduck-zero status
~/microduck-zero shadow bow
~/microduck-zero status
```

Shadow computes proposals and discards them. The official controller still controls the motors. Shadow cannot predict the resulting movement. Straight-line commands can abort on the stationary odometry guard after about three seconds.

Only the integrator may commission specific motions after hardware review. The daemon reads a comma-separated list of exact action names at startup. For example, `MICRODUCK_ZERO_ALLOW=bow` permits just a bow. An unknown entry disables bridge initialization. An empty list still allows shadow checks. Never enable the whole list as a first trial.

| Names | Intent |
| --- | --- |
| `bow`, `squat` | One bow or squat cycle |
| `happy-hop`, `flamingo`, `mad-spin`, `moonwalk` | One bounded routine |
| `kick-left`, `kick-right` | One kick |
| `walk`, `running`, `sprint` | Forward trials with a nominal 2 m course and braking. Allow for overshoot and odometry error. |

Only after an integrator has independently cleared **bow** for the specific board, a supervised interactive shell can request `~/microduck-zero run bow --live`. Keep the physical stop available. Verify handback, review timing and limits, and check the official controls again before any further trial. No action has hardware clearance from this project.

## Return to stock

1. For a routine handback, press Enter in the active shell, or run `~/microduck-zero restore` in a second shell on the same duck. A normal end also releases the session. In an unsafe situation use the tested independent hardware stop.
2. Confirm `~/microduck-zero status` reports no Zero lease and check `robotctl health`. A failed connection gives no confirmation. No saved policy or gamepad setting needs to be reset.
3. To remove the client, follow the [owner guide](README.md#6-uninstall). To retire the adapter, have the integrator restore the verified prior official daemon using [Pollen’s rollback procedure](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/dev-push.md#the-loop). Verify the previous slot really is the intended version before rolling back. Confirm the software version, health and official controls again. Client removal and daemon replacement are separate operations.

## Evidence and remaining tests

- The host tests use real Unix sockets, synthetic sensor input and a temporary robot home with stand-ins for duckctl and aplay. They exercise refusal on stock systems, shadow, contention, expiry, cancellation, faults, completion, four moods, four songs, checksum rejection and uninstall. CI also builds against pinned daemon types. The CI daemon workspace uses empty files for unused upstream chorale includes. Its output is disposable and must never be deployed.
- In the first macOS ARM64 MuJoCo handoff check, 10 of 11 commands returned normally. Mad Spin tripped the attitude guard at tick 84. Blending over the first 15 action frames suppressed the initial weight transfer. Starting edge-triggered routines after 15 neutral frames preserved it. All 11 returned in the next check, including Mad Spin at 5.16 s. Running, sprint and walk ended at 2.039, 2.041 and 2.025 m.
- This is one wiring check per command with a simulated standing controller in place of Pollen’s active policy. It does not measure repeatability, qualify hardware or demonstrate an advantage over Pollen. Speaker routing, real SSH installation, handoff with a live policy, latency, calibration, independent stopping and rollback on hardware are unverified.
