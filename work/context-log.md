# Context Management Log

Project owner: Annabelle New

## Entry 1 - November 30, 2026

### Context Management Technique
Moving project instructions from conversation into persistent files.

### Action
Created README.md, AGENTS.md, CLAUDE.md, decisions.md,
source-index.md, and notes/data-dictionary.md.

### Reason
Important project instructions and business decisions need
to remain consistent across AI agents and sessions.

### Evidence
The shared rules are stored in AGENTS.md and referenced
by CLAUDE.md. Business decisions and data definitions
are maintained in separate repository files.

### Expected Benefit
A new agent can understand the project without relying
on previous conversations.

## Entry 2 - November 30, 2026

### Context Management Technique
Recording owner clarifications in persistent project files
instead of leaving them only in the agent conversation.

### Action
Claude Code reviewed the project files and identified
conflicting instructions and unresolved decisions. The
project owner approved ten clarifications. They were recorded
as Decisions 13 through 22 in decisions.md, and the following
files were updated to match: notes/data-dictionary.md,
source-index.md, AGENTS.md, CLAUDE.md, and README.md.
Decisions 3 and 11 were kept unchanged with status notes
pointing to the clarifications.

### Reason
The earlier instructions conflicted on the workflow input
(one file vs. three), inventory history vs. snapshot, the
fixed seed vs. different raw files per run, and whether the
local dashboard refreshes when cloud updates are declined.

### Evidence
decisions.md "Data and Workflow Clarifications" section;
updated schemas in notes/data-dictionary.md; the
/refresh-orders <sales-file> definition in AGENTS.md and
CLAUDE.md. No data was generated during this step.

### Expected Benefit
Future sessions and Codex can build and review the data
generator from the files alone, without this conversation.

## Entry 3 - November 30, 2026

### Context Management Technique
Recording generation details and synthetic assumptions in
project files so the data can be understood and reproduced
without this conversation.

### Action
The owner approved Decisions 23 through 29. Claude Code created
scripts/generate_data.py, generated the raw data, and created
notes/synthetic-assumptions.md. It updated decisions.md,
source-index.md, notes/data-dictionary.md, AGENTS.md, CLAUDE.md,
and README.md.

### Reason
Later sessions and Codex need the file list, record counts,
injected problems, and checksums to verify the data and build
evaluation tests.

### Evidence
- source-index.md lists every generated file with record counts,
  date ranges, injected problem counts, and SHA-256 checksums.
- A trial run, the data/raw run, and a separate reproducibility
  run into a scratch folder produced byte-identical files.
- A second run into data/raw refused to overwrite existing files.
- No cleaning or forecasting was performed.

### Expected Benefit
The generated data can be checked against recorded checksums,
and evaluation tests can use the injected-problem answer key.

## Entry 4 - November 30, 2026

### Context Management Technique
Saving profiling results and recommendations to project files
instead of keeping them only in the conversation.

### Action
The owner approved the generator design choices (Decision 30).
Claude Code created checks/profile_data.py, profiled all nine raw
files, and saved the generated profile to
work/profiles/raw_profile.md. Findings, recommended cleaning rules,
and inconsistencies were written to work/data-quality.md.

### Errors and Corrections
- Before the first run, Claude Code found that its first
  reporting-period rule (earliest to latest recorded_date) would
  have treated week 03's resent 2026-12-08 record as the start of
  the period and falsely flagged six days as missing. The rule was
  changed to the unbroken run of sale dates ending at the latest
  sale date.
- Profiling showed that notes/synthetic-assumptions.md wrongly
  described stockouts as clustering on Sundays and holidays.
  The note was corrected and marked as corrected.

### Evidence
- Raw-file checksums were identical before and after profiling.
- The profiler does not read injected_issues.csv. A later
  one-time comparison found that it detected 30 of 30 injected
  problems with no false positives.
- No cleaning or forecasting was performed.

### Expected Benefit
Cleaning-rule decisions can be made from work/data-quality.md
in a later session without re-running the analysis.

## Entry 5 - November 30, 2026

### Context Management Technique
Recording approved rules, the owner's override, and agent errors
in dedicated project files.

