# -*- coding: utf-8 -*-
"""پیگیری معامله‌ها: فقط اونهایی نگه داشته می‌شن که کمتر از ۲ روز به سود حداقل ۱٪ برسن و قبلش حد ضرر ۰٫۵٪ نخورن؛ بالاترین سود ثبت می‌شه"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from datetime import datetime, timedelta, timezone

from watermark import watermark

TARGET, STOP = 0.01, 0.005
LIMIT_MS = 2 * 24 * 60 * 60 * 1000       # مهلت رسیدن به ۱٪ و فاصله‌ی کارت‌ها
MAX_MS = 20 * 24 * 60 * 60 * 1000        # سقف کل پیگیری
MINUTE = 60_000
LEVERAGE = 100                  # فقط برای محاسبه‌ی درصد سود توی فایل
FEE = 0.1                       # کارمزد (درصد از حجم)؛ یک بار و ضربدر اهرم
FILE = "winners.txt"

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "input.png"     # عکس خام کارت
TEHRAN = timezone(timedelta(hours=3, minutes=30))


def price(value):
    if value >= 10:
        return f"{value:,.{1 if value >= 1000 else 2}f}"
    return f"{value:.{4 if value >= 1 else 8}f}"


def fields_of(trade):
    entry, side = trade["entry"], trade["side"]
    peak = trade.get("peak", TARGET)            # معامله‌های قدیمی peak ندارن
    last = entry * (1 + side * peak)            # قیمت بالاترین سود
    hit = datetime.fromtimestamp(trade["closed"] / 1000, TEHRAN)
    fields = [("time", f"{hit:%H:%M:%S}"), ("date", f"{hit:%Y-%m-%d}"), ("pair", trade["symbol"]),
              ("side", "Long" if side > 0 else "Short"), ("lev", f"{LEVERAGE}X"),
              ("profit", f"+{(peak * 100 - FEE) * LEVERAGE:.2f}%"), ("entry", price(entry)), ("last", price(last))]
    if trade.get("link"):                       # لینک پیام تحلیل
        fields.append(("link", trade["link"]))
    return fields


def block(trade):
    return " \\\n".join(f'  --{k} "{v}"' for k, v in fields_of(trade)) + "\n"


def make_card(trade, out):
    """card.py رو با همون فیلدهای winners.txt اجرا می‌کنه"""
    args = [x for k, v in fields_of(trade) if k != "link" for x in (f"--{k}", str(v))]
    subprocess.run([sys.executable, str(HERE / "card.py"), str(TEMPLATE), str(out), *args], check=True, timeout=60)
    watermark(out)


def save_file(state):
    with open(FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(block(t) for t in state.get("winners", [])))


def add(state, binance, name, symbol, tf, side, **extra):
    """موقع ارسال سیگنال؛ قیمت ورود = قیمت همین لحظه"""
    entry = float(binance("/api/v3/ticker/price", symbol=symbol)["price"])
    now = int(time.time() * 1000)
    state.setdefault("trades", []).append(dict(
        name=name, symbol=symbol, tf=tf, side=1 if side > 0 else -1, entry=entry, opened=now,
        next=(now // MINUTE + 1) * MINUTE, **extra))


def judge(trade, candles, now=None):
    """'win' / 'drop' / None (هنوز باز). بعد از ۱٪ هم بیشترین سود دنبال می‌شه تا حد ضرر یا پایان ۲۰ روز (بدون ۱٪ توی ۲ روز اول: حذف).
    فقط کندل‌های بسته بررسی می‌شن؛ سود کندلی که حد ضرر رو لمس کرده حساب نمی‌شه."""
    entry, side, end = trade["entry"], trade["side"], trade["opened"] + MAX_MS
    now = time.time() * 1000 if now is None else now
    done = lambda: "win" if "closed" in trade else "drop"
    for c in candles:
        opened, high, low = int(c[0]), float(c[2]), float(c[3])
        if opened >= end or (opened >= trade["opened"] + LIMIT_MS and "closed" not in trade):
            return done()
        if opened + MINUTE > now:       # کندل هنوز باز
            return None
        best, worst = (high, low) if side > 0 else (low, high)
        if (worst - entry) * side <= -entry * STOP + entry * 1e-9:
            return done()
        gain = (best - entry) * side / entry
        if gain >= TARGET - 1e-9 and gain > trade.get("peak", 0):
            trade["peak"], trade["closed"] = gain, opened     # بالاترین سود و زمانش
        trade["next"] = opened + MINUTE
    return None


def record_winner(state, trade):
    """اضافه یا به‌روز کردن همین معامله توی winners.txt (بدون ردیف تکراری)"""
    key = lambda t: (t["name"], t["symbol"], t["tf"], t["opened"])
    trade["profit"] = round(trade["peak"] * 100, 4)
    winners = state.setdefault("winners", [])
    for i, old in enumerate(winners):
        if key(old) == key(trade):
            winners[i] = dict(trade)
            break
    else:
        winners.append(dict(trade))
    save_file(state)


def post_card(trade, send_card, report):
    """کارت رو می‌سازه و می‌فرسته؛ کارت بعدی روی همین ریپلای می‌شه. True یعنی ارسال شد."""
    if not send_card or not trade.get("message_id"):
        return True
    try:
        with tempfile.TemporaryDirectory() as folder:      # عکس بعد از ارسال پاک می‌شه
            card = Path(folder) / "card.png"
            make_card(trade, card)
            msg = send_card(trade, card)
        if not msg:
            return False
        trade["card_id"], trade["sent_peak"] = msg["message_id"], trade["peak"]
        return True
    except Exception as error:      # خطای عکس نباید معامله رو دوباره باز کنه
        report("warning", f"ساخت یا ارسال کارت {trade['symbol']} ارور داد: {type(error).__name__}: {error}")
        return False


def update(state, binance, report, send_card=None):
    still_open = []
    for trade in state.get("trades", []):
        try:
            result = None
            while result is None:
                page = binance("/api/v3/klines", symbol=trade["symbol"], interval="1m",
                               startTime=trade["next"], limit=1000)
                result = judge(trade, page)
                if len(page) < 1000:
                    break
            age = time.time() * 1000 - trade["opened"]
            if result is None and (age >= MAX_MS + MINUTE or
                                   (age >= LIMIT_MS + MINUTE and "closed" not in trade)):
                result = "win" if "closed" in trade else "drop"
            if result == "win":
                trade.pop("next", None)
                trade["status"], trade["days"] = "closed", min(int(age // 86_400_000), 20)
                record_winner(state, trade)
                if trade["peak"] > trade.get("sent_peak", 0):      # فقط اگه سقف تازه‌ای ثبت شده
                    post_card(trade, send_card, report)
                print(f"💰 سود {trade['profit']:.2f}٪:", trade["symbol"], trade["tf"], trade["name"], flush=True)
            elif result is None:
                period = int(age // LIMIT_MS)
                if "closed" in trade and period > trade.get("period", 0):
                    trade["status"], trade["days"] = "open", period * 2
                    record_winner(state, trade)
                    if post_card(trade, send_card, report):      # اگه ارسال نشد، دور بعد دوباره
                        trade["period"] = period
                still_open.append(trade)
        except Exception as error:      # دیتا نیومد: معامله می‌مونه برای دور بعد
            still_open.append(trade)
            report("warning", f"پیگیری {trade['symbol']} ارور داد: {type(error).__name__}: {error}")
    state["trades"] = still_open
