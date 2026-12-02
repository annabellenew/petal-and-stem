# Petal & Stem Data Dictionary

## General Definitions

- All flower quantities are measured in bunches.
- All dates use YYYY-MM-DD format.
- All costs are in US dollars.
- All business data is synthetic.

## Flower Types

- Rose
- Tulip
- Lily
- Carnation
- Daisy

## Sales Data

File: data/raw/sales_history.csv
Coverage: 2026-06-01 through 2026-11-30 (Decision 13)

| Field | Type | Description |
|---|---|---|
| date | Date | Date of sale |
| flower_type | Text | Type of flower sold |
| bunches_sold | Integer | Number of bunches sold that day |
| stockout | Text (Yes/No) | Yes if the flower sold out, otherwise No |
| recorded_date | Date | Date the sales record was entered |

Each record represents one flower type on one day.
The unique record key is date and flower_type.

Weekly sales files used as /refresh-orders input
(Decisions 14, 15, and 25) use the same fields as
sales_history.csv:

- data/raw/sales_week_01.csv: 2026-12-01 through 2026-12-07
- data/raw/sales_week_02.csv: 2026-12-08 through 2026-12-14
- data/raw/sales_week_03.csv: 2026-12-15 through 2026-12-21

A weekly file can also contain late-arriving or resent records
dated in an earlier week. Each successful run adds new records
to the cleaned sales history without double-counting records
already there (Decision 27).

A late-arriving record is a sales record whose
recorded_date is later than its date. The threshold and
treatment are pending decisions.

## Inventory Data

File: data/raw/inventory.csv

| Field | Type | Description |
|---|---|---|
| batch_id | Text | Unique inventory batch identifier |
| flower_type | Text | Type of flower |
| available_bunches | Integer | Number of bunches available on the snapshot date |
| received_date | Date | Date the batch was received from the supplier |
| expiration_date | Date | Estimated last usable date |
| snapshot_date | Date | Date the inventory count was taken |

Each record represents one inventory batch.
The file is a current snapshot, not inventory history
(Decision 16). It is reference data for workflow runs.
Each snapshot is an end-of-day count on snapshot_date.

Weekly inventory snapshots use the same fields (Decision 28).
Each workflow run uses the snapshot whose snapshot_date matches
the latest sales date of its weekly sales file:

| Snapshot file | snapshot_date | Used with |
|---|---|---|
| data/raw/inventory.csv | 2026-11-30 | sales_history.csv |
| data/raw/inventory_week_01.csv | 2026-12-07 | sales_week_01.csv |
| data/raw/inventory_week_02.csv | 2026-12-14 | sales_week_02.csv |
| data/raw/inventory_week_03.csv | 2026-12-21 | sales_week_03.csv |

## Supplier Data

File: data/raw/suppliers.csv

| Field | Type | Description |
|---|---|---|
| flower_type | Text | Type of flower supplied |
| pack_size | Integer | Number of bunches per supplier pack |
| lead_time_days | Integer | Days between ordering and delivery |
| cost_per_bunch | Decimal | Wholesale cost per bunch |
| shelf_life_days | Integer | Days a bunch stays usable after it is received |

Each record represents supplier terms for one flower type.
The file is reference data for workflow runs. Supplier terms
stay the same across all runs (Decision 28).

Shelf life is the number of days a bunch stays usable after it
is received (Decision 23).

## Cleaned Sales Data

Created by scripts/clean_data.py using the approved cleaning
rules C1-C10 (Decisions 31 and 32). Raw files are never changed.

File: data/clean/sales_clean.csv

| Field | Type | Description |
|---|---|---|
| date | Date | Date of sale |
| flower_type | Text | Type of flower sold |
| bunches_sold | Integer | Bunches sold, copied unchanged from the raw record (never negative) |
| stockout | Text (Yes/No/Unknown) | Unknown when the raw value was blank (C2) |
| recorded_date | Date | Date the sales record was entered |
| late_arriving | Text (Yes/No) | Yes if recorded_date is later than date (C6) |
| days_late | Integer | recorded_date minus date |
| outlier_flag | Text (Yes/No) | Yes if bunches_sold is above the flower's Q3 + 3 x IQR fence (C8) |
| review_status | Text | See review statuses below |
| use_for_forecast | Text (Yes/No) | Whether the record may be used for forecasting (see below) |

Review statuses and forecast use:

| outlier_flag | review_status | use_for_forecast |
|---|---|---|
| No | Not required | Yes |
| Yes | Pending owner review | No |
| Yes | Reviewed: retained, excluded from forecasting | No |
| Yes | Reviewed: approved for forecasting | Yes |

use_for_forecast covers outlier review only. The forecast also
skips stockout = Yes and stockout = Unknown records (Decision 41).
| source_file | Text | Raw file the record came from |
| source_line | Integer | Line number in the raw file (header is line 1) |

