"""Report & Dashboard Studio (server) by Dinesh AI Academy: a read-only MCP server that turns data in
SAP HANA, PostgreSQL, SQL Server, MySQL / MariaDB, Oracle, SQLite (or any SQLAlchemy database) into HTML dashboards,
Excel / CSV reports, saves them as re-runnable report specs, and publishes them to OneDrive or SharePoint for a daily
refresh. Python only, written with the MCP Python SDK + SQLAlchemy. https://dineshaiacademy.com

Every SQL statement this server sends is a single SELECT / WITH. There is no tool that can change data in a database.

24 tools, in six groups (names are what Claude sees):
  Connection  list_connections · test_connection · show_config
  Explore     list_schemas · list_tables · describe_table · get_sample_data · search_columns
  Data        run_query · export_query
  Build       list_templates · build_dashboard · preview_dashboard_spec
  Reports     save_report · list_reports · get_report · refresh_report · refresh_all_reports
  Publish     publish_file · test_microsoft365 · list_published_files
  Schedule    get_refresh_schedule · write_refresh_env_template · show_refresh_log

Claude Desktop (extension) or Claude Code / Cowork (plugin) start this over stdio. A scheduler (Windows Task Scheduler,
cron, launchd) runs the same file with --refresh-all for the unattended daily refresh.
"""
import csv
import datetime as dt
import decimal
import html
import importlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from mcp.server.mcpserver import MCPServer  # mcp 2.x (was FastMCP in 1.x)
from mcp.server.mcpserver.exceptions import ToolError  # message reaches Claude; other exceptions are hidden

_PRODUCT = "Report & Dashboard Studio"
_VERSION = "1.0.2"
_WHERE = "Claude Desktop > Settings > Extensions > Report & Dashboard Studio > Configure (or the plugin's env settings)"
_RESTART = "quit Claude completely and open it again"
HERE = Path(__file__).resolve().parent
LIB = HERE / "lib"  # on-demand database drivers are installed here
MAX_ROWS = 200  # rows returned to Claude per query
REPORT_MAX_ROWS = 50_000  # rows a report section may read
CHART_JS = "https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"

# ---------------------------------------------------------------------------------------------- drivers
# db type -> (SQLAlchemy drivername, default port, import that proves the driver is there, pip pins)
# Only PyMySQL and SQLite ship with the bundle. The rest are fetched once, on first use, from PyPI: that keeps the
# bundle small, and SAP's hdbcli stays under SAP's own license, which the user accepts by installing it.
DRIVERS = {
    "postgres": ("postgresql+psycopg", 5432, "psycopg", ["psycopg[binary]==3.3.9"]),
    "mysql": ("mysql+pymysql", 3306, "pymysql", []),
    "mariadb": ("mariadb+pymysql", 3306, "pymysql", []),
    "sqlserver": ("mssql+pymssql", 1433, "pymssql", ["pymssql==2.4.6"]),
    "oracle": ("oracle+oracledb", 1521, "oracledb", ["oracledb==26.2.0"]),
    "hana": ("hana+hdbcli", 443, "sqlalchemy_hana", ["hdbcli==2.30.32", "sqlalchemy-hana==5.0.0"]),
    "sqlite": ("sqlite+pysqlite", 0, "sqlite3", []),
}
ALIASES = {"postgresql": "postgres", "pg": "postgres", "mssql": "sqlserver", "sql server": "sqlserver",
           "azuresql": "sqlserver", "azure sql": "sqlserver", "sap hana": "hana", "saphana": "hana",
           "hana cloud": "hana", "oracledb": "oracle", "maria": "mariadb"}
_ENV_KEYS = ("RDS_DB_TYPE", "RDS_DB_HOST", "RDS_DB_PORT", "RDS_DB_NAME", "RDS_DB_USER", "RDS_DB_PASSWORD",
             "RDS_DB_SCHEMA", "RDS_DB_URL", "RDS_DB_ENCRYPT", "RDS_CONNECTIONS_FILE", "RDS_HOME", "RDS_PUBLISH_TO",
             "RDS_M365_TENANT_ID", "RDS_M365_CLIENT_ID", "RDS_M365_CLIENT_SECRET")
_SECRET_KEYS = ("RDS_DB_PASSWORD", "RDS_M365_CLIENT_SECRET", "RDS_DB_URL")


def _clean_env() -> None:
    """Blank values and still-unfilled "${user_config.x}" / "${VAR}" placeholders count as not set. Quotes and spaces
    around values are dropped (never from a password or secret)."""
    for key in _ENV_KEYS:
        value = os.environ.get(key) or ""
        if key not in _SECRET_KEYS:
            value = value.strip()
            if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
                value = value[1:-1].strip()
        if not value.strip() or value.lstrip().startswith("${"):
            os.environ.pop(key, None)
        else:
            os.environ[key] = value


