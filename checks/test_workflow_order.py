"""Test the /refresh-orders chronological-order rule on a scratch copy.

Decision 56: weekly files processed out of chronological order must stop the
workflow and name the missing week. Valid late-arriving records must still be
accepted.

The project is copied to a temporary folder (without .git, .venv, or
work/runs), and scripts/refresh_orders.py is run there. The real project,
its raw files, database, and run history are never touched. The copy reuses
the project's .venv through PETAL_VENV_PYTHON.

    python checks/test_workflow_order.py            # delete the scratch copy afterwards
    python checks/test_workflow_order.py --keep     # keep it for inspection

Scenarios (they assume the real project has processed sales_week_01.csv
and not sales_week_02.csv):
  T1  sales_week_03.csv before week 02 -> STOP, names 2026-12-08..14 and sales_week_02.csv
  T2  a file overlapping the cleaned history -> STOP (overlap)
  T3  sales_week_01.csv again -> STOP (already processed)
  T4  sales_week_02.csv in order -> SUCCESS
  T5  sales_week_03.csv after week 02 -> SUCCESS, late 2026-12-08 Tulip record accepted
T1-T3 must leave the scratch project's files unchanged.
"""

import argparse
import csv
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
COPY_ITEMS = ["scripts", "checks", "data", "output", "app.py", ".streamlit", ".gitignore",
              "work/forecasting", "work/purchasing"]
STATE = ["data/clean", "data/petal_and_stem.db", "output", "work/forecasting/forecast_report.md",
         "work/purchasing/order_report.md", "data/raw"]


def remove_tree(path):
    """Delete the scratch copy, including read-only git files on Windows."""
    def make_writable(func, target, _exc):
        os.chmod(target, 0o700)
        func(target)
    shutil.rmtree(path, onexc=make_writable)
    return not path.exists()


def fingerprint(base):
    digest = hashlib.sha256()
    for item in STATE:
        path = base / item
        files = sorted(path.rglob("*")) if path.is_dir() else [path]
        for f in files:
            if f.is_file():
                digest.update(f.relative_to(base).as_posix().encode())
                digest.update(f.read_bytes())
    return digest.hexdigest()[:16]


def refresh(base, sales):
    env = dict(os.environ, PETAL_VENV_PYTHON=str(VENV_PY))
    proc = subprocess.run([sys.executable, "scripts/refresh_orders.py", sales], cwd=base,
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env=env, timeout=900)
    reason = next((l[len("Reason: "):] for l in proc.stdout.splitlines()
                   if l.startswith("Reason: ")), "")
    return proc.returncode, reason, proc.stdout


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep", action="store_true", help="keep the scratch copy")
    args = parser.parse_args()

    real_before = fingerprint(ROOT)
    scratch = Path(tempfile.mkdtemp(prefix="petal_order_test_"))
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name}" + ("" if ok else f"\n       {detail}"))

    try:
        for item in COPY_ITEMS:
            src, dst = ROOT / item, scratch / item
            if src.is_dir():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
            elif src.exists():
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        subprocess.run(["git", "init", "-q", "."], cwd=scratch, check=True)  # for the git-ignore check
        print(f"Scratch copy: {scratch}\n")

        # T1: week 03 before week 02.
        before = fingerprint(scratch)
        code, reason, _ = refresh(scratch, "data/raw/sales_week_03.csv")
        check("T1 week 03 before week 02 stops (exit 2)", code == 2, f"exit {code}: {reason}")
        check("T1 message names the missing week and its file",
              "Missing week: 2026-12-08 to 2026-12-14" in reason and "sales_week_02.csv" in reason
              and "not yet processed" in reason, reason)
        check("T1 scratch project unchanged", fingerprint(scratch) == before)
        print(f"       Reason: {reason}")

        # T2: a file that overlaps sales already in the cleaned history.
        overlap = scratch / "data/raw/sales_test_overlap.csv"
        with open(overlap, "w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(["date", "flower_type", "bunches_sold", "stockout", "recorded_date"])
            for day in range(5, 12):
                for flower in ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]:
                    d = f"2026-12-{day:02d}"
                    writer.writerow([d, flower, 5, "No", d])
        before = fingerprint(scratch)
        code, reason, _ = refresh(scratch, "data/raw/sales_test_overlap.csv")
        check("T2 overlapping file stops (exit 2)", code == 2, f"exit {code}: {reason}")
        check("T2 message explains the overlap",
              "already runs through 2026-12-07" in reason and "2026-12-08" in reason, reason)
        check("T2 scratch project unchanged", fingerprint(scratch) == before)
        print(f"       Reason: {reason}")
        overlap.unlink()

        # T3: week 01 again.
        before = fingerprint(scratch)
        code, reason, _ = refresh(scratch, "data/raw/sales_week_01.csv")
        check("T3 week 01 again stops as already processed",
              code == 2 and "already processed" in reason, f"exit {code}: {reason}")
        check("T3 scratch project unchanged", fingerprint(scratch) == before)

        # T4: week 02 in order.
        code, reason, out = refresh(scratch, "data/raw/sales_week_02.csv")
        check("T4 week 02 in order succeeds", code == 0, f"exit {code}: {reason}")
        print("       " + "\n       ".join(l for l in out.splitlines()
                                          if l.startswith(("WARNING", "  Recommended", "  Estimated",
                                                           "  Forecast", "  Total"))))

        # T5: week 03 after week 02, including the late-arriving 2026-12-08 Tulip record.
        code, reason, out = refresh(scratch, "data/raw/sales_week_03.csv")
        check("T5 week 03 after week 02 succeeds", code == 0, f"exit {code}: {reason}")
        with open(scratch / "data/clean/sales_clean.csv", newline="", encoding="utf-8") as h:
            clean = {(r["date"], r["flower_type"]): r for r in csv.DictReader(h)}
        late = clean.get(("2026-12-08", "Tulip"), {})
        check("T5 late-arriving 2026-12-08 Tulip record accepted from week 03",
              late.get("source_file") == "sales_week_03.csv" and late.get("late_arriving") == "Yes",
              str(late))
        print("       " + "\n       ".join(l for l in out.splitlines()
                                          if l.startswith(("WARNING", "  Recommended", "  Estimated",
                                                           "  Forecast", "  Total"))))
    finally:
        if args.keep:
            print(f"\nScratch copy kept: {scratch}")
        elif remove_tree(scratch):
            print("\nScratch copy removed.")
        else:
            print(f"\nWARNING: could not fully remove the scratch copy: {scratch}")

    check("real project files unchanged by the test", fingerprint(ROOT) == real_before)
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
