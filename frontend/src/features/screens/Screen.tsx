import React, { useEffect, useRef, useState } from "react";
import { fetchScreen, ScreenResponse, ScreenRow } from "../../api/screens";

type Props = { down: boolean; onAnalyze: (coin: string) => void; active?: boolean };
type Row = ScreenRow;

const horizons = [["1h", "۱ ساعت"], ["4h", "۴ ساعت"], ["6h", "۶ ساعت"], ["12h", "۱۲ ساعت"], ["1", "۱ روز"], ["3", "۳ روز"], ["7", "۷ روز"], ["14", "۱۴ روز"]];
const fmt = (n: number | null | undefined) => n == null || Number.isNaN(Number(n)) ? "—" : Number(n).toLocaleString("en-US", { maximumFractionDigits: n < 1 ? 6 : 2 });
const pct = (n: number | null | undefined) => n == null ? "—" : `${n > 0 ? "+" : ""}${Number(n).toFixed(1)}٪`;
const horizon = (v: string) => v.endsWith("h") ? { hours: v.slice(0, -1) } : { days: v };
const label = (v: string) => horizons.find(x => x[0] === v)?.[1] || v;

function Why({ row, down, close }: { row: Row; down: boolean; close: () => void }) {
  const e = row.explain;
  const ref = useRef<HTMLDivElement>(null);
  const opener = useRef<HTMLElement | null>(document.activeElement as HTMLElement);
  useEffect(() => { ref.current?.focus(); return () => opener.current?.focus(); }, []);
  return <div ref={ref} className="why card" role="dialog" aria-modal="true" aria-labelledby="why-title" tabIndex={-1} onKeyDown={event => { if (event.key === "Escape") close(); }}>
    <div className="whyhead"><b id="why-title">چرا {row.base}{row.fa ? ` · ${row.fa}` : ""} در فهرست است؟</b><button className="btn-sm" onClick={close}>بستن</button></div>
    {!e ? <div className="note">توضیحی برای این ردیف در دسترس نیست.</div> : <>
      {row.pick_reason && <div className="card"><b>چرا در این سبد؟</b><div>{row.pick_reason}</div></div>}
      <div className="card"><b>فیلترهایی که این ارز از آن‌ها گذشت</b>{(e.steps || []).map((s: any, i: number) =>
        <div className="whystep" key={i}><b className={!s.applied ? "" : s.ok ? "up" : "down"}>{s.title} — {!s.applied ? "⏭ در این غربال بررسی نمی‌شود" : s.ok ? "✓ قبول" : "✗ رد"}</b><div className="note">{s.text}</div></div>)}</div>
      <div className="card"><b>جزئیات امتیاز ایچیموکو</b>{(e.ichimoku || []).map((r: any, i: number) => <div className="note" key={i}><b className={r.points > 0 ? "up" : r.points < 0 ? "down" : ""}>{r.points > 0 ? "+" : ""}{r.points} </b>{r.text}</div>)}</div>
      <div className="card"><b>نظر ترکیبی ({e.advice?.direction || "خنثی"} · {e.advice?.agree || 0} از {e.advice?.methods || 0} روش هم‌نظر)</b>{(e.advice?.reasons || []).map((r: any, i: number) => <div className="note" key={i}>{r.text}</div>)}</div>
      <div className="note">{e.rank}<br />این توضیح آماری و بر پایه‌ی داده‌ی گذشته است، نه توصیه‌ی {down ? "فروش" : "خرید"}.</div>
    </>}
  </div>;
}

