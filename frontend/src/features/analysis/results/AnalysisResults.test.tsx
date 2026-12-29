import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import AnalysisResults from "./AnalysisResults";
import { isAnalysisResponse } from "../../../api/analysis";

describe("AnalysisResults", () => {
  it("renders no timeframe or disclaimer before jobs exist", () => {
    const { container } = render(<AnalysisResults timeframeLabel="۱ روزه" jobs={[]} />);
    expect(container.firstChild).toBeNull();
  });
  it("groups coins and keeps loading/error independent", () => {
    render(<AnalysisResults timeframeLabel="۱ روزه" jobs={[
      { coin: "BTC", option: "ich", loading: true },
      { coin: "BTC", option: "pa", error: "خطا" },
      { coin: "ETH", option: "adv", data: { symbol: "ETH", score: .2, agree: 2, methods: 5, reasons: [] } },
    ]}/>);
    expect(screen.getByText("در حال دریافت داده…")).toBeTruthy();
    expect(screen.getByText("خطا")).toBeTruthy();
    expect(screen.getAllByText("ETH").length).toBeGreaterThan(0);
    expect(screen.getByText("۱ روزه")).toBeTruthy();
  });
  it("renders fixture-shaped news, final score, Persian sentiment and Ichimoku details", () => {
    render(<AnalysisResults timeframeLabel="۱ روزه" jobs={[{ coin:"BTC", option:"news", data:{
      symbol:"BTCUSDT", score:3, max_score:5, ichimoku_verdict:"bullish",
      reasons:[{text:"ابر صعودی",points:2}], events:[{text:"تقاطع صعودی"}],
      levels:{tenkan:100,kijun:90,cloud_top:110,cloud_bottom:80},
      chart:{close:[90,100],tenkan:[92,96],kijun:[88,90],span_a:[90,93],span_b:[85,87]},
      final:{score:.42,verdict:"bullish",agree:true}, news:{summary:{label:"positive",pos:2,neg:0,neutral:1},sources:["Reuters"],items:[]},
      plan:{direction:"up",entry:100,entry_kind:"limit",target:110,target_pct:10,stop:95,stop_pct:-5,rr:2}
    }}]}/>);
    expect(screen.getByText(/امتیاز نهایی: 0.42/)).toBeTruthy();
    expect(screen.getByText(/اخبار: مثبت/)).toBeTruthy();
    expect(screen.getByText(/منابع: Reuters/)).toBeTruthy();
    expect(screen.getByText(/هدف \(خروج با سود\)/)).toBeTruthy();
    expect(screen.queryByText("target_pct")).toBeNull();
  });
  it("explains combined-advice abstention", () => {
    render(<AnalysisResults timeframeLabel="۱ روزه" jobs={[{coin:"BTC",option:"adv",data:{symbol:"BTC",score:0,agree:2,methods:5,reasons:[],abstain:true,cloud_distance_pct:18}}]}/>);
    expect(screen.getByText(/جهت به‌دلیل فاصله‌ی زیاد از ابر اعلام نشد/)).toBeTruthy();
    expect(screen.getByText(/این حکم پیش‌بینی جهت نیست/)).toBeTruthy();
  });
  it("localizes Ichimoku level keys and price-action trend values", () => {
    render(<AnalysisResults timeframeLabel="۱ روزه" jobs={[
      {coin:"BTC",option:"ich",data:{symbol:"BTC",score:1,max_score:5,reasons:[],levels:{tenkan:1,kijun:2,cloud_top:3,cloud_bottom:0},chart:{close:[],tenkan:[],kijun:[],span_a:[],span_b:[]}}},
      {coin:"ETH",option:"pa",data:{symbol:"ETH",price:2,candles:[],structure:{trend:"range"},levels:[],swings:[],sweeps:[]}}
    ]}/>);
    expect(screen.getByText((t) => t.startsWith("تنکان (Tenkan)"))).toBeTruthy();
    expect(screen.getByText((t) => t.startsWith("لبه‌ی بالای ابر (Kumo)"))).toBeTruthy();
    expect(screen.getByText((t) => t.includes("رنج / بدون ساختار مشخص"))).toBeTruthy();
    expect(screen.queryByText("cloud_top")).toBeNull();
  });
  it("does not render malformed API data as a chart", () => {
    render(<AnalysisResults timeframeLabel="۱ روزه" jobs={[{coin:"BTC", option:"fc", data:{symbol:"BTC", bands:"bad"}}]}/>);
    expect(screen.getByRole("alert")).toHaveTextContent("داده‌ی تحلیل ناقص یا نامعتبر است.");
    expect(document.querySelector("canvas")).toBeNull();
  });
  it("rejects malformed nested chart, candles, bands, and trendline points", () => {
    expect(isAnalysisResponse("ich", { symbol: "BTC", score: 0, max_score: 0, reasons: [], chart: { close: [1, NaN] } })).toBe(false);
    expect(isAnalysisResponse("pat", { symbol: "BTC", candles: [{ t: 1, o: 1, h: 2, l: 0, c: "bad" }], patterns: [] })).toBe(false);
    expect(isAnalysisResponse("fc", { symbol: "BTC", history: { close: [] }, bands: [{ p10: 1, p50: 2, p90: Infinity }] })).toBe(false);
    expect(isAnalysisResponse("tl", { symbol: "BTC", candles: [], lines: [{ kind: "support", trend: [[0, 1], [1, 2]], channel: [[0, 1], [1, "bad"]] }] })).toBe(false);
  });
  it("accepts legitimate neutral and empty-array responses", () => {
    expect(isAnalysisResponse("pat", { symbol: "BTC", candles: [], patterns: [] })).toBe(true);
    expect(isAnalysisResponse("tl", { symbol: "BTC", candles: [], lines: [] })).toBe(true);
    expect(isAnalysisResponse("adv", { symbol: "BTC", score: 0, reasons: [] })).toBe(true);
  });
});
