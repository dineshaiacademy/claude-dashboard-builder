---
name: hana-data-extract
description: Designs and runs large SAP HANA extracts for reports without passing data through the chat - discovers tables, calculation views and columns with HANA metadata tools, writes aggregated dataset SQL into report.yaml, tests the connection and streams results to disk in chunks. Use for "extract data from HANA", "pull sales/stock/finance data from SAP HANA", "which HANA tables do I need", "write the SQL for this report", "the extract is too big", or when report-studio reaches its data step. Also covers other SQL databases, Excel and CSV sources.
---

# HANA data extract

Engine: `<project>/engine/hrs_cli.py` (or `<this skill's base>/../report-studio/engine/hrs_cli.py` before a project exists).
Read `../report-studio/references/where-to-run.md` and `../report-studio/references/sap-hana-retail-sql.md` first.

## 1. Discover (metadata only)
Use the SAP HANA MCP tools (SAP_HANA_Analyst / hana-cli) to find the source objects:
`list_schemas` → `search_tables` / `search_columns` / `list_calculation_views` → `describe_view` / `describe_table`
→ `get_table_stats` (row counts) → `get_sample_data` (≤ 20 rows, to confirm codes, `YYYYMMDD` text dates, units,
currency). Prefer reporting calculation views (CAR, BW/4HANA, custom CVs) over raw ERP tables. Summarise what you
found for the user in one short table: object, grain, rows, key columns.

## 2. Choose the grain
Work out the smallest grain that satisfies every template slot (usually day × store × channel × category). Estimate
output rows = distinct combinations (use `get_column_stats` distinct counts). Targets: < 1 M rows per dataset for a
snappy Excel; line-item detail only when the user wants it in Excel (`excel_max_rows` and auto sheet-splitting
handle up to a few million; beyond that set `excel: {mode: skip}` for detail and keep aggregates in Excel).

## 3. Write the dataset SQL in report.yaml
- Alias output columns to the template's expected names (canonical retail columns) so bindings need no edits.
- Bound every query by date with tokens: `'{{months_ago:18}}'`, `'{{days_ago:365}}'`; ERP `DATS` text dates use
  `TO_DATS('{{...}}')` for filters and `TO_DATE(col,'YYYYMMDD')` for output.
- Put client / company code / sales org in `params:`; long SQL in `sql/<name>.sql` via `sql_file:`.
- Quote mixed-case HANA identifiers ("Table"), select named columns only, aggregate with GROUP BY.
- Run `explain_plan` (MCP) on heavy SQL; add filters before scheduling it daily.

## 4. Connect and extract
1. Credentials: hdbuserstore key (`source.userstore_key`) or `.env` (`HANA_HOST`, `HANA_PORT` - 443 for HANA Cloud,
   3NN15/3NN41 on-prem - `HANA_USER`) plus `set-password`. Never write passwords into files or repeat them.
2. `python3 engine/hrs_cli.py test-connection report.yaml` → shows user, schema, server time.
3. `python3 engine/hrs_cli.py extract report.yaml [--only name]` → `data/staged/<dataset>/part-*.parquet` +
   `_manifest.json` (rows, columns, dtypes, seconds). Long runs: background + poll `logs/refresh.log`.
4. `python3 engine/hrs_cli.py profile report.yaml --dataset <name>` → per-column type, nulls, distinct, min/max, top
   values. Use this - not raw rows - to check the data.
5. Reconcile: one aggregated `run_query` total in HANA vs the same total from the profile (`sum`). Report both.

## Other sources
`source.type: sqlalchemy` (url, any DB with a SQLAlchemy driver), `sqlite`, `csv` (`dataset.file` glob),
`excel` (`dataset.sheet`; continuation sheets `Name (2)` are read automatically). Same streaming behaviour.

## Troubleshooting
- `-10709 Connection failed`: host/port/VPN; HANA Cloud needs `encrypt: true` and port 443.
- `10 authentication failed`: credentials; `258 insufficient privilege`: grant SELECT on the view/schema.
- Network unreachable from device_bash: run on the user's PC (`refresh.cmd`), see where-to-run.md.
- Decimal/NVARCHAR dates: the engine converts Decimals to float; add `parse_dates` for text dates.
