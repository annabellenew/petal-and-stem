# Workflow Run 2026-12-01T165130_sales_week_02

| Item | Value |
|---|---|
| Status | **SUCCESS** |
| Command | /refresh-orders data/raw/sales_week_02.csv |
| Input sales file | data/raw/sales_week_02.csv |
| Inventory snapshot | data/raw/inventory_week_02.csv |
| Started | 2026-12-01 16:51:30 |
| Finished | 2026-12-01 16:52:00 |
| Duration | 29 seconds |

## Steps

| Step | Name | Status | Seconds | Exit code |
|---|---|---|---|---|
| 1 | Validate input and find inventory snapshot | PASS | 0.0 |  |
| 1b | Preflight: existing cleaned history is valid | PASS | 0.1 | 0 |
| 1c | Preflight: existing database matches its files | PASS | 0.2 | 0 |
| 2 | Profile new raw data | PASS | 0.6 | 0 |
| 3 | Clean new sales records (rules C1-C10) | PASS | 1.0 | 0 |
| 3b | Validate cleaned data | PASS | 1.3 | 0 |
| 4 | Merge into cleaned history without double-counting | PASS | 0.0 |  |
| 4b | Apply owner review decisions | PASS | 0.1 | 0 |
| 5 | Seven-day demand forecast | PASS | 0.5 | 0 |
| 6 | Purchasing recommendations, expiration risks, shortages, costs | PASS | 0.5 | 0 |
| 7a | Independent check: forecast | PASS | 0.3 | 0 |
| 7b | Independent check: orders | PASS | 0.7 | 0 |
| 8a | Update SQLite (only if all checks pass) | PASS | 2.0 | 0 |
| 8b | Independent check: database | PASS | 0.5 | 0 |
| 9 | Dashboard shows the latest verified results | PASS | 21.4 | 0 |

## Step Details

### Step 1: Validate input and find inventory snapshot (PASS)

- Inputs: data/raw/sales_week_02.csv, data/raw/inventory_week_02.csv, data/raw/suppliers.csv
- sales_week_02.csv: 35 records, columns OK, SHA-256 34dde5e149947478
- Sale dates 2026-12-08 to 2026-12-14; reporting period 2026-12-08 to 2026-12-14
- Cleaned history ends 2026-12-07 (941 records)
- Chronological order OK: reporting period starts the day after the cleaned history ends (Decision 56)
- Inventory snapshot inventory_week_02.csv dated 2026-12-14 (5 batches)

### Step 1b: Preflight: existing cleaned history is valid (PASS)

- Command: `python checks/validate_clean_data.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_1b_validate_clean_data.txt
- 20 of 20 checks passed.

### Step 1c: Preflight: existing database matches its files (PASS)

- Command: `python checks/verify_database.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_1c_verify_database.txt
- 22 of 22 checks passed.

### Step 2: Profile new raw data (PASS)

- Command: `python checks/profile_data.py data/raw/sales_week_02.csv data/raw/inventory_week_02.csv data/raw/suppliers.csv --output work/runs/2026-12-01T165130_sales_week_02/profile.md`
- Inputs: data/raw/sales_week_02.csv, data/raw/inventory_week_02.csv, data/raw/suppliers.csv
- Outputs: work/runs/2026-12-01T165130_sales_week_02/profile.md
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_2_profile_data.txt
- sales_week_02.csv      rows=35   missing=1 invalid=0 exact_dup=1 conflict_dup=0 negative=1 late=1 missing_days=1 before_period=0
- above outlier fence: 1; cross-file duplicate keys: 0
- inventory_week_02.csv  rows=5    missing=0 invalid=0
- suppliers.csv          rows=5    missing=0 invalid=0

### Step 3: Clean new sales records (rules C1-C10) (PASS)

- Command: `python scripts/clean_data.py data/raw/sales_week_02.csv --inventory data/raw/inventory_week_02.csv --suppliers data/raw/suppliers.csv --report-dir work/runs/2026-12-01T165130_sales_week_02`
- Inputs: data/raw/sales_week_02.csv, data/raw/inventory_week_02.csv, data/raw/suppliers.csv
- Outputs: data/clean/sales_clean.csv, data/clean/sales_exceptions.csv, data/clean/processed_files.csv, work/runs/2026-12-01T165130_sales_week_02/sales_week_02_cleaning_report.md
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_3_clean_data.txt
- added to cleaned history:     32
- removed/skipped (resolved):   1
- excluded (unresolved):        2 (5.7%; stop above 10%)
- flagged for owner review:     1
- stockout Unknown:             0
- late-arriving accepted:       1
- gaps in cleaned history:      12
- cleaned history: 941 -> 973 records

### Step 3b: Validate cleaned data (PASS)

