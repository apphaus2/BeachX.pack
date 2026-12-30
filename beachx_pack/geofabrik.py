"""The osm queue: three tile files per tile, written from a Geofabrik state extract.

`pull --queue osm` downloads the state's newest dated
`.osm.pbf` snapshot once into raw/downloads/geofabrik/<YYMMDD>/, filters it
with osmium in two passes, and writes raw/<st>/<run-month>/osm|osm_nearby|
osm_water/<tile>.json (tilefiles.py), which normalize and build read.
No OSM query service is asked. See GEOFABRIK.md.

  pass 1  osmium tags-filter: beaches and beach resorts, with the nodes they need
  pass 2  osmium extract --strategy smart over squares 500 m around every beach,
          then osmium tags-filter: the water and nearby items inside them

The rules: a beach is in
a tile when a point of it is in the tile's box; water is kept within
water.SEARCH_M of a beach in the tile and nearby items within
nearby.ATTACH_RADIUS_M, both measured to the beach's lines. Which beaches lie in which state comes from the TIGER state
polygons (states.py).

osmium is an outside program (osmium-tool). It reads files only from paths,
so each snapshot is copied to a local working folder; on Windows it runs in
WSL, which sees that folder under /mnt/<drive>/.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import USER_AGENT
from .appkinds import FOOD, FOOD_SHOPS, SHOPS, features_of
from .hashing import element_hash
from .nearby import AMENITY_KINDS, ATTACH_RADIUS_M, kind_of
from .tilefiles import KINDS, MARKER_TYPE, summarize, tile_path, write_payload
from .tiles import Tile, states_for_tile
from .water import SEARCH_M

BASE = "https://download.geofabrik.de/north-america/us"
# extractor rules: a change here filters every snapshot again
VERSION = 2
SNAPSHOT_DAYS = 7  # newest dated snapshot looked for, and the oldest accepted
GRID_DEG = 0.01  # squares of the pass-2 extract polygon
PAD_M = 100.0  # beyond the widest reach, so a line just outside still arrives whole
M_PER_DEG_LAT = 110540.0
M_PER_DEG_LNG = 111320.0
COPYRIGHT = ("The data included in this document is from www.openstreetmap.org. "
             "The data is made available under ODbL.")

SLUGS = {
    "AL": "alabama", "AK": "alaska", "AZ": "arizona", "AR": "arkansas", "CA": "california",
    "CO": "colorado", "CT": "connecticut", "DE": "delaware", "DC": "district-of-columbia",
    "FL": "florida", "GA": "georgia", "HI": "hawaii", "ID": "idaho", "IL": "illinois",
    "IN": "indiana", "IA": "iowa", "KS": "kansas", "KY": "kentucky", "LA": "louisiana",
    "ME": "maine", "MD": "maryland", "MA": "massachusetts", "MI": "michigan",
    "MN": "minnesota", "MS": "mississippi", "MO": "missouri", "MT": "montana",
    "NE": "nebraska", "NV": "nevada", "NH": "new-hampshire", "NJ": "new-jersey",
    "NM": "new-mexico", "NY": "new-york", "NC": "north-carolina", "ND": "north-dakota",
    "OH": "ohio", "OK": "oklahoma", "OR": "oregon", "PA": "pennsylvania",
    "RI": "rhode-island", "SC": "south-carolina", "SD": "south-dakota", "TN": "tennessee",
    "TX": "texas", "UT": "utah", "VT": "vermont", "VA": "virginia", "WA": "washington",
    "WV": "west-virginia", "WI": "wisconsin", "WY": "wyoming", "PR": "puerto-rico",
    "VI": "us-virgin-islands",
}

BEACH_FILTERS = ["nwr/natural=beach", "nwr/leisure=beach_resort"]
WATER_FILTERS = ["w/natural=coastline", "wr/natural=water", "wr/waterway=riverbank",
                 "wr/landuse=reservoir", "w/waterway=river,stream,canal"]
NEARBY_FILTERS = ["nwr/man_made=surveillance", "nwr/contact:webcam", "nwr/webcam",
                  "nwr/url:webcam", "nwr/sport", "nwr/natural=reef,bare_rock,rock",
                  "nwr/shop=" + ",".join(sorted({*SHOPS, *FOOD_SHOPS})),
                  "nwr/emergency=lifeguard", "nwr/leisure=slipway", "nwr/canoe", "nwr/kayak",
                  "nwr/whitewater", "nwr/waterway=access_point", "nwr/water=tidal_pool",
                  "nwr/man_made=pier",
                  "nwr/amenity=" + ",".join(("surf_school", *AMENITY_KINDS, *FOOD))]


class GeofabrikError(Exception):
    pass


# ---------------------------------------------------------------- osmium

def osmium_command() -> list[str]:
    """The command that runs osmium: $BEACHX_OSMIUM when set (for example
    `wsl -d Ubuntu-24.04 osmium`), else `osmium` on the PATH, else osmium in
    the default WSL distribution on Windows."""
    env = os.environ.get("BEACHX_OSMIUM")
    candidates = [shlex.split(env)] if env else [["osmium"]]
    if not env and os.name == "nt" and shutil.which("wsl"):
        candidates.append(["wsl", "osmium"])
    for cmd in candidates:
        if not shutil.which(cmd[0]):
            continue
        try:
            out = subprocess.run(cmd + ["--version"], capture_output=True, timeout=60)
        except (OSError, subprocess.TimeoutExpired):
            continue
        if out.returncode == 0 and b"osmium version" in out.stdout:
            return cmd
    raise GeofabrikError("osmium not found: install osmium-tool (Ubuntu or WSL: "
                         "sudo apt install osmium-tool; macOS: brew install osmium-tool), "
                         "or set BEACHX_OSMIUM to the command that runs it")


def in_wsl(cmd: list[str]) -> bool:
    return Path(cmd[0]).name.lower() in ("wsl", "wsl.exe")


def osmium_path(path: Path, cmd: list[str]) -> str:
    """The path as osmium sees it: /mnt/<drive>/... when it runs in WSL."""
    path = Path(path).resolve()
    if not in_wsl(cmd):
        return str(path)
    drive, rest = os.path.splitdrive(str(path))
    if not drive.endswith(":"):
        raise GeofabrikError(f"WSL cannot read {path}: osmium needs a local drive path")
    return f"/mnt/{drive[0].lower()}" + rest.replace("\\", "/")


def run_osmium(cmd: list[str], *args: str) -> str:
    out = subprocess.run(cmd + list(args), capture_output=True)
    if out.returncode != 0:
        raise GeofabrikError(f"osmium {args[0]} failed: {out.stderr.decode(errors='replace').strip()}")
    return out.stdout.decode("utf-8", errors="replace")


def work_dir() -> Path:
    """Local scratch for osmium (never the network share, which WSL cannot see)."""
    return Path(os.environ.get("BEACHX_OSMIUM_WORK") or
                Path(tempfile.gettempdir()) / "beachx_osmium")


# ---------------------------------------------------------------- snapshots

def snapshot_name(code: str, day: date) -> str:
    return f"{SLUGS[code]}-{day:%y%m%d}.osm.pbf"


def snapshot_url(code: str, name: str) -> str:
    return f"{BASE}/{SLUGS[code]}/{name}"


def _request(url: str, method: str = "GET"):
    req = urllib.request.Request(url, method=method, headers={"User-Agent": USER_AGENT})
    return urllib.request.urlopen(req, timeout=600)


def newest_snapshot(code: str, today: date | None = None) -> str:
    """The name of the newest dated snapshot on Geofabrik, at most SNAPSHOT_DAYS old."""
    today = today or datetime.now(timezone.utc).date()
    for back in range(SNAPSHOT_DAYS + 1):
        name = snapshot_name(code, today - timedelta(days=back))
        try:
            with _request(snapshot_url(code, name), "HEAD") as r:
                if r.status == 200:
                    return name
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise GeofabrikError(f"{name}: HTTP {err.code}") from err
        except urllib.error.URLError as err:
            raise GeofabrikError(f"{name}: {err.reason}") from err
    raise GeofabrikError(f"no {SLUGS[code]} snapshot in the last {SNAPSHOT_DAYS} days")


def md5_of(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_snapshot(code: str, downloads: Path, log=print, day: str | None = None) -> Path:
    """`day` (YYMMDD) names a snapshot already on the share, whatever its age:
    nothing is downloaded. Without it, the state's snapshot on the share: the newest one already there and
    checked, else the newest on Geofabrik, downloaded and checked."""
    if day:
        path = downloads / day / f"{SLUGS[code]}-{day}.osm.pbf"
        if not path.exists() or not _checked(path):
            raise GeofabrikError(f"no checked snapshot at {path}")
        return path
    have = sorted(downloads.glob(f"*/{SLUGS[code]}-*.osm.pbf"), key=lambda p: p.name)
    if have and _fresh(have[-1].name) and _checked(have[-1]):
        return have[-1]
    name = newest_snapshot(code)
    folder = downloads / name.rsplit("-", 1)[1].split(".")[0]
    path = folder / name
    if path.exists() and _checked(path):
        return path
    folder.mkdir(parents=True, exist_ok=True)
    url = snapshot_url(code, name)
    log(f"geofabrik: downloading {url}")
    started = time.time()
    with _request(url + ".md5") as r:
        (folder / (name + ".md5")).write_bytes(r.read())
    part = path.with_suffix(".pbf.part")
    with _request(url) as r, open(part, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    part.replace(path)
    if not _checked(path):
        path.unlink()
        raise GeofabrikError(f"{name}: md5 does not match Geofabrik's")
    log(f"geofabrik: {name} {path.stat().st_size / 1e6:.1f} MB in {time.time() - started:.0f}s")
    return path


def _fresh(name: str, today: date | None = None) -> bool:
    today = today or datetime.now(timezone.utc).date()
    m = re.search(r"-(\d{6})\.osm\.pbf$", name)
    return bool(m) and (today - datetime.strptime(m.group(1), "%y%m%d").date()).days <= SNAPSHOT_DAYS


def _checked(path: Path) -> bool:
    md5 = path.with_name(path.name + ".md5")
    return md5.exists() and md5.read_text(encoding="utf-8").split()[0] == md5_of(path)


# ---------------------------------------------------------------- OPL

_ESC = re.compile(r"%([0-9a-fA-F]+)%")


def _unescape(s: str) -> str:
    return _ESC.sub(lambda m: chr(int(m.group(1), 16)), s)


def parse_opl(lines) -> dict:
    """{"n": {id: obj}, "w": {...}, "r": {...}} from OPL lines. An object is a
    dict with version, timestamp, tags, and lat/lon (node), nodes (way), or
    members [(type, ref, role)] (relation)."""
    out = {"n": {}, "w": {}, "r": {}}
    for line in lines:
        line = line.rstrip("\n")
        if not line:
            continue
        fields = line.split(" ")
        kind, oid = fields[0][0], int(fields[0][1:])
        obj: dict = {"tags": {}}
        for f in fields[1:]:
            if not f:
                continue
            key, val = f[0], f[1:]
            if key == "v":
                obj["version"] = int(val)
            elif key == "t" and val:
                obj["timestamp"] = val
            elif key == "T" and val:
                obj["tags"] = dict((_unescape(k), _unescape(v)) for k, _, v in
                                   (kv.partition("=") for kv in val.split(",")))
            elif key == "x" and val:
                obj["lon"] = float(val)
            elif key == "y" and val:
                obj["lat"] = float(val)
            elif key == "N":
                obj["nodes"] = [int(n[1:]) for n in val.split(",") if n]
            elif key == "M":
                members = []
                for m in val.split(","):
                    if m:
                        ref, _, role = m.partition("@")
                        members.append((ref[0], int(ref[1:]), _unescape(role)))
                obj["members"] = members
        out[kind][oid] = obj
    return out


def read_opl(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return parse_opl(f)


# ---------------------------------------------------------------- elements

TYPES = {"n": "node", "w": "way", "r": "relation"}


def _box(points: list[tuple[float, float]]) -> dict | None:
    if not points:
        return None
    lats = [p[0] for p in points]
    lons = [p[1] for p in points]
    return {"minlat": min(lats), "minlon": min(lons), "maxlat": max(lats), "maxlon": max(lons)}


def way_points(objs: dict, wid: int) -> list[tuple[float, float]]:
    nodes = objs["n"]
    return [(nodes[n]["lat"], nodes[n]["lon"]) for n in objs["w"][wid].get("nodes", [])
            if n in nodes and "lat" in nodes[n]]


def lines_of(objs: dict, kind: str, oid: int) -> list[list[tuple[float, float]]]:
    """The element's geometry as polylines of (lat, lon): a node is one point,
    a relation its member ways and nodes (nested relations are skipped, as
    they carry no geometry)."""
    if kind == "n":
        n = objs["n"][oid]
        return [[(n["lat"], n["lon"])]] if "lat" in n else []
    if kind == "w":
        pts = way_points(objs, oid)
        return [pts] if pts else []
    out = []
    for mtype, ref, _ in objs["r"][oid].get("members", []):
        if mtype == "w" and ref in objs["w"]:
            pts = way_points(objs, ref)
            if pts:
                out.append(pts)
        elif mtype == "n" and ref in objs["n"] and "lat" in objs["n"][ref]:
            out.append([(objs["n"][ref]["lat"], objs["n"][ref]["lon"])])
    return out


def element(objs: dict, kind: str, oid: int, *, meta: bool, geom: str) -> dict:
    """One element in the tile files' shape: `geom` is "geom" (full geometry and
    bounds) or "center" (the centre of the bounds)."""
    o = objs[kind][oid]
    el: dict = {"type": TYPES[kind], "id": oid}
    if kind == "n":
        el["lat"], el["lon"] = o["lat"], o["lon"]
    if meta:
        if "timestamp" in o:
            el["timestamp"] = o["timestamp"]
        if "version" in o:
            el["version"] = o["version"]
    pts = [p for line in lines_of(objs, kind, oid) for p in line]
    if kind != "n":
        box = _box(pts)
        if geom == "geom":
            if box:
                el["bounds"] = box
        elif box:
            el["center"] = {"lat": round((box["minlat"] + box["maxlat"]) / 2, 7),
                            "lon": round((box["minlon"] + box["maxlon"]) / 2, 7)}
    if kind == "w":
        el["nodes"] = list(o.get("nodes", []))
        if geom == "geom":
            el["geometry"] = [{"lat": a, "lon": b} for a, b in way_points(objs, oid)]
    elif kind == "r":
        members = []
        for mtype, ref, role in o.get("members", []):
            m: dict = {"type": TYPES[mtype], "ref": ref, "role": role}
            if geom == "geom":
                if mtype == "w" and ref in objs["w"]:
                    m["geometry"] = [{"lat": a, "lon": b} for a, b in way_points(objs, ref)]
                elif mtype == "n" and ref in objs["n"] and "lat" in objs["n"][ref]:
                    m["lat"], m["lon"] = objs["n"][ref]["lat"], objs["n"][ref]["lon"]
            members.append(m)
        el["members"] = members
    if o.get("tags"):
        el["tags"] = dict(o["tags"])
    el["source_hash"] = element_hash(el)
    return el


# ---------------------------------------------------------------- which objects

def is_beach(tags: dict) -> bool:
    return tags.get("natural") == "beach" or tags.get("leisure") == "beach_resort"


def is_water(kind: str, tags: dict) -> bool:
    """The water query: ways and relations only, river lines as ways only."""
    if kind == "n":
        return False
    if kind == "w" and tags.get("natural") == "coastline":
        return True
    if tags.get("natural") == "water" or tags.get("waterway") == "riverbank" \
            or tags.get("landuse") == "reservoir":
        return True
    return kind == "w" and tags.get("waterway") in ("river", "stream", "canal")


def is_nearby(tags: dict) -> bool:
    """Whether nearby.py keeps it. The osmium filters above only have to be wider."""
    return kind_of(tags) is not None


# ---------------------------------------------------------------- geometry tests

def in_box(lines: list[list[tuple[float, float]]], bbox) -> bool:
    """A point of the element lies in the box, or a segment crosses it."""
    s, w, n, e = bbox
    for line in lines:
        for lat, lon in line:
            if s <= lat <= n and w <= lon <= e:
                return True
        for (a, b), (c, d) in zip(line, line[1:]):
            if max(a, c) >= s and min(a, c) <= n and max(b, d) >= w and min(b, d) <= e \
                    and _segment_meets_box(a, b, c, d, bbox):
                return True
    return False


def _segment_meets_box(a, b, c, d, bbox) -> bool:
    s, w, n, e = bbox
    corners = [(s, w), (s, e), (n, e), (n, w)]
    sides = [(p, q) for p, q in zip(corners, corners[1:] + corners[:1])]
    return any(_cross((a, b), (c, d), p, q) for p, q in sides)


def _cross(p1, p2, q1, q2) -> bool:
    def orient(a, b, c):
        v = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return (v > 0) - (v < 0)
    o1, o2, o3, o4 = orient(p1, p2, q1), orient(p1, p2, q2), orient(q1, q2, p1), orient(q1, q2, p2)
    return o1 != o2 and o3 != o4


def _seg_dist(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(ax + t * dx - px, ay + t * dy - py)


def _segments_cross(a, b, c, d) -> bool:
    return _cross(a, b, c, d)


class Near:
    """Beach lines bucketed by GRID_DEG for "within r metres of a beach"."""

    def __init__(self, beach_lines: list[list[list[tuple[float, float]]]]):
        self.lines = [line for lines in beach_lines for line in lines]
        self.buckets: dict[tuple[int, int], list[int]] = {}
        for k, line in enumerate(self.lines):
            lats = [p[0] for p in line]
            lons = [p[1] for p in line]
            for i in range(math.floor(min(lats) / GRID_DEG), math.floor(max(lats) / GRID_DEG) + 1):
                for j in range(math.floor(min(lons) / GRID_DEG), math.floor(max(lons) / GRID_DEG) + 1):
                    self.buckets.setdefault((i, j), []).append(k)

    def within(self, lines: list[list[tuple[float, float]]], metres: float) -> bool:
        """Some part of the element is within `metres` of a beach's lines."""
        pts = [p for line in lines for p in line]
        if not pts or not self.lines:
            return False
        lat0 = sum(p[0] for p in pts) / len(pts)
        kx = M_PER_DEG_LNG * math.cos(math.radians(lat0))
        reach_lat = metres / M_PER_DEG_LAT
        reach_lng = metres / max(kx, 1.0)
        lo_i = math.floor((min(p[0] for p in pts) - reach_lat) / GRID_DEG)
        hi_i = math.floor((max(p[0] for p in pts) + reach_lat) / GRID_DEG)
        lo_j = math.floor((min(p[1] for p in pts) - reach_lng) / GRID_DEG)
        hi_j = math.floor((max(p[1] for p in pts) + reach_lng) / GRID_DEG)
        cand = {k for i in range(lo_i, hi_i + 1) for j in range(lo_j, hi_j + 1)
                for k in self.buckets.get((i, j), ())}
        if not cand:
            return False

        def xy(p):
            return ((p[1] - pts[0][1]) * kx, (p[0] - pts[0][0]) * M_PER_DEG_LAT)

        mine = [[xy(p) for p in line] for line in lines]
        for k in cand:
            theirs = [xy(p) for p in self.lines[k]]
            if _lines_within(mine, theirs, metres):
                return True
        return False


