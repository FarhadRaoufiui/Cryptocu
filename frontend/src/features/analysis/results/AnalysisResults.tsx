import React, { useEffect, useId, useRef, useState } from "react";
import { parseAnalysisResponse, type AnalysisOption as ApiAnalysisOption } from "../../../api/analysis";

export type AnalysisOption = ApiAnalysisOption;
export type AnalysisJob = { coin: string; option: AnalysisOption; data?: unknown; error?: string; loading?: boolean };

const labels: Record<string, string> = { bullish: "صعودی", bearish: "نزولی", neutral: "خنثی", up: "صعودی", down: "نزولی" };
const newsLabels: Record<string,string> = { positive:"مثبت", negative:"منفی", neutral:"خنثی", no_news:"خبری یافت نشد" };
const levelLabels: Record<string,string> = { tenkan:"تنکان (Tenkan)", kijun:"کیجون (Kijun)", cloud_top:"لبه‌ی بالای ابر (Kumo)", cloud_bottom:"لبه‌ی پایین ابر (Kumo)" };
const trendLabels: Record<string,string> = { up:"روند صعودی (HH + HL)", down:"روند نزولی (LH + LL)", range:"رنج / بدون ساختار مشخص" };
const optionLabels: Record<AnalysisOption, string> = { ich: "تحلیل ایچیموکو", news: "بررسی با اخبار", pat: "الگوی کندلی", fc: "پیش‌بینی ۷ روز آینده", tl: "خط روند و کانال", pa: "پرایس‌اکشن", adv: "نظر ترکیبی" };
const fmt = (n: any) => typeof n === "number" ? n.toLocaleString("en-US", { maximumFractionDigits: 8 }) : String(n ?? "—");
const Card = ({ children, className = "" }: { children: React.ReactNode; className?: string }) => <section className={`card ${className}`}>{children}</section>;

