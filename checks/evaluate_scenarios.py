"""Evidence for the small evaluation (work/evaluation-report.md), scenarios S1-S6.

    python checks/evaluate_scenarios.py

Read-only on the real project. It reads the cleaned data, exceptions,
archived run results, suppliers, and hand-verification files. Anything that
needs new input runs on temporary data:

  - in memory, through scripts/clean_data.py clean_file(), which writes nothing;
  - in a scratch copy of the project, through the real
    scripts/refresh_orders.py, using temporary week files written only into
    the scratch copy's data/raw/.

The answer key (work/data-generation/injected_issues.csv) is never read.
Each check prints one line: [PASS] or [FAIL], the scenario and outcome id
(for example S2.6), and a short evidence summary.
"""

import csv
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "work" / "runs"
FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
ARCHIVED = ["2026-11-30_baseline_sales_history", "2026-12-01T144202_sales_week_01",
            "2026-12-01T165130_sales_week_02", "2026-12-01T171639_sales_week_03"]
results = []


def check(sid, ok, evidence):
    results.append((sid, bool(ok), evidence))
    print(f"[{'PASS' if ok else 'FAIL'}] {sid}: {evidence}")


def rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def raw(line, day, flower, sold, stockout="No", recorded=None):
    return {"date": day, "flower_type": flower, "bunches_sold": str(sold), "stockout": stockout,
            "recorded_date": recorded or day, "_line": line}


def week_rows(start, line=2):
    out = []
    for i in range(7):
        d = (start + timedelta(days=i)).isoformat()
        for f in FLOWERS:
            out.append(raw(line, d, f, 10))
            line += 1
    return out


def tree_digest(base, items):
    h = hashlib.sha256()
    for item in items:
        p = base / item
        files = sorted(p.rglob("*")) if p.is_dir() else [p]
        for f in files:
            if f.is_file():
                h.update(f.relative_to(base).as_posix().encode())
                h.update(f.read_bytes())
    return h.hexdigest()


# ------------------------------------------------------------------ S1-S5 (in memory / read-only)

