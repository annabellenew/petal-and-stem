# MySQL Migration (Optional Cloud Bonus)

Copy of the verified local SQLite database into the owner's assigned
cloud MySQL database, so the dashboard can be deployed to Streamlit
Community Cloud (Decision 67). SQLite remains the local database and the
workflow's source of truth.

This record contains no passwords, user names, database names, host
names or IP addresses. The user name and database name are settings
(environment variables, `.env` or Streamlit secrets), not hardcoded.

## Summary

| Item | Detail |
|---|---|
| Date | 2026-12-03 |
| Approved by | Project owner (Annabelle New), step by step: connection, password change, migration, failure clean-up, documentation |
| Target | The assigned database (the `MYSQL_DATABASE` setting) on the class DigitalOcean managed MySQL server, and no other database |
| Source | data/petal_and_stem.db, the verified SQLite database containing all four workflow runs |
| Connection | TLS 1.3 (TLS_AES_256_GCM_SHA384), server certificate and host name verified |
| Tables created | 7 (the database was empty beforehand, so nothing was overwritten) |
| Rows copied | 1,480 |
| Verification | 22 of 22 checks inside the transaction, 22 of 22 by checks/verify_mysql.py, 6 of 6 in the live dashboard comparison |
| SQLite after migration | Unchanged (SHA-256 identical before and after) |
| Published | Commit 1ae7504 on `main`; GitHub Actions run 47224425549 passed |
| Deployed | https://petal-and-stem.streamlit.app (Streamlit Community Cloud, 2026-12-03, Decision 68) |

## Secure Connection

- **Credentials:** these were stored only in git-ignored files: `.env`
  (scripts) and `.streamlit/secrets.toml` (dashboard). Both use the same
  names: `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD` and
  `MYSQL_DATABASE`. The owner entered the values. Claude Code never
  opened, printed or logged them.
- **Password change:** the owner changed the starting password with
  scripts/change_mysql_password.py, run in their own terminal. The
  script uses hidden input and `ALTER USER CURRENT_USER()` and keeps no
  copy of the new password. The owner then confirmed the connection
  with checks/check_mysql_connection.py, which runs
  `SELECT USER(), DATABASE()`.
- **Certificate:** the server's certificate is signed by a private
  DigitalOcean project CA, so the Windows trusted CAs could not verify
  it. The first connection attempt was refused, and verification was
  not disabled. The professor then supplied the CA certificate,
  ca-certificate.crt, saved in the project root next to app.py. It is
  public and will be committed with owner approval. It was checked
  before use:

  | Check | Result |
  |---|---|
  | SHA-256 fingerprint | `EC:D4:96:44:1C:B3:EF:2E:CE:00:7B:2E:C7:FD:6A:80:63:BB:B8:1A:BD:0D:8D:1E:72:1F:AC:0A:9C:AF:6A:1E`, identical to the CA the server presents |
  | Contents | One certificate, no private key |
  | Type | `CA:TRUE` (critical); key usage limited to certificate and CRL signing |
  | Validity | 2025-10-28 to 2035-10-26 |
  | Self-signature | Verified |

- **TLS settings:** scripts/mysql_config.py passes only
  `ssl={"ca": <project>/ca-certificate.crt}`, as the professor tested,
  with no `ssl_verify_cert` or `ssl_verify_identity` arguments. Given a
  CA file, PyMySQL 1.1.1 sets `verify_mode = CERT_REQUIRED` and
  `check_hostname = True` on Python's default context, which requires
  TLS 1.2 or newer. This was confirmed by reading PyMySQL's source and
  by inspecting the context it builds. In addition, every session is
  checked with `SHOW SESSION STATUS`, and an unencrypted session is
  refused.
- **Restrictions:**
  - the connection is limited to the assigned database named in
    `MYSQL_DATABASE`: system schemas are refused, and after connecting
    the server must report that same database or the connection is
    closed;
  - `local_infile=False`;
  - errors show only a MySQL error code, because MySQL messages can
    contain the user name.
- **Driver:** `PyMySQL[rsa]==1.1.1` was added to requirements.txt.

## Instructor Loading Rules

