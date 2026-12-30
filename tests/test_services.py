"""The map services: their error answers, the PAD-US export around the beaches, odd 3DEP dates."""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from beachx_pack import http
from beachx_pack.sources import padus, terrain
from tests import full


def unit(oid):
    return {"type": "Feature", "properties": {"OBJECTID": oid, "Category": "Fee"},
            "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [0, 1], [1, 1], [0, 0]]]}}


@full
class ErrorBody(unittest.TestCase):
    def test_a_quota_answer_waits_a_minute_and_is_asked_again(self):
        bodies = [{"error": {"code": 429, "message": "too many"}}] * 2 + [{"features": []}]
        slept = []
        with mock.patch.object(http.urllib.request, "urlopen",
                               side_effect=[io.BytesIO(json.dumps(b).encode()) for b in bodies]), \
                mock.patch.object(http.time, "sleep", slept.append):
            _, got = http.request_json(["https://x.test"], log=lambda *_: None)
        self.assertEqual(got, {"features": []})
        self.assertEqual(slept, [61.0, 61.0])

    def test_an_error_body_is_never_an_answer(self):
        with mock.patch.object(http.urllib.request, "urlopen", side_effect=lambda *a, **k:
                               io.BytesIO(b'{"error": {"code": 400, "message": "no"}}')), \
                mock.patch.object(http.time, "sleep"), self.assertRaises(http.FetchError):
            http.request_json(["https://x.test"], attempts=2, log=lambda *_: None)


@full
class NearExport(unittest.TestCase):
    def test_a_cut_short_answer_is_asked_again_in_halves(self):
        asked = []

        def answer(urls, *, params, **kw):
            pts = json.loads(params["geometry"])["points"]
            asked.append(len(pts))
            return "u", {"features": [unit(int(p[1])) for p in pts],
                         "exceededTransferLimit": len(pts) > 2}
        points = [(float(i), -80.0) for i in range(4)]
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(padus, "downloads_dir", return_value=Path(tmp)), \
                mock.patch.object(padus, "request_json", side_effect=answer), \
                mock.patch.object(padus.time, "sleep"):
            path = padus._near_export("ZZ", points, lambda *_: None)
            held = json.loads(path.read_text())
            padus._near_export("ZZ", points, lambda *_: None)       # same beaches: kept
            self.assertEqual(asked, [4, 2, 2])
            padus._near_export("ZZ", points[:1], lambda *_: None)   # other beaches: asked again
        self.assertEqual([f["properties"]["OBJECTID"] for f in held["features"]], [0, 1, 2, 3])
        self.assertEqual(asked, [4, 2, 2, 1])


@full
class TerrainCatalog(unittest.TestCase):
    def test_a_flight_date_of_unknown_is_read_as_the_oldest(self):
        ring = [[[0, 0], [0, 2], [2, 2], [2, 0], [0, 0]]]
        items = [{"attrs": {"Name": n, "LowPS": 1, "EndDate": e}, "rings": ring}
                 for n, e in (("a", "Unknown"), ("b", 20180101), ("c", "20200304"))]
        self.assertEqual(terrain.source_at(items, 1, 1)["terrain_flight_end"], "2020-03-04")
        self.assertIsNone(terrain.source_at(items[:1], 1, 1)["terrain_flight_end"])


if __name__ == "__main__":
    unittest.main()
