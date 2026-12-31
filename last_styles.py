# -*- coding: utf-8 -*-
"""
وایکوف، الیوت، RTM و الگوهای کلاسیک؛ فقط تحلیل، بدون حد ضرر و حد سود
  python last_styles.py --demo 4h
  python last_styles.py BTCUSDT 1h elliott
"""
import sys
import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle
from pro_chart import load_binance, add_indicators, pivots
from chart_styles import demo as knot_demo
from fx import pill, ink_on
from more_styles import T, canvas, candles, tag, finish, view, word

UP, DN = "#089981", "#f23645"


def mark(ax, x, y, text, c, above, atr, size=9):
    ax.text(x, y + (1 if above else -1) * 1.5 * atr, text, color=ink_on(c), fontsize=size - 1, weight="bold",
            ha="center", va="center", zorder=10, bbox=pill(c))


# ---------- وایکوف ----------
def wyckoff(df, symbol, tf, demo, path):
    t = T("#0f1419", "#e6e1d6", "#1c252e", "#e0a458", "#5fa8d3")
    v = view(df, 140)
    n, atr = len(v), v.atr.iat[-1]
    a, b = n - 90, n - 25                       # پنجرهٔ ساخت رنج
    base = v.iloc[a:b]
    hi, lo = base.high.quantile(.95), base.low.quantile(.05)
    drift = abs(np.polyfit(np.arange(len(base)), base.close, 1)[0]) * len(base)
    prior = v.close.iat[a] - v.close.iat[max(a - 40, 0)]
    ranging = drift < .6 * (hi - lo) and abs(prior) > .7 * (hi - lo)
    fig, (ax, sx) = canvas(t, "Wyckoff · phases & events", symbol, tf, demo, sub=True)
    candles(ax, v)
    sx.bar(range(n), v.volume, color=np.where(v.close >= v.open, UP, DN), alpha=.7)
    side, kind, event = 0, "No trading range", "-"
    if ranging:
        acc = prior < 0
        kind = "Accumulation" if acc else "Distribution"
        ax.add_patch(Rectangle((a, lo), n - a, hi - lo, fc=t["a"], alpha=.08, ec=t["a"], lw=1.1))
        first = v.iloc[a - 30:a + 20]
        climax = int(first.low.idxmin() if acc else first.high.idxmax())
        mark(ax, climax, v.low[climax] if acc else v.high[climax], "SC" if acc else "BC", t["a"], not acc, atr)
        sx.bar(climax, v.volume[climax], color=t["a"])
        tail = v.iloc[b:]
        poke = (tail.low < lo - .2 * atr) if acc else (tail.high > hi + .2 * atr)
        c_at = None
        if poke.any():
            c_at = int(tail.low.idxmin() if acc else tail.high.idxmax())
            if ((v.close.iloc[c_at:] - (lo if acc else hi)) * (1 if acc else -1) > 0).any():
                side, event = 1 if acc else -1, "Spring" if acc else "UTAD"
                mark(ax, c_at, v.low[c_at] if acc else v.high[c_at], event, "#ffffff", not acc, atr)
        price = v.close.iat[-1]
        if price > hi + .3 * atr:
            side, event = 1, "SOS: broke the range"
        elif price < lo - .3 * atr:
            side, event = -1, "SOW: broke the range"
        cuts = [min(climax, a), a + 20, (c_at - 4) if c_at else b, (c_at + 5) if c_at else n, n]
        for name, x0, x1 in zip("ABCD", cuts, cuts[1:]):
            if x1 - x0 > 3:
                ax.axvline(x0, color=t["fg"], lw=.6, ls=":", alpha=.5)
                ax.text((x0 + x1) / 2, .975, f"Phase {name}", transform=ax.get_xaxis_transform(),
                        ha="center", va="top", fontsize=8, color=t["b"], weight="bold")
    finish(fig, ax, t, v, side, [("Schematic", kind), ("Key event", event),
                                 ("Range", f"{lo:,.6g} – {hi:,.6g}" if ranging else "-")], path)
    return side


