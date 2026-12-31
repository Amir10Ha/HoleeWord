# -*- coding: utf-8 -*-
"""
ساخت تصویر تحلیلی حرفه‌ای از داده‌ی کندل
نصب:   pip install pandas numpy matplotlib requests
اجرا:  python pro_chart.py BTCUSDT 1h      (داده‌ی زنده‌ی بایننس)
        python pro_chart.py --demo          (داده‌ی ساختگی برای تست)
"""
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch

# نام کانال خود را اینجا بگذارید
CHANNEL = "@YourChannel"

# رنگ‌ها
BG, GRID, TXT, MUTED = "#0b0f19", "#1a2233", "#e6edf7", "#7d8aa5"
UP, DOWN, GOLD, BLUE, PURPLE = "#16c79a", "#f6465d", "#f0b90b", "#3b82f6", "#a78bfa"


# ---------- داده ----------
def load_binance(symbol, interval, limit=400):
    """دریافت کندل از API عمومی بایننس؛ کندل باز (ناتمام) حذف می‌شود"""
    import requests
    r = requests.get("https://api.binance.com/api/v3/klines",
                     params={"symbol": symbol, "interval": interval, "limit": limit}, timeout=15)
    r.raise_for_status()
    df = pd.DataFrame(r.json()).iloc[:-1, :6]
    df.columns = ["time", "open", "high", "low", "close", "volume"]
    df["time"] = pd.to_datetime(df["time"], unit="ms")
    return df.astype({c: float for c in df.columns[1:]}).reset_index(drop=True)


def demo_data(n=400, seed=7):
    """داده‌ی ساختگی برای نمایش الگوها (واقعی نیست)"""
    rng = np.random.default_rng(seed)
    x = [0, 120, 230, 305, 318, 326, 340, 344, 352, 357, 365, 369, 376, 380, 386, 390, 394, n - 1]
    y = [56000, 59500, 58200, 60800, 62400, 61900, 66900, 65300, 65900, 64100, 64900, 63300, 64000, 62500, 64300, 64100, 65700, 66050]
    close = np.interp(np.arange(n), x, y) + rng.normal(0, 170, n)
    open_ = np.r_[close[0], close[:-1]]
    high = np.maximum(open_, close) + rng.gamma(1.5, 90, n)
    low = np.minimum(open_, close) - rng.gamma(1.5, 90, n)
    low[380] -= 450
    vol = rng.gamma(4, 220, n) * (1 + np.abs(close - open_) / 250)
    return pd.DataFrame({"time": pd.date_range("2026-01-01", periods=n, freq="h"),
                         "open": open_, "high": high, "low": low, "close": close, "volume": vol})


# ---------- اندیکاتورها و ساختار بازار ----------
def add_indicators(df):
    for p in (20, 50, 200):
        df[f"ema{p}"] = df.close.ewm(span=p, adjust=False).mean()
    d = df.close.diff()
    gain = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    df["rsi"] = 100 - 100 / (1 + gain / loss)
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    df["atr"] = tr.ewm(alpha=1 / 14, adjust=False).mean()
    return df


def pivots(df, w=5):
    """نقاط چرخش سقف (H) و کف (L) به صورت یک‌درمیان"""
    out = []
    for i in range(w, len(df) - w):
        for kind, col, fn in (("H", "high", max), ("L", "low", min)):
            v = df[col].iat[i]
            if v == fn(df[col].iloc[i - w:i + w + 1]):
                if out and out[-1][1] == kind:
                    if fn(v, out[-1][2]) == v:
                        out[-1] = (i, kind, v)
                else:
                    out.append((i, kind, v))
    return out


def breaks(df, pv, w=5):
    """شکست ساختار: BOS ادامه‌ی روند و CHoCH تغییر روند"""
    events, trend, used = [], 0, set()
    for i in range(len(df)):
        for kind, side in (("H", 1), ("L", -1)):
            prev = [p for p in pv if p[1] == kind and p[0] + w < i]
            if prev and prev[-1][0] not in used and (df.close.iat[i] - prev[-1][2]) * side > 0:
                used.add(prev[-1][0])
                events.append((prev[-1][0], i, prev[-1][2], side, "BOS" if trend in (0, side) else "CHoCH"))
                trend = side
    return events


