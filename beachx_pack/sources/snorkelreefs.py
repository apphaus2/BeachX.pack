"""Florida's artificial reefs put down for snorkelling. Credit to the state on every row.

One download of the state's whole list (raw/<st>/<run-month>/snorkelreefs/reefs.json), Florida
only. A reef is kept when the state's own name or description says "snorkel" and it lies within
300 m of a beach. Its depth and height are the state's, in feet there and in metres here. The
state says it has not itself checked most of the positions, and gives no tide level for the depth.
"""

from __future__ import annotations

import json
from pathlib import Path

from ..http import request_json
from .common import now, write_json

NAME = "snorkelreefs"
BLOCK = "underwater"
STATE = "FL"
SERVICE = ("https://gis.myfwc.com/mapping/rest/services/Open_Data/"
           "Artificial_Reef_Locations_in_Florida/MapServer")
URL = SERVICE + "/12/query"
FIELDS = ("snorkel_reefs",)
CREDIT = "Florida Fish and Wildlife Conservation Commission (FWC-FWRI)"
LICENSE = "No formal licence stated; credit to FWC-FWRI requested; not for navigation"
SOURCE = {"name": "Artificial Reef Locations in Florida, FWC Division of Marine Fisheries Management",
          "url": SERVICE, "license": LICENSE, "attribution": CREDIT}
ASKED = "DeployID,Name,Description,Depth,Relief,DeployDate"
PAGE = 1000
FOOT_M = 0.3048


def _page(url_answer: dict) -> None:
    from ..http import FetchError
    if "features" not in url_answer:
        raise FetchError("no features in the answer")


def pull(raw_dir: Path, records: list[dict], opts: dict, log=print) -> dict:
    status = {"calls": 0, "ok": 0, "errors": 0, "cached": 0, "endpoint": URL, "note": None}
    if not any(r.get("state") == STATE for r in records):
        return {**status, "eligible": 0}
    path = raw_dir / NAME / "reefs.json"
    if path.exists() and not opts.get("force"):
        return {**status, "eligible": 1, "cached": 1}
    reefs: list[dict] = []
    while True:
        status["calls"] += 1
        _, got = request_json([URL], params={
            "where": "1=1", "outFields": ASKED, "outSR": 4326, "returnGeometry": "true",
            "orderByFields": "OBJECTID", "resultOffset": len(reefs), "resultRecordCount": PAGE,
            "f": "json"}, timeout=60, attempts=3, backoff=5, validate=_page, log=log)
        reefs += got["features"]
        status["ok"] += 1
        if len(got["features"]) < PAGE:
            break
    write_json(path, {"url": URL, "fetched_at": now(), "features": reefs})
    log(f"  {NAME}: {len(reefs)} reefs listed, {sum(map(for_snorkelling, reefs))} for snorkelling")
    return {**status, "eligible": 1}


def for_snorkelling(reef: dict) -> bool:
    a = reef["attributes"]
    return "snorkel" in f"{a.get('Name')} {a.get('Description')}".lower() and bool(reef.get("geometry"))


def _metres(feet) -> float | None:
    return round(feet * FOOT_M, 1) if feet else None


def _placed(text: str | None) -> str | None:
    """MM/DD/YYYY as YYYY-MM-DD; "00" marks an unknown month or day, so only the known part."""
    parts = (text or "").split("/")
    if len(parts) != 3 or len(parts[2]) != 4:
        return None
    month, day, year = parts
    return year if month == "00" else f"{year}-{month}" if day == "00" else f"{year}-{month}-{day}"


def fresh(raw_dir: Path, records: list[dict]) -> dict[str, dict] | None:
    path = raw_dir / NAME / "reefs.json"
    if not path.exists():
        return None
    from ..nearby import ATTACH_RADIUS_M, distance_m, shape_of
    reefs = [r for r in json.loads(path.read_text(encoding="utf-8"))["features"] if for_snorkelling(r)]
    out = {}
    for rec in records:
        shape, rows = shape_of(rec, rec["_shape"]), []
        for reef in reefs:
            lat, lng, a = reef["geometry"]["y"], reef["geometry"]["x"], reef["attributes"]
            if abs(lat - rec["latitude"]) > 0.5 or abs(lng - rec["longitude"]) > 0.5:
                continue
            d = distance_m(lat, lng, shape)
            if d <= ATTACH_RADIUS_M:
                rows.append({"name": " ".join(a["Name"].split()), "latitude": round(lat, 6),
                             "longitude": round(lng, 6), "distance_m": round(d, 1),
                             "depth_m": _metres(a.get("Depth")), "height_m": _metres(a.get("Relief")),
                             "placed_on": _placed(a.get("DeployDate")), "source_id": a["DeployID"]})
        out[rec["id"]] = {"snorkel_reefs": sorted(rows, key=lambda r: (r["distance_m"], r["source_id"]))
                          or None}
    return out


def rows(rec: dict) -> list[dict]:
    """The pack's `snorkel_reefs` rows of a beach, each with its source, licence, and credit."""
    return [{**r, "source_url": SERVICE, "license": LICENSE, "credit": CREDIT}
            for r in rec.get("snorkel_reefs") or []]
