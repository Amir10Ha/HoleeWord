# -*- coding: utf-8 -*-
"""
چارت «جمع‌کردن نقدینگی» در دو تایم‌فریم: ۴ساعته (سناریو) و ۱۵دقیقه (ورود)
  python liquidity_chart.py --demo
  python liquidity_chart.py BTCUSDT            (داده‌ی بایننس)
  python liquidity_chart.py USDCAD data.csv    (کندل ۱۵دقیقه: time,open,high,low,close)
"""
from horizon import horizon
from fx import direction, pill, glow
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch
from matplotlib.lines import Line2D
from matplotlib.path import Path

CHANNEL = "@YourChannel"
UP, DOWN = "#089981", "#f23645"
INK, GRAY, PINK, TEAL, PURPLE = "#111111", "#8a8a8a", "#f7b6c8", "#93d5cd", "#d9a3dc"


# ---------- داده ----------
def load_binance(symbol, limit=1000):
    import requests
    r = requests.get("https://api.binance.com/api/v3/klines",
                     params={"symbol": symbol, "interval": "15m", "limit": limit}, timeout=15)
    r.raise_for_status()
    df = pd.DataFrame(r.json()).iloc[:-1, :5]          # کندل ناتمام حذف می‌شود
    df.columns = ["time", "open", "high", "low", "close"]
    df["time"] = pd.to_datetime(df.time, unit="ms")
    return df.astype({c: float for c in df.columns[1:]})


def demo_data():
    """داده‌ی ساختگی فقط برای نمایش ظاهر"""
    rng = np.random.default_rng(4)
    knots = [(0, 1.4468), (90, 1.4440), (150, 1.4452), (260, 1.4405), (300, 1.4425), (420, 1.4379),
             (470, 1.43866), (545, 1.4335), (620, 1.4363), (660, 1.4356), (740, 1.43856),
             (762, 1.4377), (795, 1.43926), (796, 1.43928), (797, 1.44018), (800, 1.44043), (812, 1.4401), (820, 1.43985), (834, 1.4383), (846, 1.4372)]
    x, y = zip(*knots)
    noise = rng.normal(0, .00011, 847)
    noise[793:802] = 0
    close = np.interp(np.arange(847), x, y) + noise
    op = np.r_[close[0], close[:-1]]
    return pd.DataFrame({"time": pd.date_range("2026-01-12", periods=847, freq="15min"), "open": op,
                         "high": np.maximum(op, close) + rng.gamma(1.3, .000065, 847),
                         "low": np.minimum(op, close) - rng.gamma(1.3, .000065, 847), "close": close})


def mirror(df):
    """وارونه‌کردن قیمت تا همان منطق فروش برای خرید هم کار کند"""
    m = df.copy()
    m["open"], m["close"], m["high"], m["low"] = -df.open, -df.close, -df.low, -df.high
    return m


# ---------- تشخیص ستاپ (نوشته‌شده برای فروش) ----------
def swings(d, col, fn, w=2):
    s = d[col]
    return [(i, s.iat[i]) for i in range(w, len(d) - w) if s.iat[i] == fn(s.iloc[i - w:i + w + 1])]


