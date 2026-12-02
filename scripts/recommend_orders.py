"""Inventory risks and purchase recommendations for the next seven days.

Inputs (read-only):
  output/demand_forecast.csv       seven-day forecast (scripts/forecast_demand.py)
  data/raw/inventory*.csv          the snapshot whose snapshot_date matches the
                                   forecast's history_end_date
  data/raw/suppliers.csv           pack size, lead time, cost, shelf life

Rules: decisions.md, Decisions 48 and 49.

For each flower:
  1. Existing batches are allocated to daily forecast demand, earliest
     expiration first (FEFO). A batch is usable through its expiration_date
     and its remainder is wasted at the end of that day.
  2. The order is placed on the snapshot date and arrives before opening on
     snapshot date + lead time. Unmet demand before that day is a
     pre-delivery shortage (an order cannot fix it).
  3. Need = unmet demand from the delivery date through the earlier of the
     last forecast day and the new batch's last usable date
     (delivery + shelf life). Demand after that date that is still unmet once
     the order is included is a shelf-life gap.
  4. Recommended bunches = need rounded up to whole supplier packs.
     No safety stock. Cost = bunches x cost per bunch.
  5. The plan is re-run with the new batch to confirm coverage and to
     measure pack-rounding excess, new-stock waste, and carryover.

Quantities are exact fractions internally and rounded half up to 2 decimals
for output. Nothing is ordered; these are recommendations only.

    python scripts/recommend_orders.py
"""

import argparse
import csv
import math
import sys
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FORECAST = PROJECT_ROOT / "output" / "demand_forecast.csv"
RAW_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT = PROJECT_ROOT / "output" / "order_recommendations.csv"
DAILY_OUTPUT = PROJECT_ROOT / "output" / "order_plan_daily.csv"
REPORT = PROJECT_ROOT / "work" / "purchasing" / "order_report.md"

FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]
CODES = {"Rose": "ROS", "Tulip": "TUL", "Lily": "LIL", "Carnation": "CAR", "Daisy": "DAI"}
HORIZON_DAYS = 7

DISCLAIMER = ("Recommendations only; no orders are placed. Forecasts may underestimate "
              "holiday demand, holiday sales can distort forecasts, and future sales are not "
              "guaranteed. No safety stock is included. Orders cover only the seven-day planning "
              "period, so shortages are possible between weekly delivery cycles. Based on "
              "synthetic data.")

OUTPUT_FIELDS = [
    "flower_type", "history_end_date", "snapshot_date", "forecast_start", "forecast_end",
    "forecast_demand_7d", "current_inventory", "expired_at_snapshot", "usable_inventory",
    "existing_stock_sold", "expected_waste_existing", "waste_detail",
    "order_date", "lead_time_days", "delivery_date",
    "pre_delivery_demand", "pre_delivery_shortage", "pre_delivery_shortage_days",
    "shelf_life_days", "new_stock_last_usable_date", "covered_demand_after_delivery",
    "post_delivery_need", "shelf_life_gap_demand",
    "pack_size", "recommended_packs", "recommended_bunches", "pack_rounding_excess",
    "expected_waste_new_order", "expected_waste_total", "carryover_after_horizon",
    "remaining_shortage_after_order", "next_order_date", "next_delivery_date",
    "days_between_cycles", "cost_per_bunch", "estimated_order_cost", "flags",
]
DAILY_FIELDS = ["flower_type", "date", "scenario", "forecast_demand", "served_existing",
                "served_new", "unmet_demand", "wasted_end_of_day", "stock_end_of_day"]


class Stop(Exception):
    pass


def q2(value):
    exact = Decimal(value.numerator) / Decimal(value.denominator)
    return exact.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# ------------------------------------------------------------------ inputs

def load_forecast(path):
    if not path.exists():
        raise Stop(f"forecast not found: {path}")
    rows = read_csv(path)
    ends = {r["history_end_date"] for r in rows}
    if len(ends) != 1:
        raise Stop("forecast has more than one history_end_date")
    history_end = date.fromisoformat(ends.pop())
    days = [history_end + timedelta(days=i) for i in range(1, HORIZON_DAYS + 1)]
    demand = {f: {} for f in FLOWERS}
    for r in rows:
        demand[r["flower_type"]][date.fromisoformat(r["forecast_date"])] = \
            Fraction(Decimal(r["forecast_bunches"]))
    for f in FLOWERS:
        if set(demand[f]) != set(days):
            raise Stop(f"forecast for {f} does not cover {days[0]} to {days[-1]}")
    return history_end, days, demand


