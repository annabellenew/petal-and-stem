"""Clean one raw sales file into the Petal & Stem cleaned sales history.

Applies the approved cleaning rules (decisions.md, Decisions 31-35):

  C1  Missing bunches_sold            -> exclude
  C2  Missing stockout                -> keep, stockout = Unknown
  C3  Exact duplicate in the file     -> keep one copy, remove the others
  C4  Conflicting duplicate in file   -> exclude every row for that flower-day
  C5  Flower-day already in history   -> identical: skip; conflicting: exclude for review
  C6  Late-arriving record            -> accept and flag
  C7  Negative bunches_sold           -> exclude
  C8  Above Q3 + 3 x IQR fence        -> keep, flag for owner review,
                                         excluded from forecasting until reviewed
  C9  Missing flower-day              -> do not fill, report as a gap
  C10 Invalid values                  -> exclude

Raw files are only read, never changed. Outputs in data/clean/:

  sales_clean.csv       one record per date + flower_type
  sales_exceptions.csv  every input row that was not added, with rule and reason
  processed_files.csv   one line per processed input file (with SHA-256)

A Markdown report is written to work/cleaning/.

The script stops without writing anything (exit code 2) when a critical
stop condition from Decision 35 is met.

Usage:
    python scripts/clean_data.py data/raw/sales_history.csv
    python scripts/clean_data.py data/raw/sales_week_01.csv
    python scripts/clean_data.py <sales-file> --inventory <file> --suppliers <file>
"""

import argparse
import csv
import hashlib
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"
REPORT_DIR = PROJECT_ROOT / "work" / "cleaning"

CLEAN_NAME = "sales_clean.csv"
EXCEPTIONS_NAME = "sales_exceptions.csv"
MANIFEST_NAME = "processed_files.csv"

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
SALES_FIELDS = ["date", "flower_type", "bunches_sold", "stockout", "recorded_date"]
INVENTORY_FIELDS = ["batch_id", "flower_type", "available_bunches", "received_date",
                    "expiration_date", "snapshot_date"]
SUPPLIER_FIELDS = ["flower_type", "pack_size", "lead_time_days", "cost_per_bunch",
                   "shelf_life_days"]
CLEAN_FIELDS = ["date", "flower_type", "bunches_sold", "stockout", "recorded_date",
                "late_arriving", "days_late", "outlier_flag", "review_status",
                "use_for_forecast", "source_file", "source_line"]
EXCEPTION_FIELDS = ["source_file", "source_line", "date", "flower_type", "bunches_sold",
                    "stockout", "recorded_date", "rule", "action", "reason",
                    "counts_toward_stop"]
MANIFEST_FIELDS = ["file_name", "sha256", "processed_at", "input_rows", "rows_added",
                   "rows_excluded_unresolved", "rows_removed_resolved", "rows_flagged"]

MAX_UNRESOLVED_SHARE = 0.10   # Decision 35
OUTLIER_IQR_MULTIPLIER = 3.0  # Decision 32
MIN_VALUES_FOR_FENCE = 20

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
INT_RE = re.compile(r"-?\d+")
DECIMAL_RE = re.compile(r"-?\d+(\.\d+)?")


class StopWorkflow(Exception):
    """A critical stop condition (Decision 35)."""


# ------------------------------------------------------------------ helpers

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


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        header = reader.fieldnames or []
        rows = []
        for line, row in enumerate(reader, start=2):
            clean = {k: (v or "") for k, v in row.items() if k is not None}
            clean["_line"] = line
            rows.append(clean)
    return header, rows


def write_csv_atomic(path, fields, rows):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n",
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def sort_key(row):
    return (row["date"], FLOWERS.index(row["flower_type"]))


def matching_inventory(sales_path):
    name = sales_path.name
    if name == "sales_history.csv":
        return sales_path.with_name("inventory.csv")
    if name.startswith("sales_"):
        return sales_path.with_name(name.replace("sales_", "inventory_", 1))
    return None


# ------------------------------------------------------------------ reference data

