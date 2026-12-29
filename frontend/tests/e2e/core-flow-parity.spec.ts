import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { landingSummary, symbolsMeta } from "./fixtures";

// Exercise the actual legacy document and React app against identical,
// Flask-generated synthetic responses. No network or real market data is used.
const packageRoot = resolve(process.cwd(), "../src/wallex_bot");
const data = JSON.parse(readFileSync(resolve(process.cwd(), "tests/fixtures/backend.json"), "utf8"));
const legacyHtml = readFileSync(resolve(packageRoot, "templates/index.html"), "utf8")
  .replace(/{% include 'tabs\/([^']+)' %}/g, (_match, file: string) =>
    readFileSync(resolve(packageRoot, "templates/tabs", file), "utf8"));
type Mode = "legacy" | "react";
type Failure = "/api/v1/analyze" | "/api/v1/upside" | "/api/v1/downside" | "/api/v1/portfolio" | "/api/v1/macro";

async function open(page: Page, mode: Mode, fail?: Failure) {
  const requests: URL[] = [];
  await page.route("**/api/v1/**", async route => {
    const url = new URL(route.request().url());
    requests.push(url);
    if (url.pathname === fail) return route.fulfill({ status: 502, json: { error: "خطای آزمایشی والکس" } });
    const fixtures: Record<string, unknown> = {
      "/api/v1/symbols-meta": symbolsMeta,
      "/api/v1/landing-summary": landingSummary,
      "/api/v1/analyze": data.ich,
      "/api/v1/upside": data.upside,
      "/api/v1/downside": data.downside,
      "/api/v1/portfolio": data.portfolio_no_rate,
      "/api/v1/macro": data.macro,
    };
    return route.fulfill({ json: fixtures[url.pathname] ?? { error: "unexpected fixture request" } });
  });
  await page.route("**/static/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const assets: Record<string, [string, string]> = {
      "/static/js/app.js": ["static/js/app.js", "text/javascript"],
      "/static/css/style.css": ["static/css/style.css", "text/css"],
      "/static/fonts/BYekan.woff": ["static/fonts/BYekan.woff", "font/woff"],
      "/static/fonts/BYekan.ttf": ["static/fonts/BYekan.ttf", "font/ttf"],
    };
    const asset = assets[path];
    if (!asset) return route.abort();
    return route.fulfill({ body: readFileSync(resolve(packageRoot, asset[0])), contentType: asset[1] });
  });
  await page.route("https://cdn.jsdelivr.net/**", route => route.abort());
  if (mode === "legacy") {
    await page.route(/^http:\/\/127\.0\.0\.1:4173\/$/, route =>
      route.fulfill({ contentType: "text/html", body: legacyHtml }));
  }
  await page.goto("/");
  return requests;
}
async function openTab(page: Page, title: string) {
  await page.locator(".tab").filter({ hasText: title }).click();
}
function query(requests: URL[], path: string) {
  const url = requests.filter(item => item.pathname === path).at(-1);
  if (!url) throw new Error(`Missing ${path} request`);
  return Object.fromEntries([...url.searchParams].sort(([a], [b]) => a.localeCompare(b)));
}

test("populated gainers and losers preserve price, score, and percent columns", async ({ browser }) => {
  for (const [path, tab] of [["/api/v1/upside", "سودآورها"], ["/api/v1/downside", "زیان‌آورها"]]) {
    const compared = [];
    for (const mode of ["legacy", "react"] as const) {
      const page = await browser.newPage();
      await open(page, mode);
      await openTab(page, tab);
      const cells = page.locator(".gtable tr").filter({ has: page.getByText(/BTC · بیت/) }).locator("td");
      await expect(cells).toHaveCount(16);
      compared.push(await Promise.all([2, 4, 5, 9, 10, 11, 12].map(async i =>
        // React repeats the percentage after each target price; compare the
        // underlying values while recording that presentation difference.
        (await cells.nth(i).innerText()).replace(/\s+/g, " ").trim()
          .replace(/\s+\([+-]?\d+(?:\.\d+)?٪\)$/, ""))));
      await page.close();
    }
    expect(compared[1], path).toEqual(compared[0]);
  }
});

test("downside horizon and filters use the same query", async ({ browser }) => {
  const compared = [];
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    const requests = await open(page, mode);
    await openTab(page, "زیان‌آورها");
    await (mode === "legacy" ? page.locator("#dDays") : page.getByLabel("مدت زیان‌آوری")).selectOption("4h");
    await (mode === "legacy" ? page.locator("#dDrift") : page.getByLabel("مبنای پیش‌بینی")).selectOption("trend");
    await (mode === "legacy" ? page.locator("#dFilter") : page.getByLabel("نوع غربال")).selectOption("any");
    await (mode === "legacy" ? page.locator("#dLimit") : page.getByLabel("تعداد نمایش")).selectOption("10");
    await expect.poll(() => requests.some(url => url.pathname === "/api/v1/downside" &&
      url.searchParams.get("hours") === "4" && url.searchParams.get("drift") === "trend" &&
      url.searchParams.get("filter") === "any" && url.searchParams.get("limit") === "10")).toBe(true);
    compared.push(query(requests, "/api/v1/downside"));
    await page.close();
  }
  expect(compared[1]).toEqual(compared[0]);
});

