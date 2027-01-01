"""Four simulated DACs, one timestamped voice each. No network or speakers."""
import ctypes as ct
from io import BytesIO
import wave

import numpy as np

from lab.policy import _library


class Voice(ct.Structure):
    _fields_ = [("start_us", ct.c_int64), ("duration_us", ct.c_uint32), ("hz", ct.c_double)]


def chorus():
    lib = _library()
    lib.zero_voice_arm.argtypes = [ct.POINTER(Voice), ct.c_int64, ct.c_int64, ct.c_uint32, ct.c_double]
    lib.zero_voice_render.argtypes = [ct.POINTER(Voice), ct.c_int64, ct.c_uint32,
                                      ct.POINTER(ct.c_int16), ct.c_uint32]
    rate = 16000
    tracks, starts = [], []
    # Known clock offsets in this simulation. Deliberately imperfect estimates.
    for i, (offset, error, latency) in enumerate(((0, 0, 8), (17000, -400, 34),
                                                 (-6200, 500, 62), (31000, 200, 18))):
        v = Voice()
        if lib.zero_voice_arm(v, 1100000, offset + error, 440000, 296 + i*37):
            raise ValueError("Invalid voice")
        samples = np.zeros(rate, dtype=np.int16)
        for k in range(0, rate, 160):
            if k * 1000 < latency * rate:
                continue
            ptr = samples[k:].ctypes.data_as(ct.POINTER(ct.c_int16))
            if lib.zero_voice_render(v, 1000000 + k*1000000//rate - offset, rate, ptr, 160):
                raise ValueError("Invalid timing")
        starts.append(float(np.flatnonzero(samples)[0] * 1000 / rate))
        tracks.append(samples)
    buf = BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setparams((1, 2, rate, 0, 'NONE', 'NONE'))
        w.writeframes(np.mean(tracks, axis=0).astype('<i2').tobytes())
    return dict(starts=starts, skewMs=float(np.ptp(starts)), rate=rate), buf.getvalue()
