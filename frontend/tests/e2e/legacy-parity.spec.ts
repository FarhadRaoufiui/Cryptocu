import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { landingSummary, shortPortfolio, symbolsMeta, upside } from "./fixtures";

// Compare the two implementations against the same offline fixtures. The legacy
// document is assembled from its actual Jinja includes, not a second mock UI.
const packageRoot = resolve(process.cwd(), "../src/wallex_bot");
const macro = JSON.parse(readFileSync(resolve(process.cwd(), "src/features/macro/macro.fixture.json"), "utf8"));
const backend: Record<string, unknown> = JSON.parse(
  readFileSync(resolve(process.cwd(), "tests/fixtures/backend.json"), "utf8"),
);
const legacyHtml = readFileSync(resolve(packageRoot, "templates/index.html"), "utf8")
  .replace(/{% include 'tabs\/([^']+)' %}/g, (_match, file: string) =>
    readFileSync(resolve(packageRoot, "templates/tabs", file), "utf8"));
const analysis = {
  symbol: "BTCUSDT", name: "بیت‌کوین", price: 100, verdict: "bullish", score: 3, max_score: 6,
  reasons: [{ text: "روند صعودی نمونه", points: 1 }], events: [],
  params: { tenkan: 9, kijun: 26, senkou_b: 52, shift: 26 },
  levels: { tenkan: 98, kijun: 95, cloud_top: 93, cloud_bottom: 92 },
  chart: { close: [90, 100], tenkan: [90, 98], kijun: [89, 95], span_a: [88, 93], span_b: [87, 92] },
  probability_up: { probability_up_pct: 57, up_count: 12, n: 20 },
  plan: null, abstain: false, cloud_distance_pct: 3,
};

type Mode = "legacy" | "react";
async function open(page: Page, mode: Mode, realShapes = false) {
  const requests: URL[] = [];
  await page.route("**/api/v1/**", async route => {
    const url = new URL(route.request().url());
    requests.push(url);
    const analysisKeys: Record<string, string> = {
      "/api/v1/analyze": "ich", "/api/v1/analyze-news": "news", "/api/v1/patterns": "pat",
      "/api/v1/forecast": "fc", "/api/v1/lines": "tl", "/api/v1/price-action": "pa", "/api/v1/advice": "adv",
    };
    const key = analysisKeys[url.pathname];
    const body = url.pathname.endsWith("/symbols-meta") ? symbolsMeta
      : url.pathname.endsWith("/landing-summary") ? landingSummary
      : key && realShapes ? backend[key]
      : url.pathname.endsWith("/analyze") ? analysis
      : url.pathname.endsWith("/upside") || url.pathname.endsWith("/downside") ? upside
      : url.pathname.endsWith("/portfolio") ? shortPortfolio
      : url.pathname.endsWith("/macro") ? macro : { error: "fixture not configured" };
    await route.fulfill({ json: body });
  });
  await page.route("**/static/**", async route => {
    const path = new URL(route.request().url()).pathname;
    const names: Record<string, [string, string]> = {
      "/static/js/app.js": ["static/js/app.js", "text/javascript"],
      "/static/css/style.css": ["static/css/style.css", "text/css"],
      "/static/fonts/BYekan.woff": ["static/fonts/BYekan.woff", "font/woff"],
      "/static/fonts/BYekan.ttf": ["static/fonts/BYekan.ttf", "font/ttf"],
    };
    const entry = names[path];
    if (!entry) return route.abort();
    await route.fulfill({ body: readFileSync(resolve(packageRoot, entry[0])), contentType: entry[1] });
  });
  await page.route("https://cdn.jsdelivr.net/**", route => route.abort());
  if (mode === "legacy") {
    await page.route(/^http:\/\/127\.0\.0\.1:4173\/$/, route =>
      route.fulfill({ contentType: "text/html", body: legacyHtml }));
  }
  await page.goto("/");
  return requests;
}
function lastQuery(requests: URL[], path: string) {
  const url = requests.filter(item => item.pathname === path).at(-1);
  if (!url) throw new Error(`Missing fixture request: ${path}`);
  return Object.fromEntries([...url.searchParams].sort(([a], [b]) => a.localeCompare(b)));
}
async function tab(page: Page, name: string) {
  await page.locator(".tab").filter({ hasText: name }).click();
}

