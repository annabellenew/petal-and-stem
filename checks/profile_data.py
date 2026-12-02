"""Profile Petal & Stem raw CSV files without changing them.

Detects data-quality problems directly from the raw data. It does NOT
read work/data-generation/injected_issues.csv.

File types are recognized by their header columns, so the script can
profile any mix of sales, inventory, and supplier files:

    python checks/profile_data.py                       # all CSVs in data/raw/
    python checks/profile_data.py data/raw/sales_week_02.csv data/raw/inventory_week_02.csv
    python checks/profile_data.py --output work/profiles/my_profile.md

Detection rules (fixed in advance, not tuned to the generated data):
- Reporting period of a sales file: the unbroken run of sale dates
  ending at the latest sale date.
- Missing flower-day: a date in the reporting period with no record
  for a flower.
- Exact duplicate: a row identical to an earlier row in the same file.
- Conflicting duplicate: same date and flower_type as an earlier row
  in the same file, with any other field different.
- Cross-file duplicate: same date and flower_type in two different
  files (identical or conflicting).
- Unusually large quantity: bunches_sold above the flower's extreme
  outlier fence, Q3 + 3 x IQR, computed from all non-negative
  quantities for that flower across the profiled sales files.
- Late-arriving record: recorded_date later than date.
- Invalid values: anything that breaks notes/data-dictionary.md
  (types, allowed values, approved validation checks).

The script only reads files. Output is a Markdown report.
"""

import argparse
import csv
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DEFAULT_OUTPUT = PROJECT_ROOT / "work" / "profiles" / "raw_profile.md"
EXCLUDED_NAMES = {"injected_issues.csv"}  # never profiled or read

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

SALES_FIELDS = ["date", "flower_type", "bunches_sold", "stockout", "recorded_date"]
INVENTORY_FIELDS = ["batch_id", "flower_type", "available_bunches", "received_date",
                    "expiration_date", "snapshot_date"]
SUPPLIER_FIELDS = ["flower_type", "pack_size", "lead_time_days", "cost_per_bunch",
                   "shelf_life_days"]

OUTLIER_IQR_MULTIPLIER = 3.0

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
INT_RE = re.compile(r"-?\d+")
DECIMAL_RE = re.compile(r"-?\d+(\.\d+)?")


# ---------------------------------------------------------------- parsing

def parse_date(text):
    if not DATE_RE.fullmatch(text or ""):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def parse_int(text):
    return int(text) if INT_RE.fullmatch(text or "") else None


def parse_decimal(text):
    return float(text) if DECIMAL_RE.fullmatch(text or "") else None


def load_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        rows = []
        for line_number, row in enumerate(reader, start=2):
            row = {k: (v if v is not None else "") for k, v in row.items() if k is not None}
            row["_line"] = line_number
            rows.append(row)
    return header, rows


def file_kind(header):
    if "bunches_sold" in header:
        return "sales"
    if "batch_id" in header:
        return "inventory"
    if "pack_size" in header:
        return "suppliers"
    return "unknown"


def fmt(value, places=1):
    return f"{value:.{places}f}"


def pct(part, whole):
    return f"{part / whole:.1%}" if whole else "n/a"


class Report:
    def __init__(self):
        self.lines = []

    def add(self, *lines):
        self.lines.extend(lines)

    def table(self, headers, rows):
        if not rows:
            self.add("None found.", "")
            return
        self.add("| " + " | ".join(headers) + " |",
                 "|" + "|".join("---" for _ in headers) + "|")
        for row in rows:
            self.add("| " + " | ".join(str(c) for c in row) + " |")
        self.add("")

    def text(self):
        return "\n".join(self.lines) + "\n"


# ---------------------------------------------------------------- sales

