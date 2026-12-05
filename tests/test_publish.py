import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from beachx_pack import publish
from beachx_pack.pipeline import build_pack
from tests.test_pack import beach_tiles, write_raw
from tests import full

IDENTITY = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
            "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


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
    def test_orphan_commit_holds_dist_only_and_leaves_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_repo(tmp)
            head = sh(repo, "git", "rev-parse", "HEAD")
            (repo / "dist" / "stale").mkdir(parents=True)
            (repo / "dist" / "stale" / "old.sqlite.gz").write_bytes(b"x")
            index = publish.stage(repo / "pack", repo / "dist")
            self.assertEqual([e["state"] for e in index["states"]], ["hi"])
            self.assertFalse((repo / "dist" / "stale").exists())  # emptied first
            self.assertEqual((repo / "dist" / "CNAME").read_text(), publish.DOMAIN + "\n")
            with mock.patch.dict(os.environ, IDENTITY):
                commit = publish.orphan_commit(repo, repo / "dist", "m")
            self.assertEqual(sorted(publish.tree_files(repo, commit)),
                             [".nojekyll", "CNAME", "index.json", "us/hi.sqlite.gz"])
            self.assertEqual(sh(repo, "git", "log", "--format=%P", "-1", commit), "")
            self.assertEqual(sh(repo, "git", "rev-parse", "HEAD"), head)
            self.assertEqual(sh(repo, "git", "status", "--porcelain"), "")

            bare = Path(tmp, "remote.git")
            sh(Path(tmp), "git", "init", "-q", "--bare", str(bare))
            publish.push(repo, str(bare), commit)
            self.assertEqual(sh(bare, "git", "rev-parse", "refs/heads/gh-pages"), commit)
            self.assertEqual(publish.free_tag(repo, str(bare), "packs-2026-12-05"),
                             "packs-2026-12-05")
            sh(bare, "git", "tag", "packs-2026-12-05", commit)
            self.assertEqual(publish.free_tag(repo, str(bare), "packs-2026-12-05"),
                             "packs-2026-12-05.2")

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
            {"country": "us", "state": "hi", "beaches": 463, "cells": 524288, "size": 2200000,
             "run_date": "2026-10-21", "sha256": "ab" * 32}]}
        text = publish.notes(index, "abc123")
        self.assertIn("| us/hi | 463 | 524,288 | 2.20 MB | 2026-10-21 | `abababababababab` |", text)


if __name__ == "__main__":
    unittest.main()