### Action
The owner approved Decisions 31-36, including an override of
Claude Code's recommendation for rule C8. Claude Code created
scripts/clean_data.py, checks/validate_clean_data.py, and
work/error-log.md. It cleaned sales_history.csv into data/clean/
and wrote work/cleaning/sales_history_cleaning_report.md. It
updated decisions.md, notes/data-dictionary.md, AGENTS.md,
CLAUDE.md, README.md, and work/data-quality.md.

### Reason
Rules, overrides, and errors must survive beyond this session so
Codex and later sessions apply the same rules and can see what
went wrong before.

### Evidence
- The stockout-pattern correction (E1) and the reporting-period
  fix (E2) are preserved in work/error-log.md. The corrected note
  in notes/synthetic-assumptions.md is marked as corrected.
- Cleaning: 920 input rows, 906 cleaned records, 14 exceptions,
  3 flagged for review. checks/validate_clean_data.py passed 15 of
  15 checks.
- All nine raw files still match the SHA-256 checksums recorded in
  source-index.md.
- Stop conditions were tested in a scratch folder (rerun of the
  same file, wrong inventory snapshot, missing column, 11.4%
  unresolved rows). Each stopped the script without writing files.
- After cleaning, a comparison with the answer key showed that all
  21 injected history problems were handled by the intended rule.
- No forecasting was performed. Nothing was committed.

### Expected Benefit
The weekly workflow can reuse the same script and rules, and
reviewers can trace every raw row to a cleaned record or an
exception.

## Entry 6 - November 30, 2026

### Context Management Technique
Storing review outcomes and the forecast method in project files,
with a calculation trail that can be checked by hand.

### Action
The owner approved Decisions 37-43. Claude Code created
data/reviews/review_decisions.csv, scripts/apply_reviews.py,
scripts/forecast_demand.py, checks/verify_forecast.py, and
work/forecasting/hand-verification.md. It applied the review
outcomes, produced output/demand_forecast.csv and
work/forecasting/forecast_report.md, and updated the cleaning
script and validator to accept reviewed statuses.

### Reason
Later sessions, Codex, and the owner need to trace every forecast
value back to the raw records without this conversation.

### Evidence
- apply_reviews.py: 3 outliers updated, 4 conflicting rows
  confirmed excluded, 0 pending. A second run changed nothing.
- checks/validate_clean_data.py: 16 of 16 checks passed.
- checks/verify_forecast.py recomputed all 35 forecasts with
  separate code: 0 mismatches.
- Two calculations prepared for owner hand verification. Not yet
  signed off.
- No database or dashboard work. Nothing was committed.

### Expected Benefit
The forecast can be reproduced and checked against the raw data.

## Entry 7 - November 30, 2026

### Context Management Technique
Storing purchasing rules, calculation assumptions, and a worked
example in project files.

### Action
The owner approved Decisions 44-48. Claude Code recorded its own
calculation details as Decision 49 (awaiting confirmation).
It created scripts/recommend_orders.py, checks/verify_orders.py,
and work/purchasing/hand-verification.md, and produced
output/order_recommendations.csv, output/order_plan_daily.csv, and
work/purchasing/order_report.md. It fixed the forecast report
totals (error E3).

### Evidence
- checks/verify_orders.py: 72 of 72 checks passed, using separate
  integer-hundredths code.
- checks/verify_forecast.py still passes. output/demand_forecast.csv
  was byte-identical before and after the E3 fix.
- Raw files were not modified. No database or dashboard work.
  Nothing was committed.

### Expected Benefit
The owner and Codex can trace every order quantity to the forecast,
the inventory batches, and the supplier terms.

## Entry 8 - November 30, 2026

### Context Management Technique
Recording purchasing clarifications, the database design, and two
agent errors in project files.

### Action
The owner approved Decisions 50-52, and Claude Code recorded the
database design as Decision 53. recommend_orders.py now splits
expected waste into existing, new order, and total, and flags the
between-cycle limitation. verify_orders.py checks both. Claude Code
created scripts/update_database.py and checks/verify_database.py,
loaded data/petal_and_stem.db, and logged errors E4 and E5.

### Evidence
- checks/verify_orders.py: 87 of 87 checks passed.
- Database: 906 / 5 / 5 / 35 / 5 / 70 / 1 rows in sales_clean,
  inventory_batches, suppliers, demand_forecasts,
  order_recommendations, order_plan_daily, workflow_runs.
- checks/verify_database.py: 22 of 22 checks passed after fixing
  E5. A second update produced the same row counts.