def load_inventory(path, history_end):
    """Return {flower: [batch]} after validating the snapshot."""
    if path is None:
        matches = [p for p in sorted(RAW_DIR.glob("inventory*.csv"))
                   if {r["snapshot_date"] for r in read_csv(p)} == {history_end.isoformat()}]
        if len(matches) != 1:
            raise Stop(f"expected exactly one inventory snapshot dated {history_end}, "
                       f"found {len(matches)}")
        path = matches[0]
    rows = read_csv(path)
    batches = {f: [] for f in FLOWERS}
    for r in rows:
        if r["snapshot_date"] != history_end.isoformat():
            raise Stop(f"{path.name}: snapshot_date {r['snapshot_date']} does not match the "
                       f"forecast's sales data date {history_end}")
        if r["flower_type"] not in FLOWERS:
            raise Stop(f"{path.name}: unapproved flower {r['flower_type']}")
        qty = int(r["available_bunches"])
        received = date.fromisoformat(r["received_date"])
        expires = date.fromisoformat(r["expiration_date"])
        if qty < 0 or received > history_end or expires < received:
            raise Stop(f"{path.name}: batch {r['batch_id']} fails validation")
        batches[r["flower_type"]].append({"id": r["batch_id"], "qty": Fraction(qty),
                                          "start": received, "expires": expires})
    return path, batches


def load_suppliers(path):
    terms = {}
    for r in read_csv(path):
        terms[r["flower_type"]] = {
            "pack": int(r["pack_size"]), "lead": int(r["lead_time_days"]),
            "cost": Fraction(Decimal(r["cost_per_bunch"])), "cost_text": r["cost_per_bunch"],
            "shelf": int(r["shelf_life_days"]),
        }
    for f in FLOWERS:
        t = terms.get(f)
        if t is None or t["pack"] <= 0 or t["lead"] < 0 or t["shelf"] <= 0 or t["cost"] < 0:
            raise Stop(f"supplier terms for {f} are missing or invalid")
    return terms


# ------------------------------------------------------------------ simulation

def simulate(days, demand, batches):
    """FEFO allocation. Batches are dicts with id, qty, start, expires, is_new.

    Returns per-day records and the batches' remaining quantities (copied).
    """
    stock = [dict(b) for b in batches]
    log = []
    for day in days:
        usable = sorted((b for b in stock if b["start"] <= day <= b["expires"] and b["qty"] > 0),
                        key=lambda b: (b["expires"], b["id"]))
        need = demand[day]
        served_existing = served_new = Fraction(0)
        for b in usable:
            take = min(b["qty"], need)
            b["qty"] -= take
            need -= take
            if b["is_new"]:
                served_new += take
            else:
                served_existing += take
        wasted = []
        for b in stock:
            if b["expires"] == day and b["qty"] > 0:
                wasted.append((b["id"], b["qty"], b["is_new"]))
                b["qty"] = Fraction(0)
        log.append({"date": day, "demand": demand[day], "served_existing": served_existing,
                    "served_new": served_new, "unmet": need, "wasted": wasted,
                    "stock_end": sum((b["qty"] for b in stock if b["start"] <= day), Fraction(0))})
    return log, stock


