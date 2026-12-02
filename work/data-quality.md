# Data Quality Findings

Date: 2026-11-30
Prepared by: Claude Code
Status: Findings complete. The owner approved rules C1-C7, C9,
and C10 as recommended and revised C8 (Decisions 31-36).
sales_history.csv has been cleaned; see
work/cleaning/sales_history_cleaning_report.md.

Owner revision to C8 (Decision 32): values above the fence are
flagged for owner review instead of being excluded, because high
sales could reflect genuine holiday demand. Flagged records stay
in the cleaned history but are not used for forecasting until
reviewed. The recommendation table below is kept as originally
written, for the record.

Note on fences: the profile computed fences from all four sales
files together. The cleaning script computes them from the cleaned
history (or from the file itself on the first load), so values
differ slightly. For example, the Lily fence is 20 in the profile
and 16 in the history cleaning. The same three history values
were flagged either way.

## Method

- Script: checks/profile_data.py (read-only).
- Full generated profile: work/profiles/raw_profile.md
  (regenerate with `python checks/profile_data.py`).
- All nine CSV files in data/raw/ were profiled. SHA-256
  checksums of the raw files were identical before and after
  profiling.
- Problems were detected only from the raw data, using rules
  fixed in the script before it was run.
  work/data-generation/injected_issues.csv was not read by the
  profiler.

### Detection Rules

| Check | Rule |
|---|---|
| Reporting period | Unbroken run of sale dates ending at the latest sale date |
| Missing flower-day | A date in the reporting period with no record for a flower |
| Exact duplicate | Row identical to an earlier row in the same file |
| Conflicting duplicate | Same date and flower as an earlier row in the same file, other fields differ |
| Cross-file duplicate | Same date and flower in two different files |
| Unusually large quantity | Above Q3 + 3 x IQR for that flower (Tukey extreme-outlier fence) |
| Late-arriving record | recorded_date later than date |
| Invalid value | Breaks a type, allowed value, or approved validation check in the data dictionary |

## Summary

| File | Records | Problems found |
|---|---|---|
| sales_history.csv | 920 | 21 |
| sales_week_01.csv | 35 | 0 (clean, as intended) |
| sales_week_02.csv | 35 | 5, plus 1 missing flower-day |
| sales_week_03.csv | 38 | 4 |
| inventory.csv and 3 weekly snapshots | 5, 8, 5, 5 | 0 |
| suppliers.csv | 5 | 0 |

No schema problems, invalid flower types, malformed dates,
non-integer quantities, or invalid Yes/No values were found.

## Sales Findings

### Record Counts and Date Ranges

| File | Records | Sale dates | Reporting period | Distinct flower-days |
|---|---|---|---|---|
| sales_history.csv | 920 | 2026-06-01 to 2026-11-30 | same | 915 of 915 |
| sales_week_01.csv | 35 | 2026-12-01 to 2026-12-07 | same | 35 of 35 |
| sales_week_02.csv | 35 | 2026-12-08 to 2026-12-14 | same | 34 of 35 |
| sales_week_03.csv | 38 | 2026-12-08 to 2026-12-21 | 2026-12-15 to 2026-12-21 | 35 of 35, plus 2 earlier-dated |

### Problems Found