def validate_suppliers(path):
    problems = []
    if not path.exists():
        return [f"{path.name} not found"]
    header, rows = read_csv(path)
    missing = [c for c in SUPPLIER_FIELDS if c not in header]
    if missing:
        return [f"{path.name} missing columns: {', '.join(missing)}"]
    counts = Counter(r["flower_type"] for r in rows)
    for flower in FLOWERS:
        if counts[flower] != 1:
            problems.append(f"{path.name}: {flower} has {counts[flower]} rows (expected 1)")
    for r in rows:
        where = f"{path.name} line {r['_line']}"
        if r["flower_type"] not in FLOWERS:
            problems.append(f"{where}: unapproved flower '{r['flower_type']}'")
        pack, lead, shelf = (parse_int(r["pack_size"]), parse_int(r["lead_time_days"]),
                             parse_int(r["shelf_life_days"]))
        cost = parse_decimal(r["cost_per_bunch"])
        if pack is None or pack <= 0:
            problems.append(f"{where}: pack_size '{r['pack_size']}' must be greater than zero")
        if lead is None or lead < 0:
            problems.append(f"{where}: lead_time_days '{r['lead_time_days']}' must be non-negative")
        if shelf is None or shelf <= 0:
            problems.append(f"{where}: shelf_life_days '{r['shelf_life_days']}' must be greater than zero")
        if cost is None or cost < 0:
            problems.append(f"{where}: cost_per_bunch '{r['cost_per_bunch']}' must be non-negative")
    return problems


def validate_inventory(path, latest_sale_date):
    if path is None or not path.exists():
        return [f"matching inventory snapshot not found ({path})"]
    header, rows = read_csv(path)
    missing = [c for c in INVENTORY_FIELDS if c not in header]
    if missing:
        return [f"{path.name} missing columns: {', '.join(missing)}"]
    problems = []
    ids = Counter(r["batch_id"] for r in rows)
    problems += [f"{path.name}: batch_id {b} appears {n} times" for b, n in ids.items() if n > 1]
    snapshots = set()
    for r in rows:
        where = f"{path.name} line {r['_line']}"
        for field in INVENTORY_FIELDS:
            if r[field] == "":
                problems.append(f"{where}: {field} is missing")
        if r["flower_type"] and r["flower_type"] not in FLOWERS:
            problems.append(f"{where}: unapproved flower '{r['flower_type']}'")
        qty = parse_int(r["available_bunches"])
        if r["available_bunches"] and (qty is None or qty < 0):
            problems.append(f"{where}: available_bunches '{r['available_bunches']}' is invalid")
        rec, exp, snap = (parse_date(r["received_date"]), parse_date(r["expiration_date"]),
                          parse_date(r["snapshot_date"]))
        for field, parsed in (("received_date", rec), ("expiration_date", exp),
                              ("snapshot_date", snap)):
            if r[field] and parsed is None:
                problems.append(f"{where}: {field} '{r[field]}' is not a valid date")
        if rec and snap and rec > snap:
            problems.append(f"{where}: received_date is later than snapshot_date")
        if rec and exp and exp < rec:
            problems.append(f"{where}: expiration_date is earlier than received_date")
        if snap:
            snapshots.add(snap)
    if len(snapshots) > 1:
        problems.append(f"{path.name}: more than one snapshot_date")
    elif snapshots and latest_sale_date and snapshots != {latest_sale_date}:
        problems.append(f"{path.name}: snapshot_date {min(snapshots)} does not match the latest "
                        f"sale date {latest_sale_date} (Decision 28)")
    return problems


# ------------------------------------------------------------------ cleaning

def invalid_reason(row):
    """C10. Returns a reason string, or None if the row is valid."""
    for field in ("date", "flower_type", "recorded_date"):
        if row[field] == "":
            return f"required field {field} is missing"
    sale_day, recorded = parse_date(row["date"]), parse_date(row["recorded_date"])
    if sale_day is None:
        return f"date '{row['date']}' is not a valid YYYY-MM-DD date"
    if recorded is None:
        return f"recorded_date '{row['recorded_date']}' is not a valid YYYY-MM-DD date"
    if row["flower_type"] not in FLOWERS:
        return f"flower_type '{row['flower_type']}' is not an approved flower"
    if row["bunches_sold"] != "" and parse_int(row["bunches_sold"]) is None:
        return f"bunches_sold '{row['bunches_sold']}' is not an integer"
    if row["stockout"] not in ("Yes", "No", ""):
        return f"stockout '{row['stockout']}' is not Yes or No"
    if recorded < sale_day:
        return "recorded_date is earlier than the sale date"
    return None


def outlier_fences(values_by_flower):
    fences = {}
    for flower, values in values_by_flower.items():
        if len(values) < MIN_VALUES_FOR_FENCE:
            continue
        q1, _median, q3 = statistics.quantiles(sorted(values), n=4, method="inclusive")
        fences[flower] = {"q1": q1, "q3": q3, "fence": q3 + OUTLIER_IQR_MULTIPLIER * (q3 - q1)}
    return fences


