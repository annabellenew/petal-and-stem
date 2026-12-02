"""Forecast seven days of demand per flower from the cleaned sales history.

Method (decisions.md, Decisions 40-43):

- Forecast dates: the seven days after the last date in the cleaned history.
- For each flower and forecast date, look at the same weekday in each of the
  four most recent weeks of history (forecast date minus 7, 14, 21, 28 days).
- A valid observation is a cleaned record with use_for_forecast = Yes and
  stockout = No. Stockout days (Yes), Unknown stockout status, outliers
  excluded from forecasting, and gaps are not used.
- Forecast = average of the valid observations, if there are at least
  MIN_SAME_WEEKDAY_OBS of them.
- Otherwise fallback: average of all valid observations for that flower in
  the FALLBACK_DAYS days ending on the last history date, flagged in the
  output.
- Averages are exact; output is rounded half up to 2 decimals. Weekly
  totals add the rounded daily values.

Forecasts may underestimate holiday demand and do not guarantee future sales.

    python scripts/forecast_demand.py
    python scripts/forecast_demand.py --as-of 2026-12-07
"""

import argparse
import csv
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CLEAN = PROJECT_ROOT / "data" / "clean" / "sales_clean.csv"
OUTPUT = PROJECT_ROOT / "output" / "demand_forecast.csv"
REPORT = PROJECT_ROOT / "work" / "forecasting" / "forecast_report.md"

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
HORIZON_DAYS = 7
WEEKS = 4
MIN_SAME_WEEKDAY_OBS = 2   # Decision 42 (awaiting owner confirmation)
FALLBACK_DAYS = 28         # Decision 42 (awaiting owner confirmation)

LIMITATIONS = ("Forecasts may underestimate holiday demand and do not guarantee future sales. "
               "They are based on synthetic data and the last four weeks of valid sales only.")

OUTPUT_FIELDS = ["forecast_date", "weekday", "flower_type", "forecast_bunches", "method",
                 "fallback_used", "observations_used", "observations", "excluded_observations",
                 "history_end_date"]

METHOD_WEEKDAY = "4-week same-weekday average"
METHOD_FALLBACK = f"FALLBACK: {FALLBACK_DAYS}-day recent daily average"


def to_2dp(value):
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def exclusion_reason(record):
    if record is None:
        return "no cleaned record"
    if record["use_for_forecast"] != "Yes":
        return "outlier excluded from forecasting"
    if record["stockout"] == "Yes":
        return "stockout day"
    if record["stockout"] == "Unknown":
        return "stockout status unknown"
    return None


def forecast(clean_rows, history_end):
    records = {(r["date"], r["flower_type"]): r for r in clean_rows
               if r["date"] <= history_end.isoformat()}
    results = []
    for offset in range(1, HORIZON_DAYS + 1):
        day = history_end + timedelta(days=offset)
        for flower in FLOWERS:
            used, excluded = [], []
            for week in range(1, WEEKS + 1):
                obs_day = (day - timedelta(days=7 * week)).isoformat()
                rec = records.get((obs_day, flower))
                reason = exclusion_reason(rec)
                if reason:
                    excluded.append((obs_day, reason))
                else:
                    used.append((obs_day, int(rec["bunches_sold"])))

            method = METHOD_WEEKDAY
            if len(used) < MIN_SAME_WEEKDAY_OBS:
                method = METHOD_FALLBACK
                start = history_end - timedelta(days=FALLBACK_DAYS - 1)
                used = []
                for i in range(FALLBACK_DAYS):
                    obs_day = (start + timedelta(days=i)).isoformat()
                    rec = records.get((obs_day, flower))
                    if exclusion_reason(rec) is None:
                        used.append((obs_day, int(rec["bunches_sold"])))
                if not used:
                    raise SystemExit(f"STOPPED: no valid observations for {flower} in the last "
                                     f"{FALLBACK_DAYS} days; cannot forecast {day}.")

            value = Fraction(sum(q for _, q in used), len(used))
            results.append({
                "forecast_date": day.isoformat(),
                "weekday": day.strftime("%A"),
                "flower_type": flower,
                "exact": value,
                "forecast_bunches": str(to_2dp(value)),
                "method": method,
                "fallback_used": "Yes" if method == METHOD_FALLBACK else "No",
                "observations_used": str(len(used)),
                "observations": "; ".join(f"{d}={q}" for d, q in used),
                "excluded_observations": "; ".join(f"{d} ({r})" for d, r in excluded),
                "history_end_date": history_end.isoformat(),
            })
    return results