def order_blocks(df, events):
    """آخرین کندل مخالف قبل از شکست، به شرطی که هنوز باطل نشده باشد"""
    obs = []
    for start, end, _, side, _ in events:
        for j in range(end - 1, max(start - 1, end - 20), -1):
            if (df.close.iat[j] - df.open.iat[j]) * side < 0:
                lo, hi = df.low.iat[j], df.high.iat[j]
                after = df.close.iloc[end:]
                if not ((after < lo).any() if side == 1 else (after > hi).any()):
                    obs.append((j, lo, hi, side))
                break
    return obs


def fair_value_gaps(df):
    """شکاف‌های قیمتی پر نشده"""
    gaps = []
    for i in range(2, len(df)):
        for side, lo, hi in ((1, df.high.iat[i - 2], df.low.iat[i]), (-1, df.high.iat[i], df.low.iat[i - 2])):
            if hi - lo > 0.35 * df.atr.iat[i]:
                rest = df.iloc[i + 1:]
                filled = (rest.low <= lo).any() if side == 1 else (rest.high >= hi).any()
                if not filled:
                    gaps.append((i - 1, lo, hi, side))
    return gaps


# ---------- رسم ----------
def find_channel(view, side, look=65, skip=7):
    """کانال اصلاحی خلاف روند، از آخرین قله (یا دره) تا پیش از کندل‌های شکست"""
    n = len(view)
    part = view.iloc[n - look:]
    start = int(part.high.idxmax() if side == 1 else part.low.idxmin())
    end = n - skip
    if end - start < 15:
        return None
    x = np.arange(start, end)
    slope = np.polyfit(x, view.close.iloc[start:end], 1)[0]
    if slope * side >= 0:
        return None
    base = slope * np.arange(n)
    top = (view.high - base).iloc[start:end].max()
    bot = (view.low - base).iloc[start:end].min()
    return start, base + top, base + bot


