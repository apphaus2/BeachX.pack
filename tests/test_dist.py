import hashlib
import io
import json
import lzma
import sqlite3
import tarfile
import tempfile
import unittest
from pathlib import Path

from beachx_pack import cells, dist
from beachx_pack.pipeline import build_pack
from tests.test_pack import beach_tiles, write_raw
from tests import full



class ContactTests(unittest.TestCase):
    def test_contact(self):
        self.assertEqual(dist.contact({"phone": "+1 808 1; +1 808 2", "contact:email": "a@b.co",
                                       "website": "b.co/menu"}),
                         {"phone": "+1 808 1", "email": "a@b.co", "website": "https://b.co/menu"})
        self.assertEqual(dist.contact({"email": "ask inside", "website": "none"}),
                         {"phone": None, "email": None, "website": None})


@full
class PakTests(unittest.TestCase):
    def test_dist_writes_tables_index_and_blob(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw, pack, out = Path(tmp, "raw"), Path(tmp, "pack", "us", "hi"), Path(tmp, "dist")
            write_raw(raw, beach_tiles())
            man, _ = build_pack(raw, pack, "2026-10-20", state="HI")
            entry = dist.build(pack, out)
            self.assertEqual(entry["path"], "us-hi.pak")
            index = json.loads((out / "index.json").read_text())
            self.assertEqual(index["states"][0]["sha256"], entry["sha256"])
            self.assertEqual(index["states"][0]["pack_hash"], man["pack_hash"])
            first = (out / "us-hi.pak").read_bytes()
            self.assertEqual(dist.build(pack, out)["sha256"], entry["sha256"])  # same bytes
            db_path = Path(tmp, "hi.db")
            unpack = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            plain = unpack.decompress(first)
            self.assertEqual((unpack.eof, unpack.unused_data, unpack.check),
                             (True, b"", lzma.CHECK_CRC64))  # one stream, as the phone's decoder needs
            with tarfile.open(fileobj=io.BytesIO(plain)) as tar:
                self.assertEqual(tar.getnames(), ["us-hi.index", "us-hi.db"])  # the index is first
                inside = json.loads(tar.extractfile("us-hi.index").read())
                body = tar.extractfile("us-hi.db").read()
                self.assertEqual(sum(m.size for m in tar), entry["unpacked_size"])
            self.assertEqual((inside["format"], inside["pack"], inside["pack_hash"]),
                             (1, "us-hi", man["pack_hash"]))
            self.assertEqual(inside["files"], [{"name": "us-hi.db", "kind": "db", "size": len(body),
                                                "sha256": hashlib.sha256(body).hexdigest()}])
            db_path.write_bytes(body)
            db = sqlite3.connect(db_path)
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            self.assertEqual(tables, {"manifest", "beaches", "boundaries", "grids", "nearby", "places",
                                      "features", "cameras", "snorkel_reefs"})
            idx = db.execute("SELECT sql FROM sqlite_master WHERE name='beaches_latitude_longitude'")
            self.assertIn("latitude, longitude", idx.fetchone()[0])
            self.assertEqual(db.execute("SELECT state, cell_record_version FROM manifest").fetchone(),
                             ("hi", 1))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM beaches").fetchone()[0],
                             man["counts"]["beaches"])
            rid, count, blob = db.execute(
                "SELECT beach_id, cell_count, rows FROM grids").fetchone()
            runs, recs = cells.decode(blob)
            self.assertEqual(len(recs), count)
            self.assertEqual(rid, "beach_osm_w1")
            near = db.execute("SELECT id FROM beaches WHERE latitude BETWEEN 21 AND 22 "
                              "AND longitude BETWEEN -158 AND -157 ORDER BY id").fetchall()
            self.assertEqual([r[0] for r in near], ["beach_osm_n5", "beach_osm_w1"])
            db.close()  # Windows cannot delete an open file


if __name__ == "__main__":
    unittest.main()
