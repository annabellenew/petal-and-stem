"""Generate synthetic raw data for the Petal & Stem flower shop.

All data is synthetic. The generator uses only the Python standard
library and one random number generator seeded with 42, so running it
again produces byte-identical files.

How the data is produced
------------------------
1. A day-by-day simulation runs from a two-week warm-up period through
   2026-12-21. Each day, customer demand for each flower is drawn from a
   Poisson distribution (base demand x weekday factor x holiday factor).
   Sales are limited to the bunches on hand; when demand exceeds stock,
   the day is a stockout. Stock is sold oldest-expiration first, and
   batches are discarded at the end of their expiration date.
2. The simulated shop restocks on Mondays and Thursdays using a simple
   rule of thumb that ignores holidays. This historical replenishment
   is part of the synthetic story only. It is not the system's ordering
   recommendation.
3. Inventory snapshots are end-of-day counts on 2026-11-30 and at the
   end of each weekly sales file.
4. A small number of data-quality problems are injected into the sales
   history and into weekly files 02 and 03. Weekly file 01 is clean.
   Every injected problem is listed in the issue log so evaluation
   tests know the expected answers. Cleaning scripts must not read
   the issue log.

Usage
-----
    python scripts/generate_data.py
    python scripts/generate_data.py --out-dir <dir> --log-dir <dir>

The script refuses to run if any output file already exists, so it never
overwrites raw data.
"""

import argparse
import csv
import hashlib
import math
import random
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

SEED = 42

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_LOG_DIR = PROJECT_ROOT / "work" / "data-generation"

HISTORY_START = date(2026, 6, 1)
HISTORY_END = date(2026, 11, 30)
WARMUP_DAYS = 14  # simulated but not written, so stock exists on 2026-06-01

# (sales file, inventory file, first day, last day)
WEEKS = [
    ("sales_week_01.csv", "inventory_week_01.csv", date(2026, 12, 1), date(2026, 12, 7)),
    ("sales_week_02.csv", "inventory_week_02.csv", date(2026, 12, 8), date(2026, 12, 14)),
    ("sales_week_03.csv", "inventory_week_03.csv", date(2026, 12, 15), date(2026, 12, 21)),
]
SIM_END = WEEKS[-1][3]

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
BATCH_CODES = {"Rose": "ROS", "Tulip": "TUL", "Lily": "LIL", "Carnation": "CAR", "Daisy": "DAI"}

# Supplier terms are constant across all runs (Decision 28).
SUPPLIERS = {
    "Rose":      {"pack_size": 10, "lead_time_days": 2, "cost_per_bunch": 6.50, "shelf_life_days": 7},
    "Tulip":     {"pack_size": 10, "lead_time_days": 2, "cost_per_bunch": 4.25, "shelf_life_days": 5},
    "Lily":      {"pack_size": 5,  "lead_time_days": 3, "cost_per_bunch": 7.75, "shelf_life_days": 10},
    "Carnation": {"pack_size": 12, "lead_time_days": 1, "cost_per_bunch": 3.00, "shelf_life_days": 14},
    "Daisy":     {"pack_size": 8,  "lead_time_days": 1, "cost_per_bunch": 3.50, "shelf_life_days": 7},
}

# Average bunches demanded per day before weekday and holiday factors.
BASE_DEMAND = {"Rose": 14, "Tulip": 9, "Lily": 6, "Carnation": 10, "Daisy": 8}

# Monday..Sunday. The factors average exactly 1.0.
WEEKDAY_FACTORS = [0.85, 0.85, 0.90, 1.00, 1.25, 1.40, 0.75]

DELIVERY_WEEKDAYS = (0, 3)  # Monday and Thursday
RESTOCK_COVER_FACTOR = 1.15  # simulated shop stocks 15% above base demand
RESTOCK_NOISE = (0.90, 1.10)  # owner's estimate varies +/-10%


def nth_weekday(year, month, weekday, n):
    """Return the nth given weekday (Monday=0) of a month."""
    first = date(year, month, 1)
    offset = (weekday - first.weekday()) % 7
    return first + timedelta(days=offset + 7 * (n - 1))


def holiday_windows():
    """Holiday demand windows as (name, first day, last day, factor)."""
    fathers_day = nth_weekday(2026, 6, 6, 3)   # third Sunday of June
    thanksgiving = nth_weekday(2026, 11, 3, 4)  # fourth Thursday of November
    return [
        ("Father's Day", fathers_day - timedelta(days=2), fathers_day, 1.30),
        ("Independence Day", date(2026, 7, 2), date(2026, 7, 4), 1.20),
        ("Thanksgiving", thanksgiving - timedelta(days=3), thanksgiving, 1.60),
        ("Christmas season", date(2026, 12, 14), date(2026, 12, 24), 1.50),
    ]


