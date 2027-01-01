# What the app reads

The app reads one index, one world pack, and one pack per state. This page is the contract for `schema_version` 2 (29 December 2026; launch facts, `snorkel_reefs`, depths, and `bottom` added on 30 December 2026). Where this page and the code differ, `beachx_pack/dist.py` is what is shipped.

Rules that hold everywhere:

- Latitude and longitude are WGS 84 degrees. Lengths and distances are metres. Bearings are degrees clockwise from true north, 0 up to 360.
- `NULL` means **we do not know**, never "there is none", unless the field says otherwise below. A beach with no rows in `places`, `features`, `cameras`, or `snorkel_reefs` means the source has nothing mapped there. Do not tell people a beach has no restroom; say none is listed.
- Flags are integers, 0 or 1.
- Open the `.db` read-only. Columns and tables are only ever added within a schema version; read columns by name. Releases up to and including `packs-2026-12-31` have no `snorkel_reefs` table and none of the columns marked *new* below: check before you read them.

## index.json

The packs are files on a GitHub release. The app knows one address, and it always answers with the newest release:

`https://github.com/apphaus2/BeachX.pack/releases/latest/download/index.json`

Both that address and the files answer with a redirect, so follow redirects. Fetch each file from `base_url` + its `path`: `base_url` names the release the index belongs to, so a release made between two downloads cannot mix old and new.

| Field | Type | Meaning |
|---|---|---|
| `release` | text | the release's tag, `packs-2026-12-30` |
| `base_url` | text | where this release's files are, ending in `/` |
| `states[]` | list | one entry per state pack |
| `states[].country`, `.state` | text | lower case, `us` and `hi` |
| `states[].path` | text | file name, no folders: `us-hi.pak` |
| `states[].size`, `.unpacked_size` | integer, bytes | as downloaded, and all files inside once unpacked |
| `states[].sha256` | text | of the `.pak` as downloaded; check it before unpacking |
| `states[].pack_hash` | text | changes only when the content does: skip the download when it matches what the phone holds |
| `states[].schema_version` | integer | refuse a pack with a higher one than the app knows |
| `states[].cell_record_version` | integer | the 8-byte cell record, still 1 |
| `states[].beaches`, `.grids`, `.cells` | integer | counts |
| `states[].run_date`, `.built` | date | newest pull in the pack, and the day the file was made |
| `world` | object | the world pack, with the same `path`, `size`, `unpacked_size`, `sha256`, `pack_hash`, `beaches`, `schema_version`, `run_date`, `built`. It is beside `states`, not in it, so a loop over states never opens it as one |

## Inside a .pak

A `.pak` is a tar (ustar) compressed as one xz stream: LZMA2 with an 8 MiB dictionary, CRC64 check, the compression QRX.pack and VoiceLib.pack use. The container is ours, not theirs. Unpack it whole, once. `us-ca.pak` holds:

| File | What it is |
|---|---|
| `us-ca.index` | JSON, always first in the tar: what the pack is, and every other file in it |
| `us-ca.db` | the database, in SQLite format |
| `photos/<name>.jpg` | the beach photos; a beach's `photo_file` is this name |

`.index` fields:

| Field | Type | Meaning |
|---|---|---|
| `format` | integer | 1. Refuse a higher one |
| `pack` | text | `us-ca`, or `world` |
| `pack_hash`, `schema_version`, `run_date`, `attribution` | | as in `index.json` and the database's `manifest` |
| `files[]` | list | `name`, `kind`, `size` (bytes), `sha256` of each file after the index |

`kind` is `db` (one per pack) or `photo`. A `photo` also has `author`, `license`, `license_url`, `page_url`, and `source_url`, the same facts as the beach's row, so the credit travels with the file. **Skip a kind you do not know**: other files may be added without a new `format`.

## World pack: `world.pak`