| Rule | How it was met |
|---|---|
| LOAD DATA LOCAL INFILE is disabled | Not used; the connection is opened with `local_infile=False` |
| Every table has a primary key | `check_schema()` stops before connecting if a key is missing. All 7 tables have one (below) |
| Tables explicitly created with data types | Plain `CREATE TABLE` with `DATE`, `DECIMAL(10,2)`, `INTEGER` and `VARCHAR(n)`, all `NOT NULL`, InnoDB, utf8mb4 |
| Parameterized INSERT statements | `INSERT … VALUES (%s, …)` with the values passed separately |
| Existing tables never replaced | No `IF NOT EXISTS`, `REPLACE` or `TRUNCATE`. The script stops after `SHOW TABLES` if any of the 7 tables exists. If a run fails, it drops only the tables that same run created (owner-approved clean-up) |

The script was rehearsed offline with a recording fake connection
before the live run. Three cases were tested: an empty database, a
pre-existing table (only `SELECT DATABASE()` and `SHOW TABLES` were
sent, and the table was untouched), and a failure during loading (it
rolled back and dropped only its own 7 tables).

## Migrated Tables

The schema is the same as SQLite's: scripts/update_database.py `SCHEMA`,
with the same columns, types, NOT NULL and primary keys.

| Table | Primary key | SQLite rows | MySQL rows |
|---|---|---:|---:|
| sales_clean | sale_date, flower_type | 1,008 | 1,008 |
| inventory_batches | snapshot_date, batch_id | 23 | 23 |
| suppliers | flower_type | 5 | 5 |
| demand_forecasts | history_end_date, forecast_date, flower_type | 140 | 140 |
| order_recommendations | history_end_date, flower_type | 20 | 20 |
| order_plan_daily | history_end_date, flower_type, plan_date, scenario | 280 | 280 |
| workflow_runs | run_id | 4 | 4 |
| **Total** | | **1,480** | **1,480** |

## Verification

Every record was compared after normalizing values the same way
scripts/update_database.py does (decimals to 2 places, ISO dates). All
seven record fingerprints matched. Per-run totals:

| Run | Sales file | Bunches | Cost | Forecast demand | Expected waste |
|---|---|---:|---:|---:|---:|
| run-2026-11-30 | sales_history.csv | 210 | $1,036.00 | 336.33 | 5.83 |
| run-2026-12-07 | sales_week_01.csv | 228 | $1,129.00 | 336.41 | 4.17 |
| run-2026-12-14 | sales_week_02.csv | 268 | $1,313.00 | 348.91 | 8.17 |
| run-2026-12-21 | sales_week_03.csv | 291 | $1,467.25 | 375.66 | 0.59 |

All four historical runs are preserved, and each run's totals are
identical in both databases.

| Check | Result |
|---|---|
| scripts/migrate_to_mysql.py, inside the transaction before COMMIT | 22 of 22 passed, then committed |
| checks/verify_mysql.py, separate read-only run afterwards | 22 of 22 passed |
| Live dashboard comparison (app.py run from MySQL and from SQLite with Streamlit AppTest) | 6 of 6 passed |
| SQLite SHA-256 before and after | Identical (`8f53777a…a96b3`) |

The live dashboard comparison found:

| Figure | From MySQL | From SQLite |
|---|---|---|
| Recommended order | 291 bunches | 291 bunches |
| Estimated purchasing cost | $1,467.25 | $1,467.25 |
| Forecast weekly demand | 375.66 bunches | 375.66 bunches |
| Total expected waste | 0.59 bunches | 0.59 bunches |

The 3 tables and all page text (including the holiday warning and the
waste explanation) were identical. The only difference is the footer
source line: "cloud MySQL database" instead of "local database
(petal_and_stem.db)". No errors or exceptions occurred.

Other checks:

- checks/verify_dashboard.py, after the dual-database change: 31 of 31
  (SQLite).
- Offline MySQL-mode test with a fake connection: 15 of 15. It covered
  identical output, SELECT-only queries, one cached connection reused
  across 3 page loads, and safe error messages for blank secrets, a
  certificate failure, and an error containing a user name.

## Dashboard: SQLite and MySQL

- **SQLite (default):** used whenever there are no secrets or
  `DATA_SOURCE = "sqlite"`. Local use, the weekly workflow and GitHub
  Actions are unchanged.