- Failure tests on a scratch copy: a tampered forecast stopped the
  update with the database byte-identical; a mid-load insert failure
  rolled back the first table's replacement.
- No dashboard, MySQL, commit, or push.

### Expected Benefit
The dashboard can read verified results from one local database.

## Entry 9 - November 30, 2026

### Context Management Technique
Recording dashboard setup and verification steps in README.md and
project files so a later session can start and check the dashboard
without this conversation.

### Action
Claude Code created app.py (Streamlit dashboard), requirements.txt
(streamlit 1.67.0, pandas 3.1.2, altair 6.3.0),
.streamlit/config.toml (light floral theme, usage statistics off),
and checks/verify_dashboard.py. It created the .venv virtual
environment (git-ignored), installed the packages, added start
instructions to README.md, and added the dashboard check to
CLAUDE.md workflow step 7.

Design choices:
- The flower filter applies to every figure, table, and chart, and
  the totals state which flowers they cover.
- The chart uses the validated reference categorical palette, slots
  1-5 in fixed order (Rose, Tulip, Lily, Carnation, Daisy), so
  colors do not change when the filter changes. The palette
  validator could not be run because Node.js is not installed, so
  the documented pre-validated order was used unchanged. A table
  view of the chart is provided.

### Evidence
- checks/verify_dashboard.py (Streamlit AppTest): 17 of 17 checks
  passed. Metrics shown: 210 bunches, $1,036.00, 336.33 bunches,
  5.83 bunches waste, all equal to database values. Purchase and
  waste tables match the database. 3 between-delivery alerts. Tulip
  filter matches. A newer verified run in a temporary database copy
  was shown and a failed run was ignored.
- Local launch: http://localhost:8501 returned health "ok" and HTTP
  200, with no errors in the server log.
- Not yet done: visual and mobile inspection in a browser. Chrome
  DevTools MCP is not installed yet (Decision 10).
- No MySQL, deployment, MCP installation, commit, or push.

### Expected Benefit
Later sessions can start, check, and refresh the dashboard from the
README alone.

## Entry 10 - December 1, 2026

### Context Management Technique
Putting the whole weekly workflow into one script and one command
file, with a self-contained run log, so later sessions can run and
audit it without this conversation.

### Action
The owner approved the dashboard design (Decision 54). Claude Code
created scripts/refresh_orders.py and .claude/commands/refresh-orders.md
(Decision 55). It made the dashboard check's freshness test use
dates relative to the latest run, and saved the first results as a
baseline in work/runs/2026-11-30_baseline_sales_history/. The
hand-verification records now point to that baseline. It updated
README.md, AGENTS.md, CLAUDE.md, decisions.md, and .gitignore.

### Evidence
- Failure tests on a scratch copy of the project, each leaving the
  project fingerprint identical to before:
  A. wrong inventory snapshot date, stopped at step 1;
  B. a forced verification failure after outputs were written,
     stopped at 7b and restored;
  C. a missing virtual environment, stopped at step 9 after the
     database update, and restored the database and outputs (each
     restore confirmed).
- Real run 2026-12-01T144202_sales_week_01: SUCCESS. Every step
  passed: preflight 16/16 and 22/22; profile found no problems;
  35 records added (906 -> 941), 0 excluded, 0 flagged;
  validate_clean_data 20/20; forecast 0 mismatches and 0 fallbacks;
  verify_orders 87/87; verify_database 22/22; verify_dashboard
  17/17.
- Dashboard figures for 2026-12-08 to 2026-12-14: 228 bunches,
  $1,129.00, 336.41 bunches demand, 4.17 bunches expected waste
  (0 existing + 4.17 new tulip order).
- A rerun of sales_week_01.csv was refused at step 1
  (2026-12-01T144250_sales_week_01, STOPPED, nothing changed).
- Raw files match the checksums in source-index.md. No MySQL,
  deployment, commit, or push.

### Expected Benefit
Each weekly refresh is one command with a complete, comparable
record in work/runs/.

## Entry 11 - December 1, 2026

### Context Management Technique
Recording the owner's change to the workflow as a decision and
keeping a reusable test of it in the repository.

### Action
The owner approved Decision 55 with a change (Decision 56): files
processed out of chronological order now stop the workflow, with the
missing week named. scripts/refresh_orders.py has a
check_chronological_order() step, and PETAL_VENV_PYTHON lets
scratch-copy tests reuse the project's .venv. Claude Code created
checks/test_workflow_order.py and updated README.md, AGENTS.md,
CLAUDE.md, the command file, and decisions.md.