Every state's primary beaches. A state with fewer than ten is topped up with its best-scored named beaches to ten, so check `tier` if you need primary only. Keep this file on the phone always.

### `manifest` (one row)

Same columns as in a state pack. `country` is `world` and `state` is an empty string. `json` holds `built_from`: each state pack and the `pack_hash` it was built from.

### `beaches`

| Column | Type | Empty means |
|---|---|---|
| `id` | text, primary key | never empty. The same id as in the state pack |
| `display_name` | text | never empty |
| `latitude`, `longitude` | real | never empty |
| `state` | text, `HI` | outside the US, where there may be no state |
| `country` | text, `US` | never empty |
| `pack` | text, `us/hi` | never empty. The pack that holds the full beach: match it to `country/state` in the index. Use this, not `state`, to choose the download |
| `tier` | text: `primary`, `secondary`, `minor` | never empty |
| `photo_file`, `photo_url`, `photo_page_url`, `photo_author`, `photo_license`, `photo_license_url` | text | no photo; see [Photos](#photos) |
| `has_camera` | flag | never empty; see [Cameras](#cameras) |
| `has_surf_spot` | flag | never empty; 1 when the state pack's `features` has a `surf_spot` |

## State pack: `us-<st>.pak`

### `manifest` (one row)

`country`, `state`, `run_date`, `pack_hash`, `cell_record_version`, `schema_version`, `attribution`, and the whole manifest as `json`.

### `beaches`

Unchanged from version 1 except for the added columns. `json` still holds the whole record, new fields included.

| Column | Type | Empty means |
|---|---|---|
| `id`, `display_name`, `latitude`, `longitude` | text, text, real, real | never empty |
| `name` | text | the beach has no name in OSM; show `display_name` |
| `tier`, `score`, `seed_space` | text, integer, flag | never empty |
| `timezone` | text, IANA | never seen empty in the four states |
| `tide_station_id` | text, NOAA CO-OPS | the beach is on a lake or river, or its water is unknown and no station is near |
| `wave_buoy_id` | text, NDBC | the same, except that Great Lakes beaches have one. A buoy may not report waves |
| `water_kind` | text: `sea`, `lake`, `river` | no water found within 500 m |
| **`city`** | text | no Census place in the beach's own state within 30 km |
| **`city_is_nearest`** | flag | `city` is empty. 0: the beach is in that city. 1: it is only the nearest one; write "near Hāna", not "Hāna" |
| `state` | text, `HI` | never empty |
| **`postal_code`** | text, 5 digits, keep leading zeros | the beach is in no Census ZIP area |
| **`water_edge_m`** | real, metres | no outline, or no water touches it. The length of sand that meets water, following its curves; on an island or a deep cove this is well over the straight distance |
| **`sea_bearing_degrees`** | real | which side the water is on is not known. The direction you face looking out over the water (sea, lake, or river). Do not use `orientation`, which says how the heading was found, or `grids.heading_degrees`, which points the other way |
| **`has_camera`** | flag | never empty; see [Cameras](#cameras) |
| **`has_surf_spot`** | flag | never empty |
| **`photo_file`**, `photo_url`, and the other `photo_` columns | text | no photo; see [Photos](#photos) |
| `description`, `description_source_url` | text | no Wikipedia article; almost always |
| `surface`, `access`, `lifeguard` | text, raw OSM values | not tagged |
| `area_m2` | real | do not show the size of the sand |
| **`bottom`** *new* | text: `sand`, `mud`, `hard`, `mixed` | not known. Filled in Hawaii only; see [Bottom](#bottom) |
| **`bottom_source`**, **`bottom_license`** *new* | text | empty exactly when `bottom` is |
| `json` | text | never empty |

The NWS zones for the forecast are in `json` as `nws_forecast_zone`, `nws_county_zone`, `nws_office`, and `nws_grid` (`{"gridId", "gridX", "gridY"}`). They are looked up for primary and secondary beaches only, so a minor beach has `null` there: ask the NWS points service with its position when someone opens it.

### `boundaries`

`water_edge` is the simplified shoreline: a JSON list of lines, each a list of `[latitude, longitude]`, or `NULL` when no water touches the outline. Draw every line; about one beach in ten has several. `rings`, `holes`, and `parts` are unchanged.

### `places`

What someone at the beach may need, within 300 m of the sand. Read by `beach_id` (indexed). Rows are in kind order, nearest first.

| Column | Type | Meaning |
|---|---|---|
| `beach_id` | text | the beach. A thing near two beaches has a row for each |
| `kind` | text | `restroom`, `shower`, `water`, `food`, `parking`, `shop`, `lifeguard`: the app's own `FindKind` names |
| `subtype` | text or `NULL` | food: `restaurant`, `cafe`, `fast_food`, `ice_cream`, `bar`, `pub`, `food_court`, `biergarten`, `kiosk`. Shop: the OSM `shop` value. Lifeguard: `tower`, `base`, or whatever OSM says; `NULL` when it does not say |
| `name` | text | never empty: the real name, else a plain one such as "Restrooms" |
| `named` | flag | 1 when `name` is the real name |
| `latitude`, `longitude` | real | the middle of the building or lot |
| `distance_m` | real | from the beach outline; 0 is on the sand |
| `osm_type`, `osm_id` | text, integer | the OSM element. `kind` + `osm_type` + `osm_id` is a stable id within a beach |
| `phone`, `email`, `website` | text or `NULL` | how to contact the place, as OSM has it. `NULL` is not listed. `website` always starts with `http://` or `https://`; phone numbers are in whatever form the mapper wrote |

Things marked private, no access, or permit only are left out. Parking marked for customers is kept. Only a `tower` is sure to be a lifeguard tower; most others are not described.

`Place.east` and `.north` in the app are metres from the beach's centre: `east = (longitude - beach.longitude) × 111320 × cos(beach.latitude)`, `north = (latitude - beach.latitude) × 110540`.

### `features`

What is in and on the water and sand, within 300 m. Same columns as `places`, without `subtype` and the contact columns, and with these, all *new*:

| Column | Type | Meaning |
|---|---|---|
| `surface` | text or `NULL` | what a ramp or launch is made of: `concrete`, `gravel`, `sand`, `asphalt`, and other OSM values |
| `fee` | text or `NULL` | mostly `yes` or `no`; now and then an amount or a condition |
| `access` | text or `NULL` | `yes`, `permissive`, `customers`, and the like. Private and permit-only things are not listed at all |
| `opening_hours` | text or `NULL` | in OSM's own format, `Mo-Su 06:00-22:00` |
| `trailer` | text or `NULL` | whether a boat trailer can use it: `yes` or `no` |
| `description` | text or `NULL` | a mapper's own words, unchecked. Some are opinions ("seems risky!") and some are long. Do not build a note from it; if you show it at all, show it as a quotation from OpenStreetMap |
| `depth_m` | real, metres, or `NULL` | about how deep the water is at mean sea level, to the nearest 0.5 m; see [Depth](#depth) |
| `depth_source`, `depth_license` | text or `NULL` | empty exactly when `depth_m` is |

The first six are filled only for `boat_ramp`, `kayak_launch`, `snorkel`, and `dive`, and hold the OSM value as it is, so treat a value you do not know as text or skip it. `NULL` is "the map does not say": a ramp with no `fee` is not free. Most rows have none of them.

| `kind` | From OSM |
|---|---|
| `surf_spot` | `sport=surfing` that is not a shop or club, and a named reef whose tags do not say it is something else (a charted rock or obstruction, a wreck, ruins, an artificial reef, a dive site). A named reef with no such tag may still be no surf break |
| `boat_ramp` | `leisure=slipway` |
| `kayak_launch` | a canoe, kayak, or whitewater put-in, a water access point, or a slipway open to canoes or kayaks (which then has a `boat_ramp` row too, with the same `osm_id`: show it once) |
| `snorkel`, `dive` | `sport=snorkelling`, `sport=scuba_diving`, not shops |
| `reef` | `natural=reef` |
| `rocky_shore` | `natural=bare_rock` or `rock` within 100 m of the beach's waterline |
| `tide_pool` | `water=tidal_pool` |
| `pier` | `man_made=pier` with a name, or open to the public |
| `volleyball` | beach volleyball, or volleyball on sand |

Reefs, rock, and tide pools are placed at their nearest point to the beach; everything else at its middle, which for a long pier can be more than 300 m out while `distance_m` is measured to its nearest end.

**Tide pools.** Almost none are mapped. On a beach with `water_kind` `sea`, a `rocky_shore` row supports "may have tide pools at low tide", and nothing stronger. A `reef` row does not: most are charted obstructions under water.

**Launches.** `LaunchSpot` can be filled: write its note from `surface`, `fee`, `access`, `opening_hours`, and `trailer`, in the app's words, and leave the note out when all are `NULL`.

**Snorkelling.** Take `snorkel` rows here and `snorkel_reefs` rows below. A `dive` row is a place people scuba dive, and says nothing about snorkelling. A `reef` row is not a snorkel spot. Show the snorkel section only where a row exists; in most of the country there is none. **The pack does not say that a beach is a poor place to snorkel**, so the app's `PoorSnorkel` cannot be filled: a surf spot, a lake, or a sandy bottom does not prove it.

### `snorkel_reefs` *new*

Artificial reefs that the State of Florida lists with "snorkel" in the name or description, within 300 m of the sand. Florida only. They are not from OpenStreetMap, so they have their own table.

| Column | Type | Meaning |
|---|---|---|
| `beach_id` | text | the beach (indexed). A reef near two beaches has a row for each |
| `name` | text | never empty; the state's name for it |
| `latitude`, `longitude`, `distance_m` | real | as in `features`. The state has not itself checked most positions |
| `depth_m` | real, metres, or `NULL` | the depth the state lists, converted from feet. The state does not say at what tide |
| `height_m` | real, metres, or `NULL` | how far the reef stands up from the bottom, when it was put down |
| `placed_on` | text or `NULL` | `2014-06-26`, `2014-06`, or `2014`: as much as is known |
| `source_id` | text | the state's id. `beach_id` + `source_id` is a stable id |
| `source_url`, `license`, `credit` | text | never empty. **Show `credit` with the row** |

One place can be in both tables: OpenStreetMap also has outlines of the reefs at Navarre. When a `snorkel` row stands within about 100 m of a `snorkel_reefs` row of the same beach, show only the `snorkel_reefs` row, which has the depth.

### Depth

`features.depth_m` is read from NOAA's sea-floor model, whose cells are about 3 m, at points mapped as a snorkel or dive spot on the sea. It is empty where the spot is mapped as an outline, where the model does not reach, on lakes and springs, and in California by decision. It is the sea floor's depth, not a wreck's or a reef's top. The tide moves the real depth up and down, sand moves too, and the survey can be years old: write "about 3 m", and never use it for navigation or for diving in from above.

### Bottom

`beaches.bottom` is what NOAA's 2007 habitat map shows 50, 100, and 200 m straight out from the water's edge at the middle of the beach: `sand` or `mud` when every point is that, `hard` when every point is coral reef, rock, or pavement (flat rock), `mixed` when they differ. It looks along one line only, and says nothing about the ends of the beach, where the reef often is. Hanauma Bay is `mixed`, and so is Waikīkī. So `sand` supports "mostly sand straight out", and `hard` supports "reef or rock straight out", and neither says how good the snorkelling is.

`bottom` is for the beach, so `SnorkelSpot`'s bottom stays empty: no source gives it for a spot.

### `cameras`

| Column | Type | Meaning |
|---|---|---|
| `beach_id`, `name`, `named`, `latitude`, `longitude`, `distance_m` | | as in `places`, but an added camera can stand farther off: the Point Reyes one is about 900 m from its beach |
| `osm_type`, `osm_id` | text, integer, or `NULL` | `NULL` for a camera added by hand, which OSM lacks. `beach_id` + `url` is the stable id |
| `url` | text | never empty. The owner's page, to open on a tap |
| `still_url` | text or `NULL` | the newest picture, a JPEG at a fixed address. `NULL`: there is no still, open `url` |
| `credit` | text or `NULL` | who to name on the still. Never `NULL` when there is a `still_url` |
| `rights` | text | `public_domain`, `permitted`, or `unknown`. Show a still only for the first two, and only from `still_url`; otherwise open `url` in the browser |
| `rights_source` | text or `NULL` | the page that states the right. Never `NULL` unless `rights` is `unknown` |
| `view` | text or `NULL` | `beach`, or `other` for a camera known to look at something else (a creek, a road, a dining hall). `NULL`: nobody has checked |

**Skip every row whose `view` is `other`**, whatever its rights. `has_camera` already does. Rights are set by hand: per site in `overrides/cameras.json`, and per camera in `overrides/cameras_added.json`.

**A still can be old.** These are research and air-quality cameras: they stop at night, in storms, and for repairs, and the address then keeps serving the last picture. Read the `Last-Modified` header, show the picture's age, and drop to the generic tile when it is more than a day old. The USGS pictures are 2448 × 2048 and about 0.5 MB, so scale them down and do not reload them more than every 15 minutes. One camera can show two beaches and then has a row for each.

### `grids`, `nearby`

`grids` is unchanged. `nearby` is the raw list the three tables above are made from, with every OSM tag, and it now holds food, shop, and feature items too. Read `places`, `features`, and `cameras` instead.

## Photos

| Column | Meaning |
|---|---|
| `photo_file` | the photo inside this pack, `photos/<name>.jpg`. **Show this one**; it works offline, and the app need not care where a photo came from. 960 px wide in a state pack, 330 px in the world pack. Two beaches can share a file |
| `photo_url` | where that photo was taken from: 960 px wide, landscape JPEG on `upload.wikimedia.org` or `thumb.wikimedia.org` |
| `photo_page_url` | the file's page on Wikimedia Commons. The credit links here |
| `photo_author` | never empty when there is a photo |
| `photo_license` | such as `CC BY-SA 4.0`, `CC0`, `Public domain` |
| `photo_license_url` | the licence text; may be empty for public domain |
| `photo_source` | state pack only: `wikidata` or `category` (chosen by people for this beach), `nearby_name` (taken nearby and carrying its name), `nearby_view` (taken nearby with a beach word in the title, the least certain) |

All are empty together or, except for `photo_license_url`, filled together.

## Credits the app must show

| What is on screen | Credit |
|---|---|
| Anything from a pack: the map, names, places, shoreline | "© OpenStreetMap contributors", linked to `https://www.openstreetmap.org/copyright` |
| A photo | "`photo_author` · `photo_license`" on or next to the photo, linked to `photo_page_url`; link the licence to `photo_license_url` when there is one. Never show a photo without it, public domain ones included |
| A `description` | "Wikipedia, CC BY-SA 4.0", linked to `description_source_url` |
| A `snorkel_reefs` row | `credit` ("Florida Fish and Wildlife Conservation Commission (FWC-FWRI)"), linked to `source_url` |
| `depth_m` in `features`, or `bottom` | none is required. `depth_source` and `bottom_source` say who to name if you do; both are "not for navigation" |
| A camera still | `credit`, linked to `url`. In a paid app the National Park Service also asks for "No claim to original U.S. Government works" |

Census, NOAA, NWS, and USGS data are US public domain and need no credit; the manifest's `sources` lists them all with their licences.
