"""The world pack: a light row for every well-known beach in every state built.

pack/world/ is written by every build from the state packs on disk, so it is
never out of step with them. It holds each state's primary beaches, and in a
state with fewer than MIN_PER_STATE of them the next best named beaches up to
that number, so every state built shows on a zoomed-out map.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import PIPELINE_VERSION, SCHEMA_VERSION
from .export import load_manifest, load_pack, write_lines_json
from .hashing import sha256

MIN_PER_STATE = 10
COLUMNS = ("id", "display_name", "latitude", "longitude", "state", "country", "pack", "tier",
           "photo_url", "photo_page_url", "photo_author", "photo_license", "photo_license_url",
           "has_camera", "has_surf_spot")


def choose(records: list[dict]) -> list[dict]:
    first = [r for r in records if r["tier"] == "primary"]
    if len(first) < MIN_PER_STATE:
        rest = sorted((r for r in records if r["tier"] != "primary" and r.get("name")),
                      key=lambda r: (-r["score"], r["id"]))
        first += rest[:MIN_PER_STATE - len(first)]
    return first


def build(pack_root: Path) -> dict | None:
    """pack/world/beaches.json and manifest.json, and `world` in pack/index.json."""
    from .dist import replace_json
    path = pack_root / "index.json"
    index = json.loads(path.read_text(encoding="utf-8"))
    rows, packs, dates = [], [], []
    for s in index["states"]:
        folder = pack_root / s["path"]
        man = load_manifest(folder)
        if not man:
            continue
        pack = s["path"].strip("/")
        for r in choose(load_pack(folder)):
            rows.append({c: pack if c == "pack" else bool(r.get(c)) if c.startswith("has_")
                         else r.get(c) for c in COLUMNS})
        packs.append({"pack": pack, "pack_hash": man["pack_hash"], "run_date": man["run_date"]})
        dates.append(man["run_date"])
    if not rows:
        return None
    rows.sort(key=lambda r: r["id"])
    man = {"name": "BeachX.pack world", "pipeline_version": PIPELINE_VERSION,
           "schema_version": SCHEMA_VERSION, "country": "world", "state": "",
           "cell_record_version": load_manifest(pack_root / packs[0]["pack"])["cell_record_version"],
           "run_date": max(dates), "pack_hash": sha256(rows),
           "attribution": "© OpenStreetMap contributors (ODbL-1.0). Photos: author and licence "
                          "per photo, Wikimedia Commons.",
           "built_from": packs,
           "counts": {"beaches": len(rows), "with_photo": sum(bool(r["photo_url"]) for r in rows),
                      "by_pack": {p["pack"]: sum(r["pack"] == p["pack"] for r in rows)
                                  for p in packs}}}
    out = pack_root / "world"
    write_lines_json(out / "beaches.json", rows)
    replace_json(out / "manifest.json", man)
    index["world"] = {"path": "world/", "beaches": len(rows), "pack_hash": man["pack_hash"],
                      "run_date": man["run_date"], "schema_version": SCHEMA_VERSION}
    replace_json(path, index)
    return man
