import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Portfolio } from "./Portfolio";

const position = { base: "BTC", fa: "بیت‌کوین", direction: "long", price: 100, quantity: 2, step: 3, weight_pct: 40, amount_tmn: 400000, amount_usdt: 10, expected_pct: 5, upside_p90_pct: 15, downside_p10_pct: -8, hist_pct: 60, hist_n: 10, plan: { direction: "up", entry: 100, target: 105, stop: 96, target_pct: 5, stop_pct: -4, rr: 1.25 }, explain: { steps: [{ title: "سابقه", ok: true, text: "لبه دارد" }], ichimoku: [], rank: "رتبه خوب" } };
const portfolio = { amount: 10000000, currency: "TMN", budget_usdt: 200, budget_tmn: 10000000, usdt_tmn: 50000, direction: "long", days: 7, total: 2, errors: 0, portfolios: { aggressive: { profile: "aggressive", label: "پرریسک", desc: "نمونه", expected_pct: 5, best_pct: 15, worst_pct: -8, reserve_pct: 0, reserve_tmn: 0, positions: [position] }, balanced: { profile: "balanced", label: "منطقی", desc: "", expected_pct: 3, best_pct: 10, worst_pct: -5, reserve_pct: 10, positions: [] }, low_risk: { profile: "low_risk", label: "کم‌ریسک‌ترین", desc: "", expected_pct: 1, best_pct: 5, worst_pct: -2, reserve_pct: 30, positions: [] } } };
const res = (d: any, ok = true) => Promise.resolve({ ok, json: () => Promise.resolve(d) });

describe("Portfolio API semantics", () => {
  it("loads defaults, sends days, and renders all position details", async () => {
    const f = vi.fn(() => res(portfolio)); vi.stubGlobal("fetch", f);
    render(<Portfolio />);
    await waitFor(() => expect(screen.getAllByText(/BTC/).length).toBeGreaterThan(0));
    expect(String((f.mock.calls as any)[0][0])).toContain("days=7");
    expect(String((f.mock.calls as any)[0][0])).toContain("direction=long");
    expect(screen.getByText("خرید اسپات در والکس ↗")).toHaveAttribute("href", "https://wallex.ir/app/trade/BTC-USDT");
    expect(screen.getByText("96 (-4.0٪)")).toBeTruthy();
    fireEvent.click(screen.getByText("چرا؟"));
    expect(screen.getByText("لبه دارد")).toBeTruthy();
  });
  it("uses hours and warns for short output", async () => {
    const short = { ...portfolio, direction: "short", hours: 4, days: null, portfolios: { ...portfolio.portfolios, aggressive: { ...portfolio.portfolios.aggressive, positions: [{ ...position, direction: "short" }] } } };
    const f = vi.fn((url: string) => res(url.includes("hours=4") ? short : portfolio)); vi.stubGlobal("fetch", f);
    render(<Portfolio />);
    await waitFor(() => expect(screen.getAllByText(/BTC/).length).toBeGreaterThan(0));
    fireEvent.change(screen.getAllByRole("combobox")[1], { target: { value: "4h" } });
    await waitFor(() => expect(f.mock.calls.some(c => String(c[0]).includes("hours=4"))).toBe(true));
    expect(screen.getByText(/شورت‌ها فقط سیگنال فرضی/)).toBeTruthy();
    expect(screen.queryByText("خرید اسپات در والکس ↗")).toBeNull();
  });
  it("renders Persian API errors", async () => {
    vi.stubGlobal("fetch", vi.fn(() => res({ error: "مبلغ نامعتبر" }, false)));
    render(<Portfolio />);
    await waitFor(() => expect(screen.getByText("مبلغ نامعتبر")).toBeTruthy());
  });
});
