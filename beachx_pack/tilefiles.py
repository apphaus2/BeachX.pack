"""The OSM tile files a pull writes and a build reads.

raw/<st>/<run-month>/<kind>/<tile>.json, one file per tile and kind: beaches
(osm), things near them (osm_nearby), and water near them (osm_water).
geofabrik.py writes them from the state's extract; normalize and build read them.
"""

from __future__ import annotations

import json
from pathlib import Path

from .files import listed
from .tiles import Tile

MARKER_TYPE = "beachx_area"  # an element listing which of the tile's beaches lie in one area
KINDS = ("osm", "osm_nearby", "osm_water")  # beaches, nearby things, water near beaches
KIND_BLOCK = {"osm": "geometry", "osm_nearby": "nearby", "osm_water": "geometry"}


def tile_path(raw_dir: Path, tile: Tile, kind: str = "osm") -> Path:
    return raw_dir / kind / f"{tile.id}.json"


def write_payload(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8", newline="\n")
    tmp.replace(path)  # atomic: a killed run never leaves a half tile


def load_tiles(raw_dir: Path, kind: str = "osm") -> list[dict]:
    """All tile payloads of one kind for a run, sorted by tile id."""
    return [json.loads(p.read_text(encoding="utf-8")) for p in listed(raw_dir / kind, "*.json")]


def summarize(payload: dict, kind: str = "osm") -> str:
    els = payload["response"]["elements"]
    if kind == "osm_water":
        from .water import RIVER_LINE, kind_of as water_kind, line_width_m
        found: dict[str, int] = {}
        for el in els:
            tags = el.get("tags", {})
            k = water_kind(tags) or (RIVER_LINE if line_width_m(tags) else "other")
            found[k] = found.get(k, 0) + 1
        return f"{sum(found.values()):5d} water ({', '.join(f'{k} {v}' for k, v in sorted(found.items()))})"
    if kind == "osm_nearby":
        from .nearby import kind_of
        found = {}
        for el in els:
            k = kind_of(el.get("tags", {})) or "other"
            found[k] = found.get(k, 0) + 1
        return f"{len(els):5d} nearby ({', '.join(f'{k} {v}' for k, v in sorted(found.items()))})"
    kinds = {"node": 0, "way": 0, "relation": 0}
    areas = []
    for el in els:
        if el["type"] in kinds:
            kinds[el["type"]] += 1
        elif el["type"] == MARKER_TYPE:
            members = el["tags"].get("members", "")
            count = len(members.split(";")) if members else 0
            found_area = "" if el["tags"].get("area_ids") else "?"
            areas.append(f"{el['tags']['code']}{found_area}:{count}")
    return (f"{sum(kinds.values()):5d} elements (n {kinds['node']}, w {kinds['way']}, "
            f"r {kinds['relation']})  in {' '.join(areas)}")
