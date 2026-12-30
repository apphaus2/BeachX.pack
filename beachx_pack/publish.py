"""publish: every committed state pack -> one GitHub release.

Run by hand, never from a workflow (DECISIONS.md, 6 November 2026). Steps:

1. Refuse when pack/ or overrides/ has uncommitted changes, or when the commit
   is not on GitHub yet: what is published is what was reviewed and committed,
   and the release's tag points at it.
2. Empty dist/ and build every state listed in pack/index.json into it, so
   dist/index.json lists exactly the published states, with the release's tag
   and the address its files are at.
3. `gh release create` with those files. It is marked latest, so
   <repo>/releases/latest/download/index.json is the one address the phone
   needs to know.

`--dry-run` stops after step 2 and prints what would be released.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import dist

GH_HELPER = "!gh auth git-credential"


def git(repo: Path, *args: str, env: dict | None = None, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          encoding="utf-8", env={**os.environ, **(env or {})})
    if check and done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.rstrip()  # porcelain status lines start with a space


def dirty(repo: Path, *paths: str) -> list[str]:
    """Uncommitted or untracked files under these paths."""
    out = git(repo, "status", "--porcelain", "--untracked-files=all", "--", *paths)
    return [line[3:] for line in out.splitlines() if line.strip()]


def https_url(url: str) -> str:
    """git@github.com:o/r.git or ssh://git@github.com/o/r -> https://github.com/o/r.git"""
    m = re.match(r"^(?:ssh://)?git@([^:/]+)[:/](.+?)(?:\.git)?/?$", url)
    if m:
        return f"https://{m[1]}/{m[2]}.git"
    if url.startswith("https://"):
        return url if url.endswith(".git") else url.rstrip("/") + ".git"
    raise ValueError(f"cannot publish to {url}: not a GitHub https or ssh remote")


def repo_slug(url: str) -> str:
    """owner/name of an https remote."""
    m = re.match(r"^https://github\.com/([^/]+/[^/]+?)(?:\.git)?$", url)
    if not m:
        raise ValueError(f"not a github.com remote: {url}")
    return m[1]


def stage(pack_root: Path, dist_root: Path, slug: str, tag: str) -> dict:
    """dist/ rebuilt from scratch for every state in pack/index.json. Returns dist/index.json."""
    listed = json.loads((pack_root / "index.json").read_text(encoding="utf-8")).get("states", [])
    if not listed:
        raise ValueError("pack/index.json lists no states")
    if dist_root.exists():
        shutil.rmtree(dist_root)
    dist_root.mkdir(parents=True)
    for s in listed:
        pack_dir = pack_root / s["path"]
        if not (pack_dir / "manifest.json").exists():
            raise ValueError(f"pack/index.json lists {s['path']} but it has no manifest.json")
        dist.build(pack_dir, dist_root)
    dist.build_world(pack_root, dist_root)
    index = json.loads((dist_root / "index.json").read_text(encoding="utf-8"))
    index = {"name": index.pop("name"), "release": tag,
             "base_url": f"https://github.com/{slug}/releases/download/{tag}/", **index}
    dist.replace_json(dist_root / "index.json", index)
    return index


def on_github(slug: str, commit: str) -> bool:
    done = subprocess.run(["gh", "api", f"repos/{slug}/commits/{commit}", "--silent"],
                          capture_output=True, text=True, encoding="utf-8")
    if done.returncode and "HTTP 404" not in done.stderr and "HTTP 422" not in done.stderr:
        raise RuntimeError(f"gh api: {done.stderr.strip()}")
    return done.returncode == 0


def free_tag(repo: Path, url: str, base: str) -> str:
    """base, or base.2, base.3 ... when a tag of that name is already on the remote."""
    out = git(repo, "-c", "credential.helper=", "-c", f"credential.helper={GH_HELPER}",
              "ls-remote", "--tags", url, f"{base}*")
    taken = {line.split("refs/tags/", 1)[1].removesuffix("^{}") for line in out.splitlines()
             if "refs/tags/" in line}
    if base not in taken:
        return base
    n = 2
    while f"{base}.{n}" in taken:
        n += 1
    return f"{base}.{n}"


def notes(index: dict, source: str) -> str:
    def size(e: dict) -> str:
        return f"{sum(f['size'] for f in e['files']) / 1e6:.2f} MB"

    lines = [f"Packs built from {source}. Every file here is one xz stream of a SQLite file; index.json lists them.", "",
             "| State | Beaches | Cells | Size | Run date | Pack hash |",
             "|---|---:|---:|---:|---|---|"]
    for e in index["states"]:
        lines.append(f"| {e['country']}/{e['state']} | {e['beaches']:,} | {e['cells']:,} | "
                     f"{size(e)} | {e['run_date']} | `{e['pack_hash'][:16]}` |")
    if index.get("world"):
        e = index["world"]
        lines.append(f"| world | {e['beaches']:,} | | {size(e)} | {e['run_date']} "
                     f"| `{e['pack_hash'][:16]}` |")
    lines += ["", index.get("attribution", "")]
    return "\n".join(lines) + "\n"


def release_files(dist_root: Path, index: dict) -> list[Path]:
    """index.json and every file it lists."""
    entries = index["states"] + ([index["world"]] if index.get("world") else [])
    return [dist_root / "index.json", *(dist_root / f["path"] for e in entries for f in e["files"])]


def release(slug: str, tag: str, commit: str, files: list[Path], body: str) -> str:
    """The release on the source commit, marked latest. Returns its page. gh keeps it a draft
    until every file is up, so the phone never sees half of one."""
    with tempfile.TemporaryDirectory() as tmp:
        notes_file = Path(tmp, "notes.md")
        notes_file.write_text(body, encoding="utf-8", newline="\n")
        done = subprocess.run(["gh", "release", "create", tag, "--repo", slug, "--latest",
                               "--target", commit, "--title", tag,
                               "--notes-file", str(notes_file), *map(str, files)],
                              capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        raise RuntimeError(f"gh release create: {done.stderr.strip()}")
    return done.stdout.strip()


def publish(repo: Path, *, remote: str = "origin", tag: str | None = None, dry_run: bool = False,
            log=print) -> dict:
    changed = dirty(repo, "pack", "overrides")
    if changed:
        raise ValueError("commit pack/ and overrides/ first; uncommitted: " + ", ".join(changed[:5])
                         + (" ..." if len(changed) > 5 else ""))
    source = git(repo, "rev-parse", "HEAD")
    url = https_url(git(repo, "remote", "get-url", remote))
    slug = repo_slug(url)
    if not on_github(slug, source):
        raise ValueError(f"push {source[:12]} to {slug} first; the release's tag points at it")
    built = datetime.now(timezone.utc).date().isoformat()
    tag = tag or free_tag(repo, url, f"packs-{built}")
    index = stage(repo / "pack", repo / "dist", slug, tag)
    files = release_files(repo / "dist", index)
    total = sum(f.stat().st_size for f in files)
    log(f"{tag}: {len(index['states'])} states, {len(files)} files, {total / 1e6:.2f} MB: "
        + ", ".join(f.name for f in files))
    result = {"tag": tag, "source": source, "files": [f.name for f in files], "index": index}
    if dry_run:
        log(f"dry run: would create release {tag} in {slug} on {source[:12]}")
        return result
    result["page"] = release(slug, tag, source, files, notes(index, source))
    log(f"released {result['page']}\n"
        f"the app reads https://github.com/{slug}/releases/latest/download/index.json")
    return result
