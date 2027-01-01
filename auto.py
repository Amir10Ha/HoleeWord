# -*- coding: utf-8 -*-
"""ارسال خودکار استراتژی‌ها به کانال — داده‌ی زنده‌ی بایننس (رایگان و بدون کلید)

اجرا:  python auto.py (حلقه‌ی دائمی)  یا  python auto.py --once (یه دور، برای GitHub Actions)
نصب:   pandas numpy matplotlib requests pillow
ربات باید ادمین کانال باشه. برای بایننس و تلگرام ممکنه VPN لازم باشه.

هر سبک فقط وقتی فرستاده می‌شه که «جهت تازه» پیدا کنه. دور اول فقط وضعیت فعلی ثبت می‌شه.
"""
import html
import json
from collections import Counter, deque
import numpy as np
import os
import random
import re
import shlex
import sys
import time
from datetime import datetime, timedelta, timezone

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
import pandas as pd
import requests
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)
os.makedirs("out", exist_ok=True)

import chart_styles as cs
import dtm_styles
import last_styles
import liquidity_chart as lq
import more_styles
import studio
import copies
import tracker
import triangle as tri
import tv
from watermark import watermark
from pro_chart import add_indicators

# ───────── تنظیمات ─────────
BOT_TOKEN = os.getenv("BOT_TOKEN", "")   # توی GitHub از Secrets؛ توی گوشی یه بار می‌پرسه
CHANNEL = "@QuantexAI_Trader"
GROUP = -1002816177425          # گروه QuantexAI_Trader_Global
TOPICS = {                      # آیدی تاپیک: سبک‌هایی که می‌رن توش
    45: ("ICT", "smc", "rtm", "wyckoff", "classic", "supply_demand"),
    47: ("elliott", "harmonic", "fibonacci", "pivot_points", "classic_patterns", "triangle"),
    49: ("ichimoku", "rsi", "macd", "bollinger", "moving_average"),
    51: ("trend", "breakout", "mean_reversion"),
    68: ("sp2l", "dtm_miracle", "dtm_trt", "dtm_oc", "dtm_ma", "dtm_cloud"),
}
TOPIC_OF = {name: topic for topic, names in TOPICS.items() for name in names}
TERMS_LINK = ""                 # لینک پیام «شرایط استفاده» (خالی = نشون داده نمی‌شه)
START_LINK = "https://t.me/QuantexAI_Trader/1092"
TIMEFRAMES = ["1h", "30m", "15m"]   # از بزرگ به کوچیک، که سقف پیام اول به تایم‌فریم‌های مهم‌تر برسه
TOP = 20                        # تعداد ارزهای پرحجم
MAX_PER_ROUND = 5               # سقف پیام هر سبک در هر دور
SEND_CHART = True               # عکس چارت + متن
AI_LINE = ""                    # خط امضای جدا زیر تحلیل (خالی = نشون داده نمی‌شه)
ICT = True
# ICT دو تایم‌فریم لازم داره: (ورود، ساختار، قانون resample، چند کندل ورود = یک کندل ساختار)
ICT_PAIRS = [("1h", "1d", "1D", 24), ("30m", "4h", "4h", 8), ("15m", "4h", "4h", 16)]
DELAY = 4
# حداقل فاصله‌ی دو تحلیلِ هم‌تایم‌فریم (ثانیه)، مشترک بین همه‌ی سبک‌ها
TF_GAP = {"5m": 30, "15m": 45, "30m": 60, "1h": 90, "4h": 120, "1d": 180}
MIN_GAP = 8                     # حداقل فاصله‌ی هر دو تحلیل (هر تحلیل ۱ پیامه؛ سقف تلگرام ۲۰ پیام در دقیقه)
HISTORY_DAYS = 10               # حداقل این‌قدر تاریخچه برای تحلیلِ «الان» گرفته می‌شه

