"""Streaming aggregation: turn staged datasets into small, dashboard-ready slot results.

Bindings (report.yaml -> bindings.<slot_id>) - three shapes:

KPI     {dataset, value: COL, agg: sum|avg|count|min|max|nunique}  or  {agg: ratio, numerator, denominator}
        optional: date: COL, grain: day|week|month|quarter|year, mode: latest|total, spark_points: 12
CHART   {dataset, x: COL, y: COL | [COL,...], agg: sum, series: COL, grain: (if x is a date),
         sort: asc|desc|none, top_n: N, others: true}
TABLE   {dataset, columns: [...], group_by: [...], agg: {OUT: "sum" | "sum:COL" | "ratio:A/B" | "nunique:COL"},
         sort_by: COL, ascending: false, top_n: 50, labels: {COL: "Label"}, formats: {COL: currency}}
All     where: "pandas query expression", title, format, labels
"""
import math
import re

import pandas as pd

from .stage import iter_staged, read_manifest

GRAINS = {"day", "week", "month", "quarter", "year"}
MONEY = re.compile(r"(SALES|REVENUE|AMOUNT|AMT|VALUE|COST|PRICE|MARGIN|PROFIT|SPEND|GMV|NET|GROSS|DISCOUNT|CLV)", re.I)
PCT = re.compile(r"(PCT|PERCENT|RATE|RATIO|SHARE|_%|%)", re.I)


def pretty(name):
    """NET_SALES -> Net Sales, MARGIN_PCT -> Margin %, AOV stays AOV."""
    n = str(name)
    if n.isupper() and "_" not in n and len(n) <= 4:
        return n
    words = [w for w in re.split(r"[_\s]+", n) if w]
    out = []
    for w in words:
        u = w.upper()
        out.append("%" if u in ("PCT", "PERCENT") else "#" if u in ("NUM", "NO") else u if u in ("ID", "SKU", "AOV", "ASP", "YTD", "MTD", "YOY", "KPI", "UOM") else w.capitalize())
    return " ".join(out)


def guess_format(name):
    n = str(name)
    if PCT.search(n):
        return "percent"
    if MONEY.search(n) and not re.search(r"(QTY|UNITS|COUNT|CNT|NUM|_ID|DAYS)", n, re.I):
        return "currency"
    return "number"


def _floor(s, grain):
    s = pd.to_datetime(s, errors="coerce")
    if grain == "day":
        return s.dt.normalize()
    if grain == "week":
        return s.dt.to_period("W-SUN").dt.start_time
    if grain == "month":
        return s.dt.to_period("M").dt.start_time
    if grain == "quarter":
        return s.dt.to_period("Q").dt.start_time
    if grain == "year":
        return s.dt.to_period("Y").dt.start_time
    raise ValueError(f"Unknown grain '{grain}'")


def _parse_measure(out, expr):
    """'sum' | 'sum:COL' | 'ratio:A/B' | 'nunique:COL' -> (out, op, col_or_tuple)"""
    expr = str(expr)
    if ":" in expr:
        op, arg = expr.split(":", 1)
    else:
        op, arg = expr, out
    op = op.strip().lower()
    if op == "ratio":
        a, b = arg.split("/", 1)
        return out, "ratio", (a.strip(), b.strip())
    if op in ("mean", "average"):
        op = "avg"
    if op not in ("sum", "count", "avg", "min", "max", "nunique"):
        raise ValueError(f"Unknown aggregation '{op}'")
    return out, op, arg.strip()


