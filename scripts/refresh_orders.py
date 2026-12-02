"""Petal & Stem weekly refresh workflow: /refresh-orders <sales-file>.

Connects the existing, verified scripts into one repeatable run:

   1. Validate the input sales file and find its inventory snapshot
   2. Profile the new raw data                    checks/profile_data.py
   3. Clean and validate the new records          scripts/clean_data.py, checks/validate_clean_data.py
   4. Merge into the cleaned history and apply    (done by clean_data.py, rules C5/C6)
      owner review decisions                      scripts/apply_reviews.py
   5. Seven-day demand forecast                   scripts/forecast_demand.py
   6. Purchasing recommendations and risks        scripts/recommend_orders.py
   7. Independent verification                    checks/verify_forecast.py, checks/verify_orders.py
   8. Update SQLite only if all checks pass       scripts/update_database.py, checks/verify_database.py
   9. Verify the dashboard shows the new results  checks/verify_dashboard.py (project .venv)
  10. Save a detailed run log                     work/runs/<run-id>/run_log.md

Safety (decisions.md):
- Weekly files must be processed in chronological order (Decision 56).
  A missing week or an overlapping file stops the run before any change,
  and the message names the missing dates and covering file. Late-arriving
  records dated before the file's reporting period are still accepted.
- Raw files are never modified. SHA-256 of every file in data/raw/ is
  checked before and after the run.
- Before any step changes a file, a restore point of the cleaned history,
  outputs, reports, and database is saved. If any step fails, everything is
  restored, so the last verified state is kept (Decision 35, Decision 53).
- The injected-issue answer key is never read.
- Raw data is only ever parsed as data. Nothing in it is executed or
  followed as an instruction.
- Cloud MySQL updates and publication are never performed here. They need
  separate owner approval (Decision 21).

Exit codes: 0 = verified and stored, 2 = stopped safely (state restored),
1 = unexpected error (state restored if possible).

    python scripts/refresh_orders.py data/raw/sales_week_01.csv
"""

