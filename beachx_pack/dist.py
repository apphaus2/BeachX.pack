"""dist: one state's committed JSON pack -> dist/<country>-<state>.pak.

A .pak is one file the phone downloads whole and unpacks once: a tar, xz
compressed, that holds

    us-ca.index   JSON, always first: what the pack is and every file in it
    us-ca.db      the database, opened read-only
    photos/*.jpg  the beach photos, named by the database's photo_file

and has room for more. The compression is the one
QRX.pack and VoiceLib.pack use: one xz stream, LZMA2 preset 6 (an 8 MiB
dictionary, so a phone needs about 9 MB to unpack), CRC64.

dist/ holds exactly the files of a release (`index.json`, `world.pak`,
`us-hi.pak`) and is git-ignored: the JSON under pack/ is the reviewed source.
The same pack gives the same bytes (rows inserted in id order, VACUUM, no times
or owners in the tar), so the sha256 in index.json only changes with the pack.
"""

from __future__ import annotations

import hashlib
import io
import json
import lzma
import os
import sqlite3
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import SCHEMA_VERSION, cells, photos
from .appkinds import FACTS
from .export import load_manifest, load_pack, load_shapes
from .sources import bottom

XZ_PRESET = 6
XZ_CHECK = lzma.CHECK_CRC64
PAK_FORMAT = 1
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
  photo_license_url TEXT, photo_source TEXT, photo_file TEXT,
  bottom TEXT, bottom_source TEXT, bottom_license TEXT,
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
  distance_m REAL NOT NULL, osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL,
  phone TEXT, email TEXT, website TEXT);
CREATE INDEX places_beach_id ON places (beach_id);
CREATE TABLE features (
  beach_id TEXT NOT NULL, kind TEXT NOT NULL, name TEXT NOT NULL,
  named INTEGER NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
  distance_m REAL NOT NULL, osm_type TEXT NOT NULL, osm_id INTEGER NOT NULL,
  surface TEXT, fee TEXT, access TEXT, opening_hours TEXT, trailer TEXT, description TEXT,
  depth_m REAL, depth_source TEXT, depth_license TEXT);
CREATE INDEX features_beach_id ON features (beach_id);
CREATE TABLE cameras (
  beach_id TEXT NOT NULL, name TEXT NOT NULL, named INTEGER NOT NULL, url TEXT NOT NULL,
  still_url TEXT, credit TEXT, rights TEXT NOT NULL, rights_source TEXT, view TEXT,
  latitude REAL NOT NULL, longitude REAL NOT NULL, distance_m REAL NOT NULL, osm_type TEXT,
  osm_id INTEGER);
CREATE INDEX cameras_beach_id ON cameras (beach_id);
CREATE TABLE snorkel_reefs (
  beach_id TEXT NOT NULL, name TEXT NOT NULL, latitude REAL NOT NULL, longitude REAL NOT NULL,
  distance_m REAL NOT NULL, depth_m REAL, height_m REAL, placed_on TEXT, source_id TEXT NOT NULL,
  source_url TEXT NOT NULL, license TEXT NOT NULL, credit TEXT NOT NULL);
CREATE INDEX snorkel_reefs_beach_id ON snorkel_reefs (beach_id);
"""
BEACH_COLUMNS = ("id", "name", "display_name", "latitude", "longitude", "state", "country", "tier",
                 "score", "seed_space", "surface", "access", "lifeguard", "water_kind",
                 "water_source", "orientation", "area_m2", "cell_count", "timezone", "tide_station_id",
                 "wave_buoy_id", "datum_offset_m", "wet_limit_m", "wave_margin_m", "osm_type",
                 "osm_id", "osm_url", "wikidata", "wikipedia_url", "description",
                 "description_source_url", "city", "city_is_nearest", "postal_code",
                 "water_edge_m", "sea_bearing_degrees", "has_camera", "has_surf_spot",
                 "photo_url", "photo_page_url", "photo_author", "photo_license",
                 "photo_license_url", "photo_source", "photo_file", "bottom", "bottom_source",
                 "bottom_license")
FLAGS = ("seed_space", "has_camera", "has_surf_spot")
CONTACT = ("phone", "email", "website")
TABLES = {
    "places": ("kind", "subtype", "name", "named", "latitude", "longitude", "distance_m",
               "osm_type", "osm_id", *CONTACT),
    "features": ("kind", "name", "named", "latitude", "longitude", "distance_m", "osm_type",
                 "osm_id", *FACTS, "depth_m", "depth_source", "depth_license"),
    "snorkel_reefs": ("name", "latitude", "longitude", "distance_m", "depth_m", "height_m",
                      "placed_on", "source_id", "source_url", "license", "credit"),
    "cameras": ("name", "named", "url", "still_url", "credit", "rights", "rights_source", "view", "latitude",
                "longitude", "distance_m", "osm_type", "osm_id")}
WORLD_SCHEMA = MANIFEST + """
CREATE TABLE beaches (
  id TEXT PRIMARY KEY, display_name TEXT NOT NULL, latitude REAL NOT NULL,
  longitude REAL NOT NULL, state TEXT, country TEXT NOT NULL, pack TEXT NOT NULL,
  tier TEXT NOT NULL, photo_url TEXT, photo_page_url TEXT, photo_author TEXT,
  photo_license TEXT, photo_license_url TEXT, has_camera INTEGER NOT NULL,
  has_surf_spot INTEGER NOT NULL, photo_file TEXT);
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


