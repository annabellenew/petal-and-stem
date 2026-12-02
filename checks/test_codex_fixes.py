"""Regression checks for the three corrections from the Codex review (errors E6-E8).

    python checks/test_codex_fixes.py

R1  C4 with a row that fails C10 (scripts/clean_data.py, error E6)
    a. A flower-day with one valid row (10) and one invalid row ("invalid")
       admits neither row: the valid row is a C4 exception pending owner
       review, and the invalid row keeps its C10 reason plus a conflict note.
    b. Each input row still gets exactly one exception, and both count toward
       the 10% stop threshold.
    c. A single invalid row with no partner is unchanged (C10 only).
    d. Existing raw sales files contain no such mixed group, so the change
       cannot alter the cleaned history already built from them.

R2  Shelf-life gap from the final plan (scripts/recommend_orders.py, error E7)
    a. Codex fixture: 10 existing bunches usable to day 7, demand 15 on day 1
       and 5 on day 3, 1-day lead, 1-day shelf life, pack 10. FEFO sells the
       new pack first, so existing stock covers day 3. Expected: gap 0.00,
       no SHELF-LIFE GAP flag, remaining shortage 0.00.
    b. Same with 10 demanded on day 3: a real gap of 5.00 is still reported,
       and it equals the final plan's unmet demand after the shelf life.

R3  Restore point kept until all required steps succeed
    (scripts/refresh_orders.py, error E8)
    Runs refresh_orders.main() from a scratch copy with the workflow steps
    replaced by a stub that changes the state files, then:
    a. fails after the database is loaded       -> state restored, lock released
    b. raw files change during the run           -> ERROR, state restored
    c. writing the run log fails on success      -> ERROR, state restored, log written
    d. a step fails and restoration also fails   -> ERROR, RESTORE FAILED in log,
                                                    restore point kept, lock released
    e. every step succeeds                       -> SUCCESS, new state kept,
                                                    restore point removed after the log

Nothing in the real project is changed. The scratch copy is deleted afterwards.
"""

import csv
import hashlib
import importlib.util
import os
import shutil
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def row(line, day, flower, sold, stockout="No", recorded=None):
    return {"date": day, "flower_type": flower, "bunches_sold": sold, "stockout": stockout,
            "recorded_date": recorded or day, "_line": line}


# ------------------------------------------------------------------ R1

def test_c4(clean):
    rows = [row(2, "2026-12-29", "Rose", "10"),
            row(3, "2026-12-29", "Rose", "invalid"),
            row(4, "2026-12-29", "Tulip", "7"),
            row(5, "2026-12-29", "Lily", "abc")]
    result = clean.clean_file("fixture.csv", rows, [])
    added = {(r["date"], r["flower_type"]) for r in result["added"]}
    exc = {e["source_line"]: e for e in result["exceptions"]}
    check("R1a valid row of a mixed-validity conflict is not admitted",
          ("2026-12-29", "Rose") not in added, f"added: {sorted(added)}")
    check("R1a valid row is a C4 exception pending owner review",
          exc.get(2, {}).get("rule") == "C4"
          and exc[2]["action"] == "Excluded pending owner review"
          and "lines 2, 3" in exc[2]["reason"], str(exc.get(2)))
    check("R1a invalid row keeps its C10 reason and notes the conflict",
          exc.get(3, {}).get("rule") == "C10" and "not an integer" in exc[3]["reason"]
          and "conflicting duplicate lines 2, 3" in exc[3]["reason"], str(exc.get(3)))
    lines = [e["source_line"] for e in result["exceptions"]]
    check("R1b every row once: 1 added + 3 exceptions, each counted toward the stop",
          len(result["added"]) == 1 and sorted(lines) == [2, 3, 5]
          and all(exc[n]["counts_toward_stop"] == "Yes" for n in (2, 3, 5)))
    check("R1c a lone invalid row is unchanged (C10 only, no conflict note)",
          exc.get(5, {}).get("rule") == "C10" and "conflicting" not in exc[5]["reason"])
    check("R1c an unrelated valid row is still admitted", ("2026-12-29", "Tulip") in added)

    mixed = []
    for path in sorted((ROOT / "data" / "raw").glob("sales*.csv")):
        _header, raw_rows = clean.read_csv(path)
        seen, groups = set(), defaultdict(list)
        for r in raw_rows:
            signature = tuple(r[c] for c in clean.SALES_FIELDS)
            if signature in seen:
                continue  # C3 exact copy
            seen.add(signature)
            if clean.parse_date(r["date"]) and r["flower_type"] in clean.FLOWERS:
                groups[(r["date"], r["flower_type"])].append(r)
        for key, group in groups.items():
            if len(group) > 1 and any(clean.invalid_reason(r) for r in group):
                mixed.append(f"{path.name} {key}")
    check("R1d no existing raw sales file has a mixed-validity conflict "
          "(cleaned history unaffected)", not mixed, "; ".join(mixed))


