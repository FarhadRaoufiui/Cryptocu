
const $ = (id) => document.getElementById(id);
const LABEL = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی / بدون روند مشخص" };

fetch("/api/v1/symbols").then(r => r.json()).then(list => {
  const dl = $("syms");
  list.forEach(s => { const o = document.createElement("option"); o.value = s.replace(/USDT$/, ""); dl.appendChild(o); });
});

function fmt(n) { return Number(n).toLocaleString("en-US", { maximumFractionDigits: n < 1 ? 6 : 2 }); }

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function render(d, out) {
  out.replaceChildren();

  const top = el("div", "card verdict");
  const left = el("div");
  left.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")), el("div", "price", "قیمت: " + fmt(d.price) + " USDT"));
  const b = el("div", "badge " + d.verdict, LABEL[d.verdict]);
  top.append(left, b);
  out.append(top);

  const sc = el("div", "card");
  sc.append(el("div", "", "امتیاز: " + d.score + " از " + d.max_score + " (مثبت = صعودی، منفی = نزولی)"));
  const ul = el("ul");
  d.reasons.forEach(r => {
    const li = el("li");
    li.append(el("span", "", r.text), el("span", r.points > 0 ? "p-pos" : r.points < 0 ? "p-neg" : "p-zero", (r.points > 0 ? "+" : "") + r.points));
    ul.append(li);
  });
  sc.append(ul);
  out.append(sc);

  const lv = el("div", "card levels");
  [["تنکان", d.levels.tenkan], ["کیجون", d.levels.kijun], ["لبه‌ی بالای ابر", d.levels.cloud_top], ["لبه‌ی پایین ابر", d.levels.cloud_bottom]]
    .forEach(([k, v]) => { const x = el("div", "", k + ": "); x.append(el("b", "", fmt(v))); lv.append(x); });
  out.append(lv);

  const ch = el("div", "card");
  const cv = el("canvas"); ch.append(cv);
  const lg = el("div", "legend");
  [["قیمت", "#e6eaf2"], ["تنکان", "#38bdf8"], ["کیجون", "#f472b6"], ["ابر", "#22c55e"]].forEach(([k, c]) => {
    const s = el("span", "", "● " + k); s.style.color = c; lg.append(s);
  });
  ch.append(lg); out.append(ch);
  draw(cv, d.chart);
  if (d.final) renderNews(d, out);
}

const NEWS_LABEL = { positive: "مثبت", negative: "منفی", neutral: "خنثی", no_news: "خبری یافت نشد" };

function renderNews(d, out) {
  const f = d.final, n = d.news, s = n.summary;

  const fin = el("div", "card final");
  fin.append(el("h2", "", "ارزیابی نهایی (۷۰٪ ایچیموکو + ۳۰٪ اخبار)"));
  const row = el("div", "verdict");
  row.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")), el("div", "badge " + f.verdict, LABEL[f.verdict]));
  fin.append(row);
  const bar = el("div", "bar"); const mark = el("i");
  mark.style.left = Math.max(0, Math.min(100, (f.score + 1) * 50)) + "%"; bar.append(mark); fin.append(bar);
  const bl = el("div", "barlbl"); bl.append(el("span", "", "نزولی (−۱)"), el("span", "", "امتیاز: " + f.score.toFixed(2)), el("span", "", "صعودی (+۱)")); fin.append(bl);
  const sum = el("div", "", "ایچیموکو: " + LABEL[d.ichimoku_verdict] + " (" + d.score + " از " + d.max_score + ") · اخبار: " + NEWS_LABEL[s.label] +
    " (" + s.pos + " مثبت، " + s.neg + " منفی، " + s.neutral + " خنثی)");
  sum.style.cssText = "font-size:13px;margin-top:10px;color:var(--mut)"; fin.append(sum);
  if (f.agree === false) fin.append(el("div", "warn", "⚠ اخبار و ایچیموکو با هم هم‌جهت نیستند؛ اطمینان به این نتیجه کمتر است."));
  if (f.agree === true) fin.append(el("div", "warn", "اخبار و ایچیموکو هم‌جهت‌اند."));
  if (n.error) fin.append(el("div", "warn", n.error));
  out.prepend(fin);

  const nc = el("div", "card");
  nc.append(el("div", "", "اخبار ۷ روز اخیر (" + n.items.length + ")"));
  nc.firstChild.style.marginBottom = "8px";
  if (!n.items.length) nc.append(el("div", "note", "خبری پیدا نشد."));
  n.items.forEach(it => {
    const row = el("div", "ni");
    const tag = el("span", "tag s" + it.sentiment, it.sentiment > 0 ? "مثبت" : it.sentiment < 0 ? "منفی" : "خنثی");
    row.append(tag);
    if (it.link) { const a = el("a", "", it.title); a.href = it.link; a.target = "_blank"; a.rel = "noopener noreferrer"; row.append(a); }
    else row.append(document.createTextNode(it.title));
    const when = it.ts ? new Date(it.ts * 1000).toLocaleDateString("en-GB") : "";
    row.append(el("small", "", [it.source, when].filter(Boolean).join(" · ")));
    nc.append(row);
  });
  nc.append(el("p", "note", "احساس خبرها فقط از روی کلمات کلیدی در تیتر حدس زده می‌شود (نه فهم واقعی متن) و دقتش آزمایش نشده است."));
  out.append(nc);
}

