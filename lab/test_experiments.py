"""Behavior checks against the real MuJoCo model. No Alpha weights needed."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from lab import experiments
from lab import rounds
from lab.experiments import CASES, SPRINT_PUSH_TIME, summarize
from lab.policy import default_gait
from lab.sim import HZ, model, run
from lab.watch import visuals


class MotionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.robot = model()

    def test_shuffling_to_target_does_not_count_as_walking(self):
        a = run(self.robot, "walk", original=True, limit=70)
        self.assertGreater(a[-1, 1], 2)
        result = summarize("walk", a)
        self.assertFalse(result["passed"])
        self.assertLess(result["single"], .1)

    def test_walk_alternates_support_and_stops(self):
        a = run(self.robot, "walk", limit=50)
        result = summarize("walk", a)
        self.assertTrue(result["passed"], result)
        self.assertGreater(result["switches"], 50)
        self.assertGreater(result["single"], .75)
        self.assertLess(np.ptp(a[-HZ:, 1]), .005)
        # Reaching the line alone cannot pass without the braking interval.
        crossing = np.argmax(a[:, 1] >= 2)
        self.assertFalse(summarize("walk", a[:crossing + 1])["passed"])

    def test_walk_reduces_body_motion_without_losing_speed(self):
        before = next(rounds.profiles())[2]
        base = summarize("walk", run(self.robot, "walk", gait=before, limit=50))
        a = run(self.robot, "walk", limit=50)
        current = summarize("walk", a)
        self.assertTrue(current["passed"], current)
        # The fixed Alpha comparison reaches 2 m at 16.82 s, including startup.
        self.assertLess(current["arrival"], 17.5)
        self.assertLess(current["swayMm"], .7 * base["swayMm"])
        self.assertLess(current["yawPeak"], 6)
        self.assertLess(current["rollPeak"], 3.5)
        self.assertLess(current["stopYawPeak"], 5)
        # A large yaw excursion after crossing must not inflate walking sway.
        a[-1, 4] = np.radians(-25)
        modified = summarize("walk", a)
        self.assertEqual(modified["yawPeak"], current["yawPeak"])
        self.assertAlmostEqual(modified["stopYawPeak"], 25)

    def test_sprint_has_flight_phases_and_stops_after_two_metres(self):
        a = run(self.robot, "sprint", limit=12)
        result = summarize("sprint", a)
        self.assertTrue(result["passed"], result)
        baseline = list(rounds.profiles())[rounds.SPRINT_BASELINE][2]
        before = summarize("walk", run(self.robot, "walk", gait=baseline, limit=12))
        self.assertLessEqual(result["arrival"], before["arrival"])
        self.assertGreaterEqual(result["middleSpeed"], before["middleSpeed"] - 1e-10)
        self.assertLess(result["peakTilt"], before["peakTilt"])
        self.assertLess(result["deviation"], .025)
        self.assertGreater(result["switches"], 30)
        self.assertGreater(result["flight"], .02)
        # Flight must recur during the run, not just once at startup or braking.
        moving = a[(a[:, 1] > .4) & (a[:, 1] < 1.6)]
        airborne = np.sum(moving[:, 11:13], axis=1) == 0
        self.assertGreater(np.count_nonzero(np.diff(airborne.astype(int)) == 1), 3)
        # The recorded candidate must produce the very same closed loop as
        # ZERO_SPRINT, including the approach and final planted steps.
        preset = next(g for _, _, g in rounds.profiles() if g == default_gait(sprint=True))
        np.testing.assert_array_equal(run(self.robot, "walk", limit=12, gait=preset), a)

    def test_sprint_recovers_at_multiple_phases_before_braking(self):
        # Always replay all 56 original cases, independent of the current cadence.
        for case in ("forward", "back", "sideL", "sideR"):
            for offset in range(14):
                start = SPRINT_PUSH_TIME + offset / HZ
                with self.subTest(case=case, start=start):
                    applied = []
                    a = run(self.robot, "sprint", push=CASES[case][3], push_start=start, limit=12,
                            trace=lambda d: applied.append(d.xfrc_applied[1, :2].copy()))
                    first = round(3.6 * HZ) + offset
                    self.assertTrue(.5 < a[first, 1] < 1.5)
                    expected = np.zeros_like(applied)
                    expected[first:first + 5] = CASES[case][3]
                    np.testing.assert_array_equal(applied, expected)
                    result = summarize("sprint", a)
                    self.assertTrue(result["passed"], result)
                    self.assertLess(result["arrival"], 7.6)

    def test_push_replay_compares_the_same_failed_phase_before_and_after(self):
        entries = list(rounds.profiles())
        sprint = next(i for i, (_, _, g) in enumerate(entries) if g == default_gait(sprint=True))
        old = entries[rounds.SPRINT_BASELINE][2]
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(rounds, "PUSH_DIRECTIONS", ("back",)), \
                patch.object(rounds, "PUSH_TICKS", 7):
            path = Path(directory)
            sweep = rounds.push_replays(self.robot, path, sprint, old, {})
            for profile in (rounds.SPRINT_BASELINE, sprint):
                key = f"push-{profile}-back-6"
                result = sweep["results"][key]
                self.assertAlmostEqual(result["pushStart"], 3.72)
                self.assertEqual(result["force"], (-.5, 0))
                self.assertEqual(result["passed"], profile == sprint)
                self.assertEqual(result["fell"], profile == rounds.SPRINT_BASELINE)
                self.assertEqual((path / f"{key}.bin").stat().st_size, result["bytes"])

    def test_stand_and_squat_return_to_nominal_height(self):
        for task in ("stand", "squat"):
            with self.subTest(task=task):
                a = run(self.robot, task, limit=CASES[task][2])
                result = summarize(task, a)
                self.assertTrue(result["passed"], result)
                self.assertAlmostEqual(a[-1, 3], .117, delta=.004)

    def test_turns_step_in_both_directions(self):
        for task, sign in (("left", 1), ("right", -1)):
            with self.subTest(task=task):
                result = summarize(task, run(self.robot, task, limit=14))
                self.assertTrue(result["passed"], result)
                self.assertAlmostEqual(result["yaw"], sign * 90, delta=10)
                self.assertGreater(result["switches"], 10)

    def test_walk_recovers_after_pushes_at_different_step_phases(self):
        for case in ("forward", "back", "sideL", "sideR"):
            force = CASES[case][3]
            # Sample every control tick over a full stride cycle.
            for offset in range(int(np.ceil(HZ / default_gait()["hz"]))):
                start = 8 + offset / HZ
                with self.subTest(case=case, start=start):
                    applied = []
                    a = run(self.robot, "walk", push=force, push_start=start, limit=50,
                            trace=lambda d: applied.append(d.xfrc_applied[1, :2].copy()))
                    expected = np.zeros_like(applied)
                    first = round(start * HZ)
                    expected[first:first + 5] = force
                    np.testing.assert_array_equal(applied, expected)
                    result = summarize("walk", a)
                    self.assertTrue(result["passed"], result)
                    self.assertLess(result["stopYawPeak"], 16)

    def test_round_history_preserves_falls_and_repairs_incomplete_replays(self):
        entries = list(rounds.profiles())
        adopted = next(entry for entry in entries if entry[2] == default_gait())
        # Round 39 fell during the full walk despite passing a short search trial.
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(rounds, "profiles", return_value=[entries[0], entries[39], adopted]):
            path = Path(directory)
            rounds.rebuild(path)
            state = json.loads((path / "rounds.json").read_text())
            self.assertEqual(state["selected"], 2)
            base, failed, current = state["rounds"]
            self.assertTrue(failed["fell"])
            self.assertIsNone(failed["arrival"])
            self.assertIsNone(failed["stopYawPeak"])
            self.assertGreater(base["arrival"], current["arrival"])
            experiments.record_trial(self.robot, "walk", path / "live.bin", limit=50)
            self.assertEqual((path / "round-2.bin").read_bytes(), (path / "live.bin").read_bytes())
            replay = path / "round-1.bin"
            expected = replay.read_bytes()
            self.assertGreater(len(expected), 0)
            replay.write_bytes(expected[:100])
            rounds.rebuild(path)
            self.assertEqual(replay.read_bytes(), expected)

    def test_viewer_replays_match_telemetry_and_xml_body_order(self):
        with tempfile.TemporaryDirectory() as directory, \
                patch.object(experiments, "RUNS", Path(directory)), \
                patch.dict(CASES, {"walk": CASES["walk"]}, clear=True):
            experiments.batch()
            state = json.loads((Path(directory) / "status.json").read_text())
            self.assertIsNone(state["active"])
            self.assertEqual(set(state["results"]), {"sprint-walk", "zero-walk", "initial-walk"})
            self.assertLess(state["results"]["sprint-walk"]["arrival"], state["results"]["zero-walk"]["arrival"])
            r = state["results"]["zero-walk"]
            frames = np.fromfile(Path(directory) / "zero-walk.bin", dtype="<f4").reshape(-1, r["width"])
            self.assertEqual(len(frames), round(r["seconds"] * HZ))
            trunk = self.robot.body("trunk_base").id
            start = 13 + 7 * trunk
            np.testing.assert_allclose(frames[:, start:start + 3], frames[:, 1:4])
            for part in json.loads(visuals()):
                self.assertLess(part["body"], self.robot.nbody)
                if part["mesh"] == "foot_left":
                    self.assertEqual(self.robot.body(part["body"]).name, "ankle_left")


if __name__ == "__main__":
    unittest.main()
