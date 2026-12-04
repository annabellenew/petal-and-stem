# Petal & Stem: Flower Shop Ordering and Waste Planner

## Project Overview

Petal & Stem is a fictional neighborhood flower shop that
needs a more efficient way to forecast demand, manage
perishable inventory, and make purchasing decisions.

The system combines historical sales, current inventory,
expiration dates, and supplier information to recommend
weekly flower orders and identify potential shortages and waste.

## Project Owner

Annabelle New

## System Components

1. Workflow: Claude Code custom command
   /refresh-orders <sales-file>, which processes one new
   weekly sales file against the current inventory snapshot
   and supplier data.
2. Data: Synthetic flower shop records processed and analyzed
   using Python. Daily sales history covers 2026-06-01
   through 2026-11-30.
3. Software: A Streamlit dashboard that reads the local SQLite
   database by default, or the instructor-provided cloud MySQL
   database (optional bonus; verified copy migrated 2026-12-03).
   The cloud version is public at https://petal-and-stem.streamlit.app.

## Project Scope

- One flower shop location.
- Five flower types: roses, tulips, lilies, carnations, and daisies.
- Weekly demand forecasts and purchasing recommendations.
- Inventory expiration and shortage alerts.
- Estimated purchasing costs.

The system provides recommendations but does not place orders.

## Agent Responsibilities

- Claude Code: Primary development and workflow agent.
- Codex: Independent review and verification agent.
- Project owner: Business decisions, validation, and approval.

## Quick Start (Fresh Copy)

The cleaned data and the latest verified outputs are committed. A
fresh copy only needs the dependencies and a database rebuild. Run
these in PowerShell from the project folder (Python 3.15 was used):

    python -m venv .venv
    .venv\Scripts\python -m pip install --upgrade pip
    .venv\Scripts\python -m pip install -r requirements.txt
    python scripts/update_database.py
    .venv\Scripts\streamlit run app.py

Then open http://localhost:8501. The rebuilt database holds the latest
verified run (sales data through 2026-12-21). Earlier runs are kept as
evidence in work/runs/. See "Starting the Dashboard" and "How to Run"
below for details.

## Automated Verification (GitHub Actions)

.github/workflows/verify.yml runs on every push, on pull requests,
and by hand. Starting from a fresh checkout on Ubuntu with Python
3.15, it:

1. installs requirements.txt;
2. confirms that no database, credentials, or virtual environment is
   committed;
3. regenerates the raw data with seed 42 and confirms that data/raw/
   is byte-identical;
4. rebuilds data/petal_and_stem.db with scripts/update_database.py;
5. runs the checks: validate_clean_data, verify_forecast,
   verify_orders, verify_database, verify_dashboard, test_codex_fixes,
   and evaluate_scenarios.

It uses actions/checkout@v5 and actions/setup-python@v6, which run on
GitHub's Node 24 runtime. It needs no secrets, and never connects to
MySQL or publishes.
checks/test_workflow_order.py is not run, because it assumes the
project state after week 01 only. .gitattributes keeps CSV files
byte-identical on every platform, which the SHA-256 checks require.

First hosted run: on 2026-12-01 every step passed on an Ubuntu runner
with Python 3.15 (run 46802037536, commit e3b8ebd, 37 seconds, no
warnings): https://github.com/annabellenew/petal-and-stem/actions/runs/46802037536

Latest hosted run: on 2026-12-03, after the cloud MySQL changes
(commit 1ae7504), all 17 steps passed on Ubuntu with Python 3.15
(run 47224425549, 38 seconds): https://github.com/annabellenew/petal-and-stem/actions/runs/47224425549

## Chrome DevTools MCP Testing

The dashboard was tested with Chrome DevTools MCP: before and after
the usability changes, at desktop width (1366 px) and at 390 px mobile
width. The tests covered:

- loading and the key metrics;
- section order, labels and dates;
- the flower filter;
- the forecast table;
- the browser console and network requests;
- load time.

Results and screenshots are in work/mcp-testing/ (test-report.md,
before screenshots, and after/). Outside-user testing is in
work/user-testing.md.

