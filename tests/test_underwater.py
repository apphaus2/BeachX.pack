"""Launch facts, Florida's snorkel reefs, depths at mapped points, and Hawaii's bottom."""

import json
import tempfile
import unittest
from pathlib import Path

from beachx_pack import appkinds
from beachx_pack.assemble import features
from beachx_pack.nearby import kind_of
from beachx_pack.sources import bottom, snorkelreefs, spotdepth

F = appkinds.features_of


def item(tags, osm_type="node", osm_id=1):
    return {"osm_type": osm_type, "osm_id": osm_id, "name": tags.get("name"), "latitude": 21.0,
            "longitude": -157.0, "distance_m": 5.0, "tags": tags}


def beach(state="FL", items=(), **more):
    return {"id": "b", "state": state, "water_kind": "sea", "latitude": 30.0, "longitude": -87.0,
            "bbox": None, "tide_mhw_above_navd88_m": 0.3, "tide_mhw_above_msl_m": 0.2,
            "_shape": {}, "_blocks": {"nearby": {"data": {"items": list(items)}}}, **more}


class LaunchTests(unittest.TestCase):
    def test_ramp_open_to_canoes_is_a_launch_too(self):
        self.assertEqual(F({"leisure": "slipway", "canoe": "yes"}), ["boat_ramp", "kayak_launch"])
        self.assertEqual(F({"leisure": "slipway", "canoe": "no"}), ["boat_ramp"])
        self.assertEqual(F({"leisure": "slipway"}), ["boat_ramp"])

    def test_a_launch_that_says_no(self):
        self.assertEqual(F({"waterway": "access_point", "canoe": "no"}), [])
        self.assertEqual(F({"waterway": "access_point", "canoe": "no", "kayak": "yes"}),
                         ["kayak_launch"])
        self.assertEqual(F({"waterway": "access_point"}), ["kayak_launch"])
        self.assertEqual(F({"canoe": "put_in"}), ["kayak_launch"])

    def test_facts_are_osms_words_and_empty_when_silent(self):
        row, = appkinds.features([item({"leisure": "slipway", "surface": "concrete", "fee": "no",
                                        "description": "Boat Ramp"})])
        self.assertEqual((row["surface"], row["fee"], row["trailer"], row["description"]),
                         ("concrete", "no", None, None))
        row, = appkinds.features([item({"natural": "bare_rock", "surface": "rock"})])
        self.assertIsNone(row["surface"])

    def test_named_reef_that_is_something_else_is_no_surf_spot(self):
        for tags in ({"seamark:type": "wreck"}, {"reef": "pilings"}, {"ruins": "yes"},
                     {"note": "Prefabricated artificial reef"}, {"sport": "scuba_diving"}):
            tags = {"natural": "reef", "name": "X", **tags}
            self.assertNotIn("surf_spot", F(tags), tags)
            self.assertNotEqual(kind_of(tags), "surf_spot")
        self.assertIn("surf_spot", F({"natural": "reef", "name": "Canoes", "seamark:type": "rock",
                                      "sport": "surfing"}))


