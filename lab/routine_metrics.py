"""Motion signatures from actual 50 Hz full-body simulation samples."""
import numpy as np
from lab.sim import HZ

# Command duration plus a settling window. Spin uses signed direction,
# other entries use a short horizontal disturbance in newtons.
ROUTINES = {
    "flamingo": ("火烈鸟循环", 5),
    "happyHop": ("开心跳跃", 4),
    "madSpin": ("疯狂旋转", 9),
    "moonwalk": ("倒退太空步", 5),
    "bow": ("礼貌鞠躬", 4),
    "running": ("跑步", 12),
}


def spans(mask):
    edge = np.diff(np.r_[0, mask, 0].astype(int))
    return np.flatnonzero(edge == 1), np.flatnonzero(edge == -1)


def longest(mask):
    start, end = spans(mask)
    return int((end-start).max(initial=0))


def signature(name, value, states, feet):
    """Independent of joint commands. Distance and yaw are relative to launch."""
    x, y, z, yaw, tilt, _, _, tip = states[:, :8].T
    x, y = x-x[0], y-y[0]
    angle = float(np.degrees(np.unwrap(yaw)[-1]-yaw[0]))
    radius = float(np.hypot(x,y).max())
    # Each foot: contact with floor, height of sole site, forward coordinate.
    contact = feet[:,:,0].astype(bool)
    height = feet[:,:,1]
    air = ~contact.any(axis=1)
    start, end = spans(air)
    detail = dict(radiusMm=round(radius*1000,2), maxAirMs=longest(air)*20,
                  maxFootMm=np.round(1000*height.max(axis=0),2).tolist())
    stationary = radius < .09
    if name == "flamingo":
        holds = [longest(contact[:,1-i] & ~contact[:,i] & (height[:,i]>.014))/HZ for i in (0,1)]
        score, unit = min(holds), "s"
        passed = score>=.30 and stationary and not air.any()
        detail.update(holds=holds)
    elif name == "happyHop":
        jumps = [(a,b) for a,b in zip(start,end) if a and b<len(z) and b-a>=2 and
                 z[a:b].max()>z[0]+.004 and height[a:b].min(axis=1).max()>.004]
        score, unit = len(jumps), "次"
        # The second flight must be a second jump after landing, not
        # contact chatter on the first touchdown.
        passed = stationary and any(a < HZ <= c and contact[b:c].all(axis=1).any()
                                    for a,b in jumps for c,_ in jumps)
        detail.update(jumpMs=[int((b-a)*20) for a,b in jumps], riseMm=round(float((z.max()-z[0])*1000),2))
    elif name == "madSpin":
        score, unit = angle, "°"
        passed = abs(value*angle-360)<=30 and radius<.12
    elif name == "moonwalk":
        # A gliding foot has to travel backwards close to the floor, not
        # just swing high as in ordinary reverse walking.
        dx = np.diff(feet[:,:,2],axis=0)
        low = np.maximum(height[:-1],height[1:])<.009
        glide = np.sum(np.where(low, np.maximum(-dx,0), 0),axis=0)
        switches = [len(spans(~contact[:,i] & contact[:,1-i])[0]) for i in (0,1)]
        score, unit = -x[-1]*1000, "mm"
        passed = (score>=120 and glide.min()>.05 and min(switches)>=3 and
                  abs(angle)<20 and abs(y[-1])<.06 and height.max()<.025)
        detail.update(slideMm=np.round(1000*glide,2).tolist(), swings=switches)
    elif name == "bow":
        depth = tip[0]-tip
        score, unit = depth.max()*1000, "mm"
        hold = longest((depth>.075) & contact.all(axis=1))/HZ
        passed = hold>=.4 and abs(tip[-1]-tip[0])<.01 and stationary and tip.min()>.025
        detail.update(hold=hold, tipMm=round(float(tip.min()*1000),2))
    elif name == "running":
        mid = np.searchsorted(np.maximum.accumulate(x), [.5,1.5,2.])
        score = HZ/float(mid[1]-mid[0]) if mid[1]<len(x) and mid[1]>mid[0] else 0.
        unit = "m/s"
        flight = sum(int(mid[0]<=a<mid[1]) for a in start)
        passed = mid[2]<len(x) and flight>=3 and score>=.30 and abs(y[-1])<.12 and abs(angle)<20
        detail.update(flights=flight, arrival=float((mid[2]+1)/HZ) if mid[2]<len(x) else None)
    else:
        raise ValueError(name)
    return float(score),unit,bool(passed),detail