import argparse
import csv
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean" / "sales_clean.csv"
PROCESSED = ROOT / "data" / "clean" / "processed_files.csv"
DB = ROOT / "data" / "petal_and_stem.db"
RUNS = ROOT / "work" / "runs"
LOCK = RUNS / ".refresh.lock"
# Python of the project virtual environment (runs the dashboard check). PETAL_VENV_PYTHON
# overrides it, so tests on a scratch copy can reuse the project's environment.
VENV_PY = Path(os.environ.get(
    "PETAL_VENV_PYTHON", ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")))

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
SALES_FIELDS = ["date", "flower_type", "bunches_sold", "stockout", "recorded_date"]

# Files a run may change. They are saved before the run and restored on failure.
STATE_FILES = [
    "data/clean/sales_clean.csv",
    "data/clean/sales_exceptions.csv",
    "data/clean/processed_files.csv",
    "data/petal_and_stem.db",
    "output/demand_forecast.csv",
    "output/order_recommendations.csv",
    "output/order_plan_daily.csv",
    "work/forecasting/forecast_report.md",
    "work/purchasing/order_report.md",
]
# Copied into each successful run folder for later comparison.
RESULT_FILES = [
    "output/demand_forecast.csv",
    "output/order_recommendations.csv",
    "output/order_plan_daily.csv",
    "work/forecasting/forecast_report.md",
    "work/purchasing/order_report.md",
    "data/clean/processed_files.csv",
]


class Stop(Exception):
    """A critical check failed; the run stops and state is restored."""


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def parse_date(text):
    try:
        return date.fromisoformat(text) if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text or "") else None
    except ValueError:
        return None


def rel(path):
    return Path(path).resolve().relative_to(ROOT).as_posix()


def raw_fingerprints():
    return {p.name: sha256(p) for p in sorted(RAW.glob("*")) if p.is_file()}


class Run:
    def __init__(self, sales_path):
        self.sales = sales_path
        self.started = datetime.now()
        self.id = f"{self.started:%Y-%m-%dT%H%M%S}_{sales_path.stem}"
        self.dir = RUNS / self.id
        self.logs = self.dir / "logs"
        self.restore_dir = self.dir / "restore_point"
        self.steps = []
        self.warnings = []
        self.status = "RUNNING"
        self.stop_reason = None
        self.inventory = None
        self.before = {}
        self.after = {}
        self.restore_actions = []
        self.raw_before = {}
        self.raw_after = {}

    # ------------------------------------------------------------ steps

    def record(self, number, name, status, started, inputs=(), outputs=(), details=(),
               command=None, exit_code=None, log_file=None):
        self.steps.append({
            "number": number, "name": name, "status": status,
            "seconds": round(time.time() - started, 1), "inputs": list(inputs),
            "outputs": list(outputs), "details": list(details), "command": command,
            "exit_code": exit_code, "log_file": log_file,
        })
        print(f"[{status}] Step {number}: {name}")
        for line in details:
            print(f"         {line}")

    def run_script(self, number, name, script, args=(), inputs=(), outputs=(), python=None,
                   detail_filter=None):
        python = python or sys.executable
        command = [str(python), script, *[str(a) for a in args]]
        started = time.time()
        proc = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=900)
        self.logs.mkdir(parents=True, exist_ok=True)
        log_file = self.logs / f"step_{number}_{Path(script).stem}.txt"
        log_file.write_text(f"$ {' '.join(command)}\n(exit code {proc.returncode})\n\n"
                            f"{proc.stdout}\n{proc.stderr}", encoding="utf-8")
        lines = [l for l in proc.stdout.splitlines() if l.strip()]
        details = [l.strip() for l in lines if detail_filter is None or detail_filter(l)]
        status = "PASS" if proc.returncode == 0 else "FAIL"
        if proc.returncode != 0 and lines:
            details = details + [f"Last output: {lines[-1].strip()}"]
        self.record(number, name, status, started, inputs, outputs, details,
                    command=f"python {script} {' '.join(str(a) for a in args)}".strip(),
                    exit_code=proc.returncode, log_file=rel(log_file))
        if proc.returncode != 0:
            raise Stop(f"Step {number} ({name}) failed: {(lines or ['no output'])[-1].strip()}")
        return proc.stdout

    # ------------------------------------------------------------ restore point

    def save_restore_point(self):
        self.restore_dir.mkdir(parents=True, exist_ok=True)
        manifest = {}
        for item in STATE_FILES:
            src = ROOT / item
            if src.exists():
                dst = self.restore_dir / item
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                manifest[item] = sha256(src)
            else:
                manifest[item] = None
        (self.restore_dir / "manifest.json").write_text(json.dumps(manifest, indent=2),
                                                         encoding="utf-8")
        self.restore_manifest = manifest

    def restore(self):
        manifest = getattr(self, "restore_manifest", None)
        if manifest is None:
            return
        for item, digest in manifest.items():
            target = ROOT / item
            if digest is None:
                if target.exists():
                    target.unlink()
                    self.restore_actions.append(f"removed {item} (did not exist before the run)")
            elif not target.exists() or sha256(target) != digest:
                shutil.copy2(self.restore_dir / item, target)
                ok = sha256(target) == digest
                self.restore_actions.append(f"restored {item} ({'verified' if ok else 'MISMATCH'})")
        if not self.restore_actions:
            self.restore_actions.append("no files had changed; nothing to restore")

    def restored_ok(self):
        return not getattr(self, "restore_failed", False) and             not any("MISMATCH" in a for a in self.restore_actions)

    # ------------------------------------------------------------ metrics

    def db_metrics(self):
        if not DB.exists():
            return {}
        conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
        try:
            row = conn.execute("SELECT run_id, history_end_date, loaded_at FROM workflow_runs "
                               "WHERE status = 'verified' ORDER BY history_end_date DESC, "
                               "loaded_at DESC LIMIT 1").fetchone()
            if not row:
                return {}
            agg = conn.execute(
                "SELECT SUM(recommended_bunches), SUM(estimated_order_cost), "
                "SUM(forecast_demand_7d), SUM(expected_waste_existing), "
                "SUM(expected_waste_new_order), SUM(expected_waste_total), "
                "SUM(pre_delivery_shortage), SUM(CASE WHEN days_between_cycles > 0 THEN 1 ELSE 0 END), "
                "MIN(forecast_start), MAX(forecast_end), MIN(snapshot_date) "
                "FROM order_recommendations WHERE history_end_date = ?", (row[1],)).fetchone()
            per_flower = conn.execute(
                "SELECT flower_type, recommended_bunches, estimated_order_cost, forecast_demand_7d, "
                "current_inventory, expected_waste_total, delivery_date FROM order_recommendations "
                "WHERE history_end_date = ?", (row[1],)).fetchall()
            history = conn.execute("SELECT COUNT(*) FROM sales_clean").fetchone()[0]
        finally:
            conn.close()
        return {
            "run_id": row[0], "history_end_date": row[1], "loaded_at": row[2],
            "recommended_bunches": int(agg[0]), "estimated_cost": round(float(agg[1]), 2),
            "forecast_demand": round(float(agg[2]), 2),
            "waste_existing": round(float(agg[3]), 2), "waste_new_order": round(float(agg[4]), 2),
            "waste_total": round(float(agg[5]), 2),
            "pre_delivery_shortage": round(float(agg[6]), 2),
            "flowers_with_between_cycle_risk": int(agg[7]),
            "forecast_start": agg[8], "forecast_end": agg[9], "snapshot_date": agg[10],
            "cleaned_history_records": history,
            "per_flower": {r[0]: {"order": int(r[1]), "cost": round(float(r[2]), 2),
                                  "demand": round(float(r[3]), 2),
                                  "in_stock": round(float(r[4]), 2),
                                  "waste": round(float(r[5]), 2), "delivery": r[6]}
                           for r in per_flower},
        }


