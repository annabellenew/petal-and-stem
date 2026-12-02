"""Load verified Petal & Stem results into the local SQLite database.

Database: data/petal_and_stem.db (excluded from GitHub by .gitignore: *.db)

Steps (Decision 53):
  1. Run the verification scripts (cleaned data, forecast, orders) and check
     that the inputs describe the same sales data date. If anything fails,
     stop with exit code 2 and leave the database unchanged.
  2. In one transaction, replace the records for this data date (and the
     full cleaned history and supplier terms) using DELETE + INSERT keyed on
     each table's primary key, so repeated runs never create duplicates.
  3. Compare every loaded table with its CSV inside the transaction. Any
     mismatch rolls the whole update back, so previously verified results
     stay in place.

Portability: the schema uses standard SQL types (VARCHAR, INTEGER, DECIMAL,
DATE) and only CREATE TABLE, DELETE, INSERT, and SELECT, so it can be
re-created in MySQL. In SQLite, DATE values are stored as ISO text and
DECIMAL values with numeric affinity. For MySQL, change the "?" parameter
placeholders to "%s" and use a MySQL connector.

    python scripts/update_database.py
"""

import argparse
import csv
import hashlib
import sqlite3
import subprocess
import sys
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "petal_and_stem.db"
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean" / "sales_clean.csv"
PROCESSED = ROOT / "data" / "clean" / "processed_files.csv"
SUPPLIERS = RAW / "suppliers.csv"
FORECAST = ROOT / "output" / "demand_forecast.csv"
ORDERS = ROOT / "output" / "order_recommendations.csv"
DAILY = ROOT / "output" / "order_plan_daily.csv"

CHECKS = ["checks/validate_clean_data.py", "checks/verify_forecast.py", "checks/verify_orders.py"]

