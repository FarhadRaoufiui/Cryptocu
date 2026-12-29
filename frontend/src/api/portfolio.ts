import { requestJson } from "./client";
export type Position = { base: string; price: number; expected_pct: number; upside_p90_pct: number; downside_p10_pct: number; quantity: number; weight_pct: number; hist_pct: number; hist_n: number; direction?: string; fa?: string; step?: number | null; amount_tmn?: number | null; amount_usdt?: number | null; plan?: { direction?: string; entry: number; target?: number | null; target_pct?: number | null; target2?: number | null; target2_pct?: number | null; stop: number; stop_pct?: number | null; rr?: number | null; entry_kind?: string }; explain?: { steps?: Array<{title:string;text:string;ok?:boolean}>; ichimoku?: Array<{points:number;text:string}>; rank?:string }; pick_reason?: string };
export type PortfolioProfile = { profile: string; label: string; desc: string; expected_pct: number; best_pct: number; worst_pct: number; reserve_pct: number; reserve_tmn?: number | null; reserve_usdt?: number | null; positions: Position[] };
export type PortfolioResponse = { amount: number; currency: "TMN" | "USDT"; budget_usdt: number; budget_tmn?: number | null; usdt_tmn?: number | null; direction: string; days?: number | null; hours?: number | null; total: number; errors: number; portfolios: Record<"aggressive"|"balanced"|"low_risk", PortfolioProfile> };
const finite = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
export function isPortfolioResponse(v: unknown): v is PortfolioResponse {
  if (!v || typeof v !== "object") return false;
  const x = v as Record<string, unknown>, p = x.portfolios;
  if (!(x.currency === "TMN" || x.currency === "USDT") || !finite(x.amount) || !finite(x.budget_usdt) || !finite(x.total) || !finite(x.errors)
    || (x.budget_tmn != null && !finite(x.budget_tmn)) || (x.usdt_tmn != null && !finite(x.usdt_tmn))
    || !p || typeof p !== "object") return false;
  return ["aggressive","balanced","low_risk"].every(k => {
    const profile = (p as Record<string, unknown>)[k];
    if (!profile || typeof profile !== "object") return false;
    const q = profile as Record<string, unknown>;
    return typeof q.label === "string" && typeof q.desc === "string"
      && ["expected_pct","best_pct","worst_pct","reserve_pct"].every(n => finite(q[n]))
      && ["reserve_tmn","reserve_usdt"].every(n => q[n] == null || finite(q[n]))
      && Array.isArray(q.positions) && (q.positions as unknown[]).every(pos => {
        if (!pos || typeof pos !== "object") return false;
        const z = pos as Record<string, unknown>;
        const optionalNumber = (n: string) => z[n] == null || finite(z[n]);
        const plan = z.plan;
        const planOk = plan === undefined || plan === null || (typeof plan === "object" && finite((plan as Record<string, unknown>).entry) && finite((plan as Record<string, unknown>).stop) && ["target","target_pct","target2","target2_pct","stop_pct","rr"].every(n => (plan as Record<string, unknown>)[n] == null || finite((plan as Record<string, unknown>)[n])));
        const explain = z.explain;
        const explainOk = explain === undefined || explain === null || (typeof explain === "object" && (Array.isArray((explain as Record<string, unknown>).steps) || (explain as Record<string, unknown>).steps === undefined) && (Array.isArray((explain as Record<string, unknown>).ichimoku) || (explain as Record<string, unknown>).ichimoku === undefined));
        return typeof z.base === "string" && ["price","expected_pct","upside_p90_pct","downside_p10_pct","quantity","weight_pct","hist_pct","hist_n"].every(n => finite(z[n])) && ["step","amount_tmn","amount_usdt"].every(optionalNumber) && planOk && explainOk;
      });
  });
}
export function fetchPortfolio(url: string, signal?: AbortSignal) { return requestJson<PortfolioResponse>(url, isPortfolioResponse, signal); }
