import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { landingSummary, symbolsMeta } from "./fixtures";

const fixture = JSON.parse(readFileSync(resolve(process.cwd(), "tests/fixtures/backend.json"), "utf8"));
const staticRoot = resolve(process.cwd(), "../src/wallex_bot/static");

async function mock(page: Page) {
  await page.route("**/static/**", route => {
    const path = new URL(route.request().url()).pathname;
    const files: Record<string, [string, string]> = {
      "/static/css/style.css": ["css/style.css", "text/css"],
      "/static/fonts/BYekan.woff": ["fonts/BYekan.woff", "font/woff"],
      "/static/fonts/BYekan.ttf": ["fonts/BYekan.ttf", "font/ttf"],
    };
    const file = files[path];
    if (!file) return route.abort();
    return route.fulfill({ body: readFileSync(resolve(staticRoot, file[0])), contentType: file[1] });
  });
  await page.route("**/api/v1/**", route => {
    const path = new URL(route.request().url()).pathname;
    const values: Record<string, unknown> = {
      "/api/v1/symbols-meta": symbolsMeta, "/api/v1/landing-summary": landingSummary,
      "/api/v1/upside": fixture.upside, "/api/v1/downside": fixture.downside,
      "/api/v1/portfolio": fixture.portfolio_no_rate,
    };
    return route.fulfill({ json: values[path] ?? { error: "unexpected fixture request" } });
  });
}

for (const [tab, mobile] of [["سودآورها", false], ["زیان‌آورها", false], ["سبد خرید", true]] as const) {
  test(`${tab}: explanation modal contains focus and restores its opener`, async ({ page }) => {
    if (mobile) await page.setViewportSize({ width: 390, height: 844 });
    await mock(page);
    await page.goto("/");
    await page.getByRole("tab", { name: tab }).click();
    const opener = page.getByRole("button", { name: "چرا؟" }).first();
    await opener.focus();
    await page.keyboard.press("Enter");
    const dialog = page.getByRole("dialog", { name: /چرا BTC/ });
    await expect(dialog).toBeFocused();
    expect(await dialog.evaluate(el => el.matches(":modal"))).toBe(true);
    await expect(dialog).toHaveCSS("background-color", "rgb(11, 15, 20)");
    const box = await dialog.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.x).toBeGreaterThanOrEqual(0);
    expect(box!.x + box!.width).toBeLessThanOrEqual(page.viewportSize()!.width);

    await page.evaluate(() => document.querySelector<HTMLButtonElement>("#tab-analysis")?.focus());
    await expect(dialog).toBeFocused();
    await page.keyboard.press("Tab");
    const close = dialog.getByRole("button", { name: "بستن" });
    await expect(close).toBeFocused();
    await page.keyboard.press("Tab");
    await expect(close).toBeFocused();
    await page.keyboard.press("Shift+Tab");
    await expect(close).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(opener).toBeFocused();

    await page.keyboard.press("Enter");
    const dialogBox = await dialog.boundingBox();
    await page.mouse.click(dialogBox!.x + 2, dialogBox!.y + 2);
    await expect(dialog).toBeVisible(); // Clicking inside its padding does not dismiss it.
    await page.mouse.click(2, 2);
    await expect(dialog).toBeHidden();
    await expect(opener).toBeFocused();
    await expect(page.locator("#tab-analysis")).toHaveAttribute("aria-selected", "false");

    await page.keyboard.press("Enter");
    await dialog.getByRole("button", { name: "بستن" }).click();
    await expect(opener).toBeFocused();
    await page.keyboard.press("Enter");
    // Even a programmatic tab change must not leave a modal attached to a hidden panel.
    await page.evaluate(() => document.querySelector<HTMLButtonElement>("#tab-analysis")?.click());
    await expect(dialog).toBeHidden();
    await expect(page.locator("#tab-analysis")).toHaveAttribute("aria-selected", "true");
    expect(await page.evaluate(() => !!document.activeElement?.closest("[hidden]"))).toBe(false);
  });
}