# table -> list of (db column, SQL type, csv column). Primary keys listed separately.
SCHEMA = {
    "sales_clean": {
        "columns": [
            ("sale_date", "DATE", "date"), ("flower_type", "VARCHAR(20)", "flower_type"),
            ("bunches_sold", "INTEGER", "bunches_sold"), ("stockout", "VARCHAR(7)", "stockout"),
            ("recorded_date", "DATE", "recorded_date"),
            ("late_arriving", "VARCHAR(3)", "late_arriving"), ("days_late", "INTEGER", "days_late"),
            ("outlier_flag", "VARCHAR(3)", "outlier_flag"),
            ("review_status", "VARCHAR(60)", "review_status"),
            ("use_for_forecast", "VARCHAR(3)", "use_for_forecast"),
            ("source_file", "VARCHAR(100)", "source_file"),
            ("source_line", "INTEGER", "source_line"),
        ],
        "key": ["sale_date", "flower_type"],
    },
    "inventory_batches": {
        "columns": [
            ("snapshot_date", "DATE", "snapshot_date"), ("batch_id", "VARCHAR(40)", "batch_id"),
            ("flower_type", "VARCHAR(20)", "flower_type"),
            ("available_bunches", "INTEGER", "available_bunches"),
            ("received_date", "DATE", "received_date"),
            ("expiration_date", "DATE", "expiration_date"),
            ("source_file", "VARCHAR(100)", None),
        ],
        "key": ["snapshot_date", "batch_id"],
    },
    "suppliers": {
        "columns": [
            ("flower_type", "VARCHAR(20)", "flower_type"), ("pack_size", "INTEGER", "pack_size"),
            ("lead_time_days", "INTEGER", "lead_time_days"),
            ("cost_per_bunch", "DECIMAL(10,2)", "cost_per_bunch"),
            ("shelf_life_days", "INTEGER", "shelf_life_days"),
        ],
        "key": ["flower_type"],
    },
    "demand_forecasts": {
        "columns": [
            ("history_end_date", "DATE", "history_end_date"),
            ("forecast_date", "DATE", "forecast_date"), ("flower_type", "VARCHAR(20)", "flower_type"),
            ("weekday", "VARCHAR(10)", "weekday"),
            ("forecast_bunches", "DECIMAL(10,2)", "forecast_bunches"),
            ("method", "VARCHAR(60)", "method"), ("fallback_used", "VARCHAR(3)", "fallback_used"),
            ("observations_used", "INTEGER", "observations_used"),
            ("observations", "VARCHAR(1000)", "observations"),
            ("excluded_observations", "VARCHAR(1000)", "excluded_observations"),
        ],
        "key": ["history_end_date", "forecast_date", "flower_type"],
    },
    "order_recommendations": {
        "columns": [
            ("history_end_date", "DATE", "history_end_date"),
            ("flower_type", "VARCHAR(20)", "flower_type"),
            ("snapshot_date", "DATE", "snapshot_date"),
            ("forecast_start", "DATE", "forecast_start"), ("forecast_end", "DATE", "forecast_end"),
            ("forecast_demand_7d", "DECIMAL(10,2)", "forecast_demand_7d"),
            ("current_inventory", "DECIMAL(10,2)", "current_inventory"),
            ("expired_at_snapshot", "DECIMAL(10,2)", "expired_at_snapshot"),
            ("usable_inventory", "DECIMAL(10,2)", "usable_inventory"),
            ("existing_stock_sold", "DECIMAL(10,2)", "existing_stock_sold"),
            ("expected_waste_existing", "DECIMAL(10,2)", "expected_waste_existing"),
            ("waste_detail", "VARCHAR(1000)", "waste_detail"),
            ("order_date", "DATE", "order_date"), ("lead_time_days", "INTEGER", "lead_time_days"),
            ("delivery_date", "DATE", "delivery_date"),
            ("pre_delivery_demand", "DECIMAL(10,2)", "pre_delivery_demand"),
            ("pre_delivery_shortage", "DECIMAL(10,2)", "pre_delivery_shortage"),
            ("pre_delivery_shortage_days", "VARCHAR(200)", "pre_delivery_shortage_days"),
            ("shelf_life_days", "INTEGER", "shelf_life_days"),
            ("new_stock_last_usable_date", "DATE", "new_stock_last_usable_date"),
            ("covered_demand_after_delivery", "DECIMAL(10,2)", "covered_demand_after_delivery"),
            ("post_delivery_need", "DECIMAL(10,2)", "post_delivery_need"),
            ("shelf_life_gap_demand", "DECIMAL(10,2)", "shelf_life_gap_demand"),
            ("pack_size", "INTEGER", "pack_size"),
            ("recommended_packs", "INTEGER", "recommended_packs"),
            ("recommended_bunches", "INTEGER", "recommended_bunches"),
            ("pack_rounding_excess", "DECIMAL(10,2)", "pack_rounding_excess"),
            ("expected_waste_new_order", "DECIMAL(10,2)", "expected_waste_new_order"),
            ("expected_waste_total", "DECIMAL(10,2)", "expected_waste_total"),
            ("carryover_after_horizon", "DECIMAL(10,2)", "carryover_after_horizon"),
            ("remaining_shortage_after_order", "DECIMAL(10,2)", "remaining_shortage_after_order"),
            ("next_order_date", "DATE", "next_order_date"),
            ("next_delivery_date", "DATE", "next_delivery_date"),
            ("days_between_cycles", "INTEGER", "days_between_cycles"),
            ("cost_per_bunch", "DECIMAL(10,2)", "cost_per_bunch"),
            ("estimated_order_cost", "DECIMAL(10,2)", "estimated_order_cost"),
            ("flags", "VARCHAR(2000)", "flags"),
        ],
        "key": ["history_end_date", "flower_type"],
    },
    "order_plan_daily": {
        "columns": [
            ("history_end_date", "DATE", None),
            ("flower_type", "VARCHAR(20)", "flower_type"), ("plan_date", "DATE", "date"),
            ("scenario", "VARCHAR(30)", "scenario"),
            ("forecast_demand", "DECIMAL(10,2)", "forecast_demand"),
            ("served_existing", "DECIMAL(10,2)", "served_existing"),
            ("served_new", "DECIMAL(10,2)", "served_new"),
            ("unmet_demand", "DECIMAL(10,2)", "unmet_demand"),
            ("wasted_end_of_day", "DECIMAL(10,2)", "wasted_end_of_day"),
            ("stock_end_of_day", "DECIMAL(10,2)", "stock_end_of_day"),
        ],
        "key": ["history_end_date", "flower_type", "plan_date", "scenario"],
    },
    "workflow_runs": {
        "columns": [
            ("run_id", "VARCHAR(40)", None), ("history_end_date", "DATE", None),
            ("sales_file", "VARCHAR(100)", None), ("inventory_file", "VARCHAR(100)", None),
            ("loaded_at", "VARCHAR(19)", None), ("status", "VARCHAR(20)", None),
            ("sales_clean_rows", "INTEGER", None), ("inventory_rows", "INTEGER", None),
            ("supplier_rows", "INTEGER", None), ("forecast_rows", "INTEGER", None),
            ("order_rows", "INTEGER", None), ("daily_plan_rows", "INTEGER", None),
            ("total_order_cost", "DECIMAL(10,2)", None),
            ("verification_summary", "VARCHAR(1000)", None),
            ("source_checksums", "VARCHAR(2000)", None),
        ],
        "key": ["run_id"],
    },
}