# ------------------------------------------------------------------ step 1

def reporting_period(dates):
    """Unbroken run of sale dates ending at the latest date.

    Late-arriving or resent records dated before a gap fall outside the period,
    so they never affect the chronological-order check.
    """
    present = set(dates)
    latest = max(present)
    start = latest
    while start - timedelta(days=1) in present:
        start -= timedelta(days=1)
    return start, latest


def check_chronological_order(path, start, latest, history_end):
    """Decision 56: stop if a weekly file is processed out of chronological order."""
    expected = history_end + timedelta(days=1)
    if start == expected:
        return
    if start <= history_end:
        raise Stop(f"Out of chronological order: {path.name} covers {start} to {latest}, but the "
                   f"cleaned history already runs through {history_end}. The next weekly file "
                   f"must start on {expected} (Decision 56).")
    gap_end = start - timedelta(days=1)
    processed = set()
    if PROCESSED.exists():
        processed = {r["file_name"] for r in read_csv(PROCESSED)[1]}
    covering = []
    for other in sorted(RAW.glob("sales_*.csv")):
        if other.name in (path.name, "sales_history.csv"):
            continue
        other_dates = [d for d in (parse_date(r.get("date", "")) for r in read_csv(other)[1]) if d]
        if not other_dates:
            continue
        o_start, o_end = reporting_period(other_dates)
        if o_start <= gap_end and o_end >= expected:
            status = "already processed" if other.name in processed else "not yet processed"
            covering.append(f"{other.name} ({o_start} to {o_end}, {status})")
    which = "; ".join(covering) if covering else "no sales file in data/raw/ covers these dates"
    days = (gap_end - expected).days + 1
    raise Stop(f"Out of chronological order: the cleaned history ends {history_end}, but "
               f"{path.name} starts {start}. Missing week: {expected} to {gap_end} ({days} days). "
               f"Covering file: {which}. Process the missing week first (Decision 56).")


