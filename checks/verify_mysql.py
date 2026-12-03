"""Compare the cloud MySQL copy with the local SQLite database (read-only).

Checks, for all seven tables:
  1. row counts are equal;
  2. every record is identical (values normalised exactly as
     scripts/update_database.py compares them: DECIMAL to 2 places);
  3. per-run totals (bunches, cost, forecast demand, expected waste) agree;
  4. all four historical runs are present in workflow_runs;
  5. the latest run (run-2026-12-21, sales_week_03) matches the owner's
     figures: 291 bunches, $1,467.25, 375.66 bunches forecast, 0.59 waste.

Opens SQLite read-only and runs only SELECT / SHOW on MySQL. Prints no
credentials. Exit code 0 = all pass, 1 = a check failed.

    .venv\\Scripts\\python checks/verify_mysql.py
"""
import hashlib
import sqlite3
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from mysql_config import assigned_database, connect, tls_status  # noqa: E402
from update_database import DB, SCHEMA, normalize  # noqa: E402

EXPECTED_RUNS = ["run-2026-11-30", "run-2026-12-07", "run-2026-12-14", "run-2026-12-21"]
LATEST = {"run": "2026-12-21", "bunches": "291", "cost": "1467.25",
          "forecast": "375.66", "waste": "0.59"}
TOTALS_SQL = ("SELECT history_end_date, SUM(recommended_bunches), SUM(estimated_order_cost), "
              "SUM(forecast_demand_7d), SUM(expected_waste_total) FROM order_recommendations "
              "GROUP BY history_end_date ORDER BY history_end_date")


def canon(rows, cols):
    return sorted(tuple(normalize(v, c[1]) for v, c in zip(r, cols)) for r in rows)


def digest(rows):
    return hashlib.sha256(repr(rows).encode()).hexdigest()[:16]


def totals(rows):
    return [(str(r[0]), str(int(r[1])),
             *(str(Decimal(str(v)).quantize(Decimal("0.01"))) for v in r[2:])) for r in rows]


def compare_all(lite, my_cur, out=print):
    """Return the number of failed checks; writes a report line per check."""
    failures = 0

    def check(ok, text):
        nonlocal failures
        failures += not ok
        out(f"  {'PASS' if ok else 'FAIL'}  {text}")

    for table, spec in SCHEMA.items():
        cols = spec["columns"]
        names = ", ".join(c[0] for c in cols)
        a = canon(lite.execute(f"SELECT {names} FROM {table}").fetchall(), cols)
        my_cur.execute(f"SELECT {names} FROM {table}")
        b = canon(my_cur.fetchall(), cols)
        check(len(a) == len(b), f"{table:<22} rows: SQLite {len(a):>5}, MySQL {len(b):>5}")
        check(a == b, f"{table:<22} records identical (fingerprint {digest(a)} vs {digest(b)})")

    my_cur.execute("SELECT run_id FROM workflow_runs ORDER BY run_id")
    runs = [r[0] for r in my_cur.fetchall()]
    check(runs == EXPECTED_RUNS, f"historical runs in MySQL: {', '.join(runs)}")

    t_lite = totals(lite.execute(TOTALS_SQL).fetchall())
    my_cur.execute(TOTALS_SQL)
    t_my = totals(my_cur.fetchall())
    for x, y in zip(t_lite, t_my):
        check(x == y, f"run {y[0]} totals: {y[1]} bunches, ${y[2]}, forecast {y[3]}, waste {y[4]}"
                      f"{'' if x == y else f'  (SQLite: {x})'}")
    check(len(t_lite) == len(t_my) == 4, "order totals present for 4 runs in both databases")

    latest = next((y for y in t_my if y[0] == LATEST["run"]), None)
    want = (LATEST["run"], LATEST["bunches"], LATEST["cost"], LATEST["forecast"], LATEST["waste"])
    check(latest == want, "week 03 (run-2026-12-21): 291 bunches, $1,467.25, "
                          "forecast 375.66, expected waste 0.59")
    my_cur.execute("SELECT total_order_cost FROM workflow_runs WHERE run_id = 'run-2026-12-21'")
    row = my_cur.fetchone()
    check(row is not None and normalize(row[0], "DECIMAL") == "1467.25",
          "workflow_runs total_order_cost for run-2026-12-21 = 1467.25")
    return failures


def main():
    lite = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    conn = connect()
    try:
        version, cipher = tls_status(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT DATABASE()")
            db = cur.fetchone()[0]
            print(f"Assigned MySQL database over {version} ({cipher}), certificate verified")
            if db != assigned_database():
                print("FAIL: not connected to the assigned database")
                return 1
            failures = compare_all(lite, cur)
    finally:
        conn.close()
        lite.close()
    print("RESULT: all checks passed" if not failures else f"RESULT: {failures} check(s) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
