"""Replay actual pre-step observations through both implementations."""
import math
import unittest

import numpy as np

from lab.experiments import CASES
from lab.policy import Zero
from lab.rounds import profiles
from lab.sim import model, reset, run
from tests.python_reference import ReferenceTrial


def sensors(d):
    r = d.xmat[1]
    return (d.qpos[7:].copy(), d.qvel[6:].copy(), d.sensor("imu_ang_vel").data.copy(),
            -r[6:9], d.qpos[0], d.qpos[1], math.atan2(r[3], r[0]))


class MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = model()
        cls.home = cls.m.key("STAND").ctrl.copy()

    def test_all_targets_match_old_python_on_same_closed_loop_inputs(self):
        baseline = next(profiles())[2]
        trials = list(CASES.items()) + [("initial", CASES["walk"])]
        for name, (_, task, limit, push) in trials:
            with self.subTest(trial=name):
                initial = name == "initial"
                reference = ReferenceTrial(self.home, "initial" if initial else task)
                observations = [sensors(reset(self.m))]
                # run() logs the targets issued before each physics step. Its
                # post-step pose is the input for the following control tick.
                actual = run(self.m, task, original=initial, push=push, push_start=8,
                             limit=limit, gait=baseline if task == "walk" and not initial else None,
                             trace=lambda d: observations.append(sensors(d)))
                expected = []
                for i, obs in enumerate(observations[:-1]):
                    angles, finished = reference.step(i, *obs)
                    expected.append(angles)
                    self.assertEqual(finished, i == len(actual) - 1 and task in ("walk", "left", "right"))
                np.testing.assert_allclose(actual[:, -14:], expected, rtol=0, atol=1e-12)

    def test_reset_clears_braking_and_heading_history(self):
        controller = Zero(self.home, "walk")
        obs = sensors(reset(self.m))
        for _ in range(102):
            _, done = controller.step(20000, *obs[:4], 2.2, .1, .5)
        self.assertTrue(done)
        controller.reset(self.home, "left")
        fresh = Zero(self.home, "left")
        for _ in range(120):
            a, done = controller.step(20000, *obs)
            b, _ = fresh.step(20000, *obs)
            self.assertFalse(done)
            np.testing.assert_array_equal(a, b)

    def test_elapsed_time_controls_phase_and_invalid_frame_does_not_advance(self):
        obs = sensors(reset(self.m))
        slow = Zero(self.home, "walk")
        fast = Zero(self.home, "walk")
        for _ in range(90):
            slow.step(20000, *obs)
            fast.step(15000, *obs)
            fast.step(5000, *obs)
        with self.assertRaises(ValueError):
            fast.step(20000, *obs[:2], (0., float('nan'), 0.), *obs[3:])
        with self.assertRaises(ValueError):
            fast.step(0, *obs)
        a, _ = slow.step(20000, *obs)
        b, _ = fast.step(20000, *obs)
        np.testing.assert_allclose(a, b, rtol=0, atol=1e-12)