function draw(cv, c) {
  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.scale(dpr, dpr);
  const all = [].concat(c.close, c.tenkan, c.kijun, c.span_a, c.span_b).filter(v => v !== null);
  let lo = Math.min(...all), hi = Math.max(...all);
  const pad = (hi - lo) * 0.05 || 1; lo -= pad; hi += pad;
  const n = c.close.length;
  const x = (i) => 8 + (W - 16) * i / (n - 1);
  const y = (v) => H - 8 - (H - 16) * (v - lo) / (hi - lo);

  // cloud (fill between span_a and span_b where both exist)
  for (let i = 0; i < n - 1; i++) {
    const a0 = c.span_a[i], b0 = c.span_b[i], a1 = c.span_a[i + 1], b1 = c.span_b[i + 1];
    if ([a0, b0, a1, b1].some(v => v === null)) continue;
    g.fillStyle = (a0 + a1 >= b0 + b1) ? "rgba(34,197,94,.22)" : "rgba(239,68,68,.22)";
    g.beginPath(); g.moveTo(x(i), y(a0)); g.lineTo(x(i + 1), y(a1)); g.lineTo(x(i + 1), y(b1)); g.lineTo(x(i), y(b0)); g.closePath(); g.fill();
  }
  const line = (arr, color, w) => {
    g.strokeStyle = color; g.lineWidth = w; g.beginPath(); let on = false;
    arr.forEach((v, i) => { if (v === null) { on = false; return; } on ? g.lineTo(x(i), y(v)) : g.moveTo(x(i), y(v)); on = true; });
    g.stroke();
  };
  line(c.tenkan, "#38bdf8", 1.3); line(c.kijun, "#f472b6", 1.3); line(c.close, "#e6eaf2", 2);
}

const BIAS_FA = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی" };

function renderPatterns(d, out) {
  out.replaceChildren();
  const top = el("div", "card verdict");
  top.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")), el("div", "price", "قیمت: " + fmt(d.price) + " USDT"));
  out.append(top);

  const ch = el("div", "card");
  const cv = el("canvas"); ch.append(cv);
  const lg = el("div", "legend");
  lg.append(el("span", "", "▲ الگوی صعودی (زیر کندل)"), el("span", "", "▼ الگوی نزولی (روی کندل)"), el("span", "", "● خنثی"));
  ch.append(lg); out.append(ch);
  drawPatterns(cv, d.candles, d.patterns);

  const list = el("div", "card");
  list.append(el("div", "", "الگوهای ۶۰ روز اخیر (" + d.patterns.length + ")"));
  list.firstChild.style.marginBottom = "8px";
  if (!d.patterns.length) list.append(el("div", "note", "در ۶۰ روز اخیر هیچ الگوی کندلی تشخیص داده نشد."));
  d.patterns.slice().reverse().forEach(p => {
    const row = el("div", "ni");
    row.append(el("span", "tag s" + (p.bias === "bullish" ? "1" : p.bias === "bearish" ? "-1" : "0"), BIAS_FA[p.bias]));
    row.append(document.createTextNode(p.fa + "  "));
    const when = new Date(p.t * 1000).toLocaleDateString("en-GB");
    row.append(el("small", "", when + " · " + (p.days_ago === 0 ? "امروز" : p.days_ago + " روز قبل") + " · " + p.en));
    list.append(row);
  });
  list.append(el("p", "note", "قواعد تشخیص تقریبی‌اند. در backtest روزانه، این الگوها روی داده‌ی والکس سیگنال مفیدی نشان ندادند (بخش مستند الگوها را ببینید)."));
  out.append(list);
}