class _Acc:
    """Mergeable group-by accumulator over many chunks."""

    def __init__(self, keys, measures):
        self.keys = keys or ["__all"]
        self.measures = measures
        self.base = set()     # (col, stat)
        self.distinct = set()  # cols needing nunique
        for _, op, col in measures:
            if op == "ratio":
                self.base |= {(col[0], "sum"), (col[1], "sum")}
            elif op == "avg":
                self.base |= {(col, "sum"), (col, "count")}
            elif op == "nunique":
                self.distinct.add(col)
            else:
                self.base.add((col, op))
        self.parts, self.dparts = [], {c: [] for c in self.distinct}
        self.rows = 0

    def needed_columns(self):
        cols = set(k for k in self.keys if k != "__all")
        cols |= {c for c, _ in self.base if c != "*"} | self.distinct
        return cols

    def add(self, df):
        if df.empty:
            return
        self.rows += len(df)
        if self.keys == ["__all"]:
            df = df.assign(__all=1)
        g = df.groupby(self.keys, dropna=False, sort=False)
        frame = {"__rows": g.size()}
        for col, stat in self.base:
            if col == "*":
                continue
            s = pd.to_numeric(df[col], errors="coerce") if stat in ("sum", "avg") else df[col]
            frame[f"{col}|{stat}"] = s.groupby([df[k] for k in self.keys], dropna=False, sort=False).agg(stat)
        self.parts.append(pd.DataFrame(frame))
        for c in self.distinct:
            self.dparts[c].append(df[self.keys + [c]].drop_duplicates())
        if len(self.parts) > 25:
            self._compact()

    def _how(self, col):
        if col == "__rows":
            return "sum"
        stat = col.split("|")[-1]
        return {"sum": "sum", "count": "sum", "min": "min", "max": "max"}[stat]

    def _compact(self):
        if self.parts:
            big = pd.concat(self.parts)
            self.parts = [big.groupby(level=list(range(len(self.keys))), dropna=False)
                          .agg({c: self._how(c) for c in big.columns})]
        for c in self.distinct:
            if self.dparts[c]:
                self.dparts[c] = [pd.concat(self.dparts[c]).drop_duplicates()]

    def result(self):
        self._compact()
        if not self.parts:
            return pd.DataFrame(columns=[k for k in self.keys] + [m[0] for m in self.measures])
        base = self.parts[0]
        base.index.names = self.keys
        out = pd.DataFrame(index=base.index)
        for name, op, col in self.measures:
            if op == "ratio":
                num, den = base[f"{col[0]}|sum"], base[f"{col[1]}|sum"]
                out[name] = num / den.where(den != 0)
            elif op == "avg":
                out[name] = base[f"{col}|sum"] / base[f"{col}|count"].where(base[f"{col}|count"] != 0)
            elif op == "count" and col == "*":
                out[name] = base["__rows"]
            elif op == "nunique":
                d = self.dparts[col][0] if self.dparts[col] else pd.DataFrame(columns=self.keys + [col])
                out[name] = d.groupby(self.keys, dropna=False)[col].nunique().reindex(out.index)
            else:
                out[name] = base[f"{col}|{op}"]
        out = out.reset_index()
        if self.keys == ["__all"]:
            out = out.drop(columns="__all")
        return out


def _stream(spec, b, keys, measures, prep=None, extra_cols=()):
    acc = _Acc(keys, measures)
    cols = acc.needed_columns() | set(extra_cols)
    where = b.get("where")
    man = read_manifest(spec, b["dataset"])
    if man is None:
        raise RuntimeError(f"Dataset '{b['dataset']}' not extracted")
    missing = [c for c in cols if c not in man["columns"]]
    if missing:
        raise KeyError(f"Columns {missing} not in dataset '{b['dataset']}'. Available: {man['columns']}")
    read_cols = None if where else sorted(cols)
    for df in iter_staged(spec, b["dataset"], columns=read_cols):
        if where:
            df = df.query(where, engine="python")
        if prep:
            df = prep(df)
        acc.add(df)
    return acc.result(), acc.rows


def _clean_val(v):
    """Convert numpy/pandas scalars to JSON-safe Python values."""
    if v is None or isinstance(v, str):
        return v
    try:
        if pd.isna(v):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(v, pd.Timestamp):
        return v.strftime("%Y-%m-%d") if v == v.normalize() else v.isoformat()
    if hasattr(v, "isoformat"):
        return v.isoformat()
    if hasattr(v, "item"):
        v = v.item()
    if isinstance(v, float):
        return None if math.isinf(v) else round(v, 6)
    return v


def _next_start(ts, grain):
    ts = pd.Timestamp(ts)
    return {"day": ts + pd.Timedelta(days=1), "week": ts + pd.Timedelta(days=7),
            "month": ts + pd.DateOffset(months=1), "quarter": ts + pd.DateOffset(months=3),
            "year": ts + pd.DateOffset(years=1)}[grain]


def _drop_incomplete(spec, b, r, col, date, grain):
    """Drop the last bucket when the data does not yet cover the whole period (e.g. month-to-date)."""
    if not (b.get("complete_periods_only", True) and len(r)):
        return r
    mx, _ = _stream(spec, {**b, "where": b.get("where")}, [], [("mx", "max", date)])
    maxd = pd.to_datetime(mx["mx"].iloc[0]) if len(mx) else None
    last = pd.Timestamp(r[col].max())
    if maxd is not None and maxd.normalize() < _next_start(last, grain) - pd.Timedelta(days=1):
        r = r[r[col] != last]
    return r


