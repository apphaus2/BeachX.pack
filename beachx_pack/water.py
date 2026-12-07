"""Water near beaches: the OSM coastline, water polygons, and river lines.

A third Overpass query per tile (raw/<st>/<run-month>/osm_water/) returns every
`natural=coastline` way, every water polygon (`natural=water`,
`waterway=riverbank`, and the older `landuse=reservoir` still on many
reservoirs), and every river, canal, and stream centre line
(`waterway=river|canal|stream` ways) within SEARCH_M of a beach in the tile,
with full geometry. The build finds the stretch of each beach's boundary that meets
the water (the water edge), turns the grid so +y points up the beach, and
measures each cell's distance to the water edge.
"""

from __future__ import annotations

import re

SEARCH_M = 500
RIVER = {"river", "canal", "stream", "riverbank", "ditch", "drain", "oxbow", "rapids"}
SEA_WATER = {"lagoon", "harbour", "bay", "cove", "tidal_pool", "sea", "strait", "fjord"}
OPENS_TO_SEA_M = 10.0  # a water polygon this close to the coastline opens to the sea

# A river, canal, or stream mapped only as a centre line becomes a strip of
# water this wide, centred on the line: the OSM `width` tag in metres when it
# reads as a number ("12", "12 m", "12m"), else a typical width for the type.
# The strip is `river` water. It fills in only where no water polygon or
# coastline water already is (shore.Water). Changing a width changes
# normalize.DERIVE_KEY, so every shape is recomputed.
LINE_WIDTH_M = {"river": 20.0, "canal": 10.0, "stream": 5.0}
WIDTH_TAG = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(?:m|metres?|meters?)?\s*$", re.IGNORECASE)

# Where a beach's water came from (the record's `water_source`).
COASTLINE, AREA, RIVER_LINE = "coastline", "area", "river_line"


def build_query(bbox: tuple[float, float, float, float]) -> str:
    """Beaches in the tile, then coastline, water polygons, and river centre
    lines near them, then the same `around` canary as the nearby query."""
    s, w, n, e = bbox
    box = f"({s},{w},{n},{e})"
    r = f"{SEARCH_M:g}"
    lines = [
        "[out:json][timeout:600];",
        f'(nwr["natural"="beach"]{box}; nwr["leisure"="beach_resort"]{box};)->.b;',
        "(",
        f'  way["natural"="coastline"](around.b:{r});',
        f'  way["natural"="water"](around.b:{r});',
        f'  relation["natural"="water"](around.b:{r});',
        f'  way["waterway"="riverbank"](around.b:{r});',
        f'  relation["waterway"="riverbank"](around.b:{r});',
        f'  way["landuse"="reservoir"](around.b:{r});',
        f'  relation["landuse"="reservoir"](around.b:{r});',
        f'  way["waterway"~"^(river|stream|canal)$"](around.b:{r});',
        ");",
        "out geom qt;",
        ".b out count;",
        'nwr["natural"="beach"](around.b:1);',
        "out count;",
    ]
    return "\n".join(lines) + "\n"


# The five Great Lakes by Wikidata id, names as a fallback. OSM maps them as
# natural=water multipolygons (Lake Erie is relation 4039900), not coastline.
GREAT_LAKES_QIDS = {"Q1066", "Q1169", "Q1383", "Q5492", "Q1062"}  # Superior, Michigan, Huron, Erie, Ontario
GREAT_LAKES_NAMES = {"Lake Superior", "Lake Michigan", "Lake Huron", "Lake Erie", "Lake Ontario"}


def is_great_lake(tags: dict) -> bool:
    return tags.get("natural") == "water" and (tags.get("wikidata") in GREAT_LAKES_QIDS
                                               or tags.get("name") in GREAT_LAKES_NAMES)


def kind_of(tags: dict) -> str | None:
    """sea (coastline, or salt or tidal water), lake, or river. A lake
    polygon that touches the coastline is turned into sea later
    (normalize.WaterIndex), since it opens to the sea."""
    if tags.get("natural") == "coastline":
        return "sea"
    if tags.get("water") in SEA_WATER or tags.get("salt") == "yes" or tags.get("tidal") == "yes":
        return "sea"
    if tags.get("waterway") == "riverbank" or tags.get("water") in RIVER:
        return "river"
    if tags.get("natural") == "water" or tags.get("landuse") == "reservoir":
        return "lake"
    return None


def line_width_m(tags: dict) -> float | None:
    """The strip width in metres of a river, canal, or stream centre line, or
    None when the tags are not one. Only for an element kind_of has no kind
    for: a waterway that is also tagged as a water area is that area."""
    default = LINE_WIDTH_M.get(tags.get("waterway"))
    if default is None:
        return None
    m = WIDTH_TAG.match(tags.get("width") or "")
    return float(m.group(1)) if m and float(m.group(1)) > 0 else default
