import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { Screen } from "./Screen";

const row = { symbol: "BTCUSDT", base: "BTC", fa: "بیت‌کوین", price: 100, score: 4, rsi: 55, pa_bias: "bullish", hist_pct: 62, hist_n: 12, upside_p90_pct: 18, expected_pct: 7, downside_p10_pct: -9, potential: .11, leverage: 2, plan: { entry: 100, target: 107, stop: 96, rr: 1.8 } };
const payload = { days: 7, hours: null, rows: [row], total: 1, screened: 3, errors: 0 };
const response = (data: any, ok = true) => Promise.resolve({ ok, json: () => Promise.resolve(data) });

describe("Screen API semantics", () => {
  beforeEach(() => vi.restoreAllMocks());
  it("uses default daily query and renders API-shaped row fields", async () => {
    const fetcher = vi.fn(() => response(payload));
    vi.stubGlobal("fetch", fetcher);
    render(<Screen down={false} onAnalyze={vi.fn()} />);
    await waitFor(() => expect(screen.getByText("BTC · بیت‌کوین")).toBeTruthy());
    expect(String((fetcher.mock.calls as any)[0][0])).toContain("/api/v1/upside?days=7");
    expect(String((fetcher.mock.calls as any)[0][0])).toContain("drift=none");
    expect(screen.getByText("2x")).toBeTruthy();
    expect(screen.getByText(/100 \/ 96/)).toBeTruthy();
  });
  it("changes hourly query with the selected value and renders errors", async () => {
    const fetcher = vi.fn()
      .mockImplementationOnce(() => response(payload))
      .mockImplementation((url: string) => url.includes("hours=4")
        ? response({ ...payload, days: null, hours: 4, rows: [] })
        : response({ error: "پارامتر نامعتبر" }, false));
    vi.stubGlobal("fetch", fetcher);
    render(<Screen down={true} onAnalyze={vi.fn()} />);
    await waitFor(() => expect(fetcher).toHaveBeenCalled());
    fireEvent.change(screen.getAllByRole("combobox")[0], { target: { value: "4h" } });
    await waitFor(() => expect(fetcher.mock.calls.some(c => String(c[0]).includes("/api/v1/downside?hours=4"))).toBe(true));
    expect(screen.getByText(/هیچ ارزی همه‌ی شرط‌ها/)).toBeTruthy();
    fetcher.mockImplementation(() => response({ error: "پارامتر نامعتبر" }, false));
    fireEvent.click(screen.getByText("به‌روزرسانی"));
    await waitFor(() => expect(screen.getByText("پارامتر نامعتبر")).toBeTruthy());
  });
  it("shows loading while a request is pending", async () => {
    let resolve!: (x: any) => void;
    vi.stubGlobal("fetch", vi.fn(() => new Promise(r => { resolve = r; })));
    render(<Screen down={false} onAnalyze={vi.fn()} />);
    expect(screen.getByText(/در حال بررسی همه‌ی ارزهای والکس/)).toBeTruthy();
    resolve(response(payload));
  });

  it("aborts the previous request when filters change", () => {
    const signals: AbortSignal[] = [];
    vi.stubGlobal("fetch", vi.fn((_url: string, init?: RequestInit) => {
      signals.push(init!.signal!);
      return new Promise(() => {});
    }));
    render(<Screen down={false} onAnalyze={vi.fn()} />);
    fireEvent.change(screen.getAllByRole("combobox")[0], { target: { value: "4h" } });
    expect(signals).toHaveLength(2);
    expect(signals[0].aborted).toBe(true);
    expect(signals[1].aborted).toBe(false);
  });

  it("aborts and ignores a stale response when it becomes inactive", () => {
    let resolve!: (x: any) => void;
    const fetcher = vi.fn((_url: string, init?: RequestInit) => {
      expect(init?.signal).toBeTruthy();
      return new Promise(r => { resolve = r; });
    });
    vi.stubGlobal("fetch", fetcher);
    const { rerender } = render(<Screen down={false} onAnalyze={vi.fn()} active />);
    rerender(<Screen down={false} onAnalyze={vi.fn()} active={false} />);
    expect((fetcher.mock.calls[0][1] as RequestInit).signal?.aborted).toBe(true);
    resolve(response(payload));
    expect(screen.queryByText(/در حال بررسی همه‌ی ارزهای والکس/)).toBeNull();
  });
});
