"""Independent command/lag probes. Do not replace any scores in the standard benchmark."""
from pathlib import Path
import tempfile

from lab.benchmarks import CASES, REPEATS, repeat_group
from lab.history_store import Ledger

COMMANDS = {"strafe": (.06,-.06,.10,-.10,.15,-.15,.20,-.20),
            "drive": (.135,-.08,.20,.30), "steer": (1.,-1.), "skate": (.3,.5)}


def check(delay):
    title = f"速度指令诊断 · 双方统一延迟 {20*delay} ms"
    ledger = Ledger("behaviors", title=title, options=dict(repeats=REPEATS, delayTicks=delay, commands=COMMANDS,
                    hypothesis="仅改变控制延迟或指令幅度，观察双脚接触和速度。独立于主测。"))
    print(ledger.id, title, flush=True)
    report = dict(rows=[], repeats=REPEATS, version=ledger.id, active=False, error=None, archiveId=ledger.id, title=title)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for name, values in COMMANDS.items():
                case = CASES[name]
                row = dict(id=name, title=case.title, group=case.group, policy=case.policy)
                for side in ("zero", "official"):
                    row[side] = []
                    for i,value in enumerate(values):
                        key = f"demo-{side}-{name}-{i}"
                        row[side].append(repeat_group(name, value, side == "official", key,
                                                      Path(tmp), ledger, delay_ticks=delay))
                    print(name,side,[(r["value"],round(r["score"],5),r["doubleSupport"],
                        round(r["tilt"],1)) for r in row[side]],flush=True)
                report["rows"].append(row)
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        ledger.finish(report)


if __name__ == "__main__":
    for ticks in (0,1,2):
        check(ticks)