test("all portfolio profiles render positions and amounts from the same USDT response", async ({ browser }) => {
  const compared = [];
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    const requests = await open(page, mode);
    await openTab(page, "سبد خرید");
    await (mode === "legacy" ? page.locator("#pAmount") : page.getByLabel("مبلغ سرمایه")).fill("1000");
    await (mode === "legacy" ? page.locator("#pCurrency") : page.getByLabel("واحد پول")).selectOption("USDT");
    await expect.poll(() => requests.some(url => url.pathname === "/api/v1/portfolio" &&
      url.searchParams.get("amount") === "1000" && url.searchParams.get("currency") === "USDT")).toBe(true);
    await expect(page.locator(".pcard")).toHaveCount(3);
    const profiles = page.locator(".pcard");
    compared.push(await profiles.evaluateAll(cards => cards.map(card => ({
      label: card.querySelector(".pname")?.textContent?.trim(),
      badge: card.querySelector(".pbadge")?.textContent?.trim(),
      // Compare the position price, weight and quantity, not incidental markup.
      cells: [2, 4, 6].map(i => card.querySelectorAll("tr")[1]?.querySelectorAll("td")[i]?.textContent?.trim()),
    }))));
    await expect(page.locator(".bh-amount")).toContainText("USDT");
    await page.close();
  }
  expect(compared[1]).toEqual(compared[0]);
});

test("tiny nonzero prices stay visible in React and the legacy portfolio", async ({ browser }) => {
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    await open(page, mode);
    const upside = structuredClone(data.upside);
    upside.rows[0].price = 0.000000123;
    const portfolio = structuredClone(data.portfolio_no_rate);
    for (const profile of Object.values(portfolio.portfolios) as Array<{ positions: Array<{ price: number }> }>) {
      for (const position of profile.positions) position.price = 0.000000123;
    }
    await page.route("**/api/v1/upside?*", route => route.fulfill({ json: upside }));
    await page.route("**/api/v1/portfolio?*", route => route.fulfill({ json: portfolio }));
    await openTab(page, "سودآورها");
    const screenCells = page.locator(".gtable tr").filter({ has: page.getByText(/BTC · بیت/) }).locator("td");
    // The legacy screener itself rounds this value to zero; React deliberately
    // avoids that unsafe display instead of preserving the legacy defect.
    await expect(screenCells.nth(2)).toHaveText(mode === "legacy" ? "0" : "0.000000123");
    await openTab(page, "سبد خرید");
    const position = page.locator(".pcard").first().locator("tr").nth(1).locator("td");
    await expect(position.nth(2)).toHaveText("0.000000123");
    await page.close();
  }
});

test("two coins and two methods preserve partial-error context", async ({ browser }) => {
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    await page.addInitScript(() => localStorage.setItem(
      "wallex-analysis-options-v1", JSON.stringify(["ich", "fc"]),
    ));
    const requests = await open(page, mode);
    await page.route("**/api/v1/forecast?*", route =>
      new URL(route.request().url()).searchParams.get("symbol") === "ETHUSDT"
        ? route.fulfill({ status: 502, json: { error: "خطای پیش‌بینی اتریوم" } })
        : route.fulfill({ json: data.fc }));
    const search = page.getByLabel("جست‌وجوی ارز");
    await search.fill("BTC");
    await search.press("Enter");
    await page.getByRole("button", { name: "تحلیل", exact: true }).waitFor({ state: "visible" });
    await expect(page.getByRole("button", { name: "تحلیل", exact: true })).toBeEnabled();
    await search.fill("ETH");
    await search.press("Enter");
    await expect(page.getByRole("button", { name: "تحلیل", exact: true })).toBeEnabled();
    await page.getByRole("button", { name: "تحلیل", exact: true }).click();
    const group = mode === "legacy" ? page.locator(".sec.wide").filter({ has: page.locator(".coin-title", { hasText: "ETH" }) })
      : page.locator(".analysis-coin").filter({ has: page.getByRole("heading", { name: "ETH" }) });
    await expect(group.getByText("خطای پیش‌بینی اتریوم", { exact: false })).toBeVisible();
    await expect.poll(() => ["BTCUSDT", "ETHUSDT"].every(symbol =>
      requests.some(url => url.pathname === "/api/v1/analyze" && url.searchParams.get("symbol") === symbol))).toBe(true);
    await page.close();
  }
});

for (const [path, tab] of [
  ["/api/v1/upside", "سودآورها"],
  ["/api/v1/downside", "زیان‌آورها"],
  ["/api/v1/portfolio", "سبد خرید"],
  ["/api/v1/macro", "دلار و طلا"],
] as const) {
  test(`both UIs show a Persian provider error for ${path}`, async ({ browser }) => {
    for (const mode of ["legacy", "react"] as const) {
      const page = await browser.newPage();
      await open(page, mode, path);
      await openTab(page, tab);
      await expect(page.getByText("خطای آزمایشی والکس", { exact: false })).toBeVisible();
      await page.close();
    }
  });
}