def reporting_period(sale_dates):
    """Unbroken run of sale dates ending at the latest sale date.

    Records dated before a gap (for example a record resent from an
    earlier week) fall outside the period and are reported separately.
    """
    if not sale_dates:
        return (None, None)
    present = set(sale_dates)
    end = max(present)
    start = end
    while date.fromordinal(start.toordinal() - 1) in present:
        start = date.fromordinal(start.toordinal() - 1)
    return (start, end)


def analyze_sales_file(name, header, rows):
    """Return a dict of per-file findings."""
    f = {"name": name, "rows": rows, "header": header}
    f["missing_columns"] = [c for c in SALES_FIELDS if c not in header]
    f["extra_columns"] = [c for c in header if c not in SALES_FIELDS]

    f["missing"] = Counter()
    f["invalid"] = []  # (line, field, value, reason)
    for row in rows:
        for field in SALES_FIELDS:
            if row.get(field, "") == "":
                f["missing"][field] += 1
        row["_date"] = parse_date(row.get("date", ""))
        row["_recorded"] = parse_date(row.get("recorded_date", ""))
        row["_qty"] = parse_int(row.get("bunches_sold", ""))
        for field, parsed in (("date", row["_date"]), ("recorded_date", row["_recorded"])):
            if row.get(field) and parsed is None:
                f["invalid"].append((row["_line"], field, row[field], "not a valid YYYY-MM-DD date"))
        if row.get("bunches_sold") and row["_qty"] is None:
            f["invalid"].append((row["_line"], "bunches_sold", row["bunches_sold"], "not an integer"))
        if row.get("flower_type") and row["flower_type"] not in FLOWERS:
            f["invalid"].append((row["_line"], "flower_type", row["flower_type"], "not an approved flower"))
        if row.get("stockout") and row["stockout"] not in ("Yes", "No"):
            f["invalid"].append((row["_line"], "stockout", row["stockout"], "not Yes or No"))
        if row["_date"] and row["_recorded"] and row["_recorded"] < row["_date"]:
            f["invalid"].append((row["_line"], "recorded_date", row["recorded_date"],
                                 "earlier than the sale date"))

    sale_dates = [r["_date"] for r in rows if r["_date"]]
    f["date_range"] = (min(sale_dates), max(sale_dates)) if sale_dates else (None, None)
    f["period"] = reporting_period(sale_dates)

    # Duplicates within the file.
    signature = lambda r: tuple(r.get(c, "") for c in SALES_FIELDS)
    seen_rows = {}
    seen_keys = {}
    f["exact_dups"] = []       # (line, first line, row)
    f["conflict_dups"] = []    # (line, first line, key, differing fields)
    for row in rows:
        sig = signature(row)
        key = (row.get("date"), row.get("flower_type"))
        if sig in seen_rows:
            f["exact_dups"].append((row["_line"], seen_rows[sig]["_line"], row))
        elif key in seen_keys:
            first = seen_keys[key]
            diff = [c for c in SALES_FIELDS if first.get(c) != row.get(c)]
            f["conflict_dups"].append((row["_line"], first["_line"], key, diff, first, row))
        seen_rows.setdefault(sig, row)
        seen_keys.setdefault(key, row)

    # Missing flower-days and records dated before the reporting period.
    start, end = f["period"]
    f["missing_days"] = []
    f["before_period"] = []
    if start and end:
        present = {(r["_date"], r.get("flower_type")) for r in rows if r["_date"]}
        day = start
        while day <= end:
            for flower in FLOWERS:
                if (day, flower) not in present:
                    f["missing_days"].append((day, flower))
            day = date.fromordinal(day.toordinal() + 1)
        f["before_period"] = [r for r in rows if r["_date"] and r["_date"] < start]
    f["expected_flower_days"] = ((end - start).days + 1) * len(FLOWERS) if start and end else 0

    f["negatives"] = [r for r in rows if r["_qty"] is not None and r["_qty"] < 0]
    f["late"] = [r for r in rows if r["_date"] and r["_recorded"] and r["_recorded"] > r["_date"]]
    return f


