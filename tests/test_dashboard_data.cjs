const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {test} = require('node:test');
const vm = require('node:vm');

const browser = path.join(__dirname, '../plugins/server/server/browser');
const XLSX = require(path.join(browser, 'xlsx.mini.min.js'));
const script = fs.readFileSync(path.join(browser, 'dashboard-data.js'), 'utf8');
const dataset = {key: 'sales', columns: ['code', 'revenue'], types: {revenue: 'number'}, sheet: 'Sales'};
const config = {primary: 'json', formats: ['json', 'xlsx', 'csv'], datasets: [dataset]};

function open({protocol = 'https:', fetch, settings = config}) {
  const elements = {};
  const timers = new Map();
  const rendered = [];
  let sequence = 0;
  const document = {
    body: {append() {}},
    querySelector() { return null; },
    createTextNode(text) { return text; },
    createElement(tag) {
      return elements[tag] = {
        append() {}, prepend() {}, setAttribute() {},
        addEventListener(event, listener) { this[event] = listener; },
      };
    },
  };
  vm.runInNewContext(script.replace('/* __RDS_DATA_CONFIG__ */ null', JSON.stringify(settings)), {
    document, location: {protocol, href: 'https://example.test/project/index.html'},
    window: {renderDashboard: payload => rendered.push(payload)}, XLSX, Date, fetch, URL,
    AbortController, AbortSignal, Uint8Array,
    clearTimeout: id => timers.delete(id),
    setTimeout(fn, ms) { assert.equal(ms, 60000); timers.set(++sequence, fn); return sequence; },
  });
  return {elements, timers, rendered};
}

const rows = payload => JSON.parse(JSON.stringify(payload.datasets.sales.rows));
const file = (name, data) => Object.assign(new Blob([data]), {name, lastModified: 1000});
const tick = () => new Promise(resolve => setImmediate(resolve));

function makeWorkbook(sheets) {
  const book = XLSX.utils.book_new();
  for (const [name, table] of Object.entries(sheets)) {
    XLSX.utils.book_append_sheet(book, XLSX.utils.aoa_to_sheet(table), name);
  }
  return XLSX.write(book, {bookType: 'xlsx', type: 'buffer', compression: true});
}

test('hosted dashboard switches among three actual files and polls its chosen source', async () => {
  let revenue = 1250;
  const requested = [];
  const {elements, timers, rendered} = open({fetch: async (source, options) => {
    const url = source.pathname.replace('/project/', './');
    requested.push(url);
    assert.equal(options.cache, 'no-store');
    const content = {
      './data/dashboard.json': () => JSON.stringify({version: 1, generated_at: '2026-01-01T00:00:00Z',
        datasets: {sales: {columns: ['code', 'revenue'], rows: [['001', revenue]]}}}),
      './data/report.xlsx': () => makeWorkbook({Sales: [['revenue', 'code'], [revenue, '001']]}),
      './data/sales.csv': () => `code,revenue\r\n001,${revenue}\r\n`,
    };
    return new Response(content[url](), {headers: {'Last-Modified': 'Thu, 01 Jan 2026 00:00:00 GMT'}});
  }});
  await tick();
  assert.deepEqual(rows(rendered.at(-1)), [['001', 1250]]);
  for (const format of ['xlsx', 'csv']) {
    elements.select.value = format;
    await elements.select.change();
    assert.equal(rendered.at(-1).source_format, format);
    assert.deepEqual(rows(rendered.at(-1)), [['001', 1250]]);
  }
  revenue = 1400;
  assert.equal(timers.size, 1);
  await [...timers.values()][0]();
  assert.deepEqual(rows(rendered.at(-1)), [['001', 1400]]);
  assert.deepEqual(requested, ['./data/dashboard.json', './data/report.xlsx', './data/sales.csv', './data/sales.csv']);
});

test('disk picker reads a local workbook and a UTF-8 CSV, and retains data when headers are wrong', async () => {
  const {elements, rendered} = open({protocol: 'file:', settings: {...config, primary: 'xlsx'}});
  assert.equal(elements.input.accept, '.xlsx');
  elements.input.files = [file('retail.xlsx', makeWorkbook({AnyName: [['code', 'revenue'], ['007', 800]]}))];
  await elements.input.change();
  assert.deepEqual(rows(rendered.at(-1)), [['007', 800]]);
  elements.select.value = 'csv';
  elements.select.change();
  assert.equal(elements.input.accept, '.csv');
  elements.input.files = [file('utf8.csv', '\uFEFFcode,revenue\r\n"Étage, Sud\n002",900\r\n')];
  await elements.input.change();
  assert.deepEqual(rows(rendered.at(-1)), [['Étage, Sud\n002', 900]]);
  elements.input.files = [file('wrong.csv', 'code,profit\r\n007,900\r\n')];
  await elements.input.change();
  assert.equal(rendered.length, 2);
  assert.match(elements.p.textContent, /missing column revenue.*Still showing CSV/);
});

test('multiple datasets map to named Excel worksheets and a complete CSV set', async () => {
  const costs = {...dataset, key: 'costs', sheet: 'Costs'};
  const {elements, rendered} = open({protocol: 'file:', settings: {...config, datasets: [dataset, costs]}});
  elements.select.value = 'xlsx';
  elements.select.change();
  const sheets = {Costs: [['code', 'revenue'], ['B', 100]], Sales: [['code', 'revenue'], ['A', 1000]]};
  elements.input.files = [file('report.xlsx', makeWorkbook(sheets))];
  await elements.input.change();
  assert.equal(rendered[0].datasets.sales.rows[0][1], 1000);
  assert.equal(rendered[0].datasets.costs.rows[0][1], 100);
  elements.select.value = 'csv';
  elements.select.change();
  assert.equal(elements.input.multiple, true);
  const sales = file('sales.csv', 'code,revenue\nA,50\n');
  elements.input.files = [sales];
  await elements.input.change();
  assert.match(elements.p.textContent, /Select costs.csv/);
  assert.equal(rendered.length, 1);
  elements.input.files = [file('costs.csv', 'code,revenue\nB,25\n'), sales];
  await elements.input.change();
  assert.equal(rendered[1].datasets.sales.rows[0][1], 50);
  assert.equal(rendered[1].datasets.costs.rows[0][1], 25);
});
