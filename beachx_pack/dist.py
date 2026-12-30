"""dist: one state's committed JSON pack -> dist/<country>-<state>.sqlite.xz.

The phone downloads the compressed SQLite file, unpacks it once, and opens it
read-only. dist/ holds exactly the files of a release (`index.json`,
`world.sqlite.xz`, `us-hi.sqlite.xz`), flat because release files have no
folders, and is git-ignored: the JSON under pack/ is the reviewed source.

Compression is the one QRX.pack and VoiceLib.pack use: one xz stream, LZMA2
preset 6 (an 8 MiB dictionary, so a phone needs about 9 MB to unpack), CRC64.
The same pack gives the same bytes (rows inserted in id order, VACUUM, xz
carries no name or time), so the sha256 in the index only changes with the pack.
"""

from __future__ import annotations

import hashlib
import json
import lzma
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from . import SCHEMA_VERSION, cells
from .export import load_manifest, load_pack, load_shapes

XZ_PRESET = 6
XZ_CHECK = lzma.CHECK_CRC64
SUFFIX = ".xz"
MANIFEST = """
CREATE TABLE manifest (
  country TEXT NOT NULL, state TEXT NOT NULL, run_date TEXT NOT NULL, pack_hash TEXT NOT NULL,
  cell_record_version INTEGER NOT NULL, schema_version INTEGER NOT NULL,
  attribution TEXT NOT NULL, json TEXT NOT NULL);
"""
SCHEMA = MANIFEST + """
CREATE TABLE beaches (
  id TEXT PRIMARY KEY, name TEXT, display_name TEXT NOT NULL,
  latitude REAL NOT NULL, longitude REAL NOT NULL, state TEXT, country TEXT,
  tier TEXT NOT NULL, score INTEGER NOT NULL, seed_space INTEGER NOT NULL,
  surface TEXT, access TEXT, lifeguard TEXT, water_kind TEXT, water_source TEXT,
  orientation TEXT, area_m2 REAL, cell_count INTEGER, timezone TEXT,
  tide_station_id TEXT, wave_buoy_id TEXT, datum_offset_m REAL, wet_limit_m REAL,
  wave_margin_m REAL, osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL, osm_url TEXT NOT NULL,
  wikidata TEXT, wikipedia_url TEXT, description TEXT, description_source_url TEXT,
  city TEXT, city_is_nearest INTEGER, postal_code TEXT, water_edge_m REAL,
  sea_bearing_degrees REAL, has_camera INTEGER NOT NULL, has_surf_spot INTEGER NOT NULL,
  photo_url TEXT, photo_page_url TEXT, photo_author TEXT, photo_license TEXT,
  photo_license_url TEXT, photo_source TEXT,
  json TEXT NOT NULL);
CREATE INDEX beaches_latitude_longitude ON beaches (latitude, longitude);
CREATE TABLE boundaries (
  beach_id TEXT PRIMARY KEY, rings TEXT NOT NULL, holes TEXT, parts TEXT, water_edge TEXT);
CREATE TABLE grids (
  beach_id TEXT PRIMARY KEY, anchor_latitude REAL NOT NULL, anchor_longitude REAL NOT NULL,
  heading_degrees REAL NOT NULL, cell_size_m REAL NOT NULL, cell_count INTEGER NOT NULL,
  x_min INTEGER NOT NULL, x_max INTEGER NOT NULL, y_min INTEGER NOT NULL, y_max INTEGER NOT NULL,
  cell_record_version INTEGER NOT NULL, rows BLOB NOT NULL);
CREATE TABLE nearby (
  beach_id TEXT NOT NULL, kind TEXT NOT NULL, osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL,
  name TEXT, latitude REAL NOT NULL, longitude REAL NOT NULL, distance_m REAL,
  website TEXT, webcam_url TEXT, tags TEXT NOT NULL);
CREATE INDEX nearby_beach_id ON nearby (beach_id);
CREATE TABLE places (
  beach_id TEXT NOT NULL, kind TEXT NOT NULL, subtype TEXT, name TEXT NOT NULL,
  named INTEGER NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
  distance_m REAL NOT NULL, osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL);
CREATE INDEX places_beach_id ON places (beach_id);
CREATE TABLE features (
  beach_id TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
  named INTEGER NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
  distance_m REAL NOT NULL, osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL);
CREATE INDEX features_beach_id ON features (beach_id);
CREATE TABLE cameras (
  beach_id TEXT NOT NULL, name TEXT NOT NULL, named INTEGER NOT NULL, url TEXT NOT NULL,
  still_url TEXT, credit TEXT, rights TEXT NOT NULL, rights_source TEXT, view TEXT,
  latitude REAL NOT NULL, longitude REAL NOT NULL, distance_m REAL NOT NULL, osm_type TEXT,
  osm_id INTEGER);
CREATE INDEX cameras_beach_id ON cameras (beach_id);
"""
BEACH_COLUMNS = ("id", "name", "display_name", "latitude", "longitude", "state", "country", "tier",
                 "score", "seed_space", "surface", "access", "lifeguard", "water_kind",
                 "water_source", "orientation", "area_m2", "cell_count", "timezone", "tide_station_id",
                 "wave_buoy_id", "datum_offset_m", "wet_limit_m", "wave_margin_m", "osm_type",
                 "osm_id", "osm_url", "wikidata", "wikipedia_url", "description",
                 "description_source_url", "city", "city_is_nearest", "postal_code",
                 "water_edge_m", "sea_bearing_degrees", "has_camera", "has_surf_spot",
                 "photo_url", "photo_page_url", "photo_author", "photo_license",
                 "photo_license_url", "photo_source")