HOLIDAYS = holiday_windows()


def holiday_factor(day):
    for _name, first, last, factor in HOLIDAYS:
        if first <= day <= last:
            return factor
    return 1.0


def poisson(rng, mean):
    """Knuth's Poisson sampler using only rng.random() (stable across Python versions)."""
    limit = math.exp(-mean)
    k = 0
    p = 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def days_until_next_delivery(day):
    for step in range(1, 8):
        if (day + timedelta(days=step)).weekday() in DELIVERY_WEEKDAYS:
            return step
    raise AssertionError("no delivery weekday configured")


def simulate(rng):
    """Run the daily simulation. Returns (sales rows, snapshots by date)."""
    snapshot_dates = {HISTORY_END} | {week[3] for week in WEEKS}
    batches = {flower: [] for flower in FLOWERS}
    sales = []
    snapshots = {}

    day = HISTORY_START - timedelta(days=WARMUP_DAYS)
    while day <= SIM_END:
        for flower in FLOWERS:
            terms = SUPPLIERS[flower]
            stock = batches[flower]

            # Morning delivery on delivery days.
            if day.weekday() in DELIVERY_WEEKDAYS:
                cover_days = days_until_next_delivery(day)
                planned = (BASE_DEMAND[flower] * cover_days * RESTOCK_COVER_FACTOR
                           * rng.uniform(*RESTOCK_NOISE))
                on_hand = sum(b["qty"] for b in stock)
                shortfall = planned - on_hand
                if shortfall > 0:
                    packs = math.ceil(shortfall / terms["pack_size"])
                    stock.append({
                        "batch_id": f"{BATCH_CODES[flower]}-{day:%Y%m%d}",
                        "received": day,
                        "expiration": day + timedelta(days=terms["shelf_life_days"]),
                        "qty": packs * terms["pack_size"],
                    })

            # Customer demand and sales, oldest expiration first.
            mean = BASE_DEMAND[flower] * WEEKDAY_FACTORS[day.weekday()] * holiday_factor(day)
            demand = poisson(rng, mean)
            available = sum(b["qty"] for b in stock)
            sold = min(demand, available)
            remaining = sold
            for batch in sorted(stock, key=lambda b: b["expiration"]):
                take = min(batch["qty"], remaining)
                batch["qty"] -= take
                remaining -= take

            # End of day: drop empty batches and batches at their last usable date.
            batches[flower] = [b for b in stock if b["qty"] > 0 and b["expiration"] > day]

            if day >= HISTORY_START:
                sales.append({
                    "date": day,
                    "flower_type": flower,
                    "bunches_sold": sold,
                    "stockout": demand > available,
                })

        if day in snapshot_dates:
            rows = []
            for flower in FLOWERS:
                for b in sorted(batches[flower], key=lambda b: b["received"]):
                    rows.append({
                        "batch_id": b["batch_id"],
                        "flower_type": flower,
                        "available_bunches": str(b["qty"]),
                        "received_date": b["received"].isoformat(),
                        "expiration_date": b["expiration"].isoformat(),
                        "snapshot_date": day.isoformat(),
                    })
            snapshots[day] = rows

        day += timedelta(days=1)

    return sales, snapshots


def to_csv_row(sale):
    return {
        "date": sale["date"].isoformat(),
        "flower_type": sale["flower_type"],
        "bunches_sold": str(sale["bunches_sold"]),
        "stockout": "Yes" if sale["stockout"] else "No",
        "recorded_date": sale["date"].isoformat(),
    }


