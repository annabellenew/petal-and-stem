# Workflow Run 2026-12-01T171639_sales_week_03

| Item | Value |
|---|---|
| Status | **SUCCESS** |
| Command | /refresh-orders data/raw/sales_week_03.csv |
| Input sales file | data/raw/sales_week_03.csv |
| Inventory snapshot | data/raw/inventory_week_03.csv |
| Started | 2026-12-01 17:16:39 |
| Finished | 2026-12-01 17:17:12 |
| Duration | 33 seconds |

## Steps

| Step | Name | Status | Seconds | Exit code |
|---|---|---|---|---|
| 1 | Validate input and find inventory snapshot | PASS | 0.0 |  |
| 1b | Preflight: existing cleaned history is valid | PASS | 0.1 | 0 |
| 1c | Preflight: existing database matches its files | PASS | 0.2 | 0 |
| 2 | Profile new raw data | PASS | 0.2 | 0 |
| 3 | Clean new sales records (rules C1-C10) | PASS | 0.6 | 0 |
| 3b | Validate cleaned data | PASS | 1.4 | 0 |
| 4 | Merge into cleaned history without double-counting | PASS | 0.0 |  |
| 4b | Apply owner review decisions | PASS | 0.3 | 0 |
| 5 | Seven-day demand forecast | PASS | 1.0 | 0 |
| 6 | Purchasing recommendations, expiration risks, shortages, costs | PASS | 0.9 | 0 |
| 7a | Independent check: forecast | PASS | 0.2 | 0 |
| 7b | Independent check: orders | PASS | 0.1 | 0 |
| 8a | Update SQLite (only if all checks pass) | PASS | 1.2 | 0 |
| 8b | Independent check: database | PASS | 0.3 | 0 |
| 9 | Dashboard shows the latest verified results | PASS | 26.1 | 0 |

## Step Details

### Step 1: Validate input and find inventory snapshot (PASS)

- Inputs: data/raw/sales_week_03.csv, data/raw/inventory_week_03.csv, data/raw/suppliers.csv
- sales_week_03.csv: 38 records, columns OK, SHA-256 cffe9fed5dfbc91e
- Sale dates 2026-12-08 to 2026-12-21; reporting period 2026-12-15 to 2026-12-21
- 2 records dated before the reporting period are handled as late-arriving or resent records (rules C5, C6)
- Cleaned history ends 2026-12-14 (973 records)
- Chronological order OK: reporting period starts the day after the cleaned history ends (Decision 56)
- Inventory snapshot inventory_week_03.csv dated 2026-12-21 (5 batches)

### Step 1b: Preflight: existing cleaned history is valid (PASS)

- Command: `python checks/validate_clean_data.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_1b_validate_clean_data.txt
- 24 of 24 checks passed.

### Step 1c: Preflight: existing database matches its files (PASS)

- Command: `python checks/verify_database.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_1c_verify_database.txt
- 22 of 22 checks passed.

### Step 2: Profile new raw data (PASS)

- Command: `python checks/profile_data.py data/raw/sales_week_03.csv data/raw/inventory_week_03.csv data/raw/suppliers.csv --output work/runs/2026-12-01T171639_sales_week_03/profile.md`
- Inputs: data/raw/sales_week_03.csv, data/raw/inventory_week_03.csv, data/raw/suppliers.csv
- Outputs: work/runs/2026-12-01T171639_sales_week_03/profile.md
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_2_profile_data.txt
- sales_week_03.csv      rows=38   missing=1 invalid=0 exact_dup=0 conflict_dup=1 negative=0 late=1 missing_days=0 before_period=2
- above outlier fence: 0; cross-file duplicate keys: 0
- inventory_week_03.csv  rows=5    missing=0 invalid=0
- suppliers.csv          rows=5    missing=0 invalid=0

### Step 3: Clean new sales records (rules C1-C10) (PASS)

- Command: `python scripts/clean_data.py data/raw/sales_week_03.csv --inventory data/raw/inventory_week_03.csv --suppliers data/raw/suppliers.csv --report-dir work/runs/2026-12-01T171639_sales_week_03`
- Inputs: data/raw/sales_week_03.csv, data/raw/inventory_week_03.csv, data/raw/suppliers.csv
- Outputs: data/clean/sales_clean.csv, data/clean/sales_exceptions.csv, data/clean/processed_files.csv, work/runs/2026-12-01T171639_sales_week_03/sales_week_03_cleaning_report.md
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_3_clean_data.txt
- added to cleaned history:     35
- removed/skipped (resolved):   1
- excluded (unresolved):        2 (5.3%; stop above 10%)
- flagged for owner review:     0
- stockout Unknown:             1
- late-arriving accepted:       1
- gaps in cleaned history:      12
- cleaned history: 973 -> 1008 records

### Step 3b: Validate cleaned data (PASS)

