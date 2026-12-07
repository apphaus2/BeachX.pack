import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from unittest import mock

from beachx_pack.assemble import _terrain
from beachx_pack.sources import terrain


class TerrainBlockTests(unittest.TestCase):
    def test_beach_that_lost_its_grid_is_not_measured_again(self):
        # Heights pulled for an earlier grid; the beach has no grid now (its
        # water moved out of reach). Nothing to re-measure, and no heights.
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "2026-12"
            (raw / "terrain").mkdir(parents=True)
            (raw / "terrain" / "beach_x.json").write_text(json.dumps(
                {"beach_id": "beach_x", "grid_key": "old", "fields": {}, "heights_cm": [1]}))
            rec = {"id": "beach_x", "_shape": {"grid": None}, "_blocks": {}}
            stats = Counter()
            with mock.patch.object(terrain, "resample", return_value={}) as resample:
                _terrain(raw, "2026-12-07", [rec], {"terrain": {"ok": 1}}, {}, stats)
        resample.assert_called_once_with(raw, [])
        self.assertIsNone(rec["_blocks"]["terrain"])
        self.assertIsNone(rec["_heights_cm"])


if __name__ == "__main__":
    unittest.main()