class SnorkelReefTests(unittest.TestCase):
    def reef(self, name, lat, about="", depth=12.0, date="06/00/2014"):
        return {"attributes": {"DeployID": name, "Name": name, "Description": about, "Depth": depth,
                               "Relief": None, "DeployDate": date}, "geometry": {"x": -87.0, "y": lat}}

    def test_only_snorkel_reefs_near_the_beach(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            self.assertIsNone(snorkelreefs.fresh(raw, [beach()]))
            (raw / "snorkelreefs").mkdir()
            (raw / "snorkelreefs/reefs.json").write_text(json.dumps({"features": [
                self.reef("Near  Snorkel Reef", 30.001), self.reef("Far Snorkel Reef", 30.01),
                self.reef("Fishing Reef", 30.001), self.reef("B", 30.002, "for snorkelers", None)]}))
            got = snorkelreefs.fresh(raw, [beach()])["b"]
        self.assertEqual([(r["name"], r["depth_m"], r["placed_on"]) for r in got["snorkel_reefs"]],
                         [("Near Snorkel Reef", 3.7, "2014-06"), ("B", None, "2014-06")])
        for row in snorkelreefs.rows(got):
            self.assertTrue(row["license"] and row["credit"] and row["source_url"])

    def test_dates(self):
        self.assertEqual([snorkelreefs._placed(d) for d in ("06/26/2014", "00/00/1998", "", None)],
                         ["2014-06-26", "1998", None, None])


class DepthTests(unittest.TestCase):
    SPOT = {"sport": "snorkeling"}

    def test_which_spots_are_asked(self):
        self.assertEqual(len(spotdepth.spots(beach(items=[item(self.SPOT)]))), 1)
        for bad in (beach(items=[item(self.SPOT, "way")]),
                    beach(items=[item({**self.SPOT, "natural": "spring"})]),
                    beach(items=[item({**self.SPOT, "fixme": "position is estimated"})]),
                    beach("CA", [item(self.SPOT)]),
                    beach(items=[item(self.SPOT)], water_kind="lake")):
            self.assertEqual(spotdepth.spots(bad), [])

    def test_only_the_fine_model_counts(self):
        def answer(cell, value="-3.0"):
            return {"value": value, "catalogItems": {"features": [
                {"attributes": {"CellsizeArcseconds": cell}}]}}
        self.assertEqual(spotdepth.height(answer(1 / 9)), -3.0)
        self.assertIsNone(spotdepth.height(answer(15)))
        self.assertIsNone(spotdepth.height(answer(1 / 9, "NoData")))
        self.assertIsNone(spotdepth.height({}))

    def test_depth_is_below_mean_sea_level(self):
        self.assertEqual(spotdepth.depth(-3.0, beach()), 3.0)
        # mean sea level 1.4 m above NAVD 88, as on Puget Sound
        self.assertEqual(spotdepth.depth(-3.0, beach("WA", tide_mhw_above_navd88_m=2.5,
                                                     tide_mhw_above_msl_m=1.1)), 4.5)
        self.assertEqual(spotdepth.depth(-1.54, beach("HI", tide_mhw_above_navd88_m=None)), 1.5)
        self.assertIsNone(spotdepth.depth(-3.0, beach(tide_mhw_above_navd88_m=None)))
        self.assertIsNone(spotdepth.depth(1.0, beach()))  # land

    def test_depth_reaches_only_its_own_row(self):
        items = [item({**self.SPOT, "natural": "reef"}, osm_id=7), item(self.SPOT, osm_id=8)]
        rows = features(items, {"spot_depths": {"node/7": 2.5}})
        self.assertEqual({(r["kind"], r["osm_id"]): r["depth_m"] for r in rows},
                         {("snorkel", 7): 2.5, ("snorkel", 8): None, ("reef", 7): None})
        self.assertEqual({bool(r["depth_source"] and r["depth_license"]) for r in rows if r["depth_m"]},
                         {True})
        self.assertTrue(all(r["depth_source"] is None for r in rows if not r["depth_m"]))


class BottomTests(unittest.TestCase):
    def test_kind(self):
        sand = {"M_STRUCT": bottom.SOFT, "D_STRUCT": "Sand"}
        mud = {"M_STRUCT": bottom.SOFT, "D_STRUCT": "Mud"}
        reef = {"M_STRUCT": bottom.HARD, "D_STRUCT": "Aggregate Reef"}
        land = {"M_STRUCT": "Other Delineations", "D_STRUCT": "Land"}
        k = bottom.kind
        self.assertEqual([k([sand] * 3), k([mud] * 3), k([reef] * 3), k([land, reef, reef]),
                          k([sand, reef, reef]), k([land, None, sand]), k([None] * 3)],
                         ["sand", "mud", "hard", "hard", "mixed", None, None])

    def test_points_run_seaward_from_the_water_edge(self):
        rec = beach("HI", sea_bearing_degrees=180.0, latitude=21.001, longitude=-157.0,
                    _shape={"boundary": {"water_edge": [[[21.0, -157.01], [21.0, -156.99]]]}})
        pts = bottom.points(rec)
        self.assertEqual([round((21.0 - lat) * 111_000 / 50) for lat, _ in pts], [1, 2, 4])
        self.assertIsNone(bottom.points({**rec, "state": "FL"}))
        self.assertIsNone(bottom.points({**rec, "sea_bearing_degrees": None}))


if __name__ == "__main__":
    unittest.main()
