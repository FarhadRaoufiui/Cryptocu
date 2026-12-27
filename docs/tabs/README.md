# فرایند تب‌های ربات والکس

این پوشه فرایند هر تب رابط کاربری (`templates/index.html`) را از لحظه‌ی کلیک کاربر تا نمایش نتیجه، تب به تب و در فایل‌های جداگانه توضیح می‌دهد.

| تب | فایل مستند | endpoint اصلی | ماژول محاسباتی |
|---|---|---|---|
| تحلیل ارز | [analysis.md](analysis.md) | `/api/analyze`، `/api/analyze-news`، `/api/patterns`، `/api/forecast`، `/api/lines`، `/api/price-action` | `signal_engine.py`، `news.py`، `candle_patterns.py`، `forecast.py`، `trendlines.py`، `price_action.py` |
| سودآورهای آینده | [upside.md](upside.md) | `/api/upside` | `upside.py` (`direction="up"`) |
| زیان‌آورهای آینده | [downside.md](downside.md) | `/api/downside` | `upside.py` (`direction="down"`) |
| سبد خرید | [portfolio.md](portfolio.md) | `/api/portfolio` | `portfolio.py` + `upside.py` |

## زیرساخت مشترک همه‌ی تب‌ها

- **سرور:** `app.py` (Flask روی `127.0.0.1:5000`). صفحه‌ی اصلی `/` فقط `templates/index.html` را برمی‌گرداند؛ همه‌ی محاسبات سمت سرور و در endpointهای `/api/*` انجام می‌شود.
- **داده‌ی والکس:** `wallex_client.py` بدون کلید API:
  - `get_markets()` → `GET https://api.wallex.ir/v1/markets` (قیمت لحظه‌ای، `minNotional`، `minQty`، `stepSize`، نام فارسی/انگلیسی ارز)
  - `get_symbols()` → خلاصه‌ی بازارها؛ در `app.py` به مدت **۶۰۰ ثانیه** کش می‌شود.
  - `get_candles(symbol, resolution, count)` → `GET /v1/udf/history`؛ کندل‌ها به‌صورت `{t,o,h,l,c,v}` از قدیم به جدید.
  - تایم‌فریم‌های مجاز: `1, 15, 60, 240, 480, 720, 1D, 2D, 3D`.
- **نرمال‌سازی نماد:** `normalize()` در `app.py` حروف غیرالفبایی را حذف و حروف را بزرگ می‌کند و اگر نماد به `USDT` یا `TMN` ختم نشود، `USDT` اضافه می‌کند (مثلاً `btc` → `BTCUSDT`).
- **قالب خطاها:** همه‌ی endpointها خطا را به شکل `{"error": "پیام فارسی"}` برمی‌گردانند: `400` پارامتر نامعتبر، `404` نماد ناموجود، `422` داده/مقدار نامعتبر، `502` خطای ارتباط با والکس.
- **نقشه‌ی تب‌ها در فرانت‌اند:** تابع `showTab()` در `index.html` پنل مربوطه را نشان می‌دهد و هنگام باز شدن تب‌های «سودآورها»، «زیان‌آورها» و «سبد خرید» بلافاصله تابع بارگذاری آن‌ها را صدا می‌زند؛ تب «تحلیل ارز» فقط با دکمه‌ی «تحلیل» یا Enter اجرا می‌شود.
- **کش‌ها:** کش‌ها در حافظه‌ی پروسه‌ی Flask هستند و با ری‌استارت سرور پاک می‌شوند. کش غربال‌ها و سبد خرید بر اساس کلید تنظیمات و با انقضای **۳۰۰ ثانیه** است؛ کش نمادها **۶۰۰ ثانیه**؛ کش خبر `news.py` بر اساس (URL، پارامترها) **۶۰۰ ثانیه**.
