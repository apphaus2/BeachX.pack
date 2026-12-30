"""Photo files that go inside the packs.

A pack's JSON says which photo a beach has (its address, page, author, and
licence); this keeps the JPEG itself in raw/downloads/photos/, one file per
address, so a pack can hold it and the app need not know where it came from.
`python3 -m beachx_pack photos` downloads what is missing, one file a second.
State packs hold the photo at the width in `photo_url`; the world pack, which is
always on the phone, holds a small one.
"""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path

from .sources.common import download, downloads_dir

WORLD_WIDTH = 330
SLEEP = 1.0
COMMONS = re.compile(r"^(https://(?:upload|thumb)\.wikimedia\.org/wikipedia/commons/)(?:thumb/)?"
                     r"(\w/\w\w/)([^/]+)(?:/\d+px-[^/]+)?$")


def small(url: str, width: int = WORLD_WIDTH) -> str:
    """The same Commons photo, `width` px wide."""
    m = COMMONS.match(url)
    if not m:
        raise ValueError(f"no small size known for {url}")
    return f"{m[1]}thumb/{m[2]}{m[3]}/{width}px-{m[3]}"


def file_for(url: str, root: Path | None = None) -> Path:
    root = root or downloads_dir() / "photos"
    return root / f"{hashlib.sha256(url.encode()).hexdigest()[:24]}.jpg"


def is_jpeg(path: Path) -> bool:
    with open(path, "rb") as f:
        if f.read(3) != b"\xff\xd8\xff":
            return False
        f.seek(-2, 2)
        return f.read(2) == b"\xff\xd9"


def pull(urls: list[str], root: Path | None = None, log=print) -> dict:
    """Download the missing ones. A file that is not a whole JPEG is dropped and reported."""
    urls = sorted(set(urls))
    todo = [u for u in urls if not file_for(u, root).exists()]
    bad = []
    for i, url in enumerate(todo):
        if i:
            time.sleep(SLEEP)
        path = file_for(url, root)
        try:
            download(url, path, log=lambda *_: None)
            if not is_jpeg(path):
                path.unlink()
                raise RuntimeError("not a whole JPEG")
        except Exception as err:  # noqa: BLE001 - one bad photo must not stop the rest
            bad.append(url)
            log(f"  photo failed: {url}: {err}")
        if (i + 1) % 50 == 0:
            log(f"  photos {i + 1}/{len(todo)}")
    have = [file_for(u, root) for u in urls if u not in bad]
    return {"wanted": len(urls), "downloaded": len(todo) - len(bad), "failed": len(bad),
            "bytes": sum(p.stat().st_size for p in have)}


def for_pack(records: list[dict], *, world: bool = False, root: Path | None = None) \
        -> tuple[dict[str, str], list[tuple[dict, Path]]]:
    """({beach id: name inside the pack}, [(entry for .index, file)]). Two beaches with one
    photo share the file. Raises when a file has not been downloaded."""
    names, entries, missing = {}, {}, 0
    for r in records:
        url = r.get("photo_url")
        if not url:
            continue
        path = file_for(small(url) if world else url, root)
        if not path.exists():
            missing += 1
            continue
        name = names[r["id"]] = f"photos/{path.name}"
        entries[name] = ({"name": name, "kind": "photo", "author": r["photo_author"],
                          "license": r["photo_license"], "license_url": r["photo_license_url"],
                          "page_url": r["photo_page_url"], "source_url": url}, path)
    if missing:
        raise ValueError(f"{missing} photos are not in raw/downloads/photos/; run `photos` first")
    return names, [entries[n] for n in sorted(entries)]
