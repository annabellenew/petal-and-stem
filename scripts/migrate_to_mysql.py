"""Copy the verified local SQLite database to the assigned cloud MySQL database.

Owner-approved one-time migration (optional cloud bonus).

Safety:
  - Connects only to the assigned database (MYSQL_DATABASE setting), over TLS
    with the server certificate and host name verified.
  - Opens SQLite read-only; the local database is never changed.
  - Stops without changing MySQL if any of the seven tables already exists
    (it never drops, truncates or overwrites existing tables).
  - Creates the tables from the same SCHEMA as scripts/update_database.py
    (same columns, types, NOT NULL and primary keys), then loads all rows in
    one transaction and compares every record with SQLite before COMMIT.
    If anything fails, the rows are rolled back and the tables this run
    created are dropped again, leaving MySQL as it was.
  - Prints and logs no credentials.

Instructor's database loading guide (checked before connecting, see
check_schema and the statements below):
  - LOAD DATA LOCAL INFILE is disabled: not used; the connection is opened
    with local_infile=False.
  - Every table must have a primary key: check_schema stops if one is missing.
  - Tables are explicitly created with data types: CREATE TABLE with only
    VARCHAR(n), INTEGER, DECIMAL(10,2) and DATE columns, all NOT NULL.
  - Data is loaded with parameterized INSERT statements (%s placeholders,
    values passed separately); no values are written into the SQL text.
  - Existing tables are never replaced: plain CREATE TABLE (no IF NOT EXISTS,
    no DROP/TRUNCATE/REPLACE of existing tables); the script stops if any
    table already exists. The only DROP is the clean-up of tables this same
    run created, when the run fails before COMMIT.

    .venv\\Scripts\\python scripts/migrate_to_mysql.py
"""
import re
import sqlite3
import sys
from decimal import Decimal

import pymysql

from mysql_config import assigned_database, connect, tls_status
from update_database import DB, SCHEMA

sys.path.insert(0, str(DB.parent.parent / "checks"))
from verify_mysql import compare_all  # noqa: E402


ALLOWED_TYPE = re.compile(r"^(VARCHAR\(\d+\)|INTEGER|DECIMAL\(10,2\)|DATE)$")


def check_schema():
    """Stop before connecting if a table breaks the loading guide."""
    problems = []
    for table, spec in SCHEMA.items():
        names = [c[0] for c in spec["columns"]]
        if not spec.get("key"):
            problems.append(f"{table} has no primary key")
        problems += [f"{table}.{k} primary key column missing" for k in spec["key"] if k not in names]
        problems += [f"{table}.{n} has unsupported type {t}" for n, t, _ in spec["columns"]
                     if not ALLOWED_TYPE.match(t)]
    if problems:
        raise SystemExit("STOPPED before connecting: " + "; ".join(problems))


def mysql_ddl(table):
    spec = SCHEMA[table]
    cols = [f"  `{name}` {sql_type} NOT NULL" for name, sql_type, _ in spec["columns"]]
    cols.append(f"  PRIMARY KEY ({', '.join(f'`{k}`' for k in spec['key'])})")
    return (f"CREATE TABLE `{table}` (\n" + ",\n".join(cols) +
            "\n) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_bin")


def mysql_value(value, sql_type):
    if sql_type.startswith("DECIMAL"):
        d = Decimal(str(value))
        if d != d.quantize(Decimal("0.01")):
            raise ValueError(f"value {value} has more than 2 decimal places")
        return d
    return value


def main():
    check_schema()
    lite = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    data = {}
    for table, spec in SCHEMA.items():
        cols = spec["columns"]
        rows = lite.execute(f"SELECT {', '.join(c[0] for c in cols)} FROM {table}").fetchall()
        data[table] = [tuple(mysql_value(v, c[1]) for v, c in zip(r, cols)) for r in rows]

    conn = connect()
    created = []
    try:
        version, cipher = tls_status(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT DATABASE()")
            if cur.fetchone()[0] != assigned_database():
                print("STOPPED: not connected to the assigned database. Nothing changed.")
                return 2
            print(f"Connected to the assigned database over {version} ({cipher}), certificate verified")
            cur.execute("SHOW TABLES")
            existing = sorted(r[0] for r in cur.fetchall())
            clash = [t for t in SCHEMA if t in existing]
            print(f"Existing tables before migration: {', '.join(existing) or '(none)'}")
            if clash:
                print(f"STOPPED: these tables already exist and were not touched: {', '.join(clash)}."
                      " Ask the owner before replacing them.")
                return 2

            for table in SCHEMA:  # DDL auto-commits in MySQL
                cur.execute(mysql_ddl(table))
                created.append(table)
            print(f"Created {len(created)} tables")

            conn.begin()
            for table, rows in data.items():
                cols = [c[0] for c in SCHEMA[table]["columns"]]
                cur.executemany(f"INSERT INTO `{table}` ({', '.join(f'`{c}`' for c in cols)}) "
                                f"VALUES ({', '.join(['%s'] * len(cols))})", rows)
            print("Verification inside the transaction:")
            failures = compare_all(lite, cur)
            if failures:
                raise RuntimeError(f"{failures} verification check(s) failed")
            conn.commit()
            print("COMMITTED: MySQL now holds an identical copy of the verified SQLite data.")
            return 0
    except Exception as error:  # roll back rows, then remove only what this run created
        # MySQL messages can contain the user name, so only the error code is shown.
        reason = (f"MySQL error {error.args[0]}" if isinstance(error, pymysql.MySQLError)
                  else f"{type(error).__name__}: {error}")
        print(f"MIGRATION FAILED: {reason}")
        left = list(created)
        try:
            conn.rollback()
            with conn.cursor() as cur:
                for table in reversed(created):
                    cur.execute(f"DROP TABLE `{table}`")  # created by this run, never pre-existing
                    left.remove(table)
        except Exception:
            pass
        if left:
            print(f"CLEAN-UP INCOMPLETE: tables created by this run remain: {', '.join(left)}. "
                  "Tell the owner; do not rerun until they are reviewed.")
        else:
            print("MySQL restored to its previous state (no tables from this run remain).")
        return 1
    finally:
        conn.close()
        lite.close()


if __name__ == "__main__":
    sys.exit(main())