FLAGS = ("seed_space", "has_camera", "has_surf_spot")
TABLES = {
    "places": ("kind", "subtype", "name", "named", "latitude", "longitude", "distance_m",
               "osm_type", "osm_id"),
    "features": ("kind", "name", "named", "latitude", "longitude", "distance_m", "osm_type",
                 "osm_id"),
    "cameras": ("name", "named", "url", "still_url", "credit", "rights", "rights_source", "view", "latitude",
                "longitude", "distance_m", "osm_type", "osm_id")}
WORLD_SCHEMA = MANIFEST + """
CREATE TABLE beaches (
  id TEXT PRIMARY KEY, display_name TEXT NOT NULL, latitude REAL NOT NULL,
  longitude REAL NOT NULL, state TEXT, country TEXT NOT NULL, pack TEXT NOT NULL,
  tier TEXT NOT NULL, photo_url TEXT, photo_page_url TEXT, photo_author TEXT,
  photo_license TEXT, photo_license_url TEXT, has_camera INTEGER NOT NULL,
  has_surf_spot INTEGER NOT NULL);
"""


def _json(value) -> str | None:
    return None if value is None else json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _open(path: Path, schema: str, man: dict) -> sqlite3.Connection:
    if path.exists():
        path.unlink()
    db = sqlite3.connect(path)
    db.execute("PRAGMA page_size = 4096")
    db.execute("PRAGMA journal_mode = OFF")
    db.executescript(schema)
    db.execute("INSERT INTO manifest VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (
        man["country"].lower(), man["state"].lower(), man["run_date"], man["pack_hash"],
        man["cell_record_version"], SCHEMA_VERSION, man["attribution"], _json(man)))
    return db


def _close(db: sqlite3.Connection) -> None:
    db.commit()
    db.execute("VACUUM")
    db.close()


def write_world(pack_dir: Path, path: Path) -> dict:
    """The world pack as one SQLite file: manifest and light beach rows."""
    from .world import COLUMNS
    man, rows = load_manifest(pack_dir), load_pack(pack_dir)
    db = _open(path, WORLD_SCHEMA, man)
    db.executemany(f"INSERT INTO beaches VALUES ({','.join('?' * len(COLUMNS))})",
                   [tuple(r[c] for c in COLUMNS) for r in sorted(rows, key=lambda r: r["id"])])
    _close(db)
    return man