class Stop(Exception):
    pass


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ddl(table):
    spec = SCHEMA[table]
    cols = [f"    {name} {sql_type} NOT NULL" for name, sql_type, _ in spec["columns"]]
    cols.append(f"    PRIMARY KEY ({', '.join(spec['key'])})")
    return f"CREATE TABLE IF NOT EXISTS {table} (\n" + ",\n".join(cols) + "\n)"


def normalize(value, sql_type):
    """Canonical text form for comparing database and CSV values."""
    if value is None:
        return None
    if sql_type.startswith("DECIMAL"):
        return str(Decimal(str(value)).quantize(Decimal("0.01")))
    if sql_type == "INTEGER":
        return str(int(value))
    return str(value)


def run_checks():
    summary = []
    for script in CHECKS:
        proc = subprocess.run([sys.executable, str(ROOT / script)], capture_output=True, text=True,
                              cwd=ROOT)
        last = (proc.stdout.strip().splitlines() or ["(no output)"])[-1]
        if proc.returncode != 0:
            raise Stop(f"{script} failed: {last}")
        summary.append(f"{Path(script).stem}: {last}")
    return summary


def prepare_rows(history_end, inventory_path, extra):
    """Return {table: list of tuples in column order} built from the CSV files."""
    sources = {
        "sales_clean": read_csv(CLEAN),
        "inventory_batches": read_csv(inventory_path),
        "suppliers": read_csv(SUPPLIERS),
        "demand_forecasts": read_csv(FORECAST),
        "order_recommendations": read_csv(ORDERS),
        "order_plan_daily": read_csv(DAILY),
    }
    fixed = {"inventory_batches": {"source_file": inventory_path.name},
             "order_plan_daily": {"history_end_date": history_end}}
    out = {}
    for table, rows in sources.items():
        cols = SCHEMA[table]["columns"]
        out[table] = [tuple(row[csv_col] if csv_col else fixed[table][name]
                            for name, _, csv_col in cols) for row in rows]
    out["workflow_runs"] = [tuple(extra[name] for name, _, _ in SCHEMA["workflow_runs"]["columns"])]
    return out


def scope(table, history_end, snapshot, run_id):
    """WHERE clause and parameters for the records this update replaces."""
    if table in ("sales_clean", "suppliers"):
        return "", ()  # complete current versions
    if table == "inventory_batches":
        return " WHERE snapshot_date = ?", (snapshot,)
    if table == "workflow_runs":
        return " WHERE run_id = ?", (run_id,)
    return " WHERE history_end_date = ?", (history_end,)


