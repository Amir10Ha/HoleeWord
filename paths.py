# -*- coding: utf-8 -*-
"""هر سبک: خطوط اختصاصی خودش و شکل مسیر متناسب با منطقش"""
import numpy as np
from matplotlib.patches import Rectangle

INK, GREY = "#0b0b0b", "#8a8d93"
# از لایهٔ ساختار فقط چیزی که همان سبک استفاده می‌کند
PARTS = {"smc": {"bos", "sweep", "liq", "opp"}, "classic": {"key"}, "fibonacci": {"key"}, "supply_demand": {"bos"},
         "breakout": {"key"}, "harmonic": set(), "dtm_oc": {"sweep"}, "wyckoff": {"sweep"}, "rtm": {"bos", "key"}}
SHAPE = {"smc": "retest", "classic": "waves", "triangle": "measured", "fibonacci": "retest", "pivot_points": "steps",
         "supply_demand": "retest", "ichimoku": "two_leg", "moving_average": "waves", "rsi": "curve", "macd": "waves",
         "bollinger": "band", "trend": "channel", "breakout": "retest", "mean_reversion": "settle", "sp2l": "two_leg",
         "dtm_miracle": "curve", "dtm_trt": "retest", "dtm_oc": "direct", "dtm_ma": "waves", "dtm_cloud": "retest",
         "wyckoff": "steps", "elliott": "abc", "rtm": "retest", "classic_patterns": "measured",
         "harmonic": "waves", "ict": "retest"}


def via_level(ax, body, price, bias, unit):
    """سطحی از خودِ نمودار در خلاف جهت که قیمت می‌تواند اول آن را تست کند"""
    levels = []
    for p in ax.patches:
        if p not in body and isinstance(p, Rectangle) and p.get_width() > 3:
            levels += [p.get_y(), p.get_y() + p.get_height()]
    for line in ax.lines:
        y = np.asarray(line.get_ydata(), dtype=float)
        y = y[~np.isnan(y)]
        if len(y) > 1 and line.get_gid() != "path":
            levels.append(y[-1])
    against = [v for v in levels if 1.5 * unit < (v - price) * -bias < 9 * unit]
    return min(against, key=lambda v: abs(v - price)) if against else price - bias * 3 * unit


def points(shape, price, via, goal, n):
    d = goal - price
    f = lambda t, v: (n - 1 + t, price + d * v)
    return {"retest": [f(0, 0), (n + 5, via), f(9, .28), f(12, .12), f(20, 1)],
            "waves": [f(0, 0), f(4, .35), f(7, .18), f(12, .65), f(15, .48), f(20, 1)],
            "abc": [f(0, 0), f(7, .62), f(12, .25), f(20, 1)],
            "steps": [f(0, 0), f(5, .34), f(10, .34), f(14, .68), f(17, .68), f(20, 1)],
            "two_leg": [f(0, 0), (n + 3, via), f(14, 1)],
            "measured": [f(0, 0), (n + 4, via), f(20, 1)],
            "channel": [f(0, 0), f(4, -.12), f(9, .45), f(13, .33), f(20, 1)],
            "band": [f(0, 0), (n + 5, via), f(18, .95), f(21, .8)],
            "settle": [f(0, 0), f(10, 1.05), f(14, .9), f(20, 1)],
            "curve": [f(0, 0), f(6, -.2), f(11, .15), f(15, .6), f(20, 1)],
            "direct": [f(0, 0), f(20, 1)]}[shape]


def draw_path(ax, key, body, price, bias, unit, n):
    """مسیر متفاوت برای هر سبک؛ بدون جهت روشن فقط دو سطح تصمیم"""
    if not bias:
        for s, word in ((1, "above"), (-1, "below")):
            y = price + s * 2.5 * unit
            ax.plot([n - 8, n + 18], [y, y], color=GREY, lw=1, ls="--", gid="path")
            ax.text(n + 18, y, f"Wait: close {word} {abs(y):,.0f}", ha="right", va="bottom" if s > 0 else "top",
                    fontsize=9, style="italic", weight="bold", color=INK)
        return
    via = via_level(ax, body, price, bias, unit)
    goal = price + bias * 7 * unit
    pts = points(SHAPE[key], price, via, goal, n)
    smooth = SHAPE[key] in ("curve", "settle", "band")
    xs, ys = [], []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        u = np.linspace(0, 1, 30)
        xs += list(x0 + (x1 - x0) * u)
        ys += list(y0 + (y1 - y0) * ((1 - np.cos(np.pi * u)) / 2 if smooth else u))
    ax.plot(xs, ys, color=INK, lw=1.5, ls=(0, (1.2, 2.2)), zorder=11, gid="path")
    ax.annotate("", (xs[-1], ys[-1]), (xs[-4], ys[-4]), arrowprops=dict(arrowstyle="->", color=INK, lw=1.3))


def extras(ax, key, H, L, C, start, unit, swings):
    """خطوط اضافه‌ای که فقط مال همان سبک‌اند"""
    n = len(C)
    pv = [p for p in swings(H, L) if p[0] >= start]

    def note(x, y, text):
        ax.text(x, y, text, fontsize=8.5, style="italic", weight="bold", color=INK, va="bottom", clip_on=True)

    if key in ("rsi", "macd", "dtm_miracle"):                 # خط قله‌ها و دره‌ها برای مقایسه با اندیکاتور
        for s, name in ((1, "Swing highs"), (-1, "Swing lows")):
            p = [q for q in pv if q[2] == s][-3:]
            if len(p) > 1:
                ax.plot([q[0] for q in p], [q[1] for q in p], color=INK, lw=1.1, marker="o", ms=4, mfc="white")
                note(p[0][0], p[0][1], name)
    elif key == "trend":
        for i, y, s in pv:
            ax.plot(i, y, "o", ms=6, mfc="white", mec=INK)
            note(i, y, "H" if s > 0 else "L")
    elif key == "mean_reversion":
        mean = np.convolve(C, np.ones(50) / 50, "valid")[-1]
        sd = C[-50:].std()
        for k in (-2, -1, 1, 2):
            ax.plot([n - 25, n + 20], [mean + k * sd] * 2, color=GREY, lw=.9, ls="--")
            note(n - 25, mean + k * sd, f"{k:+d} sigma")
    elif key in ("bollinger", "moving_average", "ichimoku", "dtm_ma", "dtm_cloud"):
        for y, name in ((H[-40:].max(), "40-bar high"), (L[-40:].min(), "40-bar low")):
            ax.plot([n - 40, n + 20], [y, y], color=INK, lw=.9)
            note(n + 9, y, name)
    elif key == "pivot_points":
        flat = sorted({float(l.get_ydata()[0]) for l in ax.lines if len(l.get_ydata()) == 2
                       and l.get_ydata()[0] == l.get_ydata()[1]})
        for a, b in zip(flat, flat[1:]):
            ax.axhline((a + b) / 2, color=GREY, lw=.7, ls=(0, (2, 4)))
            note(start, (a + b) / 2, "mid")
