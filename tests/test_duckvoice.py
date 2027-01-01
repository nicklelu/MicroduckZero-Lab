"""Playback and archive checks on the actual offline C99 exports."""
import io
import json
from pathlib import Path
import re
from types import SimpleNamespace
from unittest.mock import patch
import tempfile
import unittest
import numpy as np

from lab import duckvoice_host
from lab import watch
from lab import history_store as history
from lab.check_duckvoice import DEMO, archive, archive_songs, inspect_wav


def written_notes(section, tonic):
    """Reference transcription from the supplied numbered notes, independent of the MIDI tables."""
    result = []
    for token in section.split():
        if token in ("-", "|"):
            continue
        if token == "0":
            result.append(0)
            continue
        degree = int(token.lstrip("#b")[0])
        pitch = tonic + (0, 2, 4, 5, 7, 9, 11)[degree-1]
        pitch += token.count("#") - token.count("b")
        result.append(pitch + 12*(token.count("\u0307") - token.count("\u0323")))
    return result


class DuckVoiceTests(unittest.TestCase):
    def check_excerpt(self, name, source, cues, samples):
        bpm = source["bpm"]
        bars = source["a"].split("|") + source["b"].split("|")
        self.assertEqual((len(bars), source["root"], source["beats"]), (8, 60, 4))
        self.assertEqual(len(samples), 24*round(8*240000/bpm))
        positions = [t for t, _ in cues] + [len(samples)]
        pos = 0
        for i, bar in enumerate(bars):
            self.assertEqual(positions[pos], 24*round(i*240000/bpm), (name, i+1))
            # Check explicit holds and rests, allowing different subdivisions
            # for the unspecified notes in each four-beat measure.
            for token in re.findall(r"[^\s-]+(?:\s+-)*", bar):
                if "-" in token or token == "0":
                    duration = positions[pos+1] - positions[pos]
                    self.assertAlmostEqual(duration/24000, (1+token.count("-"))*60/bpm,
                                           delta=.0011, msg=(name, token))
                pos += 1
        self.assertEqual(pos, len(cues))
        if name == "bluey-hook":
            for i in (2, 4, 6):
                end = 24*round(i*240000/bpm)
                self.assertLess(np.max(np.abs(samples[end-4320:end])), 250)
                self.assertGreater(np.max(np.abs(samples[end-9600:end-7200])), 3000)

    def test_sung_pcm_follows_the_archived_cues_including_rests(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder)
            ident = archive_songs("test", "check pitch against C timeline", store=store)
            row, = history.index(store)
            self.assertTrue(row["songs"])
            supplement = Path(__file__).with_name("film_scores.json")
            films = json.loads(supplement.read_text()) if supplement.exists() else {}
            self.assertEqual(row["audio"], 26 if supplement.exists() else 4)
            expected = {"twinkle": (42, 20), "joy": (30, 15),
                        "lullaby": (50, 27.429), "orbit": (41, 13.171)}
            self.assertCountEqual(row["songIds"], [*films, *expected])
            for line in history.resource(ident, "trials.jsonl", store).splitlines():
                trial = json.loads(line)
                key, score = trial["key"], trial["result"]
                pcm, stats = inspect_wav(history.resource(ident, key, store))
                samples = np.frombuffer(pcm, dtype="<i2").astype(float)
                cues = score["cues"]
                name = key[4:-4]
                if name in films:
                    source = films.pop(name)
                    a, b = (written_notes(source[part], source["root"]) for part in ("a", "b"))
                    self.assertEqual([note for _, note in cues], a+b, name)
                    self.assertEqual(score["sectionB"], cues[len(a)][0], name)
                    self.assertEqual(score["bpm"], source["bpm"])
                    b_beats = (1+source["b"].count("|"))*source["beats"]
                    self.assertAlmostEqual(stats["seconds"] - score["sectionB"]/score["rate"],
                                           b_beats*60/score["bpm"], delta=.0011)
                    if name.endswith("-hook") or name == "spongebob":
                        self.check_excerpt(name, source, cues, samples)
                    if name == "star-wars":
                        # Three equal pickups share one beat, then a two-beat tonic.
                        self.assertEqual([t//24 for t, _ in cues[:5]], [0,179,357,536,1607])
                    if name in ("peppa", "bluey", "paw-patrol", "pony", "let-it-go", "hakuna-matata"):
                        # Both sections are exactly eight bars. Swing and split
                        # beats must not move a bar line or reattack a held note.
                        bar_starts = []
                        for part in ("a", "b"):
                            for bar in source[part].split("|"):
                                bar_starts.append(len(written_notes(bar, source["root"])))
                        pos = 0
                        for i, count in enumerate(bar_starts):
                            self.assertEqual(cues[pos][0], 24*round(240000*i/score["bpm"]), name)
                            pos += count
                        self.assertEqual(len(samples), 24*round(3840000/score["bpm"]))
                        # Check the audible phrasing independently of the pitch sequence.
                        # A uniform quarter-note fallback used to pass the bar checks.
                        opening = {
                            "peppa": [12, 6, 18, 12],
                            "bluey": [6, 12, 6, 24],
                            "paw-patrol": [6, 6, 18, 6, 12],
                            "pony": [6, 6, 24, 12],
                            "let-it-go": [6, 18, 6, 18],
                            "hakuna-matata": [14, 10, 14, 10],
                        }[name]
                        times = [t for t, _ in cues[:len(opening)+1]]
                        self.assertEqual([round((v-u)*score["bpm"]/120000)
                                          for u, v in zip(times, times[1:])], opening, name)
                        if name == "bluey":
                            # Leave room to answer each of the three calls, even
                            # when the last syllable now lasts two beats.
                            for i in (9, 10, 11):
                                end = 24*round(240000*i/score["bpm"])
                                self.assertLess(np.max(np.abs(samples[end-4320:end])), 250)
                                self.assertGreater(np.max(np.abs(samples[end-9600:end-7200])), 3000)
                        if name == "peppa":
                            # A quarter-note hop releases earlier than a held note.
                            self.assertLess(np.max(np.abs(samples[10080:11520])), 250)
                            self.assertGreater(np.max(np.abs(samples[79200:80640])), 3000)
                else:
                    self.assertEqual(score["sectionB"], 0)
                    self.assertEqual((sum(note>0 for _, note in cues), stats["seconds"]),
                                     expected.pop(name))
                for (start, note), (end, _) in zip(cues, cues[1:] + [[len(samples), 0]]):
                    # Skip the consonant and release. Estimate the period from
                    # the autocorrelation peak near the written pitch.
                    middle = samples[start+int(.49*(end-start)):start+int(.71*(end-start))]
                    if not note:
                        self.assertLess(np.max(np.abs(middle)), 100)
                        continue
                    period = score["rate"] / (440 * 2**((note-69)/12))
                    corr = np.correlate(middle, middle, "full")[len(middle)-1:]
                    lo, hi = int(.75*period), int(1.25*period)+1
                    peak = lo + np.argmax(corr[lo:hi])
                    self.assertGreater(corr[peak], .6*corr[0])
                    self.assertLess(abs(peak-period)/period, .03, (key, start, note))
                    if name == "peppa-hook":
                        # The old falling release pulled some staccato notes
                        # over 30 cents flat. Interpolate to sub-sample accuracy.
                        left, top, right = corr[peak-1:peak+2]
                        lag = peak + .5*(left-right)/(left+right-2*top)
                        self.assertLess(abs(1200*np.log2(lag/period)), 30, (key, start, note))
            self.assertFalse(expected)
            self.assertFalse(films)
            self.assertEqual(history.verify(store)[0], 1)

    def test_archive_preserves_all_accents_and_unmodified_montage(self):
        with tempfile.TemporaryDirectory() as folder:
            store = Path(folder)
            ident = archive("test", "published WAVs", store=store)
            row, = history.index(store)
            self.assertEqual(row["audio"], 13)
            self.assertEqual(row["replays"], 0)  # Never open the motion player.
            for path in DEMO.glob("*.wav"):
                self.assertEqual(history.resource(ident, path.name, store), path.read_bytes())
            self.assertEqual(history.verify(store)[0], 1)
            with self.assertRaises(FileNotFoundError):
                history.resource(ident, "missing.wav", store)

    def test_truncated_audio_and_silent_export_are_rejected(self):
        wav = (DEMO / "duck-excited.wav").read_bytes()
        with self.assertRaisesRegex(ValueError, "Truncated"):
            inspect_wav(wav[:-2])
        with self.assertRaisesRegex(ValueError, "Silent"):
            inspect_wav(wav[:44]+bytes(len(wav)-44))


class SpeechPageTests(unittest.TestCase):
    def setUp(self):
        self.speech = duckvoice_host.Speech()
        self.addCleanup(self.speech.files.cleanup)

    def request(self, path, data=None, origin="http://127.0.0.1:8765", action="speak"):
        # Feed the actual HTTP handler without needing a live lab or port.
        server = SimpleNamespace(speech=self.speech, origin="http://127.0.0.1:8765")
        method = "GET" if data is None else "POST"
        body = b"" if data is None else json.dumps(data).encode()
        url = path if path.startswith("/") else "/duckvoice/"+path
        headers = (f"{method} {url} HTTP/1.0\r\nOrigin: {origin}\r\n"
                   f"X-Microduck: {action}\r\nContent-Type: application/json\r\n"
                   f"Content-Length: {len(body)}\r\n\r\n")
        response = bytearray()
        connection = SimpleNamespace(makefile=lambda *_: io.BytesIO(headers.encode()+body),
                                     sendall=response.extend)
        watch.Viewer(connection, ("127.0.0.1", 8765), server)
        head, raw = bytes(response).split(b"\r\n\r\n", 1)
        return int(head.split()[1]), head.decode(), raw

    def test_each_player_can_load_its_scripts_and_styles(self):
        for path in ("index.html?panel", "speak.html?panel", "songs.html?panel"):
            status, _, html = self.request(path)
            self.assertEqual(status, 200)
            for asset in re.findall(r'(?:src|href)="([a-z]+\.(?:js|css|svg))"', html.decode()):
                self.assertEqual(self.request(asset)[0], 200, asset)
        for asset in ("lab.js", "lab.css", "songs.js", "songs.css"):
            self.assertEqual(self.request(asset)[0], 200, asset)

    def test_old_bookmarks_open_the_lab_and_keep_the_exact_comparison(self):
        for path, target in (
                ("speak.html", "/?voice"),
                ("songs.html?at=archived", "/?voice&songs&at=archived"),
                ("", "/?voice&compare"),
                ("?blind", "/?voice&compare&blind="),
                ("index.html?at=archived", "/?voice&compare&at=archived"),
                ("?versions&a=12&b=16&tone=bold", "/?voice&compare&versions=&a=12&b=16&tone=bold")):
            status, headers, _ = self.request(path)
            self.assertEqual(status, 302)
            self.assertIn("Location: "+target, headers.splitlines())
            status, _, html = self.request(target)
            self.assertEqual(status, 200)
            self.assertIn(b'href="/?voice" data-page="voice"', html)
            self.assertIn(b'data-page="history"', html)

    def test_each_release_renders_custom_text_and_reports_guessed_words(self):
        status, _, versions = self.request("engines.json")
        self.assertEqual(status, 200)
        names = json.loads(versions)
        self.assertIn("V13", names)
        responses = set()
        for version in names:
            data = dict(version=version, mood="curious", accent=43, text="Hello, Quackadoo!")
            status, headers, raw = self.request("speak", data)
            self.assertEqual(status, 200)
            self.assertIn("Content-Type: audio/wav", headers)
            self.assertIn("X-Guessed: [7]", headers)
            _, stats = inspect_wav(raw)
            self.assertGreater(stats["seconds"], .5)
            responses.add(raw)
            self.assertEqual(self.request("speak", data)[2], raw)
        self.assertEqual(len(responses), len(names))

    def test_synthesis_rejects_untrusted_origin_invalid_options_and_invalid_text(self):
        data = dict(version="V16", mood="excited", accent=65, text="Quack!")
        self.assertEqual(self.request("speak", data, origin="https://example.org")[0], 403)
        self.assertEqual(self.request("speak", data, action="run")[0], 403)
        for patch in (dict(text="a"*121), dict(text="你好"), dict(text="..."),
                      dict(text="hi\x00there"), dict(mood="unknown"), dict(version="../V12"),
                      dict(accent=-1), dict(accent=101), dict(accent=True)):
            self.assertEqual(self.request("speak", data | patch)[0], 400, patch)

    def test_unreviewed_manifest_cannot_supply_code(self):
        with patch.object(duckvoice_host.history, "digest", return_value="mismatch"):
            with self.assertRaisesRegex(RuntimeError, "manifest"):
                self.speech.render(dict(version="V16", mood="sad", accent=65, text="Hi"))
        self.assertFalse(self.speech.binaries)
