# Agent Error Log

Record of actual agent errors and their corrections, kept as
evidence (AGENTS.md: "Preserve evidence of agent errors and their
corrections"). Entries are never deleted or rewritten.

## E1 - Inaccurate description of stockout patterns

- Date: 2026-11-30
- Agent: Claude Code
- Where: notes/synthetic-assumptions.md, and Claude Code's
  generation report to the owner
- Error: After generating the data, Claude Code wrote that
  stockouts cluster on Sundays and during holiday windows. The
  original text in notes/synthetic-assumptions.md was:

  > Stockouts are occasional: 48 of 1,020 simulated flower-days
  > (4.7%) from 2026-06-01 through 2026-12-21. They cluster on
  > Sundays (the end of the Thursday delivery cycle) and during
  > holiday windows.

- How it was found: checks/profile_data.py showed stockouts by day
  of week: Sunday 21.4%, Wednesday 6.8%, Saturday 4.1%, and 0% on
  Monday, Tuesday, Thursday, and Friday. Week 03 had a 29.7%
  stockout rate.
- Cause: The description was based on a quick look at a list of
  stockout dates during generation, not on a calculated breakdown.
- Correction: The note was rewritten to say stockouts occur at the
  end of each delivery cycle (Sundays, Wednesdays, some Saturdays)
  and that week 03 reaches about 30%. The correction is marked in
  the note itself. The owner accepted the week 03 rate as a holiday
  shortage scenario (Decision 33).
- Lesson: Describe data patterns only from calculated results.

## E2 - Reporting-period rule would have produced false gaps

- Date: 2026-11-30
- Agent: Claude Code
- Where: checks/profile_data.py (caught before the first run)
- Error: The first version defined a sales file's reporting period
  as its earliest to latest recorded_date. sales_week_03.csv
  contains a resent 2026-12-08 record with recorded_date
  2026-12-08, so the period would have started on 2026-12-08 and
  six days (2026-12-09 to 2026-12-14) would have been falsely
  reported as missing for every flower.
- How it was found: Claude Code reviewed the rule against the
  known structure of week 03 before running the script.
- Correction: The period is now the unbroken run of sale dates
  ending at the latest sale date. Records before that run are
  reported separately.
- Lesson: Test period and gap rules against files that contain
  late or resent records.

## E3 - Forecast weekly total did not match the displayed daily values

- Date: 2026-11-30
- Agent: Claude Code
- Where: scripts/forecast_demand.py (work/forecasting/forecast_report.md)
- Error: The forecast report's 7-day totals added the exact
  (unrounded) daily averages. For Rose this gave 108.92, while the
  seven displayed daily values (15.50 + 12.33 + 15.00 + 21.25 +
  20.25 + 9.33 + 15.25) add to 108.91. The owner was shown 108.92
  in the forecast report.
- How it was found: scripts/recommend_orders.py reads the rounded
  values from output/demand_forecast.csv and reported 108.91.
  Comparing the two outputs showed the difference.
- Correction: Report totals now add the displayed daily values.
  output/demand_forecast.csv was unaffected (byte-identical before
  and after) and checks/verify_forecast.py still passes. Other
  flowers' totals were unchanged.
- Lesson: Totals shown to the owner must be reproducible from the
  displayed numbers.

## E4 - Expected waste labels were inconsistent

- Date: 2026-11-30
- Agent: Claude Code
- Where: scripts/recommend_orders.py (output/order_recommendations.csv,
  work/purchasing/order_report.md)
- Error: The report's "Expected waste" column showed only waste from
  existing inventory (0 for every flower), while a separate flag
  reported 5.83 bunches of tulip waste from the new order. Claude
  Code's summary to the owner also said "no expected waste" in one
  place and flagged tulip waste in another.
- How it was found: The project owner pointed out the inconsistency.
- Correction: Waste is now reported as existing inventory, new
  order, and total, with matching labels in the CSV, report, flags,
  and data dictionary (Decision 52). checks/verify_orders.py checks
  that total = existing + new order.
- Lesson: Every total shown must include all of its parts, or its
  label must say which part it covers.

## E5 - Database verifier compared decimals by stored form

- Date: 2026-11-30
- Agent: Claude Code
- Where: checks/verify_database.py (first run)
- Error: SQLite stores DECIMAL columns with numeric affinity, so
  "3.00" is returned as the integer 3 and "6.50" as 6.5. The first
  verifier formatted values by their stored form and reported
  mismatches in 4 tables (for example "3" vs "3.00").
- How it was found: The first verification run failed 4 of 22
  checks, while the loader's own comparison by declared type had
  passed.
- Correction: The verifier now formats each value by the column's
  declared type. All 22 checks pass. The database contents did not
  need any change.
- Lesson: Compare database values by declared column type,
  especially before moving to MySQL, which keeps exact DECIMALs.

## E6 - C4 could admit a disputed sale when its partner row failed C10

- Date: 2026-12-01
- Agent: Claude Code (found by Codex in the independent review,
  work/codex-review.md, severity High)
- Where: scripts/clean_data.py, clean_file()
- Error: C10 removed invalid rows before rows were grouped by
  flower-day for C4. If a flower-day had one valid row (Rose, 10)
  and one invalid row (Rose, "invalid"), only the valid row was
  left in its group, so it was accepted, and the disputed quantity
  could become a forecast observation. Decision 31 says C4 excludes
  every row for a conflicting flower-day.
- How it was found: Codex reproduced it with an in-memory fixture.
  Claude Code confirmed it: checks/test_codex_fixes.py R1a and R1b
  fail on the original code.
- Correction (approved by the owner 2026-12-01; no rule change):
  C4 groups are now formed before C10 from every row whose date and
  flower_type identify a flower-day. Valid rows in a conflicting
  group are excluded under C4, pending owner review. Invalid rows keep
  their C10 reason, with a note naming the conflicting lines. Each
  row still has exactly one exception, and both count toward the 10%
  stop threshold.
- Effect on existing data: none. No raw sales file contains such a
  group (R1d). The cleaned history and exceptions are unchanged.
- Not changed: Codex also asked how an exact copy inside a
  conflicting group (10, 11, 11) should count toward the stop
  threshold. That is a business-rule question for the owner and is
  listed under Pending Decisions in decisions.md. The current
  behavior is unchanged: C3 removes the copy as resolved, and C4
  excludes the other two rows.

## E7 - Shelf-life gap alert ignored the final allocation

- Date: 2026-12-01
- Agent: Claude Code (found by Codex, severity Medium)
- Where: scripts/recommend_orders.py, plan_flower()
- Error: shelf_life_gap_demand and the SHELF-LIFE GAP flag were
  taken from the existing-stock-only simulation. With the order
  added, FEFO sells the new (earlier-expiring) stock first, which
  can leave existing stock to cover the later days. Codex's fixture
  (10 existing bunches usable to day 7, demand 15 on day 1 and 5 on
  day 3, a 10-bunch pack usable through day 2) reported a 5.00-bunch
  gap, while the final plan had no shortage.
- How it was found: Codex reproduced it in memory. R2a in
  checks/test_codex_fixes.py fails on the original code (5.00).
- Correction (approved 2026-12-01; no rule change): the gap is now
  the demand after the new stock's last usable date that is still
  unmet in the final plan with the order. The order quantity is
  still calculated by the approved rule (Decision 49). A real gap is
  still reported (R2b: 5.00). checks/verify_orders.py adds one check
  per flower that the gap matches the final plan, its daily rows,
  and the flag (87 → 92 checks).
- Effect on results: none. All gaps in the current and archived
  runs were 0.00. Recomputing the orders for all four archived runs
  with the corrected script gave byte-identical files.

## E8 - Restore point deleted before the run had fully succeeded

- Date: 2026-12-01
- Agent: Claude Code (found by Codex, severity High)
- Where: scripts/refresh_orders.py, main()
- Errors:
  - The restore point was deleted before the final raw-file check
    and before the run log was written. A raw-file change detected
    at that point was reported as ERROR without restoring the
    previous state.
  - If writing the run log failed, the lock file was never released
    and the exception escaped.
  - If restoring itself raised an exception, it escaped and the lock
    stayed in place.
- How it was found: Codex found the code paths by inspection. No
  failed restoration occurred in the saved runs. R3b, R3c and R3d in
  checks/test_codex_fixes.py fail on the original code.
- Correction (approved 2026-12-01):
  - The raw-file check and the run log are now part of the
    protected run. If either fails, the previous state is restored.
    The restore point is removed only after every step, the raw-file
    check, and the log have succeeded.
  - Restoration errors are caught and recorded as RESTORE FAILED.
    In that case the restore point is kept for manual recovery and
    the exit code is 1.
  - The lock is released in a separate finally block, even if
    logging fails.
- Tests: R3a-R3e run refresh_orders.main() on a scratch copy with
  the workflow steps replaced by a stub that changes every state
  file. They cover failure after database load, a raw-file change,
  a run-log failure, a restore failure, and success.
- Not changed (not in the approved scope):
  - The database is still updated before the dashboard check, so a
    dashboard open during a run could briefly show results that are
    later rolled back. Codex suggested checking the dashboard
    against a staged database first.
  - The test in checks/test_workflow_order.py still assumes the
    week 01 project state.

## Test results for E6-E8 (2026-12-01)

| Check | Original code | Corrected code |
|---|---|---|
| checks/test_codex_fixes.py | 10 of 20 passed (R1a, R1b, R2a, R2b gap value, R3b, R3c, R3d fail) | 20 of 20 passed |
| checks/validate_clean_data.py | | 28 of 28 |
| checks/verify_forecast.py | | 35 rows, 0 mismatches |
| checks/verify_orders.py | 87 of 87 | 92 of 92 |
| checks/verify_database.py | | 22 of 22 |
| checks/verify_dashboard.py | | 17 of 17 |

"Original code" was reconstructed in a scratch copy from the
pre-correction source. The project's own data was not used for it.
checks/test_workflow_order.py was not rerun, because its scenarios
assume the week 01 state (see E8).

## E9 - Environment variables overrode the MySQL settings in .env

- Date: 2026-12-03
- Agent: Claude Code (found by Claude Code before committing)
- Where: scripts/mysql_config.py, load_settings()
- Error: when the database name and user name were made configurable,
  environment variables were given precedence over `.env`. Streamlit
  copies the top-level values of `.streamlit/secrets.toml` into the
  environment, and the local secrets template still held a placeholder
  port. In a process that had run the dashboard, the scripts' settings
  therefore used the placeholder port, and the connection timed out
  (MySQL error 2003).
- How it was found: the live dashboard comparison failed on its first
  run after the change. Masked diagnostics showed that the direct
  connection worked, the shared connect() timed out, and only
  MYSQL_PORT differed from `.env`. No values were printed.
- Impact: none on data. The failed attempts only tried to connect.
  Nothing was written to MySQL or SQLite, and the dashboard's own
  connection (which reads Streamlit secrets directly) was unaffected.
- Correction:
  - `.env` now wins. Environment variables only fill settings that
    `.env` leaves blank, or supply them when there is no `.env`.
  - The README example port is blank instead of a guessed default.
  - Offline tests: `.env` wins over environment variables; without
    `.env`, environment variables supply every setting.
  - Live checks rerun in the failing sequence (settings loaded after a
    dashboard run): 6 of 6, twice.