function useChart(draw: (ctx: CanvasRenderingContext2D, w: number, h: number) => void, deps: any[]) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const c = ref.current; if (!c) return;
    const w = c.clientWidth || 640, h = c.clientHeight || 340, dpr = window.devicePixelRatio || 1;
    c.width = w * dpr; c.height = h * dpr;
    const ctx = c.getContext("2d"); if (!ctx) return;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, w, h); draw(ctx, w, h);
  }, deps);
  return ref;
}
function range(ctx: CanvasRenderingContext2D, w: number, h: number, values: number[]) {
  let lo = Math.min(...values), hi = Math.max(...values); const pad = (hi - lo) * .06 || 1; lo -= pad; hi += pad;
  return { x: (i: number, n: number) => 8 + (w - 16) * i / Math.max(1, n - 1), y: (v: number) => h - 8 - (h - 16) * (v - lo) / (hi - lo) };
}
function Candles({ candles, patterns, lines, levels, swings, sweeps, manual = false, chart, forecast }: any) {
  const [points, setPoints] = useState<any[]>([]);
  const [pointError, setPointError] = useState("");
  const ids = useId();
  const cs = candles || [];
  const manualValues = (candles || []).flatMap((c: any) => [c.h, c.l])
    .concat((levels || []).map((x: any) => x.price))
    .concat((lines || []).flatMap((l: any) => [...(l.trend || []), ...(l.channel || [])].map((p: any) => p?.[1])))
    .filter((v: any) => typeof v === "number" && Number.isFinite(v));
  const ref = useChart((g, w, h) => {
     const n = cs.length || chart?.close?.length || forecast?.history?.close?.length || 0; if (!n && !forecast) return;
    const series = chart ? [chart.close, chart.tenkan, chart.kijun, chart.span_a, chart.span_b] : [];
     const vals = cs.flatMap((c: any) => [c.h, c.l])
       .concat((levels || []).map((x: any) => x.price), ...series)
       .concat((lines || []).flatMap((l: any) => [...(l.trend || []), ...(l.channel || [])].map((p: any) => p?.[1])))
       .filter((v: any) => typeof v === "number" && Number.isFinite(v));
     const r = range(g, w, h, vals), cw = (w - 16) / n, x = (i: number) => 8 + cw * (i + .5);
    cs.forEach((c: any, i: number) => { const col = c.c >= c.o ? "#22c55e" : "#ef4444"; g.strokeStyle = g.fillStyle = col; g.beginPath(); g.moveTo(x(i), r.y(c.h)); g.lineTo(x(i), r.y(c.l)); g.stroke(); g.fillRect(x(i)-Math.max(1,cw*.3), r.y(Math.max(c.o,c.c)), Math.max(2,cw*.6), Math.max(1,r.y(Math.min(c.o,c.c))-r.y(Math.max(c.o,c.c)))); });
    (levels || []).forEach((l: any) => { g.strokeStyle = l.kind === "support" ? "#22c55e" : "#ef4444"; g.setLineDash([6,4]); g.beginPath(); g.moveTo(8,r.y(l.price)); g.lineTo(w-8,r.y(l.price)); g.stroke(); g.setLineDash([]); });
    (swings || []).forEach((s: any) => { g.fillStyle="#f59e0b"; g.beginPath(); g.arc(x(s.i),r.y(s.price),3,0,7); g.fill(); });
    (sweeps || []).forEach((s: any) => { g.strokeStyle="#38bdf8"; g.beginPath(); g.arc(x(s.i),r.y(s.level),5,0,7); g.stroke(); });
    (patterns || []).forEach((p: any) => { const c=cs[p.x]; if (!c) return; g.fillStyle=p.bias==="bullish"?"#22c55e":p.bias==="bearish"?"#ef4444":"#f59e0b"; g.fillText(p.fa || "", x(p.x), r.y(p.bias==="bullish"?c.l:c.h)); });
    (lines || []).forEach((l: any) => { const seg=(a:any,b:any,col:string)=>{g.strokeStyle=col;g.beginPath();g.moveTo(x(a[0]),r.y(a[1]));g.lineTo(x(b[0]),r.y(b[1]));g.stroke()}; seg(l.trend[0],l.trend[1],l.kind==="support"?"#22c55e":"#ef4444"); seg(l.channel[0],l.channel[1],"#f59e0b"); });
    if (chart) {
      const line = (arr: any[], color: string, width = 1.3) => { g.strokeStyle=color; g.lineWidth=width; g.beginPath(); let on=false; (arr||[]).forEach((v,i) => { if (v == null) { on=false; return; } on ? g.lineTo(x(i),r.y(v)) : g.moveTo(x(i),r.y(v)); on=true; }); g.stroke(); };
      for (let i=0;i<n-1;i++) { const a=chart.span_a?.[i], b=chart.span_b?.[i], aa=chart.span_a?.[i+1], bb=chart.span_b?.[i+1]; if ([a,b,aa,bb].some(v=>v==null)) continue; g.fillStyle=(a+aa>=b+bb)?"rgba(34,197,94,.22)":"rgba(239,68,68,.22)"; g.beginPath(); g.moveTo(x(i),r.y(a)); g.lineTo(x(i+1),r.y(aa)); g.lineTo(x(i+1),r.y(bb)); g.lineTo(x(i),r.y(b)); g.closePath(); g.fill(); }
      line(chart.tenkan,"#38bdf8"); line(chart.kijun,"#f472b6"); line(chart.close,"#e6eaf2",2);
    }
    if (forecast) {
      const hc=forecast.history?.close || [], bands=forecast.bands || [], all=hc.concat(bands.flatMap((b:any)=>[b.p10,b.p90])).filter((v:any)=>typeof v==="number"), rr=range(g,w,h,all), total=hc.length+bands.length, xx=(i:number)=>8+(w-16)*i/Math.max(1,total-1), start=hc.length-1;
      g.fillStyle="rgba(56,189,248,.2)"; g.beginPath(); g.moveTo(xx(start),rr.y(forecast.price)); bands.forEach((b:any,k:number)=>g.lineTo(xx(start+k+1),rr.y(b.p90))); for(let k=bands.length-1;k>=0;k--)g.lineTo(xx(start+k+1),rr.y(bands[k].p10)); g.closePath(); g.fill();
      g.strokeStyle="#e6eaf2";g.lineWidth=2;g.beginPath();hc.forEach((v:number,i:number)=>i?g.lineTo(xx(i),rr.y(v)):g.moveTo(xx(i),rr.y(v)));g.stroke();
      g.strokeStyle="#38bdf8";g.setLineDash([6,4]);g.beginPath();g.moveTo(xx(start),rr.y(forecast.price));bands.forEach((b:any,k:number)=>g.lineTo(xx(start+k+1),rr.y(b.p50)));g.stroke();g.setLineDash([]);
    }
    points.forEach((p, i) => { if (i%2) { g.strokeStyle="#38bdf8";g.beginPath();g.moveTo(x(points[i-1].i),r.y(points[i-1].p));g.lineTo(x(p.i),r.y(p.p));g.stroke(); }});
  }, [candles, patterns, lines, levels, swings, sweeps, points, chart, forecast]);
  const bounds = manualValues.length ? { min: Math.min(...manualValues), max: Math.max(...manualValues) } : { min: 0, max: 0 };
  const [indexInput, setIndexInput] = useState("1");
  const [priceInput, setPriceInput] = useState("");
  const selectedIndex = /^\d+$/.test(indexInput) && Number(indexInput) >= 1 && Number(indexInput) <= cs.length ? Number(indexInput) - 1 : -1;
  const candleTime = (t: unknown) => {
    if (typeof t !== "number" || !Number.isFinite(t)) return `زمان خام: ${String(t ?? "نامعتبر")}`;
    const date = new Date(t * 1000);
    return Number.isNaN(date.getTime()) ? `زمان خام: ${t}` : `${date.toISOString()} (UTC)`;
  };
  const candleSummary = selectedIndex >= 0 ? (() => {
    const c = cs[selectedIndex];
    return `کندل ${selectedIndex + 1} از ${cs.length} (داده‌ها از قدیمی‌ترین به جدیدترین): زمان ${candleTime(c.t)}؛ بازشدن ${c.o}، بیشینه ${c.h}، کمینه ${c.l}، بسته‌شدن ${c.c}`;
  })() : "شماره‌ی معتبر انتخاب نشده است.";
  const select = (i: number, p: number) => {
    if (points.length % 2 === 1 && points[points.length - 1].i === i && points[points.length - 1].p === p) {
      setPointError("نقطه‌ی دوم باید با نقطه‌ی اول متفاوت باشد.");
      return;
    }
    setPointError("");
    setPoints(q => [...q, { i, p }]);
  };
  const chooseFromForm = () => {
    const rawIndex = indexInput.trim(), rawPrice = priceInput.trim();
    if (!/^\d+$/.test(rawIndex) || Number(rawIndex) < 1 || Number(rawIndex) > cs.length) {
      setPointError(`شماره‌ی کندل باید عدد صحیحی بین ۱ و ${cs.length} باشد.`);
      return;
    }
    if (!rawPrice || !Number.isFinite(Number(rawPrice)) ||
        Number(rawPrice) < bounds.min || Number(rawPrice) > bounds.max) {
      setPointError(`قیمت باید عددی بین ${fmt(bounds.min)} و ${fmt(bounds.max)} باشد.`);
      return;
    }
    select(Number(rawIndex) - 1, Number(rawPrice));
  };
  const status = !manual ? "" : !cs.length
    ? "داده‌ی کافی برای انتخاب نقطه وجود ندارد؛ نمودار فقط برای نمایش است."
    : points.length % 2 ? `نقطه‌ی اول انتخاب شد؛ برای تکمیل خط، نقطه‌ی دوم را انتخاب کنید.`
    : points.length ? `خط ${points.length / 2} رسم شد؛ دو نقطه‌ی دیگر برای خط بعدی انتخاب کنید.`
    : "هنوز خطی رسم نشده؛ نقطه‌ی اول را انتخاب کنید.";
  return <div>{manual && <div className="note" id={`${ids}-help`}>
    برای رسم دستی، شماره‌ی کندل و قیمت را وارد کنید؛ هر قیمت معتبر بین کمینه و بیشینه‌ی نمودار قابل انتخاب است. دو نقطه‌ی متفاوت یک خط می‌سازند و می‌توان از نقطه‌ای در خطوط قبلی دوباره استفاده کرد. این ابزار فقط ترسیم هندسی است و توصیه‌ی مالی نیست.
  </div>}
    <canvas ref={ref} className="analysis-chart" role="img"
     aria-label={manual ? "نمودار خط روند؛ برای رسم خط دو نقطه را انتخاب کنید" : "نمودار تحلیل قیمت"}
     aria-describedby={manual ? `${ids}-help ${ids}-status ${ids}-points` : undefined}
     style={{height: manual ? "340px" : undefined}} onClick={manual ? e => {
     const rect=e.currentTarget.getBoundingClientRect(), vals=manualValues, n=cs.length; if (!n || !vals.length) return;
     const lo=Math.min(...vals), hi=Math.max(...vals), pad=(hi-lo)*.06||1, low=lo-pad, high=hi+pad;
     const i=Math.max(0,Math.min(n-1,((e.clientX-rect.left-8)/(rect.width-16))*n-.5)), p=low+(rect.height-8-(e.clientY-rect.top))/(rect.height-16)*(high-low);
     select(i, p);
     } : undefined} />
     {manual && <><div id={`${ids}-status`} role="status" aria-live="polite">{pointError || status}</div>
        <div id={`${ids}-points`} className="note">{cs.length ? <>
         <label htmlFor={`${ids}-index`}>شماره‌ی کندل (۱ تا {cs.length})</label>
         <input id={`${ids}-index`} type="number" min={1} max={cs.length} step={1} value={indexInput} disabled={!cs.length} onChange={e => setIndexInput(e.target.value)} />
         <div aria-live="polite">کندل انتخابی: {candleSummary}. کنترل‌های صفحه‌کلید مرکز کندل را انتخاب می‌کنند؛ اشاره‌گر می‌تواند نقطه‌ای بین مرکزها را انتخاب کند.</div>
         <label htmlFor={`${ids}-price`}>قیمت ({fmt(bounds.min)} تا {fmt(bounds.max)})</label>
         <input id={`${ids}-price`} type="number" min={bounds.min} max={bounds.max} step="any" value={priceInput} disabled={!cs.length} onChange={e => setPriceInput(e.target.value)} />
         <button type="button" disabled={!cs.length} onClick={chooseFromForm}>انتخاب نقطه</button>
        </> : "داده‌ی کافی برای انتخاب نقطه وجود ندارد."}
        {points.length > 0 && <div aria-label="نقاط انتهایی خطوط دستی"><b>نقاط انتخاب‌شده:</b><ul>{points.map((p: any, i: number) => {
          const index = Math.floor(p.i);
          const location = Number.isInteger(p.i)
            ? `کندل ${index + 1}، زمان ${candleTime(cs[index]?.t)}`
            : `بین کندل ${index + 1} و ${index + 2}`;
          return <li key={i}>نقطه‌ی {i + 1}: {location}، قیمت {p.p}{i % 2 === 0 ? " (نقطه‌ی اول خط)" : " (نقطه‌ی دوم خط)"}</li>;
        })}</ul></div>}</div>
       <button type="button" className="btn-sm" onClick={()=>{ setPoints([]); setPointError(""); }}>پاک کردن خطوط دستی</button></>}
    </div>;
}
function Plan({ plan }: any) {
  if (!plan) return null;
  const down=plan.direction==="down", pct=(v:any)=>typeof v==="number" ? `${v>0?"+":""}${v.toFixed(1)}٪` : "—";
  const rows = [
    [down?"نقطه‌ی ورود (فروش)":"نقطه‌ی ورود (خرید)", `${fmt(plan.entry)} · ${plan.entry_kind==="limit"?"سفارش حد (منتظر رسیدن به سطح)":"قیمت فعلی"}`],
    ["هدف (خروج با سود)", plan.target==null?"جای مشخصی تا هدف نیست":`${fmt(plan.target)} (${pct(plan.target_pct)})`],
    ...(plan.target2!=null?[["هدف دوم",`${fmt(plan.target2)} (${pct(plan.target2_pct)})`]]:[]),
    ["حد ضرر (خروج با زیان)",`${fmt(plan.stop)} (${pct(plan.stop_pct)})`],
    ...(plan.rr!=null?[["نسبت سود به زیان",`${Number(plan.rr).toFixed(1)} به ۱`]]:[])
  ];
  return <Card><b>نقطه‌ی ورود و خروج پیشنهادی</b>{rows.map(([k,v])=><div key={k}>{k}: <b>{v}</b></div>)}<p className="note">بر پایه‌ی نزدیک‌ترین حمایت و مقاومت پرایس‌اکشن؛ حد ضرر ۱٪ آن‌سوی سطح است. آماری است، نه توصیه‌ی معامله.</p></Card>;
}
function Header({ d, priceText = "قیمت" }: any) { return <Card className="verdict"><b>{d.symbol || d.coin}{d.name ? ` · ${d.name}` : ""}</b><span>{priceText}: {fmt(d.price)} USDT</span><strong>{labels[d.verdict] || labels[d.direction] || "خنثی"}</strong></Card>; }

