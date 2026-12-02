# Linked dashboards and refreshable data extracts

The project mode in `build_dashboard` saves one SQL recipe for the dashboard, its data and its exports. Use it with any configured Report & Dashboard Studio database connection. The original template can come from an attachment, a local or synced folder, or a connector that can download the actual file.

## Project layout

```text
<working-folder>/
  templates/retail-ready.html      # adapted copy of the source template
  reports/retail-sales.json       # saved spec, kept on the refresh host
  output/retail-sales/
    index.html                    # dashboard with a data-source selector
    data/
      dashboard.json              # default browser feed unless the spec selects a different format
      report.xlsx                 # optional workbook with one sheet per dataset
      regional-sales.csv          # optional CSV, one per dataset
```

The dashboard reads the selected format directly. It includes JSON and exposes Excel or CSV when those formats are in `outputs`. Use `project.data_source` to set the default (`json`, `xlsx`, or `csv`). Viewers can switch formats in the page. The Excel and CSV parser runs in the browser and is embedded when needed, so it works without a CDN.

| Format | Hosted path | Expected structure |
| --- | --- | --- |
| JSON | `data/dashboard.json` | Version 1 payload with the dataset keys and columns used by the template |
| Excel (`.xlsx`) | `data/report.xlsx` | One sheet per dataset, with the first row containing column names. Match the generated workbook's sheet names for several datasets. A one-dataset report can read a single-sheet workbook with any sheet name |
| CSV | `data/<dataset-key>.csv` | UTF-8, comma-delimited with headers. Select the full set when a dashboard has several datasets |

When served over HTTP(S), the page checks the selected source every minute. The page shows which source loaded and the data time when available. If a file is missing or a required column is absent, it reports the problem and keeps the last successful view. When opening `index.html` from disk, select the format and choose the file or CSV set in the picker. Select it again after a refresh. A SharePoint library can store the files. Use an approved web host that serves the project directory for automatic updates in the browser.

## Prepare a template and spec

Inspect the supplied template before previewing it. Identify its real data bindings, keep the design in a self-contained copy, and replace its loader with a function named `window.renderDashboard(payload)`. Insert `{{DATA_LOADER}}` once, after the function and before `</body>`. Add an optional `<div data-rds-source></div>` where the source controls should appear. Every format uses the same payload. Dataset entries are keyed by the spec's `key`, with `columns`, `rows` (arrays in column order), `row_count`, and `truncated`. The payload also provides `version: 1`, `source_format`, and `generated_at` in UTC when available. Render database strings as text. See [the sample template](../examples/linked-template.html).

For example, copy the sample into the working folder's `templates/retail-ready.html`, then call `build_dashboard` with this spec on the sample SQLite database or adapt the query to your own tables. The query below verifies the wiring with a single row.

```json
{
  "name": "retail-sales",
  "title": "Retail sales",
  "connection": "default",
  "project": {"template": "retail-ready.html", "delivery": "local", "data_source": "xlsx"},
  "outputs": ["json", "xlsx", "csv"],
  "sections": [
    {"type": "table", "key": "regional-sales", "title": "Sales by region",
     "columns": ["region", "revenue"], "column_types": {"revenue": "number"},
     "sql": "SELECT 'South' AS region, 1250 AS revenue"}
  ]
}
```

Use quoted aliases where your database changes alias case. The browser matches declared headers by name, so columns can be reordered in a workbook or CSV. For CSV, declare numeric and boolean fields in `column_types`. Other fields stay as text so customer codes keep leading zeros. For Excel, use the worksheet's stored cell values, including saved formula results where available. The browser accepts files up to 50 MB each and does not recalculate spreadsheet formulas.

Omit `project.template` for an extract-only job. For a one-off HTML report, use `export_query` or the existing `build-report` skill. CSV text beginning with spreadsheet formula characters is prefixed with an apostrophe to keep it literal when opened in a spreadsheet. Use JSON for exact raw text. Refresh an existing linked report with the updated plugin to rebuild its page. Add `xlsx` or `csv` to its saved outputs to enable those sources.

Each dataset has a 50,000-row cap. Aggregating or filtering in SQL keeps the dashboard responsive and avoids truncation. A query failure, truncation, or column mismatch stops the run before it replaces the current dashboard data. Keep the same keys and aliases across runs. Review a changed output spec before rerunning it. Files from formats removed from a later spec remain at the destination until you remove them.

## Choose delivery and configure refresh

| Mode | Set up | When the files arrive |
| --- | --- | --- |
| `local` | Keep the generated project in the Studio working folder | On each run |
| `folder` | Set `publish_to` to the absolute project root, for example `C:\Users\anu\OneDrive - Contoso\SAP-HANA\dashboard_html` | On each run. A signed-in sync client delivers cloud copies |
| `graph` | Configure the approved Microsoft 365 app and set `publish_to` to the exact SharePoint project folder. Create it and its `data/` subfolder first | On each run with write access |
| `connector` | In Claude, use a connected app that supports actual file transfers and has access to the destination | After the connector confirms each file transfer in the session |

Use the existing [publishing setup guide](microsoft365-setup.md) for synced folders, Graph, and connector handoff. Connector delivery can work with other app destinations if their tools support the files and folder structure. Transfer `index.html` to the chosen root and its data files into `data/`. Never use a generated local path as evidence of upload. With Graph, the files upload in order with the JSON and HTML last. If delivery fails mid-run, rerun the project and verify the destination. Cloud sync can also deliver its files at different times.

Build a draft through `build_dashboard(save=false, publish=false)` and test locally. After approving the delivery route and destination, save the spec with `save_report`. To send through a folder or Graph, use `refresh_report(name, publish=true)`. For daily execution, prepare the host's settings, run the test command from `get_refresh_schedule` (which also delivers to the saved folder or Graph destination), then register the returned Windows Task Scheduler or cron command. Verify the first run in `show_refresh_log` and compare the dashboard timestamp with the active source file. A database refresh rewrites generated files, including any edits made to those copies. The job uses the scheduler host's local timezone and can run with Claude closed. It needs a reachable database and destination. Connected-app uploads need an active Claude session. Store passwords and app secrets with the scheduled account, never in the spec or page.