def _load_env_file(path: Path) -> None:
    """KEY=VALUE lines (refresh.env) for the unattended refresh. Never overrides a variable that is already set."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


def _flag(key: str, default: bool = True) -> bool:
    value = (os.environ.get(key) or "").strip().lower()
    return True if value in ("true", "yes", "1", "on") else False if value in ("false", "no", "0", "off") else default


def _home() -> Path:
    home = Path(os.environ.get("RDS_HOME") or Path.home() / "ReportDashboardStudio").expanduser()
    for sub in ("reports", "output", "templates", "logs"):
        (home / sub).mkdir(parents=True, exist_ok=True)
    return home


def _ensure_driver(kind: str) -> None:
    """Import the driver for this database type, installing its pinned packages once if they are missing."""
    _, _, module, pins = DRIVERS[kind]
    try:
        importlib.import_module(module)
        return
    except ModuleNotFoundError:
        if not pins:
            raise ToolError(f"The Python driver '{module}' is missing. Reinstall {_PRODUCT}.") from None
    LIB.mkdir(exist_ok=True)
    note = " (SAP Developer License Agreement)" if kind == "hana" else ""
    print(f"Installing {', '.join(pins)}{note} ...", file=sys.stderr)
    if importlib.util.find_spec("pip"):
        cmd = [sys.executable, "-m", "pip", "install", "--quiet", "--target", str(LIB), *pins]
    elif shutil.which("uv"):  # uv-made environments (the plugin) have no pip
        cmd = [shutil.which("uv"), "pip", "install", "--quiet", "--python", sys.executable, "--target", str(LIB), *pins]
    else:
        raise ToolError(f"The {kind} driver is missing and neither pip nor uv is available. Run: "
                        f"{sys.executable} -m pip install {' '.join(pins)}")
    pip = subprocess.run(cmd, capture_output=True, text=True)
    if pip.returncode:
        raise ToolError(f"Could not install the {kind} driver ({', '.join(pins)}). It needs internet and pip. Run: "
                        f"{sys.executable} -m pip install {' '.join(pins)}\n{pip.stderr[-400:]}")
    if str(LIB) not in sys.path:
        sys.path.insert(0, str(LIB))
    importlib.invalidate_caches()
    importlib.import_module(module)


if LIB.is_dir() and str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

import sqlalchemy as sa  # noqa: E402  (after LIB is on the path, so drivers installed there are found)
from sqlalchemy.engine import URL  # noqa: E402

# ---------------------------------------------------------------------------------------------- connections
_engines: dict[str, "sa.Engine"] = {}
_kinds: dict[str, str] = {}


def _kind(value: str) -> str:
    v = (value or "").strip().lower()
    v = ALIASES.get(v, v)
    if v not in DRIVERS:
        raise ToolError(f"Unknown database type '{value}'. Use one of: {', '.join(DRIVERS)} (or give a full "
                        "SQLAlchemy URL).")
    return v


def _connections() -> dict[str, dict]:
    """All named connections: 'default' from the RDS_DB_* settings, plus any in the connections file."""
    found: dict[str, dict] = {}
    if os.environ.get("RDS_DB_URL") or os.environ.get("RDS_DB_TYPE"):
        found["default"] = {
            "url": os.environ.get("RDS_DB_URL", ""), "type": os.environ.get("RDS_DB_TYPE", ""),
            "host": os.environ.get("RDS_DB_HOST", ""), "port": os.environ.get("RDS_DB_PORT", ""),
            "database": os.environ.get("RDS_DB_NAME", ""), "user": os.environ.get("RDS_DB_USER", ""),
            "password": os.environ.get("RDS_DB_PASSWORD", ""), "schema": os.environ.get("RDS_DB_SCHEMA", ""),
            "encrypt": _flag("RDS_DB_ENCRYPT", True)}
    path = os.environ.get("RDS_CONNECTIONS_FILE") or str(_home() / "connections.json")
    p = Path(path).expanduser()
    if p.is_file():
        try:
            extra = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            raise ToolError(f"{p} is not valid JSON: {e}") from e
        for name, cfg in (extra or {}).items():
            if isinstance(cfg, dict):
                cfg = dict(cfg)
                if cfg.get("password_env"):
                    cfg["password"] = os.environ.get(cfg["password_env"], "")
                if cfg.get("url_env"):
                    cfg["url"] = os.environ.get(cfg["url_env"], "")
                found[name] = cfg
    return found


def _url(cfg: dict) -> tuple["URL | str", dict, str]:
    """(SQLAlchemy URL, connect_args, db type) for one connection config."""
    if cfg.get("url"):
        url = sa.make_url(cfg["url"])
        backend = url.get_backend_name()
        kind = {"postgresql": "postgres", "mssql": "sqlserver"}.get(backend, backend)
        if kind in DRIVERS:
            _ensure_driver(kind)
        return url, {}, kind
    kind = _kind(cfg.get("type", ""))
    drivername, default_port, _, _ = DRIVERS[kind]
    _ensure_driver(kind)
    if kind == "sqlite":
        return URL.create(drivername, database=str(Path(cfg.get("database") or ":memory:").expanduser())), {}, kind
    missing = [label for key, label in (("host", "the host"), ("user", "the user name"), ("password", "the password"))
               if not cfg.get(key)]
    if missing:
        raise ToolError(f"{_PRODUCT} is not set up yet: {', '.join(missing)} not entered. Tell the user to open "
                        f"{_WHERE}, enter the database type, host, a read-only user and its password, save, and try "
                        f"again. If this message stays, {_RESTART}.")
    host = re.sub(r"^[a-z][a-z0-9+.-]*://", "", str(cfg["host"]), flags=re.I).split("/")[0]
    port = int(float(cfg.get("port") or default_port))
    query, args = {}, {}
    database = cfg.get("database") or None
    encrypt = cfg.get("encrypt", True) not in (False, "false", "0", 0)
    if kind == "oracle" and database:
        query, database = {"service_name": database}, None
    if kind == "hana":
        args = {"encrypt": encrypt, "sslValidateCertificate": encrypt}
        if cfg.get("schema"):
            args["currentSchema"] = cfg["schema"]
    if kind == "postgres" and encrypt:
        query = {"sslmode": "prefer"}
    return URL.create(drivername, username=cfg["user"], password=cfg["password"], host=host, port=port,
                      database=database, query=query), args, kind


def _engine(name: str = "default") -> tuple["sa.Engine", dict]:
    conns = _connections()
    name = name or "default"
    if name not in conns:
        if not conns:
            raise ToolError(f"{_PRODUCT} is not set up yet: no database connection. Tell the user to open {_WHERE} "
                            "and enter the database type, host, read-only user and password, or add named "
                            "connections to connections.json (see list_connections).")
        raise ToolError(f"No connection named '{name}'. Available: {', '.join(conns)}.")
    cfg = conns[name]
    if name not in _engines:
        url, args, kind = _url(cfg)
        _engines[name] = sa.create_engine(url, connect_args=args, pool_pre_ping=True, pool_size=2, max_overflow=2) \
            if kind != "sqlite" else sa.create_engine(url)
        _kinds[name] = kind
    return _engines[name], cfg


_CONNECT_HINTS = (
    (("password authentication failed", "authentication failed", "access denied", "login failed",
      "invalid user name or password", "ora-01017"),
     "The user name or password was rejected. Check both in {where}. Passwords are case-sensitive."),
    (("does not exist", "unknown database", "cannot open database", "ora-12514", "invalid schema name"),
     "The database, service name or schema does not exist, or this user cannot see it. Check the database name."),
    (("certificate", "ssl", "tls", "handshake"),
     "The TLS certificate was not accepted. For a self-signed on-premise server turn off encryption validation; for a "
     "cloud database keep it on and check this computer's date and time."),
    (("refused", "no connection could be made", "ora-12541"),
     "Nothing is listening at that address: the database is not running or the port is wrong."),
    (("could not translate host name", "name or service not known", "getaddrinfo", "unknown host", "nodename",
      "no such host", "temporary failure in name resolution"),
     "The host name can't be found. Check its spelling (no https://)."),
    (("timed out", "timeout", "unreachable", "no route"),
     "No answer from the server. Check the network / VPN, and that this computer's IP address is on the database's "
     "allowed list (firewall)."),
    (("permission denied", "insufficient privilege", "not authorized", "ora-01031"),
     "The login works, but this user may not read that object. Ask the database administrator for SELECT rights."),
)


def _explain(e: Exception) -> str:
    text = str(getattr(e, "orig", None) or e)
    low = text.lower()
    hint = next((h for words, h in _CONNECT_HINTS if any(w in low for w in words)),
                "Check the SQL and the connection settings in {where}.")
    return f"{hint.format(where=_WHERE)} Detail: {text.strip()[:500]}"


# ---------------------------------------------------------------------------------------------- read-only guard
_WRITE_WORDS = ("INSERT", "UPDATE", "DELETE", "MERGE", "UPSERT", "DROP", "ALTER", "CREATE", "TRUNCATE",
                "GRANT", "REVOKE", "EXEC", "EXECUTE", "CALL", "COPY", "LOCK", "VACUUM", "ATTACH", "DETACH", "PRAGMA")


def _strip_comments(sql: str) -> str:
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"--[^\n]*", " ", sql).strip()


def _strip_literals(sql: str) -> str:
    """Remove string literals and quoted identifiers so keyword checks only see SQL words."""
    return re.sub(r"'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|`[^`]*`|\[[^\]]*\]", " ", sql)


def _read_only_sql(sql: str) -> str:
    """The cleaned statement if it is a single read-only SELECT / WITH; otherwise a ToolError that tells Claude why."""
    cleaned = _strip_comments(sql or "").rstrip(";").strip()
    bare = _strip_literals(cleaned)
    if ";" in bare:
        raise ToolError("Only one statement is allowed.")
    first_word = bare.split(None, 1)[0].upper() if bare.strip() else ""
    if first_word not in ("SELECT", "WITH"):
        raise ToolError("Only read-only SELECT / WITH queries are allowed by this server.")
    words = set(re.findall(r"[A-Za-z_]+", bare.upper()))
    bad = sorted(w for w in _WRITE_WORDS if w in words)
    if bad or re.search(r"\bINTO\b", bare, re.I) or re.search(r"\bFOR\s+UPDATE\b", bare, re.I):
        raise ToolError(f"This query contains {', '.join(bad) or 'INTO / FOR UPDATE'}: only read-only SELECT / WITH "
                        "queries are allowed (no SELECT INTO, locking or data-changing CTEs).")
    return cleaned


def _jsonable(v):
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, (bytes, bytearray, memoryview)):
        return f"<{len(bytes(v))} bytes>"
    return str(v)


def _run(sql: str, connection: str = "default", limit: int = MAX_ROWS) -> dict:
    """Run one read-only query inside a read-only transaction that is always rolled back."""
    cleaned = _read_only_sql(sql)
    engine, _ = _engine(connection)
    kind = _kinds.get(connection or "default")
    try:
        with engine.connect() as conn:
            try:
                if kind in ("postgres", "oracle", "mysql", "mariadb"):
                    conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                elif kind == "sqlite":
                    conn.exec_driver_sql("PRAGMA query_only = ON")
            except Exception:  # the SQL guard above still applies
                conn.rollback()
            result = conn.exec_driver_sql(cleaned)
            columns = list(result.keys())
            rows = result.fetchmany(limit + 1)
            conn.rollback()
    except ToolError:
        raise
    except Exception as e:
        raise ToolError(_explain(e)) from e
    truncated = len(rows) > limit
    rows = [[_jsonable(v) for v in r] for r in rows[:limit]]
    return {"columns": columns, "rows": rows, "row_count": len(rows), "truncated": truncated}


def _cap(n, top: int = MAX_ROWS) -> int:
    try:
        return max(1, min(int(n), top))
    except (TypeError, ValueError):
        return top


def _inspector(connection: str):
    engine, cfg = _engine(connection)
    try:
        return sa.inspect(engine), cfg
    except Exception as e:
        raise ToolError(_explain(e)) from e


def _schema(schema: str, cfg: dict) -> str | None:
    return (schema or cfg.get("schema") or "").strip() or None


# ---------------------------------------------------------------------------------------------- server
mcp = MCPServer(
    "server",
    title=f"{_PRODUCT} · Dinesh AI Academy",
    description="Read-only reports and HTML dashboards from SAP HANA, PostgreSQL, SQL Server, MySQL, Oracle and more, "
                "published to OneDrive / SharePoint with daily refresh.",
    instructions=(
        "Build reports and HTML dashboards from the user's databases. Workflow: list_connections → list_tables / "
        "search_columns → describe_table (check real column names) → run_query to test each SQL → "
        "preview_dashboard_spec → build_dashboard (or export_query for a plain Excel/CSV report) → save_report so it "
        "can refresh → publish_file to OneDrive / SharePoint → get_refresh_schedule for the daily refresh. Aggregate in "
        "SQL (GROUP BY, SUM, COUNT); query results to you are capped at 200 rows. Only one SELECT or WITH statement is "
        "accepted. Use only numbers returned by the tools. Chart SQL: first column = labels, each further numeric "
        "column = one series. KPI SQL: one row, first column = the value. Ask before publishing to a shared location."),
    website_url="https://dineshaiacademy.com",
    version=_VERSION,
)


# ---------------------------------------------------------------------------------------------- connection tools
@mcp.tool()
def list_connections() -> dict:
    """List the configured database connections (names, types, hosts; never passwords)."""
    conns = _connections()
    return {
        "connections": [{"name": n, "type": c.get("type") or (sa.make_url(c["url"]).get_backend_name()
                                                              if c.get("url") else ""),
                         "host": c.get("host", ""), "database": c.get("database", ""), "user": c.get("user", ""),
                         "schema": c.get("schema", ""), "password_set": bool(c.get("password") or c.get("url"))}
                        for n, c in conns.items()],
        "connections_file": os.environ.get("RDS_CONNECTIONS_FILE") or str(_home() / "connections.json"),
        "supported_types": list(DRIVERS),
        "tip": "Add more named connections (e.g. sales_pg, erp_hana) in connections.json; see examples/.",
    }


@mcp.tool()
def test_connection(connection: str = "default") -> dict:
    """Connect to a database, run a trivial SELECT and report the server version and current user."""
    engine, cfg = _engine(connection)
    kind = _kinds.get(connection or "default")
    probe = {"hana": "SELECT CURRENT_USER, CURRENT_SCHEMA FROM DUMMY", "oracle": "SELECT USER FROM DUAL",
             "sqlserver": "SELECT SUSER_NAME(), DB_NAME()", "sqlite": "SELECT sqlite_version()",
             "postgres": "SELECT current_user, current_database()", "mysql": "SELECT CURRENT_USER(), DATABASE()",
             "mariadb": "SELECT CURRENT_USER(), DATABASE()"}.get(kind, "SELECT 1")
    out = _run(probe, connection, 1)
    return {"ok": True, "connection": connection, "type": kind, "dialect": engine.dialect.name,
            "result": out["rows"][0] if out["rows"] else [], "default_schema": cfg.get("schema") or None}


def _credential_setup(database_type: str) -> dict:
    """Select setup help without inspecting or returning any secret values."""
    kind = ALIASES.get(database_type, database_type)
    if kind == "sqlite":
        return {"database_type": kind, "steps": ["Set Database / service name to the local SQLite file path. "
                                                  "Leave the database username and password blank."]}
    if kind not in DRIVERS:
        return {"database_type": "", "supported_types": list(DRIVERS), "steps": [
            "Choose a database type or provide its name to show_config for tailored setup help.",
            "For a custom SQLAlchemy connection, use url_env in connections.json and supply the URL through "
            "your approved secret manager. A URL can contain credentials.",
        ]}
    steps = ["Direct entry is optional. Claude Desktop may display a saved database password as plain text under "
             "Advanced options → Environment variables."]
    if kind == "hana":
        steps.append("For SAP HANA Secure User Store, run hdbuserstore -i SET HANA_REPORTS HOST:PORT READ_ONLY_USER "
                     "in PowerShell on the machine running the extension. Enter the password at the prompt. "
                     "Use hana://userkey=HANA_REPORTS in a password-free connections.json and select it in More "
                     "connections. Configure TLS trust separately.")
    else:
        steps.append(f"In a password-free connections.json, set password_env to a variable name such as "
                     f"{kind.upper()}_REPORTS_PASSWORD. Select the file in More connections and have your approved "
                     "secret manager supply that variable to the MCP server process.")
    steps.append("Once your replacement connection works, clear the saved password field in Claude Desktop.")
    return {"database_type": kind, "default_port": DRIVERS[kind][1], "steps": steps}


@mcp.tool()
def show_config(database_type: str = "") -> dict:
    """Show non-secret settings and credential setup for the configured or requested database type."""
    home = _home()
    kind = database_type.strip().lower()
    if not kind:
        kind = os.environ.get("RDS_DB_TYPE", "").strip().lower()
        try:
            config = _connections().get("default", {})
            if config.get("url"):
                kind = sa.make_url(config["url"]).get_backend_name().lower()
            elif config.get("type"):
                kind = str(config["type"]).strip().lower()
        except (ToolError, OSError, sa.exc.ArgumentError):
            # The configuration summary remains available while a connection file is being repaired.
            pass
    return {"product": _PRODUCT, "version": _VERSION, "working_folder": str(home),
            "reports_folder": str(home / "reports"), "output_folder": str(home / "output"),
            "custom_templates_folder": str(home / "templates"),
            "default_connection": {k: os.environ.get(k, "") for k in ("RDS_DB_TYPE", "RDS_DB_HOST", "RDS_DB_PORT",
                                                                       "RDS_DB_NAME", "RDS_DB_USER", "RDS_DB_SCHEMA")},
            "password_set": bool(os.environ.get("RDS_DB_PASSWORD")),
            "credential_setup": _credential_setup(kind),
            "publish_to": os.environ.get("RDS_PUBLISH_TO", ""),
            "microsoft365_app_configured": all(os.environ.get(k) for k in ("RDS_M365_TENANT_ID", "RDS_M365_CLIENT_ID",
                                                                          "RDS_M365_CLIENT_SECRET"))}


# ---------------------------------------------------------------------------------------------- explore tools
@mcp.tool()
def list_schemas(connection: str = "default") -> dict:
    """List the schemas (or databases) this login can see."""
    insp, _ = _inspector(connection)
    try:
        return {"schemas": insp.get_schema_names()}
    except Exception as e:
        raise ToolError(_explain(e)) from e


@mcp.tool()
def list_tables(schema: str = "", connection: str = "default") -> dict:
    """List tables and views in a schema (blank = the connection's default schema)."""
    insp, cfg = _inspector(connection)
    s = _schema(schema, cfg)
    try:
        return {"schema": s, "tables": insp.get_table_names(schema=s), "views": insp.get_view_names(schema=s)}
    except Exception as e:
        raise ToolError(_explain(e)) from e


@mcp.tool()
def describe_table(table: str, schema: str = "", connection: str = "default") -> dict:
    """Columns (name, type, nullable), primary key and foreign keys of a table or view."""
    insp, cfg = _inspector(connection)
    s = _schema(schema, cfg)
    try:
        cols = [{"name": c["name"], "type": str(c["type"]), "nullable": c.get("nullable")}
                for c in insp.get_columns(table, schema=s)]
        try:
            pk = insp.get_pk_constraint(table, schema=s).get("constrained_columns", [])
            fks = [{"columns": f["constrained_columns"], "references": f"{f['referred_table']}"
                    f"({', '.join(f['referred_columns'])})"} for f in insp.get_foreign_keys(table, schema=s)]
        except Exception:  # views have no keys on some databases
            pk, fks = [], []
        return {"table": table, "schema": s, "columns": cols, "primary_key": pk, "foreign_keys": fks}
    except Exception as e:
        raise ToolError(_explain(e)) from e


def _qualified(table: str, schema: str | None, engine) -> str:
    prep = engine.dialect.identifier_preparer
    return (prep.quote(schema) + "." if schema else "") + prep.quote(table)


@mcp.tool()
def get_sample_data(table: str, schema: str = "", rows: int = 10, connection: str = "default") -> dict:
    """Show the first rows of a table or view (default 10, max 200)."""
    engine, cfg = _engine(connection)
    n = _cap(rows)
    sel = sa.select(sa.text("*")).select_from(sa.text(_qualified(table, _schema(schema, cfg), engine))).limit(n)
    sql = str(sel.compile(engine, compile_kwargs={"literal_binds": True}))
    return _run(sql, connection, n)


@mcp.tool()
def search_columns(pattern: str, schema: str = "", connection: str = "default") -> dict:
    """Find tables that have a column whose name contains the pattern (case-insensitive), e.g. 'revenue'."""
    insp, cfg = _inspector(connection)
    s = _schema(schema, cfg)
    p = (pattern or "").lower().strip("%* ")
    hits = []
    try:
        for t in insp.get_table_names(schema=s) + insp.get_view_names(schema=s):
            for c in insp.get_columns(t, schema=s):
                if p in c["name"].lower():
                    hits.append({"table": t, "column": c["name"], "type": str(c["type"])})
                    if len(hits) >= MAX_ROWS:
                        return {"matches": hits, "truncated": True}
    except Exception as e:
        raise ToolError(_explain(e)) from e
    return {"matches": hits, "truncated": False}


# ---------------------------------------------------------------------------------------------- data tools
@mcp.tool()
def run_query(sql: str, connection: str = "default", limit: int = MAX_ROWS) -> dict:
    """Run one read-only SELECT / WITH query and return up to 200 rows. Aggregate in SQL."""
    return _run(sql, connection, _cap(limit))


def _slug(text: str) -> str:
    s = re.sub(r"[^A-Za-z0-9]+", "-", (text or "").strip()).strip("-").lower()
    return s[:80] or "report"


def _write_csv(path: Path, columns: list, rows: list) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel opens UTF-8 correctly
        w = csv.writer(f)
        w.writerow(columns)
        w.writerows(rows)


def _sheet_name(title: str, used: set) -> str:
    base = re.sub(r"[\[\]:*?/\\]", " ", title or "Sheet").strip()[:28] or "Sheet"
    name, i = base, 2
    while name.lower() in used:
        name, i = f"{base[:25]} {i}", i + 1
    used.add(name.lower())
    return name


def _write_xlsx(path: Path, sheets: list[tuple[str, list, list]], title: str = "") -> None:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    used: set = set()
    head = PatternFill("solid", fgColor="10233F")
    for sheet_title, columns, rows in sheets:
        ws = wb.create_sheet(_sheet_name(sheet_title, used))
        ws.append(columns)
        for cell in ws[1]:
            cell.font, cell.fill = Font(bold=True, color="FFFFFF"), head
        for r in rows:
            ws.append([v if not isinstance(v, str) or len(v) < 32000 else v[:32000] for v in r])
        ws.freeze_panes = "A2"
        for i, col in enumerate(columns, 1):
            width = max([len(str(col))] + [len(str(r[i - 1])) for r in rows[:200] if i - 1 < len(r)])
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, width + 2), 60)
    wb.properties.title = title
    wb.properties.creator = _PRODUCT
    wb.save(path)


