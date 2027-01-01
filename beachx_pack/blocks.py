"""Named data blocks, each with its own cadence, sources, and output fields.

A pull runs or skips whole blocks. A build always rebuilds every record: a
block pulled in this run comes from raw/<st>/<run-month>/, any other block comes
unchanged from the previous pack with its old pulled_at, and a block that was never
pulled is null.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from .files import listed


@dataclass(frozen=True)
class Block:
    name: str
    cadence_days: int
    sources: tuple[str, ...]  # modules under beachx_pack/sources/ (or the OSM pulls)
    per_point: bool  # True: one request per beach, primary and secondary only
    fields: tuple[str, ...]  # record fields this block owns (beyond geometry)
    what: str


BLOCKS: tuple[Block, ...] = (
    Block("geometry", 365, ("osm", "osm_water"), False, (),
          "OSM beach tags and geometry, and the coastline, water polygons, and river lines "
          "near them: boundary, water edge, area, score, tier, grid"),
    Block("nearby", 90, ("osm_nearby",), False,
          ("nearby_counts", "has_webcam", "has_surf_spot"),
          "webcams, amenities, food, shops, lifeguard posts, surf spots, launches, reefs, "
          "rocky shore, piers, and courts within 300 m"),
    Block("stations", 365, ("tides", "buoys", "datums", "waves"), False,
          ("tide_station_id", "tide_station_name", "tide_station_distance_km",
           "wave_buoy_id", "wave_buoy_name", "wave_buoy_distance_km",
           "tide_datum_station_id", "tide_mhw_above_msl_m", "tide_mhw_above_navd88_m",
           "tide_hat_above_mhw_m", "tide_navd88_station_id", "tide_hat_station_id",
           "wave_typical_m", "wave_margin_m", "wave_margin_source"),
          "nearest NOAA CO-OPS tide station and NDBC buoy (two downloads), the station's "
          "tidal datums, and the buoy's typical wave height"),
    Block("places", 730, ("census", "timezone", "gazetteer", "zcta"), True,
          ("county", "county_fips", "place", "place_fips", "census_state", "timezone",
           "nearest_place", "nearest_place_km", "nearest_place_state", "postal_code"),
          "Census county and place (per point), time zone (table, every tier), nearest "
          "Census place and postal code (one download each, every tier)"),
    Block("land", 365, ("padus",), False,
          ("public_access", "land_manager_type", "land_manager_name", "designation",
           "padus_unit_name"),
          "PAD-US public access, manager, designation: one state download, looked up "
          "locally for every beach"),
    Block("weather", 365, ("nws",), True,
          ("nws_forecast_zone", "nws_county_zone", "nws_office", "nws_grid"),
          "NWS forecast zone, county zone, office, grid"),
    Block("wiki", 90, ("wikidata", "wikipedia"), True,
          ("wikidata_label", "wikidata_sitelinks", "wikidata_is_beach", "wikidata_is_park",
           "description", "description_license", "description_source_url"),
          "Wikidata sitelinks and facts, Wikipedia first paragraph (primary only)"),
    Block("photo", 365, ("commons",), True,
          ("photo_url", "photo_page_url", "photo_author", "photo_license", "photo_license_url",
           "photo_source"),
          "One free-licensed Wikimedia Commons photo with its credit"),
    Block("underwater", 365, ("snorkelreefs", "spotdepth", "bottom"), False,
          ("snorkel_reefs", "spot_depths", "bottom"),
          "Florida's snorkel reefs, the depth at mapped snorkel and dive points, and what the "
          "bottom off a Hawaii beach is made of"),
    Block("terrain", 730, ("terrain",), False,
          ("terrain_source", "terrain_project", "terrain_flight_start", "terrain_flight_end",
           "terrain_resolution_m", "terrain_datum", "terrain_lowest_m", "terrain_water_m"),
          "USGS 3DEP height per grid cell, one 5 m raster per 20 km cluster"),
)
BY_NAME = {b.name: b for b in BLOCKS}
NAMES = tuple(b.name for b in BLOCKS)
SOURCE_BLOCK = {src: b.name for b in BLOCKS for src in b.sources}


def parse_list(text: str | None, allowed: tuple[str, ...], what: str) -> list[str]:
    if not text:
        return []
    items = [p.strip() for p in text.split(",") if p.strip()]
    bad = [p for p in items if p not in allowed]
    if bad:
        raise ValueError(f"unknown {what}: {', '.join(bad)} (known: {', '.join(allowed)})")
    return items


def is_due(name: str, manifest: dict | None, today: date) -> bool:
    """Due when the block's cadence has elapsed since its last_run. Every block
    is due when there is no pack yet."""
    info = ((manifest or {}).get("blocks") or {}).get(name) or {}
    last = info.get("last_run")
    if not last:
        return True
    return (today - date.fromisoformat(last)).days >= BY_NAME[name].cadence_days


def choose(blocks: str | None, skip: str | None, due: bool, manifest: dict | None,
           today: date) -> list[str]:
    chosen = parse_list(blocks, NAMES, "block") or list(NAMES)
    skipped = set(parse_list(skip, NAMES, "block"))
    chosen = [b for b in NAMES if b in chosen and b not in skipped]
    if due:
        chosen = [b for b in chosen if is_due(b, manifest, today)]
    return chosen


def status_dir(raw_dir: Path) -> Path:
    return raw_dir / "_status"


def write_status(raw_dir: Path, source: str, status: dict) -> None:
    folder = status_dir(raw_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{source}.json"
    tmp = path.with_suffix(f".json.{os.getpid()}.tmp")  # atomic: the queues run side by side
    status = {"date": today_utc(), **status}  # the day this source last ran
    tmp.write_text(json.dumps({"source": source, "block": SOURCE_BLOCK[source], **status},
                              indent=1) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


def today_utc() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def run_date(raw_dir: Path) -> str:
    """The run date a build stamps on the pack (pulled_at, last_run, the
    manifest): the newest day a source in this run folder last ran. A month
    folder with no dated status files stands for its first day."""
    days = [s["date"] for s in read_statuses(raw_dir).values() if s.get("date")]
    return max(days) if days else f"{raw_dir.name}-01"


def block_dates(raw_dir: Path) -> dict[str, str]:
    """Block -> the newest day one of its own sources ran, so a block pulled
    later in the month does not make the others look newer than they are."""
    out: dict[str, str] = {}
    for s in read_statuses(raw_dir).values():
        if s.get("date") and not s.get("skipped"):
            out[s["block"]] = max(out.get(s["block"], ""), s["date"])
    return out


def read_statuses(raw_dir: Path) -> dict[str, dict]:
    return {p.stem: json.loads(p.read_text(encoding="utf-8"))
            for p in listed(status_dir(raw_dir), "*.json")}


def ran_blocks(raw_dir: Path) -> set[str]:
    """Blocks with at least one source status file in this run's raw folder."""
    return {s["block"] for s in read_statuses(raw_dir).values()}
