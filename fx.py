# -*- coding: utf-8 -*-
"""لایهٔ گرافیکی مشترک: مسیر سناریو، محدودهٔ احتمال و برچسب‌ها"""
import numpy as np
from matplotlib import patheffects as pe
from matplotlib.colors import to_rgb

UP, DN, FLAT = "#00a878", "#ef3e5b", "#8a94a6"
PLAIN = False          # حالت چارت دستی: مسیر نقطه‌چین سیاه


def dotted(ax, x0, y0, x1, y1, color="#0b0b0b"):
    """قلاب کوتاه در خلاف جهت و سپس حرکت منحنی، مثل رسم دستی"""
    span, move = x1 - x0, y1 - y0
    u = np.linspace(0, 1, 40)
    p = np.array([[x0 + 1, y0], [x0 + span * .42, y0 - move * .42], [x0 + span * .7, y0 + move * .05], [x0 + span * .74, y1]])
    b = np.array([(1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u ** 2 * (1 - u), u ** 3])
    x, y = b.T @ p[:, 0], b.T @ p[:, 1]
    ax.plot(x, y, color=color, lw=1.7, ls=(0, (1.2, 2.4)), zorder=11, gid="path")


def pill(color, fill=True, bg="white"):
    return dict(boxstyle="round,pad=.32,rounding_size=.6", fc=color if fill else bg, ec=color, lw=1)


def ink_on(color):
    r, g, b = to_rgb(color)
    return "#111111" if .299 * r + .587 * g + .114 * b > .62 else "white"


def glow(color, width):
    if PLAIN:
        return [pe.Normal()]
    return [pe.Stroke(linewidth=width * 3.6, foreground=color, alpha=.07),
            pe.Stroke(linewidth=width * 2.2, foreground=color, alpha=.16), pe.Normal()]


def wave(x0, y0, x1, y1, knots):
    """مسیر نرم از میان نقاط (سهم زمان، سهم حرکت)"""
    xs, ys = [], []
    for (ta, va), (tb, vb) in zip(knots, knots[1:]):
        u = np.linspace(0, 1, 30)
        xs.append(x0 + (x1 - x0) * (ta + (tb - ta) * u))
        ys.append(y0 + (y1 - y0) * (va + (vb - va) * (1 - np.cos(np.pi * u)) / 2))
    return np.concatenate(xs), np.concatenate(ys)


def direction(ax, x0, y0, x1, y1):
    """سناریوی اصلی: موج، مخروط احتمال و نشان جهت"""
    up = y1 > y0
    ax.figure._bias = 1 if up else -1
    if PLAIN:
        return dotted(ax, x0, y0, x1, y1)
    color = UP if up else DN
    knots = [(0, 0), (.16, -.14), (.46, .52), (.64, .30), (1, 1)]
    x, y = wave(x0, y0, x1, y1, knots)
    t = (x - x0) / (x1 - x0)
    spread = abs(y1 - y0) * .3 * t ** .8
    for k, alpha in ((1, .10), (.6, .12), (.28, .15)):
        ax.fill_between(x, y - spread * k, y + spread * k, color=color, alpha=alpha, lw=0, zorder=9)
    for edge in (y - spread, y + spread):
        ax.plot(x, edge, color=color, lw=.7, ls=(0, (2, 3)), alpha=.65, zorder=9)
    ax.plot(x, y, color=color, lw=2.4, solid_capstyle="round", path_effects=glow(color, 2.4), zorder=11)
    ax.annotate("", (x1, y1), (x[-5], y[-5]), zorder=12,
                arrowprops=dict(arrowstyle="-|>", color=color, lw=0, mutation_scale=28, shrinkA=0, shrinkB=0))
    for tk, vk in knots[1:-1]:
        ax.plot(x0 + (x1 - x0) * tk, y0 + (y1 - y0) * vk, "o", ms=4.5, mfc="white", mec=color, mew=1.4, zorder=12)
    for size, alpha in ((330, .12), (140, .25), (36, 1)):
        ax.scatter(x0, y0, s=size, color=color, alpha=alpha, lw=0, zorder=12)
    ax.annotate(("▲  BULLISH" if up else "▼  BEARISH") + "  SCENARIO", (x1, y1), (6, 22 if up else -22),
                textcoords="offset points", ha="right", va="center", fontsize=9.5, weight="bold",
                color="white", bbox=pill(color), zorder=13, annotation_clip=False)


def two_way(ax, x0, price, x1, reach, bg="white"):
    """بدون جهت روشن: هر دو مسیر، کم‌رنگ"""
    ax.figure._bias = 0
    if PLAIN:
        for sgn in (1, -1):
            dotted(ax, x0, price, x1, price + sgn * reach, "#8a8d93")
        return
    for sgn, color in ((1, UP), (-1, DN)):
        x, y = wave(x0, price, x1, price + sgn * reach, [(0, 0), (.3, .45), (.55, .15), (1, 1)])
        ax.plot(x, y, color=color, lw=1.5, ls=(0, (4, 3)), alpha=.75, zorder=10)
        ax.annotate("", (x1, y[-1]), (x[-5], y[-5]), zorder=10,
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=0, mutation_scale=13, alpha=.8))
    ax.scatter(x0, price, s=40, color=FLAT, zorder=12)
    ax.annotate("◆  TWO-WAY", (x1, price), (0, 0), textcoords="offset points", ha="right", va="center",
                fontsize=9, weight="bold", color="white", bbox=pill(FLAT), zorder=13)