# ------------------------------------------------------------------ R2

def test_shelf_life(rec):
    snap = date(2027, 1, 4)
    days = [snap + timedelta(days=i) for i in range(1, 8)]
    terms = {"pack": 10, "lead": 1, "cost": Fraction(1), "cost_text": "1.00", "shelf": 1}
    batches = [{"id": "EX-1", "qty": Fraction(10), "start": snap, "expires": days[6]}]

    def plan(day3):
        demand = {d: Fraction(0) for d in days}
        demand[days[0]], demand[days[2]] = Fraction(15), Fraction(day3)
        return rec.plan_flower("Rose", days, demand, batches, terms, snap)

    summary, daily = plan(5)
    check("R2a Codex fixture: shelf-life gap is 0.00 (demand already covered)",
          str(summary["shelf_life_gap_demand"]) == "0.00", str(summary["shelf_life_gap_demand"]))
    check("R2a Codex fixture: no SHELF-LIFE GAP flag and no remaining shortage",
          "SHELF-LIFE GAP" not in summary["flags"]
          and str(summary["remaining_shortage_after_order"]) == "0.00", summary["flags"])
    check("R2a Codex fixture: order still from the approved rule (1 pack of 10)",
          summary["recommended_bunches"] == 10)

    summary, daily = plan(10)
    final_after = sum(Fraction(str(r["unmet_demand"])) for r in daily
                      if r["scenario"] == "with recommended order"
                      and r["date"] > summary["new_stock_last_usable_date"])
    check("R2b real gap still reported: 5.00 with a SHELF-LIFE GAP flag",
          str(summary["shelf_life_gap_demand"]) == "5.00" and "SHELF-LIFE GAP: 5.00" in summary["flags"],
          f"{summary['shelf_life_gap_demand']} | {summary['flags']}")
    check("R2b gap equals the final plan's unmet demand after the shelf life",
          final_after == Fraction(5) and "UNCOVERED DEMAND" not in summary["flags"])


# ------------------------------------------------------------------ R3

def digest(base, items):
    h = hashlib.sha256()
    for item in items:
        p = base / item
        h.update(item.encode())
        h.update(p.read_bytes() if p.exists() else b"<missing>")
    return h.hexdigest()