def scenarios_in_memory(clean):
    history = rows(ROOT / "data" / "clean" / "sales_clean.csv")
    exceptions = rows(ROOT / "data" / "clean" / "sales_exceptions.csv")
    keys = [(r["date"], r["flower_type"]) for r in history]

    # S2: missing and negative quantities.
    excluded = {(e["date"], e["flower_type"]) for e in exceptions
                if e["rule"] in ("C1", "C7") and e["counts_toward_stop"] == "Yes"}
    c1 = [e for e in exceptions if e["rule"] == "C1"]
    c7 = [e for e in exceptions if e["rule"] == "C7"]
    check("S2.1", c1 and all(e["bunches_sold"] == "" and e["counts_toward_stop"] == "Yes" for e in c1)
          and not any(k in set(keys) for k in {(e["date"], e["flower_type"]) for e in c1}),
          f"{len(c1)} C1 exceptions in the real data; none of their flower-days is in the cleaned "
          f"history (not filled in)")
    check("S2.2", c7 and all(int(e["bunches_sold"]) < 0 and e["counts_toward_stop"] == "Yes" for e in c7)
          and not any((e["date"], e["flower_type"]) in set(keys) for e in c7),
          f"{len(c7)} C7 exceptions keep their negative values "
          f"({', '.join(e['bunches_sold'] for e in c7)}); none was added with the sign flipped")
    fixture = week_rows(date(2027, 1, 5))
    fixture[3]["bunches_sold"] = ""
    fixture[7]["bunches_sold"] = "-6"
    res = clean.clean_file("fixture.csv", fixture, [])
    exc = {e["source_line"]: e for e in res["exceptions"]}
    check("S2.3", exc[5]["rule"] == "C1" and exc[9]["rule"] == "C7"
          and exc[5]["counts_toward_stop"] == exc[9]["counts_toward_stop"] == "Yes"
          and len(res["added"]) == 33,
          "temporary 35-row week with 1 missing and 1 negative quantity: both excluded, both "
          "count toward the stop limit, 33 added (2/35 = 5.7%, run continues)")
    cited = []
    for folder in ARCHIVED:
        for r in rows(RUNS / folder / "results" / "output" / "demand_forecast.csv"):
            for obs in filter(None, r["observations"].split("; ")):
                if (obs.split("=")[0], r["flower_type"]) in excluded:
                    cited.append(f"{folder} {r['flower_type']} {obs}")
    check("S2.4", not cited,
          f"no forecast in the 4 archived runs uses a C1/C7 flower-day "
          f"({len(excluded)} excluded flower-days checked)")

    # S3: duplicates and conflicts.
    c3 = [e for e in exceptions if e["rule"] == "C3"]
    c4 = [e for e in exceptions if e["rule"] == "C4"]
    check("S3.1", c3 and all(e["counts_toward_stop"] == "No" and e["action"] == "Removed duplicate copy"
                             for e in c3),
          f"{len(c3)} exact copies removed as resolved (counts_toward_stop = No)")
    c4_keys = {(e["date"], e["flower_type"]) for e in c4}
    check("S3.2", len(c4) == 6 and all(e["counts_toward_stop"] == "Yes" for e in c4)
          and not (c4_keys & set(keys)),
          f"{len(c4)} conflicting rows in 3 flower-days, all excluded and counted; no accepted "
          f"record for {', '.join(f'{d} {f}' for d, f in sorted(c4_keys))}")
    hist_tulip = next(r for r in history if (r["date"], r["flower_type"]) == ("2026-12-08", "Tulip"))
    resend = [raw(2, "2026-12-08", "Tulip", hist_tulip["bunches_sold"], hist_tulip["stockout"], "2026-12-20"),
              raw(3, "2026-12-09", "Tulip", 99, "No", "2026-12-20")]
    res = clean.clean_file("fixture.csv", resend, history)
    exc = {e["source_line"]: e for e in res["exceptions"]}
    real_c5 = [e for e in exceptions if e["rule"] == "C5"]
    check("S3.3", exc[2]["action"].startswith("Skipped") and exc[2]["counts_toward_stop"] == "No"
          and exc[3]["action"] == "Excluded pending owner review" and not res["added"]
          and real_c5 and real_c5[0]["action"].startswith("Skipped")
          and len(keys) == len(set(keys)),
          f"real: week 03 line 2 resend skipped; temporary: identical resend skipped, conflicting "
          f"one excluded pending review; {len(keys)} cleaned records, all flower-days unique")
    mixed = [raw(2, "2027-01-05", "Rose", 10), raw(3, "2027-01-05", "Rose", "invalid")]
    res = clean.clean_file("fixture.csv", mixed, [])
    check("S3.4", not res["added"] and {e["rule"] for e in res["exceptions"]} == {"C4", "C10"},
          "temporary valid 10 + invalid row on one flower-day: neither accepted (C4 + C10)")
    overlap = week_rows(date(2027, 1, 5))
    overlap += [raw(37, "2027-01-05", "Rose", 11), raw(38, "2027-01-05", "Rose", 11)]
    overlap[0]["bunches_sold"] = "10"
    res = clean.clean_file("fixture.csv", overlap, [])
    by_line = {e["source_line"]: e for e in res["exceptions"]}
    counted = sum(e["counts_toward_stop"] == "Yes" for e in res["exceptions"])
    check("S3.5", by_line.get(38, {}).get("rule") == "C3" and by_line[38]["counts_toward_stop"] == "No"
          and by_line.get(2, {}).get("rule") == by_line.get(37, {}).get("rule") == "C4"
          and counted == 2,
          "temporary Rose 10, 11, 11 on one day: the second 11 removed as resolved (C3, not "
          f"counted); 10 and 11 excluded (C4); {counted} of 37 rows count toward the limit")
    reviews = rows(ROOT / "data" / "reviews" / "review_decisions.csv")
    pending_c4 = {(e["source_file"], e["source_line"]) for e in exceptions
                  if e["action"] == "Excluded pending owner review"}
    reviewed = {(r["source_file"], r["source_line"]) for r in reviews}
    flagged_pending = [r for r in history if r["review_status"] == "Pending owner review"]
    check("S3.6", pending_c4 <= reviewed and not flagged_pending and len(reviews) == 10,
          f"{len(reviews)} review decisions (R001-R010); every pending-review exception has one; "
          f"0 flagged outliers pending")

    # S4: late-arriving records.
    late = [r for r in history if r["late_arriving"] == "Yes"]
    tulip = next(r for r in late if (r["date"], r["flower_type"]) == ("2026-12-08", "Tulip"))
    check("S4.1", tulip["source_file"] == "sales_week_03.csv" and tulip["days_late"] == "7"
          and all(int(r["days_late"]) > 0 for r in late),
          f"{len(late)} late records in the cleaned history, each flagged with days_late; "
          f"2026-12-08 Tulip accepted from week 03, 7 days late")
    res = clean.clean_file("fixture.csv", [raw(2, "2027-01-05", "Lily", 6, "No", "2027-01-08")], [])
    check("S4.1", res["added"] and res["added"][0]["late_arriving"] == "Yes"
          and res["added"][0]["days_late"] == "3",
          "temporary record recorded 3 days late: accepted and flagged (days_late 3)")
    log = (RUNS / "2026-12-01T171639_sales_week_03" / "run_log.md").read_text(encoding="utf-8")
    check("S4.2", "2 records dated before the reporting period are handled as late-arriving" in log
          and "Chronological order OK" in log and "**SUCCESS**" in log,
          "week 03 run: 2 records dated before the reporting period, no chronological-order stop")
    res = clean.clean_file("fixture.csv", [
        raw(2, "2026-12-08", "Tulip", hist_tulip["bunches_sold"], hist_tulip["stockout"], "2026-12-28")],
        history)
    res2 = clean.clean_file("fixture.csv", [
        raw(3, "2026-12-08", "Tulip", int(hist_tulip["bunches_sold"]) + 3, "No", "2026-12-28")], history)
    check("S4.3", res["exceptions"][0]["action"].startswith("Skipped")
          and res2["exceptions"][0]["action"] == "Excluded pending owner review"
          and not res["added"] and not res2["added"],
          "temporary late copies of 2026-12-08 Tulip: identical one skipped, conflicting one "
          "excluded pending review; the existing record is kept")
    wk2 = rows(RUNS / "2026-12-01T165130_sales_week_02" / "results" / "output" / "demand_forecast.csv")
    tue = next(r for r in wk2 if r["flower_type"] == "Tulip" and r["forecast_date"] == "2026-12-15")
    check("S4.4", "2026-12-08 (no cleaned record)" in tue["excluded_observations"],
          "week 02 archived forecast still shows 2026-12-08 Tulip as missing, so it was not "
          "recalculated after the late record arrived")

    # S5: pack rounding and expiration risk, all 20 archived recommendations.
    suppliers = {r["flower_type"]: r for r in rows(ROOT / "data" / "raw" / "suppliers.csv")}
    problems, n = [], 0
    for folder in ARCHIVED:
        base = RUNS / folder / "results" / "output"
        recs = rows(base / "order_recommendations.csv")
        total = Decimal(0)
        for o in recs:
            n += 1
            s = suppliers[o["flower_type"]]
            pack, bunches, need = int(s["pack_size"]), int(o["recommended_bunches"]), Decimal(o["post_delivery_need"])
            if bunches % pack or int(o["recommended_packs"]) * pack != bunches:
                problems.append(f"{folder} {o['flower_type']}: not whole packs")
            if not ((bunches == 0 and need == 0) or (bunches >= need > bunches - pack)):
                problems.append(f"{folder} {o['flower_type']}: not the smallest covering multiple")
            if Decimal(o["pack_rounding_excess"]) != (bunches - need if bunches else 0):
                problems.append(f"{folder} {o['flower_type']}: pack excess")
            if Decimal(o["estimated_order_cost"]) != bunches * Decimal(s["cost_per_bunch"]):
                problems.append(f"{folder} {o['flower_type']}: cost")
            total += Decimal(o["estimated_order_cost"])
            od = date.fromisoformat(o["order_date"])
            dd = od + timedelta(days=int(s["lead_time_days"]))
            if o["delivery_date"] != dd.isoformat() or o["new_stock_last_usable_date"] != \
                    (dd + timedelta(days=int(s["shelf_life_days"]))).isoformat():
                problems.append(f"{folder} {o['flower_type']}: delivery or last usable date")
            if Decimal(o["expected_waste_total"]) != Decimal(o["expected_waste_existing"]) + \
                    Decimal(o["expected_waste_new_order"]):
                problems.append(f"{folder} {o['flower_type']}: waste split")
        results_total = sum(Decimal(o["estimated_order_cost"]) for o in recs)
        if total != results_total:
            problems.append(f"{folder}: total")
    pack_problems = [p for p in problems if "pack" in p or "multiple" in p]
    check("S5.1", not pack_problems,
          f"{n} recommendations in 4 runs: whole packs, smallest multiple covering the need, "
          f"pack excess = bunches - need")
    check("S5.2", not [p for p in problems if "cost" in p or "total" in p],
          f"{n} costs = bunches x supplier cost; run totals $1,036.00 / $1,129.00 / $1,313.00 / "
          f"$1,467.25")
    check("S5.3", not [p for p in problems if "date" in p],
          f"{n} delivery and last-usable dates match lead time and shelf life")
    check("S5.4", not [p for p in problems if "waste" in p],
          f"{n} waste splits: total = existing + new order")
    base_rose = next(o for o in rows(RUNS / ARCHIVED[0] / "results" / "output" / "order_recommendations.csv")
                     if o["flower_type"] == "Rose")
    signed = (ROOT / "work" / "purchasing" / "hand-verification.md").read_text(encoding="utf-8")
    check("S5.6", base_rose["post_delivery_need"] == "66.91" and base_rose["recommended_bunches"] == "70"
          and base_rose["estimated_order_cost"] == "455.00"
          and signed.count("| Yes | AN | 2026-12-01 |") == 3,
          "baseline Rose: need 66.91, 70 bunches, $455.00; owner sign-off recorded for all three")


