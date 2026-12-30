import gzip
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from beachx_pack import geofabrik as g
from beachx_pack.states import State
from beachx_pack.tiles import Tile
from tests import full

TILE = Tile("HI_TEST", 21.0, -158.0, 21.5, -157.5, "HI", "US", "hawaii")

# a beach way (Waikiki-ish), a beach node, a coastline 100 m off, a stream 2 km
# off, a pond 400 m off, a toilet 200 m off, a parking lot 1 km off, and a
# relation beach made of one way
OPL = """\
n1 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8300 y21.2700
n2 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8290 y21.2700
n3 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8290 y21.2710
n4 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8300 y21.2710
n5 v3 dV c0 t2021-05-05T00:00:00Z i0 u Tname=Little%20%Beach,natural=beach x-157.7000 y21.3000
n6 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8350 y21.2690
n7 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8250 y21.2690
n8 v2 dV c0 t2020-01-01T00:00:00Z i0 u Tamenity=toilets x-157.8295 y21.2728
n9 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8300 y21.2900
n10 v1 dV c0 t2020-01-01T00:00:00Z i0 u T x-157.8290 y21.2900
w10 v7 dV c0 t2022-02-02T00:00:00Z i0 u Tname=Kuhio%20%Beach,natural=beach,surface=sand Nn1,n2,n3,n4,n1
w11 v2 dV c0 t2020-01-01T00:00:00Z i0 u Tnatural=coastline Nn7,n6
w12 v1 dV c0 t2020-01-01T00:00:00Z i0 u Twaterway=stream Nn9,n10
w13 v1 dV c0 t2020-01-01T00:00:00Z i0 u Twaterway=stream,name=Ala%20%Wai Nn4,n3
r20 v1 dV c0 t2023-03-03T00:00:00Z i0 u Tnatural=beach,type=multipolygon Mw10@outer
"""


def objs():
    return g.parse_opl(OPL.splitlines())


def square(s, w, n, e):
    return [(s, w), (s, e), (n, e), (n, w), (s, w)]


class OplTests(unittest.TestCase):
    def test_parse_opl(self):
        o = objs()
        self.assertEqual(o["n"][5]["tags"], {"name": "Little Beach", "natural": "beach"})
        self.assertEqual((o["n"][5]["lat"], o["n"][5]["lon"], o["n"][5]["version"]), (21.3, -157.7, 3))
        self.assertEqual(o["w"][10]["nodes"], [1, 2, 3, 4, 1])
        self.assertEqual(o["w"][10]["timestamp"], "2022-02-02T00:00:00Z")
        self.assertEqual(o["r"][20]["members"], [("w", 10, "outer")])
        self.assertEqual(o["n"][1]["tags"], {})

    def test_escapes_in_tags_and_roles(self):
        o = g.parse_opl(["w1 v1 Tname=A%2c%B%3d%C,note=x%20%y Nn1", "r2 v1 T Mw1@in%20%ner"])
        self.assertEqual(o["w"][1]["tags"], {"name": "A,B=C", "note": "x y"})
        self.assertEqual(o["r"][2]["members"], [("w", 1, "in ner")])


