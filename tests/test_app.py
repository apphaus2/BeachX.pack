"""What the app reads: places, features, cameras, photos, shape facts, the world pack."""
import tarfile
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from beachx_pack import SCHEMA_VERSION, appkinds, assemble, dist, export, nearby, photos, world
from beachx_pack.pipeline import build_pack
from beachx_pack.sources import commons, zcta
from beachx_pack.states import State
from tests import full
from tests.fixtures import LAT0, LNG0, rect, tile, way
from tests.test_pack import beach_tiles, write_raw


def node(osm_id, tags, lat=LAT0, lng=LNG0):
    return {"type": "node", "id": osm_id, "lat": lat, "lon": lng, "version": 1, "tags": tags}


def photo(title, **kw):
    return {"title": f"File:{title}", "mime": "image/jpeg", "width": 3000, "height": 2000,
            "thumb": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/a.jpg/960px-a.jpg",
            "page": "https://commons.wikimedia.org/wiki/File:A.jpg", "author": "A. Person",
            "license": "CC BY-SA 4.0", "license_url": "https://creativecommons.org/licenses/by-sa/4.0",
            "restrictions": None, "categories": "", **kw}


class KindTests(unittest.TestCase):
    def test_places(self):
        kinds = lambda t: [(k, n) for k, _, n in appkinds.places_of(t)]  # noqa: E731
        self.assertEqual(kinds({"amenity": "toilets", "drinking_water": "yes"}),
                         [("restroom", "Restrooms"), ("water", "Drinking water")])
        self.assertEqual(kinds({"amenity": "parking", "access": "private"}), [])
        self.assertEqual(kinds({"amenity": "parking", "access": "customers"}), [("parking", "Parking")])
        self.assertEqual(kinds({"shop": "surf"}), [("shop", "Surf shop")])
        self.assertEqual(kinds({"shop": "car"}), [])
        self.assertEqual(kinds({"emergency": "lifeguard", "lifeguard": "tower"}),
                         [("lifeguard", "Lifeguard tower")])
        self.assertEqual(kinds({"emergency": "lifeguard"}), [("lifeguard", "Lifeguard")])

    def test_features(self):
        f = appkinds.features_of
        self.assertEqual(f({"natural": "reef"}), ["reef"])
        self.assertEqual(f({"natural": "reef", "name": "Canoes"}), ["surf_spot", "reef"])
        self.assertEqual(f({"sport": "surfing", "shop": "surf"}), [])
        self.assertEqual(f({"man_made": "pier"}), [])
        self.assertEqual(f({"man_made": "pier", "access": "yes"}), ["pier"])
        self.assertEqual(f({"man_made": "pier", "name": "P", "access": "private"}), [])
        self.assertEqual(f({"sport": "volleyball"}), [])
        self.assertEqual(f({"sport": "volleyball", "surface": "sand"}), ["volleyball"])
        self.assertEqual(f({"leisure": "slipway"}), ["boat_ramp"])

    def test_every_kind_is_one_nearby_keeps(self):
        for tags in ({"amenity": "cafe"}, {"shop": "gift"}, {"canoe": "put_in"},
                     {"natural": "bare_rock"}, {"water": "tidal_pool"}):
            self.assertIn(nearby.kind_of(tags), nearby.KINDS)

    def test_a_long_pier_counts_from_its_nearest_end_and_rock_only_on_the_shore(self):
        edge = [(LAT0, LNG0), (LAT0 + 0.002, LNG0)]
        shape = {"kind": "point", "point": (LAT0, LNG0), "bbox": (LAT0, LNG0, LAT0, LNG0),
                 "edge": [edge]}
        line = [(LAT0, LNG0 + 0.001), (LAT0, LNG0 + 0.01)]  # 100 m to 1 km away
        pier = nearby.item_record(way(9, line, {"man_made": "pier", "name": "Long"}))
        got = nearby.attach({"b": shape}, [pier])["b"][0]
        self.assertAlmostEqual(got["distance_m"], 104, delta=2)
        self.assertAlmostEqual(got["longitude"], LNG0 + 0.0055, places=6)  # shown at its middle
        self.assertNotIn("_lines", got)
        near = nearby.item_record(way(1, rect(20, 20, 0, offset=(60, 0)), {"natural": "bare_rock"}))
        far = nearby.item_record(way(2, rect(20, 20, 0, offset=(250, 0)), {"natural": "bare_rock"}))
        items = nearby.attach({"b": shape}, [near, far])["b"]
        self.assertEqual([i.get("inland", False) for i in items], [False, True])
        self.assertEqual([r["osm_id"] for r in appkinds.features(items)], [1])

    def test_camera_rights(self):
        item = {"name": None, "latitude": 1, "longitude": 2, "distance_m": 3, "osm_type": "node",
                "osm_id": 4, "webcam_url": "https://cams.example.gov/a"}
        self.assertEqual(appkinds.cameras([item], {})[0]["rights"], "unknown")
        rule = {"https://cams.example.gov/": {"rights": "public_domain", "view": "other",
                                              "rights_source": "https://example.gov/terms"}}
        got = appkinds.cameras([item], appkinds.check_cameras(rule))[0]
        self.assertEqual((got["rights"], got["view"]), ("public_domain", "other"))
        with self.assertRaises(ValueError):  # a right with no page that says so
            appkinds.check_cameras({"https://x/": {"rights": "permitted"}})

    def test_added_cameras(self):
        cam = {"name": "Cam", "state": "HI", "beaches": ["b"], "url": "https://x.gov/page",
               "still_url": "https://x.gov/a.jpg", "latitude": 1.0, "longitude": 2.0,
               "rights": "public_domain", "rights_source": "https://x.gov/terms",
               "credit": "X", "view": "beach"}
        self.assertEqual(appkinds.check_added_cameras([cam]), [cam])
        got = appkinds.added_cameras("b", [cam], lambda lat, lng: 12.34)
        self.assertEqual((got[0]["still_url"], got[0]["credit"], got[0]["distance_m"]),
                         ("https://x.gov/a.jpg", "X", 12.3))
        self.assertEqual(appkinds.added_cameras("other", [cam], None), [])
        for bad in ({"rights": "unknown"}, {"view": "other"}, {"credit": ""},
                    {"still_url": "http://x.gov/a.jpg"}, {"beaches": []}):
            with self.assertRaises(ValueError):
                appkinds.check_added_cameras([{**cam, **bad}])

    def test_the_committed_camera_rules_are_valid(self):
        path = Path(__file__).resolve().parents[1] / "overrides" / "cameras.json"
        appkinds.check_cameras(json.loads(path.read_text(encoding="utf-8")))
        added = json.loads(path.with_name("cameras_added.json").read_text(encoding="utf-8"))
        self.assertTrue(appkinds.check_added_cameras(added))


