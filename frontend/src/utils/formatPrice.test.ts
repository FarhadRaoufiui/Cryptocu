import { describe, expect, it } from "vitest";
import { formatPrice } from "./formatPrice";

describe("market price formatting", () => {
  it("preserves significant digits for very small nonzero prices", () => {
    expect(formatPrice(0.000000123)).toBe("0.000000123");
  });
  it("uses the legacy price precision for normal and sub-unit prices", () => {
    expect(formatPrice(1234.567)).toBe("1,234.57");
    expect(formatPrice(0.123456789)).toBe("0.123457");
    expect(formatPrice(0)).toBe("0");
  });
  it("does not invent a price for invalid or missing data", () => {
    expect(formatPrice(null)).toBe("—");
    expect(formatPrice(undefined)).toBe("—");
    expect(formatPrice(Number.NaN)).toBe("—");
  });
});