@mcp.tool()
def export_query(sql: str, name: str, format: str = "xlsx", connection: str = "default") -> dict:
    """Export a query (up to 50,000 rows) as a report file: xlsx, csv, html or json, in the output folder."""
    fmt = (format or "xlsx").lower().lstrip(".")
    if fmt not in ("xlsx", "csv", "html", "json"):
        raise ToolError("format must be xlsx, csv, html or json.")
    data = _run(sql, connection, REPORT_MAX_ROWS)
    path = _home() / "output" / f"{_slug(name)}.{fmt}"
    if fmt == "csv":
        _write_csv(path, data["columns"], data["rows"])
    elif fmt == "xlsx":
        _write_xlsx(path, [(name, data["columns"], data["rows"])], name)
    elif fmt == "json":
        path.write_text(json.dumps({"columns": data["columns"], "rows": data["rows"]}, ensure_ascii=False),
                        encoding="utf-8")
    else:
        spec = {"title": name, "layout": "report", "sections": [{"type": "table", "title": name, "sql": sql,
                                                                  "max_rows": REPORT_MAX_ROWS}]}
        path.write_text(_render(spec, [{**spec["sections"][0], "data": data}], connection), encoding="utf-8")
    return {"file": str(path), "rows": data["row_count"], "truncated": data["truncated"], "columns": data["columns"]}


