# Native Excel dashboards

Run `/dashboard-builder:excel-dashboard` in Claude Code, or ask Naya to build a dashboard inside Excel. The workbook opens on **Dashboard**, with formula-linked KPI cells and native Excel charts. The query results are on separate, filterable sheets. Excel recalculates the KPI formulas when it opens the workbook. Chart series reference the worksheet data.

## Example request

> Naya, build `retail-sales.xlsx` right inside Excel from my connected SAP HANA database. For the last 30 days, show net revenue in INR and distinct orders. Add a weekly revenue line chart and a chart by region. Put the source results on filterable tabs. Let me review the draft before saving it to my synced OneDrive Sales Reports folder.

Provide the connection name, grain, date window and metric definitions when you know them. For example, say which date and order statuses define a sale. Keep numeric columns numeric in the query. Run `/dashboard-builder:prompt-library Excel` for more examples.

## Runnable spec for a local test

This SQLite example uses small demonstration datasets. Replace the SQL with queries verified against the actual database for a business report.

```json
{
  "name": "retail-sales",
  "title": "Retail sales dashboard",
  "subtitle": "Demonstration data",
  "connection": "default",
  "outputs": ["xlsx"],
  "project": {
    "delivery": "local",
    "excel_dashboard": {
      "kpis": [
        {"title": "Net revenue", "dataset": "summary", "column": "revenue", "format": "currency", "currency": "INR"},
        {"title": "Orders", "dataset": "summary", "column": "orders", "format": "integer"}
      ],
      "charts": [
        {"title": "Revenue by region", "type": "column", "dataset": "regions", "category": "region", "values": ["revenue"]}
      ]
    }
  },
  "sections": [
    {"type": "table", "key": "summary", "title": "Sales totals", "columns": ["revenue", "orders"],
     "sql": "SELECT 2600 AS revenue, 27 AS orders"},
    {"type": "table", "key": "regions", "title": "Regional data", "columns": ["region", "revenue"],
     "sql": "SELECT 'North' AS region, 1100 AS revenue UNION ALL SELECT 'South', 1500"}
  ]
}
```

The workbook supports up to eight KPIs and six charts. Give each KPI a numeric field in a one-row dataset. Percentages use fractions such as `0.125` for 12.5%. Line, column and horizontal bar charts take up to 120 ordered rows and up to four numeric series. Aggregate in SQL before charting.

## Save and refresh

| Where to save | How |
| --- | --- |
| Studio working folder | Use `project.delivery: local`. A standalone workbook is saved at `output/<report-name>/<report-name>.xlsx` |
| Local folder or synced OneDrive / SharePoint library | Set `project.delivery` to `folder` and `publish_to` to the exact absolute folder path |
| SharePoint via Microsoft Graph | Set `project.delivery` to `graph` and `publish_to` to the exact approved document-library folder |
| Microsoft 365 or another connected app | Set `project.delivery` to `connector`, then send the actual file from Claude with a connector that can transfer Excel files to that folder |

Build a local draft first. After approving the destination, save the report spec and use `/dashboard-builder:refresh-data` to test delivery or set up unattended refresh. The refresh job reruns SQL and rebuilds the workbook at the same filename. Edits made directly to a generated workbook are overwritten on the next rebuild. Connector uploads run interactively in Claude. Local, synced-folder, and approved Graph delivery can run unattended on the scheduler host. [Publishing and refresh requirements](linked-report-projects.md#choose-delivery-and-configure-refresh)
