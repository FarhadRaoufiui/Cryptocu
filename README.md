# Wallex Bot

[English](#english) | [فارسی](#فارسی)

---

<a id="english"></a>

## English

A local web app (Flask) that analyzes and screens crypto markets listed on the [Wallex](https://wallex.ir) exchange. It uses only Wallex's public API, so **no API key is needed**. The UI is in Persian.

> **Disclaimer:** This tool produces statistical estimates and technical-analysis signals, not financial advice. Nothing here guarantees profit. News sentiment is a rough keyword lexicon and has not been backtested.

### Features

The UI has four tabs (details in [docs/tabs/](docs/tabs/README.md), written in Persian):

| Tab | What it does | Endpoint |
|---|---|---|
| Coin analysis | Ichimoku-based bullish/bearish/neutral outlook, candlestick patterns, trendlines, price action, news sentiment and a 7-day probabilistic forecast | `/api/analyze`, `/api/patterns`, `/api/forecast`, `/api/lines`, `/api/price-action`, `/api/analyze-news` |
| Future gainers | Screens all markets for coins likely to rise over 7 days | `/api/upside` |
| Future losers | The mirror screen: coins likely to fall | `/api/downside` |
| Portfolio | Turns a budget (Toman or USDT) into three buy portfolios: aggressive, balanced and low-risk | `/api/portfolio` |

Other details:
- Ichimoku periods (Tenkan, Kijun, Senkou B, shift) are configurable.
- News comes from Google News RSS, plus optional custom RSS feeds.
- Screens and portfolios use RSI and price-action filters.
- Portfolio positions respect each market's step size and minimum order size.
- Results are cached in memory (5–10 minutes) and cleared on restart.

### Project layout

| File | Role |
|---|---|
| `app.py` | Flask server and all `/api/*` endpoints |
| `wallex_client.py` | Wallex public API client (markets and candles) |
| `signal_engine.py`, `ichimoku.py` | Ichimoku calculation and outlook |
| `candle_patterns.py`, `trendlines.py`, `price_action.py` | Pattern, trendline and price-action detection |
| `forecast.py` | 7-day bootstrap forecast bands |
| `news.py` | News fetching and headline sentiment |
| `upside.py` | Gainers/losers screen |
| `portfolio.py` | Budget-to-portfolio builder |
| `backtest.py`, `pattern_backtest.py`, `daily_strategy.py` | Backtesting and strategy experiments |
| `templates/index.html`, `static/` | Front end and fonts |
| `test_*.py` | Pytest test suite |

### Getting started

Requirements: Python 3.9+ and internet access to `api.wallex.ir`.

```bash
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>. The server listens on localhost only.

### Tests

```bash
pytest
```

### Notes

- Supported timeframes: `1, 15, 60, 240, 480, 720, 1D, 2D, 3D`.
- Symbols are normalized: `btc` becomes `BTCUSDT`.
- Errors are returned as `{"error": "<Persian message>"}` with status 400, 404, 422 or 502.

---

<a id="فارسی"></a>

<div dir="rtl">

## فارسی

یک برنامه‌ی وب محلی (Flask) برای تحلیل و غربالگری بازار ارزهای دیجیتال صرافی [والکس](https://wallex.ir). این برنامه فقط از API عمومی والکس استفاده می‌کند، پس **به کلید API نیازی نیست**. رابط کاربری فارسی است.

> **هشدار:** خروجی این ابزار تخمین آماری و سیگنال تحلیل تکنیکال است و توصیه‌ی مالی نیست. هیچ سودی تضمین نمی‌شود. تحلیل احساسات خبر فقط یک واژه‌نامه‌ی کلیدواژه‌ای ساده است و بک‌تست نشده است.

### امکانات

رابط کاربری چهار تب دارد (توضیح کامل هر تب در [docs/tabs/](docs/tabs/README.md)):

| تب | کاربرد | endpoint |
|---|---|---|
| تحلیل ارز | دید صعودی/نزولی/خنثی بر پایه‌ی ایچیموکو، الگوهای کندلی، خطوط روند، پرایس اکشن، احساسات خبر و پیش‌بینی احتمالاتی ۷ روزه | `/api/analyze`، `/api/patterns`، `/api/forecast`، `/api/lines`، `/api/price-action`، `/api/analyze-news` |
| سودآورهای آینده | غربال همه‌ی بازارها برای ارزهایی که احتمال رشدشان در ۷ روز بیشتر است | `/api/upside` |
| زیان‌آورهای آینده | غربال آینه‌ای: ارزهایی که احتمال افتشان بیشتر است | `/api/downside` |
| سبد خرید | تبدیل بودجه (تومان یا تتر) به سه سبد خرید: تهاجمی، متعادل و کم‌ریسک | `/api/portfolio` |

نکات دیگر:
- دوره‌های ایچیموکو (تنکان، کیجون، سنکو B و شیفت) قابل تنظیم‌اند.
- اخبار از Google News RSS و فیدهای RSS دلخواه (اختیاری) گرفته می‌شود.
- غربال‌ها و سبد خرید از فیلتر RSI و پرایس اکشن استفاده می‌کنند.
- حجم هر پوزیشن در سبد خرید با گام قیمت و حداقل سفارش هر بازار سازگار می‌شود.
- نتایج ۵ تا ۱۰ دقیقه در حافظه کش می‌شوند و با ری‌استارت سرور پاک می‌شوند.

### ساختار پروژه

| فایل | نقش |
|---|---|
| `app.py` | سرور Flask و همه‌ی endpointهای `/api/*` |
| `wallex_client.py` | کلاینت API عمومی والکس (بازارها و کندل‌ها) |
| `signal_engine.py`، `ichimoku.py` | محاسبه‌ی ایچیموکو و دید بازار |
| `candle_patterns.py`، `trendlines.py`، `price_action.py` | تشخیص الگوی کندلی، خط روند و پرایس اکشن |
| `forecast.py` | باندهای پیش‌بینی ۷ روزه با روش بوت‌استرپ |
| `news.py` | دریافت خبر و احساسات تیترها |
| `upside.py` | غربال سودآورها/زیان‌آورها |
| `portfolio.py` | ساخت سبد خرید از روی بودجه |
| `backtest.py`، `pattern_backtest.py`، `daily_strategy.py` | بک‌تست و آزمایش استراتژی |
| `templates/index.html`، `static/` | فرانت‌اند و فونت‌ها |
| `test_*.py` | تست‌های pytest |

### شروع کار

پیش‌نیاز: پایتون ۳٫۹ یا بالاتر و دسترسی اینترنت به `api.wallex.ir`.

```bash
pip install -r requirements.txt
python app.py
```

سپس آدرس <http://127.0.0.1:5000> را باز کنید. سرور فقط روی localhost گوش می‌دهد.

### تست

```bash
pytest
```

### نکات

- تایم‌فریم‌های مجاز: `1, 15, 60, 240, 480, 720, 1D, 2D, 3D`.
- نمادها نرمال می‌شوند: `btc` به `BTCUSDT` تبدیل می‌شود.
- خطاها به شکل `{"error": "پیام فارسی"}` با کد 400، 404، 422 یا 502 برمی‌گردند.

</div>
