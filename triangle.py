# -*- coding: utf-8 -*-
"""مثلث قائم‌الزاویه: یک ضلع افقی و ضلع دیگر شیب‌دار؛ جهت فقط بعد از شکست با کلوز"""
import numpy as np
from matplotlib.patches import Polygon
from pro_chart import pivots
from more_styles import T, canvas, candles, tag, finish, view


def find_triangle(v, atr):
    """ضلع‌ها باید حداقل دو برخورد داشته باشند و کلوزها داخلشان بمانند"""
    n = len(v)
    pv = pivots(v, 3)
    for end in range(n, n - 13, -1):                   # پایان ساختار؛ بعد از آن ممکن است شکست باشد
        for length in range(80, 23, -4):
            a = end - length
            if a < 0:
                continue
            for flat_kind, other, s in (("H", "L", 1), ("L", "H", -1)):
                f = [p for p in pv if p[1] == flat_kind and a <= p[0] < end]
                o = [p for p in pv if p[1] == other and a <= p[0] < end]
                if len(f) < 2 or len(o) < 2:
                    continue
                level = max(p[2] for p in f) if s > 0 else min(p[2] for p in f)
                touches = [p for p in f if abs(p[2] - level) < .7 * atr]
                if len(touches) < 2 or touches[-1][0] - touches[0][0] < 8:
                    continue
                x = [p[0] for p in o]
                m, c = np.polyfit(x, [p[2] for p in o], 1)
                if m * s <= 0 or max(abs(m * p[0] + c - p[2]) for p in o) > .8 * atr:
                    continue
                x0 = min(touches[0][0], o[0][0])
                gap0, gap1 = (level - (m * x0 + c)) * s, (level - (m * (end - 1) + c)) * s
                if gap0 < 3 * atr or not 0 <= gap1 < .65 * gap0:
                    continue
                inside = v.close.iloc[x0:end - 2]
                line = m * np.arange(x0, end - 2) + c
                if ((inside - level) * s > .4 * atr).any() or ((inside - line) * s < -.6 * atr).any():
                    continue
                return dict(s=s, level=level, m=m, c=c, x0=x0, end=end, touches=touches, other=o)
    return None


def triangle(df, symbol, tf, demo, path):
    t = T("#ffffff", "#111111", "#eeeeee", "#1d3557", "#e63946")
    v = view(df, 110)
    n, atr, price = len(v), v.atr.iat[-1], v.close.iat[-1]
    fig, (ax,) = canvas(t, "Right triangle", symbol, tf, demo)
    candles(ax, v)
    g = find_triangle(v, atr)
    side, name, status = 0, "No right triangle now", "-"
    if g:
        s, level, m, c, x0 = g["s"], g["level"], g["m"], g["c"], g["x0"]
        name = "Ascending Triangle" if s > 0 else "Descending Triangle"
        line = lambda x: m * x + c
        ax.add_patch(Polygon([(x0, level), (x0, line(x0)), (g["end"] - 1, line(g["end"] - 1)), (g["end"] - 1, level)],
                             fc="#8a8d93", alpha=.12, ec="none"))
        ax.plot([x0, n + 8], [level, level], color="#111111", lw=1.5)
        ax.plot([x0, g["end"] + 2], [line(x0), line(g["end"] + 2)], color="#111111", lw=1.5)
        ax.plot([x0, x0], [line(x0), level], color="#111111", lw=1, ls="--")
        for p in g["touches"] + g["other"]:
            ax.plot(p[0], p[2], "o", ms=6, mfc="white", mec="#111111")
        tag(ax, x0, level + s * 1.2 * atr, name, "#111111")
        broke = (price - level) * s > 0
        side = s if broke else 0
        status = "Broken by close" if broke else f"Waiting for close beyond {level:,.0f}"
    finish(fig, ax, t, v, side, [("Pattern", name), ("Status", status), ("Flat side", f"{g['level']:,.0f}" if g else "-")], path)
    return side
