import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from beachx_pack import publish
from beachx_pack.pipeline import build_pack
from tests.test_pack import beach_tiles, write_raw
from tests import full


def sh(cwd: Path, *args: str) -> str:
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def make_repo(tmp: str) -> Path:
    """A git repo holding one committed Hawaii pack and pack/index.json."""
    repo = Path(tmp, "repo")
    pack = repo / "pack" / "us" / "hi"
    write_raw(Path(tmp, "raw"), beach_tiles())
    man, _ = build_pack(Path(tmp, "raw"), pack, "2026-10-20", state="HI")
    (repo / "pack" / "index.json").write_text(json.dumps({"states": [
        {"country": "us", "state": "hi", "path": "us/hi/", "pack_hash": man["pack_hash"]}]}))
    (repo / ".gitignore").write_text("dist/\n")
    sh(repo, "git", "init", "-q", "-b", "master")
    sh(repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "add", ".")
    sh(repo, "git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "pack")
    return repo


class PublishTests(unittest.TestCase):
    def test_https_url(self):
        self.assertEqual(publish.https_url("git@github.com:apphaus2/BeachX.pack.git"),
                         "https://github.com/apphaus2/BeachX.pack.git")
        self.assertEqual(publish.https_url("https://github.com/apphaus2/BeachX.pack"),
                         "https://github.com/apphaus2/BeachX.pack.git")
        self.assertEqual(publish.repo_slug("https://github.com/apphaus2/BeachX.pack.git"),
                         "apphaus2/BeachX.pack")
        with self.assertRaises(ValueError):
            publish.https_url("/some/path")

    @full
    def test_stage_holds_the_release_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            (repo / "dist" / "stale").mkdir(parents=True)
            index = publish.stage(repo / "pack", repo / "dist", "o/r", "packs-2026-12-30")
            self.assertEqual([e["state"] for e in index["states"]], ["hi"])
            self.assertEqual(json.loads((repo / "dist" / "index.json").read_text()), index)
            self.assertEqual((index["release"], index["base_url"]), (
                "packs-2026-12-30", "https://github.com/o/r/releases/download/packs-2026-12-30/"))
            files = publish.release_files(repo / "dist", index)
            self.assertEqual(sorted(f.name for f in files), ["index.json", "us-hi.sqlite.xz"])
            self.assertEqual(sorted((repo / "dist").iterdir()), sorted(files))  # emptied first

    @full
    def test_free_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, bare = make_repo(tmp), Path(tmp, "remote.git")
            sh(Path(tmp), "git", "clone", "-q", "--bare", str(repo), str(bare))
            self.assertEqual(publish.free_tag(repo, str(bare), "packs-2026-12-05"),
                             "packs-2026-12-05")
            sh(bare, "git", "tag", "packs-2026-12-05", "master")
            self.assertEqual(publish.free_tag(repo, str(bare), "packs-2026-12-05"),
                             "packs-2026-12-05.2")

    @full
    def test_publish_needs_the_commit_on_github_and_dry_run_releases_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            sh(repo, "git", "remote", "add", "origin", "https://github.com/o/r.git")
            with mock.patch.object(publish, "on_github", return_value=False), \
                    self.assertRaisesRegex(ValueError, "push .* first"):
                publish.publish(repo, log=lambda *_: None)
            with mock.patch.object(publish, "on_github", return_value=True), \
                    mock.patch.object(publish, "free_tag", return_value="t"), \
                    mock.patch.object(publish, "release", return_value="page") as made:
                publish.publish(repo, dry_run=True, log=lambda *_: None)
                made.assert_not_called()
                publish.publish(repo, log=lambda *_: None)
            slug, tag, commit, files, body = made.call_args.args
            self.assertEqual((slug, tag, commit), ("o/r", "t", sh(repo, "git", "rev-parse", "HEAD")))
            self.assertEqual([f.name for f in files], ["index.json", "us-hi.sqlite.xz"])
            self.assertIn("| us/hi |", body)

    @full
    def test_refuses_uncommitted_pack(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            (repo / "pack" / "us" / "hi" / "manifest.json").write_text("{}")
            with self.assertRaises(ValueError) as err:
                publish.publish(repo, dry_run=True, log=lambda *_: None)
            self.assertIn("pack/us/hi/manifest.json", str(err.exception))

    def test_notes_table(self):
        index = {"attribution": "© OpenStreetMap contributors (ODbL-1.0)", "states": [
            {"country": "us", "state": "hi", "beaches": 463, "cells": 524288, "pack_hash": "ab" * 32,
             "run_date": "2026-10-21", "files": [{"size": 2000000}, {"size": 200000}]}]}
        text = publish.notes(index, "abc123")
        self.assertIn("| us/hi | 463 | 524,288 | 2.20 MB | 2026-10-21 | `abababababababab` |", text)


if __name__ == "__main__":
    unittest.main()
