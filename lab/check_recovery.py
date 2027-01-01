"""Extra recovery tests in a sealed batch. Never change the primary benchmark or scores."""
import argparse
from pathlib import Path
import tempfile

from lab.history_store import Ledger, STORE

EXTRA = (-.025, .025, -.075, .075, -.125, .125, -.15, .15)


MIDPOINTS = tuple(i / 80 for i in range(-11, 12, 2))


def check(title, actions, *, extended=False, probe=None, store=STORE):
    from lab.benchmarks import ANGLES, CASES, REPEATS, repeat_group
    angles = probe if probe is not None else EXTRA if extended else ANGLES
    ledger = Ledger("behaviors", store=store, title=title, options={"angles": angles, "actions": actions,
                    "extended": extended, "official": True, "repeats": REPEATS})
    print(ledger.id, flush=True)
    report = dict(rows=[],repeats=REPEATS, version=ledger.id, active=False, error=None, archiveId=ledger.id)
    try:
        with tempfile.TemporaryDirectory() as directory:
            for name in actions:
                case = CASES[name]
                row = dict(id=name, title=case.title, group=case.group, policy=case.policy)
                for side in ("zero", "official"):
                    records = []
                    for i, angle in enumerate(angles):
                        key = f"demo-{side}-{name}-{i}"
                        records.append(repeat_group(name, angle, side == "official",
                                                    key, Path(directory), ledger))
                    row[side] = records
                    print(name, side, [r["score"] for r in records], flush=True)
                report["rows"].append(row)
    except BaseException as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        ledger.finish(report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title")
    parser.add_argument("actions", nargs="+", choices=["back", "front", "wheel"])
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--extended", action="store_true")
    options.add_argument("--midpoints", action="store_true")
    options.add_argument("--all-angles", action="store_true")
    args = parser.parse_args()
    from lab.benchmarks import ANGLES
    probe = ANGLES + EXTRA + MIDPOINTS if args.all_angles else MIDPOINTS if args.midpoints else None
    check(args.title, args.actions, extended=args.extended, probe=probe)
