import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { landingSummary, shortPortfolio, symbolsMeta, upside } from "./fixtures";

async function mockApi(page: import("@playwright/test").Page) {
  const seen: string[] = [];
  const staticRoot = resolve(process.cwd(), "../src/wallex_bot/static");
  await page.route("**/static/css/style.css", route => route.fulfill({
    body: readFileSync(resolve(staticRoot, "css/style.css")), contentType: "text/css",
  }));
  await page.route("**/static/fonts/**", route => {
    const name = new URL(route.request().url()).pathname.split("/").pop();
    if (name !== "BYekan.woff" && name !== "BYekan.ttf") return route.abort();
    return route.fulfill({ body: readFileSync(resolve(staticRoot, "fonts", name)) });
  });
  await page.route("**/api/v1/**", async route => {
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
    await page.getByRole("tab", { name: "سودآورها" }).click();
    await expect(page.getByLabel("مدت سودآوری")).toHaveValue("7");
    await page.getByLabel("مدت سودآوری").selectOption("1h");
    await expect.poll(() => seen.some((x) => x.startsWith("/api/v1/upside?") && x.includes("hours=1"))).toBe(true);
    await expect(page.getByText(/هیچ ارزی همه‌ی شرط‌ها را ندارد/)).toBeVisible();
  });

  test("shows the short-position warning on the portfolio tab", async ({ page }) => {
    await mockApi(page);
    await page.goto("/");
    await page.getByRole("tab", { name: "سبد خرید" }).click();
    await page.getByLabel("جهت موقعیت").selectOption("short");
    await expect(page.getByText(/شورت‌ها فقط سیگنال فرضی/)).toBeVisible();
  });

  test("keeps the smoke flow usable at a mobile viewport", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await mockApi(page);
    await page.goto("/");
    await expect(page.getByRole("tab", { name: "تحلیل ارز" })).toBeVisible();
    await page.getByRole("tab", { name: "زیان‌آورها" }).click();
    await expect(page.getByLabel("مدت زیان‌آوری")).toBeVisible();
  });

  test("supports RTL keyboard tab navigation without loading until activated", async ({ page }) => {
    const seen = await mockApi(page);
    await page.goto("/");
    const analysis = page.getByRole("tab", { name: "تحلیل ارز" });
    const upside = page.getByRole("tab", { name: "سودآورها" });
    await analysis.focus();
    await page.keyboard.press("ArrowLeft");
    await expect(upside).toBeFocused();
    await expect(analysis).toHaveAttribute("aria-selected", "true");
    expect(seen.some(url => url.startsWith("/api/v1/upside?"))).toBe(false);
    await page.keyboard.press("Enter");
    await expect(upside).toHaveAttribute("aria-selected", "true");
    await expect(page.getByRole("tabpanel", { name: "سودآورها" })).toBeVisible();
    await expect.poll(() => seen.some(url => url.startsWith("/api/v1/upside?"))).toBe(true);
  });
});
