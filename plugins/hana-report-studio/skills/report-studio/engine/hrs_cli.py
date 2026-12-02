#!/usr/bin/env python3
"""HANA Report Studio - command line.

  init <dir> [--template builtin:retail-executive-sales] [--demo]   create a self-contained report project
  templates                                                       list built-in dashboard templates
  analyze-template <file.html>                                    find chart/KPI/table candidates in any HTML
  instrument <file.html> <slots.json> <out.html>                  turn any HTML into a bindable template
  validate-template <file.html>
  demo-data <file.sqlite> [--rows 300000]                         synthetic retail DB (no HANA needed)
  test-connection <report.yaml>
  extract <report.yaml> [--only a,b]                              stream source -> staged files
  build <report.yaml>                                             staged -> Excel + HTML (no extract)
  render <report.yaml>                                            HTML only (from staged data)
  refresh <report.yaml> [--quiet]                                 extract + Excel + HTML (daily job)
  render-excel <workbook.xlsx> --template T --out out.html        re-render a dashboard from an existing workbook
  profile <file.xlsx|file.csv|report.yaml> [--sheet S] [--dataset D] [--json]
  validate <report.yaml>                                          check spec, template slots, columns
  set-password <hana_user>                                        store password in OS credential vault
  status <report.yaml>                                            show last run result
"""
import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from hrs import PROJECT_FILES_DIR, TEMPLATES_DIR, __version__  # noqa: E402


def _spec(p):
    """Load and check the report settings from the YAML file at the given path."""
    from hrs.spec import load_spec
    return load_spec(p)


def cmd_init(a):
    """Create a report folder and copy the bundled Python engine and setup files into it.

    Prepare a starter report.yaml when needed. In demo mode, also create a local
    SQLite database with sample retail data.
    """
    d = os.path.abspath(a.dir)
    if os.path.exists(os.path.join(d, "report.yaml")) and not a.force:
        sys.exit(f"{d} already has report.yaml (use --force to overwrite engine files only)")
    os.makedirs(d, exist_ok=True)
    eng = os.path.join(d, "engine")
    if os.path.abspath(HERE) != os.path.abspath(eng):
        shutil.rmtree(eng, ignore_errors=True)
        shutil.copytree(HERE, eng, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "project_files"))
    for f in os.listdir(PROJECT_FILES_DIR):
        src = os.path.join(PROJECT_FILES_DIR, f)
        dst = os.path.join(d, f)
        if os.path.isfile(src) and (a.force or not os.path.exists(dst)):
            shutil.copy2(src, dst)
    for sub in ("output", "data", "logs", "templates", "sql"):
        os.makedirs(os.path.join(d, sub), exist_ok=True)
    spec_dst = os.path.join(d, "report.yaml")
    if not os.path.exists(spec_dst) or a.force_spec:
        tname = a.template.split(":", 1)[1] if a.template.startswith("builtin:") else None
        example = os.path.join(TEMPLATES_DIR, f"{tname}.example.yaml") if tname else None
        if example and os.path.exists(example):
            with open(example, encoding="utf-8") as fh:
                txt = fh.read()
            if not a.demo:
                txt = (txt.replace("\n  type: sqlite", "\n  type: hana")
                       .replace("\n  path: data/demo_retail.sqlite", "\n  userstore_key: HRSKEY   # or delete this line and use HANA_* in .env")
                       .replace("# Runs against the bundled demo database out of the box (source.type: sqlite).",
                                "# Configured for SAP HANA. The SQL below uses the demo retail model - replace it with your views."))
            with open(spec_dst, "w", encoding="utf-8") as fh:
                fh.write(txt)
        else:
            shutil.copy2(os.path.join(PROJECT_FILES_DIR, "report.example.yaml"), spec_dst)
    if a.demo:
        from hrs.demo import build
        build(os.path.join(d, "data", "demo_retail.sqlite"), sales_rows=a.rows)
    print(f"Project ready: {d}")


def cmd_templates(a):
    """List the built-in dashboard templates in the terminal or as JSON."""
    from hrs.template_tools import list_templates
    t = list_templates()
    if a.json:
        print(json.dumps(t, indent=2))
        return
    for x in t:
        print(f"{x['id']:<42} {x['name']}  [{x['category']}]  slots={len(x['slots'])}")
        print(f"{'':<42} {x['description']}")


def cmd_analyze(a):
    """Scan an HTML file for charts, tables, and KPIs that could display report data."""
    from hrs.template_tools import analyze
    print(json.dumps(analyze(a.file), indent=2))