The unique record key is date and flower_type. Each weekly run adds
new flower-days without double-counting (Decision 27). Flower-days
excluded by the cleaning rules are gaps and are not filled (C9).
Stockout-rate calculations exclude stockout = Unknown.

File: data/clean/sales_exceptions.csv

Every raw row that was not added to the cleaned history
(Decision 34).

| Field | Type | Description |
|---|---|---|
| source_file, source_line | Text, Integer | Location of the raw row |
| date ... recorded_date | as raw | The raw values, unchanged |
| rule | Text | Cleaning rule applied (C1-C10) |
| action | Text | Excluded, Excluded pending owner review, Removed duplicate copy, or Skipped (already in cleaned history) |
| reason | Text | Why the rule applied |
| counts_toward_stop | Text (Yes/No) | Yes for unresolved errors that count toward the 10% stop condition |

Resolved rows (C3 duplicate copies and identical C5 records) do
not count toward the stop condition.

File: data/clean/processed_files.csv

One row per cleaned raw file: file name, SHA-256 of the raw file,
processing time, and record counts.

## Owner Review Decisions

File: data/reviews/review_decisions.csv (Decision 39)

| Field | Type | Description |
|---|---|---|
| review_id | Text | Unique review identifier (R001, R002, ...) |
| source_file, source_line | Text, Integer | Raw record being reviewed |
| date, flower_type | Date, Text | Record identity, used as a cross-check |
| rule | Text | Rule that raised the review (C4, C5, or C8) |
| recorded_value | Integer | bunches_sold in the raw record |
| decision | Text | C8: "Retain; exclude from forecasting" or "Retain; use for forecasting". C4/C5: "Keep excluded" |
| use_for_forecast | Text (Yes/No) | Must agree with the decision |
| decided_by | Text | Who made the decision |
| decision_date | Date | When it was made |
| reason | Text | Why |

scripts/apply_reviews.py applies C8 decisions to sales_clean.csv.

## Demand Forecast Output

File: output/demand_forecast.csv (Decisions 40-43)

One row per flower type per forecast date (5 flowers x 7 days).

| Field | Type | Description |
|---|---|---|
| forecast_date | Date | Day being forecast |
| weekday | Text | Day of the week |
| flower_type | Text | Flower |
| forecast_bunches | Decimal | Forecast demand in bunches, rounded half up to 2 decimals |
| method | Text | "4-week same-weekday average" or "FALLBACK: 28-day recent daily average" |
| fallback_used | Text (Yes/No) | Yes if the fallback method was used |
| observations_used | Integer | Number of valid observations averaged |
| observations | Text | Dates and values used, for example "2026-11-24=24; 2026-11-17=17" |
| excluded_observations | Text | Same-weekday dates not used, with the reason |
| history_end_date | Date | Last date of cleaned sales data used |

Forecasts may underestimate holiday demand and do not guarantee
future sales.

## Order Recommendations Output

File: output/order_recommendations.csv (Decisions 48 and 49).
Created by scripts/recommend_orders.py. One row per flower.
Quantities are in bunches, rounded half up to 2 decimals, except
the order itself, which is whole packs.

| Field | Description |
|---|---|
| history_end_date, snapshot_date | Sales data date and inventory snapshot date (must match) |
| forecast_start, forecast_end | Planning period |
| forecast_demand_7d | Sum of the displayed daily forecasts |
| current_inventory | Bunches in the snapshot |
| expired_at_snapshot | Bunches already past their last usable date (not usable) |
| usable_inventory | current_inventory minus expired_at_snapshot |
| existing_stock_sold | Existing stock allocated to demand (FEFO) |
| expected_waste_existing | Expected waste from existing inventory: current bunches expected to expire unsold, including expired_at_snapshot |
| waste_detail | Batch, bunches, and expiration date for each expected waste |
| order_date | Date the order is assumed placed (snapshot date) |
| lead_time_days, delivery_date | Supplier lead time and arrival date (before opening) |
| pre_delivery_demand | Forecast demand before the delivery date |
| pre_delivery_shortage | Demand before delivery that existing stock cannot cover |
| pre_delivery_shortage_days | Dates with a pre-delivery shortage |
| shelf_life_days, new_stock_last_usable_date | Shelf life and last usable date of the ordered stock |
| covered_demand_after_delivery | Forecast demand from delivery through the earlier of forecast_end and new_stock_last_usable_date |
| post_delivery_need | Part of that demand not covered by existing stock |
| shelf_life_gap_demand | Demand after the new stock's last usable date that is still unmet in the final plan (with the recommended order) |
| pack_size, recommended_packs, recommended_bunches | Order rounded up to whole packs |
| pack_rounding_excess | recommended_bunches minus post_delivery_need |
| expected_waste_new_order | Expected waste from the new order: ordered bunches expected to expire unsold within the period |
| expected_waste_total | expected_waste_existing + expected_waste_new_order (Decision 52) |
| carryover_after_horizon | Bunches still usable after forecast_end |
| remaining_shortage_after_order | All unmet demand after the order (pre-delivery plus shelf-life gap) |
| next_order_date | Next weekly order date (the last day of this period) |
| next_delivery_date | next_order_date + lead_time_days |
| days_between_cycles | Days after this period before the next delivery arrives; they rely on carryover (Decision 51) |
| cost_per_bunch, estimated_order_cost | recommended_bunches x cost_per_bunch |
| flags | PRE-DELIVERY SHORTAGE, EXPECTED WASTE (EXISTING STOCK), EXPECTED WASTE (NEW ORDER), SHELF-LIFE GAP, PACK EXCESS, UNCOVERED DEMAND, BETWEEN-CYCLE RISK |