### Evidence
- checks/test_workflow_order.py on a temporary copy: 12 of 12 checks
  passed.
  T1: week 03 before week 02 stopped, naming 2026-12-08 to 2026-12-14
  and sales_week_02.csv (not yet processed).
  T2: an overlapping file stopped.
  T3: week 01 again was refused.
  T1-T3 left the copy unchanged.
  T4: week 02 in order succeeded.
  T5: week 03 succeeded, with the late 2026-12-08 Tulip record
  accepted.
- The real project's files and run folders were unchanged. The
  workflow has not yet been run for real on weeks 02 and 03; the
  T4/T5 figures were produced only in the scratch copy.
- The first test run left its temporary folder behind (read-only git
  files on Windows). The cleanup was fixed and the leftover folder
  removed; the second run cleaned up correctly.
- No dashboard screenshots exist yet, so none needed preserving. No
  raw data changes, MySQL, commit, or push.

### Expected Benefit
Weekly refreshes cannot silently skip a week, and the rule can be
re-tested at any time.

## Entry 12 - December 1, 2026

### Context Management Technique
Recording an owner review outcome in the review file and decision
log, then reapplying it with the existing scripts.

### Action
The owner reviewed the flagged 2026-12-13 carnation sale (45
bunches) from the week 02 run (2026-12-01T165130_sales_week_02):
retain it but exclude it from forecasting (Decision 57, review
R008). Claude Code ran scripts/apply_reviews.py, recomputed the
forecast and orders into a scratch folder for comparison, and
reloaded the database with scripts/update_database.py so it matches
the updated cleaned history.

### Evidence
- apply_reviews.py: R008 updated from "Pending owner review" to
  "Reviewed: retained, excluded from forecasting"; 7 confirmed; 0
  pending.
- validate_clean_data 24/24. The recomputed forecast, orders, and
  daily plan were byte-identical to the stored outputs, because the
  record was already excluded while pending. verify_forecast had 0
  mismatches and verify_orders passed 87/87.
- Before the reload, verify_database correctly failed 2 of 22
  checks (the database still showed the old review status). After
  the reload: 22/22. The run-2026-12-14 row was replaced, with the
  same counts and a new loaded_at time.
- verify_dashboard 17/17. Figures unchanged: 268 bunches,
  $1,313.00, 348.91 demand, 8.17 waste.
- All 68 files in work/runs/ are unchanged. The week 02 run log
  still shows the review as pending, which was correct when it ran.
  Raw files unchanged. No screenshots exist yet. No MySQL, commit,
  or push.

## Entry 13 - December 1, 2026

### Context Management Technique
Automatic conversation compaction, followed by recording an owner
review outcome in project files so it does not depend on chat
history.

### Action
The conversation ran out of context after the week 03 run
(2026-12-01T171639_sales_week_03) and was compacted into a summary.
Claude Code resumed from the summary plus the run log and project
files. The owner then reviewed the conflicting 2026-12-15 daisy
records (sales_week_03.csv lines 8 and 9: 8 vs 4 bunches) and kept
both excluded (Decision 58, reviews R009 and R010). Claude Code
added the reviews, ran scripts/apply_reviews.py, and reran every
verification check.

### Evidence
- apply_reviews.py: 0 updated, 10 confirmed (R009 and R010 "already
  consistent", since both rows were already excluded pending
  review). Still pending: 0 flagged outliers, 0 conflicting records.
- The cleaned history, exceptions, outputs, and database were
  byte-identical before and after (SHA-256), so no database reload
  was needed.
- validate_clean_data 28/28; verify_forecast 0 mismatches;
  verify_orders 87/87 ($1,467.25); verify_database 22/22;
  verify_dashboard 17/17 (291 bunches, $1,467.25, 375.66 demand,
  0.59 waste).
- All 94 files in work/runs/ unchanged (SHA-256), including 15 .webp
  screenshots: baseline 4, week 01 5, week 02 3, week 03 3. The
  stopped week 01 attempt (2026-12-01T144250) has none, as expected.
  The week 03 run log still shows the review as pending, which was
  correct when it ran.
- Raw files unchanged. No MySQL, commit, or push.

