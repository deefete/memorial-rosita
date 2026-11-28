#!/usr/bin/env python3
"""Compute colour tags + presentation (framed) tags locally. No model involved.

Writes scripts/tags_auto.json: {id: {"color": [...], "presentation": "framed|not-framed"}}
Stats are printed with --stats to tune thresholds.
Framed paintings are measured on their central area only so frame/mat colour
does not leak into the result.
"""
import colorsys
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
MAN = json.loads((ROOT / "site" / "gallery.json").read_text())["paintings"]
OUT = ROOT / "scripts" / "tags_auto.json"

FRAMED = {f"{i:03d}" for i in list(range(1, 35)) + list(range(65, 71))}

# thresholds (tuned on the collection; see --stats)
BW_SAT = 0.07          # mean saturation below -> black-white
SEPIA_SAT = 0.20       # low saturation + brown hue -> sepia
SHARE = 0.40           # share of coloured pixels in a hue family to earn its tag
BRIGHT_V, DARK_V = 0.66, 0.36


def stats(id_):
    p = next(x for x in MAN if x["id"] == id_)
    im = Image.open(ROOT / "site" / p["thumb"]).convert("RGB")
    if id_ in FRAMED:  # drop frame + mat
        w, h = im.size
        im = im.crop((int(w * .27), int(h * .27), int(w * .73), int(h * .73)))
    hsv = np.asarray(im.convert("HSV"), dtype=np.float32) / 255.0
    h, s, v = hsv[..., 0] * 360, hsv[..., 1], hsv[..., 2]
    colored = (s > 0.18) & (v > 0.18)
    n = max(colored.sum(), 1)
    hh = h[colored]
    share = {
        "warm": float(((hh < 40) | (hh >= 320)).sum() / n),
        "golden": float(((hh >= 40) & (hh < 62)).sum() / n),
        "green": float(((hh >= 62) & (hh < 170)).sum() / n),
        "blue": float(((hh >= 170) & (hh < 270)).sum() / n),
    }
    return dict(sat=float(s.mean()), val=float(v.mean()), colored=float(colored.mean()), share=share,
                brown=float((((hh >= 10) & (hh < 50)).sum() / n)))


def color_tags(st):
    tags = []
    if st["sat"] < BW_SAT and st["colored"] < 0.25:
        tags.append("black-white")
    elif st["sat"] < SEPIA_SAT and st["brown"] > 0.75:
        tags.append("sepia")
    else:
        for k in ("green", "blue", "golden", "warm"):
            if st["share"][k] >= (0.70 if k == "golden" else SHARE):
                tags.append(k)
    if not ({"black-white", "sepia"} & set(tags)):  # paper white says nothing about luminosity
        if st["val"] >= BRIGHT_V:
            tags.append("bright")
        elif st["val"] <= DARK_V:
            tags.append("dark")
    return tags


def main():
    res = {}
    for p in MAN:
        st = stats(p["id"])
        res[p["id"]] = {"color": color_tags(st),
                        "presentation": "framed" if p["id"] in FRAMED else "not-framed"}
        if "--stats" in sys.argv:
            print(p["id"], f"sat={st['sat']:.2f} val={st['val']:.2f} brown={st['brown']:.2f}",
                  {k: round(v, 2) for k, v in st["share"].items()}, res[p["id"]]["color"])
    OUT.write_text(json.dumps(res, indent=1) + "\n")
    from collections import Counter
    c = Counter(t for r in res.values() for t in r["color"])
    print(dict(c), "| framed:", sum(r["presentation"] == "framed" for r in res.values()))


if __name__ == "__main__":
    main()
