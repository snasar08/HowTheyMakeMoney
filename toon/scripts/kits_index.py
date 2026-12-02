"""Register the Kenney CC0 kit packs (Dec 2) as library models: index.kits.json + credits.kits.md, then run merge_models.py.
Keys are k_<pack>_<piece> with NO tags, so a script word never picks a kit piece as a `thing` by accident; sets name them directly (afterhour/kits.ts).
Weapons, siege engines, soldiers, Kenney's own characters and gambling machines are left out (kid-safe, our own cast only)."""
import json, re
from pathlib import Path
d = Path(__file__).resolve().parent.parent / "public" / "models"
PACKS = {"roads": "roads", "suburban": "suburb", "industrial": "ind", "mini-shop": "shop", "factory": "fac", "castle": "castle", "arcade": "arcade",
         "nature": "nat", "train": "train", "watercraft": "boat", "racing": "race", "coaster": "coaster", "arena": "arena", "retro-urban": "retro", "holiday": "holiday"}
SKIP = re.compile(r"weapon|siege|soldier|character|gambling|ghost|sword|spear|cannon|gun", re.I)
idx, credits = {}, ["## Kenney kits added Dec 2 (CC0 1.0, www.kenney.nl): " + ", ".join(PACKS)]
for folder, short in PACKS.items():
    p = d / folder
    if not p.is_dir():
        continue
    for f in sorted(p.glob("*.glb")):
        if SKIP.search(f.stem):
            continue
        key = "k_" + short + "_" + re.sub(r"[^a-z0-9]+", "_", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", f.stem).lower()).strip("_")
        idx[key] = {"file": f"{folder}/{f.name}", "pack": f"kenney-{folder}"}
(d / "index.kits.json").write_text(json.dumps(idx, indent=1, sort_keys=True), encoding="utf8")
(d / "credits.kits.md").write_text("\n".join(credits) + "\n", encoding="utf8")
print(len(idx), "kit pieces")