function drawPatterns(cv, cs, pats) {
  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.scale(dpr, dpr);
  const n = cs.length;
  let lo = Math.min(...cs.map(c => c.l)), hi = Math.max(...cs.map(c => c.h));
  const pad = (hi - lo) * 0.12 || 1; lo -= pad; hi += pad;
  const cw = (W - 16) / n;
  const x = (i) => 8 + cw * (i + 0.5);
  const y = (v) => H - 8 - (H - 16) * (v - lo) / (hi - lo);
  const up = "#22c55e", down = "#ef4444";

  cs.forEach((c, i) => {
    const col = c.c >= c.o ? up : down;
    g.strokeStyle = col; g.lineWidth = 1;
    g.beginPath(); g.moveTo(x(i), y(c.h)); g.lineTo(x(i), y(c.l)); g.stroke();
    const top = y(Math.max(c.o, c.c)), bot = y(Math.min(c.o, c.c));
    g.fillStyle = col;
    g.fillRect(x(i) - Math.max(1, cw * 0.3), top, Math.max(2, cw * 0.6), Math.max(1, bot - top));
  });

  const perIdx = {};
  pats.forEach(p => {
    const c = cs[p.x];
    if (!c) return;
    const k = perIdx[p.x] = (perIdx[p.x] || 0) + 1;
    const cx = x(p.x);
    const color = p.bias === "bullish" ? up : p.bias === "bearish" ? down : "#f59e0b";
    const lift = 14 * k;
    g.strokeStyle = color; g.fillStyle = color; g.lineWidth = 1.5;
    g.strokeRect(cx - cw / 2 - 2, y(c.h) - 4, cw + 4, y(c.l) - y(c.h) + 8);
    g.beginPath();
    if (p.bias === "bullish") {
      const ty = y(c.l) + 6 + lift;
      g.moveTo(cx, ty - 7); g.lineTo(cx - 5, ty); g.lineTo(cx + 5, ty); g.closePath(); g.fill();
      g.font = "11px Tahoma, sans-serif"; g.textAlign = "center"; g.fillText(p.fa, cx, ty + 12);
    } else {
      const ty = y(c.h) - 6 - lift;
      g.moveTo(cx, ty + 7); g.lineTo(cx - 5, ty); g.lineTo(cx + 5, ty); g.closePath(); g.fill();
      g.font = "11px Tahoma, sans-serif"; g.textAlign = "center"; g.fillText(p.fa, cx, ty - 6);
    }
  });
}

function renderForecast(d, out) {
  out.replaceChildren();
  const last = d.bands[d.bands.length - 1];
  const chg = (v) => (100 * (v / d.price - 1)).toFixed(1) + "%";
  const top = el("div", "card verdict");
  top.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")), el("div", "price", "قیمت امروز: " + fmt(d.price) + " USDT"));
  out.append(top);

  const ch = el("div", "card");
  const cv = el("canvas"); ch.append(cv);
  const lg = el("div", "legend");
  lg.append(el("span", "", "● قیمت گذشته"), el("span", "", "● میانه‌ی پیش‌بینی"), el("span", "", "▮ بازه‌ی ۸۰٪ (p10 تا p90)"));
  lg.children[0].style.color = "#e6eaf2"; lg.children[1].style.color = "#38bdf8"; lg.children[2].style.color = "rgba(56,189,248,.35)";
  ch.append(lg); out.append(ch);
  drawForecast(cv, d);

  const sum = el("div", "card");
  sum.append(el("div", "", "پیش‌بینی روز ۷ام:"));
  const ul = el("ul"); ul.style.marginTop = "8px";
  [["بازه‌ی پایین (p10)", fmt(last.p10), chg(last.p10)],
   ["میانه (p50)", fmt(last.p50), chg(last.p50)],
   ["بازه‌ی بالا (p90)", fmt(last.p90), chg(last.p90)]].forEach(([k, v, c]) => {
    const li = el("li"); li.append(el("span", "", k), el("span", "", v + "  (" + c + ")")); ul.append(li);
  });
  sum.append(ul);
  out.append(sum);

  const cal = d.calibration;
  const warn = el("div", "card");
  warn.append(el("div", "", "صحت این روش روی داده‌ی گذشته‌ی همین نماد:"));
  warn.append(el("div", "note", "بازه‌ی ۸۰٪ در " + cal.coverage_pct.toFixed(0) + "٪ موارد واقعاً شامل قیمت بعدی بوده است (هدف ۸۰٪). " +
    "جهت میانه در " + cal.direction_pct.toFixed(0) + "٪ موارد درست بوده است (شانس تصادفی ۵۰٪)."));
  warn.append(el("p", "note", "این یک محدوده‌ی احتمالی بر پایه‌ی نوسان گذشته است، نه پیش‌بینی جهت. میانه تقریباً همان قیمت امروز است، چون فرض کرده‌ایم روند ادامه نمی‌یابد. توصیه‌ی معامله نیست."));
  out.append(warn);
}