def write_sqlite(pack_dir: Path, path: Path) -> dict:
    """The state pack as one SQLite file. Returns its counts."""
    man = load_manifest(pack_dir)
    records = sorted(load_pack(pack_dir), key=lambda r: r["id"])
    boundaries = load_shapes(pack_dir, "boundaries")
    grids = load_shapes(pack_dir, "grids")
    nearby = load_shapes(pack_dir, "nearby")
    db = _open(path, SCHEMA, man)
    marks = ",".join("?" * (len(BEACH_COLUMNS) + 1))
    db.executemany(f"INSERT INTO beaches VALUES ({marks})", [
        tuple(int(bool(r.get(c))) if c in FLAGS else r.get(c) for c in BEACH_COLUMNS) + (_json(r),)
        for r in records])
    ids = [r["id"] for r in records]
    db.executemany("INSERT INTO boundaries VALUES (?, ?, ?, ?, ?)", [
        (rid, _json(b["rings"]), _json(b.get("holes")), _json(b.get("parts")),
         _json(b.get("water_edge"))) for rid in ids if (b := boundaries.get(rid))])
    rows = []
    for rid in ids:
        g = grids.get(rid)
        if not g:
            continue
        a = g["anchor"]
        rows.append((rid, a["latitude"], a["longitude"], a["heading_degrees"], g["cell_size_m"],
                     g["cell_count"], g["x_min"], g["x_max"], g["y_min"], g["y_max"],
                     g["cell_record_version"], cells.unb64(g["rows"])))
    db.executemany(f"INSERT INTO grids VALUES ({','.join('?' * 12)})", rows)
    db.executemany(f"INSERT INTO nearby VALUES ({','.join('?' * 11)})", [
        (rid, it["kind"], it["osm_type"], it["osm_id"], it.get("name"), it["latitude"],
         it["longitude"], it.get("distance_m"), it.get("website"), it.get("webcam_url"),
         _json(it.get("tags") or {})) for rid in ids for it in nearby.get(rid, [])])
    for table, cols in TABLES.items():
        found = load_shapes(pack_dir, table)
        db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * (len(cols) + 1))})", [
            (rid, *(it.get(c) for c in cols)) for rid in ids for it in found.get(rid, [])])
    _close(db)
    return {"beaches": len(records), "grids": len(rows), "cells": sum(r[5] for r in rows),
            "manifest": man}


def xz_file(src: Path, dst: Path) -> None:
    """src as one xz stream at dst, replaced whole."""
    tmp = dst.with_name(f"{dst.name}.{os.getpid()}.tmp")
    packer = lzma.LZMACompressor(format=lzma.FORMAT_XZ, check=XZ_CHECK, preset=XZ_PRESET)
    with open(src, "rb") as fin, open(tmp, "wb") as out:
        while chunk := fin.read(1 << 20):
            out.write(packer.compress(chunk))
        out.write(packer.flush())
    tmp.replace(dst)


def _database(out: Path, write) -> tuple[dict, dict]:
    """Write, compress, and measure one SQLite file. Returns (its entry in `files`, what write
    returned). A pack can gain files of other kinds; the app skips a kind it does not know."""
    out.parent.mkdir(parents=True, exist_ok=True)
    plain = out.with_name(out.name.removesuffix(SUFFIX))
    got = write(plain)
    xz_file(plain, out)
    raw_size = plain.stat().st_size
    plain.unlink()
    data = out.read_bytes()
    return {"kind": "database", "path": out.name, "compression": "xz", "size": len(data),
            "unpacked_size": raw_size, "sha256": hashlib.sha256(data).hexdigest()}, got


def build(pack_dir: Path, dist_root: Path) -> dict:
    """dist/<country>-<state>.sqlite.xz and its entry in dist/index.json."""
    man = load_manifest(pack_dir)
    country, state = man["country"].lower(), man["state"].lower()
    name = f"{country}-{state}.sqlite{SUFFIX}"
    file, counts = _database(dist_root / name, lambda p: write_sqlite(pack_dir, p))
    entry = {"country": country, "state": state, "files": [file],
             "pack_hash": man["pack_hash"],
             "beaches": counts["beaches"], "grids": counts["grids"], "cells": counts["cells"],
             "cell_record_version": man["cell_record_version"], "schema_version": SCHEMA_VERSION,
             "run_date": man["run_date"],
             "built": datetime.now(timezone.utc).date().isoformat()}
    index = _index(dist_root)
    entries = {(e["country"], e["state"]): e for e in index.get("states", [])}
    entries[(country, state)] = entry
    replace_json(dist_root / "index.json", {**index, "states": [entries[k] for k in sorted(entries)]})
    return entry


def build_world(pack_root: Path, dist_root: Path) -> dict | None:
    """dist/world.sqlite.xz and `world` in dist/index.json. None when there is no world pack."""
    if not (pack_root / "world" / "manifest.json").exists():
        return None
    file, man = _database(dist_root / "world.sqlite.xz",
                            lambda p: write_world(pack_root / "world", p))
    entry = {"files": [file], "pack_hash": man["pack_hash"],
             "beaches": man["counts"]["beaches"], "schema_version": SCHEMA_VERSION,
             "run_date": man["run_date"],
             "built": datetime.now(timezone.utc).date().isoformat()}
    replace_json(dist_root / "index.json", {**_index(dist_root), "world": entry})
    return entry


def _index(dist_root: Path) -> dict:
    path = dist_root / "index.json"
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {"name": "BeachX.pack", "attribution": "© OpenStreetMap contributors (ODbL-1.0)",
            **{k: old[k] for k in ("states", "world") if k in old}}


def replace_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
                   encoding="utf-8", newline="\n")
    tmp.replace(path)
