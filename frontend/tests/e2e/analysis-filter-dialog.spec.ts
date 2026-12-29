import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { symbolsMeta, landingSummary } from "./fixtures";

async function boot(page: import("@playwright/test").Page) {
  await page.addInitScript(() => localStorage.clear());
  await page.route("**/api/v1/symbols-meta", r => r.fulfill({ json: symbolsMeta }));
  await page.route("**/api/v1/landing-summary", r => r.fulfill({ json: landingSummary }));
  const stylesheet = readFileSync(resolve(process.cwd(), "../src/wallex_bot/static/css/style.css"), "utf8");
  await page.route("**/static/css/style.css", r => r.fulfill({ status: 200, contentType: "text/css", body: stylesheet }));
  await page.route("**/static/fonts/**", route => {
    const name = new URL(route.request().url()).pathname.split("/").pop();
    if (name !== "BYekan.woff" && name !== "BYekan.ttf") return route.abort();
    return route.fulfill({ body: readFileSync(resolve(process.cwd(), "../src/wallex_bot/static/fonts", name)) });
  });
  await page.goto("/");
}

test("analysis filters are a named modal with trapped keyboard focus and persistence", async ({ page }) => {
  await boot(page);
  const opener = page.getByRole("button", { name: "فیلترها" });
  await opener.focus();
  await opener.click();
  const dialog = page.getByRole("dialog", { name: "فیلترهای تحلیل" });
  await expect(dialog).toBeVisible();
  await expect(dialog).toHaveClass(/filter-dialog/);
  await expect(dialog).toHaveCSS("border-radius", "18px");
  await expect(dialog.locator("input").first()).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(dialog.getByRole("button", { name: "انصراف" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(dialog.locator("input").first()).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(opener).toBeFocused();

  await opener.click();
  await dialog.getByRole("checkbox").first().check();
  await dialog.getByRole("checkbox").nth(1).uncheck();
  await dialog.getByRole("button", { name: "ذخیره فیلترها" }).click();
  await expect(opener).toBeFocused();
  expect(await page.evaluate(() => localStorage.getItem("wallex-analysis-options-v1"))).toContain("news");
  await opener.click();
  await expect(dialog.getByRole("checkbox").nth(1)).not.toBeChecked();
});

test("native modal keeps programmatic outside focus contained", async ({ page }) => {
  await boot(page);
  const opener = page.getByRole("button", { name: "فیلترها" });
  await opener.click();
  const dialog = page.getByRole("dialog");
  const outside = page.getByRole("button", { name: "تحلیل", exact: true });
  await outside.focus();
  await expect(outside).not.toBeFocused();
  await expect(dialog.locator("input").first()).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(opener).toBeFocused();
});

test("Cancel discards edits and Escape restores the actual opener on repeat open", async ({ page }) => {
  await boot(page);
  const opener = page.getByRole("button", { name: "فیلترها" });
  await opener.click();
  const dialog = page.getByRole("dialog", { name: "فیلترهای تحلیل" });
  await dialog.getByRole("checkbox").first().check();
  await dialog.getByRole("button", { name: "انصراف" }).click();
  await expect(opener).toBeFocused();
  await opener.click();
  await expect(dialog.getByRole("checkbox").first()).not.toBeChecked();
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
});