class ShapeFactTests(unittest.TestCase):
    def test_sea_bearing_is_opposite_the_heading_and_only_when_known(self):
        grid = {"anchor": {"heading_degrees": 41.3}}
        self.assertEqual(assemble.sea_bearing({"orientation": "water"}, grid), 221.3)
        self.assertIsNone(assemble.sea_bearing({"orientation": "outline"}, grid))
        self.assertIsNone(assemble.sea_bearing({"orientation": "water"}, None))

    def test_city_never_comes_from_another_state(self):
        near = {"place": None, "nearest_place": "Topock", "nearest_place_state": "AZ", "state": "CA"}
        self.assertIsNone(assemble.city(near)["city"])
        self.assertEqual(assemble.city({**near, "state": "AZ"}),
                         {"city": "Topock", "city_is_nearest": True})
        self.assertEqual(assemble.city({**near, "place": "Needles"}),
                         {"city": "Needles", "city_is_nearest": False})

    def test_city_names_drop_census_words(self):
        for raw, said in (("Santa Monica city", "Santa Monica"), ("Urban Honolulu CDP", "Honolulu"),
                          ("Culver City city", "Culver City"),
                          ("San Buenaventura (Ventura) city", "Ventura"), ("Hāna", "Hāna")):
            self.assertEqual(assemble.city_name(raw), said)

    def test_postal_code_inside_near_and_far(self):
        area = State("96815", "96815", "", [[(21, -158), (22, -158), (22, -157), (21, -157), (21, -158)]])
        recs = [{"id": i, "_point": p} for i, p in
                (("in", (21.5, -157.5)), ("near", (21.5, -156.995)), ("far", (21.5, -156.9)))]
        self.assertEqual({k: v["postal_code"] for k, v in zcta.lookup([area], recs).items()},
                         {"in": "96815", "near": "96815", "far": None})


