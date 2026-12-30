"""One landscape photo per beach from Wikimedia Commons, with its own licence and credit.

Only free licences (public domain, CC0, CC BY, CC BY-SA), a named author, a
JPEG at least 960 px wide, wider than tall. Candidates, best first:

  wikidata     the picture on the beach's Wikidata item, or its OSM image tag
  category     a file in the beach's own Commons category
  nearby_name  taken within 500 m, and named or filed under the beach's name
  nearby_view  taken within 500 m with a beach word in its title, and not
               titled after some other beach

The first two are looked up for every beach that has the tag, the last two for
named primary and secondary beaches (one request each; Commons limits the rate).
overrides/photos.json turns a picture down for a beach: {id: {"reject": [titles]}}.
"""

from __future__ import annotations

import html
import json
import re
import time
import unicodedata
from pathlib import Path

from ..http import request_json
from .common import ROOT, load_points, now, per_point, targets, write_json

NAME = "commons"
BLOCK = "photo"
API = "https://commons.wikimedia.org/w/api.php"
WIKIDATA = "https://www.wikidata.org/w/api.php"
FIELDS = ("photo_url", "photo_page_url", "photo_author", "photo_license", "photo_license_url",
          "photo_source")
SOURCE = {"name": "Wikimedia Commons (photos)", "url": API,
          "license": "per photo: public domain, CC0, CC BY, or CC BY-SA (photo_license)",
          "attribution": "per photo: photo_author and photo_license, linked to photo_page_url"}
