"""One SVG coverage map per state: maps/<st>.svg.

Bottom to top: the TIGER state outline (else the state box), the tiles the
state's pull walks (pulled: a faint outline; not yet pulled: grey, hatched,
dashed), the pack's beaches as dots coloured and sized by tier (no grid: a
hollow grey ring), and a summary panel with a legend. Stdlib only.

Equirectangular, longitude scaled by cos(mid-latitude), fit to MAP_W px.
Alaska's islands east of 180 are shifted by -360 so the state is one piece.
The output depends only on the pack, the raw tile files, and TIGER: the same
inputs give the same bytes.
"""

from __future__ import annotations

import json
import math
import re
import zipfile
from collections import Counter
from pathlib import Path
from xml.sax.saxutils import escape

from .geometry import douglas_peucker
from .score import TIERS
from .tiles import STATE_BOXES, TILES, Tile, tiles_for_state

MAP_W = 900.0  # map width, px
MAP_H_MAX = 900.0  # a tall state is fit to this height instead
PAD = 16.0  # outer gutter
HEAD = 40.0  # title bar
LINE = 19.0  # summary line height
SIDE_W = 330.0  # width of the panel beside a tall state
SIMPLIFY_PX = 0.5
MONTH = re.compile(r"\d{4}-(0[1-9]|1[0-2])")

# Colour-blind safe: one hue (RdPu), three clearly different lightnesses.
TIER_STYLE = {  # fill, radius px, stroke
    "primary": ("#7a0177", 4.0, "#ffffff"),
    "secondary": ("#dd3497", 2.8, "#ffffff"),
    "minor": ("#fa9fb5", 1.9, "#ae017e"),
}
NO_GRID = "#6e6e6e"
TEXT = "#1f2328"
MUTED = "#57606a"
WATER = "#eaf2f8"
LAND = "#fdfcf6"
OUTLINE = "#5a5a5a"
PULLED = "#4f83b3"
MISSING = "#7d7d7d"


def _n(value: float) -> str:
    """One decimal, no '-0', no trailing '.0'."""
    text = f"{round(value, 1) + 0.0:.1f}"
    return text[:-2] if text.endswith(".0") else text


def latest_month(raw_state: Path) -> tuple[str | None, bool]:
    """(month, complete): the newest raw/<st>/<YYYY-MM>/ with a _status folder,
    as the build picks it; else the newest with an osm/ folder (a pull still
    running), complete False; else (None, False)."""
    if not raw_state.is_dir():
        return None, False
    months = sorted(p.name for p in raw_state.iterdir() if MONTH.fullmatch(p.name) and p.is_dir())
    done = [m for m in months if (raw_state / m / "_status").is_dir()]
    if done:
        return done[-1], True
    started = [m for m in months if (raw_state / m / "osm").is_dir()]
    return (started[-1], False) if started else (None, False)


def pulled_tiles(raw_state: Path, month: str | None) -> set[str]:
    """Tile ids with an osm/<tile>.json in that month (written atomically per tile)."""
    folder = raw_state / month / "osm" if month else None
    if not folder or not folder.is_dir():
        return set()
    return {p.stem for p in folder.iterdir()  # not macOS ._ sidecars on the share
            if p.suffix == ".json" and not p.name.startswith(".") and p.is_file()}


def tiger_state(code: str, zip_path: Path | None) -> tuple[str | None, list[list[tuple[float, float]]]]:
    """(name, rings) from the TIGER zip, or (None, []) when it cannot be read.
    Reads the file in place; never downloads."""
    from .states import read_dbf, read_shp
    if zip_path is None or not Path(zip_path).is_file():
        return None, []
    try:
        with zipfile.ZipFile(zip_path) as z:
            name = lambda ext: next(n for n in z.namelist() if n.endswith(ext))  # noqa: E731
            rows = read_dbf(z.read(name(".dbf")))
            index = next((i for i, r in enumerate(rows) if r.get("STUSPS") == code), None)
            if index is None:
                return None, []
            shapes = read_shp(z.read(name(".shp")), {index})
    except (OSError, zipfile.BadZipFile, StopIteration, KeyError, ValueError):
        return None, []
    return rows[index].get("NAME"), shapes.get(index, [])