@full
class ElementTests(unittest.TestCase):
    def test_way_with_meta_and_geometry(self):
        el = g.element(objs(), "w", 10, meta=True, geom="geom")
        self.assertEqual(el["type"], "way")
        self.assertEqual(el["version"], 7)
        self.assertNotIn("changeset", el)
        self.assertEqual(el["nodes"], [1, 2, 3, 4, 1])
        self.assertEqual(el["geometry"][0], {"lat": 21.27, "lon": -157.83})
        self.assertEqual(el["bounds"], {"minlat": 21.27, "minlon": -157.83, "maxlat": 21.271,
                                        "maxlon": -157.829})
        from beachx_pack.hashing import element_hash
        self.assertEqual(el["source_hash"], element_hash(el))

    def test_relation_members_carry_geometry(self):
        el = g.element(objs(), "r", 20, meta=True, geom="geom")
        self.assertEqual(el["members"][0]["type"], "way")
        self.assertEqual(el["members"][0]["role"], "outer")
        self.assertEqual(len(el["members"][0]["geometry"]), 5)

    def test_center_for_nearby_and_no_meta_for_water(self):
        o = objs()
        way = g.element(o, "w", 10, meta=True, geom="center")
        self.assertEqual(way["center"], {"lat": 21.2705, "lon": -157.8295})
        self.assertNotIn("geometry", way)
        water = g.element(o, "w", 11, meta=False, geom="geom")
        self.assertNotIn("version", water)
        self.assertNotIn("timestamp", water)

    def test_filters_match_exact_tag_values(self):
        self.assertTrue(g.is_water("w", {"natural": "coastline"}))
        self.assertFalse(g.is_water("r", {"natural": "coastline"}))
        self.assertTrue(g.is_water("r", {"natural": "water"}))
        self.assertFalse(g.is_water("n", {"natural": "water"}))
        self.assertTrue(g.is_water("w", {"waterway": "canal"}))
        self.assertFalse(g.is_water("r", {"waterway": "river"}))
        self.assertFalse(g.is_water("w", {"waterway": "ditch"}))
        self.assertTrue(g.is_nearby({"amenity": "toilets"}))
        self.assertTrue(g.is_nearby({"man_made": "surveillance", "surveillance:type": "webcam"}))
        self.assertFalse(g.is_nearby({"man_made": "surveillance"}))
        self.assertTrue(g.is_nearby({"natural": "reef", "name": "Hale"}))
        self.assertTrue(g.is_nearby({"natural": "reef"}))
        self.assertTrue(g.is_nearby({"sport": "swimming;surfing"}))
        self.assertFalse(g.is_nearby({"sport": "tennis"}))
        self.assertFalse(g.is_nearby({"man_made": "pier"}))  # an unnamed dock
        self.assertFalse(g.is_nearby({"shop": "car"}))
        self.assertFalse(g.is_nearby({"disused:amenity": "toilets"}))


@full
class GeometryTests(unittest.TestCase):
    def test_in_box_by_point_or_crossing_segment(self):
        self.assertTrue(g.in_box([[(21.2, -157.7)]], TILE.bbox))
        self.assertFalse(g.in_box([[(22.2, -157.7)]], TILE.bbox))
        # both ends outside, the segment crosses the box
        self.assertTrue(g.in_box([[(20.9, -157.7), (21.6, -157.7)]], TILE.bbox))

    def test_within_metres_of_a_beach(self):
        o = objs()
        near = g.Near([g.lines_of(o, "w", 10)])
        self.assertTrue(near.within(g.lines_of(o, "w", 11), 500))  # coastline about 110 m
        self.assertFalse(near.within(g.lines_of(o, "w", 12), 500))  # stream about 2 km
        self.assertTrue(near.within(g.lines_of(o, "n", 8), 300))  # toilet about 200 m
        self.assertFalse(near.within(g.lines_of(o, "n", 8), 100))
        self.assertTrue(near.within(g.lines_of(o, "w", 13), 1))  # on the beach's edge

    def test_extract_polygon_squares_never_overlap(self):
        lines = [[[(21.27, -157.83), (21.271, -157.829)]], [[(21.272, -157.828)]],
                 [[(21.5, -157.5)]]]
        poly = g.extract_polygon(lines, 600)
        boxes = [(p[0][0][1], p[0][0][0], p[0][2][1], p[0][2][0])
                 for p in poly["geometry"]["coordinates"]]
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                overlap = min(a[2], b[2]) - max(a[0], b[0]) > 1e-9 and \
                    min(a[3], b[3]) - max(a[1], b[1]) > 1e-9
                self.assertFalse(overlap, (a, b))
        for lat, lon in [(21.27, -157.83), (21.5, -157.5), (21.275, -157.83)]:  # 600 m reach
            self.assertTrue(any(b[0] <= lat <= b[2] and b[1] <= lon <= b[3] for b in boxes))

    def test_area_markers_from_state_polygons(self):
        o = objs()
        hi = State("HI", "Hawaii", "15", [square(18.0, -161.0, 23.0, -154.0)])
        keys = [("w", 10), ("n", 5)]
        lines = {k: g.lines_of(o, *k) for k in keys}
        foreign = {("n", 5): [[(30.0, -140.0)]], ("w", 10): lines[("w", 10)]}
        marks = g.area_markers(TILE, keys, foreign, {"HI": hi})
        self.assertEqual(marks[0]["tags"]["code"], "US")
        self.assertEqual(marks[0]["tags"]["members"], "way/10")  # the point at sea is foreign
        self.assertEqual(marks[1]["tags"], {"code": "US-HI", "area_ids": "tiger:15",
                                            "members": "way/10"})


