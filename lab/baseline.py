"""Optional reference only. No ONNX import in the Zero controller."""
import numpy as np
from lab.policy import JOINTS


class Alpha:
    def __init__(self, home, path, task):
        import onnxruntime as ort
        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        self.session = ort.InferenceSession(str(path), options, providers=['CPUExecutionProvider'])
        meta = self.session.get_modelmeta().custom_metadata_map
        if tuple(meta['joint_names'].split(',')) != JOINTS or self.session.get_inputs()[0].shape != [1, 61]:
            raise ValueError('Expected Alpha 61-input walking or standing policy')
        self.task = task
        self.elapsed_us = 0
        self.stop = None
        self.yaw_avg = 0.
        self.home = np.round(home, 4)
        self.previous = np.zeros(14)
        self.scale = float(meta['action_scale'])

    def step(self, dt_us, q, dq, gyro, gravity, x, y, yaw):
        """Command schedule used only for the 50 Hz Alpha comparison."""
        t = self.elapsed_us / 1_000_000
        if self.elapsed_us:
            self.yaw_avg += .08 * (yaw - self.yaw_avg)
        self.elapsed_us += dt_us
        turn = {"left": 1, "right": -1}.get(self.task, 0)
        moving = turn or self.task == "walk"
        if moving and self.stop is None:
            if (turn and turn * self.yaw_avg >= 1.18) or (not turn and x >= 2):
                self.stop = t
        move = min(1., max(0., (t - 1) / .6)) if moving else 0.
        if self.stop is not None:
            move *= max(0., 1 - (t - self.stop) / .6)
        squat = min(1., max(0., min(t - 1, 4 - t))) if self.task == "squat" else 0.

        command = np.zeros(13)
        if turn:
            command[2] = 1.5 * turn * move
        else:
            command[0] = .3 * move
            command[2] = np.clip(-1.5 * self.yaw_avg - 2 * y, -1., 1.) * move
        # Body z command in the 6D body-pose block after twist and head.
        command[9] = -.005 * squat
        obs = np.concatenate((gyro, gravity, q - self.home, dq, self.previous, command))
        self.previous = self.session.run(['actions'], {'obs': obs[None].astype('f')})[0][0]
        return self.home + self.previous * self.scale, self.stop is not None and t >= self.stop + 2