# ---------------------------------------------------------------------------------------------- templates
# Each theme: page bg, card bg, text, muted text, accent, line, header bg, header text, chart palette.
THEMES = {
    "executive": dict(bg="#F3F6FB", card="#FFFFFF", ink="#1B2A41", muted="#5B6B84", accent="#F59E0B",
                      line="#E1E8F3", head="#10233F", headink="#FFFFFF",
                      palette=["#10233F", "#F59E0B", "#00A8FF", "#2E7D6B", "#B45309", "#7C3AED", "#5B6B84"],
                      about="Navy and amber, Dinesh AI Academy brand. Board and leadership dashboards."),
    "sales": dict(bg="#F4F8F6", card="#FFFFFF", ink="#13261F", muted="#55695F", accent="#16A34A", line="#DDE9E2",
                  head="#0F3D2E", headink="#FFFFFF",
                  palette=["#16A34A", "#0EA5E9", "#F59E0B", "#0F3D2E", "#A855F7", "#EF4444", "#64748B"],
                  about="Green growth palette. Revenue, pipeline, region and product performance."),
    "finance": dict(bg="#F6F5F2", card="#FFFFFF", ink="#22201C", muted="#6B665C", accent="#1D4ED8",
                    line="#E7E3DA", head="#1F2A44", headink="#FFFFFF",
                    palette=["#1D4ED8", "#0F766E", "#B91C1C", "#CA8A04", "#475569", "#7C3AED", "#0891B2"],
                    about="Conservative blue/teal. P&L, budget vs actual, cash flow, AR/AP ageing."),
    "operations": dict(bg="#F5F7FA", card="#FFFFFF", ink="#1F2937", muted="#6B7280", accent="#EA580C",
                       line="#E5E7EB", head="#374151", headink="#FFFFFF",
                       palette=["#EA580C", "#2563EB", "#059669", "#DC2626", "#7C3AED", "#D97706", "#6B7280"],
                       about="Orange/slate. Inventory, production, logistics, SLA and service tickets."),
    "hr": dict(bg="#FAF7FB", card="#FFFFFF", ink="#2A1F2D", muted="#6E6273", accent="#9333EA", line="#ECE3EF",
               head="#3B1F4A", headink="#FFFFFF",
               palette=["#9333EA", "#EC4899", "#0EA5E9", "#F59E0B", "#10B981", "#6366F1", "#6E6273"],
               about="Purple/pink. Headcount, attrition, hiring funnel, training."),
    "minimal": dict(bg="#FFFFFF", card="#FFFFFF", ink="#111827", muted="#6B7280", accent="#111827", line="#E5E7EB",
                    head="#FFFFFF", headink="#111827",
                    palette=["#111827", "#6B7280", "#2563EB", "#9CA3AF", "#0EA5E9", "#374151", "#D1D5DB"],
                    about="Clean black-and-white. Printing, PDFs and email screenshots."),
    "dark": dict(bg="#050816", card="#0B1F3A", ink="#E6ECF5", muted="#93A4BF", accent="#00A8FF", line="#1B3358",
                 head="#050816", headink="#FFFFFF",
                 palette=["#00A8FF", "#F59E0B", "#22C55E", "#F472B6", "#A78BFA", "#F87171", "#93A4BF"],
                 about="Dark NOC / wallboard style for TV screens."),
}
LAYOUTS = {"dashboard": "Grid of KPI tiles, charts and tables.",
           "report": "Single column, printable document: headings, text, tables and charts."}
CHART_TYPES = ("bar", "line", "area", "pie", "doughnut", "horizontal_bar", "stacked_bar", "scatter", "radar")
WIDTHS = {"full": 12, "half": 6, "third": 4, "quarter": 3, "two_thirds": 8}
DEFAULT_WIDTH = {"kpi": "quarter", "chart": "half", "table": "full", "text": "full"}


def _custom_templates() -> dict[str, Path]:
    return {p.stem: p for p in (_home() / "templates").glob("*.html")}