def write_world(pack_dir: Path, path: Path, files: dict[str, str]) -> dict:
    """The world pack as one database: manifest and light beach rows."""
    from .world import COLUMNS
    man, rows = load_manifest(pack_dir), load_pack(pack_dir)
    db = _open(path, WORLD_SCHEMA, man)
    db.executemany(f"INSERT INTO beaches VALUES ({','.join('?' * (len(COLUMNS) + 1))})",
                   [tuple(r[c] for c in COLUMNS) + (files.get(r["id"]),) for r in sorted(rows, key=lambda r: r["id"])])
    _close(db)
    return man


def contact(tags: dict) -> dict:
    """How to reach a place, from its OSM tags: the first value where there are several."""
    out = {}
    for key in CONTACT:
        value = (tags.get(key) or tags.get(f"contact:{key}") or "").split(";")[0].strip()
        if key == "website" and value and not value.startswith(("http://", "https://")):
            value = f"https://{value}" if "." in value and " " not in value else ""
        if key == "email" and "@" not in value:
            value = ""
        out[key] = value or None
    return out


def bottom_credit(rec: dict) -> dict:
    """Who says so and on what terms, on every beach that has a `bottom`."""
    return {"bottom_source": bottom.CREDIT, "bottom_license": bottom.LICENSE} if rec.get("bottom") else {}


def write_db(pack_dir: Path, path: Path, files: dict[str, str]) -> dict:
    """The state pack as one database. Returns its counts."""
    man = load_manifest(pack_dir)
    records = sorted(load_pack(pack_dir), key=lambda r: r["id"])
    boundaries = load_shapes(pack_dir, "boundaries")
    grids = load_shapes(pack_dir, "grids")
    nearby = load_shapes(pack_dir, "nearby")
    db = _open(path, SCHEMA, man)
    marks = ",".join("?" * (len(BEACH_COLUMNS) + 1))
    db.executemany(f"INSERT INTO beaches VALUES ({marks})", [
        tuple(int(bool(r.get(c))) if c in FLAGS else files.get(r["id"]) if c == "photo_file"
              else bottom_credit(r).get(c, r.get(c)) for c in BEACH_COLUMNS) + (_json(r),)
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
        if table == "places":
            tags = {(it["osm_type"], it["osm_id"]): it.get("tags") or {}
                    for items in nearby.values() for it in items}
            found = {rid: [{**it, **contact(tags.get((it["osm_type"], it["osm_id"]), {}))}
                           for it in items] for rid, items in found.items()}
        db.executemany(f"INSERT INTO {table} VALUES ({','.join('?' * (len(cols) + 1))})", [
            (rid, *(it.get(c) for c in cols)) for rid in ids for it in found.get(rid, [])])
    _close(db)
    return {"beaches": len(records), "grids": len(rows), "cells": sum(r[5] for r in rows),
            "manifest": man}


def write_pak(out: Path, name: str, man: dict, files: list[tuple[dict, Path]]) -> dict:
    """<name>.index, then files as (index entry, path), into one .pak. Returns its entry for index.json."""
    listed = [{**about, "size": p.stat().st_size, "sha256": _sha256(p)} for about, p in files]
    index = (json.dumps({"format": PAK_FORMAT, "pack": name, "pack_hash": man["pack_hash"],
                         "schema_version": SCHEMA_VERSION, "run_date": man["run_date"],
                         "attribution": man["attribution"], "files": listed},
                        indent=2, ensure_ascii=False) + "\n").encode()
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(f"{out.name}.{os.getpid()}.tmp")
    with lzma.open(tmp, "wb", format=lzma.FORMAT_XZ, check=XZ_CHECK, preset=XZ_PRESET) as xz, \
            tarfile.open(fileobj=xz, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        # a bare TarInfo has no owner and time 0, so the same files give the same bytes
        head = tarfile.TarInfo(f"{name}.index")
        head.size = len(index)
        tar.addfile(head, io.BytesIO(index))
        for about, p in files:
            info = tarfile.TarInfo(about["name"])
            info.size = p.stat().st_size
            with open(p, "rb") as f:
                tar.addfile(info, f)
    tmp.replace(out)
    return {"path": out.name, "size": out.stat().st_size,
            "unpacked_size": len(index) + sum(e["size"] for e in listed), "sha256": _sha256(out)}


def _sha256(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _pak(dist_root: Path, name: str, man: dict, pack_dir: Path, write, *,
         world: bool = False, photo_root: Path | None = None) -> tuple[dict, dict]:
    """dist/<name>.pak with the database that write makes, and its photos. Returns (its entry, what write returned)."""
    names, pictures = photos.for_pack(load_pack(pack_dir), world=world, root=photo_root)
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp, f"{name}.db")
        got = write(pack_dir, db, names)
        about = {"name": db.name, "kind": "db"}
        return write_pak(dist_root / f"{name}.pak", name, man, [(about, db), *pictures]), got


def build(pack_dir: Path, dist_root: Path, photo_root: Path | None = None) -> dict:
    """dist/<country>-<state>.pak and its entry in dist/index.json."""
    man = load_manifest(pack_dir)
    country, state = man["country"].lower(), man["state"].lower()
    file, counts = _pak(dist_root, f"{country}-{state}", man, pack_dir, write_db,
                        photo_root=photo_root)
    entry = {"country": country, "state": state, **file,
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


def build_world(pack_root: Path, dist_root: Path, photo_root: Path | None = None) -> dict | None:
    """dist/world.pak and `world` in dist/index.json. None when there is no world pack."""
    if not (pack_root / "world" / "manifest.json").exists():
        return None
    man = load_manifest(pack_root / "world")
    file, _ = _pak(dist_root, "world", man, pack_root / "world", write_world,
                   world=True, photo_root=photo_root)
    entry = {**file, "pack_hash": man["pack_hash"],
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
