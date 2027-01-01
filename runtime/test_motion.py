"""Regression exercise of the real C bridge in MuJoCo. No robotd or physical servos.

Stand-in for the concurrently running stock policy: Zero's own standing loop.
This checks the wiring, handoff and watchdogs, not a real-board safety envelope.
"""
import ctypes as ct
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import mujoco as mj
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab.sim import model, reset
from lab.policy import Zero

ACTIONS = ("bow","happy-hop","flamingo","mad-spin","moonwalk","running","sprint",
           "walk","squat","kick-left","kick-right")
Joints = ct.c_double*15
Vector = ct.c_double*3


def joints(x):
    return Joints(*x[:9], .12345, *x[9:])


class MotionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        path = Path(tmp.name)/"bridge.so"
        core = ROOT/"components/microduck_zero"
        subprocess.run([os.environ.get("CC","cc"), "-std=c99", "-fPIC", "-shared",
                        "-ffp-contract=off", "-fno-fast-math", "-O2", "-I", core,
                        ROOT/"runtime/motion.c", core/"zero.c", core/"behavior.c",
                        "-lm","-o",path],check=True)
        cls.lib = ct.CDLL(str(path))
        cls.lib.mz_begin.argtypes=[ct.c_int,Joints]
        cls.lib.mz_tick.argtypes=[Joints,Vector,Vector,Vector,ct.c_double,Joints]
        cls.model=model()
        cls.home=cls.model.key("STAND").ctrl.copy()

    def test_native_lease(self):
        for i,name in enumerate(ACTIONS):
            with self.subTest(name=name):
                self.assertEqual(self.lib.mz_action(name.encode()),i)
                d=reset(self.model)
                stock=Zero(self.home,"stand")
                self.assertEqual(self.lib.mz_begin(i,joints(self.home)),0)
                angle = previous = 0.0
                for tick in range(-50,1250):
                    q=d.qpos[7:]
                    gyro=d.sensor("imu_ang_vel").data
                    gravity=-d.xmat[1,6:9]
                    yaw=math.atan2(d.xmat[1,3], d.xmat[1,0])
                    angle += math.remainder(yaw-previous,2*math.pi)
                    previous = yaw
                    original,_=stock.step(20000,q,d.qvel[6:],gyro,gravity,*d.qpos[:2],yaw)
                    targets=joints(original)
                    if tick>=0:
                        # Use a rotated, translated odometer frame.
                        r=self.lib.mz_tick(joints(q),Vector(*gyro),Vector(*gravity),
                                           Vector(5-d.qpos[1],3+d.qpos[0],d.qpos[2]),
                                           yaw+math.pi/2, targets)
                        self.assertEqual(targets[9],.12345)
                        self.assertGreaterEqual(r,0,(tick,d.qpos[:3],gravity))
                        if r==1:
                            self.assertEqual(list(targets),list(joints(original)))
                            break
                    d.ctrl[:]=targets[:9]+targets[10:]
                    mj.mj_step(self.model,d,4)
                    mj.mj_forward(self.model,d)
                else:
                    self.fail("controller did not return to stock")
                self.assertGreater(tick,20)
                self.assertGreater(d.qpos[2],.075)
                if name in ("sprint","walk","running"):
                    self.assertGreater(d.qpos[0],1.95)
                if name=="mad-spin":
                    self.assertGreater(abs(angle), 5.5)
                if name=="moonwalk":
                    self.assertLess(d.qpos[0], -.08)
                print(f"{name}: returned after {tick/50:.2f}s at x={d.qpos[0]:.3f}m")


if __name__=="__main__":
    unittest.main()