@mcp.tool()
def list_templates() -> dict:
    """List the dashboard themes, layouts, chart types and any custom HTML templates the user added."""
    return {
        "themes": {k: v["about"] for k, v in THEMES.items()},
        "layouts": LAYOUTS,
        "section_types": {
            "kpi": "Big number. SQL returns one row; first column is the value. Options: format number|currency|"
                   "percent, prefix (e.g. ₹, $), suffix, decimals, compare_sql (previous value, shows the change).",
            "chart": f"chart: {', '.join(CHART_TYPES)}. SQL: first column = labels/x, further numeric columns = series.",
            "table": "Data table. Options: max_rows (default 100).",
            "text": "A heading and paragraphs (field 'text'). Plain text, blank line = new paragraph."},
        "widths": list(WIDTHS),
        "custom_templates": {k: str(v) for k, v in _custom_templates().items()},
        "custom_template_placeholders": ["{{TITLE}}", "{{SUBTITLE}}", "{{GENERATED_AT}}", "{{STYLE}}", "{{CONTENT}}",
                                         "{{SCRIPTS}}", "{{SOURCE}}"],
    }


def _fmt_number(v, section: dict) -> str:
    if v is None:
        return "–"
    if not isinstance(v, (int, float)):
        return html.escape(str(v))
    fmt = section.get("format", "number")
    decimals = int(section.get("decimals", 0 if fmt != "percent" else 1))
    value = v * 100 if fmt == "percent" and abs(v) <= 1.5 and section.get("ratio", True) else v
    compact = section.get("compact", False)
    suffix = section.get("suffix", "%" if fmt == "percent" else "")
    if compact and abs(value) >= 1000:
        for size, unit in ((1e12, "T"), (1e9, "B"), (1e6, "M"), (1e3, "K")):
            if abs(value) >= size:
                value, suffix = value / size, unit + suffix
                decimals = max(decimals, 1)
                break
    text = f"{value:,.{decimals}f}"
    return html.escape(f"{section.get('prefix', '')}{text}{suffix}")


def _cell_number(v) -> str:
    if isinstance(v, float) and not v.is_integer():
        return f"{v:,.2f}"
    return f"{int(v):,}" if isinstance(v, float) else f"{v:,}"


def _table_html(columns: list, rows: list, limit: int) -> str:
    head = "".join(f"<th>{html.escape(str(c))}</th>" for c in columns)
    body = []
    for r in rows[:limit]:
        cells = "".join(f'<td class="num">{_cell_number(v)}</td>' if isinstance(v, (int, float))
                        and not isinstance(v, bool) else f"<td>{html.escape('' if v is None else str(v))}</td>"
                        for v in r)
        body.append(f"<tr>{cells}</tr>")
    more = f'<p class="note">Showing {limit:,} of {len(rows):,} rows.</p>' if len(rows) > limit else ""
    return f'<div class="tbl"><table><thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>{more}'


def _css(theme: dict, layout: str) -> str:
    cols = "1fr" if layout == "report" else "repeat(12, minmax(0, 1fr))"
    return f"""
:root{{--bg:{theme['bg']};--card:{theme['card']};--ink:{theme['ink']};--muted:{theme['muted']};
--accent:{theme['accent']};--line:{theme['line']};--head:{theme['head']};--headink:{theme['headink']}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 Inter,"Segoe UI",Roboto,Arial,sans-serif}}
header.top{{background:var(--head);color:var(--headink);padding:28px 32px;display:flex;gap:24px;
justify-content:space-between;align-items:flex-end;border-bottom:4px solid var(--accent);flex-wrap:wrap}}
header h1{{margin:0;font:700 28px/1.2 Poppins,Inter,"Segoe UI",sans-serif}}header .sub{{margin:6px 0 0;opacity:.8}}
header .meta{{font-size:13px;opacity:.85;text-align:right}}
main{{display:grid;grid-template-columns:{cols};gap:18px;padding:24px 32px;max-width:{'960px' if layout == 'report'
                                                                                  else '1600px'};margin:0 auto}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px 20px;min-width:0}}
.card h2{{margin:0 0 12px;font:600 15px/1.3 Poppins,Inter,sans-serif;color:var(--muted);text-transform:none}}
.kpi .value{{font:700 34px/1.1 Poppins,Inter,sans-serif;color:var(--ink)}}
.kpi .delta{{margin-top:6px;font-size:13px;font-weight:600}}.up{{color:#16A34A}}.down{{color:#DC2626}}
.chartbox{{position:relative;height:{'340px' if layout == 'report' else '300px'}}}
.tbl{{overflow:auto;max-height:520px}}table{{border-collapse:collapse;width:100%;font-size:13.5px}}
th{{position:sticky;top:0;background:var(--card);text-align:left;border-bottom:2px solid var(--accent);padding:8px}}
td{{border-bottom:1px solid var(--line);padding:7px 8px}}td.num{{text-align:right;font-variant-numeric:tabular-nums}}
details{{margin-top:10px;font-size:13px;color:var(--muted)}}.note{{font-size:12.5px;color:var(--muted)}}
.text p{{margin:0 0 10px}}.err{{color:#DC2626;font-size:13px}}
footer{{text-align:center;color:var(--muted);font-size:12.5px;padding:8px 16px 28px}}
@media (max-width:900px){{main{{grid-template-columns:1fr;padding:16px}}.card{{grid-column:1/-1!important}}
header.top{{padding:20px 16px}}header .meta{{text-align:left}}}}
@media print{{body{{background:#fff}}.card{{break-inside:avoid}}header.top{{-webkit-print-color-adjust:exact;
print-color-adjust:exact}}}}
"""


def _section_html(i: int, s: dict, layout: str) -> str:
    kind = s.get("type", "table")
    width = WIDTHS.get(s.get("width") or DEFAULT_WIDTH.get(kind, "full"), 12)
    span = "" if layout == "report" else f' style="grid-column:span {width}"'
    title = f"<h2>{html.escape(s.get('title', ''))}</h2>" if s.get("title") else ""
    data = s.get("data")
    if s.get("error"):
        return f'<section class="card"{span}>{title}<p class="err">{html.escape(s["error"])}</p></section>'
    if kind == "text":
        paras = "".join(f"<p>{html.escape(p).replace(chr(10), '<br>')}</p>"
                        for p in re.split(r"\n\s*\n", s.get("text", "")) if p.strip())
        return f'<section class="card text"{span}>{title}{paras}</section>'
    if kind == "kpi":
        value = data["rows"][0][0] if data and data["rows"] and data["rows"][0] else None
        delta = ""
        prev = s.get("previous")
        if isinstance(value, (int, float)) and isinstance(prev, (int, float)) and prev:
            change = (value - prev) / abs(prev) * 100
            good = change >= 0 if not s.get("lower_is_better") else change <= 0
            delta = (f'<div class="delta {"up" if good else "down"}">{"▲" if change >= 0 else "▼"} '
                     f'{abs(change):.1f}% {html.escape(s.get("compare_label", "vs previous"))}</div>')
        return (f'<section class="card kpi"{span}>{title}<div class="value">{_fmt_number(value, s)}</div>'
                f'{delta}</section>')
    if kind == "chart":
        table = _table_html(data["columns"], data["rows"], 200) if data else ""
        return (f'<section class="card"{span}>{title}<div class="chartbox"><canvas id="c{i}" role="img" '
                f'aria-label="{html.escape(s.get("title", "chart"))}"></canvas></div>'
                f"<details><summary>Data</summary>{table}</details></section>")
    limit = _cap(s.get("max_rows", 100), REPORT_MAX_ROWS)
    return f'<section class="card"{span}>{title}{_table_html(data["columns"], data["rows"], limit)}</section>'