### Expected Benefit
Review outcomes and run state survive context compaction because
they live in project files, not the conversation.

## Entry 14 - December 1, 2026

### Context Management Technique
Recording the owner's hand-verification sign-off in project files,
so the evidence does not depend on the conversation.

### Action
The project owner independently recalculated two forecast
calculations and the baseline rose purchasing calculation by hand
and reported that the results match. Claude Code recorded the
sign-off (initials AN, 2026-12-01) in
work/forecasting/hand-verification.md and
work/purchasing/hand-verification.md. Only the sign-off tables
and a note were changed. The calculations themselves were not.

### Evidence
- Forecast: Tulip 2026-12-01 = 5.67 bunches and Lily 2026-12-06 =
  3.00 bunches, both matching.
- Rose order (baseline, data through 2026-11-30): need 66.91,
  7 packs = 70 bunches, cost $455.00, all matching.
- This meets the requirement to verify at least two calculations by
  hand with the owner (AGENTS.md, CLAUDE.md, Decision 22). Three were
  verified.
- Raw files, cleaned data, outputs, the database, and all files in
  work/runs/ were unchanged (SHA-256 before and after). No commit
  or push.

### Expected Benefit
Owner verification is traceable for the Codex review and the final
project evidence.

## Entry 15 - December 1, 2026

### Context Management Technique
Independent review by a second agent (Codex), with the findings
passed between agents through a project file rather than through
conversation history.

### Action
Codex reviewed the project independently and saved its report in
work/codex-review.md. It reproduced the week 03 figures and three
hand calculations and reported 8 findings. The owner approved
correcting 3 of them (Decision 59). Claude Code read the report,
implemented targeted corrections in scripts/clean_data.py,
scripts/recommend_orders.py, and scripts/refresh_orders.py, and
added the regression checks in checks/test_codex_fixes.py and 5
checks in checks/verify_orders.py. It recorded errors E6-E8 and
Decisions 59 and 60. The remaining findings and the C3/C4 question
are listed under Pending Decisions.

### Evidence
- checks/test_codex_fixes.py: 20 of 20 pass on the corrected code
  and 10 of 20 on a reconstruction of the original code, so each
  check detects its original problem.
- validate_clean_data 28/28; verify_forecast 0 mismatches;
  verify_orders 92/92; verify_database 22/22; verify_dashboard 17/17.
  apply_reviews: 0 pending.
- Recomputing the orders for all four archived runs with the
  corrected script gave byte-identical files. The dashboard figures
  are unchanged: 291 bunches, $1,467.25, 375.66 demand, 0.59 waste.
- Raw files, cleaned data, outputs, and the database are unchanged
  (SHA-256). All 94 files in work/runs/, including the 15 .webp
  screenshots, are unchanged.
- A first version of the new test left two empty scratch folders,
  because the copied raw files were read-only. The cleanup was fixed
  and the folders removed.
- No MySQL, commit, or push.

### Expected Benefit
Review findings, owner approvals, and corrections stay traceable in
files that either agent can read in a fresh session.

## Entry 16 - December 1, 2026

### Context Management Technique
Reusing saved evidence (run logs, regression test outputs, archived
results) instead of repeating work, and fixing expected outcomes in
a file before scoring.

### Action
The owner kept the existing C3/C4 rule for exact copies inside
conflicting records (Decision 61). Claude Code confirmed that none
of the remaining Codex findings affects the current results. It
then completed the small evaluation (Decision 62):

1. It wrote the expected outcomes for six scenarios to
   work/evaluation-report.md (Part A) before collecting any results.
2. It scored the scenarios against existing evidence, plus
   checks/evaluate_scenarios.py for the checks that were missing.
   That script uses in-memory cases and temporary week files run
   through the real workflow in a scratch copy.
3. It saved the outputs in work/evaluation/.

### Evidence
- Result: 6 of 6 scenarios passed (32 of 32 expected outcomes).
  - evaluate_scenarios 30/30
  - test_codex_fixes 20/20
  - verify_orders 92/92
  - validate_clean_data 28/28
- Remaining Codex findings, checked against current data:
  - 35 forecast rows with 35 unique keys and 0 fallbacks;
  - expired_at_snapshot is 0.00 in all 5 order files;
  - the database history of all 4 runs matches the archived outputs
    (440 rows, 0 mismatches; output hashes match the stored
    checksums).