- Command: `python checks/validate_clean_data.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_3b_validate_clean_data.txt
- 24 of 24 checks passed.

### Step 4: Merge into cleaned history without double-counting (PASS)

- Inputs: data/raw/sales_week_02.csv
- Outputs: data/clean/sales_clean.csv
- Cleaned history 941 -> 973 records (+32)
- Excluded (unresolved): 2; removed/skipped (resolved): 1; flagged: 1

### Step 4b: Apply owner review decisions (PASS)

- Command: `python scripts/apply_reviews.py`
- Inputs: data/reviews/review_decisions.csv
- Outputs: data/clean/sales_clean.csv
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_4b_apply_reviews.txt
- Reviews applied: 0 updated, 7 confirmed.
- Still pending: 1 flagged outliers, 0 conflicting records.

### Step 5: Seven-day demand forecast (PASS)

- Command: `python scripts/forecast_demand.py`
- Inputs: data/clean/sales_clean.csv
- Outputs: output/demand_forecast.csv, work/forecasting/forecast_report.md
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_5_forecast_demand.txt
- Sales data through 2026-12-14. Forecast written to <project>\output\demand_forecast.csv
- Fallbacks used: 0 of 35

### Step 6: Purchasing recommendations, expiration risks, shortages, costs (PASS)

- Command: `python scripts/recommend_orders.py --inventory data/raw/inventory_week_02.csv`
- Inputs: output/demand_forecast.csv, data/raw/inventory_week_02.csv, data/raw/suppliers.csv
- Outputs: output/order_recommendations.csv, output/order_plan_daily.csv, work/purchasing/order_report.md
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_6_recommend_orders.txt
- Sales data through 2026-12-14; inventory inventory_week_02.csv
- Flower      Demand  Stock WasteOld WasteNew WasteTot PreShort    Need  Order     Cost GapDays
- Rose        106.76  33.00     0.00     0.00     0.00     0.00   73.76     80   520.00       1
- Tulip        65.83  24.00     0.00     8.17     8.17     0.00   41.83     50   212.50       1
- Lily         40.25  13.00     0.00     0.00     0.00     0.00   27.25     30   232.50       2
- Carnation    74.91  26.00     0.00     0.00     0.00     0.00   48.91     60   180.00       0
- Daisy        61.16  16.00     0.00     0.00     0.00     0.00   45.16     48   168.00       0
- Total estimated cost: $1313.00

### Step 7a: Independent check: forecast (PASS)

- Command: `python checks/verify_forecast.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_7a_verify_forecast.txt
- Forecast rows checked: 35; mismatches: 0; covers 5 flowers x 7 days after 2026-12-14: yes

### Step 7b: Independent check: orders (PASS)

- Command: `python checks/verify_orders.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_7b_verify_orders.txt
- 87 of 87 checks passed. Total estimated cost: $1313.00

### Step 8a: Update SQLite (only if all checks pass) (PASS)

- Command: `python scripts/update_database.py`
- Outputs: data/petal_and_stem.db
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_8a_update_database.txt
- Run run-2026-12-14 (sales data through 2026-12-14, inventory inventory_week_02.csv)
- pre-check  validate_clean_data: 24 of 24 checks passed.
- pre-check  verify_forecast: Forecast rows checked: 35; mismatches: 0; covers 5 flowers x 7 days after 2026-12-14: yes
- pre-check  verify_orders: 87 of 87 checks passed. Total estimated cost: $1313.00
- sales_clean             973 rows
- inventory_batches        18 rows
- suppliers                 5 rows
- demand_forecasts        105 rows
- order_recommendations    15 rows
- order_plan_daily        210 rows
- workflow_runs             3 rows

### Step 8b: Independent check: database (PASS)

- Command: `python checks/verify_database.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_8b_verify_database.txt
- 22 of 22 checks passed.

### Step 9: Dashboard shows the latest verified results (PASS)

- Command: `python checks/verify_dashboard.py`
- Full output: work/runs/2026-12-01T165130_sales_week_02/logs/step_9_verify_dashboard.txt
- [PASS] metric 'Recommended order' = 268 bunches
- [PASS] metric 'Estimated purchasing cost' = $1,313.00
- [PASS] metric 'Forecast weekly demand' = 348.91 bunches
- [PASS] metric 'Total expected waste' = 8.17 bunches
- 17 of 17 checks passed.

## Warnings

- 1 new records flagged as unusually large (C8). They are excluded from forecasting until the owner reviews them.
- Owner review pending: 1 flagged outliers, 0 conflicting records (data/reviews/).

## Results Compared With the Previous Verified Run

| Measure | Previous | This run |
|---|---|---|
| Run | run-2026-12-07 | run-2026-12-14 |
| Sales data through | 2026-12-07 | 2026-12-14 |
| Inventory snapshot | 2026-12-07 | 2026-12-14 |
| Planning period | 2026-12-08 to 2026-12-14 | 2026-12-15 to 2026-12-21 |
| Cleaned history records | 941 | 973 |
| Recommended order (bunches) | 228 | 268 |
| Estimated cost | $1,129.00 | $1,313.00 |
| Forecast weekly demand | 336.41 | 348.91 |
| Expected waste: existing / new / total | 0.0 / 4.17 / 4.17 | 0.0 / 8.17 / 8.17 |
| Pre-delivery shortage (bunches) | 0.0 | 0.0 |
| Flowers with between-cycle risk | 3 | 3 |

| Flower | In stock | Forecast demand | Order | Cost | Expected waste | Delivery |
|---|---|---|---|---|---|---|
| Rose | 33.0 | 106.76 | 80 | $520.00 | 0.0 | 2026-12-16 |
| Tulip | 24.0 | 65.83 | 50 | $212.50 | 8.17 | 2026-12-16 |
| Lily | 13.0 | 40.25 | 30 | $232.50 | 0.0 | 2026-12-17 |
| Carnation | 26.0 | 74.91 | 60 | $180.00 | 0.0 | 2026-12-15 |
| Daisy | 16.0 | 61.16 | 48 | $168.00 | 0.0 | 2026-12-15 |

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

