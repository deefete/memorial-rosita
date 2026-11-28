#!/usr/bin/env python3
"""Merge tag layers into scripts/tags_draft.json (review input) and site/gallery.json.

Sources, lowest to highest priority:
  scripts/tags_subject.txt     subject layer (draft, hand/Claude labelled)
  scripts/tags_auto.json       colour + presentation (computed / rule based)
  scripts/tags_reviewed.json   {id: [codes]} exported by tools/review.html; if an id
                               is present there it replaces everything above for that id.

  python3 -I scripts/build_tags.py            # writes tags_draft.json only
  python3 -I scripts/build_tags.py --publish  # also writes "tags" into site/gallery.json
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
vocab = json.loads((ROOT / "site" / "tags.json").read_text())
LAYER = {t["code"]: l["code"] for l in vocab["layers"] for t in l["tags"]}
ORDER = list(LAYER)

subject = {}
for line in (ROOT / "scripts" / "tags_subject.txt").read_text().splitlines():
    if line.strip() and not line.startswith("#"):
        k, v = line.split(":")
        subject[k.strip()] = v.split()
auto = json.loads((ROOT / "scripts" / "tags_auto.json").read_text())
rev_p = ROOT / "scripts" / "tags_reviewed.json"
reviewed = json.loads(rev_p.read_text()) if rev_p.exists() else {}

ids = [p["id"] for p in json.loads((ROOT / "site" / "gallery.json").read_text())["paintings"]]
merged, errors = {}, []
for i in ids:
    codes = reviewed.get(i) or (subject.get(i, []) + auto[i]["color"] + [auto[i]["presentation"]])
    bad = [c for c in codes if c not in LAYER]
    if bad:
        errors.append((i, bad))
    merged[i] = sorted(set(codes), key=ORDER.index) if not bad else codes
if errors:
    sys.exit(f"unknown tag codes: {errors}")
(ROOT / "scripts" / "tags_draft.json").write_text(json.dumps(merged, indent=1) + "\n")

from collections import Counter
c = Counter(t for v in merged.values() for t in v)
print({t: c[t] for t in ORDER}, "| no subject:", [i for i in ids if not any(LAYER[t] == "subject" for t in merged[i])])

if "--publish" in sys.argv:
    g = json.loads((ROOT / "site" / "gallery.json").read_text())
    for p in g["paintings"]:
        p["tags"] = merged[p["id"]]
    (ROOT / "site" / "gallery.json").write_text(json.dumps(g, indent=1) + "\n")
    print("published tags into site/gallery.json")
