# Wallex Bot — Crypto Technical Analysis, Ichimoku Signals & Market Screener for Wallex (ربات تحلیل تکنیکال والکس)

> Free, open-source Flask app for **Wallex** (والکس) crypto analysis: **Ichimoku Cloud** signals, candlestick patterns, price action, Fibonacci, RSI, 7-day price forecast, buy/sell **market screener**, portfolio builder, and USD & gold outlook. No API key needed.
> ابزار رایگان و متن‌باز **تحلیل تکنیکال ارز دیجیتال** برای صرافی **والکس**: سیگنال **ایچیموکو**، الگوهای کندل استیک، پرایس اکشن، فیبوناچی، RSI، پیش‌بینی قیمت، **اسکرینر بازار**، پرتفوی پیشنهادی و تحلیل دلار و طلا.

<sub>Keywords: wallex, wallex api, wallex bot, crypto analysis, ichimoku, technical analysis, candlestick patterns, price action, fibonacci, RSI, crypto screener, USDT, bitcoin, تحلیل تکنیکال, ایچیموکو, ارز دیجیتال, بیت کوین, تتر, والکس, ربات معامله‌گر, سیگنال خرید و فروش, پیش‌بینی قیمت, قیمت دلار, قیمت طلا</sub>

[English](#english) | [فارسی](#فارسی)

---

<a id="english"></a>

## English

A local web app (Flask) for **crypto technical analysis** that analyzes and screens markets listed on the [Wallex](https://wallex.ir) exchange (Bitcoin, Ethereum, USDT pairs and more) with Ichimoku, candlestick patterns, RSI and forecasts. It uses only Wallex's public API, so **no API key is needed**. The UI is in Persian.

> **Disclaimer:** This tool produces statistical estimates and technical-analysis signals, not financial advice. Nothing here guarantees profit. News sentiment is a rough keyword lexicon and has not been backtested.

### Features

The UI has five tabs (details in [docs/tabs/](docs/tabs/README.md), written in Persian):

| Tab | What it does | Endpoint |
|---|---|---|
| Coin analysis | Ichimoku-based bullish/bearish/neutral outlook, candlestick patterns, trendlines, price action, Fibonacci retracement/extension, news sentiment, a 7-day probabilistic forecast, a combined verdict (Ichimoku + price action + Fibonacci + patterns + RSI) and an entry / target / stop plan | `/api/v1/analyze`, `/api/v1/advice`, `/api/v1/patterns`, `/api/v1/forecast`, `/api/v1/lines`, `/api/v1/price-action`, `/api/v1/analyze-news` |
| Future gainers | Screens all markets for coins likely to rise over 7 days, with a combined verdict and entry / target / stop plan per coin | `/api/v1/upside` |
| Future losers | The mirror screen: coins likely to fall | `/api/v1/downside` |
| Portfolio | Turns a budget (Toman or USDT) into three buy portfolios: aggressive (پرریسک), balanced (منطقی) and low-risk (کم‌ریسک‌ترین) | `/api/v1/portfolio` |
| Dollar & gold | Estimates the dollar (USDT/TMN) and gold (PAXG/USDT, PAXG/TMN) for 1, 3, 6 and 12 months ahead: trend, RSI, volatility band, news sentiment and an entry / target / stop plan per horizon | `/api/v1/macro` |

Other details:
- Ichimoku periods (Tenkan, Kijun, Senkou B, shift) are configurable.
- The combined verdict weighs Ichimoku (2.0), price action (1.5), Fibonacci (1.5), recent candle patterns (1.0) and RSI (0.5) into one direction; it abstains when price is far from the cloud.
- News comes from Google News RSS, plus optional custom RSS feeds. The dollar & gold tab also reads Iranian news sites (IRNA, ISNA, Mehr, ...) for Persian headlines.
- Screens and portfolios use RSI and price-action filters.
- Portfolio positions respect each market's step size and minimum order size.
- Results are cached in memory (5–10 minutes; the dollar & gold tab 10 minutes) and cleared on restart. The «به‌روزرسانی» button on that tab passes `refresh=1` to re-read news and prices, with a 15-second cooldown.
- Other endpoints: `/api/v1/symbols`, `/api/v1/daily-strategy`, `/api/v1/news-sources`.
- The dollar & gold drift shrinkage, news weights and thresholds are judgement calls and have not been backtested; treat them as statistical estimates, not predictions.

### API documentation

The HTTP API is described in OpenAPI 3.1 and documented with [Scalar](https://scalar.com):

- <http://127.0.0.1:5000/docs> — interactive API reference (also linked from the «مستندات API» button in the UI tab bar)
- <http://127.0.0.1:5000/openapi.json> — the raw OpenAPI spec

The spec is written by hand in `src/wallex_bot/openapi.py`, so keep it in sync when adding or changing endpoints or parameters. The Scalar page loads its script from the jsDelivr CDN, so the browser needs internet access to open `/docs`; no extra Python dependency is required.

### Project layout

The code is a `src`-layout package. All modules below live in `src/wallex_bot/` unless a path is given.

| File | Role |
|---|---|
| `src/wallex_bot/app.py` | Flask app factory; registers the blueprints below |
| `src/wallex_bot/web/` | HTTP layer: `coin.py`, `screens.py`, `news_routes.py`, `macro_routes.py`, `pages.py` (UI, `/docs`, `/openapi.json`), shared helpers in `common.py` |
| `src/wallex_bot/cache.py` | `TTLCache` used by the routes |
| `openapi.py` | OpenAPI 3.1 spec rendered by Scalar |
| `wallex_client.py` | Wallex public API client (markets and candles) |
| `signal_engine.py`, `ichimoku.py` | Ichimoku calculation and outlook |
| `candle_patterns.py`, `trendlines.py`, `price_action.py` | Pattern, trendline and price-action detection |
| `fibonacci.py`, `indicators.py` | Fibonacci retracement/extension levels and RSI |
| `advice.py`, `consensus.py` | Combined verdict from Ichimoku, price action, Fibonacci, patterns and RSI |
| `trade_plan.py` | Entry / target / stop plan from price-action levels and the forecast band |
| `forecast.py` | 7-day bootstrap forecast bands (also used by the dollar & gold outlook) |
| `news.py` | News fetching (coins, and macro headlines in English and Persian) and headline sentiment |
| `upside.py` | Gainers/losers screen (includes the combined verdict and trade plan per row) |
| `portfolio.py` | Budget-to-portfolio builder |
| `macro.py` | Dollar and gold outlook for 1, 3, 6 and 12 months |
| `backtest.py`, `daily_strategy.py` | Backtesting and daily strategy |
| `templates/index.html`, `static/` | Front end and fonts |
| `scripts/` | Command-line tools: `check.py`, `pattern_backtest.py`, `advice_backtest.py`, `update_test_badge.py` (refreshes the test badge in this README), `build_pages.py` (GitHub Pages) and research experiments (outputs go to the git-ignored `results/`) |
| `tests/` | Pytest test suite (pytest config lives in `pyproject.toml`) |

The React/TypeScript interface in [`frontend/`](frontend/README.md) is opt-in;
the legacy interface remains the default. Build it with `npm ci && npm run
build` from `frontend/`, then set `WALLEX_REACT_UI=1` before starting Flask.
The build output is packaged into wheels but is intentionally not committed.
If the flag is enabled without a build, `/` returns a Persian setup error
instead of silently falling back to the legacy UI. API and `/docs` routes are
unchanged.

### Getting started

Requirements: Python 3.9+ and internet access to `api.wallex.ir`.

```bash
pip install -e .[dev]
wallex-bot            # or: python -m wallex_bot
```

Then open <http://127.0.0.1:5000>. The server listens on localhost only. API documentation is at <http://127.0.0.1:5000/docs>.

### Tests

```bash
pytest
```

<!-- TEST_STATUS:START -->
![tests](https://img.shields.io/badge/tests-219%20passed-brightgreen)
Last run: 2026-12-28 — 219 passed
<!-- TEST_STATUS:END -->

To refresh the status above after a run:

```bash
python scripts/update_test_badge.py
```

### Notes

- Supported timeframes: `1, 15, 60, 240, 480, 720, 1D, 2D, 3D`.
- Symbols are normalized: `btc` becomes `BTCUSDT`.
- Errors are returned as `{"error": "<Persian message>"}` with status 400, 404, 422 or 502.

---

<a id="فارسی"></a>

<div dir="rtl">

## فارسی

یک برنامه‌ی وب محلی (Flask) برای **تحلیل تکنیکال ارز دیجیتال** و غربالگری بازار صرافی [والکس](https://wallex.ir) (بیت کوین، اتریوم، جفت‌ارزهای تتر و ...) با ایچیموکو، الگوهای کندل استیک، RSI و پیش‌بینی قیمت. این برنامه فقط از API عمومی والکس استفاده می‌کند، پس **به کلید API نیازی نیست**. رابط کاربری فارسی است.

> **هشدار:** خروجی این ابزار تخمین آماری و سیگنال تحلیل تکنیکال است و توصیه‌ی مالی نیست. هیچ سودی تضمین نمی‌شود. تحلیل احساسات خبر فقط یک واژه‌نامه‌ی کلیدواژه‌ای ساده است و بک‌تست نشده است.

### امکانات

رابط کاربری پنج تب دارد (توضیح کامل هر تب در [docs/tabs/](docs/tabs/README.md)):

| تب | کاربرد | endpoint |
|---|---|---|
| تحلیل ارز | دید صعودی/نزولی/خنثی بر پایه‌ی ایچیموکو، الگوهای کندلی، خطوط روند، پرایس اکشن، اصلاح و اکستنشن فیبوناچی، احساسات خبر، پیش‌بینی احتمالاتی ۷ روزه، نظر ترکیبی (ایچیموکو + پرایس اکشن + فیبوناچی + الگوها + RSI) و برنامه‌ی ورود/هدف/حد ضرر | `/api/v1/analyze`، `/api/v1/advice`، `/api/v1/patterns`، `/api/v1/forecast`، `/api/v1/lines`، `/api/v1/price-action`، `/api/v1/analyze-news` |
| سودآورهای آینده | غربال همه‌ی بازارها برای ارزهایی که احتمال رشدشان در ۷ روز بیشتر است، همراه با نظر ترکیبی و برنامه‌ی ورود/هدف/حد ضرر برای هر ارز | `/api/v1/upside` |
| زیان‌آورهای آینده | غربال آینه‌ای: ارزهایی که احتمال افتشان بیشتر است | `/api/v1/downside` |
| سبد خرید | تبدیل بودجه (تومان یا تتر) به سه سبد خرید: پرریسک، منطقی و کم‌ریسک‌ترین | `/api/v1/portfolio` |
| دلار و طلا | تخمین قیمت دلار (تتر/تومان) و طلا (PAXG/USDT و PAXG/TMN) برای ۱، ۳، ۶ و ۱۲ ماه آینده: روند، RSI، بازه‌ی نوسان، لحن اخبار و برنامه‌ی ورود/هدف/حد ضرر برای هر افق | `/api/v1/macro` |

نکات دیگر:
- دوره‌های ایچیموکو (تنکان، کیجون، سنکو B و شیفت) قابل تنظیم‌اند.
- نظر ترکیبی، ایچیموکو (وزن ۲٫۰)، پرایس اکشن (۱٫۵)، فیبوناچی (۱٫۵)، الگوهای کندلی اخیر (۱٫۰) و RSI (۰٫۵) را به یک جهت تبدیل می‌کند و وقتی قیمت از ابر فاصله‌ی زیاد دارد، جهت را اعلام نمی‌کند.
- اخبار از Google News RSS و فیدهای RSS دلخواه (اختیاری) گرفته می‌شود. تب «دلار و طلا» علاوه بر آن از خبرگزاری‌های ایرانی (ایرنا، ایسنا، مهر و ...) هم تیتر فارسی می‌خواند.
- غربال‌ها و سبد خرید از فیلتر RSI و پرایس اکشن استفاده می‌کنند.
- حجم هر پوزیشن در سبد خرید با گام قیمت و حداقل سفارش هر بازار سازگار می‌شود.
- نتایج ۵ تا ۱۰ دقیقه در حافظه کش می‌شوند (تب «دلار و طلا» ۱۰ دقیقه) و با ری‌استارت سرور پاک می‌شوند. دکمه‌ی «به‌روزرسانی» در آن تب با `refresh=1` اخبار و قیمت‌ها را دوباره می‌خواند و ۱۵ ثانیه فاصله‌ی امن دارد.
- endpointهای دیگر: `/api/v1/symbols`، `/api/v1/daily-strategy`، `/api/v1/news-sources`.
- ضریب تضعیف روند، وزن اخبار و آستانه‌های تب «دلار و طلا» قضاوت شخصی‌اند و بک‌تست نشده‌اند؛ آن‌ها را تخمین آماری بدانید، نه پیش‌بینی.

### مستندات API

API این برنامه با OpenAPI 3.1 توصیف شده و با [Scalar](https://scalar.com) نمایش داده می‌شود:

- <http://127.0.0.1:5000/docs> — مستندات تعاملی API (از دکمه‌ی «مستندات API» در نوار تب‌های رابط کاربری هم باز می‌شود)
- <http://127.0.0.1:5000/openapi.json> — خود فایل OpenAPI

این مشخصات به‌صورت دستی در `src/wallex_bot/openapi.py` نوشته شده، پس هنگام اضافه یا تغییر دادن endpointها یا پارامترها آن را هم به‌روز کنید. صفحه‌ی Scalar اسکریپتش را از CDN جی‌اس‌دلیور بارگذاری می‌کند، بنابراین برای باز کردن `/docs` مرورگر به اینترنت نیاز دارد؛ هیچ وابستگی پایتونی اضافه‌ای لازم نیست.

### ساختار پروژه

کد به‌صورت پکیج با ساختار `src` است. همه‌ی ماژول‌های زیر، مگر جایی که مسیر آمده، در `src/wallex_bot/` قرار دارند.

| فایل | نقش |
|---|---|
| `src/wallex_bot/app.py` | سازنده‌ی اپ Flask؛ blueprintهای زیر را ثبت می‌کند |
| `src/wallex_bot/web/` | لایه‌ی HTTP: `coin.py`، `screens.py`، `news_routes.py`، `macro_routes.py`، `pages.py` (رابط کاربری، `/docs` و `/openapi.json`) و کمکی‌های مشترک در `common.py` |
| `src/wallex_bot/cache.py` | `TTLCache` که routeها استفاده می‌کنند |
| `openapi.py` | مشخصات OpenAPI 3.1 که با Scalar نمایش داده می‌شود |
| `wallex_client.py` | کلاینت API عمومی والکس (بازارها و کندل‌ها) |
| `signal_engine.py`، `ichimoku.py` | محاسبه‌ی ایچیموکو و دید بازار |
| `candle_patterns.py`، `trendlines.py`، `price_action.py` | تشخیص الگوی کندلی، خط روند و پرایس اکشن |
| `fibonacci.py`، `indicators.py` | سطوح اصلاح و اکستنشن فیبوناچی و RSI |
| `advice.py`، `consensus.py` | نظر ترکیبی از ایچیموکو، پرایس اکشن، فیبوناچی، الگوها و RSI |
| `trade_plan.py` | برنامه‌ی ورود/هدف/حد ضرر از سطوح پرایس اکشن و باند پیش‌بینی |
| `forecast.py` | باندهای پیش‌بینی ۷ روزه با روش بوت‌استرپ (در تب دلار و طلا هم استفاده می‌شود) |
| `news.py` | دریافت خبر (ارزها و تیترهای کلان به انگلیسی و فارسی) و احساسات تیترها |
| `upside.py` | غربال سودآورها/زیان‌آورها (با نظر ترکیبی و برنامه‌ی معامله در هر ردیف) |
| `portfolio.py` | ساخت سبد خرید از روی بودجه |
| `macro.py` | چشم‌انداز دلار و طلا برای ۱، ۳، ۶ و ۱۲ ماه |
| `backtest.py`، `daily_strategy.py` | بک‌تست و استراتژی روزانه |
| `templates/index.html`، `static/` | فرانت‌اند و فونت‌ها |
| `scripts/` | ابزارهای خط فرمان: `check.py`، `pattern_backtest.py`، `advice_backtest.py`، `update_test_badge.py` (نشان تست در همین README را به‌روز می‌کند)، `build_pages.py` (صفحه‌ی GitHub Pages) و آزمایش‌های پژوهشی (خروجی‌ها در پوشه‌ی `results/` که در git نادیده گرفته می‌شود) |
| `tests/` | تست‌های pytest (تنظیمات pytest در `pyproject.toml` است) |

### شروع کار

پیش‌نیاز: پایتون ۳٫۹ یا بالاتر و دسترسی اینترنت به `api.wallex.ir`.

```bash
pip install -e .[dev]
wallex-bot            # یا: python -m wallex_bot
```

سپس آدرس <http://127.0.0.1:5000> را باز کنید. سرور فقط روی localhost گوش می‌دهد. مستندات API در <http://127.0.0.1:5000/docs> در دسترس است.

### تست

```bash
pytest
```

<!-- TEST_STATUS:START -->
![tests](https://img.shields.io/badge/tests-219%20passed-brightgreen)
Last run: 2026-12-28 — 219 passed
<!-- TEST_STATUS:END -->

برای به‌روز کردن وضعیت بالا بعد از هر اجرا:

```bash
python scripts/update_test_badge.py
```

### نکات

- تایم‌فریم‌های مجاز: `1, 15, 60, 240, 480, 720, 1D, 2D, 3D`.
- نمادها نرمال می‌شوند: `btc` به `BTCUSDT` تبدیل می‌شود.
- خطاها به شکل `{"error": "پیام فارسی"}` با کد 400، 404، 422 یا 502 برمی‌گردند.

</div>
