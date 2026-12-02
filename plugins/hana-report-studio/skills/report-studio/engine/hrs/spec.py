"""Report spec (report.yaml) loading, defaults, parameter substitution and validation."""
import datetime as _dt
import hashlib
import json
import os
import re

import yaml

from . import TEMPLATES_DIR

DEFAULTS = {
    "report": {
        "title": "Report",
        "subtitle": "",
        "currency": "INR",
        "locale": "en-IN",
        "template": "builtin:generic-analytics",
    },
    "source": {"type": "hana", "fetch_size": 50000},
    "outputs": {
        "excel": "output/report.xlsx",
        "html": "output/dashboard.html",
        "data_dir": "data",
        "log_dir": "logs",
        "inline_libs": True,
        "excel_max_rows": 2000000,
        "keep_runs": 60,
    },
    "datasets": [],
    "bindings": {},
    "params": {},
}


class SpecError(Exception):
    pass


def _merge(base, over):
    out = dict(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_dotenv(path):
    """Minimal .env loader (KEY=VALUE lines). Values never overwrite real env vars."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def load_spec(path):
    path = os.path.abspath(path)
    if not os.path.exists(path):
        raise SpecError(f"Spec not found: {path}")
    with open(path, encoding="utf-8") as fh:
        raw = yaml.safe_load(fh) or {}
    spec = _merge(DEFAULTS, raw)
    spec["_path"] = path
    spec["_dir"] = os.path.dirname(path)
    load_dotenv(os.path.join(spec["_dir"], ".env"))
    # normalise datasets
    names = set()
    for ds in spec["datasets"]:
        if "name" not in ds:
            raise SpecError("Every dataset needs a 'name'")
        if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", ds["name"]):
            raise SpecError(f"Dataset name '{ds['name']}' must be letters/digits/underscore")
        if ds["name"] in names:
            raise SpecError(f"Duplicate dataset name '{ds['name']}'")
        names.add(ds["name"])
        ex = ds.get("excel", {})
        if ex is False:
            ex = {"mode": "skip"}
        ex.setdefault("mode", "detail")
        ex.setdefault("sheet", ds.get("title", ds["name"]))
        ds["excel"] = ex
    return spec


def resolve(spec, p):
    """Resolve a path relative to the spec file."""
    if p is None:
        return None
    p = os.path.expandvars(os.path.expanduser(str(p)))
    return p if os.path.isabs(p) else os.path.normpath(os.path.join(spec["_dir"], p))


def resolve_template(spec, ref=None):
    ref = ref or spec["report"]["template"]
    if str(ref).startswith("builtin:"):
        name = ref.split(":", 1)[1]
        p = os.path.join(TEMPLATES_DIR, name + ".html")
        if not os.path.exists(p):
            avail = sorted(f[:-5] for f in os.listdir(TEMPLATES_DIR) if f.endswith(".html"))
            raise SpecError(f"Unknown built-in template '{name}'. Available: {', '.join(avail)}")
        return p
    p = resolve(spec, ref)
    if not os.path.exists(p):
        raise SpecError(f"Template file not found: {p}")
    return p


# ---------------------------------------------------------------- SQL parameters
_TOKEN = re.compile(r"\{\{\s*([a-zA-Z_]+)(?::([^}]+))?\s*\}\}")


def _builtin_param(name, arg, today):
    if name == "today":
        return today.isoformat()
    if name == "yesterday":
        return (today - _dt.timedelta(days=1)).isoformat()
    if name == "days_ago":
        return (today - _dt.timedelta(days=int(arg))).isoformat()
    if name == "months_ago":
        m = today.month - int(arg)
        y = today.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        return _dt.date(y, m, 1).isoformat()
    if name == "start_of_month":
        return today.replace(day=1).isoformat()
    if name == "start_of_year":
        return today.replace(month=1, day=1).isoformat()
    if name == "env":
        v = os.environ.get(arg)
        if v is None:
            raise SpecError(f"Environment variable {arg} referenced in SQL is not set")
        return v
    return None


def render_sql(spec, sql, today=None):
    today = today or _dt.date.today()
    params = spec.get("params") or {}

    def rep(m):
        name, arg = m.group(1), m.group(2)
        if name in params:
            return str(params[name])
        v = _builtin_param(name, arg, today)
        if v is None:
            raise SpecError(f"Unknown SQL parameter {{{{{name}}}}}")
        return v

    return _TOKEN.sub(rep, sql)


def spec_hash(spec):
    clean = {k: v for k, v in spec.items() if not k.startswith("_")}
    return hashlib.sha1(json.dumps(clean, sort_keys=True, default=str).encode()).hexdigest()[:12]