def clean_file(file_name, rows, history):
    """Apply C1-C10 to one file. Returns a result dict; does not write anything."""
    exceptions = []

    def except_row(row, rule, action, reason, unresolved):
        exceptions.append({
            "source_file": file_name, "source_line": row["_line"],
            **{c: row[c] for c in SALES_FIELDS},
            "rule": rule, "action": action, "reason": reason,
            "counts_toward_stop": "Yes" if unresolved else "No",
        })

    # C3: exact duplicates within the file.
    seen, unique = {}, []
    for row in rows:
        signature = tuple(row[c] for c in SALES_FIELDS)
        if signature in seen:
            except_row(row, "C3", "Removed duplicate copy",
                       f"identical to line {seen[signature]} in the same file", False)
        else:
            seen[signature] = row["_line"]
            unique.append(row)

    # C4 groups are formed before C10, from every remaining row whose date and
    # flower_type identify a flower-day, so that a row failing field validation
    # still makes its flower-day conflicting (Codex review, error E6). Each row
    # still gets exactly one exception: invalid rows keep their C10 reason.
    def key_of(row):
        if parse_date(row["date"]) is None or row["flower_type"] not in FLOWERS:
            return None
        return (row["date"], row["flower_type"])

    groups = defaultdict(list)
    for row in unique:
        key = key_of(row)
        if key is not None:
            groups[key].append(row)

    def conflict_lines(row):
        key = key_of(row)
        group = groups.get(key, []) if key is not None else []
        return ", ".join(str(r["_line"]) for r in group) if len(group) > 1 else None

    # C10: invalid values.
    valid = []
    for row in unique:
        reason = invalid_reason(row)
        if reason:
            lines = conflict_lines(row)
            if lines:
                reason += (f"; also part of conflicting duplicate lines {lines} "
                           f"(same date and flower, different values)")
            except_row(row, "C10", "Excluded", reason, True)
        else:
            valid.append(row)

    # C4: conflicting duplicates within the file. A flower-day with more than one
    # distinct row is excluded entirely, even when some of its rows failed C10.
    single = []
    for row in valid:
        lines = conflict_lines(row)
        if lines:
            except_row(row, "C4", "Excluded pending owner review",
                       f"conflicting duplicate: lines {lines} share this date and flower "
                       f"with different values", True)
        else:
            single.append(row)

    # C1 and C7: missing or negative quantity.
    usable = []
    for row in single:
        if row["bunches_sold"] == "":
            except_row(row, "C1", "Excluded", "bunches_sold is missing", True)
        elif int(row["bunches_sold"]) < 0:
            except_row(row, "C7", "Excluded",
                       f"negative bunches_sold ({row['bunches_sold']})", True)
        else:
            usable.append(row)

    # C5: flower-day already in the cleaned history.
    history_by_key = {(r["date"], r["flower_type"]): r for r in history}
    new_rows = []
    for row in usable:
        existing = history_by_key.get((row["date"], row["flower_type"]))
        if existing is None:
            new_rows.append(row)
            continue
        new_stockout = row["stockout"] or "Unknown"
        same = (existing["bunches_sold"] == row["bunches_sold"]
                and existing["stockout"] == new_stockout)
        origin = f"{existing['source_file']} line {existing['source_line']}"
        if same:
            except_row(row, "C5", "Skipped (already in cleaned history)",
                       f"identical to cleaned record from {origin}", False)
        else:
            except_row(row, "C5", "Excluded pending owner review",
                       f"conflicts with cleaned record from {origin} "
                       f"(sold {existing['bunches_sold']}, stockout {existing['stockout']})", True)

    # C8 fences: from the cleaned history when it exists, otherwise from this file.
    if history:
        basis = defaultdict(list)
        for r in history:
            if r["outlier_flag"] == "No":
                basis[r["flower_type"]].append(int(r["bunches_sold"]))
        fence_source = "existing cleaned history (unflagged records)"
    else:
        basis = defaultdict(list)
        for r in new_rows:
            basis[r["flower_type"]].append(int(r["bunches_sold"]))
        fence_source = f"{file_name} (non-negative quantities after C1-C10)"
    fences = outlier_fences(basis)

    # Build cleaned records: C2, C6, C8.
    added = []
    for row in new_rows:
        sale_day, recorded = parse_date(row["date"]), parse_date(row["recorded_date"])
        days_late = (recorded - sale_day).days
        fence = fences.get(row["flower_type"], {}).get("fence")
        is_outlier = fence is not None and int(row["bunches_sold"]) > fence
        added.append({
            "date": row["date"],
            "flower_type": row["flower_type"],
            "bunches_sold": row["bunches_sold"],
            "stockout": row["stockout"] or "Unknown",
            "recorded_date": row["recorded_date"],
            "late_arriving": "Yes" if days_late > 0 else "No",
            "days_late": str(days_late),
            "outlier_flag": "Yes" if is_outlier else "No",
            "review_status": "Pending owner review" if is_outlier else "Not required",
            "use_for_forecast": "No" if is_outlier else "Yes",
            "source_file": file_name,
            "source_line": str(row["_line"]),
        })

    exceptions.sort(key=lambda e: e["source_line"])
    return {"added": added, "exceptions": exceptions, "fences": fences,
            "fence_source": fence_source}


