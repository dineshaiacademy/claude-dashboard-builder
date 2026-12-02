---
name: build-dashboard
description: Build an HTML dashboard (KPI tiles, charts, tables) from SAP HANA, PostgreSQL, SQL Server, MySQL, Oracle or SQLite data with Report & Dashboard Studio. Use when the user asks for a dashboard, KPI page, scorecard, management or executive view, or a chart page from their database.
---

# Build a dashboard

Uses the `report-dashboard-studio` MCP tools. Every query is read-only.

## 1. Understand the ask (one short question at most)

Find out, or assume and state: the business question, the audience (executive, sales, finance, operations, HR),
the time window, and which connection. Pick the theme from the audience: `executive`, `sales`, `finance`,
`operations`, `hr`, `minimal` (print), `dark` (TV wallboard). Run `list_templates` if the user has custom templates.

## 2. Find the data — never guess column names

1. `list_connections` → pick the connection (`default` unless the user named another).
2. `list_tables` / `search_columns` (e.g. `revenue`, `amount`, `order_date`) → `describe_table` on the candidates.
3. `get_sample_data` on the fact table to see real values (status codes, date formats, currencies).

## 3. Write and test each section's SQL with `run_query`

- **kpi**: one row, first column is the value. Add `compare_sql` for the previous period to show ▲/▼ change;
  `lower_is_better: true` for costs, churn, cancellations. Use `format` `currency` + `prefix` (₹, $, €), `percent`
  (a 0–1 ratio is multiplied by 100), or `number`; `compact: true` shows 1.2M.
- **chart**: first column = labels / x axis, every further numeric column = one series. Types: `bar`, `line`,
  `area`, `pie`, `doughnut` (≤ 8 slices), `horizontal_bar` (long labels, rankings), `stacked_bar` (part-to-whole over
  categories), `scatter` (x, y), `radar`. Time series: line/area, sorted by date.
- **table**: detail or top-N lists; set `max_rows`.
- **text**: notes, definitions, data caveats.
- Aggregate in SQL. Use the database's own date functions (HANA `ADD_DAYS`, Postgres `date_trunc`, SQL Server
  `DATEADD`, MySQL `DATE_SUB`, Oracle `TRUNC`). Prefer `LIMIT`/`TOP`/`FETCH FIRST` for top-N.

Layout: 4 KPI tiles in the first row (`quarter`), then charts (`half`, `third`, `two_thirds`), then tables (`full`).

## 4. Preview, build, save

1. `preview_dashboard_spec(spec)` — fix every section that errors or returns empty data.
2. `build_dashboard(spec, save=true)` — writes `<name>.html` (+ `xlsx`/`csv` if in `outputs`) and saves the spec so it
   can be refreshed.
3. Tell the user where the file is, the key numbers you saw, and offer to publish and schedule it
   (skill: publish-and-schedule).

## Spec skeleton

```json
{"title": "Daily Sales Dashboard", "subtitle": "Last 30 days", "theme": "sales", "layout": "dashboard",
 "connection": "default", "outputs": ["html", "xlsx"],
 "sections": [
  {"type": "kpi", "title": "Revenue", "sql": "SELECT SUM(amount) FROM orders WHERE ...", "format": "currency",
   "prefix": "₹", "compact": true, "compare_sql": "SELECT SUM(amount) FROM orders WHERE <previous period>"},
  {"type": "chart", "chart": "line", "title": "Revenue by day", "width": "two_thirds", "sql": "SELECT day, revenue ..."},
  {"type": "chart", "chart": "doughnut", "title": "By category", "width": "third", "sql": "SELECT category, revenue ..."},
  {"type": "table", "title": "Top 10 customers", "max_rows": 10, "sql": "SELECT ..."}
 ]}
```

Report only numbers the tools returned. Never invent data to fill a section.