def compare(conn, table, expected, where, params):
    cols = SCHEMA[table]["columns"]
    names = ", ".join(c[0] for c in cols)
    actual = conn.execute(f"SELECT {names} FROM {table}{where}", params).fetchall()
    norm = lambda rows: sorted(tuple(normalize(v, c[1]) for v, c in zip(r, cols)) for r in rows)
    if norm(actual) != norm(expected):
        raise Stop(f"post-load comparison failed for {table}: "
                   f"{len(actual)} rows in database, {len(expected)} expected")


def main():
    parser = argparse.ArgumentParser(description="Load verified results into SQLite.")
    parser.add_argument("--db", type=Path, default=DB)
    args = parser.parse_args()

    try:
        verification = run_checks()

        forecast = read_csv(FORECAST)
        orders = read_csv(ORDERS)
        history_end = forecast[0]["history_end_date"]
        clean_end = max(r["date"] for r in read_csv(CLEAN))
        if {r["history_end_date"] for r in forecast} != {history_end} \
                or {r["history_end_date"] for r in orders} != {history_end} \
                or clean_end != history_end:
            raise Stop("cleaned history, forecast, and orders do not share one sales data date")
        snapshot = orders[0]["snapshot_date"]
        matches = [p for p in sorted(RAW.glob("inventory*.csv"))
                   if {r["snapshot_date"] for r in read_csv(p)} == {snapshot}]
        if len(matches) != 1:
            raise Stop(f"expected one inventory snapshot dated {snapshot}, found {len(matches)}")
        inventory_path = matches[0]
        processed = read_csv(PROCESSED)

        sources = [CLEAN, inventory_path, SUPPLIERS, FORECAST, ORDERS, DAILY]
        run_id = f"run-{history_end}"
        extra = {
            "run_id": run_id, "history_end_date": history_end,
            "sales_file": processed[-1]["file_name"], "inventory_file": inventory_path.name,
            "loaded_at": datetime.now().isoformat(timespec="seconds"), "status": "verified",
            "sales_clean_rows": len(read_csv(CLEAN)), "inventory_rows": len(read_csv(inventory_path)),
            "supplier_rows": len(read_csv(SUPPLIERS)), "forecast_rows": len(forecast),
            "order_rows": len(orders), "daily_plan_rows": len(read_csv(DAILY)),
            "total_order_cost": str(sum(Decimal(r["estimated_order_cost"]) for r in orders)),
            "verification_summary": " | ".join(verification),
            "source_checksums": "; ".join(f"{p.relative_to(ROOT).as_posix()}={sha256(p)}"
                                          for p in sources),
        }
        rows = prepare_rows(history_end, inventory_path, extra)
    except Stop as stop:
        print(f"DATABASE NOT UPDATED: {stop}")
        return 2

    args.db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(args.db, isolation_level=None)
    try:
        for table in SCHEMA:
            conn.execute(ddl(table))
        conn.execute("BEGIN")
        counts = {}
        for table, table_rows in rows.items():
            where, params = scope(table, history_end, snapshot, run_id)
            conn.execute(f"DELETE FROM {table}{where}", params)
            cols = [c[0] for c in SCHEMA[table]["columns"]]
            conn.executemany(f"INSERT INTO {table} ({', '.join(cols)}) "
                             f"VALUES ({', '.join('?' for _ in cols)})", table_rows)
            compare(conn, table, table_rows, where, params)
            counts[table] = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        conn.execute("COMMIT")
    except (Stop, sqlite3.Error) as error:
        conn.execute("ROLLBACK")
        conn.close()
        print(f"DATABASE NOT UPDATED (rolled back): {error}")
        return 2
    conn.close()

    print(f"Database updated: {args.db}")
    print(f"Run {run_id} (sales data through {history_end}, inventory {inventory_path.name})")
    for line in verification:
        print(f"  pre-check  {line}")
    for table, n in counts.items():
        print(f"  {table:<22} {n:>4} rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())
