"""Verify the cloud MySQL connection (read-only).

Runs only: SELECT USER(), DATABASE(). Prints no password.
Usage: .venv\\Scripts\\python checks/check_mysql_connection.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from mysql_config import assigned_database, connect, tls_status  # noqa: E402

conn = connect()
try:
    version, cipher = tls_status(conn)
    print(f"TLS:        {version}, {cipher} (server certificate and host name verified)")
    with conn.cursor() as cur:
        cur.execute("SELECT USER(), DATABASE()")
        user, database = cur.fetchone()
finally:
    conn.close()

print(f"USER():     {user}")
print(f"DATABASE(): {database}")
if database != assigned_database():
    raise SystemExit("FAIL: not connected to the assigned database (MYSQL_DATABASE).")
print("PASS: connected to the assigned database (MYSQL_DATABASE).")
