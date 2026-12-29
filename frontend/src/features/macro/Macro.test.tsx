import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import Macro from "./Macro";
import { isMacroData } from "../../api/macro";
import fixture from "./macro.fixture.json";

const response = (body: unknown, ok = true) =>
  Promise.resolve({ ok, json: () => Promise.resolve(body) } as Response);
const fetchResponse = (body: unknown, ok = true) => (_url: RequestInfo | URL, _init?: RequestInit) => response(body, ok);

afterEach(() => vi.restoreAllMocks());

describe("Macro", () => {
  it("loads and renders the original macro data contract", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(fetchResponse(fixture));
    render(<Macro />);

    expect(await screen.findByText("در حال دریافت قیمت‌ها و اخبار…")).toBeTruthy();
    expect(await screen.findByText("دلار آزاد")).toBeTruthy();
    expect(screen.getByText("قیمت فعلی: ⁦65,000⁩ تومان · RSI ⁦57⁩")).toBeTruthy();
    expect(screen.getByText("خبر فارسی نمونه")).toBeTruthy();
    expect(screen.getByText("نقطه‌ی ورود و خروج در هر بازه")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/macro", expect.objectContaining({ signal: expect.any(AbortSignal) }));
  });

  it("refreshes with refresh=1 and keeps the button disabled while pending", async () => {
    let resolve!: (value: Response | PromiseLike<Response>) => void;
    const pending = new Promise<Response>(r => { resolve = r; });
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(fetchResponse(fixture))
      .mockReturnValueOnce(pending);
    render(<Macro />);
    await screen.findByText("دلار آزاد");
    const button = screen.getByRole("button", { name: "به‌روزرسانی" });
    await userEvent.click(button);
    expect(button).toBeDisabled();
    expect(fetchMock).toHaveBeenLastCalledWith("/api/v1/macro?refresh=1", expect.objectContaining({ signal: expect.any(AbortSignal) }));
    resolve(response({ ...fixture, assets: [{ ...fixture.assets[0], title: "دلار تازه" }] }));
    expect(await screen.findByText("دلار تازه")).toBeTruthy();
    expect(button).not.toBeDisabled();
  });

  it("renders the server error response", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchResponse({ error: "خطای سرویس" }, false));
    render(<Macro />);
    expect(await screen.findByText("خطای سرویس نتیجه‌ی این بخش ناقص است؛ یک دقیقه‌ی دیگر «به‌روزرسانی» را بزنید.")).toBeTruthy();
  });

  it("renders the network error response", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("offline"));
    render(<Macro />);
    await waitFor(() => expect(screen.getByText("ارتباط با برنامه برقرار نشد.")).toBeTruthy());
  });

  it("keeps partial server errors visible without inventing values", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchResponse({ ...fixture, errors: ["داده‌ی ساعتی کافی نبود"] }));
    render(<Macro />);
    expect(await screen.findByText(/داده‌ی ساعتی کافی نبود/)).toBeTruthy();
    expect(screen.getByText(/این خروجی توصیه‌ی مالی نیست/)).toBeTruthy();
  });

  it("accepts an explicitly null stop percentage", () => {
    const value = { ...fixture, assets: [{ ...fixture.assets[0], horizons: [{ ...fixture.assets[0].horizons[0], plan: { ...fixture.assets[0].horizons[0].plan, stop_pct: null } }] }] };
    expect(isMacroData(value)).toBe(true);
  });

  it("rejects an invalid verdict", () => {
    const value = { ...fixture, assets: [{ ...fixture.assets[0], horizons: [{ ...fixture.assets[0].horizons[0], verdict: "unknown" }] }] };
    expect(isMacroData(value)).toBe(false);
  });

  it("labels previous data after a failed refresh", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockImplementationOnce(fetchResponse(fixture))
      .mockRejectedValueOnce(new Error("offline"));
    render(<Macro />);
    await screen.findByText("دلار آزاد");
    await userEvent.click(screen.getByRole("button", { name: "به‌روزرسانی" }));
    expect(await screen.findByText("داده‌های زیر مربوط به دریافت قبلی‌اند و با این به‌روزرسانی تأیید نشده‌اند.")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });
});
