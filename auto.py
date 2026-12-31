# -*- coding: utf-8 -*-
"""ارسال خودکار استراتژی‌ها به کانال — داده‌ی زنده‌ی بایننس (رایگان و بدون کلید)

اجرا:  python auto.py (حلقه‌ی دائمی)  یا  python auto.py --once (یه دور، برای GitHub Actions)
نصب:   pandas numpy matplotlib requests pillow
ربات باید ادمین کانال باشه. برای بایننس و تلگرام ممکنه VPN لازم باشه.

هر سبک فقط وقتی فرستاده می‌شه که «جهت تازه» پیدا کنه. دور اول فقط وضعیت فعلی ثبت می‌شه.
"""
import json
from collections import Counter, deque
import numpy as np
import os
import random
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
import triangle as tri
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
TIMEFRAMES = ["1d", "4h", "1h", "30m", "15m", "5m"]   # از بزرگ به کوچیک، که سقف پیام اول به تایم‌فریم‌های مهم‌تر برسه
TOP = 20                        # تعداد ارزهای پرحجم
MAX_PER_ROUND = 5               # سقف پیام هر سبک در هر دور
SEND_CHART = True               # عکس چارت + متن
ICT = True
# ICT دو تایم‌فریم لازم داره: (ورود، ساختار، قانون resample، چند کندل ورود = یک کندل ساختار)
ICT_PAIRS = [("1d", "1w", "W-MON", 7), ("4h", "1w", "W-MON", 42), ("1h", "1d", "1D", 24),
             ("30m", "4h", "4h", 8), ("15m", "4h", "4h", 16), ("5m", "1h", "1h", 12)]
DELAY = 4
# حداقل فاصله‌ی دو تحلیلِ هم‌تایم‌فریم (ثانیه)، مشترک بین همه‌ی سبک‌ها
TF_GAP = {"5m": 30, "15m": 45, "30m": 60, "1h": 90, "4h": 120, "1d": 180}
MIN_GAP = 8                     # حداقل فاصله‌ی هر دو تحلیل (هر تحلیل ۱ پیامه؛ سقف تلگرام ۲۰ پیام در دقیقه)
HISTORY_DAYS = 10               # حداقل این‌قدر تاریخچه برای تحلیلِ «الان» گرفته می‌شه

HOSTS = ["https://api.binance.com", "https://data-api.binance.vision"]
STABLE = {"USDC", "FDUSD", "TUSD", "DAI", "USDP", "BUSD", "USD1", "USDE", "EUR", "PAXG", "XUSD", "RLUSD", "BFUSD"}

STYLES = {  # کلید: (اسم، هشتگ، جمله)
    "ICT": ("ICT", "#ICT", ""),
    "smc": ("SMC", "#SMC", "شکست ساختار و اردر بلاک مسیر رو نشون می‌دن"),
    "classic": ("پرایس اکشن", "#پرایس_اکشن", "سطح‌ها، خط روند و جهت میانگین‌ها"),
    "harmonic": ("هارمونیک", "#هارمونیک", "الگو در نقطه‌ی D کامل شده"),
    "triangle": ("مثلث", "#مثلث", "وضعیت ضلع صاف و شکست اون"),
    "fibonacci": ("فیبوناچی", "#فیبوناچی", "اصلاح و ناحیه‌ی طلایی"),
    "pivot_points": ("پیوت", "#پیوت", "جای قیمت نسبت به پیوت دوره‌ی قبل"),
    "supply_demand": ("عرضه و تقاضا", "#عرضه_و_تقاضا", "نزدیک‌ترین ناحیه‌ای که هنوز نشکسته"),
    "ichimoku": ("ایچیموکو", "#ایچیموکو", "قیمت نسبت به ابر، تنکان و کیجون"),
    "moving_average": ("میانگین متحرک", "#میانگین_متحرک", "چیدمان EMAها و جای قیمت نسبت به EMA 200"),
    "rsi": ("RSI", "#RSI", "قدرت حرکت و واگرایی"),
    "macd": ("MACD", "#MACD", "هیستوگرام و خط صفر"),
    "bollinger": ("بولینگر", "#بولینگر", "جای قیمت داخل باندها"),
    "trend": ("روندی", "#روندی", "شیب و کیفیت کانال"),
    "breakout": ("شکست", "#شکست", "خروج از رنج همراه حجم"),
    "mean_reversion": ("بازگشت به میانگین", "#بازگشت_به_میانگین", "قیمت زیاد از میانگین دور شده"),
    "sp2l": ("پورصمدی", "#پورصمدی", "اسپایک، P-Gap و پولبک به لول"),
    "dtm_miracle": ("DTM امتیازی", "#DTM_امتیازی", "امتیاز برگشت از ۵"),
    "dtm_trt": ("DTM TRT", "#DTM_TRT", "شکست سطح و ریتست"),
    "dtm_oc": ("DTM OC", "#DTM_OC", "پین‌بار و بعدش کاتالیزور"),
    "dtm_ma": ("DTM کراس", "#DTM_کراس", "اولین کراس بعد از چیدمان میانگین‌ها"),
    "dtm_cloud": ("DTM ابر", "#DTM_ابر", "خروج از ابر و اولین تست"),
    "wyckoff": ("وایکوف", "#وایکوف", "رنج، فاز و رویداد کلیدی"),
    "elliott": ("الیوت", "#الیوت", "جای فعلی در موج‌شماری"),
    "rtm": ("RTM", "#RTM", "ناحیه‌ی دست‌نخورده و سطح QM"),
    "classic_patterns": ("الگوهای کلاسیک", "#الگوهای_کلاسیک", "تأیید الگو با بسته شدن کندل"),
}
OPENERS = ["👀 یه نگاه به {c} بندازیم", "📡 چارت تازه‌ی {c} رسید", "🧭 {c} الان کجا ایستاده؟",
           "🔍 {s} روی {c} چی می‌بینه؟", "⏱ عکس لحظه‌ای از {c}", "🗺 نقشه‌ی {c} در {tf}",
           "⚡ یه زاویه‌ی تازه از {c}", "📌 {c} رو زیر نظر داریم"]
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
          "Inside range": "داخل رنج", "Up leg": "موج صعودی", "Down leg": "موج نزولی"}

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
studio.CHANNEL = lq.CHANNEL = CHANNEL