def _lines_within(mine: list[list[tuple]], theirs: list[tuple], metres: float) -> bool:
    segs_b = list(zip(theirs, theirs[1:])) or [(theirs[0], theirs[0])]
    for line in mine:
        segs_a = list(zip(line, line[1:])) or [(line[0], line[0])]
        for (px, py) in line:
            if any(_seg_dist(px, py, *a, *b) <= metres for a, b in segs_b):
                return True
        for (px, py) in theirs:
            if any(_seg_dist(px, py, *a, *b) <= metres for a, b in segs_a):
                return True
        for a, b in segs_a:
            if any(_segments_cross(a, b, c, d) for c, d in segs_b):
                return True
    return False


# ---------------------------------------------------------------- filtering

def extract_polygon(beach_lines: list[list[list[tuple[float, float]]]], metres: float) -> dict:
    """A GeoJSON MultiPolygon of GRID_DEG squares covering every beach's box
    widened by `metres`, merged along each row into strips that never overlap
    (osmium counts overlapping rings as holes)."""
    cells: set[tuple[int, int]] = set()
    for lines in beach_lines:
        pts = [p for line in lines for p in line]
        if not pts:
            continue
        s, n = min(p[0] for p in pts), max(p[0] for p in pts)
        w, e = min(p[1] for p in pts), max(p[1] for p in pts)
        dlat = metres / M_PER_DEG_LAT
        dlng = metres / (M_PER_DEG_LNG * max(math.cos(math.radians((s + n) / 2)), 0.01))
        for i in range(math.floor((s - dlat) / GRID_DEG), math.floor((n + dlat) / GRID_DEG) + 1):
            for j in range(math.floor((w - dlng) / GRID_DEG), math.floor((e + dlng) / GRID_DEG) + 1):
                cells.add((i, j))
    polys = []
    for i in sorted({c[0] for c in cells}):
        cols = sorted(j for r, j in cells if r == i)
        start = prev = cols[0]
        for j in cols[1:] + [None]:
            if j is not None and j == prev + 1:
                prev = j
                continue
            s, n = round(i * GRID_DEG, 6), round((i + 1) * GRID_DEG, 6)
            w, e = round(start * GRID_DEG, 6), round((prev + 1) * GRID_DEG, 6)
            polys.append([[[w, s], [e, s], [e, n], [w, n], [w, s]]])
            if j is not None:
                start = prev = j
    return {"type": "Feature", "properties": {},
            "geometry": {"type": "MultiPolygon", "coordinates": polys}}