- The first scoring pass had 1 failure (S2.6). The cause was the
  test, not the workflow: the 10% message is in the step 3 log, not
  the one-line reason. The check now reads the step log. The same
  change made the invalid-inventory case confirm its specific cause.
- The real project's 111 files in data/, output/ and work/runs/
  (including the 15 .webp screenshots) were unchanged (SHA-256). The
  scratch copies were removed. No MySQL, commit, or push.

### Expected Benefit
The evaluation can be rerun and audited from project files alone,
and expected outcomes cannot drift to fit the results.

## Entry 17 - December 1, 2026

### Context Management Technique
Dashboard testing with Chrome DevTools MCP (browser automation by a
separate tool). Findings and screenshots were saved to project files,
not left in the conversation.

### Action
- Chrome DevTools MCP was installed at local project scope. It was
  first saved under the wrong project path: the drive letter differed
  only in case (C: vs c:). That was diagnosed and corrected, and the
  server then appeared in the VS Code extension.
- Claude Code tested http://localhost:8501 at desktop width (1366 px)
  and in mobile emulation (390 px). It checked:
  - the page load and the four metrics against run-2026-12-21;
  - the section order, labels and data dates;
  - the flower filter, including the empty selection;
  - the daily forecast table against output/demand_forecast.csv;
  - the console and network requests;
  - load timing, with a performance trace and repeat reloads.
- No dashboard, data or database changes were made.

### Evidence
- work/mcp-testing/test-report.md and 11 .webp screenshots
  (desktop-1 to desktop-6, mobile-390-1 to mobile-390-5).
- Results:
  - Metrics matched: 291 bunches, $1,467.25, 375.66, 0.59. Filter
    totals were correct for 5, 4, 3, 2 and 1 flowers.
  - All 35 forecast-table values matched the forecast file.
  - Console: 0 messages. 136 requests, all to localhost:8501, none
    failed.
  - LCP 1.30 s and CLS 0.13. Metrics visible after 2.3-2.8 s on
    repeat loads and 4.6 s on the first load.
- Main issue: at 390 px the order quantity, cost and delivery columns
  of the purchase table are off-screen, and the Flower column scrolls
  away when the table is swiped sideways.
- Three improvements were recommended (phone-friendly order list,
  holiday warning, wording and developer-control polish). They await
  owner approval.
- An early "full page" screenshot captured only the viewport, because
  Streamlit scrolls inside its own container. It was deleted and
  replaced by section screenshots.
- Raw data, cleaned data, outputs, the database and all files in
  work/runs/ were unchanged. No other websites were opened. No commit
  or push.

### Expected Benefit
Usability evidence is reproducible and stays available to Codex and
a fresh session, and the owner can decide on changes from the saved
report.

## Entry 18 - December 1, 2026

### Context Management Technique
Before-and-after evidence kept in separate folders, and a backup of
the original dashboard files used to prove that the new checks detect
the old problems.

### Action
- The owner approved the three dashboard recommendations and a
  chart-legend fix (Decision 63). Claude Code changed presentation
  only: app.py and .streamlit/config.toml (toolbarMode "viewer").
- It extended checks/verify_dashboard.py from 17 to 28 checks.
- To apply the config change, it stopped both Streamlit processes on
  port 8501 and started one again. One was its own earlier background
  server; the other appeared to have been started separately.
- It retested with Chrome DevTools MCP at 1366 px and at 390 px
  (mobile emulation), saved the new screenshots to
  work/mcp-testing/after/, and appended the before-and-after results
  to work/mcp-testing/test-report.md.

### Evidence
- verify_dashboard 28/28 on the new app. On the original app (backup
  in a scratch copy) 18/28: the 10 failures were all new checks.
- Calculations and data unchanged:
  - validate_clean_data 28/28
  - verify_forecast 0 mismatches
  - verify_orders 92/92
  - verify_database 22/22
  - SHA-256 of raw files, cleaned data, outputs, the database and
    work/runs/ unchanged
  - The 11 original screenshots in work/mcp-testing/ are unchanged.
- MCP results:
  - Metrics match. Rose + Lily filter: 135 bunches, $921.25, 158.91,
    0.00, with a 6 sell-out-day note.
  - Mobile has no sideways page scroll, the Flower column stays
    pinned, the legend fits, and no metric labels are cut off.
  - The console was clean on every current page.
