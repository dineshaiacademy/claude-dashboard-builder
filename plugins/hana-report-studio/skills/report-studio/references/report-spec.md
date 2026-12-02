# report.yaml - complete reference

One `report.yaml` drives one report: what to extract, the Excel workbook, the dashboard template and how each
template slot is filled. Paths are relative to the yaml file.

```yaml
report:
  title: Executive Sales Overview        # shown in dashboard header, Excel cover, <title>
  subtitle: Last 18 months
  currency: INR                          # ISO code used by Excel + dashboard formatting
  locale: en-IN                          # number style (en-IN gives lakh/crore grouping; en-US, de-DE ...)
  template: builtin:retail-executive-sales   # or a path: templates/my_template.html

source:
  type: hana                 # hana | sqlalchemy | sqlite | excel | csv
  userstore_key: HRSKEY      # hana: hdbuserstore key (preferred) ...
  # ... or HANA_HOST / HANA_PORT / HANA_USER / HANA_PASSWORD from env or .env
  # env: {host: MY_HOST_VAR, port: ..., user: ..., password: ...}   # rename the env vars if needed
  # keyring_service: hana-report-studio   # password from Windows Credential Manager (hrs_cli.py set-password)
  schema: SALES_REPORTING    # optional SET SCHEMA
  encrypt: true              # HANA Cloud needs true (default)
  validate_certificate: false
  fetch_size: 50000          # rows per fetch; also the chunk size written to disk
  # sqlalchemy: url: "mssql+pyodbc://..."   (env vars allowed: ${DB_URL})
  # sqlite/excel: path: data/file.sqlite | output/workbook.xlsx
  # csv: dataset.file supports globs: data/in/*.csv

params:                      # custom {{tokens}} for SQL
  company_code: "1000"

datasets:
  - name: sales_daily        # identifier used by bindings (letters/digits/_)
    title: Sales Daily       # Excel sheet name (max 24 chars kept)
    description: shown on the Excel cover
    sql: |                   # or sql_file: sql/sales_daily.sql
      SELECT ... WHERE "BUDAT" >= '{{months_ago:18}}' AND "BUKRS" = '{{company_code}}'
    parse_dates: [SALES_DATE]          # cast text dates (needed for SQLite/CSV; harmless for HANA)
    max_rows: 5000000                  # optional safety cap on extraction
    excel: {sheet: Sales Daily, mode: detail}   # mode: detail (default) | skip (dashboard only)
    formats: {SALES_PER_SQFT: currency, SQFT: int}  # Excel column formats: currency|percent|int|num|date|txt
    # excel source: sheet: "Sales Lines"   csv source: file: data/in/*.csv

outputs:
  excel: output/Executive_Sales.xlsx
  html: output/Executive_Sales_Dashboard.html
  data_dir: data/staged      # streamed Parquet chunks (rebuilt every refresh)
  log_dir: logs              # refresh.log + last_run.json
  inline_libs: true          # embed Chart.js + Excel reader -> dashboard works offline / behind proxies
  auto_load_excel: true      # when served over http(s), dashboard fetches the workbook automatically
  excel_max_rows: 2000000    # per dataset; beyond it Excel keeps the first N rows (cover sheet notes it)
  keep_runs: 60              # rows kept in the 'Refresh Log' sheet

bindings:                    # slot_id (from the template manifest) -> how to compute it
  ...
```

## SQL tokens
`{{today}}` `{{yesterday}}` `{{days_ago:N}}` `{{months_ago:N}}` (first day of that month) `{{start_of_month}}`
`{{start_of_year}}` `{{env:VAR}}` and any key under `params`. All render as `YYYY-MM-DD` strings - wrap in quotes.

## Bindings

Every binding names a `dataset`. Optional on all: `where` (pandas expression, e.g. `"REGION == 'North'"`),
`title`, `subtitle`, `format` (`currency|number|percent|text|date`), `labels: {COL: "Nice name"}`.
Presentation keys passed to the dashboard: `title subtitle type format format2 height invert compact multicolor rank`.

### KPI
```yaml
kpi_sales:  {dataset: d, value: NET_SALES, agg: sum, date: SALES_DATE, grain: month, format: currency}
kpi_margin: {dataset: d, agg: ratio, numerator: MARGIN, denominator: NET_SALES, date: SALES_DATE, grain: month, format: percent}
kpi_stores: {dataset: d, value: STORE_ID, agg: nunique, format: number}
kpi_rows:   {dataset: d, value: "*", agg: count}
```
- `agg`: sum | avg | count | min | max | nunique | ratio (sum(numerator)/sum(denominator) - correct for %, AOV, ASP, DOS)
- With `date` + `grain` (day|week|month|quarter|year): value = latest period, delta vs prior period, sparkline of the
  last `spark_points` (12) periods. `mode: total` shows the grand total with the same sparkline.
- `complete_periods_only` (default **true** whenever a grain is set) drops a trailing partial period (e.g. month-to-date).
  Set `false` for snapshot data (weekly stock) or when the business wants MTD.
- Percent KPIs show the delta in percentage points; others as % change. `invert: true` = lower is better (stock-outs, discount).

### Chart (line, area, bar, hbar, stacked, hstacked, donut, pie, combo)
```yaml
trend:  {dataset: d, x: SALES_DATE, grain: month, y: [NET_SALES, MARGIN]}           # multi-series
split:  {dataset: d, x: REGION, series: FORMAT, y: NET_SALES}                         # stacked / grouped
top:    {dataset: d, x: BRAND, y: NET_SALES, top_n: 8, others: true}                  # + "Others" bucket
combo:  {dataset: d, x: CATEGORY, y: [NET_SALES, {MARGIN_PCT: "ratio:MARGIN/NET_SALES"}]}   # 2nd series on right axis
count:  {dataset: d, x: SPEND_BAND, y: "*", agg: count, sort: asc}
uniq:   {dataset: d, x: SALES_DATE, grain: month, y: CUSTOMER_ID, agg: nunique}
```
- `y`: column, list of columns, or `{OUT_NAME: "ratio:A/B" | "sum:COL" | "nunique:COL" | "count:*"}`
- `sort`: asc | desc | none (default: asc for dates, desc by first measure otherwise); `series_top_n: N` limits series.
- For combo set `format2` (e.g. `percent`) in the binding or template manifest for the right axis.

### Table
```yaml
top_stores:                      # aggregated
  dataset: d
  group_by: [STORE_NAME, REGION]
  agg: {NET_SALES: sum, ORDERS: sum, MARGIN_PCT: "ratio:MARGIN/NET_SALES", STORES: "nunique:STORE_ID"}
  sort_by: NET_SALES
  ascending: false
  top_n: 25
  labels: {STORE_NAME: Store}
  formats: {MARGIN_PCT: percent, ORDERS: number}
critical:                        # raw rows (streamed top-N, never loads the whole dataset)
  dataset: d
  columns: [STORE_NAME, SKU, DAYS_OF_SUPPLY]
  sort_by: DAYS_OF_SUPPLY
  ascending: true
  top_n: 30
```
The first currency column gets in-cell data bars. Users can sort any column in the dashboard.

## Validation
`hrs_cli.py validate report.yaml` checks datasets, template slots, and every referenced column (after one extract).
Fix all `problems`; `warnings` (e.g. an unbound slot) are allowed - the slot shows "No data bound".
