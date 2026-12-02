"""Independently verify output/order_recommendations.csv. Read-only.

Recomputes every flower's plan from the raw inputs with separate code
(integer hundredths of a bunch instead of fractions), then checks the
business rules in decisions.md (Decisions 48 and 49) and that the numbers
reconcile.

    python checks/verify_orders.py

Exit code 0 when every check passes, 1 otherwise.
"""

import csv
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORECAST = ROOT / "output" / "demand_forecast.csv"
ORDERS = ROOT / "output" / "order_recommendations.csv"
DAILY = ROOT / "output" / "order_plan_daily.csv"
RAW = ROOT / "data" / "raw"
FLOWERS = ["Rose", "Tulip", "Lily", "Carnation", "Daisy"]


def rows(path):
    with open(path, newline="", encoding="utf-8") as h:
        return list(csv.DictReader(h))


def cents(text):
    """Decimal text -> integer hundredths (exact for 2-decimal values)."""
    value = Decimal(text) * 100
    assert value == value.to_integral_value(), text
    return int(value)


def fefo(days, demand_c, lots):
    """lots: list of [start, last_usable, qty_c]. Returns (unmet by day, waste_c, end lots)."""
    unmet = {}
    waste = 0
    for d in days:
        need = demand_c[d]
        for lot in sorted(lots, key=lambda l: l[1]):
            if lot[0] <= d <= lot[1] and lot[2] > 0 and need > 0:
                used = min(lot[2], need)
                lot[2] -= used
                need -= used
        unmet[d] = need
        for lot in lots:
            if lot[1] == d:
                waste += lot[2]
                lot[2] = 0
    return unmet, waste, lots


