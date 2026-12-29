import { requestJson } from "./client";

export type ScreenRow = {
  symbol: string; base: string; price: number; expected_pct: number;
  upside_p90_pct: number; downside_p10_pct: number; potential: number;
  score: number; hist_pct: number; hist_n: number; leverage?: number;
  rsi?: number; fa?: string; pa_bias?: string; plan?: { entry: number; stop: number; target?: number; rr?: number };
  advice?: { direction?: string; agree?: number; methods?: number; abstain?: boolean };
  explain?: { steps?: Array<{ title: string; text: string; ok?: boolean; applied?: boolean }>; ichimoku?: Array<{ points: number; text: string }>; advice?: { direction?: string; agree?: number; methods?: number; reasons?: Array<{ text: string }> }; rank?: string };
  pick_reason?: string;
};
export type ScreenResponse = { hours?: number; days?: number; rows: ScreenRow[]; total: number; screened: number; errors: number };
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const optionalFinite = (v: unknown) => v === undefined || v === null || finite(v);
export function isScreenResponse(v: unknown): v is ScreenResponse {
  if (!v || typeof v !== "object") return false;
  const x = v as Record<string, unknown>;
  if (!Array.isArray(x.rows) || !finite(x.total) || !finite(x.screened) || !finite(x.errors)
    || !optionalFinite(x.hours) || !optionalFinite(x.days)) return false;
  return x.rows.every((r): r is ScreenRow => {
    if (!r || typeof r !== "object") return false;
    const a = r as Record<string, unknown>;
    return typeof a.symbol === "string" && typeof a.base === "string"
      && ["price","expected_pct","upside_p90_pct","downside_p10_pct","potential","score","hist_pct","hist_n"].every(k => finite(a[k]))
      && optionalFinite(a.leverage) && optionalFinite(a.rsi);
  });
}
export function fetchScreen(url: string, signal?: AbortSignal) {
  return requestJson<ScreenResponse>(url, isScreenResponse, signal);
}