def functions():
    return {"smc": cs.smc, "classic": cs.classic, "harmonic": cs.harmonic, "triangle": tri.triangle,
            **more_styles.STYLES, **dtm_styles.STYLES, **last_styles.STYLES}


def use_renderer(render):
    RENDER[0] = render
    Figure.savefig = studio.savefig if render else (lambda *a, **k: None)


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


def message(name, symbol, tf, side, facts):
    title, tag, sentence = STYLES[name]
    coin = symbol.replace("USDT", "")
    if name == "ICT":
        sentence = "کف مهم جارو شد؛ حالا واکنش قیمت مهمه" if side > 0 else "سقف مهم جارو شد؛ حالا واکنش قیمت مهمه"
    opener = random.choice(OPENERS).format(c=coin, s=title, tf=tf)
    rows = [("🧭 جهت احتمالی", "صعودی ↗️" if side > 0 else "نزولی ↘️"),
            ("⏱ تایم‌فریم", f"{tf} · {horizon(tf.split('+')[-1].strip())}")]
    rows += [("▫️ " + cell(k, KEYS), cell(v, VALUES)) for k, v in facts[:4]]
    table = f"| {rows[0][0]} | {rows[0][1]} |\n|---|---|\n" + "".join(f"| {k} | {v} |\n" for k, v in rows[1:])
    links = f"[🚀 شروع از اینجا]({START_LINK})"
    if TERMS_LINK:
        links += f" · [📜 شرایط استفاده]({TERMS_LINK})"
    return f"### 🎯 استراتژی {title} · {symbol}\n\n**{opener}**\n\n{table}\n> 🔎 {sentence}\n\n{links}\n\n{tag}"


MAX_PER_MINUTE = 12             # سقف قطعی پیام در دقیقه (عکس و متن با هم یک پیام)
# اول اجرا پر فرض می‌شه، که پیام‌های اجرای قبلی هم توی همین دقیقه حساب بشن
MESSAGE_TIMES = deque([time.monotonic()] * MAX_PER_MINUTE, maxlen=MAX_PER_MINUTE)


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
    return ok is not None


# ───────── خلاصه‌ی روزانه ─────────
UP, DOWN, PURPLE, MUTE, CARD, EDGE = "#4DA3FF", "#F5B942", "#A78BFA", "#8B93A7", "#0F1526", "#222B45"
ENGLISH = {"ICT": "ICT", "smc": "SMC", "classic": "Price Action", "pivot_points": "Pivot", "supply_demand": "Supply/Demand",
           "moving_average": "MA", "rsi": "RSI", "macd": "MACD", "mean_reversion": "Mean Reversion", "sp2l": "Poursamadi",
           "dtm_miracle": "DTM Score", "dtm_trt": "DTM TRT", "dtm_oc": "DTM OC", "dtm_ma": "DTM Cross",
           "dtm_cloud": "DTM Cloud", "rtm": "RTM", "classic_patterns": "Patterns"}


def today():
    return (datetime.now(timezone.utc) + timedelta(hours=3, minutes=30)).strftime("%Y-%m-%d")


def record(state, name, symbol, side):
    state.setdefault("log", []).append([today(), name, symbol, side])


def stats(items):
    """(استراتژی‌ها به ترتیب تعداد، ارزها به ترتیب تعداد، تعداد صعودی)"""
    styles, coins, up = {}, {}, 0
    for _, name, symbol, side in items:
        row = styles.setdefault(name, [0, 0])
        row[0 if side > 0 else 1] += 1
        coins.setdefault(symbol.replace("USDT", ""), []).append((name, side))
        up += side > 0
    return (sorted(styles.items(), key=lambda kv: -sum(kv[1])),
            sorted(coins.items(), key=lambda kv: -len(kv[1])), up)


