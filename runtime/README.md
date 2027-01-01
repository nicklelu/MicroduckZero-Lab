# Microduck Zero Runtime · owner installation

[Download preview 0.1.0-preview.1](https://github.com/nicklelu/MicroduckZero-Lab/releases/tag/runtime-v0.1.0-preview.1) · [Checksums](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.1/SHA256SUMS) · [Developer integration](INTEGRATION.md) · [Simulation lab](../OWNERS.md)

**Start with speech.** On a compatible Linux ARM64 Microduck the installer puts one program in your home directory. Your duck synthesizes English and sings four songs locally in C99. The speaker needs ALSA playback access. No compiler, Python, model download or internet connection is needed on the duck.

**Physical testing is pending.** This independent preview leaves Pollen’s controller, firmware, startup services, calibration and saved policies in place.

| Your setup | What you can try |
| --- | --- |
| Computer only | Run, hop, spin and compare controllers in the [lab](../README.md#see-your-first-hop). No robot connection. |
| Stock duck with owner SSH and audio access | Install the client, try four moods and four songs, keep using the official controls. |
| Authorized development duck with an integrated daemon | Also compute motion targets in shadow mode. Live trials require individual approval on that hardware. No live motions are enabled by default. |

**Running and actions need an extra component.** Pollen’s [policy loader](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/cheatsheet.md#policies-and-skills) loads ONNX policies. Zero generates joint targets in C99. The [optional adapter](INTEGRATION.md) runs inside the daemon that owns the motors. A stock duck cannot load it from this download. Pollen requires [authorized development hardware and signed updates](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/dev-push.md). This release contains no firmware or daemon image.

## 1. Find your duck

On a Mac or Linux computer, use Python 3.10+, SSH, SCP and Pollen’s [duckctl](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/duckctl.md). If you use [uv](https://docs.astral.sh/uv/), install duckctl once with `uv tool install duckctl`. Confirm that `duckctl ssh --help` and `duckctl scp --help` work.

Keep the duck supported with motors disabled. Start at low speaker volume. Use Bluetooth and the same trusted local Wi-Fi network. Run the following on the computer.

```sh
duckctl scan
```

Replace `ducky` in all examples with your duck’s exact name. Use quotes for names with spaces. Follow [Pollen’s instructions for temporary owner SSH access](https://github.com/pollen-robotics/microduck/blob/main/docs/robot/duckctl.md#finding-a-robot) for your image. Check the SSH identity before accepting a new host key. Stop if the identity changed unexpectedly.

```sh
duckctl --name ducky ssh -- robotctl version
```

If SSH is unavailable on your image, you can still try the [voice lab](../OWNERS.md#speak-and-sing) on your computer.

## 2. Install from your computer

Download [install.py](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.1/install.py) into an empty folder. Open a terminal there. If you downloaded the full project instead, open its `runtime` folder. Review the script before running it.

```sh
python3 install.py --name ducky --check
python3 install.py --name ducky
duckctl --name ducky ssh
```

The first command checks Linux, CPU architecture, `robotctl version`, `sha256sum` and the presence of `aplay` without installing anything. Resolve an `aplay` warning before expecting sound. The second downloads the pinned binary to your computer, verifies SHA-256, copies it to a temporary name, verifies it again on the duck and checks its version. It installs `~/microduck-zero` with owner-only access and refuses to overwrite a different file or a symbolic link. The last command opens a shell on the duck.

<details>
<summary>Check both downloads manually or install from a local file</summary>

Save the [ARM64 client](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.1/microduck-zero-aarch64), [installer](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.1/install.py) and [SHA256SUMS](https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v0.1.0-preview.1/SHA256SUMS) together. Compare the client hash with the value in [the installer source](install.py). The checksum file covers both downloads.

```sh
shasum -a 256 -c SHA256SUMS
```

On Linux you can use `sha256sum -c SHA256SUMS`. Expect two OK results. If either fails, stop. With verified files the computer can install without internet access.

```sh
python3 install.py --name ducky --binary ./microduck-zero-aarch64
```

</details>

## 3. Hear your duck

Run these **on the duck** in the SSH shell.

```sh
~/microduck-zero version
~/microduck-zero doctor
~/microduck-zero list
~/microduck-zero say curious "Hello, little duck!"
~/microduck-zero sing orbit
```

Expect `0.1.0-preview.1`, a playback device and the list of supported names. **“Zero bridge unavailable” is expected on stock firmware.** It only concerns motion. The list describes what the client knows, not what the board has approved.

Try the same words with different moods. The last number sets the duck accent from 0 to 100, with 65 as the default. Use short English phrases of up to 120 ASCII characters. Avoid private text as it can appear in shell history.

```sh
~/microduck-zero say excited "One more time!" 85
~/microduck-zero say curious "One more time!" 65
~/microduck-zero say sad "One more time!" 55
~/microduck-zero say sleepy "One more time!" 35
```

Use `sing orbit`, `sing twinkle`, `sing joy` or `sing lullaby` after `~/microduck-zero`. Each plays once. Ctrl+C interrupts playback. The client sends sound to the speaker without moving the beak or legs. When finished, type `exit` to return to your computer.

## 4. Return to official control

**Stock duck** — Keep using the official app or gamepad. Speech and singing never select a motion controller. No reset is needed.

**Integrated developer duck** — Press Enter in the foreground live session to release control. A second shell on the same duck can also request and confirm handback.

```sh
~/microduck-zero restore
~/microduck-zero status
```

Look for `Official controller selected. No Zero lease.` This confirms the bridge is idle. Check the duck’s actual state and `robotctl health` separately. A missing bridge or timeout cannot confirm handback. Use your independent hardware stop for an unsafe condition. Neither SSH, a closed laptop, nor `restore` is an emergency stop. See [development trials and rollback](INTEGRATION.md#return-to-stock).

## 5. Uninstall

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
| Motion refused | Stock images support client audio only. On development builds ask the integrator to check bridge status, hardware approval and the [entry conditions](INTEGRATION.md). |

For support include the client version, board software version, command and error. Remove credentials, hostnames and personal text before sharing.