_CHART_SCRIPT = """
(function(){
  var payload = JSON.parse(document.getElementById('rds-data').textContent);
  if (typeof Chart === 'undefined') { document.querySelectorAll('details').forEach(function(d){d.open=true;}); return; }
  var css = getComputedStyle(document.documentElement);
  Chart.defaults.color = css.getPropertyValue('--muted').trim();
  Chart.defaults.borderColor = css.getPropertyValue('--line').trim();
  Chart.defaults.font.family = 'Inter, "Segoe UI", Roboto, Arial, sans-serif';
  payload.charts.forEach(function(c){
    var el = document.getElementById(c.id); if (!el) return;
    var pal = payload.palette, kind = c.chart, type = kind, opts = {maintainAspectRatio:false, responsive:true,
      plugins:{legend:{display: c.series.length > 1 || kind === 'pie' || kind === 'doughnut'}}};
    if (kind === 'area') type = 'line';
    if (kind === 'horizontal_bar') { type = 'bar'; opts.indexAxis = 'y'; }
    if (kind === 'stacked_bar') { type = 'bar'; opts.scales = {x:{stacked:true}, y:{stacked:true}}; }
    var round = kind === 'pie' || kind === 'doughnut';
    var datasets = c.series.map(function(s, i){
      var col = pal[i % pal.length];
      if (kind === 'scatter') return {label:s.name, data:s.points, backgroundColor:col};
      return {label:s.name, data:s.values, borderColor: round ? '#fff' : col, fill: kind === 'area',
        backgroundColor: round ? c.labels.map(function(_, j){return pal[j % pal.length];}) :
          (kind === 'area' ? col + '33' : col), tension:.3, borderWidth: type === 'line' ? 2.5 : 1, pointRadius:2};
    });
    new Chart(el, {type:type, data:{labels: kind === 'scatter' ? undefined : c.labels, datasets:datasets}, options:opts});
  });
})();
"""


def _chart_payload(i: int, s: dict) -> dict | None:
    data = s.get("data")
    if s.get("type") != "chart" or not data or not data["columns"]:
        return None
    cols, rows = data["columns"], data["rows"]
    kind = s.get("chart", "bar") if s.get("chart", "bar") in CHART_TYPES else "bar"
    if kind == "scatter":
        series = [{"name": cols[j], "points": [{"x": r[0], "y": r[j]} for r in rows]} for j in range(1, len(cols))]
        return {"id": f"c{i}", "chart": kind, "labels": [], "series": series}
    labels = [("" if r[0] is None else str(r[0])) for r in rows]
    series = [{"name": cols[j], "values": [r[j] if isinstance(r[j], (int, float)) else None for r in rows]}
              for j in range(1, len(cols))]
    if not series:  # a single column: count per label
        counts: dict = {}
        for lab in labels:
            counts[lab] = counts.get(lab, 0) + 1
        labels, series = list(counts), [{"name": "count", "values": list(counts.values())}]
    if kind in ("pie", "doughnut"):
        series = series[:1]
    return {"id": f"c{i}", "chart": kind, "labels": labels, "series": series}


def _render(spec: dict, sections: list[dict], source: str) -> str:
    theme_name = spec.get("theme", "executive")
    theme = THEMES.get(theme_name, THEMES["executive"])
    layout = spec.get("layout", "dashboard") if spec.get("layout") in LAYOUTS else "dashboard"
    now = dt.datetime.now().astimezone()
    generated = now.strftime("%d %b %Y, %H:%M %Z").strip()
    content = "\n".join(_section_html(i, s, layout) for i, s in enumerate(sections))
    charts = [p for p in (_chart_payload(i, s) for i, s in enumerate(sections)) if p]
    payload = json.dumps({"palette": theme["palette"], "charts": charts}, ensure_ascii=False).replace("</", "<\\/")
    scripts = (f'<script src="{CHART_JS}"></script>\n' if charts else "") + \
              f'<script id="rds-data" type="application/json">{payload}</script>\n' + \
              (f"<script>{_CHART_SCRIPT}</script>" if charts else "")
    title, subtitle = html.escape(spec.get("title", "Report")), html.escape(spec.get("subtitle", ""))
    source_text = html.escape(spec.get("source_label") or source)
    custom = _custom_templates().get(spec.get("template", ""))
    if custom:
        page = custom.read_text(encoding="utf-8")
        for key, value in (("TITLE", title), ("SUBTITLE", subtitle), ("GENERATED_AT", html.escape(generated)),
                           ("STYLE", _css(theme, layout)), ("CONTENT", content), ("SCRIPTS", scripts),
                           ("SOURCE", source_text)):
            page = page.replace("{{" + key + "}}", value)
        return page
    refresh = html.escape(spec.get("refresh_note", "Refreshed automatically by Report & Dashboard Studio."))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="{_PRODUCT} {_VERSION} by Dinesh AI Academy">
<title>{title}</title><style>{_css(theme, layout)}</style></head>
<body><header class="top"><div><h1>{title}</h1>{f'<p class="sub">{subtitle}</p>' if subtitle else ''}</div>
<div class="meta">Data as of <strong>{html.escape(generated)}</strong><br>Source: {source_text}</div></header>
<main>
{content}
</main>
<footer>{refresh} · Built with {_PRODUCT} by Dinesh AI Academy</footer>
{scripts}
</body></html>
"""


def _validate_spec(spec) -> dict:
    if isinstance(spec, str):
        try:
            spec = json.loads(spec)
        except json.JSONDecodeError as e:
            raise ToolError(f"The spec is not valid JSON: {e}") from e
    if not isinstance(spec, dict) or not spec.get("title") or not isinstance(spec.get("sections"), list):
        raise ToolError("A spec needs at least 'title' and a 'sections' list. See list_templates for section types.")
    if not spec["sections"]:
        raise ToolError("The spec has no sections.")
    for n, s in enumerate(spec["sections"], 1):
        kind = s.get("type")
        if kind not in ("kpi", "chart", "table", "text"):
            raise ToolError(f"Section {n}: type must be kpi, chart, table or text (got {kind!r}).")
        if kind != "text":
            if not s.get("sql"):
                raise ToolError(f"Section {n} ({kind}) needs an 'sql' query.")
            _read_only_sql(s["sql"])
            if s.get("compare_sql"):
                _read_only_sql(s["compare_sql"])
        if kind == "chart" and s.get("chart", "bar") not in CHART_TYPES:
            raise ToolError(f"Section {n}: chart must be one of {', '.join(CHART_TYPES)}.")
    if spec.get("theme") and spec["theme"] not in THEMES:
        raise ToolError(f"Unknown theme '{spec['theme']}'. Themes: {', '.join(THEMES)}.")
    return spec


def _execute(spec: dict) -> tuple[list[dict], list[str]]:
    sections, errors = [], []
    default_conn = spec.get("connection", "default")
    for n, s in enumerate(spec["sections"], 1):
        s = dict(s)
        if s["type"] != "text":
            conn = s.get("connection", default_conn)
            limit = 1 if s["type"] == "kpi" else REPORT_MAX_ROWS
            try:
                s["data"] = _run(s["sql"], conn, limit)
                if s.get("compare_sql"):
                    prev = _run(s["compare_sql"], conn, 1)
                    s["previous"] = prev["rows"][0][0] if prev["rows"] else None
            except ToolError as e:
                s["error"] = f"This section could not be loaded: {e}"
                errors.append(f"Section {n} ({s.get('title', s['type'])}): {e}")
        sections.append(s)
    return sections, errors


def _build(spec: dict) -> dict:
    spec = _validate_spec(spec)
    name = _slug(spec.get("name") or spec["title"])
    out = _home() / "output"
    sections, errors = _execute(spec)
    files = []
    outputs = [o.lower() for o in spec.get("outputs", ["html"])] or ["html"]
    if "html" in outputs:
        path = out / f"{name}.html"
        path.write_text(_render(spec, sections, spec.get("connection", "default")), encoding="utf-8")
        files.append(str(path))
    data_sections = [s for s in sections if s.get("data")]
    if "xlsx" in outputs and data_sections:
        path = out / f"{name}.xlsx"
        _write_xlsx(path, [(s.get("title") or f"Section {i + 1}", s["data"]["columns"], s["data"]["rows"])
                           for i, s in enumerate(data_sections)], spec["title"])
        files.append(str(path))
    if "csv" in outputs:
        for i, s in enumerate(data_sections, 1):
            path = out / f"{name}--{i:02d}-{_slug(s.get('title', s['type']))}.csv"
            _write_csv(path, s["data"]["columns"], s["data"]["rows"])
            files.append(str(path))
    if spec.get("archive"):
        stamp = dt.date.today().isoformat()
        for f in list(files):
            p = Path(f)
            archived = out / "archive" / f"{p.stem}-{stamp}{p.suffix}"
            archived.parent.mkdir(exist_ok=True)
            shutil.copy2(p, archived)
    return {"name": name, "files": files, "sections": len(sections), "errors": errors,
            "row_counts": {s.get("title", f"#{i + 1}"): s["data"]["row_count"]
                           for i, s in enumerate(sections) if s.get("data")}}


# ---------------------------------------------------------------------------------------------- build tools
@mcp.tool()
def preview_dashboard_spec(spec: dict) -> dict:
    """Check a dashboard/report spec and run every section's SQL, returning the first rows of each (no files written)."""
    spec = _validate_spec(spec)
    sections, errors = _execute(spec)
    return {"ok": not errors, "errors": errors,
            "sections": [{"title": s.get("title"), "type": s["type"],
                          "columns": s.get("data", {}).get("columns"), "first_rows": s.get("data", {}).get("rows", [])[:5],
                          "row_count": s.get("data", {}).get("row_count")} for s in sections]}


