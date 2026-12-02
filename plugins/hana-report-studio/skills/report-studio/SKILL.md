---
name: report-studio
description: End-to-end builder for data reports - extracts SAP HANA (or any SQL DB, Excel, CSV) data to disk in streamed chunks, builds an Excel workbook, and creates an HTML dashboard from a built-in retail template or the user's own OneDrive/SharePoint template, with an optional daily refresh. Use for "build a HANA dashboard", "create a sales report from HANA", "make an Excel + dashboard from this data", "retail dashboard", "turn this template into a live dashboard", "report project", or any multi-step HANA reporting request. Orchestrates the hana-data-extract, dashboard-templates, custom-template-import, excel-report-builder, dashboard-builder, excel-data-loader and daily-refresh skills.
---

# HANA Report Studio - orchestrator

Turn a reporting request into a self-contained **report project**: `report.yaml` (what to extract and how to show it),
a vendored engine, an Excel workbook and an HTML dashboard that reads that workbook, refreshable every day without Claude.

The engine lives in this skill's base directory: `<base>/engine/hrs_cli.py` (Python 3.9+, pandas, pyarrow, openpyxl,
xlsxwriter, pyyaml, hdbcli). Once a project exists, always use the project's own copy: `<project>/engine/hrs_cli.py`.

## Non-negotiables
- **Data never flows through the chat.** Extract with the engine (streams `fetch_size` rows at a time to Parquet on
  disk). Use HANA MCP tools only for metadata, ≤20-row samples and single aggregated control totals.
  Inspect data with `hrs_cli.py profile`, not by printing rows.
- **Aggregate in HANA first** (day × store × category, not line items) unless the user needs line detail in Excel.
- **No credentials in files or chat.** hdbuserstore key or `.env` + OS credential vault (`references/where-to-run.md`).
- Outputs go to the user's connected folder; tell them where in plain words.

## Workflow
1. **Scope** (ask only what is unclear, one AskUserQuestion round): business question/audience, template
   (built-in retail template vs their own from OneDrive/SharePoint), data source (HANA schema/calc views, or an Excel),
   history window, refresh time. If they just want to see it work, use the demo database.
2. **Create the project** in their folder (see "Where to run" below):
   `python3 <engine>/hrs_cli.py init "<folder>/<Project_Name>" --template builtin:<id> [--demo]`
   This copies the engine, `setup.cmd`, `refresh.cmd`, `schedule_daily.ps1`, `.env.example` and the template's example
   `report.yaml` (bindings already written for the canonical retail columns).
3. **Template** - built-in: load the `dashboard-templates` skill to pick one. Custom: load `custom-template-import`.
4. **Data** - load `hana-data-extract`: discover tables/views via MCP metadata, write dataset SQL that outputs the
   template's expected columns (`references/sap-hana-retail-sql.md`), `test-connection`, then `extract`.
5. **Bind** - edit `bindings` so every template slot is fed (`references/report-spec.md`). Run `validate` until
   `problems` is empty.
6. **Build** - `refresh` (or `build` if already extracted). Load `excel-report-builder` / `dashboard-builder` for options.
7. **Check** - read `logs/last_run.json`; reconcile one KPI against a HANA control total (aggregated `run_query`);
   screenshot the dashboard if a browser/Playwright is available and fix anything that renders "No data".
8. **Schedule** - load `daily-refresh`.
9. **Deliver** - say where the workbook and dashboard are, what each shows, how "Load Excel" works, and the one command
   the user must run themselves (setup / schedule) if any. Send the HTML with SendUserFile when it was built in the
   cloud workspace.

## Where to run
Follow `references/where-to-run.md`. Short version: production and daily refresh run on the user's Windows PC
(`setup.cmd` once, then `refresh.cmd` / Task Scheduler). In-session, try `device_bash` in the mounted project folder;
if HANA is unreachable from there, have the user run `refresh.cmd` and continue from the log. Prototype in the cloud
workspace with the demo DB or an attached Excel, then copy the project to their folder.

## Command reference (`hrs_cli.py`)
`init <dir> --template builtin:<id> [--demo] [--rows N]` · `templates [--json]` · `analyze-template <html>` ·
`instrument <html> <slots.json> <out.html>` · `validate-template <html>` · `demo-data <file.sqlite>` ·
`test-connection <yaml>` · `extract <yaml> [--only a,b]` · `build <yaml>` · `render <yaml>` · `refresh <yaml> [--quiet]` ·
`render-excel <xlsx> --template <t> --out <html>` · `profile <xlsx|csv|yaml> [--sheet S] [--dataset D] [--json]` ·
`validate <yaml>` · `set-password <user>` · `status <yaml>`.
Exit codes: 0 OK, 2 finished with binding warnings, 1 failed (see `logs/refresh.log`).

## Project layout
```
<Project>/report.yaml   engine/   output/<name>.xlsx + <name>_Dashboard.html   data/staged/   logs/   templates/   sql/
          setup.cmd  refresh.cmd  refresh.sh  schedule_daily.ps1  .env.example  requirements.txt  README.txt
```

## Workbook ↔ dashboard contract
The workbook has `Report Info` (cover), `Dashboard Data` (every slot's numbers in long format), one sheet per dataset
(auto-split past 1,048,575 rows) and `Refresh Log`. The dashboard embeds a snapshot of `Dashboard Data` and can reload
it: the **Load Excel** button (any newer workbook), or automatically when both files are served over http(s).
Never rename `Dashboard Data`.

## References
- `references/report-spec.md` - every report.yaml option and binding shape
- `references/template-contract.md` - how any HTML becomes a bindable template
- `references/sap-hana-retail-sql.md` - canonical retail columns, S/4HANA mappings, calc views, KPI formulas
- `references/where-to-run.md` - environments, HANA MCP usage rules, credentials
