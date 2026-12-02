---
name: excel-dashboard
description: Build a native Excel dashboard with KPI cells, line or bar charts, and filterable data sheets from a connected database. Use for dashboards that open directly in Excel, including delivery to local folders, OneDrive or SharePoint and recurring refresh.
argument-hint: "[business question, period, and destination]"
---

# Build a dashboard in Excel

Use the arguments or the current request to identify the business question, database connection, period, metrics, comparisons, workbook name, and destination. Ask only for missing decisions that affect the result. If the user wants a data-only workbook, use `build-report` or `extract-data`.

1. Inspect the connected database with `list_connections`, `list_tables` or `search_columns`, and `describe_table`. Test read-only SQL with `run_query`. Use clear aliases. Group and order chart data in SQL. Use a separate one-row dataset for headline KPIs, and keep row-level detail in its own data sheet only if asked.
2. Create one `table` section per dataset with a unique `key`, a short `title` for the sheet, confirmed `columns`, and SQL. Set `outputs` to `["xlsx"]` and `project.excel_dashboard` to a plan containing `kpis`, `charts`, or both. Each KPI references `title`, `dataset`, and `column` and can set `format` to `integer`, `number`, `percent` (a fractional source value), or `currency` with a three-letter `currency` code. Each chart references its `title`, `type` (`line`, `column`, or `bar`), `dataset`, `category`, and one to four `values` columns. Use ordered categories and numeric series, with at most 120 rows per chart. See [the Excel dashboard guide](../../docs/excel-dashboard.md) for a runnable example.
3. Run `preview_dashboard_spec`, then `build_dashboard` with `save=false, publish=false` for a local draft. Check the workbook has a `Dashboard` tab, the requested visuals, and the expected backing data. Compare each KPI to its query result. Preserve blanks where the query returned no value. Report which checks actually ran.
4. Save the approved spec with `save_report`. For a local or synced folder, set `project.delivery` to `folder` and `publish_to` to the exact absolute target folder. For configured SharePoint Graph delivery, use `graph` and the exact approved project folder URL. Run `refresh_report(name, publish=true)` and verify the receipt. When using a connected app, set `delivery` to `connector` and send the actual `.xlsx` in Claude. Confirm the app can write to that folder and verify its returned receipt. If the user only wants a local draft, use `local` and give the generated file path.
5. Return the workbook path or delivery link, period, KPI and chart summary, saved report name (if saved), and any action still pending. Use `refresh-data` when asked to schedule or verify an unattended rebuild. Scheduled refresh rewrites the published workbook at the same filename.
