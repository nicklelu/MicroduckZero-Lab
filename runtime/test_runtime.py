"""Exercise the CLI, native audio, and real shell scripts in a fake robot home."""
import array
from pathlib import Path
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import install

ROOT = Path(__file__).resolve().parents[1]
CLIENT = ROOT/".cache/runtime/client-test"


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.env = dict(os.environ, HOME=temp.name, PATH=temp.name+":"+os.environ["PATH"],
                        MZ_TEST_SOCKET=str(self.home/"missing"), PYTHONDONTWRITEBYTECODE="1")

    def stub(self, name, content):
        path = self.home/name
        path.write_text("#!/bin/sh\nset -e\n" + content)
        path.chmod(0o755)
        return path

    def cli(self, *args, expected=0):
        r = subprocess.run([CLIENT,*args], capture_output=True, env=self.env, timeout=10)
        self.assertEqual(r.returncode, expected, r.stderr)
        return r.stdout

    def test_speech_songs_and_speaker(self):
        self.stub("aplay", 'echo "$@" > "$HOME/args"\ncat > "$HOME/played"')
        clips=set()
        for mood in ("curious","sad","excited","sleepy"):
            pcm=self.cli("--pcm","say",mood,"Hello, little duck!")
            clips.add(pcm)
            self.assertGreater(len(pcm),48000)
            self.assertLessEqual(max(map(abs,array.array("h",pcm))),8192)
            self.cli("say",mood,"Hello, little duck!")
            self.assertEqual((self.home/"played").read_bytes(),pcm)
            self.assertIn("48000 -c 1 -f S16_LE",(self.home/"args").read_text())
        self.assertEqual(len(clips),4)
        for name, duration in [("orbit",13.171),("joy",15),("twinkle",20),("lullaby",27.429)]:
            data=self.cli("--pcm","sing",name)
            self.assertAlmostEqual(len(data)/96000,duration,places=3)
            self.assertTrue(any(data))
        self.cli("sing","unknown",expected=2)
        self.cli("say","sad","Hello","101",expected=2)
        self.stub("aplay","exit 1")
        self.cli("sing","orbit",expected=1)

    def test_no_daemon_no_control(self):
        self.cli("run","bow",expected=2)
        self.cli("run","bow","--live",expected=2)
        self.cli("shadow","bow",expected=3)
        self.cli("restore",expected=3)
        self.cli("status",expected=3)

    def test_install_repeat_tamper_and_uninstall(self):
        self.stub("uname",'if [ "$1" = -s ]; then echo Linux; else echo aarch64; fi')
        self.stub("robotctl",'test "$1" = version && echo simulated')
        self.stub("duckctl",'''
test "$1" = --name && test "$2" = ducky
case "$3" in
  ssh) test "$4" = -- && exec sh -s ;;
  scp) cp "$4" "$HOME/${5#:./}" ;;
  *) exit 2 ;;
esac
''')
        data=b'#!/bin/sh\necho '+install.VERSION.encode()+b'\n'
        src=self.home/"sample"
        src.write_bytes(data)
        target=self.home/"microduck-zero"
        args=["install.py","--name","ducky","--binary",str(src)]
        with patch.dict(os.environ,self.env), patch.object(install,"SHA256",hashlib.sha256(data).hexdigest()):
            def run(*extra):
                with patch.object(sys,"argv",args+list(extra)):
                    install.main()
            run("--check")
            self.assertFalse(target.exists())
            run()
            self.assertEqual(target.read_bytes(),data)
            run()
            run("--uninstall")
            self.assertFalse(target.exists())
            target.write_text("owner file")
            with self.assertRaises(subprocess.CalledProcessError):
                run()
            with self.assertRaises(subprocess.CalledProcessError):
                run("--uninstall")
            self.assertEqual(target.read_text(),"owner file")
            src.write_bytes(b"damaged")
            with self.assertRaises(ValueError):
                run()


if __name__=="__main__":
    unittest.main()
