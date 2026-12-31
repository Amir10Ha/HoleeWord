# -*- coding: utf-8 -*-
"""بازه‌ی معامله فقط از روی تایم‌فریم تعیین می‌شود؛ سبک تحلیل مستقل از آن است"""
def horizon(tf):
    n, u = int(tf[:-1]), tf[-1]
    minutes = n * {"m": 1, "h": 60, "H": 60, "d": 1440, "D": 1440, "w": 10080, "W": 10080, "M": 43200}[u]
    if minutes <= 5:
        return "Scalp"
    if minutes <= 60:
        return "Intraday"
    if minutes < 1440:
        return "Swing"
    return "Position"