class PhotoTests(unittest.TestCase):
    def test_usable(self):
        self.assertTrue(commons.usable(photo("A.jpg")))
        for bad in ({"license": "CC BY-NC 2.0"}, {"license": "GFDL"}, {"license": None},
                    {"author": None}, {"width": 800}, {"width": 2000, "height": 2000},
                    {"mime": "image/png"}, {"thumb": "https://example.org/a.jpg"}):
            self.assertFalse(commons.usable(photo("A.jpg", **bad)), bad)

    def test_author(self):
        self.assertEqual(commons.author('<a href="//x">Jane &amp; Co</a>'), "Jane & Co")
        self.assertEqual(commons.author("No machine-readable author provided. Bo assumed (based on)"), "Bo")
        self.assertIsNone(commons.author("Unknown author"))
        self.assertIsNone(commons.author(None))

    def test_rank_nearby(self):
        rank = lambda name, *ts: (commons.rank_nearby(name, [photo(t) for t in ts]) or (None, {"title": None}))  # noqa: E731
        self.assertEqual(rank("Topanga County Beach", "Topanga Canyon Road and Highway.jpg")[0], None)
        self.assertEqual(rank("Hāpuna Beach", "Sand here.jpg", "Hapuna beach view.jpg")[1]["title"],
                         "File:Hapuna beach view.jpg")
        self.assertEqual(rank("Red Rock Beach", "Stinson Beach boulders.jpg")[0], None)  # another beach
        self.assertEqual(rank("Pope Beach", "Lake view.jpg")[0], "nearby_view")
        self.assertEqual(rank("Pope Beach", "Pelican on the shore.jpg")[0], None)
        self.assertEqual(rank("Waialae Beach", "Cuscuta sandwichensis.jpg", "Beach Candids.jpg")[0], None)
        filed = photo("DSC 1.jpg", categories="Hapuna Beach State Park|Self-published work")
        self.assertEqual(commons.rank_nearby("Hāpuna Beach", [filed])[0], "nearby_name")

    def test_fresh_ranks_and_rejects(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp)
            rec = {"id": "b", "name": "Test Beach", "wikidata": "Q5", "tags": {}}
            other = {"id": "c", "name": None, "wikidata": None, "tags": {}}
            self.assertIsNone(commons.fresh(raw, [rec]))
            (raw / "commons").mkdir()
            (raw / "commons" / "items.json").write_text(json.dumps(
                {"found": {"Q5": {"image": "Pic.jpg", "category": None}}}))
            (raw / "commons" / "files.json").write_text(json.dumps(
                {"found": {"File:Pic.jpg": photo("Pic.jpg")}}))
            got = commons.fresh(raw, [rec, other], {})
            self.assertEqual((got["b"]["photo_source"], got["b"]["photo_author"]),
                             ("wikidata", "A. Person"))
            self.assertIsNone(got["c"]["photo_url"])
            got = commons.fresh(raw, [rec], {"b": {"File:Pic.jpg"}})
            self.assertIsNone(got["b"]["photo_url"])
            (raw / "commons" / "items.json").write_text(json.dumps({"found": {}, "search": ["b"]}))
            self.assertNotIn("b", commons.fresh(raw, [rec], {}))  # meant to be searched, not reached
            (raw / "commons_near").mkdir()
            page = "https://commons.wikimedia.org/wiki/File:"
            (raw / "commons_near" / "b.json").write_text(json.dumps({"response": {"files": [
                photo("Test Beach.jpg", page=page + "Ranked.jpg"),
                photo("Stand, 8th Street.jpg", page=page + "Picked.jpg")]}}))
            pick = lambda use: commons.fresh(raw, [rec], {}, use)["b"]["photo_page_url"]  # noqa: E731
            self.assertEqual(pick({}), page + "Ranked.jpg")
            self.assertEqual(pick({"b": "File:Stand, 8th Street.jpg"}), page + "Picked.jpg")
            (raw / "commons" / "files.json").write_text(json.dumps({"found": {
                "File:Far end.jpg": photo("Far end.jpg", page=page + "Far.jpg")}}))
            self.assertEqual(pick({"b": "File:Far end.jpg"}), page + "Far.jpg")  # asked for by title


