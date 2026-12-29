import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { isAnalysisResponse, type AnalysisOption } from "./analysis";
import { isScreenResponse } from "./screens";
import { isPortfolioResponse } from "./portfolio";
import { isMacroData } from "./macro";

// Snapshot generated offline by tests/fixtures/generate_backend.py from the
// real Flask routes and synthetic candles, not hand-written frontend shapes.
const fixture: Record<string, unknown> = JSON.parse(
  readFileSync(resolve(process.cwd(), "tests/fixtures/backend.json"), "utf8"),
);

describe("contracts against Flask-generated synthetic responses", () => {
  it.each(["ich", "news", "pat", "fc", "tl", "pa", "adv"] as AnalysisOption[])(
    "accepts the real %s route shape",
    option => expect(isAnalysisResponse(option, fixture[option])).toBe(true),
  );
  it.each(["upside", "downside"])("accepts the real %s screen shape", key => {
    expect(isScreenResponse(fixture[key])).toBe(true);
  });
  it("accepts a USDT portfolio when no TMN conversion rate exists", () => {
    expect(isPortfolioResponse(fixture.portfolio_no_rate)).toBe(true);
  });
  it("accepts the real macro route shape", () => expect(isMacroData(fixture.macro)).toBe(true));
});