Limitation (Decision 51): orders cover only the seven-day planning
period. Shortages are possible between weekly delivery cycles for
flowers with a lead time over one day.

File: output/order_plan_daily.csv. Day-by-day allocation for each
flower, in two scenarios ("existing stock only" and "with
recommended order"): forecast demand, bunches served from existing
and new stock, unmet demand, bunches wasted at the end of the day,
and stock at close.

## Local Database

File: data/petal_and_stem.db (SQLite; excluded from GitHub).
Loaded by scripts/update_database.py, verified by
checks/verify_database.py (Decision 53).

| Table | Source | Primary key | Purpose |
|---|---|---|---|
| sales_clean | data/clean/sales_clean.csv | sale_date, flower_type | Cleaned sales history (the CSV column date is named sale_date) |
| inventory_batches | matching data/raw/inventory*.csv | snapshot_date, batch_id | Inventory batches for each snapshot used; adds source_file |
| suppliers | data/raw/suppliers.csv | flower_type | Current supplier terms |
| demand_forecasts | output/demand_forecast.csv | history_end_date, forecast_date, flower_type | Daily forecasts for each sales data date |
| order_recommendations | output/order_recommendations.csv | history_end_date, flower_type | Weekly order recommendations and risks |
| order_plan_daily | output/order_plan_daily.csv | history_end_date, flower_type, plan_date, scenario | Daily inventory and purchasing plans (CSV date is named plan_date; adds history_end_date) |
| workflow_runs | generated | run_id | One row per sales data date (run_id = run-YYYY-MM-DD): files used, row counts, total cost, verification results, and SHA-256 of each source CSV |

Other columns keep their CSV names and meanings. Update rules:

- sales_clean and suppliers hold the current complete versions.
- Forecasts, orders, and daily plans are kept per history_end_date.
  Inventory is kept per snapshot_date. Reloading the same date
  replaces those rows, so there are never duplicates.
- Nothing is loaded unless the cleaned data, forecast, and order
  checks pass. The load is one transaction that is rolled back if
  any table does not match its CSV.

MySQL notes: types are VARCHAR, INTEGER, DECIMAL(10,2), and DATE.
In SQLite, dates are stored as ISO text and DECIMAL values with
numeric affinity (for example 3.00 is stored as 3), so comparisons
use 2-decimal values. For MySQL, use "%s" placeholders and a MySQL
connector. The CREATE TABLE, DELETE, and INSERT statements need no
other changes.

## Planned Output Definitions

- Forecast demand: Estimated bunches needed over the next seven days.
- Expiration risk: Inventory expected to expire before it can be sold.
- Shortage risk: Expected demand that available inventory may not cover.
- Recommended order: Suggested purchase quantity adjusted for
  usable inventory, expected demand, supplier lead times,
  and pack sizes.
- Estimated order cost: Recommended order quantity multiplied
  by cost per bunch.

## Validation Requirements

- Required fields must be present.
- Flower types must match the approved list.
- Quantities cannot be negative.
- Supplier pack sizes must be greater than zero.
- Supplier costs and lead times cannot be negative.
- Duplicate records must be identified.
- Missing and invalid values must be documented.
- Stockout values must be Yes or No.
- Late-arriving sales records must be identified.
- Supplier shelf life must be greater than zero.
- recorded_date cannot be earlier than the sale date.
- received_date cannot be later than snapshot_date.
- expiration_date cannot be earlier than received_date.

The last four checks were approved in Decision 23.

## Intentional Data Quality Issues

The generated sales data intentionally contains a small number
of missing values, duplicate records, negative quantities,
unusual quantities, and late-arriving records (Decisions 20
and 26). sales_week_01.csv is intentionally clean. Inventory
and supplier files contain no injected problems. Most of the
data is realistic. These issues must be detected and
documented, not silently corrected.

The list of injected problems in
work/data-generation/injected_issues.csv is an answer key for
evaluation tests only. Cleaning and validation scripts must
not read it.

Synthetic assumptions are documented in
notes/synthetic-assumptions.md.

The approved cleaning rules C1-C10 are recorded in decisions.md
(Decisions 31 and 32). Critical stop conditions are in
Decision 35.