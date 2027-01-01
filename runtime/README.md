# Microduck Zero Runtime · owner installation

[Download preview 0.1.0-preview.2](https://github.com/nicklelu/MicroduckZero-Lab/releases/tag/runtime-v0.1.0-preview.2) · [Checksums](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.2/SHA256SUMS) · [Developer integration](INTEGRATION.md) · [Simulation lab](../OWNERS.md)

**Try running and actions on stock firmware.** The Linux ARM64 client asks Pollen’s controller to perform **one installed, timed skill**. No developer board, signing key, firmware replacement or controller reset is needed for stock skills. Start with `~/microduck-zero stock list` after installation. **Physical testing is pending.**

| Goal | What you need |
| --- | --- |
| Try an installed action | Stock owner SSH access, permission to use the local robotd socket and a compatible daemon. Check the exact names on your duck. |
| Try running | A compatible running skill already configured for your duck. The installer includes no running policy. [If it’s missing](#if-running-is-missing), keep using the lab. |
| Return to your usual controls | Let the timed skill finish. The client watches for the normal idle gait. Your saved walk and stand policies stay selected. |
| Run Zero’s own C99 sprint or routines | [Simulation lab](../README.md#see-your-first-hop), or an [authorized signed developer build](INTEGRATION.md) with separately commissioned motions. |
| Hear songs or speech | ALSA playback access and `aplay`. This part works independently of motion support. |

The client uses Pollen’s [stock skill API](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/duckctl.md#policies-and-skills). It ships no neural network. The installed official or community skills can use neural policies. Stock mode never substitutes one of those for a Zero command. The [official policy loader](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md#policies-and-skills) cannot run Zero’s native C99 control loop. [Developer signing requirements](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/dev-push.md) apply to the separate daemon integration.

## 1. Find your duck

On a Mac or Linux computer, use Python 3.10+, SSH, SCP and Pollen’s [duckctl](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/duckctl.md). If you use [uv](https://docs.astral.sh/uv/), install duckctl once with `uv tool install duckctl`. Confirm that `duckctl ssh --help` and `duckctl scp --help` work.

For setup, keep the duck supported with motors disabled. Use Bluetooth and the same trusted local Wi-Fi network. Run the following on the computer.

```sh
duckctl scan
```

Replace `ducky` in all examples with your duck’s exact name. Use quotes for names with spaces. Follow [Pollen’s instructions for temporary owner SSH access](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/duckctl.md#finding-a-robot) for your image. Check the SSH identity before accepting a new host key. Stop if the identity changed unexpectedly.

```sh
duckctl --name ducky ssh -- robotctl version
```

If SSH is unavailable on your image, you can still try the [voice lab](../OWNERS.md#speak-and-sing) on your computer.

## 2. Install from your computer

**Upgrading from preview 1?** With all trials and playback finished, use the [preview 1 installer](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.1/install.py) from its own folder to run `python3 install.py --name ducky --uninstall`. The new installer refuses to overwrite a different client.

Download [install.py](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.2/install.py) into an empty folder. Open a terminal there. If you downloaded the full project instead, open its `runtime` folder. Review the script before running it.

```sh
python3 install.py --name ducky --check
python3 install.py --name ducky
duckctl --name ducky ssh
```

The first command checks Linux, CPU architecture, `robotctl version`, `sha256sum` and the presence of `aplay` without installing anything. An `aplay` warning concerns audio only. The second downloads the pinned binary to your computer, verifies SHA-256, copies it to a temporary name, verifies it again on the duck and checks its version. It installs `~/microduck-zero` with owner-only access and refuses to overwrite a different file or a symbolic link. The last command opens a shell on the duck.

<details>
<summary>Check both downloads manually or install from a local file</summary>

Save the [ARM64 client](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.2/microduck-zero-aarch64), [installer](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.2/install.py) and [SHA256SUMS](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.2/SHA256SUMS) together. Compare the client hash with the value in [the installer source](install.py). The checksum file covers both downloads.

```sh
shasum -a 256 -c SHA256SUMS
```

On Linux you can use `sha256sum -c SHA256SUMS`. Expect two OK results. If either fails, stop. With verified files the computer can install without internet access.

```sh
python3 install.py --name ducky --binary ./microduck-zero-aarch64
```

</details>

## 3. Running and actions

In the **SSH shell on the duck**, check what is installed. These commands send no motion request.

```sh
~/microduck-zero version
~/microduck-zero stock list
robotctl policy list
```

Expect `0.1.0-preview.2`. The first list shows configured timed skills, durations and unwind times. The second includes the active policy slots, origins and any errors. Use the exact skill name shown on your duck, including underscores or hyphens. A listed skill still needs to be loaded and usable. The general `list` command also shows separate developer-only Zero actions.

**Before a live request**, use a known, independently tested skill on a clear level surface with sufficient space for travel and overshoot. Keep people clear, stay at the duck, and have a tested stop procedure independent of SSH. Follow [Pollen’s operator guide](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md) for normal operation. The client never powers up or enables the motors. For a readiness check the duck must already be standing under its normal controller with neutral inputs. Close competing controllers. Do not attempt to run on a desk.

For example, **only if a trusted skill called `running` is installed**, check it first.

```sh
~/microduck-zero stock check running
```

This is read-only. It checks the configured and active skill names, walk mode, standing position, daemon health, IMU, bus and five fresh idle telemetry frames. It cannot assess the skill’s training, the terrain, or the distance needed. If a check fails, leave the controls idle and inspect `robotctl health` and `robotctl policy list`. A different name needs its own check.

To ask for one supervised trial, use an interactive terminal. Replace `running` with the exact checked name for another skill.

```sh
~/microduck-zero stock do running --live
```

The client repeats the checks, then sends **one** `robot.do` request using the skill’s configured command. It never retries automatically. The preview accepts named standing-entry skills with a positive duration and at most 60 seconds including unwind. It excludes seated routines, untimed built-ins, and names outside letters, digits, underscores and hyphens. Do not change an unfamiliar skill’s parameters to make it pass.

### If running is missing

A stock duck does not necessarily include a running skill. Look for its actual name under `robotctl policy list`. Walking quickly is not evidence of running. Neither the native Zero sprint nor a third-party running model is bundled here.

For a trusted policy already qualified for the exact hardware, use Pollen’s [add a skill](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md#adding-a-skill) procedure with a **new, unused name** and the publisher’s documented duration, command, entry pose and unwind. Keep the walk slot unchanged. Inspect the list again and check the new name before any attempt. If the policy has only simulation results or lacks the required hardware settings, use the [simulation lab](../README.md) instead. This client never downloads or registers policies.

## 4. Return to normal control

The stock controller stays in charge throughout. After the skill’s hold and unwind, watch for **Observed return to the configured idle gait**. This means the client saw the named skill followed by five idle walk or stand frames. It does not prove the physical action succeeded. If you had a custom walking policy selected, that selection remains intact.

```sh
~/microduck-zero stock status
robotctl health
```

Verify the duck is stationary and healthy before resuming gamepad or app use. **An accepted request can keep running after Ctrl+C, a closed terminal or a Wi-Fi loss.** Those actions stop monitoring. Pollen’s [stop intent](https://github.com/pollen-robotics/microduck/blob/40f02ee9a4d21d5dd97a4194ff83a688341cf137/robotd/src/intents.rs#L406-L409) zeroes velocity and does not guarantee cancellation of an active skill. If the return is unconfirmed, check the physical duck immediately. Use the independent stop procedure if needed. Do not repeat the command to see whether it worked.

No policy reset or button reset is necessary. If you separately added a new skill, Pollen’s `robotctl policy remove` applies to that specific name. Removing this client leaves separately installed skills in place.

**Developer builds only** — `run ACTION --live`, `shadow`, plain `status` and `restore` refer to [the optional native Zero adapter](INTEGRATION.md#return-to-stock). `restore` cannot cancel a stock skill. A missing native bridge is expected on stock firmware.

## 5. Songs and voice

On the duck, keep the motors disabled and start at low speaker volume. The C99 synthesizer runs offline. No Python, compiler or model download is needed on the duck.

```sh
~/microduck-zero doctor
~/microduck-zero sing orbit
~/microduck-zero say curious "Hello, little duck!"
```

Try the same words with different moods. The last number sets the duck accent from 0 to 100, with 65 as the default. Use short English phrases of up to 120 ASCII characters. Avoid private text as it can appear in shell history.

```sh
~/microduck-zero say excited "One more time!" 85
~/microduck-zero say curious "One more time!" 65
~/microduck-zero say sad "One more time!" 55
~/microduck-zero say sleepy "One more time!" 35
```

Use `sing orbit`, `sing twinkle`, `sing joy` or `sing lullaby` after `~/microduck-zero`. Each plays once. Ctrl+C interrupts playback. The client sends sound to the speaker without moving the beak or legs. When finished, type `exit` to return to your computer.

## 6. Uninstall

End playback and any motion trial first. From the **computer**, use the matching installer.

```sh
python3 install.py --name ducky --uninstall
```

This removes only the matching client. If an integrated bridge socket exists, the installer asks it to release control first and stops on an error. Removing the client leaves any separately installed development daemon in place.

## Troubleshooting

| What happened | What to check |
| --- | --- |
| SSH refused or wrong duck | Check the name, address, temporary access window and owner credentials with Pollen’s guide. Never disable SSH identity checks. |
| Installer exits before copying | Check `duckctl --name ducky ssh -- robotctl version`. Confirm Linux ARM64, `sha256sum` and a writable, executable home directory. |
| Existing file differs | Leave the file intact. Identify it first. Use its matching installer if it belongs to an earlier preview. |
| Transfer interrupted | A hidden `.microduck-zero-….new` staging file may remain. Check the SSH session and inspect that specific file before retrying. |
| No sound | On the duck try `aplay -l`, check mixer volume and owner audio permissions. Wait for other audio to finish. If the default device is appropriate, try `MICRODUCK_AUDIO_DEVICE=default ~/microduck-zero sing orbit`. Keep system services running. |
| No stock connection or missing fields | Check `robotctl version`, `robotctl health` and supported owner access. Preview 2 targets [Pollen’s API 79](https://github.com/pollen-robotics/microduck/blob/40f02ee9a4d21d5dd97a4194ff83a688341cf137/duck-ipc-proto/src/lib.rs#L790). Older images may lack the necessary reports. Keep permissions unchanged. |
| Motion refused | Check the exact skill name and entry pose, walk mode, health, and neutral controls. The preview does not start motion without fresh reports. |
| Return unconfirmed | Check the duck first. A missing acknowledgement or dropped stream can leave a skill active. Use `stock status` to check for idle control. |

For support include the client version, board software version, command and error. Remove credentials, hostnames and personal text before sharing.
