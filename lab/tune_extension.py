"""Damped least squares for the last phase of the C99 supine recovery."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from lab import tune_supine as sim
from lab.history_store import search


def residual(raw, x, config):
    """Fit the complete settling trajectory, not the earliest upright frame."""
    a = np.frombuffer(raw, '<f4').reshape(-1, config.frames, 31).astype(float)
    w,i,j,k = a[:,:,13:17].transpose(2,0,1)
    pitch = np.arctan2(2*(w*j-i*k),1-2*(i*i+j*j))
    state = np.dstack([a[:,:,6], a[:,:,8], .45*a[:,:,7], .15*pitch, 3*(a[:,:,3]-.117)])
    # Late deviations catch loss of balance, even during the short screen.
    f = config.tick
    speed=np.linalg.norm(a[:,:,6:9],axis=-1)
    return np.r_[state[:,f:f+10].ravel(), .8*state[:,f+10::2].ravel(),
                 25*np.maximum(0.,speed[:,f:]-.043).ravel(),
                 1.2*np.maximum(0.,abs(pitch[:,f:])-.095).ravel(),
                 .035*state[:,f-1].ravel(), .005*x]


def optimize(args):
    cases=tuple(float(v) for v in args.cases.split(','))
    with TemporaryDirectory() as folder:
        x = sim.prepare(folder, adjust=args.stage)
        if args.initial:
            y=np.asarray(json.loads(Path(args.initial).read_text()),float)
            if y.shape!=x.shape or not np.isfinite(y).all():
                raise ValueError('Parameter shape does not match C array')
            x=y
        if not cases or not set(cases).issubset(sim.initial) or not (36<=args.tick<=args.frames-12):
            raise ValueError('Invalid angles or target tick')
        m=sim.model
        opts=dict(hypothesis=args.title, seed=None, cases=cases, frames=args.frames, width=31,
                  replay='supine-qpos-v1',hz=50,stage=args.stage, tick=args.tick, step=args.step,
                  initial=x.tolist(), rounds=args.rounds, ranges=sim.ADJUST[args.stage],
                  skeleton=dict(parent=m.body_parentid.tolist(),rot=m.body_quat.tolist(),pos=m.body_pos.tolist()))
        limit=sim.ADJUST[args.stage][-1]
        upper = np.full(x.shape,limit)
        if args.stage=='extend':
            upper[3::5]=1.04
        with search(args.title,options=opts,script=__file__) as log, \
                ProcessPoolExecutor(6,mp_context=get_context("fork")) as pool:
            print(log.id,flush=True)
            best=float('inf')
            for g in range(args.rounds):
                idx=0
                def batch(points):
                    nonlocal idx,best,x,scores
                    points=[np.clip(p,-limit,upper).round(7) for p in points]
                    jobs=[(p,cases,args.frames,False) for p in points]
                    vectors=[]
                    for p,(_,metrics,raw) in zip(points,pool.map(sim.evaluate,jobs)):
                        vec=residual(raw,p,args)
                        loss=float(np.linalg.norm(vec))
                        reason='轨迹误差下降，待回归' if loss<best else '未降低末段轨迹误差'
                        log.append(f'try-{g+1}-{idx}.bin',dict(params=p.tolist(),metrics=metrics,
                                   loss=loss,reason=reason),raw)
                        if loss<best:
                            best=loss
                            x=p
                            scores=[v["score"] for v in metrics]
                        vectors.append(vec)
                        idx+=1
                    return np.array(vectors)
                if not g: scores=[]
                base=x.copy()
                delta=np.where(base>0,-args.step,args.step)
                v=batch([base,*(base+np.diag(delta))])
                jac=((v[1:]-v[0])/delta[:,None]).T
                updates=[]
                for damping in (.005,.02,.1,.5):
                    normal=np.einsum("ki,kj->ij",jac,jac)+np.eye(x.size)*damping**2
                    dx=np.linalg.solve(normal,-np.einsum("ki,k->i",jac,v[0]))
                    dx=dx/max(1,np.max(abs(dx))/(2.5 if args.stage=="track" else .22))
                    updates.extend(base+dx*k for k in (1.,.5,.2))
                batch(updates)
                print(g+1,round(best,6),scores,x.tolist(),flush=True)
                if np.array_equal(x,base):
                    args.step*=.3


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('title')
    parser.add_argument('--stage',choices=sim.ADJUST,default='extend')
    parser.add_argument('--cases',default='0')
    parser.add_argument('--tick',type=int,default=49)
    parser.add_argument('--frames',type=int,default=80)
    parser.add_argument('--step',type=float,default=.001)
    parser.add_argument('--rounds',type=int,default=12)
    parser.add_argument('--initial')
    optimize(parser.parse_args())
