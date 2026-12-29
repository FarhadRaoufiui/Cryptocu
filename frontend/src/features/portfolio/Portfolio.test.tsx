import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Portfolio } from "./Portfolio";

const position = { base: "BTC", fa: "بیت‌کوین", direction: "long", price: 100, quantity: 2, step: 3, weight_pct: 40, amount_tmn: 400000, amount_usdt: 10, expected_pct: 5, upside_p90_pct: 15, downside_p10_pct: -8, hist_pct: 60, hist_n: 10, plan: { direction: "up", entry: 100, target: 105, stop: 96, target_pct: 5, stop_pct: -4, rr: 1.25 }, explain: { steps: [{ title: "سابقه", ok: true, text: "لبه دارد" }], ichimoku: [], rank: "رتبه خوب" } };
const portfolio = { amount: 10000000, currency: "TMN", budget_usdt: 200, budget_tmn: 10000000, usdt_tmn: 50000, direction: "long", days: 7, total: 2, errors: 0, portfolios: { aggressive: { profile: "aggressive", label: "پرریسک", desc: "نمونه", expected_pct: 5, best_pct: 15, worst_pct: -8, reserve_pct: 0, reserve_tmn: 0, positions: [position] }, balanced: { profile: "balanced", label: "منطقی", desc: "", expected_pct: 3, best_pct: 10, worst_pct: -5, reserve_pct: 10, positions: [] }, low_risk: { profile: "low_risk", label: "کم‌ریسک‌ترین", desc: "", expected_pct: 1, best_pct: 5, worst_pct: -2, reserve_pct: 30, positions: [] } } };
const res = (d: any, ok = true) => Promise.resolve({ ok, json: () => Promise.resolve(d) });
const deferred = <T,>() => {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(r => { resolve = r; });
  return { promise, resolve };
};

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

  it("renders a valid USDT response when TMN conversion fields are null", async () => {
    const usdt = { ...portfolio, amount: 200, currency: "USDT", budget_usdt: 200, budget_tmn: null, usdt_tmn: null, portfolios: { ...portfolio.portfolios, aggressive: { ...portfolio.portfolios.aggressive, positions: [{ ...position, amount_tmn: null }] } } };
    vi.stubGlobal("fetch", vi.fn(() => res(usdt)));
    render(<Portfolio />);
    await waitFor(() => expect(screen.getAllByText(/BTC/).length).toBeGreaterThan(0));
    expect(screen.getByText("200 USDT")).toBeTruthy();
    expect(screen.queryByText("نرخ تتر والکس")).toBeNull();
  });

  it("does not show a slow older TMN response after switching to USDT", async () => {
    const first = deferred<any>();
    const usdt = { ...portfolio, amount: 200, currency: "USDT", budget_usdt: 200, budget_tmn: null, usdt_tmn: null };
    const f = vi.fn((url: string) => url.includes("currency=USDT") ? res(usdt) : first.promise);
    vi.stubGlobal("fetch", f);
    render(<Portfolio />);
    fireEvent.change(screen.getAllByRole("combobox")[0], { target: { value: "USDT" } });
    await waitFor(() => expect(screen.getByText("200 USDT")).toBeTruthy());
    first.resolve({ ok: true, json: () => Promise.resolve(portfolio) });
    await new Promise(r => setTimeout(r, 0));
    expect(screen.queryByText("۱۰٬۰۰۰٬۰۰۰ تومان")).toBeNull();
  });

  it("invalidates a prior response when amount becomes invalid while loading", async () => {
    const pending = deferred<any>();
    const f = vi.fn((url: string) => url.match(/[?&]amount=100(?:&|$)/) ? pending.promise : res(portfolio));
    vi.stubGlobal("fetch", f);
    render(<Portfolio />);
    await waitFor(() => expect(screen.getAllByText(/BTC/).length).toBeGreaterThan(0));
    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "100" } });
    fireEvent.click(screen.getByRole("button", { name: "نمایش سبد" }));
    fireEvent.change(input, { target: { value: "0" } });
    fireEvent.keyDown(input, { key: "Enter" });
    await waitFor(() => expect(screen.getByText("مبلغ معتبر وارد کنید.")).toBeTruthy());
    expect(screen.getByRole("button", { name: "نمایش سبد" })).toBeEnabled();
    pending.resolve({ ok: true, json: () => Promise.resolve(portfolio) });
    await new Promise(r => setTimeout(r, 0));
    expect(screen.queryByText("BTC")).toBeNull();
  });

  it("exposes the help toggle state and controls", () => {
    vi.stubGlobal("fetch", vi.fn(() => res(portfolio)));
    render(<Portfolio />);
    const button = screen.getByRole("button", { name: "راهنما" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveAttribute("aria-controls", "portfolio-help");
    fireEvent.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("heading", { name: "راهنمای تب سبد خرید" }).parentElement).toHaveAttribute("id", "portfolio-help");
  });

  it("restores focus to Why opener after Escape and formats step zero", async () => {
    const f = vi.fn(() => res({ ...portfolio, portfolios: { ...portfolio.portfolios, aggressive: { ...portfolio.portfolios.aggressive, positions: [{ ...position, step: 0 }] } } }));
    vi.stubGlobal("fetch", f);
    render(<Portfolio />);
    await waitFor(() => expect(screen.getAllByText(/BTC/).length).toBeGreaterThan(0));
    const opener = screen.getByRole("button", { name: "چرا؟" });
    fireEvent.click(opener);
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveFocus();
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(opener).toHaveFocus();
    expect(screen.getByText(/2 BTC/)).toBeTruthy();
  });
});