@full
class TilePayloadTests(unittest.TestCase):
    def test_payloads_per_kind(self):
        o = objs()
        hi = State("HI", "Hawaii", "15", [square(18.0, -161.0, 23.0, -154.0)])
        info = {"snapshot": "hawaii-261206.osm.pbf", "osm_base": "2026-12-06T21:21:20Z"}
        out = g.tile_payloads(TILE, o, o, info, {"HI": hi})
        beaches = out["osm"]["response"]["elements"]
        ids = sorted((e["type"], e["id"]) for e in beaches if e["type"] != "beachx_area")
        self.assertEqual(ids, [("node", 5), ("relation", 20), ("way", 10)])
        self.assertEqual(out["osm"]["endpoint"], "geofabrik:hawaii-261206.osm.pbf")
        self.assertEqual(out["osm"]["response"]["osm3s"]["timestamp_osm_base"], "2026-12-06T21:21:20Z")
        water = sorted(e["id"] for e in out["osm_water"]["response"]["elements"])
        self.assertEqual(water, [11, 13])  # not the stream 2 km off
        nearby = [e["id"] for e in out["osm_nearby"]["response"]["elements"]]
        self.assertEqual(nearby, [8])
        from beachx_pack.tilefiles import summarize
        self.assertIn("US-HI:3", summarize(out["osm"], "osm"))

    def test_a_tile_with_no_beaches_is_empty(self):
        o = objs()
        empty = Tile("HI_EMPTY", 19.0, -156.0, 19.5, -155.5, "HI", "US", "hawaii")
        out = g.tile_payloads(empty, o, o, {"snapshot": "x", "osm_base": None}, {})
        self.assertEqual(out["osm_water"]["response"]["elements"], [])
        self.assertEqual(out["osm_water"]["empty"], "no beaches in the tile")


