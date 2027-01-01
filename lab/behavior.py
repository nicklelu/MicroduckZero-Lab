"""ctypes adapter for the C99 command stream and accessory outputs."""
import ctypes as ct
import numpy as np
from lab.policy import JointVector, _library, _Input, _State

ACTIONS = ("hold", "drive", "crouch", "seat", "getup", "pick", "kickL", "kickR",
           "skate", "glide", "spin", "roll", "strikeL", "flamingo", "happyHop", "madSpin",
           "moonwalk", "bow", "running")


class _Command(ct.Structure):
    _fields_ = [("action", ct.c_int32), ("forward", ct.c_double),
                ("lateral", ct.c_double), ("turn", ct.c_double)]


class _Behavior(ct.Structure):
    _fields_ = ([("home", JointVector)] +
                [(k, ct.c_double) for k in ("phase", "speed", "lateral", "turn", "crouch", "seat", "skating")] +
                [("age_us", ct.c_uint64)] +
                [(k, ct.c_int32) for k in ("active", "last", "wheels", "face_down")] +
                [("fallen_us", ct.c_uint32), ("attempts", ct.c_uint32),
                 ("spin_angle", ct.c_double), ("direction", ct.c_double), ("sprint", _State),
                 ("origin_x", ct.c_double), ("origin_y", ct.c_double), ("origin_yaw", ct.c_double)])


class _Response(ct.Structure):
    _fields_ = [("target", JointVector), ("jaw", ct.c_double), ("active", ct.c_int32)]


class Behavior:
    def __init__(self, home, wheels=False, *, library=None):
        self.lib = library if library is not None else _library()
        self.lib.zero_behavior_reset.argtypes = [ct.POINTER(_Behavior), ct.POINTER(ct.c_double), ct.c_int]
        self.lib.zero_behavior_step.argtypes = [ct.POINTER(_Behavior), ct.POINTER(_Input),
                                                ct.POINTER(_Command), ct.c_uint32, ct.POINTER(_Response)]
        self.state, self.output = _Behavior(), _Response()
        if len(home) != 14 or self.lib.zero_behavior_reset(self.state, JointVector(*home), int(wheels)):
            raise ValueError("Invalid equipment or home pose")

    def step(self, dt_us, q, gyro, gravity, action="hold", forward=0., lateral=0., turn=0., *, odometry=None):
        if not 0 < dt_us <= 0xffffffff or len(q) != 14 or len(gyro) != 3 or len(gravity) != 3:
            raise ValueError("Expected a positive uint32 interval and 14+3+3 observations")
        obs = _Input()
        obs.q[:], obs.gyro[:], obs.gravity[:] = q, gyro, gravity
        if odometry is not None:
            obs.x_m, obs.y_m, obs.yaw_rad = odometry
        elif action == "running" or self.state.active == ACTIONS.index("running"):
            raise ValueError("Running requires planar odometry")
        command = _Command(ACTIONS.index(action), forward, lateral, turn)
        if self.lib.zero_behavior_step(self.state, obs, command, dt_us, self.output):
            raise ValueError("Invalid measurement, transition or equipment")
        return np.ctypeslib.as_array(self.output.target).copy(), self.output.jaw, ACTIONS[self.output.active]
