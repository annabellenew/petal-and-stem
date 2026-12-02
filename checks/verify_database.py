"""Independently verify data/petal_and_stem.db against the verified CSV files.

Opens the database read-only. Does not import scripts/update_database.py.

Checks:
- every expected table exists and has the expected primary key;
- no duplicate primary keys;
- each table's records match the CSV row for row (values compared as
  text, decimals to 2 places);
- the latest workflow run's counts and checksums match the current files;
- the database file is ignored by git.

    python checks/verify_database.py

Exit code 0 when every check passes, 1 otherwise.
"""

import csv
import hashlib
import sqlite3
import subprocess
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "petal_and_stem.db"

# table: (csv file, primary key, {db column: csv column} where names differ, scope column)
TABLES = {
    "sales_clean": ("data/clean/sales_clean.csv", ["sale_date", "flower_type"],
                    {"sale_date": "date"}, None),
    "suppliers": ("data/raw/suppliers.csv", ["flower_type"], {}, None),
    "demand_forecasts": ("output/demand_forecast.csv",
                         ["history_end_date", "forecast_date", "flower_type"], {},
                         "history_end_date"),
    "order_recommendations": ("output/order_recommendations.csv",
                              ["history_end_date", "flower_type"], {}, "history_end_date"),
    "order_plan_daily": ("output/order_plan_daily.csv",
                         ["history_end_date", "flower_type", "plan_date", "scenario"],
                         {"plan_date": "date"}, "history_end_date"),
}


def read_csv(path):
    with open(ROOT / path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def canon(value, declared_type):
    """Canonical text using the column's declared type.

    SQLite stores DECIMAL columns with numeric affinity, so "3.00" may come
    back as the integer 3 and "6.50" as the float 6.5. Comparing by declared
    type (not by the stored value's form) avoids false mismatches.
    """
    declared_type = declared_type.upper()
    try:
        if declared_type.startswith("DECIMAL"):
            return str(Decimal(str(value)).quantize(Decimal("0.01")))
        if declared_type == "INTEGER":
            return str(int(Decimal(str(value))))
    except (InvalidOperation, ValueError):
        return f"INVALID:{value}"
    return str(value)


def main():
    results = []

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    if not DB.exists():
        print(f"FAIL: database not found: {DB}")
        return 1
    conn = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)

    run = conn.execute("SELECT run_id, history_end_date, inventory_file, sales_clean_rows, "
                       "inventory_rows, supplier_rows, forecast_rows, order_rows, "
                       "daily_plan_rows, source_checksums, status FROM workflow_runs "
                       "ORDER BY history_end_date DESC").fetchone()
    check("workflow_runs has a verified run", run is not None and run[10] == "verified")
    run_id, end, inventory_file = run[0], run[1], run[2]

    tables = dict(TABLES)
    tables["inventory_batches"] = (f"data/raw/{inventory_file}", ["snapshot_date", "batch_id"],
                                   {}, None)

    for table, (csv_path, key, renamed, scope_col) in tables.items():
        info = conn.execute(f"PRAGMA table_info({table})").fetchall()
        pk = [row[1] for row in sorted((r for r in info if r[5] > 0), key=lambda r: r[5])]
        check(f"{table}: primary key is ({', '.join(key)})", pk == key, f"found {pk}")
        dupes = conn.execute(f"SELECT COUNT(*) FROM (SELECT 1 FROM {table} GROUP BY "
                             f"{', '.join(key)} HAVING COUNT(*) > 1)").fetchone()[0]
        check(f"{table}: no duplicate keys", dupes == 0, f"{dupes} duplicated")

        db_cols = [row[1] for row in info]
        types = [row[2] for row in info]
        csv_rows = read_csv(csv_path)
        expected = []
        for r in csv_rows:
            values = []
            for col in db_cols:
                if col == "history_end_date" and "history_end_date" not in r:
                    values.append(end)
                elif col == "source_file" and table == "inventory_batches":
                    values.append(inventory_file)
                else:
                    values.append(r[renamed.get(col, col)])
            expected.append(tuple(canon(v, t) for v, t in zip(values, types)))
        where, params = "", ()
        if scope_col:
            where, params = f" WHERE {scope_col} = ?", (end,)
        elif table == "inventory_batches":
            where, params = " WHERE snapshot_date = ?", (csv_rows[0]["snapshot_date"],)
        actual = [tuple(canon(v, t) for v, t in zip(row, types))
                  for row in conn.execute(f"SELECT * FROM {table}{where}", params)]
        check(f"{table}: {len(actual)} rows match {csv_path} ({len(csv_rows)} rows)",
              sorted(actual) == sorted(expected),
              f"{len(set(actual) ^ set(expected))} differing rows")

    counts = dict(zip(["sales_clean", "inventory_batches", "suppliers", "demand_forecasts",
                       "order_recommendations", "order_plan_daily"], run[3:9]))
    check("workflow run row counts match the files",
          counts == {"sales_clean": len(read_csv(TABLES["sales_clean"][0])),
                     "inventory_batches": len(read_csv(f"data/raw/{inventory_file}")),
                     "suppliers": len(read_csv(TABLES["suppliers"][0])),
                     "demand_forecasts": len(read_csv(TABLES["demand_forecasts"][0])),
                     "order_recommendations": len(read_csv(TABLES["order_recommendations"][0])),
                     "order_plan_daily": len(read_csv(TABLES["order_plan_daily"][0]))})
    stale = []
    for item in run[9].split("; "):
        path, digest = item.split("=")
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            stale.append(path)
    check("source files unchanged since the database was loaded", not stale, f"changed: {stale}")
    conn.close()

    ignored = subprocess.run(["git", "check-ignore", "-q", str(DB)], cwd=ROOT).returncode == 0
    check("database file is ignored by git", ignored)

    width = max(len(n) for n, _, _ in results)
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name:<{width}} {'' if ok else detail}")
    failed = sum(not ok for _, ok, _ in results)
    print(f"\n{len(results) - failed} of {len(results)} checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