- **MySQL:** used when Streamlit secrets contain `DATA_SOURCE =
  "mysql"` and the `MYSQL_*` values.
  - **Connection:** one cached connection (`st.cache_resource`), checked
    before reuse and reopened if dropped. A lock serializes its use, and
    autocommit lets each query see the latest committed results.
  - **Queries:** SELECT only. Results are cached until a new verified
    run appears.
  - **Certificate:** the same ca-certificate.crt is used locally and on
    Streamlit Community Cloud.
  - **Errors:** a connection problem shows a plain message, with no
    credentials and at most an error code.

## Files

| File | Purpose |
|---|---|
| scripts/mysql_config.py | Shared settings, TLS (CA only), database restriction, safe errors |
| scripts/migrate_to_mysql.py | One-time migration with the safeguards above |
| scripts/change_mysql_password.py | Owner-run password change (hidden input) |
| checks/check_mysql_connection.py | Read-only `SELECT USER(), DATABASE()` and TLS status |
| checks/verify_mysql.py | Read-only SQLite-to-MySQL comparison (rerunnable) |
| ca-certificate.crt | Public DigitalOcean project CA certificate |
| app.py | Selects SQLite or MySQL. Presentation unchanged |
| requirements.txt | Adds `PyMySQL[rsa]==1.1.1` |
| .streamlit/secrets.toml | Git-ignored template (blank credentials) |

## Corrections During Preparation

- **Placeholder test checks:** two checks in the first offline
  MySQL-mode test always passed. One ended in `or True`, and the other
  was hard-coded `True`. Claude Code noticed this before reporting,
  replaced both with real checks (zero MySQL connections in SQLite
  mode; one connection across 3 page loads), and reran them. Both
  passed.
- **Unused certificate options:** the first TLS design (a `certs/`
  folder and certificate text in secrets) was replaced by the
  professor's single `ca-certificate.crt` in the project root. The
  `certs/` ignore rule was removed. The `MYSQL_SSL_CA_PEM` line in the
  local secrets template is no longer used.

- **Settings precedence (work/error-log.md E9):** when the user and
  database names became settings, environment variables first took
  precedence over `.env`. Streamlit exports secrets.toml values into
  the environment, so a placeholder port replaced the real one and a
  check timed out. Now `.env` wins and environment variables only fill
  gaps. No data was affected.
- **No account names in public files:** the MySQL user name and
  database name are settings, not hardcoded. Public documentation says
  "the assigned database". After connecting, the server must report
  the configured database, or the connection is closed. System schemas
  are refused.

## Deployment

- **Publication:** the cloud bonus changes were committed to `main` as
  1ae7504 with owner approval. GitHub Actions run 47224425549 passed:
  all 17 steps, including installing PyMySQL, the
  no-credentials-committed check, the database rebuild and all seven
  check scripts. https://github.com/annabellenew/petal-and-stem/actions/runs/47224425549
- **Deployment:** the owner deployed the app to Streamlit Community
  Cloud on 2026-12-03: https://petal-and-stem.streamlit.app
  - It tracks the `main` branch (confirmed by the owner) and reads
    MySQL (`DATA_SOURCE = "mysql"`).
  - Credentials: the deployed app's are stored in Streamlit Secrets,
    entered by the owner. Local credentials remain in the git-ignored
    `.env` file.
  - The committed ca-certificate.crt verifies the server.
- **Owner's check:** in a private (Incognito) window without signing
  in:

  | Figure | Public app | Verified SQLite |
  |---|---|---|
  | Recommended order | 291 bunches | 291 bunches |
  | Estimated purchasing cost | $1,467.25 | $1,467.25 |
  | Forecast weekly demand | 375.66 bunches | 375.66 bunches |
  | Total expected waste | 0.59 bunches | 0.59 bunches |

  Footer: "Source: cloud MySQL database".

## Limitations

- **One-time copy:** MySQL reflects the verified state up to
  run-2026-12-21. `/refresh-orders` and scripts/update_database.py
  update SQLite only. After a future weekly run, the cloud database
  needs a separate, owner-approved update before the cloud dashboard
  shows it. The migration script refuses to run while the tables
  exist.
- **No hosted check:** GitHub Actions does not connect to MySQL, so the
  cloud copy is checked only by checks/verify_mysql.py run locally.
- **Deployment check:** the owner checked the public app in a browser.
  Claude Code could not check it with a script, because Streamlit
  requires a browser sign-in handshake even for public apps.