class Injector:
    """Injects data-quality problems into one file's rows and logs each one."""

    def __init__(self, rng, file_name, rows, log):
        self.rng = rng
        self.file_name = file_name
        self.rows = rows
        self.log = log
        self.used = set()

    def pick(self, count, condition=lambda row: True):
        eligible = [i for i, row in enumerate(self.rows)
                    if i not in self.used and condition(row)]
        chosen = sorted(self.rng.sample(eligible, count))
        self.used.update(chosen)
        return chosen

    def record(self, issue_type, row, field, clean_value, injected_value, description):
        self.log.append({
            "file": self.file_name,
            "issue_type": issue_type,
            "date": row["date"],
            "flower_type": row["flower_type"],
            "field": field,
            "clean_value": clean_value,
            "injected_value": injected_value,
            "description": description,
        })

    def missing(self, field, count):
        for i in self.pick(count):
            row = self.rows[i]
            self.record("missing_value", row, field, row[field], "", f"{field} left blank")
            row[field] = ""

    def negative(self, count):
        for i in self.pick(count, lambda r: int(r["bunches_sold"]) > 0):
            row = self.rows[i]
            clean = row["bunches_sold"]
            row["bunches_sold"] = str(-int(clean))
            self.record("negative_quantity", row, "bunches_sold", clean, row["bunches_sold"],
                        "sign flipped to negative")

    def unusual(self, count):
        not_holiday = lambda r: (holiday_factor(date.fromisoformat(r["date"])) == 1.0
                                 and int(r["bunches_sold"]) > 0)
        for i in self.pick(count, not_holiday):
            row = self.rows[i]
            clean = row["bunches_sold"]
            multiplier = self.rng.randint(8, 12)
            row["bunches_sold"] = str(int(clean) * multiplier)
            self.record("unusual_quantity", row, "bunches_sold", clean, row["bunches_sold"],
                        f"multiplied by {multiplier} on a non-holiday day")

    def late(self, count, min_delay, max_delay, latest_recorded):
        def fits(row):
            return date.fromisoformat(row["date"]) + timedelta(days=min_delay) <= latest_recorded
        for i in self.pick(count, fits):
            row = self.rows[i]
            sale_day = date.fromisoformat(row["date"])
            longest = min(max_delay, (latest_recorded - sale_day).days)
            delay = self.rng.randint(min_delay, longest)
            clean = row["recorded_date"]
            row["recorded_date"] = (sale_day + timedelta(days=delay)).isoformat()
            self.record("late_arriving", row, "recorded_date", clean, row["recorded_date"],
                        f"recorded {delay} days after the sale date")

    def exact_duplicates(self, count):
        for i in self.pick(count):
            copy = dict(self.rows[i])
            self.rows.append(copy)
            self.record("exact_duplicate", copy, "(entire row)", "", "",
                        "identical copy of an existing row in this file")

    def conflicting_duplicates(self, count):
        for i in self.pick(count, lambda r: int(r["bunches_sold"]) >= 6):
            original = self.rows[i]
            copy = dict(original)
            change = self.rng.choice([-1, 1]) * self.rng.randint(2, 5)
            copy["bunches_sold"] = str(int(original["bunches_sold"]) + change)
            self.rows.append(copy)
            self.record("conflicting_duplicate", copy, "bunches_sold", original["bunches_sold"],
                        copy["bunches_sold"],
                        "second row with the same date and flower but a different quantity")


def sort_sales(rows):
    order = {flower: i for i, flower in enumerate(FLOWERS)}
    rows.sort(key=lambda r: (r["date"], order[r["flower_type"]], r["recorded_date"]))


def build_sales_files(rng, sales, log):
    """Return {file name: rows} with data-quality problems injected."""
    def rows_between(first, last):
        return [to_csv_row(s) for s in sales if first <= s["date"] <= last]

    files = {}

    # Sales history: problems spread through June-November.
    history = rows_between(HISTORY_START, HISTORY_END)
    inj = Injector(rng, "sales_history.csv", history, log)
    inj.missing("bunches_sold", 4)
    inj.missing("stockout", 2)
    inj.negative(3)
    inj.unusual(3)
    inj.late(4, 3, 9, HISTORY_END)
    inj.exact_duplicates(3)
    inj.conflicting_duplicates(2)
    files["sales_history.csv"] = history

    # Week 01: clean baseline (Decision 26).
    files["sales_week_01.csv"] = rows_between(WEEKS[0][2], WEEKS[0][3])

    # Week 02: one row is held back and arrives late in week 03.
    week2 = rows_between(WEEKS[1][2], WEEKS[1][3])
    inj2 = Injector(rng, "sales_week_02.csv", week2, log)
    held_back = week2[inj2.pick(1)[0]]
    week2.remove(held_back)
    inj2.used.clear()  # indices shifted after removal
    inj2.missing("bunches_sold", 1)
    inj2.negative(1)
    inj2.unusual(1)
    inj2.late(1, 2, 3, WEEKS[1][3])
    inj2.exact_duplicates(1)
    files["sales_week_02.csv"] = week2

    # Week 03.
    week3 = rows_between(WEEKS[2][2], WEEKS[2][3])
    inj3 = Injector(rng, "sales_week_03.csv", week3, log)
    inj3.missing("stockout", 1)
    inj3.conflicting_duplicates(1)

    late_row = dict(held_back)
    delay_day = WEEKS[2][2] + timedelta(days=rng.randint(0, 2))
    late_row["recorded_date"] = delay_day.isoformat()
    week3.append(late_row)
    inj3.record("late_arriving", late_row, "recorded_date", held_back["recorded_date"],
                late_row["recorded_date"],
                "row missing from sales_week_02.csv and delivered in this file")

    # Re-sent copy of a week 02 row that week 02 already contains unchanged.
    logged_week2 = {(e["date"], e["flower_type"]) for e in log if e["file"] == "sales_week_02.csv"}
    resend_candidates = [r for r in week2 if (r["date"], r["flower_type"]) not in logged_week2]
    resent = dict(rng.choice(resend_candidates))
    week3.append(resent)
    inj3.record("cross_file_duplicate", resent, "(entire row)", "", "",
                "identical copy of a row already in sales_week_02.csv")
    files["sales_week_03.csv"] = week3

    for rows in files.values():
        sort_sales(rows)
    return files