def validate_input(run):
    started = time.time()
    path = run.sales
    details = []
    if not path.exists():
        raise Stop(f"sales file not found: {path}")
    try:
        path.resolve().relative_to(RAW.resolve())
    except ValueError:
        raise Stop(f"sales file must be in data/raw/: {path}")
    if path.suffix.lower() != ".csv" or not path.name.startswith("sales_"):
        raise Stop(f"expected a sales_*.csv file, got {path.name}")

    header, rows = read_csv(path)
    missing = [c for c in SALES_FIELDS if c not in header]
    if missing:
        raise Stop(f"required columns missing from {path.name}: {', '.join(missing)}")
    if not rows:
        raise Stop(f"{path.name} contains no records")
    details.append(f"{path.name}: {len(rows)} records, columns OK, SHA-256 {sha256(path)[:16]}")

    if PROCESSED.exists():
        _, done = read_csv(PROCESSED)
        digest = sha256(path)
        for entry in done:
            if entry["file_name"] == path.name or entry["sha256"] == digest:
                raise Stop(f"{path.name} was already processed on {entry['processed_at']}. "
                           f"Processing it again would add no records (Decision 27).")

    dates = [d for d in (parse_date(r.get("date", "")) for r in rows) if d]
    if not dates:
        raise Stop(f"{path.name} has no valid sale dates")
    start, latest = reporting_period(dates)
    details.append(f"Sale dates {min(dates)} to {latest}; reporting period {start} to {latest}")
    if min(dates) < start:
        details.append(f"{sum(d < start for d in dates)} records dated before the reporting period "
                       f"are handled as late-arriving or resent records (rules C5, C6)")

    # Values that do not fit the data dictionary are reported here and handled by the
    # approved cleaning rules. Raw text is never executed or followed as an instruction.
    odd = sum(1 for r in rows
              if r.get("flower_type") not in FLOWERS
              or (r.get("bunches_sold") and not re.fullmatch(r"-?\d+", r["bunches_sold"]))
              or r.get("stockout") not in ("Yes", "No", ""))
    if odd:
        run.warnings.append(f"{odd} records contain values outside the data dictionary; they are "
                            f"treated as data and handled by cleaning rule C10.")

    if CLEAN.exists():
        _, history = read_csv(CLEAN)
        history_end = max(date.fromisoformat(r["date"]) for r in history)
        details.append(f"Cleaned history ends {history_end} ({len(history)} records)")
        check_chronological_order(path, start, latest, history_end)
        details.append(f"Chronological order OK: reporting period starts the day after the "
                       f"cleaned history ends (Decision 56)")

    inventory = path.with_name(path.name.replace("sales_", "inventory_", 1))
    if path.name == "sales_history.csv":
        inventory = path.with_name("inventory.csv")
    if not inventory.exists():
        raise Stop(f"matching inventory snapshot not found: {inventory.name}")
    _, inv_rows = read_csv(inventory)
    snaps = {r.get("snapshot_date") for r in inv_rows}
    if snaps != {latest.isoformat()}:
        raise Stop(f"{inventory.name} snapshot_date {sorted(snaps)} does not match the latest sale "
                   f"date {latest} (Decision 28)")
    if not (RAW / "suppliers.csv").exists():
        raise Stop("data/raw/suppliers.csv not found")
    details.append(f"Inventory snapshot {inventory.name} dated {latest} ({len(inv_rows)} batches)")
    run.inventory = inventory
    run.record(1, "Validate input and find inventory snapshot", "PASS", started,
               inputs=[rel(path), rel(inventory), "data/raw/suppliers.csv"], details=details)


# ------------------------------------------------------------------ workflow

