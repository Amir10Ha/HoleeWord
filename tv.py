# -*- coding: utf-8 -*-
"""
ظاهر «چارت دستی»: سفید، کندل سیاه‌وسفید، خطوط ساختار و مسیر نقطه‌چین
  python tv.py BTCUSDT-1m-*.zip
"""
import re
import sys
import numpy as np
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.text import Text
import fx
from paths import PARTS, draw_path, extras

INK, PINK, GREY = "#0b0b0b", "#d6a0db", "#77797f"
CHANNEL = "@YourChannel"
NAMES = {"smc": "Smart Money Concepts", "classic": "Price Action", "triangle": "Right Triangle", "fibonacci": "Fibonacci",
         "pivot_points": "Pivot Points", "supply_demand": "Supply & Demand", "ichimoku": "Ichimoku", "moving_average": "EMA Ribbon",
         "rsi": "RSI Divergence", "macd": "MACD", "bollinger": "Bollinger Bands", "trend": "Trend Channel", "breakout": "Breakout",
         "mean_reversion": "Mean Reversion", "sp2l": "SP2L", "dtm_miracle": "DTM Miracle Score", "dtm_trt": "DTM Test & Retest",
         "dtm_oc": "DTM Original + Catalyst", "dtm_ma": "DTM MA Cross", "dtm_cloud": "DTM Cloud Test", "wyckoff": "Wyckoff",
         "elliott": "Elliott Wave", "rtm": "RTM", "classic_patterns": "Classic Patterns", "htf": "Liquidity Sweep", "ltf": "Liquidity Sweep",
         "harmonic": "Harmonic Patterns", "ict": "ICT"}
WIDE = {"harmonic", "triangle", "elliott", "wyckoff", "classic_patterns", "rtm", "fibonacci", "smc"}   # الگو باید کامل دیده شود


def candle_data(ax):
    """سقف، کف و کلوز هر کندل از روی خود نمودار"""
    body = [p for p in ax.patches if isinstance(p, Rectangle) and round(p.get_width(), 2) in (.66, .68)]
    wick = {}
    for col in ax.collections:
        if isinstance(col, LineCollection) and col.get_zorder() == 3:
            seg = col.get_segments()
            if len(seg) == 1 and seg[0][0][0] == seg[0][1][0]:
                wick[int(round(seg[0][0][0]))] = sorted((seg[0][0][1], seg[0][1][1]))
    H, L, C, up = [], [], [], []
    for p in body:
        i = int(round(p.get_x() + p.get_width() / 2))
        r, g = p.get_facecolor()[:2]
        rising = g > r
        lo, hi = wick.get(i, (p.get_y(), p.get_y() + p.get_height()))
        H.append(hi)
        L.append(lo)
        C.append(p.get_y() + p.get_height() if rising else p.get_y())
        up.append(rising)
    return body, np.array(H), np.array(L), np.array(C), up


def swings(H, L, w=3):
    out = []
    for i in range(w, len(H) - w):
        if H[i] == H[i - w:i + w + 1].max():
            out.append((i, H[i], 1))
        if L[i] == L[i - w:i + w + 1].min():
            out.append((i, L[i], -1))
    return out


class Labels:
    """نوشته‌ها روی هم نیفتند"""
    def __init__(self, ax, unit):
        self.ax, self.unit, self.used = ax, unit, []

    def put(self, x, y, text, size=10.5, ha="right", side=1):
        if any(abs(y - b) < 1.3 * self.unit and abs(x - a) < 16 for a, b in self.used):
            return
        self.used.append((x, y))
        self.ax.text(x, y + side * .25 * self.unit, text, fontsize=size, weight="bold", style="italic", color=INK,
                     ha=ha, va="bottom" if side > 0 else "top", zorder=15, clip_on=True)


def arrow(ax, x0, x1, y, head=True, ls="-"):
    ax.annotate("", (x1, y), (x0, y), zorder=7, annotation_clip=True,
                arrowprops=dict(arrowstyle="->" if head else "-", color=INK, lw=1.05, ls=ls, shrinkA=0, shrinkB=0))


