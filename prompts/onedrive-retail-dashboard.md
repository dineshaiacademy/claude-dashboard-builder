Use my connected **Report & Dashboard Studio** extension and the local synced OneDrive folder:

`C:\Users\DELL\OneDrive - dineshaiacademy.com\SAP-HANA\dashboard_html`

Set up the dashboard with this structure:

```text
dashboard_html/
├── data/
│   └── Retail_Dashboard_Data.xlsx
├── templates/
│   └── retail-dashboard-template.html
└── index.html
```

1. **Use the template.** Check `templates/` for a retail dashboard template. If it’s empty, copy the existing `Retail_Dashboard.html` there as `retail-dashboard-template.html`. Preserve the branding, layout, charts, and filters.
2. **Prepare the Excel data.** Use the existing `Retail_Dashboard_Data.xlsx` as the starting workbook. Save the dashboard’s working copy under `data/`. Preserve the sheet names and columns the dashboard needs. If you refresh it from SAP HANA, inspect the `RETAIL` schema first and use read-only queries.
3. **Generate `index.html` from the template.** Back up the existing `index.html` before replacing it. Bind the KPI cards, charts, tables, and filters to the workbook at the relative path `./data/Retail_Dashboard_Data.xlsx`. Read the workbook when the dashboard opens over HTTP or HTTPS, so replacing the workbook with the same filename and structure updates the dashboard on reload. Include a **Load Excel** button for when the page is opened directly from File Explorer.
4. **Verify the result.** Open the dashboard through a localhost server, confirm it loads the workbook from `data/`, and compare at least one KPI with its Excel value. Show me the final file paths, the sheets used, and the localhost URL. Keep the original HTML and workbook files intact.
