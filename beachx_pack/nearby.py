"""Webcams, amenities, food, shops, and shore features near beaches.

Kept per tile from the state extract (raw/<st>/<run-month>/osm_nearby/, see
geofabrik.py), then attached to every beach within ATTACH_RADIUS_M in build.
"""

from __future__ import annotations

import math

from .appkinds import ROCKY_SHORE_M, features_of, places_of, surf_reef
from .geometry import M_PER_DEG_LAT, M_PER_DEG_LNG, point_in_polygon
from .hashing import sha256

ATTACH_RADIUS_M = 300.0
INDEX_CELL_DEG = 0.01
KINDS = ("webcam", "surf_spot", "surf_shop", "lifeguard", "parking", "toilets", "shower",
         "drinking_water", "food", "shop", "boat_ramp", "kayak_launch", "snorkel", "dive",
         "reef", "rocky_shore", "tide_pool", "pier", "volleyball")
WEBCAM_KEYS = ("contact:webcam", "webcam", "url:webcam")
AMENITY_KINDS = ("parking", "toilets", "shower", "drinking_water")


def kind_of(tags: dict) -> str | None:
    """One kind per item, first match wins in this order."""
    if (tags.get("man_made") == "surveillance" and tags.get("surveillance:type") == "webcam") \
            or any(k in tags for k in WEBCAM_KEYS):
        return "webcam"
    if tags.get("emergency") == "lifeguard":
        return "lifeguard"
    if tags.get("shop") == "surf" or tags.get("amenity") == "surf_school" or (
            tags.get("sport") == "surfing" and ("shop" in tags or "club" in tags)):
        return "surf_shop"
    if tags.get("sport") == "surfing" or surf_reef(tags):
        return "surf_spot"
    if tags.get("amenity") in AMENITY_KINDS:
        return tags["amenity"]
    found = [k for k, _, _ in places_of(tags)] + features_of(tags)
    return found[0] if found else None


def webcam_url(tags: dict) -> str | None:
    for key in WEBCAM_KEYS:
        value = (tags.get(key) or "").strip()
        if value.startswith(("http://", "https://")):
            return value
    return None


def item_point(el: dict) -> tuple[float, float] | None:
    if "lat" in el:
        return el["lat"], el["lon"]
    c, b = el.get("center"), el.get("bounds")
    if c:
        return c["lat"], c["lon"]
    return ((b["minlat"] + b["maxlat"]) / 2, (b["minlon"] + b["maxlon"]) / 2) if b else None


def item_lines(el: dict) -> list[list[tuple[float, float]]]:
    """A feature's own outline, when the tile file carries it (large things:
    a pier's or reef's middle can be far from the beach it touches)."""
    if not features_of(el.get("tags", {})):
        return []
    lines = [el.get("geometry")] + [m.get("geometry") for m in el.get("members", [])]
    return [[(p["lat"], p["lon"]) for p in line if p] for line in lines if line]


def item_record(el: dict) -> dict | None:
    if el.get("type") not in ("node", "way", "relation"):
        return None
    tags = el.get("tags", {})
    kind, point = kind_of(tags), item_point(el)
    if not kind or not point:
        return None
    return {
        "kind": kind, "osm_type": el["type"], "osm_id": el["id"],
        "osm_url": f"https://www.openstreetmap.org/{el['type']}/{el['id']}",
        "osm_version": el.get("version"), "name": tags.get("name"),
        "latitude": round(point[0], 7), "longitude": round(point[1], 7),
        "distance_m": None,
        "website": tags.get("website") or tags.get("contact:website"),
        "webcam_url": webcam_url(tags),
        "tags": dict(sorted(tags.items())), "_lines": item_lines(el),
    }


def _local(lat: float, lng: float, lat0: float, lng0: float) -> tuple[float, float]:
    return ((lng - lng0) * M_PER_DEG_LNG * math.cos(math.radians(lat0)),
            (lat - lat0) * M_PER_DEG_LAT)


