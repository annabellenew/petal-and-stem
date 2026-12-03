"""Change your own MySQL password (run this yourself, in your own terminal).

Reads the current password from .env, asks for the new one twice with hidden
input, and runs ALTER USER CURRENT_USER() on the server. It changes only the
logged-in user's password; it does not create or change any tables, and it
does not write the new password anywhere. Afterwards, put the new password in
.env yourself.

Usage: .venv\\Scripts\\python scripts/change_mysql_password.py
"""
from getpass import getpass

from mysql_config import connect

new = getpass("New MySQL password (hidden): ")
if len(new) < 12:
    raise SystemExit("Use at least 12 characters. Password not changed.")
if getpass("Repeat new password (hidden): ") != new:
    raise SystemExit("The passwords do not match. Password not changed.")

conn = connect()
try:
    with conn.cursor() as cur:
        cur.execute("ALTER USER CURRENT_USER() IDENTIFIED BY %s", (new,))
finally:
    conn.close()

# Prove the new password works before telling the user to update .env.
connect(password=new).close()
print("Password changed and the new password was confirmed.")
print("Now replace MYSQL_PASSWORD in .env with the new password and save the file.")
