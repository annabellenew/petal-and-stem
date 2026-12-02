"""Apply owner review decisions to the cleaned sales history.

Reads data/reviews/review_decisions.csv (Decision 39).

- C8 (flagged outlier) decisions update review_status and
  use_for_forecast of the matching record in data/clean/sales_clean.csv.
  Values are never changed or deleted.
- C4/C5 (conflicting record) decisions are checked against
  data/clean/sales_exceptions.csv. "Keep excluded" needs no change, so
  the exceptions file stays an unchanged audit record.

Safe to run repeatedly. Stops without writing (exit code 2) if a decision
does not match the cleaned data, or if a decision type is not supported.

    python scripts/apply_reviews.py
"""

import csv
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REVIEWS = PROJECT_ROOT / "data" / "reviews" / "review_decisions.csv"
CLEAN = PROJECT_ROOT / "data" / "clean" / "sales_clean.csv"
EXCEPTIONS = PROJECT_ROOT / "data" / "clean" / "sales_exceptions.csv"

OUTLIER_OUTCOMES = {
    # decision text -> (review_status, use_for_forecast)
    "Retain; exclude from forecasting": ("Reviewed: retained, excluded from forecasting", "No"),
    "Retain; use for forecasting": ("Reviewed: approved for forecasting", "Yes"),
}
CONFLICT_OUTCOMES = {"Keep excluded"}


def read(path):
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames, list(reader)


def main():
    _, reviews = read(REVIEWS)
    clean_fields, clean = read(CLEAN)
    _, exceptions = read(EXCEPTIONS)

    clean_index = {(r["source_file"], r["source_line"]): r for r in clean}
    exception_index = {(e["source_file"], e["source_line"]): e for e in exceptions}

    problems, changes, confirmed = [], [], []
    for rev in reviews:
        key = (rev["source_file"], rev["source_line"])
        label = f"{rev['review_id']} ({rev['source_file']} line {rev['source_line']})"
        if rev["rule"] == "C8":
            record = clean_index.get(key)
            if record is None or record["outlier_flag"] != "Yes":
                problems.append(f"{label}: no flagged outlier at this location")
                continue
            if record["date"] != rev["date"] or record["flower_type"] != rev["flower_type"] \
                    or record["bunches_sold"] != rev["recorded_value"]:
                problems.append(f"{label}: date, flower, or value does not match the cleaned record")
                continue
            if rev["decision"] not in OUTLIER_OUTCOMES:
                problems.append(f"{label}: unsupported decision '{rev['decision']}'")
                continue
            status, use = OUTLIER_OUTCOMES[rev["decision"]]
            if rev["use_for_forecast"] != use:
                problems.append(f"{label}: use_for_forecast '{rev['use_for_forecast']}' contradicts "
                                f"the decision")
                continue
            if (record["review_status"], record["use_for_forecast"]) != (status, use):
                changes.append((label, record["review_status"], status))
                record["review_status"], record["use_for_forecast"] = status, use
            else:
                confirmed.append(label)
        elif rev["rule"] in ("C4", "C5"):
            exc = exception_index.get(key)
            if exc is None or exc["rule"] != rev["rule"]:
                problems.append(f"{label}: no matching {rev['rule']} exception")
            elif rev["decision"] not in CONFLICT_OUTCOMES:
                problems.append(f"{label}: unsupported decision '{rev['decision']}'")
            elif key in clean_index:
                problems.append(f"{label}: record is unexpectedly in the cleaned history")
            else:
                confirmed.append(label)
        else:
            problems.append(f"{label}: unsupported rule '{rev['rule']}'")

    if problems:
        print("REVIEWS NOT APPLIED:", *problems, sep="\n  ")
        return 2

    if changes:
        tmp = CLEAN.with_suffix(".csv.tmp")
        with open(tmp, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=clean_fields, lineterminator="\n")
            writer.writeheader()
            writer.writerows(clean)
        os.replace(tmp, CLEAN)

    for label, old, new in changes:
        print(f"Updated {label}: '{old}' -> '{new}'")
    for label in confirmed:
        print(f"Confirmed {label}: already consistent")
    pending = [r for r in clean if r["review_status"] == "Pending owner review"]
    reviewed_exceptions = {(r["source_file"], r["source_line"]) for r in reviews}
    pending_exc = [e for e in exceptions if e["action"] == "Excluded pending owner review"
                   and (e["source_file"], e["source_line"]) not in reviewed_exceptions]
    print(f"\nReviews applied: {len(changes)} updated, {len(confirmed)} confirmed.")
    print(f"Still pending: {len(pending)} flagged outliers, {len(pending_exc)} conflicting records.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
