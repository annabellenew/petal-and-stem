# Workflow Run 2026-12-01T144202_sales_week_01

| Item | Value |
|---|---|
| Status | **SUCCESS** |
| Command | /refresh-orders data/raw/sales_week_01.csv |
| Input sales file | data/raw/sales_week_01.csv |
| Inventory snapshot | data/raw/inventory_week_01.csv |
| Started | 2026-12-01 14:42:02 |
| Finished | 2026-12-01 14:42:39 |
| Duration | 37 seconds |

## Steps

| Step | Name | Status | Seconds | Exit code |
|---|---|---|---|---|
| 1 | Validate input and find inventory snapshot | PASS | 0.0 |  |
| 1b | Preflight: existing cleaned history is valid | PASS | 0.3 | 0 |
| 1c | Preflight: existing database matches its files | PASS | 0.6 | 0 |
| 2 | Profile new raw data | PASS | 0.4 | 0 |
| 3 | Clean new sales records (rules C1-C10) | PASS | 0.4 | 0 |
| 3b | Validate cleaned data | PASS | 0.3 | 0 |
| 4 | Merge into cleaned history without double-counting | PASS | 0.0 |  |
| 4b | Apply owner review decisions | PASS | 0.1 | 0 |
| 5 | Seven-day demand forecast | PASS | 0.3 | 0 |
| 6 | Purchasing recommendations, expiration risks, shortages, costs | PASS | 0.4 | 0 |
| 7a | Independent check: forecast | PASS | 0.2 | 0 |
| 7b | Independent check: orders | PASS | 0.2 | 0 |
| 8a | Update SQLite (only if all checks pass) | PASS | 1.1 | 0 |
| 8b | Independent check: database | PASS | 0.4 | 0 |
| 9 | Dashboard shows the latest verified results | PASS | 31.9 | 0 |

## Step Details

### Step 1: Validate input and find inventory snapshot (PASS)

- Inputs: data/raw/sales_week_01.csv, data/raw/inventory_week_01.csv, data/raw/suppliers.csv
- sales_week_01.csv: 35 records, columns OK, SHA-256 80b4424791cbae48
- Sale dates 2026-12-01 to 2026-12-07; reporting period 2026-12-01 to 2026-12-07
- Cleaned history ends 2026-11-30 (906 records)
- Inventory snapshot inventory_week_01.csv dated 2026-12-07 (8 batches)

### Step 1b: Preflight: existing cleaned history is valid (PASS)

- Command: `python checks/validate_clean_data.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_1b_validate_clean_data.txt
- 16 of 16 checks passed.

### Step 1c: Preflight: existing database matches its files (PASS)

- Command: `python checks/verify_database.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_1c_verify_database.txt
- 22 of 22 checks passed.

### Step 2: Profile new raw data (PASS)

- Command: `python checks/profile_data.py data/raw/sales_week_01.csv data/raw/inventory_week_01.csv data/raw/suppliers.csv --output work/runs/2026-12-01T144202_sales_week_01/profile.md`
- Inputs: data/raw/sales_week_01.csv, data/raw/inventory_week_01.csv, data/raw/suppliers.csv
- Outputs: work/runs/2026-12-01T144202_sales_week_01/profile.md
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_2_profile_data.txt
- sales_week_01.csv      rows=35   missing=0 invalid=0 exact_dup=0 conflict_dup=0 negative=0 late=0 missing_days=0 before_period=0
- above outlier fence: 0; cross-file duplicate keys: 0
- inventory_week_01.csv  rows=8    missing=0 invalid=0
- suppliers.csv          rows=5    missing=0 invalid=0

### Step 3: Clean new sales records (rules C1-C10) (PASS)

- Command: `python scripts/clean_data.py data/raw/sales_week_01.csv --inventory data/raw/inventory_week_01.csv --suppliers data/raw/suppliers.csv --report-dir work/runs/2026-12-01T144202_sales_week_01`
- Inputs: data/raw/sales_week_01.csv, data/raw/inventory_week_01.csv, data/raw/suppliers.csv
- Outputs: data/clean/sales_clean.csv, data/clean/sales_exceptions.csv, data/clean/processed_files.csv, work/runs/2026-12-01T144202_sales_week_01/sales_week_01_cleaning_report.md
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_3_clean_data.txt
- added to cleaned history:     35
- removed/skipped (resolved):   0
- excluded (unresolved):        0 (0.0%; stop above 10%)
- flagged for owner review:     0
- stockout Unknown:             0
- late-arriving accepted:       0
- gaps in cleaned history:      9
- cleaned history: 906 -> 941 records

### Step 3b: Validate cleaned data (PASS)