def filter_snapshot(pbf: Path, log=print) -> tuple[Path, Path, dict]:
    """(beaches OPL, surroundings OPL, info) for a snapshot, filtered once and
    kept beside it on the share. Re-filtered when VERSION changes."""
    stem = pbf.name[:-len(".osm.pbf")]
    beaches_out = pbf.with_name(f"{stem}.beaches.opl.gz")
    near_out = pbf.with_name(f"{stem}.near.opl.gz")
    info_out = pbf.with_name(f"{stem}.filter.json")
    if beaches_out.exists() and near_out.exists() and info_out.exists():
        info = json.loads(info_out.read_text(encoding="utf-8"))
        if info.get("version") == VERSION:
            return beaches_out, near_out, info
    cmd = osmium_command()
    work = work_dir() / stem
    work.mkdir(parents=True, exist_ok=True)
    local = work / pbf.name
    if not local.exists() or local.stat().st_size != pbf.stat().st_size:
        log(f"geofabrik: copying {pbf.name} to {work}")
        shutil.copyfile(pbf, local)
    started = time.time()
    header = run_osmium(cmd, "fileinfo", "-g", "header.option.osmosis_replication_timestamp",
                        osmium_path(local, cmd)).strip()
    beaches_opl = work / "beaches.opl"
    run_osmium(cmd, "tags-filter", osmium_path(local, cmd), *BEACH_FILTERS,
               "-f", "opl", "-O", "-o", osmium_path(beaches_opl, cmd))
    beaches = parse_opl(beaches_opl.read_text(encoding="utf-8").splitlines())
    beach_lines = [lines_of(beaches, k, i) for k in "nwr" for i, o in beaches[k].items()
                   if is_beach(o["tags"])]
    poly = work / "near.geojson"
    poly.write_text(json.dumps(extract_polygon(beach_lines, max(SEARCH_M, ATTACH_RADIUS_M) + PAD_M)),
                    encoding="utf-8", newline="\n")
    near_pbf = work / "near.osm.pbf"
    run_osmium(cmd, "extract", "-p", osmium_path(poly, cmd), "-s", "smart",
               osmium_path(local, cmd), "-O", "-o", osmium_path(near_pbf, cmd))
    near_opl = work / "near.opl"
    run_osmium(cmd, "tags-filter", osmium_path(near_pbf, cmd), *WATER_FILTERS, *NEARBY_FILTERS,
               "-f", "opl", "-O", "-o", osmium_path(near_opl, cmd))
    for src, dst in ((beaches_opl, beaches_out), (near_opl, near_out)):
        with open(src, "rb") as f, gzip.open(dst.with_suffix(".gz.tmp"), "wb") as g:
            shutil.copyfileobj(f, g)
        dst.with_suffix(".gz.tmp").replace(dst)
    info = {"version": VERSION, "snapshot": pbf.name, "osm_base": header,
            "filtered_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seconds": round(time.time() - started, 1)}
    info_out.write_text(json.dumps(info, indent=1) + "\n", encoding="utf-8", newline="\n")
    for p in (beaches_opl, near_opl, near_pbf, poly):
        p.unlink(missing_ok=True)
    log(f"geofabrik: filtered {pbf.name} in {info['seconds']}s")
    return beaches_out, near_out, info