| # | Problem | File | Line | Date | Flower | Detail |
|---|---|---|---|---|---|---|
| 1 | Missing bunches_sold | history | 95 | 2026-06-19 | Lily | blank |
| 2 | Missing bunches_sold | history | 619 | 2026-10-01 | Lily | blank |
| 3 | Missing bunches_sold | history | 735 | 2026-10-24 | Carnation | blank |
| 4 | Missing bunches_sold | history | 904 | 2026-11-27 | Lily | blank |
| 5 | Missing bunches_sold | week 02 | 34 | 2026-12-14 | Lily | blank |
| 6 | Missing stockout | history | 420 | 2026-08-23 | Rose | blank |
| 7 | Missing stockout | history | 688 | 2026-10-15 | Tulip | blank |
| 8 | Missing stockout | week 03 | 18 | 2026-12-17 | Carnation | blank |
| 9 | Exact duplicate | history | 87 | 2026-06-17 | Daisy | copy of line 86 |
| 10 | Exact duplicate | history | 340 | 2026-08-07 | Rose | copy of line 339 |
| 11 | Exact duplicate | history | 598 | 2026-09-27 | Tulip | copy of line 597 |
| 12 | Exact duplicate | week 02 | 19 | 2026-12-11 | Lily | copy of line 18 |
| 13 | Conflicting duplicate | history | 303-304 | 2026-07-31 | Rose | 19 vs 16 |
| 14 | Conflicting duplicate | history | 592-593 | 2026-09-26 | Lily | 10 vs 6 |
| 15 | Conflicting duplicate | week 03 | 8-9 | 2026-12-15 | Daisy | 8 vs 4 |
| 16 | Cross-file duplicate | week 02 and 03 | 2 and 2 | 2026-12-08 | Rose | identical (12, No) |
| 17 | Negative quantity | history | 154 | 2026-07-01 | Tulip | -4 |
| 18 | Negative quantity | history | 274 | 2026-07-25 | Tulip | -13 |
| 19 | Negative quantity | history | 888 | 2026-11-24 | Tulip | -11 |
| 20 | Negative quantity | week 02 | 16 | 2026-12-11 | Rose | -23 |
| 21 | Unusually large | history | 385 | 2026-08-16 | Rose | 90 (fence 39) |
| 22 | Unusually large | history | 584 | 2026-09-24 | Daisy | 88 (fence 25) |
| 23 | Unusually large | history | 779 | 2026-11-02 | Lily | 54 (fence 20) |
| 24 | Unusually large | week 02 | 30 | 2026-12-13 | Carnation | 45 (fence 28) |
| 25 | Late-arriving | history | 110 | 2026-06-22 | Lily | 9 days late |
| 26 | Late-arriving | history | 403 | 2026-08-19 | Carnation | 9 days late |
| 27 | Late-arriving | history | 769 | 2026-10-31 | Lily | 5 days late |
| 28 | Late-arriving | history | 882 | 2026-11-23 | Rose | 7 days late |
| 29 | Late-arriving | week 02 | 9 | 2026-12-09 | Carnation | 2 days late |
| 30 | Late-arriving | week 03 | 3 | 2026-12-08 | Tulip | 7 days late; fills the week 02 gap below |
| 31 | Missing flower-day | week 02 | - | 2026-12-08 | Tulip | no record in week 02 |

Notes:

- Every other record has a recording lag of 0 days, so
  "late" = any lag of 1 day or more separates cleanly.
- The unusual quantities are 2 to 4 times the highest value
  within the fence (Rose 31, Daisy 21, Lily 15, Carnation 22).
  None fall in a holiday window.
- The four negative values (4, 13, 11, 23) have plausible
  magnitudes, which suggests sign errors. The data cannot confirm
  this.

### Stockouts

| File | Stockouts | Rate (records with a value) |
|---|---|---|
| sales_history.csv | 33 | 3.6% |
| sales_week_01.csv | 2 | 5.7% |
| sales_week_02.csv | 1 | 2.9% |
| sales_week_03.csv | 11 | 29.7% |

By flower (all files): Rose 4.9%, Tulip 3.9%, Lily 6.8%,
Carnation 3.9%, Daisy 3.4%.

By day of week (all files): Sunday 21.4%, Wednesday 6.8%,
Saturday 4.1%, all other days 0%. Stockouts happen only at the
end of a delivery cycle.

### Sales Distributions

Descriptive only (first record per flower-day, excluding missing,
negative, and above-fence quantities). Stockout days understate
true demand.

