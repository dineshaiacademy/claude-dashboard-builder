---
name: dashboard-builder
description: Binds report data to an HTML dashboard template and renders a self-contained, offline-capable dashboard (Chart.js and Excel reader embedded) that refers to the report's Excel workbook and can reload it. Use for "create the dashboard", "render the HTML", "bind this KPI/chart", "change what this chart shows", "dashboard shows No data", "re-render the dashboard from the Excel", or after the workbook is built in report-studio.
---

# Dashboard builder

Engine: `<project>/engine/hrs_cli.py`. Spec reference: `../report-studio/references/report-spec.md`.
Template contract: `../report-studio/references/template-contract.md`.

## Steps
1. List the template's slots: built-in → `hrs_cli.py templates --json`; custom → its `hrs-manifest`.
2. Write one binding per slot in `report.yaml` (`kpi`, chart or `table` shape). Prefer `agg: ratio` for every rate
   (margin %, AOV, ASP, days of supply, stock-out rate) - never average pre-computed percentages.
3. `python3 engine/hrs_cli.py validate report.yaml` → fix every `problem`.
4. `python3 engine/hrs_cli.py render report.yaml` (HTML only) or `build` (Excel + HTML).
5. Look at it: screenshot with Playwright/Chrome if available (open `file://...`, wait ~1.5 s, full-page). Fix
   empty slots ("No data bound" = missing binding; "Binding error: ..." = see `logs/refresh.log`), unreadable labels
   (use `labels:`/`top_n`), wrong formats (`format:`), partial last period (`complete_periods_only`).
6. Deliver: tell the user the file path; send it with SendUserFile when built in the cloud workspace.

## Dashboard behaviour (explain briefly to the user)
- Opens anywhere, offline: all libraries and the data snapshot are inside the single HTML file.
- **Load Excel** button: pick the latest workbook → numbers, KPIs, charts and tables update from its
  `Dashboard Data` sheet. **Print / PDF** prints a clean report.
- Served over http(s) next to the workbook (intranet, Teams/SharePoint-hosted site, local web server) it loads the
  workbook automatically on open (`outputs.auto_load_excel`). Note: SharePoint document libraries usually download
  .html files rather than display them - for in-browser viewing use a site that serves HTML, or open the file locally.
- Table columns are sortable; the first currency column shows in-cell bars; KPIs show delta vs prior period and a
  sparkline.

## Re-render from an existing workbook (no data source needed)
`python3 engine/hrs_cli.py render-excel output/X.xlsx --template builtin:<id>|templates/x.html --out output/X.html`
Works with any workbook produced by this engine (it reads `Dashboard Data`). Slot ids must match between templates.

## Presentation options per binding / manifest slot
`title subtitle format(currency|number|percent) format2(combo right axis) height invert(lower is better)
compact(false = full numbers) multicolor(bar per category colour) rank(false hides # column)`.
Palette and fonts come from the template's CSS variables `--hrs-c1..10`, `--hrs-font`.