def state_tiles(code: str, rings: list) -> list[Tile]:
    """The tiles `pull --state` walks: an inland state's over its TIGER box,
    a coastal state's over its table box (as cli.cmd_pull does)."""
    if rings and not any(t.state == code for t in TILES):
        lats = [p[0] for r in rings for p in r]
        lngs = [p[1] for r in rings for p in r]
        return tiles_for_state(code, (min(lats), min(lngs), max(lats), max(lngs)))
    return tiles_for_state(code)


class Frame:
    """lat/lng -> px. `shift` moves longitudes east of 0 by -360 (Alaska)."""

    def __init__(self, box: tuple[float, float, float, float], shift: bool):
        s, w, n, e = box
        self.shift = shift
        self.k = math.cos(math.radians((s + n) / 2))
        dx, dy = max((e - w) * self.k, 1e-6), max(n - s, 1e-6)
        self.scale = min(MAP_W / dx, MAP_H_MAX / dy)
        self.w, self.n = w, n
        self.width, self.height = dx * self.scale, dy * self.scale

    def lng(self, lng: float) -> float:
        return lng - 360.0 if self.shift and lng > 0 else lng

    def xy(self, lat: float, lng: float) -> tuple[float, float]:
        return ((self.lng(lng) - self.w) * self.k * self.scale + PAD,
                (self.n - lat) * self.scale + HEAD)