HOSTS = ["https://api.binance.com", "https://data-api.binance.vision"]
STABLE = {"USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "USD1", "USDE", "EUR", "PAXG", "XUSD", "RLUSD", "BFUSD"}

STYLES = {  # کلید: (اسم، هشتگ، جمله)
    "ICT": ("ICT", "#ICT", ""),
    "smc": ("SMC", "#SMC", "الگوریتم شکست ساختار و اردر بلاک رو ردیابی کرد"),
    "classic": ("پرایس اکشن", "#پرایس_اکشن", "سطح‌ها، خط روند و میانگین‌ها خودکار رسم شدن"),
    "harmonic": ("هارمونیک", "#هارمونیک", "اسکن نسبت‌ها: الگو در نقطه‌ی D کامل شده"),
    "triangle": ("مثلث", "#مثلث", "ضلع صاف و شکستش با پردازش کندل‌ها پیدا شد"),
    "fibonacci": ("فیبوناچی", "#فیبوناچی", "موج و ناحیه‌ی طلایی خودکار محاسبه شدن"),
    "pivot_points": ("پیوت", "#پیوت", "سیستم، جای قیمت رو با پیوت دوره‌ی قبل سنجید"),
    "supply_demand": ("عرضه و تقاضا", "#عرضه_و_تقاضا", "اسکنر نزدیک‌ترین ناحیه‌ی نشکسته رو پیدا کرد"),
    "ichimoku": ("ایچیموکو", "#ایچیموکو", "ابر، تنکان و کیجون ماشینی بررسی شدن"),
    "moving_average": ("میانگین متحرک", "#میانگین_متحرک", "چیدمان EMAها و EMA 200 خودکار سنجیده شد"),
    "rsi": ("RSI", "#RSI", "الگوریتم قدرت حرکت و واگرایی رو پایش کرد"),
    "macd": ("MACD", "#MACD", "هیستوگرام و خط صفر توی اسکن خودکار بررسی شدن"),
    "bollinger": ("بولینگر", "#بولینگر", "سیستم جای قیمت داخل باندها رو اندازه گرفت"),
    "trend": ("روندی", "#روندی", "شیب و کیفیت کانال عددی محاسبه شد"),
    "breakout": ("شکست", "#شکست", "ردیاب، خروج از رنج و حجمش رو ثبت کرد"),
    "mean_reversion": ("بازگشت به میانگین", "#بازگشت_به_میانگین", "محاسبه‌ی آماری: قیمت زیاد از میانگین دور شده"),
    "sp2l": ("پورصمدی", "#پورصمدی", "اسکنر اسپایک، P-Gap و پولبک به لول رو شناسایی کرد"),
    "dtm_miracle": ("DTM امتیازی", "#DTM_امتیازی", "امتیاز برگشت از ۵، محاسبه‌شده توسط الگوریتم"),
    "dtm_trt": ("DTM TRT", "#DTM_TRT", "شکست سطح و ریتست خودکار ردیابی شد"),
    "dtm_oc": ("DTM OC", "#DTM_OC", "پین‌بار و کاتالیزور بعدش ماشینی شناسایی شدن"),
    "dtm_ma": ("DTM کراس", "#DTM_کراس", "سیستم اولین کراس بعد از چیدمان رو ثبت کرد"),
    "dtm_cloud": ("DTM ابر", "#DTM_ابر", "خروج از ابر و اولین تست خودکار رصد شد"),
    "wyckoff": ("وایکوف", "#وایکوف", "پردازش رنج: فاز و رویداد کلیدی مشخص شدن"),
    "elliott": ("الیوت", "#الیوت", "موج‌شماری با کنترل خودکار قانون‌ها"),
    "rtm": ("RTM", "#RTM", "اسکنر ناحیه‌ی دست‌نخورده و سطح QM رو پیدا کرد"),
    "classic_patterns": ("الگوهای کلاسیک", "#الگوهای_کلاسیک", "تشخیص الگو با شرط بسته شدن کندل، بدون حدس چشمی"),
}
# ───────── متن ریپلای اکانت دوم (هشدارها رو اینجا بنویس) ─────────
# "" یعنی همون متن پیش‌فرض. می‌تونی از {coin} و {tf} هم استفاده کنی.
# چند خط: "خط اول\n" "خط دوم"
REPLY_DEFAULT = "ریسک در بازار معنی مرگ داره"
REPLIES = {
    "ICT": "",              # ICT
    "smc": "",              # SMC
    "classic": "",          # پرایس اکشن
    "harmonic": "",         # هارمونیک
    "triangle": "",         # مثلث
    "fibonacci": "",        # فیبوناچی
    "pivot_points": "",     # پیوت
    "supply_demand": "",    # عرضه و تقاضا
    "ichimoku": "",         # ایچیموکو
    "moving_average": "",   # میانگین متحرک
    "rsi": "",              # RSI
    "macd": "",             # MACD
    "bollinger": "",        # بولینگر
    "trend": "",            # روندی
    "breakout": "",         # شکست
    "mean_reversion": "",   # بازگشت به میانگین
    "sp2l": "",             # پورصمدی
    "dtm_miracle": "",      # DTM امتیازی
    "dtm_trt": "",          # DTM TRT
    "dtm_oc": "",           # DTM OC
    "dtm_ma": "",           # DTM کراس
    "dtm_cloud": "",        # DTM ابر
    "wyckoff": "",          # وایکوف
    "elliott": "",          # الیوت
    "rtm": "",              # RTM
    "classic_patterns": "", # الگوهای کلاسیک
}


# ───────── کدی که متن و عکس ریپلای رو می‌سازه ─────────
# خالی = فقط متن بالا. مثال:
#   "make_reply.py --coin {coin} --tf {tf} --side {side} --style {style} --out {out}"
# کدت باید عکس رو توی مسیر {out} ذخیره کنه و متن هشدار رو print کنه.
REPLY_CMD_DEFAULT = ""
REPLY_CMDS = {}             # دستور جدا برای یک سبک: {"rsi": "other.py --coin {coin} --out {out}"}


def reply_command(name, symbol, tf, side):
    values = {"{coin}": symbol.replace("USDT", ""), "{tf}": tf,
              "{side}": "Long" if side > 0 else "Short", "{style}": name}
    args = shlex.split(REPLY_CMDS.get(name) or REPLY_CMD_DEFAULT)
    for key, value in values.items():
        args = [a.replace(key, value) for a in args]
    return args             # {out} موقع اجرا پر می‌شه


def reply_text(name, symbol, tf):
    text = REPLIES.get(name) or REPLY_DEFAULT
    return text.replace("{coin}", symbol.replace("USDT", "")).replace("{tf}", tf)


OPENERS = ["🤖 اسکنر روی {c} یه چیزی دید", "📡 داده‌های {c} همین الان پردازش شد",
           "🧠 خوانش ماشینی از {c} در {tf}", "⚙️ الگوریتم {s} روی {c} فعال شد",
           "🔎 رصد خودکار: {c} در {tf}", "🛰 سیستم {c} رو زیر نظر گرفته",
           "📊 {c} از فیلتر {s} رد شد", "🤖 گزارش اسکن {c} · {tf}"]
KEYS = {"Stage": "مرحله", "Level": "سطح", "Break direction": "جهت شکست", "Pattern": "الگو", "Status": "وضعیت",
        "Structure": "ساختار", "Schematic": "طرح", "Key event": "رویداد", "Range": "رنج", "Rules": "قانون‌ها",
        "Fresh zones": "ناحیه‌ی تازه", "Nearest zone": "نزدیک‌ترین ناحیه", "Nearest base": "نزدیک‌ترین پایه",
        "QM level": "سطح QM", "Swing": "موج", "Retraced": "اصلاح", "Golden zone": "ناحیه‌ی طلایی",
        "Position vs pivot": "نسبت به پیوت", "Central pivot": "پیوت مرکزی", "Price vs cloud": "نسبت به ابر",
        "Tenkan / Kijun": "تنکان / کیجون", "Future cloud": "ابر آینده", "Ribbon": "روبان", "Zone": "ناحیه",
        "Price vs EMA 200": "نسبت به EMA 200", "Divergence": "واگرایی", "MACD vs signal": "MACD و سیگنال‌لاین",
        "Histogram": "هیستوگرام", "Zero line": "خط صفر", "Volatility": "نوسان", "%B position": "%B",
        "Band width": "پهنای باند", "Trend": "روند", "Trend quality (R²)": "کیفیت روند", "State": "وضعیت",
        "Peak volume": "اوج حجم", "Z-score": "Z", "Stretch": "کشیدگی", "Mean": "میانگین",
        "Trendline": "خط روند", "Level touches": "برخورد به سطح", "Last structure break": "آخرین شکست ساختار",
        "Higher range position": "جای رنج بزرگ", "Point D": "نقطه‌ی D", "Implication": "برداشت",
        "Previous range": "رنج قبلی", "Channel position": "جای کانال", "Range height": "ارتفاع رنج",
        "Spike direction": "جهت اسپایک", "Cloud strength": "ضخامت ابر", "Last reset": "آخرین ریست",
        "First cross": "اولین کراس", "Reversal": "برگشت"}
VALUES = {"Bullish": "صعودی", "Bearish": "نزولی", "Neutral": "خنثی", "Up": "رو به بالا", "Down": "رو به پایین",
          "Above": "بالا", "Below": "پایین", "Inside": "داخل", "Found": "پیدا شد", "None": "—",
          "Completed": "کامل شد", "Expanding": "در حال قوی شدن", "Fading": "در حال ضعیف شدن",
          "Overbought": "اشباع خرید", "Oversold": "اشباع فروش", "Mid range": "میانه", "Squeeze": "فشرده",
          "Expanded": "باز", "Normal": "عادی", "Extreme": "خیلی زیاد", "High": "زیاد", "Sideways": "رنج",
          "Thick": "ضخیم", "Thin": "نازک", "Waiting": "منتظر", "Premium": "گرون", "Discount": "ارزان",
          "Demand": "تقاضا", "Supply": "عرضه", "Stacked up": "مرتب صعودی", "Stacked down": "مرتب نزولی",
          "Tangled": "درهم", "Broke above": "شکست رو به بالا", "Broke below": "شکست رو به پایین",
          "Inside range": "داخل رنج", "Spike done, waiting for pullback": "منتظر پولبک", "Pullback reached the level": "پولبک به لول رسید",
    "Second leg extended": "لگ دوم ادامه داد",
    "Up leg": "موج صعودی", "Down leg": "موج نزولی"}

FOUND = {}          # خروجی سبکی که الان اجرا شده
RENDER = [False]    # False = فقط تشخیص جهت (سریع‌تر)، True = ساخت عکس


ERRORS = []


def report(level, text):
    """پیام خطا/هشدار؛ توی GitHub Actions رنگی و بالای صفحه‌ی اجرا نشون داده می‌شه."""
    text = " ".join(str(text).split())
    ERRORS.append(text)
    print(f"::{level}::{text}" if os.getenv("GITHUB_ACTIONS") else f"{level}: {text}", flush=True)


# ───────── گرفتن جهت از خود سبک‌ها ─────────
def patch(module):
    original = module.finish

    def finish(fig, ax, t, v, side, facts, path, *args, **kwargs):
        FOUND.update(side=side, facts=facts)
        if RENDER[0]:
            return original(fig, ax, t, v, side, facts, path, *args, **kwargs)
        plt.close(fig)

    module.finish = finish


for _module in (more_styles, dtm_styles, last_styles, tri):
    patch(_module)
_plan, _footer = cs.plan, cs.footer


def plan(ax, v, side, *args):
    rr = _plan(ax, v, side, *args)
    if rr:
        FOUND["side"] = side
    return rr


def footer(fig, t, lines):
    FOUND["notes"] = lines
    return _footer(fig, t, lines)


cs.plan, cs.footer = plan, footer
studio.INFO.setdefault("harmonic", ("Harmonic Patterns", "XABCD ratios", "#f5b942"))
studio.CHANNEL = lq.CHANNEL = tv.CHANNEL = CHANNEL
tv.install()                    # ظاهر چارت: زمینه‌ی سفید و کندل سیاه‌وسفید
_chart_save = Figure.savefig


def save_mono(fig, path, *args, **kwargs):
    _chart_save(fig, path, *args, **kwargs)
    Image.open(path).convert("L").convert("RGB").save(path)    # هیچ رنگی توی عکس نمونه
    watermark(path)


def functions():
    return {"smc": cs.smc, "classic": cs.classic, "harmonic": cs.harmonic, "triangle": tri.triangle,
            **more_styles.STYLES, **dtm_styles.STYLES, **last_styles.STYLES}


def use_renderer(render):
    RENDER[0] = render
    Figure.savefig = save_mono if render else (lambda *a, **k: None)


def run_style(name, fn, df, symbol, tf, render=False):
    FOUND.clear()
    use_renderer(render)
    path = os.path.join("out", f"chart_{name}.png")
    try:
        fn(df, symbol, tf, False, path)
    finally:
        plt.close("all")
    facts = FOUND.get("facts")
    if facts is None and "notes" in FOUND:
        facts = [f for f in studio.old_facts(name, FOUND["notes"], tf) if f[0] != "Expected move"]
    return FOUND.get("side") or 0, facts or [], path


# ───────── داده‌ی بایننس ─────────
def binance(path, **params):
    error = None
    for host in HOSTS:
        try:
            r = requests.get(host + path, params=params, timeout=20)
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            error = e
    raise error


def top_symbols():
    rows = [r for r in binance("/api/v3/ticker/24hr")
            if r["symbol"].endswith("USDT") and r["symbol"].isascii() and r["symbol"][:-4] not in STABLE]
    rows.sort(key=lambda r: float(r["quoteVolume"]), reverse=True)
    return [r["symbol"] for r in rows[:TOP]]


def klines(symbol, interval):
    minutes = int(interval[:-1]) * {"m": 1, "h": 60, "d": 1440}[interval[-1]]
    need = max(1000, HISTORY_DAYS * 1440 // minutes + 300)   # ۳۰۰ کندل اضافه برای اندیکاتورها
    data, end = [], {}
    while len(data) < need:                 # بایننس هر بار حداکثر ۱۰۰۰ کندل می‌ده
        page = binance("/api/v3/klines", symbol=symbol, interval=interval, limit=1000, **end)
        data = page + data
        if len(page) < 1000:
            break
        end = {"endTime": page[0][0] - 1}
    df = pd.DataFrame(data).iloc[:-1, :6]          # کندل باز حذف می‌شه تا جهت هی عوض نشه
    df.columns = ["time", "open", "high", "low", "close", "volume"]
    df["time"] = pd.to_datetime(df["time"], unit="ms")
    return df.astype({c: float for c in df.columns[1:]}).reset_index(drop=True)


# ───────── پیام ─────────
def horizon(tf):
    minutes = int(tf[:-1]) * {"m": 1, "h": 60, "d": 1440, "w": 10080}[tf[-1]]
    return "اسکالپ" if minutes <= 5 else "درون‌روزی" if minutes <= 60 else "سوئینگ" if minutes < 1440 else "روزانه"


def cell(value, table):
    value = str(value)
    if value.startswith("Score "):
        value = "امتیاز " + value[6:].split("(")[0].strip()
    return table.get(value, value).replace("|", "/")


def message(name, symbol, tf, side, facts, number):
    title, tag, sentence = STYLES[name]
    coin = symbol.replace("USDT", "")
    if name == "ICT":
        sentence = "ردیاب نقدینگی: کف مهم جارو شد؛ واکنش قیمت زیر رصده" if side > 0 else "ردیاب نقدینگی: سقف مهم جارو شد؛ واکنش قیمت زیر رصده"
    opener = random.choice(OPENERS).format(c=coin, s=title, tf=tf)
    rows = [("🧭 جهت احتمالی", "صعودی ↗️" if side > 0 else "نزولی ↘️"),
            ("⏱ تایم‌فریم", f"{tf} · {horizon(tf.split('+')[-1].strip())}")]
    rows += [("▫️ " + cell(k, KEYS), cell(v, VALUES)) for k, v in facts[:4]]
    table = f"| {rows[0][0]} | {rows[0][1]} |\n|---|---|\n" + "".join(f"| {k} | {v} |\n" for k, v in rows[1:])
    links = f"[🚀 شروع از اینجا]({START_LINK})"
    if TERMS_LINK:
        links += f" · [📜 شرایط استفاده]({TERMS_LINK})"
    signature = f"{AI_LINE}\n\n" if AI_LINE else ""
    return (f"### 🎯 استراتژی {title} · {symbol}\n\n**{opener}**\n\n{table}\n> 🔎 {sentence}\n\n"
            f"{signature}{links}\n\n{tag} {tag}_{number}")


MAX_PER_MINUTE = 12             # سقف قطعی پیام در دقیقه (عکس و متن با هم یک پیام)
# اول اجرا پر فرض می‌شه، که پیام‌های اجرای قبلی هم توی همین دقیقه حساب بشن
MESSAGE_TIMES = deque([time.monotonic()] * MAX_PER_MINUTE, maxlen=MAX_PER_MINUTE)


def pretty(name, symbol, tf, side, facts):
    """متن گروه‌های دیگه (اکانت خودت): همون اطلاعات ربات، بدون جدول، لینک و شماره‌ی سیگنال"""
    title, tag, sentence = STYLES[name]
    coin = symbol.replace("USDT", "")
    if name == "ICT":
        sentence = "ردیاب نقدینگی: کف مهم جارو شد؛ واکنش قیمت زیر رصده" if side > 0 else "ردیاب نقدینگی: سقف مهم جارو شد؛ واکنش قیمت زیر رصده"
    esc = lambda value: html.escape(value, quote=False)
    lines = [f"🎯 <b>استراتژی {esc(title)} · {esc(symbol)}</b>",
             esc(random.choice(OPENERS).format(c=coin, s=title, tf=tf)),
             "━━━━━━━━━━━━",
             ("🟢" if side > 0 else "🔴") + " جهت احتمالی: <b>" + ("صعودی ↗️" if side > 0 else "نزولی ↘️") + "</b>",
             f"⏱ تایم‌فریم: <b>{tf} · {horizon(tf.split('+')[-1].strip())}</b>"]
    lines += [f"🔹 {esc(cell(k, KEYS))}: <b>{esc(cell(v, VALUES))}</b>" for k, v in facts[:4]]
    lines += ["━━━━━━━━━━━━", f"🔎 <i>{esc(sentence)}</i>", "", tag]
    return "\n".join(lines)


def wait_slot():
    if len(MESSAGE_TIMES) == MAX_PER_MINUTE:
        wait = MESSAGE_TIMES[0] + 61 - time.monotonic()
        if wait > 0:
            time.sleep(wait)


def telegram(method, files=None, **data):
    for _ in range(4):
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
        wait_slot()
        try:
            if files:
                r = requests.post(url, data=data, files=files, timeout=90).json()
            else:
                r = requests.post(url, json=data, timeout=60).json()
        except (requests.RequestException, ValueError) as e:
            report("error", f"اتصال تلگرام برقرار نشد ({method}): {type(e).__name__}")
            return None          # دوباره نمی‌فرستیم که تکراری نشه
        finally:
            MESSAGE_TIMES.append(time.monotonic())
        if r.get("ok"):
            return r["result"]
        if r.get("error_code") == 429:
            time.sleep(r.get("parameters", {}).get("retry_after", 30) + 1)
            continue
        report("error", f"تلگرام {method} رو رد کرد: {r.get('description')}")
        return None


def send(text, chart_path, name=None):
    # بدون name یعنی تاپیک «گفتگو» (General) که message_thread_id نمی‌خواد
    topic = {"message_thread_id": TOPIC_OF[name]} if name else {}
    if chart_path and os.path.exists(chart_path):
        # عکس و متن توی «یک» پیام: عکس بالا، جدول و توضیح زیرش
        with open(chart_path, "rb") as f:
            photo = f.read()
        rich = {"markdown": "![](tg://photo?id=chart)\n\n" + text,
                "media": [{"id": "chart", "media": {"type": "photo", "media": "attach://chart_file"}}]}
        ok = telegram("sendRichMessage", files={"chart_file": ("chart.png", photo, "image/png")},
                      chat_id=GROUP, rich_message=json.dumps(rich, ensure_ascii=False), **topic)
    else:
        ok = telegram("sendRichMessage", chat_id=GROUP, rich_message={"markdown": text}, **topic)
    time.sleep(DELAY)
    return ok           # خود پیام (برای ساختن لینک) یا None


def styled(markdown):
    """دیزاین مخصوص اکانت معمولی: تیتر بولد، جدول داخل کادر نقل‌قول، بدون لینک"""
    blocks, rows = [], []

    def bold(value):
        return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(value, quote=False))

    for line in markdown.split("\n") + [""]:
        if line.startswith("|"):
            cells = [c.strip().replace("**", "") for c in line.strip("|").split("|")]
            if not all(c and not c.strip(":-") for c in cells):       # خط جداکننده نه
                value = html.escape(" | ".join(cells[1:]), quote=False)
                rows.append(f"{html.escape(cells[0], quote=False)}: <b>{value}</b>")
            continue
        if rows:
            blocks.append("<blockquote>" + "\n".join(rows) + "</blockquote>")
            rows = []
        if not line or re.search(r"\]\(https?://", line):              # بدون لینک
            continue
        if line.startswith("### "):
            blocks.append(f"<b>{html.escape(line[4:], quote=False)}</b>")
        elif line.startswith(">"):
            blocks.append(f"<i>{bold(line[1:].strip())}</i>")
        else:
            blocks.append(bold(line))
    return "\n\n".join(blocks)


def win_message(trade):
    """کپشن کارت سود: کارت اول، یا کارت ادامه‌دار (ریپلای روی کارت قبلی)"""
    f = dict(tracker.fields_of(trade))
    title, tag = STYLES[trade["name"]][:2]
    side = "Long ↗️" if trade["side"] > 0 else "Short ↘️"
    rows = [("🧭 جهت", side), ("🧠 استراتژی", title), ("⏱ تایم‌فریم", trade["tf"]),
            ("📍 ورود", f["entry"]), ("🏁 بالاترین قیمت", f["last"])]
    if not trade.get("card_id"):        # کارت اول
        head = f"### 🎯 هدف لمس شد · {f['pair']}\n\n**💰 {f['profit']} سود** 🚀"
    else:
        old = f"+{(trade['sent_peak'] * 100 - tracker.FEE) * tracker.LEVERAGE:.2f}%"
        if trade["peak"] > trade["sent_peak"]:
            head = (f"### 🚀 سود بالاتر رفت · {f['pair']}\n\n"
                    f"**💰 سود جدید: {f['profit']}** 🔥")
            rows.insert(0, ("📊 سود قبلی", old))
        else:
            head = (f"### 💎 سقف سود · {f['pair']}\n\n"
                    f"**💰 {f['profit']} سود**")
    table = f"| {rows[0][0]} | {rows[0][1]} |\n|---|---|\n" + "".join(f"| {k} | {v} |\n" for k, v in rows[1:])
    return (f"{head}\n\n{table}\n"
            f"> 🕒 {f['date']} · {f['time']} تهران\n\n"
            f"[🚀 شروع از اینجا]({START_LINK})\n\n{tag} #سود")


def reply_card(trade, path):
    """عکس و متن توی یک پیام، ریپلای روی همون تحلیل"""
    if not trade.get("message_id"):
        return None
    topic = {"message_thread_id": TOPIC_OF[trade["name"]]} if TOPIC_OF.get(trade["name"]) else {}
    with open(path, "rb") as f:
        photo = f.read()
    rich = {"markdown": "![](tg://photo?id=card)\n\n" + win_message(trade),
            "media": [{"id": "card", "media": {"type": "photo", "media": "attach://card_file"}}]}
    ok = telegram("sendRichMessage", files={"card_file": ("card.png", photo, "image/png")}, chat_id=GROUP,
                  rich_message=json.dumps(rich, ensure_ascii=False),
                  reply_parameters=json.dumps({"message_id": trade.get("card_id") or trade["message_id"]}), **topic)
    if ok:      # مثل گروه: ریپلای روی کارت سود قبلی، و کارت اول روی خود تحلیل
        first, card = trade.get("my_id"), trade.get("my_card_id")
        replies = {**(first if isinstance(first, dict) else {}), **(card if isinstance(card, dict) else {})}
        copies.add_card(trade["message_id"], styled(win_message(trade)), path, replies)
    time.sleep(DELAY)
    return ok


def message_link(msg):
    chat = msg.get("chat", {})
    base = chat.get("username") or "c/" + str(GROUP)[4:]      # گروه خصوصی: لینک فقط برای اعضا باز می‌شه
    thread = f"/{msg['message_thread_id']}" if msg.get("message_thread_id") else ""
    return f"https://t.me/{base}{thread}/{msg['message_id']}"


# ───────── خلاصه‌ی روزانه ─────────
UP, DOWN, PURPLE, MUTE, CARD, EDGE = "#4DA3FF", "#F5B942", "#A78BFA", "#8B93A7", "#0F1526", "#222B45"
ENGLISH = {"ICT": "ICT", "smc": "SMC", "classic": "Price Action", "pivot_points": "Pivot", "supply_demand": "Supply/Demand",
           "moving_average": "MA", "rsi": "RSI", "macd": "MACD", "mean_reversion": "Mean Reversion", "sp2l": "Poursamadi",
           "dtm_miracle": "DTM Score", "dtm_trt": "DTM TRT", "dtm_oc": "DTM OC", "dtm_ma": "DTM Cross",
           "dtm_cloud": "DTM Cloud", "rtm": "RTM", "classic_patterns": "Patterns"}


def today():
    return (datetime.now(timezone.utc) + timedelta(hours=3, minutes=30)).strftime("%Y-%m-%d")


def record(state, name, symbol, side, tf=""):
    state.setdefault("log", []).append([today(), name, symbol, side, tf])


def stats(items):
    """استراتژی‌ها، ارزها و تایم‌فریم‌ها به ترتیبِ تعداد؛ هر کدوم [صعودی، نزولی] و تعداد کل صعودی."""
    styles, coins, frames, up = {}, {}, {}, 0
    for item in items:
        name, symbol, side = item[1:4]
        tf = item[4] if len(item) > 4 else ""      # لاگ‌های قدیمی تایم‌فریم ندارن
        for table, key in ((styles, name), (coins, symbol.replace("USDT", "")), (frames, tf)):
            if key:
                table.setdefault(key, [0, 0])[0 if side > 0 else 1] += 1
        up += side > 0
    rank = lambda table: sorted(table.items(), key=lambda kv: -sum(kv[1]))
    return rank(styles), rank(coins), rank(frames), up


def mood(up, total):
    share = up / total
    if share >= 0.55:
        return "بیشتر صعودی", "MOSTLY UP"
    if share <= 0.45:
        return "بیشتر نزولی", "MOSTLY DOWN"
    return "متعادل", "BALANCED"


def english(name):
    return ENGLISH.get(name, name.replace("_", " ").title())


def summary_card(day, items, path):
    fonts = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
    image = Image.new("RGB", (1080, 1350), "#070A13")
    draw = ImageDraw.Draw(image)

    def text(x, y, value, size, fill="#F4F6FB", anchor="la"):
        font = ImageFont.truetype(os.path.join(fonts, "DejaVuSans-Bold.ttf"), size)
        draw.text((x, y), str(value), font=font, fill=fill, anchor=anchor)

    def box(x0, y0, x1, y1):
        draw.rounded_rectangle([x0, y0, x1, y1], 28, fill=CARD, outline=EDGE, width=2)

    def split(x0, y0, x1, y1, a, b):
        """نوار دو رنگِ صعودی/نزولی."""
        radius = (y1 - y0) // 2
        bar = Image.new("RGB", (max(x1 - x0, radius * 2), y1 - y0), DOWN if b else UP)
        if a:
            ImageDraw.Draw(bar).rectangle([0, 0, bar.width * a // (a + b), bar.height], fill=UP)
        mask = Image.new("L", bar.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, bar.width - 1, bar.height - 1], radius, fill=255)
        image.paste(bar, (x0, y0), mask)

    styles, coins, frames, up = stats(items)
    total, down = len(items), len(items) - up
    draw.rectangle([0, 0, 1080, 10], fill=PURPLE)
    text(48, 52, "DAILY RADAR", 66)
    text(48, 136, day, 30, MUTE)
    text(1032, 70, "QuantexAI", 38, PURPLE, "ra")

    box(48, 196, 1032, 520)
    ring = [92, 228, 352, 488]
    draw.pieslice(ring, 0, 360, fill=DOWN)
    if up:
        draw.pieslice(ring, -90, -90 + 360 * up / total, fill=UP)
    draw.ellipse([124, 260, 320, 456], fill=CARD)
    text(222, 342, total, 58 if total < 1000 else 48, anchor="mm")
    text(222, 396, "POSTS", 22, MUTE, "mm")
    text(400, 240, mood(up, total)[1], 46)
    for i, (label, value, color) in enumerate((("BULLISH", up, UP), ("BEARISH", down, DOWN))):
        y = 326 + i * 62
        draw.rounded_rectangle([400, y + 6, 424, y + 30], 7, fill=color)
        text(442, y, label, 30, MUTE)
        text(996, y, f"{value}  ·  {round(100 * value / total)}%", 32, color, "ra")
    text(400, 456, f"{len(styles)} strategies  ·  {len(coins)} coins", 27, MUTE)

    box(48, 544, 1032, 994)
    text(84, 572, "TOP STRATEGIES", 27, MUTE)
    biggest = sum(styles[0][1])
    for i, (name, (a, b)) in enumerate(styles[:5]):
        y = 636 + i * 70
        text(84, y, i + 1, 32, PURPLE)
        text(134, y + 3, english(name), 28)
        draw.rounded_rectangle([450, y + 5, 880, y + 33], 14, fill="#182038")
        split(450, y + 5, 450 + max(28, 430 * (a + b) // biggest), y + 33, a, b)
        text(996, y, a + b, 32, anchor="ra")

    text(48, 1022, "MOST WATCHED", 27, MUTE)
    for i, (coin, (a, b)) in enumerate(coins[:4]):
        x = 48 + i * 252
        box(x, 1066, x + 228, 1230)
        text(x + 114, 1110, coin[:7], 42, anchor="mm")
        text(x + 114, 1160, f"{a + b} posts", 25, MUTE, "mm")
        split(x + 30, 1192, x + 198, 1208, a, b)

    text(48, 1274, CHANNEL, 32, PURPLE)
    text(1032, 1278, "For education only", 25, MUTE, "ra")
    image.save(path)


def summary_text(items):
    styles, coins, frames, up = stats(items)
    total = len(items)
    blue = round(10 * up / total)

    def table(title, rows):
        head = f"| {title} | ↗️ | ↘️ | جمع |\n|---|:---:|:---:|:---:|\n"
        return head + "".join(f"| {label} | {a} | {b} | **{a + b}** |\n" for label, (a, b) in rows)

    def fold(title, body):
        return f"<details><summary>{title}</summary>\n\n{body}\n</details>\n\n"

    named = [(STYLES[n][0], v) for n, v in styles]
    medals = ["🥇 ", "🥈 ", "🥉 "]
    best = [(medals[i] + label, v) for i, (label, v) in enumerate(named[:3])]
    out = (f"### 🗞 گزارش دیروز QUANTEX\n\n"
           f"**{total} نگاه تازه · {len(styles)} استراتژی · {len(coins)} ارز**\n\n"
           f"> 🧭 **حال‌وهوای بازار: {mood(up, total)[0]}**\n>\n"
           f"> {'🟦' * blue}{'🟨' * (10 - blue)}\n>\n"
           f"> ↗️ {up} صعودی · ↘️ {total - up} نزولی\n\n"
           f"**🏆 سه استراتژی پرکار**\n\n{table('استراتژی', best)}\n"
           f"**🪙 زیر ذره‌بین**\n\n{table('ارز', coins[:5])}\n")
    out += fold("📚 همه‌ی استراتژی‌ها", table("استراتژی", named))
    out += fold("🪙 همه‌ی ارزها", table("ارز", coins))
    if frames:
        out += fold("⏱ به تفکیک تایم‌فریم", table("تایم‌فریم", frames))
    return out + f"[🚀 شروع از اینجا]({START_LINK})\n\n#خلاصه_روزانه"


def daily_summary(state):
    """اولین دور بعد از نیمه‌شبِ تهران، گزارش روزِ قبل رو می‌فرسته."""
    for day in sorted({item[0] for item in state.get("log", []) if item[0] < today()}):
        items = [item for item in state["log"] if item[0] == day]
        path = os.path.join("out", "daily.png")
        summary_card(day, items, path)
        if not send(summary_text(items), path):
            return
        state["log"] = [item for item in state["log"] if item[0] != day]
        save_state(state)
        print("✅ خلاصه‌ی", day)


# ───────── حلقه‌ی اصلی ─────────
def load_state():
    try:
        with open("auto_state.json", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {"candle": {}, "dir": {}}


def save_state(state):
    with open("auto_state.tmp", "w", encoding="utf-8") as f:
        json.dump(state, f, default=lambda o: o.item())  # اعداد numpy (مثل int64) به عدد معمولی تبدیل می‌شن
    os.replace("auto_state.tmp", "auto_state.json")


def is_new(state, key, value):
    """اولین بار فقط ثبت می‌شه؛ بعدش فقط جهت تازه."""
    old = state["dir"].get(key)
    if old is None or not value or old == value:
        state["dir"][key] = value
        return False
    return True


QUEUE = {}          # سیگنال‌های منتظر ارسال
LAST_SENT = {}      # زمان آخرین ارسال هر تایم‌فریم
SENT = [0]


def flush(state):
    if copies.pump(report):
        save_state(state)
    """حداکثر یک تحلیل می‌فرسته، اگه فاصله‌ها رعایت شده باشه."""
    now = time.time()
    if now - LAST_SENT.get("any", 0) < MIN_GAP:
        return
    for tf in TIMEFRAMES:
        if now - LAST_SENT.get(tf, 0) < TF_GAP[tf]:
            continue
        key = next((k for k, item in QUEUE.items() if item["tf"] == tf), None)
        if key is None:
            continue
        item = QUEUE.pop(key)
        name, symbol, side = item["name"], item["symbol"], item["side"]
        try:
            path = item["draw"]() if SEND_CHART else None
            counts = state.setdefault("count", {})      # شماره‌ی سیگنال هر سبک، از اول تا حالا
            number = counts.get(name, 0) + 1
            text = message(name, symbol, item["label"], side, item["facts"], number)
            msg = send(text, path, name)
            if msg:
                counts[name] = number      # فقط ارسالِ موفق شمرده می‌شه
                state["dir"][key] = item["value"]
                record(state, name, symbol, side, tf)
                copies.add_analysis(msg["message_id"], pretty(name, symbol, item["label"], side, item["facts"]), path, tf,
                                    reply=reply_text(name, symbol, item["label"]),
                                    cmd=reply_command(name, symbol, item["label"], side))
                try:
                    tracker.add(state, binance, name, symbol, tf, side,
                                message_id=msg["message_id"], link=message_link(msg))
                except Exception as error:
                    report("warning", f"ثبت معامله‌ی {symbol} ارور داد: {type(error).__name__}: {error}")
                save_state(state)
                SENT[0] += 1
                print("✅", symbol, tf, name, flush=True)
        except Exception as error:
            report("warning", f"ارسال {name} روی {symbol} {tf} ارور داد: {type(error).__name__}: {error}")
        LAST_SENT[tf] = LAST_SENT["any"] = time.time()
        return


def scan(state, symbols):
    sent = Counter()      # شمارنده‌ی جدا برای هر سبک
    for tf in TIMEFRAMES:
        for symbol in symbols:
            try:
                df = klines(symbol, tf)
            except Exception as error:
                report("error", f"دیتای بایننس نیومد: {symbol} {tf} ({type(error).__name__}: {error})")
                continue
            mark, last = f"{symbol}|{tf}", str(df.time.iat[-1])
            if len(df) < 300 or state["candle"].get(mark) == last:
                continue
            data = add_indicators(df)
            for name, fn in functions().items():
                key = f"{mark}|{name}"
                try:
                    side, facts, _ = run_style(name, fn, data, symbol, tf)
                    if key not in state["dir"] and side:     # همین الان سیگنال فعاله
                        state["dir"][key] = 0          # یعنی هنوز ارسال نشده
                    if not is_new(state, key, side):
                        QUEUE.pop(key, None)      # سیگنال دیگه معتبر نیست
                        continue
                    if key not in QUEUE:
                        if sent[name] >= MAX_PER_ROUND:
                            continue
                        sent[name] += 1
                    draw = lambda n=name, f=fn, d=data, c=symbol, t=tf: run_style(n, f, d, c, t, render=True)[2]
                    QUEUE[key] = dict(tf=tf, label=tf, name=name, symbol=symbol, side=side,
                                      value=side, facts=facts, draw=draw)
                except Exception as error:     # خطای یک سبک، بقیه رو متوقف نکنه
                    report("warning", f"خطای سبک {name} روی {symbol} {tf}: {type(error).__name__}: {error}")
            state["candle"][mark] = last
            save_state(state)
            print(f"📥 {symbol} {tf} بررسی شد (در صف: {len(QUEUE)})", flush=True)
            flush(state)
    if ICT:
        sent["ICT"] = scan_ict(state, symbols, 0)
    return sum(sent.values())


def scan_ict(state, symbols, sent):
    for low, high, rule, ratio in ICT_PAIRS:
        for symbol in symbols:
            try:
                df = klines(symbol, low)
                mark, last = f"{symbol}|{low}|ICT", str(df.time.iat[-1])
                if len(df) < 300 or state["candle"].get(mark) == last:
                    continue
                side, setup, sign, source = 0, None, 1, df
                for sgn, src in ((1, df), (-1, lq.mirror(df))):
                    found = lq.find_setup(src, rule=rule, ratio=ratio)
                    if found and found["status"].endswith("Open"):
                        side, setup, sign, source = -sgn, found, sgn, src
                        break
                state["candle"][mark] = last
                value = f"{side}|{df.time.iat[setup['p15']]}" if setup else ""
                if mark not in state["dir"] and setup:
                    state["dir"][mark] = ""
                if not is_new(state, mark, value):
                    QUEUE.pop(mark, None)
                    continue
                if mark not in QUEUE:
                    if sent >= MAX_PER_ROUND:
                        continue
                    sent += 1

                def draw(src=source, found=setup, sgn=sign, c=symbol, t=low, price=df.close.iat[-1]):
                    use_renderer(True)
                    path = os.path.join("out", "chart_ict.png")
                    fmt = "%.5f" if price < 10 else "%.4f" if price < 100 else "%.2f"
                    lq.chart_ltf(src, found, sgn, c, False, fmt, path, tf=t)
                    plt.close("all")
                    return path

                facts = [("Liquidity", "جارو شد"), ("Structure", f"برگشت در {low}")]
                QUEUE[mark] = dict(tf=low, label=f"{high} + {low}", name="ICT", symbol=symbol, side=side,
                                   value=value, facts=facts, draw=draw)
                flush(state)
            except Exception as error:
                report("warning", f"خطای ICT (دیتا یا محاسبه) روی {symbol} {low}: {type(error).__name__}: {error}")
        save_state(state)
    return sent


KEYS["Liquidity"] = "نقدینگی"
KEYS.update({"Flat side": "ضلع صاف", "Reading": "برداشت", "EMA 21 slope": "شیب EMA 21", "Original (pin bar)": "اورجینال (پین‌بار)",
             "Catalyst (marubozu)": "کاتالیزور (ماروبوزو)", "Role": "نقش", "Trend (price vs cloud)": "روند نسبت به ابر",
             "Fib 0.618  |  Pin bar": "فیبو ۰٫۶۱۸ و پین‌بار", "RSI div  |  MACD bars  |  MACD line": "واگرایی و MACD"})


def read_token():
    if BOT_TOKEN:
        return BOT_TOKEN
    if os.path.exists("token.txt"):
        with open("token.txt") as f:
            return f.read().strip()
    token = input("توکن ربات: ").strip()
    with open("token.txt", "w") as f:
        f.write(token)
    return token


def main():
    global BOT_TOKEN
    BOT_TOKEN = read_token()
    once = "--once" in sys.argv
    # مدت اجرا به دقیقه؛ بدون --minutes یعنی دائمی
    minutes = float(sys.argv[sys.argv.index("--minutes") + 1]) if "--minutes" in sys.argv else None
    deadline = time.time() + minutes * 60 if minutes else float("inf")
    state = load_state()
    copies.bind(state)
    state["candle"] = {}      # صف بعد از ری‌استارت خالیه، پس همه دوباره بررسی می‌شن
    if not state["dir"]:
        print("دور اول: سیگنال‌هایی که همین الان فعالن ارسال می‌شن.")
    started_at = (datetime.now(timezone.utc) + timedelta(hours=3, minutes=30)).strftime("%Y-%m-%d %H:%M")
    hello = f"🤖 ربات در حال اجراست\n🕒 {started_at} (تهران)"
    if os.getenv("WORKFLOW_NAME"):
        hello += f"\n⚙️ {os.getenv('WORKFLOW_NAME')}"
    if telegram("sendMessage", chat_id=GROUP, text=hello):
        print("✅ پیام شروع فرستاده شد", flush=True)
    symbols, refreshed = [], 0
    while True:
        try:
            if time.time() - refreshed > 3600:
                symbols, refreshed = top_symbols(), time.time()
                print("ارزها:", " ".join(s.replace("USDT", "") for s in symbols))
            daily_summary(state)
            started = time.time()
            tracker.update(state, binance, report, reply_card)
            save_state(state)
            scan(state, symbols)
            print(time.strftime("%H:%M"), f"بررسی تموم شد ({int(time.time() - started)} ثانیه)، ارسال تا الان: {SENT[0]}، در صف: {len(QUEUE)}")
        except requests.RequestException as error:
            report("error", f"اتصال بایننس ارور داد: {type(error).__name__}: {error}")
            if once:
                sys.exit(1)
        if once or time.time() + 60 >= deadline:
            while once and QUEUE:
                flush(state)
                time.sleep(1)
            break
        for _ in range(60):
            flush(state)
            time.sleep(1)
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"### گزارش اجرا\n- سیگنال ارسال‌شده: {SENT[0]}\n- خطا و هشدار: {len(ERRORS)}\n")
            f.writelines(f"  - {e}\n" for e in ERRORS[-20:])


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        report("error", f"ربات متوقف شد: {type(error).__name__}: {error}")
        raise
