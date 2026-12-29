import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import Macro from "./Macro";
import fixture from "./macro.fixture.json";

const response = (body: unknown, ok = true) =>
  Promise.resolve({ ok, json: () => Promise.resolve(body) } as Response);

afterEach(() => vi.restoreAllMocks());

describe("Macro", () => {
  it("loads and renders the original macro data contract", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockReturnValue(response(fixture));
    render(<Macro />);

    expect(await screen.findByText("در حال دریافت قیمت‌ها و اخبار…")).toBeTruthy();
    expect(await screen.findByText("دلار آزاد")).toBeTruthy();
    expect(screen.getByText("قیمت فعلی: ⁦65,000⁩ تومان · RSI ⁦57⁩")).toBeTruthy();
    expect(screen.getByText("خبر فارسی نمونه")).toBeTruthy();
    expect(screen.getByText("نقطه‌ی ورود و خروج در هر بازه")).toBeTruthy();
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/macro");
  });

  it("refreshes with refresh=1 and keeps the button disabled while pending", async () => {
    let resolve!: (value: Response | PromiseLike<Response>) => void;
    const pending = new Promise<Response>(r => { resolve = r; });
    const fetchMock = vi.spyOn(globalThis, "fetch")
      .mockReturnValueOnce(response(fixture))
      .mockReturnValueOnce(pending);
    render(<Macro />);
    await screen.findByText("دلار آزاد");
    const button = screen.getByRole("button", { name: "به‌روزرسانی" });
    await userEvent.click(button);
    expect(button).toBeDisabled();
    expect(fetchMock).toHaveBeenLastCalledWith("/api/v1/macro?refresh=1");
    resolve(response({ ...fixture, assets: [{ ...fixture.assets[0], title: "دلار تازه" }] }));
    expect(await screen.findByText("دلار تازه")).toBeTruthy();
    expect(button).not.toBeDisabled();
  });

  it("renders the server error response", async () => {
    vi.spyOn(globalThis, "fetch").mockReturnValue(response({ error: "خطای سرویس" }, false));
    render(<Macro />);
    expect(await screen.findByText("خطای سرویس نتیجه‌ی این بخش ناقص است؛ یک دقیقه‌ی دیگر «به‌روزرسانی» را بزنید.")).toBeTruthy();
  });

  it("renders the network error response", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("offline"));
    render(<Macro />);
    await waitFor(() => expect(screen.getByText("ارتباط با برنامه برقرار نشد.")).toBeTruthy());
  });
});
