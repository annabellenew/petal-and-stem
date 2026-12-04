# Final Handoff: Petal & Stem

Written by Claude Code on 2026-12-01, before the submission commit, for
a fresh session or another agent (for example Codex). Updated on
2026-12-03 after the cloud MySQL migration and Streamlit Community
Cloud deployment (Decisions 67 and 68). Project facts are in README.md,
AGENTS.md, CLAUDE.md, decisions.md (Decisions 1–68) and the files
listed below.

## Current State

- **Weekly runs:** all three weekly sales files have been processed in
  order. The latest verified run is **run-2026-12-21**:
  - Folder: work/runs/2026-12-01T171639_sales_week_03.
  - Sales data through Mon 21 Dec 2026; inventory snapshot
    inventory_week_03.csv; planning period Tue 22 Dec to Mon 28 Dec 2026.
- **Dashboard figures:**

  | Figure | Value |
  |---|---|
  | Recommended order | 291 bunches |
  | Estimated cost | $1,467.25 |
  | Forecast weekly demand | 375.66 bunches |
  | Expected waste | 0.59 bunches (0.00 current stock + 0.59 new tulip order) |

- **Owner reviews:** none pending (R001–R010 recorded).
- **Committed and pushed** with owner approval: branch
  `submission/final` on GitHub (annabellenew/petal-and-stem), then
  merged into `main` (fast-forward, owner-approved). The committed tree
  has 195 files. The local database
  (data/petal_and_stem.db) and .venv are not committed; a fresh copy
  rebuilds the database with `python scripts/update_database.py`.
- **Dashboard server:** last running at http://localhost:8501, started
  by Claude Code. Stop it with Ctrl+C or by ending the process.
- **Cloud MySQL (optional bonus), 2026-12-03, owner-approved:**
  - The verified SQLite data was copied to the assigned database:
    7 tables, 1,480 rows, and all four runs.
  - The connection uses TLS 1.3, with the certificate and host name
    verified against ca-certificate.crt.
  - checks/verify_mysql.py passes 22 of 22. The dashboard read from
    MySQL shows the same four figures.
  - Record: work/mysql-migration.md.
- **app.py reads SQLite by default.** `DATA_SOURCE = "mysql"` in
  Streamlit secrets switches it to MySQL.
- **Committed and pushed** with owner approval: commit 1ae7504 on
  `main`. GitHub Actions run 47224425549 passed. `.env` and
  `.streamlit/secrets.toml` are git-ignored and must never be
  committed.
- **Deployed** by the owner to Streamlit Community Cloud on 2026-12-03
  (Decision 68): https://petal-and-stem.streamlit.app
  - It tracks the `main` branch (confirmed by the owner) and reads the
    cloud MySQL copy.
  - Credentials: the deployed app's are in Streamlit Secrets; local
    ones stay in the git-ignored `.env` file.
  - The owner checked it in a private window without signing in: the
    four figures match SQLite, and the footer reads "Source: cloud
    MySQL database".
- **No supplier order** has been made.

## Completed Requirements

| Requirement | Evidence |
|---|---|
| Synthetic data from a saved script with a fixed seed | scripts/generate_data.py (seed 42). data/raw/ is byte-identical to a fresh regeneration (checked again 2026-12-01) |
| Cleaning rules C1–C10, exceptions, owner reviews | scripts/clean_data.py, data/clean/, data/reviews/review_decisions.csv, Decisions 31–32, 37–38, 57–58, 61 |
| Forecast and purchasing with verification | scripts/forecast_demand.py, scripts/recommend_orders.py, checks/verify_forecast.py, checks/verify_orders.py |
| Local SQLite database | scripts/update_database.py, checks/verify_database.py (Decision 53) |
| Streamlit dashboard | app.py, checks/verify_dashboard.py (Decisions 54, 63, 64) |
| Custom command /refresh-orders | .claude/commands/refresh-orders.md, scripts/refresh_orders.py (Decisions 55–56) |
| At least two full runs, target three | work/runs/: week 01, week 02 and week 03 all SUCCESS, each with a run log, results and screenshots. Also the baseline and one stopped duplicate attempt |
| Hand verification with the owner (at least two) | work/forecasting/hand-verification.md (2 calculations) and work/purchasing/hand-verification.md (rose order). Signed AN, 2026-12-01 |
| Second agent (Codex) | work/codex-review.md. Errors E6–E8 corrected (work/error-log.md, Decisions 59–60). checks/test_codex_fixes.py. Final re-review passed: work/codex-final-review.md (Decision 66) |
| Small evaluation (at least five cases) | work/evaluation-report.md: 6 of 6 scenarios, 32 of 32 expected outcomes (Decision 62). checks/evaluate_scenarios.py prints 30 of 30 assertions, a different count |
| Chrome DevTools MCP testing | work/mcp-testing/test-report.md, before and after/ screenshots |
| Feedback from someone outside the project | work/user-testing.md (Decision 64) |
| Agent errors documented | work/error-log.md (E1–E9) |
| Context management recorded | work/context-log.md (Entries 1–20) |
| Automated verification on every push | .github/workflows/verify.yml (Decision 65) |
| Optional cloud bonus: MySQL and deployment | work/mysql-migration.md, scripts/migrate_to_mysql.py, checks/verify_mysql.py (Decision 67). Public dashboard https://petal-and-stem.streamlit.app (Decision 68) |
| No credentials, personal paths or local database committed | .gitignore, work/redactions.md |

