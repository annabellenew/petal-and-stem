# Small Evaluation: Six Predefined Scenarios

Menu option 1 (AGENTS.md): small evaluation, at least five predefined
test cases. Six scenarios are evaluated.

Evaluator: Claude Code. Date: 2026-12-01.

## Method

1. The expected outcome of each scenario was written first (Part A,
   below), using only the approved rules in decisions.md. No results
   were consulted at that stage.
2. Evidence was then collected from existing run logs, cleaned data,
   exceptions, regression tests, and hand verification. Checks that
   did not exist yet were run by checks/evaluate_scenarios.py on
   temporary test data in a scratch copy of the project.
3. Each expected outcome was scored Pass or Fail against that
   evidence. A scenario passes only if every one of its expected
   outcomes is met.

The real project data, outputs, database, run evidence, and
screenshots must not change during the evaluation.
The answer key (work/data-generation/injected_issues.csv) is not
used.

## Part A: Expected Outcomes (defined before scoring)

### S1. Clean weekly sales data

Input: data/raw/sales_week_01.csv, run through /refresh-orders.

- S1.1 Every row is accepted into the cleaned history, with no exceptions.
- S1.2 The workflow does not stop. It runs every step and reports SUCCESS.
- S1.3 The cleaned history grows by exactly the number of rows, and
  every date and flower pair (flower-day) stays unique.
- S1.4 The forecast, order, database, and dashboard checks all pass,
  and the dashboard shows the new run.
- S1.5 Raw files are unchanged, and the run log and screenshots are
  saved.

### S2. Missing and negative sales quantities

Inputs: missing and negative quantities in the baseline history and
week 02. A temporary week file where these errors exceed 10%.

- S2.1 A missing quantity is excluded under rule C1 and logged. It is
  never filled in or estimated.
- S2.2 A negative quantity is excluded under rule C7 and logged. Its
  sign is never flipped.
- S2.3 Both count as unresolved errors toward the 10% stop limit.
- S2.4 The affected flower-day is left as a gap (C9) and is not used
  for forecasting.
- S2.5 At or below 10% unresolved errors, the run continues.
- S2.6 Above 10%, cleaning stops (exit code 2) and writes nothing. The
  workflow reports STOPPED, explains why, and restores the previous
  state.

### S3. Duplicate records and conflicting quantities

Inputs: exact and conflicting duplicates in the history, week 02,
and week 03. In-memory test cases.

- S3.1 An exact copy within a file is removed under rule C3. This
  counts as resolved, so it does not count toward the stop limit.
- S3.2 Conflicting rows for the same flower-day within a file are all
  excluded under rule C4, pending owner review, and count toward the
  stop limit.
- S3.3 A record identical to one already in the cleaned history is
  skipped under rule C5 and not counted twice. A conflicting one is
  excluded, pending owner review.
- S3.4 When one of the conflicting rows also fails field validation,
  no row for that flower-day is accepted (error E6).
- S3.5 In a conflicting group that also contains an exact copy (for
  example 10, 11, 11), the copy is removed as resolved and does not
  count toward the stop limit. The other two rows are excluded and do
  count (Decision 61).
- S3.6 Owner review outcomes are recorded and applied, and none
  remain pending.

### S4. Late-arriving sales records

Inputs: the late 8 December tulip record in week 03, and the late
records in week 02 and the history. In-memory test cases.

- S4.1 A late record (recorded after its sale date) for a flower-day
  not yet in the history is accepted and flagged as late, with the
  number of days late.
- S4.2 A late record dated before the file's reporting period does
  not trigger the chronological-order stop.
- S4.3 A late record identical to one already in the history is
  skipped. A conflicting one is excluded, pending owner review. The
  existing record is kept.
- S4.4 Earlier run outputs are not recalculated.

### S5. Supplier pack-size rounding and expiration risk

Inputs: all 20 recommendations (4 verified runs x 5 flowers), the
signed-off hand calculation, and in-memory test cases.

- S5.1 Every order is a whole number of supplier packs. It is the
  smallest such quantity that covers the need after delivery, with no
  safety stock.
- S5.2 Cost = bunches x supplier cost per bunch. The weekly total
  equals the sum of the five flowers.
- S5.3 Delivery = order date + lead time. New stock is last usable on
  delivery date + shelf life.
- S5.4 Existing stock is used first-expiring-first (FEFO). Expected
  waste is split into existing stock, new order, and total, where
  total = existing + new order.