| Flower | Mean | Median | Std dev | Min | Max |
|---|---|---|---|---|---|
| Rose | 14.5 | 14 | 5.4 | 0 | 31 |
| Tulip | 8.9 | 9 | 3.7 | 0 | 18 |
| Lily | 5.8 | 5 | 2.6 | 0 | 15 |
| Carnation | 10.5 | 10 | 4.1 | 0 | 22 |
| Daisy | 8.0 | 8 | 3.8 | 0 | 21 |

Total bunches per day across all flowers: Mon 40.9, Tue 42.8,
Wed 42.1, Thu 48.7, Fri 58.6, Sat 66.8, Sun 30.3. Friday and
Saturday are the busiest days. Sunday is lowest, partly because
of stockouts. Monthly totals are flat from June to November
(no seasonal trend). December is a partial month (21 days).

## Inventory and Supplier Findings

- No missing or invalid values. All four approved date checks
  pass. Every batch satisfies
  expiration_date = received_date + shelf_life_days.
- Batch IDs are unique within each snapshot. No batch is expired
  on its snapshot date.
- Snapshot freshness: every snapshot_date matches the latest sale
  date of its sales file (Decision 28).
- Bunches on hand (Rose / Tulip / Lily / Carnation / Daisy):

| Snapshot | Rose | Tulip | Lily | Carnation | Daisy |
|---|---|---|---|---|---|
| 2026-11-30 | 42 | 29 | 22 | 25 | 26 |
| 2026-12-07 | 34 | 30 | 19 | 32 | 18 |
| 2026-12-14 | 33 | 24 | 13 | 26 | 16 |
| 2026-12-21 | 19 | 28 | 11 | 33 | 17 |

- Only inventory_week_01.csv holds older batches: Tulip
  TUL-20261203 (10 bunches, expires 2026-12-08, 1 day left),
  Lily LIL-20261203 (4 bunches, 6 days left), and Carnation
  CAR-20261203 (8 bunches, 10 days left). All other batches were
  received on the snapshot date.
- Supplier terms are complete and valid:

| Flower | Pack size | Lead time | Cost/bunch | Shelf life | Cost/pack |
|---|---|---|---|---|---|
| Rose | 10 | 2 days | $6.50 | 7 days | $65.00 |
| Tulip | 10 | 2 days | $4.25 | 5 days | $42.50 |
| Lily | 5 | 3 days | $7.75 | 10 days | $38.75 |
| Carnation | 12 | 1 day | $3.00 | 14 days | $36.00 |
| Daisy | 8 | 1 day | $3.50 | 7 days | $28.00 |

## Recommended Cleaning Rules (awaiting owner approval)

None of these rules has been applied. Raw files will stay
unchanged. Cleaned records would go to data/clean/, and every
excluded or changed record would be written to an exceptions
file (proposed: data/clean/sales_exceptions.csv) with the reason.

| Rule | Problem | Recommendation | Alternative for owner to consider |
|---|---|---|---|
| C1 | Missing bunches_sold | Exclude the flower-day from the cleaned history and log it. Do not impute. | Impute the median of the same flower and weekday over the previous 4 weeks, flagged as imputed. |
| C2 | Missing stockout | Keep the record and its quantity. Store stockout as Unknown. Exclude it from stockout-rate calculations. Forecast treatment is set by the stockout-adjustment decision. | Treat blank as No. |
| C3 | Exact duplicate (same file) | Keep one copy and drop the others. Log the count. | None needed. |
| C4 | Conflicting duplicate (same file) | Exclude every row for that flower-day and log them for owner review. Nothing in the data shows which value is correct. | Keep the later row as a correction, or average the two. |
| C5 | Cross-file duplicate | Identical: keep the existing cleaned record and skip the new one. Conflicting: keep the existing record, log the new one for review. Records are matched on date + flower_type. | Let the newer file overwrite. |
| C6 | Late-arriving record | Late means recorded_date is after date. Accept late records as valid and flag them. Insert one if its flower-day is not already in the cleaned history; otherwise apply C3–C5. Past run outputs are not recalculated, and the record affects the next run. | Reject records later than a set number of days. |
| C7 | Negative quantity | Exclude the flower-day and log it. Do not flip the sign. | Use the absolute value, flagged as corrected (magnitudes look like sign errors). |
| C8 | Unusually large quantity | Exclude values above the flower's Q3 + 3 x IQR fence and log them. Compute the fence from the cleaned history and apply it to each new file. Values within the fence, including holiday highs, are kept. | Review each flagged value with the owner before excluding it. |
| C9 | Missing flower-day | Do not fill. Record it as a gap. If the record arrives late in a later file, C6 inserts it. | Treat the gap as 0 sales (not recommended: it would understate demand). |
| C10 | Invalid values (none found yet) | Exclude rows with an unapproved flower type, malformed date, non-integer quantity, a stockout value other than Yes/No, or recorded_date before date. | None. |

