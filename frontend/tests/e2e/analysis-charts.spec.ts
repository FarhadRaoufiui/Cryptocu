import { test, expect, type Page } from "@playwright/test";
import { landingSummary, symbolsMeta } from "./fixtures";

const candles = [
  { t: 1, o: 100, h: 120, l: 90, c: 110 },
  { t: 2, o: 110, h: 130, l: 100, c: 105 },
  { t: 3, o: 105, h: 140, l: 95, c: 135 },
];

async function boot(page: Page, option: string) {
  await page.addInitScript((selected: string) => {
    localStorage.setItem("wallex-analysis-options-v1", JSON.stringify([selected]));
  }, option);
  await page.route("**/api/v1/symbols-meta", r => r.fulfill({ json: symbolsMeta }));
  await page.route("**/api/v1/landing-summary", r => r.fulfill({ json: landingSummary }));
  await page.route("**/static/css/style.css", r => r.fulfill({ status: 200, contentType: "text/css", body: "" }));
  await page.goto("/");
  await page.getByLabel("جست‌وجوی ارز").fill("BTC");
  await page.getByRole("button", { name: "تحلیل", exact: true }).click();
}

async function paintedPixels(page: Page) {
  return page.evaluate(() => {
    const canvas = document.querySelector("canvas") as HTMLCanvasElement;
    const pixels = canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height).data;
    let count = 0;
    for (let i = 3; i < pixels.length; i += 4) if (pixels[i] > 0) count++;
    return count;
  });
}

async function paintedBounds(page: Page) {
  return page.evaluate(() => {
    const canvas = document.querySelector("canvas") as HTMLCanvasElement;
    const data = canvas.getContext("2d")!.getImageData(0, 0, canvas.width, canvas.height).data;
    let minY = canvas.height, maxY = -1;
    for (let y = 0; y < canvas.height; y++) for (let x = 0; x < canvas.width; x++) {
      if (data[(y * canvas.width + x) * 4 + 3] > 0) { minY = Math.min(minY, y); maxY = Math.max(maxY, y); }
    }
    return { minY, maxY, height: canvas.height };
  });
}

test("renders Ichimoku chart from fixture", async ({ page }) => {
  await page.route("**/api/v1/analyze?*", r => r.fulfill({ json: {
    symbol: "BTCUSDT", score: 2, max_score: 5, reasons: [],
    chart: { close: [100, 110, 120], tenkan: [101, 111, 121], kijun: [98, 108, 118], span_a: [105, 115, 125], span_b: [95, 105, 115] },
  }}));
  await boot(page, "ich");
  await expect(page.locator("canvas")).toHaveCount(1);
  await expect(page.locator("canvas")).toHaveAttribute("aria-label", "نمودار تحلیل قیمت");
  expect(await paintedPixels(page)).toBeGreaterThan(20);
  const bounds = await paintedBounds(page);
  expect(bounds.minY).toBeGreaterThan(0);
  expect(bounds.maxY).toBeLessThan(bounds.height - 1);
});

test("renders forecast chart from fixture", async ({ page }) => {
  await page.route("**/api/v1/forecast?*", r => r.fulfill({ json: {
    symbol: "BTCUSDT", price: 120,
    history: { close: [100, 110, 120] },
    bands: [{ p10: 110, p50: 125, p90: 140 }, { p10: 115, p50: 130, p90: 150 }],
  }}));
  await boot(page, "fc");
  await expect(page.locator("canvas")).toHaveCount(1);
  expect(await paintedPixels(page)).toBeGreaterThan(20);
  const bounds = await paintedBounds(page);
  expect(bounds.minY).toBeGreaterThan(0);
  expect(bounds.maxY).toBeLessThan(bounds.height - 1);
});

test("renders trendlines and maps two distinct clicks, segments, and clear", async ({ page }) => {
  await page.route("**/api/v1/lines?*", r => r.fulfill({ json: {
    symbol: "BTCUSDT", price: 135, candles,
    lines: [
      { kind: "support", broken: false, trend: [[-2, 70], [4, 160]], channel: [[-2, 60], [4, 150]] },
      { kind: "resistance", broken: "above", trend: [[-1, 180], [5, 80]], channel: [[-1, 190], [5, 90]] },
    ],
  }}));
  await boot(page, "tl");
  const canvas = page.locator("canvas");
  await expect(canvas).toHaveAttribute("aria-label", /خط روند/);
  const box = await canvas.boundingBox();
  expect(box).not.toBeNull();
  expect(await paintedPixels(page)).toBeGreaterThan(20);
  await canvas.click({ position: { x: 100, y: 70 } });
  const first = await paintedPixels(page);
  await canvas.click({ position: { x: 250, y: 260 } });
  const second = await paintedPixels(page);
  expect(second).toBeGreaterThan(first);
  await canvas.click({ position: { x: 150, y: 90 } });
  const third = await paintedPixels(page);
  await canvas.click({ position: { x: 300, y: 230 } });
  const fourth = await paintedPixels(page);
  expect(fourth).toBeGreaterThan(third);
  await page.getByRole("button", { name: "پاک کردن خطوط دستی", exact: true }).click();
  expect(await paintedPixels(page)).toBeLessThan(second);
  await expect(canvas).toBeVisible();
});
