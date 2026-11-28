#!/usr/bin/env python3
"""Render the 1200x630 link-preview banner -> site/images/og.jpg.

Portrait on the left, name + dates on the right, matching the page's palette.
Fonts: Liberation Serif (Linux). Re-run after changing copy.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONTS = Path("/usr/share/fonts/liberation")
W, H = 1200, 630
BG, INK, MUTED, ACCENT = "#faf7f2", "#2b2622", "#7a7068", "#8a5a3b"


def font(name, size):
    return ImageFont.truetype(str(FONTS / f"LiberationSerif-{name}.ttf"), size)


img = Image.new("RGB", (W, H), BG)

# portrait: full height, left
p = Image.open(ROOT / "site" / "images" / "portrait.jpg").convert("RGB")
pw = round(p.width * H / p.height)
img.paste(p.resize((pw, H), Image.LANCZOS), (0, 0))

d = ImageDraw.Draw(img)
x = pw + 64
maxw = W - x - 56


def spaced(text, f, fill, y, tracking=4):
    for ch in text:
        d.text((x, y), ch, font=f, fill=fill)
        x_adv = d.textlength(ch, font=f) + tracking
        globals()["x"] += x_adv
    globals()["x"] = pw + 64


spaced("EXPOSICIÓN VIRTUAL  ·  VIRTUAL EXHIBITION", font("Regular", 21), ACCENT, 150, 3)

y = 205
for line in ("Rosa Blanca", "Criniti Hernández"):
    d.text((x, y), line, font=font("Regular", 66), fill=INK)
    y += 80

d.line([(x, y + 22), (x + 90, y + 22)], fill=ACCENT, width=3)
d.text((x, y + 44), "1945 – 2026", font=font("Italic", 36), fill=MUTED)
d.text((x, y + 96), "Montevideo, Uruguay", font=font("Italic", 28), fill=MUTED)

out = ROOT / "site" / "images" / "og.jpg"
img.save(out, quality=88, optimize=True, progressive=True)
print(out, out.stat().st_size // 1024, "KB")
