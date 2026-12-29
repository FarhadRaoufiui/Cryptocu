import { expect, test } from "@playwright/test";
import { landingSummary, shortPortfolio, symbolsMeta, upside } from "./fixtures";

async function mockApi(page: import("@playwright/test").Page) {
  const seen: string[] = [];
  await page.route("**/api/**", async route => {
    const url = new URL(route.request().url());
    seen.push(`${url.pathname}?${url.searchParams.toString()}`);
    if (url.pathname === "/api/v1/symbols-meta") return route.fulfill({ json: symbolsMeta });
    if (url.pathname === "/api/v1/landing-summary") return route.fulfill({ json: landingSummary });
    if (url.pathname === "/api/v1/upside") return route.fulfill({ json: upside });
    if (url.pathname === "/api/v1/portfolio") return route.fulfill({ json: shortPortfolio });
    return route.fulfill({ status: 404, json: { error: "unexpected fixture request" } });
  });
  return seen;
}

test.describe("React migration smoke coverage", () => {
  test("loads the initial analysis view in RTL and uses only intercepted API", async ({ page }) => {
    const seen = await mockApi(page);
    await page.goto("/");
    await expect(page.locator(".analysis-controls")).toHaveAttribute("dir", "rtl");
    await expect(page.getByRole("heading", { name: "تحلیل بازار والکس" })).toBeVisible();
    await expect(page.getByRole("textbox", { name: "جست‌وجوی ارز" })).toBeVisible();
    expect(seen).toEqual(expect.arrayContaining(["/api/v1/symbols-meta?", "/api/v1/landing-summary?"]));
  });

  test("navigates to سودآورها and requests the hourly screen", async ({ page }) => {
    const seen = await mockApi(page);
    await page.goto("/");
    await page.getByRole("button", { name: "سودآورها" }).click();
    await expect(page.getByLabel("مدت سودآوری")).toHaveValue("7");
    await page.getByLabel("مدت سودآوری").selectOption("1h");
    await expect.poll(() => seen.some((x) => x.startsWith("/api/v1/upside?") && x.includes("hours=1"))).toBe(true);
    await expect(page.getByText(/هیچ ارزی همه‌ی شرط‌ها را ندارد/)).toBeVisible();
  });

  test("shows the short-position warning on the portfolio tab", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await page.getByRole("button", { name: "سبد خرید" }).click();
    await page.getByLabel("جهت موقعیت").selectOption("short");
    await expect(page.getByText(/شورت‌ها فقط سیگنال فرضی/)).toBeVisible();
  });

  test("keeps the smoke flow usable at a mobile viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockApi(page);
    await page.goto("/");
    await expect(page.getByRole("button", { name: "تحلیل ارز" })).toBeVisible();
    await page.getByRole("button", { name: "زیان‌آورها" }).click();
    await expect(page.getByLabel("مدت زیان‌آوری")).toBeVisible();
  });
});
