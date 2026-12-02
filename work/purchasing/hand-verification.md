# Hand Verification: Rose Order Recommendation

Purpose: A step-by-step order calculation for the project owner to
check by hand (Decisions 22, 48, 49).

Inputs:

- Baseline results (sales data through 2026-11-30):
  work/runs/2026-11-30_baseline_sales_history/results/output/
  (output/ now holds later runs)
- Forecast: demand_forecast.csv in that folder
- Inventory: data/raw/inventory.csv, batch ROS-20261130, 42 bunches,
  received 2026-11-30, last usable 2026-12-07
- Supplier: data/raw/suppliers.csv: pack size 10, lead time 2 days,
  $6.50 per bunch, shelf life 7 days

## Step 1: Delivery timing

- Order placed on the snapshot date: 2026-11-30
- Delivery: 2026-11-30 + 2 days = **2026-12-02** (before opening)
- New stock last usable: 2026-12-02 + 7 days = **2026-12-09**
- Pre-delivery period: 2026-12-01 only

## Step 2: Allocate existing stock first (FEFO)

| Date | Forecast | Existing stock at open | Served from existing | Unmet |
|---|---|---|---|---|
| Tue 12-01 | 15.50 | 42.00 | 15.50 | 0.00 |
| Wed 12-02 | 12.33 | 26.50 | 12.33 | 0.00 |
| Thu 12-03 | 15.00 | 14.17 | 14.17 | 0.83 |
| Fri 12-04 | 21.25 | 0.00 | 0.00 | 21.25 |
| Sat 12-05 | 20.25 | 0.00 | 0.00 | 20.25 |
| Sun 12-06 | 9.33 | 0.00 | 0.00 | 9.33 |
| Mon 12-07 | 15.25 | 0.00 | 0.00 | 15.25 |

- 42 - 15.50 = 26.50; 26.50 - 12.33 = 14.17; 15.00 - 14.17 = 0.83 unmet
- The existing batch is fully sold on 12-03, before its 12-07 last
  usable date, so **expected waste from existing inventory = 0**.
  The new order's 3.09 extra bunches are usable until 12-09, so
  **expected waste from the new order = 0** and **total expected
  waste = 0** (Decision 52).

## Step 3: Pre-delivery shortage

Unmet demand before 12-02 = **0.00**. The 15.50 bunches demanded on
12-01 are covered by existing stock.

## Step 4: Need after delivery

Covered days: 12-02 through the earlier of 12-07 (last forecast day)
and 12-09 (new stock last usable), so 12-02 to 12-07.

Need = 0.00 + 0.00 + 0.83 + 21.25 + 20.25 + 9.33 + 15.25 = **66.91**

## Step 5: Round up to supplier packs

- 66.91 / 10 = 6.691 packs, rounded up to **7 packs = 70 bunches**
- Pack excess: 70 - 66.91 = **3.09 bunches**, carried over after
  12-07 and usable until 12-09 (not waste within the week)

## Step 6: Estimated cost

70 bunches x $6.50 = **$455.00**

## Check against the output

order_recommendations.csv (baseline results folder), Rose: delivery 2026-12-02,
pre-delivery shortage 0.00, expected waste existing / new order /
total 0.00 / 0.00 / 0.00, need 66.91, 7 packs, 70 bunches, pack
excess 3.09, cost 455.00.

Limitation (Decision 51): the next weekly order, placed 2026-12-07,
arrives 2026-12-09. Demand on 2026-12-08 relies on the 3.09
carryover bunches and is not covered by this plan.

## Owner Sign-Off

| Item | Owner result | Matches? | Initials | Date |
|---|---|---|---|---|
| Need after delivery (66.91) | 66.91 bunches | Yes | AN | 2026-12-01 |
| Recommended bunches (70) | 70 bunches (7 packs) | Yes | AN | 2026-12-01 |
| Estimated cost ($455.00) | $455.00 | Yes | AN | 2026-12-01 |

Recorded by Claude Code on 2026-12-01 at the project owner's instruction.
The owner independently recalculated these figures by hand and
reported that the results match the recorded figures.