def plan_flower(flower, days, demand, batches, terms, snapshot):
    first, last = days[0], days[-1]
    current = sum((b["qty"] for b in batches), Fraction(0))
    expired = [b for b in batches if b["expires"] < first]
    expired_qty = sum((b["qty"] for b in expired), Fraction(0))
    existing = [dict(b, is_new=False) for b in batches if b["expires"] >= first]

    order_date = snapshot
    delivery = order_date + timedelta(days=terms["lead"])
    new_last = delivery + timedelta(days=terms["shelf"])
    cover_end = min(last, new_last)

    # Pass 1: existing stock only.
    base, _ = simulate(days, demand, existing)
    pre = [d for d in base if d["date"] < delivery]
    covered = [d for d in base if delivery <= d["date"] <= cover_end]
    need = sum((d["unmet"] for d in covered), Fraction(0))
    packs = math.ceil(need / terms["pack"]) if need > 0 else 0
    order = packs * terms["pack"]

    # Pass 2: with the recommended order.
    with_order = existing[:]
    if order:
        with_order.append({"id": f"NEW-{CODES[flower]}-{delivery:%Y%m%d}", "qty": Fraction(order),
                           "start": delivery, "expires": new_last, "is_new": True})
    final, final_stock = simulate(days, demand, with_order)

    waste_existing = [(bid, qty, d["date"]) for d in final for bid, qty, new in d["wasted"]
                      if not new]
    waste_new = sum((qty for d in final for _, qty, new in d["wasted"] if new), Fraction(0))
    carry_new = sum((b["qty"] for b in final_stock if b["is_new"] and b["expires"] > last),
                    Fraction(0))
    carry_existing = sum((b["qty"] for b in final_stock if not b["is_new"] and b["expires"] > last),
                         Fraction(0))
    pre_short = sum((d["unmet"] for d in final if d["date"] < delivery), Fraction(0))
    remaining = sum((d["unmet"] for d in final), Fraction(0))
    # Shelf-life gap: demand after the new stock's last usable date that is still
    # unmet in the final plan (with the order). The existing-stock-only pass can
    # overstate it, because FEFO may sell the new stock first and leave existing
    # stock for later days (Codex review, error E7).
    gap = sum((d["unmet"] for d in final if d["date"] > cover_end and d["date"] >= delivery),
              Fraction(0))

    waste_existing_total = sum((q for _, q, _ in waste_existing), Fraction(0)) + expired_qty

    # Next weekly cycle (Decision 51): the next order is placed on the last day of this
    # period and arrives lead_time_days later. Days in between rely on carryover.
    next_order = last
    next_delivery = next_order + timedelta(days=terms["lead"])
    between = [last + timedelta(days=i) for i in range(1, terms["lead"])]
    carryover = carry_new + carry_existing

    flags = []
    if expired_qty:
        flags.append(f"EXPECTED WASTE (EXISTING STOCK): {q2(expired_qty)} bunches already "
                     f"expired at snapshot")
    if pre_short:
        days_short = ", ".join(f"{d['date']:%m-%d} ({q2(d['unmet'])})" for d in final
                               if d["date"] < delivery and d["unmet"] > 0)
        flags.append(f"PRE-DELIVERY SHORTAGE: {q2(pre_short)} bunches before {delivery} "
                     f"[{days_short}]")
    for bid, qty, day in waste_existing:
        flags.append(f"EXPECTED WASTE (EXISTING STOCK): {q2(qty)} bunches of {bid} expire "
                     f"unsold on {day}")
    if gap:
        flags.append(f"SHELF-LIFE GAP: {q2(gap)} bunches of demand after new stock expires "
                     f"on {new_last}")
    if order and order - need > 0:
        flags.append(f"PACK EXCESS: {q2(order - need)} bunches above need because of pack size "
                     f"{terms['pack']}; usable until {new_last}")
    if waste_new:
        flags.append(f"EXPECTED WASTE (NEW ORDER): {q2(waste_new)} ordered bunches expire "
                     f"unsold on {new_last} because of the {terms['shelf']}-day shelf life")
    if remaining - pre_short - gap > 0:
        flags.append(f"UNCOVERED DEMAND: {q2(remaining - pre_short - gap)} bunches")
    if between:
        flags.append(f"BETWEEN-CYCLE RISK: next weekly order (placed {next_order}) arrives "
                     f"{next_delivery}; {len(between)} day(s) after this period "
                     f"({', '.join(f'{d:%m-%d}' for d in between)}) rely on "
                     f"{q2(carryover)} carryover bunches. Not covered by this plan.")

    summary = {
        "flower_type": flower, "snapshot_date": snapshot.isoformat(),
        "forecast_start": first.isoformat(), "forecast_end": last.isoformat(),
        "forecast_demand_7d": q2(sum(demand.values(), Fraction(0))),
        "current_inventory": q2(current), "expired_at_snapshot": q2(expired_qty),
        "usable_inventory": q2(current - expired_qty),
        "existing_stock_sold": q2(sum((d["served_existing"] for d in final), Fraction(0))),
        "expected_waste_existing": q2(waste_existing_total),
        "waste_detail": "; ".join(f"{bid} {q2(q)} on {d}" for bid, q, d in waste_existing) or "none",
        "order_date": order_date.isoformat(), "lead_time_days": terms["lead"],
        "delivery_date": delivery.isoformat(),
        "pre_delivery_demand": q2(sum((d["demand"] for d in pre), Fraction(0))),
        "pre_delivery_shortage": q2(pre_short),
        "pre_delivery_shortage_days": ", ".join(d["date"].isoformat() for d in final
                                                if d["date"] < delivery and d["unmet"] > 0) or "none",
        "shelf_life_days": terms["shelf"], "new_stock_last_usable_date": new_last.isoformat(),
        "covered_demand_after_delivery": q2(sum((d["demand"] for d in covered), Fraction(0))),
        "post_delivery_need": q2(need), "shelf_life_gap_demand": q2(gap),
        "pack_size": terms["pack"], "recommended_packs": packs, "recommended_bunches": order,
        "pack_rounding_excess": q2(order - need) if order else q2(Fraction(0)),
        "expected_waste_new_order": q2(waste_new),
        "expected_waste_total": q2(waste_existing_total + waste_new),
        "carryover_after_horizon": q2(carryover),
        "remaining_shortage_after_order": q2(remaining),
        "next_order_date": next_order.isoformat(),
        "next_delivery_date": next_delivery.isoformat(),
        "days_between_cycles": len(between),
        "cost_per_bunch": terms["cost_text"],
        "estimated_order_cost": q2(order * terms["cost"]),
        "flags": " | ".join(flags) or "none",
    }
    daily = []
    for scenario, log in (("existing stock only", base), ("with recommended order", final)):
        for d in log:
            daily.append({
                "flower_type": flower, "date": d["date"].isoformat(), "scenario": scenario,
                "forecast_demand": q2(d["demand"]), "served_existing": q2(d["served_existing"]),
                "served_new": q2(d["served_new"]), "unmet_demand": q2(d["unmet"]),
                "wasted_end_of_day": q2(sum((q for _, q, _ in d["wasted"]), Fraction(0))),
                "stock_end_of_day": q2(d["stock_end"]),
            })
    return summary, daily


