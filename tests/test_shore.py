import math
import unittest

from beachx_pack import grid, normalize, shore, water as waterlib
from beachx_pack.geometry import from_local
from tests.fixtures import LAT0, LNG0, geom, marker, rect, tile, way
from tests import full


def coastline(osm_id, points_en, tags=None):
    pts = [from_local(e, n, LAT0, LNG0) for e, n in points_en]
    return {"type": "way", "id": osm_id, "geometry": geom(pts),
            "tags": tags or {"natural": "coastline"}}


def along(h_deg, a, b):
    """(east, north) of a metres along heading h and b metres across (to the right)."""
    h = math.radians(h_deg)
    return (a * math.sin(h) + b * math.cos(h), a * math.cos(h) - b * math.sin(h))


def build(beach, water):
    t = tile("HI_A", [beach, marker("US", ["way/1"]), marker("US-HI", ["way/1"])])
    w = tile("HI_A", water)
    geo, _ = normalize.geometry_blocks([t], {}, water_tiles=[w])
    return geo["beach_osm_w1"]["data"]["shape"]


@full
class ShoreTests(unittest.TestCase):
    def test_water_edge_turns_y_up_the_beach(self):
        beach = way(1, rect(200, 40, 30), {"natural": "beach"})
        # the coastline runs along the long side 20 m to the right of the axis
        coast = coastline(5, [along(30, -150, 20), along(30, 150, 20)])
        shp = build(beach, [coast])
        self.assertEqual(shp["water"]["kind"], "sea")
        self.assertEqual(shp["water"]["orientation"], "water")
        self.assertAlmostEqual(shp["water"]["edge_m"], 200, delta=1)
        self.assertEqual(len(shp["boundary"]["water_edge"]), 1)
        g = shp["grid"]
        # water to the right of a 30 degree axis is at 120 degrees: up the beach is 300
        self.assertAlmostEqual(g["anchor"]["heading_degrees"], 300.0, delta=0.5)
        cells = shore.cells_of(g)
        touching = [c for c, w in zip(cells, g["water_dm"]) if w == 0]
        self.assertTrue(touching)
        self.assertEqual({c[1] for c in touching}, {min(c[1] for c in cells)})  # lowest row
        far = max(g["water_dm"])
        self.assertAlmostEqual(far / 10, 37.5, delta=0.1)  # top row centre, 40 m wide beach
        self.assertEqual(sorted(set(g["water_dm"]))[:2], [0, 75])  # rows 2.5 and 7.5 m up
        rows = {}
        for (cx, cy), w in zip(cells, g["water_dm"]):
            rows.setdefault(cy, []).append(w)
        means = [sum(v) / len(v) for _, v in sorted(rows.items())]
        self.assertEqual(means, sorted(means))  # farther from the water row by row
        self.assertTrue(any(g["edge"]))
        self.assertFalse(all(g["edge"]))

    def test_beach_drawn_seaward_of_the_coastline(self):
        """The outline meets the coastline on its landward side; the coastline
        keeps land on its left, so the beach is still turned up the beach."""
        beach = way(1, rect(200, 40, 30), {"natural": "beach"})
        coast = coastline(5, [along(30, -150, -20), along(30, 150, -20)])  # land on the left
        shp = build(beach, [coast])
        self.assertAlmostEqual(shp["grid"]["anchor"]["heading_degrees"], 300.0, delta=0.5)
        # the water edge is the outline's seaward side (and its two ends), never the
        # side along the coastline: distances grow up the beach from the sea
        self.assertAlmostEqual(shp["water"]["edge_m"], 280, delta=2)
        g = shp["grid"]
        rows = {}
        for (cx, cy), w in zip(shore.cells_of(g), g["water_dm"]):
            rows.setdefault(cy, []).append(w)
        firsts = [min(v) for _, v in sorted(rows.items())]
        self.assertEqual(firsts[0], 0)
        self.assertEqual(firsts, sorted(firsts))

    def test_lake_polygon_and_no_water(self):
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        e0, n0 = along(0, -80, 15)
        e1, n1 = along(0, 80, 15)
        e2, n2 = along(0, 80, 300)
        e3, n3 = along(0, -80, 300)
        lake = coastline(6, [(e0, n0), (e1, n1), (e2, n2), (e3, n3), (e0, n0)],
                         {"natural": "water", "water": "reservoir"})
        shp = build(beach, [lake])
        self.assertEqual(shp["water"]["kind"], "lake")
        self.assertAlmostEqual(shp["grid"]["anchor"]["heading_degrees"], 270.0, delta=0.5)
        old_tagging = dict(lake, tags={"landuse": "reservoir"})  # still on many reservoirs
        shp = build(beach, [old_tagging])
        self.assertEqual(shp["water"]["kind"], "lake")
        self.assertAlmostEqual(shp["grid"]["anchor"]["heading_degrees"], 270.0, delta=0.5)
        dry = build(beach, [])
        self.assertEqual(dry["water"]["orientation"], "outline")
        self.assertTrue(all(w is None for w in dry["grid"]["water_dm"]))

    def test_river_mapped_only_as_a_centre_line(self):
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})  # 15 m either side of north
        river = coastline(7, [along(0, -300, 25), along(0, 300, 25)], {"waterway": "river"})
        shp = build(beach, [river])
        # a 20 m strip from 15 to 35 m east: the east side is the water edge
        self.assertEqual((shp["water"]["kind"], shp["water"]["source"]), ("river", "river_line"))
        self.assertAlmostEqual(shp["water"]["edge_m"], 100, delta=1)
        self.assertEqual(shp["water"]["orientation"], "water")  # the near bank, not both
        for line in shp["boundary"]["water_edge"]:
            for lat, lng in line:
                self.assertGreater(lng, LNG0)  # on the river's side
        self.assertAlmostEqual(shp["grid"]["anchor"]["heading_degrees"], 270.0, delta=0.5)
        g = shp["grid"]
        cells = shore.cells_of(g)
        touching = {c for c, w in zip(cells, g["water_dm"]) if w == 0}
        self.assertEqual({c[1] for c in touching}, {min(c[1] for c in cells)})  # lowest row

    def test_river_line_width_tag(self):
        self.assertEqual(waterlib.line_width_m({"waterway": "river", "width": "12"}), 12.0)
        self.assertEqual(waterlib.line_width_m({"waterway": "river", "width": "12 m"}), 12.0)
        self.assertEqual(waterlib.line_width_m({"waterway": "canal", "width": "12m"}), 12.0)
        self.assertEqual(waterlib.line_width_m({"waterway": "stream", "width": "wide"}), 5.0)
        self.assertEqual(waterlib.line_width_m({"waterway": "river", "width": "40 ft"}), 20.0)
        self.assertIsNone(waterlib.line_width_m({"waterway": "ditch"}))
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        line = [along(0, -300, 30), along(0, 300, 30)]
        # 20 m wide by default (20 to 40 m east): it meets the beach's east side
        wide = build(beach, [coastline(7, line, {"waterway": "river"})])
        self.assertAlmostEqual(wide["water"]["edge_m"], 100, delta=1)
        # 2 m wide (29 to 31 m east): 14 m off the beach, no water edge, still the river
        narrow = build(beach, [coastline(7, line, {"waterway": "river", "width": "2 m"})])
        self.assertEqual(narrow["water"]["edge_m"], 0)
        self.assertEqual((narrow["water"]["kind"], narrow["water"]["source"]),
                         ("river", "river_line"))
        self.assertAlmostEqual(narrow["grid"]["anchor"]["heading_degrees"], 270.0, delta=0.5)

    def test_river_line_inside_a_riverbank_adds_nothing(self):
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        corners = [along(0, -300, 15), along(0, 300, 15), along(0, 300, 45), along(0, -300, 45)]
        bank = coastline(6, corners + corners[:1], {"waterway": "riverbank"})
        river = coastline(7, [along(0, -300, 30), along(0, 300, 30)], {"waterway": "river"})
        area = build(beach, [bank])
        both = build(beach, [bank, river])
        self.assertEqual((both["water"]["kind"], both["water"]["source"]), ("river", "area"))
        self.assertEqual(both["water"], area["water"])
        self.assertEqual(both["boundary"], area["boundary"])
        self.assertEqual(both["grid"], area["grid"])

    def test_river_line_ending_at_the_coastline_stays_a_river(self):
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        coast = coastline(5, [along(0, 300, 500), along(0, 300, -500)])  # land to the south
        river = coastline(7, [along(0, -200, 25), along(0, 300, 25)], {"waterway": "river"})
        shp = build(beach, [coast, river])
        self.assertEqual((shp["water"]["kind"], shp["water"]["source"]), ("river", "river_line"))
        self.assertAlmostEqual(shp["grid"]["anchor"]["heading_degrees"], 270.0, delta=0.5)

    def test_stream_line_crossing_a_sea_beach_leaves_it_sea(self):
        beach = way(1, rect(200, 40, 30), {"natural": "beach"})
        coast = coastline(5, [along(30, -150, 20), along(30, 150, 20)])
        creek = coastline(8, [along(30, 0, -300), along(30, 0, 20)], {"waterway": "stream"})
        sea = build(beach, [coast])
        both = build(beach, [coast, creek])
        self.assertEqual(both["water"], sea["water"])
        self.assertEqual(both["water"]["source"], "coastline")
        self.assertEqual(both["grid"]["anchor"], sea["grid"]["anchor"])

    def test_creek_along_a_sea_beach_does_not_outvote_the_sea(self):
        """A creek beside the whole length of a beach meets more of its outline
        than the sea at one end does; the coastline still wins (Caspar Headlands)."""
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})  # north 50 to south 50
        coast = coastline(5, [(-500, -53), (500, -53)])  # running east: land to the north
        creek = coastline(8, [(20, -60), (20, 300)], {"waterway": "stream"})  # 17.5 to 22.5 m east
        shp = build(beach, [coast, creek])
        self.assertEqual((shp["water"]["kind"], shp["water"]["source"]), ("sea", "coastline"))

    def test_creek_mouth_beach_short_of_the_coastline_is_sea(self):
        """Only a creek meets the outline, but the coastline lies 30 m past the
        sand, beyond the probes and within NEAR_M: the beach is the sea's (Jones
        Beach, Wages Creek Beach). With the coastline 300 m off it stays a river."""
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        creek = coastline(8, [(20, -90), (20, 300)], {"waterway": "stream"})
        near = build(beach, [coastline(5, [(-500, -80), (500, -80)]), creek])
        self.assertEqual((near["water"]["kind"], near["water"]["source"]), ("sea", "coastline"))
        far = build(beach, [coastline(5, [(-500, -350), (500, -350)]), creek])
        self.assertEqual((far["water"]["kind"], far["water"]["source"]), ("river", "river_line"))

    def test_stream_over_the_sand_does_not_outvote_a_sea_out_of_reach(self):
        """No outline meets water, so the kind comes from the nearest water; a
        stream drawn inside the beach is nearer than the coastline 150 m off, but
        the beach is the sea's (Manhattan Beach)."""
        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        coast = coastline(5, [(-500, -200), (500, -200)])  # land to the north
        creek = coastline(8, [(0, -10), (0, 10)], {"waterway": "stream"})
        shp = build(beach, [coast, creek])
        self.assertEqual((shp["water"]["kind"], shp["water"]["source"]), ("sea", "coastline"))
        heading = shp["grid"]["anchor"]["heading_degrees"]
        self.assertLess(min(heading, 360 - heading), 10)  # y up the beach, away from the sea
        alone = build(beach, [creek])
        self.assertEqual((alone["water"]["kind"], alone["water"]["source"]), ("river", "river_line"))

    def test_water_without_river_lines_hashes_and_builds_as_before(self):
        from beachx_pack.hashing import element_hash, sha256
        beach = way(1, rect(200, 40, 30), {"natural": "beach"})
        coast = coastline(5, [along(30, -150, 20), along(30, 150, 20)])
        t = tile("HI_A", [beach, marker("US", ["way/1"]), marker("US-HI", ["way/1"])])
        geo, _ = normalize.geometry_blocks([t], {}, water_tiles=[tile("HI_A", [coast])])
        blk = geo["beach_osm_w1"]
        # the hash every pack built before river lines carries
        self.assertEqual(blk["hash"], sha256([element_hash(beach),
                                              [["way/5", element_hash(coast), "sea"]], None]))
        self.assertEqual(blk["data"]["shape"]["water"]["source"], "coastline")
        self.assertIsNone(build(beach, [])["water"]["source"])

    def test_traverse_marks_every_crossed_cell(self):
        cells = set(shore._traverse(0.5, 0.5, 14.5, 4.5, 5))
        self.assertEqual(cells, {(0, 0), (1, 0), (2, 0)})
        diag = set(shore._traverse(1, 1, 9, 9, 5))
        self.assertTrue({(0, 0), (1, 1)} <= diag)

    def test_heading_from_seaward(self):
        self.assertEqual(shore.heading_from((0, -1), None), 0.0)   # water south: y north
        self.assertEqual(shore.heading_from((1, 0), None), 270.0)  # water east: y west
        self.assertIsNone(shore.heading_from(None, None))


if __name__ == "__main__":
    unittest.main()