function Result({ option, d, timeframeLabel }: { option: AnalysisOption; d: any; timeframeLabel: string }) {
  if (option === "news") {
    const n=d.news||{}, f=d.final||{}; return <><Header d={{...d,verdict:f.verdict}}/><Card><h2>ارزیابی نهایی (۷۰٪ ایچیموکو + ۳۰٪ اخبار)</h2><p>امتیاز نهایی: {Number(f.score||0).toFixed(2)} از ۱ (منفی = نزولی، مثبت = صعودی) · ایچیموکو: {labels[d.ichimoku_verdict]} ({d.score} از {d.max_score}) · اخبار: {newsLabels[n.summary?.label] || "خبری یافت نشد"} ({n.summary?.pos||0} مثبت، {n.summary?.neg||0} منفی، {n.summary?.neutral||0} خنثی)</p>{d.probability_up?.probability_up_pct!=null&&<p className="note">احتمال صعود در ۷ روز آینده بر اساس سابقه‌ی همین سیگنال: {d.probability_up.probability_up_pct.toFixed(0)}٪ ({d.probability_up.up_count} از {d.probability_up.n} نمونه)</p>}{d.abstain&&<p className="warn">⚠ قیمت {d.cloud_distance_pct?.toFixed(0)}٪ از ابر ایچیموکو فاصله دارد؛ در داده‌های گذشته سیگنال جهتدار در این حالت قابل اعتماد نبوده، پس این حکم پیش‌بینی جهت نیست.</p>}{f.agree===false&&<p className="warn">⚠ اخبار و ایچیموکو با هم هم‌جهت نیستند؛ اطمینان به این نتیجه کمتر است.</p>}{f.agree===true&&<p className="note">اخبار و ایچیموکو هم‌جهت‌اند.</p>}{n.error&&<p className="warn">{n.error}</p>}</Card><Card><b>دلایل ایچیموکو</b><ul>{(d.reasons||[]).map((r:any,i:number)=><li key={i}>{r.text} ({r.points>0?"+":""}{r.points})</li>)}</ul></Card>{d.levels&&<Card><b>سطوح</b>{Object.entries(d.levels).map(([k,v])=><div key={k}>{levelLabels[k] || k}: {fmt(v)}</div>)}</Card>}<Plan plan={d.plan}/>{d.chart&&<Card><Candles chart={d.chart} candles={[]}/><div className="legend">● قیمت　 <span>● تنکان</span>　<span>● کیجون</span>　<span>● ابر</span></div></Card>}<Card><b>اخبار ۷ روز اخیر ({n.items?.length||0}){n.sources?.length ? ` · منابع: ${n.sources.join("، ")}` : ""}</b>{(n.items||[]).map((x:any,i:number)=><div className="news-row" key={i}><span>{x.sentiment>0?"مثبت":x.sentiment<0?"منفی":"خنثی"}</span>{x.link?<a href={x.link} target="_blank" rel="noreferrer">{x.title}</a>:x.title}<small>{x.source} · {x.ts?new Date(x.ts*1000).toLocaleDateString("en-GB"):""}</small></div>)}<p className="note">احساس خبرها فقط از روی کلمات کلیدی در تیتر حدس زده می‌شود (نه فهم واقعی متن) و دقتش آزمایش نشده است.</p></Card></>;
  }
  if (option === "ich") return <><Header d={d}/><Card><div>امتیاز: {d.score} از {d.max_score} (مثبت = صعودی، منفی = نزولی)</div><ul>{(d.reasons||[]).map((r:any,i:number)=><li key={i}>{r.text} ({r.points>0?"+":""}{r.points})</li>)}</ul>{(d.events||[]).length>0&&<><div className="note">رویدادهای ایچیموکو (اطلاعاتی):</div><ul>{d.events.map((e:any,i:number)=><li key={i}>{e.text}</li>)}</ul></>}{d.probability_up?.probability_up_pct!=null&&<p className="note">احتمال صعود در ۷ روز آینده: {d.probability_up.probability_up_pct.toFixed(0)}٪ ({d.probability_up.up_count} از {d.probability_up.n} نمونه)</p>}{d.abstain&&<p className="warn">⚠ قیمت {d.cloud_distance_pct?.toFixed(0)}٪ از ابر فاصله دارد؛ این حکم پیش‌بینی جهت نیست.</p>}{d.params&&<p className="note">تنظیمات: تنکان {d.params.tenkan}، کیجون {d.params.kijun}، سنکو B {d.params.senkou_b}، جابه‌جایی {d.params.shift}</p>}</Card><Plan plan={d.plan}/>{d.levels&&<Card><b>سطوح</b>{Object.entries(d.levels).map(([k,v])=><div key={k}>{levelLabels[k] || k}: {fmt(v)}</div>)}</Card>}<Card><Candles chart={d.chart} candles={[]}/><div className="legend">● قیمت　 ● تنکان　 ● کیجون　 ● ابر کومو</div></Card></>;
  if (option === "pat") return <><Header d={d}/><Card><Candles candles={d.candles} patterns={d.patterns}/></Card><Card><b>الگوهای ۶۰ روز اخیر ({d.patterns?.length||0})</b>{(d.patterns||[]).slice().reverse().map((p:any,i:number)=><div className="news-row" key={i}>{labels[p.bias]} · {p.fa}<small>{p.en} · {p.days_ago} روز قبل</small></div>)}<p className="note">قواعد تشخیص تقریبی‌اند و در backtest روزانه سیگنال مفیدی نشان ندادند.</p></Card></>;
  if (option === "fc") { const last=(d.bands||[]).at(-1)||{}, cal=d.calibration; return <><Header d={d} priceText="قیمت امروز"/><Card><Candles forecast={d} candles={[]}/><div className="note">قیمت گذشته · میانه‌ی پیش‌بینی · بازه‌ی ۸۰٪</div></Card><Card><b>پیش‌بینی روز ۷ام:</b>{[["p10","بازه‌ی پایین"],["p50","میانه"],["p90","بازه‌ی بالا"]].map(([k,l])=><div key={k}>{l}: {fmt(last[k])}</div>)}{cal&&<p className="note">پوشش واقعی بازه: {cal.coverage_pct.toFixed(0)}٪ (هدف ۸۰٪)؛ جهت میانه درست در {cal.direction_pct.toFixed(0)}٪ موارد (شانس ۵۰٪).</p>}<p className="note">این محدوده‌ی احتمالی بر پایه‌ی نوسان گذشته است، نه پیش‌بینی جهت یا توصیه‌ی معامله.</p></Card></>; }
  if (option === "tl") return <><Header d={d}/><Card><Candles candles={d.candles} lines={d.lines} manual/><p className="note">برای رسم دستی، دو نقطه روی نمودار کلیک کن؛ خط آبی ساخته می‌شود.</p></Card><Card><b>خطوط خودکار ({d.lines?.length||0})</b>{(d.lines||[]).map((l:any,i:number)=><div className="news-row" key={i}>خط روند {l.kind==="support"?"حمایت":"مقاومت"}{l.broken?(l.broken==="below"?" · شکسته‌شده به پایین":" · شکسته‌شده به بالا"):" · دست‌نخورده"}<small>شیب: {l.slope_pct_per_day?.toFixed?.(2)}٪ در روز · کانال موازی هم رسم شده است</small></div>)}<p className="note">شکستن خط فقط وضعیت آخرین کندل است، نه سیگنال معاملاتی.</p></Card></>;
  if (option === "pa") return <><Header d={d}/><Plan plan={d.plan}/><Card><Candles candles={d.candles} levels={d.levels} swings={d.swings} sweeps={d.sweeps}/></Card><Card>ساختار بازار: {trendLabels[d.structure?.trend] || d.structure?.trend}{d.structure?.bos&&<div>شکست ساختار (BOS) {d.structure.bos.dir==="up"?"صعودی":"نزولی"} · سطح {fmt(d.structure.bos.level)}</div>}{d.structure?.choch&&<div>تغییر کاراکتر (CHoCH) {d.structure.choch.dir==="up"?"صعودی":"نزولی"} · سطح {fmt(d.structure.choch.level)}</div>}{d.nearest_resistance&&<div>نزدیک‌ترین مقاومت: {fmt(d.nearest_resistance.price)} ({d.nearest_resistance.touches} برخورد)</div>}{d.nearest_support&&<div>نزدیک‌ترین حمایت: {fmt(d.nearest_support.price)} ({d.nearest_support.touches} برخورد)</div>}{(d.sweeps||[]).map((s:any,i:number)=><div key={i}>Liquidity Sweep {s.kind==="bullish"?"صعودی":"نزولی"} · سطح {fmt(s.level)}</div>)}<p className="note">این‌ها توصیف وضعیت قیمت هستند، نه سیگنال خرید و فروش؛ بک‌تست نشده‌اند.</p></Card></>;
  return <><Header d={d}/><Card><div>امتیاز ترکیبی: {d.score >= 0 ? "+" : ""}{Number(d.score||0).toFixed(2)} (بازه‌ی −۱ تا ۱؛ مثبت = صعودی) · {d.agree} از {d.methods} روش هم‌جهت{d.abstain?" · جهت به‌دلیل فاصله‌ی زیاد از ابر اعلام نشد":""}</div><ul>{(d.reasons||[]).map((r:any,i:number)=><li key={i}>{r.text} ({Number(r.vote||0).toFixed(2)})</li>)}</ul>{d.abstain&&<p className="warn">⚠ قیمت {d.cloud_distance_pct?.toFixed(0)}٪ از ابر ایچیموکو فاصله دارد؛ در داده‌های گذشته سیگنال جهتدار در این حالت قابل اعتماد نبوده، پس این حکم پیش‌بینی جهت نیست.</p>}<p className="note">وزن‌ها: ایچیموکو ۲، پرایس‌اکشن ۱٫۵، فیبوناچی ۱٫۵، الگوهای کندلی ۱، RSI ۰٫۵. این وزن‌ها هنوز با بک‌تست تنظیم نشده‌اند؛ آماری است، نه توصیه‌ی معامله.</p></Card><Plan plan={d.plan}/></>;
}

export default function AnalysisResults({ jobs, timeframeLabel }: { jobs: AnalysisJob[]; timeframeLabel: string }) {
  const groups = jobs.reduce<Record<string, AnalysisJob[]>>((a,j) => { (a[j.coin] ??= []).push(j); return a; }, {});
  if (!jobs.length) return null;
  return <div className="analysis-results" dir="rtl"><div className="note">{timeframeLabel}</div>{Object.entries(groups).map(([coin, items])=><div className="analysis-coin" key={coin}><h2>{coin}</h2>{items.map((j,i)=>{
    let data: any = null;
    let validationError = "";
    if (j.data !== undefined) {
      try { data = parseAnalysisResponse(j.option, j.data); }
      catch { validationError = "داده‌ی تحلیل ناقص یا نامعتبر است."; }
    }
    return <div className="analysis-result" key={`${j.option}-${i}`}><h3>{optionLabels[j.option]}</h3>{j.loading?<Card>در حال دریافت داده…</Card>:j.error?<Card className="warn">{j.error}</Card>:validationError?<Card className="warn"><span role="alert">{validationError}</span></Card>:data?<Result option={j.option} d={data} timeframeLabel={timeframeLabel}/>:null}</div>;
  })}</div>)}</div>;
}