def find_setup(m15, rule="4h", ratio=16):
    week = {"closed": "left", "label": "left"} if rule.startswith("W") else {}
    h4 = m15.set_index("time").resample(rule, **week).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna().reset_index()
    h4 = h4.iloc[-48:].reset_index(drop=True)
    peak = int(h4.high.iloc[-8:].idxmax())
    top = h4.high.iat[peak]
    # سقفی که تا پیش از حرکت آخر دست‌نخورده مانده و حالا جمع شده
    swept = [(i, p) for i, p in swings(h4, "high", max)
             if i < peak - 3 and p < top and h4.high.iloc[i + 1:peak - 2].max() <= p]
    if not swept or h4.close.iat[-1] >= top:
        return None
    ls_i, ls = max(swept, key=lambda s: s[1])
    target_i = int(h4.low.iloc[ls_i:peak].idxmin())
    target = h4.low.iat[target_i]
    rng = top - target
    near = [(i, p) for i, p in swings(h4, "low", min) + swings(h4, "high", max)
            if i < ls_i and abs(p - ls) > .1 * rng and ls < p and abs(p - top) < .15 * rng]
    key = min(near, key=lambda s: abs(s[1] - top)) if near else None

    # ورود در ۱۵دقیقه: بسته‌شدن زیر شروع آخرین کندل قوی پیش از سقف
    t0 = h4.time.iat[peak]
    after = m15[m15.time >= t0]
    p15 = after.high.iloc[:ratio].idxmax()
    base = m15.loc[p15 - 16:p15]
    impulse = (base.close - base.open).idxmax()
    entry, stop = m15.open.at[impulse], m15.high.at[p15]
    broke = m15.loc[p15 + 1:]
    broke = broke[broke.close < entry]
    if broke.empty or stop <= entry:
        return None
    goal = target + .1 * rng
    rr = (entry - goal) / (stop - entry)
    if rr < 1.5:
        return None
    start = broke.index[0]
    status = f"Target {rr:.1f}R · Open"
    for r in m15.loc[start + 1:].itertuples():     # نتیجه فقط از روی قیمت واقعی
        if r.high >= stop:
            status = "-1R Stopped"
            break
        if r.low <= goal:
            status = f"+{rr:.1f}R Closed"
            break
    mids = [m15.loc[:p15].iloc[-70:].low.iat[i] for i, _ in swings(m15.loc[:p15].iloc[-70:], "low", min, 3)]
    exit1 = next((p for p in reversed(mids) if goal < p < entry - (stop - entry)), None)
    return dict(h4=h4, peak=peak, top=top, ls=(ls_i, ls), key=key, target=(target_i, target),
                entry=entry, stop=stop, goal=goal, p15=p15, start=start, status=status, exit1=exit1)


# ---------- رسم ----------
def candles(ax, d, sgn):
    """sgn برابر ۱- یعنی داده وارونه شده و باید به قیمت واقعی برگردد"""
    for i, r in enumerate(d.itertuples()):
        o, c = sgn * r.open, sgn * r.close
        lo, hi = sorted((sgn * r.low, sgn * r.high))
        color = UP if c >= o else DOWN
        ax.vlines(i, lo, hi, color=color, lw=1, zorder=3)
        ax.add_patch(Rectangle((i - .34, min(o, c)), .68, max(abs(c - o), (hi - lo) * .03),
                               fc=color, ec=color, lw=.6, zorder=4))
    r = d.iloc[-1]
    o, c = sgn * r.open, sgn * r.close                 # قیمت‌ها در مختصات نمایش
    lo, hi = sorted((sgn * r.low, sgn * r.high))
    color = UP if c >= o else DOWN
    fmt = "%.5f" if c < 10 else "%.2f"
    ax.axhline(c, color=color, lw=.9, ls=(0, (1, 2)), zorder=2)
    price_tag(ax, c, color, fmt, "white")
    fig = ax.figure
    text = f"O {fmt % o}   H {fmt % hi}   L {fmt % lo}   C {fmt % c}"
    if getattr(fig, "_ohlc", None) is None:
        fig._ohlc = fig.text(.075, .932, "", fontsize=9)
    fig._ohlc.set_text(text)
    fig._ohlc.set_color(color)