@full
class PullTests(unittest.TestCase):
    """The osm queue has one source, the snapshot, and reads it only for missing tiles."""

    def pull(self, raw, **kw):
        info = {"snapshot": "hawaii-261206.osm.pbf", "osm_base": "2026-12-06T21:21:20Z"}
        with mock.patch.object(g, "fetch_snapshot", return_value=Path("x")) as fetch, \
                mock.patch.object(g, "filter_snapshot", return_value=("b", "n", info)), \
                mock.patch.object(g, "read_opl", side_effect=lambda p: objs()), \
                mock.patch("beachx_pack.states.load", return_value={}):
            return g.pull_tiles("HI", [TILE], raw, log=lambda *a: None, **kw), fetch.call_count

    def test_tiles_are_written_once_and_again_under_force(self):
        from beachx_pack.tilefiles import KINDS, load_tiles
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            status, fetched = self.pull(raw)
            self.assertEqual(fetched, 1)
            for kind in KINDS:
                self.assertEqual((status[kind]["ok"], status[kind]["failed_tiles"]), (1, []))
                self.assertEqual([t["endpoint"] for t in load_tiles(raw, kind)],
                                 ["geofabrik:hawaii-261206.osm.pbf"])
            status, fetched = self.pull(raw)
            self.assertEqual((fetched, status["osm"]["cached"]), (0, 1))
            status, fetched = self.pull(raw, force=True)
            self.assertEqual((fetched, status["osm"]["ok"]), (1, 1))

    def test_a_missing_snapshot_fails_every_tile(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(g, "fetch_snapshot", side_effect=g.GeofabrikError("gone")):
            status = g.pull_tiles("HI", [TILE], Path(tmp), log=lambda *a: None)
        self.assertEqual(status["osm"]["failed_tiles"], [TILE.id])

    def test_the_command_line_offers_no_other_osm_source(self):
        import contextlib
        import io
        from beachx_pack.cli import parser
        self.assertEqual(parser().parse_args(["pull", "--state", "HI", "--queue", "osm"]).queue, "osm")
        for old in (["--queue", "overpass"], ["--via", "overpass"], ["--endpoint", "https://x"]):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                parser().parse_args(["pull", "--state", "HI", *old])


@full
class SnapshotTests(unittest.TestCase):
    def test_names_and_freshness(self):
        self.assertEqual(g.snapshot_name("VI", date(2026, 12, 6)), "us-virgin-islands-261206.osm.pbf")
        self.assertEqual(len(g.SLUGS), 53)
        self.assertTrue(g._fresh("hawaii-261206.osm.pbf", date(2026, 12, 13)))
        self.assertFalse(g._fresh("hawaii-261206.osm.pbf", date(2026, 12, 14)))

    def test_md5_check(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x-261206.osm.pbf"
            p.write_bytes(b"pbf")
            (Path(d) / "x-261206.osm.pbf.md5").write_text(g.md5_of(p) + "  x-261206.osm.pbf\n")
            self.assertTrue(g._checked(p))
            p.write_bytes(b"changed")
            self.assertFalse(g._checked(p))

    def test_wsl_paths(self):
        self.assertTrue(g.in_wsl(["wsl", "osmium"]))
        self.assertFalse(g.in_wsl(["osmium"]))
        with mock.patch("os.path.splitdrive", return_value=("C:", "\\Temp\\a.pbf")), \
                mock.patch.object(Path, "resolve", lambda self: self):
            self.assertEqual(g.osmium_path(Path("C:/Temp/a.pbf"), ["wsl", "osmium"]), "/mnt/c/Temp/a.pbf")

    def test_missing_osmium_says_how_to_install(self):
        with mock.patch.dict("os.environ", {"BEACHX_OSMIUM": "no-such-osmium-binary"}):
            with self.assertRaises(g.GeofabrikError) as ctx:
                g.osmium_command()
        self.assertIn("osmium-tool", str(ctx.exception))


@full
class OsmiumTests(unittest.TestCase):
    """End to end through osmium on a tiny file; skipped where osmium is absent."""

    def test_filter_snapshot(self):
        try:
            cmd = g.osmium_command()
        except g.GeofabrikError as err:
            self.skipTest(str(err))
        with tempfile.TemporaryDirectory() as share, tempfile.TemporaryDirectory() as work:
            opl = Path(work) / "tiny.opl"
            opl.write_text(OPL, encoding="utf-8", newline="\n")
            pbf = Path(share) / "hawaii-261206.osm.pbf"
            local = Path(work) / "tiny.osm.pbf"
            g.run_osmium(cmd, "cat", g.osmium_path(opl, cmd), "-O", "-o", g.osmium_path(local, cmd))
            pbf.write_bytes(local.read_bytes())
            with mock.patch.dict("os.environ", {"BEACHX_OSMIUM_WORK": work}), \
                    mock.patch.object(g, "run_osmium", wraps=g.run_osmium) as run:
                beaches_opl, near_opl, info = g.filter_snapshot(pbf, log=lambda *a: None)
                self.assertEqual(run.call_count, 4)  # fileinfo, two tags-filters, extract
            b = g.read_opl(beaches_opl)
            self.assertEqual(sorted(i for i, o in b["w"].items() if g.is_beach(o["tags"])), [10])
            self.assertIn(20, b["r"])
            n = g.read_opl(near_opl)
            self.assertIn(11, n["w"])  # coastline
            self.assertIn(8, n["n"])  # toilet
            self.assertNotIn(12, n["w"])  # the stream 2 km off is outside the extract
            self.assertEqual(info["version"], g.VERSION)
            # filtered once: a second call reuses the files
            with mock.patch.object(g, "run_osmium") as run:
                g.filter_snapshot(pbf, log=lambda *a: None)
                run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
