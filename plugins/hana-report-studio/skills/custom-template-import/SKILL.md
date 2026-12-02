---
name: custom-template-import
description: Imports a user's own HTML dashboard template from OneDrive, SharePoint, a local folder or an attachment and turns it into a live, data-bound template - keeping its design - by detecting charts, KPI cards and tables and adding binding slots. Use for "use my dashboard template", "take the template from OneDrive/SharePoint", "make this HTML dashboard live", "bind my company template to HANA data", or any custom/brand template request.
---

# Custom template import

Engine: `<project>/engine/hrs_cli.py`. Contract details: `../report-studio/references/template-contract.md`.

## 1. Get the file (never modify the original)
Try in this order and copy the file into the project's `templates/` folder as `<name>_original.html`:
1. **OneDrive / SharePoint synced to the PC** - the usual case. Ask for the folder name if unknown; check
   `get_device_info` home directories (e.g. `OneDrive - <Company>`), request access with
   `device_request_folder_access`, list with `device_list_dir`, copy with `device_bash`.
2. **Microsoft 365 / SharePoint connector** - if one is connected, search and download the file through it. If not,
   search the connector registry (`SearchMcpRegistry` keywords: sharepoint, onedrive, microsoft 365) and offer it with
   `SuggestConnectors`; the `ms-graph-mcp` plugin's app-setup skill can also configure Graph access.
3. **Attachment** - ask the user to attach the .html (and any CSS/images it references).
If the template references local CSS/JS/images, copy them alongside; inline small CSS files into the HTML so the
dashboard stays a single file.

## 2. Analyze
`python3 engine/hrs_cli.py analyze-template templates/<name>_original.html` returns chart libraries, number of
hard-coded chart constructors and candidates with `[line, col]` positions: canvases/svg charts, tables, KPI-like cards.
Present them to the user as a short list ("Revenue card, Units card, line chart 'salesChart', pie 'regionPie',
table 'topProducts'") and confirm the slot type for each (line/bar/hbar/stacked/donut/pie/combo/area/table/kpi)
and what data each should show. Ask only what you can't infer from ids, titles and nearby text.

## 3. Instrument
Write `templates/<name>.slots.json`:
```json
{"revenue": {"pos": [15, 2], "type": "kpi", "title": "Revenue"},
 "sales_trend": {"pos": [20, 21], "type": "line", "title": "Monthly sales"}}
```
`python3 engine/hrs_cli.py instrument templates/<name>_original.html templates/<name>.slots.json templates/<name>.html --name "<Name>"`
Then `validate-template templates/<name>.html` must print no problems. Inline sample-data chart scripts are disabled
automatically (`--keep-scripts` keeps them). Hand-edit the HTML for anything the analyzer missed: add
`data-hrs-slot="id"` to the element and the slot to the manifest. KPI cards keep their markup: the runtime fills the
existing big number and adds a small delta line.

## 4. Bind and render
Set `report.template: templates/<name>.html`, add datasets and one binding per slot (`dashboard-builder` skill),
`validate`, `refresh`, then screenshot and compare with the original look. Charts drawn with other libraries
(ECharts/Highcharts/D3) are re-drawn with Chart.js in the same container - mention this.

## 5. Share back (optional)
If the user wants the bindable template available to colleagues, save `templates/<name>.html` back to the same
OneDrive/SharePoint folder under a new name (e.g. `<name> (HRS).html`) - never overwrite their original.