def frame(symbol, tf, demo):
    """قاب شبیه پلتفرم معاملاتی (بدون لوگو یا نام هیچ پلتفرمی)"""
    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(7.2, 9), dpi=150, facecolor="white")
    fig._meta = (symbol, tf, demo)
    line = "#e0e3eb"

    def rule(x0, y0, x1, y1):
        fig.add_artist(Line2D([x0, x1], [y0, y1], color=line, lw=1, transform=fig.transFigure))

    rule(0, .952, 1, .952)
    rule(.055, 0, .055, .952)
    rule(.055, .045, 1, .045)
    fig.text(.025, .976, symbol, fontsize=13, weight="bold", va="center")
    x = .025 + .024 * len(symbol) + .03
    for item in (f"{tf} · {horizon(tf)}", "Indicators", "Alert"):
        fig.text(x, .976, item, fontsize=10.5, va="center", color="#434651")
        x += .016 * len(item) + .045
    fig.text(.975, .976, CHANNEL, ha="right", va="center", fontsize=11, weight="bold", color="#2962ff")
    # نوار ابزار رسم در سمت چپ
    for i, icon in enumerate(["+", "╱", "≡", "✎", "T", "☺", "↔", "⊕", "∩"]):
        fig.text(.0275, .915 - i * .052, icon, ha="center", va="center", fontsize=15, color="#434651")
    fig.text(.075, .022, "1D    5D    1M    3M    6M    YTD    1Y", fontsize=9, color="#434651", va="center")
    fig.text(.975, .022, ("DEMO DATA · " if demo else "") + "Not financial advice", ha="right",
             va="center", fontsize=7.5, color=GRAY)
    ax = fig.add_axes([.07, .085, .79, .81])
    ax.yaxis.tick_right()
    ax.tick_params(labelsize=10, length=0, pad=8)
    ax.grid(color="#f0f3fa", lw=1)
    ax.set_axisbelow(True)
    for name, sp in ax.spines.items():
        sp.set_visible(name in ("bottom", "right"))
        sp.set_color(line)
    return fig, ax


def arrow(ax, x0, x1, y, text, above=True, gap=0):
    ax.annotate("", (x1, y), (x0, y), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.3,
                                                      mutation_scale=11, shrinkA=0, shrinkB=0), zorder=6)
    ax.plot(x0, y, "o", ms=5.5, mfc="white", mec=INK, mew=1.4, zorder=7)
    ax.annotate(text, (x1 - gap, y), (0, 4 if above else -4), textcoords="offset points", ha="right",
                va="bottom" if above else "top", fontsize=13.5, weight="bold", style="italic", zorder=8)


def note(ax, xy, pos, text):
    ax.annotate(text, xy, pos, textcoords="axes fraction", fontsize=11.5, weight="bold", ha="center",
                va="center", zorder=9, arrowprops=dict(arrowstyle="-", color=INK, lw=1),
                bbox=dict(boxstyle="round,pad=.8", fc="white", ec="#e4e4e4"))


def price_tag(ax, y, color, fmt, text_color=INK, value=None):
    ax.annotate(fmt % (y if value is None else value), (1.0, y), (8, 0), xycoords=("axes fraction", "data"), textcoords="offset points",
                va="center", fontsize=10.5, color=text_color, annotation_clip=False, zorder=10,
                bbox=dict(boxstyle="square,pad=.35", fc=color, ec="none"))


def time_axis(ax, d, fmt, step):
    ticks = range(0, len(d), step)
    ax.set_xticks(list(ticks), [d.time.iat[i].strftime(fmt) for i in ticks])