def main():
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    forecast = rows(FORECAST)
    orders = {r["flower_type"]: r for r in rows(ORDERS)}
    daily = rows(DAILY)
    suppliers = {r["flower_type"]: r for r in rows(RAW / "suppliers.csv")}
    end = date.fromisoformat(forecast[0]["history_end_date"])
    days = [end + timedelta(days=i) for i in range(1, 8)]

    inventory_file = [p for p in sorted(RAW.glob("inventory*.csv"))
                      if rows(p) and rows(p)[0]["snapshot_date"] == end.isoformat()]
    check("exactly one inventory snapshot matches the sales data date", len(inventory_file) == 1)
    inventory = rows(inventory_file[0])
    check("all five flowers have a recommendation", set(orders) == set(FLOWERS))

    for f in FLOWERS:
        o, s = orders[f], suppliers[f]
        pack, lead, shelf = int(s["pack_size"]), int(s["lead_time_days"]), int(s["shelf_life_days"])
        demand_c = {date.fromisoformat(r["forecast_date"]): cents(r["forecast_bunches"])
                    for r in forecast if r["flower_type"] == f}
        lots = [[date.fromisoformat(r["received_date"]), date.fromisoformat(r["expiration_date"]),
                 int(r["available_bunches"]) * 100] for r in inventory if r["flower_type"] == f]
        expired_c = sum(l[2] for l in lots if l[1] < days[0])
        lots = [l for l in lots if l[1] >= days[0]]
        usable_c = sum(l[2] for l in lots)

        delivery = end + timedelta(days=lead)
        last_new = delivery + timedelta(days=shelf)
        unmet0, waste0, _ = fefo(days, demand_c, [l[:] for l in lots])
        need_c = sum(u for d, u in unmet0.items() if delivery <= d <= min(days[-1], last_new))
        pre_c = sum(u for d, u in unmet0.items() if d < delivery)
        bunches = -(-need_c // (pack * 100)) * pack if need_c > 0 else 0
        unmet1, waste1, lots1 = fefo(days, demand_c,
                                     [l[:] for l in lots] + ([[delivery, last_new, bunches * 100]]
                                                             if bunches else []))
        carry_c = sum(l[2] for l in lots1 if l[1] > days[-1])
        remaining_c = sum(unmet1.values())
        total_demand_c = sum(demand_c.values())

        def eq(field, value_c):
            return cents(o[field]) == value_c

        check(f"{f}: delivery date = snapshot + lead time", o["delivery_date"] == delivery.isoformat())
        check(f"{f}: 7-day demand", eq("forecast_demand_7d", total_demand_c))
        check(f"{f}: current inventory", eq("current_inventory", usable_c + expired_c))
        check(f"{f}: pre-delivery shortage", eq("pre_delivery_shortage", pre_c))
        check(f"{f}: need after delivery", eq("post_delivery_need", need_c))
        check(f"{f}: recommended bunches", int(o["recommended_bunches"]) == bunches,
              f"file {o['recommended_bunches']}, recomputed {bunches}")
        check(f"{f}: order is a whole number of packs",
              int(o["recommended_bunches"]) % pack == 0
              and int(o["recommended_packs"]) * pack == int(o["recommended_bunches"]))
        check(f"{f}: order is the smallest pack multiple covering need",
              (bunches == 0 and need_c == 0)
              or (bunches * 100 >= need_c and (bunches - pack) * 100 < need_c))
        check(f"{f}: cost = bunches x cost per bunch",
              Decimal(o["estimated_order_cost"]) == int(o["recommended_bunches"]) * Decimal(s["cost_per_bunch"]))
        existing_waste_c = waste0 + expired_c
        check(f"{f}: expected waste of existing stock", eq("expected_waste_existing", existing_waste_c))
        check(f"{f}: remaining shortage after order", eq("remaining_shortage_after_order", remaining_c))
        check(f"{f}: carryover", eq("carryover_after_horizon", carry_c))
        # Conservation: stock in = sold + wasted + carried over; demand = sold + shortage.
        sold_c = total_demand_c - remaining_c
        new_waste_c = waste1 - waste0  # waste added by the new order
        check(f"{f}: expected waste from new order", eq("expected_waste_new_order", new_waste_c))
        check(f"{f}: total expected waste = existing + new order",
              eq("expected_waste_total", existing_waste_c + new_waste_c)
              and cents(o["expected_waste_total"]) == cents(o["expected_waste_existing"])
              + cents(o["expected_waste_new_order"]))
        check(f"{f}: stock balance (usable + order = sold + waste + carryover)",
              usable_c + bunches * 100 == sold_c + waste1 + carry_c)
        next_delivery = days[-1] + timedelta(days=lead)
        check(f"{f}: next cycle (order on last day, delivery after lead time, days between)",
              o["next_order_date"] == days[-1].isoformat()
              and o["next_delivery_date"] == next_delivery.isoformat()
              and int(o["days_between_cycles"]) == max(lead - 1, 0)
              and (("BETWEEN-CYCLE RISK" in o["flags"]) == (lead > 1)))
        fd = [r for r in daily if r["flower_type"] == f and r["scenario"] == "with recommended order"]
        # Shelf-life gap comes from the final plan (with the order), not the
        # existing-stock-only pass (Codex review, error E7).
        cover_end = min(days[-1], last_new)
        gap_c = sum(u for d, u in unmet1.items() if d > cover_end and d >= delivery)
        gap_daily_c = sum(cents(r["unmet_demand"]) for r in fd
                          if date.fromisoformat(r["date"]) > cover_end
                          and date.fromisoformat(r["date"]) >= delivery)
        check(f"{f}: shelf-life gap matches the final plan and its daily rows",
              eq("shelf_life_gap_demand", gap_c) and gap_daily_c == gap_c
              and (("SHELF-LIFE GAP" in o["flags"]) == (gap_c > 0)),
              f"file {o['shelf_life_gap_demand']}, final plan {gap_c / 100}, daily {gap_daily_c / 100}")
        check(f"{f}: daily plan totals match summary",
              sum(cents(r["unmet_demand"]) for r in fd) == remaining_c
              and sum(cents(r["served_existing"]) + cents(r["served_new"]) for r in fd) == sold_c)

    total = sum(Decimal(o["estimated_order_cost"]) for o in orders.values())
    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<{width}} {'' if ok else detail}")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed. "
          f"Total estimated cost: ${total:.2f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