# ------------------------------------------------------------------ slot kinds
def kpi(spec, b):
    if b.get("agg") == "ratio":
        m = ("value", "ratio", (b["numerator"], b["denominator"]))
    else:
        m = ("value", (b.get("agg") or "sum").lower(), b.get("value", "*"))
        if m[1] == "count" and m[2] == "*":
            pass
    date, grain = b.get("date"), b.get("grain")
    fmt = b.get("format") or ("percent" if m[1] == "ratio" else guess_format(b.get("value", "")))
    if not (date and grain):
        r, n = _stream(spec, b, [], [m])
        v = r["value"].iloc[0] if len(r) else None
        return {"kind": "kpi", "value": _clean_val(v), "format": fmt, "rows": n}
    prep = lambda df: df.assign(**{date: _floor(df[date], grain)})  # noqa: E731
    r, n = _stream(spec, b, [date], [m], prep=prep)
    r = r.dropna(subset=[date]).sort_values(date)
    r = _drop_incomplete(spec, b, r, date, date, grain)
    pts = int(b.get("spark_points", 12))
    spark = r.tail(pts)
    mode = b.get("mode", "latest")
    if mode == "total":
        total_m = ("value", m[1], m[2])
        t, _ = _stream(spec, b, [], [total_m])
        v = t["value"].iloc[0] if len(t) else None
        prev = None
    else:
        v = r["value"].iloc[-1] if len(r) else None
        prev = r["value"].iloc[-2] if len(r) > 1 else None
    delta = None
    if v is not None and prev not in (None, 0) and not pd.isna(prev):
        delta = (v - prev) if fmt == "percent" else (v - prev) / abs(prev)
    period = r[date].iloc[-1] if len(r) else None
    return {
        "kind": "kpi", "value": _clean_val(v), "prev": _clean_val(prev), "delta": _clean_val(delta),
        "delta_kind": "pp" if fmt == "percent" else "pct", "grain": grain, "mode": mode,
        "period": _clean_val(period), "format": fmt, "rows": n,
        "spark": {"labels": [_clean_val(x) for x in spark[date]], "data": [_clean_val(x) for x in spark["value"]]},
    }


def chart(spec, b):
    x = b["x"]
    ys = b.get("y", "*")
    ys = ys if isinstance(ys, list) else [ys]
    agg = (b.get("agg") or ("count" if ys == ["*"] else "sum")).lower()
    measures = []
    for y in ys:
        if isinstance(y, dict):  # {name: "ratio:A/B"}
            (name, expr), = y.items()
            measures.append(_parse_measure(name, expr))
        elif str(y).startswith("ratio:"):
            measures.append(_parse_measure(y, y))
        else:
            measures.append((y if y != "*" else "Count", agg, y))
    series_col, grain = b.get("series"), b.get("grain")
    keys = [x] + ([series_col] if series_col else [])
    prep = (lambda df: df.assign(**{x: _floor(df[x], grain)})) if grain else None
    r, n = _stream(spec, b, keys, measures, prep=prep)
    r = r.dropna(subset=[x])
    if grain:
        r = _drop_incomplete(spec, b, r, x, x, grain)
    is_date = bool(grain) or pd.api.types.is_datetime64_any_dtype(r[x])
    sort = b.get("sort", "asc" if is_date else "desc")
    first = measures[0][0]
    if series_col:
        piv = r.pivot_table(index=x, columns=series_col, values=first, aggfunc="sum")
        order = piv.sum(axis=1)
        if sort == "desc":
            piv = piv.loc[order.sort_values(ascending=False).index]
        elif sort == "asc":
            piv = piv.sort_index()
        if b.get("top_n") and not is_date:
            piv = piv.head(int(b["top_n"]))
        scols = piv.sum().sort_values(ascending=False).index
        if b.get("series_top_n"):
            keep = list(scols[: int(b["series_top_n"])])
            other = piv.drop(columns=keep).sum(axis=1) if len(scols) > len(keep) else None
            piv = piv[keep]
            if other is not None:
                piv["Others"] = other
            scols = piv.columns
        labels = [_clean_val(v) for v in piv.index]
        series = [{"name": str(c), "data": [_clean_val(v) for v in piv[c]]} for c in scols]
    else:
        if sort == "desc":
            r = r.sort_values(first, ascending=False)
        elif sort == "asc":
            r = r.sort_values(x)
        if b.get("top_n") and not is_date:
            k = int(b["top_n"])
            if b.get("others") and len(r) > k and measures[0][1] in ("sum", "count"):
                rest = r.iloc[k:][[m[0] for m in measures]].sum()
                r = pd.concat([r.head(k), pd.DataFrame([{x: "Others", **rest.to_dict()}])])
            else:
                r = r.head(k)
        labels = [_clean_val(v) for v in r[x]]
        series = [{"name": b.get("labels", {}).get(m[0], pretty(m[0]) if m[0] != "Count" else "Count"), "data": [_clean_val(v) for v in r[m[0]]]}
                  for m in measures]
    fmt = b.get("format") or ("percent" if measures[0][1] == "ratio" else guess_format(measures[0][2] if isinstance(measures[0][2], str) else measures[0][0]))
    return {"kind": "chart", "labels": labels, "series": series, "x_is_date": is_date,
            "grain": grain, "format": fmt, "rows": n}


