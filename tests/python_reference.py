"""Frozen Python controller and schedule. Migration tests only, never a fallback."""
import math
import numpy as np

# Approximate static torque offsets divided by the XML servo gain (0.55).
# Includes load sharing at the two soles, and the weight of the head.
TRIM = np.array([0, -.106, -.006, -.104, 0, -.031, -.049, 0, -.004,
                 0, .106, .006, .104, 0])


class ReferenceZero:
    """Joint feedback with either a quiet stance or an alternating gait."""

    def __init__(self, home, stepping=False):
        self.home = home
        self.stepping = stepping

    def __call__(self, t, q, dq, gyro, gravity, move, turn, squat, yaw, lateral):
        if not self.stepping:
            return self.stance(t, q, gyro, gravity, move, squat)
        return self.step(t, q, gyro, gravity, move, yaw, lateral, turn)

    def stance(self, t, q, gyro, gravity, move, squat):
        # Setting move > 0 here replays the initial gait for the regression test.
        target = self.home.copy()
        phase = 2 * math.pi * 2 * (t - 1)
        for j, side in ((0, 1), (9, -1)):
            bend = .24 * max(0, side * math.sin(phase)) * move + .50 * squat
            sweep = side * .14 * math.cos(phase) * move
            target[j + 2] += side * (.5 * bend + sweep)
            target[j + 3] += side * bend
            target[j + 4] += side * (.5 * bend - sweep)
        ctrl = target + TRIM + 2 * (target - q)
        balance = 2 * gravity[0] + .20 * gyro[1]
        ctrl[4] += balance
        ctrl[13] -= balance
        return ctrl

    def step(self, t, q, gyro, gravity, move, yaw, lateral, turn):
        phase = 2 * math.pi * 2.4 * (t - 1)
        s = move * math.sin(phase)
        c = move * math.cos(phase)
        pitch, roll = gravity[0], -gravity[1]
        steer = -.07 * turn if turn else max(-.22, min(.22, .4 * (yaw + 2 * lateral)))
        target = self.home.copy()
        for j, side in ((0, 1), (9, -1)):
            # Roll toward the support leg before flexing the opposite knee.
            bend = .24 * max(0, side * s)
            sweep = 0 if turn else side * .09 * c + .06 * move
            target[j] -= side * steer * c
            target[j + 1] += .03 * s + .11 * c + .6 * roll
            target[j + 2] += side * (.5 * bend + sweep)
            target[j + 3] += side * bend
            target[j + 4] += side * (.5 * bend - sweep)
        ctrl = target + TRIM + 2.6 * (target - q)
        balance = 2.4 * pitch + .22 * gyro[1]
        ctrl[4] += balance
        ctrl[13] -= balance
        ctrl[2] += pitch
        ctrl[11] -= pitch
        return ctrl


class ReferenceTrial:
    """The pre-migration 50 Hz schedule, including the old stopping criteria."""

    def __init__(self, home, task):
        self.policy = ReferenceZero(home, stepping=task in ("walk", "left", "right"))
        self.turn = {"left": 1, "right": -1}.get(task, 0)
        self.moving = self.turn or task in ("walk", "initial")
        self.task = task
        self.stop = None
        self.yaw_avg = 0.

    def step(self, i, q, dq, gyro, gravity, x, y, yaw):
        t = i / 50
        if i:
            self.yaw_avg += .08 * (yaw - self.yaw_avg)
        if self.moving and self.stop is None:
            if (self.turn and self.turn * self.yaw_avg >= 1.42) or (not self.turn and x >= 2):
                self.stop = t
        move = min(1., max(0., (t - 1) / .6)) if self.moving else 0.
        if self.stop is not None:
            move *= max(0., 1 - (t - self.stop) / .6)
        squat = min(1., max(0., min(t - 1, 4 - t))) if self.task == 'squat' else 0.
        targets = self.policy(t, q, dq, gyro, gravity, move, self.turn, squat, self.yaw_avg, y)
        return targets, self.stop is not None and t >= self.stop + 2
