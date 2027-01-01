"""Verify the archive survives reruns, interruptions, live corruption and missing data."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lab import benchmarks
from lab import history_store as history


class HistoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.live = Path(folder.name)
        self.store = history.store_for(self.live)

    def test_new_batch_preserves_runnable_lab_sources_and_dependencies(self):
        with history.search("snapshot", store=self.store) as batch:
            pass
        inputs = json.loads((batch.folder / "start.json").read_bytes())["inputs"]
        for name in ("lab/__init__.py", "lab/experiments.py", "lab/rounds.py", "lab/policy.py",
                     "lab/sim.py", "lab/requirements.txt", "lab/requirements-alpha.txt",
                     "gait_rounds.json", "components/microduck_zero/zero.c"):
            with self.subTest(name=name):
                self.assertEqual(history.read_object(self.store, inputs[name]),
                                 (history.ROOT / name).read_bytes())

    def test_migration_and_rerun_keep_old_results_and_replays(self):
        key = "demo-zero-balance-0"
        legacy = dict(rows=[dict(id="balance", zero=[dict(key=key, passed=False)])])
        (self.live / "behaviors.json").write_bytes(history.encoded(legacy))
        clip = self.live / (key + ".bin")
        clip.write_bytes(b"original")
        history.migrate(self.live, "behaviors")
        history.migrate(self.live, "behaviors")
        self.assertEqual(len(history.index(self.store)), 1)
        with patch.dict(benchmarks.CASES, {"balance": benchmarks.Case(
                "平衡", "站立", None, (0.,))}, clear=True):
            benchmarks.batch(directory=self.live)
            raw = clip.read_bytes()
            clip.write_bytes(b"corrupt")
            benchmarks.batch(directory=self.live)
        last, first, imported = history.index(self.store)
        self.assertNotEqual(last["id"], first["id"])
        for row in (last, first):
            self.assertEqual(history.resource(row["id"], clip.name, self.store), raw)
            state = json.loads(history.resource(row["id"], "behaviors.json", self.store))
            self.assertTrue(state["rows"][0]["zero"][0]["passed"])
            self.assertFalse(state["active"])
            self.assertEqual(state["archiveId"], row["id"])
        self.assertTrue(imported["imported"])
        self.assertEqual(history.resource(imported["id"], clip.name, self.store), b"original")
        self.assertEqual(json.loads(history.resource(imported["id"], "behaviors.json", self.store)), legacy)
        self.assertEqual(history.verify(self.store)[0], 3)

    def test_two_successes_out_of_three_fail_and_every_replay_is_addressable(self):
        calls = []
        def run(name, value, reference, replay, *, ledger, delay_ticks=0, push_shift=0):
            number = len(calls)+1
            calls.append(replay.name)
            ok = number != 2
            result = dict(passed=ok,score=1.02 if ok else None,settled=ok,
                          value=value,tilt=90,endTilt=1 if ok else 90)
            benchmarks.save(replay, bytes([number]), ledger=ledger, result=result)
            return result

        with patch.dict(benchmarks.CASES, {"back": benchmarks.CASES["back"]}, clear=True), \
                patch.object(benchmarks, "evaluate", side_effect=run):
            benchmarks.batch(directory=self.live)
        row, = history.index(self.store)
        report = json.loads(history.resource(row["id"], "behaviors.json", self.store))
        group = report["rows"][0]["zero"][0]
        self.assertFalse(group["passed"])
        self.assertIsNone(group["score"])
        self.assertEqual(group["endTilt"], 90)
        self.assertEqual([r["passed"] for r in group["repeats"]], [True, False, True])
        self.assertEqual([history.resource(row["id"], r["key"]+".bin", self.store)
                          for r in group["repeats"]], [bytes([i]) for i in (1,2,3)])
        self.assertEqual(row["replays"], 15)
        self.assertEqual(history.verify(self.store)[0], 1)

    def test_three_recovery_suites_keep_separate_counts_and_paired_replays(self):
        def run(name, value, reference, replay, *, ledger, delay_ticks=0, push_shift=0):
            result = dict(passed=True,score=1.,settled=True,value=value,tilt=90,endTilt=1)
            benchmarks.save(replay, replay.name.encode(), ledger=ledger, result=result)
            return result

        cases = {name: benchmarks.CASES[name] for name in benchmarks.RECOVERY}
        with patch.dict(benchmarks.CASES, cases, clear=True), patch.object(benchmarks, "evaluate", side_effect=run):
            benchmarks.batch(alpha=True, directory=self.live, extended=True)
        main = json.loads((self.live/"behaviors.json").read_bytes())
        ids = [main[k] for k in ("archiveId","recoveryArchive","midpointsArchive")]
        self.assertEqual(len(set(ids)), 3)
        for ident, count in zip(ids, (5,8,12)):
            report = json.loads(history.resource(ident, "behaviors.json", self.store))
            back = next(r for r in report["rows"] if r["id"] == "back")
            for side in ("zero","official"):
                self.assertEqual(len(back[side]), count)
                self.assertTrue(all(len(g["repeats"]) == 3 for g in back[side]))
        self.assertEqual(history.verify(self.store)[0], 3)

    def test_failure_keeps_completed_trials_and_does_not_leak_other_files(self):
        with patch.object(benchmarks, "evaluate", side_effect=RuntimeError("bad model")):
            with self.assertRaises(RuntimeError):
                benchmarks.batch(directory=self.live)
        row, = history.index(self.store)
        self.assertEqual(row["state"], "中断")
        self.assertIn("bad model", row["error"])
        self.assertTrue(history.resource(row["id"], "chorus.wav", self.store).startswith(b"RIFF"))
        for name in ("status.json", "start.json", "../chorus.wav", "demo-zero-drive-0.bin"):
            with self.assertRaises(FileNotFoundError):
                history.resource(row["id"], name, self.store)
        with self.assertRaises(FileNotFoundError):
            history.resource("../batches", "chorus.wav", self.store)

    def test_routine_search_verifies_each_clip_against_its_own_duration(self):
        options = dict(replay="routines-v1", hz=50)
        with history.search("mixed", store=self.store, options=options) as run:
            for seconds in (5, 12):
                run.append(f"trial-{seconds}.bin", dict(seconds=seconds,width=125), bytes(50*seconds*125*4))
        history.verify(self.store)
        with history.search("short", store=self.store, options=options) as run:
            run.append("trial-0.bin", dict(seconds=5,width=125), bytes(249*125*4))
        with self.assertRaisesRegex(ValueError, "frame count"):
            history.verify(self.store)

    def test_interrupted_search_logs_rejected_parameters_and_detects_corruption(self):
        with self.assertRaises(KeyboardInterrupt):
            with history.search("test", store=self.store, options={"seed": 7}) as run:
                run.append("1", dict(params=[.1], passed=False, reason="fell"))
                raise KeyboardInterrupt
        event = json.loads(history.resource(run.id, "trials.jsonl", self.store))
        self.assertFalse(event["result"]["passed"])
        with self.assertRaises(RuntimeError):
            run.append("2", {})
        history.verify(self.store)
        with (run.folder / "trials.jsonl").open("ab") as journal:
            journal.write(b"{}\n")
        with self.assertRaises(ValueError):
            history.verify(self.store)

    def test_integrity_check_detects_missing_batch_and_rejects_overwrite(self):
        with history.search("first", store=self.store) as a:
            a.append("1", dict(params=[.5], passed=True))
        with history.search("second", store=self.store):
            pass
        self.assertEqual(history.verify(self.store)[0], 2)
        with self.assertRaises(FileExistsError):
            history.create(a.folder / "end.json", b"{}")
        a.folder.rename(self.live / "displaced")
        with self.assertRaisesRegex(ValueError, "Missing"):
            history.verify(self.store)
