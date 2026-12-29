export const symbolsMeta = [{ base: "BTC", symbol: "BTCUSDT", fa: "بیت‌کوین" }];

export const landingSummary = { headlines: [] };

export const upside = {
  hours: 1,
  days: null,
  rows: [],
  total: 0,
  screened: 1,
  errors: 0,
};

export const shortPortfolio = {
  amount: 10000000,
  currency: "TMN",
  budget_tmn: 10000000,
  budget_usdt: 250,
  usdt_tmn: 40000,
  hours: null,
  days: 7,
  direction: "short",
  total: 0,
  errors: 0,
  portfolios: {
    aggressive: { label: "تهاجمی", desc: "ریسک بیشتر", expected_pct: 0, best_pct: 0, worst_pct: 0, reserve_pct: 100, reserve_tmn: 10000000, reserve_usdt: 250, positions: [] },
    balanced: { label: "متعادل", desc: "ریسک متعادل", expected_pct: 0, best_pct: 0, worst_pct: 0, reserve_pct: 100, reserve_tmn: 10000000, reserve_usdt: 250, positions: [] },
    low_risk: { label: "کم‌ریسک", desc: "ریسک کمتر", expected_pct: 0, best_pct: 0, worst_pct: 0, reserve_pct: 100, reserve_tmn: 10000000, reserve_usdt: 250, positions: [] },
  },
};