# ---------- الیوت ----------
def count_waves(pv):
    """آخرین موج‌شماری معتبر: ۵ موج کامل یا ۴ موج تمام‌شده؛ با سه قانون اصلی"""
    for end in (0, 1):
        for size in (6, 5):
            p = pv[len(pv) - size - end:len(pv) - end]
            if len(p) < size:
                continue
            s = 1 if p[1][2] > p[0][2] else -1
            y = [s * q[2] for q in p]
            w1, w3 = y[1] - y[0], y[3] - y[2]
            if not (y[2] > y[0] and y[3] > y[1] and y[4] > y[1] and w3 > 0):
                continue
            if size == 6 and not (y[5] > y[3] and w3 >= min(w1, y[5] - y[4])):
                continue
            return p, s
    return None


def elliott(df, symbol, tf, demo, path):
    t = T("#fcfcff", "#1b1f3b", "#eceef7", "#3f37c9", "#f72585")
    v = view(df, 130)
    atr = v.atr.iat[-1]
    fig, (ax,) = canvas(t, "Elliott wave · rule-checked count", symbol, tf, demo)
    candles(ax, v)
    found = count_waves(pivots(v, 5))
    side, state, direction_ = 0, "No count passes the rules", "-"
    if found:
        p, s = found
        xs, ys = [q[0] for q in p], [q[2] for q in p]
        ax.plot(xs, ys, color=t["a"], lw=1.8, zorder=6)
        for k, (x, y) in enumerate(zip(xs, ys)):
            mark(ax, x, y, "(0)" if k == 0 else f"({k})", t["b"], p[k][1] == "H", atr, 12)
        direction_ = word(s, "Up impulse", "Down impulse")
        if len(p) == 6:
            ax.plot([xs[0], xs[5]], [ys[0], ys[5]], color=t["b"], lw=.8, ls="--")
            side, state = -s, "5 waves done: A-B-C expected"
            if (v.close.iat[-1] - ys[5]) * s > 0:
                side, state = 0, "Wave 5 still extending"
        else:
            side, state = s, "Wave 4 done: wave 5 in play"
            if (v.close.iat[-1] - ys[1]) * s < 0:
                side, state = 0, "Count invalidated"
    finish(fig, ax, t, v, side, [("Structure", direction_), ("Stage", state),
                                 ("Rules", "W2, W3, W4 passed" if found else "-")], path)
    return side


# ---------- RTM ----------
def rtm_zones(v):
    """رالی/دراپ ← بیس ← رالی/دراپ ؛ فقط ناحیه‌های دست‌نخورده"""
    zones, n = [], len(v)
    for i in range(3, n - 6):
        atr = v.atr.iat[i]
        for size in (1, 2, 3):
            base = v.iloc[i:i + size]
            if ((base.close - base.open).abs() > .8 * atr).any():
                break
            into = v.close.iat[i - 1] - v.open.iat[i - 3]
            out = v.close.iat[i + size + 1] - v.open.iat[i + size]
            lo, hi = base.low.min(), base.high.max()
            if abs(into) > 1.3 * atr and abs(out) > 1.5 * atr:
                s = 1 if out > 0 else -1
                after = v.iloc[i + size + 2:]
                fresh = not ((after.low <= hi).any() if s > 0 else (after.high >= lo).any())
                if fresh and all(lo > z[2] + atr or hi < z[1] - atr for z in zones):
                    name = ("R" if into > 0 else "D") + "B" + ("R" if s > 0 else "D")
                    zones.append((i, lo, hi, s, name))
                    break
    return zones


def quasimodo(pv):
    """QM: سقف، کف، سقف بالاتر، کف پایین‌تر (و برعکس)؛ سطح = شانهٔ چپ"""
    for k in range(len(pv) - 4, max(len(pv) - 8, -1), -1):
        a, b, c, d = pv[k:k + 4]
        if a[1] == "H" and c[2] > a[2] and d[2] < b[2]:
            return (a, b, c, d), -1
        if a[1] == "L" and c[2] < a[2] and d[2] > b[2]:
            return (a, b, c, d), 1
    return None


