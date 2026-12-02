# Redaction Record

Date: 2026-12-01. Approved by the project owner before submission
(Decision 65).

## What Was Redacted and Why

Run logs and one evaluation output recorded absolute Windows paths that
included the owner's Windows username. Those paths identify a personal
computer account and are not needed to understand any result. They were
replaced with neutral placeholders before the repository is committed.

| Original path prefix (username shown as `<username>`) | Replaced with | Occurrences |
|---|---|---|
| `C:\Users\<username>\OneDrive\Documents\petal-and-stem` (the project folder) | `<project>` | 24 |
| `C:\Users\<username>\AppData\Local\Programs\Python\Python315` (the Python installation) | `<python-install>` | 36 |
| `C:\Users\<username>\AppData\Local\Temp` (temporary test folder) | `<temp>` | 1 |
| Any other `C:\Users\<username>` path | `<user-home>` | 0 |
| **Total** | | **61** |

Only the path prefix was replaced. The rest of each line was kept, for
example the script name, the arguments, the exit code and the output.
Matching ignored upper and lower case and covered both slash styles.

## What Was Not Changed

- Every result, count, figure, date, timestamp, status, run ID and
  calculation is unchanged.
- Checks run during the redaction:
  - Each file has the same number of lines as before.
  - Every changed line contained a personal path.
  - No other line changed.
- No CSV, database, output or screenshot file was changed. The data in
  data/, the outputs in output/ and the results/ copies inside each run
  folder contained no personal paths.
- The screenshots show only dashboard content, with no browser address
  bar or file paths, so none needed redaction. They are unchanged.
- The owner's full name is kept as project owner, as the owner decided.
- The injected-issues answer key (work/data-generation/injected_issues.csv)
  contains no personal data and is kept as evaluation evidence.

## Files Changed

| File | `<project>` | `<python-install>` | `<temp>` | Lines changed |
|---|---|---|---|---|
| work/evaluation/evaluate_scenarios_output.txt | 0 | 0 | 1 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_1b_validate_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_1c_verify_database.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_2_profile_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_3_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_3b_validate_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_4b_apply_reviews.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_5_forecast_demand.txt | 2 | 1 | 0 | 3 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_6_recommend_orders.txt | 3 | 1 | 0 | 3 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_7a_verify_forecast.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_7b_verify_orders.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_8a_update_database.txt | 1 | 1 | 0 | 2 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_8b_verify_database.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/logs/step_9_verify_dashboard.txt | 1 | 0 | 0 | 1 |
| work/runs/2026-12-01T144202_sales_week_01/run_log.md | 1 | 0 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_1b_validate_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_1c_verify_database.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_2_profile_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_3_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_3b_validate_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_4b_apply_reviews.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_5_forecast_demand.txt | 2 | 1 | 0 | 3 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_6_recommend_orders.txt | 3 | 1 | 0 | 3 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_7a_verify_forecast.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_7b_verify_orders.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_8a_update_database.txt | 1 | 1 | 0 | 2 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_8b_verify_database.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/logs/step_9_verify_dashboard.txt | 1 | 0 | 0 | 1 |
| work/runs/2026-12-01T165130_sales_week_02/run_log.md | 1 | 0 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_1b_validate_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_1c_verify_database.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_2_profile_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_3_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_3b_validate_clean_data.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_4b_apply_reviews.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_5_forecast_demand.txt | 2 | 1 | 0 | 3 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_6_recommend_orders.txt | 3 | 1 | 0 | 3 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_7a_verify_forecast.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_7b_verify_orders.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_8a_update_database.txt | 1 | 1 | 0 | 2 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_8b_verify_database.txt | 0 | 1 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/logs/step_9_verify_dashboard.txt | 1 | 0 | 0 | 1 |
| work/runs/2026-12-01T171639_sales_week_03/run_log.md | 1 | 0 | 0 | 1 |

43 files, 58 lines.

## Verification After Redaction

- No proposed text file contains the username in a path. The name
  "Annabelle" is intentionally kept.
- Raw files, cleaned data, outputs and the database are unchanged
  (SHA-256). In work/runs/ only the 42 redacted run-log files differ
  from the earlier fingerprints.
- All checks still pass (see work/handoff.md).
