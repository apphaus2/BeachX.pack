"""What the app shows on and around a beach, read from OSM tags.

Places (restroom, shower, water, food, parking, shop, lifeguard) and features
(surf spots, launches, reefs, rocky shore, piers, courts). One OSM item can be
several: a cafe with a webcam, a toilet block with drinking water. nearby.py
keeps the item once, with its tags; the tables below are derived from it at
every build, so a rule change needs no pull.
"""

from __future__ import annotations

PLACE_KINDS = ("restroom", "shower", "water", "food", "parking", "shop", "lifeguard")
FEATURE_KINDS = ("surf_spot", "boat_ramp", "kayak_launch", "snorkel", "dive", "reef",
                 "rocky_shore", "tide_pool", "pier", "volleyball")
CAMERA_RIGHTS = ("public_domain", "permitted", "unknown")

CLOSED = ("private", "no", "permit")  # access values that keep an item off the app's lists
FOOD = {"restaurant": "Restaurant", "cafe": "Cafe", "fast_food": "Fast food",
        "ice_cream": "Ice cream", "bar": "Bar", "pub": "Pub", "food_court": "Food court",
        "biergarten": "Beer garden"}
FOOD_SHOPS = {"kiosk": "Kiosk", "ice_cream": "Ice cream"}
SHOPS = {"surf": "Surf shop", "beach": "Beach shop", "swimwear": "Swimwear shop",
         "water_sports": "Water sports shop", "scuba_diving": "Dive shop",
         "sports": "Sports shop", "outdoor": "Outdoor shop", "fishing": "Fishing shop",
         "convenience": "Convenience store", "general": "General store",
         "supermarket": "Supermarket", "bakery": "Bakery", "deli": "Deli", "gift": "Gift shop",
         "souvenir": "Souvenir shop", "rental": "Rental shop", "bicycle": "Bicycle shop"}
LIFEGUARD = {"tower": "Lifeguard tower", "base": "Lifeguard station"}
FEATURE_NAMES = {"surf_spot": "Surf spot", "boat_ramp": "Boat ramp",
                 "kayak_launch": "Kayak launch", "snorkel": "Snorkel spot", "dive": "Dive spot",
                 "reef": "Reef", "rocky_shore": "Rocky shore", "tide_pool": "Tide pool",
                 "pier": "Pier", "volleyball": "Beach volleyball court"}
LAUNCH = ("put_in", "egress", "put_in;egress", "egress;put_in")
OPEN = ("yes", "designated", "permissive")
FACT_KINDS = ("boat_ramp", "kayak_launch", "snorkel", "dive")  # features that carry the facts below
FACTS = ("surface", "fee", "access", "opening_hours", "trailer", "description")  # OSM values as they are
ROCKY_SHORE_M = 100.0  # bare rock counts as shore only this close to the beach's waterline


def closed(tags: dict) -> bool:
    return tags.get("access") in CLOSED


def places_of(tags: dict) -> list[tuple[str, str | None, str]]:
    """(kind, subtype, plain name when OSM has none) for each place an item is."""
    if closed(tags):
        return []
    out: list[tuple[str, str | None, str]] = []
    amenity, shop = tags.get("amenity"), tags.get("shop")
    if amenity == "toilets":
        out.append(("restroom", None, "Restrooms"))
    if amenity == "shower":
        out.append(("shower", None, "Shower"))
    if amenity == "drinking_water" or (amenity == "toilets" and tags.get("drinking_water") == "yes"):
        out.append(("water", None, "Drinking water"))
    if amenity in FOOD:
        out.append(("food", amenity, FOOD[amenity]))
    elif shop in FOOD_SHOPS:
        out.append(("food", shop, FOOD_SHOPS[shop]))
    if amenity == "parking":
        out.append(("parking", None, "Parking"))
    if shop in SHOPS:
        out.append(("shop", shop, SHOPS[shop]))
    if tags.get("emergency") == "lifeguard":
        sub = tags.get("lifeguard")
        out.append(("lifeguard", sub, LIFEGUARD.get(sub, "Lifeguard")))
    return out


def surf_reef(tags: dict) -> bool:
    """A named reef is taken for a surf break, unless its tags say it is something else: a charted
    rock or obstruction, a wreck, ruins, an artificial reef, or a dive site."""
    if tags.get("natural") != "reef" or not tags.get("name"):
        return False
    words = f"{tags.get('description', '')} {tags.get('note', '')}".lower()
    return not (any(k in tags for k in ("seamark:type", "historic", "heritage", "ruins", "disused",
                                        "man_made"))
                or tags.get("reef") in ("wreck", "pilings", "stone", "artificial")
                or "artificial" in words or "scuba_diving" in (tags.get("sport") or ""))


def launches_kayaks(tags: dict) -> bool:
    """A put-in, a water access point, or a ramp open to canoes or kayaks. Not one that says no."""
    says = [tags.get(k) for k in ("canoe", "kayak", "whitewater")]
    if any(v in LAUNCH for v in says):
        return True
    boats = [v for v in says[:2] if v]
    if tags.get("leisure") == "slipway" and any(v in OPEN for v in boats):
        return True
    return tags.get("waterway") == "access_point" and not (boats and all(v == "no" for v in boats))


