# Synthetic Data Assumptions

These are the assumptions built into scripts/generate_data.py
(Decision 29). The values are invented for a realistic but
fictional flower shop. They are not real market data.

Changing any value below changes the generated data, so changes
require owner approval and a new generation record in
source-index.md.

## Random Seed

- One random number generator seeded with 42 drives the entire
  simulation and the injected data-quality problems.
- Only the Python standard library is used, so output does not
  depend on installed package versions.

## Simulation Period

- Warm-up: 2026-05-18 through 2026-05-31 (simulated, not written)
  so the shop has stock on the first day of history.
- Sales history: 2026-06-01 through 2026-11-30.
- Weekly sales files: 2026-12-01 through 2026-12-21.
- The shop is open every day.

## Base Daily Demand (bunches per day)

| Flower | Base demand |
|---|---|
| Rose | 14 |
| Tulip | 9 |
| Lily | 6 |
| Carnation | 10 |
| Daisy | 8 |

Daily demand is drawn from a Poisson distribution with mean
base demand x weekday factor x holiday factor.

## Weekday Demand Pattern

| Day | Factor |
|---|---|
| Monday | 0.85 |
| Tuesday | 0.85 |
| Wednesday | 0.90 |
| Thursday | 1.00 |
| Friday | 1.25 |
| Saturday | 1.40 |
| Sunday | 0.75 |

The factors average 1.0, so they shift demand within the week
without changing weekly totals. Fridays and Saturdays are busiest.

## Holiday Demand Increases

| Holiday window | Dates | Factor |
|---|---|---|
| Father's Day | 2026-06-19 to 2026-06-21 | 1.30 |
| Independence Day | 2026-07-02 to 2026-07-04 | 1.20 |
| Thanksgiving | 2026-11-23 to 2026-11-26 | 1.60 |
| Christmas season | 2026-12-14 to 2026-12-24 | 1.50 |

Father's Day and Thanksgiving dates are calculated by rule
(third Sunday of June, fourth Thursday of November). The same
factor applies to all five flowers.

## Supplier Terms (constant across all runs)

| Flower | Pack size | Lead time (days) | Cost per bunch | Shelf life (days) |
|---|---|---|---|---|
| Rose | 10 | 2 | $6.50 | 7 |
| Tulip | 10 | 2 | $4.25 | 5 |
| Lily | 5 | 3 | $7.75 | 10 |
| Carnation | 12 | 1 | $3.00 | 14 |
| Daisy | 8 | 1 | $3.50 | 7 |

Shelf life is the number of days a bunch stays usable after it
is received (Decision 23). In the generated data,
expiration_date = received_date + shelf_life_days.

## Simulated Historical Restocking

This describes how the fictional shop restocked in the past.
It is not the system's ordering recommendation.

- Deliveries arrive on Mondays and Thursdays before opening.
- Each delivery brings stock up to base demand x days until the
  next delivery x 1.15, with the owner's estimate varying
  randomly by plus or minus 10%.
- Quantities are rounded up to whole supplier packs.
- The rule ignores weekday and holiday patterns, which is why
  stockouts happen.
- Each delivery is one batch. Batch IDs are the flower code plus
  the received date, for example ROS-20261130.

## Sales, Stockouts, and Waste

- Sales are limited to the bunches on hand. Stock is sold
  oldest-expiration first.
- A stockout (Yes) means demand that day exceeded the bunches
  available, so bunches_sold understates true demand.
- Stockouts are occasional overall: 48 of 1,020 simulated
  flower-days (4.7%) from 2026-06-01 through 2026-12-21. They
  occur only at the end of a delivery cycle: Sundays (before the
  Monday delivery), Wednesdays (before the Thursday delivery), and
  some Saturdays. They are more frequent during holiday windows.
  The Christmas-season week of 2026-12-15 to 2026-12-21 has a much
  higher stockout rate (about 30%) because the restocking rule
  ignores the holiday increase.
  (Corrected 2026-11-30 after profiling. The original note said
  stockouts cluster on Sundays and holidays and did not mention
  Wednesdays or the Christmas-week rate.)
- Batches are discarded at the end of their expiration date.
  Discarded bunches are not recorded in any file.

## Inventory Snapshots

- Each snapshot is an end-of-day count after sales and discards
  on its snapshot_date.
- Snapshot dates match the latest sales date of each file:
  2026-11-30, 2026-12-07, 2026-12-14, and 2026-12-21.
- All four snapshot dates are Mondays (delivery days), so most
  stock in each snapshot is freshly received. Older batches
  appear only when they were not fully sold.

## Recorded Dates

- Normal sales records are recorded on the sale date.
- Only injected late-arriving records have a later recorded_date.

## Intentional Data-Quality Problems

Problems are injected into sales files only. Inventory and
supplier files contain no injected problems. The full list of
injected problems is in work/data-generation/injected_issues.csv.

| Problem | How it is injected |
|---|---|
| Missing value | bunches_sold or stockout left blank |
| Negative quantity | bunches_sold sign flipped |
| Unusual quantity | bunches_sold multiplied by 8 to 12 on a non-holiday day |
| Late-arriving record | recorded_date set 2 to 9 days after the sale date |
| Exact duplicate | identical copy of a row in the same file |
| Conflicting duplicate | same date and flower with bunches_sold changed by 2 to 5 |
| Cross-file duplicate | a row already sent in an earlier weekly file sent again |

sales_week_01.csv is intentionally clean for baseline testing.
