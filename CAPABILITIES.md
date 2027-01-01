# Microduck Zero capability report

[Official scope](#official-scope) · [Simulation results](#simulation-results) · [Supine recovery](#supine-recovery-by-attempt) · [Lateral motion](#why-velstand-barely-moves-sideways) · [Six routines](#six-routines) · [Test conditions](#test-conditions) · [Runtime interfaces](#runtime-interfaces)

Read the tables here or [watch the highlights online](https://nicklelu.github.io/MicroduckZero-Lab/#highlights). Links to individual experiment batches and interactive replays require the [local lab](GUIDE.md#quick-start) running on this computer at port `8765`.

In the local lab, the [capability overview](http://127.0.0.1:8765/?lang=en#coverage) groups behavior by purpose. [Motion replays](http://127.0.0.1:8765/?lab&lang=en) preserves successful and failed trajectories for each initial condition. Select an action and a condition, then switch between Zero and the official model. Rerunning an experiment uses your local source.

## Official scope

The [Pollen Robotics product page](https://pollen-robotics.com/microduck/) cited for these trials lists 7 pretrained policies. It illustrates six motion families covering walking, sitting and standing, kicking, grasping, skating and recovery. The accessory pack lists wheels and a ball. The robot comes with a gamepad. Those 7 policies need not map one-to-one to the capability families below.

These tests used the [official policy directory](https://huggingface.co/pollen-robotics/microduck-policies/tree/main) at a [pinned manifest](https://huggingface.co/pollen-robotics/microduck-policies/blob/9a27b7ae49d1d1fadfaeb8e0a4a783514319d8dc/manifest.json) listing 10 ONNX files. In this revision, VelStand and wheeled recovery have identical SHA-256 values. File counts, available policy slots, deployed combinations and behaviors measure different things.

| Capability | Official documentation and benchmark | Zero implementation and limits |
| --- | --- | --- |
| Walking and velocity tracking | The default walking slot is `velstand`. The earlier 2 m test separately retains `alpha_walking`. | Gamepad or keyboard commands for forward, backward, lateral and turning motion. Separate walk and sprint presets. |
| Crouching and sit-to-stand | `alpha_stand` and `alpha_sitstand`. The latter uses a sitting flag and a 2-second transition per the manifest. | Lower, hold and rise. Scoring uses torso drop. Seat contact remains unverified. |
| Standing and recovery | `velstand` supports zero-velocity standing and fall recovery. The training repository separately registers StandUp. | Standing under pushes, recognition of forward and backward falls, and recovery. Side falls and success after autonomous detection need separate tests. |
| Beak grasping | `alpha_ground_pick` trains the beak tip to touch the ground and return. The physical robot has separate beak controls. | Lower the head, pick up and carry with two simulated jaws. The extra gripper model leaves real linkage and visual localization unverified. |
| Kicking balls and objects | `ball_kick_left` and `ball_kick_right` select the foot. BallKick uses a 70 mm, 15 g ball. | Kicks with either foot and an additional cube test. Autonomous target search is unverified. |
| Skating and additional moves | `roller`, `roller_crouch` and `roller_stand_up`. Spin and Roulade have registered tasks but no matching weights in the manifest. | Passive-wheel propulsion, coasting, crouching, supine recovery and turns in both directions. The forward roll uses level ground without wheels. Slopes remain untested. The platform must confirm wheel installation or removal. |
| Voice and chorus | The [official sound and gamepad guide](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md) describes a multi-robot chorus as an audio feature. The [configuration](https://github.com/pollen-robotics/microduck/blob/main/deploy/robotd.toml) controls sound separately. | C99 chirps and scheduled participation on four simulated clocks. Mutual listening, automatic discovery, real network synchronization and acoustic latency benchmarking remain open. |

The [training repository](https://github.com/pollen-robotics/microduck_rl) and [pinned task registry](https://github.com/pollen-robotics/microduck_rl/blob/1e79c29c97d8b38aee9eefde77a545860ba7658e/src/mjlab_microduck/tasks/__init__.py) cover Velocity, VelStand, StandUp, SitStand, GroundPick, BallKick and Roulade. Wheel tasks include Velocity, Swizzle, RollerCrouch, RollerSlope, RollerStandUp and Spin. Task registration alone guarantees neither public weights nor availability on a shipped robot. The comparisons exclude other policy revisions and community weights.

## Simulation results

The [main batch](http://127.0.0.1:8765/?history&lang=en#20261231T003044094854Z-26f04a49c44e) covered 18 actions, 59 Zero conditions, 51 official conditions and a separate four-channel sound test. Each controller reset independently three times under the same conditions. **A group passes only if all three attempts pass.** The main batch has 330 motion replays. [Eight additional recovery angles](http://127.0.0.1:8765/?history&lang=en#20261231T003114545576Z-0388fe868c31) contributed 144 and [twelve intermediate supine angles](http://127.0.0.1:8765/?history&lang=en#20261231T003131018737Z-e68be7fcfb9c) another 72.

Deterministic resets test repeatability. They cannot estimate success under random disturbances. This table captures one batch. The viewer updates as new experiments run. Sprint time and the fixed light-push test come from the separate [round 251 gait trial](http://127.0.0.1:8765/?lang=en#round-251).

| Capability | Zero | Local official baseline and gap |
| --- | --- | --- |
| Walking and velocity tracking | Fixed gamepad commands 7/7. Sprint reached 2 m in 6.94 s, peak heading error 16.1°, fixed pushes 56/56. | Alpha walked 2 m in 16.82 s, peak heading error 5.8°. Zero took 9.88 s less with 10.3° more heading error. Low-speed VelStand needs verification. |
| Crouching and sit-to-stand | Crouch 3/3, low sit and rise 3/3. Standard torso drop 50.7 mm. | Standard low sit dropped 12.1 mm. The official policy struggled to complete the transition. Ground contact while seated remains unverified. |
| Standing and recovery | Standing 5/5, supine 5/5, prone 5/5. Mean recovery 1.224 s. | Standing 5/5, recovery 10/10, mean 0.884 s. Zero was 0.340 s slower across prone and supine, and 0.080 s faster on the five supine angles alone. |
| Beak grasping | Head lowering 1/3, grip and carry 1/3. Standard beak clearance 1.9 mm. | Minimum official clearance 20.4 mm. Carrying uses a simplified gripper with no matching official weights. |
| Kicking balls and objects | Ball kicks across both feet 6/6, mean peak speed 0.630 m/s, mean peak body tilt 13.0°. Cube 2/3. | Ball kicks 6/6, 0.766 m/s and 4.6°. The extra cube test reused the official left-foot kick and passed 1/3. Zero’s dedicated object kick [still failed 5 mm farther out](http://127.0.0.1:8765/?lab&lang=en#demo-zero-kickBox-2). |
| Skating and stunts | Propulsion and coasting 3/3, wheeled crouch 3/3, wheeled recovery 4/5, spin 2/2, unwheeled forward roll 1/3. | Official propulsion was nearly stationary and wheeled recovery passed 1/5. Spin and forward roll lack baselines. Wheel actuation and slopes need validation. |
| Voice and chorus | Four chirp channels had 0.875 ms onset skew. | Simulated clocks and buffers only. No matched official measurements. |

### Eight additional starting angles

The separate test used ±0.025, ±0.075, ±0.125 and ±0.15 rad with the same scene, thresholds and time limits. Both controller versions saw these poses during development. Keep these results separate from the original set and from estimates for unseen environments.

| Recovery | [Earlier Zero](http://127.0.0.1:8765/?lab&at=20261230T235112511381Z-68a4a41184a5&lang=en) | [Current Zero](http://127.0.0.1:8765/?lab&at=20261231T003114545576Z-0388fe868c31&lang=en) | [Official](http://127.0.0.1:8765/?lab&at=20261231T003114545576Z-0388fe868c31&lang=en#demo-official-back-0) |
| --- | --- | --- | --- |
| Supine | 1/8 | 8/8 | 8/8 |
| Prone | 3/8 | 7/8 | 8/8 |
| Supine on wheels | 0/8 | 0/8 | 2/8 |

The [retry timing search](http://127.0.0.1:8765/?history&lang=en#20261230T235208141642Z-89db5053d774) preserves all candidates. At +0.05 rad supine, compare the [earlier failure](http://127.0.0.1:8765/?lab&at=20261230T234040797679Z-102dd8fdf97b&lang=en#demo-zero-back-2), [successful retry](http://127.0.0.1:8765/?lab&at=20261230T235241138340Z-ce149567bb94&lang=en#demo-zero-back-2) and [matched official trial](http://127.0.0.1:8765/?lab&at=20261230T235241138340Z-ce149567bb94&lang=en#demo-official-back-2). The results still show gaps across capabilities.

### Supine recovery by attempt

The [25-angle acceptance run](http://127.0.0.1:8765/?lab&at=20261231T002910039814Z-a762d1509ee4&lang=en#demo-zero-back-15) and separate regressions use the same criteria. Each simulation runs continuously for 6.5 s. Zero passes only when its C controller records exactly one attempt and the duck stabilizes in time. Even a successful retry retains its total elapsed time and trajectory. The official ONNX policy runs continuously without an equivalent attempt counter. It uses the same physical conditions and stability thresholds. All 75 trajectories on each side matched their respective separate regressions byte for byte.

| Group | Zero on first attempt | Official stable | Zero mean | Official mean | Time saved by Zero |
| --- | --- | --- | --- | --- | --- |
| [Original five](http://127.0.0.1:8765/?lab&at=20261231T003044094854Z-26f04a49c44e&lang=en#demo-zero-back-0-r3) | 15/15 | 15/15 | 0.980 s | 1.060 s | 80 ms |
| [Eight additional](http://127.0.0.1:8765/?lab&at=20261231T003114545576Z-0388fe868c31&lang=en#demo-zero-back-0-r3) | 24/24 | 24/24 | 0.980 s | 1.0475 s | 67.5 ms |
| [Twelve intermediate](http://127.0.0.1:8765/?lab&at=20261231T003131018737Z-e68be7fcfb9c&lang=en#demo-zero-back-2) | 36/36 | 36/36 | 0.980 s | 1.030 s | 50 ms |
| **Total** | **75/75** | **75/75** | **0.980 s** | **1.0416 s** | **61.6 ms** |

Averaging three attempts per angle, Zero was faster at 18 angles, tied at 3 and slower at 4. Mean peak tilt over the last 0.4 s was 0.258° for Zero and 0.436° for the official model. All 25 angles informed tuning or selection.

**Timing convention.** The original score uses the last out-of-bounds boundary on a 20 ms grid. In every Zero trial, at least one condition still failed at 0.98 s. All conditions held continuously from the 1.00 s frame onward. Using the first continuously stable sample gives means of 1.000 s for Zero and 1.0616 s for the official model. Sampling cannot resolve exactly when stability began before 1.00 s. Zero continues posture corrections until 1.32 s. Time to stability and readiness for the next action are separate measurements.

In the [previous version](http://127.0.0.1:8765/?lab&at=20261231T002249251339Z-b68bffdd8116&lang=en#demo-zero-back-0), −0.0875 and +0.1375 rad took 3 and 2 attempts respectively, lasting 4.22 and 4.08 s. With tuck and forward-roll feedback, [B48](http://127.0.0.1:8765/?history&lang=en#20261231T002404398509Z-15824ab7c870) passed all 75 on the first attempt, averaging 1.2112 s. Tuning knee extension, landing and the return swing reduced both problem cases to 0.98 s. See [−0.0875](http://127.0.0.1:8765/?lab&at=20261231T003131018737Z-e68be7fcfb9c&lang=en#demo-zero-back-2-r3) and [+0.1375](http://127.0.0.1:8765/?lab&at=20261231T003131018737Z-e68be7fcfb9c&lang=en#demo-zero-back-11-r3).

**Independent interpolation test.** The [held-out run](http://127.0.0.1:8765/?lab&at=20261231T002956454883Z-4a722515bc58&lang=en#demo-zero-back-4) used 24 angles between adjacent test angles, outside the search, with everything else unchanged. Zero recovered on the first attempt at 20/24 angles and in 60/72 trials. It still needed automatic retries at −0.09375, −0.08125, −0.01875 and +0.14375 rad. The official policy stabilized at 24/24 angles and in 72/72 trials. The measured mean-time advantage applies only to the specified 25 angles.

### Why VelStand barely moves sideways

Following the [official inference script](https://github.com/pollen-robotics/microduck_rl/blob/1e79c29c97d8b38aee9eefde77a545860ba7658e/scripts/infer_policy.py), the signed lateral speed goes into the second velocity component. At targets of ±0.06 m/s, VelStand kept both feet on the ground for all 125 command samples in each trial at [zero delay](http://127.0.0.1:8765/?lab&at=20261231T001156412240Z-cb9331826603&lang=en#demo-official-strafe-0), [20 ms](http://127.0.0.1:8765/?lab&at=20261231T001211582597Z-5f37be849d02&lang=en#demo-official-strafe-0) and [40 ms](http://127.0.0.1:8765/?lab&at=20261231T001228834157Z-add74ebd8ace&lang=en#demo-official-strafe-0). At zero delay, the measured speeds were +0.183 and +0.318 mm/s. The old display rounded both to zero at three decimal places in m/s. Even the reverse command produced only slight positive drift.

The same model measured +0.132 m/s for a forward request of +0.30 m/s. At a [lateral target of +0.20 m/s with 40 ms delay](http://127.0.0.1:8765/?lab&at=20261231T001228834157Z-add74ebd8ace&lang=en#demo-official-strafe-6), it stepped at +0.066 m/s. Reverse motion remained negligible. Command magnitude and execution conditions affect step initiation, but the specific cause remains unresolved. Zero passed ±0.06 m/s at zero delay and fell with either 20 or 40 ms delay. The main test uses zero delay and excludes these diagnostics.

## Six routines

The [Zero routines](http://127.0.0.1:8765/?lab&lang=en#routines) use the names and static poses from reference screenshots. No original frame-by-frame trajectories or matched official baselines were available. They have separate results and do not affect the seven-family comparison.

### Enhanced versus previous

[S41 main test](http://127.0.0.1:8765/?lab&at=20261231T020319503903Z-52d9767fc8ef&lang=en#routines) passed 17/17 groups, [S42 with pushes 200 ms earlier](http://127.0.0.1:8765/?lab&at=20261231T020320016427Z-4dc45ce9e1db&lang=en#routines) passed 10/10 and [S43 with pushes 100 ms earlier](http://127.0.0.1:8765/?lab&at=20261231T020320433494Z-676e04a8fda9&lang=en#routines) passed 10/10. Three resets per group yielded 111/111 successful attempts. All three timings informed tuning. These results apply only to the stated deterministic conditions. Switch from S43 to S29 to see Moonwalk improve from 0/3 to 3/3 under the same forward push.

The table compares unperturbed S15 and S41 simulations. Settling time runs from action onset through the last sample outside the stability limits, at 20 ms resolution. Running uses the first 2 m crossing and includes startup.

| Routine | Range, S15 → S41 | Time, S15 → S41 | Other observations |
| --- | --- | --- | --- |
| Flamingo Cycle | Lower of the two peak foot lifts 52.46 → 56.67 mm | Settling 3.98 → 3.54 s | Shorter single-foot hold 0.48 → 0.36 s. Under pushes the minimum was 0.30 s, exactly the limit. |
| Happy Hop | Body rise 10.39 → 14.44 mm | Settling 1.96 → 1.88 s | Jump command spacing 1.00 → 0.76 s. Flight times 60 and 80 ms. |
| Mad Spin | Left per step 11.60° → 12.88°, right 12.08° → 13.30° | Left settling 5.56 → 4.58 s, right 5.32 → 4.72 s | Total +360.51° / −359.07°. Divide absolute rotation by the count of alternating single supports for angle per step. |
| Moonwalk Backward | Backward distance 153.20 → 162.10 mm | Settling 2.56 → 2.36 s | Left/right near-ground backward slides 168.02 / 59.69 mm. The right slide shortened. |
| Polite Bow | Beak-tip drop 131.16 → 154.44 mm | Settling 1.70 → 1.38 s | Hold 1.18 → 0.92 s, peak tilt 8.51° → 12.83°. |
| Running | Maximum fore-aft ankle separation over 0.5–1.5 m grew from 55.36 to 60.73 mm | Arrival 6.94 → 6.30 s | Startup wait 1.00 → 0.46 s, middle speed 0.413 → 0.424 m/s, flight phases 5 → 4. |

### Previous version and acceptance criteria

The [S15 main test](http://127.0.0.1:8765/?history&lang=en#20261231T014708099090Z-f1375d9ea21d) passed 17/17 groups and 51/51 attempts. Results below use no pushes. Spin includes both directions.

| Routine and C99 command | Main result | Required motion |
| --- | --- | --- |
| Flamingo Cycle `ZERO_FLAMINGO` | Left/right holds 0.52 / 0.48 s | Shift weight alternately. Lift each foot over 14 mm continuously for at least 0.30 s. Keep at least one foot grounded. |
| Happy Hop `ZERO_HAPPY_HOP` | Two 60 ms flights, 10.39 mm body rise | Two distinct jumps separated by double contact. Each flight lasts at least 40 ms. Both foot heights and torso rise exceed 4 mm. |
| Mad Spin `ZERO_MAD_SPIN` | Left +359.69°, right −362.45° | One unwheeled rotation within 30° of a full turn. Center drift below 12 cm. |
| Moonwalk Backward `ZERO_MOONWALK` | 153.2 mm backward, left/right slides 151.6 / 110.1 mm | Travel backward at least 120 mm. Each foot swings at least three times, slides back over 50 mm in total below 9 mm clearance and peaks below 25 mm. |
| Polite Bow `ZERO_BOW` | Beak-tip drop 131.2 mm, hold 1.18 s | With both feet down, lower the beak over 75 mm for at least 0.4 s. Keep clearance above 25 mm and return within 10 mm of the initial height. |
| Running `ZERO_RUNNING` | 2 m in 6.94 s, middle speed 0.413 m/s, 5 flights | Average at least 0.30 m/s over 0.5–1.5 m with at least three flight phases. Stop stably after crossing 2 m. |

All six use full-body collisions on level ground, peak tilt below 0.8 rad and the final stability test below. Flamingo, Hop and Bow require horizontal drift below 9 cm. Moonwalk and Running require final lateral error below 6 cm and 12 cm respectively and heading error below 20°. The [measurement code](lab/routine_metrics.py) samples contacts, sole positions, beak tip and torso pose at 50 Hz.

Spin tests only left and right. Other routines test no push and forward and backward pushes of ±0.25 N along world X for 0.1 s. Running starts its clock with the replay, including preparation, and takes the main push at 3.72 s. Other routines stand for 1 s first and receive a push 0.70 s into the action. [S16](http://127.0.0.1:8765/?lab&at=20261231T014708159568Z-f2469f1029fd&lang=en#routines) advanced those onsets to 3.52 s and 0.50 s and passed 10/10 groups, 30/30 attempts. [S11](http://127.0.0.1:8765/?lab&at=20261231T014527386297Z-152277e2a53c&lang=en#routines) passed only 7/10 groups at the same onsets. Both timings informed selection, so the results establish deterministic repeatability only for those conditions.

## Test conditions

- **Scene.** [arena.py](lab/arena.py) uses the official full-body collision and four-passive-wheel models from the same revision as the gait experiments. Standing pose and joint order match. Wheels raise the initial pose 24 mm. Supine and prone starts use ±90° plus offsets of 0, ±0.05 or ±0.10 rad and settle under gravity for 0.8 s before timing. The other main actions stand for 1 s first. There are no resets or torso constraints during timing.
- **Actuation.** Commands update at 50 Hz and physics integrates every 5 ms using XML position servos. The [official inference instructions](https://github.com/pollen-robotics/microduck_rl#readme) also use BAM friction, voltage and 15–30 ms command delay. These are absent from the main tests. Low-speed VelStand and Roller barely move here and some official sit-to-stand trials lose balance. The viewer keeps those results. They cannot decide relative hardware performance.
- **Policy inputs.** [reference.py](lab/reference.py) is a comparison adapter. It combines a 13-dimensional command with a 48-dimensional observation, following [infer_policy.py](https://github.com/pollen-robotics/microduck_rl/blob/1e79c29c97d8b38aee9eefde77a545860ba7658e/scripts/infer_policy.py) for pose flags, cosine and sine phase and zero-command kicks. The manifest overrides skating and wheeled crouch action scaling to 0.8. Each policy follows its own activation schedule. Both sides share request onset, scene and evaluation deadline.
- **Stability.** The project defines its acceptance criteria in [benchmarks.py](lab/benchmarks.py). Throughout the last 0.4 s, tilt must stay below 0.12 rad, torso height above 105 mm and speed below 0.05 m/s. The recovery deadline is 6 s. See the [sampling convention](#supine-recovery-by-attempt). Unrecovered runs have no time and stay out of the successful mean. Prone and supine comparisons match starting poses. The fallback trigger has a separate test. The fallen-pose benchmark explicitly requests recovery on the first frame.
- **Pushes and kicks.** Crouch, low sit, head lowering, wheeled crouch and forward roll each use no push or a 0.25 N forward or backward push lasting 0.1 s starting 0.7 s after action onset. Standing also tests ±0.5 and ±1 N. Ball centers start 90 mm ahead and 42 mm to the kicking side, with offsets of 5 mm forward and backward. The designated foot must make contact, the object must advance over 20 cm with peak forward speed over 0.2 m/s and the duck must stabilize. The extra cube matches the ball’s mass and external dimensions.
- **Gripper proxy.** Two sliding contact pads replace the closed rigid lower-beak collision mesh and share the opening command. The simulator never writes the object pose or applies attachment forces. A 12 mm, 1 g cube starts at x = 110 mm and at offsets of 2 mm in either direction. The duck must stabilize and carry it forward over 50 mm. During the final 0.4 s both pads must maintain contact and the cube must stay above 150 mm. The replay shows schematic pads and shell.
- **Driving.** Fixed gamepad commands last 2.5 s. Average velocity uses world displacement or cumulative rotation from 0.8–2.5 s with 30% tolerance. Skating also checks coasting after release. Wheel spins use cumulative heading and forward rolls use cumulative pitch. Counts measure passing scenarios in a deterministic parameter screen. They cannot establish success rates in random environments.
- **Chorus.** [voice.py](lab/voice.py) synthesizes four independent chirp streams at 16 kHz in blocks of 160 samples. Simulated delivery takes 8–62 ms. Events are sent 100 ms ahead, with clock-estimation error from −400 to +500 μs. Onset skew uses each channel’s first nonzero PCM sample. There is no official soundtrack in the test.

## Runtime interfaces

- In [behavior.h](components/microduck_zero/behavior.h), `zero_behavior_reset` selects wheel configuration. Every 20 ms, `zero_behavior_step` takes pose, joint angles and commands and returns 14 targets plus a separate beak request. The platform must stop and reinitialize when wheels change. Each configuration rejects actions for the other. Under a stationary command, about 0.5 s continuously fallen triggers a recovery attempt. Each initialization permits at most three automatic attempts. Kicks, head lowering and rolls are one-shot actions. Release the previous command and wait for a stable stop before requesting another.
- All [six routines](components/microduck_zero/routines.h) start standing without wheels. Send the action for one cycle, then send `ZERO_HOLD` each cycle and keep observations current until the duck returns to standing. Negative `turn` selects a right spin. All other values select left. Running calls `zero_step_gait` with a separate sprint parameter copy, 3% more stride and a 0.54 s shorter wait. Standalone `ZERO_SPRINT` retains its parameters. Supply planar odometry `x_m`, `y_m` and `yaw_rad` every frame. The duck travels 2 m along its initial heading. If progress stalls it begins braking at 9 s. Recompile the platform with the updated headers after state changes.
- In [voice.h](components/microduck_zero/voice.h), the platform supplies the group-to-local clock offset, scheduled start and actual playback-block time. Fixed state and caller-provided buffers produce mono PCM. Networking, audio devices, servo limits and safe shutdown belong to the platform.
- See `runs/behaviors.json`, `runs/demo-*.bin` and `runs/chorus.wav` for parameters, criteria and replays. Cross-compilation verified object files only. Complete ESP-IDF firmware, on-board precision, control timing and audio overhead still need measurements.