function drawForecast(cv, d) {
  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.scale(dpr, dpr);
  const hc = d.history.close, nb = d.bands.length;
  const all = hc.concat(d.bands.flatMap(b => [b.p10, b.p90]));
  let lo = Math.min(...all), hi = Math.max(...all);
  const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
  const total = hc.length + nb;
  const x = (i) => 8 + (W - 16) * i / (total - 1);
  const y = (v) => H - 8 - (H - 16) * (v - lo) / (hi - lo);
  const start = hc.length - 1;

  g.fillStyle = "rgba(56,189,248,.2)";
  g.beginPath();
  g.moveTo(x(start), y(d.price));
  d.bands.forEach((b, k) => g.lineTo(x(start + k + 1), y(b.p90)));
  for (let k = nb - 1; k >= 0; k--) g.lineTo(x(start + k + 1), y(d.bands[k].p10));
  g.closePath(); g.fill();

  g.strokeStyle = "#e6eaf2"; g.lineWidth = 2; g.beginPath();
  hc.forEach((v, i) => (i ? g.lineTo(x(i), y(v)) : g.moveTo(x(i), y(v))));
  g.stroke();

  g.strokeStyle = "#38bdf8"; g.lineWidth = 2; g.setLineDash([6, 4]); g.beginPath();
  g.moveTo(x(start), y(d.price));
  d.bands.forEach((b, k) => g.lineTo(x(start + k + 1), y(b.p50)));
  g.stroke(); g.setLineDash([]);
}

let manual = [];   // user-drawn segments: {a:{i,p}, b:{i,p}}
let tlView = null; // last drawn chart state, for click → (index, price) mapping

function renderLines(d, out) {
  out.replaceChildren();
  manual = [];
  const top = el("div", "card verdict");
  top.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")), el("div", "price", "قیمت: " + fmt(d.price) + " USDT"));
  out.append(top);

  const ch = el("div", "card");
  const cv = el("canvas"); cv.style.cursor = "crosshair"; cv.style.height = "340px"; ch.append(cv);
  const lg = el("div", "legend");
  const legend = [["کندل‌ها", "#e6eaf2"], ["خط روند حمایت", "#22c55e"], ["خط روند مقاومت", "#ef4444"], ["کانال", "#f59e0b"], ["خط دستی", "#38bdf8"]];
  legend.forEach(([k, c]) => { const s = el("span", "", "● " + k); s.style.color = c; lg.append(s); });
  const clr = el("button", "", "پاک کردن خطوط دستی");
  clr.style.cssText = "padding:4px 10px;font-size:12px;margin-right:auto;";
  clr.type = "button";
  clr.addEventListener("click", () => { manual = []; redrawLines(cv, d); });
  lg.append(clr);
  ch.append(lg); out.append(ch);
  cv.addEventListener("click", (ev) => {
    const r = cv.getBoundingClientRect();
    const px = ev.clientX - r.left, py = ev.clientY - r.top;
    const pt = tlView.toData(px, py);
    const last = manual[manual.length - 1];
    if (!last || last.b) manual.push({ a: pt, b: null });
    else last.b = pt;
    redrawLines(cv, d);
  });
  redrawLines(cv, d);

  const list = el("div", "card");
  list.append(el("div", "", "خطوط خودکار (" + d.lines.length + ")"));
  list.firstChild.style.marginBottom = "8px";
  if (!d.lines.length) list.append(el("div", "note", "در ۱۲۰ روز اخیر خط روند معتبری پیدا نشد (نقطه‌های محوری کافی نیستند یا خط خیلی از قیمت فاصله دارد)."));
  const KIND = { support: "خط روند حمایت (صعودی)", resistance: "خط روند مقاومت" };
  d.lines.forEach(l => {
    const row = el("div", "ni");
    const brk = l.broken ? (l.broken === "below" ? " · شکسته‌شده به پایین" : " · شکسته‌شده به بالا") : " · دست‌نخورده";
    row.append(document.createTextNode(KIND[l.kind] + brk));
    row.append(el("small", "", "شیب: " + l.slope_pct_per_day.toFixed(2) + "٪ در روز · کانال موازی هم رسم شده است"));
    list.append(row);
  });
  list.append(el("p", "note", "خطوط خودکار از نقاط محوری (سقف و کف‌های تأییدشده) ساخته می‌شوند. برای رسم دستی، دو نقطه روی نمودار کلیک کن؛ خط آبی ساخته می‌شود. شکستن خط صرفاً به معنی وضعیت آخرین کندل است، نه سیگنال معاملاتی."));
  out.append(list);
}

