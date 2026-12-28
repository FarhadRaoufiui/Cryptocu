const $ = (id) => document.getElementById(id);
const LABEL = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی / بدون روند مشخص" };

function loadLandingSummary() {
  fetch("/api/v1/landing-summary").then(r => {
    if (!r.ok) throw new Error("landing summary unavailable");
    return r.json();
  }).then(d => {
    const renderVolume = (id, rows) => {
      const out = $(id); out.replaceChildren();
      if (!rows.length) {
        out.append(el("span", "note", d.volume_error || "سفارش قابل نمایش در دسترس نیست."));
        return;
      }
      rows.forEach((x, i) => {
        const card = el("div", "report-item");
        card.append(el("b", "", (i + 1) + ". " + (x.fa || x.base)));
        card.append(el("small", "", x.symbol + " · " + fmt(x.volume) + " USDT"));
        out.append(card);
      });
    };
    renderVolume("buyVolume", d.buy_volume || []);
    renderVolume("sellVolume", d.sell_volume || []);
    const news = $("macroHeadlines"); news.replaceChildren();
    if (!(d.headlines || []).length) news.append(el("span", "note", "خبری در دسترس نیست."));
    (d.headlines || []).slice(0, 4).forEach(x => {
      const card = el("a", "news-card", x.title || "خبر بدون عنوان");
      card.href = x.link || "#"; card.target = "_blank"; card.rel = "noopener noreferrer";
      card.append(el("small", "", x.source || "منبع نامشخص")); news.append(card);
    });
  }).catch(() => {
    ["buyVolume", "sellVolume", "macroHeadlines"].forEach(id => { $(id).textContent = "گزارش فعلاً در دسترس نیست."; });
  });
}
loadLandingSummary();

let coinCatalog = [];
fetch("/api/v1/symbols-meta").then(r => r.json()).then(list => {
  coinCatalog = list;
}).catch(() => { coinCatalog = []; });

function fmt(n) { return Number(n).toLocaleString("en-US", { maximumFractionDigits: n < 1 ? 6 : 2 }); }

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

// Entry / exit plan (trade_plan.py). `plan` is null when there is no direction.
function planLines(plan) {
  const down = plan.direction === "down";
  const fp = (v) => fmtPrice(v);
  const lines = [
    [down ? "نقطه‌ی ورود (فروش)" : "نقطه‌ی ورود (خرید)", fp(plan.entry) + (plan.entry_kind === "limit" ? " · سفارش حد (منتظر رسیدن به سطح)" : " · قیمت فعلی"), ""],
    [down ? "هدف (خروج با سود)" : "هدف (خروج با سود)", plan.target == null ? "جای مشخصی تا هدف نیست" : fp(plan.target) + " (" + signedPct(plan.target_pct) + ")", down ? "down" : "up"],
  ];
  if (plan.target2 != null) lines.push(["هدف دوم", fp(plan.target2) + " (" + signedPct(plan.target2_pct) + ")", down ? "down" : "up"]);
  lines.push(["حد ضرر (خروج با زیان)", fp(plan.stop) + " (" + signedPct(plan.stop_pct) + ")", down ? "up" : "down"]);
  if (plan.rr != null) lines.push(["نسبت سود به زیان", plan.rr.toFixed(1) + " به ۱", ""]);
  return lines;
}

// "Why is this coin in the list?" dialog. `x` is a screen row or portfolio position
// (needs x.explain; portfolio positions also carry x.pick_reason).
function showWhy(x, down) {
  let dlg = $("whyDialog");
  if (!dlg) {
    dlg = el("dialog", "why"); dlg.id = "whyDialog";
    dlg.addEventListener("click", (ev) => { if (ev.target === dlg) dlg.close(); });
    document.body.append(dlg);
  }
  dlg.replaceChildren();
  const e = x.explain;
  const head = el("div", "whyhead");
  head.append(el("b", "", "چرا " + x.base + (x.fa ? " · " + x.fa : "") + " در فهرست است؟"));
  const close = el("button", "btn-sm", "بستن"); close.type = "button";
  close.addEventListener("click", () => dlg.close());
  head.append(close);
  dlg.append(head);
  if (!e) { dlg.append(el("div", "note", "توضیحی برای این ردیف در دسترس نیست.")); dlg.showModal(); return; }

  if (x.pick_reason) {
    const c = el("div", "card"); c.append(el("b", "", "چرا در این سبد؟"));
    c.append(el("div", "", x.pick_reason));
    dlg.append(c);
  }
  const sc = el("div", "card");
  sc.append(el("b", "", "فیلترهایی که این ارز از آن‌ها گذشت"));
  e.steps.forEach(s => {
    const row = el("div", "whystep");
    const mark = !s.applied ? "⏭ در این غربال بررسی نمی‌شود" : s.ok ? "✓ قبول" : "✗ رد";
    row.append(el("b", !s.applied ? "" : s.ok ? "up" : "down", s.title + " — " + mark));
    row.append(el("div", "note", s.text));
    sc.append(row);
  });
  dlg.append(sc);

  const ic = el("div", "card");
  ic.append(el("b", "", "جزئیات امتیاز ایچیموکو"));
  e.ichimoku.forEach(r => {
    const row = el("div", "note");
    row.append(el("b", r.points > 0 ? "up" : r.points < 0 ? "down" : "", (r.points > 0 ? "+" : "") + r.points + " "));
    row.append(r.text);
    ic.append(row);
  });
  dlg.append(ic);

  const a = e.advice;
  const ac = el("div", "card");
  ac.append(el("b", "", "نظر ترکیبی (" + (a.direction ? DIR_FA[a.direction] : "خنثی") + " · " + a.agree + " از " + a.methods + " روش هم‌نظر)"));
  a.reasons.forEach(r => ac.append(el("div", "note", r.text)));
  dlg.append(ac);

  dlg.append(el("div", "note", e.rank));
  dlg.append(el("div", "note", "این توضیح آماری و بر پایه‌ی داده‌ی گذشته است، نه توصیه‌ی " + (down ? "فروش" : "خرید") + "."));
  dlg.showModal();
}

function whyButton(x, down) {
  const b = el("button", "btn-sm why-btn", "چرا؟");
  b.type = "button"; b.title = "چرا این ارز در فهرست آمده؟";
  b.addEventListener("click", () => showWhy(x, down));
  return b;
}

function planCell(plan) {
  const td = el("td", "num");
  if (!plan) { td.textContent = "—"; return td; }
  planLines(plan).forEach(([k, v, cls]) => {
    const row = el("div", "note");
    row.append(k + ": ");
    row.append(el("b", cls, v.split(" · ")[0]));
    td.append(row);
  });
  return td;
}

