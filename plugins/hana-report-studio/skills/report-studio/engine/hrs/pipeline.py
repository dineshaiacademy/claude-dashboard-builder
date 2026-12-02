"""End-to-end refresh: extract -> aggregate -> Excel -> HTML, with logging and exit codes."""
import datetime as _dt
import json
import os
import time
import traceback

from . import __version__
from .aggregate import compute_slots
from .excel_writer import build_workbook
from .render import read_manifest as read_tpl_manifest
from .render import render
from .spec import resolve, resolve_template, spec_hash
from .stage import extract_all, read_manifest


class Logger:
    def __init__(self, spec, quiet=False):
        d = resolve(spec, spec["outputs"]["log_dir"])
        os.makedirs(d, exist_ok=True)
        self.path = os.path.join(d, "refresh.log")
        self.quiet = quiet

    def __call__(self, msg):
        line = f"{_dt.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
        if not self.quiet:
            print(line, flush=True)
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(line + "\n")


def _source_label(spec):
    s = spec["source"]
    t = s.get("type")
    if t == "hana":
        return "SAP HANA" + (f" (key {s['userstore_key']})" if s.get("userstore_key") else "") + (f" schema {s['schema']}" if s.get("schema") else "")
    if t in ("excel", "csv", "sqlite"):
        return f"{t.upper()}: {os.path.basename(str(s.get('path', '')))}"
    return t


def template_slots(spec):
    tp = resolve_template(spec)
    with open(tp, encoding="utf-8") as fh:
        man = read_tpl_manifest(fh.read()) or {}
    return tp, man.get("slots") or {}


def run(spec, steps=("extract", "excel", "html"), only=None, quiet=False):
    log = Logger(spec, quiet)
    t0 = time.time()
    log(f"=== Refresh '{spec['report']['title']}' ({', '.join(steps)}) ===")
    info = {"engine": __version__, "spec_hash": spec_hash(spec), "source": _source_label(spec),
            "status": "OK", "message": ""}
    try:
        if "extract" in steps:
            extract_all(spec, log, only=only)
        mans = {d["name"]: read_manifest(spec, d["name"]) for d in spec["datasets"]}
        info["rows"] = sum((m or {}).get("rows", 0) for m in mans.values())
        info["datasets"] = len(mans)
        tp, slot_defs = template_slots(spec)
        log("Aggregating dashboard slots ...")
        slots, errors = compute_slots(spec, slot_defs, log)
        info["slot_errors"] = errors
        if errors:
            info["status"] = "WARN"
            info["message"] = f"{len(errors)} slot binding(s) failed: " + ", ".join(errors)
        info["finished"] = f"{_dt.datetime.now():%Y-%m-%d %H:%M}"
        info["seconds"] = round(time.time() - t0, 1)
        excel_path = resolve(spec, spec["outputs"]["excel"])
        if "excel" in steps:
            log("Writing Excel workbook ...")
            excel_path, _ = build_workbook(spec, slots, info, log)
            log(f"  Excel ready: {excel_path}")
        info["excel_path"] = excel_path
        if "html" in steps:
            out = resolve(spec, spec["outputs"]["html"])
            render(spec, tp, slots, info, out, log)
            log(f"  Dashboard ready: {out}")
        info["seconds"] = round(time.time() - t0, 1)
        log(f"=== Done in {info['seconds']}s, status {info['status']} ===")
        _write_status(spec, info)
        return 0 if info["status"] == "OK" else 2
    except Exception as e:
        log(f"!!! FAILED: {type(e).__name__}: {e}")
        log(traceback.format_exc())
        info.update(status="FAILED", message=f"{type(e).__name__}: {e}",
                    finished=f"{_dt.datetime.now():%Y-%m-%d %H:%M}", seconds=round(time.time() - t0, 1))
        _write_status(spec, info)
        return 1


def _write_status(spec, info):
    """Small machine-readable status file Claude (or a monitor) can read after a scheduled run."""
    p = os.path.join(resolve(spec, spec["outputs"]["log_dir"]), "last_run.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump({k: v for k, v in info.items()}, fh, indent=2, default=str)
