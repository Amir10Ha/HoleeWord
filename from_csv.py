# -*- coding: utf-8 -*-
"""
ساخت تصویرها از فایل کندل یک‌دقیقه‌ای بایننس (zip یا csv)
  python from_csv.py BTCUSDT-1m-2026-11-10.zip
کنار liquidity_chart.py و chart_styles.py و pro_chart.py اجرا شود.
"""
import os
import sys
import pandas as pd
import liquidity_chart as lq
import chart_styles as cs
from pro_chart import add_indicators


def load(path):
    df = pd.read_csv(path, header=None).iloc[:, :6]
    df.columns = ["time", "open", "high", "low", "close", "volume"]
    if str(df.time.iat[0]).startswith("open"):          # حذف سطر عنوان
        df = df.iloc[1:]
    df = df.astype(float).reset_index(drop=True)
    unit = "us" if df.time.iat[0] > 1e14 else "ms"
    df["time"] = pd.to_datetime(df.time.astype("int64"), unit=unit)
    return df


def resample(df, rule):
    return df.set_index("time").resample(rule).agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna().reset_index()


def liquidity(m1, symbol):
    """آخرین لحظه‌ای از فایل که ستاپ معتبر داشته است"""
    for end in range(len(m1), 300, -5):
        for sgn, src in ((1, m1.iloc[:end]), (-1, lq.mirror(m1.iloc[:end]))):
            s = lq.find_setup(src, rule="15min", ratio=15)
            if s:
                fmt = "%.2f"
                lq.chart_htf(s, sgn, symbol, False, fmt, "chart_htf.png", tf="15m", tfmt="%H:%M")
                lq.chart_ltf(src, s, sgn, symbol, False, fmt, "chart_ltf.png", tf="1m")
                return m1.time.iat[end - 1]
    return None


def style(fn, df, symbol, tf):
    """عقب می‌رود تا زمانی که سبک، جهت مشخصی پیدا کند"""
    drawn, original = [], cs.direction

    def spy(*args):
        drawn.append(1)
        original(*args)

    cs.direction = spy
    try:
        for end in range(len(df), 140, -1):
            path = f"chart_{fn.__name__}.png"
            fn(df.iloc[:end].reset_index(drop=True), symbol, tf, False, path)
            if drawn:
                return df.time.iat[end - 1]
        os.remove(path)
        return None
    finally:
        cs.direction = original


if __name__ == "__main__":
    file = sys.argv[1]
    symbol = os.path.basename(file).split("-")[0]
    m1 = load(file)
    m5 = add_indicators(resample(m1, "5min"))
    print("liquidity:", liquidity(m1, symbol) or "ستاپ پیدا نشد")
    for fn in (cs.smc, cs.classic, cs.harmonic):
        print(fn.__name__ + ":", style(fn, m5, symbol, "5m") or "جهت مشخصی پیدا نشد")