function planCard(plan) {
  const card = el("div", "card");
  card.append(el("div", "", "نقطه‌ی ورود و خروج پیشنهادی"));
  planLines(plan).forEach(([k, v, cls]) => {
    const row = el("div", "");
    row.append(k + ": ");
    row.append(el("b", cls, v));
    card.append(row);
  });
  card.append(el("div", "note", "بر پایه‌ی نزدیک‌ترین حمایت و مقاومت پرایس‌اکشن؛ حد ضرر ۱٪ آن‌سوی سطح است. آماری است، نه توصیه‌ی معامله."));
  return card;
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
  if (d.events && d.events.length) {
    sc.append(el("div", "note", "رویدادهای ایچیموکو (اطلاعاتی، در امتیاز اثر ندارند):"));
    const ev = el("ul");
    d.events.forEach(e => ev.append(el("li", "", e.text)));
    sc.append(ev);
  }
  if (d.probability_up && d.probability_up.probability_up_pct !== null) {
    sc.append(el("div", "note", "احتمال صعود در ۷ روز آینده بر اساس سابقه‌ی همین سیگنال روی همین نماد: " +
      d.probability_up.probability_up_pct.toFixed(0) + "٪ (" + d.probability_up.up_count + " از " +
      d.probability_up.n + " نمونه‌ی گذشته، میانگین‌گیری‌شده با ۵۰٪)."));
  }
  if (d.abstain) {
    sc.append(el("div", "warn", "⚠ قیمت " + d.cloud_distance_pct.toFixed(0) +
      "٪ از ابر ایچیموکو فاصله دارد؛ در داده‌های گذشته سیگنال جهتدار در این حالت قابل اعتماد نبوده، پس این حکم پیش‌بینی جهت نیست."));
  }
  const p = d.params;
  if (ichInputs().some(i => p[i.name] !== Number(i.defaultValue))) {
    sc.append(el("div", "warn", "تنظیمات دلخواه: تنکان (Tenkan) " + p.tenkan + "، کیجون (Kijun) " + p.kijun + "، سنکو B (Senkou B) " + p.senkou_b +
      "، جابه‌جایی (Shift) " + p.shift + ". آستانه‌ی فاصله از ابر فقط با تنظیمات پیش‌فرض سنجیده شده است."));
  }
  out.append(sc);
  if (d.plan) out.append(planCard(d.plan));

  const lv = el("div", "card levels");
  [["تنکان (Tenkan)", d.levels.tenkan], ["کیجون (Kijun)", d.levels.kijun], ["لبه‌ی بالای ابر (Kumo)", d.levels.cloud_top], ["لبه‌ی پایین ابر (Kumo)", d.levels.cloud_bottom]]
    .forEach(([k, v]) => { const x = el("div", "", k + ": "); x.append(el("b", "", fmt(v))); lv.append(x); });
  out.append(lv);

  const ch = el("div", "card");
  const cv = el("canvas"); ch.append(cv);
  const lg = el("div", "legend");
  [["قیمت", "#e6eaf2"], ["تنکان (Tenkan)", "#38bdf8"], ["کیجون (Kijun)", "#f472b6"], ["ابر (Kumo)", "#22c55e"]].forEach(([k, c]) => {
    const s = el("span", "", "● " + k); s.style.color = c; lg.append(s);
  });
  ch.append(lg); out.append(ch);
  draw(cv, d.chart);
  if (d.final) renderNews(d, out);
}

const NEWS_LABEL = { positive: "مثبت", negative: "منفی", neutral: "خنثی", no_news: "خبری یافت نشد" };