def cmd_instrument(a):
    """Use the JSON slot map to mark where report data should appear in an HTML template.

    Write the result to the requested output file and print any problems found.
    """
    from hrs.template_tools import instrument
    with open(a.slots, encoding="utf-8") as fh:
        m = json.load(fh)
    probs = instrument(a.file, m, a.out, name=a.name, keep_original_scripts=a.keep_scripts)
    print("Instrumented:", a.out)
    for p in probs:
        print("  problem:", p)


def cmd_validate_template(a):
    """Check an HTML template, print its slot definitions, and exit with 1 if it has problems."""
    from hrs.render import validate_template
    with open(a.file, encoding="utf-8") as fh:
        man, probs = validate_template(fh.read())
    print(json.dumps({"manifest": man, "problems": probs}, indent=2))
    sys.exit(1 if probs else 0)


def cmd_demo(a):
    """Create a local SQLite database with the requested number of sample sales rows."""
    from hrs.demo import build
    build(a.file, sales_rows=a.rows)


def cmd_test(a):
    """Open the source configured in report.yaml and print the connection test result.

    For SAP HANA, the source runs a small query that returns the current user,
    schema, and server time. The connection closes when the check finishes.
    """
    from hrs.sources import Source
    with Source(_spec(a.spec)) as s:
        print(json.dumps(s.test(), indent=2))


def cmd_run(steps):
    """Create a command handler for the report steps selected by the caller.

    For example, refresh extracts source data, builds the Excel workbook, and
    renders the HTML dashboard in that order.
    """
    def f(a):
        """Run the selected steps with the requested options and return the run's exit code to the shell."""
        from hrs.pipeline import run
        only = a.only.split(",") if getattr(a, "only", None) else None
        sys.exit(run(_spec(a.spec), steps=steps, only=only, quiet=getattr(a, "quiet", False)))
    return f


def cmd_render_excel(a):
    """Build an HTML dashboard from an existing report workbook and the chosen template."""
    from hrs.excel_writer import slots_from_workbook
    from hrs.render import render
    from hrs.spec import DEFAULTS, resolve_template
    slots, meta = slots_from_workbook(a.workbook)
    spec = json.loads(json.dumps(DEFAULTS))
    spec["_dir"] = os.path.dirname(os.path.abspath(a.workbook))
    spec["_path"] = a.workbook
    spec["report"]["title"] = a.title or meta.get("title") or "Dashboard"
    spec["report"]["currency"] = a.currency
    spec["report"]["locale"] = a.locale
    info = {"finished": meta.get("refreshed", ""), "source": meta.get("source", "Excel"),
            "excel_path": os.path.abspath(a.workbook)}
    out = os.path.abspath(a.out)
    render(spec, resolve_template(spec, a.template), slots, info, out, print)
    print("Dashboard:", out)


def cmd_profile(a):
    """Summarize the contents of an Excel file, a CSV file, or extracted report datasets.

    Print the summary as Markdown or JSON.
    """
    from hrs.profile import profile_chunks, profile_path, to_markdown
    if a.target.endswith((".yaml", ".yml")):
        from hrs.stage import iter_staged
        spec = _spec(a.target)
        names = [a.dataset] if a.dataset else [d["name"] for d in spec["datasets"]]
        res = [profile_chunks(iter_staged(spec, n), n) for n in names]
    else:
        res = profile_path(a.target, sheet=a.sheet)
    if a.json:
        print(json.dumps(res, indent=2, default=str))
    else:
        print("\n\n".join(to_markdown(r) for r in res))


def cmd_validate(a):
    """Check how report.yaml maps datasets and columns to places in the dashboard.

    Check column names when extracted data is available. Print problems and
    warnings separately, and exit with 1 if any problems were found.
    """
    from hrs.aggregate import kind_of
    from hrs.pipeline import template_slots
    from hrs.stage import read_manifest
    spec = _spec(a.spec)
    out = {"problems": [], "warnings": []}
    try:
        tp, slots = template_slots(spec)
        out["template"] = tp
    except Exception as e:
        out["problems"].append(str(e))
        slots = {}
    names = {d["name"] for d in spec["datasets"]}
    for sid, b in (spec.get("bindings") or {}).items():
        if sid not in slots:
            out["warnings"].append(f"binding '{sid}' has no matching slot in the template")
        if b.get("dataset") not in names:
            out["problems"].append(f"binding '{sid}' uses unknown dataset '{b.get('dataset')}'")
            continue
        man = read_manifest(spec, b["dataset"])
        if man:
            refs = [b.get(k) for k in ("x", "series", "date", "value", "numerator", "denominator", "sort_by")]
            ys = b.get("y")
            refs += ys if isinstance(ys, list) else [ys]
            refs += b.get("columns") or []
            refs += b.get("group_by") or []
            for k, v in (b.get("agg") or {}).items() if isinstance(b.get("agg"), dict) else []:
                v = str(v)
                if v.startswith("ratio:"):
                    refs += v[6:].split("/")
                elif ":" in v:
                    refs.append(v.split(":", 1)[1])
                else:
                    refs.append(k)
            cols = b.get("group_by") and list((b.get("agg") or {}).keys()) or []
            for r in refs:
                if isinstance(r, str) and r not in ("*",) and r not in man["columns"] and r not in cols:
                    out["problems"].append(f"binding '{sid}': column '{r}' not in dataset '{b['dataset']}'")
        else:
            out["warnings"].append(f"dataset '{b['dataset']}' not extracted yet - column checks skipped")
        if sid in slots:
            k = kind_of(slots[sid].get("type"), b)
            if k == "kpi" and "x" in b:
                out["warnings"].append(f"slot '{sid}' is a KPI but binding has 'x'")
    for s in slots:
        if s not in (spec.get("bindings") or {}):
            out["warnings"].append(f"template slot '{s}' has no binding")
    print(json.dumps(out, indent=2))
    sys.exit(1 if out["problems"] else 0)


