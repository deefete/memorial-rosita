#!/usr/bin/env python3
"""Border detection / cropping for photographed paintings.

Only `photo_*` sources are processed (the `Rosita-N` files are already clean).

  python3 -I scripts/crop.py boxes   # write scripts/crops.json (auto boxes, merged with overrides)
  python3 -I scripts/crop.py sheet   # write .scratch/crop_review.jpg (before/after, numbered by id)

Boxes are pixel coords (left, top, right, bottom) on the ORIGINAL image.
`scripts/crops_manual.json` ({id: [l,t,r,b]}) overrides the auto result; edit it
to fix bad crops, then re-run `boxes`.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
MAP = json.loads((ROOT / "scripts" / "mapping.json").read_text())["paintings"]
AUTO = ROOT / "scripts" / "crops.json"
MANUAL = ROOT / "scripts" / "crops_manual.json"
DET = 500  # detection working size (long edge)
THRESH = 34  # colour distance from background to count as painting
FRAC = 0.55  # row/col must be this fraction "painting" to be inside
INSET = 0.006  # shave a little extra so no background sliver survives


def load(src):
    return ImageOps.exif_transpose(Image.open(SRC / src)).convert("RGB")


def fg_mask(small):
    a = np.asarray(small.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.int16)
    h, w, _ = a.shape
    m = max(2, int(min(h, w) * 0.025))
    ring = np.concatenate(
        [a[:m].reshape(-1, 3), a[-m:].reshape(-1, 3), a[:, :m].reshape(-1, 3), a[:, -m:].reshape(-1, 3)]
    )
    bg = np.median(ring, axis=0)
    return np.abs(a - bg).max(axis=2) > THRESH


def span(profile, frac):
    idx = np.flatnonzero(profile >= frac)
    if idx.size == 0:
        return 0, len(profile)
    return int(idx[0]), int(idx[-1]) + 1


def box_for(img, region=None):
    """Return (l,t,r,b) in original px. region = (l,t,r,b) sub-area to analyse."""
    W, H = img.size
    l0, t0, r0, b0 = region or (0, 0, W, H)
    sub = img.crop((l0, t0, r0, b0))
    s = DET / max(sub.size)
    small = sub.resize((max(1, round(sub.width * s)), max(1, round(sub.height * s))))
    mask = fg_mask(small)
    # restrict profiles to the central band so stray shadows at corners don't count
    cols = mask[int(mask.shape[0] * 0.2): int(mask.shape[0] * 0.8)].mean(axis=0)
    rows = mask[:, int(mask.shape[1] * 0.2): int(mask.shape[1] * 0.8)].mean(axis=1)
    x0, x1 = span(cols, FRAC)
    y0, y1 = span(rows, FRAC)
    l, r = l0 + x0 / s, l0 + x1 / s
    t, b = t0 + y0 / s, t0 + y1 / s
    iw, ih = (r - l) * INSET, (b - t) * INSET
    box = [round(l + iw), round(t + ih), round(r - iw), round(b - ih)]
    # If almost nothing was found to trim (full-bleed painting), keep whole region.
    if (box[0] - l0) < 0.02 * (r0 - l0) and (r0 - box[2]) < 0.02 * (r0 - l0) \
            and (box[1] - t0) < 0.02 * (b0 - t0) and (b0 - box[3]) < 0.02 * (b0 - t0):
        return [l0, t0, r0, b0]
    return box


# ids whose photo has a visible border; everything else is full-bleed -> kept whole
EDGE_IDS = {f"{i:03d}" for i in range(135, 156)}


def edge_pos(sig, lo, hi):
    """Index in [lo,hi) with the strongest consistent edge in 1-D gradient `sig`."""
    seg = np.abs(sig[lo:hi])
    return lo + int(np.argmax(seg)), float(seg.max())


def edge_box(img, region=None, min_strength=6.0):
    """Paper edge = straight edge that is consistent along the whole side, found
    in the outer 28% of each side using the *median* gradient along the other axis."""
    W, H = img.size
    l0, t0, r0, b0 = region or (0, 0, W, H)
    sub = img.crop((l0, t0, r0, b0)).convert("L")
    s = DET / max(sub.size)
    small = sub.resize((max(8, round(sub.width * s)), max(8, round(sub.height * s))))
    g = np.asarray(small.filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32)
    h, w = g.shape
    gx = np.median(np.diff(g[int(h * .15):int(h * .85)], axis=1), axis=0)  # len w-1
    gy = np.median(np.diff(g[:, int(w * .15):int(w * .85)], axis=0), axis=1)
    k = 0.28
    res = []
    for sig, n, outer_lo in ((gx, w, True), (gx, w, False), (gy, h, True), (gy, h, False)):
        lo, hi = (0, int(n * k)) if outer_lo else (int(n * (1 - k)) - 1, n - 1)
        pos, st = edge_pos(sig, lo, hi)
        res.append((pos + 1 if outer_lo else pos, st))
    sx = 1 / s
    (L, sl), (R, sr), (T, st_), (B, sb) = res
    # a side with no convincing edge keeps its original boundary
    L = L if sl >= min_strength else 0
    R = R if sr >= min_strength else w
    T = T if st_ >= min_strength else 0
    B = B if sb >= min_strength else h
    ins_x, ins_y = (R - L) * INSET, (B - T) * INSET
    return [round(l0 + (L + ins_x) * sx), round(t0 + (T + ins_y) * sx),
            round(l0 + (R - ins_x) * sx), round(t0 + (B - ins_y) * sx)]


def split_halves(img):
    """Two paintings stacked vertically: cut at the emptiest row near the middle."""
    W, H = img.size
    s = DET / max(W, H)
    small = img.resize((round(W * s), round(H * s)))
    mask = fg_mask(small)
    rows = mask[:, int(mask.shape[1] * 0.2): int(mask.shape[1] * 0.8)].mean(axis=1)
    lo, hi = int(len(rows) * 0.3), int(len(rows) * 0.7)
    cut = lo + int(np.argmin(rows[lo:hi]))
    # widen to the full gap (contiguous low rows) and cut in its middle
    a = b = cut
    while a > 0 and rows[a - 1] < FRAC:
        a -= 1
    while b < len(rows) - 1 and rows[b + 1] < FRAC:
        b += 1
    mid = round((a + b) / 2 / s)
    return [(0, 0, W, mid), (0, mid, W, H)]


def compute():
    manual = json.loads(MANUAL.read_text()) if MANUAL.exists() else {}
    out = {}
    cache = {}
    for e in MAP:
        if not e["source"].startswith("cuadros/photo_"):
            continue
        if e["source"] not in cache:
            cache[e["source"]] = load(e["source"])
        img = cache[e["source"]]
        if e["part"] is not None:
            auto = edge_box(img, split_halves(img)[e["part"]])
        elif e["id"] in EDGE_IDS:
            auto = edge_box(img)
        else:
            auto = [0, 0, *img.size]
        out[e["id"]] = {"source": e["source"], "part": e["part"],
                        "box": manual.get(e["id"], auto),
                        "manual": e["id"] in manual}
    return out


def cmd_boxes():
    AUTO.write_text(json.dumps(compute(), indent=1, ensure_ascii=False) + "\n")
    print("wrote", AUTO)


def cmd_sheet():
    crops = json.loads(AUTO.read_text())
    W = 260
    cells = []
    for id_, c in crops.items():
        img = load(c["source"])
        s = W / max(img.size)
        before = img.resize((round(img.width * s), round(img.height * s)))
        d = ImageDraw.Draw(before)
        l, t, r, b = (v * s for v in c["box"])
        d.rectangle([l, t, r, b], outline=(255, 0, 0), width=2)
        after = img.crop(c["box"])
        after.thumbnail((W, W))
        cell = Image.new("RGB", (2 * W + 6, W + 16), "#333")
        cell.paste(before, (0, 16))
        cell.paste(after, (W + 6, 16))
        d = ImageDraw.Draw(cell)
        d.text((3, 2), f"{id_}  {c['box']}{'  [manual]' if c['manual'] else ''}", fill="white")
        cells.append(cell)
    cols = 3
    rows = (len(cells) + cols - 1) // cols
    cw, ch = cells[0].size
    sheet = Image.new("RGB", (cols * cw, rows * ch), "#111")
    for i, c in enumerate(cells):
        sheet.paste(c, ((i % cols) * cw, (i // cols) * ch))
    out = ROOT / ".scratch" / "crop_review.jpg"
    out.parent.mkdir(exist_ok=True)
    # split in two pages so each stays readable
    half = (rows + 1) // 2 * ch
    sheet.crop((0, 0, sheet.width, half)).save(out.with_name("crop_review_1.jpg"), quality=82)
    sheet.crop((0, half, sheet.width, sheet.height)).save(out.with_name("crop_review_2.jpg"), quality=82)
    print("wrote", out.with_name("crop_review_[12].jpg"))


if __name__ == "__main__":
    {"boxes": cmd_boxes, "sheet": cmd_sheet}[sys.argv[1]]()
