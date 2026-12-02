# Template contract - how any HTML becomes a live dashboard

A template is ordinary HTML/CSS with three additions. Nothing else about its design changes.

## 1. Manifest (in `<head>`)
```html
<script type="application/json" id="hrs-manifest">
{
  "name": "Regional Sales Pack",
  "category": "custom",
  "description": "...",
  "slots": {
    "revenue":      {"type": "kpi",   "title": "Revenue"},
    "sales_trend":  {"type": "line",  "title": "Monthly sales", "height": 320},
    "category_mix": {"type": "combo", "title": "Sales & margin %", "format2": "percent"},
    "top_products": {"type": "table", "title": "Top products"}
  }
}
</script>
```
Slot types: `kpi line area bar hbar stacked hstacked donut pie combo table`.
Optional per slot: `title subtitle format format2 height invert(kpi) compact(kpi) multicolor(bar) rank(table:false hides #)`.

## 2. Slot elements
Add `data-hrs-slot="<id>"` to the element where each slot renders:

| Slot | Put the attribute on | Runtime behaviour |
|---|---|---|
| kpi | the card | Uses children `[data-hrs-value] [data-hrs-delta] [data-hrs-period] canvas[data-hrs-spark] [data-hrs-title]` when present; otherwise adopts the card's existing big number (`.value, h1-h4, strong, b`) and adds a delta line; otherwise builds a full KPI block |
| chart | a `<canvas>`, or a container | Canvas is used directly (give its parent a height); a container gets a canvas inside `[data-hrs-body]` or itself (default 300px tall, `height` overrides) |
| table | a `<table>`, or a container | Fills the table (thead/tbody replaced) or creates one |

Inside a card, `[data-hrs-title]` and `[data-hrs-subtitle]` are filled from the binding/manifest title.
`[data-hrs-body]` marks where the chart/table goes if the card also contains headings.

## 3. Optional hooks
- `data-hrs-meta="title|subtitle|refreshed|source|excel_file|rows"` - text filled from report metadata.
- `<div data-hrs-toolbar></div>` - where the "Load Excel" + "Print / PDF" toolbar goes (else it floats bottom-right).
- `<!--HRS:THEME-->` - replaced with the built-in theme CSS (built-in templates only; custom templates keep their CSS).
- `<!--HRS:RUNTIME-->` - where scripts are injected (else before `</body>`).
- CSS variables `--hrs-c1 ... --hrs-c10` set the chart palette; `--hrs-font`, `--hrs-muted`, `--hrs-grid` style axes.

## Rendering output
`render` embeds: Chart.js (inline), the SheetJS reader (inline), `#hrs-data` JSON (meta + slot results) and the
runtime. The output is one self-contained HTML file (≈0.5 MB + data). Re-rendering replaces a previous `#hrs-data`.

## Instrumenting a third-party template
1. `hrs_cli.py analyze-template file.html` lists candidates with `[line, col]` positions (canvas, svg charts, tables,
   KPI-like cards), detected chart libraries and how many hard-coded chart constructors exist.
2. Write `slots.json`: `{"slot_id": {"pos": [line, col], "type": "...", "title": "..."}, ...}` choosing from the
   candidates (ask the user which visuals matter if unclear).
3. `hrs_cli.py instrument file.html slots.json templates/<name>.html --name "<Name>"` adds the attributes, the
   manifest and the runtime marker, and disables inline `new Chart(...)/echarts.init/ApexCharts/Highcharts` scripts
   that hold sample data (`--keep-scripts` to keep them).
4. `hrs_cli.py validate-template templates/<name>.html` must report no problems.
5. If a visual uses a non-Chart.js library (ECharts, Highcharts, D3), the runtime renders a Chart.js chart in its
   container instead - say so to the user. Elements the analyzer missed can be tagged by hand-editing the HTML.

Never overwrite the user's original template file; save the instrumented copy in the project's `templates/` folder.