- Command: `python checks/validate_clean_data.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_3b_validate_clean_data.txt
- 28 of 28 checks passed.

### Step 4: Merge into cleaned history without double-counting (PASS)

- Inputs: data/raw/sales_week_03.csv
- Outputs: data/clean/sales_clean.csv
- Cleaned history 973 -> 1008 records (+35)
- Excluded (unresolved): 2; removed/skipped (resolved): 1; flagged: 0

### Step 4b: Apply owner review decisions (PASS)

- Command: `python scripts/apply_reviews.py`
- Inputs: data/reviews/review_decisions.csv
- Outputs: data/clean/sales_clean.csv
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_4b_apply_reviews.txt
- Reviews applied: 0 updated, 8 confirmed.
- Still pending: 0 flagged outliers, 2 conflicting records.

### Step 5: Seven-day demand forecast (PASS)

- Command: `python scripts/forecast_demand.py`
- Inputs: data/clean/sales_clean.csv
- Outputs: output/demand_forecast.csv, work/forecasting/forecast_report.md
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_5_forecast_demand.txt
- Sales data through 2026-12-21. Forecast written to <project>\output\demand_forecast.csv
- Fallbacks used: 0 of 35

### Step 6: Purchasing recommendations, expiration risks, shortages, costs (PASS)

- Command: `python scripts/recommend_orders.py --inventory data/raw/inventory_week_03.csv`
- Inputs: output/demand_forecast.csv, data/raw/inventory_week_03.csv, data/raw/suppliers.csv
- Outputs: output/order_recommendations.csv, output/order_plan_daily.csv, work/purchasing/order_report.md
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_6_recommend_orders.txt
- Sales data through 2026-12-21; inventory inventory_week_03.csv
- Flower      Demand  Stock WasteOld WasteNew WasteTot PreShort    Need  Order     Cost GapDays
- Rose        114.50  19.00     0.00     0.00     0.00     0.00   95.50    100   650.00       1
- Tulip        67.41  28.00     0.00     0.59     0.59     0.00   39.41     40   170.00       1
- Lily         44.41  11.00     0.00     0.00     0.00     0.00   33.41     35   271.25       2
- Carnation    82.92  33.00     0.00     0.00     0.00     0.00   49.92     60   180.00       0
- Daisy        66.42  17.00     0.00     0.00     0.00     0.00   49.42     56   196.00       0
- Total estimated cost: $1467.25

### Step 7a: Independent check: forecast (PASS)

- Command: `python checks/verify_forecast.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_7a_verify_forecast.txt
- Forecast rows checked: 35; mismatches: 0; covers 5 flowers x 7 days after 2026-12-21: yes

### Step 7b: Independent check: orders (PASS)

- Command: `python checks/verify_orders.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_7b_verify_orders.txt
- 87 of 87 checks passed. Total estimated cost: $1467.25

### Step 8a: Update SQLite (only if all checks pass) (PASS)

- Command: `python scripts/update_database.py`
- Outputs: data/petal_and_stem.db
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_8a_update_database.txt
- Run run-2026-12-21 (sales data through 2026-12-21, inventory inventory_week_03.csv)
- pre-check  validate_clean_data: 28 of 28 checks passed.
- pre-check  verify_forecast: Forecast rows checked: 35; mismatches: 0; covers 5 flowers x 7 days after 2026-12-21: yes
- pre-check  verify_orders: 87 of 87 checks passed. Total estimated cost: $1467.25
- sales_clean            1008 rows
- inventory_batches        23 rows
- suppliers                 5 rows
- demand_forecasts        140 rows
- order_recommendations    20 rows
- order_plan_daily        280 rows
- workflow_runs             4 rows

### Step 8b: Independent check: database (PASS)

- Command: `python checks/verify_database.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_8b_verify_database.txt
- 22 of 22 checks passed.

### Step 9: Dashboard shows the latest verified results (PASS)

- Command: `python checks/verify_dashboard.py`
- Full output: work/runs/2026-12-01T171639_sales_week_03/logs/step_9_verify_dashboard.txt
- [PASS] metric 'Recommended order' = 291 bunches
- [PASS] metric 'Estimated purchasing cost' = $1,467.25
- [PASS] metric 'Forecast weekly demand' = 375.66 bunches
- [PASS] metric 'Total expected waste' = 0.59 bunches
- 17 of 17 checks passed.

## Warnings

- Owner review pending: 0 flagged outliers, 2 conflicting records (data/reviews/).

## Results Compared With the Previous Verified Run

| Measure | Previous | This run |
|---|---|---|
| Run | run-2026-12-14 | run-2026-12-21 |
| Sales data through | 2026-12-14 | 2026-12-21 |
| Inventory snapshot | 2026-12-14 | 2026-12-21 |
| Planning period | 2026-12-15 to 2026-12-21 | 2026-12-22 to 2026-12-28 |
| Cleaned history records | 973 | 1008 |
| Recommended order (bunches) | 268 | 291 |
| Estimated cost | $1,313.00 | $1,467.25 |
| Forecast weekly demand | 348.91 | 375.66 |
| Expected waste: existing / new / total | 0.0 / 8.17 / 8.17 | 0.0 / 0.59 / 0.59 |
| Pre-delivery shortage (bunches) | 0.0 | 0.0 |
| Flowers with between-cycle risk | 3 | 3 |

| Flower | In stock | Forecast demand | Order | Cost | Expected waste | Delivery |
|---|---|---|---|---|---|---|
| Rose | 19.0 | 114.5 | 100 | $650.00 | 0.0 | 2026-12-23 |
| Tulip | 28.0 | 67.41 | 40 | $170.00 | 0.59 | 2026-12-23 |
| Lily | 11.0 | 44.41 | 35 | $271.25 | 0.0 | 2026-12-24 |
| Carnation | 33.0 | 82.92 | 60 | $180.00 | 0.0 | 2026-12-22 |
| Daisy | 17.0 | 66.42 | 56 | $196.00 | 0.0 | 2026-12-22 |

## State Protection

- All steps passed. The restore point was removed.

## Raw Data Integrity

- 9 files in data/raw/ fingerprinted before and after the run: UNCHANGED.
- The injected-issue answer key (work/data-generation/injected_issues.csv) was not read.

## Approvals

- Cloud MySQL update: **not performed**. Requires owner approval (Decision 21).
- Publication or deployment: **not performed**. Requires owner approval.
- Supplier orders: never placed. Results are recommendations only.

## Saved Results

Copies of this run's outputs are in `results/` in this folder for comparison with later runs.

