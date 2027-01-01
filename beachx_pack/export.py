"""Write pack/ and the app-facing exports (Dart seed, trimmed JSON)."""

from __future__ import annotations

import csv
import json
from collections import Counter
from pathlib import Path

from . import PIPELINE_VERSION, SCHEMA_VERSION
from .blocks import BLOCKS
from .hashing import sha256
from .normalize import DERIVE_KEY
from .score import TIERS
from .sources import MODULES
from .files import listed

CSV_SKIP = ("tags", "alt_names", "bbox", "blocks", "nearby_counts", "nws_grid", "tiles",
            "merged_from", "snorkel_reefs", "spot_depths")
APP_FIELDS = ("id", "name", "latitude", "longitude", "state", "tier", "surface", "access",
              "lifeguard", "seed_space", "osm_type", "osm_id", "osm_url", "osm_version",
              "osm_timestamp", "wikidata", "wikipedia_url", "timezone", "tide_station_id",
              "wave_buoy_id", "county", "place", "public_access", "land_manager_type",
              "designation", "nws_forecast_zone", "nws_grid", "description", "display_name",
              "water_kind", "datum_offset_m", "wet_limit_m", "wave_margin_m")
APP_TABLES = ("places", "features", "cameras", "snorkel_reefs")
SHAPE_DIRS = ("boundaries", "grids", "nearby", *APP_TABLES)

OSM_SOURCES = [
    {"name": "OpenStreetMap via Geofabrik state extracts", "block": "geometry, nearby",
     "url": "https://www.openstreetmap.org/copyright",
     "endpoints": ["https://download.geofabrik.de/north-america/us/"],
     "license": "ODbL-1.0", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
     "attribution": "© OpenStreetMap contributors"},
]