def _box_union(boxes: list[tuple[float, float, float, float]]) -> tuple[float, float, float, float]:
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def _ring_path(points: list[tuple[float, float]]) -> str | None:
    """Douglas-Peucker in px on a closed ring; None when it shrinks below a pixel."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    if max(xs) - min(xs) < 1.0 and max(ys) - min(ys) < 1.0:
        return None
    far = max(range(len(points)), key=lambda i: math.hypot(points[i][0] - points[0][0],
                                                          points[i][1] - points[0][1]))
    first = douglas_peucker(points[:far + 1], SIMPLIFY_PX)
    second = [far + i for i in douglas_peucker(points[far:], SIMPLIFY_PX)]
    kept = [points[i] for i in first + second[1:]]
    if len(kept) < 3:
        return None
    out, last = [], None
    for x, y in kept:
        pair = f"{_n(x)} {_n(y)}"
        if pair != last:
            out.append(pair)
            last = pair
    return "M" + " ".join(out) + "Z" if len(out) >= 3 else None


def _wrap(text: str, width: int = 92) -> list[str]:
    lines, line = [], ""
    for word in text.split(" "):
        if line and len(line) + 1 + len(word) > width:
            lines.append(line)
            line = "  " + word
        else:
            line = f"{line} {word}" if line else word
    return lines + [line] if line else lines


def problems(manifest: dict | None) -> list[str]:
    """Sources the manifest shows skipped or with errors, and blocks never run."""
    out = []
    for name, block in ((manifest or {}).get("blocks") or {}).items():
        if not block.get("last_run"):
            out.append(f"{name} (never run)")
        for src, st in sorted((block.get("sources") or {}).items()):
            note = (st or {}).get("note") or ""
            if (st or {}).get("errors") or "skip" in note.lower():
                bits = [f"{st['errors']} errors"] if st.get("errors") else []
                bits += [note] if "skip" in note.lower() else []
                out.append(f"{src} ({'; '.join(bits)})")
    return out


def render(code: str, *, records: list[dict] | None, manifest: dict | None,
           tiles: list[Tile], pulled: set[str], month: str | None, month_complete: bool,
           name: str | None, rings: list[list[tuple[float, float]]]) -> str:
    code = code.upper()
    shift = code == "AK"
    records = sorted(records or [], key=lambda r: r["id"])
    fix = lambda lng: lng - 360.0 if shift and lng > 0 else lng  # noqa: E731
    boxes = [(t.south, fix(t.west), t.north, fix(t.east)) for t in tiles]
    boxes += [(r["latitude"], fix(r["longitude"]), r["latitude"], fix(r["longitude"]))
              for r in records]
    if not boxes and rings:
        boxes = [(p[0], fix(p[1]), p[0], fix(p[1])) for ring in rings for p in ring]
    if not boxes:
        boxes = STATE_BOXES[code]
    s, w, n, e = _box_union(boxes)
    m = max(n - s, (e - w) * math.cos(math.radians((s + n) / 2))) * 0.02
    km = m / max(math.cos(math.radians((s + n) / 2)), 0.1)
    frame = Frame((s - m, w - km, n + m, e + km), shift)
    view = (s - m, w - km, n + m, e + km)

    # Outline: TIGER rings that reach the frame, else the state's table boxes.
    paths, cropped = [], False
    if rings:
        for ring in rings:
            lats = [p[0] for p in ring]
            lngs = [fix(p[1]) for p in ring]
            if max(lats) < view[0] or min(lats) > view[2] or max(lngs) < view[1] \
                    or min(lngs) > view[3]:
                cropped = True
                continue
            if min(lats) < view[0] or max(lats) > view[2] or min(lngs) < view[1] \
                    or max(lngs) > view[3]:
                cropped = True
            d = _ring_path([frame.xy(lat, lng) for lat, lng in ring])
            if d:
                paths.append(d)
        outline_note = "outline: US Census TIGER/Line 2024"
    else:
        for bs, bw, bn, be in STATE_BOXES[code]:
            pts = [(bs, bw), (bs, be), (bn, be), (bn, bw), (bs, bw)]
            d = _ring_path([frame.xy(lat, lng) for lat, lng in pts])
            if d:
                paths.append(d)
        outline_note = "outline: state box (TIGER state zip not readable)"
    if cropped:
        outline_note += "; cropped to the tiles"

    map_bottom = HEAD + frame.height
    side = frame.width <= MAP_W - SIDE_W  # a tall state: the panel goes to its right
    wrap = lambda text: _wrap(text, 46 if side else 92)  # noqa: E731
    tiers = Counter(r["tier"] for r in records)
    water = Counter(r.get("water_kind") or "none" for r in records)
    with_grid = sum(bool(r.get("has_grid")) for r in records)
    terrain = sum(r.get("terrain_lowest_m") is not None for r in records)
    tide = sum(r.get("tide_station_id") is not None for r in records)
    ids = {t.id for t in tiles}
    n_pulled = sum(t.id in pulled for t in tiles)
    missing = [t.id for t in tiles if t.id not in pulled]
    extra = sorted(pulled - ids)
    coastal = sum(t.region != "inland" for t in tiles)

    title = f"{name or code} ({code}) beach coverage"
    lines: list[str] = []
    if manifest:
        lines.append(f"Run date {manifest.get('run_date')}   pack_hash "
                     f"{(manifest.get('pack_hash') or '')[:12]}")
        lines.append(f"Beaches {len(records)}: " + ", ".join(f"{t} {tiers.get(t, 0)}"
                                                             for t in TIERS))
        lines.append("Water: " + ", ".join(f"{k} {water.get(k, 0)}"
                                           for k in ("sea", "lake", "river", "none"))
                     + "".join(f", {k} {v}" for k, v in sorted(water.items())
                               if k not in ("sea", "lake", "river", "none")))
        lines.append(f"With grid {with_grid} (without {len(records) - with_grid}),  "
                     f"terrain heights {terrain},  tide station {tide}")
    else:
        lines.append("No pack yet: beaches not built")
    raw = f"raw {month}" + ("" if month_complete or not month else ", pull in progress") \
        if month else "no raw pull"
    lines += wrap(f"Tiles pulled {n_pulled} of {len(tiles)} ({coastal} coastal, "
                   f"{len(tiles) - coastal} inland; {raw})")
    if missing:
        lines += wrap("Not yet pulled: " + (", ".join(missing) if len(missing) <= 6
                                             else f"{len(missing)} tiles (grey)"))
    if extra:
        lines += wrap(f"Pulled but no longer in the tile set: {len(extra)}")
    if manifest:
        lines += wrap("Sources skipped or with errors: " + (", ".join(problems(manifest))
                                                              or "none"))
    lines += wrap(outline_note)

    legend = [("dot", "primary"), ("dot", "secondary"), ("dot", "minor"),
              ("nogrid", "no grid (any tier)"), ("pulled", "tile pulled"),
              ("missing", "tile not yet pulled"), ("outline", "state outline")]
    if side:
        sx, top = PAD + frame.width + 24, HEAD
        lx, ltop = sx, HEAD + len(lines) * LINE + 18
        W = sx + SIDE_W + PAD
        H = max(map_bottom, ltop + len(legend) * LINE) + PAD + 8
    else:
        sx, top = PAD, map_bottom + 12
        lx, ltop = PAD + MAP_W - 190, top
        W = MAP_W + 2 * PAD
        H = top + max(len(lines), len(legend)) * LINE + 24 + PAD
    font = "system-ui,-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" '
           f'xmlns:xlink="http://www.w3.org/1999/xlink" width="{_n(W)}" height="{_n(H)}" '
           f'viewBox="0 0 {_n(W)} {_n(H)}" font-family="{font}" font-size="13">',
           f"<title>{escape(title)}</title>",
           "<defs>",
           '<pattern id="hatch" width="6" height="6" patternUnits="userSpaceOnUse" '
           'patternTransform="rotate(45)"><rect width="6" height="6" fill="#e2e2e2"/>'
           '<path d="M0 0V6" stroke="#a6a6a6" stroke-width="1.6"/></pattern>',
           f'<clipPath id="mapclip"><rect x="{_n(PAD)}" y="{_n(HEAD)}" '
           f'width="{_n(frame.width)}" height="{_n(frame.height)}"/></clipPath>',
           f'<path id="outline" fill-rule="evenodd" d="{" ".join(paths)}"/>',
           "</defs>",
           f'<rect width="100%" height="100%" fill="#ffffff"/>',
           f'<text x="{_n(PAD)}" y="26" font-size="18" font-weight="600" fill="{TEXT}">'
           f"{escape(title)}</text>",
           f'<rect x="{_n(PAD)}" y="{_n(HEAD)}" width="{_n(frame.width)}" '
           f'height="{_n(frame.height)}" fill="{WATER}" stroke="#c9d6e0"/>',
           '<g clip-path="url(#mapclip)">',
           f'<use id="land" xlink:href="#outline" fill="{LAND}" stroke="none"/>']

    def tile_rect(t: Tile) -> str:
        x0, y0 = frame.xy(t.north, fix(t.west))
        x1, y1 = frame.xy(t.south, fix(t.east))
        x0, x1 = min(x0, x1), max(x0, x1)
        return f'x="{_n(x0)}" y="{_n(y0)}" width="{_n(x1 - x0)}" height="{_n(y1 - y0)}"'

    out.append(f'<g id="tiles-pulled" fill="none" stroke="{PULLED}" stroke-width="0.8" '
               f'stroke-opacity="0.7">')
    out += [f"<rect {tile_rect(t)}><title>{escape(t.id)} (pulled)</title></rect>"
            for t in tiles if t.id in pulled]
    out.append("</g>")
    out.append(f'<g id="tiles-missing" fill="url(#hatch)" fill-opacity="0.75" stroke="{MISSING}" '
               f'stroke-width="1" stroke-dasharray="5 3">')
    out += [f"<rect {tile_rect(t)}><title>{escape(t.id)} (not yet pulled)</title></rect>"
            for t in tiles if t.id not in pulled]
    out.append("</g>")

    out.append(f'<use xlink:href="#outline" fill="none" stroke="{OUTLINE}" stroke-width="0.8" '
               f'stroke-linejoin="round"/>')
    out.append('<g id="beaches">')
    order = {t: i for i, t in enumerate(reversed(TIERS))}  # minor first, primary on top
    groups: dict[str, list[str]] = {}
    for r in sorted(records, key=lambda r: (order.get(r["tier"], -1), r["id"])):
        x, y = frame.xy(r["latitude"], fix(r["longitude"]))
        tier = r["tier"] if r["tier"] in TIER_STYLE else "minor"
        key = tier if r.get("has_grid") else f"{tier}-nogrid"
        dot = f'<circle cx="{_n(x)}" cy="{_n(y)}" r="{_n(TIER_STYLE[tier][1])}"'
        if tier == "primary":
            label = r.get("display_name") or r.get("name") or r["id"]
            dot += f"><title>{escape(label)}</title></circle>"
        else:
            dot += "/>"
        groups.setdefault(key, []).append(dot)
    for tier in reversed(TIERS):
        fill, _, stroke = TIER_STYLE[tier]
        if groups.get(f"{tier}-nogrid"):
            out.append(f'<g class="{tier} nogrid" fill="none" stroke="{NO_GRID}" '
                       f'stroke-width="1.1">')
            out += groups[f"{tier}-nogrid"]
            out.append("</g>")
        if groups.get(tier):
            out.append(f'<g class="{tier}" fill="{fill}" stroke="{stroke}" stroke-width="0.5">')
            out += groups[tier]
            out.append("</g>")
    out.append("</g>")
    out.append("</g>")

    out.append(f'<g id="summary" fill="{TEXT}">')
    for i, text in enumerate(lines):
        out.append(f'<text x="{_n(sx)}" y="{_n(top + 14 + i * LINE)}">{escape(text)}</text>')
    out.append("</g>")
    out.append(f'<g id="legend" fill="{TEXT}">')
    for i, (kind, label) in enumerate(legend):
        cy = ltop + 9 + i * LINE
        if kind == "dot":
            fill, r, stroke = TIER_STYLE[label]
            out.append(f'<circle cx="{_n(lx + 8)}" cy="{_n(cy)}" r="{_n(r)}" fill="{fill}" '
                       f'stroke="{stroke if label == "minor" else fill}" stroke-width="0.5"/>')
        elif kind == "nogrid":
            out.append(f'<circle cx="{_n(lx + 8)}" cy="{_n(cy)}" r="2.8" fill="none" '
                       f'stroke="{NO_GRID}" stroke-width="1.1"/>')
        elif kind == "pulled":
            out.append(f'<rect x="{_n(lx + 1)}" y="{_n(cy - 6)}" width="14" height="12" '
                       f'fill="none" stroke="{PULLED}" stroke-opacity="0.7"/>')
        elif kind == "missing":
            out.append(f'<rect x="{_n(lx + 1)}" y="{_n(cy - 6)}" width="14" height="12" '
                       f'fill="url(#hatch)" stroke="{MISSING}" stroke-dasharray="5 3"/>')
        else:
            out.append(f'<rect x="{_n(lx + 1)}" y="{_n(cy - 6)}" width="14" height="12" '
                       f'fill="{LAND}" stroke="{OUTLINE}" stroke-width="0.8"/>')
        out.append(f'<text x="{_n(lx + 24)}" y="{_n(cy + 4.5)}">{escape(label)}</text>')
    out.append("</g>")
    out.append(f'<text x="{_n(W - PAD)}" y="{_n(H - 6)}" font-size="10" fill="{MUTED}" '
               f'text-anchor="end">Beaches © OpenStreetMap contributors (ODbL); outline US '
               f'Census TIGER/Line</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def draw(code: str, pack_dir: Path, raw_state: Path, tiger_zip: Path | None) -> str:
    """The SVG text for one state from its pack folder (may be missing), its
    raw/<st>/ folder (may be missing), and the TIGER state zip."""
    from .export import load_manifest, load_pack
    code = code.upper()
    if code not in STATE_BOXES:
        raise ValueError(f"unknown state: {code}")
    manifest = load_manifest(pack_dir) if pack_dir.is_dir() else None
    records = load_pack(pack_dir) if manifest else None
    name, rings = tiger_state(code, tiger_zip)
    month, complete = latest_month(raw_state)
    return render(code, records=records, manifest=manifest, tiles=state_tiles(code, rings),
                  pulled=pulled_tiles(raw_state, month), month=month, month_complete=complete,
                  name=name, rings=rings)


def write(path: Path, svg: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8", newline="\n")


def states_to_draw(pack_root: Path, raw_root: Path) -> list[str]:
    """Every state in pack/index.json, plus states with raw tiles but no pack yet."""
    index = pack_root / "index.json"
    codes = set()
    if index.exists():
        codes |= {s["state"].upper()
                  for s in json.loads(index.read_text(encoding="utf-8")).get("states", [])}
    if raw_root.is_dir():
        for folder in raw_root.iterdir():
            code = folder.name.upper()
            if folder.is_dir() and code in STATE_BOXES and len(folder.name) == 2:
                month, _ = latest_month(folder)
                if pulled_tiles(folder, month):
                    codes.add(code)
    return sorted(codes)
