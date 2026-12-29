import React, { FormEvent, useEffect, useMemo, useRef, useState } from 'react';
import { requestJson } from '../../../api/client';
import { isAnalysisResponse } from '../../../api/analysis';

export type AnalysisOption = 'ich' | 'news' | 'pat' | 'fc' | 'tl' | 'pa' | 'adv';
export type AnalysisJob = { coin: string; option: AnalysisOption; data?: unknown; error?: string; loading?: boolean };
export type AnalysisControlsProps = {
  onResults: (jobs: AnalysisJob[], timeframeLabel: string) => void;
  externalCoin?: string;
  onExternalCoinConsumed?: () => void;
  children?: React.ReactNode;
};

const OPTIONS: Array<[AnalysisOption, string]> = [
  ['ich', 'تحلیل ایچیموکو'], ['news', 'بررسی همراه با اخبار (شامل ایچیموکو)'],
  ['pat', 'الگوی کندلی روی نمودار'], ['fc', 'پیش‌بینی ۷ روز آینده'],
  ['tl', 'خط روند و کانال'], ['pa', 'پرایس‌اکشن (ساختار، سطوح، Sweep)'], ['adv', 'نظر ترکیبی (همه‌ی روش‌ها با هم)'],
];
const URLS: Record<AnalysisOption, string> = { ich: '/api/v1/analyze', news: '/api/v1/analyze-news', pat: '/api/v1/patterns', fc: '/api/v1/forecast', tl: '/api/v1/lines', pa: '/api/v1/price-action', adv: '/api/v1/advice' };
const TIMES: Record<string, string> = { '1': '۱ دقیقه', '15': '۱۵ دقیقه', '60': '۱ ساعت', '240': '۴ ساعت', '480': '۸ ساعت', '720': '۱۲ ساعت', '1D': '۱ روز', '2D': '۲ روز', '3D': '۳ روز' };
const STORAGE = 'wallex-analysis-options-v1';
const norm = (v: string) => v.trim().toUpperCase().replace(/[^A-Z0-9]/g, '').replace(/(USDT|TMN)$/, '');
type Meta = { base: string; symbol?: string; fa?: string };
type Source = { name: string; count?: number };
type Landing = { title: string; link?: string; source?: string };
const isRecord = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object';
const isMeta = (v: unknown): v is Meta => isRecord(v) && typeof v.base === 'string';
const isMetaList = (v: unknown): v is Meta[] => Array.isArray(v) && v.every(isMeta);
const isSource = (v: unknown): v is Source => isRecord(v) && typeof v.name === 'string' && (v.count === undefined || typeof v.count === 'number');
const isSourceList = (v: unknown): v is Source[] => Array.isArray(v) && v.every(isSource);
const isLanding = (v: unknown): v is { headlines: Landing[] } => isRecord(v) && Array.isArray(v.headlines)
  && v.headlines.every(x => isRecord(x) && typeof x.title === 'string');