def write_lines_json(path: Path, items: list[dict]) -> None:
    """A JSON array with one record per line: valid JSON that diffs well in git."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(item, ensure_ascii=False, separators=(",", ":")) for item in items]
    path.write_text("[\n" + ",\n".join(lines) + "\n]\n" if lines else "[]\n",
                    encoding="utf-8", newline="\n")


def write_keyed_json(path: Path, mapping: dict) -> None:
    """A JSON object, one key per line, keys sorted."""
    lines = [f"{json.dumps(k)}:{json.dumps(mapping[k], ensure_ascii=False, separators=(',', ':'))}"
             for k in sorted(mapping)]
    path.write_text("{\n" + ",\n".join(lines) + "\n}\n", encoding="utf-8", newline="\n")


def write_csv(path: Path, records: list[dict]) -> None:
    cols = [k for k in records[0] if k not in CSV_SKIP] if records else []
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(cols[:4] + ["alt_names", "bbox_south", "bbox_west", "bbox_north",
                                    "bbox_east"] + cols[4:])
        for r in records:
            bbox = r["bbox"] or [None] * 4
            row = [r[c] for c in cols[:4]] + ["; ".join(r["alt_names"] or [])] + bbox \
                + [r[c] for c in cols[4:]]
            writer.writerow(["" if v is None else "; ".join(map(str, v)) if isinstance(v, list)
                             else v for v in row])


def write_shapes(pack_dir: Path, records: list[dict], extras: dict) -> None:
    """boundaries.json, grids.json, nearby.json and the tables derived from it
    (places.json, features.json, cameras.json, snorkel_reefs.json) beside beaches.json, keyed by
    beach id, one beach per line."""
    for sub in SHAPE_DIRS:
        mapping = {rec["id"]: extras[sub][rec["id"]] for rec in records
                   if extras[sub].get(rec["id"])}
        write_keyed_json(pack_dir / f"{sub}.json", mapping)


def block_summary(records: list[dict], ran: set, statuses: dict, prev: dict | None,
                  run_date: str, dates: dict | None = None) -> dict:
    prev_blocks = (prev or {}).get("blocks") or {}
    out = {}
    for block in BLOCKS:
        pairs = sorted([r["id"], r["blocks"][block.name]["hash"]] for r in records
                       if r["blocks"].get(block.name))
        old = prev_blocks.get(block.name) or {}
        srcs = {}
        for src in block.sources:
            if src in statuses:
                srcs[src] = {k: v for k, v in statuses[src].items()
                             if k not in ("source", "block", "date")}
                srcs[src]["run_date"] = statuses[src].get("date") or run_date  # its own day
            elif (old.get("sources") or {}).get(src):
                srcs[src] = old["sources"][src]
        last = (dates or {}).get(block.name, run_date) if block.name in ran else old.get("last_run")
        out[block.name] = {
            "cadence_days": block.cadence_days,
            "last_run": last,
            "status": "never run" if not last else (
                "ok" if not any((s or {}).get("note") or (s or {}).get("errors")
                                for s in srcs.values()) else "ok with notes"),
            "beaches": len(pairs),
            "pack_hash": sha256(pairs) if pairs else None,
            "sources": srcs,
        }
    return out


def manifest(records: list[dict], extras: dict, run_date: str, report: dict,
             block_stats: dict, prev: dict | None, tile_ids: list[str],
             state: str | None = None, country: str = "US", dates: dict | None = None) -> dict:
    from .cells import VERSION
    from .sources.terrain import MEASURE_VERSION
    from .states import SOURCE as STATE_SOURCE
    blocks = block_summary(records, extras["ran"], extras["statuses"], prev, run_date,
                           dates)
    sources = OSM_SOURCES + [{**MODULES[n].SOURCE, "block": MODULES[n].BLOCK} for n in MODULES] \
        + [{**STATE_SOURCE, "block": "state assignment"}]
    return {
        "name": "BeachX.pack",
        "pipeline_version": PIPELINE_VERSION,
        "schema_version": SCHEMA_VERSION,
        "country": country,
        "state": state,
        "cell_record_version": VERSION,
        "run_date": run_date,
        "derive": DERIVE_KEY,
        # the rules that turn blocks into shapes and cells count too: a rule change
        # changes the pack even when no source did
        "pack_hash": sha256([[b, v["pack_hash"]] for b, v in blocks.items()]
                            + [["derive", DERIVE_KEY], ["cell_record_version", VERSION],
                               ["terrain_measure", MEASURE_VERSION],
                               ["schema", SCHEMA_VERSION],
                               ["app_tables", sha256([extras[t] for t in APP_TABLES])]]),
        "attribution": "© OpenStreetMap contributors (ODbL-1.0). Wikidata facts CC0. "
                       "Wikipedia descriptions CC BY-SA 4.0 (source URL per beach). "
                       "Photos: author and licence per photo, Wikimedia Commons. "
                       "NOAA, NWS, US Census, USGS PAD-US, and USGS 3DEP data are US public "
                       "domain. Snorkel reefs: Florida Fish and Wildlife Conservation "
                       "Commission (FWC-FWRI).",
        "sources": sources,
        "blocks": blocks,
        "tiles": tile_ids,
        "counts": {
            "beaches": len(records),
            "by_tier": {t: sum(r["tier"] == t for r in records) for t in TIERS},
            "by_state": dict(sorted(Counter(r["state"] or "unknown" for r in records).items())),
            "by_country": dict(sorted(Counter(r["country"] for r in records).items())),
            "seed_space": sum(r["seed_space"] for r in records),
            "with_boundary": sum(r["has_boundary"] for r in records),
            "with_grid": sum(r["has_grid"] for r in records),
            "grid_cells": sum(r["cell_count"] or 0 for r in records),
            "with_webcam": sum(bool(r.get("has_webcam")) for r in records),
            "with_photo": sum(bool(r.get("photo_url")) for r in records),
            "with_postal_code": sum(bool(r.get("postal_code")) for r in records),
            "with_sea_bearing": sum(r.get("sea_bearing_degrees") is not None for r in records),
            "places": _kinds(extras["places"]), "features": _kinds(extras["features"]),
            "with_bottom": sum(bool(r.get("bottom")) for r in records),
            "with_snorkel_reef": len(extras["snorkel_reefs"]),
            "spots_with_depth": len({(r["osm_type"], r["osm_id"]) for v in extras["features"].values()
                                     for r in v if r["depth_m"]}),
            "cameras": dict(sorted(Counter(c["rights"] for v in extras["cameras"].values()
                                           for c in v).items())),
            "geometry_pipeline": dict(sorted(report.items())),
            "overrides": extras.get("overrides") or {"applied": 0, "unmatched": []},
            "block_changes": dict(sorted(block_stats.items())),
        },
    }


def _kinds(table: dict) -> dict:
    """Kind -> beaches with at least one."""
    return dict(sorted(Counter(k for v in table.values() for k in {r["kind"] for r in v}).items()))


def write_pack(pack_dir: Path, records: list[dict], extras: dict, man: dict) -> None:
    pack_dir.mkdir(parents=True, exist_ok=True)
    write_lines_json(pack_dir / "beaches.json", records)
    write_csv(pack_dir / "beaches.csv", records)
    write_shapes(pack_dir, records, extras)
    man["files"] = {"beaches": "beaches.json", "csv": "beaches.csv",
                    **{sub: f"{sub}.json" for sub in SHAPE_DIRS}}
    (pack_dir / "manifest.json").write_text(json.dumps(man, indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8", newline="\n")


def update_index(pack_root: Path, man: dict) -> dict:
    """pack/index.json: one entry per state pack, merged with what is there
    (other states are built by other runs). Written atomically."""
    import os
    path = pack_root / "index.json"
    index = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    entries = {(s["country"], s["state"]): s for s in index.get("states", [])}
    country, state = man["country"].lower(), man["state"].lower()
    entries[(country, state)] = {
        "country": country, "state": state, "path": f"{country}/{state}/",
        "beaches": man["counts"]["beaches"], "primary": man["counts"]["by_tier"]["primary"],
        "grid_cells": man["counts"]["grid_cells"], "pack_hash": man["pack_hash"],
        "run_date": man["run_date"], "cell_record_version": man["cell_record_version"],
        "schema_version": SCHEMA_VERSION}
    out = {**index, "name": "BeachX.pack",
           "attribution": "© OpenStreetMap contributors (ODbL-1.0)",
           "states": [entries[k] for k in sorted(entries)]}
    tmp = path.with_suffix(f".json.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    tmp.replace(path)
    return out


def load_pack(pack_dir: Path) -> list[dict]:
    return json.loads((pack_dir / "beaches.json").read_text(encoding="utf-8"))


def load_manifest(pack_dir: Path) -> dict | None:
    path = pack_dir / "manifest.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def load_shapes(pack_dir: Path, sub: str) -> dict:
    """<sub>.json beside beaches.json, or the older <sub>/<STATE>.json files."""
    single = pack_dir / f"{sub}.json"
    if single.exists():
        return json.loads(single.read_text(encoding="utf-8"))
    out: dict = {}
    for path in listed(pack_dir / sub, "*.json"):
        out.update(json.loads(path.read_text(encoding="utf-8")))
    return out


def select(records: list[dict], tier: str) -> list[dict]:
    return records if tier == "all" else [r for r in records if r["tier"] == tier]


def _dart_string(text: str) -> str:
    escaped = (text.replace("\\", "\\\\").replace("'", "\\'").replace("$", "\\$")
               .replace("\n", "\\n"))
    return f"'{escaped}'"


def to_dart(records: list[dict], run_date: str, class_name: str = "PackBeaches") -> str:
    year, month, day = (int(p) for p in run_date.split("-"))
    rows = "\n".join(
        f"      beach({_dart_string(r['id'])}, {_dart_string(r['name'])}, "
        f"{r['latitude']:.5f}, {r['longitude']:.5f}),"
        for r in records)
    return f"""// GENERATED by BeachX.pack (python3 -m beachx_pack export --dart). Do not edit.