def workflow(run):
    validate_input(run)

    # Preflight: the starting state must itself be verified.
    if CLEAN.exists():
        run.run_script("1b", "Preflight: existing cleaned history is valid",
                       "checks/validate_clean_data.py",
                       detail_filter=lambda l: "checks passed" in l)
    if DB.exists():
        run.run_script("1c", "Preflight: existing database matches its files",
                       "checks/verify_database.py",
                       detail_filter=lambda l: "checks passed" in l)

    run.save_restore_point()
    sales, inv, sup = rel(run.sales), rel(run.inventory), "data/raw/suppliers.csv"

    profile_path = run.dir / "profile.md"
    run.run_script(2, "Profile new raw data", "checks/profile_data.py",
                   [sales, inv, sup, "--output", rel(profile_path)],
                   inputs=[sales, inv, sup], outputs=[rel(profile_path)],
                   detail_filter=lambda l: l.startswith("  "))

    history_before = len(read_csv(CLEAN)[1]) if CLEAN.exists() else 0
    out = run.run_script(3, "Clean new sales records (rules C1-C10)", "scripts/clean_data.py",
                         [sales, "--inventory", inv, "--suppliers", sup,
                          "--report-dir", rel(run.dir)],
                         inputs=[sales, inv, sup],
                         outputs=["data/clean/sales_clean.csv", "data/clean/sales_exceptions.csv",
                                  "data/clean/processed_files.csv",
                                  rel(run.dir / f"{run.sales.stem}_cleaning_report.md")],
                         detail_filter=lambda l: l.startswith("  ") and "[" not in l)
    flagged = re.search(r"flagged for owner review:\s+(\d+)", out)
    if flagged and int(flagged.group(1)) > 0:
        run.warnings.append(f"{flagged.group(1)} new records flagged as unusually large (C8). "
                            f"They are excluded from forecasting until the owner reviews them.")
    run.run_script("3b", "Validate cleaned data", "checks/validate_clean_data.py",
                   detail_filter=lambda l: "checks passed" in l or l.startswith("[FAIL]"))

    started = time.time()
    _, manifest = read_csv(PROCESSED)
    last = manifest[-1]
    history_after = len(read_csv(CLEAN)[1])
    run.record(4, "Merge into cleaned history without double-counting", "PASS", started,
               inputs=[sales], outputs=["data/clean/sales_clean.csv"],
               details=[f"Cleaned history {history_before} -> {history_after} records "
                        f"(+{int(last['rows_added'])})",
                        f"Excluded (unresolved): {last['rows_excluded_unresolved']}; "
                        f"removed/skipped (resolved): {last['rows_removed_resolved']}; "
                        f"flagged: {last['rows_flagged']}"])
    if history_after - history_before != int(last["rows_added"]):
        raise Stop("cleaned history size does not match the rows added")
    out = run.run_script("4b", "Apply owner review decisions", "scripts/apply_reviews.py",
                         inputs=["data/reviews/review_decisions.csv"],
                         outputs=["data/clean/sales_clean.csv"],
                         detail_filter=lambda l: l.startswith(("Reviews applied", "Still pending")))
    pending = re.search(r"Still pending: (\d+) flagged outliers, (\d+) conflicting", out)
    if pending and (int(pending.group(1)) or int(pending.group(2))):
        run.warnings.append(f"Owner review pending: {pending.group(1)} flagged outliers, "
                            f"{pending.group(2)} conflicting records (data/reviews/).")

    out = run.run_script(5, "Seven-day demand forecast", "scripts/forecast_demand.py",
                         inputs=["data/clean/sales_clean.csv"],
                         outputs=["output/demand_forecast.csv",
                                  "work/forecasting/forecast_report.md"],
                         detail_filter=lambda l: l.startswith(("Sales data", "Fallbacks")))
    fallbacks = re.search(r"Fallbacks used: (\d+)", out)
    if fallbacks and int(fallbacks.group(1)):
        run.warnings.append(f"{fallbacks.group(1)} forecasts used the 28-day fallback method.")

    run.run_script(6, "Purchasing recommendations, expiration risks, shortages, costs",
                   "scripts/recommend_orders.py", ["--inventory", inv],
                   inputs=["output/demand_forecast.csv", inv, sup],
                   outputs=["output/order_recommendations.csv", "output/order_plan_daily.csv",
                            "work/purchasing/order_report.md"],
                   detail_filter=lambda l: not l.startswith(("Outputs", "Report", "Note")))

    run.run_script("7a", "Independent check: forecast", "checks/verify_forecast.py",
                   detail_filter=lambda l: "checked" in l or l.startswith("MISMATCH"))
    run.run_script("7b", "Independent check: orders", "checks/verify_orders.py",
                   detail_filter=lambda l: "checks passed" in l or l.startswith("[FAIL]"))

    run.run_script("8a", "Update SQLite (only if all checks pass)", "scripts/update_database.py",
                   outputs=["data/petal_and_stem.db"],
                   detail_filter=lambda l: l.startswith(("Run ", "  ")))
    run.run_script("8b", "Independent check: database", "checks/verify_database.py",
                   detail_filter=lambda l: "checks passed" in l or l.startswith("[FAIL]"))

    if not VENV_PY.exists():
        raise Stop("project virtual environment not found (.venv); cannot verify the dashboard. "
                   "See README.md, 'Starting the Dashboard'.")
    run.run_script(9, "Dashboard shows the latest verified results", "checks/verify_dashboard.py",
                   python=VENV_PY,
                   detail_filter=lambda l: l.startswith(("[PASS] metric", "[FAIL]"))
                   or "checks passed" in l)