def cmd_setpw(a):
    """Ask for the HANA password without displaying it as the user types.

    Save it in the operating system's credential vault under the selected
    service name and HANA username.
    """
    import getpass
    try:
        import keyring
    except ImportError:
        sys.exit("pip install keyring  (then rerun)")
    pw = getpass.getpass(f"HANA password for {a.user}: ")
    keyring.set_password(a.service, a.user, pw)
    print(f"Stored in the OS credential vault (service '{a.service}'). Put HANA_USER={a.user} in .env and leave HANA_PASSWORD empty.")


def cmd_status(a):
    """Print the last report run from the project's log folder, if a run is recorded."""
    from hrs.spec import resolve
    spec = _spec(a.spec)
    p = os.path.join(resolve(spec, spec["outputs"]["log_dir"]), "last_run.json")
    print(open(p, encoding="utf-8").read() if os.path.exists(p) else "No runs yet.")


def main():
    """Read the command-line arguments and run the function for the selected command."""
    ap = argparse.ArgumentParser(prog="hrs", description=f"HANA Report Studio {__version__}")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("dir"); p.add_argument("--template", default="builtin:retail-executive-sales")
    p.add_argument("--demo", action="store_true"); p.add_argument("--rows", type=int, default=300000)
    p.add_argument("--force", action="store_true"); p.add_argument("--force-spec", action="store_true"); p.set_defaults(f=cmd_init)
    p = sp.add_parser("templates"); p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_templates)
    p = sp.add_parser("analyze-template"); p.add_argument("file"); p.set_defaults(f=cmd_analyze)
    p = sp.add_parser("instrument"); p.add_argument("file"); p.add_argument("slots"); p.add_argument("out")
    p.add_argument("--name"); p.add_argument("--keep-scripts", action="store_true"); p.set_defaults(f=cmd_instrument)
    p = sp.add_parser("validate-template"); p.add_argument("file"); p.set_defaults(f=cmd_validate_template)
    p = sp.add_parser("demo-data"); p.add_argument("file"); p.add_argument("--rows", type=int, default=300000); p.set_defaults(f=cmd_demo)
    p = sp.add_parser("test-connection"); p.add_argument("spec"); p.set_defaults(f=cmd_test)
    for name, steps in (("extract", ("extract",)), ("build", ("excel", "html")), ("render", ("html",)),
                        ("refresh", ("extract", "excel", "html"))):
        p = sp.add_parser(name); p.add_argument("spec"); p.add_argument("--only"); p.add_argument("--quiet", action="store_true")
        p.set_defaults(f=cmd_run(steps))
    p = sp.add_parser("render-excel"); p.add_argument("workbook"); p.add_argument("--template", required=True)
    p.add_argument("--out", required=True); p.add_argument("--title"); p.add_argument("--currency", default="INR")
    p.add_argument("--locale", default="en-IN"); p.set_defaults(f=cmd_render_excel)
    p = sp.add_parser("profile"); p.add_argument("target"); p.add_argument("--sheet"); p.add_argument("--dataset")
    p.add_argument("--json", action="store_true"); p.set_defaults(f=cmd_profile)
    p = sp.add_parser("validate"); p.add_argument("spec"); p.set_defaults(f=cmd_validate)
    p = sp.add_parser("set-password"); p.add_argument("user"); p.add_argument("--service", default="hana-report-studio"); p.set_defaults(f=cmd_setpw)
    p = sp.add_parser("status"); p.add_argument("spec"); p.set_defaults(f=cmd_status)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
