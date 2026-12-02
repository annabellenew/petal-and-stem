"""Verify that the Streamlit dashboard shows exactly what the database holds.

Runs app.py headlessly with Streamlit's AppTest and compares the displayed
figures with values queried directly from data/petal_and_stem.db. Read-only
for the real database; the freshness test uses a temporary copy.

Run with the project virtual environment:

    .venv\\Scripts\\python checks/verify_dashboard.py

Exit code 0 when every check passes, 1 otherwise.
"""

import os
import re
import shutil
import sqlite3
import sys
import tempfile
from datetime import date, timedelta
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app.py"
DB = ROOT / "data" / "petal_and_stem.db"
ASSUMPTIONS = ROOT / "notes" / "synthetic-assumptions.md"
CONFIG = ROOT / ".streamlit" / "config.toml"
FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
PLURAL = {"Rose": "Roses", "Tulip": "Tulips", "Lily": "Lilies", "Carnation": "Carnations",
          "Daisy": "Daisies"}


def fmt_bunches(value):
    # Decision 63: forecast-based quantities are always shown with 2 decimals.
    return f"{value:,.2f}"


def nice_date(iso):
    d = date.fromisoformat(str(iso))
    return f"{d:%a} {d.day} {d:%b %Y}"


def holiday_windows():
    """Read the known holiday windows independently from notes/synthetic-assumptions.md."""
    windows = []
    for line in ASSUMPTIONS.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*([^|]+?)\s*\|\s*(\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})\s*\|", line)
        if m:
            windows.append((m.group(1), date.fromisoformat(m.group(2)),
                            date.fromisoformat(m.group(3))))
    return windows


def db_orders(db_path, flowers=FLOWERS):
    conn = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    end = conn.execute("SELECT history_end_date FROM workflow_runs WHERE status = 'verified' "
                       "ORDER BY history_end_date DESC, loaded_at DESC LIMIT 1").fetchone()[0]
    cols = ["flower_type", "current_inventory", "forecast_demand_7d", "recommended_bunches",
            "recommended_packs", "pack_size", "estimated_order_cost", "delivery_date",
            "expected_waste_existing", "expected_waste_new_order", "expected_waste_total",
            "pre_delivery_shortage", "days_between_cycles", "forecast_start", "forecast_end",
            "carryover_after_horizon", "usable_inventory", "pack_rounding_excess",
            "expected_waste_new_order"]
    rows = conn.execute(f"SELECT {', '.join(cols)} FROM order_recommendations "
                        f"WHERE history_end_date = ?", (end,)).fetchall()
    conn.close()
    rows = [dict(zip(cols, r)) for r in rows if r[0] in flowers]
    return end, sorted(rows, key=lambda r: FLOWERS.index(r["flower_type"]))


def expected_metrics(rows):
    return {
        "Recommended order": f"{sum(int(r['recommended_bunches']) for r in rows):,} bunches",
        "Estimated purchasing cost": f"${sum(float(r['estimated_order_cost']) for r in rows):,.2f}",
        "Forecast weekly demand":
            f"{fmt_bunches(round(sum(float(r['forecast_demand_7d']) for r in rows), 2))} bunches",
        "Total expected waste":
            f"{fmt_bunches(round(sum(float(r['expected_waste_total']) for r in rows), 2))} bunches",
    }


def run_app(db_path, flowers=None):
    os.environ["PETAL_DB"] = str(db_path)
    at = AppTest.from_file(str(APP), default_timeout=60).run()
    if flowers is not None:
        at.multiselect[0].set_value(flowers).run()
    return at