- Problems found and fixed during the retest, before the final
  screenshots:
  - Streamlit's list styling indented the cards and removed their
    padding.
  - Metric labels were cut off on mobile, because the first CSS
    selector missed Streamlit's label element.
  - The first desktop and mobile top screenshots were retaken after
    these fixes.
- Layout shift worsened from 0.13 to 0.22. This is recorded in the
  report as a remaining issue.
- No MySQL, commit, or push.

### Expected Benefit
The owner can compare before and after directly, and the extended
checks protect the improvements in future workflow runs.

## Entry 19 - December 1, 2026

### Context Management Technique
Recording outside-user feedback and owner decisions in a dedicated
project file (work/user-testing.md), so the review survives beyond the
conversation.

### Action
- The owner reported an outside user review with three points:
  - the holiday warning was helpful;
  - the low waste figure was confusing;
  - the full "About these numbers" section seemed unnecessary.
- The owner approved: keep the warning, explain the low waste, and
  make the details collapsible while keeping the key limits visible
  (Decision 64).
- Claude Code took before screenshots with Chrome DevTools MCP and
  changed app.py (presentation only).
- It extended checks/verify_dashboard.py from 28 to 31 checks,
  retested at 1366 px and 390 px, and saved the after screenshots.

### Evidence
- work/user-testing.md records:
  - the feedback exactly as relayed by the owner;
  - the owner's decisions and the resulting text;
  - the hand check of the explanation's figures (108 bunches, 29%,
    23.34 pack extra, 0.59 waste);
  - the before-and-after results.
- verify_dashboard 31/31 on the new app; 29/31 on the previous app
  (the two new feature checks fail, as expected).
- Calculations and data unchanged:
  - validate_clean_data 28/28
  - verify_forecast 0 mismatches
  - verify_orders 92/92
  - verify_database 22/22
  - SHA-256 of raw files, cleaned data, outputs, the database and
    work/runs/ unchanged
  - All 21 earlier MCP screenshots unchanged.
- On a phone, the About section went from 887 px to 488 px. The
  console was clean.
- No MySQL, commit, or push.

### Expected Benefit
The AGENTS.md requirement for outside feedback is documented with
the actual feedback, the decisions and the measured results.

## Entry 20 - December 1, 2026

### Context Management Technique
Final handoff note (work/handoff.md) saved before submission, so a
fresh session or another agent can resume from project files alone.

### Action
- Claude Code carried out the approved final cleanup (Decision 65):
  - GitHub Actions workflow and .gitattributes;
  - redaction of personal paths from 43 evidence files;
  - README, CLAUDE.md and AGENTS.md corrections;
  - this handoff note.
- It then reran every applicable check.

### Evidence
- Readiness review before the cleanup:
  - a fresh copy of the 190 proposed files installed the pinned
    packages, rebuilt the database, passed all checks, and served the
    dashboard (port 8502, then stopped);
  - the nine raw files are byte-identical to a seed-42 regeneration.
- CI steps run in a fresh git clone on Windows: all passed.
  - In the clone, the CSV files stayed byte-identical with
    core.autocrlf=true, because of .gitattributes.
  - The clone had no modified tracked files after the checks.
  - The first local attempt at the dashboard step failed only because
    the test used the system Python without Streamlit. Rerun with the
    fresh environment: 31/31.
- After the cleanup:
  - raw data 9/9 identical;
  - validate_clean_data 28/28;
  - verify_forecast 0 mismatches;
  - verify_orders 92/92;
  - verify_database 22/22;
  - verify_dashboard 31/31;
  - test_codex_fixes 20/20;
  - evaluate_scenarios 30/30.
- Redaction check: only the 43 redacted files changed. Data, outputs,
  the database, CSV results and screenshots are unchanged (SHA-256).
- No /context measurements were taken during the project; none are
  claimed.
- No commit, push, publication, or MySQL connection.

### Expected Benefit
The submission can be verified automatically on every push, and the
project state is recoverable without the conversation.

## Entry 21 - December 1, 2026

### Context Management Technique
Second-agent review handed over through a project file
(work/codex-final-review.md), followed by the final commit, so the
complete project state is kept in version control.

### Action
- Claude Code read Codex's final re-review and, with owner approval:
  - updated the CI action versions (Node 24);
  - labelled the 32/32 outcome score and the 30/30 script assertions
    in the README and handoff;
  - recorded the re-review (Decision 66).