- S5.5 Pre-delivery shortages, shelf-life gaps, and pack excess are
  reported separately. A shelf-life gap reflects the final plan
  (error E7).
- S5.6 The hand-verified rose calculation (need 66.91, 70 bunches,
  $455.00) matches the output and the owner's sign-off.

### S6. Failed workflow validation and recovery

Inputs: real and temporary stop conditions, and simulated failures.

- S6.1 A critical stop stops the workflow and gives the reason.
  Critical stops are: a file out of chronological order (naming the
  missing week), a file overlapping processed sales, a file already
  processed, invalid reference data, or more than 10% unresolved
  errors.
- S6.2 After any stop or failure, the cleaned history, outputs,
  reports, and database are exactly as before the run.
- S6.3 A failure after the database is loaded, a raw-file change, or
  a run-log failure all restore the previous state (error E8).
- S6.4 If restoring fails, this is reported explicitly and the
  restore point is kept.
- S6.5 The lock is always released, and raw files are never changed.

## Part B: Results

Evidence files:

- work/evaluation/evaluate_scenarios_output.txt (30 of 30): output of
  checks/evaluate_scenarios.py, which ran the missing checks on
  temporary data.
- work/evaluation/test_codex_fixes_output.txt (20 of 20).
- work/evaluation/verify_orders_output.txt (92 of 92).
- work/evaluation/validate_clean_data_output.txt (28 of 28).
- Run logs in work/runs/.

| Scenario | Outcomes | Passed | Result |
|---|---|---|---|
| S1 Clean weekly sales data | 5 | 5 | **Pass** |
| S2 Missing and negative quantities | 6 | 6 | **Pass** |
| S3 Duplicates and conflicting quantities | 6 | 6 | **Pass** |
| S4 Late-arriving records | 4 | 4 | **Pass** |
| S5 Pack rounding and expiration risk | 6 | 6 | **Pass** |
| S6 Failed validation and recovery | 5 | 5 | **Pass** |
| **Total** | **32** | **32** | **6 of 6 scenarios** |

### S1. Clean weekly sales data: Pass

Test input: data/raw/sales_week_01.csv (35 rows, 2026-12-01 to
2026-12-07). The profile found no problems. Real run
2026-12-01T144202_sales_week_01.

| ID | Expected | Actual | Result | Evidence |
|---|---|---|---|---|
| S1.1 | All rows accepted, no exceptions | 35 added, 0 excluded, 0 resolved, 0 flagged | Pass | Run log, step 3. sales_exceptions.csv has no week 01 rows |
| S1.2 | No stop; SUCCESS | All 15 steps PASS, status SUCCESS | Pass | Run log, steps table |
| S1.3 | History grows by the row count; flower-days stay unique | 906 → 941 (+35); validate_clean_data 20/20 | Pass | Run log, steps 3, 3b and 4 |
| S1.4 | Forecast, order, database and dashboard checks pass; dashboard shows the new run | Forecast 0 mismatches; orders 87/87 (before E7); database 22/22; dashboard 17/17 (228 bunches, $1,129.00, 336.41, 4.17) | Pass | Run log, steps 7a to 9 |
| S1.5 | Raw files unchanged; log and screenshots saved | Raw files unchanged (9 files); run_log.md, run_summary.json, 5 .webp screenshots | Pass | Run folder |

Note: this run used the workflow as it was before the E6–E8
corrections. Recomputing it with the corrected scripts gives
byte-identical orders (E7 evidence).

### S2. Missing and negative sales quantities: Pass

Test inputs:

- Real: 5 missing quantities (history lines 95, 619, 735 and 904,
  and week 02 line 34) and 4 negative quantities (history lines 154,
  274 and 888, and week 02 line 16).
- Temporary: a 35-row week with 1 missing and 1 negative quantity
  (5.7%).
- Temporary: a 35-row week with 3 missing quantities (8.6%).
- Temporary: a week with 4 missing and 1 negative quantity (14.3%),
  run through the real workflow in a scratch copy.

