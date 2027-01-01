#!/usr/bin/env python3
"""Install the single Microduck Zero client in an owner's home directory using duckctl."""
import argparse
import hashlib
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
from urllib.request import urlopen

VERSION = "0.1.0-preview.2"
ASSET = "microduck-zero-aarch64"
SHA256 = "9800c0aec39fa4d645979ac5c0e1310d4b65ccece5dc2d8fd1c15ec4823be904"
URL = "https://github.com/nicklelu/MicroduckZero-Lab/releases/download/runtime-v" + VERSION + "/" + ASSET
# sh -s reads only this installer. Speech, names and other user data never enter shell code.
CHECK = """
set -eu
cd "$HOME"
test "$(uname -s)" = Linux
case "$(uname -m)" in aarch64|arm64) ;; *) echo 'This preview needs ARM64.' >&2; exit 1;; esac
command -v robotctl >/dev/null
command -v sha256sum >/dev/null
robotctl version
command -v aplay >/dev/null || echo 'Warning: aplay not available. Audio needs ALSA.'
"""
PREP = """
if test -e microduck-zero || test -L microduck-zero; then
    test -f microduck-zero && test ! -L microduck-zero &&
      echo 'HASH  microduck-zero' | sha256sum -c - >/dev/null ||
      { echo 'Existing ~/microduck-zero differs. Keep it safe and inspect it first.' >&2; exit 1; }
fi
"""
ACTIVATE = """
test -f STAGE && test ! -L STAGE
echo 'HASH  STAGE' | sha256sum -c -
chmod 700 STAGE
test "$(./STAGE version)" = 'VERSION'
if test -e microduck-zero || test -L microduck-zero; then
    echo 'The same version is installed.'
    rm ./STAGE
else
    ln ./STAGE ./microduck-zero
    rm ./STAGE
fi
./microduck-zero version
"""
UNINSTALL = """
if test ! -e microduck-zero; then echo 'Not installed.'; exit 0; fi
if test -S /run/robotd/microduck-zero-v1.sock; then ./microduck-zero restore; fi
rm ./microduck-zero
echo 'Removed the verified client. No stock policy, binding or service was changed.'
"""


def verify(data):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("ARM64 binary does not match this installer. Nothing sent.")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True, help="Exact name from duckctl scan")
    parser.add_argument("--binary", type=Path, help="Use a local copy of the published ARM64 asset")
    parser.add_argument("--check", action="store_true", help="Only check the board, with no writes")
    parser.add_argument("--uninstall", action="store_true", help="Remove this version of the client")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9 ._!-]{0,62}", args.name):
        parser.error("Use the robot name, not a shell command or network address.")
    if args.check and args.uninstall:
        parser.error("Choose one operation")
    ctl = ["duckctl", "--name", args.name]

    def on_board(script):
        subprocess.run([*ctl, "ssh", "--", "sh", "-s"], input=script.encode(), check=True, timeout=90)

    if args.check:
        on_board(CHECK)
        return
    if args.uninstall:
        on_board((CHECK+PREP+UNINSTALL).replace("HASH", SHA256))
        return
    if args.binary:
        data = verify(args.binary.read_bytes())
    else:
        with urlopen(URL, timeout=60) as response:
            data = verify(response.read(2_000_000))
    on_board((CHECK+PREP).replace("HASH", SHA256))
    stage = ".microduck-zero-" + secrets.token_hex(12) + ".new"
    with tempfile.TemporaryDirectory() as folder:
        local = Path(folder) / ASSET
        local.write_bytes(data)
        subprocess.run([*ctl, "scp", ASSET, ":./"+stage], cwd=folder, check=True, timeout=90)
    on_board((CHECK+PREP+ACTIVATE).replace("HASH", SHA256).replace("STAGE", stage).replace("VERSION", VERSION))
    print("Installed ~/microduck-zero. Open duckctl ssh on the same duck, then run ~/microduck-zero stock list.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"Runtime setup stopped. Check duckctl, authorized SSH and the selected board. {exc}")