def write_report(path, results, history_end, source_rows):
    by_flower = defaultdict(list)
    for r in results:
        by_flower[r["flower_type"]].append(r)
    dates = [r["forecast_date"] for r in by_flower[FLOWERS[0]]]
    labels = [date.fromisoformat(d).strftime("%a %m-%d") for d in dates]

    lines = ["# Seven-Day Demand Forecast", "",
             f"Generated by scripts/forecast_demand.py from data/clean/sales_clean.csv "
             f"({source_rows} cleaned records).", "",
             f"- Sales data through: {history_end}",
             f"- Forecast period: {dates[0]} to {dates[-1]}",
             f"- Method: {WEEKS}-week same-weekday moving average (Decision 40)",
             f"- Fallback: {FALLBACK_DAYS}-day recent daily average when fewer than "
             f"{MIN_SAME_WEEKDAY_OBS} valid same-weekday observations exist (Decision 42)",
             "- Excluded observations: stockout days, Unknown stockout status, outliers excluded "
             "from forecasting, and gaps (Decision 41)",
             "- Rounding: exact averages, rounded half up to 2 decimals. Weekly totals add the "
             "rounded daily values.", "",
             f"**Limitations:** {LIMITATIONS}", "",
             "## Forecast (bunches)", "",
             "| Flower | " + " | ".join(labels) + " | 7-day total |",
             "|---|" + "---|" * (len(labels) + 1)]
    for flower in FLOWERS:
        rows = by_flower[flower]
        cells = [r["forecast_bunches"] + ("*" if r["fallback_used"] == "Yes" else "") for r in rows]
        # Totals add the displayed (rounded) daily values so they can be checked by hand
        # and match scripts/recommend_orders.py, which reads the rounded CSV values.
        total = sum(Decimal(r["forecast_bunches"]) for r in rows)
        lines.append(f"| {flower} | " + " | ".join(cells) + f" | {total} |")
    grand = sum(Decimal(r["forecast_bunches"]) for r in results)
    lines += ["", f"All flowers, 7-day total: {grand} bunches. * = fallback method.", "",
              "## Observations Used", "",
              "| Flower | Forecast date | Used | Values | Excluded |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r['flower_type']} | {r['forecast_date']} {r['weekday'][:3]} | "
                     f"{r['observations_used']} | {r['observations']} | "
                     f"{r['excluded_observations'] or 'none'} |")
    fallbacks = [r for r in results if r["fallback_used"] == "Yes"]
    lines += ["", "## Fallbacks", ""]
    lines += ([f"- {r['flower_type']} {r['forecast_date']}: {r['observations_used']} valid "
               f"observations in the last {FALLBACK_DAYS} days" for r in fallbacks]
              or ["None. Every forecast used the same-weekday method."])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Seven-day demand forecast.")
    parser.add_argument("--clean", type=Path, default=CLEAN)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--report", type=Path, default=REPORT)
    parser.add_argument("--as-of", type=date.fromisoformat,
                        help="last history date to use (default: last date in the cleaned file)")
    args = parser.parse_args()

    if not args.clean.exists():
        print(f"STOPPED: cleaned sales history not found: {args.clean}")
        return 2
    with open(args.clean, newline="", encoding="utf-8") as handle:
        clean_rows = list(csv.DictReader(handle))
    if not clean_rows:
        print("STOPPED: cleaned sales history is empty")
        return 2
    history_end = args.as_of or max(date.fromisoformat(r["date"]) for r in clean_rows)

    results = forecast(clean_rows, history_end)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.output.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_FIELDS, lineterminator="\n",
                                extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)
    tmp.replace(args.output)
    write_report(args.report, results, history_end, len(clean_rows))

    print(f"Sales data through {history_end}. Forecast written to {args.output}")
    print(f"Report: {args.report}")
    print(f"Fallbacks used: {sum(r['fallback_used'] == 'Yes' for r in results)} of {len(results)}")
    print(f"Note: {LIMITATIONS}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
