"""Excel workbook builder (xlsxwriter, constant-memory streaming).

Workbook layout:
  Report Info     cover: title, refresh time, source, dataset row counts, how the dashboard uses this file
  Dashboard Data  long-format slot aggregates -> the HTML dashboard reads this sheet ("Load Excel")
  <dataset> ...   one sheet per dataset; splits into 'Name (2)', 'Name (3)' past Excel's row limit
  Refresh Log     last N refresh runs (carried over from the previous file)
"""
import datetime as _dt
import json
import os
import re
import time

import pandas as pd
import xlsxwriter

from .aggregate import guess_format
from .stage import iter_staged, read_manifest

EXCEL_MAX = 1_048_576 - 1  # rows per sheet (minus header)
INVALID = re.compile(r"[\[\]\:\*\?\/\\]")


def _sheet_name(name, used):
    base = INVALID.sub("-", str(name))[:28] or "Data"
    n, cand = 1, base
    while cand.lower() in used:
        n += 1
        cand = f"{base[:24]} ({n})"
    used.add(cand.lower())
    return cand


def _currency_fmt(cur):
    sym = {"INR": "₹", "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "AUD": "A$", "SGD": "S$", "AED": "AED "}.get(cur, cur + " ")
    return f'"{sym}"#,##0.00' if not sym.endswith(" ") else f'"{sym}"#,##0.00'


def read_previous_log(path, keep):
    """Carry the refresh history forward from the previous workbook (if readable)."""
    if not os.path.exists(path):
        return []
    try:
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        if "Refresh Log" not in wb.sheetnames:
            wb.close()
            return []
        rows = list(wb["Refresh Log"].iter_rows(values_only=True))
        wb.close()
        return [list(r) for r in rows[1:] if r and r[0]][: keep - 1]
    except Exception:
        return []


def slot_rows(slots):
    """Flatten slot results into the long 'Dashboard Data' table."""
    out = []
    for sid, r in slots.items():
        k = r["kind"]
        meta = {kk: r.get(kk) for kk in ("title", "subtitle", "format", "grain", "x_is_date", "delta_kind", "mode") if r.get(kk) is not None}
        out.append([sid, k, "meta", None, None, None, json.dumps(meta)])
        if k == "kpi":
            for part in ("value", "prev", "delta", "period"):
                out.append([sid, k, part, None, None, None, r.get(part)])
            for lab, v in zip(r.get("spark", {}).get("labels", []), r.get("spark", {}).get("data", [])):
                out.append([sid, k, "spark", None, lab, None, v])
        elif k == "chart":
            for s in r["series"]:
                for i, (lab, v) in enumerate(zip(r["labels"], s["data"])):
                    out.append([sid, k, "point", i, lab, s["name"], v])
        elif k == "table":
            for j, c in enumerate(r["columns"]):
                out.append([sid, k, "column", j, c["label"], c["name"], c["format"]])
            for i, row in enumerate(r["rows"]):
                for j, v in enumerate(row):
                    out.append([sid, k, "cell", i, None, r["columns"][j]["name"], v])
    return out


def build_workbook(spec, slots, run_info, log):
    from .spec import resolve
    path = resolve(spec, spec["outputs"]["excel"])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    keep = int(spec["outputs"].get("keep_runs", 60))
    history = read_previous_log(path, keep)
    tmp = os.path.join(os.path.dirname(path), f"~hrs_{os.getpid()}_{os.path.basename(path)}")
    rep = spec["report"]
    cur = rep.get("currency", "INR")

    wb = xlsxwriter.Workbook(tmp, {"constant_memory": True, "strings_to_numbers": False,
                                   "strings_to_urls": False, "default_date_format": "yyyy-mm-dd"})
    F = {
        "title": wb.add_format({"bold": True, "font_size": 18, "font_color": "#0B2545"}),
        "sub": wb.add_format({"font_size": 11, "font_color": "#5B6B7F"}),
        "h": wb.add_format({"bold": True, "font_color": "#FFFFFF", "bg_color": "#0B2545", "border": 0, "valign": "vcenter"}),
        "k": wb.add_format({"bold": True, "font_color": "#0B2545"}),
        "txt": wb.add_format({}),
        "wrap": wb.add_format({"text_wrap": True, "valign": "top"}),
        "int": wb.add_format({"num_format": "#,##0"}),
        "num": wb.add_format({"num_format": "#,##0.00"}),
        "currency": wb.add_format({"num_format": _currency_fmt(cur)}),
        "percent": wb.add_format({"num_format": "0.0%"}),
        "date": wb.add_format({"num_format": "yyyy-mm-dd"}),
        "datetime": wb.add_format({"num_format": "yyyy-mm-dd hh:mm"}),
        "note": wb.add_format({"italic": True, "font_color": "#B54708"}),
    }
    used = {"report info", "dashboard data", "refresh log"}
    plan, sheet_counts = [], []
    for ds in spec["datasets"]:
        man = read_manifest(spec, ds["name"])
        if man is None:
            raise RuntimeError(f"Dataset '{ds['name']}' not extracted")
        plan.append((ds, man))

    # ---- Report Info (written first so it is the first tab)
    info = wb.add_worksheet("Report Info")
    info.hide_gridlines(2)
    info.set_column(0, 0, 26)
    info.set_column(1, 1, 22)
    info.set_column(2, 4, 16)
    info.set_column(5, 5, 60)
    info.write(0, 0, rep.get("title", "Report"), F["title"])
    info.write(1, 0, rep.get("subtitle", ""), F["sub"])
    kv = [
        ("Refreshed at", run_info["finished"]),
        ("Source", run_info["source"]),
        ("Dashboard", os.path.basename(resolve(spec, spec["outputs"]["html"]))),
        ("Spec", os.path.basename(spec["_path"]) + "  (hash " + run_info["spec_hash"] + ")"),
        ("Engine", "HANA Report Studio " + run_info["engine"]),
    ]
    for i, (k, v) in enumerate(kv):
        info.write(3 + i, 0, k, F["k"])
        info.write(3 + i, 1, v)
    r0 = 10
    for j, h in enumerate(["Dataset", "Sheet(s)", "Rows", "Columns", "Extracted at", "Notes"]):
        info.write(r0, j, h, F["h"])
    max_rows = int(spec["outputs"].get("excel_max_rows", 2_000_000))
    rr = r0 + 1
    for ds, man in plan:
        mode = ds["excel"]["mode"]
        note = ds.get("description", "")
        if mode == "skip":
            note = (note + " | " if note else "") + "Not written to Excel (dashboard only)"
        elif man["rows"] > max_rows:
            note = (note + " | " if note else "") + f"Truncated to first {max_rows:,} rows (full data in staged files)"
        n_sheets = 0 if mode == "skip" else max(1, -(-min(man["rows"], max_rows) // EXCEL_MAX))
        info.write(rr, 0, ds["name"])
        info.write(rr, 1, ds["excel"]["sheet"] + (f" (+{n_sheets-1})" if n_sheets > 1 else ""))
        info.write_number(rr, 2, man["rows"], F["int"])
        info.write_number(rr, 3, len(man["columns"]), F["int"])
        info.write(rr, 4, man.get("extracted_at", ""))
        info.write(rr, 5, note, F["wrap"])
        rr += 1
    rr += 1
    info.write(rr, 0, "How this file is used", F["k"])
    info.write(rr + 1, 0, "The HTML dashboard reads the 'Dashboard Data' sheet. Open the dashboard and click "
                          "'Load Excel' (or host both files together) to show the latest refresh. Do not rename that sheet.",
               F["wrap"])
    errs = run_info.get("slot_errors") or {}
    if errs:
        info.write(rr + 3, 0, "Binding warnings", F["note"])
        for i, (s, e) in enumerate(errs.items()):
            info.write(rr + 4 + i, 0, s, F["note"])
            info.write(rr + 4 + i, 1, e, F["note"])

    # ---- Dashboard Data
    dd = wb.add_worksheet("Dashboard Data")
    hdr = ["Slot", "Kind", "Part", "Row", "Label", "Series", "Value"]
    for j, h in enumerate(hdr):
        dd.write(0, j, h, F["h"])
    dd.set_column(0, 2, 16)
    dd.set_column(4, 5, 22)
    dd.set_column(6, 6, 18)
    i = 0
    for i, row in enumerate(slot_rows(slots), start=1):
        for j, v in enumerate(row):
            if v is None:
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                dd.write_number(i, j, v)
            else:
                dd.write_string(i, j, str(v))
    dd.freeze_panes(1, 0)
    dd.autofilter(0, 0, max(i, 1), len(hdr) - 1)

    # ---- Data sheets (streamed)
    for ds, man in plan:
        if ds["excel"]["mode"] == "skip":
            continue
        cols = man["columns"]
        overrides = ds.get("formats", {})
        fmts = []
        for c in cols:
            t = man["dtypes"].get(c, "object")
            f = overrides.get(c)
            if not f:
                if t.startswith("datetime"):
                    f = "date"
                elif t.startswith("int"):
                    f = "int" if guess_format(c) != "currency" else "currency"
                elif t.startswith("float"):
                    f = guess_format(c)
                    f = "num" if f == "number" else f
                else:
                    f = "txt"
            fmts.append(F.get(f, F["txt"]))
        widths = [min(max(len(str(c)) + 2, 10), 45) for c in cols]
        ws, row, written, sheet_no = None, 0, 0, 0
        cap = min(man["rows"], max_rows)

        def new_sheet():
            nonlocal ws, row, sheet_no
            sheet_no += 1
            base = INVALID.sub("-", str(ds["excel"]["sheet"]))[:24]
            name = base if sheet_no == 1 else f"{base} ({sheet_no})"
            ws = wb.add_worksheet(_sheet_name(name, used))
            for j, c in enumerate(cols):
                ws.write(0, j, c, F["h"])
                ws.set_column(j, j, widths[j] + 4, fmts[j])
            ws.freeze_panes(1, 0)
            ws.autofilter(0, 0, min(cap - written, EXCEL_MAX), len(cols) - 1)
            row = 1

        if cap == 0:
            new_sheet()
        for df in iter_staged(spec, ds["name"]):
            if written >= cap:
                break
            df = df.iloc[: cap - written]
            for c in df.columns:
                if pd.api.types.is_datetime64_any_dtype(df[c]):
                    df[c] = df[c].dt.tz_localize(None) if getattr(df[c].dt, "tz", None) else df[c]
            values = df.astype(object).where(df.notna(), None).values.tolist()
            for rec in values:
                if ws is None or row > EXCEL_MAX:
                    new_sheet()
                for j, v in enumerate(rec):
                    if v is None:
                        continue
                    if isinstance(v, (int, float)) and not isinstance(v, bool):
                        if v != v or v in (float("inf"), float("-inf")):
                            continue
                        ws.write_number(row, j, v, fmts[j])
                    elif isinstance(v, (pd.Timestamp, _dt.datetime, _dt.date)):
                        ws.write_datetime(row, j, pd.Timestamp(v).to_pydatetime(), fmts[j])
                    else:
                        s = str(v)
                        ws.write_string(row, j, s[:32767], fmts[j])
                row += 1
            written += len(values)
        sheet_counts.append((ds["name"], written, sheet_no))
        log(f"  Excel: {ds['name']} -> {written:,} rows on {sheet_no} sheet(s)")

    # ---- Refresh Log
    lg = wb.add_worksheet("Refresh Log")
    lh = ["Finished", "Status", "Seconds", "Rows", "Datasets", "Message"]
    for j, h in enumerate(lh):
        lg.write(0, j, h, F["h"])
    lg.set_column(0, 0, 20)
    lg.set_column(5, 5, 70)
    entries = [[run_info["finished"], run_info["status"], run_info["seconds"], run_info["rows"],
                run_info["datasets"], run_info.get("message", "")]] + history
    for i, e in enumerate(entries[:keep], start=1):
        for j, v in enumerate(e):
            if v is None:
                continue
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                lg.write_number(i, j, v)
            else:
                lg.write_string(i, j, str(v))
    wb.close()

    # ---- atomic replace (handles a workbook left open in Excel on Windows)
    final = path
    try:
        os.replace(tmp, path)
    except PermissionError:
        stamp = time.strftime("%Y%m%d-%H%M")
        root, ext = os.path.splitext(path)
        final = f"{root} (refreshed {stamp}){ext}"
        os.replace(tmp, final)
        log(f"  ! {os.path.basename(path)} is open/locked - wrote {os.path.basename(final)} instead. Close Excel before the next refresh.")
    return final, sheet_counts


def slots_from_workbook(path):
    """Rebuild slot results from a workbook's 'Dashboard Data' sheet (inverse of slot_rows)."""
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    if "Dashboard Data" not in wb.sheetnames:
        wb.close()
        raise ValueError("Workbook has no 'Dashboard Data' sheet (not created by HANA Report Studio). "
                         "Use a spec with source.type: excel instead.")
    meta = {}
    info = wb["Report Info"] if "Report Info" in wb.sheetnames else None
    if info is not None:
        for r in info.iter_rows(min_row=1, max_row=9, values_only=True):
            if r and r[0] == "Refreshed at":
                meta["refreshed"] = str(r[1])
            if r and r[0] == "Source":
                meta["source"] = str(r[1])
        first = next(info.iter_rows(min_row=1, max_row=2, values_only=True), None)
        if first:
            meta["title"] = first[0]
    slots = {}
    for row in wb["Dashboard Data"].iter_rows(min_row=2, values_only=True):
        if not row or row[0] is None:
            continue
        sid, kind, part, idx, label, series, value = (list(row) + [None] * 7)[:7]
        s = slots.setdefault(sid, {"kind": kind})
        if part == "meta":
            s.update(json.loads(value or "{}"))
        elif kind == "kpi":
            if part == "spark":
                sp = s.setdefault("spark", {"labels": [], "data": []})
                sp["labels"].append(label)
                sp["data"].append(value)
            else:
                s[part] = value
        elif kind == "chart":
            s.setdefault("labels", [])
            s.setdefault("series", [])
            ser = next((x for x in s["series"] if x["name"] == series), None)
            if ser is None:
                ser = {"name": series, "data": []}
                s["series"].append(ser)
            i = int(idx)
            if len(s["labels"]) <= i:
                s["labels"].extend([None] * (i + 1 - len(s["labels"])))
                s["labels"][i] = label
            while len(ser["data"]) <= i:
                ser["data"].append(None)
            ser["data"][i] = value
        elif kind == "table":
            if part == "column":
                s.setdefault("columns", []).append({"name": series, "label": label, "format": value})
                s.setdefault("rows", [])
            else:
                i = int(idx)
                rows = s.setdefault("rows", [])
                while len(rows) <= i:
                    rows.append([None] * len(s["columns"]))
                j = next(k for k, c in enumerate(s["columns"]) if c["name"] == series)
                rows[i][j] = value
    wb.close()
    return slots, meta