def _seg(px: float, py: float, a: tuple, b: tuple) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0 and dy == 0:
        return math.hypot(px - a[0], py - a[1])
    t = max(0.0, min(1.0, ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - a[0] - t * dx, py - a[1] - t * dy)


def distance_m(lat: float, lng: float, shape: dict) -> float:
    """Metres from a point to a beach shape: 0 inside a polygon, else the
    nearest ring or line segment, or the beach point."""
    if shape["kind"] == "polygon":
        outers, holes = shape["rings"], shape["holes"]
        if point_in_polygon(lat, lng, outers, holes):
            return 0.0
        lines = outers + holes
    elif shape["kind"] == "line":
        lines = [shape["line"]]
    else:
        x, y = _local(shape["point"][0], shape["point"][1], lat, lng)
        return math.hypot(x, y)
    best = math.inf
    for line in lines:
        pts = [_local(a, b, lat, lng) for a, b in line]
        for p, q in zip(pts, pts[1:]):
            best = min(best, _seg(0.0, 0.0, p, q))
    return best


def closest(lines: list, shape: dict) -> tuple[float, tuple[float, float]]:
    """(metres, point) of the outline's nearest approach to the beach. Long
    segments are stepped every 20 m."""
    best, where = math.inf, None
    for line in lines:
        for a, b in list(zip(line, line[1:])) or [(line[0], line[0])]:
            n = max(1, math.ceil(math.hypot(*_local(*b, *a)) / 20.0))
            for k in range(n + 1):
                p = (a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                d = distance_m(*p, shape)
                if d < best:
                    best, where = d, p
                if best == 0.0:
                    return best, where
    return best, where


CENTRED = ("pier", "volleyball", "surf_spot", "boat_ramp", "kayak_launch")


def place_item(item: dict, shape: dict) -> dict | None:
    """The item as this beach sees it, or None beyond ATTACH_RADIUS_M. A thing
    with an outline is measured to its nearest edge; reefs, rock, and pools
    are placed there too, everything else at its middle."""
    lines = item.get("_lines")
    out = {k: v for k, v in item.items() if k != "_lines"}
    d, where = distance_m(item["latitude"], item["longitude"], shape), None
    if lines:
        near, where = closest(lines, shape)
        d = min(d, near)
    if d > ATTACH_RADIUS_M:
        return None
    if where and not any(k in CENTRED for k in features_of(item["tags"])):
        out["latitude"], out["longitude"] = round(where[0], 7), round(where[1], 7)
    out["distance_m"] = round(d, 1)
    if "rocky_shore" in features_of(item["tags"]):
        edge = shape.get("edge") or []
        mine = lines or [[(item["latitude"], item["longitude"])]]
        if not any(closest(mine, {"kind": "line", "line": e})[0] <= ROCKY_SHORE_M for e in edge):
            out["inland"] = True  # bare rock, but not on this beach's shore
    return out


def shape_of(rec: dict, shp: dict) -> dict:
    point = (rec["latitude"], rec["longitude"])
    bbox = tuple(rec["bbox"]) if rec["bbox"] else (point[0], point[1], point[0], point[1])
    if shp.get("boundary"):
        b = shp["boundary"]
        return {"kind": "polygon", "bbox": bbox, "rings": [[tuple(p) for p in r] for r in b["rings"]],
                "holes": [[tuple(p) for p in r] for r in b.get("holes", [])],
                "edge": [[tuple(p) for p in line] for line in b.get("water_edge") or []]}
    return {"kind": "point", "bbox": bbox, "point": point}


def _cells(s: float, w: float, n: float, e: float):
    for i in range(math.floor(s / INDEX_CELL_DEG), math.floor(n / INDEX_CELL_DEG) + 1):
        for j in range(math.floor(w / INDEX_CELL_DEG), math.floor(e / INDEX_CELL_DEG) + 1):
            yield i, j


def attach(shapes: dict[str, dict], items: list[dict]) -> dict[str, list[dict]]:
    """Beach id -> items within ATTACH_RADIUS_M, sorted by kind, distance, id.

    `shapes[id]` is {"kind": polygon|line|point, "bbox": (s, w, n, e), ...}.
    """
    index: dict[tuple, list[str]] = {}
    for rid, shape in shapes.items():
        s, w, n, e = shape["bbox"]
        dlat = ATTACH_RADIUS_M / M_PER_DEG_LAT
        dlng = ATTACH_RADIUS_M / (M_PER_DEG_LNG * max(math.cos(math.radians(n if n > 0 else s)), 0.01))
        for cell in _cells(s - dlat, w - dlng, n + dlat, e + dlng):
            index.setdefault(cell, []).append(rid)
    out: dict[str, list[dict]] = {}
    for item in items:
        pts = [(item["latitude"], item["longitude"])] + [p for line in item.get("_lines") or []
                                                         for p in line]
        box = (min(p[0] for p in pts), min(p[1] for p in pts),
               max(p[0] for p in pts), max(p[1] for p in pts))
        for rid in sorted({r for cell in _cells(*box) for r in index.get(cell, [])}):
            got = place_item(item, shapes[rid])
            if got:
                out.setdefault(rid, []).append(got)
    for rid in out:
        out[rid].sort(key=lambda it: (KINDS.index(it["kind"]), it["distance_m"],
                                      it["osm_type"], it["osm_id"]))
    return out


def nearby_hash(items: list[dict]) -> str:
    """SHA-256 over the attached items' type, id, version, and sorted tags."""
    return sha256(sorted([it["osm_type"], it["osm_id"], it["osm_version"],
                          sorted(it["tags"].items())] for it in items))


def counts(items: list[dict]) -> dict[str, int]:
    found = {k: 0 for k in KINDS}
    for it in items:
        found[it["kind"]] += 1
    return {k: v for k, v in found.items() if v}
