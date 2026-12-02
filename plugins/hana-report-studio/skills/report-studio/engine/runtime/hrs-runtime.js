/* HANA Report Studio runtime v1.0 - renders data-hrs-slot elements from #hrs-data,
   and can reload the latest numbers from the companion Excel workbook ('Dashboard Data' sheet). */
(function () {
  "use strict";
  var HRS = (window.HRS = window.HRS || {});
  var el = document.getElementById("hrs-data");
  if (!el) return;
  var P = JSON.parse(el.textContent);
  var charts = {};
  var meta = P.meta || {};

  /* ---------------- formatting ---------------- */
  function cssVar(n, d) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(n);
    return (v && v.trim()) || d;
  }
  var PALETTE = [];
  for (var i = 1; i <= 10; i++) PALETTE.push(cssVar("--hrs-c" + i, ["#1F6FEB", "#0EA5A4", "#F59E0B", "#E5484D", "#8B5CF6", "#22A06B", "#EC4899", "#64748B", "#0891B2", "#A16207"][i - 1]));
  function color(i, a) {
    var c = PALETTE[i % PALETTE.length];
    if (a == null) return c;
    var h = c.replace("#", "");
    if (h.length === 3) h = h.split("").map(function (x) { return x + x; }).join("");
    var n = parseInt(h, 16);
    return "rgba(" + (n >> 16 & 255) + "," + (n >> 8 & 255) + "," + (n & 255) + "," + a + ")";
  }
  var loc = meta.locale || "en-IN", cur = meta.currency || "INR";
  function fmt(v, f, compact) {
    if (v === null || v === undefined || v === "" || (typeof v === "number" && isNaN(v))) return "–";
    if (f === "text" || typeof v === "string" && isNaN(Number(v))) {
      if (f === "date") return fmtDate(v, "day");
      return String(v);
    }
    v = Number(v);
    try {
      if (f === "percent") return new Intl.NumberFormat(loc, { style: "percent", maximumFractionDigits: 1 }).format(v);
      if (f === "date") return fmtDate(v, "day");
      var o = compact ? { notation: "compact", maximumFractionDigits: 1 } : { maximumFractionDigits: Math.abs(v) < 100 && v % 1 ? 2 : 0 };
      if (f === "currency") { o.style = "currency"; o.currency = cur; if (!compact) o.maximumFractionDigits = Math.abs(v) < 1000 ? 2 : 0; }
      return new Intl.NumberFormat(loc, o).format(v);
    } catch (e) { return String(v); }
  }
  var MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  function fmtDate(s, grain) {
    if (s == null) return "";
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s));
    if (!m) return String(s);
    var y = +m[1], mo = +m[2] - 1, d = +m[3];
    if (grain === "year") return String(y);
    if (grain === "quarter") return "Q" + (Math.floor(mo / 3) + 1) + " " + String(y).slice(2);
    if (grain === "month") return MON[mo] + " " + String(y).slice(2);
    return d + " " + MON[mo] + (grain === "week" ? "" : " " + String(y).slice(2));
  }
  HRS.format = fmt;

  /* ---------------- helpers ---------------- */
  function q(root, sel) { return root.querySelector(sel); }
  function esc(s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function body(node) { return q(node, "[data-hrs-body]") || node; }
  function setTitle(node, def, res) {
    var t = q(node, "[data-hrs-title]"), st = q(node, "[data-hrs-subtitle]");
    var title = (res && res.title) || def.title, sub = (res && res.subtitle) || def.subtitle;
    if (t && title && !t.getAttribute("data-hrs-fixed")) t.textContent = title;
    if (st && sub) st.textContent = sub;
  }
  function empty(node, msg) {
    var b = body(node);
    if (b.tagName === "CANVAS") b = b.parentNode;
    var e = q(b, ".hrs-empty");
    if (!e) { e = document.createElement("div"); e.className = "hrs-empty"; b.appendChild(e); }
    e.textContent = msg || "No data";
  }
  function clearEmpty(node) { var e = q(node, ".hrs-empty"); if (e) e.remove(); }

  /* ---------------- KPI ---------------- */
  function renderKpi(node, def, r) {
    var b = body(node);
    var f = def.format || r.format;
    if (!q(b, "[data-hrs-value]") && !node.__adopted) {
      // custom template: adopt the card's existing big-number element instead of adding new markup
      var cand = b.querySelector(".value,.kpi-value,.metric-value,h1,h2,h3,h4,strong,b");
      if (cand && /[\d₹$€£¥%]/.test(cand.textContent)) {
        cand.setAttribute("data-hrs-value", "");
        cand.insertAdjacentHTML("afterend", '<div class="hrs-kpi-foot"><span class="hrs-kpi-delta" data-hrs-delta></span><span class="hrs-kpi-period" data-hrs-period></span></div>');
        node.__adopted = true;
      }
    }
    if (!q(b, "[data-hrs-value]")) {
      b.insertAdjacentHTML("beforeend",
        (q(node, "[data-hrs-title]") ? "" : '<div class="hrs-kpi-label" data-hrs-title>' + esc(def.title || "") + "</div>") +
        '<div class="hrs-kpi-value" data-hrs-value></div><div class="hrs-kpi-foot"><span class="hrs-kpi-delta" data-hrs-delta></span>' +
        '<span class="hrs-kpi-period" data-hrs-period></span></div><div class="hrs-kpi-spark"><canvas data-hrs-spark></canvas></div>');
    }
    setTitle(node, def, r);
    q(b, "[data-hrs-value]").textContent = fmt(r.value, f, def.compact !== false && f !== "percent" && Math.abs(+r.value || 0) >= 100000);
    q(b, "[data-hrs-value]").title = fmt(r.value, f, false);
    var d = q(b, "[data-hrs-delta]"), per = q(b, "[data-hrs-period]");
    if (d) {
      if (r.delta == null) { d.textContent = ""; d.className = "hrs-kpi-delta"; }
      else {
        var good = def.invert ? r.delta < 0 : r.delta > 0;
        var txt = r.delta_kind === "pp" ? (r.delta * 100).toFixed(1) + " pp" : fmt(Math.abs(r.delta), "percent");
        d.textContent = (r.delta > 0 ? "▲ " : r.delta < 0 ? "▼ " : "") + (r.delta_kind === "pp" ? txt.replace("-", "") : txt);
        d.className = "hrs-kpi-delta " + (r.delta === 0 ? "flat" : good ? "up" : "down");
      }
    }
    if (per) per.textContent = r.period && r.mode !== "total" ? "vs prior " + (r.grain || "period") + " · " + fmtDate(r.period, r.grain) : (r.grain ? "total · trend by " + r.grain : "");
    var sc = q(b, "[data-hrs-spark]");
    if (sc && r.spark && r.spark.data && r.spark.data.length > 1 && window.Chart) {
      var id = node.getAttribute("data-hrs-slot") + "__spark";
      if (charts[id]) charts[id].destroy();
      var ci = +(def.color_index || 0);
      charts[id] = new Chart(sc, {
        type: "line",
        data: { labels: r.spark.labels, datasets: [{ data: r.spark.data, borderColor: color(ci), backgroundColor: color(ci, .12), fill: true, tension: .35, pointRadius: 0, borderWidth: 2 }] },
        options: { responsive: true, maintainAspectRatio: false, animation: false, plugins: { legend: { display: false }, tooltip: { enabled: false } }, scales: { x: { display: false }, y: { display: false } } }
      });
    }
  }

  /* ---------------- charts ---------------- */
  function canvasFor(node, def) {
    var b = body(node);
    if (b.tagName === "CANVAS") return b;
    var c = q(b, "canvas:not([data-hrs-spark])");
    if (c) return c;
    var w = document.createElement("div");
    w.className = "hrs-chart-wrap";
    var h = def.height || (b.clientHeight > 80 ? null : 300);
    if (h) w.style.height = h + "px";
    c = document.createElement("canvas");
    w.appendChild(c); b.appendChild(w);
    return c;
  }
  function renderChart(node, def, r) {
    if (!window.Chart) return empty(node, "Chart library not loaded");
    var type = (def.type || "bar").toLowerCase(), f = def.format || r.format;
    var labels = (r.labels || []).map(function (l) { return r.x_is_date ? fmtDate(l, r.grain || "day") : l; });
    var ser = r.series || [];
    var cv = canvasFor(node, def), id = node.getAttribute("data-hrs-slot");
    if (charts[id]) charts[id].destroy();
    var round = type === "donut" || type === "pie";
    var stacked = type === "stacked" || type === "hstacked";
    var horiz = type === "hbar" || type === "hstacked";
    var ds = ser.map(function (s, i) {
      var base = { label: s.name, data: s.data };
      if (round) return Object.assign(base, { backgroundColor: s.data.map(function (_, j) { return color(j); }), borderColor: cssVar("--hrs-surface", "#fff"), borderWidth: 2, hoverOffset: 6 });
      var isLine = type === "line" || type === "area" || (type === "combo" && i > 0);
      if (isLine) return Object.assign(base, { type: "line", borderColor: color(i), backgroundColor: type === "area" ? color(i, .18) : color(i, .08), fill: type === "area" || (type === "line" && ser.length === 1), tension: .3, borderWidth: 2.25, pointRadius: labels.length > 40 ? 0 : 2.5, pointHoverRadius: 5, yAxisID: type === "combo" && i > 0 ? "y1" : "y" });
      return Object.assign(base, { type: "bar", backgroundColor: ser.length === 1 && !stacked && def.multicolor ? s.data.map(function (_, j) { return color(j); }) : color(i, .9), borderRadius: stacked ? 0 : 5, maxBarThickness: 42 });
    });
    var grid = cssVar("--hrs-grid", "rgba(100,116,139,.15)"), ink = cssVar("--hrs-muted", "#64748B");
    var valueAxis = { beginAtZero: true, stacked: stacked, grid: { color: grid, drawBorder: false }, border: { display: false }, ticks: { color: ink, callback: function (v) { return fmt(v, f, true); } } };
    var catAxis = { stacked: stacked, grid: { display: false }, border: { display: false }, ticks: { color: ink, autoSkip: labels.length > 12, maxRotation: labels.length > 8 && !horiz && !r.x_is_date ? 35 : 0, callback: function (v) { var l = this.getLabelForValue(v); return String(l).length > 18 ? String(l).slice(0, 17) + "…" : l; } } };
    var scales = round ? {} : horiz ? { x: valueAxis, y: catAxis } : { x: catAxis, y: valueAxis };
    if (type === "combo" && ser.length > 1) {
      var f2 = def.format2 || (r.series2_format) || f;
      scales.y1 = { position: "right", beginAtZero: true, grid: { display: false }, border: { display: false }, ticks: { color: ink, callback: function (v) { return fmt(v, f2, true); } } };
    }
    charts[id] = new Chart(cv, {
      type: round ? "doughnut" : "bar",
      data: { labels: labels, datasets: ds },
      options: {
        responsive: true, maintainAspectRatio: false, indexAxis: horiz ? "y" : "x", cutout: type === "donut" ? "66%" : 0,
        interaction: { mode: round ? "point" : "index", intersect: false },
        plugins: {
          legend: { display: round || ser.length > 1, position: round ? "right" : "top", align: "end", labels: { color: ink, usePointStyle: true, boxWidth: 8, padding: 14 } },
          tooltip: { callbacks: { label: function (c) {
            var v = c.raw, s = c.dataset.label ? c.dataset.label + ": " : "";
            if (round) { var tot = c.dataset.data.reduce(function (a, b) { return a + (+b || 0); }, 0); return c.label + ": " + fmt(v, f) + " (" + fmt(v / tot, "percent") + ")"; }
            return s + fmt(v, (type === "combo" && c.datasetIndex > 0) ? (def.format2 || f) : f);
          } } }
        },
        scales: scales
      }
    });
    if (round) {
      var tot = (ser[0] ? ser[0].data : []).reduce(function (a, b) { return a + (+b || 0); }, 0);
      var wrap = cv.parentNode, c = q(wrap, ".hrs-donut-center");
      if (type === "donut") {
        if (!c) { c = document.createElement("div"); c.className = "hrs-donut-center"; wrap.appendChild(c); wrap.style.position = "relative"; }
        c.innerHTML = "<b>" + esc(fmt(tot, f, true)) + "</b><span>Total</span>";
      }
    }
  }

  /* ---------------- tables ---------------- */
  function renderTable(node, def, r) {
    var b = body(node);
    var t = b.tagName === "TABLE" ? b : q(b, "table");
    if (!t) { var w = document.createElement("div"); w.className = "hrs-table-wrap"; t = document.createElement("table"); w.appendChild(t); b.appendChild(w); }
    t.classList.add("hrs-table");
    var cols = r.columns || [], rows = (r.rows || []).slice();
    var barCol = -1, max = 0;
    cols.forEach(function (c, j) { if (barCol < 0 && c.format === "currency") barCol = j; });
    if (barCol >= 0) rows.forEach(function (rw) { max = Math.max(max, Math.abs(+rw[barCol] || 0)); });
    var state = node.__sort || { j: -1, asc: false };
    if (state.j >= 0) rows.sort(function (a, b2) { var x = a[state.j], y = b2[state.j]; if (x == null) return 1; if (y == null) return -1; return (x > y ? 1 : x < y ? -1 : 0) * (state.asc ? 1 : -1); });
    var num = function (c) { return c.format !== "text" && c.format !== "date"; };
    var h = "<thead><tr>" + (def.rank !== false ? '<th class="hrs-rank">#</th>' : "") + cols.map(function (c, j) {
      return '<th data-j="' + j + '" class="' + (num(c) ? "num" : "") + '">' + esc(c.label) + (state.j === j ? (state.asc ? " ▲" : " ▼") : "") + "</th>";
    }).join("") + "</tr></thead><tbody>";
    rows.forEach(function (rw, i) {
      h += "<tr>" + (def.rank !== false ? '<td class="hrs-rank">' + (i + 1) + "</td>" : "") + cols.map(function (c, j) {
        var v = rw[j], txt = esc(c.format === "date" ? fmtDate(v, "day") : fmt(v, c.format));
        if (j === barCol && max > 0) return '<td class="num bar"><span class="hrs-bar" style="width:' + (100 * Math.abs(+v || 0) / max).toFixed(1) + '%"></span><span class="v">' + txt + "</span></td>";
        if (c.format === "percent" && v != null) return '<td class="num ' + (v < 0 ? "neg" : "") + '">' + txt + "</td>";
        return '<td class="' + (num(c) ? "num" : "") + '">' + txt + "</td>";
      }).join("") + "</tr>";
    });
    t.innerHTML = h + "</tbody>";
    t.querySelectorAll("th[data-j]").forEach(function (th) {
      th.onclick = function () { var j = +th.getAttribute("data-j"); node.__sort = { j: j, asc: state.j === j ? !state.asc : false }; renderTable(node, def, r); };
    });
    if (!rows.length) empty(node);
  }

  /* ---------------- orchestration ---------------- */
  function renderAll() {
    var defs = P.slot_defs || {};
    document.querySelectorAll("[data-hrs-slot]").forEach(function (node) {
      var id = node.getAttribute("data-hrs-slot"), def = defs[id] || {}, r = (P.slots || {})[id];
      setTitle(node, def, r);
      if (!r) return empty(node, P.errors && P.errors[id] ? "Binding error: " + P.errors[id] : "No data bound");
      clearEmpty(node);
      try {
        var t = (def.type || "").toLowerCase();
        if (r.kind === "kpi" || t === "kpi") renderKpi(node, def, r);
        else if (r.kind === "table" || t === "table") renderTable(node, def, r);
        else renderChart(node, def, r);
      } catch (e) { console.error("HRS slot " + id, e); empty(node, "Render error: " + e.message); }
    });
    document.querySelectorAll("[data-hrs-meta]").forEach(function (n) {
      var k = n.getAttribute("data-hrs-meta"), v = meta[k];
      if (k === "rows" && v != null) v = fmt(v, "number");
      if (v != null && v !== "") n.textContent = v;
    });
    var st = document.querySelector(".hrs-toolbar .hrs-stamp");
    if (st) st.textContent = (HRS.liveExcel ? "Excel · " : "Refreshed ") + (meta.refreshed || "");
  }
  HRS.render = renderAll;

  /* ---------------- Excel reload ---------------- */
  function slotsFromRows(rows) {
    var slots = {};
    for (var i = 1; i < rows.length; i++) {
      var r = rows[i]; if (!r || r[0] == null) continue;
      var sid = r[0], kind = r[1], part = r[2], idx = r[3], label = r[4], series = r[5], value = r[6];
      var s = slots[sid] || (slots[sid] = { kind: kind });
      if (part === "meta") { try { Object.assign(s, JSON.parse(value || "{}")); } catch (e) {} }
      else if (kind === "kpi") {
        if (part === "spark") { s.spark = s.spark || { labels: [], data: [] }; s.spark.labels.push(label); s.spark.data.push(value); }
        else s[part] = value;
      } else if (kind === "chart") {
        s.labels = s.labels || []; s.series = s.series || [];
        var ser = s.series.filter(function (x) { return x.name === String(series); })[0];
        if (!ser) { ser = { name: String(series), data: [] }; s.series.push(ser); }
        s.labels[+idx] = label; ser.data[+idx] = value;
      } else if (kind === "table") {
        if (part === "column") { (s.columns = s.columns || []).push({ name: series, label: label, format: value }); s.rows = s.rows || []; }
        else {
          s.rows = s.rows || []; var row = s.rows[+idx] || (s.rows[+idx] = []);
          for (var j = 0; j < s.columns.length; j++) if (s.columns[j].name === series) row[j] = value;
        }
      }
    }
    return slots;
  }
  function excelDate(v) {
    if (typeof v === "number" && v > 20000 && v < 80000) { var d = new Date(Math.round((v - 25569) * 864e5)); return d.toISOString().slice(0, 16).replace("T", " "); }
    return v;
  }
  function loadWorkbook(buf, name) {
    if (!window.XLSX) { alert("Excel reader not loaded (offline and no inline library)."); return false; }
    var wb = XLSX.read(buf, { type: "array" });
    var ws = wb.Sheets["Dashboard Data"];
    if (!ws) { alert("'" + name + "' has no 'Dashboard Data' sheet. Use the workbook produced by HANA Report Studio."); return false; }
    P.slots = slotsFromRows(XLSX.utils.sheet_to_json(ws, { header: 1, raw: true }));
    var info = wb.Sheets["Report Info"];
    if (info) {
      XLSX.utils.sheet_to_json(info, { header: 1, raw: true }).forEach(function (r) {
        if (r && r[0] === "Refreshed at") meta.refreshed = excelDate(r[1]);
        if (r && r[0] === "Source") meta.source = r[1];
      });
    }
    HRS.liveExcel = name;
    P.errors = {};
    renderAll();
    return true;
  }
  HRS.loadWorkbook = loadWorkbook;

  function toolbar() {
    var bar = document.querySelector("[data-hrs-toolbar]");
    if (!bar) {
      bar = document.createElement("div");
      bar.className = "hrs-toolbar hrs-floating";
      document.body.appendChild(bar);
    } else bar.classList.add("hrs-toolbar");
    bar.innerHTML = '<span class="hrs-stamp"></span><button type="button" class="hrs-btn" data-act="excel" title="Load the latest workbook (Dashboard Data sheet)">Load Excel</button>' +
      '<button type="button" class="hrs-btn ghost" data-act="print" title="Print or save as PDF">Print / PDF</button><input type="file" accept=".xlsx,.xlsm" hidden>';
    var inp = q(bar, "input");
    q(bar, '[data-act="excel"]').onclick = function () { inp.click(); };
    q(bar, '[data-act="print"]').onclick = function () { window.print(); };
    inp.onchange = function () {
      var f = inp.files[0]; if (!f) return;
      var rd = new FileReader();
      rd.onload = function () { loadWorkbook(new Uint8Array(rd.result), f.name); };
      rd.readAsArrayBuffer(f);
    };
  }

  function boot() {
    if (window.Chart) {
      Chart.defaults.font.family = cssVar("--hrs-font", "Inter, Segoe UI, system-ui, sans-serif");
      Chart.defaults.color = cssVar("--hrs-muted", "#64748B");
    }
    toolbar();
    renderAll();
    // When served over http(s) (SharePoint, intranet, local server) pull the companion workbook automatically.
    if (/^https?:/.test(location.protocol) && meta.auto_load_excel && meta.excel_file && window.fetch) {
      var go = function () {
        fetch(meta.excel_file + (meta.excel_file.indexOf("?") < 0 ? "?t=" : "&t=") + Date.now(), { cache: "no-store" })
          .then(function (r) { if (!r.ok) throw 0; return r.arrayBuffer(); })
          .then(function (b) { if (window.XLSX) loadWorkbook(new Uint8Array(b), meta.excel_file); })
          .catch(function () { /* stay on embedded snapshot */ });
      };
      if (window.XLSX) go(); else window.addEventListener("load", go);
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