def outlier_fences(sales_files):
    fences = {}
    for flower in FLOWERS:
        values = sorted(r["_qty"] for f in sales_files for r in f["rows"]
                        if r.get("flower_type") == flower and r["_qty"] is not None and r["_qty"] >= 0)
        if len(values) < 4:
            continue
        q1, median, q3 = statistics.quantiles(values, n=4, method="inclusive")
        fences[flower] = {"q1": q1, "median": median, "q3": q3,
                          "fence": q3 + OUTLIER_IQR_MULTIPLIER * (q3 - q1)}
    return fences


def cross_file_duplicates(sales_files):
    """Keys that appear in more than one file."""
    by_key = defaultdict(list)
    for f in sales_files:
        for row in f["rows"]:
            if row["_date"] and row.get("flower_type"):
                by_key[(row["date"], row["flower_type"])].append((f["name"], row))
    results = []
    for key, entries in sorted(by_key.items()):
        files = sorted({name for name, _ in entries})
        if len(files) < 2:
            continue
        signatures = {tuple(r.get(c, "") for c in SALES_FIELDS) for _, r in entries}
        kind = "identical" if len(signatures) == 1 else "conflicting"
        detail = "; ".join(f"{name} line {r['_line']}: sold={r['bunches_sold'] or '(blank)'}, "
                           f"stockout={r['stockout'] or '(blank)'}, recorded={r['recorded_date']}"
                           for name, r in entries)
        results.append((key, files, kind, detail))
    return results


def profiling_basis(sales_files, fences):
    """One record per date and flower, used only to describe distributions.

    Takes the first occurrence of each key, and skips rows with a missing,
    invalid, negative, or above-fence quantity. Nothing is written back.
    """
    basis = {}
    for f in sales_files:
        for row in f["rows"]:
            qty = row["_qty"]
            flower = row.get("flower_type")
            if row["_date"] is None or flower not in FLOWERS or qty is None or qty < 0:
                continue
            if flower in fences and qty > fences[flower]["fence"]:
                continue
            basis.setdefault((row["_date"], flower), row)
    return list(basis.values())


# ---------------------------------------------------------------- inventory

def analyze_inventory_file(name, header, rows, suppliers):
    f = {"name": name, "rows": rows}
    f["missing_columns"] = [c for c in INVENTORY_FIELDS if c not in header]
    f["missing"] = Counter()
    f["invalid"] = []
    for row in rows:
        for field in INVENTORY_FIELDS:
            if row.get(field, "") == "":
                f["missing"][field] += 1
        row["_qty"] = parse_int(row.get("available_bunches", ""))
        for field in ("received_date", "expiration_date", "snapshot_date"):
            row["_" + field] = parse_date(row.get(field, ""))
            if row.get(field) and row["_" + field] is None:
                f["invalid"].append((row["_line"], field, row[field], "not a valid YYYY-MM-DD date"))
        if row.get("available_bunches") and row["_qty"] is None:
            f["invalid"].append((row["_line"], "available_bunches", row["available_bunches"], "not an integer"))
        elif row["_qty"] is not None and row["_qty"] < 0:
            f["invalid"].append((row["_line"], "available_bunches", row["available_bunches"], "negative"))
        elif row["_qty"] == 0:
            f["invalid"].append((row["_line"], "available_bunches", "0", "zero-quantity batch listed"))
        if row.get("flower_type") and row["flower_type"] not in FLOWERS:
            f["invalid"].append((row["_line"], "flower_type", row["flower_type"], "not an approved flower"))
        rec, exp, snap = row["_received_date"], row["_expiration_date"], row["_snapshot_date"]
        if rec and snap and rec > snap:
            f["invalid"].append((row["_line"], "received_date", row["received_date"], "later than snapshot_date"))
        if rec and exp and exp < rec:
            f["invalid"].append((row["_line"], "expiration_date", row["expiration_date"], "earlier than received_date"))
        if exp and snap and exp < snap:
            f["invalid"].append((row["_line"], "expiration_date", row["expiration_date"],
                                 "already expired on snapshot_date"))
        terms = suppliers.get(row.get("flower_type"))
        if rec and exp and terms and terms.get("_shelf") is not None:
            if (exp - rec).days != terms["_shelf"]:
                f["invalid"].append((row["_line"], "expiration_date", row["expiration_date"],
                                     f"received + shelf life ({terms['_shelf']} days) would be "
                                     f"{date.fromordinal(rec.toordinal() + terms['_shelf'])}"))
    ids = Counter(r.get("batch_id") for r in rows)
    for batch_id, count in ids.items():
        if batch_id and count > 1:
            f["invalid"].append(("-", "batch_id", batch_id, f"appears {count} times"))
    snaps = sorted({r["_snapshot_date"] for r in rows if r["_snapshot_date"]})
    f["snapshot_dates"] = snaps
    return f