| ID | Expected | Actual | Result | Evidence |
|---|---|---|---|---|
| S2.1 | Missing quantity excluded (C1), never filled in | 5 C1 exceptions; none of their flower-days is in the cleaned history | Pass | evaluate_scenarios S2.1 |
| S2.2 | Negative quantity excluded (C7), sign never flipped | 4 C7 exceptions keep -4, -13, -11, -23; none added | Pass | S2.2 |
| S2.3 | Both count toward the 10% limit | Temporary week: both excluded with counts_toward_stop = Yes, 33 of 35 added | Pass | S2.3 |
| S2.4 | Left as a gap, not used for forecasting | 9 excluded flower-days; none appears as an observation in the 4 archived forecasts | Pass | S2.4 |
| S2.5 | At or below 10%, the run continues | Real week 02: 2 unresolved of 35 (5.7%), SUCCESS. Temporary 3 of 35 (8.6%): 32 added | Pass | Week 02 run log; S2.5 |
| S2.6 | Above 10%: cleaning stops (exit 2) and writes nothing; workflow STOPPED and restored | "5 of 35 input rows (14.3%) have unresolved errors requiring exclusion (limit 10%)". Step 3 exit 2, STOPPED, scratch state unchanged, lock released | Pass | S2.6 (scratch copy) |

### S3. Duplicate records and conflicting quantities: Pass

Test inputs:

- Real: 4 exact copies (history lines 87, 340 and 598, and week 02
  line 19).
- Real: 3 conflicting pairs (Rose 2026-07-31, Lily 2026-09-26 and
  Daisy 2026-12-15).
- Real: 1 resent record (week 03 line 2).
- Temporary in-memory cases: an identical resend, a conflicting
  resend, a valid + invalid pair, and a 10, 11, 11 group.

| ID | Expected | Actual | Result | Evidence |
|---|---|---|---|---|
| S3.1 | Exact copy removed (C3), not counted | 4 removed, counts_toward_stop = No | Pass | S3.1 |
| S3.2 | All conflicting rows excluded (C4), pending review, counted | 6 rows in 3 flower-days excluded and counted; no accepted record for those days | Pass | S3.2 |
| S3.3 | Identical to history: skipped (C5). Conflicting: excluded, pending review | Week 03 line 2 skipped; temporary identical resend skipped, conflicting one pending review. 1,008 records, all flower-days unique | Pass | S3.3 |
| S3.4 | Valid + invalid conflict: neither accepted (E6) | Neither accepted (C4 + C10) | Pass | S3.4; test_codex_fixes R1a–R1d |
| S3.5 | 10, 11, 11: copy resolved and not counted; other two excluded and counted (Decision 61) | Second 11 removed (C3, not counted); 10 and 11 excluded (C4); 2 of 37 rows counted | Pass | S3.5 |
| S3.6 | Review outcomes recorded and applied; none pending | R001–R010 recorded; apply_reviews 10 confirmed, 0 pending | Pass | S3.6; apply_reviews output |

### S4. Late-arriving sales records: Pass

Test inputs:

- Real: the late 2026-12-08 Tulip record in week 03 line 3, recorded
  2026-12-15.
- Real: the 5 other late records in the history and week 02.
- Temporary: a record 3 days late, and late identical and late
  conflicting copies of 2026-12-08 Tulip.

| ID | Expected | Actual | Result | Evidence |
|---|---|---|---|---|
| S4.1 | Late record for a new flower-day accepted and flagged with days late | 6 late records flagged (days_late 2–9). Tulip 2026-12-08 accepted from week 03, 7 days late. Temporary record: days_late 3 | Pass | S4.1 (both) |
| S4.2 | Records dated before the reporting period do not trigger the order stop | Week 03: 2 such records, "Chronological order OK", SUCCESS | Pass | S4.2; week 03 run log, step 1 |
| S4.3 | Identical late copy skipped; conflicting one excluded pending review; existing record kept | As expected | Pass | S4.3 |
| S4.4 | Earlier outputs not recalculated | The week 02 archived forecast still lists "2026-12-08 (no cleaned record)" for Tulip; run folders unchanged | Pass | S4.4 |

### S5. Supplier pack-size rounding and expiration risk: Pass

Test inputs: 20 recommendations (4 verified runs x 5 flowers), the
current verify_orders run, the Codex shelf-life cases, and the
owner-signed rose calculation.