@mcp.tool()
def build_dashboard(spec: dict, save: bool = True, publish: bool = False) -> dict:
    """Build an HTML dashboard or report (plus optional xlsx/csv) from a spec; optionally save it and publish it.

    spec = {"title": "Daily Sales", "subtitle": "...", "theme": "executive|sales|finance|operations|hr|minimal|dark",
    "layout": "dashboard|report", "template": "<custom template name>", "connection": "default",
    "outputs": ["html", "xlsx", "csv"], "publish_to": "<SharePoint/OneDrive URL or synced folder>", "archive": false,
    "sections": [{"type": "kpi", "title": "Revenue", "sql": "SELECT SUM(amount) FROM sales", "format": "currency",
    "prefix": "₹", "compact": true, "compare_sql": "..."}, {"type": "chart", "chart": "line", "title": "Daily trend",
    "sql": "SELECT day, revenue, cost FROM ...", "width": "half"}, {"type": "table", "title": "Top customers",
    "sql": "...", "max_rows": 50}, {"type": "text", "title": "Notes", "text": "..."}]}
    """
    spec = _validate_spec(spec)
    result = _build(spec)
    if save:
        result["saved_spec"] = _save_spec(spec)
    if publish:
        dest = spec.get("publish_to") or os.environ.get("RDS_PUBLISH_TO", "")
        if not dest:
            result["publish"] = "Not published: no publish_to in the spec and no default destination configured."
        else:
            result["publish"] = [_publish(Path(f), dest) for f in result["files"]]
    return result


# ---------------------------------------------------------------------------------------------- saved reports
def _spec_path(name: str) -> Path:
    return _home() / "reports" / f"{_slug(name)}.json"


def _save_spec(spec: dict) -> str:
    spec = dict(spec)
    spec["name"] = _slug(spec.get("name") or spec["title"])
    spec.setdefault("created", dt.datetime.now().isoformat(timespec="seconds"))
    spec["updated"] = dt.datetime.now().isoformat(timespec="seconds")
    path = _spec_path(spec["name"])
    path.write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path)


@mcp.tool()
def save_report(spec: dict) -> dict:
    """Save a dashboard/report spec so it can be refreshed later (by refresh_report or the daily scheduler)."""
    spec = _validate_spec(spec)
    return {"saved": _save_spec(spec), "name": _slug(spec.get("name") or spec["title"])}


@mcp.tool()
def list_reports() -> dict:
    """List saved report specs with their title, theme, publish destination and last update."""
    out = []
    for p in sorted((_home() / "reports").glob("*.json")):
        try:
            s = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            out.append({"name": p.stem, "error": "invalid JSON"})
            continue
        out.append({"name": p.stem, "title": s.get("title"), "theme": s.get("theme", "executive"),
                    "sections": len(s.get("sections", [])), "outputs": s.get("outputs", ["html"]),
                    "publish_to": s.get("publish_to", ""), "updated": s.get("updated")})
    return {"reports": out, "folder": str(_home() / "reports")}


@mcp.tool()
def get_report(name: str) -> dict:
    """Return a saved report spec (to review or edit it, then save_report again)."""
    p = _spec_path(name)
    if not p.is_file():
        raise ToolError(f"No saved report named '{name}'. Use list_reports.")
    return json.loads(p.read_text(encoding="utf-8"))


def _log(line: str) -> None:
    with (_home() / "logs" / "refresh.log").open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now().isoformat(timespec='seconds')} {line}\n")


def _refresh(name: str, publish: bool = True) -> dict:
    spec = get_report(name)
    result = _build(spec)
    if publish and (spec.get("publish_to") or os.environ.get("RDS_PUBLISH_TO")):
        dest = spec.get("publish_to") or os.environ["RDS_PUBLISH_TO"]
        result["publish"] = [_publish(Path(f), dest) for f in result["files"]]
    _log(f"{name}: {len(result['files'])} file(s), {len(result['errors'])} error(s)"
         + (f", published to {spec.get('publish_to') or os.environ.get('RDS_PUBLISH_TO')}" if result.get("publish")
            else ""))
    return result


@mcp.tool()
def refresh_report(name: str, publish: bool = True) -> dict:
    """Re-run a saved report now: fresh data, new files, and publish to its destination if it has one."""
    return _refresh(name, publish)


@mcp.tool()
def refresh_all_reports(publish: bool = True) -> dict:
    """Refresh every saved report (what the daily scheduler runs)."""
    results = {}
    for p in sorted((_home() / "reports").glob("*.json")):
        try:
            results[p.stem] = _refresh(p.stem, publish)
        except ToolError as e:
            results[p.stem] = {"error": str(e)}
            _log(f"{p.stem}: FAILED {e}")
    return {"refreshed": len(results), "results": results}


# ---------------------------------------------------------------------------------------------- publish
def _parse_destination(dest: str) -> dict:
    """Where a file goes: a SharePoint / OneDrive for Business URL, onedrive:<user>/<folder>, or a local (synced) folder.

    https://contoso.sharepoint.com/sites/Finance/Shared Documents/Reports  -> SharePoint site, library, folder
    https://contoso-my.sharepoint.com/personal/anu_contoso_com/Documents/Reports  -> OneDrive for Business
    onedrive:anu@contoso.com/Reports  -> a user's OneDrive via Microsoft Graph
    C:\\Users\\anu\\OneDrive - Contoso\\Reports  -> the synced OneDrive / SharePoint folder on this computer
    """
    dest = (dest or "").strip()
    if not dest:
        raise ToolError("No destination given.")
    if dest.lower().startswith("onedrive:"):
        rest = dest.split(":", 1)[1].strip("/")
        user, _, folder = rest.partition("/")
        if "@" not in user:
            raise ToolError("Use onedrive:<user@company.com>/<folder>.")
        return {"kind": "onedrive", "user": user, "folder": folder.strip("/")}
    if dest.lower().startswith("https://"):
        u = urllib.parse.urlparse(dest)
        if not u.hostname or not u.hostname.lower().endswith(".sharepoint.com"):
            raise ToolError("Only *.sharepoint.com URLs (SharePoint or OneDrive for Business) are supported.")
        parts = [urllib.parse.unquote(p) for p in u.path.split("/") if p]
        if len(parts) < 3 or parts[0].lower() not in ("sites", "teams", "personal"):
            raise ToolError("Give the library or folder URL, e.g. https://contoso.sharepoint.com/sites/Finance/"
                            "Shared Documents/Reports.")
        return {"kind": "sharepoint", "host": u.hostname, "site": "/".join(parts[:2]), "library": parts[2],
                "folder": "/".join(parts[3:])}
    return {"kind": "folder", "path": str(Path(dest).expanduser())}


def _graph_token() -> str:
    tenant, client, secret = (os.environ.get(k) for k in ("RDS_M365_TENANT_ID", "RDS_M365_CLIENT_ID",
                                                           "RDS_M365_CLIENT_SECRET"))
    if not (tenant and client and secret):
        raise ToolError("Microsoft 365 upload is not set up: enter the tenant ID, app (client) ID and client secret of "
                        f"an Entra app registration in {_WHERE}. Or publish to the OneDrive / SharePoint folder that "
                        "is synced on this computer instead (no app needed). See docs/microsoft365-setup.md.")
    body = urllib.parse.urlencode({"client_id": client, "client_secret": secret, "grant_type": "client_credentials",
                                   "scope": "https://graph.microsoft.com/.default"}).encode()
    data = _http("POST", f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token", body,
                 {"Content-Type": "application/x-www-form-urlencoded"})
    return data["access_token"]


def _http(method: str, url: str, body: bytes | None = None, headers: dict | None = None) -> dict:
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        hint = {401: "The app's secret or tenant is wrong, or the secret expired.",
                403: "The app lacks permission: grant Sites.Selected on this site (or Sites.ReadWrite.All / "
                     "Files.ReadWrite.All) and admin consent.",
                404: "The site, library, folder or user was not found. Check the destination URL."}.get(e.code, "")
        raise ToolError(f"Microsoft 365 returned HTTP {e.code}. {hint} Detail: {detail}") from e
    except urllib.error.URLError as e:
        raise ToolError(f"Could not reach Microsoft 365: {e.reason}. Check the internet connection / proxy.") from e


