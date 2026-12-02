---
name: build-report
description: Create a business report from a database as Excel, CSV, JSON or a printable HTML report (tabular reports, extracts, MIS reports, ageing, reconciliations, multi-sheet workbooks) with Report & Dashboard Studio. Use when the user wants a report, extract, export, Excel file or printable summary rather than a visual dashboard.
---

# Build a report

## Pick the shape

| The user wants | Do this |
|---|---|
| One result set as a file (extract, list, export) | `export_query(sql, name, format)` with `xlsx`, `csv`, `json` or `html` (up to 50,000 rows) |
| Several result sets in one Excel workbook (one sheet each) | `build_dashboard` with `"outputs": ["xlsx"]`, one `table` section per sheet |
| A printable document: headings, commentary, tables, a few charts | `build_dashboard` with `"layout": "report"`, `"theme": "minimal"` or `finance`, `"outputs": ["html", "xlsx"]` |
| The same report every day / week | build it with a saved spec (`save=true`), then the publish-and-schedule skill |

## Steps

1. Explore before writing SQL: `list_tables`, `search_columns`, `describe_table`, `get_sample_data`.
2. Test every query with `run_query` (it returns 200 rows; the file gets up to 50,000).
3. Name columns for the reader in SQL (`AS "Customer name"`), order the rows, round money to 2 decimals.
4. For a printable report, start with a `text` section that states the purpose, period and source, and finish with
   notes on exclusions.
5. Build, then tell the user the file path, row counts and anything truncated.

## Common report recipes

- **Sales MIS**: KPI tiles (revenue, orders, AOV) + table by region × month + top products.
- **AR ageing**: buckets with `CASE WHEN days_overdue <= 30 THEN '0-30' ...` and `SUM(open_amount)` per customer.
- **Budget vs actual**: join budget and actual by cost centre/month; columns budget, actual, variance, variance %.
- **Inventory**: stock on hand, days of cover, items below reorder level.
- **Data quality**: counts of NULLs / duplicates per key column.

A query that writes, locks or creates objects is rejected — reports are read-only.