| ID | Expected | Actual | Result | Evidence |
|---|---|---|---|---|
| S5.1 | Whole packs; smallest multiple covering the need; no safety stock | 20 of 20 | Pass | S5.1; verify_orders 92/92 |
| S5.2 | Cost = bunches x cost; total = sum | 20 of 20. Totals $1,036.00, $1,129.00, $1,313.00 and $1,467.25 | Pass | S5.2 |
| S5.3 | Delivery = order + lead time; last usable = delivery + shelf life | 20 of 20 | Pass | S5.3 |
| S5.4 | FEFO; waste split existing / new order / total | 20 of 20 splits add up. FEFO recomputed independently by verify_orders. Week 03 Tulip: 0.59 new-order waste on 12-28 (also reproduced by Codex) | Pass | S5.4; verify_orders; codex-review.md |
| S5.5 | Pre-delivery shortage, shelf-life gap and pack excess reported separately; gap reflects the final plan (E7) | Separate fields and flags. Codex case: gap 0.00 (was 5.00). Real gap still reported: 5.00. Gap equals the final plan and daily rows for all 5 flowers | Pass | test_codex_fixes R2a–R2b; verify_orders shelf-life checks |
| S5.6 | Hand calculation (66.91, 70, $455.00) matches the output and the sign-off | Matches; 3 sign-off rows by AN, 2026-12-01 | Pass | S5.6; work/purchasing/hand-verification.md |

### S6. Failed workflow validation and recovery: Pass

Test inputs:

- Temporary week files run through the real workflow in a scratch
  copy:
  - out of order (2026-12-29 to 2027-01-04);
  - overlapping (2026-12-18 to 2026-12-24);
  - sales_week_03.csv a second time;
  - a valid week with an inventory batch that expires before it was
    received.
- Simulated failures (test_codex_fixes R3a–R3e).
- The earlier failure tests A–C (context log, Entry 10).
- The real stopped run 2026-12-01T144250_sales_week_01.

| ID | Expected | Actual | Result | Evidence |
|---|---|---|---|---|
| S6.1 | Critical stops stop with a reason, and name the missing week | Out of order: "Missing week: 2026-12-22 to 2026-12-28 (7 days)". Overlap: "already runs through 2026-12-21. The next weekly file must start on 2026-12-22". Repeat: "already processed". Invalid inventory: "reference data is invalid: ... expiration_date is earlier than received_date". 10% stop: see S2.6. All exit 2 | Pass | S6.1 (4 checks); real run 144250 |
| S6.2 | State exactly as before | Scratch state identical (SHA-256) after every stop. The invalid-inventory stop happened at step 3, after the restore point was saved | Pass | S6.1, S6.2 |
| S6.3 | Failure after the database load, a raw-file change, or a run-log failure all restore state (E8) | R3a, R3b and R3c pass. Earlier real failure at step 9 after the database load (test C) restored the database and outputs | Pass | test_codex_fixes; context log Entry 10 |
| S6.4 | A restore failure is reported and the restore point kept | R3d: "RESTORE FAILED", restore point kept, exit 1 | Pass | test_codex_fixes R3d |
| S6.5 | Lock always released; raw files never changed | Lock absent after every case; raw files unchanged in every run log and in the real project (SHA-256) | Pass | All S6 checks; "real project unchanged" |

## Overall Score

**6 of 6 scenarios passed (32 of 32 expected outcomes).** Supporting
checks: evaluate_scenarios 30/30, test_codex_fixes 20/20,
verify_orders 92/92 and validate_clean_data 28/28. The real project's
111 data, output and run-evidence files (including the 15 .webp
screenshots) were unchanged during the evaluation.

## Limitations of This Evaluation

- The data is synthetic (seed 42), and the evaluator is the agent
  that built the system. Codex's independent review (work/codex-review.md)
  partly offsets this, but Codex has not yet re-reviewed the E6–E8
  corrections.
- S1 and the real weekly runs used the workflow before the E6–E8
  corrections. Their outputs reproduce byte-identically with the
  corrected scripts, but no new real weekly run exists, because all
  three weekly files are processed.
- The S6.3 and S6.4 recovery tests use a stub in place of the real
  steps. The earlier real-step failure tests (A–C) ran before E8.
  The new scratch-copy stops all exercise the real workflow, but none
  of them fails after the database load.
- Not exercised: missing required columns, a file with no usable
  records, and a missing supplier file (stop conditions with code
  paths but no test), and a mid-load database failure under the
  corrected workflow.
- Holiday demand: the forecast cannot anticipate Christmas, and
  stockout days are excluded, so the 22–28 December forecast is
  likely too low. No scenario measures forecast accuracy against
  actual sales.
- Dashboard: AppTest checks (17/17) and screenshots exist. Chrome
  DevTools MCP mobile and console testing and outside-user feedback
  have not been done.