SALES_FIELDS = ["date", "flower_type", "bunches_sold", "stockout", "recorded_date"]
INVENTORY_FIELDS = ["batch_id", "flower_type", "available_bunches", "received_date",
                    "expiration_date", "snapshot_date"]
SUPPLIER_FIELDS = ["flower_type", "pack_size", "lead_time_days", "cost_per_bunch",
                   "shelf_life_days"]
LOG_FIELDS = ["file", "issue_type", "date", "flower_type", "field", "clean_value",
              "injected_value", "description"]


def write_csv(path, fields, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--log-dir", type=Path, default=DEFAULT_LOG_DIR)
    args = parser.parse_args()

    raw_names = (["sales_history.csv", "inventory.csv", "suppliers.csv"]
                 + [name for week in WEEKS for name in week[:2]])
    targets = [args.out_dir / name for name in raw_names] + [args.log_dir / "injected_issues.csv"]
    existing = [str(p) for p in targets if p.exists()]
    if existing:
        print("Refusing to overwrite existing files:", *existing, sep="\n  ")
        return 1

    rng = random.Random(SEED)
    sales, snapshots = simulate(rng)
    log = []
    sales_files = build_sales_files(rng, sales, log)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.log_dir.mkdir(parents=True, exist_ok=True)

    for name, rows in sales_files.items():
        write_csv(args.out_dir / name, SALES_FIELDS, rows)
    write_csv(args.out_dir / "inventory.csv", INVENTORY_FIELDS, snapshots[HISTORY_END])
    for _sales_name, inventory_name, _first, last in WEEKS:
        write_csv(args.out_dir / inventory_name, INVENTORY_FIELDS, snapshots[last])
    supplier_rows = [{"flower_type": f, **{k: (f"{v:.2f}" if k == "cost_per_bunch" else str(v))
                                           for k, v in SUPPLIERS[f].items()}}
                     for f in FLOWERS]
    write_csv(args.out_dir / "suppliers.csv", SUPPLIER_FIELDS, supplier_rows)
    write_csv(args.log_dir / "injected_issues.csv", LOG_FIELDS, log)

    # Summary.
    print(f"Seed: {SEED}")
    print("\nFiles written (rows exclude header):")
    for path in targets:
        with open(path, encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        date_field = "snapshot_date" if "inventory" in path.name else "date"
        dates = sorted(r[date_field] for r in rows if date_field in r)
        span = f"{dates[0]} to {dates[-1]}" if dates and date_field in rows[0] else ""
        print(f"  {path.name:<24} {len(rows):>4} rows  {span:<26} sha256 {sha256(path)[:16]}")

    print("\nInjected issues by file:")
    for (file_name, issue), count in sorted(Counter((e["file"], e["issue_type"]) for e in log).items()):
        print(f"  {file_name:<20} {issue:<22} {count}")
    print(f"  Total: {len(log)}")

    stockouts = sum(s["stockout"] for s in sales)
    print(f"\nSimulated stockout flower-days: {stockouts} of {len(sales)} "
          f"({stockouts / len(sales):.1%})")
    for flower in FLOWERS:
        n = sum(s["stockout"] for s in sales if s["flower_type"] == flower)
        print(f"  {flower:<10} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