def chart_htf(s, sgn, symbol, demo, fmt, path="chart_4h.png", tf="4h", tfmt="%d %b"):
    h4, peak, top = s["h4"], s["peak"], s["top"]
    d = h4.iloc[:peak + 1]
    n = len(d)
    Y = lambda v: sgn * v
    fig, ax = frame(symbol, tf, demo)
    candles(ax, d, sgn)
    (li, ls), (ti, target) = s["ls"], s["target"]
    rng = top - target
    if s["key"]:
        ki, key = s["key"]
        arrow(ax, ki, n - 2.5, Y(key), "- Key Lvl", above=sgn > 0)
    arrow(ax, li, n - 2.5, Y(ls), "- L/S", above=sgn > 0, gap=4)
    ax.scatter(n - 1, Y(top), s=420, color=PURPLE, alpha=.85, zorder=5)
    ax.annotate("- Liq Sweep", (n - 9, Y(top + (.12 if sgn > 0 else .08) * rng)), fontsize=13.5, weight="bold", style="italic")
    direction(ax, n - .5, Y(d.close.iat[-1]), n + 12, Y(target + .12 * rng))
    arrow(ax, ti, n + 14, Y(target), "Opposing Liquidity", above=sgn < 0)
    note(ax, (ti, Y(target)), (.36, .07 if sgn > 0 else .93),
         "This is the opposing draw\non liquidity as next target")
    ax.set_xlim(n - 36, n + 15)
    lo, hi = sorted([Y(d.high.max() if sgn > 0 else d.high.max()), Y(d.low.min())])
    ax.set_ylim(lo - (.24 if sgn > 0 else .08) * (hi - lo), hi + (.08 if sgn > 0 else .24) * (hi - lo))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter(fmt))
    time_axis(ax, d, tfmt, 12)
    fig.savefig(path)
    plt.close(fig)


def chart_ltf(m15, s, sgn, symbol, demo, fmt, path="chart_15m.png", tf="15m"):
    first = max(s["p15"] - 50, 0)
    d = m15.loc[first:s["p15"] + 90].reset_index(drop=True)
    n, p, st = len(d), s["p15"] - first, s["start"] - first
    Y = lambda v: sgn * v
    top, ls, entry, stop, goal = s["top"], s["ls"][1], s["entry"], s["stop"], s["goal"]
    target = s["target"][1]
    fig, ax = frame(symbol, tf, demo)
    candles(ax, d, sgn)
    right = n + 36
    x0, x1 = st, right - 1
    if s["key"]:
        arrow(ax, -1, p - 9, Y(s["key"][1]), "- Key Lvl", above=sgn > 0)
    ax.scatter(p - 6, Y(top), s=330, color=PURPLE, zorder=5)
    ax.scatter(p - 2.5, Y(top), s=30, color=INK, zorder=6)
    note(ax, (p - 2.5, Y(top)), (.4, .91 if sgn > 0 else .09),
         "Previous range liquidity swept\nNow watching for a reversal\ntoward opposite liquidity")
    hit = d.index[(d.high > ls) & (d.index < p)]
    arrow(ax, -1, (hit[0] if len(hit) else p - 10), Y(ls), "- L/S", above=sgn > 0)
    direction(ax, n - .5, Y(d.close.iat[-1]), right - 5, Y(goal))
    arrow(ax, -1, right - 1, Y(target), "Opposing Liquidity", above=sgn < 0)
    ys = [Y(stop), Y(target), Y(d.high.max()), Y(d.low.min())]
    pad = (max(ys) - min(ys)) * .12
    ax.set_xlim(-1, right)
    ax.set_ylim(min(ys) - pad * .7, max(ys) + pad * (2.2 if sgn > 0 else .7))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter(fmt))
    time_axis(ax, d, "%d %b" if tf in ("4h", "1d") else "%H:%M", 24)
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    a = sys.argv[1:]
    demo = not a or a[0] == "--demo"
    symbol = "USDCAD" if demo else a[0].upper()
    if demo:
        data = demo_data()
    elif len(a) > 1:
        data = pd.read_csv(a[1], parse_dates=["time"])
    else:
        data = load_binance(symbol)
    data = data.reset_index(drop=True)
    last = data.close.iat[-1]
    fmt = "%.5f" if last < 10 else "%.4f" if last < 100 else "%.2f"
    for sgn, src in ((1, data), (-1, mirror(data))):   # اول فروش، بعد خرید
        setup = find_setup(src)
        if setup:
            chart_htf(setup, sgn, symbol, demo, fmt)
            chart_ltf(src, setup, sgn, symbol, demo, fmt)
            print("دو تصویر ساخته شد:", "فروش" if sgn == 1 else "خرید", "|", setup["status"])
            break
    else:
        print("ستاپ معتبری پیدا نشد؛ تصویری ساخته نشد.")