def matching_sales_name(inventory_name):
    if inventory_name == "inventory.csv":
        return "sales_history.csv"
    return inventory_name.replace("inventory_", "sales_", 1)


# ---------------------------------------------------------------- suppliers

def analyze_supplier_file(name, header, rows):
    f = {"name": name, "rows": rows}
    f["missing_columns"] = [c for c in SUPPLIER_FIELDS if c not in header]
    f["missing"] = Counter()
    f["invalid"] = []
    for row in rows:
        for field in SUPPLIER_FIELDS:
            if row.get(field, "") == "":
                f["missing"][field] += 1
        row["_pack"] = parse_int(row.get("pack_size", ""))
        row["_lead"] = parse_int(row.get("lead_time_days", ""))
        row["_shelf"] = parse_int(row.get("shelf_life_days", ""))
        row["_cost"] = parse_decimal(row.get("cost_per_bunch", ""))
        checks = [
            ("pack_size", row["_pack"], lambda v: v > 0, "must be an integer greater than zero"),
            ("lead_time_days", row["_lead"], lambda v: v >= 0, "must be a non-negative integer"),
            ("shelf_life_days", row["_shelf"], lambda v: v > 0, "must be an integer greater than zero"),
            ("cost_per_bunch", row["_cost"], lambda v: v >= 0, "must be a non-negative number"),
        ]
        for field, value, ok, reason in checks:
            if row.get(field) and (value is None or not ok(value)):
                f["invalid"].append((row["_line"], field, row[field], reason))
        if row.get("flower_type") and row["flower_type"] not in FLOWERS:
            f["invalid"].append((row["_line"], "flower_type", row["flower_type"], "not an approved flower"))
    counts = Counter(r.get("flower_type") for r in rows)
    for flower in FLOWERS:
        if counts[flower] == 0:
            f["invalid"].append(("-", "flower_type", flower, "no supplier terms"))
        elif counts[flower] > 1:
            f["invalid"].append(("-", "flower_type", flower, f"{counts[flower]} rows (expected 1)"))
    return f


# ---------------------------------------------------------------- report