def structure(ax, H, L, C, start, right, bias, parts):
    """خطوط ساختار: نقدینگی، شکست، جاروب، سطح کلیدی و نقدینگی مقابل"""
    n = len(C)
    unit = max(H[start:].max() - L[start:].min(), 1e-9) / 38
    lab = Labels(ax, unit)
    pv = [p for p in swings(H, L) if p[0] >= start - 25]
    live, swept, broken = [], [], []
    for i, y, s in pv:
        over = np.where((H[i + 1:] - y if s > 0 else y - L[i + 1:]) > 0)[0]
        if not len(over):
            live.append((i, y, s))
            continue
        j = i + 1 + int(over[0])
        if (C[j] - y) * s <= 0:
            swept.append((i, y, s, j))
        elif j - i > 4:
            broken.append((i, y, s, j))
    price = C[-1]

    key = None                                   # سطحی که بیشترین برخورد را دارد
    for i, y, s in pv:
        touches = sum(abs(q[1] - y) < unit for q in pv)
        if touches >= 2 and (key is None or touches > key[0]):
            key = (touches, i, y)
    if key and "key" in parts:
        arrow(ax, max(key[1], start - 1), n + 6, key[2])
        lab.put(n + 5, key[2], "-Key Lvl", 12)

    above = sorted((p for p in live if p[2] > 0 and p[1] > price), key=lambda p: p[1])
    below = sorted((p for p in live if p[2] < 0 and p[1] < price), key=lambda p: -p[1])
    for group, name in ((above, "-Buy-side Liq"), (below, "-Sell-side Liq")):
        for i, y, s in group[:3] if "liq" in parts else []:
            arrow(ax, max(i, start - 1), n + 3, y, head=False)
            lab.put(n + 2, y, name, 9.5, side=s)
    for i, y, s, j in (swept[-4:] if "sweep" in parts else []):
        arrow(ax, max(i, start - 1), min(j + 6, right), y, head=False, ls=(0, (1, 3)))
        if j >= start:
            ax.scatter(j, H[j] if s > 0 else L[j], s=150, color=PINK, alpha=.85, zorder=6)
            lab.put(j + 1, H[j] if s > 0 else L[j], "-Liq Sweep", 10, "left", s)
    for i, y, s, j in ([b for b in broken if b[3] >= start][-4:] if "bos" in parts else []):
        arrow(ax, max(i, start - 1), j, y, head=False)
        lab.put((max(i, start) + j) / 2, y, "BOS", 9, "center", s)
    if swept and "sweep" in parts:
        i, y, s, j = swept[-1]
        lab.put(max(i, start) + 1, y, "-L/S", 11, "left", -s)

    pool = (above if bias > 0 else below) if bias else []
    if pool and "opp" in parts:
        i, y, s = pool[0]
        arrow(ax, max(i, start - 1), right - 1, y)
        ax.scatter(max(i, start), y, s=22, color=INK, zorder=8)
        lab.put(right - 2, y, "Opposing Liquidity", 13, side=-bias)
        ax.annotate("This is the opposing\ndraw on liquidity", (max(i, start), y), (n - 14, y + bias * 4.2 * unit),
                    ha="center", va="center", fontsize=10, weight="bold", color=INK, zorder=16,
                    bbox=dict(boxstyle="round,pad=.6", fc="white", ec="#d0d0d0"),
                    arrowprops=dict(arrowstyle="-", color=INK, lw=.9))
    return [y for _, y, _ in above[:1] + below[:1]]


def dark_on_white(color, fill=False):
    r, g, b, a = to_rgba(color)
    if a == 0:
        return (r, g, b, a)
    sat, lum = max(r, g, b) - min(r, g, b), .299 * r + .587 * g + .114 * b
    if sat < .2:
        if fill:
            return (r, g, b, a) if lum > .85 else to_rgba("#8a8d93", min(a, .18))
        return to_rgba(INK, a) if lum < .4 or lum > .75 else to_rgba(GREY, a)
    if not fill and lum > .55:
        k = .55 / lum
        return (r * k, g * k, b * k, a)
    return (r, g, b, a)