// Data © OpenStreetMap contributors, ODbL-1.0. Pack run {run_date}.
import '../core/device_stamp.dart';
import '../models/beach.dart';

/// Catalog beaches from BeachX.pack. Missing rows are inserted. Existing rows stay.
abstract final class {class_name} {{
  static final stamp = DeviceStamp(
    deviceComputedAt: DateTime.utc({year}, {month}, {day}),
    deviceId: 'catalog',
    revision: 1,
    localOnly: false,
  );

  static List<Beach> beaches() {{
    Beach beach(String id, String name, double latitude, double longitude) {{
      return Beach(
        id: id,
        name: name,
        latitude: latitude,
        longitude: longitude,
        official: true,
        stamp: stamp,
      );
    }}

    return [
{rows}
    ];
  }}
}}
"""


def to_app_json(records: list[dict], pack_dir: Path, *, boundaries: bool, grids: bool,
                nearby: bool, run_date: str) -> dict:
    extra = {name: load_shapes(pack_dir, name) for name, on in
             (("boundaries", boundaries), ("grids", grids), ("nearby", nearby)) if on}
    key = {"boundaries": "boundary", "grids": "grid", "nearby": "nearby"}
    items = []
    for r in records:
        item = {k: r.get(k) for k in APP_FIELDS}
        for name, shapes in extra.items():
            item[key[name]] = shapes.get(r["id"])
        items.append(item)
    return {"run_date": run_date,
            "attribution": "© OpenStreetMap contributors (ODbL-1.0); descriptions from "
                           "Wikipedia (CC BY-SA 4.0)",
            "count": len(items), "beaches": items}