def find_gaps(records):
    """C9: flower-days missing between the first and last date of the history."""
    if not records:
        return []
    present = {(r["date"], r["flower_type"]) for r in records}
    first = min(parse_date(r["date"]) for r in records)
    last = max(parse_date(r["date"]) for r in records)
    gaps = []
    for ordinal in range(first.toordinal(), last.toordinal() + 1):
        day = date.fromordinal(ordinal).isoformat()
        gaps += [(day, f) for f in FLOWERS if (day, f) not in present]
    return gaps


def self_check(file_name, input_rows, combined, exceptions_for_file, added):
    """Validation of the in-memory result before anything is written."""
    results = []
    keys = Counter((r["date"], r["flower_type"]) for r in combined)
    results.append(("date + flower_type is unique in the cleaned history",
                    all(n == 1 for n in keys.values())))
    results.append(("every input row is either added or recorded as an exception",
                    len(added) + len(exceptions_for_file) == input_rows
                    and len({r["source_line"] for r in added}
                            | {str(e["source_line"]) for e in exceptions_for_file}) == input_rows))
    results.append(("all cleaned quantities are non-negative integers",
                    all(parse_int(r["bunches_sold"]) is not None and int(r["bunches_sold"]) >= 0
                        for r in combined)))
    results.append(("all cleaned flower types are approved",
                    all(r["flower_type"] in FLOWERS for r in combined)))
    results.append(("stockout is Yes, No, or Unknown",
                    all(r["stockout"] in ("Yes", "No", "Unknown") for r in combined)))
    results.append(("recorded_date is never earlier than date",
                    all(r["recorded_date"] >= r["date"] for r in combined)))
    results.append(("outlier flags, review status, and forecast use are consistent",
                    all(review_state_ok(r) for r in combined)))
    return results


# Allowed (outlier_flag, review_status) -> use_for_forecast combinations.
REVIEW_STATES = {
    ("No", "Not required"): "Yes",
    ("Yes", "Pending owner review"): "No",
    ("Yes", "Reviewed: retained, excluded from forecasting"): "No",
    ("Yes", "Reviewed: approved for forecasting"): "Yes",
}


def review_state_ok(row):
    return REVIEW_STATES.get((row["outlier_flag"], row["review_status"])) == row["use_for_forecast"]


# ------------------------------------------------------------------ report

