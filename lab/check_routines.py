"""Screen flat-ground routines, preserving the exact C sources and every clip."""
import argparse
from pathlib import Path
import tempfile

from lab.benchmarks import CASES, REPEATS, evaluate, repeat_group
from lab.history_store import Ledger, search
from lab.routine_metrics import ROUTINES


def screen(title, hypothesis, names, full=False):
    options = dict(hypothesis=hypothesis, seed=None, replay="routines-v1", hz=50, scene="flat",
                   repeats=1, conditions={k:CASES[k].variations if full else CASES[k].variations[:1] for k in names})
    with search(title, options=options, script=__file__) as log, tempfile.TemporaryDirectory() as tmp:
        print(log.id,flush=True)
        for name,values in options["conditions"].items():
            for i,value in enumerate(values):
                path = Path(tmp)/f"trial-{name}-{i}.bin"
                r = evaluate(name,value,replay=path)
                r.update(action=name, reason="动作特征和停稳通过" if r["passed"] else
                         "未停稳或倾角超限" if not r["settled"] or r["tilt"]>=45.84 else "动作特征未达标")
                log.append(path.name,r,path.read_bytes())
                print(name,value, {k:round(v,3) if type(v)==float else v for k,v in r.items()
                      if k not in ("value","bodies","width","scene","pushStart","engine","force","action","seconds","reason","unit","endTilt")}, flush=True)


def verify(label, hypothesis, push_shift=0):
    title = "趣味动作复测 · "+label
    conditions = {name: CASES[name].variations for name in ROUTINES}
    if push_shift:
        title += f" · 施力偏移 {push_shift*20:+d} ms"
        conditions = {k: values[1:] for k,values in conditions.items() if k!="madSpin"}
    ledger = Ledger("behaviors", title=title, options=dict(
        hypothesis=hypothesis, repeats=REPEATS, scene="flat",
        conditions=conditions, pushShiftTicks=push_shift))
    print(ledger.id, title, flush=True)
    report = dict(rows=[], repeats=REPEATS, version=ledger.id, active=False,
                  error=None, archiveId=ledger.id, title=title)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for name, values in conditions.items():
                case = CASES[name]
                row = dict(id=name, title=case.title, group=case.group, policy=None, zero=[])
                report["rows"].append(row)
                for i, value in enumerate(values):
                    group = repeat_group(name, value, False, f"demo-zero-{name}-{i}", Path(tmp), ledger,
                                         push_shift=push_shift)
                    row["zero"].append(group)
                    print(name, value, round(group["score"], 3), round(group["tilt"], 1),
                          [t["passed"] for t in group["repeats"]], flush=True)
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        ledger.finish(report)
    return all(group["passed"] for row in report["rows"] for group in row["zero"])


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("round")
    parser.add_argument("hypothesis")
    parser.add_argument("names",nargs="*")
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--verify",action="store_true",help="Reset three times per condition and seal a full report")
    parser.add_argument("--push-shift",type=int,default=0,help="Separate probe of push conditions shifted by N control ticks")
    args=parser.parse_args()
    if args.push_shift and not args.verify:
        parser.error("--push-shift requires --verify")
    if args.verify:
        if args.names or args.full:
            parser.error("--verify runs a fixed set of conditions")
        raise SystemExit(0 if verify(args.round, args.hypothesis, args.push_shift) else 1)
    screen("趣味动作 · "+args.round,args.hypothesis,args.names or ROUTINES,args.full)