# ------------------------------------------------------------------ output

def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".csv.tmp")
    with open(tmp, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def write_report(path, summaries, daily, inventory_name, history_end):
    total_cost = sum(Decimal(str(s["estimated_order_cost"])) for s in summaries)
    lines = ["# Order Recommendations", "",
             f"Generated by scripts/recommend_orders.py. Sales data through {history_end}; "
             f"inventory snapshot {inventory_name}.", "",
             f"**{DISCLAIMER}**", "",
             "## 1. Recommended Purchases", "",
             "| Flower | Order date | Delivery | Packs | Bunches | Cost per bunch | Estimated cost |",
             "|---|---|---|---|---|---|---|"]
    lines += [f"| {s['flower_type']} | {s['order_date']} | {s['delivery_date']} | "
              f"{s['recommended_packs']} x {s['pack_size']} | {s['recommended_bunches']} | "
              f"${s['cost_per_bunch']} | ${s['estimated_order_cost']} |" for s in summaries]
    lines += [f"| **Total** | | | | {sum(s['recommended_bunches'] for s in summaries)} | | "
              f"**${total_cost:.2f}** |", "",
              "## 2. Pre-Delivery Shortages (cannot be fixed by this order)", "",
              "| Flower | Demand before delivery | Shortage | Days short |", "|---|---|---|---|"]
    lines += [f"| {s['flower_type']} | {s['pre_delivery_demand']} | {s['pre_delivery_shortage']} | "
              f"{s['pre_delivery_shortage_days']} |" for s in summaries]
    lines += ["", "## 3. Expected Waste", "",
              "Existing inventory = current batches expiring unsold. New order = ordered bunches "
              "expiring unsold within the period. Total = existing + new order.", "",
              "| Flower | Current stock | From existing inventory | From new order | "
              "Total expected waste | Existing-stock detail |", "|---|---|---|---|---|---|"]
    lines += [f"| {s['flower_type']} | {s['current_inventory']} | {s['expected_waste_existing']} | "
              f"{s['expected_waste_new_order']} | {s['expected_waste_total']} | "
              f"{s['waste_detail']} |" for s in summaries]
    lines.append(f"| **All flowers** | | "
                 f"{sum(Decimal(str(s['expected_waste_existing'])) for s in summaries)} | "
                 f"{sum(Decimal(str(s['expected_waste_new_order'])) for s in summaries)} | "
                 f"**{sum(Decimal(str(s['expected_waste_total'])) for s in summaries)}** | |")
    lines += ["", "## 4. Demand Coverage", "",
              "| Flower | 7-day demand | Existing stock sold | Need after delivery | Order | "
              "Pack excess | Shelf-life gap | Remaining shortage | Carryover |",
              "|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {s['flower_type']} | {s['forecast_demand_7d']} | {s['existing_stock_sold']} | "
              f"{s['post_delivery_need']} | {s['recommended_bunches']} | {s['pack_rounding_excess']} | "
              f"{s['shelf_life_gap_demand']} | {s['remaining_shortage_after_order']} | "
              f"{s['carryover_after_horizon']} |" for s in summaries]
    lines += ["", "## 5. Between-Cycle Limitation (Decision 51)", "",
              "The plan covers only the seven-day period. The next weekly order is placed on the "
              "last day and arrives after the lead time; days in between rely on carryover.", "",
              "| Flower | Next order | Next delivery | Days between cycles | Carryover |",
              "|---|---|---|---|---|"]
    lines += [f"| {s['flower_type']} | {s['next_order_date']} | {s['next_delivery_date']} | "
              f"{s['days_between_cycles']} | {s['carryover_after_horizon']} |" for s in summaries]
    lines += ["", "## 6. Flags", ""]
    for s in summaries:
        lines.append(f"- **{s['flower_type']}:** " + s["flags"].replace(" | ", "; "))
    lines += ["", "## 7. Daily Plans", ""]
    for s in summaries:
        f = s["flower_type"]
        lines += [f"### {f}", "", "| Date | Demand | Existing (no order) | Unmet (no order) | "
                  "Existing | New | Unmet | Wasted | Stock at close |",
                  "|---|---|---|---|---|---|---|---|---|"]
        base = [d for d in daily if d["flower_type"] == f and d["scenario"] == "existing stock only"]
        final = [d for d in daily if d["flower_type"] == f and d["scenario"] == "with recommended order"]
        for b, d in zip(base, final):
            lines.append(f"| {d['date']} | {d['forecast_demand']} | {b['served_existing']} | "
                         f"{b['unmet_demand']} | {d['served_existing']} | {d['served_new']} | "
                         f"{d['unmet_demand']} | {d['wasted_end_of_day']} | {d['stock_end_of_day']} |")
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Inventory risks and order recommendations.")
    parser.add_argument("--forecast", type=Path, default=FORECAST)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--suppliers", type=Path, default=RAW_DIR / "suppliers.csv")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--daily-output", type=Path, default=DAILY_OUTPUT)
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args()
    try:
        history_end, days, demand = load_forecast(args.forecast)
        inv_path, batches = load_inventory(args.inventory, history_end)
        terms = load_suppliers(args.suppliers)
    except Stop as stop:
        print(f"WORKFLOW STOPPED: {stop}\nNothing was written.")
        return 2

    summaries, daily = [], []
    for flower in FLOWERS:
        s, d = plan_flower(flower, days, demand[flower], batches[flower], terms[flower], history_end)
        s["history_end_date"] = history_end.isoformat()
        summaries.append(s)
        daily += d

    write_csv(args.output, OUTPUT_FIELDS, summaries)
    write_csv(args.daily_output, DAILY_FIELDS, daily)
    write_report(args.report, summaries, daily, inv_path.name, history_end)

    print(f"Sales data through {history_end}; inventory {inv_path.name}")
    print(f"{'Flower':<10} {'Demand':>7} {'Stock':>6} {'WasteOld':>8} {'WasteNew':>8} "
          f"{'WasteTot':>8} {'PreShort':>8} {'Need':>7} {'Order':>6} {'Cost':>8} {'GapDays':>7}")
    for s in summaries:
        print(f"{s['flower_type']:<10} {s['forecast_demand_7d']:>7} {s['current_inventory']:>6} "
              f"{s['expected_waste_existing']:>8} {s['expected_waste_new_order']:>8} "
              f"{s['expected_waste_total']:>8} {s['pre_delivery_shortage']:>8} "
              f"{s['post_delivery_need']:>7} {s['recommended_bunches']:>6} "
              f"{s['estimated_order_cost']:>8} {s['days_between_cycles']:>7}")
    print(f"Total estimated cost: ${sum(Decimal(str(s['estimated_order_cost'])) for s in summaries):.2f}")
    print(f"Outputs: {args.output}, {args.daily_output}\nReport: {args.report}")
    print(f"Note: {DISCLAIMER}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
