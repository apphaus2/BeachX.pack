import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from beachx_pack import svgmap
from beachx_pack.pipeline import build_pack
from beachx_pack.tiles import tiles_for_state
from tests.test_pack import beach_tiles, write_raw
from tests import full

NS = {"s": "http://www.w3.org/2000/svg"}


@full
class SvgMapTests(unittest.TestCase):
    def draw(self, tmp: Path) -> tuple[str, dict]:
        raw_state, pack = tmp / "raw" / "hi", tmp / "pack" / "us" / "hi"
        month = raw_state / "2026-10"
        write_raw(month, beach_tiles())
        man, _ = build_pack(month, pack, "2026-10-20", state="HI")
        pulled = tiles_for_state("HI")[0].id  # one real tile on disk, the rest missing
        (month / "osm" / f"{pulled}.json").write_text("{}")
        (month / "osm" / f"._{pulled}.json").write_text("")  # a macOS sidecar: ignored
        svg = svgmap.draw("HI", pack, raw_state, tmp / "no_tiger.zip")
        return svg, man

    def test_map_layers_summary_and_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            svg, man = self.draw(Path(tmp))
            again = svgmap.draw("HI", Path(tmp, "pack", "us", "hi"), Path(tmp, "raw", "hi"),
                                Path(tmp, "no_tiger.zip"))
            self.assertEqual(svg, again)
            root = ET.fromstring(svg)
            dots = root.findall(".//s:g[@id='beaches']//s:circle", NS)
            beaches = json.loads(Path(tmp, "pack", "us", "hi", "beaches.json").read_text())
            self.assertEqual(len(dots), len(beaches))
            self.assertEqual(len(dots), man["counts"]["beaches"])
            missing = root.find(".//s:g[@id='tiles-missing']", NS)
            self.assertEqual(missing.get("stroke-dasharray"), "5 3")
            titles = [r.find("s:title", NS).text for r in missing.findall("s:rect", NS)]
            self.assertEqual(len(titles), len(tiles_for_state("HI")) - 1)
            self.assertTrue(all("not yet pulled" in t for t in titles))
            pulled = root.findall(".//s:g[@id='tiles-pulled']/s:rect", NS)
            self.assertEqual(len(pulled), 1)
            text = "\n".join(t.text or "" for t in root.findall(".//s:g[@id='summary']/s:text", NS))
            tiers = man["counts"]["by_tier"]
            self.assertIn(f"Beaches {man['counts']['beaches']}: primary {tiers['primary']}, "
                          f"secondary {tiers['secondary']}, minor {tiers['minor']}", text)
            self.assertIn(f"Tiles pulled 1 of {len(tiles_for_state('HI'))}", text)
            self.assertIn("Run date 2026-10-20", text)
            self.assertIn(man["pack_hash"][:12], text)
            self.assertIn("state box", text)  # no TIGER zip: the box, said so
            legend = " ".join(t.text for t in root.findall(".//s:g[@id='legend']/s:text", NS))
            self.assertIn("tile not yet pulled", legend)

    def test_state_without_pack_draws_tiles_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_state = Path(tmp, "raw", "oh")
            tile = tiles_for_state("OH")[0]
            (raw_state / "2026-12" / "osm").mkdir(parents=True)  # a pull still running
            (raw_state / "2026-12" / "osm" / f"{tile.id}.json").write_text("{}")
            svg = svgmap.draw("OH", Path(tmp, "pack", "us", "oh"), raw_state, None)
            root = ET.fromstring(svg)
            self.assertEqual(root.findall(".//s:g[@id='beaches']//s:circle", NS), [])
            text = " ".join(t.text for t in root.findall(".//s:g[@id='summary']/s:text", NS))
            self.assertIn("No pack yet", text)
            self.assertIn("pull in progress", text)
            self.assertEqual(svgmap.states_to_draw(Path(tmp, "pack"), Path(tmp, "raw")), ["OH"])


if __name__ == "__main__":
    unittest.main()