def main():
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    source = APP.read_text(encoding="utf-8")
    check("app reads SQLite, not the output CSV files",
          "sqlite3" in source and ".csv" not in source and "output/" not in source)

    # Full view.
    end, rows = db_orders(DB)
    at = run_app(DB)
    check("app runs without exceptions", not at.exception, str(at.exception))
    shown = {m.label: m.value for m in at.metric}
    exp = expected_metrics(rows)
    for label, value in exp.items():
        check(f"metric '{label}' = {value}", shown.get(label) == value, f"shown {shown.get(label)}")

    purchases = at.dataframe[0].value
    check("purchase table lists all five flowers in order",
          list(purchases["Flower"]) == [r["flower_type"] for r in rows])
    check("purchase table values match the database",
          all(abs(p["In stock now (bunches)"] - float(r["current_inventory"])) < 1e-9
              and abs(p["Forecast demand, 7 days (bunches)"] - float(r["forecast_demand_7d"])) < 1e-9
              and int(p["Order (bunches)"]) == int(r["recommended_bunches"])
              and p["Supplier packs"] == f"{int(r['recommended_packs'])} x {int(r['pack_size'])}"
              and abs(p["Estimated cost"] - float(r["estimated_order_cost"])) < 1e-9
              and r["delivery_date"][-2:].lstrip("0") in p["Expected delivery"]
              for (_, p), r in zip(purchases.iterrows(), rows)))

    waste = at.dataframe[1].value
    check("expiration table matches existing / new order / total waste",
          all(abs(w["From current stock (bunches)"] - float(r["expected_waste_existing"])) < 1e-9
              and abs(w["From new order (bunches)"] - float(r["expected_waste_new_order"])) < 1e-9
              and abs(w["Total expected waste (bunches)"] - float(r["expected_waste_total"])) < 1e-9
              for (_, w), r in zip(waste.iterrows(), rows)))

    warnings = [w.value for w in at.warning]
    errors = [e.value for e in at.error]
    between = [r for r in rows if int(r["days_between_cycles"]) > 0]
    check(f"between-delivery alerts shown for {len(between)} flowers",
          sum("between weekly deliveries" in w for w in warnings) == len(between))
    check("pre-delivery shortage alerts match the database",
          sum("before delivery" in e for e in errors)
          == sum(float(r["pre_delivery_shortage"]) > 0 for r in rows))
    check("new-order waste explained where it exists",
          sum("new order" in w for w in warnings)
          == sum(float(r["expected_waste_new_order"]) > 0 for r in rows))
    text = " ".join(str(m.value) for m in at.markdown) + " ".join(i.value for i in at.info)
    check("synthetic-data label and forecast limitations are shown",
          "Synthetic demonstration data" in text and "underestimate" in text
          and "do not guarantee" in text)
    check("snapshot date and planning period are shown",
          "Inventory counted" in text and "Planning period" in text)

    # Decision 63: presentation improvements.
    md = " ".join(str(m.value) for m in at.markdown)
    check("'What to order' list shows each flower's order, packs, cost and delivery",
          "What to order" in md and all(
              f">{r['flower_type']}<" in md
              and f"{int(r['recommended_bunches']):,} bunches" in md
              and f"{int(r['recommended_packs'])} pack" in md and f"of {int(r['pack_size'])}" in md
              and f"${float(r['estimated_order_cost']):,.2f}" in md
              and f"Arrives {nice_date(r['delivery_date'])}" in md
              for r in rows if int(r["recommended_bunches"]) > 0))
    start, stop = (date.fromisoformat(rows[0]["forecast_start"]),
                   date.fromisoformat(rows[0]["forecast_end"]))
    overlapping = [n for n, a, b in holiday_windows() if max(start, a) <= min(stop, b)]
    holiday_msgs = [w for w in warnings if "Holiday demand window" in w]
    check(f"holiday warning shown only when the plan overlaps a known window "
          f"({', '.join(overlapping) or 'none'})",
          len(holiday_msgs) == (1 if overlapping else 0)
          and all(n in (holiday_msgs or [""])[0] for n in overlapping),
          f"warnings: {holiday_msgs}")
    if overlapping:
        check("holiday warning says quantities include no holiday increase",
              bool(holiday_msgs) and "include no holiday increase" in holiday_msgs[0])
    between_msgs = [w for w in warnings if "between weekly deliveries" in w]
    check("between-delivery alerts: plain grammar and 2-decimal leftovers",
          all("day in between" not in w and "days in between" not in w and "Sales on" in w
              for w in between_msgs)
          and all(f"rely on {fmt_bunches(float(r['carryover_after_horizon']))} leftover" in md_w
                  for r, md_w in zip(between, between_msgs)))
    check("current stock shown as whole bunches",
          all(float(v) == int(v) for v in purchases["In stock now (bunches)"])
          and '"%d"' in "".join(str(getattr(d.proto, "columns", "")) for d in at.dataframe[:1]))
    captions = " ".join(c.value for c in at.caption)
    check("footer date is friendly (no ISO timestamp)",
          "loaded " in captions and not re.search(r"\d{4}-\d{2}-\d{2}T\d", captions))
    legend = re.findall(r'aria-label="Chart legend">(.*?)</ul>', md)
    check("chart legend lists the selected flowers",
          len(legend) == 1 and re.findall(r"</span>(\w+)</li>", legend[0]) == FLOWERS)
    # Decision 64: outside user review.
    infos = [i.value for i in at.info]
    waste_total = round(sum(float(r["expected_waste_total"]) for r in rows), 2)
    stock = sum(float(r["usable_inventory"]) for r in rows)
    extra = round(sum(float(r["pack_rounding_excess"]) for r in rows), 2)
    explain = [i for i in infos if i.startswith(f"**Why expected waste is {fmt_bunches(waste_total)} bunches**")]
    check("waste explanation shown with database figures (stock, pack rounding, caution)",
          len(explain) == 1
          and f"all {stock:,.0f} bunches in stock" in explain[0]
          and f"Rounding adds {fmt_bunches(extra)} extra bunches" in explain[0]
          and "no safety stock" in explain[0] and "waste will be higher" in explain[0],
          f"info boxes: {infos}")
    about = [e for e in at.expander if e.label == "How the forecast works and other details"]
    outside = " ".join(str(m.value) for m in at.main.markdown)
    check("'About these numbers' details are collapsible; key limits stay visible",
          len(about) == 1
          and any("How demand is forecast" in str(m.value) for m in about[0].markdown)
          and not any("Key limits" in str(m.value) for m in about[0].markdown)
          and "**Key limits:**" in outside and "underestimate holiday demand" in outside
          and "do not guarantee future sales" in outside and "no safety stock" in outside
          and "recommendations only" in outside)
    check("holiday warning kept (Decision 64)",
          sum("Holiday demand window" in w for w in warnings) == (1 if overlapping else 0))
    check("Deploy button hidden: client.toolbarMode = viewer",
          re.search(r'^toolbarMode\s*=\s*"viewer"', CONFIG.read_text(encoding="utf-8"), re.M))

    # Filter.
    _, tulip = db_orders(DB, ["Tulip"])
    at_f = run_app(DB, ["Tulip"])
    shown_f = {m.label: m.value for m in at_f.metric}
    check("filter: Tulip-only metrics match the database",
          shown_f == expected_metrics(tulip), f"shown {shown_f}")
    check("filter: tables show only Tulip",
          list(at_f.dataframe[0].value["Flower"]) == ["Tulip"]
          and list(at_f.dataframe[2].value.index) == ["Tulip"])
    md_f = " ".join(str(m.value) for m in at_f.markdown)
    check("filter: single flower has no legend, caption names it; list shows only Tulip",
          'aria-label="Chart legend"' not in md_f
          and any(c.value == "Forecast for Tulips." for c in at_f.caption)
          and ">Tulip<" in md_f and ">Rose<" not in md_f)
    at_2 = run_app(DB, ["Lily", "Rose"])
    md_2 = " ".join(str(m.value) for m in at_2.markdown)
    legend_2 = re.findall(r'aria-label="Chart legend">(.*?)</ul>', md_2)
    check("filter: legend shows only the two selected flowers, in fixed order",
          len(legend_2) == 1 and re.findall(r"</span>(\w+)</li>", legend_2[0]) == ["Rose", "Lily"])

    # Freshness: a newer verified run is shown; an unverified run is ignored.
    # Test dates are relative to the latest real run so they never clash with it.
    newer_end = (date.fromisoformat(end) + timedelta(days=7)).isoformat()
    failed_end = (date.fromisoformat(end) + timedelta(days=14)).isoformat()
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "copy.db"
        shutil.copy(DB, copy)
        conn = sqlite3.connect(copy)
        for new_end, status, extra in ((newer_end, "verified", 1), (failed_end, "failed", 50)):
            for table in ("order_recommendations", "demand_forecasts"):
                cols = [c[1] for c in conn.execute(f"PRAGMA table_info({table})")]
                sel = ", ".join("?" if c == "history_end_date" else
                                f"recommended_bunches + {extra}" if c == "recommended_bunches"
                                else c for c in cols)
                conn.execute(f"INSERT INTO {table} ({', '.join(cols)}) SELECT {sel} FROM {table} "
                             f"WHERE history_end_date = ?", (new_end, end))
            run_cols = [c[1] for c in conn.execute("PRAGMA table_info(workflow_runs)")]
            sel = ", ".join("?" if c in ("run_id", "history_end_date", "status") else c
                            for c in run_cols)
            params = [f"run-{new_end}" if c == "run_id" else new_end if c == "history_end_date"
                      else status for c in run_cols if c in ("run_id", "history_end_date", "status")]
            conn.execute(f"INSERT INTO workflow_runs ({', '.join(run_cols)}) SELECT {sel} "
                         f"FROM workflow_runs WHERE run_id = 'run-{end}'", params)
            # The copied run is a week later, so its planning period moves a week too.
            conn.execute("UPDATE order_recommendations SET forecast_start = date(forecast_start, "
                         "'+7 days'), forecast_end = date(forecast_end, '+7 days') "
                         "WHERE history_end_date = ?", (new_end,))
        conn.commit()
        conn.close()
        at_new = run_app(copy)
        shown_new = {m.label: m.value for m in at_new.metric}
        _, newer = db_orders(copy)
        check(f"freshness: newer verified run ({newer_end}) is shown, failed run ignored",
              shown_new == expected_metrics(newer)
              and shown_new["Recommended order"] != exp["Recommended order"],
              f"shown {shown_new}")
        n_start = date.fromisoformat(newer[0]["forecast_start"])
        n_stop = date.fromisoformat(newer[0]["forecast_end"])
        n_overlap = any(max(n_start, a) <= min(n_stop, b) for _, a, b in holiday_windows())
        check(f"holiday warning follows the window for the {n_start} to {n_stop} plan "
              f"({'expected' if n_overlap else 'not expected'})",
              sum("Holiday demand window" in w.value for w in at_new.warning) == int(n_overlap))
    os.environ.pop("PETAL_DB", None)

    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<{width}} {'' if ok else detail}")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