export default function AnalysisControls({ onResults, externalCoin, onExternalCoinConsumed, children }: AnalysisControlsProps) {
  const [catalog, setCatalog] = useState<Meta[]>([]);
  const [query, setQuery] = useState('');
  const [coins, setCoins] = useState<string[]>([]);
  const [timeframe, setTimeframe] = useState('1D');
  const [options, setOptions] = useState<AnalysisOption[]>(() => {
    try { const x = JSON.parse(localStorage.getItem(STORAGE) || 'null'); if (Array.isArray(x) && x.every(v => OPTIONS.some(([k]) => k === v))) return x; } catch {}
    return ['ich'];
  });
  const [draft, setDraft] = useState(options);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [tenkan, setTenkan] = useState(9), [kijun, setKijun] = useState(26), [senkou, setSenkou] = useState(52), [shift, setShift] = useState(26);
  const [newsCount, setNewsCount] = useState('15'), [feeds, setFeeds] = useState<string[]>([]);
  const [sources, setSources] = useState<Source[]>([]), [sourceSelection, setSourceSelection] = useState<string[]>([]), [sourcesCoin, setSourcesCoin] = useState('');
  const [pending, setPending] = useState(false), [validationError, setValidationError] = useState('');
  const [landing, setLanding] = useState<Landing[] | null>(null);
  const requestId = useRef(0);
  const dialog = useRef<HTMLDialogElement>(null);
  const returnFocus = useRef<HTMLElement | null>(null);
  const sourceRequestId = useRef(0);
  const analysisController = useRef<AbortController | null>(null);
  const sourceController = useRef<AbortController | null>(null);
  const mounted = useRef(true);
  useEffect(() => () => {
    mounted.current = false;
    analysisController.current?.abort();
    sourceController.current?.abort();
  }, []);

  useEffect(() => { const c = new AbortController(); void requestJson('/api/v1/symbols-meta', isMetaList, c.signal).then(setCatalog).catch(e => { if (e?.name !== 'AbortError') setCatalog([]); }); return () => c.abort(); }, []);
  useEffect(() => {
    const c = new AbortController();
    void requestJson('/api/v1/landing-summary', isLanding, c.signal).then(d => setLanding(d.headlines.slice(0, 4))).catch(e => { if (e?.name !== 'AbortError') setLanding(null); });
    return () => c.abort();
  }, []);
  useEffect(() => {
    if (dialogOpen) {
      if (dialog.current && typeof dialog.current.showModal === 'function' && !dialog.current.open) {
        dialog.current.showModal();
        (dialog.current.querySelector('input') as HTMLElement | null)?.focus();
      }
    } else if (dialog.current?.open) dialog.current.close();
  }, [dialogOpen]);
  const closeFilters = () => {
    setDialogOpen(false);
    requestAnimationFrame(() => {
      const opener = returnFocus.current;
      if (opener?.isConnected && !opener.hasAttribute('disabled')) opener.focus();
      returnFocus.current = null;
    });
  };
  const trapDialogFocus = (e: React.KeyboardEvent<HTMLDialogElement>) => {
    if (e.key !== 'Tab' || !dialog.current) return;
    const focusable = Array.from(dialog.current.querySelectorAll<HTMLElement>(
      'button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])',
    )).filter(el => el.offsetParent !== null);
    if (!focusable.length) return;
    const first = focusable[0], last = focusable[focusable.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  };
  useEffect(() => {
    if (!externalCoin) return;
    const c = norm(externalCoin); if (c) { const selected = coins.includes(c) ? coins : [...coins, c]; setCoins(selected); run(selected, true); }
    onExternalCoinConsumed?.();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [externalCoin]);
  useEffect(() => { if (options.includes('news') && coins[0] && sourcesCoin !== coins[0]) void loadSources(coins[0]); }, [options, coins, sourcesCoin]);

  const suggestions = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? catalog.filter(x => String(x.base || '').toLowerCase().includes(q) || String(x.symbol || '').toLowerCase().includes(q) || String(x.fa || '').includes(q)).slice(0, 50) : [];
  }, [catalog, query]);
  const add = (c: string) => setCoins(old => old.includes(c) ? old : [...old, c]);
  const params = () => `&tenkan=${tenkan}&kijun=${kijun}&senkou_b=${senkou}&shift=${shift}`;

  async function run(selected = coins, fromSuggestion = false) {
    if (!selected.length || !options.length) { setValidationError(!options.length ? 'حداقل یک گزینه را تیک بزن.' : ''); return; }
    setValidationError('');
    setPending(true);
    analysisController.current?.abort();
    const controller = new AbortController();
    analysisController.current = controller;
    const runId = ++requestId.current;
    const picked = options.includes('news') ? options.filter(x => x !== 'ich') : options;
    const jobs: AnalysisJob[] = selected.flatMap(coin => picked.map(option => ({ coin, option, loading: true })));
    onResults([...jobs], TIMES[timeframe] || timeframe);
    const update = (i: number, patch: Partial<AnalysisJob>) => {
      if (!mounted.current || runId !== requestId.current) return;
      jobs[i] = { ...jobs[i], ...patch, loading: false }; onResults([...jobs], TIMES[timeframe] || timeframe);
    };
    await Promise.all(jobs.map(async (job, i) => {
      try {
        let url = `${URLS[job.option]}?symbol=${encodeURIComponent(job.coin + 'USDT')}&resolution=${encodeURIComponent(timeframe)}`;
        if (job.option === 'ich' || job.option === 'news') url += params();
        if (job.option === 'news') {
          url += `&news_count=${encodeURIComponent(newsCount)}`;
          if (sourceSelection.length && sourcesCoin === job.coin && (!fromSuggestion || sourcesCoin === job.coin)) url += `&sources=${encodeURIComponent(sourceSelection.join(','))}`;
          if (feeds.length) url += `&feeds=${encodeURIComponent(feeds.join(','))}`;
        }
        const data = await requestJson(url, value => isAnalysisResponse(job.option, value), controller.signal);
        update(i, { data });
      } catch (e) { if (controller.signal.aborted || (e instanceof DOMException && e.name === 'AbortError')) return; update(i, { error: e instanceof Error ? e.message : 'ارتباط با برنامه برقرار نشد.' }); }
    }));
    if (mounted.current && runId === requestId.current) setPending(false);
  }
  const submit = (e: FormEvent) => { e.preventDefault(); const c = norm(query); if (c) add(c); setQuery(''); run(c ? [...coins, ...(coins.includes(c) ? [] : [c])] : coins); };
  async function loadSources(coin = coins[0], feedList = feeds) {
    if (!coin) return;
    const request = ++sourceRequestId.current;
    sourceController.current?.abort();
    const controller = new AbortController();
    sourceController.current = controller;
    setSourcesCoin('');
    try {
      const x = await requestJson(`/api/v1/news-sources?symbol=${encodeURIComponent(coin + 'USDT')}${feedList.length ? `&feeds=${encodeURIComponent(feedList.join(','))}` : ''}`, isSourceList, controller.signal);
      if (request !== sourceRequestId.current || coin !== coins[0]) return;
      setSources(Array.isArray(x) ? x : []); setSourceSelection([]); setSourcesCoin(coin);
    } catch {
      if (controller.signal.aborted) return;
      if (request !== sourceRequestId.current || coin !== coins[0]) return;
      setSources([]); setSourceSelection([]); setSourcesCoin(coin);
    }
  }

  return <div className="analysis-controls" dir="rtl">
    <form onSubmit={submit}><div className="coin-search">
      <input value={query} onChange={e => setQuery(e.target.value)} onFocus={() => {}} placeholder="نماد یا نام فارسی ارز را وارد کنید" aria-label="جست‌وجوی ارز" autoComplete="off" />
      {suggestions.length > 0 && <div className="coin-suggestions" role="listbox">{suggestions.map(x => <button type="button" className="coin-suggestion" key={x.base} onMouseDown={e => e.preventDefault()} onClick={() => { setQuery(''); run([norm(x.base)], true); }}><span className="coin-suggestion-symbol">{x.base}</span><span className="coin-suggestion-name">{x.fa || 'نام فارسی ثبت نشده'}</span></button>)}</div>}
    </div>
      <select value={timeframe} onChange={e => setTimeframe(e.target.value)} title="تایم‌فریم">{Object.entries(TIMES).map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
      <button type="submit" disabled={pending}>تحلیل</button><button type="button" onClick={e => { returnFocus.current = e.currentTarget; setDraft(options); setDialogOpen(true); }}>فیلترها</button>
    </form>
    <div className="opts">{coins.map(c => <label key={c}><span>{c}</span><button type="button" onClick={() => setCoins(x => x.filter(v => v !== c))}>×</button></label>)}</div>
    <dialog ref={dialog} className="filter-dialog" aria-labelledby="analysis-filter-title" onKeyDown={trapDialogFocus} onCancel={e => { e.preventDefault(); closeFilters(); }}>
      <div className="filter-dialog-head"><h2 id="analysis-filter-title">فیلترهای تحلیل</h2></div>
      <div className="filter-options">
        <label className="filter-option filter-all"><input type="checkbox" checked={draft.length === OPTIONS.length} onChange={e => setDraft(e.target.checked ? OPTIONS.map(x => x[0]) : [])} /> انتخاب همه</label>
        {OPTIONS.map(([k, label]) => <label className="filter-option" key={k}><input type="checkbox" checked={draft.includes(k)} onChange={e => setDraft(x => e.target.checked ? [...x, k] : x.filter(v => v !== k))} /> {label}</label>)}
      </div>
      <div className="filter-actions"><button id="filterSave" type="button" onClick={() => { setOptions(draft); try { localStorage.setItem(STORAGE, JSON.stringify(draft)); } catch {} closeFilters(); }}>ذخیره فیلترها</button><button type="button" onClick={closeFilters}>انصراف</button></div>
    </dialog>
    {(options.includes('ich') || options.includes('news')) && <div id="ichOpts" className="opts"><label>تنکان <input type="number" min="2" max="100" value={tenkan} onChange={e => setTenkan(+e.target.value)} /></label><label>کیجون <input type="number" min="3" max="150" value={kijun} onChange={e => setKijun(+e.target.value)} /></label><label>سنکو B <input type="number" min="4" max="200" value={senkou} onChange={e => setSenkou(+e.target.value)} /></label><label>جابه‌جایی <input type="number" min="1" max="100" value={shift} onChange={e => setShift(+e.target.value)} /></label><button type="button" className="btn-sm" onClick={() => { setTenkan(9); setKijun(26); setSenkou(52); setShift(26); }}>بازگشت به پیش‌فرض</button></div>}
    {options.includes('news') && <div id="newsOpts" className="opts"><label>تعداد خبر <select value={newsCount} onChange={e => setNewsCount(e.target.value)}>{['5','10','15','25','50'].map(x => <option key={x}>{x}</option>)}</select></label><button type="button" onClick={() => loadSources()}>بارگذاری منابع</button>{sourcesCoin === coins[0] && sources.length > 0 && <label><input type="checkbox" checked={sourceSelection.length === sources.length} onChange={e => setSourceSelection(e.target.checked ? sources.map(s => s.name) : [])} /> همه منابع</label>}{sources.map(s => <label key={s.name}><input type="checkbox" checked={sourceSelection.includes(s.name)} onChange={e => setSourceSelection(x => e.target.checked ? [...x, s.name] : x.filter(v => v !== s.name))} /> {s.name} ({s.count})</label>)}<input id="feedUrl" placeholder="لینک RSS یک سایت خبری (https://…)" /><button type="button" className="btn-sm" onClick={() => { const el = document.getElementById('feedUrl') as HTMLInputElement; const u = el.value.trim(); if (!/^https?:\/\/\S+$/i.test(u)) return; if (feeds.length >= 3 || feeds.includes(u)) return; const next = [...feeds, u]; setFeeds(next); el.value = ''; void loadSources(coins[0], next); }}>افزودن لینک</button>{feeds.map(u => <label key={u}>{new URL(u).hostname}<button type="button" onClick={() => { const next = feeds.filter(v => v !== u); setFeeds(next); void loadSources(coins[0], next); }}>×</button></label>)}</div>}
    {validationError && <div className="card err" role="alert">{validationError}</div>}
    {children}
    <p className="note">این ابزار فقط یک اندیکاتور و داده‌های آماری را می‌خواند؛ پیش‌بینی قطعی یا توصیه‌ی خرید و فروش نیست.</p>
    <section className="landing-summary" aria-label="گزارش سریع بازار"><div className="report-block news-report"><h2>اخبار دلار و طلا از منابع ایرانی</h2><div className="news-cards">
      {landing === null ? 'گزارش فعلاً در دسترس نیست.' : !landing.length ? 'خبری در دسترس نیست.' : landing.map((item, i) => {
        const safe = typeof item.link === 'string' && /^https?:\/\//i.test(item.link) ? item.link : undefined;
        return safe ? <a className="news-card" key={`${item.title}-${i}`} href={safe} target="_blank" rel="noopener noreferrer"><span>{item.title || 'خبر بدون عنوان'}</span><small>{item.source || 'منبع نامشخص'}</small></a>
          : <div className="news-card" key={`${item.title}-${i}`}><span>{item.title || 'خبر بدون عنوان'}</span><small>{item.source || 'منبع نامشخص'}</small></div>;
      })}
    </div></div></section>
  </div>;
}