export function Screen({ down, onAnalyze, active = true }: Props) {
  const prefix = down ? "d" : "u";
  const [days, setDays] = useState("7"), [drift, setDrift] = useState("none"), [filter, setFilter] = useState(down ? "strict" : "strict");
  const [limit, setLimit] = useState("20"), [data, setData] = useState<ScreenResponse | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [help, setHelp] = useState(false), [why, setWhy] = useState<Row | null>(null);
  const request = useRef(0);
  const abort = useRef<AbortController | null>(null);
  const load = async () => {
    if (!active) return;
    const id = ++request.current; abort.current?.abort(); const controller = new AbortController(); abort.current = controller; setBusy(true); setError(""); setData(null);
    try {
      const q = new URLSearchParams({ ...(horizon(days) as unknown as Record<string, string>), drift, filter, limit });
      const d = await fetchScreen(`/api/v1/${down ? "downside" : "upside"}?${q}`, controller.signal);
      if (id !== request.current) return; setData(d);
    } catch (e: unknown) { if (id === request.current && !(e instanceof DOMException && e.name === "AbortError")) setError(e instanceof Error ? e.message : "ارتباط با برنامه برقرار نشد."); }
    finally { if (id === request.current) setBusy(false); }
  };
  useEffect(() => { if (active) void load(); else { request.current++; abort.current?.abort(); abort.current = null; setBusy(false); } return () => { request.current++; abort.current?.abort(); abort.current = null; }; }, [active, down, days, drift, filter, limit]);
  const target = (x: Row, v: number | null | undefined) => `${fmt(Number(x.price) * (1 + Number(v || 0) / 100))} (${pct(v)})`;
  return <section className="screen-panel" dir="rtl">
    <div className="opts toolbar">
      <label>مدت {down ? "زیان‌آوری" : "سودآوری"}:<select value={days} onChange={e => setDays(e.target.value)}>{horizons.map(x => <option value={x[0]} key={x[0]}>{x[1]}</option>)}</select></label>
      <label>مبنای پیش‌بینی:<select value={drift} onChange={e => setDrift(e.target.value)}><option value="trend">روند اخیر ادامه یابد (در بک‌تست دقت را بدتر کرد)</option><option value="none">بدون روند (فقط نوسان، میانه ≈ قیمت امروز)</option></select></label>
      <label>نوع غربال:<select value={filter} onChange={e => setFilter(e.target.value)}><option value="strict">سخت‌گیرانه</option><option value="any">همه‌ی {down ? "نزولی‌ها" : "صعودی‌ها"}، بدون شرط سابقه</option></select></label>
      <label>تعداد نمایش:<select value={limit} onChange={e => setLimit(e.target.value)}><option value="10">۱۰</option><option value="20">۲۰</option><option value="50">۵۰</option></select></label>
      <button className="btn-sm" onClick={load} disabled={busy}>به‌روزرسانی</button><button className="btn-sm help-btn" onClick={() => setHelp(!help)} aria-expanded={help}>راهنما</button>
    </div>
    {help && <div className="help"><h3>راهنمای تب {down ? "زیان‌آورها" : "سودآورها"}</h3><p>این تب غربالی آماری روی داده‌ی گذشته است، نه پیش‌بینی قطعی یا توصیه‌ی معامله. فقط بازارهای USDT بررسی می‌شوند.</p><ol><li>حداقل ۲۰۰ کندل و معامله‌پذیری بررسی می‌شود.</li><li>حکم ایچیموکو، فاصله از ابر، RSI و ساختار قیمت سنجیده می‌شوند.</li><li>در حالت سخت‌گیرانه سابقه‌ی همان سیگنال باید بیش از ۵۰٪ باشد.</li><li>p10، میانه و p90 با بوت‌استرپ بازده‌های گذشته تخمین زده و بر اساس پتانسیل مرتب می‌شوند.</li></ol><p>نتایج آماری‌اند و تحقق سناریوها تضمین نمی‌شود.</p></div>}
    {busy && <div className="card">در حال بررسی همه‌ی ارزهای والکس (حدود ۱۵ ثانیه)…</div>}
    {error && <div className="card err">{error}</div>}
    {data && <div className="card"><div style={{ marginBottom: 8 }}>ارزهایی با بیشترین احتمال {down ? "زیان" : "سود"} در {data.hours != null ? `${data.hours} ساعت` : `${data.days} روز`} آینده ({data.rows.length} از {data.total} ارزِ واجد شرط)</div><div className="card warn">اهرم پیشنهادی فقط یک برآورد فرضی آماری است؛ قابلیت معامله با اهرم یا شورت در بازار اسپات والکس تأیید نشده و اهرم، وثیقه، لیکوییدیشن و کارمزد در محاسبات لحاظ نشده‌اند.</div>
      {!data.rows.length ? <div className="note">امروز هیچ ارزی همه‌ی شرط‌ها را ندارد.</div> : <div className="tablewrap"><table className="gtable"><thead><tr>{["#", "ارز", "قیمت", "قیمت هدف", "ایچیموکو", "RSI", "پرایس‌اکشن", "نظر ترکیبی", "سابقه", "سقف محتمل (p90)", "میانه‌ی پیش‌بینی (p50)", "کف محتمل (p10)", "پتانسیل", "اهرم پیشنهادی", "ورود/خروج", ""].map(h => <th key={h}>{h}</th>)}</tr></thead><tbody>{data.rows.map((x: Row, i: number) => { const pa = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی" }[x.pa_bias as string] || "—"; const adv = x.advice?.direction === "up" ? "صعودی" : x.advice?.direction === "down" ? "نزولی" : x.advice?.abstain ? "بدون جهت (دور از ابر)" : "خنثی"; return <tr key={x.symbol || i}><td>{i + 1}</td><td><a href="#" onClick={e => { e.preventDefault(); onAnalyze(x.base); }}>{x.symbol?.replace(/USDT$/, "")}{x.fa ? ` · ${x.fa}` : ""}</a></td><td className="num">{fmt(x.price)}</td><td className={x.expected_pct > 0 ? "up num" : x.expected_pct < 0 ? "down num" : "num"}><b>{target(x, x.expected_pct)}</b><div className="note">بازه {target(x, x.downside_p10_pct)} تا {target(x, x.upside_p90_pct)}</div></td><td className="num">{x.score} از 6</td><td className="num">{x.rsi == null ? "—" : Number(x.rsi).toFixed(0)}</td><td>{pa}</td><td>{adv} {x.advice ? `· ${x.advice.agree}/${x.advice.methods}` : ""}</td><td>{Number(x.hist_pct).toFixed(0)}٪ ({x.hist_n}){filter === "any" && x.hist_pct <= 50 ? " · بدون لبه" : ""}</td>{[x.upside_p90_pct, x.expected_pct, x.downside_p10_pct].map((v, j) => <td className={v > 0 ? "up num" : v < 0 ? "down num" : "num"} key={j}>{pct(v)}<div className="note">→ {target(x, v)}</div></td>)}<td className="num">{(x.potential * 100).toFixed(0)}</td><td className="num">{x.leverage == null ? "—" : `${x.leverage}x`}</td><td className="num">{x.plan ? `${fmt(x.plan.entry)} / ${fmt(x.plan.stop)} / ${x.plan.target == null ? "—" : fmt(x.plan.target)}${x.plan.rr == null ? "" : ` · ${Number(x.plan.rr).toFixed(1)} به ۱`}` : "—"}</td><td><button className="btn-sm" onClick={() => onAnalyze(x.base)}>تحلیل</button> <button className="btn-sm why-btn" onClick={() => setWhy(x)}>چرا؟</button></td></tr>; })}</tbody></table></div>}
      <p className="note">این یک غربال آماری روی داده‌ی گذشته است، نه پیش‌بینی قطعی؛ {data.screened} ارز بررسی شد و {data.errors} ارز داده‌ی کافی یا معتبر نداشت.</p></div>}
    {why && <Why row={why} down={down} close={() => setWhy(null)} />}
  </section>;
}

export default Screen;