## Verification Results (2026-12-01, after the final cleanup)

| Check | Result |
|---|---|
| Raw data equals seed-42 regeneration | 9 of 9 files identical |
| checks/validate_clean_data.py | 28 of 28 |
| checks/verify_forecast.py | 35 rows, 0 mismatches |
| checks/verify_orders.py | 92 of 92 ($1,467.25) |
| checks/verify_database.py | 22 of 22 |
| checks/verify_dashboard.py | 31 of 31 |
| checks/test_codex_fixes.py | 20 of 20 |
| checks/evaluate_scenarios.py | 30 of 30 script assertions. This is not the evaluation score: work/evaluation-report.md scores 32 of 32 expected outcomes (6 of 6 scenarios), drawing on several sources. The script splits some outcomes into several assertions and adds clean-up checks |
| Fresh git clone running the GitHub Actions steps (Windows, Git Bash) | All steps passed. Cleaned data, forecast, orders, database, dashboard, Codex-fix and evaluation results as above |
| GitHub Actions on GitHub (Ubuntu, Python 3.15) | **Passed**: run 46802037536 on commit e3b8ebd. All 14 steps succeeded in 37 seconds, with no warnings: https://github.com/annabellenew/petal-and-stem/actions/runs/46802037536 |
| GitHub Actions after the cloud MySQL changes | **Passed**: run 47224425549 on commit 1ae7504 (2026-12-03). All 17 steps succeeded in 38 seconds: https://github.com/annabellenew/petal-and-stem/actions/runs/47224425549 |

Cloud MySQL checks (2026-12-03, local only; CI does not connect to
MySQL):

| Check | Result |
|---|---|
| checks/check_mysql_connection.py | PASS: the assigned database, TLS 1.3, certificate and host name verified |
| scripts/migrate_to_mysql.py (before COMMIT) | 22 of 22 |
| checks/verify_mysql.py | 22 of 22: 7 tables, 1,480 rows, every record and all 4 runs identical |
| Live dashboard comparison, MySQL vs SQLite | 6 of 6: 291 bunches, $1,467.25, 375.66, 0.59 |
| checks/verify_dashboard.py after the dual-database change | 31 of 31 |
| SQLite database | SHA-256 unchanged |

checks/test_workflow_order.py (12 of 12 when it ran, Entry 11)
assumes the state after week 01. It was not rerun and is not part of
CI.

## Context Management (actual actions only)

- The conversation reached its context limit once, after the week 03
  run, and was summarized automatically (context log Entry 13).
- Project knowledge was kept in files: decisions.md, the context log,
  the error log, review files, reports and this handoff note.
- No `/context` usage measurements were taken or recorded during the
  project. No `/compact` command was run manually.

## Outstanding Limitations

These are documented, not planned work:

1. **Synthetic data.** Results do not describe a real shop.
2. **Forecast method.** A four-week same-weekday average cannot
   anticipate holidays. The 22–28 Dec plan covers Christmas, so demand
   is probably underestimated. A dashboard warning says so.
3. **No safety stock, one-week plans.** Between-delivery shortages are
   flagged but not covered (roses, tulips and lilies on 29–30 Dec).
4. **Holiday windows in app.py are the 2026 dates** from
   notes/synthetic-assumptions.md and must be updated for other years.
