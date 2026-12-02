# HANA Report Studio

Build SAP HANA reports the way a BI team would - an Excel workbook plus a polished HTML dashboard that reads it -
and keep them fresh every day, without any data passing through the chat.

## Skills
| Skill | What it does |
|---|---|
| **report-studio** | Orchestrator: scope → project → template → data → bindings → Excel + dashboard → schedule. Contains the engine. |
| **hana-data-extract** | Finds HANA tables/calculation views with metadata tools, writes aggregated SQL, streams extracts to disk in chunks. Also SQLAlchemy DBs, Excel, CSV. |
| **dashboard-templates** | 6 retail templates (executive sales, store performance, category mix, inventory health, customer & loyalty, promotions) + a generic template for any data. Each ships with working bindings and a demo database. |
| **custom-template-import** | Brings a company template from OneDrive/SharePoint/local, detects charts, KPI cards and tables, and makes it data-bound while keeping its design. |
| **excel-report-builder** | Cover sheet, Dashboard Data sheet, formatted data sheets with automatic split past Excel's row limit, refresh history. Constant memory. |
| **dashboard-builder** | Binds data to slots, renders a single offline HTML file with Load Excel, Print/PDF, sortable tables, KPI deltas and sparklines. |
| **excel-data-loader** | Reuses any workbook: profile it, answer questions, re-render its dashboard, or use it as the source of a new report. |
| **daily-refresh** | Windows Task Scheduler (or cron) job with retries and logs, plus optional Claude check-ins on failures. |

## Requirements
- Python 3.9+ on the machine that runs refreshes. `setup.cmd` installs: hdbcli, pandas, pyarrow, openpyxl, xlsxwriter, pyyaml, keyring.
- Network access from that machine to SAP HANA (on-prem SQL port or HANA Cloud 443).
- Optional: SAP HANA MCP server (metadata discovery), Microsoft 365/SharePoint connector (templates from SharePoint).

## Try it
Ask Claude: *"Show me the retail dashboard templates with demo data"* or *"Build a daily store performance
dashboard from our HANA calculation views and an Excel file my managers can open"*.

To try the reporting engine directly from the repository root, with the Python dependencies installed:

```powershell
$engine = 'plugins/hana-report-studio/skills/report-studio/engine/hrs_cli.py'
$project = Join-Path $env:TEMP 'HRS-Executive-Sales-Demo'
python $engine init $project --template builtin:retail-executive-sales --demo
python "$project/engine/hrs_cli.py" refresh "$project/report.yaml"
```

Open the workbook and dashboard in the project's `output` folder. The demo uses a generated SQLite database.

To use the [custom template example](examples/custom-template/) with that project:

```powershell
$example = 'plugins/hana-report-studio/examples/custom-template'
Copy-Item "$example/report.yaml" "$project/report.yaml"
python $engine instrument "$example/MyCompany_Sales_Template.html" "$example/slots.json" "$project/templates/regional_sales_pack.html"
python "$project/engine/hrs_cli.py" refresh "$project/report.yaml"
```

Use a disposable demo project for this example. The copy step replaces its report spec.

## Scale
Tested with 500k-line source tables: 580k extracted rows → 4-sheet workbook + dashboard in ~40 s, ~220 MB peak memory.
Extraction and Excel writing stream in chunks, so row counts are bounded by disk and Excel's per-sheet limit
(handled by automatic sheet splitting), not by memory or chat size.

## Security
Credentials live in hdbuserstore or the OS credential vault, never in report.yaml. Use a read-only reporting user.
Generated dashboards contain aggregated numbers only (plus top-N table rows you bind).

Third-party libraries embedded in dashboards: Chart.js (MIT), SheetJS Community Edition (Apache-2.0) - licenses in
`skills/report-studio/engine/runtime/vendor/`.
