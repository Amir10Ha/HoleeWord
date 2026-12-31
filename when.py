# -*- coding: utf-8 -*-
"""
برای هر سبک آخرین باری را که «جهت» داده پیدا می‌کند و همان لحظه را می‌کشد
  python when.py BTCUSDT-1m-*.zip
"""
import os
import sys
import pandas as pd
from matplotlib.figure import Figure
import studio, tv
from from_csv import load, resample, liquidity
from pro_chart import add_indicators
from triangle import triangle
import chart_styles as cs, more_styles, dtm_styles, last_styles

m1 = pd.concat([load(f) for f in sorted(sys.argv[1:])]).drop_duplicates("time").sort_values("time").reset_index(drop=True)
symbol = os.path.basename(sys.argv[1]).split("-")[0]
m15, m1i = add_indicators(resample(m1, "15min")), add_indicators(m1)
styles = {"smc": cs.smc, "classic": cs.classic, "triangle": triangle,
          **more_styles.STYLES, **dtm_styles.STYLES, **last_styles.STYLES}
real_save, seen = Figure.savefig, [0]
probe = lambda fig, *a, **k: seen.__setitem__(0, getattr(fig, "_bias", 0))


def bias_at(fn, df, end, tf):
    seen[0] = 0
    fn(df.iloc[:end].reset_index(drop=True), symbol, tf, False, "probe.png")
    return seen[0]


moments = {}
Figure.savefig = probe
for name, fn in styles.items():
    df, tf, step, first = (m1i, "1m", 15, 600) if name == "sp2l" else (m15, "15m", 4, 150)
    ends = list(range(len(df), first - 1, -step))
    for k, end in enumerate(ends):
        side = bias_at(fn, df, end, tf)
        if side:                                   # عقب می‌رود تا شروع همین جهت
            for earlier in ends[k + 1:]:
                if bias_at(fn, df, earlier, tf) != side:
                    break
                end = earlier
            moments[name] = (end, tf, df, side)
            break
    print(name, df.time.iat[moments[name][0] - 1] if name in moments else "هیچ‌وقت", flush=True)

Figure.savefig = real_save
tv.install()
for name, (end, tf, df, side) in moments.items():
    t = df.time.iat[end - 1] + pd.Timedelta(minutes=1 if tf == "1m" else 15)   # زمان بسته‌شدن کندل
    studio.STAMP = f"Past moment: {t:%d %b %H:%M} UTC · Binance"
    styles[name](df.iloc[:end].reset_index(drop=True), symbol, tf, False, f"chart_{name}.png")
studio.STAMP = f"Past setup · {m1.time.iat[0]:%d}–{m1.time.iat[-1]:%d %b %Y} · Binance"
liquidity(m1, symbol)
