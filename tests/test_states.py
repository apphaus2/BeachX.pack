import json
import struct
import tempfile
import unittest
from pathlib import Path

from beachx_pack import states, tiles
from beachx_pack.pipeline import build_pack
from beachx_pack.sources import timezone
from tests.test_pack import beach_tiles, write_raw
from tests import full


def square(s, w, n, e):
    return [(s, w), (n, w), (n, e), (s, e), (s, w)]


@full
class StateTests(unittest.TestCase):
    def setUp(self):
        self.hi = states.State("HI", "Hawaii", "15", [square(21.0, -158.5, 22.0, -157.0)])
        self.ca = states.State("CA", "California", "06", [square(21.0, -157.0, 22.0, -156.0)])
        self.every = {"HI": self.hi, "CA": self.ca}

    def test_point_in_state_near_and_elsewhere(self):
        self.assertEqual(states.assign(21.3, -157.8, self.hi, self.every), "tiger")
        self.assertEqual(states.assign(22.01, -157.8, self.hi, self.every), "tiger_near")  # 1.1 km out
        self.assertIsNone(states.assign(22.1, -157.8, self.hi, self.every))  # 11 km out
        self.assertIsNone(states.assign(21.5, -156.5, self.hi, self.every))  # in another state

    def test_shapefile_and_dbase_readers(self):
        ring = square(21.0, -158.0, 22.0, -157.0)
        pts = b"".join(struct.pack("<2d", lng, lat) for lat, lng in ring)
        body = struct.pack("<i4dii", 5, 0, 0, 0, 0, 1, len(ring)) + struct.pack("<i", 0) + pts
        shp = b"\0" * 100 + struct.pack(">ii", 1, len(body) // 2) + body
        self.assertEqual(states.read_shp(shp), {0: [ring]})
        fields = b"STUSPS" + b"\0" * 5 + b"C" + b"\0" * 4 + bytes([2]) + b"\0" * 15
        head = bytes([3, 126, 1, 1]) + struct.pack("<IHH", 1, 32 + 32 + 1, 3) + b"\0" * 20
        dbf = head + fields + b"\r" + b" HI"
        self.assertEqual(states.read_dbf(dbf), [{"STUSPS": "HI"}])

    def test_build_keeps_only_the_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, pack = Path(tmp, "raw"), Path(tmp, "pack", "us", "hi")
            write_raw(raw, beach_tiles())
            keep = lambda rec: ("HI", "US", "tiger") if rec["id"] == "beach_osm_w1" else None  # noqa: E731
            man, _ = build_pack(raw, pack, "2026-10-20", keep=keep, state="HI")
            ids = [r["id"] for r in json.loads((pack / "beaches.json").read_text())]
            self.assertEqual(ids, ["beach_osm_w1"])
            self.assertEqual(man["counts"]["geometry_pipeline"]["other_state"], 1)
            self.assertEqual((man["state"], man["country"]), ("HI", "US"))
            for name in ("beaches.csv", "boundaries.json", "grids.json", "nearby.json",
                         "manifest.json"):
                self.assertTrue((pack / name).exists(), name)


@full
class TileTests(unittest.TestCase):
    def test_coastal_state_keeps_its_tiles_inland_state_gets_generated_ones(self):
        self.assertEqual(tiles.tiles_for_state("HI"), tiles.select_tiles("hawaii"))
        ks = tiles.tiles_for_state("KS", (36.99, -102.05, 40.00, -94.59))
        self.assertEqual(len(ks), 3 * 5)  # the 2 km pad reaches past 40 N
        self.assertEqual(ks[0].id, "KS_36N_104W")
        self.assertTrue(all(t.region == "inland" and t.state == "KS" for t in ks))
        self.assertIn("KS", tiles.states_for_tile(ks[0]))
        self.assertIn("CO", tiles.states_for_tile(ks[0]))

    def test_generated_tiles_are_clipped_to_the_state_box(self):
        # The real TIGER box: Kansas reaches 40.003 N, so a third row of tiles
        # exists, but only as a thin strip, not a 2-degree row of Nebraska.
        ks = tiles.tiles_for_state("KS", (36.993016, -102.051769, 40.003166, -94.588387))
        self.assertEqual(len(ks), 3 * 5)
        north = [t for t in ks if t.id.startswith("KS_40N")]
        self.assertTrue(all(t.north - t.south < 0.05 for t in north))
        first = ks[0]
        self.assertEqual(first.id, "KS_36N_104W")
        self.assertAlmostEqual(first.south, 36.963016)
        self.assertAlmostEqual(first.west, -102.081769)
        self.assertEqual((first.north, first.east), (38.0, -102.0))
        for t in ks:
            self.assertLessEqual(t.north - t.south, 2.0)
            self.assertLessEqual(t.east - t.west, 2.0)

    def test_coastal_state_adds_inland_tiles_beyond_its_coastal_ones(self):
        for code in sorted({t.state for t in tiles.TILES}):
            coastal = [t for t in tiles.TILES if code in tiles.states_for_tile(t)]
            every = tiles.tiles_for_state(code)
            self.assertEqual(every[:len(coastal)], coastal, code)
            self.assertEqual(tiles.tiles_for_state(code, inland=False), coastal, code)
            covers = [t.bbox for t in coastal]
            boxes = [(bs - tiles.TILE_PAD_DEG, bw - tiles.TILE_PAD_DEG,
                      bn + tiles.TILE_PAD_DEG, be + tiles.TILE_PAD_DEG)
                     for bs, bw, bn, be in tiles.STATE_BOXES[code]]
            width = 4 if code == "AK" else 2
            for t in every[len(coastal):]:
                self.assertEqual((t.region, t.state), ("inland", code), t.id)
                # nothing of it lies wholly under the coastal tiles: it is its own remainder
                self.assertEqual(tiles.uncovered(t.bbox, covers), t.bbox, t.id)
                self.assertTrue(any(bs - 1e-9 <= t.south and t.north <= bn + 1e-9
                                    and max(bw, -180) - 1e-9 <= t.west
                                    and t.east <= min(be, 180) + 1e-9
                                    for bs, bw, bn, be in boxes), t.id)
                self.assertLessEqual(t.north - t.south, 2.0)
                self.assertLessEqual(t.east - t.west, width)
            ids = [t.id for t in every]
            self.assertEqual(len(ids), len(set(ids)), code)

    def test_inland_tile_ids_are_stable(self):
        oh = {t.id: t for t in tiles.tiles_for_state("OH")}
        self.assertEqual(sorted(oh), ["MI_41N_85W", "OH_38N_82W", "OH_38N_84W", "OH_38N_86W",
                                      "OH_40N_82W", "OH_40N_84W", "OH_40N_86W", "OH_41N_83W",
                                      "PA_41N_81W"])
        self.assertEqual(oh["OH_38N_84W"].bbox, (38.37, -84.0, 40.0, -82.0))
        self.assertEqual(oh["OH_40N_84W"].bbox, (40.0, -84.0, 41.0, -82.0))  # Erie row is coastal

        def holder(lat, lng):
            return [t.id for t in oh.values()
                    if t.south <= lat <= t.north and t.west <= lng <= t.east]
        self.assertEqual(holder(39.93, -82.47), ["OH_38N_84W"])  # Buckeye Lake
        self.assertEqual(holder(39.49, -84.06), ["OH_38N_86W"])  # Caesar Creek
        self.assertEqual(tiles.tiles_for_state("OH"), tiles.tiles_for_state("OH"))

    def test_existing_tile_sets_unchanged(self):
        # raw/ca/2026-10 holds these; `--tiles coastal` and build keep working from them
        self.assertEqual(sorted(t.id for t in tiles.tiles_for_state("CA", inland=False)), [
            "CA_32N_119W", "CA_32N_121W", "CA_34N_119W", "CA_34N_121W", "CA_34N_123W",
            "CA_36N_123W", "CA_36N_125W", "CA_38N_123W", "CA_38N_125W", "CA_40N_125W",
            "OR_42N_125W"])
        # islands: the hand-written tiles hold every island, so no inland tiles
        for code, region in (("HI", "hawaii"), ("PR", "territories"), ("VI", "territories")):
            self.assertEqual(tiles.tiles_for_state(code),
                             [t for t in tiles.select_tiles(region) if t.state == code], code)
        ks = tiles.tiles_for_state("KS", (36.993016, -102.051769, 40.003166, -94.588387))
        self.assertEqual(sorted(t.id for t in ks), sorted(
            f"KS_{lat}N_{lng}W" for lat in (36, 38, 40) for lng in (96, 98, 100, 102, 104)))
        self.assertEqual(ks, tiles.generated_tiles("KS", (36.993016, -102.051769, 40.003166,
                                                          -94.588387)))
        with self.assertRaises(ValueError):
            tiles.tiles_for_state("KS", inland=False)

    def test_uncovered_is_the_extent_of_what_is_left(self):
        box = (40.0, -84.0, 42.0, -82.0)
        self.assertIsNone(tiles.uncovered(box, [(39.0, -85.0, 43.0, -81.0)]))
        self.assertEqual(tiles.uncovered(box, []), box)
        self.assertEqual(tiles.uncovered(box, [(41.0, -85.0, 43.0, -83.0),
                                               (41.0, -83.0, 43.0, -81.0)]),
                         (40.0, -84.0, 41.0, -82.0))
        # a covered corner leaves the full box: the rest still spans it
        self.assertEqual(tiles.uncovered(box, [(41.0, -83.0, 43.0, -81.0)]), box)

    def test_inland_time_zones(self):
        self.assertEqual(timezone.zone("KS", 38.8, -97.6), "America/Chicago")
        self.assertEqual(timezone.zone("KS", 38.5, -101.8), "America/Denver")
        self.assertEqual(timezone.zone("KS", 37.2, -101.8), "America/Chicago")  # Morton County


if __name__ == "__main__":
    unittest.main()


@full
class InlandStationTests(unittest.TestCase):
    """A lake or inland beach is never tied to a tide station or buoy on a far coast."""

    def setUp(self):
        import json
        import tempfile
        from pathlib import Path
        self.tmp = tempfile.TemporaryDirectory()
        self.raw = Path(self.tmp.name)
        (self.raw / "tides").mkdir()
        (self.raw / "tides" / "stations.json").write_text(json.dumps({"response": {"stations": [
            {"id": "8771450", "name": "Galveston", "lat": 29.31, "lng": -94.79},
            {"id": "8775870", "name": "Corpus Christi", "lat": 27.58, "lng": -97.22}]}}))
        (self.raw / "buoys").mkdir()
        (self.raw / "buoys" / "station_table.json").write_text(json.dumps({"response": {"text": (
            "42035|NDBC|3-meter foundation buoy||Galveston||29.232 N 94.413 W (x)|C|\n"
            "45007|NDBC|3-meter discus buoy||South Michigan||42.674 N 87.026 W (x)|C|\n")}}))

    def tearDown(self):
        self.tmp.cleanup()

    def fresh(self, recs):
        from beachx_pack.sources import buoys as b, tides as t
        return t.fresh(self.raw, recs), b.fresh(self.raw, recs)

    def test_kansas_lake_and_unknown_water_take_no_station(self):
        recs = [{"id": "lake", "latitude": 39.25, "longitude": -96.9, "water_kind": "lake"},
                {"id": "dry", "latitude": 38.8, "longitude": -97.6, "water_kind": None}]
        tide, buoy = self.fresh(recs)
        for rid in ("lake", "dry"):
            self.assertIsNone(tide[rid]["tide_station_id"])
            self.assertIsNone(buoy[rid]["wave_buoy_id"])

    def test_sea_and_near_unknown_water_keep_their_station(self):
        recs = [{"id": "sea", "latitude": 29.0, "longitude": -96.0, "water_kind": "sea"},
                {"id": "near", "latitude": 29.28, "longitude": -94.82, "water_kind": None},
                {"id": "lakeside", "latitude": 42.9, "longitude": -87.85, "water_kind": "lake",
                 "great_lakes": True}]
        tide, buoy = self.fresh(recs)
        self.assertEqual(tide["sea"]["tide_station_id"], "8771450")
        self.assertEqual(tide["near"]["tide_station_id"], "8771450")
        self.assertEqual(buoy["near"]["wave_buoy_id"], "42035")
        self.assertIsNone(tide["lakeside"]["tide_station_id"])
        self.assertEqual(buoy["lakeside"]["wave_buoy_id"], "45007")  # a Great Lakes buoy

    def test_no_buoy_in_reach_still_gives_the_default_margin(self):
        # Kansas: no buoy within 100 km of any beach, so the waves pull writes
        # nothing; every beach must still get the lake or sea default.
        from beachx_pack.sources import waves
        recs = [{"id": "lake", "latitude": 39.25, "longitude": -96.9, "water_kind": "lake"},
                {"id": "dry", "latitude": 38.8, "longitude": -97.6, "water_kind": None}]
        got = waves.fresh(self.raw, recs)
        self.assertEqual(got["lake"]["wave_margin_m"], waves.DEFAULT_LAKE_M)
        self.assertEqual(got["dry"]["wave_margin_m"], waves.DEFAULT_SEA_M)
        self.assertEqual(got["lake"]["wave_margin_source"], "default")
        import shutil
        shutil.rmtree(self.raw / "buoys")
        self.assertIsNone(waves.fresh(self.raw, recs))  # stations not pulled this run

    def test_inland_lake_in_a_great_lakes_tile_is_an_ordinary_lake(self):
        # Ohio's Portage Lakes sit in a Great Lakes tile: their water is an OSM lake
        # polygon, not the coastline that maps the Great Lakes shore.
        from beachx_pack import normalize
        from tests.fixtures import marker, rect, tile, way
        from tests.test_shore import along, coastline

        def shape(water):
            beach = way(1, rect(100, 30, 0), {"natural": "beach"})
            t = tile("OH_A", [beach, marker("US", ["way/1"]), marker("US-OH", ["way/1"])], "OH")
            w = tile("OH_A", water, "OH")
            w["tile"]["region"] = "great_lakes"
            geo, _ = normalize.geometry_blocks([t], {}, water_tiles=[w])
            return geo["beach_osm_w1"]["data"]["shape"]["water"]

        shore_water = shape([coastline(5, [along(0, -150, -15), along(0, 150, -15)])])
        self.assertEqual((shore_water["kind"], shore_water["great_lakes"]), ("lake", True))
        corners = [along(0, -80, 15), along(0, 80, 15), along(0, 80, 300), along(0, -80, 300)]
        lake = coastline(6, corners + corners[:1], {"natural": "water"})
        inland_water = shape([lake])
        self.assertEqual((inland_water["kind"], inland_water["great_lakes"]), ("lake", False))

    def test_great_lakes_coastline_also_in_an_inland_tile_stays_great_lakes(self):
        # an inland tile beside a Great Lakes tile can answer the same coastline way;
        # its copy sorts first (OH_40N_84W < OH_41N_83W) but must not make it sea
        from beachx_pack import normalize
        from tests.fixtures import marker, rect, tile, way
        from tests.test_shore import along, coastline

        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        t = tile("OH_41N_83W", [beach, marker("US", ["way/1"]), marker("US-OH", ["way/1"])], "OH")
        shore = coastline(5, [along(0, -150, -15), along(0, 150, -15)])
        inland = tile("OH_40N_84W", [shore], "OH")
        inland["tile"]["region"] = "inland"
        lakes = tile("OH_41N_83W", [shore], "OH")
        lakes["tile"]["region"] = "great_lakes"
        for order in ([inland, lakes], [lakes, inland]):
            geo, _ = normalize.geometry_blocks([t], {}, water_tiles=order)
            water = geo["beach_osm_w1"]["data"]["shape"]["water"]
            self.assertEqual((water["kind"], water["great_lakes"]), ("lake", True))

    def test_sea_far_from_every_tide_station_is_a_lake(self):
        from beachx_pack import normalize
        from tests.fixtures import marker, rect, tile, way
        from tests.test_shore import along, coastline

        beach = way(1, rect(100, 30, 0), {"natural": "beach"})
        t = tile("HI_A", [beach, marker("US", ["way/1"]), marker("US-HI", ["way/1"])])
        w = tile("HI_A", [coastline(5, [along(0, -150, -15), along(0, 150, -15)])])
        for km, kind in ((None, "sea"), (67.0, "sea"), (138.0, "lake")):
            geo, _ = normalize.geometry_blocks([t], {}, water_tiles=[w],
                                               tide_km=km and (lambda lat, lng: km))
            self.assertEqual(geo["beach_osm_w1"]["data"]["shape"]["water"]["kind"], kind)

    def test_great_lake_polygon_and_the_bay_beside_it_are_great_lakes(self):
        # OSM maps the Great Lakes as natural=water multipolygons, not coastline
        # (Ohio's file has no coastline at all); a bay polygon that opens onto one
        # is Great Lakes water too, in any tile, and never sea.
        from beachx_pack import normalize
        from tests.fixtures import marker, rect, tile, way
        from tests.test_shore import along, coastline

        def shape(water, region):
            beach = way(1, rect(100, 30, 0), {"natural": "beach"})
            t = tile("OH_A", [beach, marker("US", ["way/1"]), marker("US-OH", ["way/1"])], "OH")
            w = tile("OH_A", water, "OH")
            w["tile"]["region"] = region
            geo, _ = normalize.geometry_blocks([t], {}, water_tiles=[w])
            return geo["beach_osm_w1"]["data"]["shape"]["water"]

        def box(oid, near, far, tags):
            c = [along(0, -150, near), along(0, 150, near), along(0, 150, far), along(0, -150, far)]
            return coastline(oid, c + c[:1], tags)

        erie = {"natural": "water", "water": "lake", "name": "Lake Erie", "wikidata": "Q5492"}
        for region in ("great_lakes", "inland"):
            water = shape([box(5, 15, 3000, erie)], region)
            self.assertEqual((water["kind"], water["great_lakes"]), ("lake", True), region)
            bay = box(6, 15, 400, {"natural": "water", "water": "bay"})
            water = shape([bay, box(5, 400, 3000, erie)], region)
            self.assertEqual((water["kind"], water["great_lakes"]), ("lake", True), region)
        other = shape([box(5, 15, 3000, {"natural": "water", "name": "Mosquito Lake"})], "great_lakes")
        self.assertEqual((other["kind"], other["great_lakes"]), ("lake", False))

    def test_great_lakes_buoy_and_margin_only_on_the_great_lakes_shore(self):
        from beachx_pack.sources import waves
        (self.raw / waves.NAME).mkdir()
        (self.raw / waves.NAME / "45007.json").write_text(json.dumps({"result": {
            "url": "https://www.ndbc.noaa.gov/data/historical/stdmet/45007h2025.txt.gz",
            "median_m": 0.6}}))
        recs = [{"id": "shore", "latitude": 42.9, "longitude": -87.85, "water_kind": "lake",
                 "great_lakes": True},
                {"id": "inland", "latitude": 42.9, "longitude": -87.95, "water_kind": "lake",
                 "great_lakes": False}]
        tide, buoy = self.fresh(recs)
        got = waves.fresh(self.raw, recs)
        self.assertIsNone(tide["shore"]["tide_station_id"])
        self.assertEqual(buoy["shore"]["wave_buoy_id"], "45007")
        self.assertEqual(got["shore"]["wave_margin_m"], 0.3)  # half the 0.6 m median
        self.assertEqual(got["shore"]["wave_margin_source"], "NDBC 45007 median WVHT 2025")
        self.assertIsNone(tide["inland"]["tide_station_id"])
        self.assertIsNone(buoy["inland"]["wave_buoy_id"])  # the buoy is within 100 km
        self.assertEqual(got["inland"]["wave_margin_m"], waves.DEFAULT_LAKE_M)
        self.assertEqual(got["inland"]["wave_margin_source"], "default")