def _drive_base(d: dict, token: str) -> str:
    auth = {"Authorization": f"Bearer {token}"}
    g = "https://graph.microsoft.com/v1.0"
    if d["kind"] == "onedrive":
        return f"{g}/users/{urllib.parse.quote(d['user'])}/drive"
    site = _http("GET", f"{g}/sites/{d['host']}:/{urllib.parse.quote(d['site'])}", None, auth)
    drives = _http("GET", f"{g}/sites/{site['id']}/drives", None, auth).get("value", [])
    want = d["library"].lower()
    for drv in drives:
        web_last = urllib.parse.unquote(drv.get("webUrl", "").rstrip("/").split("/")[-1]).lower()
        if want in (web_last, drv.get("name", "").lower()):
            return f"{g}/drives/{drv['id']}"
    raise ToolError(f"Library '{d['library']}' not found on {d['site']}. Libraries: "
                    f"{', '.join(x.get('name', '') for x in drives)}.")


def _publish(path: Path, dest: str) -> dict:
    if not path.is_file():
        raise ToolError(f"File not found: {path}")
    d = _parse_destination(dest)
    if d["kind"] == "folder":
        target = Path(d["path"])
        target.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target / path.name)
        return {"file": path.name, "copied_to": str(target / path.name),
                "note": "OneDrive / SharePoint sync uploads it from this folder."}
    token = _graph_token()
    base = _drive_base(d, token)
    remote = "/".join(p for p in (d["folder"], path.name) if p)
    quoted = urllib.parse.quote(remote)
    auth = {"Authorization": f"Bearer {token}"}
    size = path.stat().st_size
    if size <= 4 * 1024 * 1024:
        item = _http("PUT", f"{base}/root:/{quoted}:/content", path.read_bytes(),
                     {**auth, "Content-Type": "application/octet-stream"})
    else:
        session = _http("POST", f"{base}/root:/{quoted}:/createUploadSession",
                        json.dumps({"item": {"@microsoft.graph.conflictBehavior": "replace"}}).encode(),
                        {**auth, "Content-Type": "application/json"})
        chunk, item = 5 * 1024 * 1024, {}  # multiple of 320 KiB, as Graph requires
        with path.open("rb") as f:
            start = 0
            while start < size:
                part = f.read(chunk)
                end = start + len(part) - 1
                item = _http("PUT", session["uploadUrl"], part,
                             {"Content-Length": str(len(part)), "Content-Range": f"bytes {start}-{end}/{size}"})
                start = end + 1
    return {"file": path.name, "uploaded_to": dest, "web_url": item.get("webUrl", ""), "size": size}


@mcp.tool()
def publish_file(file: str, destination: str = "") -> dict:
    """Publish a report file to OneDrive / SharePoint (URL, onedrive:<user>/<folder>, or a synced local folder)."""
    dest = destination or os.environ.get("RDS_PUBLISH_TO", "")
    if not dest:
        raise ToolError("No destination: pass one, or set the default publish destination in the settings.")
    p = Path(file).expanduser()
    if not p.is_absolute():
        p = _home() / "output" / p
    return _publish(p, dest)


@mcp.tool()
def test_microsoft365(destination: str = "") -> dict:
    """Check the Microsoft 365 app settings and that the destination library/folder or OneDrive is reachable."""
    dest = destination or os.environ.get("RDS_PUBLISH_TO", "")
    d = _parse_destination(dest)
    if d["kind"] == "folder":
        p = Path(d["path"])
        return {"ok": p.is_dir(), "kind": "synced folder", "path": str(p),
                "note": "Folder exists." if p.is_dir() else "This folder does not exist yet; it is created on publish."}
    token = _graph_token()
    base = _drive_base(d, token)
    drive = _http("GET", base, None, {"Authorization": f"Bearer {token}"})
    return {"ok": True, "kind": d["kind"], "drive": drive.get("name"), "web_url": drive.get("webUrl"),
            "folder": d.get("folder", "")}


@mcp.tool()
def list_published_files() -> dict:
    """List the files in the local output folder (newest first) with size and time."""
    files = sorted((_home() / "output").glob("*.*"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {"folder": str(_home() / "output"),
            "files": [{"name": p.name, "bytes": p.stat().st_size,
                       "modified": dt.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")}
                      for p in files[:100]]}


# ---------------------------------------------------------------------------------------------- schedule
@mcp.tool()
def get_refresh_schedule(time: str = "07:00", report: str = "") -> dict:
    """Commands to refresh saved reports every day at a time (Windows Task Scheduler, macOS/Linux cron)."""
    if not re.fullmatch(r"([01]?\d|2[0-3]):[0-5]\d", time or ""):
        raise ToolError("time must be HH:MM in 24-hour format, e.g. 07:00.")
    hh, mm = time.split(":")
    entry = Path(sys.argv[0]).resolve() if Path(sys.argv[0]).name == "launch.py" else Path(__file__).resolve()
    args = f"--refresh {_slug(report)}" if report else "--refresh-all"
    py = sys.executable
    task = f"ReportDashboardStudio-{_slug(report) if report else 'all'}"
    return {
        "windows": f'schtasks /Create /SC DAILY /ST {int(hh):02d}:{mm} /TN "{task}" /TR "\\"{py}\\" \\"{entry}\\" {args}" /F',
        "mac_linux_cron": f'{int(mm)} {int(hh)} * * * "{py}" "{entry}" {args} >> "{_home() / "logs" / "cron.log"}" 2>&1',
        "run_now_to_test": f'"{py}" "{entry}" {args}',
        "credentials": f"The scheduler does not see Claude's settings. Put them in {_home() / 'refresh.env'} "
                       "(write_refresh_env_template creates it; the user types the passwords) or as user environment "
                       "variables.",
        "note": "Give these commands to the user to run themselves. The computer must be on (or use a server / VM).",
    }


@mcp.tool()
def write_refresh_env_template() -> dict:
    """Create refresh.env (settings for the unattended refresh) with the current non-secret settings; passwords blank."""
    path = _home() / "refresh.env"
    if path.exists():
        return {"exists": str(path), "note": "Left unchanged. The user edits it in a text editor."}
    lines = ["# Report & Dashboard Studio: settings for the scheduled daily refresh.",
             "# Fill in the passwords yourself. Keep this file private (only your user account should read it).", ""]
    for key in _ENV_KEYS:
        if key == "RDS_HOME":
            continue
        value = "" if key in _SECRET_KEYS else os.environ.get(key, "")
        lines.append(f"{key}={value}")
    for cfg in _connections().values():
        for env in (cfg.get("password_env"), cfg.get("url_env")):
            if env:
                lines.append(f"{env}=")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return {"created": str(path), "next": "Open it, type the passwords / client secret, save. Then test with the "
                                          "run_now_to_test command from get_refresh_schedule."}


@mcp.tool()
def show_refresh_log(lines: int = 50) -> dict:
    """Show the last lines of the scheduled-refresh log."""
    p = _home() / "logs" / "refresh.log"
    if not p.is_file():
        return {"log": [], "note": "No refresh has run yet."}
    return {"log": p.read_text(encoding="utf-8").splitlines()[-_cap(lines, 500):]}


# ---------------------------------------------------------------------------------------------- entry point
def _cli(argv: list[str]) -> int:
    _load_env_file(_home() / "refresh.env")
    _clean_env()
    try:
        if argv[0] == "--refresh-all":
            result = refresh_all_reports(True)
            failed = [n for n, r in result["results"].items() if r.get("error") or r.get("errors")]
        else:
            result, failed = {argv[1]: _refresh(argv[1], True)}, []
            failed = [n for n, r in result.items() if r.get("errors")]
    except ToolError as e:
        print(f"REFRESH FAILED: {e}", file=sys.stderr)
        _log(f"FAILED {e}")
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    return 1 if failed else 0


_clean_env()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in ("--refresh-all", "--refresh"):
        if sys.argv[1] == "--refresh" and len(sys.argv) < 3:
            sys.exit("Usage: --refresh <report-name>  or  --refresh-all")
        sys.exit(_cli(sys.argv[1:]))
    mcp.run()
