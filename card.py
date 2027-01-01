import argparse
from PIL import Image, ImageDraw, ImageFont

p = argparse.ArgumentParser()
p.add_argument("src")
p.add_argument("dst")
p.add_argument("--time",   default="null")
p.add_argument("--date",   default="null")
p.add_argument("--pair",   default="null")
p.add_argument("--side",   default="null", help="Short / Long")
p.add_argument("--lev",    default="null", help="مثل 10X")
p.add_argument("--profit", default="null", help="مثل +212.73% یا 212.73")
p.add_argument("--entry",  default="null")
p.add_argument("--last",   default="null")
a = p.parse_args()

im = Image.open(a.src).convert("RGBA")
W, H = im.size
sx, sy = W / 942, H / 1181
d = ImageDraw.Draw(im)

def font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/" + name, int(size * sy))

def put(box, size, color, bold=False, right=False, bg=None, value="null"):
    x0, y0, x1, y1 = box[0]*sx, box[1]*sy, box[2]*sx, box[3]*sy
    d.rectangle((x0, y0, x1, y1), fill=bg or im.getpixel((int(x0), int(y0))))
    d.text((x1 if right else x0, (y0 + y1) / 2), str(value),
           font=font(size, bold), fill=color,
           anchor="rm" if right else "lm")

grey, white = "#808591", "#ffffff"
green, red  = "#1bb574", "#f6465d"

# --- رنگ و پس‌زمینه برای Short / Long ---
side_l = a.side.strip().lower()
if side_l == "long":
    side_color, side_bg = green, "#142a22"
elif side_l == "short":
    side_color, side_bg = red, "#2b171c"
else:
    side_color, side_bg = red, "#2b171c"

# --- رنگ خودکار سود ---
try:
    pv = float(a.profit.replace("%", "").replace("+", "").replace(",", ""))
    profit_color = green if pv >= 0 else red
except ValueError:
    profit_color = green

put((660, 61, 897, 93),   26, grey, right=True, value=a.time)
put((720, 93, 897, 124),  26, grey, right=True, value=a.date)
put((119, 188, 338, 238), 44, white, True,      value=a.pair)
put((354, 197, 437, 228), 28, side_color, bg=side_bg, value=a.side)
put((464, 197, 524, 228), 28, white, bg="#222326",    value=a.lev)
put((46, 270, 480, 350),  82, profit_color, True, value=a.profit)
put((44, 458, 260, 498),  36, white, value=a.entry)
put((44, 577, 260, 618),  36, white, value=a.last)

im.save(a.dst)
print("saved:", a.dst)