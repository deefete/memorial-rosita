#!/usr/bin/env python3
"""Build web images + manifest from src/ (originals) using mapping.json and crops.json.

For every painting id:
  site/images/thumb/<id>.webp   480px long edge   (gallery grid)
  site/images/medium/<id>.webp  1400px long edge  (lightbox)
  site/images/full/<id>.jpg     2400px long edge  (optional "open full size")
Portrait: site/images/portrait.{webp,jpg}
Manifest: site/gallery.json

Never upscales. Idempotent: outputs are rebuilt only when the source file or its
crop box changes (state in .cache/build.json, gitignored).

  python3 -I scripts/process_images.py [--force]
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "site" / "images"
CACHE = ROOT / ".cache" / "build.json"
MAPPING = json.loads((ROOT / "scripts" / "mapping.json").read_text())
CROPS = json.loads((ROOT / "scripts" / "crops.json").read_text())

TIERS = {
    "thumb": dict(size=480, ext="webp", params=dict(quality=78, method=6)),
    "medium": dict(size=1400, ext="webp", params=dict(quality=80, method=6)),
    "full": dict(size=2400, ext="jpg", params=dict(quality=85, optimize=True, progressive=True)),
}
VERSION = 1  # bump to force a rebuild when tier settings change


def fit(img, long_edge):
    w, h = img.size
    s = long_edge / max(w, h)
    if s >= 1:
        return img
    return img.resize((round(w * s), round(h * s)), Image.LANCZOS)


def save(img, path, ext, params):
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path, "WEBP" if ext == "webp" else "JPEG", **params)


def signature(src_rel, box):
    st = (SRC / src_rel).stat()
    return [VERSION, st.st_size, int(st.st_mtime), box]


def build_one(job):
    id_, src_rel, box = job
    img = ImageOps.exif_transpose(Image.open(SRC / src_rel)).convert("RGB")
    if box:
        img = img.crop(tuple(box))
    sizes = {}
    for tier, t in TIERS.items():
        out = fit(img, t["size"])
        save(out, OUT / tier / f"{id_}.{t['ext']}", t["ext"], t["params"])
        sizes[tier] = list(out.size)
    return id_, sizes


def build_portrait(src_rel):
    img = ImageOps.exif_transpose(Image.open(SRC / src_rel)).convert("RGB")
    img = fit(img, 1000)
    save(img, OUT / "portrait.webp", "webp", dict(quality=82, method=6))
    save(img, OUT / "portrait.jpg", "jpg", dict(quality=85, optimize=True, progressive=True))
    return list(img.size)


def main():
    force = "--force" in sys.argv
    cache = json.loads(CACHE.read_text()) if CACHE.exists() and not force else {}
    jobs, sigs, sizes = [], {}, {}
    for e in MAPPING["paintings"]:
        box = CROPS[e["id"]]["box"] if e["id"] in CROPS else None
        sig = signature(e["source"], box)
        sigs[e["id"]] = sig
        c = cache.get(e["id"])
        if c and c["sig"] == sig and all(
            (OUT / t / f"{e['id']}.{v['ext']}").exists() for t, v in TIERS.items()
        ):
            sizes[e["id"]] = c["sizes"]
        else:
            jobs.append((e["id"], e["source"], box))
    print(f"{len(MAPPING['paintings'])} paintings, {len(jobs)} to build")
    if jobs:
        with ProcessPoolExecutor() as ex:
            for n, (id_, s) in enumerate(ex.map(build_one, jobs, chunksize=2), 1):
                sizes[id_] = s
                if n % 20 == 0 or n == len(jobs):
                    print(f"  {n}/{len(jobs)}")

    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps({i: {"sig": sigs[i], "sizes": sizes[i]} for i in sizes}))

    portrait = build_portrait(MAPPING["portrait"])
    manifest = {
        "portrait": {"webp": "images/portrait.webp", "jpg": "images/portrait.jpg",
                     "width": portrait[0], "height": portrait[1]},
        "paintings": [
            {
                "id": e["id"],
                "thumb": f"images/thumb/{e['id']}.webp",
                "medium": f"images/medium/{e['id']}.webp",
                "full": f"images/full/{e['id']}.jpg",
                "width": sizes[e["id"]]["medium"][0],
                "height": sizes[e["id"]]["medium"][1],
                "thumbWidth": sizes[e["id"]]["thumb"][0],
                "thumbHeight": sizes[e["id"]]["thumb"][1],
            }
            for e in MAPPING["paintings"]
        ],
    }
    (ROOT / "site" / "gallery.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print("wrote site/gallery.json")


if __name__ == "__main__":
    main()
