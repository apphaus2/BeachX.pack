"""Water depth at mapped snorkel and dive points, from NOAA's 3 m sea-floor model.

One request per point to NCEI's elevation mosaic (raw/<st>/<run-month>/spotdepth/node-<id>.json).
Only an OSM point on a sea beach is asked: an outline (a park, a bay) is listed at its edge nearest
the beach, where the depth means nothing, and a spring is not the sea floor. A point whose mapper
wrote that its position is a guess is left out. Kept only where the 1/9 arc-second (about 3 m)
CUDEM model answers. California is left out by decision: most of its coast has only the 450 m grid.

The model's heights are above NAVD 88. `depth_m` is the depth below mean sea level, by the beach's
own tide station; without a tie from NAVD 88 to mean sea level there is no depth. Hawaii, Puerto
Rico, and the Virgin Islands have no NAVD 88: there the model's zero is taken as mean sea level.
Rounded to half a metre, because it is one survey's average and sand moves.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from ..http import FetchError, request_json
from .common import now, write_json
from .terrain import LOCAL_DATUM_STATES

NAME = "spotdepth"
BLOCK = "underwater"
URL = ("https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/DEM_all/ImageServer/identify")
FIELDS = ("spot_depths",)
CREDIT = "NOAA NCEI Continuously Updated Digital Elevation Model"
LICENSE = "Public domain (US government work)"
SOURCE = {"name": "NOAA NCEI CUDEM, 1/9 arc-second (about 3 m) bathymetry", "url": URL,
          "license": LICENSE, "attribution": CREDIT}
KINDS = ("snorkel", "dive")
LEFT_OUT = {"CA"}
FINE_ARCSEC = 0.12
STEP_M = 0.5
SLEEP = 0.3


def spots(rec: dict) -> list[dict]:
    """The beach's snorkel and dive items a depth can be read at."""
    from ..appkinds import features_of
    if rec.get("water_kind") != "sea" or rec.get("state") in LEFT_OUT:
        return []
    items = ((rec["_blocks"].get("nearby") or {}).get("data") or {}).get("items") or []
    return [it for it in items if it["osm_type"] == "node"
            and set(features_of(it["tags"])) & set(KINDS)
            and it["tags"].get("natural") != "spring"
            and "position" not in it["tags"].get("fixme", "").lower()]


def _path(raw_dir: Path, item: dict) -> Path:
    return raw_dir / NAME / f"node-{item['osm_id']}.json"


def pull(raw_dir: Path, records: list[dict], opts: dict, log=print) -> dict:
    status = {"calls": 0, "ok": 0, "errors": 0, "cached": 0, "endpoint": URL, "note": None}
    wanted = {it["osm_id"]: it for r in records for it in spots(r)}
    for _, it in sorted(wanted.items()):
        path = _path(raw_dir, it)
        if path.exists() and not opts.get("force"):
            status["cached"] += 1
            continue
        status["calls"] += 1
        try:
            _, got = request_json([URL], params={
                "geometry": f"{it['longitude']},{it['latitude']}",
                "geometryType": "esriGeometryPoint", "sr": 4326, "returnGeometry": "false",
                "returnCatalogItems": "true", "f": "json"}, timeout=60, attempts=3, backoff=5,
                log=log)
        except FetchError as err:
            status["errors"] += 1
            log(f"  {NAME}: node {it['osm_id']} failed: {err}")
            continue
        status["ok"] += 1
        write_json(path, {"point": [it["latitude"], it["longitude"]], "fetched_at": now(),
                          "response": got})
        time.sleep(SLEEP)
    log(f"  {NAME}: {len(wanted)} points, {status['calls']} calls, {status['cached']} cached")
    return {**status, "eligible": len(wanted)}


def height(response: dict) -> float | None:
    """The sea floor's height where the 3 m model answered, else None."""
    found = (response.get("catalogItems") or {}).get("features") or []
    top = found[0]["attributes"] if found else {}
    if (top.get("CellsizeArcseconds") or 99) > FINE_ARCSEC:
        return None
    try:
        return float(response.get("value"))
    except (TypeError, ValueError):
        return None  # "NoData"


def depth(height_m: float | None, rec: dict) -> float | None:
    """Metres of water at mean sea level. None on land and without a tide tie."""
    if height_m is None:
        return None
    if rec.get("state") in LOCAL_DATUM_STATES:
        sea = 0.0
    elif rec.get("tide_mhw_above_navd88_m") is None or rec.get("tide_mhw_above_msl_m") is None:
        return None
    else:
        sea = rec["tide_mhw_above_navd88_m"] - rec["tide_mhw_above_msl_m"]
    deep = round((sea - height_m) / STEP_M) * STEP_M
    return deep if deep > 0 else None


def fresh(raw_dir: Path, records: list[dict]) -> dict[str, dict] | None:
    if not (raw_dir / NAME).is_dir():
        return None
    out = {}
    for rec in records:
        found = {}
        for it in spots(rec):
            path = _path(raw_dir, it)
            if path.exists():
                got = depth(height(json.loads(path.read_text(encoding="utf-8"))["response"]), rec)
                if got is not None:
                    found[f"node/{it['osm_id']}"] = got
        out[rec["id"]] = {"spot_depths": found or None}
    return out
