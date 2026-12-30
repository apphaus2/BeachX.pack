"""Census ZIP Code Tabulation Areas: the postal code at every beach. Public domain.

One national file (the 2020 areas at 1:500,000), downloaded once into
raw/downloads/zcta/ and looked up locally. A tabulation area follows the ZIP
code most addresses in it use, so it can differ from the postal service's
answer near an edge, and land with no addresses has none.
"""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

from .common import download, downloads_dir, missing, now, write_json

NAME = "zcta"
BLOCK = "places"
FILE = "cb_2020_us_zcta520_500k.zip"
URL = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{FILE}"
FIELDS = ("postal_code",)
SOURCE = {"name": "US Census ZIP Code Tabulation Areas (2020)", "url": URL,
          "license": "Public domain (US government work)", "attribution": "US Census Bureau"}
NEAR_M = 1000.0  # sand drawn outside every area (the outlines are coarse) takes one this close


def load_areas(boxes: list[tuple[float, float, float, float]], log=print) -> list:
    """The areas whose box meets one of `boxes` (s, w, n, e)."""
    import struct
    from ..states import State, read_dbf, read_shp
    path = download(URL, downloads_dir() / NAME / FILE, log=log)
    with zipfile.ZipFile(path) as z:
        name = lambda ext: next(n for n in z.namelist() if n.endswith(ext))  # noqa: E731
        rows, data = read_dbf(z.read(name(".dbf"))), z.read(name(".shp"))
    wanted, pos, i = set(), 100, 0
    while pos + 8 <= len(data):
        _, words = struct.unpack(">ii", data[pos:pos + 8])
        if words * 2 >= 36:
            w, s, e, n = struct.unpack("<4d", data[pos + 12:pos + 44])
            if any(s <= bn and n >= bs and w <= be and e >= bw for bs, bw, bn, be in boxes):
                wanted.add(i)
        pos += 8 + words * 2
        i += 1
    shapes = read_shp(data, wanted)
    return [State(rows[i]["ZCTA5CE20"], rows[i]["ZCTA5CE20"], "", shapes[i]) for i in sorted(shapes)]


def lookup(areas: list, records: list[dict]) -> dict[str, dict]:
    out = {}
    pad = 0.02
    for r in records:
        lat, lng = r["_point"]
        near = [a for a in areas if a.bbox[0] - pad <= lat <= a.bbox[2] + pad
                and a.bbox[1] - pad <= lng <= a.bbox[3] + pad]
        hit = next((a.code for a in near if a.contains(lat, lng)), None)
        if hit is None and near:
            d, code = min((a.distance_m(lat, lng, NEAR_M), a.code) for a in near)
            hit = code if d <= NEAR_M else None
        out[r["id"]] = {"postal_code": hit}
    return out


def pull(raw_dir: Path, records: list[dict], opts: dict, log=print) -> dict:
    path = raw_dir / NAME / "postal.json"
    if path.exists() and not opts.get("force") and not missing(path, records):
        log(f"  {NAME}: cached")
        return {"calls": 0, "ok": 0, "errors": 0, "cached": 1, "endpoint": URL, "note": None}
    cells = {(int(r["_point"][0] // 0.5), int(r["_point"][1] // 0.5)) for r in records}
    boxes = [(i * .5 - .02, j * .5 - .02, i * .5 + .52, j * .5 + .52) for i, j in sorted(cells)]
    found = lookup(load_areas(boxes, log), records)
    write_json(path, {"fetched_at": now(), "file": FILE, "beaches": found})
    log(f"  {NAME}: {sum(bool(v['postal_code']) for v in found.values())} of {len(found)} beaches")
    return {"calls": 1, "ok": 1, "errors": 0, "cached": 0, "endpoint": URL, "note": None}


def fresh(raw_dir: Path, records: list[dict]) -> dict[str, dict] | None:
    path = raw_dir / NAME / "postal.json"
    return json.loads(path.read_text(encoding="utf-8"))["beaches"] if path.exists() else None
