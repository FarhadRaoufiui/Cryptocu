import React, { useCallback, useState } from "react";

type Horizon = {
  days?: number; label?: string; period?: string; target_date?: string;
  enough_data?: boolean; expected: number; expected_change_pct: number;
  low: number; high: number; verdict: string;
  plan: { entry_kind: string; entry: number; target: number | null; target_pct: number | null;
    stop: number; stop_pct: number | null; rr: number | null };
};
type Asset = {
  title: string; price: number; unit: string; rsi: number | null; horizons: Horizon[];
  news: { pos: number; neg: number; neutral: number; label: string; categories?: Record<string, {label: string; pos: number; neg: number; neutral: number}> };
  weights: Record<string, number>;
};
type MacroData = { errors: string[]; assets: Asset[]; headlines?: {category: string; title: string; link?: string; source: string}[]; categories: Record<string, string> };

const verdict: Record<string, string> = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی" };
const newsLabel: Record<string, string> = { positive: "مثبت", negative: "منفی", neutral: "خنثی", no_news: "بدون خبر" };
const categoryNames: Record<string, string> = { market: "بازار جهانی", region: "ایران و متحدان", domestic: "داخل ایران", fa: "منابع خبری فارسی" };
const fallbackLabels: Record<number, string> = { 30: "۱ ماه", 90: "۳ ماه", 180: "۶ ماه", 365: "۱۲ ماه" };
const ltr = (x: string | number) => `\u2066${x}\u2069`;
const auto = (x: string) => `\u2068${x}\u2069`;
const pct = (v: number) => ltr(`${v > 0 ? "+" : ""}${v.toFixed(1)}%`);
const price = (v: number, unit: string) => unit === "تومان" ? Math.round(v).toLocaleString("en-US") : Number(v).toLocaleString("en-US", { maximumFractionDigits: 2 });
const label = (h: Horizon) => h.label || (h.days ? fallbackLabels[h.days] : "");
function jalali(iso?: string) {
  if (!iso) return "—";
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("fa-IR-u-ca-persian", { year: "numeric", month: "long", day: "numeric" });
}

function AssetCard({ a }: { a: Asset }) {
  const cats = a.news.categories || {};
  return <div className="card">
    <div className="verdict"><div><div className="sym" dir="rtl">{a.title}</div><div className="price" dir="rtl">قیمت فعلی: {ltr(price(a.price, a.unit))} {a.unit}{a.rsi === null ? "" : <> · RSI {ltr(a.rsi.toFixed(0))}</>}</div></div></div>
    <div style={{ overflowX: "auto" }}><table className="mtable"><thead><tr>{["بازه","تاریخ هدف","قیمت پیش‌بینی","تغییر پیش‌بینی‌شده","محدوده‌ی محتمل (۸۰٪)","جهت"].map(x => <th key={x}>{x}</th>)}</tr></thead><tbody>
      {a.horizons.map((h, i) => <tr key={i}><td>{label(h)}{h.enough_data === false ? " (داده‌ی کمتر)" : ""}</td><td>{h.period === "hour" ? `پس از ${label(h)}` : jalali(h.target_date)}</td><td>{ltr(price(h.expected, a.unit))}</td><td className={h.expected_change_pct >= 0 ? "up" : "down"}>{pct(h.expected_change_pct)}</td><td>{ltr(price(h.low, a.unit))} تا {ltr(price(h.high, a.unit))}</td><td><span className={`tag ${h.verdict}`}>{verdict[h.verdict]}</span></td></tr>)}
    </tbody></table></div>
    <div className="note" style={{ marginTop: 14, fontSize: 13 }}>نقطه‌ی ورود و خروج در هر بازه</div>
    <div style={{ overflowX: "auto" }}><table className="mtable"><thead><tr>{["بازه","سیگنال","ورود","هدف (خروج با سود)","حد ضرر (خروج با زیان)","سود به زیان"].map(x => <th key={x}>{x}</th>)}</tr></thead><tbody>
      {a.horizons.map((h, i) => { const p = h.plan; return <tr key={i}><td>{label(h)}</td><td><span className={`tag ${h.verdict}`}>{verdict[h.verdict]}</span></td><td>{ltr(price(p.entry, a.unit))}{p.entry_kind === "limit" ? " (سفارش حد)" : " (قیمت فعلی)"}</td><td className={p.target_pct === null ? "" : "up"}>{p.target === null ? "جای مشخصی نیست" : <>{ltr(price(p.target, a.unit))} ({pct(p.target_pct!)})</>}</td><td className={p.stop_pct === null ? "" : "down"}>{ltr(price(p.stop, a.unit))} ({pct(p.stop_pct!)})</td><td>{p.rr === null ? "—" : `${ltr(p.rr.toFixed(1))} به ۱`}</td></tr>; })}
    </tbody></table></div>
    <div className="note" style={{ marginTop: 10 }}>لحن اخبار ({ltr(a.news.pos + a.news.neg + a.news.neutral)} عنوان): {newsLabel[a.news.label]} · وزن‌ها: {Object.keys(categoryNames).filter(k => a.weights[k] > 0).map(k => `${categoryNames[k]} ${ltr(Math.round((a.weights[k] || 0) * 100) + "%")}`).join("، ")}</div>
    <ul>{Object.keys(categoryNames).filter(k => a.weights[k] > 0).map(k => { const c = cats[k] || { label: "no_news", pos: 0, neg: 0, neutral: 0 }; return <li key={k}><span>{categoryNames[k]}</span><span className={c.label === "positive" ? "up" : c.label === "negative" ? "down" : "p-zero"}>{newsLabel[c.label]} ({ltr(c.pos)} مثبت، {ltr(c.neg)} منفی، {ltr(c.neutral)} خنثی)</span></li>; })}</ul>
  </div>;
}

