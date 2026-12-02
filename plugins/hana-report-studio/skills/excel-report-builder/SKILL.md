---
name: excel-report-builder
description: Builds or rebuilds the report's Excel workbook from extracted data - cover sheet, 'Dashboard Data' sheet the HTML dashboard reads, formatted data sheets that auto-split beyond Excel's row limit, and a refresh history log - streaming millions of rows with constant memory. Use for "create the Excel file", "rebuild the workbook", "add a sheet/dataset to the Excel", "Excel row limit", "format the Excel report", or after an extract in report-studio.
---

# Excel report builder

Engine: `<project>/engine/hrs_cli.py`. Requires an extract (`data/staged/<dataset>/_manifest.json`).

## Build
- Workbook + dashboard from staged data (no new extract): `python3 engine/hrs_cli.py build report.yaml`
- Full refresh (extract → Excel → HTML): `python3 engine/hrs_cli.py refresh report.yaml`
Output path: `outputs.excel` in report.yaml (default `output/report.xlsx`).

## What the workbook contains
| Sheet | Content |
|---|---|
| Report Info | title, refreshed-at, source, dashboard file, per-dataset rows/columns/notes, binding warnings |
| Dashboard Data | long table `Slot, Kind, Part, Row, Label, Series, Value` - every KPI, chart point and table cell the dashboard shows. The dashboard's **Load Excel** reads this sheet. Never rename it. |
| one sheet per dataset | header styling, frozen header, autofilter, number formats (currency/percent/int/date guessed from names, overridable per dataset with `formats:`). Splits into `Name (2)`, `Name (3)` past 1,048,575 rows. |
| Refresh Log | last `keep_runs` refreshes (status, seconds, rows, message), carried forward from the previous file |

## Large data behaviour
- Written with xlsxwriter constant-memory mode from Parquet chunks: flat memory (~200-300 MB at 500k+ rows),
  roughly 15-20k rows/second.
- `outputs.excel_max_rows` (default 2,000,000) caps rows per dataset; the cover notes truncation and staged files keep
  everything. Use `excel: {mode: skip}` on a dataset to keep it dashboard-only.
- The file is written to a temp name and swapped in atomically. If the old workbook is open in Excel (Windows lock),
  a dated copy `<name> (refreshed YYYYMMDD-HHMM).xlsx` is written instead and the log says so - tell the user to
  close Excel before the scheduled time.

## Changing the workbook
Edit report.yaml (dataset `title` = sheet name, `formats`, `excel.mode`, `outputs.excel`) and rebuild. Do not
hand-edit generated sheets - the next refresh overwrites them. For a one-off custom deliverable (pivot, extra
analysis) load the `xlsx` skill and work on a copy of the workbook.
