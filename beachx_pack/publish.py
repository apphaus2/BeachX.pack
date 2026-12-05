"""publish: every committed state pack -> the gh-pages branch and a GitHub release.

Run by hand, never from a workflow (DECISIONS.md, 6 November 2026). Steps:

1. Refuse when pack/ or overrides/ has uncommitted changes: what is published
   is what was reviewed and committed.
2. Empty dist/ and build every state listed in pack/index.json into it, so
   dist/index.json lists exactly the published states. Add CNAME and .nojekyll.
3. Make one parentless commit of dist/ with a scratch index, so neither the
   working tree nor the current branch is touched.
4. Force-push it to gh-pages over HTTPS with the gh credential helper: the
   branch never carries history, and Pages serves it as it stands.
5. `gh release create` on that commit with the same files as the archive.

`--dry-run` stops after step 3 and prints what would be pushed.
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

DOMAIN = "packs.beachx.apphaus.us"
BRANCH = "gh-pages"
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


def stage(pack_root: Path, dist_root: Path, domain: str = DOMAIN) -> dict:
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
    (dist_root / "CNAME").write_text(domain + "\n", encoding="utf-8", newline="\n")
    (dist_root / ".nojekyll").write_text("", encoding="utf-8", newline="\n")
    return json.loads((dist_root / "index.json").read_text(encoding="utf-8"))


def orphan_commit(repo: Path, tree_dir: Path, message: str) -> str:
    """One commit with no parent holding exactly tree_dir. The repo's index is not touched."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp, "index"))}
        git(repo, f"--work-tree={tree_dir}", "add", "--all", "--force", ".", env=env)
        tree = git(repo, "write-tree", env=env)
    return git(repo, "commit-tree", tree, "-m", message)


def tree_files(repo: Path, commit: str) -> list[str]:
    return git(repo, "ls-tree", "-r", "--name-only", commit).splitlines()


def push(repo: Path, url: str, commit: str, branch: str = BRANCH) -> None:
    """Force-push the commit as the whole branch, authenticated by gh."""
    git(repo, "-c", "credential.helper=", "-c", f"credential.helper={GH_HELPER}",
        "push", "--force", url, f"{commit}:refs/heads/{branch}")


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
    lines = [f"Packs built from {source}. Served at https://{DOMAIN}/index.json.", "",
             "| State | Beaches | Cells | Gzipped | Run date | sha256 |",
             "|---|---:|---:|---:|---|---|"]
    for e in index["states"]:
        lines.append(f"| {e['country']}/{e['state']} | {e['beaches']:,} | {e['cells']:,} | "
                     f"{e['size'] / 1e6:.2f} MB | {e['run_date']} | `{e['sha256'][:16]}` |")
    lines += ["", index.get("attribution", "")]
    return "\n".join(lines) + "\n"


def release(repo: Path, slug: str, tag: str, commit: str, dist_root: Path, index: dict,
            body: str) -> None:
    """A release on the gh-pages commit; assets named <country>-<state>.sqlite.gz plus index.json."""
    with tempfile.TemporaryDirectory() as tmp:
        files = [shutil.copy(dist_root / "index.json", Path(tmp, "index.json"))]
        for e in index["states"]:
            files.append(shutil.copy(dist_root / e["path"],
                                     Path(tmp, f"{e['country']}-{e['state']}.sqlite.gz")))
        notes_file = Path(tmp, "notes.md")
        notes_file.write_text(body, encoding="utf-8", newline="\n")
        done = subprocess.run(["gh", "release", "create", tag, "--repo", slug,
                               "--target", commit, "--title", tag,
                               "--notes-file", str(notes_file), *map(str, files)],
                              cwd=repo, capture_output=True, text=True, encoding="utf-8")
        if done.returncode:
            raise RuntimeError(f"gh release create: {done.stderr.strip()}")


def publish(repo: Path, *, remote: str = "origin", tag: str | None = None, dry_run: bool = False,
            release_too: bool = True, log=print) -> dict:
    changed = dirty(repo, "pack", "overrides")
    if changed:
        raise ValueError("commit pack/ and overrides/ first; uncommitted: " + ", ".join(changed[:5])
                         + (" ..." if len(changed) > 5 else ""))
    source = git(repo, "rev-parse", "HEAD")
    url = https_url(git(repo, "remote", "get-url", remote))
    dist_root = repo / "dist"
    index = stage(repo / "pack", dist_root)
    total = sum(e["size"] for e in index["states"])
    log(f"dist: {len(index['states'])} states, {total / 1e6:.2f} MB gzipped")
    built = datetime.now(timezone.utc).date().isoformat()
    commit = orphan_commit(repo, dist_root, f"Packs of {built} from {source[:12]}.")
    files = tree_files(repo, commit)
    log(f"commit {commit[:12]} (no parent): {', '.join(files)}")
    result = {"commit": commit, "source": source, "url": url, "files": files, "index": index}
    if dry_run:
        log(f"dry run: would force-push {commit[:12]} to {url} {BRANCH}"
            + ("" if not release_too else " and create a release"))
        return result
    push(repo, url, commit)
    log(f"pushed {commit[:12]} to {BRANCH}; https://{DOMAIN}/index.json serves it once Pages builds")
    if release_too:
        tag = tag or free_tag(repo, url, f"packs-{built}")
        release(repo, repo_slug(url), tag, commit, dist_root, index, notes(index, source))
        log(f"release {tag} created with {len(index['states']) + 1} files")
        result["tag"] = tag
    return result
