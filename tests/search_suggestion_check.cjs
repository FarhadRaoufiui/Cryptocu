// Exercise the actual search and analysis functions with Node's built-in VM.
// No browser, network, or third-party JavaScript packages are required.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../src/wallex_bot/static/js/app.js'), 'utf8');
function section(start, end) {
  const a = source.indexOf(start), b = source.indexOf(end, a);
  assert(a >= 0 && b > a, `Missing JS section: ${start}`);
  return source.slice(a, b);
}
function element() {
  return {dataset: {}, children: [], hidden: false,
    append(...items) { this.children.push(...items); this.firstChild = this.children[0]; },
    replaceChildren(...items) { this.children = items; this.firstChild = items[0]; },
    addEventListener(name, fn) { this[name] = fn; }};
}

async function main() {
  const input = {value: 'btc'}, suggestions = element(), calls = [], chips = ['ETH'];
  let addCount = 0;
  const form = element();
  const context = {
    $: id => ({q: input, coinSuggestions: suggestions, f: form})[id],
    el: () => element(), coinLogo: () => element(),
    coinCatalog: [{base: 'BTC', symbol: 'BTCUSDT', fa: 'بیت‌کوین'}],
    normCoin: x => x, selected: chips,
    addCoin: () => { addCount++; },
    analyzeCoins: (...args) => calls.push(args),
  };
  vm.runInNewContext(section('function renderCoinSuggestions()', '\n$("q").addEventListener("input"'), context);
  context.renderCoinSuggestions();
  assert.equal(suggestions.children.length, 1);
  const item = suggestions.children[0];
  let prevented = false;
  item.pointerdown({preventDefault() { prevented = true; }});
  assert(prevented);
  item.click();
  assert.equal(input.value, '');
  assert.equal(suggestions.hidden, true);
  assert.equal(addCount, 0);
  assert.deepEqual(chips, ['ETH']);
  assert.equal(calls.length, 1);
  assert.deepEqual(Array.from(calls[0][0]), ['BTC']);
  assert.equal(calls[0][1], true);

  // A regular submit continues to add typed coins and analyze the selected chips.
  vm.runInNewContext(section('$("f").addEventListener("submit"', '\nlet analysisRequest ='), context);
  form.submit({preventDefault() {}});
  assert.equal(addCount, 1);
  assert.deepEqual(Array.from(calls[1][0]), ['ETH']);
  assert.equal(calls[1][1], undefined);

  const host = element(), go = {disabled: false}, urls = [];
  const analysisContext = {
    $: id => ({sections: host, go, tf: {value: '1D'}, newsCount: {value: '15'},
               newsSources: {dataset: {loaded: 'ETH'}}})[id],
    el: () => element(), appliedOptions: new Set(['news']),
    document: {querySelectorAll: () => [{value: 'ETH source'}]},
    OPTS: {news: {url: '/news', label: 'news'}},
    ichQuery: () => '', feedQuery: () => '', encodeURIComponent,
    fetch: async url => { urls.push(new URL(url, 'https://example.test')); return {ok: false, json: async () => ({})}; },
  };
  vm.runInNewContext(section('let analysisRequest =', '\nfunction fmtVol('), analysisContext);
  await analysisContext.analyzeCoins(['BTC'], true);
  assert.equal(urls[0].searchParams.get('symbol'), 'BTCUSDT');
  assert.equal(urls[0].searchParams.has('sources'), false);
  await analysisContext.analyzeCoins(['ETH'], true);
  assert.equal(urls[1].searchParams.get('sources'), 'ETH source');
  await analysisContext.analyzeCoins(['BTC']);
  assert.equal(urls[2].searchParams.get('sources'), 'ETH source'); // unchanged manual flow
  assert.equal(go.disabled, false);

  // An older response must not re-enable the button while a newer analysis runs.
  const pending = [];
  analysisContext.fetch = () => new Promise(resolve => pending.push(resolve));
  const first = analysisContext.analyzeCoins(['BTC'], true);
  const second = analysisContext.analyzeCoins(['ETH'], true);
  pending[0]({ok: false, json: async () => ({})});
  await first;
  assert.equal(go.disabled, true);
  pending[1]({ok: false, json: async () => ({})});
  await second;
  assert.equal(go.disabled, false);

  analysisContext.appliedOptions.clear();
  await analysisContext.analyzeCoins(['BTC'], true);
  assert.equal(pending.length, 2); // no API request without any selected filter
  assert.equal(go.disabled, false);
}
main().catch(error => { console.error(error); process.exitCode = 1; });
