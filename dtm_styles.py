# -*- coding: utf-8 -*-
"""
سبک‌های DTM (Decode the Market) بر اساس جزوه؛ فقط تحلیل، بدون حد ضرر و حد سود
  python dtm_styles.py --demo 4h
  python dtm_styles.py BTCUSDT 1h dtm_miracle
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pro_chart import load_binance, add_indicators, pivots
from chart_styles import demo as knot_demo
from more_styles import T, canvas, candles, tag, finish, view, word

UP, DN = "#089981", "#f23645"
RATIOS = (0, .236, .382, .5, .618, .786, 1)


def ao_fib(df, v):
    """فیبو از آخرین قله و درهٔ تمام‌شدهٔ AO (موج جاری حساب نمی‌شود)"""
    med = (df.high + df.low) / 2
    ao = (med.rolling(5).mean() - med.rolling(34).mean()).iloc[-len(v):].reset_index(drop=True)
    sg = np.sign(ao.fillna(0))
    groups = [g.index for _, g in sg.groupby((sg != sg.shift()).cumsum()) if len(g) >= 5][:-1]
    top = next((g for g in reversed(groups) if sg[g[0]] > 0), None)
    bot = next((g for g in reversed(groups) if sg[g[0]] < 0), None)
    if top is None or bot is None:
        return None
    hi, lo = int(v.high[top].idxmax()), int(v.low[bot].idxmin())
    s = 1 if hi > lo else -1
    i, a, j, b = (lo, v.low[lo], hi, v.high[hi]) if s > 0 else (hi, v.high[hi], lo, v.low[lo])
    return ao, s, i, j, {r: b - (b - a) * r for r in RATIOS}


def draw_fib(ax, n, i, levels):
    colors = ("#9e9e9e", "#f23645", "#ff9800", "#4caf50", "#00bcd4", "#2962ff", "#9e9e9e")
    for (r, p), c in zip(levels.items(), colors):
        ax.hlines(p, i, n + 22, color=c, lw=1.5 if r == .618 else .9)
        tag(ax, n + 22, p, f"{r:g}", c, "right", 8)


def is_pin(r, s):
    rng = r.high - r.low
    wick = min(r.open, r.close) - r.low if s > 0 else r.high - max(r.open, r.close)
    return rng > 0 and wick > .55 * rng and wick > 2 * abs(r.close - r.open)


def divergence(v, series, s, pv):
    """واگرایی معمولی؛ برمی‌گرداند (اندیس اول، اندیس دوم) یا None"""
    p = [q for q in pv if q[1] == ("L" if s > 0 else "H")][-2:]
    if len(p) < 2 or p[1][0] < len(v) - 30:
        return None
    i, j = p[0][0], p[1][0]
    if (p[1][2] - p[0][2]) * s < 0 and (series[j] - series[i]) * s > 0:
        return i, j
    return None


# ---------- ۱: امتیازدهی CON + RTM + PA ----------
def dtm_miracle(df, symbol, tf, demo, path):
    t = T("#fffdf7", "#1d1d1f", "#efece2", "#6d28d9", "#d97706")
    v = view(df, 120)
    n = len(v)
    e12, e26 = (df.close.ewm(span=p, adjust=False).mean() for p in (12, 26))
    line = (e12 - e26).iloc[-n:].reset_index(drop=True)
    hist = line - (e12 - e26).ewm(span=9, adjust=False).mean().iloc[-n:].reset_index(drop=True)
    fib, pv = ao_fib(df, v), pivots(v, 4)
    results = []
    for s in (1, -1):
        hit = None
        if fib and fib[1] == s:
            p = fib[4][.618]
            last = v.iloc[-5:]
            hit = p if ((last.low <= p + .5 * v.atr.iat[-1]) & (last.high >= p - .5 * v.atr.iat[-1])).any() else None
        pin = next((k for k in range(n - 1, n - 6, -1) if is_pin(v.iloc[k], s)), None)
        divs = [divergence(v, x, s, pv) for x in (v.rsi, hist, line)]
        results.append((sum(x is not None for x in [hit, pin, *divs]), s, hit, pin, divs))
    score, s, hit, pin, divs = max(results, key=lambda r: r[0])
    if results[0][0] == results[1][0]:
        score, s, hit, pin, divs = results[0 if fib and fib[1] > 0 else 1]
    fig, (ax,) = canvas(t, "DTM · Miracle score (CON + RTM + PA)", symbol, tf, demo)
    ax.set_position([.04, .47, .83, .45])
    mx = fig.add_axes([.04, .335, .83, .12], sharex=ax)
    rx = fig.add_axes([.04, .205, .83, .12], sharex=ax)
    for a in (mx, rx):
        a.set_facecolor(t["bg"])
        a.yaxis.tick_right()
        a.tick_params(length=0, labelsize=7.5, labelbottom=False)
        a.grid(color=t["grid"], lw=.7)
    candles(ax, v)
    if fib:
        draw_fib(ax, n, fib[2], fib[4])
    mx.bar(range(n), hist, color=np.where(hist >= 0, UP, DN), alpha=.6)
    mx.plot(line, color="#2962ff", lw=1.1)
    rx.plot(v.rsi, color=t["a"], lw=1.1)
    for y in (30, 70):
        rx.axhline(y, color=t["fg"], lw=.6, ls="--", alpha=.4)
    tag(mx, 0, 0, "MACD", t["fg"])
    tag(rx, 0, 30, "RSI", t["fg"])
    for d, a, series in zip(divs, (rx, mx, mx), (v.rsi, hist, line)):
        if d:
            a.plot(d, [series[d[0]], series[d[1]]], color=t["b"], lw=2.2)
            col = v.low if s > 0 else v.high
            ax.plot(d, [col[d[0]], col[d[1]]], color=t["b"], lw=2)
    if pin is not None:
        ax.scatter(pin, v.low[pin] if s > 0 else v.high[pin], s=260, facecolor="none", ec=t["a"], lw=2, zorder=8)
    yes = lambda x: "✓ 1" if x is not None else "–  0"
    side = s if score >= 3 else 0
    finish(fig, ax, t, v, side, [(f"Score {score}/5  ({word(s)} reversal)", "★" * score + "☆" * (5 - score)),
                                 ("Fib 0.618  |  Pin bar", f"{yes(hit)}   |   {yes(pin)}"),
                                 ("RSI div  |  MACD bars  |  MACD line", "   |   ".join(yes(d) for d in divs))], path)
    return side


# ---------- ۲: TRT (شکست و ریتست) ----------
def dtm_trt(df, symbol, tf, demo, path):
    t = T("#10151d", "#e8edf4", "#1c2431", "#00bcd4", "#ffb300")
    v = view(df, 120)
    n, atr = len(v), v.atr.iat[-1]
    fib = ao_fib(df, v)
    fig, (ax, sx) = canvas(t, "DTM · TRT (Test and Retest)", symbol, tf, demo, sub=True)
    candles(ax, v)
    side, stage, lvl, found = 0, "No valid break yet", "-", None
    if fib:
        ao, _, i, _, levels = fib
        draw_fib(ax, n, i, levels)
        sx.bar(range(n), ao, color=np.where(ao.diff() >= 0, UP, DN))
        tag(sx, 0, 0, "AO", t["fg"])
        breaks_ = [(k, r == .618, r, p, s) for r, p in levels.items() for s in (1, -1)
                   for k in range(n - 30, n) if (v.close[k] - p) * s > .2 * atr and (v.close[k - 1] - p) * s <= 0]
        if breaks_:
            k, _, r, p, s = max(breaks_, key=lambda q: (q[1], q[0]))
            lvl = f"{r:g}  @  {p:,.6g}"
            after = v.iloc[k + 1:]
            back = ((after.close - p) * s < -.2 * atr).any()
            touch = (((after.low if s > 0 else after.high) - p) * s <= .25 * atr).values
            ax.scatter(k, p, s=170, facecolor="none", ec=t["b"], lw=2, zorder=8)
            tag(ax, k, p + atr, "1 · Break", t["b"], "center")
            stage = "Broke out, waiting for retest"
            if back:
                stage = "Break failed"
            elif touch.any():
                m = k + 1 + int(touch.argmax())
                ax.scatter(m, p, s=170, color=t["b"], zorder=8)
                tag(ax, m, p - 2 * atr, "2 · Retest", t["b"], "center")
                side, stage = s, "Retest held"
    finish(fig, ax, t, v, side, [("Stage", stage), ("Level", lvl), ("Break direction", word(side, "Up", "Down", "-"))], path)
    return side


# ---------- ۳: OC (اورجینال + کاتالیزور) ----------
def dtm_oc(df, symbol, tf, demo, path):
    t = T("#ffffff", "#20232a", "#eef0f3", "#e8590c", "#5f3dc4")
    v = view(df, 80)
    n = len(v)
    rng = v.high - v.low
    fig, (ax,) = canvas(t, "DTM · OC (Original + Catalyst marubozu)", symbol, tf, demo)
    candles(ax, v)
    side, o, c, loose = 0, None, None, False
    for body_min, size_min, loose_try in ((.85, 1.5, False), (.7, 1.15, True)):
        for k in range(n - 1, n - 41, -1):
            r = v.iloc[k]
            s = 1 if r.close > r.open else -1
            if abs(r.close - r.open) < body_min * rng[k] or rng[k] < size_min * rng[k - 10:k].mean():
                continue
            for m in (k - 1, k - 2, k - 3):
                col = v.low if s > 0 else v.high
                extreme = col[m - 8:m].min() if s > 0 else col[m - 8:m].max()
                if is_pin(v.iloc[m], s) and (col[m] - extreme) * s <= 0:
                    if not ((v.close.iloc[k + 1:] - col[m]) * s < 0).any():
                        side, o, c, loose = s, m, k, loose_try
                    break
            if side:
                break
        if side:
            break
    if o is not None:
        for k, name, col in ((o, "O", t["b"]), (c, "C", t["a"])):
            ax.add_patch(Rectangle((k - .6, v.low[k]), 1.2, rng[k], fc="none", ec=col, lw=2, zorder=8))
            tag(ax, k, v.high[k] + .4 * v.atr.iat[-1], name, col, "center", 14)
        ax.hlines(v.low[o] if side >= 0 else v.high[o], o, n + 22, color=t["b"], ls="--", lw=1)
    finish(fig, ax, t, v, side, [("Original (pin bar)", "Found" if o is not None else "None"),
                                 ("Catalyst (marubozu)", "Found" if c is not None else "None"),
                                 ("Reversal", word(side, flat="Not confirmed") + (" (loose)" if loose else ""))], path)
    return side


# ---------- ۴: کراس موینگ پس از ریست ----------
def dtm_ma(df, symbol, tf, demo, path):
    t = T("#0b0b0d", "#eeeeee", "#1b1b20", "#ff9800", "#4caf50")
    periods = (25, 50, 100) if tf == "15m" else (7, 25, 99)
    f, m, sl = (df.close.rolling(p).mean() for p in periods)
    v = view(df, 110)
    n = len(v)
    f, m, sl = (x.iloc[-n:].values for x in (f, m, sl))
    fig, (ax,) = canvas(t, "DTM · MA cross after reset", symbol, tf, demo)
    candles(ax, v)
    for y, p, col in zip((f, m, sl), periods, ("#ff9800", "#4caf50", "#f23645")):
        ax.plot(y, color=col, lw=1.6, label=f"MA {p}")
    ax.legend(loc="upper left", frameon=False, fontsize=8, labelcolor=t["fg"])
    trend, used, event = 0, False, None
    for k in range(1, n):
        order = 1 if f[k] > m[k] > sl[k] else -1 if f[k] < m[k] < sl[k] else 0
        crossed = any((f[k] - m[k]) * s > 0 >= (f[k - 1] - m[k - 1]) * s for s in (trend,) if s)
        if crossed and not used and (f[k] - sl[k]) * trend > 0 and (m[k] - sl[k]) * trend > 0:
            used, event = True, (k, trend)
        if order and order != trend:
            trend, used, event = order, False, None
    side = 0
    if event:
        k, s = event
        ax.scatter(k, m[k], s=220, facecolor="none", ec="white", lw=2, zorder=8)
        tag(ax, k, v.high[k] if s > 0 else v.low[k], "1st cross", "white", "center")
        side = s if n - k <= 20 and (f[-1] - m[-1]) * s > 0 else 0
    finish(fig, ax, t, v, side, [("Last reset", word(trend, "Stacked up", "Stacked down", "None")),
                                 ("First cross", f"{n - 1 - event[0]} candles ago" if event else "Waiting"),
                                 ("Role", "Catalyst: confirm with TRT / OC")], path)
    return side


# ---------- ۵: CT (تست ابر) ----------
def dtm_cloud(df, symbol, tf, demo, path):
    t = T("#14171c", "#e6e9ef", "#222731", "#4dabf7", "#ff6b6b")
    mid = lambda p: (df.high.rolling(p).max() + df.low.rolling(p).min()) / 2
    ten, kij = mid(9), mid(26)
    A, B = (ten + kij) / 2, mid(52)
    n = 110
    v = view(df, n)
    now_a, now_b = A.shift(26).iloc[-n:].values, B.shift(26).iloc[-n:].values
    a = np.r_[now_a, A.iloc[-26:].values]
    b = np.r_[now_b, B.iloc[-26:].values]
    fig, (ax,) = canvas(t, "DTM · CT (Cloud Test)", symbol, tf, demo)
    candles(ax, v)
    x = np.arange(n + 26)
    for cond, c in ((a >= b, UP), (a < b, DN)):
        ax.fill_between(x, a, b, where=cond, color=c, alpha=.25, interpolate=True)
    ax.plot(ten.iloc[-n:].values, color=t["a"], lw=1)
    ax.plot(kij.iloc[-n:].values, color=t["b"], lw=1.3)
    top, bot = np.fmax(now_a, now_b), np.fmin(now_a, now_b)
    pos = np.where(v.close > top, 1, np.where(v.close < bot, -1, 0))
    # آخرین خروج تثبیت‌شده از ابر: سه کلوز پیاپی بیرون
    exits = [(k, pos[k]) for k in range(3, n) if pos[k] and pos[k - 3] == 0 and (pos[k - 2:k + 1] == pos[k]).all()]
    side, stage = 0, "No confirmed cloud exit"
    if exits:
        k, s = exits[-1]
        edge = top if s > 0 else bot
        ax.scatter(k - 2, edge[k - 2], s=170, facecolor="none", ec="white", lw=2, zorder=8)
        tag(ax, k - 2, edge[k - 2], "Exit", "white", "right")
        price = v.low if s > 0 else v.high
        touches = [j for j in range(k + 1, n) if (price[j] - edge[j]) * s <= 0]
        stage = "Exit confirmed, waiting for test"
        if (pos[k + 1:] == -s).any():
            stage = "Exit failed"
        elif touches:
            j = touches[0]
            ax.scatter(j, edge[j], s=170, color="#ffd43b", zorder=8)
            tag(ax, j, edge[j] - s * 2 * v.atr.iat[-1], "Cloud test", "#ffd43b", "center")
            side, stage = (s, "Cloud tested") if pos[-1] == s else (0, "Tested, price back in cloud")
    thick = abs(now_a[-1] - now_b[-1]) / v.atr.iat[-1]
    finish(fig, ax, t, v, side, [("Stage", stage), ("Trend (price vs cloud)", word(pos[-1], flat="Inside")),
                                 ("Cloud strength", "Thick" if thick > 1.5 else "Thin")],
           path, extra=list(a[~np.isnan(a)]) + list(b[~np.isnan(b)]))
    return side


STYLES = {f.__name__: f for f in (dtm_miracle, dtm_trt, dtm_oc, dtm_ma, dtm_cloud)}

if __name__ == "__main__":
    args = sys.argv[1:]
    is_demo = not args or args[0] == "--demo"
    symbol = "BTCUSDT" if is_demo else args[0].upper()
    tf = args[1] if len(args) > 1 else "1h"
    if is_demo:
        df = knot_demo([(300, 62000), (200, 66000), (150, 61000), (100, 59000), (65, 65500), (30, 61800),
                        (18, 63500), (8, 66200), (0, 65400)])
        freq = {"m": "min", "h": "h", "d": "D"}[tf[-1].lower()]
        df["time"] = pd.date_range("2026-01-01", periods=len(df), freq=tf[:-1] + freq)
    else:
        df = load_binance(symbol, tf, 1000)
    df = add_indicators(df)
    for name in args[2:] or STYLES:
        STYLES[name](df, symbol, tf, is_demo, f"chart_{name}.png")
        print("ساخته شد:", name)