def rtm(df, symbol, tf, demo, path):
    t = T("#111111", "#eaeaea", "#1f1f1f", "#00f5d4", "#ff70a6")
    v = view(df, 130)
    n, atr, price = len(v), v.atr.iat[-1], v.close.iat[-1]
    fig, (ax,) = canvas(t, "RTM · bases, fresh zones & Quasimodo", symbol, tf, demo)
    candles(ax, v)
    zones = sorted(rtm_zones(v), key=lambda z: abs(z[1] - price))[:4]
    for i, lo, hi, s, name in zones:
        c = t["a"] if s > 0 else t["b"]
        ax.add_patch(Rectangle((i, lo), n + 22 - i, max(hi - lo, .3 * atr), fc=c, alpha=.22, ec=c, lw=1))
        tag(ax, n + 22, hi, f"{name} · fresh", c, "right")
    qm, side, level = quasimodo(pivots(v, 4)), 0, "-"
    if qm:
        p, s = qm
        if (price - p[2][2]) * s > 0:          # هنوز سقف/کف ساختار نشکسته
            ax.plot([q[0] for q in p], [q[2] for q in p], color="white", lw=1.4, zorder=6)
            ax.hlines(p[0][2], p[0][0], n + 22, color="#ffd60a", lw=1.3, ls="--")
            tag(ax, p[0][0], p[0][2], "QM level", "#ffd60a")
            side, level = s, f"{p[0][2]:,.6g}"
    if not side and zones:
        side = zones[0][3]
    finish(fig, ax, t, v, side, [("Fresh zones", str(len(zones))), ("Nearest base", zones[0][4] if zones else "None"),
                                 ("QM level", level)], path)
    return side


# ---------- الگوهای کلاسیک ----------
def find_pattern(v, pv, atr):
    """سر و شانه، دو قله/دره، پرچم، مثلث؛ خروجی: نام، جهت، خط‌ها، برچسب‌ها، سطح تأیید"""
    n = len(v)
    for end in (0, 1, 2):                       # سر و شانه
        p = pv[len(pv) - 5 - end:len(pv) - end]
        if len(p) == 5:
            s = -1 if p[0][1] == "H" else 1     # جهت بازگشت
            l, a, head, b, r = p
            if (head[2] - l[2]) * -s > atr and (head[2] - r[2]) * -s > atr and abs(l[2] - r[2]) < 2 * atr \
                    and abs(a[2] - b[2]) < 2 * atr:
                m = (b[2] - a[2]) / (b[0] - a[0])
                neck = lambda x: a[2] + m * (x - a[0])
                name = "Head & Shoulders" if s < 0 else "Inverse Head & Shoulders"
                return (name, s, [[(q[0], q[2]) for q in p], [(l[0], neck(l[0])), (n + 4, neck(n + 4))]],
                        [(l, "LS"), (head, "Head"), (r, "RS")], neck(n - 1))
    for end in (0, 1):                          # دو قله / دو دره
        p = pv[len(pv) - 3 - end:len(pv) - end]
        if len(p) == 3:
            a, m, b = p
            if abs(a[2] - b[2]) < .8 * atr and b[0] - a[0] >= 10 and abs(a[2] - m[2]) > 3 * atr:
                s = -1 if a[1] == "H" else 1
                return ("Double Top" if s < 0 else "Double Bottom", s,
                        [[(q[0], q[2]) for q in p], [(a[0], m[2]), (n + 4, m[2])]], [(a, "1"), (b, "2")], m[2])
    for length in (12, 18, 24):                 # پرچم
        start = n - length
        pole = v.close.iat[start] - v.close.iat[start - 15]
        s = 1 if pole > 0 else -1
        flag = v.iloc[start:n - 2]
        x = np.arange(start, n - 2)
        slope = np.polyfit(x, flag.close, 1)[0]
        depth = (v.close.iat[start] - (flag.low.min() if s > 0 else flag.high.max())) * s
        if abs(pole) > 6 * atr and slope * s < 0 and depth < .5 * abs(pole):
            top = (flag.high - slope * x).max()
            bot = (flag.low - slope * x).min()
            lines = [[(start, slope * start + k), (n + 4, slope * (n + 4) + k)] for k in (top, bot)]
            lines.append([(start - 15, v.close.iat[start - 15]), (start, v.close.iat[start])])
            return ("Bull Flag" if s > 0 else "Bear Flag", s, lines, [], slope * (n - 1) + (top if s > 0 else bot))
    highs, lows = [q for q in pv if q[1] == "H"][-3:], [q for q in pv if q[1] == "L"][-3:]
    if len(highs) == 3 and len(lows) == 3:      # مثلث
        hm, hc = np.polyfit([q[0] for q in highs], [q[2] for q in highs], 1)
        lm, lc = np.polyfit([q[0] for q in lows], [q[2] for q in lows], 1)
        x0 = min(highs[0][0], lows[0][0])
        w0, w1 = (hm - lm) * x0 + hc - lc, (hm - lm) * (n - 1) + hc - lc
        if 0 < w1 < .7 * w0:
            up, dn = hm * (n - 1) + hc, lm * (n - 1) + lc
            price = v.close.iat[-1]
            s = 1 if price > up else -1 if price < dn else 0
            flat = .03 * atr
            name = "Ascending Triangle" if abs(hm) < flat < lm else "Descending Triangle" if abs(lm) < flat < -hm \
                else "Symmetrical Triangle"
            lines = [[(x0, m * x0 + c), (n + 4, m * (n + 4) + c)] for m, c in ((hm, hc), (lm, lc))]
            return name, s, lines, [], up if s >= 0 else dn
    return None