def test_restore(scratch):
    for item in ["scripts/refresh_orders.py", "data/raw"]:
        src, dst = ROOT / item, scratch / item
        dst.parent.mkdir(parents=True, exist_ok=True)
        (shutil.copytree if src.is_dir() else shutil.copy2)(src, dst)
    ro = load("refresh_orders_scratch", scratch / "scripts" / "refresh_orders.py")
    check("R3 scratch module points at the scratch copy", ro.ROOT == scratch.resolve())
    for item in ro.STATE_FILES:
        src, dst = ROOT / item, scratch / item
        dst.parent.mkdir(parents=True, exist_ok=True)
        if src.exists():
            shutil.copy2(src, dst)
    state = ro.STATE_FILES

    original_restore, original_log = ro.Run.restore, ro.write_log

    def scenario(name, fail=None):
        before = digest(scratch, state)
        raw_file = scratch / "data" / "raw" / "suppliers.csv"
        raw_bytes = raw_file.read_bytes()

        def fake_workflow(run):
            run.inventory = scratch / "data" / "raw" / "inventory_week_03.csv"
            run.save_restore_point()
            for item in state:  # every state file changes, as in a real run
                p = scratch / item
                with open(p, "ab") as handle:
                    handle.write(b"\n# changed by test run\n")
            if fail in ("after_db", "restore"):
                raise ro.Stop("Step 9 (Dashboard) failed: simulated failure after database load")
            if fail == "raw":
                raw_file.write_bytes(raw_bytes + b"\n")

        calls = {"log": 0}

        def flaky_log(run):
            calls["log"] += 1
            if calls["log"] == 1:
                raise OSError("simulated failure writing the run log")
            return original_log(run)

        def broken_restore(run):
            raise OSError("simulated failure during restore")

        ro.workflow = fake_workflow
        ro.write_log = flaky_log if fail == "log" else original_log
        ro.Run.restore = broken_restore if fail == "restore" else original_restore
        metrics = {"history_end_date": "2027-01-04", "forecast_start": "2027-01-05",
                   "forecast_end": "2027-01-11", "recommended_bunches": 0, "estimated_cost": 0,
                   "forecast_demand": 0, "waste_total": 0, "waste_existing": 0,
                   "waste_new_order": 0}
        calls_db = {"n": 0}

        def fake_metrics(run_self):  # first call: before the run; second: after it
            calls_db["n"] += 1
            return {} if calls_db["n"] == 1 else dict(metrics)
        ro.Run.db_metrics = fake_metrics
        sys.argv = ["refresh_orders.py", str(scratch / "data" / "raw" / f"sales_test_{name}.csv")]
        try:
            code = ro.main()
        except Exception as error:  # a crash is a failed scenario, not a crashed test
            code = f"crashed: {type(error).__name__}: {error}"
        finally:
            raw_file.write_bytes(raw_bytes)  # undo the simulated raw change in the scratch copy
        runs = sorted((scratch / "work" / "runs").glob(f"*_sales_test_{name}"))
        run_dir = runs[-1] if runs else None
        log_path = run_dir / "run_log.md" if run_dir else None
        log = log_path.read_text(encoding="utf-8") if log_path and log_path.exists() else ""
        restore_point = run_dir / "restore_point" if run_dir else None
        lock_left = ro.LOCK.exists()
        if lock_left:
            ro.LOCK.unlink()  # so a failed scenario does not block the next one
        return {"code": code, "unchanged": digest(scratch, state) == before, "log": log,
                "restore_kept": bool(restore_point and (restore_point / "manifest.json").exists()),
                "lock": lock_left}

    r = scenario("a", "after_db")
    check("R3a failure after database load: STOPPED, state restored, lock released",
          r["code"] == 2 and r["unchanged"] and not r["lock"] and "STOPPED" in r["log"], str(r["code"]))

    r = scenario("b", "raw")
    check("R3b raw files changed: ERROR, state restored, logged, lock released",
          r["code"] == 1 and r["unchanged"] and not r["lock"]
          and "Raw files changed" in r["log"] and "**ERROR**" in r["log"], str(r["code"]))

    r = scenario("c", "log")
    check("R3c run log fails on success: ERROR, state restored, log still written",
          r["code"] == 1 and r["unchanged"] and not r["lock"]
          and "simulated failure writing the run log" in r["log"], str(r["code"]))

    r = scenario("d", "restore")
    check("R3d restore fails: ERROR, RESTORE FAILED logged, restore point kept, lock released",
          r["code"] == 1 and not r["lock"] and "RESTORE FAILED" in r["log"] and r["restore_kept"],
          f"code {r['code']}, kept {r['restore_kept']}")
    # Recover the scratch state from the kept restore point before the next scenario.
    found = sorted((scratch / "work" / "runs").glob("*_sales_test_d"))
    kept = found[-1] / "restore_point" if found else scratch / "missing"
    for item in state:
        if (kept / item).exists():
            shutil.copy2(kept / item, scratch / item)

    r = scenario("e")
    check("R3e success: state changed, restore point removed after the log, lock released",
          r["code"] == 0 and not r["unchanged"] and not r["lock"] and not r["restore_kept"]
          and "**SUCCESS**" in r["log"] and "restore point is removed after this log" in r["log"],
          str(r["code"]))


# ------------------------------------------------------------------ main

def main():
    real_files = [p for p in (ROOT / "data").rglob("*") if p.is_file()] + \
                 [p for p in (ROOT / "output").rglob("*") if p.is_file()]
    real_before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in real_files}

    test_c4(load("clean_data_test", ROOT / "scripts" / "clean_data.py"))
    test_shelf_life(load("recommend_orders_test", ROOT / "scripts" / "recommend_orders.py"))
    scratch = Path(tempfile.mkdtemp(prefix="petal_codex_fix_")).resolve()
    try:
        test_restore(scratch)
    finally:
        def make_writable(func, target, _exc):  # read-only copies of raw files on Windows
            os.chmod(target, 0o700)
            func(target)
        shutil.rmtree(scratch, onexc=make_writable)
    check("scratch copy removed", not scratch.exists())
    check("real project data and outputs unchanged",
          all(hashlib.sha256(p.read_bytes()).hexdigest() == h for p, h in real_before.items()))

    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<{width}} {'' if ok else detail}")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
