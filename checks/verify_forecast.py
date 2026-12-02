"""Independently recompute output/demand_forecast.csv from the cleaned history.

Written separately from scripts/forecast_demand.py (no shared code) so
that a mistake in one is unlikely to be repeated in the other. Read-only.

    python checks/verify_forecast.py

Exit code 0 when every forecast matches, 1 otherwise.
"""

import csv
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN = PROJECT_ROOT / "data" / "clean" / "sales_clean.csv"
FORECAST = PROJECT_ROOT / "output" / "demand_forecast.csv"


def main():
    with open(CLEAN, newline="", encoding="utf-8") as h:
        clean = list(csv.DictReader(h))
    with open(FORECAST, newline="", encoding="utf-8") as h:
        forecast = list(csv.DictReader(h))

    # Valid = usable for forecasting, not a stockout, stockout status known.
    valid = {}
    for r in clean:
        if r["use_for_forecast"] == "Yes" and r["stockout"] == "No":
            valid[(date.fromisoformat(r["date"]), r["flower_type"])] = int(r["bunches_sold"])
    end = max(date.fromisoformat(r["date"]) for r in clean)

    failures = 0
    expected_dates = {end + timedelta(days=i) for i in range(1, 8)}
    seen = set()
    for row in forecast:
        day = date.fromisoformat(row["forecast_date"])
        flower = row["flower_type"]
        seen.add((day, flower))
        same_weekday = [day - timedelta(weeks=w) for w in (1, 2, 3, 4)]
        values = [valid[(d, flower)] for d in same_weekday if (d, flower) in valid]
        fallback = len(values) < 2
        if fallback:
            values = [valid[(end - timedelta(days=i), flower)] for i in range(28)
                      if (end - timedelta(days=i), flower) in valid]
        expected = (Decimal(sum(values)) / Decimal(len(values))).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP)
        ok = (Decimal(row["forecast_bunches"]) == expected
              and int(row["observations_used"]) == len(values)
              and row["fallback_used"] == ("Yes" if fallback else "No"))
        if not ok:
            failures += 1
            print(f"MISMATCH {flower} {day}: file {row['forecast_bunches']} "
                  f"({row['observations_used']} obs), expected {expected} ({len(values)} obs)")

    complete = seen == {(d, f) for d in expected_dates
                        for f in ("Rose", "Tulip", "Lily", "Carnation", "Daisy")}
    print(f"Forecast rows checked: {len(forecast)}; mismatches: {failures}; "
          f"covers 5 flowers x 7 days after {end}: {'yes' if complete else 'NO'}")
    return 0 if failures == 0 and complete else 1


if __name__ == "__main__":
    sys.exit(main())