# ---------------------------------------------------------------- tiles

def area_markers(tile: Tile, beach_keys: list[tuple[str, int]], lines: dict, states: dict) -> list[dict]:
    """The beachx_area elements: per
    country and candidate state, the beaches with a point inside its TIGER
    polygon. A code with no polygon has no area_ids, as an unresolved area."""
    codes = [tile.country] + ([f"US-{st}" for st in states_for_tile(tile)] if tile.country == "US" else [])
    us = [s for c, s in states.items() if c not in ("PR", "VI")]
    out = []
    for i, code in enumerate(codes, 1):
        if code == "US":
            polys = us
        else:
            st = states.get(code[3:] if code.startswith("US-") else code)
            polys = [st] if st else []
        members = [f"{TYPES[k]}/{oid}" for k, oid in beach_keys
                   if any(p.contains(lat, lon) for line in lines[(k, oid)] for lat, lon in line
                          for p in polys)]
        ids = ";".join(f"tiger:{p.fips}" for p in polys) if code != "US" else ("tiger:US" if polys else "")
        out.append({"type": MARKER_TYPE, "id": i,
                    "tags": {"code": code, "area_ids": ids, "members": ";".join(members)}})
    return out


def tile_payloads(tile: Tile, beaches: dict, near: dict, info: dict, states: dict,
                  kinds: tuple[str, ...] = KINDS) -> dict[str, dict]:
    """The tile's payload per kind."""
    keys = [(k, i) for k in "nwr" for i, o in beaches[k].items() if is_beach(o["tags"])]
    lines = {key: lines_of(beaches, *key) for key in keys}
    inside = [key for key in keys if in_box(lines[key], tile.bbox)]
    head = {"tile": {"id": tile.id, "bbox": list(tile.bbox), "state": tile.state,
                     "country": tile.country, "region": tile.region},
            "suspect": None, "endpoint": f"geofabrik:{info['snapshot']}",
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "seconds": 0.0}
    osm3s = {"timestamp_osm_base": info.get("osm_base"), "copyright": COPYRIGHT}
    out = {}
    if "osm" in kinds:
        els = [element(beaches, k, i, meta=True, geom="geom") for k, i in inside]
        els += area_markers(tile, inside, lines, states)
        out["osm"] = {**head, "kind": "osm", "query": f"geofabrik v{VERSION} beaches",
                      "response": {"osm3s": osm3s, "elements": els}}
    near_idx = Near([lines[key] for key in inside])
    for kind, test, reach, meta, geom in (
            ("osm_water", is_water, SEARCH_M, False, "geom"),
            ("osm_nearby", lambda k, t: is_nearby(t), ATTACH_RADIUS_M, True, "center")):
        if kind not in kinds:
            continue
        els = []
        if inside:
            for k in "nwr":
                for oid, o in near[k].items():
                    if test(k, o["tags"]) and near_idx.within(lines_of(near, k, oid), reach):
                        full = kind == "osm_nearby" and k != "n" and features_of(o["tags"])
                        els.append(element(near, k, oid, meta=meta, geom="geom" if full else geom))
        payload = {**head, "kind": kind, "query": f"geofabrik v{VERSION} {kind} {reach:g} m",
                   "response": {"osm3s": osm3s, "elements": els}}
        if not inside:
            payload["empty"] = "no beaches in the tile"
        out[kind] = payload
    return out


