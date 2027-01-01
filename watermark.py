# -*- coding: utf-8 -*-
"""آیدی کانال گوشه‌ی پایین سمت چپ عکس‌ها"""
import os
import matplotlib
from PIL import Image, ImageDraw, ImageFont, ImageStat

TEXT = "t.me/QuantexAI_Trader"


def watermark(path):
    image = Image.open(path).convert("RGB")
    w, h = image.size
    font = ImageFont.truetype(os.path.join(matplotlib.get_data_path(), "fonts", "ttf", "DejaVuSans-Bold.ttf"), w // 38)
    xy = (int(w * .04), int(h * .975))
    draw = ImageDraw.Draw(image)
    area = draw.textbbox(xy, TEXT, font=font, anchor="lm")
    dark = ImageStat.Stat(image.crop(area).convert("L")).mean[0] < 128     # رنگ متن بر اساس زمینه
    draw.text(xy, TEXT, font=font, fill="#d0d0d0" if dark else "#333333", anchor="lm")
    image.save(path)
