import { requestJson } from "./client";

export type MacroPlan = {
  entry_kind: string;
  entry: number;
  target: number | null;
  target_pct: number | null;
  stop: number;
  stop_pct: number | null;
  rr: number | null;
};

export type MacroHorizon = {
  days?: number | null;
  hours?: number | null;
  label?: string;
  period?: string;
  target_date?: string;
  enough_data?: boolean;
  expected: number;
  expected_change_pct: number;
  low: number;
  high: number;
  verdict: "bullish" | "bearish" | "neutral";
  plan: MacroPlan;
};

export type MacroNewsBreakdown = { label: string; pos: number; neg: number; neutral: number };
export type MacroAsset = {
  key?: string;
  symbol?: string;
  title: string;
  price: number;
  unit: string;
  rsi: number | null;
  horizons: MacroHorizon[];
  news: {
    pos: number; neg: number; neutral: number; label: string;
    categories?: Record<string, MacroNewsBreakdown>;
  };
  weights: Record<string, number>;
};
export type MacroHeadline = { category: string; title: string; link?: string; source: string };
export type MacroData = {
  errors: string[];
  assets: MacroAsset[];
  headlines?: MacroHeadline[];
  categories: Record<string, string>;
};

const finite = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);
const nullableFinite = (x: unknown): x is number | null => x === null || finite(x);
const record = (x: unknown): x is Record<string, unknown> => !!x && typeof x === "object" && !Array.isArray(x);
const plan = (x: unknown): x is MacroPlan => record(x)
  && typeof x.entry_kind === "string" && finite(x.entry) && nullableFinite(x.target)
  && nullableFinite(x.target_pct) && finite(x.stop) && nullableFinite(x.stop_pct) && nullableFinite(x.rr);
const horizon = (x: unknown): x is MacroHorizon => record(x)
  && finite(x.expected) && finite(x.expected_change_pct) && finite(x.low) && finite(x.high)
  && typeof x.verdict === "string" && plan(x.plan)
  && (x.verdict === "bullish" || x.verdict === "bearish" || x.verdict === "neutral")
  && (x.days === undefined || x.days === null || finite(x.days))
  && (x.hours === undefined || x.hours === null || finite(x.hours))
  && (x.label === undefined || typeof x.label === "string")
  && (x.target_date === undefined || typeof x.target_date === "string")
  && (x.period === undefined || typeof x.period === "string")
  && (x.enough_data === undefined || typeof x.enough_data === "boolean");
const newsBreakdown = (x: unknown): x is MacroNewsBreakdown => record(x)
  && typeof x.label === "string" && finite(x.pos) && finite(x.neg) && finite(x.neutral);
const asset = (x: unknown): x is MacroAsset => record(x) && typeof x.title === "string" && finite(x.price)
  && typeof x.unit === "string" && nullableFinite(x.rsi) && Array.isArray(x.horizons) && x.horizons.every(horizon)
  && record(x.news) && finite(x.news.pos) && finite(x.news.neg) && finite(x.news.neutral)
  && typeof x.news.label === "string" && record(x.weights) && Object.values(x.weights).every(finite)
  && (x.news.categories === undefined || (record(x.news.categories) && Object.values(x.news.categories).every(newsBreakdown)));

export function isMacroData(value: unknown): value is MacroData {
  if (!record(value) || !Array.isArray(value.errors) || !value.errors.every(x => typeof x === "string")
      || !Array.isArray(value.assets) || !value.assets.every(asset)
      || !record(value.categories) || !Object.values(value.categories).every(x => typeof x === "string")) return false;
  return value.headlines === undefined || (Array.isArray(value.headlines) && value.headlines.every(x =>
    record(x) && typeof x.category === "string" && typeof x.title === "string" && typeof x.source === "string"
      && (x.link === undefined || typeof x.link === "string")));
}

export function fetchMacro(refresh = false, signal?: AbortSignal): Promise<MacroData> {
  return requestJson(`/api/v1/macro${refresh ? "?refresh=1" : ""}`, isMacroData, signal);
}
