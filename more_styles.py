# -*- coding: utf-8 -*-
"""
۱۱ سبک تحلیلی (بدون حد ضرر و حد سود؛ فقط ناحیه، خط و جهت احتمالی)
  python more_styles.py --demo 15m            همه‌ی سبک‌ها
  python more_styles.py BTCUSDT 1m rsi        یک سبک با داده‌ی زنده
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from pro_chart import load_binance, add_indicators, pivots
from liquidity_chart import direction
from fx import two_way, pill, ink_on, glow
from chart_styles import demo as knot_demo
from horizon import horizon

CHANNEL = "@YourChannel"
UP, DN = "#089981", "#f23645"


def T(bg, fg, grid, accent, alt):
    return dict(bg=bg, fg=fg, grid=grid, a=accent, b=alt)


def canvas(t, name, symbol, tf, demo, sub=False):
    fig = plt.figure(figsize=(7.2, 9), dpi=200, facecolor=t["bg"])
    fig._symbol = symbol
    fig._meta = (symbol, tf, demo)
    fig.text(.05, .965, symbol, fontsize=17, weight="bold", color=t["fg"])
    fig.text(.05, .937, name, fontsize=11, color=t["a"], weight="bold")
    fig.text(.95, .965, f"{horizon(tf).upper()} · {tf}", ha="right", fontsize=11, weight="bold", color=t["bg"],
             bbox=dict(boxstyle="round,pad=.45", fc=t["a"], ec="none"))
    fig.text(.95, .937, CHANNEL, ha="right", fontsize=9, color=t["fg"], alpha=.6)
    fig.text(.95, .012, ("DEMO DATA · " if demo else "") + "For education only",
             ha="right", fontsize=7.5, color=t["fg"], alpha=.55)
    ax = fig.add_axes([.04, .33 if sub else .17, .83, .59 if sub else .75])
    axes = [ax] + ([fig.add_axes([.04, .17, .83, .145], sharex=ax)] if sub else [])
    for a in axes:
        a.set_facecolor(t["bg"])
        a.yaxis.tick_right()
        a.tick_params(length=0, labelsize=8.5, colors=t["fg"], labelbottom=False)
        a.grid(color=t["grid"], lw=.7)
        a.set_axisbelow(True)
        for s in a.spines.values():
            s.set_color(t["grid"])
    return fig, axes


def candles(ax, v, up=UP, dn=DN):
    for i, r in enumerate(v.itertuples()):
        c = up if r.close >= r.open else dn
        ax.vlines(i, r.low, r.high, color=c, lw=.9, zorder=3)
        ax.add_patch(Rectangle((i - .33, min(r.open, r.close)), .66,
                               max(abs(r.close - r.open), (r.high - r.low) * .03), fc=c, ec=c, zorder=4))


def tag(ax, x, y, text, c, ha="left", size=8.5):
    ax.text(x, y, text, color=ink_on(c), fontsize=size - 1, weight="bold", ha=ha, va="center", zorder=10, clip_on=True,
            bbox=pill(c))


def finish(fig, ax, t, v, side, facts, path, level=None, extra=()):
    """فلش جهت، محدوده‌ی محور و جدول «چرا» زیر نمودار"""
    n, price, atr = len(v), v.close.iat[-1], v.atr.iat[-1]
    fig._facts = facts
    ys = [v.low.min(), v.high.max(), *extra]
    if side:
        far = price + side * 4 * atr
        end = level if level is not None and 2 * atr < (level - price) * side < 6 * atr else far
        direction(ax, n - .5, price, n + 20, end)
        ys.append(end)
    else:
        two_way(ax, n - .5, price, n + 20, 3 * atr)
        ys += [price + 3.4 * atr, price - 3.4 * atr]
    pad = (max(ys) - min(ys)) * .13
    ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.set_xlim(-2, n + 24)
    ax.axhline(price, color=t["fg"], lw=.7, ls=":", alpha=.6)
    ax.annotate(f"{price:,.6g}", (1, price), (4, 0), xycoords=("axes fraction", "data"), textcoords="offset points",
                va="center", fontsize=8.5, weight="bold", color=t["bg"], zorder=14, annotation_clip=False,
                bbox=dict(boxstyle="square,pad=.3", fc=t["fg"], ec="none"))
    ax.text(.5, .5, fig._symbol, transform=ax.transAxes, ha="center", va="center", fontsize=54,
            weight="bold", color=t["fg"], alpha=.045, zorder=0)
    fig.add_artist(Rectangle((.05, .926), .9, .0016, transform=fig.transFigure, color=t["a"], alpha=.55))
    for line in ax.lines:                      # درخشش ملایم روی خطوط اصلی تحلیل
        if line.get_linewidth() >= 1.2 and not line.get_path_effects():
            line.set_path_effects(glow(line.get_color(), line.get_linewidth()))
    for k, (key, val) in enumerate(facts):
        y = .125 - k * .029
        fig.text(.05, y, key, fontsize=9.5, color=t["fg"], alpha=.65)
        fig.text(.95, y, val, fontsize=9.5, color=t["fg"], weight="bold", ha="right")
    fig.savefig(path, facecolor=t["bg"])
    plt.close(fig)


def view(df, bars=110):
    return df.iloc[-bars:].reset_index(drop=True)


def word(s, up="Bullish", dn="Bearish", flat="Neutral"):
    return up if s > 0 else dn if s < 0 else flat


def sign(x, dead=0.0):
    return 1 if x > dead else -1 if x < -dead else 0


# ---------- ۱: فیبوناچی ----------
def fibonacci(df, symbol, tf, demo, path):
    t = T("#fbf6ea", "#3b2f1c", "#eee3c8", "#b7791f", "#8c6d46")
    v = view(df)
    fig, (ax,) = canvas(t, "Fibonacci · retracement & extension", symbol, tf, demo)
    candles(ax, v, "#2f855a", "#9b2c2c")
    i, j = sorted((int(v.low.idxmin()), int(v.high.idxmax())))
    side = 1 if v.high.idxmax() > v.low.idxmin() else -1
    a, b = (v.low.iat[i], v.high.iat[j]) if side == 1 else (v.high.iat[i], v.low.iat[j])
    lv = {r: b - (b - a) * r for r in (0, .236, .382, .5, .618, .786, 1)}
    for r, p in lv.items():
        ax.hlines(p, i, len(v) + 22, color=t["a"], lw=.9)
        tag(ax, len(v) + 22, p, f"{r:g}", t["b"], "right", 8)
    ax.axhspan(*sorted((lv[.5], lv[.618])), color="#d69e2e", alpha=.25)
    ax.plot([i, j], [a, b], color=t["b"], ls="--", lw=1.2)
    ext = b + (b - a) * .272
    ax.axhline(ext, color=t["a"], ls="-.", lw=1)
    tag(ax, 1, ext, "1.272 extension", t["a"])
    depth = (b - v.close.iat[-1]) / (b - a)
    if depth > .786:
        side = 0
    finish(fig, ax, t, v, side, [("Swing", word(side, "Up leg", "Down leg", "Leg broken")),
                                 ("Retraced", f"{depth:.0%}"), ("Golden zone", f"{lv[.618]:,.6g} – {lv[.5]:,.6g}")],
           path, b, [a, b])


# ---------- ۲: پیوت ----------
def pivot_points(df, symbol, tf, demo, path):
    t = T("#0d1b2a", "#e0e7f1", "#1b2c42", "#4cc9f0", "#f4a261")
    v = view(df)
    rule = {"Scalp": "1h", "Intraday": "1D", "Swing": "1W", "Position": "MS"}[horizon(tf)]
    p = df.set_index("time").resample(rule).agg({"high": "max", "low": "min", "close": "last"}).dropna().iloc[-2]
    P = (p.high + p.low + p.close) / 3
    rng = p.high - p.low
    lv = {"R2": P + rng, "R1": 2 * P - p.low, "P": P, "S1": 2 * P - p.high, "S2": P - rng}
    fig, (ax,) = canvas(t, "Pivot points · previous period levels", symbol, tf, demo)
    candles(ax, v)
    price, atr = v.close.iat[-1], v.atr.iat[-1]
    for k, y in lv.items():
        c = "#ffffff" if k == "P" else t["b"] if k[0] == "R" else t["a"]
        ax.axhline(y, color=c, lw=1.4 if k == "P" else 1, ls="-" if k == "P" else "--")
        tag(ax, 0, y, f"{k}  {y:,.6g}", c)
    side = sign(price - P, .25 * atr)
    ahead = [y for y in lv.values() if (y - price) * side > 2 * atr]
    finish(fig, ax, t, v, side, [("Position vs pivot", word(side, "Above", "Below", "At pivot")),
                                 ("Previous range", f"{rng:,.6g}"), ("Central pivot", f"{P:,.6g}")],
           path, min(ahead, key=lambda y: y * side) if ahead else None,
           [y for y in lv.values() if abs(y - price) < 15 * atr])


# ---------- ۳: عرضه و تقاضا ----------
def supply_demand(df, symbol, tf, demo, path):
    t = T("#ffffff", "#1f2933", "#eef0f4", "#7b2cbf", "#f77f00")
    v = view(df, 130)
    fig, (ax,) = canvas(t, "Supply & Demand · fresh zones", symbol, tf, demo)
    candles(ax, v)
    n, zones = len(v), []
    for i in range(1, n - 5):
        atr = v.atr.iat[i]
        move = v.close.iat[i + 5] - v.close.iat[i]
        base = v.iloc[i]
        if abs(move) > 1.8 * atr and abs(base.close - base.open) < 1.0 * atr:
            s = sign(move)
            after = v.close.iloc[i + 6:]
            broken = (after < base.low).any() if s > 0 else (after > base.high).any()
            if not broken and all(abs(base.low - z[1]) > 2 * atr for z in zones):
                zones.append((i, base.low, base.high, s))
    price = v.close.iat[-1]
    zones = sorted(zones, key=lambda z: abs(z[1] - price))[:4]
    for i, lo, hi, s in zones:
        c = "#2a9d8f" if s > 0 else "#e76f51"
        ax.add_patch(Rectangle((i, lo), n + 22 - i, hi - lo, fc=c, alpha=.28, ec=c, lw=1.2))
        tag(ax, i, hi, "DEMAND" if s > 0 else "SUPPLY", c)
    side = zones[0][3] if zones else 0
    finish(fig, ax, t, v, side, [("Fresh zones", str(len(zones))),
                                 ("Nearest zone", word(side, "Demand", "Supply", "None")),
                                 ("Reading", word(side, "Buyers defend below", "Sellers defend above", "Waiting"))], path)


# ---------- ۴: ایچیموکو ----------
def ichimoku(df, symbol, tf, demo, path):
    t = T("#f7f9fc", "#22223b", "#e6eaf2", "#3a56b0", "#c0392b")
    mid = lambda p: (df.high.rolling(p).max() + df.low.rolling(p).min()) / 2
    ten, kij = mid(9), mid(26)
    A, B = (ten + kij) / 2, mid(52)
    n = 100
    v = view(df, n)
    fig, (ax,) = canvas(t, "Ichimoku · Kumo cloud", symbol, tf, demo)
    candles(ax, v)
    x = np.arange(n + 26)
    a, b = A.iloc[-n - 26:].values, B.iloc[-n - 26:].values
    for cond, c in ((a >= b, UP), (a < b, DN)):
        ax.fill_between(x, a, b, where=cond, color=c, alpha=.18, interpolate=True)
    ax.plot(x, a, color=UP, lw=.9)
    ax.plot(x, b, color=DN, lw=.9)
    ax.plot(range(n), ten.iloc[-n:], color=t["b"], lw=1.2, label="Tenkan")
    ax.plot(range(n), kij.iloc[-n:], color=t["a"], lw=1.6, label="Kijun")
    ax.plot(range(n - 26), v.close.iloc[26:], color="#8e8e93", lw=1, label="Chikou")
    ax.legend(loc="upper left", frameon=False, fontsize=8)
    price = v.close.iat[-1]
    top, bot = max(A.iat[-27], B.iat[-27]), min(A.iat[-27], B.iat[-27])
    cloud = 1 if price > top else -1 if price < bot else 0
    cross = sign(ten.iat[-1] - kij.iat[-1])
    side = cloud if cloud == cross else 0
    finish(fig, ax, t, v, side, [("Price vs cloud", word(cloud, "Above", "Below", "Inside")),
                                 ("Tenkan / Kijun", word(cross)),
                                 ("Future cloud", word(sign(A.iat[-1] - B.iat[-1])))],
           path, extra=list(a[~np.isnan(a)]) + list(b[~np.isnan(b)]))


# ---------- ۵: میانگین متحرک ----------
def moving_average(df, symbol, tf, demo, path):
    t = T("#101014", "#eaeaea", "#1f1f27", "#ffd166", "#06d6a0")
    v = view(df)
    fig, (ax,) = canvas(t, "Moving averages · EMA ribbon", symbol, tf, demo)
    candles(ax, v)
    spans = (8, 13, 21, 34, 55, 89)
    for p, c in zip(spans, plt.cm.plasma(np.linspace(.15, .95, len(spans)))):
        ax.plot(df.close.ewm(span=p, adjust=False).mean().iloc[-len(v):].values, color=c, lw=1.1, label=f"EMA {p}")
    ax.plot(v.ema200, color="white", lw=2, ls="--", label="EMA 200")
    ax.legend(loc="upper left", frameon=False, fontsize=7.5, labelcolor=t["fg"], ncol=4)
    last = [df.close.ewm(span=p, adjust=False).mean().iat[-1] for p in spans]
    order = 1 if last == sorted(last, reverse=True) else -1 if last == sorted(last) else 0
    big = sign(v.close.iat[-1] - v.ema200.iat[-1])
    side = order if order == big else 0
    finish(fig, ax, t, v, side, [("Ribbon", word(order, "Stacked up", "Stacked down", "Tangled")),
                                 ("Price vs EMA 200", word(big, "Above", "Below")),
                                 ("EMA 21 slope", word(sign(v.ema20.iat[-1] - v.ema20.iat[-10]), "Rising", "Falling"))], path)


# ---------- ۶: RSI و واگرایی ----------
def rsi(df, symbol, tf, demo, path):
    t = T("#160f29", "#e9e3ff", "#2a2046", "#c77dff", "#ffd60a")
    v = view(df)
    fig, (ax, s) = canvas(t, "RSI · momentum & divergence", symbol, tf, demo, sub=True)
    candles(ax, v)
    s.plot(v.rsi, color=t["a"], lw=1.4)
    for y in (30, 50, 70):
        s.axhline(y, color=t["fg"], lw=.6, ls="--", alpha=.4)
    s.axhspan(30, 70, color=t["a"], alpha=.08)
    s.set_ylim(0, 100)
    div, hidden, pv = 0, False, pivots(v, 4)
    for kind, d in (("L", 1), ("H", -1)):
        p = [q for q in pv if q[1] == kind][-2:]
        if len(p) < 2 or p[1][0] <= len(v) - 30:
            continue
        price_move = (p[1][2] - p[0][2]) * d
        rsi_move = (v.rsi.iat[p[1][0]] - v.rsi.iat[p[0][0]]) * d
        if price_move * rsi_move < 0:            # معمولی: بازگشت ؛ مخفی: ادامهٔ روند
            div, hidden = d, price_move > 0
            ax.plot([p[0][0], p[1][0]], [p[0][2], p[1][2]], color=t["b"], lw=2, zorder=6)
            s.plot([p[0][0], p[1][0]], v.rsi.iloc[[p[0][0], p[1][0]]], color=t["b"], lw=2)
    now = v.rsi.iat[-1]
    side = div or sign(now - 50, 5)
    finish(fig, ax, t, v, side, [("RSI 14", f"{now:.1f}"),
                                 ("Zone", "Overbought" if now > 70 else "Oversold" if now < 30 else "Mid range"),
                                 ("Divergence", ("Hidden " if hidden else "Regular ") + word(div) if div else "None")], path)


# ---------- ۷: MACD ----------
def macd(df, symbol, tf, demo, path):
    t = T("#04121f", "#d9ecff", "#0f2539", "#00b4d8", "#ff9f1c")
    line = df.close.ewm(span=12, adjust=False).mean() - df.close.ewm(span=26, adjust=False).mean()
    sig = line.ewm(span=9, adjust=False).mean()
    v = view(df)
    m, g = line.iloc[-len(v):].values, sig.iloc[-len(v):].values
    h = m - g
    fig, (ax, s) = canvas(t, "MACD · momentum shifts", symbol, tf, demo, sub=True)
    candles(ax, v)
    s.bar(range(len(v)), h, color=np.where(h >= 0, UP, DN), alpha=.7)
    s.plot(m, color=t["a"], lw=1.3)
    s.plot(g, color=t["b"], lw=1.3)
    s.axhline(0, color=t["fg"], lw=.6, alpha=.5)
    cross = [i for i in range(1, len(v)) if (h[i] >= 0) != (h[i - 1] >= 0)]
    for i in cross[-4:]:
        ax.axvline(i, color=UP if h[i] >= 0 else DN, lw=.8, ls=":", alpha=.8)
        s.scatter(i, m[i], s=45, color="white", zorder=5)
    side = sign(h[-1]) if sign(h[-1] - h[-4]) == sign(h[-1]) else 0
    finish(fig, ax, t, v, side, [("MACD vs signal", word(sign(h[-1]), "Above", "Below")),
                                 ("Histogram", "Expanding" if abs(h[-1]) > abs(h[-4]) else "Fading"),
                                 ("Zero line", word(sign(m[-1]), "Above", "Below"))], path)


# ---------- ۸: بولینگر ----------
def bollinger(df, symbol, tf, demo, path):
    t = T("#eef6ff", "#102a43", "#dbe9f6", "#1d70b8", "#d64545")
    basis, sd = df.close.rolling(20).mean(), df.close.rolling(20).std()
    width = 4 * sd / basis * 100
    v = view(df)
    n = len(v)
    mid, d = basis.iloc[-n:].values, sd.iloc[-n:].values
    fig, (ax, s) = canvas(t, "Bollinger Bands · volatility", symbol, tf, demo, sub=True)
    for k, al in ((2, .12), (1, .14)):
        ax.fill_between(range(n), mid - k * d, mid + k * d, color=t["a"], alpha=al)
        ax.plot(mid + k * d, color=t["a"], lw=.8)
        ax.plot(mid - k * d, color=t["a"], lw=.8)
    ax.plot(mid, color=t["b"], lw=1.2)
    candles(ax, v)
    w = width.iloc[-n:].values
    s.plot(w, color=t["a"], lw=1.3)
    s.fill_between(range(n), w, color=t["a"], alpha=.2)
    rank = (width.iloc[-n:] < width.iat[-1]).mean()
    pb = (v.close.iat[-1] - (mid[-1] - 2 * d[-1])) / (4 * d[-1])
    side = 0 if rank < .2 else sign(pb - .5, .15)
    finish(fig, ax, t, v, side, [("Volatility", "Squeeze" if rank < .2 else "Expanded" if rank > .8 else "Normal"),
                                 ("%B position", f"{pb:.2f}"), ("Band width", f"{w[-1]:.2f}%")],
           path, extra=list(mid + 2 * d) + list(mid - 2 * d))


# ---------- ۹: روندی ----------
def trend(df, symbol, tf, demo, path):
    t = T("#08130d", "#dcf5e3", "#12261a", "#52b788", "#ffb703")
    v = view(df)
    n = len(v)
    x = np.arange(n + 16)
    slope, c0 = np.polyfit(x[:n], v.close, 1)
    sd = np.std(v.close - (c0 + slope * x[:n]))
    r2 = np.corrcoef(x[:n], v.close)[0, 1] ** 2
    fig, (ax,) = canvas(t, "Trend following · regression channel", symbol, tf, demo)
    candles(ax, v)
    base = c0 + slope * x
    for k, al in ((2, .09), (1, .13)):
        ax.fill_between(x, base - k * sd, base + k * sd, color=t["a"], alpha=al)
    for k, ls in ((-2, "-"), (0, "--"), (2, "-")):
        ax.plot(x, base + k * sd, color=t["a"], lw=1.1, ls=ls)
    ax.plot(v.ema50, color=t["b"], lw=1.4)
    side = sign(slope) if r2 > .3 else 0
    finish(fig, ax, t, v, side, [("Trend", word(side, "Up", "Down", "Sideways")), ("Trend quality (R²)", f"{r2:.2f}"),
                                 ("Channel position", f"{(v.close.iat[-1] - base[n - 1]) / sd:+.1f} σ")],
           path, extra=list(base - 2 * sd) + list(base + 2 * sd))


# ---------- ۱۰: شکست ----------
def breakout(df, symbol, tf, demo, path):
    t = T("#000000", "#f5f5f5", "#1a1a1a", "#ffd60a", "#8d99ae")
    v = view(df)
    n, look, recent = len(v), 40, 6
    box = v.iloc[n - look - recent:n - recent]
    hi, lo, price = box.high.max(), box.low.min(), v.close.iat[-1]
    side = 1 if price > hi else -1 if price < lo else 0
    fig, (ax, s) = canvas(t, "Breakout · range & volume", symbol, tf, demo, sub=True)
    candles(ax, v)
    ax.add_patch(Rectangle((n - look - recent, lo), look, hi - lo, fc=t["a"], alpha=.1, ec=t["a"], lw=1.3))
    for y, name in ((hi, "Range high"), (lo, "Range low")):
        ax.hlines(y, n - look - recent, n + 22, color=t["a"], lw=1, ls="--")
        tag(ax, n - look - recent, y, name, t["a"])
    avg = v.volume.rolling(20, min_periods=1).mean()
    s.bar(range(n), v.volume, color=np.where(v.volume > 1.5 * avg, t["a"], t["b"]))
    s.plot(avg, color="white", lw=1)
    ratio = v.volume.iloc[-recent:].max() / avg.iat[-recent - 1]
    finish(fig, ax, t, v, side, [("State", word(side, "Broke above", "Broke below", "Inside range")),
                                 ("Peak volume", f"{ratio:.1f}× average"), ("Range height", f"{hi - lo:,.6g}")],
           path, extra=[hi, lo])


# ---------- ۱۱: بازگشت به میانگین ----------
def mean_reversion(df, symbol, tf, demo, path):
    t = T("#f9f4f5", "#3d2c3f", "#efe3e8", "#9d4edd", "#e5383b")
    mean, sd = df.close.rolling(50).mean(), df.close.rolling(50).std()
    v = view(df)
    n = len(v)
    z = ((df.close - mean) / sd).iloc[-n:].values
    fig, (ax, s) = canvas(t, "Mean reversion · distance from average", symbol, tf, demo, sub=True)
    candles(ax, v)
    m = mean.iloc[-n:].values
    ax.plot(m, color=t["a"], lw=2)
    tag(ax, 0, m[0], "50-period mean", t["a"])
    s.plot(z, color=t["a"], lw=1.3)
    for y in (-2, 0, 2):
        s.axhline(y, color=t["b"] if y else t["fg"], lw=.8, ls="--")
    s.fill_between(range(n), z, 2, where=z > 2, color=t["b"], alpha=.4)
    s.fill_between(range(n), z, -2, where=z < -2, color=t["b"], alpha=.4)
    side = -sign(z[-1], 1.5)
    finish(fig, ax, t, v, side, [("Z-score", f"{z[-1]:+.2f}"),
                                 ("Stretch", "Extreme" if abs(z[-1]) > 2 else "High" if abs(z[-1]) > 1.5 else "Normal"),
                                 ("Mean", f"{m[-1]:,.6g}")], path, m[-1])


# ---------- ۱۲: SP2L (پورصمدی): اسپایک، دو لگ، لول ----------
def find_spike(v, ema):
    """آخرین اسپایک معتبر: سه کندل پرقدرت هم‌جهت با P-Gap و هم‌جهت با EMA 60"""
    for k in range(len(v) - 1, max(len(v) - 45, 2), -1):
        three, atr = v.iloc[k - 2:k + 1], v.atr.iat[k - 3]
        for s in (1, -1):
            body = (three.close - three.open) * s
            rng = three.high - three.low
            gap = v.low.iat[k] - v.high.iat[k - 2] if s > 0 else v.low.iat[k - 2] - v.high.iat[k]
            if (body > .6 * rng).all() and body.sum() > 2 * atr and gap > 0 and (v.close.iat[k] - ema[k]) * s > 0:
                end = k
                while end + 1 < len(v) and (v.close.iat[end + 1] - v.open.iat[end + 1]) * s > 0 and \
                        (v.low.iat[end + 1] >= v.low.iat[end] if s > 0 else v.high.iat[end + 1] <= v.high.iat[end]):
                    end += 1
                return k - 2, end, s
    return None


def sp2l(df, symbol, tf, demo, path):
    t = T("#111418", "#f1f3f5", "#20262d", "#f4c430", "#4dabf7")
    v = view(df, 90)
    n = len(v)
    ema = df.close.ewm(span=60, adjust=False).mean().iloc[-n:].values
    fig, (ax,) = canvas(t, "SP2L · Spike – 2 Leg – Level", symbol, tf, demo)
    candles(ax, v)
    ax.plot(ema, color=t["b"], lw=1.4)
    tag(ax, 0, ema[0], "EMA 60", t["b"])
    found, side, state, gap_text = find_spike(v, ema), 0, "No valid spike", "-"
    if found:
        a, e, s = found
        lo, hi = v.low.iloc[a:e + 1].min(), v.high.iloc[a:e + 1].max()
        ax.add_patch(Rectangle((a - .5, lo), e - a + 1, hi - lo, fc=t["a"], alpha=.10, ec=t["a"], lw=1.2))
        tag(ax, a, hi, "SPIKE · leg 1", t["a"], "right")
        g0, g1 = (v.high.iat[a], v.low.iat[a + 2]) if s > 0 else (v.high.iat[a + 2], v.low.iat[a])
        ax.add_patch(Rectangle((a, g0), n + 3 - a, g1 - g0, fc="#845ef7", alpha=.35, ec="none"))
        tag(ax, n + 4, g0, "P-Gap", "#b197fc")
        level = v.low.iat[e] if s > 0 else v.high.iat[e]
        ax.hlines(level, e, n + 22, color="white", lw=1.3, ls="--")
        tag(ax, n + 22, level, "Level", "white", "right")
        origin = v.low.iat[a] if s > 0 else v.high.iat[a]
        after = v.iloc[e + 1:]
        touched = ((after.low <= level) if s > 0 else (after.high >= level)).values
        failed = ((after.close - origin) * s < 0).any()
        side, state = s, "Spike done, waiting for pullback"
        if touched.any():
            j = e + 1 + int(touched.argmax())
            ax.scatter(j, level, s=150, facecolor="none", edgecolor=t["a"], lw=2, zorder=8)
            extreme = hi if s > 0 else lo
            second = ((v.close.iloc[j + 1:] - extreme) * s > 0).any()
            state = "Second leg extended" if second else "Pullback reached the level"
        if failed:
            side, state = 0, "Structure invalidated"
        gap_text = f"{min(g0, g1):,.6g} – {max(g0, g1):,.6g}"
    finish(fig, ax, t, v, side, [("Stage", state), ("Spike direction", word(found[2] if found else 0, "Up", "Down", "-")),
                                 ("P-Gap", gap_text)], path)


STYLES = {f.__name__: f for f in (fibonacci, pivot_points, supply_demand, ichimoku, moving_average, rsi,
                                  macd, bollinger, trend, breakout, mean_reversion, sp2l)}

if __name__ == "__main__":
    a = sys.argv[1:]
    is_demo = not a or a[0] == "--demo"
    symbol = "BTCUSDT" if is_demo else a[0].upper()
    tf = a[1] if len(a) > 1 else "1h"
    if is_demo:
        df = knot_demo([(300, 56000), (200, 59000), (140, 57800), (100, 61500), (80, 60200), (55, 64200),
                        (40, 62600), (22, 65600), (10, 64300), (0, 65900)])
        freq = {"m": "min", "h": "h", "d": "D", "w": "W"}[tf[-1].lower()]
        df["time"] = pd.date_range("2026-01-01", periods=len(df), freq=tf[:-1] + freq)
    else:
        df = load_binance(symbol, tf, 1000)
    df = add_indicators(df)
    for name in a[2:] or STYLES:
        STYLES[name](df, symbol, tf, is_demo, f"chart_{name}.png")
        print("ساخته شد:", name)