def pull_tiles(code: str, tiles: list[Tile], raw_dir: Path, *, kinds: tuple[str, ...] = KINDS,
               force: bool = False, snapshot: str | None = None,
               log=print) -> dict[str, dict]:
    """Write every tile file not already on disk from the state's snapshot.
    Returns a status per kind."""
    from . import states as stateslib
    from .sources.common import downloads_dir
    status = {k: {"calls": 0, "ok": 0, "errors": 0, "cached": 0, "eligible": len(tiles),
                  "endpoint": None, "note": None, "seconds": 0.0, "failed_tiles": []}
              for k in kinds}
    todo = [t for t in tiles if force or any(not tile_path(raw_dir, t, k).exists() for k in kinds)]
    if not todo:
        for st in status.values():
            st["cached"] = len(tiles)
        log("geofabrik: every tile already on disk")
        return status
    started = time.time()
    try:
        pbf = fetch_snapshot(code, downloads_dir() / "geofabrik", log=log, day=snapshot)
        beaches_opl, near_opl, info = filter_snapshot(pbf, log=log)
        beaches, near = read_opl(beaches_opl), read_opl(near_opl)
        states = stateslib.load(None, log=log)
    except (GeofabrikError, OSError, urllib.error.URLError) as err:
        for st in status.values():
            st["errors"] += 1
            st["failed_tiles"] = [t.id for t in todo]
            st["note"] = f"geofabrik: {err}"
        log(f"geofabrik: FAILED {err}")
        return status
    width = len(str(len(tiles)))
    for i, tile in enumerate(tiles, 1):
        wanted = tuple(k for k in kinds if force or not tile_path(raw_dir, tile, k).exists())
        for k in set(kinds) - set(wanted):
            status[k]["cached"] += 1
        if not wanted:
            continue
        t0 = time.time()
        payloads = tile_payloads(tile, beaches, near, info, states, wanted)
        for kind, payload in payloads.items():
            payload["seconds"] = round(time.time() - t0, 1)
            write_payload(tile_path(raw_dir, tile, kind), payload)
            st = status[kind]
            st["calls"] += 1
            st["ok"] += 1
            st["endpoint"] = payload["endpoint"]
            tag = {"osm": "beaches", "osm_nearby": "nearby ", "osm_water": "water  "}[kind]
            log(f"[{i:{width}d}/{len(tiles)}] {tile.id:<18} {tag} written  {summarize(payload, kind)}")
    for st in status.values():
        st["seconds"] = round(time.time() - started, 1)
    return status
