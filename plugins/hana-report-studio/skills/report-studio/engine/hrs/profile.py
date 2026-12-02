"""Profile a dataset without loading it into a chat: staged dataset, Excel sheet(s) or CSV.

Output: compact JSON + a short markdown summary (row count, per-column type, nulls,
distinct estimate, min/max, top values). Safe for millions of rows (streams chunks).
"""
import json
import os
from collections import Counter

import pandas as pd

DISTINCT_CAP = 20000


class ColStats:
    def __init__(self, name):
        self.name, self.n, self.nulls = name, 0, 0
        self.kind = None
        self.min = self.max = None
        self.sum = 0.0
        self.values = set()
        self.capped = False
        self.top = Counter()

    def add(self, s):
        self.n += len(s)
        nn = s.dropna()
        self.nulls += len(s) - len(nn)
        if not len(nn):
            return
        if pd.api.types.is_numeric_dtype(nn) and not pd.api.types.is_bool_dtype(nn):
            k = "number"
            self.sum += float(nn.sum())
        elif pd.api.types.is_datetime64_any_dtype(nn):
            k = "date"
        else:
            k = "text"
            nn = nn.astype(str)
        self.kind = self.kind or k
        try:
            mn, mx = nn.min(), nn.max()
            self.min = mn if self.min is None else min(self.min, mn)
            self.max = mx if self.max is None else max(self.max, mx)
        except TypeError:
            pass
        if not self.capped:
            self.values.update(nn.unique()[:DISTINCT_CAP].tolist())
            if len(self.values) > DISTINCT_CAP:
                self.capped = True
                self.values = set()
        if k == "text":
            self.top.update(nn.value_counts().head(20).to_dict())

    def to_dict(self):
        d = {"column": self.name, "type": self.kind or "empty",
             "null_pct": round(100 * self.nulls / self.n, 1) if self.n else 0,
             "distinct": f">{DISTINCT_CAP}" if self.capped else len(self.values),
             "min": str(self.min) if self.min is not None else None,
             "max": str(self.max) if self.max is not None else None}
        if self.kind == "number":
            d["sum"] = round(self.sum, 2)
        if self.kind == "text":
            d["top"] = [k for k, _ in self.top.most_common(5)]
        return d


def profile_chunks(chunks, label):
    stats, rows = {}, 0
    for df in chunks:
        rows += len(df)
        for c in df.columns:
            stats.setdefault(c, ColStats(c)).add(df[c])
    return {"dataset": label, "rows": rows, "columns": [s.to_dict() for s in stats.values()]}


def to_markdown(p):
    lines = [f"### {p['dataset']} - {p['rows']:,} rows, {len(p['columns'])} columns", "",
             "| Column | Type | Null % | Distinct | Min | Max | Top values |", "|---|---|---|---|---|---|---|"]
    for c in p["columns"]:
        lines.append(f"| {c['column']} | {c['type']} | {c['null_pct']} | {c['distinct']} | "
                     f"{(c['min'] or '')[:20]} | {(c['max'] or '')[:20]} | {', '.join(map(str, c.get('top', [])))[:60]} |")
    return "\n".join(lines)


def profile_path(path, sheet=None, out_dir=None):
    from .sources import excel_chunks
    results = []
    if path.lower().endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True)
        names = wb.sheetnames
        wb.close()
        def is_continuation(n):
            return n.endswith(")") and " (" in n and n.rsplit(" (", 1)[0] in names
        bases = [sheet] if sheet else [n for n in names if not is_continuation(n)]
        bases = [b for b in bases if b not in ("Refresh Log",)]
        for b in bases:
            results.append(profile_chunks(excel_chunks(path, b), b))
    else:
        results.append(profile_chunks(pd.read_csv(path, chunksize=50000, low_memory=False), os.path.basename(path)))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, "profile.json"), "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2, default=str)
    return results
