"""Independently validate the cleaned sales files in data/clean/.

Reads the files on disk (not the cleaning script's memory) and checks
them against the raw files listed in processed_files.csv and the rules
in notes/data-dictionary.md. Read-only.

    python checks/validate_clean_data.py

Exit code 0 when every check passes, 1 otherwise.
"""

import csv
import hashlib
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEAN_DIR = PROJECT_ROOT / "data" / "clean"

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
CLEAN_FIELDS = ["date", "flower_type", "bunches_sold", "stockout", "recorded_date",
                "late_arriving", "days_late", "outlier_flag", "review_status",
                "use_for_forecast", "source_file", "source_line"]
EXCEPTION_FIELDS = ["source_file", "source_line", "date", "flower_type", "bunches_sold",
                    "stockout", "recorded_date", "rule", "action", "reason",
                    "counts_toward_stop"]
RULES = {f"C{i}" for i in range(1, 11)}


def read(path):
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def is_date(text):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text or ""):
        return False
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


def main():
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    clean_header, clean = read(CLEAN_DIR / "sales_clean.csv")
    exc_header, exceptions = read(CLEAN_DIR / "sales_exceptions.csv")
    _, manifest = read(CLEAN_DIR / "processed_files.csv")

    check("cleaned file has the expected columns", clean_header == CLEAN_FIELDS)
    check("exceptions file has the expected columns", exc_header == EXCEPTION_FIELDS)

    keys = Counter((r["date"], r["flower_type"]) for r in clean)
    dupes = [k for k, n in keys.items() if n > 1]
    check("date + flower_type is unique", not dupes, f"{len(dupes)} duplicated keys")
    check("flower types are approved", all(r["flower_type"] in FLOWERS for r in clean))
    check("dates are valid YYYY-MM-DD",
          all(is_date(r["date"]) and is_date(r["recorded_date"]) for r in clean))
    check("bunches_sold is a non-negative integer",
          all(re.fullmatch(r"\d+", r["bunches_sold"]) for r in clean))
    check("stockout is Yes, No, or Unknown",
          all(r["stockout"] in ("Yes", "No", "Unknown") for r in clean))
    check("recorded_date is never earlier than date",
          all(r["recorded_date"] >= r["date"] for r in clean))

    def lag(r):
        return (date.fromisoformat(r["recorded_date"]) - date.fromisoformat(r["date"])).days
    check("late_arriving and days_late match the dates",
          all(r["days_late"] == str(lag(r)) and r["late_arriving"] == ("Yes" if lag(r) > 0 else "No")
              for r in clean))
    review_states = {
        ("No", "Not required"): "Yes",
        ("Yes", "Pending owner review"): "No",
        ("Yes", "Reviewed: retained, excluded from forecasting"): "No",
        ("Yes", "Reviewed: approved for forecasting"): "Yes",
    }
    check("outlier flag, review status, and forecast use are consistent",
          all(review_states.get((r["outlier_flag"], r["review_status"])) == r["use_for_forecast"]
              for r in clean))

    # Owner review decisions (Decision 39) match the cleaned data.
    reviews_path = PROJECT_ROOT / "data" / "reviews" / "review_decisions.csv"
    if reviews_path.exists():
        _, reviews = read(reviews_path)
        by_source = {(r["source_file"], r["source_line"]): r for r in clean}
        status_for = {"Retain; exclude from forecasting": "Reviewed: retained, excluded from forecasting",
                      "Retain; use for forecasting": "Reviewed: approved for forecasting"}
        ok = True
        for rev in reviews:
            rec = by_source.get((rev["source_file"], rev["source_line"]))
            if rev["rule"] == "C8":
                ok &= rec is not None and rec["review_status"] == status_for.get(rev["decision"]) \
                    and rec["use_for_forecast"] == rev["use_for_forecast"]
            else:
                ok &= rec is None
        check("owner review decisions are applied to the cleaned data", ok)
    check("every exception has an approved rule and a reason",
          all(e["rule"] in RULES and e["reason"] and e["counts_toward_stop"] in ("Yes", "No")
              for e in exceptions))

    # Traceability back to the raw files.
    for entry in manifest:
        name = entry["file_name"]
        raw_path = RAW_DIR / name
        current = hashlib.sha256(raw_path.read_bytes()).hexdigest()
        check(f"{name}: raw file unchanged since cleaning (SHA-256)", current == entry["sha256"])

        _, raw_rows = read(raw_path)
        raw_by_line = {str(i): row for i, row in enumerate(raw_rows, start=2)}
        clean_lines = [r["source_line"] for r in clean if r["source_file"] == name]
        exc_lines = [e["source_line"] for e in exceptions if e["source_file"] == name]
        all_lines = clean_lines + exc_lines
        check(f"{name}: every raw row accounted for exactly once",
              sorted(all_lines, key=int) == sorted(raw_by_line, key=int),
              f"raw {len(raw_by_line)}, cleaned {len(clean_lines)}, exceptions {len(exc_lines)}")
        check(f"{name}: manifest counts match the files",
              int(entry["rows_added"]) == len(clean_lines)
              and int(entry["input_rows"]) == len(raw_by_line)
              and int(entry["rows_excluded_unresolved"]) + int(entry["rows_removed_resolved"])
              == len(exc_lines))

        mismatched = []
        for r in clean:
            if r["source_file"] != name:
                continue
            raw = raw_by_line[r["source_line"]]
            expected_stockout = raw["stockout"] or "Unknown"
            if (raw["date"], raw["flower_type"], raw["bunches_sold"], raw["recorded_date"],
                    expected_stockout) != (r["date"], r["flower_type"], r["bunches_sold"],
                                           r["recorded_date"], r["stockout"]):
                mismatched.append(r["source_line"])
        check(f"{name}: cleaned values match raw values (only blank stockout -> Unknown)",
              not mismatched, f"lines {mismatched[:5]}")

    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<{width}} {detail if not ok else ''}")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