5. **Open Codex findings not approved for correction** (decisions.md,
   Pending Decisions). None affects the current results:
   - dashboard checking against a staged database;
   - stricter forecast verification;
   - wider dashboard verification and a fallback indicator;
   - expired-at-snapshot batches in the waste detail;
   - a fixed fixture for test_workflow_order.py;
   - historical comparison in verify_database.py.
6. **Codex re-review.** Codex re-reviewed the E6–E8 corrections and
   the final results (work/codex-final-review.md) and confirmed them.
   - The E8 recovery tests still use stubs for the workflow steps.
   - The dashboard can briefly read the updated database before the
     dashboard check completes (pending Codex finding).
   - work/evaluation-report.md is kept as written on 2026-12-01. Its
     limitations list MCP and outside-user testing as not yet done;
     both were completed later (work/mcp-testing/,
     work/user-testing.md).
7. **Dashboard:**
   - The layout-shift score while loading rose from 0.13 to 0.22.
   - The pinned Flower column is grey.
   - Streamlit's table toolbar overlaps content on touch screens.
   - The forecast-table section closes after a filter change.
   - Testing used one laptop and an emulated 390 px phone, not a real
     phone.
8. **Outside user review:** one reviewer, relayed by the owner. The
   changes have not been shown to that reviewer again.
9. **Evaluation:** written and scored by the agent that built the
   system. The recovery tests after a database load use a stub.
10. **Optional MySQL cloud bonus:** migrated, verified and deployed
    (Decision 68).
    - The MySQL copy is a one-time snapshot up to run-2026-12-21.
      Weekly runs update SQLite only.
    - Refreshing MySQL after a new run needs an approved step.
      migrate_to_mysql.py refuses to run while the tables exist.
11. **CI scope:** GitHub Actions passed on Ubuntu (runs 46802037536
    and 47224425549)
    using checkout@v5 and setup-python@v6 (Node 24).
    - It verifies the committed state only.
    - It does not process a new weekly file through /refresh-orders,
      and test_workflow_order.py is excluded.
    - The detailed job logs (individual check counts) are visible only
      to signed-in users. The step results are public.
12. **Redacted evidence:** run logs show `<project>`,
    `<python-install>` and `<temp>` in place of the original local
    paths (work/redactions.md).

## Next Steps (each needs owner approval)

1. Commit and push: done (submission/final, then main).
2. GitHub Actions on GitHub: passed (run 46802037536; after the
   MySQL changes, run 47224425549).
3. Codex final re-review: done (Decision 66).
4. MySQL migration: done and verified (Decision 67).
5. Cloud MySQL changes committed and pushed (1ae7504; CI run
   47224425549 passed). Dashboard deployed and checked by the owner:
   https://petal-and-stem.streamlit.app (Decision 68).
6. Remaining optional owner choices: the pending Codex findings and
   testing on a real phone.

## Final Commit

- Branch: `submission/final`, created from `main` (initial commit
  b933915).
- The project commit e3b8ebd was made with owner approval on
  2026-12-01. Author: the owner's GitHub noreply address.
- Pushed with owner approval. GitHub Actions passed (run 46802037536).
- This documentation update was committed on top of e3b8ebd. Then
  `main` was fast-forwarded to `submission/final`, with owner approval.
  The update's own commit ID is shown by `git log`.
- Contents: every approved project file (195 files in the
  committed tree), including work/codex-final-review.md.
- The commit's own ID cannot be written inside it; use
  `git log -1 submission/final`.
- Final checks before committing: raw data 9/9 identical to seed-42
  regeneration; validate_clean_data 28/28; verify_forecast 0
  mismatches; verify_orders 92/92; verify_database 22/22;
  verify_dashboard 31/31; test_codex_fixes 20/20; evaluate_scenarios
  30/30 assertions. Privacy scan: no personal paths, credentials, or
  emails; database and .venv not tracked.

## How to Resume

1. Read README.md, AGENTS.md, CLAUDE.md, decisions.md and this file.
2. Build the environment and database with the README Quick Start.
3. Run the checks listed above to confirm the state.
4. For MySQL, put credentials in `.env` and `.streamlit/secrets.toml`
   yourself; never paste them into a conversation. Then run
   checks/check_mysql_connection.py and checks/verify_mysql.py.
5. New weekly data needs a new sales_week_04.csv and
   inventory_week_04.csv (snapshot date 2026-12-28) in data/raw/, then
   `/refresh-orders data/raw/sales_week_04.csv`.