def table(spec, b):
    labels = b.get("labels", {})
    formats = b.get("formats", {})
    top = int(b.get("top_n", 50))
    asc = bool(b.get("ascending", False))
    if b.get("group_by"):
        keys = b["group_by"]
        measures = [_parse_measure(k, v) for k, v in (b.get("agg") or {}).items()]
        r, n = _stream(spec, b, keys, measures)
        cols = b.get("columns") or (keys + [m[0] for m in measures])
    else:
        cols = b["columns"]
        sort_by = b.get("sort_by")
        best, n = None, 0
        man = read_manifest(spec, b["dataset"])
        miss = [c for c in cols if c not in man["columns"]]
        if miss:
            raise KeyError(f"Columns {miss} not in dataset '{b['dataset']}'")
        for df in iter_staged(spec, b["dataset"], columns=None if b.get("where") else sorted(set(cols) | ({sort_by} if sort_by else set()))):
            if b.get("where"):
                df = df.query(b["where"], engine="python")
            n += len(df)
            df = df[cols]
            if sort_by:
                cand = df if best is None else pd.concat([best, df])
                best = cand.sort_values(sort_by, ascending=asc).head(top)
            else:
                best = df if best is None else pd.concat([best, df]).head(top)
                if len(best) >= top:
                    break
        r = best if best is not None else pd.DataFrame(columns=cols)
    sort_by = b.get("sort_by")
    if sort_by and sort_by in r.columns:
        r = r.sort_values(sort_by, ascending=asc)
    r = r.head(top)
    columns = []
    for c in cols:
        if c in r.columns:
            dt = r[c].dtype
            f = formats.get(c) or ("date" if pd.api.types.is_datetime64_any_dtype(dt)
                                   else guess_format(c) if pd.api.types.is_numeric_dtype(dt) else "text")
            columns.append({"name": c, "label": labels.get(c, pretty(c)), "format": f})
    rows = [[_clean_val(v) for v in rec] for rec in r[[c["name"] for c in columns]].itertuples(index=False)]
    return {"kind": "table", "columns": columns, "rows": rows, "rows_scanned": n}


def kind_of(slot_type, b):
    t = (slot_type or "").lower()
    if t == "kpi" or (not t and ("value" in b or b.get("agg") == "ratio") and "x" not in b):
        return "kpi"
    if t == "table" or (not t and "columns" in b):
        return "table"
    return "chart"


def compute_slots(spec, slot_defs, log):
    """slot_defs: {slot_id: {type, ...}} from the template manifest."""
    out, errors = {}, {}
    bindings = spec.get("bindings") or {}
    for sid, b in bindings.items():
        if b is None or b.get("disabled"):
            continue
        sdef = slot_defs.get(sid, {})
        k = kind_of(sdef.get("type"), b)
        try:
            res = {"kpi": kpi, "chart": chart, "table": table}[k](spec, b)
            if b.get("title"):
                res["title"] = b["title"]
            if b.get("subtitle"):
                res["subtitle"] = b["subtitle"]
            out[sid] = res
        except Exception as e:  # keep going; report all binding problems at once
            errors[sid] = f"{type(e).__name__}: {e}"
            log(f"  ! slot '{sid}': {errors[sid]}")
    unbound = [s for s in slot_defs if s not in bindings]
    if unbound:
        log(f"  note: template slots without bindings (will show 'No data'): {', '.join(unbound)}")
    return out, errors
