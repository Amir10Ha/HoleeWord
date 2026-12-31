# -*- coding: utf-8 -*-
"""
نسخهٔ استودیو: همان منطق سبک‌ها، با قاب و طراحی جدید
  python studio.py --files BTCUSDT-1m-*.zip        دادهٔ واقعی از فایل‌های بایننس
  python studio.py BTCUSDT 4h              همهٔ سبک‌ها
  python studio.py BTCUSDT 1h rsi wyckoff  چند سبک
  python studio.py --demo 4h
"""
import io
import re
import sys
from matplotlib import font_manager
from matplotlib.colors import to_rgba, to_rgb
from matplotlib.collections import LineCollection
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from matplotlib.text import Text
from PIL import Image, ImageDraw, ImageFont

CHANNEL = "@YourChannel"
STAMP = ""          # زمان آخرین کندل داده
BG, PANEL, CARD, EDGE, INK, MUTE = "#070a12", "#0d1321", "#121a2b", "#222d45", "#eef2fa", "#8592ad"
UP, DN, FLAT = "#19d3a2", "#ff4d6d", "#8a94a6"

INFO = {  # نام فارسی، توضیح یک‌خطی، رنگ
    "smc": ("Smart Money Concepts", "Structure, order block, imbalance", "#a78bfa"),
    "classic": ("Price Action", "Trendlines, support and resistance", "#38bdf8"),
    "triangle": ("Right Triangle", "Flat side and break", "#c084fc"),
    "liquidity": ("Liquidity Sweep", "Sweep and opposing liquidity", "#f472b6"),
    "fibonacci": ("Fibonacci", "Retracement and extension", "#f5b942"),
    "pivot_points": ("Pivot Points", "Previous period levels", "#4cc9f0"),
    "supply_demand": ("Supply & Demand", "Fresh zones", "#fb923c"),
    "ichimoku": ("Ichimoku", "Cloud and balance lines", "#60a5fa"),
    "moving_average": ("Moving Averages", "EMA ribbon and EMA 200", "#ffd166"),
    "rsi": ("RSI", "Momentum and divergence", "#c77dff"),
    "macd": ("MACD", "Momentum shifts", "#22d3ee"),
    "bollinger": ("Bollinger Bands", "Volatility and squeeze", "#5b9dff"),
    "trend": ("Trend Following", "Regression channel", "#52d68a"),
    "breakout": ("Breakout", "Range and volume", "#ffd60a"),
    "mean_reversion": ("Mean Reversion", "Distance from the average", "#b77cff"),
    "sp2l": ("SP2L · Poursamadi", "Spike, 2 legs, level", "#f4c430"),
    "dtm_miracle": ("DTM · Miracle Score", "Fib, candle and divergence confluence", "#8b5cf6"),
    "dtm_trt": ("DTM · Test & Retest", "Break and return", "#00bcd4"),
    "dtm_oc": ("DTM · Original + Catalyst", "Pin bar and marubozu", "#ff7a2f"),
    "dtm_ma": ("DTM · MA Cross", "First cross after reset", "#ff9800"),
    "dtm_cloud": ("DTM · Cloud Test", "Kumo exit and retest", "#4dabf7"),
    "wyckoff": ("Wyckoff", "Phases and events", "#e0a458"),
    "elliott": ("Elliott Wave", "Rule-checked count", "#818cf8"),
    "rtm": ("RTM", "Bases, fresh zones, QM", "#00f5d4"),
    "classic_patterns": ("Classic Patterns", "H&S, double, flag, triangle", "#f87171"),
}

def clean(value):
    return re.sub(r"✓ 1", "✓", re.sub(r"–\s+0", "✗", str(value)))


def old_facts(key, notes, tf):
    """کارت‌های سبک‌های قدیمی از روی متن توضیح خودشان"""
    joined = " ".join(notes)
    move = "Up" if "move: up" in joined else "Down" if "move: down" in joined else "Unclear"
    if key == "smc":
        return [("Last structure break", "Bullish" if "break: bullish" in joined else "Bearish"),
                ("Higher range position", "Premium" if "premium half" in joined else "Discount"), ("Expected move", move)]
    if key == "classic":
        touches = next((m[1] for m in (re.search(r"(\d+) touches", x) for x in notes) if m), None)
        line = next((x for x in notes if "line" in x), "")
        return [("Trendline", ("Rising support" if "Rising" in line else "Resistance") if line else "None valid"),
                ("Level touches", touches or "-"), ("Expected move", move)]
    if key == "harmonic":
        hit = re.search(r"(Bullish|Bearish) (\w+) completed", joined)
        return [("Pattern", hit[2] if hit else "None"), ("Point D", "Completed" if hit else "-"), ("Expected move", move)]
    return [("Liquidity", "Swept"), ("Next draw", "Opposing side"), ("Timeframe", tf)]


