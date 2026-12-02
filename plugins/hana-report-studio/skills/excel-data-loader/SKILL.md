---
name: excel-data-loader
description: Loads an existing Excel workbook - one created by HANA Report Studio or any other - without pasting it into the chat, profiles it, answers questions from it, re-renders its dashboard with another template, or uses it as the data source for a new Excel + HTML report. Use for "load the Excel", "use this workbook", "analyze the report Excel", "build a dashboard from this spreadsheet", "what's in this xlsx", "reuse yesterday's report file", or when a step needs data that already lives in Excel.
---

# Excel data loader

Engine: `<project>/engine/hrs_cli.py` (or `<this skill's base>/../report-studio/engine/hrs_cli.py`).
Large workbooks are read in streaming read-only mode (≈10k rows/s); never print whole sheets.

## Locate the workbook
Attached file → its upload path. On the user's computer → connected folder via `device_list_dir` / `device_bash`
(a OneDrive/SharePoint-synced folder works the same). A cloud file in a connected Microsoft 365 app → download it with
that connector first.

## Pick the job
1. **Understand it** - `python3 engine/hrs_cli.py profile <file.xlsx>` (all sheets) or `--sheet "<name>"`:
   rows, columns, types, null %, distinct counts, min/max, top values. `--json` for machine use. Summarise for the user.
2. **Answer a question** - write a short pandas script that streams the sheet with the engine's reader and prints only
   the aggregated answer:
   ```python
   import sys; sys.path.insert(0, "engine")
   from hrs.sources import excel_chunks
   import pandas as pd
   parts = [c.groupby("REGION")["NET_SALES"].sum() for c in excel_chunks("output/X.xlsx", "Sales Daily")]
   print(pd.concat(parts).groupby(level=0).sum().sort_values(ascending=False))
   ```
3. **Re-render its dashboard** (workbook made by this engine; has `Dashboard Data`):
   `python3 engine/hrs_cli.py render-excel <file.xlsx> --template builtin:<id>|templates/x.html --out output/<name>.html`
4. **New report from the workbook** - create a project (`init`), then in report.yaml:
   ```yaml
   source: {type: excel, path: ../Other_Project/output/Executive_Sales.xlsx}
   datasets:
     - {name: sales, sheet: Sales Daily, parse_dates: [SALES_DATE]}   # 'Sales Daily (2)'... read automatically
   ```
   then bindings → `validate` → `refresh`. This chains reports: e.g. a regional dashboard built daily from the
   master workbook, with no extra HANA load. Schedule it after the master refresh (`daily-refresh`).
5. **Edit the workbook itself** (formulas, pivots, formatting for a one-off) → load the `xlsx` skill and work on a copy;
   generated sheets are overwritten by the next refresh.

## Notes
- Header row = first non-empty row of the sheet; columns keep their header names (use them in bindings).
- Excel dates come back as datetimes; text dates need `parse_dates`.
- Formula cells are read as their last saved values (open/save in Excel once if a workbook was built by a tool that
  doesn't store cached values).