def write_report(path, ctx):
    lines = [f"# Cleaning Report: {ctx['file_name']}", "",
             f"Generated by scripts/clean_data.py on {ctx['processed_at']}.", "",
             f"- Input file: data/raw/{ctx['file_name']} (SHA-256 {ctx['sha']})",
             f"- Reference data: {ctx['inventory_name']}, {ctx['suppliers_name']} (valid)",
             f"- Cleaned history before: {ctx['history_before']} records",
             f"- Cleaned history after: {ctx['history_after']} records", "",
             "## Record Counts", "",
             "| Measure | Count |", "|---|---|",
             f"| Input rows | {ctx['input_rows']} |",
             f"| Added to cleaned history | {len(ctx['added'])} |",
             f"| Removed or skipped (resolved: C3, identical C5) | {ctx['resolved']} |",
             f"| Excluded (unresolved errors) | {ctx['unresolved']} |",
             f"| Unresolved share (stop if above {MAX_UNRESOLVED_SHARE:.0%}) | {ctx['share']:.1%} |",
             f"| Added with stockout Unknown (C2) | {ctx['unknown']} |",
             f"| Added and flagged late-arriving (C6) | {ctx['late']} |",
             f"| Added and flagged for owner review (C8) | {len(ctx['flagged'])} |",
             f"| Usable for forecasting from this file | {ctx['usable']} |", "",
             "## Exceptions by Rule", "",
             "| Rule | Action | Rows | Counts toward stop |", "|---|---|---|---|"]
    by_rule = Counter((e["rule"], e["action"], e["counts_toward_stop"]) for e in ctx["exceptions"])
    lines += [f"| {r} | {a} | {n} | {s} |" for (r, a, s), n in sorted(by_rule.items())] or ["| none | | 0 | |"]
    lines += ["", "## Excluded and Removed Rows", "",
              "| Line | Date | Flower | Sold | Stockout | Recorded | Rule | Reason |",
              "|---|---|---|---|---|---|---|---|"]
    lines += [f"| {e['source_line']} | {e['date']} | {e['flower_type']} | {e['bunches_sold']} | "
              f"{e['stockout']} | {e['recorded_date']} | {e['rule']} | {e['reason']} |"
              for e in ctx["exceptions"]] or ["| none | | | | | | | |"]
    lines += ["", "## Flagged for Owner Review (C8)", "",
              f"Fence = Q3 + {OUTLIER_IQR_MULTIPLIER:g} x IQR, computed from {ctx['fence_source']}. "
              "Flagged records are kept but excluded from forecasting until reviewed.", "",
              "| Flower | Q1 | Q3 | Fence |", "|---|---|---|---|"]
    lines += [f"| {f} | {v['q1']:.1f} | {v['q3']:.1f} | {v['fence']:.1f} |"
              for f, v in ctx["fences"].items()]
    lines += ["", "| Line | Date | Day | Flower | Sold | Stockout |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['source_line']} | {r['date']} | {parse_date(r['date']):%a} | {r['flower_type']} | "
              f"{r['bunches_sold']} | {r['stockout']} |" for r in ctx["flagged"]] or ["| none | | | | | |"]
    lines += ["", "## Late-Arriving Records Added (C6)", "",
              "| Line | Date | Flower | Recorded | Days late |", "|---|---|---|---|---|"]
    lines += [f"| {r['source_line']} | {r['date']} | {r['flower_type']} | {r['recorded_date']} | "
              f"{r['days_late']} |" for r in ctx["added"] if r["late_arriving"] == "Yes"] or ["| none | | | | |"]
    lines += ["", "## Gaps in the Cleaned History (C9)", "",
              f"{len(ctx['gaps'])} flower-days have no cleaned record. They are not filled.", "",
              "| Date | Flower |", "|---|---|"]
    lines += [f"| {d} | {f} |" for d, f in ctx["gaps"]] or ["| none | |"]
    lines += ["", "## Stop Conditions (Decision 35)", "",
              "| Condition | Result |", "|---|---|",
              "| Required columns present | Pass |",
              "| Reference data valid | Pass |",
              f"| Unresolved errors at or below {MAX_UNRESOLVED_SHARE:.0%} of input rows | "
              f"Pass ({ctx['share']:.1%}) |",
              f"| Usable sales records remain | Pass ({len(ctx['added'])} added) |",
              "", "## Validation Before Writing", "", "| Check | Result |", "|---|---|"]
    lines += [f"| {name} | {'Pass' if ok else 'FAIL'} |" for name, ok in ctx["checks"]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ main

def run(sales_path, inventory_path, suppliers_path, clean_dir, report_dir):
    file_name = sales_path.name
    if not sales_path.exists():
        raise StopWorkflow(f"sales file not found: {sales_path}")
    raw_hash_before = sha256(sales_path)
    header, rows = read_csv(sales_path)

    missing = [c for c in SALES_FIELDS if c not in header]
    if missing:
        raise StopWorkflow(f"required columns missing from {file_name}: {', '.join(missing)}")
    if not rows:
        raise StopWorkflow(f"{file_name} contains no records")

    latest = max((d for d in (parse_date(r["date"]) for r in rows) if d), default=None)
    reference_problems = (validate_inventory(inventory_path, latest)
                          + validate_suppliers(suppliers_path))
    if reference_problems:
        raise StopWorkflow("reference data is invalid:\n  " + "\n  ".join(reference_problems))

    clean_path = clean_dir / CLEAN_NAME
    exceptions_path = clean_dir / EXCEPTIONS_NAME
    manifest_path = clean_dir / MANIFEST_NAME
    history = read_csv(clean_path)[1] if clean_path.exists() else []
    old_exceptions = read_csv(exceptions_path)[1] if exceptions_path.exists() else []
    manifest = read_csv(manifest_path)[1] if manifest_path.exists() else []

    result = clean_file(file_name, rows, history)
    added, exceptions = result["added"], result["exceptions"]
    unresolved = sum(e["counts_toward_stop"] == "Yes" for e in exceptions)
    share = unresolved / len(rows)
    if share > MAX_UNRESOLVED_SHARE:
        raise StopWorkflow(f"{unresolved} of {len(rows)} input rows ({share:.1%}) have unresolved "
                           f"errors requiring exclusion (limit {MAX_UNRESOLVED_SHARE:.0%})")
    if not added:
        raise StopWorkflow(f"no usable sales records remain in {file_name} after cleaning")

    combined = sorted(history + added, key=sort_key)
    checks = self_check(file_name, len(rows), combined, exceptions, added)
    failed = [name for name, ok in checks if not ok]
    if failed:
        raise StopWorkflow("validation failed before writing: " + "; ".join(failed))

    processed_at = datetime.now().isoformat(timespec="seconds")
    flagged = [r for r in added if r["outlier_flag"] == "Yes"]
    manifest_row = {
        "file_name": file_name, "sha256": raw_hash_before, "processed_at": processed_at,
        "input_rows": len(rows), "rows_added": len(added),
        "rows_excluded_unresolved": unresolved,
        "rows_removed_resolved": len(exceptions) - unresolved, "rows_flagged": len(flagged),
    }

    if sha256(sales_path) != raw_hash_before:
        raise StopWorkflow(f"{file_name} changed while it was being read")

    clean_dir.mkdir(parents=True, exist_ok=True)
    write_csv_atomic(clean_path, CLEAN_FIELDS, combined)
    write_csv_atomic(exceptions_path, EXCEPTION_FIELDS, old_exceptions + exceptions)
    write_csv_atomic(manifest_path, MANIFEST_FIELDS, manifest + [manifest_row])

    ctx = {
        "file_name": file_name, "processed_at": processed_at, "sha": raw_hash_before,
        "inventory_name": inventory_path.name, "suppliers_name": suppliers_path.name,
        "history_before": len(history), "history_after": len(combined),
        "input_rows": len(rows), "added": added, "exceptions": exceptions,
        "resolved": len(exceptions) - unresolved, "unresolved": unresolved, "share": share,
        "unknown": sum(r["stockout"] == "Unknown" for r in added),
        "late": sum(r["late_arriving"] == "Yes" for r in added),
        "flagged": flagged, "usable": sum(r["use_for_forecast"] == "Yes" for r in added),
        "fences": result["fences"], "fence_source": result["fence_source"],
        "gaps": find_gaps(combined), "checks": checks,
    }
    report_path = report_dir / f"{sales_path.stem}_cleaning_report.md"
    write_report(report_path, ctx)

    print(f"Cleaned {file_name}: {len(rows)} input rows")
    print(f"  added to cleaned history:     {len(added)}")
    print(f"  removed/skipped (resolved):   {len(exceptions) - unresolved}")
    print(f"  excluded (unresolved):        {unresolved} ({share:.1%}; stop above "
          f"{MAX_UNRESOLVED_SHARE:.0%})")
    print(f"  flagged for owner review:     {len(flagged)}")
    print(f"  stockout Unknown:             {ctx['unknown']}")
    print(f"  late-arriving accepted:       {ctx['late']}")
    print(f"  gaps in cleaned history:      {len(ctx['gaps'])}")
    print(f"  cleaned history: {len(history)} -> {len(combined)} records")
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    print(f"Report: {report_path}")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Clean one raw Petal & Stem sales file.")
    parser.add_argument("sales_file", type=Path)
    parser.add_argument("--inventory", type=Path,
                        help="inventory snapshot (default: matching file in the same folder)")
    parser.add_argument("--suppliers", type=Path, help="default: suppliers.csv in the same folder")
    parser.add_argument("--clean-dir", type=Path, default=CLEAN_DIR)
    parser.add_argument("--report-dir", type=Path, default=REPORT_DIR)
    args = parser.parse_args()

    inventory = args.inventory or matching_inventory(args.sales_file)
    suppliers = args.suppliers or args.sales_file.with_name("suppliers.csv")
    try:
        return run(args.sales_file, inventory, suppliers, args.clean_dir, args.report_dir)
    except StopWorkflow as stop:
        print(f"WORKFLOW STOPPED: {stop}")
        print("No cleaned files were written. Waiting for owner instructions.")
        return 2


if __name__ == "__main__":
    sys.exit(main())