def draw(df, symbol="BTCUSDT", interval="1H", path="chart.png", bars=95, demo=False):
    df = add_indicators(df.copy())
    view = df.iloc[-bars:].reset_index(drop=True)
    n, right = len(view), len(view) + 30
    price, atr = view.close.iat[-1], view.atr.iat[-1]
    pv = pivots(view, 4)
    events = breaks(view, pv, 4)
    side = 1 if view.ema50.iat[-1] >= view.ema200.iat[-1] else -1
    col = UP if side == 1 else DOWN

    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TXT})
    fig = plt.figure(figsize=(10.8, 10.8), dpi=150, facecolor=BG)
    ax = fig.add_axes([0.035, 0.215, 0.855, 0.665], facecolor=BG)
    ax.yaxis.tick_right()
    ax.tick_params(colors=MUTED, labelsize=8.5, length=0)
    ax.set_xticks([])
    ax.tick_params(labelright=False)
    ax.grid(axis="y", color=GRID, lw=0.5, alpha=0.6)
    for s in ax.spines.values():
        s.set_visible(False)

    def pill(x, y, text, c, filled=False, size=8.5, ha="center"):
        ax.text(x, y, text, ha=ha, va="center", fontsize=size, weight="bold", zorder=12,
                color=BG if filled else c,
                bbox=dict(boxstyle="round,pad=0.35", fc=c if filled else BG, ec=c, lw=1))

    # کندل‌ها
    for i, r in enumerate(view.itertuples()):
        c = UP if r.close >= r.open else DOWN
        ax.vlines(i, r.low, r.high, color=c, lw=1.1, zorder=4)
        ax.add_patch(Rectangle((i - 0.34, min(r.open, r.close)), 0.68,
                               max(abs(r.close - r.open), atr * 0.03), fc=c, ec="none", zorder=5))
    # حجم، کم‌رنگ در پایین همان نمودار
    vax = ax.inset_axes([0, 0, 1, 0.11], sharex=ax)
    vax.bar(range(n), view.volume, color=np.where(view.close >= view.open, UP, DOWN), alpha=0.28, width=0.68)
    vax.axis("off")
    ax.plot(view.ema50, color=GOLD, lw=1.3, alpha=0.6, zorder=3)

    # ناحیه‌ی تقاضا یا عرضه پشت آخرین نقطه‌ی چرخش
    swings = [p for p in pv if p[1] == ("L" if side == 1 else "H")]
    if swings:
        j, _, v = swings[-1]
        lo, hi = sorted([v, v + side * 1.1 * atr])
        ax.add_patch(Rectangle((j - 2, lo), right - j - 6, hi - lo, fc=col, ec=col, alpha=0.16, lw=1.2))
        ax.text(right - 9, (lo + hi) / 2, "DEMAND ZONE" if side == 1 else "SUPPLY ZONE",
                color=col, fontsize=8.5, weight="bold", ha="right", va="center")
    # جمع‌کردن نقدینگی: عبور از چرخش قبلی و برگشت سریع
    for (i0, _, v0), (j, _, v) in reversed(list(zip(swings, swings[1:]))):
        if (v0 - v) * side > 0 and ((view.close.iloc[j:j + 7] - v0) * side > 0).any():
            ax.hlines(v0, i0, j + 3, color=TXT, lw=0.9, ls=":", zorder=6)
            ax.annotate("LIQUIDITY SWEEP", (j, v), (j - 15, v - side * 1.8 * atr), color=GOLD,
                        fontsize=9, weight="bold", ha="center", va="center", zorder=12,
                        arrowprops=dict(arrowstyle="->", color=GOLD, lw=1.3))
            break

    # کانال اصلاحی و نقاط برخورد
    ch = find_channel(view, side)
    broke = False
    if ch:
        s, top, bot = ch
        xs = np.arange(s, n + 3)
        ax.fill_between(xs, bot[s:s + len(xs)] if len(bot) >= s + len(xs) else np.polyval(np.polyfit(range(n), bot, 1), xs),
                        np.polyval(np.polyfit(range(n), top, 1), xs), color=BLUE, alpha=0.07, zorder=1)
        for line in (top, bot):
            ax.plot(xs, np.polyval(np.polyfit(range(n), line, 1), xs), color=BLUE, lw=2, zorder=6)
        ax.plot(xs, np.polyval(np.polyfit(range(n), (top + bot) / 2, 1), xs), color=BLUE, lw=0.8, ls="--", alpha=0.6)
        edge, field = (top, "high") if side == 1 else (bot, "low")
        touches, prev = [], -9
        for i in range(s, n - 14):
            if abs(view[field].iat[i] - edge[i]) < 0.45 * atr and i - prev > 7:
                prev = i
                touches.append(i)
        if len(touches) > 1:
            for num, i in enumerate(touches, 1):
                pill(i, edge[i] + side * 0.9 * atr, str(num), BLUE, size=8)
        broke = bool((price - edge[n - 1]) * side > 0)
        if broke:
            k = next(i for i in range(n - 7, n) if (view.close.iat[i] - edge[i]) * side > 0)
            ax.scatter(k, edge[k], s=330, fc="none", ec=GOLD, lw=2, zorder=11)
            pill(k - 9, edge[k] + side * 2.2 * atr, "BREAKOUT", GOLD, True, 9)

    # سقف و کف اصلی به صورت سطح
    part = view.iloc[:n - 3]
    level = part.high.max() if side == 1 else part.low.min()
    origin = int(part.high.idxmax() if side == 1 else part.low.idxmin())
    ax.hlines(level, origin, right - 6, color=PURPLE, lw=1.3, ls=(0, (6, 3)))
    ax.text((origin + n) / 2 + 6, level + side * 0.45 * atr,
            "MAIN RESISTANCE / LIQUIDITY" if side == 1 else "MAIN SUPPORT / LIQUIDITY",
            color=PURPLE, fontsize=8.5, weight="bold", ha="center", va="center")

    # فقط آخرین شکست ساختار
    if events and not broke:
        a, b, lv, sd, name = events[-1]
        ax.hlines(lv, a, b, color=TXT, lw=1, ls="--", zorder=6)
        ax.text((a + b) / 2, lv + sd * 0.35 * atr, name, fontsize=8, ha="center", va="center", weight="bold")

    # جعبه‌ی ریسک به ریوارد و مسیر سناریو
    stop = (swings[-1][2] - side * 0.3 * atr) if swings else price - side * 2 * atr
    risk = float(np.clip((price - stop) * side, 1.2 * atr, 3.5 * atr))
    stop = price - side * risk
    t1, t2 = price + side * 1.5 * risk, price + side * 2.5 * risk
    x0, x1 = n + 1, right - 6
    for a_, b_, c in ((price, t2, UP), (price, stop, DOWN)):
        ax.add_patch(Rectangle((x0, min(a_, b_)), x1 - x0, abs(b_ - a_), fc=c, ec=c, alpha=0.14, lw=1))
    for y, c, name in ((t2, UP, "TARGET 2"), (t1, UP, "TARGET 1"), (price, BLUE, "ENTRY"), (stop, DOWN, "STOP")):
        ax.hlines(y, x0, x1, color=c, lw=1.5)
        pill(x1 + 0.8, y, f"{name}\n{y:,.0f}" if y > 100 else f"{name}\n{y:.5g}", c, True, 7.5, "left")
    px = [n - 1, n + 5, n + 10, n + 15, x1 - 1]
    py = [price, price - side * 0.45 * risk, t1, price + side * 0.8 * risk, t2]
    ax.plot(px[:-1], py[:-1], color=TXT, lw=1.8, zorder=9)
    ax.annotate("", (px[-1], py[-1]), (px[-2], py[-2]), zorder=9,
                arrowprops=dict(arrowstyle="-|>", color=TXT, lw=1.8, shrinkA=0, shrinkB=0, mutation_scale=18))

    ax.set_xlim(-2, right + 1)
    ax.set_ylim(min(view.low.min(), stop, t2) - 2.5 * atr, max(view.high.max(), stop, t2) + 1.5 * atr)
    ax.text(0.4, 0.55, CHANNEL, transform=ax.transAxes, ha="center", fontsize=40, color=TXT, alpha=0.05, weight="bold")

    # سربرگ
    fig.text(0.04, 0.945, symbol, fontsize=27, weight="bold")
    fig.text(0.04, 0.905, f"{interval.upper()} chart  •  Price action analysis", fontsize=11, color=MUTED)
    fig.text(0.955, 0.945, "BULLISH SETUP" if side == 1 else "BEARISH SETUP", ha="right", fontsize=14,
             weight="bold", color=BG, bbox=dict(boxstyle="round,pad=0.55", fc=col, ec="none"))
    fig.text(0.955, 0.905, "R:R  1 : 2.5", ha="right", fontsize=11, color=MUTED)

    # خلاصه‌ی تحلیل، فقط بر اساس آنچه واقعاً دیده شده
    notes = [f"Higher-timeframe bias: EMA50 {'above' if side == 1 else 'below'} EMA200"]
    if ch:
        notes.append("Corrective channel " + ("broken: momentum is back with the trend" if broke
                                               else "still intact: wait for a confirmed break"))
    else:
        notes.append("No clean corrective channel on this window")
    notes.append(f"Setup is invalid on a candle close {'below' if side == 1 else 'above'} {stop:,.6g}")
    fig.add_artist(FancyBboxPatch((0.04, 0.055), 0.915, 0.13, boxstyle="round,pad=0,rounding_size=0.012",
                                  fc="#121a2b", ec=GRID, transform=fig.transFigure))
    fig.text(0.06, 0.158, "ANALYSIS", color=GOLD, fontsize=11, weight="bold")
    for i, t in enumerate(notes):
        fig.text(0.06, 0.128 - i * 0.027, "▸  " + t, fontsize=10.5)
    fig.text(0.04, 0.022, ("DEMO DATA  •  " if demo else "") + "Educational, not financial advice",
             color=MUTED, fontsize=8.5)
    fig.text(0.955, 0.022, CHANNEL, ha="right", color=GOLD, fontsize=11, weight="bold")
    fig.savefig(path, facecolor=BG)
    plt.close(fig)
    return path


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] == "--demo":
        draw(demo_data(), demo=True)
    else:
        sym, tf = args[0].upper(), args[1] if len(args) > 1 else "1h"
        draw(load_binance(sym, tf), sym, tf)
    print("تصویر در chart.png ذخیره شد")
