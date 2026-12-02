"""Data sources. Every source yields pandas DataFrame chunks so any data size streams.

Supported source types (report.yaml -> source.type):
  hana        SAP HANA via hdbcli (hdbuserstore key or env vars)        dataset: sql
  sqlalchemy  Any DB with a SQLAlchemy URL (Postgres, MSSQL, Oracle...)  dataset: sql
  sqlite      Local SQLite file (demo / testing)                         dataset: sql
  excel       An existing workbook (e.g. one this tool created)          dataset: sheet
  csv         CSV / CSV.GZ files                                         dataset: file
"""
import datetime as _dt
import decimal
import glob
import os

import pandas as pd

from .spec import SpecError, render_sql, resolve


def _clean(df):
    """Make DB-API results Excel/aggregation friendly (Decimal -> float, etc.)."""
    for c in df.columns:
        s = df[c]
        if s.dtype == object and len(s):
            sample = s.dropna().head(50)
            if len(sample) and all(isinstance(v, decimal.Decimal) for v in sample):
                df[c] = pd.to_numeric(s, errors="coerce").astype("float64")
            elif len(sample) and all(isinstance(v, (_dt.date, _dt.datetime)) for v in sample):
                df[c] = pd.to_datetime(s, errors="coerce")
            elif len(sample) and all(isinstance(v, (bytes, bytearray)) for v in sample):
                df[c] = s.map(lambda b: b.hex() if isinstance(b, (bytes, bytearray)) else b)
    return df


def _dbapi_chunks(cursor, sql, fetch_size):
    cursor.execute(sql)
    cols = [d[0] for d in cursor.description]
    while True:
        rows = cursor.fetchmany(fetch_size)
        if not rows:
            break
        yield _clean(pd.DataFrame.from_records([tuple(r) for r in rows], columns=cols))


# ------------------------------------------------------------------ HANA
def hana_connect(src):
    try:
        from hdbcli import dbapi
    except ImportError as e:
        raise SpecError("hdbcli is not installed. Run setup (pip install hdbcli).") from e
    kw = {}
    if src.get("userstore_key"):
        kw["key"] = src["userstore_key"]
    else:
        env = {"host": "HANA_HOST", "port": "HANA_PORT", "user": "HANA_USER", "password": "HANA_PASSWORD"}
        env.update(src.get("env") or {})
        pw = os.environ.get(env["password"])
        if not pw and os.environ.get(env["user"]):
            try:  # Windows Credential Manager / macOS Keychain via 'keyring' (hrs_cli.py set-password)
                import keyring
                pw = keyring.get_password(src.get("keyring_service", "hana-report-studio"), os.environ[env["user"]])
                if pw:
                    os.environ[env["password"]] = pw
            except Exception:
                pass
        missing = [v for v in env.values() if not os.environ.get(v)]
        if missing:
            raise SpecError(
                "HANA credentials missing. Set an hdbuserstore key (source.userstore_key) "
                f"or environment variables / .env entries: {', '.join(missing)}"
            )
        kw.update(address=os.environ[env["host"]], port=int(os.environ[env["port"]]),
                  user=os.environ[env["user"]], password=os.environ[env["password"]])
    enc = src.get("encrypt", True)
    kw["encrypt"] = "true" if enc else "false"
    kw["sslValidateCertificate"] = "true" if src.get("validate_certificate", False) else "false"
    conn = dbapi.connect(**kw)
    if src.get("schema"):
        cur = conn.cursor()
        cur.execute(f'SET SCHEMA "{src["schema"]}"')
        cur.close()
    return conn


class Source:
    def __init__(self, spec):
        self.spec = spec
        self.src = spec["source"]
        self.type = self.src.get("type", "hana")
        self.fetch = int(self.src.get("fetch_size", 50000))
        self._conn = None

    # connection lifecycle -------------------------------------------------
    def __enter__(self):
        t = self.type
        if t == "hana":
            self._conn = hana_connect(self.src)
        elif t == "sqlite":
            import sqlite3
            self._conn = sqlite3.connect(resolve(self.spec, self.src["path"]))
        elif t == "sqlalchemy":
            import sqlalchemy
            url = os.path.expandvars(self.src["url"])
            self._engine = sqlalchemy.create_engine(url)
            self._conn = self._engine.raw_connection()
        elif t not in ("excel", "csv"):
            raise SpecError(f"Unknown source type '{t}'")
        return self

    def __exit__(self, *a):
        if self._conn is not None:
            try:
                self._conn.close()
            except Exception:
                pass

    def test(self):
        if self.type == "hana":
            cur = self._conn.cursor()
            cur.execute("SELECT CURRENT_USER, CURRENT_SCHEMA, NOW() FROM DUMMY")
            r = cur.fetchone()
            cur.close()
            return {"user": r[0], "schema": r[1], "server_time": str(r[2])}
        return {"type": self.type, "ok": True}

    # data -----------------------------------------------------------------
    def chunks(self, ds):
        dates = ds.get("parse_dates") or []
        for df in self._chunks(ds):
            for c in dates:
                if c in df.columns:
                    df[c] = pd.to_datetime(df[c], errors="coerce")
            yield df

    def _chunks(self, ds):
        t = self.type
        if t in ("hana", "sqlite", "sqlalchemy"):
            if "sql" not in ds and "sql_file" not in ds:
                raise SpecError(f"Dataset '{ds['name']}' needs 'sql' or 'sql_file'")
            sql = ds.get("sql")
            if ds.get("sql_file"):
                with open(resolve(self.spec, ds["sql_file"]), encoding="utf-8") as fh:
                    sql = fh.read()
            sql = render_sql(self.spec, sql).strip().rstrip(";")
            cur = self._conn.cursor()
            try:
                yield from _dbapi_chunks(cur, sql, self.fetch)
            finally:
                cur.close()
        elif t == "excel":
            yield from excel_chunks(resolve(self.spec, self.src["path"]), ds.get("sheet", ds["name"]), self.fetch)
        elif t == "csv":
            files = sorted(glob.glob(resolve(self.spec, ds["file"])))
            if not files:
                raise SpecError(f"No CSV files match {ds['file']}")
            for f in files:
                for ch in pd.read_csv(f, chunksize=self.fetch, low_memory=False):
                    yield ch


def excel_sheet_names(path, base):
    """A logical dataset may be split across 'Name', 'Name (2)', 'Name (3)'..."""
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True)
    try:
        names = [n for n in wb.sheetnames if n == base or (n.startswith(base + " (") and n.endswith(")"))]
    finally:
        wb.close()
    return names


def excel_chunks(path, sheet, chunk=50000):
    """Stream rows from one logical sheet (incl. split continuation sheets) in chunks."""
    from openpyxl import load_workbook
    sheets = excel_sheet_names(path, sheet)
    if not sheets:
        raise SpecError(f"Sheet '{sheet}' not found in {path}")
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        for sn in sheets:
            ws = wb[sn]
            it = ws.iter_rows(values_only=True)
            header = None
            for row in it:
                if row and any(v is not None for v in row):
                    header = [str(h) if h is not None else f"COL_{i+1}" for i, h in enumerate(row)]
                    break
            if header is None:
                continue
            buf = []
            for row in it:
                if row is None or all(v is None for v in row):
                    continue
                buf.append(row[: len(header)])
                if len(buf) >= chunk:
                    yield pd.DataFrame(buf, columns=header)
                    buf = []
            if buf:
                yield pd.DataFrame(buf, columns=header)
    finally:
        wb.close()