- It then ran the final verification and privacy checks, staged the
  approved files, and committed them to a submission branch without
  pushing.

### Evidence
- Branch, file count and final check results are in work/handoff.md
  ("Final Commit"). A commit cannot contain its own ID; it is reported
  to the owner and shown by `git log`.
- No push, publication, or MySQL connection.

### Expected Benefit
The reviewed project is preserved in one commit, ready for the
owner's push approval and the first hosted CI run.

## Entry 22 - December 1, 2026

### Context Management Technique
Recording the hosted verification result in the repository, so the
submission state does not depend on the conversation.

### Action
- With owner approval, the project commit's author was changed to the
  owner's GitHub noreply address (content unchanged, tree 24ffe2d).
- It was pushed as `submission/final` (commit e3b8ebd).
- The owner approved updating the README and handoff with the CI
  result, pushing that update, and fast-forwarding `main` to
  `submission/final`.

### Evidence
- GitHub Actions run 46802037536 on e3b8ebd: all 14 steps succeeded on
  Ubuntu with Python 3.15, in 37 seconds, with 0 annotations. https://github.com/annabellenew/petal-and-stem/actions/runs/46802037536
- No MySQL connection or deployment.

### Expected Benefit
The final verification status is recorded with the code it verifies.

## Entry 23 - December 3, 2026

### Context Management Technique
Recording the cloud MySQL migration in project files, so that a fresh
session can resume deployment without the conversation. Credentials
were kept out of the conversation entirely.

### Action
- The conversation was summarized automatically once more before this
  work. It continued from the summary and the repository files.
- With step-by-step owner approval (Decision 67):
  - set up the `.env` and secrets templates;
  - the owner changed the password in their own terminal;
  - CA certificate verification was added;
  - the 7 tables were migrated to the assigned database and verified;
  - the dashboard gained a second data source.
- The connection secrets were never opened or printed by Claude Code.
  Outputs that would include the MySQL user were masked.
- The full record is in work/mysql-migration.md. README.md,
  decisions.md and work/handoff.md were updated.
- Before publishing, the MySQL user and database names were made
  settings. Public files say "the assigned database". A settings
  precedence error found while doing this was corrected (error log
  E9).

### Evidence
- checks/verify_mysql.py: 22 of 22.
- Migration, before COMMIT: 22 of 22.
- Live dashboard comparison: 6 of 6 (291 bunches, $1,467.25, 375.66,
  0.59 from both databases).
- checks/verify_dashboard.py: 31 of 31.
- SQLite SHA-256 unchanged.
- No commit, push or deployment.

### Expected Benefit
The deployment step can start from documented, verified state, with
the credential rules written down rather than remembered.

## Entry 24 - December 3, 2026

### Context Management Technique
Recording the publication and deployment results in the repository, so
the submission state does not depend on the conversation.

### Action
- With owner approval, the cloud bonus changes were committed to
  `main` (1ae7504, author: the owner's GitHub noreply address) and
  pushed.
- Claude Code watched the GitHub Actions run through GitHub's public
  API until it completed.
- The owner deployed the dashboard to Streamlit Community Cloud,
  tracking `main`, and checked it (Decision 68).
- Credentials: the deployed app's are in Streamlit Secrets; local ones
  remain in the git-ignored `.env` file.

### Evidence
- GitHub Actions run 47224425549 on 1ae7504: all 17 steps succeeded on
  Ubuntu with Python 3.15, in 38 seconds. https://github.com/annabellenew/petal-and-stem/actions/runs/47224425549
- Public dashboard: https://petal-and-stem.streamlit.app. The owner's check in a private window
  without signing in: all four figures match SQLite (291 bunches,
  $1,467.25, 375.66, 0.59). Footer: "Source: cloud MySQL database".
- A scripted request from Claude Code could only reach Streamlit's
  browser sign-in handshake (HTTP 303). Rendering the page needs a
  browser, so the owner's check is the evidence.
- No credentials were shown to or handled by Claude Code.

### Expected Benefit
The deployed state, and how it was verified, are recorded with the
code.

## Future Context Management Techniques

- Context usage measurement using /context.
- Context compaction using /compact.
- Handoff notes and a fresh agent session.
- Independent review using Codex.

These techniques will be documented when performed,
including actual results and supporting evidence.