Setup used (the server configuration is private to the user and is
not in the repository):

- Node.js LTS (v26.14.0 was installed), npm, and Google Chrome stable
  (158 was used).
- Claude Code, local scope, run from the project folder:

      claude mcp add chrome-devtools --scope local `
        -e CHROME_DEVTOOLS_MCP_NO_USAGE_STATISTICS=1 `
        -e CHROME_DEVTOOLS_MCP_NO_UPDATE_CHECKS=1 `
        -- cmd /c npx -y chrome-devtools-mcp@latest `
        --no-usage-statistics --no-performance-crux --isolated `
        --no-file-navigations `
        "--allowedUrlPattern=http://localhost:8501/*" "--allowedUrlPattern=ws://localhost:8501/*" `
        "--allowedUrlPattern=http://127.0.0.1:8501/*" "--allowedUrlPattern=ws://127.0.0.1:8501/*"

- What the options do:
  - usage statistics, CrUX lookups and update checks are disabled;
  - a temporary browser profile is used;
  - file: navigation is blocked;
  - the browser may open only the local dashboard.
- Run the command from a terminal whose folder path has the same
  drive-letter case as VS Code (for example `c:\...`). Claude Code
  stores local-scope servers per exact path, so a `C:` versus `c:`
  difference hides the server in the VS Code extension.
- Confirm with `/mcp` in a new Claude Code session, or with
  `claude mcp list`.

## Project Structure

- data/raw/ - Original synthetic data
- data/clean/ - Cleaned data and exception records
- data/reviews/ - Owner review decisions
- data/petal_and_stem.db - Local SQLite database (generated, not committed)
- app.py - Streamlit dashboard
- requirements.txt - Pinned dashboard dependencies
- .streamlit/config.toml - Dashboard theme and toolbar settings (no credentials)
- ca-certificate.crt - Public CA certificate of the class MySQL server
  (used to verify the server; contains no secret)
- .env, .streamlit/secrets.toml - MySQL credentials (local only,
  git-ignored, never committed)
- work/mysql-migration.md - Cloud MySQL migration and verification record
- .github/workflows/verify.yml - Automated verification on every push
- .gitattributes - Keeps CSV files byte-identical across platforms
- scripts/ - Data generation and processing scripts
- checks/ - Calculation, validation, regression and evaluation scripts
- notes/ - Supporting documentation, including the data
  dictionary and synthetic data assumptions
- work/ - Analysis, context logs, and handoffs
- work/handoff.md - Final project state, verification results and limitations
- work/codex-review.md - Independent Codex review
- work/codex-final-review.md - Codex final re-review of the corrections
- work/evaluation-report.md and work/evaluation/ - Six-scenario evaluation
- work/mcp-testing/ - Chrome DevTools MCP test report and screenshots
- work/user-testing.md and work/user-testing/ - Outside user feedback
- work/redactions.md - Personal paths removed from evidence before submission
- work/data-generation/ - Answer key of intentionally injected
  data problems (for evaluation tests only)
- work/cleaning/ - Cleaning reports for each processed sales file
- work/forecasting/ - Forecast reports and hand-verification records
- work/purchasing/ - Order reports and hand-verification records
- work/error-log.md - Agent errors and corrections
- work/runs/ - Individual workflow run logs and evidence (one folder
  per run, with a copy of its results)
- .claude/commands/refresh-orders.md - The /refresh-orders command
- output/ - Generated results

## Dashboard and Deployment

The dashboard runs locally with Streamlit and SQLite. It is refreshed
on every successful workflow run.

**Public cloud dashboard:** https://petal-and-stem.streamlit.app
(Streamlit Community Cloud, tracking the `main` branch and reading the
cloud MySQL copy; deployed 2026-12-03, Decision 68).

### Local SQLite and cloud MySQL

- **SQLite (default):** data/petal_and_stem.db. It stays the local
  database and the workflow's source of truth. /refresh-orders, the
  checks and GitHub Actions use only SQLite.
- **MySQL (optional cloud bonus, Decision 67):** the assigned
  database on the class DigitalOcean server holds a
  verified copy of all four runs, migrated on 2026-12-03 with owner
  approval:
  - 7 tables and 1,480 rows, every record identical to SQLite;
  - checks/verify_mysql.py passes 22 of 22;
  - the dashboard read from MySQL shows the same figures (291 bunches,
    $1,467.25, 375.66 forecast, 0.59 waste).

  Details: work/mysql-migration.md.
- **Choosing the source:** app.py reads SQLite unless Streamlit secrets
  set `DATA_SOURCE = "mysql"`.
- **How the MySQL connection works:**
  - it is cached, runs SELECT queries only, and connects only to
    the assigned database (the `MYSQL_DATABASE` setting);
  - it uses TLS 1.2 or newer, with the server certificate and host
    name verified against ca-certificate.crt;
  - following the instructor's tested setting, PyMySQL receives only
    `ssl={"ca": ...}`. Do not add `ssl_verify_cert` or
    `ssl_verify_identity`.
- **Weekly runs update SQLite only.** Copying a newer run to MySQL is a
  separate step that needs owner approval.

### Credential protection

- MySQL credentials, including the user name and the assigned
  database name (nothing account-specific is hardcoded), go only in
  two git-ignored files with the same setting names. For the scripts,
  environment variables with these names fill any value `.env` leaves
  blank. Use the port given by the instructor: `.env` (scripts) and `.streamlit/secrets.toml`
  (dashboard). On Streamlit Community Cloud they go in the app's
  Secrets settings:

  ```toml
  DATA_SOURCE = "mysql"
  MYSQL_HOST = ""
  MYSQL_PORT = ""
  MYSQL_USER = ""
  MYSQL_PASSWORD = ""
  MYSQL_DATABASE = ""
  ```

- Never commit, paste into a conversation, print or log a password.
  The scripts and dashboard show at most a MySQL error code, never the
  user name or host.
- ca-certificate.crt is a public CA certificate, not a secret. It is
  committed so that the cloud app can verify the server.
- Owner approval is required before any cloud database write,
  deployment or publication (Decisions 8 and 21).

### Checking the MySQL copy (read-only)

```powershell
.venv\Scripts\python checks\check_mysql_connection.py   # TLS status, SELECT USER(), DATABASE()
.venv\Scripts\python checks\verify_mysql.py             # SQLite vs MySQL, 22 checks
```

### Deploying to Streamlit Community Cloud (done 2026-12-03)

1. With owner approval, commit and push the project, including
   ca-certificate.crt and requirements.txt, but never `.env`,
   `.streamlit/secrets.toml` or the database files.
2. In Streamlit Community Cloud, create an app from the GitHub
   repository: branch `main`, main file `app.py`. Choose a Python
   version that the platform supports and that installs
   requirements.txt.
3. In the app's advanced settings, paste the secrets above, with the
   real values, into Secrets. The cloud app has no SQLite file, so it
   must use `DATA_SOURCE = "mysql"`.
4. Deploy. Then check that the page shows the latest data date
   (sales through Mon 21 Dec 2026), the four figures above, the
   footer "Source: cloud MySQL database", and no errors.

The owner deployed the app at https://petal-and-stem.streamlit.app.
They opened it in a private (Incognito) window without signing in and
confirmed:

- all four figures match the verified SQLite results (291 bunches,
  $1,467.25, 375.66 bunches, 0.59 bunches);
- the footer reads "Source: cloud MySQL database".

Credentials:

- **Deployed app:** stored in Streamlit Secrets, in the app's settings
  on Streamlit Community Cloud.
- **Local:** in the git-ignored `.env` file, used by the scripts and
  checks. Also in `.streamlit/secrets.toml` (git-ignored) if the
  dashboard is run locally against MySQL.
- **Never:** in the repository or a conversation.

## Menu Options

1. Small evaluation with at least five test cases.
2. Second agent using Codex.

## Verification

- Validate data before performing calculations.
- Complete at least two full workflow runs on different
  weekly sales files, targeting three runs.
- Save run logs and dashboard screenshots.
- Independently verify important calculations, including at
  least two checked by hand with the project owner.
- Document actual agent errors and corrections.
- Test the dashboard with someone outside the project.

## Running the Weekly Workflow

Process one new weekly sales file. Run from the project folder.

In Claude Code, type:

    /refresh-orders data/raw/sales_week_01.csv

Or run the script directly in PowerShell:

    python scripts/refresh_orders.py data/raw/sales_week_01.csv

Process the weekly files in chronological order (sales_week_01.csv,
then sales_week_02.csv, then sales_week_03.csv). The workflow stops
before changing anything if a file is out of order. The message names
the missing dates and the file that covers them (Decision 56).
Individual late-arriving records inside a weekly file are still
accepted. Each file needs its matching inventory snapshot
(inventory_week_01.csv, ...) in data/raw/.
The dashboard's virtual environment (.venv) must exist, because the
last check runs the dashboard.

What it does, in order:

1. Validates the sales file and finds the matching inventory snapshot.
   Preflight checks confirm that the current cleaned history and
   database are valid.
2. Profiles the new raw data.
3. Cleans and validates the new records (rules C1-C10).
4. Merges them into the cleaned history without double-counting, and
   applies owner review decisions.
5. Forecasts demand for the next seven days.
6. Calculates order recommendations, expiration risks, shortages, and
   costs.
7. Runs the independent forecast and order checks.
8. Updates data/petal_and_stem.db only if every check passes, then
   verifies the database.
9. Checks that the dashboard shows the new results.
10. Writes work/runs/<run-id>/run_log.md, run_summary.json, step
    outputs in logs/, and a copy of the results in results/.

Results:

- Exit code 0 (SUCCESS): reload the dashboard page to see the new
  results.
- Exit code 2 (STOPPED): a check failed or the input was invalid.
  Everything is restored to the last verified state. Read the reason
  in the run log.
- Exit code 1 (ERROR): unexpected problem. The state is restored if
  possible; see the run log.

The workflow never changes files in data/raw/, never reads the
injected-issue answer key, refuses files that were already processed,
and never updates the cloud database or publishes anything. Those
steps need owner approval.

Test the workflow's stop rules on a temporary copy of the project
(the real project is not changed):

    python checks/test_workflow_order.py

Regression checks for the corrections from the Codex review
(errors E6-E8 in work/error-log.md; the real project is not changed):

    python checks/test_codex_fixes.py

## Evaluation

The small evaluation (Decision 62) covers six predefined scenarios:

1. clean weekly sales data;
2. missing and negative quantities;
3. duplicate and conflicting records;
4. late-arriving records;
5. supplier pack-size rounding and expiration risk;
6. failed workflow validation and recovery.

Each scenario's expected outcomes were written before scoring. The
results, evidence, score and limitations are in
work/evaluation-report.md.

Two different counts appear in the evaluation:

- **32 of 32 expected outcomes** (6 of 6 scenarios) is the evaluation
  score. The report scores 5 + 6 + 6 + 4 + 6 + 5 outcomes, using
  archived runs, the verification scripts, the regression checks and
  the evaluation script.
- **30 of 30 assertions** is what checks/evaluate_scenarios.py prints.
  The script covers only the checks that needed new input. It splits
  some outcomes into several assertions and adds clean-up and
  "project unchanged" assertions.

The two numbers measure different things. Neither means two outcomes
were lost. The script uses temporary data only:

    python checks/evaluate_scenarios.py

Saved outputs are in work/evaluation/.

## Starting the Dashboard (Windows)

Run these commands from the project folder in PowerShell.

1. One-time setup: create the virtual environment and install
   the pinned packages (Python 3.15 was used):

       python -m venv .venv
       .venv\Scripts\python -m pip install --upgrade pip
       .venv\Scripts\python -m pip install -r requirements.txt

2. Make sure the database exists (see "How to Run" below):

       python scripts/update_database.py

3. Start the dashboard:

       .venv\Scripts\streamlit run app.py

4. Open http://localhost:8501 in a browser. Stop the dashboard
   with Ctrl+C in the terminal.

The dashboard reads only data/petal_and_stem.db and always shows the
latest verified workflow run. After the database is updated, reload
the browser page to see the new results.

Verify that the dashboard matches the database:

    .venv\Scripts\python checks/verify_dashboard.py

Dashboard settings are in .streamlit/config.toml (no credentials).
Usage statistics collection is turned off. Developer controls
(Deploy, Rerun, Clear cache) are hidden from the shop owner with
`client.toolbarMode = "viewer"`. A developer can show them with:

    .venv\Scripts\streamlit run app.py --client.toolbarMode developer

The dashboard only presents results (Decision 63). It shows:

- a "What to order" list (flower, bunches, supplier packs, cost,
  delivery date) that wraps to one card per row on phones;
- the full purchase table, with the Flower column pinned;
- a holiday warning when the planning period overlaps a known
  holiday demand window from notes/synthetic-assumptions.md. The
  window dates are copied in app.py (HOLIDAY_WINDOWS) and must be
  updated for other years;
- a short "Why expected waste is ..." explanation under Expiration
  risk, built from the stored results (Decision 64);
- a visible "Key limits" line, with the full "About these numbers"
  details in a collapsible section (Decision 64).

Outside user feedback and the resulting changes are in
work/user-testing.md.

Browser test results and screenshots are in work/mcp-testing/
(before the changes) and work/mcp-testing/after/.

## How to Run

These are the individual steps that produced the committed results.
In this repository the data, cleaned history and outputs already
exist, so a fresh copy only needs the Quick Start above. The scripts
use only the Python standard library; the dashboard checks need .venv.
generate_data.py refuses to overwrite existing files, and clean_data.py
refuses a sales file that was already processed. That protects the
committed state.

Generate the synthetic raw data (or regenerate it into another folder
with --out-dir and --log-dir to confirm it is unchanged):

    python scripts/generate_data.py

Profile the raw data (read-only; writes work/profiles/raw_profile.md):

    python checks/profile_data.py

Clean one sales file into data/clean/ and validate the result:

    python scripts/clean_data.py data/raw/sales_history.csv
    python checks/validate_clean_data.py

Apply owner review decisions, then forecast and verify:

    python scripts/apply_reviews.py
    python scripts/forecast_demand.py
    python checks/verify_forecast.py

Calculate inventory risks and order recommendations, then verify:

    python scripts/recommend_orders.py
    python checks/verify_orders.py

Load verified results into the local SQLite database
(data/petal_and_stem.db, not committed) and verify it:

    python scripts/update_database.py
    python checks/verify_database.py

The database update runs the cleaned-data, forecast, and order checks
first and leaves the database unchanged if any of them fail.

Orders cover only the seven-day planning period. Shortages are
possible between weekly delivery cycles for flowers with lead times
over one day.

For weekly refreshes, use /refresh-orders (see "Running the Weekly
Workflow"), not the individual steps above.

## Known Limitations

The full list is in work/handoff.md. In brief:

- The data is synthetic.
- The forecast cannot anticipate holidays.
- There is no safety stock.
- Plans cover one week.
- The holiday windows in app.py are 2026 only.
- Five Codex findings remain open (decisions.md, Pending Decisions).
- The cloud MySQL copy is a one-time migration (up to run-2026-12-21).
  Weekly runs update SQLite only, and GitHub Actions does not check
  MySQL. The public cloud dashboard therefore shows run-2026-12-21
  until the cloud copy is updated with owner approval.
- Testing used one machine and an emulated phone.
- GitHub Actions checks the committed state only. It does not run a
  new weekly file through /refresh-orders, and test_workflow_order.py
  is excluded.

Codex's final independent re-review (work/codex-final-review.md,
Decision 66) confirmed the three corrections and all current results.

## Data Disclaimer

All business data is synthetic and is used for educational
purposes. Results do not represent an actual flower shop.