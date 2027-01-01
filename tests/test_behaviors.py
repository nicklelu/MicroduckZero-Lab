"""Closed-loop coverage of the public command stream and measured outcomes."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave
from io import BytesIO

import numpy as np

from lab.arena import HOME, MODEL, arena
from lab.behavior import Behavior
from lab.benchmarks import CASES, evaluate, metrics, request
from lab.check_recovery import EXTRA, MIDPOINTS
from lab.drive import simulate
from lab.reference import Reference
from lab.routine_metrics import ROUTINES
from lab.voice import chorus


class StreamTests(unittest.TestCase):
    def test_routines_are_edge_triggered_and_require_flat_feet(self):
        sample = (20000, HOME, [0]*3, [0,0,-1])
        wheels = Behavior(HOME, wheels=True)
        for action in ROUTINES:
            with self.subTest(action=action), self.assertRaises(ValueError):
                wheels.step(*sample, action, odometry=(0,0,0))
        control = Behavior(HOME)
        self.assertEqual(control.step(*sample, "bow")[2], "bow")
        # A second held request cannot interrupt or restart a one-shot.
        held = [control.step(*sample, "happyHop")[2] for _ in range(125)]
        self.assertEqual(held[0], "bow")
        self.assertEqual(held[-20:], ["hold"]*20)
        control.step(*sample)
        self.assertEqual(control.step(*sample, "happyHop")[2], "happyHop")

    def test_running_brakes_relative_to_launch_or_on_stalled_odometry(self):
        sample = (20000, HOME, [0]*3, [0,0,-1])
        control = Behavior(HOME)
        with self.assertRaises(ValueError):
            control.step(*sample, "running")
        pose = (10.,-3.,np.pi/2)
        control.step(*sample, "running", odometry=pose)
        self.assertFalse(control.state.sprint.braking)
        control.step(*sample, odometry=(10.,-.99,np.pi/2))
        self.assertTrue(control.state.sprint.braking)
        control = Behavior(HOME)
        control.step(*sample, "running", odometry=pose)
        for _ in range(560):
            active = control.step(*sample, odometry=pose)[2]
        self.assertEqual(active, "hold")

    def test_one_jump_with_contact_chatter_cannot_count_as_two(self):
        log, feet = np.zeros((200,11)), np.zeros((200,2,3))
        log[:,2] = .117
        feet[:,:,0] = 1
        def jump(t):
            log[t:t+3,2] += .01
            feet[t:t+3,:,0] = 0
            feet[t:t+3,:,1] = .01
        jump(26)
        jump(30)
        self.assertFalse(metrics("happyHop",0.,log,[],[],feet=feet)["passed"])
        jump(76)
        self.assertTrue(metrics("happyHop",0.,log,[],[],feet=feet)["passed"])

    def test_supine_retry_keeps_total_time_but_fails_one_rise_rule(self):
        # Same recovery trace, different command history. Neither a successful
        # late retry nor merely entering the upright envelope once can pass.
        log = np.zeros((325,11))
        log[:,2] = .117
        log[:45,4] = 1.56
        log[48,6] = .055
        once = metrics("back",0.,log,[],[],attempts=1)
        self.assertTrue(once["passed"])
        self.assertEqual(once["score"], .98)
        self.assertEqual(once["stableFrom"], 1.)
        retry = metrics("back",0.,log,[],[],attempts=2)
        self.assertFalse(retry["passed"])
        self.assertTrue(retry["recovered"])
        self.assertEqual(retry["score"], once["score"])
        self.assertNotIn("attempts", metrics("back",0.,log,[],[]))

    def test_velstand_receives_signed_lateral_commands_until_release(self):
        with patch("lab.reference.session") as lookup:
            network, scale = unittest.mock.Mock(), .5
            network.run.return_value = [np.zeros((1,14))]
            lookup.return_value = network, scale
            policy = Reference("velstand")
            for value in CASES["strafe"].variations:
                for tick in (-1, 0, 124, 125):
                    policy.step(HOME, np.zeros(14), [0]*3, [0,0,-1], tick,
                                request("strafe", value, tick))
                    obs = network.run.call_args.args[1]["obs"]
                    self.assertEqual(obs.shape, (1,61))
                    np.testing.assert_allclose(obs[0,48:51], [0,value if 0 <= tick < 125 else 0,0])

    def test_equipment_gate_and_rejected_frame_are_atomic(self):
        control = Behavior(HOME)
        start = bytes(control.state)
        sample = (20000, HOME, [0, 0, 0], [0, 0, -1])
        with self.assertRaises(ValueError):
            control.step(*sample, "skate", .2)
        with self.assertRaises(ValueError):
            control.step(*sample, "drive", float('nan'))
        self.assertEqual(bytes(control.state), start)
        self.assertEqual(control.step(*sample, "seat")[2], "seat")
        with self.assertRaises(ValueError):
            control.step(*sample, "kickL")
        equipped = Behavior(HOME, True)
        with self.assertRaises(ValueError):
            equipped.step(*sample, "drive", .1)
        self.assertEqual(equipped.step(*sample, "skate", .2)[2], "skate")
        self.assertEqual(equipped.step(*sample, "glide")[2], "glide")

    def test_held_kick_does_not_repeat_and_idle_detects_a_fall(self):
        control = Behavior(HOME)
        sample = (20000, HOME, [0, 0, 0], [0, 0, -1])
        actions = [control.step(*sample, "kickL")[2] for _ in range(60)]
        self.assertEqual(actions[0], "kickL")
        self.assertEqual(actions[-25:], ["hold"]*25)
        for _ in range(24):
            self.assertEqual(control.step(20000, HOME, [0]*3, [-1,0,0])[2], "hold")
        self.assertEqual(control.step(20000, HOME, [0]*3, [-1,0,0])[2], "getup")

    def test_four_synthesized_calls_share_the_group_clock(self):
        metrics, audio = chorus()
        self.assertEqual(len(metrics["starts"]), 4)
        self.assertLess(max(abs(t-100) for t in metrics["starts"]), 1)
        self.assertLessEqual(metrics["skewMs"], 1)
        with wave.open(BytesIO(audio)) as f:
            data = np.frombuffer(f.readframes(f.getnframes()), "<i2")
            self.assertEqual(f.getframerate(), metrics['rate'])
            self.assertGreater(np.max(np.abs(data)), 1000)
            self.assertFalse(np.any(data[:1200]))
            self.assertFalse(np.any(data[-1600:]))

    def test_bad_joystick_history_is_rejected_before_simulation(self):
        for samples in ([[0,0,0]]*10, [[0,0,2]]*125, [[float('nan'),0,0]]*125):
            with self.assertRaises(ValueError):
                simulate(samples)


@unittest.skipUnless((MODEL/"assets/tire.stl").is_file(), "python -m lab.fetch_assets --behaviors required")
class FullBodyTests(unittest.TestCase):
    def test_glide_recovers_from_forward_push_at_intermediate_phase(self):
        # The first faster glide (S29) tipped over backwards at this phase,
        # despite passing at both 0.5 and 0.7 s.
        result = evaluate("moonwalk", .25, push_shift=-5)
        self.assertTrue(result["passed"], result)
        self.assertLess(result["tilt"], 10)

    def test_early_push_during_takeoff_glide_or_bow(self):
        # These failed when the original 0.7 s impulse moved forward by 0.2 s.
        for name, force in (("happyHop",-.25),("moonwalk",-.25),("bow",.25)):
            with self.subTest(action=name), tempfile.TemporaryDirectory() as tmp:
                r = evaluate(name, force, replay=Path(tmp)/"early.bin", push_shift=-10)
                self.assertEqual(r["pushStart"], 1.5)  # Includes 1 s standing lead-in.
                self.assertTrue(r["passed"], r)

    def test_six_routines_complete_on_flat_ground_and_stop(self):
        for name in ROUTINES:
            for value in CASES[name].variations:
                with self.subTest(name=name, value=value):
                    result = evaluate(name, value)
                    self.assertTrue(result["settled"] and result["passed"], result)
                    if name == "running":
                        self.assertGreaterEqual(result["flights"], 3)
                        self.assertGreater(result["score"], .415)
                    if value==0:
                        # Measured on physical samples, independent of replay speed.
                        # S15 lifted the lower foot to 52 mm, raised the body
                        # 10 mm, glided 153 mm and bowed 131 mm.
                        if name=="flamingo":
                            self.assertGreater(min(result["maxFootMm"]), 55)
                            self.assertLess(result["settleTime"], 3.8)
                        elif name=="happyHop":
                            self.assertEqual(len(result["jumpMs"]), 2)
                            self.assertGreater(result["riseMm"], 13)
                            self.assertLess(result["settleTime"], 1.94)
                        elif name=="moonwalk":
                            self.assertGreater(result["score"], 155)
                            self.assertLess(result["settleTime"], 2.5)
                        elif name=="bow":
                            self.assertGreater(result["score"], 150)
                            self.assertLess(result["settleTime"], 1.5)
                        elif name=="running":
                            self.assertLess(result["arrival"], 6.5)
                    elif name=="madSpin":
                        self.assertAlmostEqual(value*result["score"], 360, delta=2)
                        self.assertLess(result["settleTime"], 5.)

    def test_joystick_forward_then_release(self):
        frames = np.frombuffer(simulate([[1,0,0]]*125), dtype="<f4").reshape(250,-1)
        self.assertGreater(frames[-1,1], .2)
        self.assertLess(np.max(np.abs(frames[-20:,6:9])), .05)

    def test_sit_return_and_bidirectional_recovery(self):
        for name in ("seat", "back", "front", "wheel"):
            with self.subTest(name=name):
                result = evaluate(name, 0)
                self.assertTrue(result["settled"], result)
                self.assertTrue(result["passed"], result)
        for angle in CASES["front"].variations[1:]:
            with self.subTest(angle=angle):
                result = evaluate("front", angle)
                self.assertTrue(result["passed"], result)
                self.assertLess(result["score"], 4.)

    def test_supine_single_rise_on_all_25_angles_and_mean_under_one_second(self):
        times = []
        for angle in CASES["back"].variations + EXTRA + MIDPOINTS:
            with self.subTest(angle=angle):
                result = evaluate("back", angle)
                self.assertTrue(result["passed"], result)
                self.assertEqual(result["attempts"], 1)
                self.assertLessEqual(result["score"], 1.30)
                times.append(result["score"])
        self.assertEqual(len(times), 25)
        self.assertLess(np.mean(times), 1.)

    def test_late_phase_optimizer_replays_match_public_command_stream(self):
        from lab import tune_supine as search
        with tempfile.TemporaryDirectory() as folder:
            x = search.prepare(folder, adjust="settle")
            _, results, raw = search.evaluate((x, (-.0875, .1375), 100, False))
            frames = np.frombuffer(raw, "<f4").reshape(2,100,31)
            for i, screen in enumerate(results):
                path = Path(folder)/f"trial-{i}.bin"
                full = evaluate("back", screen["value"], replay=path)
                self.assertEqual(screen["attempts"], full["attempts"])
                self.assertEqual(screen["score"], full["score"])
                expected = np.fromfile(path, "<f4").reshape(-1,full["width"])
                np.testing.assert_allclose(frames[i,:,:13], expected[:100,:13], atol=1e-6)

    def test_sliding_object_without_large_heading_change(self):
        # Ball settings hit the block but move it too little. A previous strong
        # strike reached the target at the cost of a near quarter-turn.
        for offset in (0., -.005):
            with self.subTest(offset=offset):
                result = evaluate("kickBox", offset)
                self.assertTrue(result["hit"] and result["settled"], result)
                self.assertGreater(result["transport"], .2)
                self.assertLess(abs(result["yaw"]), 30)
                self.assertTrue(result["passed"], result)

    def test_contacts_and_passive_rolling_are_measured(self):
        for name in ("kickL", "kickR", "pick", "carry", "skate", "spin", "roll"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as folder:
                path = Path(folder)/"trial.bin"
                result = evaluate(name, CASES[name].variations[0], replay=path)
                self.assertTrue(result["passed"], result)
                a = np.fromfile(path, dtype="<f4").reshape(-1, result["width"])
                self.assertEqual(len(a), round(50*result["seconds"]))
                self.assertTrue(np.isfinite(a).all())
                if name == "carry":
                    obj = 13 + 7*result["bodies"].index("block")
                    self.assertLess(a[0,obj+2], .01)
                    self.assertGreater(a[-1,obj+2], .15)
                    self.assertGreater(a[-1,obj]-a[194,obj], .05)
                if name == "skate":
                    self.assertEqual(arena("rollers").nu, 14)
                    self.assertGreater(a[-1,1]-a[200,1], .05)
                if name == "roll":
                    self.assertGreater(a[:,5].max(), 3.)

    def test_failures_and_missing_references_remain_visible(self):
        with self.assertRaises(ValueError):
            evaluate("roll", 0, reference=True)
        # A miss must not score just for returning the robot to standing.
        miss = evaluate("kickL", .4)
        self.assertFalse(miss["passed"])
        self.assertLess(miss["score"], .01)
