import { describe, expect, it } from "vitest";
import { isPortfolioResponse } from "./portfolio";

const base = {
  amount: 200, currency: "USDT", budget_usdt: 200, budget_tmn: null, usdt_tmn: null,
  direction: "long", days: 7, hours: null, total: 1, errors: 0,
  portfolios: {
    aggressive: { profile: "aggressive", label: "a", desc: "", expected_pct: 1, best_pct: 2, worst_pct: -1, reserve_pct: 0, positions: [] },
    balanced: { profile: "balanced", label: "b", desc: "", expected_pct: 1, best_pct: 2, worst_pct: -1, reserve_pct: 0, positions: [] },
    low_risk: { profile: "low_risk", label: "c", desc: "", expected_pct: 1, best_pct: 2, worst_pct: -1, reserve_pct: 0, positions: [] },
  },
};
const position = { base: "BTC", price: 1, expected_pct: 1, upside_p90_pct: 2, downside_p10_pct: -1, quantity: 1, weight_pct: 1, hist_pct: 1, hist_n: 1 };

describe("isPortfolioResponse", () => {
  it("accepts the valid USDT null conversion response", () => expect(isPortfolioResponse(base)).toBe(true));
  it("accepts nullable position plan and reserve amounts", () => expect(isPortfolioResponse({
    ...base,
    portfolios: { ...base.portfolios, aggressive: { ...base.portfolios.aggressive, reserve_tmn: null, positions: [{ ...position, plan: null, amount_tmn: null, amount_usdt: null }] } },
  })).toBe(true));
  it.each([
    ["missing profile", { ...base, portfolios: { ...base.portfolios, aggressive: undefined } }],
    ["malformed plan", { ...base, portfolios: { ...base.portfolios, aggressive: { ...base.portfolios.aggressive, positions: [{ ...position, plan: { entry: 1, stop: 1, target: "bad" } }] } } }],
    ["malformed explain", { ...base, portfolios: { ...base.portfolios, aggressive: { ...base.portfolios.aggressive, positions: [{ ...position, explain: { steps: "bad" } }] } } }],
    ["invalid optional number", { ...base, portfolios: { ...base.portfolios, aggressive: { ...base.portfolios.aggressive, positions: [{ ...position, step: "bad" }] } } }],
    ["NaN", { ...base, portfolios: { ...base.portfolios, aggressive: { ...base.portfolios.aggressive, positions: [{ ...position, amount_tmn: Number.NaN }] } } }],
  ])("rejects %s", (_, value) => expect(isPortfolioResponse(value)).toBe(false));
});
