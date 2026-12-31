# -*- coding: utf-8 -*-
"""
سه سبک چارت: smc ، classic ، harmonic   (کنار فایل pro_chart.py اجرا شود)
  python chart_styles.py --demo
  python chart_styles.py BTCUSDT 1h
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Polygon
from pro_chart import load_binance, add_indicators, pivots, breaks, order_blocks, fair_value_gaps
from liquidity_chart import frame, arrow, price_tag, candles as draw_candles, direction, INK, GRAY, PINK, TEAL, PURPLE

CHANNEL = "@YourChannel"

LIGHT = dict(bg="#ffffff", fg=INK, mute=GRAY, grid="#dddddd")


# ---------- ابزار مشترک (همان ظاهر liquidity_chart) ----------
def candles(ax, v, t):
    draw_candles(ax, v, 1)


def canvas(t, symbol, tf, title, demo):
    fig, ax = frame(symbol, tf, demo)
    ax.remove()
    fig.text(.075, .912, title, fontsize=11, color=GRAY)
    return fig


def panel(fig, rect, t):
    ax = fig.add_axes(rect)
    ax.yaxis.tick_right()
    ax.tick_params(labelsize=10, length=0, pad=8)
    ax.set_xticks([])
    ax.grid(color="#f0f3fa", lw=1)
    ax.set_axisbelow(True)
    for name, sp in ax.spines.items():
        sp.set_visible(name in ("bottom", "right"))
        sp.set_color(t["grid"])
    return ax


def label(ax, x, y, text, c=INK, t=None, size=11, fill=False, ha="center"):
    ax.text(x, y, text.lstrip("- "), ha=ha, va="center", fontsize=size - 1, weight="bold", color=INK, zorder=13,
            bbox=dict(boxstyle="round,pad=.32", fc="white", ec="#c9ced9", alpha=.93))


def levels(v, pv, atr):
    """سطوح حمایت و مقاومت از خوشه‌ی نقاط چرخش؛ حداقل دو برخورد"""
    groups = []
    for i, _, p in sorted(pv, key=lambda q: q[2]):
        if groups and p - np.mean([g[1] for g in groups[-1]]) < .7 * atr:
            groups[-1].append((i, p))
        else:
            groups.append([(i, p)])
    return [(float(np.mean([p for _, p in g])), len(g), min(i for i, _ in g)) for g in groups if len(g) > 1]


def trendline(v, pv, kind, atr):
    """خطی که بیشترین برخورد را دارد و هیچ کندلی پیش از انتها آن را نشکسته"""
    s = 1 if kind == "L" else -1
    pts = [(i, p) for i, k, p in pv if k == kind]
    end, best = len(v) - 8, None
    for n1, (i, a) in enumerate(pts):
        for j, b in pts[n1 + 1:]:
            if j - i < 8:
                continue
            m = (b - a) / (j - i)
            line = a + m * (np.arange(len(v)) - i)
            if ((v.close - line).iloc[i:end] * s < -.25 * atr).any():
                continue
            touch = [k for k, p in pts if k >= i and abs(p - line[k]) < .45 * atr]
            rank = (len(touch), j - i)
            if best is None or rank > best[0]:
                best = (rank, i, line, touch)
    return best


def plan(ax, v, side, stop, targets, t, x0, x1):
    """ورود، حد ضرر و اهداف؛ اگر نسبت سود به زیان کم باشد معامله‌ای پیشنهاد نمی‌شود"""
    price = v.close.iat[-1]
    risk = (price - stop) * side
    targets = sorted({p for p in targets if (p - price) * side > 0}, key=lambda p: p * side)[:2]
    if risk <= 0 or not targets or (targets[-1] - price) * side < 1.5 * risk:
        label(ax, (x0 + x1) / 2, price, "No clear direction yet")
        return None
    direction(ax, len(v) - .5, price, x1 - 6, targets[-1])
    return (targets[-1] - price) * side / risk


def limits(ax, v, extra, right):
    ys = [v.low.min(), v.high.max(), *extra]
    span = max(ys) - min(ys)
    ax.set_xlim(-2, right)
    ax.set_ylim(min(ys) - span * .06, max(ys) + span * .25)     # فضای بالا برای کادر توضیح


def footer(fig, t, lines):
    """کادر توضیح روی نمودار اصلی"""
    fig._notes = lines
    fig.axes[-1].text(.012, .975, "\n".join(lines), transform=fig.axes[-1].transAxes, va="top", gid="footer",
                      fontsize=9.5, weight="bold", linespacing=1.7, zorder=12,
                      bbox=dict(boxstyle="round,pad=.8", fc="white", ec="#e4e4e4"))


# ---------- سبک ۱: اسمارت مانی با دو تایم‌فریم ----------
def smc(df, symbol, tf, demo, path="chart_smc.png"):
    t = LIGHT
    htf = add_indicators(df.set_index("time").resample({"1m": "15min", "5m": "30min", "15m": "1h", "1h": "4h"}.get(tf.lower(), "1D")).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index())
    h = htf.iloc[-70:].reset_index(drop=True)
    v = df.iloc[-100:].reset_index(drop=True)
    n, atr, price = len(v), v.atr.iat[-1], v.close.iat[-1]
    pv = pivots(v, 4)
    ev = breaks(v, pv, 4)
    side = ev[-1][3] if ev else 1
    fig = canvas(t, symbol, tf, "Smart Money Concepts · higher + lower timeframe", demo)

    top = panel(fig, [.07, .71, .79, .165], t)
    candles(top, h, t)
    hi, lo = h.high.max(), h.low.min()
    mid = (hi + lo) / 2
    for a, b, c, s in ((mid, hi, PINK, "Premium"), (lo, mid, TEAL, "Discount")):
        top.axhspan(a, b, color=c, alpha=.25)
        top.text(len(h) + 1, (a + b) / 2, s, color=INK, fontsize=11, weight="bold", style="italic")
    top.axhline(mid, color=t["mute"], lw=.8, ls="--")
    top.set_title("Higher timeframe range", loc="left", fontsize=9.5, color=t["mute"])
    limits(top, h, [], len(h) + 17)

    ax = panel(fig, [.07, .06, .79, .62], t)
    candles(ax, v, t)
    right = n + 45
    obs = [o for o in order_blocks(v, ev) if o[3] == side]
    stop = price - side * 2 * atr
    if obs:
        j, a, b, _ = max(obs, key=lambda o: o[0])
        ax.add_patch(Rectangle((j, a), right - j, b - a, fc=PURPLE, alpha=.3, ec="none"))
        label(ax, n + 14, (a if side == 1 else b) - side * .9 * atr, "- Order Block")
        stop = (a if side == 1 else b) - side * .25 * atr
    for j, a, b, s in [g for g in fair_value_gaps(v) if g[3] == side][-2:]:
        ax.add_patch(Rectangle((j, a), n - j + 2, b - a, fc="#bbbbbb", alpha=.3, ec="none"))
        ax.text(n + 2.5, (a + b) / 2, "FVG", color=GRAY, fontsize=10, va="center")
    for a, b, p, s, name in ev[-3:]:
        ax.hlines(p, a, b, color=t["fg"], lw=1)
        ax.text((a + b) / 2, p + s * .4 * atr, name, ha="center", va="center", fontsize=8.5,
                weight="bold", color=t["fg"])
    sw = [p for p in pv if p[1] == ("L" if side == 1 else "H")]
    for (i0, _, p0), (j, _, p) in reversed(list(zip(sw, sw[1:]))):
        if (p0 - p) * side > 0 and ((v.close.iloc[j:j + 7] - p0) * side > 0).any():
            ax.hlines(p0, i0, j, color=INK, lw=1.2, ls=":")
            label(ax, j, p - side * .9 * atr, "- Liq Sweep")
            ax.scatter(j, p, s=300, color=PURPLE, alpha=.85, zorder=3)
            break
    liq = [p[2] for p in pv if p[1] == ("H" if side == 1 else "L")]
    tg = [p for p in liq if (p - price) * side > 0]
    tg.append(hi if side == 1 else lo)
    rr = plan(ax, v, side, stop, tg, t, n + 5, right - 1)
    left = n - 72
    limits(ax, v, [stop, *tg, v.low.min() - 1.5 * atr, v.high.max() + 1.5 * atr], right)
    ax.set_xlim(left, right)
    footer(fig, t, [f"Last structure break: {'bullish' if side == 1 else 'bearish'}",
                    f"Price is in the {'premium' if price > mid else 'discount'} half of the higher range",
                    ("Expected move: " + ("up" if side == 1 else "down")) if rr else "No clear direction yet"])
    fig.savefig(path, facecolor=t["bg"])
    plt.close(fig)


# ---------- سبک ۲: پرایس اکشن کلاسیک ----------
def classic(df, symbol, tf, demo, path="chart_classic.png"):
    t = LIGHT
    v = df.iloc[-130:].reset_index(drop=True)
    n, atr, price = len(v), v.atr.iat[-1], v.close.iat[-1]
    pv = pivots(v, 4)
    fig = canvas(t, symbol, tf, "Price action · trendlines, support & resistance", demo)
    ax = panel(fig, [.07, .085, .79, .80], t)
    candles(ax, v, t)
    right = n + 45
    lv = sorted(levels(v, pv[:], atr), key=lambda q: (-q[1], abs(q[0] - price)))[:3]
    for p, count, first in lv:
        c = TEAL if p < price else PINK
        ax.add_patch(Rectangle((first, p - .22 * atr), right - first, .44 * atr, fc=c, alpha=.6, ec="none"))
        ax.text(max(first, n - 105), p + .65 * atr, f"{'Support' if p < price else 'Resistance'} zone · {count} touches",
                color=INK, fontsize=12, weight="bold", style="italic")
    found = []
    for kind, c in (("L", INK), ("H", INK)):
        best = trendline(v, pv, kind, atr)
        if best and len(best[3]) >= 3:
            _, i, line, touch = best
            ax.plot(range(i, n + 4), line[i] + (line[1] - line[0]) * np.arange(n + 4 - i), color=c, lw=2, zorder=6)
            ax.scatter(touch, line[touch], s=190, color=PURPLE, alpha=.85, zorder=3)
            found.append(f"{'Rising support' if kind == 'L' else 'Resistance'} line: {len(touch)} touches")
    side = 1 if v.ema50.iat[-1] >= v.ema200.iat[-1] else -1
    below = [p for _, k, p in pv if k == ("L" if side == 1 else "H") and (price - p) * side > 0]
    stop = (below[-1] if below else price - side * 2 * atr) - side * .3 * atr
    tg = [p for p, _, _ in lv] + [p for _, _, p in pv]
    height = np.ptp(v[["high", "low"]].values[-70:])
    tg = [p for p in tg if (p - price) * side > 2 * atr] + [price + side * .8 * height]
    rr = plan(ax, v, side, stop, [min(tg, key=lambda p: p * side), price + side * .8 * height], t, n + 6, right - 1)
    limits(ax, v, [stop, price + side * .8 * height], right)
    found += [f"Key horizontal zone near {p:,.6g}: {c} touches" for p, c, _ in lv[:1]]
    ax.set_xlim(n - 108, right)
    footer(fig, t, found[:2] + [("Expected move: " + ("up" if side == 1 else "down")) if rr else "No clear direction yet"])
    fig.savefig(path, facecolor=t["bg"])
    plt.close(fig)


# ---------- سبک ۳: الگوی هارمونیک ----------
#            نسبت AB/XA      نسبت BC/AB    نسبت AD/XA
PATTERNS = {"Gartley": ((.57, .67), (.36, .90), (.74, .83)),
            "Bat": ((.36, .52), (.36, .90), (.84, .93)),
            "Butterfly": ((.74, .83), (.36, .90), (1.22, 1.66)),
            "Crab": ((.36, .65), (.36, .90), (1.56, 1.68))}


def find_harmonic(pv, slack=(0, .12)):
    """اول نسبت‌های دقیق؛ اگر نبود، با رواداری بیشتر و برچسب (loose)"""
    for tol in slack:
        for k in range(len(pv) - 5, max(len(pv) - 14, -1), -1):
            pts = pv[k:k + 5]
            X, A, B, C, D = (p[2] for p in pts)
            xa, ab = A - X, A - B
            if not xa or not ab:
                continue
            r = (ab / xa, (C - B) / ab, (A - D) / xa)
            for name, rules in PATTERNS.items():
                if all(a - tol <= x <= b + tol for x, (a, b) in zip(r, rules)):
                    return name + (" (loose)" if tol else ""), pts, r
    return None


def harmonic(df, symbol, tf, demo, path="chart_harmonic.png"):
    t = LIGHT
    v = df.iloc[-130:].reset_index(drop=True)
    n, atr = len(v), v.atr.iat[-1]
    fig = canvas(t, symbol, tf, "Harmonic pattern scanner · XABCD", demo)
    ax = panel(fig, [.07, .085, .79, .80], t)
    candles(ax, v, t)
    right, extra, notes = n + 34, [], ["No valid harmonic pattern right now"]
    found = find_harmonic(pivots(v, 4)) or find_harmonic(pivots(v, 3))
    if found:
        name, pts, (ab, bc, ad) = found
        xs, ys = [p[0] for p in pts], [p[2] for p in pts]
        side = 1 if ys[1] > ys[0] else -1
        xy = list(zip(xs, ys))
        for tri in (xy[:3], xy[2:]):
            ax.add_patch(Polygon(tri, fc="#9b59b6", alpha=.18, ec="#9b59b6", lw=2.2, zorder=6))
        for a, b, s in ((0, 2, f"{ab:.3f}"), (1, 3, f"{bc:.3f}"), (0, 4, f"{ad:.3f}")):
            ax.plot([xs[a], xs[b]], [ys[a], ys[b]], color="#9b59b6", lw=1, ls="--", zorder=6)
            label(ax, (xs[a] + xs[b]) / 2, (ys[a] + ys[b]) / 2, s, size=9)
        for (x, y), s, (_, k, _) in zip(xy, "XABCD", pts):
            label(ax, x, y + (1 if k == "H" else -1) * 1.3 * atr, s, size=13)
        stop = (min(ys[0], ys[4]) if side == 1 else max(ys[0], ys[4])) - side * .6 * atr
        tg = [ys[4] + side * abs(ys[1] - ys[4]) * f for f in (.382, .618)]
        rr = plan(ax, v, side, stop, tg, t, n + 6, right - 1)
        extra = [stop, *tg, max(ys) + 2.5 * atr, min(ys) - 2.5 * atr]
        notes = [f"{'Bullish' if side == 1 else 'Bearish'} {name} completed at point D",
                                  ("Expected move: " + ("up" if side == 1 else "down")) if rr else "Price already moved"]
    limits(ax, v, extra, right)
    if found:
        ax.set_xlim(xs[0] - 6, right)
    footer(fig, t, notes)
    fig.savefig(path, facecolor=t["bg"])
    plt.close(fig)


# ---------- داده‌ی نمایشی ----------
def demo(knots, seed=3):
    """داده‌ی ساختگی از روی نقاط (فاصله از انتها، قیمت)"""
    rng = np.random.default_rng(seed)
    n = 600
    x = [0] + [n - 1 - back for back, _ in knots]
    y = [knots[0][1]] + [p for _, p in knots]
    close = np.interp(np.arange(n), x, y) + rng.normal(0, 70, n)
    op = np.r_[close[0], close[:-1]]
    return pd.DataFrame({"time": pd.date_range("2026-01-01", periods=n, freq="h"), "open": op,
                         "high": np.maximum(op, close) + rng.gamma(1.5, 60, n),
                         "low": np.minimum(op, close) - rng.gamma(1.5, 60, n),
                         "close": close, "volume": rng.gamma(4, 200, n)})


DEMOS = {
    smc: [(300, 56000), (200, 63500), (130, 59500), (95, 62500), (75, 60600), (62, 62000), (45, 59800),
          (25, 63000), (14, 62000), (6, 61500), (0, 61280)],
    classic: [(300, 57000), (129, 59000), (112, 63000), (96, 60000), (80, 63000), (64, 61000),
              (50, 63000), (38, 61800), (26, 63000), (16, 62500), (7, 64000), (0, 63600)],
    harmonic: [(300, 62000), (125, 62500), (105, 60000), (80, 64000), (57, 62380), (37, 63420),
               (6, 60620), (0, 60760)],
}

if __name__ == "__main__":
    a = sys.argv[1:]
    is_demo = not a or a[0] == "--demo"
    sym, tf = ("BTCUSDT", "1h") if is_demo else (a[0].upper(), a[1] if len(a) > 1 else "1h")
    live = None if is_demo else add_indicators(load_binance(sym, tf, 1000))
    for fn, knots in DEMOS.items():
        fn(add_indicators(demo(knots)) if is_demo else live, sym, tf, is_demo)
        print("ساخته شد:", fn.__name__)