export default function Macro() {
  const [data, setData] = useState<MacroData | null>(null);
  const [networkError, setNetworkError] = useState(false);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const load = useCallback(async (refresh = false) => {
    setLoading(true); setData(null); setNetworkError(false);
    try { const r = await fetch(`/api/v1/macro${refresh ? "?refresh=1" : ""}`); const d = await r.json(); if (!r.ok) setData({ errors: [d.error || "خطا"], assets: [], categories: {} }); else { setData(d); setLoaded(true); } }
    catch { setNetworkError(true); }
    finally { setLoading(false); }
  }, []);
  React.useEffect(() => { if (!loaded) void load(); }, [loaded, load]);
  return <div id="macroPanel">
    <div className="opts toolbar"><span className="note grow">تخمین قیمت دلار و طلا برای ۱، ۳، ۶ و ۱۲ ماه آینده بر اساس نوسان تاریخی، روند اخیر، RSI و لحن اخبار.</span><button type="button" id="mRefresh" className="btn-sm" disabled={loading} onClick={() => void load(true)}>به‌روزرسانی</button></div>
    <div id="macroOut">{loading && <div className="card">در حال دریافت قیمت‌ها و اخبار…</div>}{networkError && !loading && <div className="card err">ارتباط با برنامه برقرار نشد.</div>}{data && !loading && <>{data.errors.length > 0 && <div className="card err">{data.errors.join(" ")} نتیجه‌ی این بخش ناقص است؛ یک دقیقه‌ی دیگر «به‌روزرسانی» را بزنید.</div>}{data.assets.map((a, i) => <AssetCard a={a} key={i}/>)}{data.headlines?.length ? <div className="card"><div className="sym" dir="rtl">اخبار بررسی‌شده ({ltr(data.headlines.length)} عنوان)</div><ul>{data.headlines.filter(h => h.category === "fa").slice(0, 15).concat(data.headlines.filter(h => h.category !== "fa").slice(0, 25)).map((h, i) => <li key={i}>{h.link ? <a href={h.link} target="_blank" rel="noopener noreferrer" style={{color:"inherit", flex:1, textAlign:"start"}} dir="auto">{h.title}</a> : <span style={{flex:1, textAlign:"start"}} dir="auto">{h.title}</span>}<span className="note" style={{whiteSpace:"nowrap"}}>{data.categories[h.category] || ""} · {auto(h.source)}</span></li>)}</ul></div> : null}<div className="note">دلار با جفت تتر/تومان والکس و طلا با توکن PAXG (هر واحد یک اونس طلا) سنجیده می‌شود؛ تتر نماینده‌ی دلار آزاد است. «قیمت پیش‌بینی» ادامه‌ی نصف روند یک سال اخیر است که RSI و لحن عناوین خبر آن را کمی جابه‌جا می‌کنند (وزن خبر در بازه‌های بلندتر کمتر) و «جهت» از همین تغییر نسبت به نوسان به‌دست می‌آید. وزن‌ها تجربی‌اند و بک‌تست نشده‌اند. «محدوده‌ی محتمل» بازه‌ی آماری نوسان است که دور قیمت پیش‌بینی گذاشته شده، نه قطعیت. نقطه‌ی ورود و خروج با همان قواعد برنامه‌ی ورود و خروج تب‌های دیگر ساخته می‌شود: سطوح حمایت و مقاومت ۴ ماه اخیر و باند همان بازه به‌عنوان هدف و حد ضرر. بازه‌های بلند هدف‌های دورتری دارند، چون باند پیش‌بینی آن‌ها پهن‌تر است. سیگنال خنثی به‌صورت خرید در نظر گرفته شده است. اخبار فقط بر اساس عنوان و با فهرست کلمات انگلیسی امتیاز می‌گیرند. این خروجی توصیه‌ی مالی نیست.</div></>}</div>
  </div>;
}
