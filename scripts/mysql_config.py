"""MySQL connection settings for the optional cloud bonus (never printed or logged).

Settings use the same names everywhere:

    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

Scripts read them from the local .env file; environment variables with the
same names fill any setting that .env leaves blank or lacks (load_settings).
.env wins because Streamlit copies secrets.toml values into the environment,
and those must not silently replace the scripts' settings. The dashboard reads them from Streamlit secrets
(.streamlit/secrets.toml locally, the app's Secrets box on Streamlit Community
Cloud) and passes them to connect(settings=...). The user name and database
name are settings like the others; nothing account-specific is hardcoded.

TLS: the DigitalOcean project CA certificate, ca-certificate.crt in the project
root next to app.py (public, committed with owner approval), is passed as
ssl={"ca": ...} only, as the instructor tested. Do not add ssl_verify_cert or
ssl_verify_identity: PyMySQL then rebuilds the TLS settings from those arguments.
With a CA given, PyMySQL 1.1.1 itself sets verify_mode = CERT_REQUIRED and
check_hostname = True on Python's default context (TLS 1.2 or newer), so the
certificate and host name are always verified. tls_status() additionally
refuses any session that is not encrypted.

The connection is restricted to the assigned database named in MYSQL_DATABASE:
system schemas are refused, and after connecting the server must report that
same database or the connection is closed. LOAD DATA LOCAL INFILE is never
used. Nothing here creates or changes tables.
"""
import os
from pathlib import Path

import pymysql

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
CA_FILE = ROOT / "ca-certificate.crt"  # same file locally and on Streamlit Community Cloud
SYSTEM_SCHEMAS = {"mysql", "information_schema", "performance_schema", "sys"}
REQUIRED = ("MYSQL_HOST", "MYSQL_PORT", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE")


class ConnectionProblem(SystemExit):
    """A connection or settings problem; the message never contains credentials."""

    def __str__(self):
        return str(self.args[0]) if self.args else "MySQL connection problem"


def validate_settings(settings, source):
    """Return a clean settings dict, or raise ConnectionProblem naming blank keys only."""
    clean = {k: str(settings.get(k) or "").strip() for k in REQUIRED}
    missing = [k for k in REQUIRED if not clean[k]]
    if missing:
        raise ConnectionProblem(f"Fill in these {source} values first: {', '.join(missing)}")
    if clean["MYSQL_DATABASE"].lower() in SYSTEM_SCHEMAS:
        raise ConnectionProblem("MYSQL_DATABASE must be your assigned database, not a system schema.")
    return clean


def load_settings():
    """Settings for the scripts and checks: .env first; environment variables fill gaps."""
    settings = {}
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            settings[key.strip()] = value.strip()
    settings.update({k: os.environ[k] for k in REQUIRED
                     if os.environ.get(k) and not settings.get(k)})
    return validate_settings(settings, "environment / .env")


def assigned_database():
    """Name of the assigned database from the settings (for read-only checks)."""
    return load_settings()["MYSQL_DATABASE"]


def ssl_options():
    """The instructor-tested TLS option: the CA file only (absolute path, any working dir)."""
    if not CA_FILE.exists():
        raise ConnectionProblem("ca-certificate.crt was not found next to app.py; "
                                "the connection needs it to verify the server.")
    return {"ca": str(CA_FILE)}


def tls_status(conn):
    """Return (tls_version, cipher) for the session; raise if not encrypted."""
    with conn.cursor() as cur:
        cur.execute("SHOW SESSION STATUS WHERE Variable_name IN ('Ssl_version', 'Ssl_cipher')")
        status = dict(cur.fetchall())
    if not status.get("Ssl_cipher"):
        conn.close()
        raise ConnectionProblem("FAIL: the MySQL session is not encrypted.")
    return status.get("Ssl_version"), status.get("Ssl_cipher")


def connect(password=None, settings=None, autocommit=False):
    """Open a verified TLS connection to the assigned database (MYSQL_DATABASE).

    settings: a dict from Streamlit secrets (validated here); default: the .env file.
    """
    s = validate_settings(settings, "Streamlit secrets") if settings is not None else load_settings()
    try:
        conn = pymysql.connect(
            host=s["MYSQL_HOST"],
            port=int(s["MYSQL_PORT"]),
            user=s["MYSQL_USER"],
            password=password if password is not None else s["MYSQL_PASSWORD"],
            database=s["MYSQL_DATABASE"],
            connect_timeout=10,
            charset="utf8mb4",
            ssl=ssl_options(),      # CA only; no ssl_verify_* arguments (see module notes)
            local_infile=False,     # LOAD DATA LOCAL INFILE is disabled on the class server
            autocommit=autocommit,  # migration: commit only after verification
        )
        tls_status(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT DATABASE()")
            current = cur.fetchone()[0]
        if current != s["MYSQL_DATABASE"]:
            conn.close()
            raise ConnectionProblem("FAIL: the session is not using the assigned database.")
        return conn
    except pymysql.err.OperationalError as exc:
        text = str(exc.args[-1:])
        if "SSL" in text or "CERTIFICATE" in text.upper():
            raise ConnectionProblem("Connection refused: the server certificate or host name "
                                    "could not be verified with ca-certificate.crt.")
        # Report the MySQL error code and a generic reason only; the message
        # can echo the user name or host, so it is not printed.
        code = exc.args[0] if exc.args else "?"
        reasons = {
            1045: "access denied (check the user name and password)",
            1044: "access to the database was denied",
            1049: "the database does not exist",
            2003: "cannot reach the server (check the host, port, network or VPN)",
            2005: "unknown host name",
        }
        raise ConnectionProblem(f"Connection failed: MySQL error {code}, "
                                f"{reasons.get(code, 'see the instructor setup notes')}.")
