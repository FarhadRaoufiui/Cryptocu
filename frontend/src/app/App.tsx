import { useRef, useState, type KeyboardEvent } from "react";
import AnalysisControls, { type AnalysisJob } from "../features/analysis/controls/AnalysisControls";
import AnalysisResults from "../features/analysis/results/AnalysisResults";
import { Screen } from "../features/screens/Screen";
import { Portfolio } from "../features/portfolio/Portfolio";
import Macro from "../features/macro/Macro";

type Tab = "analysis" | "upside" | "downside" | "portfolio" | "macro";
const tabs: { id: Tab; label: string; icon: React.ReactNode }[] = [
  { id: "analysis", label: "تحلیل ارز", icon: <><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></> },
  { id: "upside", label: "سودآورها", icon: <><path d="M3 17l6-6 4 4 8-8"/><path d="M15 7h6v6"/></> },
  { id: "downside", label: "زیان‌آورها", icon: <><path d="M3 7l6 6 4-4 8 8"/><path d="M15 17h6v-6"/></> },
  { id: "portfolio", label: "سبد خرید", icon: <><rect x="3" y="7" width="18" height="13" rx="3"/><path d="M8 7V5a2 2 0 012-2h4a2 2 0 012 2v2"/></> },
  { id: "macro", label: "دلار و طلا", icon: <><circle cx="12" cy="12" r="9"/><path d="M14.5 9.2c-.4-.8-1.3-1.2-2.5-1.2-1.5 0-2.5.8-2.5 1.9s1 1.6 2.5 2.1 2.5 1 2.5 2.1-1 1.9-2.5 1.9c-1.2 0-2.1-.4-2.5-1.2M12 6.5V8m0 8v1.5"/></> },
];

export default function App() {
  const [active, setActive] = useState<Tab>("analysis");
  const [visited, setVisited] = useState<Set<Tab>>(() => new Set(["analysis"]));
  const [jobs, setJobs] = useState<AnalysisJob[]>([]);
  const [timeframe, setTimeframe] = useState("۱ روز");
  const [coin, setCoin] = useState<string>();
  const nav = useRef<HTMLElement>(null);
  function showTab(tab: Tab) {
    setActive(tab);
    setVisited(prev => new Set(prev).add(tab));
    window.scrollTo({ top: 0, left: 0 });
  }
  function analyze(symbol: string) {
    setCoin(symbol);
    showTab("analysis");
  }
  function moveFocus(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    let next: number;
    if (event.key === "ArrowLeft") next = (index + 1) % tabs.length;
    else if (event.key === "ArrowRight") next = (index + tabs.length - 1) % tabs.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = tabs.length - 1;
    else return;
    event.preventDefault();
    nav.current?.querySelector<HTMLButtonElement>(`#tab-${tabs[next].id}`)?.focus();
  }
  return <main>
    <header id="siteHeader" className="top">
      <div className="brand"><div className="logo"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M3 17l5-6 4 3 8-9"/><path d="M15 5h5v5"/></svg></div><h1>تحلیل بازار والکس</h1></div>
      <nav ref={nav} id="mainTabs" className="tabbar" role="tablist" aria-label="بخش‌ها">
        {tabs.map((tab, index) => <button type="button" key={tab.id} id={`tab-${tab.id}`} role="tab" aria-selected={active === tab.id} aria-controls={`panel-${tab.id}`} tabIndex={active === tab.id ? 0 : -1} className={`tab${active === tab.id ? " active" : ""}`} onClick={() => showTab(tab.id)} onKeyDown={event => moveFocus(event, index)}>
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{tab.icon}</svg><span>{tab.label}</span>
        </button>)}
      </nav>
      <a className="docs" href="/docs" target="_blank" rel="noopener">مستندات API</a>
    </header>
    <div id="panel-analysis" role="tabpanel" aria-labelledby="tab-analysis" hidden={active !== "analysis"}>
      <AnalysisControls externalCoin={coin} onExternalCoinConsumed={() => setCoin(undefined)} onResults={(items, label) => { setJobs(items); setTimeframe(label); }}>
        <AnalysisResults jobs={jobs} timeframeLabel={timeframe}/>
      </AnalysisControls>
    </div>
    <div id="panel-upside" role="tabpanel" aria-labelledby="tab-upside" hidden={active !== "upside"}>{visited.has("upside") && <Screen down={false} active={active === "upside"} onAnalyze={analyze}/>}</div>
    <div id="panel-downside" role="tabpanel" aria-labelledby="tab-downside" hidden={active !== "downside"}>{visited.has("downside") && <Screen down active={active === "downside"} onAnalyze={analyze}/>}</div>
    <div id="panel-portfolio" role="tabpanel" aria-labelledby="tab-portfolio" hidden={active !== "portfolio"}>{visited.has("portfolio") && <Portfolio active={active === "portfolio"} onAnalyze={analyze}/>}</div>
    <div id="panel-macro" role="tabpanel" aria-labelledby="tab-macro" hidden={active !== "macro"}>{visited.has("macro") && <Macro/>}</div>
  </main>;
}
