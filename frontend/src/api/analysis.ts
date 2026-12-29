/**
 * The analysis endpoints intentionally return different objects.  Keep the
 * boundary typed, but do not make optional analytical fields mandatory: old
 * servers and neutral results legitimately omit them.
 */
export type AnalysisOption = "ich" | "news" | "pat" | "fc" | "tl" | "pa" | "adv";
export type JsonObject = Record<string, unknown>;
export type FiniteNumber = number;
export type Candle = { t: number; o: number; h: number; l: number; c: number; v?: number };
export type ChartSeries = { close: number[]; tenkan?: Array<number | null>; kijun?: Array<number | null>; span_a?: Array<number | null>; span_b?: Array<number | null> };
export type ForecastBand = { p10: number; p50: number; p90: number; t?: number; day?: number };
export type TrendLine = { kind: string; trend: [[number, number], [number, number]]; channel: [[number, number], [number, number]]; broken?: string | boolean };
export type TradePlan = { entry: number; stop: number; target?: number | null; target2?: number | null; [key: string]: unknown };
export interface AnalysisBase { symbol: string; [key: string]: unknown }
export interface IchimokuResponse extends AnalysisBase { score: number; max_score: number; reasons: unknown[]; chart?: ChartSeries; plan?: TradePlan | null }
export interface NewsResponse extends AnalysisBase { news: JsonObject; final: JsonObject; reasons?: unknown[]; chart?: ChartSeries; plan?: TradePlan | null }
export interface PatternsResponse extends AnalysisBase { candles: Candle[]; patterns: unknown[] }
export interface ForecastResponse extends AnalysisBase { history: { close: number[]; t?: number[] }; bands: ForecastBand[] }
export interface LinesResponse extends AnalysisBase { candles: Candle[]; lines: TrendLine[] }
export interface PriceActionResponse extends AnalysisBase { candles: Candle[]; structure: JsonObject; plan?: TradePlan | null }
export interface AdviceResponse extends AnalysisBase { score: number; reasons: unknown[]; plan?: TradePlan | null }
export type AnalysisResponse = IchimokuResponse | NewsResponse | PatternsResponse | ForecastResponse | LinesResponse | PriceActionResponse | AdviceResponse;

const bad = "داده‌ی تحلیل ناقص یا نامعتبر است.";
const object = (v: unknown): v is JsonObject => typeof v === "object" && v !== null && !Array.isArray(v);
const nonEmptyString = (v: unknown): v is string => typeof v === "string" && v.trim().length > 0;
const array = (v: unknown): v is unknown[] => Array.isArray(v);
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const finiteArray = (v: unknown): v is number[] => array(v) && v.every(finite);
const series = (v: unknown): v is Array<number | null> => array(v) && v.every(x => x === null || finite(x));
const candle = (v: unknown): v is Candle => object(v) && finite(v.t) && finite(v.o) && finite(v.h) && finite(v.l) && finite(v.c) &&
  (v.v === undefined || finite(v.v));
const candles = (v: unknown): v is Candle[] => array(v) && v.every(candle);
const chart = (v: unknown): v is ChartSeries => object(v) && finiteArray(v.close) &&
  (v.tenkan === undefined || series(v.tenkan)) && (v.kijun === undefined || series(v.kijun)) &&
  (v.span_a === undefined || series(v.span_a)) && (v.span_b === undefined || series(v.span_b));
const plan = (v: unknown): v is TradePlan => v === null || (object(v) && finite(v.entry) && finite(v.stop) &&
  (v.target === undefined || v.target === null || finite(v.target)) &&
  (v.target2 === undefined || v.target2 === null || finite(v.target2)));
const pair = (v: unknown): v is [number, number] => array(v) && v.length === 2 && finite(v[0]) && finite(v[1]);
const line = (v: unknown): v is TrendLine => object(v) && nonEmptyString(v.kind) &&
  array(v.trend) && v.trend.length === 2 && pair(v.trend[0]) && pair(v.trend[1]) &&
  array(v.channel) && v.channel.length === 2 && pair(v.channel[0]) && pair(v.channel[1]);
const levelMap = (v: unknown) => object(v) && Object.values(v).every(finite);
const news = (v: JsonObject) => object(v.summary) &&
  (v.items === undefined || (array(v.items) && v.items.every(x => object(x) &&
    (x.title === undefined || typeof x.title === "string") &&
    (x.source === undefined || typeof x.source === "string") &&
    (x.link === undefined || typeof x.link === "string") &&
    (x.sentiment === undefined || finite(x.sentiment))))) &&
  (v.sources === undefined || (array(v.sources) && v.sources.every(x => typeof x === "string")));
const validOptionalCommon = (v: JsonObject) => (v.chart === undefined || chart(v.chart)) && (v.plan === undefined || plan(v.plan));

/** Validate only the fields which every response of an option must have. */
export function isAnalysisResponse(option: AnalysisOption, value: unknown): value is AnalysisResponse {
  if (!object(value) || !nonEmptyString(value.symbol)) return false;
  switch (option) {
    case "ich":
      return typeof value.score === "number" && typeof value.max_score === "number" &&
        finite(value.score) && finite(value.max_score) && array(value.reasons) && validOptionalCommon(value);
    case "news":
      return object(value.news) && news(value.news) && object(value.final) &&
        (value.reasons === undefined || array(value.reasons)) &&
        (value.levels === undefined || levelMap(value.levels)) && validOptionalCommon(value);
    case "pat":
      return candles(value.candles) && array(value.patterns);
    case "fc":
      return object(value.history) && finiteArray(value.history.close) &&
        (value.history.t === undefined || finiteArray(value.history.t)) &&
        array(value.bands) && value.bands.every(b => object(b) && finite(b.p10) && finite(b.p50) && finite(b.p90)) &&
        (value.calibration === undefined || (object(value.calibration) &&
          finite(value.calibration.coverage_pct) && finite(value.calibration.direction_pct)));
    case "tl":
      return candles(value.candles) && array(value.lines) && value.lines.every(line);
    case "pa":
      return candles(value.candles) && object(value.structure) &&
        (value.levels === undefined || (array(value.levels) && value.levels.every(x => object(x) && finite(x.price)))) &&
        (value.swings === undefined || array(value.swings)) &&
        (value.sweeps === undefined || array(value.sweeps)) && validOptionalCommon(value);
    case "adv":
      return finite(value.score) && array(value.reasons) && validOptionalCommon(value);
  }
}

export function parseAnalysisResponse(option: AnalysisOption, value: unknown): AnalysisResponse {
  if (!isAnalysisResponse(option, value)) throw new Error(bad);
  return value;
}

export const ANALYSIS_DATA_ERROR = bad;