# ---------- بازرنگ‌آمیزی نمودار ----------
def recolor(color, fill=False):
    r, g, b, a = to_rgba(color)
    lum, sat = .299 * r + .587 * g + .114 * b, max(r, g, b) - min(r, g, b)
    if a == 0:
        return (r, g, b, a)
    if sat < .2:
        if lum < .4:
            return to_rgba(INK, a)
        if lum > .8 and fill:
            return to_rgba(CARD, a)
        return (r, g, b, a) if lum > .8 else to_rgba(MUTE, a)
    if lum < .36:                                  # رنگ تیره روی زمینهٔ تیره
        return (r + (1 - r) * .4, g + (1 - g) * .4, b + (1 - b) * .4, a)
    return (r, g, b, a)


def saturated(color):
    r, g, b, a = to_rgba(color)
    return a > 0 and max(r, g, b) - min(r, g, b) > .25


def restyle(fig):
    for group in (fig.texts, fig.lines, fig.patches, fig.artists):
        for art in list(group):
            art.remove()
    for ax in fig.axes:
        for t in list(ax.texts):
            if t.get_gid() == "footer" or (t.get_fontsize() > 40):   # کادر قدیمی و واترمارک
                t.remove()
        ax.set_facecolor(PANEL)
        ax.grid(color="#1a2338", lw=.6)
        ax.tick_params(colors=MUTE, length=0)
        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.title.set_color(MUTE)
        ax._left_title.set_color(MUTE)
        for line in ax.lines:
            old = to_rgba(line.get_color())
            line.set_color(recolor(line.get_color()))
            if to_rgba(line.get_color()) != old:
                line.set_path_effects([])
            for name in ("markeredgecolor", "markerfacecolor"):
                c = getattr(line, "get_" + name)()
                if saturated(c) is False and isinstance(c, str) and c == "white":
                    getattr(line, "set_" + name)(PANEL)
        for col in list(ax.collections):
            if isinstance(col, LineCollection):
                seg = col.get_segments()
                if len(seg) == 1 and len(seg[0]) == 2 and seg[0][0][0] == seg[0][1][0] and col.get_zorder() == 3:
                    r, g, b, _ = col.get_colors()[0]
                    col.set_color(UP if g > r else DN)
                else:
                    col.set_color([recolor(c) for c in col.get_colors()])
        for p in ax.patches:
            if isinstance(p, Rectangle) and round(p.get_width(), 2) in (.66, .68):
                r, g, b, _ = p.get_facecolor()
                p.set_color(UP if g > r else DN)
            else:
                p.set_facecolor(recolor(p.get_facecolor(), fill=True))
                p.set_edgecolor(recolor(p.get_edgecolor()))
        legend = ax.get_legend()
        if legend:
            for t in legend.get_texts():
                t.set_color(INK)
    for t in fig.findobj(Text):
        box = t.get_bbox_patch()
        if box is not None:
            if not saturated(box.get_facecolor()):
                box.set_facecolor(to_rgba(CARD, .95))
                box.set_edgecolor(EDGE)
                t.set_color(INK)
        else:
            t.set_color(recolor(t.get_color()))
        arrow = getattr(t, "arrow_patch", None)
        if arrow is not None:
            arrow.set_color(recolor(arrow.get_edgecolor()))


# ---------- قاب ----------
def font(size, bold=False):
    prop = font_manager.FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal")
    return ImageFont.truetype(font_manager.findfont(prop), size)


def text(d, xy, value, size, color=INK, bold=False, anchor="la", max_width=None):
    value, f = str(value), font(size, bold)
    while max_width and size > 20 and d.textlength(value, font=f) > max_width:
        size -= 2
        f = font(size, bold)
    d.text(xy, value, font=f, fill=color, anchor=anchor)
    return d.textlength(value, font=f)


def chip(d, right, y, value, color, filled=False):
    probe = text(d, (-4000, 0), value, 38, bold=True)
    left = right - probe - 60
    d.rounded_rectangle((left, y, right, y + 78), 39, fill=color if filled else CARD, outline=color, width=3)
    text(d, ((left + right) / 2, y + 39), value, 38, "#061018" if filled else color, True, "mm")
    return left - 20


