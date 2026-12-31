# ربات چارت

نصب:

    pip install -r requirements.txt

اجرا (همه‌ی فایل‌ها باید در یک پوشه باشند):

    python liquidity_chart.py BTCUSDT               # سبک Liquidity Sweep با داده‌ی زنده
    python chart_styles.py BTCUSDT 1h               # سبک‌های SMC ، Price Action ، Harmonic
    python from_csv.py BTCUSDT-1m-2026-11-10.zip    # از روی فایل دیتای یک‌دقیقه‌ای

برای تست بدون اینترنت به‌جای نام نماد بنویسید: --demo
(فقط برای liquidity_chart.py و chart_styles.py)

نام کانال: متغیر CHANNEL را در liquidity_chart.py تغییر دهید.

فایل pro_chart.py محاسبات مشترک است.

## سبک‌های تازه

    python more_styles.py BTCUSDT 1m          # همه‌ی ۱۱ سبک
    python more_styles.py BTCUSDT 4h rsi      # یک سبک

بازه از تایم‌فریم: تا ۵ دقیقه Scalp ، تا ۱ ساعت Intraday ، زیر یک روز Swing ، روزانه و بالاتر Position

## DTM

    python dtm_styles.py BTCUSDT 4h              # هر پنج روش
    python dtm_styles.py BTCUSDT 1h dtm_miracle  # یک روش

## وایکوف، الیوت، RTM، الگوهای کلاسیک

    python last_styles.py BTCUSDT 4h

همه با هم:  python all_styles.py BTCUSDT 4h   (به‌علاوه‌ی chart_styles.py و liquidity_chart.py)

## نسخهٔ استودیو (طراحی جدید)

    python studio.py BTCUSDT 4h

    python studio.py --files BTCUSDT-1m-*.zip

## ظاهر چارت دستی

    python tv.py BTCUSDT-1m-*.zip

## آخرین لحظه‌ای که هر سبک جهت داده

    python when.py BTCUSDT-1m-*.zip
