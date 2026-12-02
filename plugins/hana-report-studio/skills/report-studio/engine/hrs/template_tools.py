"""Template utilities: list built-ins, analyze any HTML template, instrument it with slots."""
import json
import os
import re
from html.parser import HTMLParser

from . import TEMPLATES_DIR
from .render import read_manifest, validate_template

KPI_HINT = re.compile(r"(kpi|metric|stat|tile|card|figure|number|value|scorecard|summary-box)", re.I)
CHART_LIBS = {
    "chart.js": "Chart.js", "chart.umd": "Chart.js", "echarts": "ECharts", "highcharts": "Highcharts",
    "apexcharts": "ApexCharts", "plotly": "Plotly", "d3.": "D3", "d3@": "D3", "google.com/charts": "Google Charts",
    "amcharts": "amCharts", "tailwind": "Tailwind CSS", "bootstrap": "Bootstrap",
}


def list_templates():
    out = []
    for f in sorted(os.listdir(TEMPLATES_DIR)):
        if not f.endswith(".html"):
            continue
        with open(os.path.join(TEMPLATES_DIR, f), encoding="utf-8") as fh:
            man = read_manifest(fh.read()) or {}
        out.append({
            "id": "builtin:" + f[:-5], "name": man.get("name", f[:-5]), "category": man.get("category", ""),
            "description": man.get("description", ""), "audience": man.get("audience", ""),
            "slots": {k: v.get("type") for k, v in (man.get("slots") or {}).items()},
            "example_spec": os.path.exists(os.path.join(TEMPLATES_DIR, f[:-5] + ".example.yaml")),
        })
    return out


class _Scanner(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cands, self.libs, self.stack, self.title = [], set(), [], ""
        self._in_title = False
        self.counter = {}

    def _sid(self, base):
        self.counter[base] = self.counter.get(base, 0) + 1
        return f"{base}_{self.counter[base]}"

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        pos = list(self.getpos())
        ident = a.get("id") or ""
        cls = a.get("class") or ""
        if tag == "title":
            self._in_title = True
        if tag == "script" and a.get("src"):
            for k, v in CHART_LIBS.items():
                if k in a["src"].lower():
                    self.libs.add(v)
        if tag == "link" and a.get("href"):
            for k, v in CHART_LIBS.items():
                if k in a["href"].lower():
                    self.libs.add(v)
        if "data-hrs-slot" in a:
            self.cands.append({"pos": pos, "tag": tag, "id": ident, "class": cls, "existing_slot": a["data-hrs-slot"]})
            return
        if tag == "canvas":
            self.cands.append({"pos": pos, "tag": tag, "id": ident, "class": cls, "suggest_type": "bar",
                               "suggest_slot": ident or self._sid("chart"), "why": "canvas (chart)"})
        elif tag == "svg" and (ident or re.search(r"chart|graph|plot", cls, re.I)):
            self.cands.append({"pos": pos, "tag": tag, "id": ident, "class": cls, "suggest_type": "line",
                               "suggest_slot": ident or self._sid("chart"), "why": "svg chart"})
        elif tag == "table":
            self.cands.append({"pos": pos, "tag": tag, "id": ident, "class": cls, "suggest_type": "table",
                               "suggest_slot": ident or self._sid("table"), "why": "table"})
        elif tag in ("div", "section", "article", "li") and (KPI_HINT.search(cls) or KPI_HINT.search(ident)):
            self.cands.append({"pos": pos, "tag": tag, "id": ident, "class": cls, "suggest_type": "kpi",
                               "suggest_slot": ident or self._sid("kpi"), "why": "kpi-like class/id"})
        elif tag == "div" and (re.search(r"chart|graph|plot|viz", cls + ident, re.I)):
            self.cands.append({"pos": pos, "tag": tag, "id": ident, "class": cls, "suggest_type": "bar",
                               "suggest_slot": ident or self._sid("chart"), "why": "chart container"})

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data.strip()


def analyze(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        src = fh.read()
    sc = _Scanner()
    sc.feed(src)
    man, problems = validate_template(src) if "hrs-manifest" in src else (None, [])
    inline_charts = len(re.findall(r"new\s+Chart\s*\(", src)) + len(re.findall(r"echarts\.init\s*\(", src)) \
        + len(re.findall(r"new\s+ApexCharts\s*\(", src)) + len(re.findall(r"Highcharts\.chart\s*\(", src))
    # KPI-like nested candidates: keep outermost only when nested inside another KPI card
    return {
        "file": os.path.basename(path), "title": sc.title, "bytes": len(src),
        "instrumented": man is not None, "manifest_problems": problems,
        "chart_libraries": sorted(sc.libs), "inline_chart_constructors": inline_charts,
        "candidates": sc.cands[:200],
        "next_step": ("Template already has an hrs-manifest - write bindings." if man else
                      "Choose which candidates become slots, then run: instrument <template> <slots.json> <out.html>"),
    }


def instrument(path, slots_map, out_path, name=None, keep_original_scripts=False):
    """slots_map: {slot_id: {"pos": [line, col], "type": "...", "title": "..."}}
    Adds data-hrs-slot attributes at the given tag positions, writes a manifest and a runtime marker.
    Unless keep_original_scripts, inline chart-construction scripts are disabled (type="text/hrs-disabled")
    so the template's hard-coded sample data does not fight with live data."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        lines = fh.read().split("\n")
    # insert from the end so earlier positions stay valid
    items = sorted(slots_map.items(), key=lambda kv: (kv[1]["pos"][0], kv[1]["pos"][1]), reverse=True)
    for sid, d in items:
        ln, col = d["pos"]
        line = lines[ln - 1]
        m = re.match(r"<([a-zA-Z0-9-]+)", line[col:])
        if not m:
            raise ValueError(f"No tag at line {ln} col {col} for slot '{sid}'")
        ins = col + m.end()
        lines[ln - 1] = line[:ins] + f' data-hrs-slot="{sid}"' + line[ins:]
    html = "\n".join(lines)
    if not keep_original_scripts:
        def disable(m):
            body = m.group(0)
            if re.search(r"new\s+Chart\s*\(|echarts\.init|new\s+ApexCharts|Highcharts\.chart", body):
                return re.sub(r"<script", '<script type="text/hrs-disabled"', body, count=1)
            return body
        html = re.sub(r"<script(?![^>]*\bsrc=)[^>]*>.*?</script>", disable, html, flags=re.S | re.I)
    manifest = {
        "name": name or os.path.splitext(os.path.basename(path))[0],
        "category": "custom", "source_file": os.path.basename(path),
        "slots": {sid: {k: v for k, v in d.items() if k in ("type", "title", "subtitle", "format", "height")}
                  for sid, d in slots_map.items()},
    }
    block = f'<script type="application/json" id="hrs-manifest">\n{json.dumps(manifest, indent=2)}\n</script>\n'
    html = re.sub(r'<script[^>]*id=["\']hrs-manifest["\'][^>]*>.*?</script>\s*', "", html, flags=re.S | re.I)
    if re.search(r"</head>", html, re.I):
        html = re.sub(r"</head>", lambda m: block + "</head>", html, count=1, flags=re.I)
    else:
        html = block + html
    if "<!--HRS:RUNTIME-->" not in html:
        html = re.sub(r"</body>", lambda m: "<!--HRS:RUNTIME-->\n</body>", html, count=1, flags=re.I) \
            if re.search(r"</body>", html, re.I) else html + "\n<!--HRS:RUNTIME-->"
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(html)
    _, problems = validate_template(html)
    return problems
