(() => {
  'use strict';
  const config = /* __RDS_DATA_CONFIG__ */ null;
  const labels = {json: 'JSON', xlsx: 'Excel (.xlsx)', csv: 'CSV'};
  const maxBytes = 50 * 1024 * 1024;
  const local = location.protocol === 'file:';
  const add = (parent, tag, text) => {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    parent.append(element);
    return element;
  };
  const controls = add(document.querySelector('[data-rds-source]') || document.body, 'section');
  controls.setAttribute('aria-label', 'Dashboard data source');
  const select = add(add(controls, 'label', 'Data source '), 'select');
  for (const format of config.formats) add(select, 'option', labels[format]).value = format;
  select.value = config.primary;
  const localLabel = local ? add(controls, 'label') : null;
  const fileInput = local ? add(localLabel, 'input') : null;
  if (fileInput) fileInput.type = 'file';
  const status = add(controls, 'p');
  status.setAttribute('role', 'status');

  const paths = {
    json: ['./data/dashboard.json'],
    xlsx: ['./data/report.xlsx'],
    csv: config.datasets.map(dataset => `./data/${dataset.key}.csv`),
  };
  let request = 0;
  let timer;
  let pending;
  let displayed;

  function checkedSize(size, name) {
    if (size > maxBytes) throw new Error(`${name} exceeds the 50 MB browser limit`);
  }

  async function fetchFile(url, signal) {
    const source = new URL(url, location.href);
    const response = await fetch(source, {cache: 'no-store', signal: AbortSignal.any([signal, AbortSignal.timeout(15000)])});
    if (!response.ok) throw new Error(`${url} returned HTTP ${response.status}`);
    checkedSize(Number(response.headers.get('Content-Length')), url);
    const blob = await response.blob();
    checkedSize(blob.size, url);
    return {blob, modified: Date.parse(response.headers.get('Last-Modified'))};
  }

  function csvValue(value, type, column) {
    if (value == null || value === '') return null;
    if (type === 'number') {
      const text = String(value).trim();
      const number = Number(text);
      if (!/^[+-]?(?:\d+\.?\d*|\.\d+)(?:e[+-]?\d+)?$/i.test(text) || !Number.isFinite(number)) {
        throw new Error(`CSV column ${column} needs a number`);
      }
      return number;
    }
    if (type === 'boolean') {
      if (/^(true|1)$/i.test(value)) return true;
      if (/^(false|0)$/i.test(value)) return false;
      throw new Error(`CSV column ${column} needs true, false, 1, or 0`);
    }
    return value;
  }

  function normalize(columns, rows, dataset, format) {
    if (!Array.isArray(columns) || !columns.length || columns.some(col => typeof col !== 'string' || !col) ||
        new Set(columns).size !== columns.length || !Array.isArray(rows) || rows.length > 50000) {
      throw new Error(`Check the headers or row count for ${dataset.key}`);
    }
    const expected = dataset.columns || columns;
    const positions = expected.map(column => {
      const index = columns.indexOf(column);
      if (index < 0) throw new Error(`${dataset.key} is missing column ${column}`);
      return index;
    });
    const records = rows.map(row => {
      if (!Array.isArray(row) || row.length > columns.length) throw new Error(`Invalid row in ${dataset.key}`);
      return positions.map((index, i) => {
        const value = row[index] ?? null;
        if (format === 'csv') return csvValue(value, dataset.types[expected[i]], expected[i]);
        if (value instanceof Date) return value.toISOString();
        if (value !== null && !['string', 'number', 'boolean'].includes(typeof value)) {
          throw new Error(`Invalid cell in ${dataset.key}`);
        }
        return value;
      });
    });
    return {columns: expected, rows: records, row_count: records.length, truncated: false};
  }

  function table(sheet, dataset, format) {
    if (!sheet?.['!ref']) throw new Error(`Missing or empty sheet for ${dataset.key}`);
    const range = XLSX.utils.decode_range(sheet['!ref']);
    const height = range.e.r - range.s.r + 1;
    const width = range.e.c - range.s.c + 1;
    if (height > 50001 || height * width > 5000000) throw new Error(`Sheet for ${dataset.key} is too large`);
    const [header, ...rows] = XLSX.utils.sheet_to_json(sheet, {header: 1, raw: true, defval: null});
    if (!header) throw new Error(`Missing header row for ${dataset.key}`);
    return normalize(header.map(cell => String(cell ?? '')), rows, dataset, format);
  }

  async function parse(format, files) {
    const stamps = files.map(file => file.modified).filter(Number.isFinite);
    let generated_at = stamps.length === files.length ? new Date(Math.min(...stamps)).toISOString() : null;
    let datasets;
    if (format === 'json') {
      const payload = JSON.parse(await files[0].blob.text());
      if (payload?.version !== 1 || !payload.datasets || !Number.isFinite(Date.parse(payload.generated_at))) {
        throw new Error('Expected a version 1 dashboard JSON file');
      }
      generated_at = payload.generated_at;
      datasets = config.datasets.map(dataset => {
        const data = Object.hasOwn(payload.datasets, dataset.key) ? payload.datasets[dataset.key] : null;
        if (!data || data.truncated) throw new Error(`Missing or incomplete JSON dataset ${dataset.key}`);
        return [dataset.key, normalize(data.columns, data.rows, dataset, format)];
      });
    } else if (format === 'xlsx') {
      const bytes = new Uint8Array(await files[0].blob.arrayBuffer());
      if (bytes[0] !== 0x50 || bytes[1] !== 0x4b || bytes[2] !== 3 || bytes[3] !== 4) {
        throw new Error('Choose an Excel .xlsx workbook');
      }
      const workbook = XLSX.read(bytes, {type: 'array', cellDates: true, cellFormula: false, cellHTML: false,
                                        sheetRows: 50002});
      datasets = config.datasets.map(dataset => {
        const name = config.datasets.length === 1 && workbook.SheetNames.length === 1
          ? workbook.SheetNames[0] : dataset.sheet;
        if (!workbook.SheetNames.includes(name)) throw new Error(`Workbook is missing sheet ${name}`);
        return [dataset.key, table(workbook.Sheets[name], dataset, format)];
      });
    } else {
      datasets = await Promise.all(config.datasets.map(async (dataset, index) => {
        const csv = (await files[index].blob.text()).replace(/^\uFEFF/, '');
        const book = XLSX.read(csv, {type: 'string', raw: true, FS: ',', sheetRows: 50002});
        return [dataset.key, table(book.Sheets[book.SheetNames[0]], dataset, format)];
      }));
    }
    return {version: 1, generated_at, source_format: format, datasets: Object.fromEntries(datasets)};
  }

  function render(payload) {
    const signature = JSON.stringify(payload);
    if (displayed?.signature !== signature) window.renderDashboard(payload);
    const updated = payload.generated_at ? ` · ${new Date(payload.generated_at).toLocaleString()}` : '';
    displayed = {signature, format: labels[payload.source_format], updated};
    status.textContent = `Showing ${displayed.format}${updated}`;
  }

  function showError(error) {
    const previous = displayed ? ` Still showing ${displayed.format}${displayed.updated}.` : '';
    status.textContent = `Could not load ${labels[select.value]}. ${error.message || error}.${previous}`;
  }

  async function refresh() {
    clearTimeout(timer);
    pending?.abort();
    pending = new AbortController();
    const id = ++request;
    const format = select.value;
    try {
      const files = await Promise.all(paths[format].map(url => fetchFile(url, pending.signal)));
      const payload = await parse(format, files);
      if (id === request) render(payload);
    } catch (error) {
      if (id === request) showError(error);
    } finally {
      if (id === request) timer = setTimeout(refresh, 60000);
    }
  }

  function chooseLocalSource() {
    request++;
    const format = select.value;
    fileInput.value = '';
    fileInput.accept = `.${format}`;
    fileInput.multiple = paths[format].length > 1;
    const names = paths[format].map(path => path.split('/').at(-1));
    status.textContent = `Select ${names.join(', ')} from the data folder.` +
      (displayed ? ` Still showing ${displayed.format}${displayed.updated}.` : '');
  }

  if (local) {
    localLabel.prepend(document.createTextNode(' Open local data '));
    select.addEventListener('change', chooseLocalSource);
    fileInput.addEventListener('change', async () => {
      const format = select.value;
      const selected = Array.from(fileInput.files);
      const id = ++request;
      try {
        if (!selected.length) return;
        const files = paths[format].map(path => {
          const name = path.split('/').at(-1);
          const file = paths[format].length === 1 && selected.length === 1
            ? selected[0] : selected.find(candidate => candidate.name.toLowerCase() === name);
          if (!file || !file.name.toLowerCase().endsWith(`.${format}`)) throw new Error(`Select ${name}`);
          checkedSize(file.size, file.name);
          return {blob: file, modified: file.lastModified};
        });
        const payload = await parse(format, files);
        if (id === request) render(payload);
      } catch (error) {
        if (id === request) showError(error);
      } finally {
        if (id === request) fileInput.value = '';
      }
    });
    chooseLocalSource();
  } else {
    select.addEventListener('change', refresh);
    status.textContent = 'Loading dashboard data…';
    refresh();
  }
})();
