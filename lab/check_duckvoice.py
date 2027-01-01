"""Measure and archive C99 speech exports or stream songs from the C99 demo."""
import argparse
import io
import json
import math
import struct
import subprocess
import wave

from lab import ROOT
from lab.history_store import STORE, search

DEMO = ROOT / "web" / "duckvoice"
MOODS = ("excited", "curious", "sad", "sleepy")
ACCENTS = {"light": 0, "duck": .65, "bold": 1}


def inspect_wav(raw):
    with wave.open(io.BytesIO(raw), "rb") as f:
        if (f.getframerate(), f.getnchannels(), f.getsampwidth()) != (24000, 1, 2):
            raise ValueError("Expected 24 kHz mono PCM16")
        frames = f.getnframes()
        pcm = f.readframes(frames)
    if len(pcm) != frames * 2 or not frames:
        raise ValueError("Truncated or empty audio")
    samples = struct.unpack(f"<{frames}h", pcm)
    peak = max(map(abs, samples))
    if not 0 < peak < 32767:
        raise ValueError("Silent or clipped audio")
    rms = math.sqrt(sum(x*x for x in samples) / frames)
    return pcm, dict(seconds=frames/24000, peak=peak, rmsDBFS=round(20*math.log10(rms/32768), 2))


def archive(title, hypothesis, directory=DEMO, store=STORE, english=None):
    options = dict(audio="duckvoice-v1", hypothesis=hypothesis, seed=64121,
                   phrase="One more time!", accents=ACCENTS, rate=24000)
    if english:
        options["english"] = english
    with search(title, store=store, options=options, script=ROOT/"examples/duckvoice_demo.c") as log:
        takes = {}
        for accent in ACCENTS:
            for mood in MOODS:
                key = f"{accent}-{mood}.wav"
                raw = (directory/key).read_bytes()
                pcm, stats = inspect_wav(raw)
                log.append(key, dict(stats, accent=ACCENTS[accent], mood=mood), raw)
                takes[accent, mood] = pcm
        raw = (directory/"four-moods.wav").read_bytes()
        pcm, stats = inspect_wav(raw)
        log.append("four-moods.wav", stats, raw)
        if pcm != bytes(2*9600).join(takes["duck", mood] for mood in MOODS):
            raise ValueError("Montage does not match individual takes")
        if len(set(takes.values())) != len(takes):
            raise ValueError("Duplicate takes")
        if english:
            for mood in MOODS:
                clip = subprocess.run([ROOT/".cache/duckvoice_demo", "--speak", mood, "65"],
                                      input=english.encode("ascii"), capture_output=True, check=True)
                _, stats = inspect_wav(clip.stdout)
                log.append(f"english-{mood}.wav", dict(stats, mood=mood, accent=.65,
                           phrase=english, guessed=list(map(int, clip.stderr.split()))), clip.stdout)
        return log.id


def archive_songs(title, hypothesis, store=STORE):
    subprocess.run(["make", ".cache/duckvoice_demo"], cwd=ROOT, check=True,
                   stdout=subprocess.DEVNULL)
    binary = ROOT/".cache/duckvoice_demo"
    songs = subprocess.check_output([binary, "--list-songs"], text=True).splitlines()
    options = dict(audio="duckvoice-songs-v1", hypothesis=hypothesis, seed=64121,
                   syllable="qua", rate=24000, songs=songs)
    with search(title, store=store, options=options, script=ROOT/"examples/duckvoice_demo.c") as log:
        for song in songs:
            clip = subprocess.run([binary, "--song", song],
                                  capture_output=True, check=True)
            pcm, stats = inspect_wav(clip.stdout)
            score = json.loads(clip.stderr)
            log.append(f"qua-{song}.wav", dict(stats, **score), clip.stdout)
            cues = score["cues"]
            starts = [t for t, _ in cues]
            if (score["rate"] != 24000 or not starts or starts[0] != 0 or
                    starts != sorted(set(starts)) or starts[-1] >= len(pcm)//2 or
                    score["sectionB"] not in starts):
                raise ValueError(f"Invalid song timing for {song}")
        return log.id


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title")
    parser.add_argument("hypothesis")
    parser.add_argument("--english", default="Hello, little duck!")
    parser.add_argument("--songs", action="store_true")
    args = parser.parse_args()
    if args.songs:
        print(archive_songs(args.title, args.hypothesis))
    else:
        print(archive(args.title, args.hypothesis, english=args.english))
