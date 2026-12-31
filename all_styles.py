# -*- coding: utf-8 -*-
"""همهٔ سبک‌های جدید با یک دستور:  python all_styles.py BTCUSDT 4h"""
import sys
from pro_chart import load_binance, add_indicators
import more_styles, dtm_styles, last_styles

if __name__ == "__main__":
    symbol, tf = sys.argv[1].upper(), sys.argv[2]
    df = add_indicators(load_binance(symbol, tf, 1000))
    for module in (more_styles, dtm_styles, last_styles):
        for name, fn in module.STYLES.items():
            fn(df, symbol, tf, False, f"chart_{name}.png")
            print("ساخته شد:", name)