def render(fig, path, symbol, tf, key, save):
    main = max(fig.axes, key=lambda a: a.get_position().height)
    body, H, L, C, up = candle_data(main)
    n, price = len(C), C[-1]
    liquidity = key in ("htf", "ltf", "ict")
    sign = -1 if price < 0 else 1
    for group in (fig.texts, fig.lines, fig.patches, fig.artists):
        for art in list(group):
            art.remove()
    for ax in fig.axes:
        ax.set_facecolor("white")
        ax.grid(False)
        ax.tick_params(colors=INK, labelsize=10, length=0)
        for name, s in ax.spines.items():
            s.set_visible(name == "bottom" and ax is not main)
            s.set_color("#d8d8d8")
        for t in list(ax.texts):
            raw = t.get_text()
            if t.get_gid() == "footer" or t.get_fontsize() > 40 or re.fullmatch(r"-?[\d,]+(\.\d+)?", raw) and hasattr(t, "xyann"):
                t.remove()
            elif "no clear" in raw.lower():
                t.remove()
        for line in ax.lines:
            line.set_color(dark_on_white(line.get_color()))
            line.set_path_effects([])
            if line.get_linewidth() > 1.6:
                line.set_linewidth(1.3)
        for col in ax.collections:
            if col.get_zorder() == 3 and isinstance(col, LineCollection):
                col.set_color(INK)
            elif isinstance(col, LineCollection):
                col.set_color([dark_on_white(c) for c in col.get_colors()])
        for p in ax.patches:
            if p in body:
                i = body.index(p)
                p.set_facecolor("white" if up[i] else INK)
                p.set_edgecolor(INK)
                p.set_linewidth(1)
            else:
                p.set_facecolor(dark_on_white(p.get_facecolor(), True))
                p.set_edgecolor(dark_on_white(p.get_edgecolor()))
        if ax.get_legend():
            ax.get_legend().get_frame().set_visible(False)
            for t in ax.get_legend().get_texts():
                t.set_color(INK)
    for t in fig.findobj(Text):
        if t.get_bbox_patch() is not None:
            t.set_bbox(None)
        t.set_color(dark_on_white(t.get_color()))
        arrow_ = getattr(t, "arrow_patch", None)
        if arrow_ is not None:
            arrow_.set_color(INK)

    start = 0 if key in WIDE or liquidity else max(n - 62, 0)
    bias = getattr(fig, "_bias", 0)
    left, right = main.get_xlim()
    if not liquidity:
        right = n + max(22, int((n - start) * .34))
        low, high = main.get_ylim()
        unit = max(H[start:].max() - L[start:].min(), 1e-9) / 30
        for art in [a for a in main.lines if a.get_gid() == "path"]:
            art.remove()                            # مسیر مشترک حذف می‌شود
        extra = structure(main, H, L, C, start, right, bias, PARTS.get(key, set()))
        extras(main, key, H, L, C, start, unit, swings)
        draw_path(main, key, body, price, bias, unit, n)
        for t in main.texts:                        # برچسب‌های بیرون از زوم به داخل قاب بیایند
            if not hasattr(t, "xyann") and t.get_transform() == main.transData:
                x, y = t.get_position()
                if x < start:
                    t.set_position((start, y))
                    t.set_ha("left")
        ys = [L[start:].min(), H[start:].max(), *extra]
        for line in main.lines:                     # مسیر پیش‌بینی هم داخل قاب بماند
            if line.get_gid() == "path":
                ys += list(line.get_ydata())
        pad = (max(ys) - min(ys)) * .09
        main.set_xlim(start - 1.5, right)
        main.set_ylim(min(ys) - pad, max(ys) + pad)

    boxes = [a.get_position() for a in fig.axes]
    low, high = min(b.y0 for b in boxes), max(b.y1 for b in boxes)
    scale = (.905 - .045) / (high - low)
    fig.set_size_inches(7.2, 11.4)
    for ax, b in zip(fig.axes, boxes):
        ax.set_position([.02, .045 + (b.y0 - low) * scale, .855, b.height * scale])
    value = sign * price
    digits = 5 if abs(value) < 10 else 2
    main.annotate(f"{symbol}  {value:,.{digits}f}" if False else f"{value:,.{digits}f}", (1, price), (3, 0),
                  xycoords=("axes fraction", "data"), textcoords="offset points", va="center", fontsize=10,
                  color="white", weight="bold", annotation_clip=False, zorder=20,
                  bbox=dict(boxstyle="square,pad=.3", fc=INK, ec="none"))
    main.axhline(price, color=INK, lw=.8, ls=(0, (1, 4)))
    fig.patch.set_facecolor("white")
    fig.text(.035, .965, f"{symbol} · {tf}", fontsize=21, color=INK)
    fig.text(.035, .937, NAMES[key], fontsize=13, weight="bold", style="italic", color=INK)
    fig.text(.965, .965, CHANNEL, ha="right", fontsize=11, color=GREY)
    import studio
    fig.text(.965, .012, (studio.STAMP or "") + " · Not financial advice", ha="right", fontsize=8, color=GREY)
    save(fig, path, dpi=200, facecolor="white")


def install():
    original = Figure.savefig
    fx.PLAIN = True

    def savefig(fig, path, *args, **kwargs):
        if not hasattr(fig, "_meta"):
            return original(fig, path, *args, **kwargs)
        symbol, tf, _ = fig._meta
        key = str(path).split("chart_")[-1][:-4]
        render(fig, path, symbol, tf, key, original)

    Figure.savefig = savefig


if __name__ == "__main__":
    import studio
    import real_data
    studio.install = install
    real_data.render_files(sys.argv[1:])