def classic_patterns(df, symbol, tf, demo, path):
    t = T("#f4f1ea", "#2b2b2b", "#e4dfd3", "#1d3557", "#e63946")
    v = view(df, 120)
    atr, price = v.atr.iat[-1], v.close.iat[-1]
    fig, (ax,) = canvas(t, "Classic patterns · H&S, double, flag, triangle", symbol, tf, demo)
    candles(ax, v)
    found = find_pattern(v, pivots(v, 4), atr)
    side, name, status = 0, "No pattern right now", "-"
    if found:
        name, s, lines, labels, level = found
        for k, line in enumerate(lines):
            ax.plot(*zip(*line), color=t["a"] if k == 0 else t["b"], lw=1.8, zorder=6)
        for q, text in labels:
            mark(ax, q[0], q[2], text, t["a"], q[1] == "H", atr, 11)
        done = s != 0 and (price - level) * s > 0
        side, status = (s, "Confirmed by close") if done else (0, f"Waiting for break of {level:,.6g}")
    finish(fig, ax, t, v, side, [("Pattern", name), ("Status", status),
                                 ("Implication", word(found[1], flat="Either way") if found else "-")], path)
    return side


STYLES = {f.__name__: f for f in (wyckoff, elliott, rtm, classic_patterns)}

if __name__ == "__main__":
    args = sys.argv[1:]
    is_demo = not args or args[0] == "--demo"
    symbol = "BTCUSDT" if is_demo else args[0].upper()
    tf = args[1] if len(args) > 1 else "4h"
    if is_demo:
        df = knot_demo([(300, 62000), (150, 66000), (100, 59000), (65, 63500), (30, 61800), (8, 66200), (0, 65400)])
        freq = {"m": "min", "h": "h", "d": "D"}[tf[-1].lower()]
        df["time"] = pd.date_range("2026-01-01", periods=len(df), freq=tf[:-1] + freq)
    else:
        df = load_binance(symbol, tf, 1000)
    df = add_indicators(df)
    for name in args[2:] or STYLES:
        STYLES[name](df, symbol, tf, is_demo, f"chart_{name}.png")
        print("ساخته شد:", name)