// Combined verdict (advice.py): ichimoku, price action, fibonacci, candle patterns and RSI.
const DIR_FA = { up: "صعودی", down: "نزولی" };
function renderAdvice(d, out) {
  out.replaceChildren();
  const top = el("div", "card verdict");
  const left = el("div");
  left.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")), el("div", "price", "قیمت: " + fmtPrice(d.price) + " USDT"));
  const label = d.direction ? DIR_FA[d.direction] : d.abstain ? "بدون جهت (قیمت دور از ابر ایچیموکو)" : "خنثی / بدون جهت مشخص";
  top.append(left, el("div", "badge " + (d.direction === "up" ? "bullish" : d.direction === "down" ? "bearish" : "neutral"), label));
  out.append(top);

  const sc = el("div", "card");
  sc.append(el("div", "", "امتیاز ترکیبی: " + (d.score >= 0 ? "+" : "") + d.score.toFixed(2) +
    " (بازه‌ی −۱ تا ۱؛ مثبت = صعودی) · " + d.agree + " از " + d.methods + " روش هم‌جهت" +
    (d.abstain ? " · جهت به‌دلیل فاصله‌ی زیاد از ابر اعلام نشد" : "")));
  const ul = el("ul");
  d.reasons.forEach(r => {
    const li = el("li");
    const cls = r.vote > 0.2 ? "p-pos" : r.vote < -0.2 ? "p-neg" : "p-zero";
    li.append(el("span", "", r.text), el("span", cls, (r.vote > 0 ? "+" : "") + r.vote.toFixed(2)));
    ul.append(li);
  });
  sc.append(ul);
  sc.append(el("div", "note", "وزن‌ها: ایچیموکو ۲، پرایس‌اکشن ۱٫۵، فیبوناچی ۱٫۵، الگوهای کندلی ۱، RSI ۰٫۵. این وزن‌ها هنوز با بک‌تست تنظیم نشده‌اند؛ آماری است، نه توصیه‌ی معامله."));
  out.append(sc);
  if (d.plan) out.append(planCard(d.plan));
}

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
  if (d.probability_up && d.probability_up.probability_up_pct !== null) {
    const pr = el("div", "", "احتمال صعود در ۷ روز آینده بر اساس سابقه‌ی همین سیگنال: " +
      d.probability_up.probability_up_pct.toFixed(0) + "٪ (" + d.probability_up.up_count + " از " + d.probability_up.n + " نمونه)");
    pr.style.cssText = "font-size:13px;margin-top:6px;color:var(--mut)"; fin.append(pr);
  }
  if (d.abstain) {
    fin.append(el("div", "warn", "⚠ قیمت " + d.cloud_distance_pct.toFixed(0) +
      "٪ از ابر ایچیموکو فاصله دارد؛ در داده‌های گذشته سیگنال جهتدار در این حالت قابل اعتماد نبوده، پس این حکم پیش‌بینی جهت نیست."));
  }
  if (f.agree === false) fin.append(el("div", "warn", "⚠ اخبار و ایچیموکو با هم هم‌جهت نیستند؛ اطمینان به این نتیجه کمتر است."));
  if (f.agree === true) fin.append(el("div", "warn", "اخبار و ایچیموکو هم‌جهت‌اند."));
  if (n.error) fin.append(el("div", "warn", n.error));
  out.prepend(fin);

  const nc = el("div", "card");
  const picked = n.sources && n.sources.length ? " · منابع: " + n.sources.join("، ") : "";
  nc.append(el("div", "", "اخبار ۷ روز اخیر (" + n.items.length + ")" + picked));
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
      g.font = "11px BYekan, Tahoma, sans-serif"; g.textAlign = "center"; g.fillText(p.fa, cx, ty + 12);
    } else {
      const ty = y(c.h) - 6 - lift;
      g.moveTo(cx, ty + 7); g.lineTo(cx - 5, ty); g.lineTo(cx + 5, ty); g.closePath(); g.fill();
      g.font = "11px BYekan, Tahoma, sans-serif"; g.textAlign = "center"; g.fillText(p.fa, cx, ty - 6);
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

function renderPriceAction(d, out) {
  out.replaceChildren();
  const BIAS = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی" };
  const TREND = { up: "روند صعودی (HH + HL)", down: "روند نزولی (LH + LL)", range: "رنج / بدون ساختار مشخص" };
  const st = d.structure;
  const top = el("div", "card verdict");
  top.append(el("div", "sym", d.symbol + (d.name ? " · " + d.name : "")),
             el("div", "price", "قیمت: " + fmt(d.price) + " USDT"),
             el("div", "", "سوگیری پرایس‌اکشن: " + BIAS[d.bias]));
  out.append(top);
  if (d.plan) out.append(planCard(d.plan));

  const ch = el("div", "card");
  const cv = el("canvas"); cv.style.height = "340px"; ch.append(cv);
  const lg = el("div", "legend");
  [["کندل‌ها", "#e6eaf2"], ["سطح حمایت", "#22c55e"], ["سطح مقاومت", "#ef4444"], ["سقف/کف محوری", "#f59e0b"], ["Sweep", "#38bdf8"]]
    .forEach(([k, c]) => { const s = el("span", "", "● " + k); s.style.color = c; lg.append(s); });
  ch.append(lg); out.append(ch);

  const dpr = window.devicePixelRatio || 1;
  const W = cv.clientWidth, H = cv.clientHeight;
  cv.width = W * dpr; cv.height = H * dpr;
  const g = cv.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const cs = d.candles, n = cs.length;
  let lo = Math.min(...cs.map(c => c.l)), hi = Math.max(...cs.map(c => c.h));
  const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad;
  const cw = (W - 16) / n;
  const x = (i) => 8 + cw * (i + 0.5);
  const y = (v) => H - 8 - (H - 16) * (v - lo) / (hi - lo);
  d.levels.forEach(l => {
    if (l.price < lo || l.price > hi) return;
    g.strokeStyle = l.kind === "support" ? "#22c55e" : "#ef4444";
    g.globalAlpha = Math.min(1, 0.3 + 0.2 * l.touches); g.lineWidth = 1 + Math.min(2, l.touches - 1);
    g.setLineDash([6, 4]); g.beginPath(); g.moveTo(8, y(l.price)); g.lineTo(W - 8, y(l.price)); g.stroke();
    g.setLineDash([]); g.globalAlpha = 1;
  });
  cs.forEach((c, i) => {
    const col = c.c >= c.o ? "#22c55e" : "#ef4444";
    g.strokeStyle = col; g.fillStyle = col; g.lineWidth = 1;
    g.beginPath(); g.moveTo(x(i), y(c.h)); g.lineTo(x(i), y(c.l)); g.stroke();
    const t = y(Math.max(c.o, c.c)), b = y(Math.min(c.o, c.c));
    g.fillRect(x(i) - Math.max(1, cw * 0.3), t, Math.max(2, cw * 0.6), Math.max(1, b - t));
  });
  g.fillStyle = "#f59e0b";
  d.swings.forEach(s => { g.beginPath(); g.arc(x(s.i), y(s.price) + (s.kind === "H" ? -6 : 6), 2.5, 0, 7); g.fill(); });
  g.strokeStyle = "#38bdf8"; g.lineWidth = 2;
  d.sweeps.forEach(s => {
    g.beginPath(); g.arc(x(s.i), y(s.kind === "bullish" ? cs[s.i].l : cs[s.i].h) + (s.kind === "bullish" ? 10 : -10), 5, 0, 7); g.stroke();
  });

  const info = el("div", "card");
  const row = (a, b) => { const r = el("div", "ni"); r.append(document.createTextNode(a)); if (b) r.append(el("small", "", b)); info.append(r); };
  row("ساختار بازار: " + TREND[st.trend]);
  if (st.bos) row("شکست ساختار (BOS) " + (st.bos.dir === "up" ? "صعودی" : "نزولی"), "بسته‌شدن آخرین کندل فراتر از " + fmt(st.bos.level) + " در جهت روند");
  if (st.choch) row("تغییر کاراکتر (CHoCH) " + (st.choch.dir === "up" ? "صعودی" : "نزولی"), "بسته‌شدن فراتر از " + fmt(st.choch.level) + " خلاف روند قبلی؛ اولین نشانه‌ی برگشت");
  if (d.nearest_resistance) row("نزدیک‌ترین مقاومت: " + fmt(d.nearest_resistance.price), d.nearest_resistance.touches + " برخورد");
  if (d.nearest_support) row("نزدیک‌ترین حمایت: " + fmt(d.nearest_support.price), d.nearest_support.touches + " برخورد");
  if (!d.sweeps.length) row("Liquidity Sweep در ۱۵ کندل اخیر: ندارد");
  d.sweeps.forEach(s => row("Liquidity Sweep " + (s.kind === "bullish" ? "صعودی (کف شکسته و برگشت)" : "نزولی (سقف شکسته و برگشت)"),
    (cs.length - 1 - s.i) + " کندل پیش · سطح " + fmt(s.level)));
  info.append(el("p", "note", "سقف و کف‌های محوری با پنجره‌ی ۳ کندلی تأیید می‌شوند و به آینده وابسته نیستند. این‌ها توصیف وضعیت قیمت هستند، نه سیگنال خرید و فروش؛ بک‌تست نشده‌اند."));
  out.append(info);
}

const OPTS = {
  ich:  { label: "تحلیل ایچیموکو",       url: "/api/v1/analyze",      fn: render },
  news: { label: "بررسی با اخبار",        url: "/api/v1/analyze-news", fn: render, wide: true },
  pat:  { label: "الگوی کندلی",           url: "/api/v1/patterns",     fn: renderPatterns },
  fc:   { label: "پیش‌بینی ۷ روز آینده",  url: "/api/v1/forecast",     fn: renderForecast },
  tl:   { label: "خط روند و کانال",       url: "/api/v1/lines",        fn: renderLines, wide: true },
  pa:   { label: "پرایس‌اکشن",            url: "/api/v1/price-action", fn: renderPriceAction, wide: true },
  adv:  { label: "نظر ترکیبی",            url: "/api/v1/advice",       fn: renderAdvice, wide: true },
};

const optBoxes = () => [...document.querySelectorAll("input[name=opt]")];
const FILTER_STORAGE_KEY = "wallex-analysis-options-v1";
function savedOptions() {
  const boxes = optBoxes();
  const defaults = boxes.filter(b => b.checked).map(b => b.value);
  try {
    const saved = JSON.parse(localStorage.getItem(FILTER_STORAGE_KEY));
    const allowed = new Set(boxes.map(b => b.value));
    return Array.isArray(saved) && saved.every(v => typeof v === "string" && allowed.has(v))
      ? saved : defaults;
  } catch {
    return defaults;
  }
}
let appliedOptions = new Set(savedOptions());

function syncDraftAll() {
  const boxes = optBoxes();
  const count = boxes.filter(b => b.checked).length;
  $("all").checked = count === boxes.length;
  $("all").indeterminate = count > 0 && count < boxes.length;
}

$("all").addEventListener("change", (e) => {
  optBoxes().forEach(b => b.checked = e.target.checked);
  syncDraftAll();
});
optBoxes().forEach(b => b.addEventListener("change", syncDraftAll));

$("filterOpen").addEventListener("click", () => {
  optBoxes().forEach(b => b.checked = appliedOptions.has(b.value));
  syncDraftAll();
  $("coinSuggestions").hidden = true;
  $("filterDialog").showModal();
});
$("filterSave").addEventListener("click", () => {
  appliedOptions = new Set(optBoxes().filter(b => b.checked).map(b => b.value));
  try { localStorage.setItem(FILTER_STORAGE_KEY, JSON.stringify([...appliedOptions])); } catch { /* In-memory fallback. */ }
  syncIchOpts();
  syncNewsOpts();
  $("filterDialog").close();
});
["filterCancel", "filterClose"].forEach(id => $(id).addEventListener("click", () => $("filterDialog").close()));

const selected = [];   // chosen coins, e.g. ["BTC", "XAUT"]

const ichInputs = () => [...document.querySelectorAll("#ichOpts input")];
const ichQuery = () => ichInputs().map(i => "&" + i.name + "=" + encodeURIComponent(i.value)).join("");
$("ichReset").addEventListener("click", () => ichInputs().forEach(i => i.value = i.defaultValue));
function syncIchOpts() {
  const on = appliedOptions.has("ich") || appliedOptions.has("news");
  $("ichOpts").hidden = !on;
}

function syncNewsOpts() {
  const on = appliedOptions.has("news");
  $("newsOpts").hidden = !on;
  if (on && !$("newsSources").dataset.loaded) loadNewsSources();
}

const feeds = [];   // user-added RSS links, sent with every news request

function feedQuery() { return feeds.length ? "&feeds=" + encodeURIComponent(feeds.join(",")) : ""; }

function renderFeeds() {
  const box = $("feedChips"); box.replaceChildren();
  feeds.forEach((u, idx) => {
    const chip = el("label");
    chip.append(el("span", "", new URL(u).hostname));
    const x = el("button", "", "×");
    x.type = "button";
    x.style.cssText = "padding:0 6px;font-size:14px;background:transparent;color:var(--mut);";
    x.addEventListener("click", () => { feeds.splice(idx, 1); renderFeeds(); loadNewsSources(true); });
    chip.append(x);
    box.append(chip);
  });
}

$("feedAdd").addEventListener("click", () => {
  const u = $("feedUrl").value.trim();
  if (!/^https?:\/\/\S+$/i.test(u)) { alert("لینک باید با http:// یا https:// شروع شود."); return; }
  if (feeds.length >= 3) { alert("حداکثر ۳ لینک."); return; }
  if (!feeds.includes(u)) feeds.push(u);
  $("feedUrl").value = "";
  renderFeeds();
  loadNewsSources(true);
});

async function loadNewsSources(force) {
  const box = $("newsSources");
  const coin = selected[0];
  if (!coin) {
    box.replaceChildren(el("span", "note", "اول یک نماد اضافه کن تا منابع خبری‌اش بارگذاری شود."));
    return;
  }
  if (force) delete box.dataset.loaded;
  box.replaceChildren(el("span", "note", "در حال دریافت منابع خبری…"));
  try {
    const r = await fetch("/api/v1/news-sources?symbol=" + encodeURIComponent(coin + "USDT") + feedQuery());
    const list = await r.json();
    if (!r.ok || !Array.isArray(list)) throw new Error();
    box.replaceChildren();
    box.dataset.loaded = coin;
    const allLab = el("label", "all");
    const allCb = el("input"); allCb.type = "checkbox"; allCb.id = "srcAll";
    allLab.append(allCb, el("span", "", "همه منابع"));
    box.append(allLab);
    const boxes = [];
    list.forEach(s => {
      const lab = el("label");
      const cb = el("input"); cb.type = "checkbox"; cb.value = s.name; cb.dataset.src = "1";
      lab.append(cb, el("span", "", s.name + " (" + s.count + ")"));
      boxes.push(cb); box.append(lab);
    });
    if (!list.length) box.append(el("span", "note", "منبعی پیدا نشد؛ همه‌ی خبرها نمایش داده می‌شود."));
    allCb.addEventListener("change", () => boxes.forEach(b => b.checked = allCb.checked));
    boxes.forEach(b => b.addEventListener("change", () => { allCb.checked = boxes.every(x => x.checked); }));
  } catch {
    box.replaceChildren(el("span", "note", "دریافت فهرست منابع ناموفق بود؛ همه‌ی منابع استفاده می‌شود."));
  }
}

function normCoin(v) { return v.trim().toUpperCase().replace(/[^A-Z0-9]/g, "").replace(/(USDT|TMN)$/, ""); }

function renderChips() {
  const box = $("chips"); box.replaceChildren();
  selected.forEach((c, idx) => {
    const chip = el("label");
    chip.append(el("span", "", c));
    const x = el("button", "", "×");
    x.type = "button";
    x.style.cssText = "padding:0 6px;font-size:14px;background:transparent;color:var(--mut);";
    x.addEventListener("click", () => { selected.splice(idx, 1); renderChips(); });
    chip.append(x);
    box.append(chip);
  });
  const ns = $("newsSources");
  if (!$("newsOpts").hidden && ns.dataset.loaded !== (selected[0] || "")) loadNewsSources();
}

function addCoin() {
  const c = normCoin($("q").value);
  $("q").value = "";
  if (c && !selected.includes(c)) selected.push(c);
  renderChips();
}

function coinLogo(base) {
  const img = el("img", "coin-logo");
  img.src = "https://cdn.jsdelivr.net/gh/atomiclabs/cryptocurrency-icons@master/128/color/" + base.toLowerCase() + ".png";
  img.alt = "";
  img.loading = "lazy";
  img.onerror = () => { img.replaceWith(el("span", "coin-logo-fallback", base.slice(0, 1))); };
  return img;
}

function renderCoinSuggestions() {
  const input = $("q");
  const box = $("coinSuggestions");
  const query = input.value.trim().toLowerCase();
  if (!query) { box.hidden = true; box.replaceChildren(); return; }
  const matches = coinCatalog.filter(x =>
    x.base.toLowerCase().includes(query) || x.symbol.toLowerCase().includes(query) || (x.fa || "").includes(query)
  ).slice(0, 50);
  box.replaceChildren();
  matches.forEach(item => {
    const option = el("button", "coin-suggestion");
    option.type = "button";
    option.dataset.symbol = item.base;
    option.append(coinLogo(item.base), el("span", "coin-suggestion-symbol", item.base),
      el("span", "coin-suggestion-name", item.fa || "نام فارسی ثبت نشده"));
    // Keep the search field from committing its typed text as a chip on pointer selection.
    option.addEventListener("pointerdown", (e) => e.preventDefault());
    option.addEventListener("click", () => {
      input.value = "";
      box.hidden = true;
      analyzeCoins([normCoin(item.base)], true);
    });
    box.append(option);
  });
  box.hidden = !matches.length;
}

$("q").addEventListener("input", renderCoinSuggestions);
$("q").addEventListener("focus", renderCoinSuggestions);
document.addEventListener("click", (e) => {
  if (!e.target.closest(".coin-search")) $("coinSuggestions").hidden = true;
});

$("q").addEventListener("keydown", (e) => {
  if (e.key === "Enter") { e.preventDefault(); addCoin(); }
});
$("q").addEventListener("change", () => {
  // Keyboard focus may be moving into the suggestion list, not leaving the search.
  setTimeout(() => {
    if (!$("coinSuggestions").hidden && document.activeElement.closest(".coin-search")) return;
    addCoin();
  }, 0);
});

$("f").addEventListener("submit", (e) => {
  e.preventDefault();
  addCoin();
  if (!selected.length) return;
  analyzeCoins([...selected]);
});

let analysisRequest = 0;
async function analyzeCoins(coins, fromSuggestion = false) {
  const requestId = ++analysisRequest;
  const picked = [...appliedOptions];
  const host = $("sections"); host.replaceChildren();
  if (!picked.length) {
    $("go").disabled = false;
    host.append(el("div", "card err", "حداقل یک گزینه را تیک بزن."));
    return;
  }
  // the news option already includes the Ichimoku verdict, so skip the plain one
  const list = picked.includes("news") ? picked.filter(k => k !== "ich") : picked;
  const tf = $("tf").value;
  $("go").disabled = true;
  const jobs = [];
  coins.forEach(coin => {
    const block = el("div", "sec wide");
    block.append(el("h2", "", coin + " · " + ({"1":"۱ دقیقه","15":"۱۵ دقیقه","60":"۱ ساعت","240":"۴ ساعت","480":"۸ ساعت","720":"۱۲ ساعت","1D":"۱ روز","2D":"۲ روز","3D":"۳ روز"})[tf]));
    block.firstChild.className = "coin-title";
    const grid = el("div", "cards-grid");
    block.append(grid);
    host.append(block);
    list.forEach(key => {
      const cfg = OPTS[key];
      const sec = el("section", "sec" + (cfg.wide ? " wide" : ""));
      sec.append(el("div", "card", cfg.label + ": در حال دریافت…"));
      grid.append(sec);
      jobs.push((async () => {
        try {
          let url = cfg.url + "?symbol=" + encodeURIComponent(coin + "USDT") + "&resolution=" + encodeURIComponent(tf);
          if (key === "ich" || key === "news") url += ichQuery();
          if (key === "news") {
            url += "&news_count=" + encodeURIComponent($("newsCount").value);
            const sourceMatches = !fromSuggestion || $("newsSources").dataset.loaded === coin;
            const srcs = sourceMatches ? [...document.querySelectorAll("#newsSources input[data-src]:checked")].map(b => b.value) : [];
            if (srcs.length) url += "&sources=" + encodeURIComponent(srcs.join(","));
            url += feedQuery();
          }
          const r = await fetch(url);
          const d = await r.json();
          if (!r.ok) sec.replaceChildren(el("div", "card err", cfg.label + ": " + (d.error || "خطا")));
          else cfg.fn(d, sec);
        } catch {
          sec.replaceChildren(el("div", "card err", cfg.label + ": ارتباط با برنامه برقرار نشد."));
        }
      })());
    });
  });
  await Promise.all(jobs);
  if (requestId === analysisRequest) $("go").disabled = false;
}

function fmtVol(v) {
  if (v >= 1e9) return (v / 1e9).toFixed(2) + "B";
  if (v >= 1e6) return (v / 1e6).toFixed(1) + "M";
  if (v >= 1e3) return (v / 1e3).toFixed(1) + "K";
  return v.toFixed(0);
}
function pct(v) { return v === null || v === undefined ? "—" : (v > 0 ? "+" : "") + v.toFixed(1) + "٪"; }

// Horizon select value: "7" = 7 days, "4h" = 4 hours.
function horizonQuery(value) {
  return value.endsWith("h") ? { hours: value.slice(0, -1) } : { days: value };
}
function horizonText(d) {
  return d.hours != null ? d.hours + " ساعت" : d.days + " روز";
}

async function loadScreen(down) {
  const P = down ? "d" : "u";
  const out = $(down ? "downsideOut" : "upsideOut");
  const busy = el("div", "card", "در حال بررسی همه‌ی ارزهای والکس (حدود ۱۵ ثانیه)…");
  out.replaceChildren(busy);
  const q = new URLSearchParams({ ...horizonQuery($(P + "Days").value), drift: $(P + "Drift").value, filter: $(P + "Filter").value, limit: $(P + "Limit").value });
  let r, d;
  try { r = await fetch((down ? "/api/v1/downside?" : "/api/v1/upside?") + q); d = await r.json(); }
  catch { out.replaceChildren(el("div", "card err", "ارتباط با برنامه برقرار نشد.")); return; }
  if (!r.ok) { out.replaceChildren(el("div", "card err", d.error || "خطا")); return; }

  const card = el("div", "card");
  const title = el("div", "", (down ? "ارزهایی با بیشترین احتمال زیان در " : "ارزهایی با بیشترین احتمال سود در ") + horizonText(d) + " آینده (" + d.rows.length + " از " + d.total + " ارزِ واجد شرط)");
  title.style.marginBottom = "8px";
  card.append(title);
  if (!d.rows.length) {
    card.append(el("div", "note", (down ? "امروز هیچ ارزی همه‌ی شرط‌ها را ندارد (حکم ایچیموکو نزولی و سابقه‌ی نزول‌های همین حکم روی خود آن ارز)." : "امروز هیچ ارزی همه‌ی شرط‌ها را ندارد (حکم ایچیموکو صعودی و سابقه‌ی برنده‌ی همین حکم روی خود آن ارز).")));
  } else {
    const table = el("table", "gtable");
    const head = el("tr");
     ["#", "ارز", "قیمت (USDT)", "قیمت هدف (انتظار پس از " + horizonText(d) + ")", "امتیاز ایچیموکو", "RSI", "پرایس‌اکشن", "نظر ترکیبی", (down ? "سابقه‌ی نزول (" : "سابقه‌ی صعود (") + horizonText(d) + ")", "سقف محتمل (p90)", "میانه‌ی پیش‌بینی", "کف محتمل (p10)", "پتانسیل", "اهرم پیشنهادی", (down ? "ورود/خروج (فروش)" : "ورود و خروج"), ""].forEach((h, k) => {
      head.append(el("th", k >= 2 && k <= 13 ? "num" : "", h));
    });
    table.append(head);
    d.rows.forEach((x, k) => {
      const tr = el("tr");
      tr.append(el("td", "num", String(k + 1)));
      const name = el("td", "");
      const a = el("a", "", x.symbol.replace(/USDT$/, "") + (x.fa ? " · " + x.fa : ""));
      a.href = "#"; a.addEventListener("click", (ev) => { ev.preventDefault(); analyzeFromUpside(x.base); });
      name.append(a); tr.append(name);
      tr.append(el("td", "num", fmt(x.price)));
      const tgt = el("td", x.expected_pct > 0 ? "num up" : x.expected_pct < 0 ? "num down" : "num");
      const tb = el("b", "", targetPrice(x.price, x.expected_pct));
      tgt.append(tb);
      tgt.append(el("div", "note", signedPct(x.expected_pct) + " · بازه " + targetPrice(x.price, x.downside_p10_pct) + " تا " + targetPrice(x.price, x.upside_p90_pct)));
      tr.append(tgt);
      tr.append(el("td", "num", x.score + " از 6"));
      tr.append(el("td", "num", x.rsi == null ? "—" : x.rsi.toFixed(0)));
      const paFa = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی" }[x.pa_bias] || "—";
      const paAligned = x.pa_bias === (down ? "bearish" : "bullish");
      const paContra = x.pa_bias === (down ? "bullish" : "bearish");
      tr.append(el("td", paAligned ? "num up" : paContra ? "num down" : "num", paFa));
      const adv = x.advice || {};
      const advAligned = adv.direction === (down ? "down" : "up");
      const advOpp = adv.direction && !advAligned;
      const advTxt = adv.direction ? DIR_FA[adv.direction] + " · " + adv.agree + "/" + adv.methods : adv.abstain ? "بدون جهت (دور از ابر)" : "خنثی";
      tr.append(el("td", advAligned ? "num up" : advOpp ? "num down" : "num", advTxt));
      tr.append(el("td", "num", x.hist_pct.toFixed(0) + "٪ (" + x.hist_n + " نمونه)" +
        ($(P + "Filter").value === "any" && x.hist_pct <= 50 ? " · بدون لبه" : "")));
      const cls = (v) => v > 0 ? "num up" : v < 0 ? "num down" : "num";
      [x.upside_p90_pct, x.expected_pct, x.downside_p10_pct].forEach(v => {
        const td = el("td", cls(v), pct(v));
        td.append(el("div", "note", "→ " + targetPrice(x.price, v)));
        tr.append(td);
      });
       tr.append(el("td", "num", (x.potential * 100).toFixed(0)));
       tr.append(el("td", "num", (x.leverage || 1) + "x"));
       tr.append(planCell(x.plan));
      const act = el("td", "");
      const btn = el("button", "", "تحلیل");
      btn.type = "button"; btn.style.cssText = "padding:4px 12px;font-size:12px;";
      btn.addEventListener("click", () => analyzeFromUpside(x.base));
      act.append(btn); act.append(whyButton(x, down)); tr.append(act);
      table.append(tr);
    });
    const wrap = el("div", "tablewrap");
    wrap.append(table);
    card.append(wrap);
  }
  card.append(el("p", "note", (down ? "روش (زیان‌آورها، آینه‌ی سودآورها): فقط ارزهایی می‌مانند که حکم ایچیموکوشان نزولی است و همین حکم در گذشته‌ی خود آن ارز در همین افق بیشتر وقت‌ها (بیش از ۵۰٪) به نزول منتهی شده. «پتانسیل» = احتمال سابقه‌ای نزول × درصد فاصله‌ی کف محتمل (p10) تا قیمت امروز؛ اگر کف بالای قیمت امروز باشد صفر است. این هشدار آماری است، نه توصیه‌ی فروش یا شورت. " : "روش: مدت سودآوری را انتخاب کنید (پیش‌فرض ۷ روز). برای هر ارز حکم ایچیموکو (" + (d.hours != null ? "کندل ساعتی" : "کندل روزانه") + ") محاسبه می‌شود؛ فقط ارزهایی می‌مانند که حکمشان صعودی است، قیمت خیلی از ابر دور نیست، و همین حکم در گذشته‌ی خود آن ارز، در همان افق زمانی انتخابی، بیشتر وقت‌ها (بیش از ۵۰٪) به صعود منتهی شده. بعد بازه‌ی همان مدت از نوسان اخیر ارز تخمین زده می‌شود؛ در حالت «روند ادامه یابد» کل بازه به اندازه‌ی روند اخیر ارز جابه‌جا می‌شود، و در حالت «بدون روند» بازه فقط نوسان را نشان می‌دهد و می‌تواند پایین‌تر یا بالاتر از قیمت امروز باشد. «پتانسیل» = احتمال سابقه‌ای × درصد فاصله‌ی سقف محتمل از قیمت امروز؛ اگر سقف زیر قیمت امروز باشد صفر حساب می‌شود. در حالت «همه‌ی صعودی‌ها» شرط سابقه برداشته می‌شود، پس ارزهایی هم می‌آیند که حکم‌شان در گذشته لبه نداشته است؛ این‌ها صرفاً بر اساس نوسان و روند اخیر رتبه‌بندی می‌شوند و قابل‌اعتمادتر نیستند. ") +
    "ترتیب فیلتر در حالت «سخت‌گیرانه»: ایچیموکو (روند)، سپس RSI (" + (down ? "۳۰ تا ۶۰" : "۴۰ تا ۷۰") + ")، سپس پرایس‌اکشن (ساختار قیمت نباید خلاف جهت باشد). " +
    "این یک غربال آماری روی داده‌ی گذشته است، نه پیش‌بینی قطعی؛ارزهای کوچک نوسان بیشتری دارند و ممکن است سقف محتمل محقق نشود. " +
    "در این اجرا " + d.screened + " ارز بررسی شد؛ " + d.errors + " ارز داده‌ی کافی یا معتبر نداشت."));
  out.replaceChildren(card);
}

function loadUpside() { return loadScreen(false); }
function loadDownside() { return loadScreen(true); }

function fmtToman(v) { return v === null || v === undefined ? "—" : Math.round(v).toLocaleString("en-US") + " تومان"; }
function fmtUsdt(v) { return Number(v).toLocaleString("en-US", { maximumFractionDigits: 2 }) + " USDT"; }
function fmtNum(v) { return Number(v).toLocaleString("en-US"); }
function fmtPrice(n) {
  if (n >= 1) return Number(n).toLocaleString("en-US", { maximumFractionDigits: 2 });
  if (n >= 0.001) return Number(n).toLocaleString("en-US", { maximumFractionDigits: 6 });
  return Number(n).toLocaleString("en-US", { maximumSignificantDigits: 3 });
}
function targetPrice(price, pct) { return fmtPrice(price * (1 + pct / 100)); }
function pctCell(cls, price, pctVal) {
  const td = el("td", cls, signedPct(pctVal));
  td.append(el("div", "note", "→ " + targetPrice(price, pctVal)));
  return td;
}
function signedPct(v) { return (v > 0 ? "+" : "") + v.toFixed(1) + "٪"; }

// Wallex spot trade page for BASE/USDT. Format assumed from Wallex's app URLs;
// change this one function if the site uses a different path.
function wallexTradeUrl(base) {
  return "https://wallex.ir/app/trade/" + encodeURIComponent(base) + "-USDT";
}

function pfStat(label, value, sub, cls) {
  const s = el("div", "stat");
  s.append(el("span", "", label));
  s.append(el("b", cls || "", value));
  if (sub) s.append(el("small", "", sub));
  return s;
}

function renderPortfolio(d, out) {
  out.replaceChildren();
  // Budget as the hero of the tab: the number the user typed, large, with its other-currency equivalent.
  const hero = el("div", "budget-hero");
  hero.append(el("div", "bh-label", "مبلغ سرمایه‌ی شما"));
  const big = el("div", "bh-amount");
  if (d.currency === "TMN") {
    big.append(el("span", "bh-number", fmtNum(d.amount)), el("small", "", "تومان"));
    hero.append(big, el("div", "bh-sub", "≈ " + fmtUsdt(d.budget_usdt)));
  } else {
    big.append(el("span", "bh-number", fmtUsdt(d.amount).replace(/ USDT$/, "")), " USDT");
    hero.append(big, el("div", "bh-sub", d.budget_tmn != null ? "≈ " + fmtToman(d.budget_tmn) : ""));
  }
  out.append(hero);

  const head = el("div", "card");
  const stats = el("div", "pstats"); stats.style.margin = "0";
  if (d.usdt_tmn) stats.append(pfStat("نرخ تتر والکس", fmtNum(Math.round(d.usdt_tmn)), "تومان"));
  stats.append(pfStat("مدت نگهداری", horizonText(d), "افق پیش‌بینی"));
  stats.append(pfStat("سیگنال‌های واجد غربال", String(d.total), d.errors ? "خطا یا داده‌ی ناکافی: " + d.errors : "پیش از انتخاب سبد"));
  head.append(stats);
  out.append(head);
  if (d.direction !== "long") {
    out.append(el("div", "card warn", "شورت‌ها فقط سیگنال فرضی بر پایه‌ی بازار اسپات هستند؛ امکان اجرای شورت در والکس تأیید نشده و اهرم، وثیقه، لیکوییدیشن و هزینه‌ها در محاسبات لحاظ نشده‌اند."));
  }

  ["aggressive", "balanced", "low_risk"].forEach(key => out.append(renderPortfolioCard(d, d.portfolios[key])));

  out.append(el("p", "note",
    "روش: برای همه‌ی ارزهای والکس حکم ایچیموکو (" + (d.hours != null ? "کندل ساعتی" : "کندل روزانه") + ") و سابقه‌ی همان حکم در گذشته‌ی خود آن ارز در افق انتخابی حساب می‌شود. " +
    (d.filter === "strict"
      ? "غربال سخت‌گیرانه، RSI و پرایس‌اکشن و سابقه‌ی سیگنال را در جهت هر موقعیت بررسی می‌کند. "
      : "غربال عمومی شرط سابقه‌ی بالای ۵۰٪ ندارد؛ فیلترهای محافظتی سبد همچنان اعمال می‌شوند. ") +
    "درصدهای جدول تغییر قیمت‌اند، نه بازده موقعیت؛ در شورت سود و زیان فرضی خلاف جهت تغییر قیمت است. " +
    "پرریسک: تا ۴ ارز با بیشترین پتانسیل، بدون ذخیره‌ی نقد. منطقی: بهترین نسبت پتانسیل به ریسک، سقف ۲۵٪ برای هر ارز و ۱۰٪ ذخیره. " +
    "کم‌ریسک‌ترین: بالاترین سابقه‌ی برد با کم‌ترین ریسک خلاف جهت، حداکثر ۸ ارز، سقف ۱۵٪ برای هر ارز و ۳۰٪ ذخیره. " +
    "ذخیره به تتر می‌ماند. اندازه‌ی موقعیت‌ها با محدودیت بازار اسپات تقریب زده می‌شود. " +
    "شورت‌ها فرضی‌اند؛ وجود سیگنال به معنی امکان معامله‌ی شورت در والکس نیست. اهرم، وثیقه، لیکوییدیشن و هزینه‌ها لحاظ نشده‌اند. این یک غربال آماری است، نه توصیه‌ی معامله یا تضمین سود."));
}

function renderPortfolioCard(d, p) {
  const card = el("div", "pcard " + p.profile);
  const head = el("div", "phead");
  head.append(el("div", "pname", p.label));
  const badge = el("div", "pbadge " + (p.expected_pct > 0 ? "bullish" : p.expected_pct < 0 ? "bearish" : "neutral"), signedPct(p.expected_pct));
  badge.title = "سود مورد انتظار کل سبد";
  head.append(badge);
  card.append(head);
  card.append(el("div", "pdesc", p.desc));

  const money = (pctVal) => d.currency === "TMN" && d.budget_tmn != null
    ? fmtToman(d.budget_tmn * pctVal / 100) : fmtUsdt(d.budget_usdt * pctVal / 100);
  const stats = el("div", "pstats");
  stats.append(pfStat("سود مورد انتظار (میانه)", signedPct(p.expected_pct), money(p.expected_pct),
    p.expected_pct > 0 ? "up" : p.expected_pct < 0 ? "down" : ""));
  stats.append(pfStat("سناریوی مطلوب فرضی", signedPct(p.best_pct), money(p.best_pct), p.best_pct > 0 ? "up" : ""));
  stats.append(pfStat("سناریوی نامطلوب فرضی", signedPct(p.worst_pct), money(p.worst_pct), p.worst_pct < 0 ? "down" : ""));
  const finalMoney = (pctVal) => d.currency === "TMN" && d.budget_tmn != null
    ? fmtToman(d.budget_tmn * (1 + pctVal / 100)) : fmtUsdt(d.budget_usdt * (1 + pctVal / 100));
  stats.append(pfStat("ارزش سبد پس از " + horizonText(d) + " (انتظار)", finalMoney(p.expected_pct),
    "بازه: " + finalMoney(p.worst_pct) + " تا " + finalMoney(p.best_pct), p.expected_pct > 0 ? "up" : p.expected_pct < 0 ? "down" : ""));
  const resAmt = d.currency === "TMN" && p.reserve_tmn != null ? fmtToman(p.reserve_tmn) : fmtUsdt(p.reserve_usdt);
  stats.append(pfStat("ذخیره‌ی نقد (تتر)", p.reserve_pct.toFixed(0) + "٪", resAmt));
  card.append(stats);

  if (!p.positions.length) {
    card.append(el("div", "note", "با این مبلغ موقعیتی قابل محاسبه نیست یا ارزی واجد شرایط نیست؛ کل مبلغ در تتر می‌ماند."));
    return card;
  }

  const wrap = el("div", "tablewrap");
  const table = el("table", "gtable");
  const hr = el("tr");
  ["ارز", "جهت", "قیمت (USDT)", "قیمت میانه پس از " + horizonText(d), "سهم از مبلغ", "مبلغ موقعیت", "مقدار فرضی", "تغییر میانه قیمت", "سقف قیمت (p90)", "کف قیمت (p10)", "سابقه برد", "ورود و خروج"].forEach((h, k) => {
    hr.append(el("th", (k >= 2 && k <= 9) || k === 11 ? "num" : "", h));
  });
  table.append(hr);
  p.positions.forEach(x => {
    const tr = el("tr");
    const name = el("td", "");
    const a = el("a", "", x.base + (x.fa ? " · " + x.fa : ""));
    a.href = "#"; a.title = "تحلیل " + x.base;
    a.addEventListener("click", (ev) => { ev.preventDefault(); analyzeFromUpside(x.base); });
    name.append(a);
    const short = x.direction === "short";
    if (!short) {
      const buy = el("a", "note", "خرید اسپات در والکس ↗");
      buy.href = wallexTradeUrl(x.base); buy.target = "_blank"; buy.rel = "noopener noreferrer";
      buy.classList.add("block");
      name.append(buy);
    }
    name.append(whyButton(x, short)); tr.append(name);
    tr.append(el("td", short ? "down" : "up", short ? "شورت" : "لانگ"));
    tr.append(el("td", "num", fmtPrice(x.price)));
    const tgt = el("td", x.expected_pct > 0 ? "num up" : x.expected_pct < 0 ? "num down" : "num");
    tgt.append(el("b", "", fmtPrice(x.price * (1 + x.expected_pct / 100))));
    tgt.append(el("div", "note", signedPct(x.expected_pct)));
    tr.append(tgt);
    tr.append(el("td", "num", x.weight_pct.toFixed(1) + "٪"));
    const amt = el("td", "num");
    const useTmn = d.currency === "TMN" && x.amount_tmn != null;
    amt.append(el("div", "", useTmn ? fmtToman(x.amount_tmn) : fmtUsdt(x.amount_usdt)));
    amt.append(el("div", "note", useTmn ? fmtUsdt(x.amount_usdt) : (x.amount_tmn != null ? fmtToman(x.amount_tmn) : "")));
    tr.append(amt);
    const step = Math.min(x.step, 8);
    tr.append(el("td", "num", Number(x.quantity.toFixed(step)).toLocaleString("en-US", { maximumFractionDigits: step }) + " " + x.base));
    tr.append(pctCell(x.expected_pct > 0 ? "num up" : x.expected_pct < 0 ? "num down" : "num", x.price, x.expected_pct));
    tr.append(pctCell(x.upside_p90_pct > 0 ? "num up" : "num", x.price, x.upside_p90_pct));
    tr.append(pctCell(x.downside_p10_pct < 0 ? "num down" : "num", x.price, x.downside_p10_pct));
    tr.append(el("td", "num", x.hist_pct.toFixed(0) + "٪ (" + x.hist_n + ")"));
    tr.append(planCell(x.plan));
    table.append(tr);
  });
  wrap.append(table);
  card.append(wrap);
  return card;
}

function groupDigits(s) {
  // Persian/Arabic digits -> Latin, keep digits and one decimal point, group every 3 digits
  s = String(s).replace(/[۰-۹]/g, d => "۰۱۲۳۴۵۶۷۸۹".indexOf(d)).replace(/[٠-٩]/g, d => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
  s = s.replace(/[^\d.]/g, "");
  const parts = s.split(".");
  const intPart = parts[0].replace(/^0+(?=\d)/, "");
  const grouped = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  return parts.length > 1 ? grouped + "." + parts.slice(1).join("").slice(0, 2) : grouped;
}

let portfolioRequest = 0;
async function loadPortfolio() {
  const out = $("portfolioOut");
  const requestId = ++portfolioRequest;
  const amount = $("pAmount").value.replace(/,/g, "").trim();
  const num = Number(amount);
  if (!amount || !isFinite(num) || num <= 0) {
    $("pGo").disabled = false;
    out.replaceChildren(el("div", "card err", "مبلغ معتبر وارد کنید."));
    return;
  }
  out.replaceChildren(el("div", "card", "در حال بررسی ارزهای والکس؛ این کار ممکن است کمی طول بکشد…"));
  $("pGo").disabled = true;
  try {
    const q = new URLSearchParams({ amount: String(num), currency: $("pCurrency").value, filter: $("pFilter").value, direction: $("pDirection").value, ...horizonQuery($("pDays").value) });
    const r = await fetch("/api/v1/portfolio?" + q);
    const d = await r.json();
    if (requestId !== portfolioRequest) return;
    if (!r.ok) { out.replaceChildren(el("div", "card err", d.error || "خطا")); return; }
    renderPortfolio(d, out);
  } catch {
    if (requestId === portfolioRequest) out.replaceChildren(el("div", "card err", "ارتباط با برنامه برقرار نشد."));
  } finally {
    if (requestId === portfolioRequest) $("pGo").disabled = false;
  }
}

const MACRO_LABEL = { 30: "۱ ماه", 90: "۳ ماه", 180: "۶ ماه", 365: "۱۲ ماه" };
// Label from the server (days or hours); MACRO_LABEL is only a fallback.
const macroLabel = h => h.label || MACRO_LABEL[h.days];
const MACRO_VERDICT = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی" };
let macroLoaded = false;

function jalaliDate(iso) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("fa-IR-u-ca-persian", { year: "numeric", month: "long", day: "numeric" });
}

// Isolate a number or Latin text inside Persian text so bidi does not reorder it.
const ltr = (x) => "\u2066" + x + "\u2069";
const auto = (x) => "\u2068" + x + "\u2069";
function macroPct(v) { return ltr((v > 0 ? "+" : "") + v.toFixed(1) + "%"); }

function macroPrice(v, unit) {
  return unit === "تومان" ? Math.round(v).toLocaleString("en-US") : Number(v).toLocaleString("en-US", { maximumFractionDigits: 2 });
}

function renderMacroAsset(a) {
  const card = el("div", "card");
  const head = el("div", "verdict");
  const left = el("div");
  const title = el("div", "sym", a.title); title.style.direction = "rtl";
  const sub = el("div", "price", "قیمت فعلی: " + ltr(macroPrice(a.price, a.unit)) + " " + a.unit +
    (a.rsi === null ? "" : " · RSI " + ltr(a.rsi.toFixed(0))));
  sub.style.direction = "rtl";
  left.append(title, sub);
  head.append(left);
  card.append(head);

  const tbl = el("table", "mtable");
  const hr = el("tr");
  ["بازه", "تاریخ هدف", "قیمت پیش‌بینی", "تغییر پیش‌بینی‌شده", "محدوده‌ی محتمل (۸۰٪)", "جهت"].forEach(t => hr.append(el("th", "", t)));
  tbl.append(hr);
  a.horizons.forEach(h => {
    const tr = el("tr");
    tr.append(el("td", "", macroLabel(h) + (h.enough_data ? "" : " (داده‌ی کمتر)")));
    tr.append(el("td", "", h.period === "hour" ? "پس از " + macroLabel(h) : jalaliDate(h.target_date)));
    tr.append(el("td", "", ltr(macroPrice(h.expected, a.unit))));
    tr.append(el("td", h.expected_change_pct >= 0 ? "up" : "down", macroPct(h.expected_change_pct)));
    tr.append(el("td", "", ltr(macroPrice(h.low, a.unit)) + " تا " + ltr(macroPrice(h.high, a.unit))));
    const v = el("td"); v.append(el("span", "tag " + h.verdict, MACRO_VERDICT[h.verdict])); tr.append(v);
    tbl.append(tr);
  });
  const wrap = el("div"); wrap.style.overflowX = "auto"; wrap.append(tbl);
  card.append(wrap);

  const pl = el("div", "note", "نقطه‌ی ورود و خروج در هر بازه");
  pl.style.marginTop = "14px"; pl.style.fontSize = "13px";
  card.append(pl);
  const ptbl = el("table", "mtable");
  const phr = el("tr");
  ["بازه", "سیگنال", "ورود", "هدف (خروج با سود)", "حد ضرر (خروج با زیان)", "سود به زیان"].forEach(t => phr.append(el("th", "", t)));
  ptbl.append(phr);
  a.horizons.forEach(h => {
    const p = h.plan;
    const tr = el("tr");
    tr.append(el("td", "", macroLabel(h)));
    const sig = el("td"); sig.append(el("span", "tag " + h.verdict, MACRO_VERDICT[h.verdict])); tr.append(sig);
    const entry = p.entry_kind === "limit" ? " (سفارش حد)" : " (قیمت فعلی)";
    tr.append(el("td", "", ltr(macroPrice(p.entry, a.unit)) + entry));
    tr.append(el("td", p.target_pct === null ? "" : "up",
      p.target === null ? "جای مشخصی نیست" : ltr(macroPrice(p.target, a.unit)) + " (" + macroPct(p.target_pct) + ")"));
    tr.append(el("td", p.stop_pct === null ? "" : "down", ltr(macroPrice(p.stop, a.unit)) + " (" + macroPct(p.stop_pct) + ")"));
    tr.append(el("td", "", p.rr === null ? "—" : ltr(p.rr.toFixed(1)) + " به ۱"));
    ptbl.append(tr);
  });
  const pwrap = el("div"); pwrap.style.overflowX = "auto"; pwrap.append(ptbl);
  card.append(pwrap);

  const n = a.news;
  const cats = n.categories || {};
  const catNames = { market: "بازار جهانی", region: "ایران و متحدان", domestic: "داخل ایران", fa: "منابع خبری فارسی" };
  const nh = el("div", "note", "لحن اخبار (" + ltr(n.pos + n.neg + n.neutral) + " عنوان): " + NEWS_LABEL[n.label] +
    " · وزن‌ها: " + Object.keys(catNames).filter(k => a.weights[k] > 0).map(k => catNames[k] + " " + ltr(Math.round((a.weights[k] || 0) * 100) + "%")).join("، "));
  nh.style.marginTop = "10px";
  card.append(nh);
  const cl = el("ul");
  Object.keys(catNames).filter(k => a.weights[k] > 0).forEach(k => {
    const c = cats[k] || { label: "no_news", pos: 0, neg: 0, neutral: 0 };
    const li = el("li");
    li.append(el("span", "", catNames[k]), el("span", c.label === "positive" ? "up" : c.label === "negative" ? "down" : "p-zero",
      NEWS_LABEL[c.label] + " (" + ltr(c.pos) + " مثبت، " + ltr(c.neg) + " منفی، " + ltr(c.neutral) + " خنثی)"));
    cl.append(li);
  });
  card.append(cl);
  return card;
}

function renderMacro(d, out) {
  out.replaceChildren();
  if (d.errors.length) out.append(el("div", "card err", d.errors.join(" ") + " نتیجه‌ی این بخش ناقص است؛ یک دقیقه‌ی دیگر «به‌روزرسانی» را بزنید."));
  d.assets.forEach(a => out.append(renderMacroAsset(a)));
  if (d.headlines && d.headlines.length) {
    const card = el("div", "card");
    const ht = el("div", "sym", "اخبار بررسی‌شده (" + ltr(d.headlines.length) + " عنوان)"); ht.style.direction = "rtl";
    card.append(ht);
    const ul = el("ul");
    const shown = d.headlines.filter(h => h.category === "fa").slice(0, 15)
      .concat(d.headlines.filter(h => h.category !== "fa").slice(0, 25));
    shown.forEach(it => {
      const li = el("li");
      const link = el(it.link ? "a" : "span", "", it.title);
      if (it.link) { link.href = it.link; link.target = "_blank"; link.rel = "noopener noreferrer"; link.style.color = "inherit"; }
      link.dir = "auto"; link.style.flex = "1"; link.style.textAlign = "start";  // follows the headline's own language
      const tag = el("span", "note", (d.categories[it.category] || "") + " · " + auto(it.source));
      tag.style.whiteSpace = "nowrap";
      li.append(link, tag);
      ul.append(li);
    });
    card.append(ul);
    out.append(card);
  }
  out.append(el("div", "note",
    "دلار با جفت تتر/تومان والکس و طلا با توکن PAXG (هر واحد یک اونس طلا) سنجیده می‌شود؛ تتر نماینده‌ی دلار آزاد است. " +
    "«قیمت پیش‌بینی» ادامه‌ی نصف روند یک سال اخیر است که RSI و لحن عناوین خبر آن را کمی جابه‌جا می‌کنند (وزن خبر در بازه‌های بلندتر کمتر) و «جهت» از همین تغییر نسبت به نوسان به‌دست می‌آید. " +
    "وزن‌ها تجربی‌اند و بک‌تست نشده‌اند. «محدوده‌ی محتمل» بازه‌ی آماری نوسان است که دور قیمت پیش‌بینی گذاشته شده، نه قطعیت. " +
    "نقطه‌ی ورود و خروج با همان قواعد برنامه‌ی ورود و خروج تب‌های دیگر ساخته می‌شود: سطوح حمایت و مقاومت ۴ ماه اخیر و باند همان بازه به‌عنوان هدف و حد ضرر. " +
    "بازه‌های بلند هدف‌های دورتری دارند، چون باند پیش‌بینی آن‌ها پهن‌تر است. سیگنال خنثی به‌صورت خرید در نظر گرفته شده است. " +
    "اخبار فقط بر اساس عنوان و با فهرست کلمات انگلیسی امتیاز می‌گیرند. این خروجی توصیه‌ی مالی نیست."));
}

async function loadMacro(refresh = false) {
  const out = $("macroOut");
  out.replaceChildren(el("div", "card", "در حال دریافت قیمت‌ها و اخبار…"));
  $("mRefresh").disabled = true;
  try {
    const r = await fetch("/api/v1/macro" + (refresh ? "?refresh=1" : ""));
    const d = await r.json();
    if (!r.ok) { out.replaceChildren(el("div", "card err", d.error || "خطا")); return; }
    macroLoaded = true;
    renderMacro(d, out);
  } catch {
    out.replaceChildren(el("div", "card err", "ارتباط با برنامه برقرار نشد."));
  } finally {
    $("mRefresh").disabled = false;
  }
}

function analyzeFromUpside(base) {
  showTab("analysis");
  if (!selected.includes(base)) { selected.push(base); renderChips(); }
  $("f").requestSubmit();
}

const tabs = [...document.querySelectorAll(".tab")];
function showTab(name) {
  tabs.forEach(t => t.classList.toggle("active", t.dataset.tab === name));
  $("analysisTab").hidden = name !== "analysis";
  $("upsidePanel").hidden = name !== "upside";
  $("downsidePanel").hidden = name !== "downside";
  $("portfolioPanel").hidden = name !== "portfolio";
  $("macroPanel").hidden = name !== "macro";
  if (name === "macro" && !macroLoaded) loadMacro();
  if (name === "upside") loadUpside();
  if (name === "downside") loadDownside();
  if (name === "portfolio") loadPortfolio();
}
tabs.forEach(t => t.addEventListener("click", () => showTab(t.dataset.tab)));
["uDays", "uDrift", "uFilter", "uLimit"].forEach(id => $(id).addEventListener("change", loadUpside));
$("uRefresh").addEventListener("click", loadUpside);
["dDays", "dDrift", "dFilter", "dLimit"].forEach(id => $(id).addEventListener("change", loadDownside));
$("dRefresh").addEventListener("click", loadDownside);
$("pGo").addEventListener("click", loadPortfolio);
$("mRefresh").addEventListener("click", () => loadMacro(true));
["pCurrency", "pDays", "pFilter", "pDirection"].forEach(id => $(id).addEventListener("change", loadPortfolio));
$("pAmount").addEventListener("input", (e) => { e.target.value = groupDigits(e.target.value); });
$("pAmount").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); loadPortfolio(); } });

// "راهنما" buttons: toggle the matching help panel in the same tab.
document.querySelectorAll(".help-btn").forEach(btn => {
  btn.addEventListener("click", () => {
    const panel = $(btn.dataset.help);
    const open = panel.hidden;
    panel.hidden = !open;
    btn.setAttribute("aria-expanded", String(open));
    btn.textContent = open ? "بستن راهنما" : "راهنما";
  });
});
syncIchOpts();
syncNewsOpts();