@full
class PackTests(unittest.TestCase):
    def test_tables_world_pack_and_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, root, out = Path(tmp, "raw"), Path(tmp, "pack"), Path(tmp, "dist")
            write_raw(raw, beach_tiles())
            items = [node(1, {"amenity": "cafe", "name": "Cafe", "webcam": "https://example.org/c"}),
                     node(2, {"sport": "beachvolleyball"})]
            write_raw(raw, [tile("HI_A", items)], kind="osm_nearby", statuses=("osm_nearby",))
            write_raw(raw, [], kind="commons", statuses=("commons",))
            (raw / "commons" / "items.json").write_text(json.dumps(
                {"found": {"Q5": {"image": "Pic.jpg", "category": None}}, "search": []}))
            (raw / "commons" / "files.json").write_text(json.dumps(
                {"found": {"File:Pic.jpg": photo("Pic.jpg")}}))
            man, _ = build_pack(raw, root / "us" / "hi", "2026-12-29", state="HI",
                                dates={"geometry": "2026-12-07"}, added_cameras=[{
                                    "name": "Cam", "state": "HI", "beaches": ["beach_osm_w1"],
                                    "url": "https://x.gov/page", "still_url": "https://x.gov/a.jpg",
                                    "latitude": LAT0, "longitude": LNG0, "rights": "public_domain",
                                    "rights_source": "https://x.gov/t", "credit": "X", "view": "beach"}])
            self.assertEqual((man["schema_version"], SCHEMA_VERSION), (2, 2))
            built = json.loads((root / "us" / "hi" / "beaches.json").read_text())
            self.assertEqual({r["photo_source"] for r in built}, {"wikidata", None})
            self.assertEqual(man["blocks"]["geometry"]["last_run"], "2026-12-07")
            self.assertEqual(man["blocks"]["nearby"]["last_run"], "2026-12-29")
            export.update_index(root, man)
            first = world.build(root)
            self.assertEqual(world.build(root), first)
            export.update_index(root, man)  # a later state build keeps the world entry
            self.assertIn("world", json.loads((root / "index.json").read_text()))
            with self.assertRaisesRegex(ValueError, "1 photos are not in"):
                dist.build(root / "us" / "hi", out, Path(tmp, "photos"))
            url = next(r["photo_url"] for r in built if r["photo_url"])
            for u in (url, photos.small(url)):
                path = photos.file_for(u, Path(tmp, "photos"))
                path.parent.mkdir(exist_ok=True)
                path.write_bytes(b"\xff\xd8\xff" + u.encode() + b"\xff\xd9")
                self.assertTrue(photos.is_jpeg(path))
            dist.build(root / "us" / "hi", out, Path(tmp, "photos"))
            for pak, u in (("us-hi", url),):
                with tarfile.open(out / f"{pak}.pak", "r:xz") as tar:
                    entry = json.load(tar.extractfile(f"{pak}.index"))["files"][1]
                    self.assertEqual(tar.getnames()[2:], [entry["name"]])
                    self.assertIn(u.encode(), tar.extractfile(entry["name"]).read())
                self.assertEqual((entry["kind"], entry["source_url"]), ("photo", url))
                self.assertTrue(entry["author"] and entry["license"] and entry["page_url"])
                db = self.open(tmp, out / f"{pak}.pak")
                self.assertEqual(db.execute("SELECT DISTINCT photo_file FROM beaches WHERE photo_url "
                                            "IS NOT NULL").fetchall(), [(entry["name"],)])
                db.close()
            entry = dist.build_world(root, out, Path(tmp, "photos"))
            index = json.loads((out / "index.json").read_text())
            self.assertEqual(index["world"]["sha256"], entry["sha256"])
            self.assertEqual([s["state"] for s in index["states"]], ["hi"])
            db = self.open(tmp, out / "us-hi.pak")
            self.assertEqual(db.execute("SELECT kind, name, named FROM places WHERE beach_id='beach_osm_w1'")
                             .fetchall(), [("food", "Cafe", 1)])
            self.assertEqual(db.execute("SELECT kind, name FROM features").fetchall(),
                             [("volleyball", "Beach volleyball court")])
            self.assertEqual(db.execute("SELECT url, rights, still_url, credit, osm_id FROM cameras").fetchall(),
                             [("https://x.gov/page", "public_domain", "https://x.gov/a.jpg", "X", None),
                              ("https://example.org/c", "unknown", None, None, 1)])
            self.assertEqual(db.execute("SELECT has_camera, has_surf_spot FROM beaches WHERE id="
                                        "'beach_osm_w1'").fetchone(), (1, 0))
            db.close()
            db = self.open(tmp, out / "world.pak")
            rows = db.execute("SELECT id, display_name, pack, has_camera FROM beaches").fetchall()
            self.assertEqual(rows[-1], ("beach_osm_w1", "Test Beach", "us/hi", 1))
            self.assertEqual(db.execute("SELECT schema_version FROM manifest").fetchone(), (2,))
            db.close()

    def open(self, tmp, path):
        plain = Path(tmp, path.name + ".db")
        with tarfile.open(path, "r:xz") as tar:
            plain.write_bytes(tar.extractfile(f"{path.stem}.db").read())
        return sqlite3.connect(plain)

    def test_world_tops_up_a_state_with_few_primary_beaches(self):
        rec = lambda i, tier, name, score: {"id": f"b{i:02}", "tier": tier, "name": name, "score": score}  # noqa: E731
        few = [rec(0, "primary", "P", 9)] + [rec(i, "minor", "M" if i % 2 else None, i)
                                             for i in range(1, 30)]
        got = world.choose(few)
        self.assertEqual(len(got), world.MIN_PER_STATE)
        self.assertEqual([r["score"] for r in got[:3]], [9, 29, 27])
        many = [rec(i, "primary", "P", 9) for i in range(12)] + few[1:]
        self.assertEqual(len(world.choose(many)), 12)


class SnapshotOptionTests(unittest.TestCase):
    def test_a_named_snapshot_is_never_downloaded(self):
        from beachx_pack import geofabrik as g
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(g, "_request") as asked:
            with self.assertRaises(g.GeofabrikError):
                g.fetch_snapshot("HI", Path(tmp), day="261206")
            asked.assert_not_called()


if __name__ == "__main__":
    unittest.main()