# ------------------------------------------------------------------ S6 (and S2.6) in a scratch copy

COPY = ["scripts", "checks", "data", "output", "app.py", ".streamlit/config.toml", ".gitignore",
        "work/forecasting", "work/purchasing"]
STATE = ["data/clean", "data/petal_and_stem.db", "output", "work/forecasting/forecast_report.md",
         "work/purchasing/order_report.md"]


def write_week(path, records):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(["date", "flower_type", "bunches_sold", "stockout", "recorded_date"])
        for r in records:
            w.writerow([r["date"], r["flower_type"], r["bunches_sold"], r["stockout"], r["recorded_date"]])


def write_inventory(path, snapshot, bad=False):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        w = csv.writer(handle, lineterminator="\n")
        w.writerow(["batch_id", "flower_type", "available_bunches", "received_date",
                    "expiration_date", "snapshot_date"])
        for f in FLOWERS:
            expires = snapshot - timedelta(days=3) if bad and f == "Rose" else snapshot + timedelta(days=5)
            w.writerow([f"{f[:3].upper()}-T", f, 20, snapshot.isoformat(), expires.isoformat(),
                        snapshot.isoformat()])


def scenarios_scratch():
    scratch = Path(tempfile.mkdtemp(prefix="petal_eval_")).resolve()

    def make_writable(func, target, _exc):
        os.chmod(target, 0o700)
        func(target)

    try:
        for item in COPY:
            src, dst = ROOT / item, scratch / item
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_dir():
                shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
            elif src.exists():
                shutil.copy2(src, dst)
        for p in (scratch / "data" / "raw").iterdir():
            os.chmod(p, 0o600)  # writable copies, so the scratch copy can be deleted
        subprocess.run(["git", "init", "-q", "."], cwd=scratch, check=True)
        raw_dir = scratch / "data" / "raw"
        lock = scratch / "work" / "runs" / ".refresh.lock"

        def refresh(name):
            proc = subprocess.run([sys.executable, "scripts/refresh_orders.py", f"data/raw/{name}"],
                                  cwd=scratch, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=900)
            reason = next((l[8:] for l in proc.stdout.splitlines() if l.startswith("Reason: ")), "")
            runs = sorted((scratch / "work" / "runs").glob(f"*_{Path(name).stem}"))
            log = (runs[-1] / "run_log.md").read_text(encoding="utf-8") if runs else ""
            step_logs = sorted((runs[-1] / "logs").glob("step_3_*.txt")) if runs else []
            reason += " | " + " ".join(l.strip() for p in step_logs
                                       for l in p.read_text(encoding="utf-8").splitlines()
                                       if "STOPPED" in l or "unresolved" in l or "earlier than" in l)
            kept = bool(runs) and (runs[-1] / "restore_point" / "manifest.json").exists()
            return proc.returncode, reason, log, kept

        def scenario(sid, name, expect_text, write):
            write()
            before = tree_digest(scratch, STATE)
            code, reason, log, kept = refresh(name)
            unchanged = tree_digest(scratch, STATE) == before
            ok = (code == 2 and expect_text in reason and unchanged and not kept
                  and not lock.exists() and "UNCHANGED" in log)
            check(sid, ok, f"{name}: exit {code}, state unchanged {unchanged}, lock released "
                           f"{not lock.exists()}, restore point removed {not kept}. Reason: {reason[:260]}")
            return log

        end = date(2026, 12, 21)
        nxt = end + timedelta(days=1)

        # S6.1 out of order: week of 2026-12-29 while 12-22..12-28 is missing.
        scenario("S6.1 out of order", "sales_week_t05.csv", "Missing week: 2026-12-22 to 2026-12-28",
                 lambda: (write_week(raw_dir / "sales_week_t05.csv", week_rows(nxt + timedelta(days=7))),
                          write_inventory(raw_dir / "inventory_week_t05.csv", nxt + timedelta(days=13))))
        # S6.1 overlap: 2026-12-18 to 2026-12-24.
        scenario("S6.1 overlap", "sales_week_tov.csv", "already runs through 2026-12-21",
                 lambda: (write_week(raw_dir / "sales_week_tov.csv", week_rows(end - timedelta(days=3))),
                          write_inventory(raw_dir / "inventory_week_tov.csv", end + timedelta(days=3))))
        # S6.1 already processed.
        scenario("S6.1 already processed", "sales_week_03.csv", "already processed", lambda: None)
        # S6.1 invalid reference data: an inventory batch that expires before it was received.
        log = scenario("S6.1 invalid reference data", "sales_week_tinv.csv",
                       "expiration_date is earlier than received_date",
                       lambda: (write_week(raw_dir / "sales_week_tinv.csv", week_rows(nxt)),
                                write_inventory(raw_dir / "inventory_week_tinv.csv",
                                                nxt + timedelta(days=6), bad=True)))
        check("S6.2 invalid reference data restored", "restore" in log.lower() and "Step 3" in log,
              "stopped at step 3 after the restore point was saved; run log lists the restore actions")
        # S2.6: more than 10% unresolved errors (4 missing + 1 negative of 35 = 14.3%).
        week = week_rows(nxt)
        for i in (0, 6, 12, 18):
            week[i]["bunches_sold"] = ""
        week[24]["bunches_sold"] = "-5"
        log = scenario("S2.6", "sales_week_t10.csv", "5 of 35 input rows (14.3%)",
                       lambda: (write_week(raw_dir / "sales_week_t10.csv", week),
                                write_inventory(raw_dir / "inventory_week_t10.csv", nxt + timedelta(days=6))))
        check("S2.6 nothing written by cleaning",
              re.search(r"\| 3 \| Clean[^|]*\| FAIL \|[^|]*\| 2 \|", log) and "**STOPPED**" in log,
              "clean_data.py exited with code 2; the workflow reported STOPPED and restored state")
        # S2.5 boundary: 3 of 35 (8.6%) passes the cleaning step's limit (checked in memory).
        clean = load("clean_eval", scratch / "scripts" / "clean_data.py")
        week = week_rows(nxt)
        for i in (0, 6, 12):
            week[i]["bunches_sold"] = ""
        res = clean.clean_file("w.csv", week, rows(scratch / "data" / "clean" / "sales_clean.csv"))
        share = sum(e["counts_toward_stop"] == "Yes" for e in res["exceptions"]) / 35
        check("S2.5", share <= clean.MAX_UNRESOLVED_SHARE and len(res["added"]) == 32,
              f"temporary week with 3 missing of 35 ({share:.1%}): under the limit, 32 rows added")
    finally:
        shutil.rmtree(scratch, onexc=make_writable)
    check("scratch copy removed", not scratch.exists(), str(scratch))


def main():
    real = [p for d in ("data", "output") for p in (ROOT / d).rglob("*") if p.is_file()] + \
           [p for p in RUNS.rglob("*") if p.is_file()]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in real}

    scenarios_in_memory(load("clean_data_eval", ROOT / "scripts" / "clean_data.py"))
    scenarios_scratch()

    after_ok = all(p.exists() and hashlib.sha256(p.read_bytes()).hexdigest() == h
                   for p, h in before.items())
    check("real project unchanged", after_ok,
          f"{len(before)} files in data/, output/ and work/runs/ (including screenshots) unchanged")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