def compose(chart, m):
    W, H = 2160, 2700
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    accent = m["accent"]
    d.rectangle((0, 0, W, 14), fill=accent)
    text(d, (80, 58), m["symbol"], 90, INK, True)
    used = text(d, (80, 176), m["price"], 56)
    text(d, (110 + used, 188), m["change"], 40, DN if m["change"].startswith("-") else UP, True)
    text(d, (W - 80, 62), m["title"], 76, INK, True, "ra", 1200)
    text(d, (W - 80, 182), m["sub"], 40, MUTE, anchor="ra", max_width=1200)
    label, color = {1: ("▲  BULLISH SCENARIO", UP), -1: ("▼  BEARISH SCENARIO", DN)}.get(m["bias"], ("◆  TWO-WAY / WAIT", FLAT))
    x = chip(d, W - 80, 268, label, color, True)
    x = chip(d, x, 268, m["horizon"], accent)
    chip(d, x, 268, m["tf"], MUTE)
    d.rounded_rectangle((40, 380, W - 40, 2224), 36, fill=PANEL, outline=EDGE, width=3)
    im.paste(chart, (50, 390))
    width = (W - 80 - 2 * 30) // 3
    for k, (key, value) in enumerate(m["facts"][:3]):
        left = 40 + k * (width + 30)
        d.rounded_rectangle((left, 2256, left + width, 2556), 30, fill=CARD, outline=EDGE, width=3)
        d.rounded_rectangle((left + 40, 2256, left + 130, 2268), 6, fill=accent)
        text(d, (left + 40, 2310), key, 36, MUTE, max_width=width - 70)
        text(d, (left + 40, 2420), value, 60, INK, True, max_width=width - 70)
    text(d, (80, 2600), CHANNEL, 40, accent, True)
    note = ("Demo data" if m["demo"] else m["stamp"]) + "  ·  For education only"
    text(d, (W - 80, 2604), note, 32, MUTE, anchor="ra")
    return im


_original = Figure.savefig


def savefig(fig, path, *args, **kwargs):
    if not hasattr(fig, "_meta"):
        return _original(fig, path, *args, **kwargs)
    symbol, tf, demo = fig._meta
    key = next((k for k in sorted(INFO, key=len, reverse=True) if str(path).endswith(f"chart_{k}.png")), "liquidity")
    main = max(fig.axes, key=lambda a: a.get_position().height)
    body = [p for p in main.patches if isinstance(p, Rectangle) and round(p.get_width(), 2) in (.66, .68)]
    ends = [(p.get_y(), p.get_y() + p.get_height(), p.get_facecolor()) for p in (body[0], body[-1])]
    first = ends[0][0] if ends[0][2][1] > ends[0][2][0] else ends[0][1]      # قیمت باز شدن اولین کندل
    last = ends[1][1] if ends[1][2][1] > ends[1][2][0] else ends[1][0]       # قیمت بسته شدن آخرین کندل
    sign = -1 if last < 0 else 1
    restyle(fig)
    boxes = [a.get_position() for a in fig.axes]
    low, high = min(b.y0 for b in boxes), max(b.y1 for b in boxes)
    scale = (.95 - .05) / (high - low)
    fig.set_size_inches(6.87, 6.07)
    for ax, b in zip(fig.axes, boxes):
        ax.set_position([.025, .05 + (b.y0 - low) * scale, .855, b.height * scale])
    buf = io.BytesIO()
    _original(fig, buf, format="png", dpi=300, facecolor=PANEL)
    chart = Image.open(buf).convert("RGB").resize((2060, 1824), Image.LANCZOS)
    title, sub, accent = INFO[key]
    facts = [(clean(k), clean(v)) for k, v in fig._facts] if hasattr(fig, "_facts") \
        else old_facts(key, getattr(fig, "_notes", []), tf)
    digits = 5 if abs(last) < 10 else 2
    compose(chart, dict(title=title, sub=sub, accent=accent, symbol=symbol, tf=tf, demo=demo,
                        price=f"{sign * last:,.{digits}f}", change=f"{(last - first) / abs(first):+.2%}",
                        bias=getattr(fig, "_bias", 0), facts=facts,
                        horizon=horizon(tf).upper(), stamp=STAMP)).save(path)


from horizon import horizon


def install():
    Figure.savefig = savefig


if __name__ == "__main__":
    from pro_chart import load_binance, add_indicators
    from triangle import triangle
    import chart_styles as cs, more_styles, dtm_styles, last_styles
    a = sys.argv[1:]
    if a and a[0] == "--files":
        from real_data import render_files
        render_files(a[1:])
        sys.exit()
    install()
    is_demo = not a or a[0] == "--demo"
    symbol = "BTCUSDT" if is_demo else a[0].upper()
    tf = a[1] if len(a) > 1 else "4h"
    styles = {"smc": cs.smc, "classic": cs.classic, "triangle": triangle,
              **more_styles.STYLES, **dtm_styles.STYLES, **last_styles.STYLES}
    df = None if is_demo else add_indicators(load_binance(symbol, tf, 1000))
    for name in a[2:] or styles:
        data = df
        if is_demo:
            knots = cs.DEMOS.get(styles[name], cs.DEMOS[cs.classic])
            data = add_indicators(cs.demo(knots))
            freq = {"m": "min", "h": "h", "d": "D"}[tf[-1].lower()]
            data["time"] = __import__("pandas").date_range("2026-01-01", periods=len(data), freq=tf[:-1] + freq)
        styles[name](data, symbol, tf, is_demo, f"chart_{name}.png")
        print("ساخته شد:", name)