def features_of(tags: dict) -> list[str]:
    """The feature kinds an item is, in FEATURE_KINDS order."""
    if closed(tags):
        return []
    sports = {s.strip() for s in (tags.get("sport") or "").split(";")}
    natural, business = tags.get("natural"), "shop" in tags or "club" in tags
    out = set()
    if ("surfing" in sports and not business and tags.get("amenity") != "surf_school") \
            or surf_reef(tags):
        out.add("surf_spot")
    if tags.get("leisure") == "slipway":
        out.add("boat_ramp")
    if launches_kayaks(tags):
        out.add("kayak_launch")
    if not business and tags.get("amenity") != "dive_centre":
        if sports & {"snorkelling", "snorkeling"}:
            out.add("snorkel")
        if "scuba_diving" in sports:
            out.add("dive")
    if natural == "reef":
        out.add("reef")
    if natural in ("bare_rock", "rock"):
        out.add("rocky_shore")
    if tags.get("water") == "tidal_pool":
        out.add("tide_pool")
    if tags.get("man_made") == "pier" and (
            tags.get("name") or tags.get("access") in ("yes", "public", "permissive", "designated")):
        out.add("pier")
    if "beachvolleyball" in sports or ("volleyball" in sports
                                       and tags.get("surface") in ("sand", "beach")):
        out.add("volleyball")
    return [k for k in FEATURE_KINDS if k in out]


def _row(item: dict, kind: str, plain: str) -> dict:
    return {"kind": kind, "name": item.get("name") or plain, "named": bool(item.get("name")),
            "latitude": item["latitude"], "longitude": item["longitude"],
            "distance_m": item["distance_m"], "osm_type": item["osm_type"],
            "osm_id": item["osm_id"]}


def facts(tags: dict, kind: str) -> dict:
    """The OSM tags a launch or snorkel spot is described by; None where OSM is silent. A
    description that only says what the row already does ("Boat Ramp") is dropped."""
    if kind not in FACT_KINDS:
        return dict.fromkeys(FACTS)
    out = {k: (tags.get(k) or "").strip() or None for k in FACTS}
    said = (out["description"] or "").rstrip(".").lower()
    if said in {"", (tags.get("name") or "").lower(), FEATURE_NAMES[kind].lower()}:
        out["description"] = None
    return out


def places(items: list[dict]) -> list[dict]:
    rows = [{**_row(it, kind, plain), "subtype": sub}
            for it in items for kind, sub, plain in places_of(it["tags"])]
    return sorted(rows, key=lambda r: (PLACE_KINDS.index(r["kind"]), r["distance_m"],
                                       r["osm_type"], r["osm_id"]))


def features(items: list[dict]) -> list[dict]:
    """Bare rock away from the waterline is on the item (`inland`) and left out."""
    rows = [{**_row(it, kind, FEATURE_NAMES[kind]), **facts(it["tags"], kind)} for it in items for kind in features_of(it["tags"])
            if not (kind == "rocky_shore" and it.get("inland"))]
    return sorted(rows, key=lambda r: (FEATURE_KINDS.index(r["kind"]), r["distance_m"],
                                       r["osm_type"], r["osm_id"]))


def check_cameras(rules: dict) -> dict:
    """overrides/cameras.json: address prefix -> rights, where the statement is, what it views."""
    for prefix, r in rules.items():
        if r.get("rights") not in CAMERA_RIGHTS:
            raise ValueError(f"camera {prefix}: rights must be one of {CAMERA_RIGHTS}")
        if r["rights"] != "unknown" and not r.get("rights_source"):
            raise ValueError(f"camera {prefix}: {r['rights']} needs rights_source, the page that says so")
        if r.get("view") not in (None, "beach", "other"):
            raise ValueError(f"camera {prefix}: view is beach, other, or null")
    return rules


def cameras(items: list[dict], rules: dict) -> list[dict]:
    """Webcams with an address. Rights are unknown unless a rule says otherwise."""
    out = []
    for it in items:
        url = it.get("webcam_url")
        if not url:
            continue
        hit = max((p for p in rules if url.startswith(p)), key=len, default=None)
        rule = rules.get(hit, {})
        out.append({**_row(it, "camera", "Camera"), "url": url,
                    "rights": rule.get("rights", "unknown"),
                    "rights_source": rule.get("rights_source"), "view": rule.get("view"),
                    "still_url": None, "credit": None})
    for r in out:
        del r["kind"]
    return sorted(out, key=lambda r: (r["distance_m"], r["osm_type"], r["osm_id"]))


def check_added_cameras(added: list[dict]) -> list[dict]:
    """overrides/cameras_added.json: cameras OSM lacks, whose owner lets the still be shown."""
    for c in added:
        check_cameras({c["url"]: c})
        if c["rights"] == "unknown" or c.get("view") != "beach":
            raise ValueError(f"camera {c['name']}: only beach cameras with a known right are added")
        if not c.get("credit") or not c["still_url"].startswith("https://"):
            raise ValueError(f"camera {c['name']}: needs credit and an https still_url")
        if not c.get("state") or not c.get("beaches"):
            raise ValueError(f"camera {c['name']}: needs its state and the beaches it shows")
    return added


def added_cameras(rec_id: str, added: list[dict], distance) -> list[dict]:
    """The added cameras that show this beach; `distance(lat, lng)` is in metres."""
    rows = [{"name": c["name"], "named": True, "latitude": c["latitude"], "longitude": c["longitude"],
             "distance_m": round(distance(c["latitude"], c["longitude"]), 1), "osm_type": None,
             "osm_id": None, **{k: c[k] for k in ("url", "rights", "rights_source", "view",
                                                  "still_url", "credit")}}
            for c in added if rec_id in c["beaches"]]
    return sorted(rows, key=lambda r: (r["distance_m"], r["name"]))