def write_sales_section(rep, sales_files, fences, cross):
    rep.add("## Sales Files", "")

    rep.add("### Record Counts and Date Ranges", "",
            "Reporting period = the unbroken run of sale dates ending at the latest sale date. "
            "Expected flower-days = days in the period x 5 flowers.", "")
    rep.table(["File", "Records", "Sale dates", "Reporting period", "Expected flower-days",
               "Distinct flower-days"],
              [(f["name"], len(f["rows"]),
                f"{f['date_range'][0]} to {f['date_range'][1]}",
                f"{f['period'][0]} to {f['period'][1]}",
                f["expected_flower_days"],
                len({(r['date'], r.get('flower_type')) for r in f["rows"]}))
               for f in sales_files])

    rep.add("### Schema", "")
    schema_rows = [(f["name"], ", ".join(f["missing_columns"]) or "none",
                    ", ".join(f["extra_columns"]) or "none") for f in sales_files]
    rep.table(["File", "Missing columns", "Unexpected columns"], schema_rows)

    rep.add("### Missing Values by Field", "")
    rep.table(["File"] + SALES_FIELDS + ["Total"],
              [[f["name"]] + [f["missing"][c] for c in SALES_FIELDS] + [sum(f["missing"].values())]
               for f in sales_files])
    details = [(f["name"], r["_line"], r["date"], r["flower_type"], c)
               for f in sales_files for r in f["rows"] for c in SALES_FIELDS if r.get(c, "") == ""]
    rep.add("Missing value locations:", "")
    rep.table(["File", "Line", "Date", "Flower", "Blank field"], details)

    rep.add("### Missing Flower-Days", "",
            "A date in the reporting period with no record for a flower.", "")
    rep.table(["File", "Date", "Flower"],
              [(f["name"], d, fl) for f in sales_files for d, fl in f["missing_days"]])

    rep.add("### Records Dated Before the Reporting Period", "")
    rep.table(["File", "Line", "Date", "Flower", "Sold", "Stockout", "Recorded"],
              [(f["name"], r["_line"], r["date"], r["flower_type"], r["bunches_sold"],
                r["stockout"], r["recorded_date"]) for f in sales_files for r in f["before_period"]])

    rep.add("### Invalid Values", "")
    rep.table(["File", "Line", "Field", "Value", "Problem"],
              [(f["name"], *inv) for f in sales_files for inv in f["invalid"]])

    rep.add("### Exact Duplicates (within a file)", "")
    rep.table(["File", "Line", "Copy of line", "Date", "Flower", "Sold", "Stockout", "Recorded"],
              [(f["name"], line, first, r["date"], r["flower_type"], r["bunches_sold"],
                r["stockout"], r["recorded_date"])
               for f in sales_files for line, first, r in f["exact_dups"]])

    rep.add("### Conflicting Duplicates (within a file)", "")
    rep.table(["File", "Lines", "Date", "Flower", "Differing fields", "First row", "Second row"],
              [(f["name"], f"{first}, {line}", key[0], key[1], ", ".join(diff),
                " / ".join(a.get(c, "") for c in diff), " / ".join(b.get(c, "") for c in diff))
               for f in sales_files for line, first, key, diff, a, b in f["conflict_dups"]])

    rep.add("### Duplicate Records Across Files", "")
    rep.table(["Date", "Flower", "Files", "Type", "Details"],
              [(k[0], k[1], ", ".join(files), kind, detail) for k, files, kind, detail in cross])

    rep.add("### Negative Sales Quantities", "")
    rep.table(["File", "Line", "Date", "Flower", "Sold"],
              [(f["name"], r["_line"], r["date"], r["flower_type"], r["bunches_sold"])
               for f in sales_files for r in f["negatives"]])

    rep.add("### Unusually Large Sales Quantities", "",
            f"Fence = Q3 + {OUTLIER_IQR_MULTIPLIER:g} x IQR per flower, from all non-negative "
            "quantities in the profiled sales files.", "")
    rep.table(["Flower", "Q1", "Median", "Q3", "Fence"],
              [(fl, fmt(v["q1"]), fmt(v["median"]), fmt(v["q3"]), fmt(v["fence"]))
               for fl, v in fences.items()])
    large = [(f["name"], r["_line"], r["date"], WEEKDAYS[r["_date"].weekday()] if r["_date"] else "",
              r["flower_type"], r["bunches_sold"], fmt(fences[r["flower_type"]]["fence"]))
             for f in sales_files for r in f["rows"]
             if r["_qty"] is not None and r.get("flower_type") in fences
             and r["_qty"] > fences[r["flower_type"]]["fence"]]
    rep.add("Records above the fence:", "")
    rep.table(["File", "Line", "Date", "Day", "Flower", "Sold", "Fence"], large)
    top = []
    for fl in FLOWERS:
        if fl not in fences:
            continue
        within = sorted((r["_qty"], r["date"]) for f in sales_files for r in f["rows"]
                        if r.get("flower_type") == fl and r["_qty"] is not None
                        and 0 <= r["_qty"] <= fences[fl]["fence"])
        top.append((fl, ", ".join(f"{q} ({d})" for q, d in within[-3:][::-1])))
    rep.add("Highest values within the fence (for context):", "")
    rep.table(["Flower", "Top three"], top)

    rep.add("### Late-Arriving Records", "",
            "recorded_date later than the sale date.", "")
    late_rows = [(f["name"], r["_line"], r["date"], r["flower_type"], r["recorded_date"],
                  (r["_recorded"] - r["_date"]).days) for f in sales_files for r in f["late"]]
    rep.table(["File", "Line", "Sale date", "Flower", "Recorded", "Days late"], late_rows)
    lags = Counter((r["_recorded"] - r["_date"]).days
                   for f in sales_files for r in f["rows"] if r["_date"] and r["_recorded"])
    rep.add("Recording lag distribution (days late: records): "
            + ", ".join(f"{k}: {v}" for k, v in sorted(lags.items())), "")

    rep.add("### Stockouts", "",
            "Percentages use records with a Yes or No value.", "")
    so_rows = []
    for f in sales_files:
        yes = sum(r.get("stockout") == "Yes" for r in f["rows"])
        known = sum(r.get("stockout") in ("Yes", "No") for r in f["rows"])
        so_rows.append((f["name"], yes, known, pct(yes, known), f["missing"]["stockout"]))
    rep.table(["File", "Stockouts", "Records with value", "Stockout rate", "Blank"], so_rows)
    by_flower = []
    for fl in FLOWERS:
        rows = [r for f in sales_files for r in f["rows"] if r.get("flower_type") == fl]
        yes = sum(r.get("stockout") == "Yes" for r in rows)
        known = sum(r.get("stockout") in ("Yes", "No") for r in rows)
        by_flower.append((fl, yes, known, pct(yes, known)))
    rep.add("All sales files combined, by flower:", "")
    rep.table(["Flower", "Stockouts", "Records with value", "Stockout rate"], by_flower)
    by_day = []
    for i, day in enumerate(WEEKDAYS):
        rows = [r for f in sales_files for r in f["rows"] if r["_date"] and r["_date"].weekday() == i]
        yes = sum(r.get("stockout") == "Yes" for r in rows)
        known = sum(r.get("stockout") in ("Yes", "No") for r in rows)
        by_day.append((day, yes, known, pct(yes, known)))
    rep.add("All sales files combined, by day of week:", "")
    rep.table(["Day", "Stockouts", "Records with value", "Stockout rate"], by_day)

    basis = profiling_basis(sales_files, fences)
    rep.add("### Sales Distributions", "",
            f"Descriptive only, based on {len(basis)} flower-days: the first record for each date "
            "and flower, excluding missing, negative, and above-fence quantities. No data was "
            "changed. Stockout days understate true demand.", "")
    dist = []
    for fl in FLOWERS:
        q = [r["_qty"] for r in basis if r["flower_type"] == fl]
        if not q:
            continue
        dist.append((fl, len(q), fmt(statistics.mean(q)), fmt(statistics.median(q)),
                     fmt(statistics.stdev(q)) if len(q) > 1 else "n/a", min(q), max(q), sum(q)))
    rep.table(["Flower", "Days", "Mean", "Median", "Std dev", "Min", "Max", "Total"], dist)
    rep.add("Mean bunches sold by day of week:", "")
    dow = []
    for fl in FLOWERS:
        cells = []
        for i in range(7):
            q = [r["_qty"] for r in basis if r["flower_type"] == fl and r["_date"].weekday() == i]
            cells.append(fmt(statistics.mean(q)) if q else "n/a")
        dow.append([fl] + cells)
    totals = []
    for i in range(7):
        days = {r["_date"] for r in basis if r["_date"].weekday() == i}
        q = sum(r["_qty"] for r in basis if r["_date"].weekday() == i)
        totals.append(fmt(q / len(days)) if days else "n/a")
    dow.append(["All flowers (per day)"] + totals)
    rep.table(["Flower"] + WEEKDAYS, dow)
    monthly = defaultdict(lambda: defaultdict(int))
    for r in basis:
        monthly[r["_date"].strftime("%Y-%m")][r["flower_type"]] += r["_qty"]
    rep.add("Total bunches sold by month:", "")
    rep.table(["Month"] + FLOWERS,
              [[m] + [monthly[m][fl] for fl in FLOWERS] for m in sorted(monthly)])