# ------------------------------------------------------------------ run log

def write_log(run):
    finished = datetime.now()
    lines = [f"# Workflow Run {run.id}", "",
             "| Item | Value |", "|---|---|",
             f"| Status | **{run.status}** |",
             f"| Command | /refresh-orders {rel(run.sales)} |",
             f"| Input sales file | {rel(run.sales)} |",
             f"| Inventory snapshot | {rel(run.inventory) if run.inventory else 'not identified'} |",
             f"| Started | {run.started:%Y-%m-%d %H:%M:%S} |",
             f"| Finished | {finished:%Y-%m-%d %H:%M:%S} |",
             f"| Duration | {(finished - run.started).total_seconds():.0f} seconds |"]
    if run.stop_reason:
        lines.append(f"| Stop reason | {run.stop_reason} |")
    lines += ["", "## Steps", "", "| Step | Name | Status | Seconds | Exit code |",
              "|---|---|---|---|---|"]
    lines += [f"| {s['number']} | {s['name']} | {s['status']} | {s['seconds']} | "
              f"{'' if s['exit_code'] is None else s['exit_code']} |" for s in run.steps]
    lines += ["", "## Step Details", ""]
    for s in run.steps:
        lines += [f"### Step {s['number']}: {s['name']} ({s['status']})", ""]
        if s["command"]:
            lines.append(f"- Command: `{s['command']}`")
        if s["inputs"]:
            lines.append(f"- Inputs: {', '.join(s['inputs'])}")
        if s["outputs"]:
            lines.append(f"- Outputs: {', '.join(s['outputs'])}")
        if s["log_file"]:
            lines.append(f"- Full output: {s['log_file']}")
        lines += [f"- {d}" for d in s["details"]]
        lines.append("")
    lines += ["## Warnings", ""]
    lines += [f"- {w}" for w in run.warnings] or ["- None"]
    lines += ["", "## Results Compared With the Previous Verified Run", ""]
    b, a = run.before, run.after
    if a and b:
        rows = [("Run", b["run_id"], a["run_id"]),
                ("Sales data through", b["history_end_date"], a["history_end_date"]),
                ("Inventory snapshot", b["snapshot_date"], a["snapshot_date"]),
                ("Planning period", f"{b['forecast_start']} to {b['forecast_end']}",
                 f"{a['forecast_start']} to {a['forecast_end']}"),
                ("Cleaned history records", b["cleaned_history_records"],
                 a["cleaned_history_records"]),
                ("Recommended order (bunches)", b["recommended_bunches"], a["recommended_bunches"]),
                ("Estimated cost", f"${b['estimated_cost']:,.2f}", f"${a['estimated_cost']:,.2f}"),
                ("Forecast weekly demand", b["forecast_demand"], a["forecast_demand"]),
                ("Expected waste: existing / new / total",
                 f"{b['waste_existing']} / {b['waste_new_order']} / {b['waste_total']}",
                 f"{a['waste_existing']} / {a['waste_new_order']} / {a['waste_total']}"),
                ("Pre-delivery shortage (bunches)", b["pre_delivery_shortage"],
                 a["pre_delivery_shortage"]),
                ("Flowers with between-cycle risk", b["flowers_with_between_cycle_risk"],
                 a["flowers_with_between_cycle_risk"])]
        lines += ["| Measure | Previous | This run |", "|---|---|---|"]
        lines += [f"| {m} | {p} | {n} |" for m, p, n in rows]
        lines += ["", "| Flower | In stock | Forecast demand | Order | Cost | Expected waste | "
                  "Delivery |", "|---|---|---|---|---|---|---|"]
        for f in FLOWERS:
            x = a["per_flower"].get(f)
            if x:
                lines.append(f"| {f} | {x['in_stock']} | {x['demand']} | {x['order']} | "
                             f"${x['cost']:,.2f} | {x['waste']} | {x['delivery']} |")
    elif a:
        lines.append("No previous verified run to compare with.")
    else:
        lines.append("The database was not updated. The previous verified results remain in "
                     "place" + (f" ({b['run_id']})." if b else "."))
    lines += ["", "## State Protection", ""]
    if run.status == "SUCCESS":
        lines.append("- All steps passed, raw files were unchanged, and this log was saved. "
                     "The restore point is removed after this log is written.")
    else:
        lines += [f"- {a}" for a in run.restore_actions] or ["- No restore point was needed "
                                                              "(the run stopped before any change)."]
        if not run.restored_ok():
            lines.append(f"- **RESTORE FAILED.** The restore point is kept for manual recovery: "
                         f"{rel(run.restore_dir)}")
    lines += ["", "## Raw Data Integrity", ""]
    changed = [n for n, h in run.raw_before.items() if run.raw_after.get(n) != h]
    lines.append(f"- {len(run.raw_before)} files in data/raw/ fingerprinted before and after the "
                 f"run: {'UNCHANGED' if not changed and run.raw_after else 'CHANGED: ' + ', '.join(changed)}.")
    lines.append("- The injected-issue answer key (work/data-generation/injected_issues.csv) was "
                 "not read.")
    lines += ["", "## Approvals", "",
              "- Cloud MySQL update: **not performed**. Requires owner approval (Decision 21).",
              "- Publication or deployment: **not performed**. Requires owner approval.",
              "- Supplier orders: never placed. Results are recommendations only.", ""]
    if run.status == "SUCCESS":
        lines += ["## Saved Results", "",
                  "Copies of this run's outputs are in `results/` in this folder for comparison "
                  "with later runs.", ""]
    run.dir.mkdir(parents=True, exist_ok=True)
    (run.dir / "run_log.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    summary = {"run_id": run.id, "status": run.status, "stop_reason": run.stop_reason,
               "sales_file": rel(run.sales),
               "inventory_file": rel(run.inventory) if run.inventory else None,
               "started": run.started.isoformat(timespec="seconds"),
               "finished": finished.isoformat(timespec="seconds"),
               "steps": [{k: s[k] for k in ("number", "name", "status", "exit_code")}
                         for s in run.steps],
               "warnings": run.warnings, "previous": run.before, "results": run.after,
               "raw_files_unchanged": bool(run.raw_after) and not changed,
               "restore_actions": run.restore_actions}
    (run.dir / "run_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


def safe_restore(run):
    """Restore the saved state. A failure is recorded, never raised, so the lock is
    still released and the log states that restoration failed."""
    try:
        run.restore()
    except Exception as error:
        run.restore_failed = True
        run.restore_actions.append(f"RESTORE FAILED: {type(error).__name__}: {error}")


# ------------------------------------------------------------------ main

def main():
    parser = argparse.ArgumentParser(description="Run the weekly refresh workflow.")
    parser.add_argument("sales_file", type=Path)
    args = parser.parse_args()

    sales = args.sales_file if args.sales_file.is_absolute() else (Path.cwd() / args.sales_file)
    run = Run(sales.resolve())
    RUNS.mkdir(parents=True, exist_ok=True)
    try:
        LOCK.touch(exist_ok=False)
    except FileExistsError:
        print(f"WORKFLOW NOT STARTED: another run appears to be in progress ({rel(LOCK)}). "
              f"If no run is active, delete the lock file and try again.")
        return 2

    exit_code = 0
    try:
        try:
            run.dir.mkdir(parents=True)
            run.raw_before = raw_fingerprints()
            run.before = run.db_metrics()
            workflow(run)
            run.after = run.db_metrics()
            results = run.dir / "results"
            for item in RESULT_FILES:
                dst = results / item
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ROOT / item, dst)
            # The raw-file check and the run log are required steps. The restore
            # point is kept until both succeed (Codex review, error E8).
            run.raw_after = raw_fingerprints()
            if run.raw_after != run.raw_before:
                raise RuntimeError("Raw files changed during the run.")
            run.status = "SUCCESS"
            write_log(run)
        except Stop as stop:
            run.status = "STOPPED"
            run.stop_reason = str(stop)
            exit_code = 2
            safe_restore(run)
        except Exception as error:  # unexpected failure: restore, then report
            run.status = "ERROR"
            run.stop_reason = f"{type(error).__name__}: {error}"
            exit_code = 1
            safe_restore(run)

        if run.status == "SUCCESS":
            # Every step, the raw-file check, and the run log succeeded.
            shutil.rmtree(run.restore_dir, ignore_errors=True)
        else:
            if not run.raw_after:
                run.raw_after = raw_fingerprints()
            if run.raw_after != run.raw_before and "Raw files changed" not in (run.stop_reason or ""):
                run.status = "ERROR"
                run.stop_reason = (run.stop_reason or "") + " Raw files changed during the run."
                exit_code = 1
            if not run.restored_ok():
                run.stop_reason = ((run.stop_reason or "") + " RESTORE FAILED: the previous "
                                   f"verified state could not be confirmed. The restore point is "
                                   f"kept for manual recovery: {rel(run.restore_dir)}").strip()
                exit_code = 1
            elif getattr(run, "restore_manifest", None):
                shutil.rmtree(run.restore_dir, ignore_errors=True)
            write_log(run)
    finally:
        LOCK.unlink(missing_ok=True)  # always released, even if logging fails

    print()
    print(f"Run {run.id}: {run.status}")
    if run.stop_reason:
        print(f"Reason: {run.stop_reason}")
        if run.restored_ok():
            print("The previous verified cleaned history, outputs, and database were kept.")
        else:
            print("WARNING: restoring the previous verified state FAILED. See the run log.")
    for w in run.warnings:
        print(f"WARNING: {w}")
    if run.status == "SUCCESS":
        a = run.after
        print(f"Dashboard figures (sales data through {a['history_end_date']}, planning period "
              f"{a['forecast_start']} to {a['forecast_end']}):")
        print(f"  Recommended order:     {a['recommended_bunches']} bunches")
        print(f"  Estimated cost:        ${a['estimated_cost']:,.2f}")
        print(f"  Forecast weekly demand: {a['forecast_demand']} bunches")
        print(f"  Total expected waste:  {a['waste_total']} bunches "
              f"({a['waste_existing']} existing + {a['waste_new_order']} new order)")
        print("Reload the dashboard page to see these results.")
        print("Cloud MySQL update and publication were NOT performed (owner approval required).")
    print(f"Run log: {rel(run.dir / 'run_log.md')}")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