function redrawLines(cv, d) {
  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cs = d.candles, n = cs.length;
  let lo = Math.min(...cs.map(c => c.l)), hi = Math.max(...cs.map(c => c.h));
  const all = [lo, hi];
  d.lines.forEach(l => { all.push(l.channel[0][1], l.channel[1][1], l.trend[0][1], l.trend[1][1]); });
  lo = Math.min(...all); hi = Math.max(...all);
  const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
  const cw = (W - 16) / n;
  const x = (i) => 8 + cw * (i + 0.5);
  const y = (v) => H - 8 - (H - 16) * (v - lo) / (hi - lo);
  const xi = (px) => (px - 8) / cw - 0.5;
  const pv = (py) => lo + (H - 8 - py) / (H - 16) * (hi - lo);
  tlView = { toData: (px, py) => ({ i: xi(px), p: pv(py) }) };

  cs.forEach((c, i) => {
    const col = c.c >= c.o ? "#22c55e" : "#ef4444";
    g.strokeStyle = col; g.fillStyle = col; g.lineWidth = 1;
    g.beginPath(); g.moveTo(x(i), y(c.h)); g.lineTo(x(i), y(c.l)); g.stroke();
    const top = y(Math.max(c.o, c.c)), bot = y(Math.min(c.o, c.c));
    g.fillRect(x(i) - Math.max(1, cw * 0.3), top, Math.max(2, cw * 0.6), Math.max(1, bot - top));
  });

  const seg = (a, b, color, dash, width) => {
    g.strokeStyle = color; g.lineWidth = width; g.setLineDash(dash || []);
    g.beginPath(); g.moveTo(x(a[0]), y(a[1])); g.lineTo(x(b[0]), y(b[1])); g.stroke(); g.setLineDash([]);
  };
  d.lines.forEach(l => {
    const trendColor = l.kind === "support" ? "#22c55e" : "#ef4444";
    seg(l.channel[0], l.channel[1], "#f59e0b", [5, 4], 1.2);
    seg(l.trend[0], l.trend[1], trendColor, [], 2);
  });
  manual.forEach(m => {
    if (!m.b) return;
    seg([m.a.i, m.a.p], [m.b.i, m.b.p], "#38bdf8", [], 2);
  });
}

const OPTS = {
  ich:  { label: "تحلیل ایچیموکو",       url: "/api/v1/analyze",      fn: render },
  news: { label: "بررسی با اخبار",        url: "/api/v1/analyze-news", fn: render, wide: true },
  pat:  { label: "الگوی کندلی",           url: "/api/v1/patterns",     fn: renderPatterns },
  fc:   { label: "پیش‌بینی ۷ روز آینده",  url: "/api/v1/forecast",     fn: renderForecast },
  tl:   { label: "خط روند و کانال",       url: "/api/v1/lines",        fn: renderLines, wide: true },
};

const optBoxes = () => [...document.querySelectorAll("input[name=opt]")];
$("all").addEventListener("change", (e) => optBoxes().forEach(b => b.checked = e.target.checked));
optBoxes().forEach(b => b.addEventListener("change", () => {
  $("all").checked = optBoxes().every(x => x.checked);
}));

$("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const q = $("q").value.trim(); if (!q) return;
  const picked = optBoxes().filter(b => b.checked).map(b => b.value);
  const host = $("sections"); host.replaceChildren();
  if (!picked.length) { host.append(el("div", "card err", "حداقل یک گزینه را تیک بزن.")); return; }
  // the news option already includes the Ichimoku verdict, so skip the plain one
  const list = picked.includes("news") ? picked.filter(k => k !== "ich") : picked;
  $("go").disabled = true;
  await Promise.all(list.map(async (key) => {
    const cfg = OPTS[key];
    const sec = el("section", "sec" + (cfg.wide ? " wide" : ""));
    sec.append(el("div", "card", cfg.label + ": در حال دریافت…"));
    host.append(sec);
    try {
      const r = await fetch(cfg.url + "?symbol=" + encodeURIComponent(q));
      const d = await r.json();
      if (!r.ok) sec.replaceChildren(el("div", "card err", cfg.label + ": " + (d.error || "خطا")));
      else cfg.fn(d, sec);
    } catch {
      sec.replaceChildren(el("div", "card err", cfg.label + ": ارتباط با برنامه برقرار نشد."));
    }
  }));
  $("go").disabled = false;
});