test("legacy and React send the same Ichimoku analysis request", async ({ browser }) => {
  const queries = [];
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    const requests = await open(page, mode);
    await page.getByLabel("جست‌وجوی ارز").fill("بیت");
    await page.locator(".coin-suggestion").filter({ hasText: "BTC" }).click();
    await expect.poll(() => requests.some(url => url.pathname === "/api/v1/analyze")).toBe(true);
    await expect(page.getByText("روند صعودی نمونه")).toBeVisible();
    queries.push(lastQuery(requests, "/api/v1/analyze"));
    await page.close();
  }
  expect(queries[1]).toEqual(queries[0]);
});

test("all analysis methods render Flask-generated fixture responses in both UIs", async ({ browser }) => {
  const paths: Record<string, string> = {
    ich: "analyze", news: "analyze-news", pat: "patterns", fc: "forecast",
    tl: "lines", pa: "price-action", adv: "advice",
  };
  for (const option of Object.keys(paths)) {
    for (const mode of ["legacy", "react"] as const) {
      const page = await browser.newPage();
      const errors: string[] = [];
      page.on("pageerror", error => errors.push(error.message));
      await page.addInitScript(selected => localStorage.setItem(
        "wallex-analysis-options-v1", JSON.stringify([selected]),
      ), option);
      const requests = await open(page, mode, true);
      await page.getByLabel("جست‌وجوی ارز").fill("بیت");
      await page.locator(".coin-suggestion").filter({ hasText: "BTC" }).click();
      await expect.poll(() => requests.some(url => url.pathname === `/api/v1/${paths[option]}`)).toBe(true);
      if (option === "adv") {
        await expect(page.getByText(/امتیاز ترکیبی/)).toBeVisible();
      } else {
        await expect(page.locator("canvas")).toBeVisible();
      }
      expect(errors, `${mode}: ${option}`).toEqual([]);
      await page.close();
    }
  }
});

test("legacy and React use the same hourly screener parameters", async ({ browser }) => {
  const queries = [];
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    const requests = await open(page, mode);
    await tab(page, "سودآورها");
    const select = mode === "legacy" ? page.locator("#uDays") : page.getByLabel("مدت سودآوری");
    await select.selectOption("1h");
    await expect.poll(() => requests.some(url =>
      url.pathname === "/api/v1/upside" && url.searchParams.get("hours") === "1")).toBe(true);
    await expect(page.getByText(/هیچ ارزی همه‌ی شرط‌ها را ندارد/)).toBeVisible();
    queries.push(lastQuery(requests, "/api/v1/upside"));
    await page.close();
  }
  expect(queries[1]).toEqual(queries[0]);
});

test("legacy and React request short portfolios with the same parameters and warning", async ({ browser }) => {
  const queries = [];
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    const requests = await open(page, mode);
    await tab(page, "سبد خرید");
    const select = mode === "legacy" ? page.locator("#pDirection") : page.getByLabel("جهت موقعیت");
    await select.selectOption("short");
    await expect.poll(() => requests.some(url =>
      url.pathname === "/api/v1/portfolio" && url.searchParams.get("direction") === "short")).toBe(true);
    await expect(page.getByText(/شورت‌ها فقط سیگنال فرضی/)).toBeVisible();
    queries.push(lastQuery(requests, "/api/v1/portfolio"));
    await page.close();
  }
  expect(queries[1]).toEqual(queries[0]);
});

test("legacy and React request macro refresh and show the same source fixture", async ({ browser }) => {
  for (const mode of ["legacy", "react"] as const) {
    const page = await browser.newPage();
    const requests = await open(page, mode);
    await tab(page, "دلار و طلا");
    await expect(page.getByText("دلار آزاد", { exact: true })).toBeVisible();
    await expect(page.getByText("خبر فارسی نمونه")).toBeVisible();
    await page.getByRole("button", { name: "به‌روزرسانی" }).last().click();
    await expect.poll(() => requests.some(url =>
      url.pathname === "/api/v1/macro" && url.searchParams.get("refresh") === "1")).toBe(true);
    await page.close();
  }
});