- Command: `python checks/validate_clean_data.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_3b_validate_clean_data.txt
- 20 of 20 checks passed.

### Step 4: Merge into cleaned history without double-counting (PASS)

- Inputs: data/raw/sales_week_01.csv
- Outputs: data/clean/sales_clean.csv
- Cleaned history 906 -> 941 records (+35)
- Excluded (unresolved): 0; removed/skipped (resolved): 0; flagged: 0

### Step 4b: Apply owner review decisions (PASS)

- Command: `python scripts/apply_reviews.py`
- Inputs: data/reviews/review_decisions.csv
- Outputs: data/clean/sales_clean.csv
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_4b_apply_reviews.txt
- Reviews applied: 0 updated, 7 confirmed.
- Still pending: 0 flagged outliers, 0 conflicting records.

### Step 5: Seven-day demand forecast (PASS)

- Command: `python scripts/forecast_demand.py`
- Inputs: data/clean/sales_clean.csv
- Outputs: output/demand_forecast.csv, work/forecasting/forecast_report.md
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_5_forecast_demand.txt
- Sales data through 2026-12-07. Forecast written to <project>\output\demand_forecast.csv
- Fallbacks used: 0 of 35

### Step 6: Purchasing recommendations, expiration risks, shortages, costs (PASS)

- Command: `python scripts/recommend_orders.py --inventory data/raw/inventory_week_01.csv`
- Inputs: output/demand_forecast.csv, data/raw/inventory_week_01.csv, data/raw/suppliers.csv
- Outputs: output/order_recommendations.csv, output/order_plan_daily.csv, work/purchasing/order_report.md
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_6_recommend_orders.txt
- Sales data through 2026-12-07; inventory inventory_week_01.csv
- Flower      Demand  Stock WasteOld WasteNew WasteTot PreShort    Need  Order     Cost GapDays
- Rose        106.66  34.00     0.00     0.00     0.00     0.00   72.66     80   520.00       1
- Tulip        65.83  30.00     0.00     4.17     4.17     0.00   35.83     40   170.00       1
- Lily         35.75  19.00     0.00     0.00     0.00     0.00   16.75     20   155.00       2
- Carnation    71.17  32.00     0.00     0.00     0.00     0.00   39.17     48   144.00       0
- Daisy        57.00  18.00     0.00     0.00     0.00     0.00   39.00     40   140.00       0
- Total estimated cost: $1129.00

### Step 7a: Independent check: forecast (PASS)

- Command: `python checks/verify_forecast.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_7a_verify_forecast.txt
- Forecast rows checked: 35; mismatches: 0; covers 5 flowers x 7 days after 2026-12-07: yes

### Step 7b: Independent check: orders (PASS)

- Command: `python checks/verify_orders.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_7b_verify_orders.txt
- 87 of 87 checks passed. Total estimated cost: $1129.00

### Step 8a: Update SQLite (only if all checks pass) (PASS)

- Command: `python scripts/update_database.py`
- Outputs: data/petal_and_stem.db
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_8a_update_database.txt
- Run run-2026-12-07 (sales data through 2026-12-07, inventory inventory_week_01.csv)
- pre-check  validate_clean_data: 20 of 20 checks passed.
- pre-check  verify_forecast: Forecast rows checked: 35; mismatches: 0; covers 5 flowers x 7 days after 2026-12-07: yes
- pre-check  verify_orders: 87 of 87 checks passed. Total estimated cost: $1129.00
- sales_clean             941 rows
- inventory_batches        13 rows
- suppliers                 5 rows
- demand_forecasts         70 rows
- order_recommendations    10 rows
- order_plan_daily        140 rows
- workflow_runs             2 rows

### Step 8b: Independent check: database (PASS)

- Command: `python checks/verify_database.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_8b_verify_database.txt
- 22 of 22 checks passed.

### Step 9: Dashboard shows the latest verified results (PASS)

- Command: `python checks/verify_dashboard.py`
- Full output: work/runs/2026-12-01T144202_sales_week_01/logs/step_9_verify_dashboard.txt
- [PASS] metric 'Recommended order' = 228 bunches
- [PASS] metric 'Estimated purchasing cost' = $1,129.00
- [PASS] metric 'Forecast weekly demand' = 336.41 bunches
- [PASS] metric 'Total expected waste' = 4.17 bunches
- 17 of 17 checks passed.

## Warnings

- None

## Results Compared With the Previous Verified Run

| Measure | Previous | This run |
|---|---|---|
| Run | run-2026-11-30 | run-2026-12-07 |
| Sales data through | 2026-11-30 | 2026-12-07 |
| Inventory snapshot | 2026-11-30 | 2026-12-07 |
| Planning period | 2026-12-01 to 2026-12-07 | 2026-12-08 to 2026-12-14 |
| Cleaned history records | 906 | 941 |
| Recommended order (bunches) | 210 | 228 |
| Estimated cost | $1,036.00 | $1,129.00 |
| Forecast weekly demand | 336.33 | 336.41 |
| Expected waste: existing / new / total | 0.0 / 5.83 / 5.83 | 0.0 / 4.17 / 4.17 |
| Pre-delivery shortage (bunches) | 0.0 | 0.0 |
| Flowers with between-cycle risk | 3 | 3 |

| Flower | In stock | Forecast demand | Order | Cost | Expected waste | Delivery |
|---|---|---|---|---|---|---|
| Rose | 34.0 | 106.66 | 80 | $520.00 | 0.0 | 2026-12-09 |
| Tulip | 30.0 | 65.83 | 40 | $170.00 | 4.17 | 2026-12-09 |
| Lily | 19.0 | 35.75 | 20 | $155.00 | 0.0 | 2026-12-10 |
| Carnation | 32.0 | 71.17 | 48 | $144.00 | 0.0 | 2026-12-08 |
| Daisy | 18.0 | 57.0 | 40 | $140.00 | 0.0 | 2026-12-08 |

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