How the incremental load prevents double-counting (Decision 27):
the cleaned history has one record per date + flower_type, and
C3–C6 decide what happens when a new file contains a flower-day
that already exists. A rerun of the same weekly file adds nothing.

### Proposed Critical Stop Conditions

Stop the workflow, explain the error, and wait for instructions if:

- the sales file is unreadable, empty, or missing a required column;
- the matching inventory snapshot is missing, or its snapshot_date
  does not match the latest sale date in the sales file;
- suppliers.csv is missing a flower or has an invalid pack size,
  cost, lead time, or shelf life;
- any inventory record fails an approved validation check;
- more than 10% of the new file's records are excluded by C1–C10.

Problems handled by C1–C10 below that 10% are reported but do
not stop the workflow.

## Inconsistencies With Approved Decisions

1. **Week 03 stockouts are not occasional (Decision 29).** 11 of 37
   records (29.7%) in sales_week_03.csv are stockouts. Overall the
   rate is 4.7%, but the Christmas-season demand increase (x1.5)
   is not matched by the simulated restocking. This is a plausible
   holiday shortage and a useful test of shortage alerts, but
   week 03 sales will understate demand heavily. Options: accept
   and document it (recommended), or generate a revised dataset.
   A revised dataset would need new file names, because raw files
   are never overwritten.
2. **Synthetic assumptions note was inaccurate (agent error,
   corrected; logged as E1 in work/error-log.md).** notes/synthetic-assumptions.md said stockouts
   cluster on Sundays and holidays. Profiling shows they also
   occur on Wednesdays and never on Monday, Tuesday, Thursday, or
   Friday, and that week 03 reaches about 30%. The note was
   corrected and marked as corrected.
3. **sales_week_03.csv includes dates outside its week
   (Decision 25).** The file contains two 2026-12-08 records (one
   late-arriving, one resent). This is intended by Decisions 20,
   26, and 27 and is documented in source-index.md, but the file's
   sale-date range is 2026-12-08 to 2026-12-21, not 2026-12-15 to
   2026-12-21.
4. **Unique key violated (data dictionary).** The key
   date + flower_type is not unique in sales_history.csv,
   sales_week_02.csv, and sales_week_03.csv because of the
   intended duplicates. Cleaning must restore uniqueness.
5. **Expiration risk will be limited.** Snapshots fall on Monday
   delivery days, so only the 2026-12-07 snapshot has older
   batches. This matches the approved design but gives the
   expiration-risk part of the dashboard little to show.

No conflicts were found with Decisions 13, 16, 17, 18, 19, 23,
24, 26 (sales_week_01.csv is clean), or 28.

## Related Pending Decisions

- Stockout adjustment: stockouts are concentrated on Sundays,
  Wednesdays, and the Christmas week, so unadjusted forecasts
  would underestimate those days.
- Holiday handling: the 2026-12-15 to 2026-12-21 week falls in
  the Christmas window, which no earlier history covers.

## Profiler Verification

After the profiler ran, its findings were compared once with the
generation answer key as a check of how complete it is. All 30
injected problems were detected, and there were no false
positives. The only additional finding, the missing 2026-12-08
Tulip flower-day in week 02, is the expected counterpart of the
late-arriving record in week 03. The profiler does not read the
answer key.
