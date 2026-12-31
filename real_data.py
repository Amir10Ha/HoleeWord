# -*- coding: utf-8 -*-
"""همهٔ سبک‌ها از فایل‌های کندل یک‌دقیقه‌ای بایننس؛ همیشه آخرین لحظهٔ داده (بدون انتخاب دستی)"""
import os
import studio
from from_csv import load, resample, liquidity
from pro_chart import add_indicators
import pandas as pd
from triangle import triangle
import chart_styles as cs, more_styles, dtm_styles, last_styles


def render_files(files):
    studio.install()
    m1 = pd.concat([load(f) for f in sorted(files)]).drop_duplicates("time").sort_values("time").reset_index(drop=True)
    symbol = os.path.basename(files[0]).split("-")[0]
    studio.STAMP = f"Binance data · {m1.time.iat[0]:%d %b} – {m1.time.iat[-1]:%d %b %Y %H:%M} UTC"
    m15 = add_indicators(resample(m1, "15min"))
    styles = {"smc": cs.smc, "classic": cs.classic, "triangle": triangle,
              **more_styles.STYLES, **dtm_styles.STYLES, **last_styles.STYLES}
    for name, fn in styles.items():
        tf, df = ("1m", add_indicators(m1)) if name == "sp2l" else ("15m", m15)
        fn(df, symbol, tf, False, f"chart_{name}.png")
        print("ساخته شد:", name, tf)
    found = liquidity(m1, symbol)
    print("liquidity:", found or "ستاپ پیدا نشد")