def write_inventory_section(rep, inventory_files, sales_by_name):
    rep.add("## Inventory Files", "")
    rep.add("### Record Counts, Missing and Invalid Values", "")
    rep.table(["File", "Batches", "Missing columns", "Missing values", "Invalid values",
               "Snapshot date(s)"],
              [(f["name"], len(f["rows"]), ", ".join(f["missing_columns"]) or "none",
                sum(f["missing"].values()), len(f["invalid"]),
                ", ".join(str(d) for d in f["snapshot_dates"]) or "none")
               for f in inventory_files])
    rep.add("Invalid values:", "")
    rep.table(["File", "Line", "Field", "Value", "Problem"],
              [(f["name"], *inv) for f in inventory_files for inv in f["invalid"]])

    rep.add("### Snapshot Freshness", "",
            "Decision 28: each snapshot_date must match the latest sale date in its sales file.", "")
    fresh = []
    for f in inventory_files:
        sales_name = matching_sales_name(f["name"])
        sales = sales_by_name.get(sales_name)
        latest = sales["date_range"][1] if sales else None
        snap = f["snapshot_dates"][-1] if f["snapshot_dates"] else None
        if latest is None or snap is None:
            status = "cannot check (sales file not profiled)" if latest is None else "no snapshot date"
        elif len(f["snapshot_dates"]) > 1:
            status = "MISMATCH: more than one snapshot date"
        else:
            gap = (latest - snap).days
            status = "matches" if gap == 0 else f"MISMATCH: snapshot is {gap} day(s) older than sales"
        fresh.append((f["name"], snap, sales_name, latest, status))
    rep.table(["Inventory file", "Snapshot", "Sales file", "Latest sale date", "Status"], fresh)

    rep.add("### Inventory Quantities by Flower Type", "")
    rows = []
    for f in inventory_files:
        for fl in FLOWERS:
            batches = [r for r in f["rows"] if r.get("flower_type") == fl]
            qty = sum(r["_qty"] for r in batches if r["_qty"] is not None)
            rows.append((f["name"], fl, len(batches), qty))
    rep.table(["File", "Flower", "Batches", "Bunches available"], rows)

    rep.add("### Expiration Dates", "",
            "Days left = expiration_date minus snapshot_date. A batch is usable through its "
            "expiration date.", "")
    exp_rows = []
    for f in inventory_files:
        for r in f["rows"]:
            snap, exp, rec = r["_snapshot_date"], r["_expiration_date"], r["_received_date"]
            exp_rows.append((f["name"], r.get("batch_id"), r.get("flower_type"), r.get("available_bunches"),
                             r.get("received_date"), r.get("expiration_date"),
                             (exp - snap).days if exp and snap else "n/a",
                             (snap - rec).days if snap and rec else "n/a"))
    rep.table(["File", "Batch", "Flower", "Bunches", "Received", "Expires", "Days left",
               "Age on snapshot (days)"], exp_rows)


