# Naya prompt library

Open `/dashboard-builder:naya` for the skill menu. Open `/dashboard-builder:prompt-library` to browse these examples in Claude. Type `/dashboard-builder:` in Claude Code to see the installed commands together. You can paste a prompt as written or run its specific command and add the request after it.

## Copy-ready examples

| Skill | When to use it | Example prompt |
| --- | --- | --- |
| `/dashboard-builder:naya` | Orient yourself or choose a workflow | Naya, what can you do? Show the skill menu and tell me where to start for an Excel dashboard. |
| `/dashboard-builder:prompt-library` | Browse example prompts without running them | Naya, show me example prompts for Excel dashboards, OneDrive delivery, and daily refresh. |
| `/dashboard-builder:connect-database` | Check an existing connection and discover tables or views | Naya, test my existing SAP HANA connection. Find the sales and order views in the reporting schema. |
| `/dashboard-builder:extract-data` | Export and deliver the result of a read-only query | Naya, export last month's posted invoices with invoice date, customer, region and net amount. Create Excel and CSV files, and save them to my local Finance Reports folder. |
| `/dashboard-builder:build-report` | Create a workbook of report tables or a printable report | Naya, build a monthly finance workbook with separate sheets for receivables ageing, overdue invoices and the reconciliation totals. Keep it local. |
| `/dashboard-builder:excel-dashboard` | Put the report, KPI cells, and native charts inside Excel | Naya, build `retail-sales.xlsx` from my connected SAP HANA database for the last 30 days. Add revenue in INR, order count, a weekly trend and revenue by region on the Dashboard tab. Put the query results on filterable sheets. Show me the workbook, then save it to my synced OneDrive Sales Reports folder. |
| `/dashboard-builder:build-dashboard` | Generate an HTML dashboard using a built-in layout | Naya, build an HTML operations dashboard from my PostgreSQL reporting connection. Show open incidents, average resolution time and a weekly trend. Save it locally. |
| `/dashboard-builder:link-template` | Adapt your HTML layout to live JSON, Excel, and CSV files | Naya, use the retail HTML template in my OneDrive `SAP-HANA/dashboard_html/templates` folder. Discover the datasets it needs from HANA. Build `index.html` and put JSON, Excel and CSV in `data/`. Make Excel the default dashboard source. |
| `/dashboard-builder:publish-and-schedule` | Deliver an existing standalone file or report | Naya, publish my existing sales workbook to the approved Finance Reports folder in SharePoint. Show me the exact destination and verify the upload. |
| `/dashboard-builder:refresh-data` | Rerun an existing report or set up its schedule | Naya, refresh `retail-sales` locally first. Show the row counts and then prepare a daily 7 AM India time refresh for my synced OneDrive folder. |
| `/dashboard-builder:automate-report` | Build, deliver, and refresh a recurring report | Naya, build a native Excel inventory dashboard from SQL Server with stock value, items below reorder level and a weekly trend. Deliver it to the approved SharePoint project folder. Test one refresh and prepare a daily 7 AM schedule in the host's timezone. |

## Make the request specific

- Give the database connection name, schema or view if known, date range, and business definitions. For example, say whether revenue excludes returns and which date controls the reporting period.
- Name the output and destination exactly. For OneDrive, say whether you mean the synced folder or the connected Microsoft 365 app. For SharePoint, include the site, document library and folder. The app can deliver files when its connector supports file transfers. For a scheduled upload, use an accessible synced folder or approved Graph delivery.
- Ask to preview the data and workbook before sharing. For unattended refresh, give the time, timezone, and host. Verify the first run and the delivered file's timestamp.

## Delivery examples

**Local folder**

> Naya, build a native Excel dashboard for my weekly inventory review. Save `inventory.xlsx` to `C:\Reports\Inventory`. List the queries and tabs you used.

**SharePoint via an existing connector**

> Naya, build the approved Excel sales dashboard locally first. Use my Microsoft 365 connector to upload the actual workbook into the Finance site's Shared Documents / Monthly Reports folder. Give me its resulting link.

**Daily Excel dashboard via OneDrive sync**

> Naya, rebuild my saved `retail-sales` dashboard every day at 7 AM India time. Use my synced OneDrive Sales Reports folder, keep the workbook filename stable, and show me the result of a test run before enabling the schedule.
