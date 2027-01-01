"""Deterministic C99 parameter screening. Retain every result and full pose stream."""
import argparse
import ctypes as ct
import json
import itertools
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from lab.benchmarks import evaluate
from lab.history_store import search
from lab.policy import SOURCE
from lab.routine_metrics import ROUTINES


def variants(**ranges):
    return [dict(zip(ranges, params)) for params in itertools.product(*ranges.values())]


def build(folder):
    # Expose a writable copy of the constants only in the host sweep library.
    routine = (SOURCE/"routines.h").read_text()
    fields = re.findall(r'[a-z_]+',routine.split("typedef struct {")[1].split("} routine_gains;")[0])
    names = [name for name in fields if name!="double"]
    code = (SOURCE/"behavior.c").read_text().replace('#include "routines.h"',
            routine.replace('static const routine_gains tricks', 'routine_gains tricks'))
    src = folder/"tune.c"
    src.write_text(code)
    lib = folder/"routines.so"
    subprocess.run(["cc","-std=c99","-pedantic-errors","-O2","-ffp-contract=off","-fno-fast-math",
                    "-fPIC","-dynamiclib" if sys.platform=="darwin" else "-shared","-I"+str(SOURCE),
                    str(SOURCE/"zero.c"),str(src),"-lm","-o",str(lib)],check=True)
    loaded = ct.CDLL(str(lib))
    array = (ct.c_double*len(names)).in_dll(loaded,"tricks")
    return loaded,names,array


def screen(label, hypothesis, action, candidates, values=(0.,), push_shift=0):
    # Multi-time screening first reproduces the hard cases. Preserve the
    # rejected trial and all earlier successes before moving to the next set.
    paired = push_shift in ("paired","triple")
    conditions = []
    for value in values:
        shifts = (-5, -10, 0) if push_shift=="triple" else (-10, 0) if paired else (push_shift,)
        if not value or action=="madSpin":
            shifts = (0,)
        conditions.extend((value, offset) for offset in shifts)
    with tempfile.TemporaryDirectory() as folder:
        lib, fields, params = build(Path(folder))
        base=dict(zip(fields,params))
        options=dict(seed=None, hypothesis=hypothesis, replay="routines-v1", scene="flat", hz=50,
                     action=action, base=base, conditions=conditions, repeats=1, candidates=candidates, stopAtFailure=paired,
                     conditionFields=["direction" if action=="madSpin" else "forceN","pushShiftTicks"])
        with search("趣味动作 · "+label, options=options, script=__file__) as log:
            print(label, log.id,flush=True)
            for i,candidate in enumerate(candidates):
                if set(candidate)-set(fields):
                    raise ValueError(candidate)
                params[:]=list((base|candidate).values())
                for j,(value, offset) in enumerate(conditions):
                    path=Path(folder)/f'trial-{i}-{j}.bin'
                    r=evaluate(action,value,replay=path,library=lib, push_shift=offset)
                    r.update(action=action, params=candidate, reason="动作和停稳通过，待复测" if r["passed"]
                             else "失稳" if not r["settled"] or r["tilt"]>=45.84 else "动作特征未达标")
                    log.append(path.name,r,path.read_bytes())
                    if paired and not r["passed"]:
                        break
                    if r["passed"] and (not paired or j==len(conditions)-1):
                        print(i,value,candidate,round(r["score"],3),round(r["tilt"],1),flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("hypothesis")
    parser.add_argument("action", choices=ROUTINES)
    parser.add_argument("ranges", type=json.loads, help="JSON object mapping parameter names to arrays")
    parser.add_argument("values", type=json.loads, nargs="?", help="Push forces or spin directions")
    parser.add_argument("timing", nargs="?", default="0", help="Shift in ticks, paired for -10 and 0, triple for -5, -10 and 0")
    args = parser.parse_args()
    timing = args.timing if args.timing in ("paired","triple") else int(args.timing)
    values = args.values if args.values is not None else ([1,-1] if args.action=="madSpin" else [0.])
    screen(args.label, args.hypothesis, args.action, variants(**args.ranges), values, timing)