def write_supplier_section(rep, supplier_files):
    rep.add("## Supplier Files", "")
    for f in supplier_files:
        rep.add(f"### {f['name']}", "")
        rep.add(f"Records: {len(f['rows'])}. Missing columns: {', '.join(f['missing_columns']) or 'none'}. "
                f"Missing values: {sum(f['missing'].values())}. Invalid values: {len(f['invalid'])}.", "")
        rep.table(["Flower", "Pack size", "Lead time (days)", "Cost per bunch", "Shelf life (days)",
                   "Cost per pack"],
                  [(r.get("flower_type"), r.get("pack_size"), r.get("lead_time_days"),
                    r.get("cost_per_bunch"), r.get("shelf_life_days"),
                    fmt(r["_pack"] * r["_cost"], 2) if r["_pack"] is not None and r["_cost"] is not None else "n/a")
                   for r in f["rows"]])
        if f["invalid"]:
            rep.table(["Line", "Field", "Value", "Problem"], f["invalid"])


def main():
    parser = argparse.ArgumentParser(description="Profile Petal & Stem raw CSV files.")
    parser.add_argument("files", nargs="*", type=Path,
                        help="CSV files to profile (default: every CSV in data/raw/)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    paths = args.files or sorted(DEFAULT_RAW_DIR.glob("*.csv"))
    paths = [p for p in paths if p.name not in EXCLUDED_NAMES]
    if not paths:
        print("No CSV files to profile.")
        return 1

    loaded = []
    unknown = []
    for path in paths:
        header, rows = load_csv(path)
        kind = file_kind(header)
        (unknown if kind == "unknown" else loaded).append((path, kind, header, rows))

    supplier_files = [analyze_supplier_file(p.name, h, r) for p, k, h, r in loaded if k == "suppliers"]
    supplier_terms = {r.get("flower_type"): r for f in supplier_files for r in f["rows"]}
    sales_files = [analyze_sales_file(p.name, h, r) for p, k, h, r in loaded if k == "sales"]
    inventory_files = [analyze_inventory_file(p.name, h, r, supplier_terms)
                       for p, k, h, r in loaded if k == "inventory"]
    fences = outlier_fences(sales_files) if sales_files else {}
    cross = cross_file_duplicates(sales_files)

    rep = Report()
    rep.add("# Raw Data Profile", "",
            "Generated by checks/profile_data.py. Read-only: no files were changed. "
            "work/data-generation/injected_issues.csv was not read.", "",
            "Files profiled: " + ", ".join(p.name for p, *_ in loaded), "")
    if unknown:
        rep.add("Unrecognized files (skipped): " + ", ".join(p.name for p, *_ in unknown), "")
    if sales_files:
        write_sales_section(rep, sales_files, fences, cross)
    if inventory_files:
        write_inventory_section(rep, inventory_files, {f["name"]: f for f in sales_files})
    if supplier_files:
        write_supplier_section(rep, supplier_files)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rep.text(), encoding="utf-8")

    # Console summary.
    print(f"Profiled {len(loaded)} files. Report: {args.output}")
    for f in sales_files:
        print(f"  {f['name']:<22} rows={len(f['rows']):<4} missing={sum(f['missing'].values())} "
              f"invalid={len(f['invalid'])} exact_dup={len(f['exact_dups'])} "
              f"conflict_dup={len(f['conflict_dups'])} negative={len(f['negatives'])} "
              f"late={len(f['late'])} missing_days={len(f['missing_days'])} "
              f"before_period={len(f['before_period'])}")
    large = sum(1 for f in sales_files for r in f["rows"]
                if r["_qty"] is not None and r.get("flower_type") in fences
                and r["_qty"] > fences[r["flower_type"]]["fence"])
    print(f"  above outlier fence: {large}; cross-file duplicate keys: {len(cross)}")
    for f in inventory_files + supplier_files:
        print(f"  {f['name']:<22} rows={len(f['rows']):<4} missing={sum(f['missing'].values())} "
              f"invalid={len(f['invalid'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
