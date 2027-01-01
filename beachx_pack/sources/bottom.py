"""What the sea bottom off a Hawaii beach is made of, from NOAA's 2007 habitat map.

Three points per sea beach, 50, 100, and 200 m straight out from the water's edge nearest its
middle, asked of the main eight islands' benthic map (raw/hi/<run-month>/bottom/<beach id>.json).
`sand` or `mud` when every point the map covers is that, `hard` when every one is coral reef, rock,
or pavement, `mixed` otherwise. Fewer than two covered points give nothing. Hawaii only.

The map was drawn from satellite pictures in areas of an acre or more, so it says what is there
in the main, on one line out from the beach, about twenty years ago.
"""

from __future__ import annotations

import json
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..geometry import M_PER_DEG_LAT, M_PER_DEG_LNG
from ..http import FetchError, request_json
from .common import load_points, now, write_json

NAME = "bottom"
BLOCK = "underwater"
STATE = "HI"
URL = ("https://gis.ngdc.noaa.gov/arcgis/rest/services/nccos/BenthicMapping_Hawaii_Dynamic/"
       "MapServer/10/query")
FIELDS = ("bottom",)
CREDIT = "NOAA National Centers for Coastal Ocean Science"
LICENSE = "US government work, no licence stated; no access limits; not for navigation"
SOURCE = {"name": "NOAA NCCOS Benthic Habitat Mapping of the Main Eight Hawaiian Islands, 2007",
          "url": "https://www.fisheries.noaa.gov/inport/item/39330", "license": LICENSE,
          "attribution": CREDIT}
OUT_M = (50.0, 100.0, 200.0)
MIN_COVERED = 2
AT_ONCE = 4
HARD, SOFT = "Coral Reef and Hardbottom", "Unconsolidated sediment"


def points(rec: dict) -> list[tuple[float, float]] | None:
    """OUT_M seaward of the water edge nearest the beach's middle."""
    from ..nearby import closest
    bearing = rec.get("sea_bearing_degrees")
    edge = ((rec["_shape"].get("boundary") or {}).get("water_edge")) or []
    if rec.get("state") != STATE or rec.get("water_kind") != "sea" or bearing is None or not edge:
        return None
    _, (lat, lng) = closest([[tuple(p) for p in line] for line in edge],
                            {"kind": "point", "point": (rec["latitude"], rec["longitude"])})
    north, east = math.cos(math.radians(bearing)), math.sin(math.radians(bearing))
    return [(lat + m * north / M_PER_DEG_LAT,
             lng + m * east / (M_PER_DEG_LNG * math.cos(math.radians(lat)))) for m in OUT_M]


def _ask(point: tuple[float, float], log) -> dict | None:
    def check(got: dict) -> None:
        if "features" not in got:
            raise FetchError("no features in the answer")
    _, got = request_json([URL], params={
        "geometry": f"{point[1]:.6f},{point[0]:.6f}", "geometryType": "esriGeometryPoint",
        "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
        "outFields": "M_STRUCT,D_STRUCT", "returnGeometry": "false", "f": "json"},
        timeout=60, attempts=3, backoff=5, validate=check, log=log)
    return got["features"][0]["attributes"] if got["features"] else None


def pull(raw_dir: Path, records: list[dict], opts: dict, log=print) -> dict:
    status = {"calls": 0, "ok": 0, "errors": 0, "cached": 0, "endpoint": URL, "note": None}
    wanted = {r["id"]: p for r in records if (p := points(r))}
    todo = [rid for rid in sorted(wanted)
            if opts.get("force") or not (raw_dir / NAME / f"{rid}.json").exists()]
    status["cached"] = len(wanted) - len(todo)

    def one(rid: str) -> str | None:
        try:
            found = [_ask(p, log) for p in wanted[rid]]
        except FetchError as err:
            return f"{rid} failed: {err}"
        write_json(raw_dir / NAME / f"{rid}.json",
                   {"beach_id": rid, "fetched_at": now(), "points": wanted[rid], "found": found})
        return None

    with ThreadPoolExecutor(AT_ONCE) as pool:
        for bad in pool.map(one, todo):
            status["calls"] += len(OUT_M)
            status["errors" if bad else "ok"] += 1
            if bad:
                log(f"  {NAME}: {bad}")
    log(f"  {NAME}: {len(wanted)} beaches, {status['calls']} calls, {status['cached']} cached")
    return {**status, "eligible": len(wanted)}


def kind(found: list[dict | None]) -> str | None:
    seen = []
    for a in found:
        major, detail = (a or {}).get("M_STRUCT"), (a or {}).get("D_STRUCT")
        if major == HARD:
            seen.append("hard")
        elif major == SOFT and detail in ("Sand", "Mud"):
            seen.append(detail.lower())
    if len(seen) < MIN_COVERED:
        return None
    return seen[0] if len(set(seen)) == 1 else "mixed"


def fresh(raw_dir: Path, records: list[dict]) -> dict[str, dict] | None:
    if not (raw_dir / NAME).is_dir():
        return None
    got = load_points(raw_dir, NAME)
    return {r["id"]: {"bottom": kind(got[r["id"]]["found"]) if r["id"] in got else None}
            for r in records}
