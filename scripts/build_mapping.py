#!/usr/bin/env python3
"""Assign stable ids to every painting and write scripts/mapping.json.

Rules
- Existing `Rosita-N.jpg` keep their number  -> id N (zero padded to 3).
- `photo_*.jpg` files follow, in capture order (timestamp, then Telegram's
  "(n)" suffix), continuing the numbering.
- Files listed in SPLITS contain several paintings and take one id per part.
- The portrait is id `portrait`.

Re-running keeps existing assignments, so ids never change once published.
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
OUT = ROOT / "scripts" / "mapping.json"

SPLITS = {"photo_2026-11-23_19-42-10 (3).jpg": 2}
PORTRAIT = "photo_2026-11-23_19-36-19.jpg"


def photo_key(name: str):
    m = re.match(r"photo_(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)(?: \((\d+)\))?\.jpg$", name)
    return (m.group(1), int(m.group(2) or 1))


def main():
    old = json.loads(OUT.read_text()) if OUT.exists() else {"paintings": []}
    done = {(e["source"], e["part"]): e["id"] for e in old["paintings"]}

    files = sorted(p.name for p in (SRC / "cuadros").glob("*.jpg"))
    rosita = sorted(
        (f for f in files if f.startswith("Rosita-")),
        key=lambda f: int(re.search(r"(\d+)", f).group(1)),
    )
    photos = sorted((f for f in files if f.startswith("photo_")), key=photo_key)

    entries, used = [], set(done.values())
    for f in rosita:
        n = int(re.search(r"(\d+)", f).group(1))
        entries.append({"id": f"{n:03d}", "source": f"cuadros/{f}", "part": None})
    nxt = max([int(e["id"]) for e in entries] + [0]) + 1
    for f in photos:
        for part in range(SPLITS.get(f, 0)) if f in SPLITS else [None]:
            src = f"cuadros/{f}"
            id_ = done.get((src, part))
            if id_ is None:
                while f"{nxt:03d}" in used:
                    nxt += 1
                id_ = f"{nxt:03d}"
                nxt += 1
            used.add(id_)
            entries.append({"id": id_, "source": src, "part": part})
    entries.sort(key=lambda e: e["id"])
    OUT.write_text(
        json.dumps({"portrait": PORTRAIT, "paintings": entries}, indent=1, ensure_ascii=False) + "\n"
    )
    print(f"{len(entries)} paintings, last id {entries[-1]['id']}")


if __name__ == "__main__":
    main()