def mood(up, total):
    down = total - up
    return ("بیشتر صعودی", "MOSTLY UP") if up > down else ("بیشتر نزولی", "MOSTLY DOWN") if down > up else ("متعادل", "BALANCED")


def summary_card(day, items, path):
    fonts = os.path.join(matplotlib.get_data_path(), "fonts", "ttf")
    image = Image.new("RGB", (1080, 1350), "#070A13")
    draw = ImageDraw.Draw(image)

    def text(x, y, value, size, fill="#F4F6FB", anchor="la"):
        font = ImageFont.truetype(os.path.join(fonts, "DejaVuSans-Bold.ttf"), size)
        draw.text((x, y), value, font=font, fill=fill, anchor=anchor)

    def box(x0, y0, x1, y1, fill=CARD):
        draw.rounded_rectangle([x0, y0, x1, y1], 26, fill=fill, outline=EDGE, width=2)

    styles, coins, up = stats(items)
    total = len(items)
    draw.rectangle([0, 0, 1080, 10], fill=PURPLE)
    text(48, 56, "DAILY RADAR", 68)
    text(48, 142, f"QuantexAI · {day}", 30, MUTE)
    text(1032, 40, str(total), 120, PURPLE, "ra")
    text(1032, 170, "POSTS", 26, MUTE, "ra")
    box(48, 230, 1032, 450)
    text(84, 262, "MARKET MOOD", 28, MUTE)
    text(996, 256, mood(up, total)[1], 36, UP if up * 2 >= total else DOWN, "ra")
    blue = round(12 * up / total)
    for i in range(12):
        draw.rounded_rectangle([84 + i * 76, 322, 148 + i * 76, 372], 12, fill=UP if i < blue else DOWN)
    text(84, 395, f"{up} bullish", 30, UP)
    text(996, 395, f"{total - up} bearish", 30, DOWN, "ra")
    box(48, 478, 1032, 960)
    text(84, 510, "TOP STRATEGIES", 28, MUTE)
    biggest = max(sum(v) for _, v in styles)
    for i, (name, (a, b)) in enumerate(styles[:4]):
        y = 575 + i * 94
        text(84, y + 6, str(i + 1), 34, PURPLE)
        text(140, y + 8, ENGLISH.get(name, name.replace("_", " ").title()), 30)
        draw.rounded_rectangle([420, y + 8, 920, y + 46], 19, fill="#182038")
        mid = 420 + 500 * a // biggest
        end = 420 + 500 * (a + b) // biggest
        if a:
            draw.rounded_rectangle([420, y + 8, mid, y + 46], 19, fill=UP)
        if b:
            start = mid + 6 if a else mid
            draw.rounded_rectangle([start, y + 8, max(end, start + 20), y + 46], 9, fill=DOWN)
        text(996, y + 6, str(a + b), 36, anchor="ra")
    text(48, 995, "MOST WATCHED", 28, MUTE)
    for i, (coin, seen) in enumerate(coins[:3]):
        x = 48 + i * 336
        box(x, 1040, x + 312, 1220)
        text(x + 156, 1100, coin[:7], 54, anchor="mm")
        text(x + 156, 1175, f"{len(seen)} posts", 30, PURPLE if i == 0 else MUTE, "mm")
    text(48, 1275, CHANNEL, 32, PURPLE)
    text(1032, 1275, "For education only", 26, MUTE, "ra")
    image.save(path)


def summary_text(items):
    styles, coins, up = stats(items)
    total = len(items)
    blue = round(12 * up / total)
    medals = ["🥇", "🥈", "🥉"]
    rows = "".join(f"| {medals[i] if i < 3 else i + 1} | {STYLES[name][0]} | {sum(v)} |\n"
                   for i, (name, v) in enumerate(styles))
    watched = " · ".join(f"`{coin}` {len(seen)} بار" for coin, seen in coins[:3])
    detail = "".join(f"- **{coin}:** " + " · ".join(f"{STYLES[n][0]} {'↗️' if s > 0 else '↘️'}" for n, s in dict.fromkeys(seen)) + "\n"
                     for coin, seen in coins)
    return (f"### 🗞 گزارش دیروز QUANTEX\n\n**{total} نگاه تازه به بازار، از {len(styles)} استراتژی**\n\n"
            f"> 🧭 **حال‌وهوای روز: {mood(up, total)[0]}**\n>\n> ↗️ {'▰' * blue}{'▱' * (12 - blue)} ↘️\n>\n"
            f"> {up} صعودی · {total - up} نزولی\n\n**🏆 پرکارترین استراتژی‌ها**\n\n"
            f"| رتبه | استراتژی | پست |\n|:---:|---|:---:|\n{rows}\n**🪙 ارزهای زیر ذره‌بین**\n\n{watched}\n\n"
            f"<details><summary>🔎 ریز استراتژی‌ها روی هر ارز</summary>\n\n{detail}\n</details>\n\n"
            f"[🚀 شروع از اینجا]({START_LINK})\n\n#خلاصه_روزانه")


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
            if send(message(name, symbol, item["label"], side, item["facts"]), path, name):
                state["dir"][key] = item["value"]
                record(state, name, symbol, side)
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