RADIUS_M = 500
WIDTH = 960
SLEEP = 3.0
ATTEMPTS = 6
INFO = {"prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": WIDTH,
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|Restrictions|Categories"}
FREE = re.compile(r"^(cc0|public domain|cc by(-sa)? \d)", re.I)
HOSTS = ("https://upload.wikimedia.org/", "https://thumb.wikimedia.org/")
BEACH_WORD = re.compile(r"beach|shore|surf|coast|\bsands?\b|\bsandy\b|\bcoves?\b|\bbay\b|\blake|plage|\bplayas?\b|balneario|strand", re.I)
NOT_A_VIEW = re.compile(
    r"\b(maps?|logo|signs?|plaque|portrait|diagram|chart|roads?|highway|street|avenue|hotel|resort|"
    r"marriott|hilton|building|house|airport|station|church|birds?|pelicans?|gulls?|seals?|"
    r"sea lions?|turtles?|fish|crabs?|shells?|flowers?|plants?|dogs?|parking|festival|concert|"
    r"crew|navy|marines?|soldiers?|bench|memorial|satellite|landsat|nasa|society|wedding|"
    r"restaurant|menu|food|cars?|truck|train|aircraft|helicopter|wreck|specimen|"
    r"candids?|girls?|boys?|wom[ae]n|m[ae]n|bride|model|selfie|performance|morning glory|exercise|army|usmc|uss|fire|police|protest|museum|statue|"
    r"whales?|dolphins?|sharks?|dead|deceased|stranded|elk|deer|rabbits?|jelly(?:fish)?|nettles?|"
    r"sandpipers?|plovers?|godwits?|herons?|egrets?|geese|goose|ducks?|vitulina|larus|"
    r"greetings|postcards?|ferry|ships?|boats?|yachts?|jeeps?|suv|mazda|lobby|inn|club|shops?|"
    r"showers?|restrooms?|volunteers?|surveys|family|mariage|meetup|table|foundation|landmark|"
    r"mosaic|estate|rail|surfliner|construction|night|close up|ripples|firewood|trail)\b", re.I)
NOT_FILED = re.compile(r"\b(maps of|people|portraits|aves|birds of|animals|fish of|plants of|"
                       r"flora of|fauna of|herbarium|signs in|military|buildings|hotels|"
                       r"inaturalist|insects|mollus|gastropod|cetac|whales|"
                       r"ships|boats|automobiles|vehicles|postcards)", re.I)
COMMON = {"beach", "state", "county", "city", "park", "public", "access", "regional", "municipal",
          "recreation", "area", "the", "and", "of", "at", "de", "la", "el", "del"}


def plain(text: str | None) -> str:
    """Lower case, no accents, okina, or punctuation."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", re.sub("[ʻ‘’'`]", "", text.lower())).split())


def name_words(name: str | None) -> set[str]:
    return set(plain(name).split()) - COMMON


def author(raw: str | None) -> str | None:
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw or ""))
    text = " ".join(text.split())
    m = re.search(r"No machine-readable author provided\. (.+?) assumed", text)
    text = (m[1] if m else text).strip(" ,;")
    if not text or re.search(r"unknown|not provided|anonymous", text, re.I):
        return None
    return text if len(text) <= 120 else text[:117].rstrip() + "..."


def trim(page: dict) -> dict | None:
    """What the pack keeps of one file's answer."""
    info = (page.get("imageinfo") or [None])[0]
    if not info:
        return None
    ext = {k: v.get("value") for k, v in (info.get("extmetadata") or {}).items()}
    return {"title": page["title"], "mime": info.get("mime"), "width": info.get("width"),
            "height": info.get("height"), "thumb": (info.get("thumburl") or "").split("?")[0],
            "page": info.get("descriptionurl"), "author": author(ext.get("Artist")),
            "license": ext.get("LicenseShortName"), "license_url": ext.get("LicenseUrl") or None,
            "restrictions": ext.get("Restrictions") or None,
            "categories": ext.get("Categories") or ""}


def usable(f: dict | None) -> bool:
    if not f or f["mime"] != "image/jpeg" or not f["author"] or not f["height"]:
        return False
    return (f["width"] >= WIDTH and 1.2 <= f["width"] / f["height"] <= 2.4
            and bool(FREE.match(f["license"] or "")) and not re.search(r"\b(nc|nd)\b", f["license"], re.I)
            and "personality" not in (f["restrictions"] or "")
            and f["thumb"].startswith(HOSTS) and (f["page"] or "").startswith("https://"))


def other_beach(title: str, words: set[str]) -> bool:
    """The title names a beach, and it is not this one."""
    found = re.findall(r"([a-z0-9]+) (?:(?:state|city|county|public|municipal|park) )*beach\b", plain(title))
    named = [w for w in found if w not in COMMON | {"on", "to", "a", "this", "sandy", "from", "in", "near"}]
    return bool(named) and not set(named) & words


def rank_nearby(name: str | None, files: list[dict]) -> tuple[str, dict] | None:
    words = name_words(name)
    best = None
    for f in files:
        title = f["title"].removeprefix("File:")
        if not usable(f) or NOT_A_VIEW.search(title) or NOT_FILED.search(f["categories"]):
            continue
        in_title = bool(words) and words <= set(plain(title).split())
        filed = bool(words) and any(words <= set(plain(c).split()) and BEACH_WORD.search(c)
                                    for c in f["categories"].split("|"))
        view = bool(BEACH_WORD.search(title))
        if (in_title and (view or BEACH_WORD.search(f["categories"]))) or filed:
            key = (0, -(2 * in_title + view + filed), f["title"])
        elif view and not other_beach(title, words):
            key = (1, 0, f["title"])
        else:
            continue
        if best is None or key < best[0]:
            best = (key, f)
    return (("nearby_name", "nearby_view")[best[0][0]], best[1]) if best else None


def fields(source: str, f: dict) -> dict:
    return {"photo_url": f["thumb"], "photo_page_url": f["page"], "photo_author": f["author"],
            "photo_license": f["license"], "photo_license_url": f["license_url"],
            "photo_source": source}


def _titles(rec: dict, items: dict) -> list[str]:
    """Files named for this beach by its Wikidata item or its OSM tags."""
    tags, out = rec.get("tags") or {}, []
    picture = (items.get(rec.get("wikidata")) or {}).get("image")
    if picture:
        out.append("File:" + picture)
    for key in ("wikimedia_commons", "image"):
        m = re.search(r"(?:^|commons\.wikimedia\.org/wiki/)(File:[^|;]+)", tags.get(key) or "")
        if m:
            from urllib.parse import unquote
            out.append(unquote(m[1]).replace("_", " "))
    return list(dict.fromkeys(out))


def _category(rec: dict, items: dict) -> str | None:
    tag = (rec.get("tags") or {}).get("wikimedia_commons") or ""
    if tag.startswith("Category:"):
        return tag
    cat = (items.get(rec.get("wikidata")) or {}).get("category")
    return "Category:" + cat if cat else None


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["found"] if path.exists() else {}


def _query(log, **params) -> tuple[str, dict]:
    return request_json([API], params={"action": "query", "format": "json", "formatversion": 2,
                                       **params}, timeout=60, attempts=ATTEMPTS, backoff=10, log=log)


def _files(data: dict) -> list[dict]:
    return [t for p in data.get("query", {}).get("pages", []) if (t := trim(p))]


def pull(raw_dir: Path, records: list[dict], opts: dict, log=print) -> dict:
    folder, force = raw_dir / NAME, opts.get("force", False)
    started, calls = time.time(), 0
    items = {} if force else _load(folder / "items.json")
    todo = sorted({r["wikidata"] for r in records if r.get("wikidata")} - set(items))
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        _, data = request_json([WIKIDATA], params={"action": "wbgetentities", "format": "json",
                                                   "ids": "|".join(chunk), "props": "claims"},
                               timeout=120, attempts=ATTEMPTS, log=log)
        got = {}
        for qid, ent in data.get("entities", {}).items():
            value = lambda p: next((c["mainsnak"]["datavalue"]["value"]  # noqa: E731
                                    for c in ent.get("claims", {}).get(p, [])
                                    if "datavalue" in c["mainsnak"]), None)
            got[qid] = {"image": value("P18"), "category": value("P373")}
            if ent.get("redirects"):
                got[ent["redirects"]["from"]] = got[qid]
        for qid in chunk:
            items[qid] = got.get(qid, {"image": None, "category": None})
        calls += 1
        write_json(folder / "items.json", {"fetched_at": now(), "found": items})
        time.sleep(SLEEP)
    write_json(folder / "items.json", {"fetched_at": now(), "found": items})  # also when there are none
    files = {} if force else _load(folder / "files.json")
    use = chosen()
    todo = sorted(({t for r in records for t in _titles(r, items)}
                   | {use[r["id"]] for r in records if r["id"] in use}) - set(files))
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        _, data = _query(log, titles="|".join(chunk), **INFO)
        names = {n["to"]: n["from"] for n in data.get("query", {}).get("normalized", [])}
        got = {names.get(f["title"], f["title"]): f for f in _files(data)}
        files.update({t: got.get(t) for t in chunk})
        calls += 1
        write_json(folder / "files.json", {"fetched_at": now(), "found": files})
        time.sleep(SLEEP)
    no = rejected()
    has = lambda r: any(usable(files.get(t)) and files[t]["title"] not in no.get(r["id"], ())  # noqa: E731
                        for t in _titles(r, items))
    want = [r for r in targets(records) if r.get("name") and not has(r)]
    write_json(folder / "items.json", {"fetched_at": now(), "found": items,
                                       "search": sorted(r["id"] for r in want)})

    def ask(rec: dict, **params) -> tuple[str, dict]:
        url, data = _query(log, **params, **INFO)
        return url, {"files": _files(data)}

    cats = [r for r in records if _category(r, items) and not has(r)]
    a = per_point("commons_category", raw_dir, cats, lambda r: ask(
        r, generator="categorymembers", gcmtitle=_category(r, items), gcmtype="file", gcmlimit=50),
        limit=opts.get("limit"), force=force, sleep=SLEEP, log=log)
    b = per_point("commons_near", raw_dir, want, lambda r: ask(
        r, generator="geosearch", ggscoord=f"{r['_point'][0]:.6f}|{r['_point'][1]:.6f}",
        ggsradius=RADIUS_M, ggslimit=50, ggsnamespace=6),
        limit=opts.get("limit"), force=force, sleep=SLEEP, log=log)
    return {"calls": calls + a["calls"] + b["calls"], "ok": calls + a["ok"] + b["ok"],
            "errors": a["errors"] + b["errors"], "cached": a["cached"] + b["cached"],
            "eligible": len(want), "endpoint": API, "note": a["note"] or b["note"],
            "seconds": round(time.time() - started, 1)}


def _choices(path: Path | None = None) -> dict[str, dict]:
    path = path or ROOT / "overrides" / "photos.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def rejected(path: Path | None = None) -> dict[str, set[str]]:
    return {rid: set(v.get("reject", ())) for rid, v in _choices(path).items()}


def chosen(path: Path | None = None) -> dict[str, str]:
    """The photo a person picked for a beach: one the pull found near it, or any Commons
    file, which the next pull asks for by its title."""
    return {rid: v["use"] for rid, v in _choices(path).items() if v.get("use")}


def fresh(raw_dir: Path, records: list[dict], no: dict | None = None,
          use: dict | None = None) -> dict[str, dict] | None:
    """A photo, or nulls, for every beach this run looked at."""
    if not (raw_dir / NAME / "items.json").exists():
        return None
    items, files = _load(raw_dir / NAME / "items.json"), _load(raw_dir / NAME / "files.json")
    cats, near = load_points(raw_dir, "commons_category"), load_points(raw_dir, "commons_near")
    # Tiers are not known yet in a build, so the pull lists the beaches it meant to search;
    # one it never reached (--limit, an error) keeps what the last pack had.
    search = set(json.loads((raw_dir / NAME / "items.json").read_text(encoding="utf-8")).get("search", ()))
    no = rejected() if no is None else no
    use = chosen() if use is None else use
    out = {}
    for r in records:
        rid, bad = r["id"], no.get(r["id"], set())
        keep = lambda fs: [f for f in fs if f and f["title"] not in bad]  # noqa: E731
        found = [f for c in (cats, near) for f in (c.get(rid) or {}).get("response", {}).get("files", ())]
        found += [f for f in [files.get(use.get(rid))] if f]
        hit = next((("nearby_name", f) for f in found if f["title"] == use.get(rid) and usable(f)), None)
        hit = hit or next((("wikidata", f) for f in keep(files.get(t) for t in _titles(r, items))
                    if usable(f)), None)
        if not hit and rid in cats:
            c = rank_nearby(r.get("name"), keep(cats[rid]["response"]["files"]))
            hit = ("category", c[1]) if c else None
        if not hit and rid in near:
            hit = rank_nearby(r.get("name"), keep(near[rid]["response"]["files"]))
        if hit:
            out[rid] = fields(*hit)
        elif rid not in search or rid in near:
            out[rid] = dict.fromkeys(FIELDS)
    return out
