# BeachX.pack

The beach catalog for Beachin. It pulls every mapped beach in a US state, computes the fixed grid the app lays on each one, and packs the result per state for phones to download. The app never computes a catalog beach's grid. It is computed here, once, and registered on the phone when someone arrives.

Status, 30 December 2026: the pipeline takes one state at a time, and all 50 states, DC, Puerto Rico, and the Virgin Islands are built. See the tables under **States built** below. Publishing is `python3 -m beachx_pack publish`, run by hand (no GitHub Actions); it makes one [GitHub release](https://github.com/apphaus2/BeachX.pack/releases). See `DECISIONS.md` for every rule and why, and `NEXT.md` for what is left.

## States built

One row per state. Built 21 October 2026, pack commit d180376; rebuilt 5 December 2026 with river-line water (the beaches and tiers are the same). Rebuilt 29 December 2026 with what the app needs, from the same 6 December snapshots: the same beaches, tiers, grids, and boundaries. The sizes in the notes below are from the 7 December builds; the new ones are under **Size**. Tiles are the ones that held a beach over the tiles queued. Bands are the share of cells wash / wet / dry / back.

| State | Tiles | OSM elements | Beaches | Primary / secondary / minor | Grids | Cells | Water kinds | Bands % | Download | OSM data |
|---|---|---|---|---|---|---|---|---|---|---|
| Hawaii | 4 of 4 | 472 | 463 | 85 / 134 / 244 | 441 | 524,299 | 440 sea, 2 lake | 6 / 13 / 77 / 4 | 2.5 MB | Geofabrik snapshot of 6 December 2026, via osmium |
| Kansas | 7 of 15 | 66 | 66 | 0 / 12 / 54 | 64 | 9,510 | 63 lake, 1 river | 4 / 6 / 90 / 0 | 0.1 MB | Geofabrik snapshot of 6 December 2026, via osmium |
| California | 20 of 38 | 1,616, 9 out of state | 1,571 | 267 / 311 / 993 | 1,438 | 3,667,646 | 1,154 sea, 208 lake, 77 river | 31 / 16 / 49 / 4 | 13.9 MB | Geofabrik snapshot of 6 December 2026, via osmium |
| Ohio | 9 of 9 | 690, 3 out of state | 684 | 8 / 45 / 631 | 657 | 131,748 | 592 lake (292 Great Lakes), 83 river | 13 / 24 / 62 / 1 | 1.1 MB | Geofabrik snapshot of 6 December 2026, via osmium |

**Every state, 30 December 2026.** The other 49 (46 states, DC, Puerto Rico, the Virgin Islands) were built overnight from Geofabrik snapshots. Sea and Great Lakes count beaches whose water is one of those. Heights counts beaches with 3DEP heights.

| State | Beaches | Named | Primary / secondary / minor | Grids | Cells | Heights | Sea / Great Lakes | Photos | Pack MB |
|---|---|---|---|---|---|---|---|---|---|
| AK | 242 | 79 | 2 / 32 / 208 | 218 | 548,515 | 218 | 177 / 0 | 3 | 1.73 |
| AL | 106 | 26 | 6 / 15 / 85 | 91 | 278,675 | 91 | 39 / 0 | 1 | 0.66 |
| AR | 122 | 7 | 0 / 3 / 119 | 116 | 107,840 | 116 | 0 / 0 | 0 | 0.32 |
| AZ | 67 | 11 | 0 / 10 / 57 | 66 | 104,018 | 66 | 0 / 0 | 1 | 0.51 |
| CA | 1,571 | 630 | 267 / 311 / 993 | 1,438 | 3,667,646 | 1,438 | 1,154 / 0 | 244 | 49.07 |
| CO | 213 | 18 | 1 / 16 / 196 | 189 | 34,926 | 189 | 0 / 0 | 4 | 0.91 |
| CT | 540 | 153 | 36 / 101 / 403 | 498 | 163,750 | 498 | 323 / 0 | 18 | 4.06 |
| DC | 3 | 1 | 0 / 1 / 2 | 2 | 92 | 2 | 0 / 0 | 0 | 0.01 |
| DE | 59 | 10 | 4 / 6 / 49 | 57 | 258,080 | 57 | 57 / 0 | 4 | 1.00 |
| FL | 1,834 | 292 | 77 / 182 / 1,575 | 1,707 | 4,365,183 | 1,707 | 1,540 / 0 | 54 | 15.12 |
| GA | 197 | 49 | 10 / 25 / 162 | 173 | 1,078,636 | 173 | 50 / 0 | 3 | 2.35 |
| HI | 463 | 243 | 85 / 134 / 244 | 441 | 524,299 | 441 | 440 / 0 | 114 | 20.36 |
| IA | 231 | 68 | 1 / 54 / 176 | 180 | 29,680 | 180 | 0 / 0 | 1 | 0.37 |
| ID | 200 | 30 | 1 / 19 / 180 | 183 | 312,859 | 183 | 0 / 0 | 2 | 0.88 |
| IL | 276 | 96 | 24 / 62 / 190 | 261 | 85,556 | 261 | 0 / 98 | 19 | 3.17 |
| IN | 217 | 58 | 8 / 40 / 169 | 206 | 106,279 | 206 | 0 / 48 | 11 | 2.29 |
| KS | 66 | 14 | 0 / 12 / 54 | 64 | 9,510 | 64 | 0 / 0 | 0 | 0.08 |
| KY | 26 | 4 | 0 / 4 / 22 | 23 | 3,146 | 23 | 0 / 0 | 0 | 0.03 |
| LA | 57 | 14 | 1 / 6 / 50 | 51 | 283,835 | 51 | 17 / 0 | 2 | 0.70 |
| MA | 2,298 | 463 | 45 / 338 / 1,915 | 2,166 | 1,975,682 | 2,166 | 1,866 / 0 | 45 | 12.24 |
| MD | 463 | 61 | 2 / 28 / 433 | 418 | 368,067 | 418 | 257 / 0 | 3 | 1.66 |
| ME | 866 | 255 | 31 / 148 / 687 | 768 | 314,073 | 768 | 513 / 0 | 17 | 4.08 |
| MI | 1,296 | 179 | 33 / 113 / 1,150 | 1,257 | 1,941,503 | 1,257 | 0 / 591 | 17 | 8.33 |
| MN | 557 | 104 | 11 / 79 / 467 | 535 | 73,896 | 535 | 0 / 98 | 22 | 4.57 |
| MO | 175 | 39 | 2 / 22 / 151 | 167 | 28,713 | 167 | 0 / 0 | 0 | 0.20 |
| MS | 134 | 15 | 2 / 6 / 126 | 132 | 284,371 | 132 | 33 / 0 | 0 | 0.56 |
| MT | 93 | 10 | 0 / 8 / 85 | 87 | 20,056 | 87 | 0 / 0 | 0 | 0.12 |
| NC | 385 | 76 | 20 / 39 / 326 | 349 | 2,252,155 | 349 | 168 / 0 | 8 | 4.56 |
| ND | 60 | 0 | 0 / 0 / 60 | 56 | 10,388 | 56 | 0 / 0 | 0 | 0.07 |
| NE | 192 | 19 | 1 / 9 / 182 | 186 | 96,056 | 186 | 0 / 0 | 0 | 0.33 |
| NH | 340 | 117 | 13 / 65 / 262 | 299 | 83,600 | 299 | 33 / 0 | 12 | 1.96 |
| NJ | 431 | 149 | 34 / 91 / 306 | 382 | 1,125,574 | 382 | 228 / 0 | 20 | 4.86 |
| NM | 13 | 3 | 0 / 3 / 10 | 13 | 81,160 | 13 | 0 / 0 | 0 | 0.20 |
| NV | 86 | 38 | 11 / 17 / 58 | 67 | 22,265 | 67 | 0 / 0 | 12 | 2.45 |
| NY | 1,602 | 345 | 95 / 224 / 1,283 | 1,494 | 1,807,683 | 1,494 | 910 / 97 | 46 | 10.90 |
| OH | 684 | 68 | 8 / 45 / 631 | 657 | 131,748 | 657 | 0 / 292 | 6 | 1.57 |
| OK | 33 | 10 | 0 / 8 / 25 | 29 | 15,689 | 29 | 0 / 0 | 0 | 0.07 |
| OR | 399 | 98 | 36 / 53 / 310 | 376 | 2,019,840 | 376 | 220 / 0 | 24 | 6.92 |
| PA | 420 | 59 | 7 / 44 / 369 | 373 | 48,426 | 373 | 0 / 51 | 8 | 2.08 |
| PR | 271 | 196 | 21 / 105 / 145 | 223 | 211,021 | 223 | 222 / 0 | 27 | 5.20 |
| RI | 375 | 105 | 27 / 66 / 282 | 345 | 198,005 | 345 | 321 / 0 | 13 | 2.95 |
| SC | 232 | 91 | 19 / 63 / 150 | 218 | 899,091 | 218 | 131 / 0 | 4 | 2.15 |
| SD | 91 | 13 | 0 / 12 / 79 | 82 | 15,942 | 82 | 0 / 0 | 1 | 0.25 |
| TN | 88 | 35 | 0 / 12 / 76 | 78 | 9,895 | 78 | 0 / 0 | 0 | 0.09 |
| TX | 303 | 60 | 9 / 40 / 254 | 281 | 1,230,311 | 281 | 150 / 0 | 6 | 2.58 |
| UT | 114 | 22 | 1 / 15 / 98 | 103 | 344,783 | 103 | 0 / 0 | 2 | 0.79 |
| VA | 382 | 76 | 10 / 54 / 318 | 349 | 892,788 | 349 | 212 / 0 | 10 | 3.18 |
| VI | 208 | 103 | 24 / 74 / 110 | 146 | 38,973 | 146 | 147 / 0 | 19 | 2.88 |
| VT | 122 | 30 | 1 / 28 / 93 | 113 | 14,113 | 113 | 0 / 0 | 3 | 0.83 |
| WA | 1,091 | 233 | 54 / 140 / 897 | 1,017 | 2,011,214 | 1,017 | 570 / 0 | 33 | 9.84 |
| WI | 717 | 133 | 18 / 99 / 600 | 688 | 262,533 | 688 | 0 / 275 | 28 | 5.73 |
| WV | 33 | 5 | 0 / 3 / 30 | 31 | 3,338 | 31 | 0 / 0 | 0 | 0.04 |
| WY | 71 | 1 | 0 / 0 / 71 | 67 | 4,656 | 67 | 0 / 0 | 0 | 0.06 |
| **All** | **21,115** | **5,014** | | **19,516** | **30,800,133** | **19,516** | | **867** | **207.9** |

Each state has a coverage map in `maps/<st>.svg`, such as [Hawaii](maps/hi.svg) and [Florida](maps/fl.svg): beaches by tier, and in grey the tiles not yet pulled and the beaches with no grid.

Notes per state:

- **Hawaii.** Rebuilt 7 December 2026 from Geofabrik (run month 2026-12): the same beaches and water as the Overpass pull, Hookipa Park Beach and Kōkī Beach primary on amenities mapped since October. 9 merges of 18 elements, 22 node beaches with no grid. Every sea grid has a tide station; the terrain datum is the lidar's flattened sea. Waikiki is first. Primary rose from 56 to 83 once PAD-US covered every beach. Waikiki reads 99% dry. Pack JSON 8.4 MB, SQLite 7.4 MB.
- **Kansas.** Rebuilt 7 December 2026 from Geofabrik: every beach and field as before, plus one beach mapped on 21 November. The two Nebraska and Missouri elements Overpass tiles brought back are not in Kansas's file. The inland test: generated 2° tiles over the TIGER box, reservoirs as lakes, no tide station or buoy by rule. Bloomington Beach on Clinton Lake is first. 56 wash or wet cells sit more than 20 m from the water on flat reservoir beaches that were below pool at flight. Pack JSON 0.5 MB, SQLite 0.5 MB.
- **California.** Rebuilt 7 December 2026 from Geofabrik, inland tiles included for the first time: 176 more beaches, 135 of them on lakes and rivers inland (Lake Tahoe, the Salton Sea, Whiskeytown). Six October beaches are gone: four were merged into polygons mapped since, and Bean Hollow's way and one unnamed way were deleted or retagged in OSM. Six beaches rose to primary after OSM edits (La Jolla Shores, Mission, Pacific Beach). 34 merges of 70 elements, 54 node beaches with no grid, 9 elements outside the state left to their own runs (Geofabrik's file stops near the border, where Overpass tiles brought back 128). Every sea beach has its nearest NOAA station with a datum of MHW over NAVD 88, gaps filled from the nearest station within 50 km. Venice, Zuma, and Santa Monica lead. 587,171 wash cells (16%) are open sea inside oversized outlines near Crescent City and Humboldt Bay, and 244 grids rise more than 10 m where outlines take in bluffs and dunes; the surface byte is the planned answer. Pack JSON 48 MB, SQLite 40.5 MB.
- **Ohio.** The Great Lakes test, built 7 December 2026 from Geofabrik, with every tile, beach, water, and nearby answer the Overpass pull never finished. 292 Lake Erie beaches are `great_lakes`, each with a Lake Erie buoy (45xxx) and its 2025 median wave height as margin, and none has a tide station; inland lakes such as the Portage Lakes (Turkeyfoot Beach) stay ordinary lakes, with no buoy and the 0.3 m lake margin. OSM maps the Great Lakes as water polygons, not coastline, so the rule now reads Lake Erie's polygon (DECISIONS.md, 7 December). 9 beaches have no water within 500 m; three of them take a buoy by the no-water reach rule. 9 node beaches with no grid. 11 beaches lie within 500 m of the edge of Geofabrik's Ohio file, where water wholly across the state line would be missed; all but two node beaches found their water. One Wikidata lookup was skipped while Wikidata lagged. Pack JSON 4.6 MB, SQLite 4.8 MB.

## Run a state end to end

```sh
python3 -m beachx_pack pull --state HI      # both queues: OSM from Geofabrik, then every other source
python3 -m beachx_pack build --state HI     # raw/hi/<run-month>/ + pack/us/hi/ -> pack/us/hi/
python3 -m beachx_pack diff --state HI      # what changed against git HEAD
python3 -m beachx_pack stats --state HI     # counts, coverage, volatility, top 25
python3 -m beachx_pack dist --state HI      # pack/us/hi/ -> dist/us-hi.pak + dist/index.json
python3 -m beachx_pack publish --dry-run    # every state -> dist/, and a GitHub release only without --dry-run
python3 -m unittest                         # quick tier; BEACHX_TESTS=full for every test
```

The two queues can run side by side in two shells: `pull --state HI --queue osm` and `pull --state HI --queue sources`. The sources queue works from whatever tiles are on disk, so run it again after the osm queue finishes to cover beaches from late tiles. `python3 -m beachx_pack run --state HI` is pull, then build.

Then follow [Review before you commit](#review-before-you-commit). Commit `pack/` and any overrides; never commit `raw/` or `dist/`.

## How it works, start to finish

### 1. Pull, in two queues

- **The osm queue** downloads the state's Geofabrik extract once, filters it on this machine with `osmium`, and writes three files per tile: every mapped beach with its full outline, tags, version, and timestamp; the things near beaches (webcams, surf spots, surf shops, lifeguard posts, parking, toilets, showers, drinking water) within 300 m; and the coastline, water polygons, and river, canal, and stream centre lines within 500 m. No OSM query service is asked. Each file is written atomically, so an interrupted pull resumes. A coastal state walks its hand-written coastal tiles plus inland tiles; a state without any (Kansas) walks 2° tiles generated over its Census boundary.
- **The sources queue** fetches everything else from the tiles on disk: the NOAA tide station and buoy lists, each tide station's datums, each nearby buoy's typical wave height, Census county and place (per point), the nearest Census place, PAD-US public land downloaded for the state and looked up locally, NWS forecast zones, Wikidata and Wikipedia, and USGS 3DEP heights for every grid cell, one 20 km cluster at a time.

### 2. Build, on the phone's terms

For each beach the build computes what the phone needs and never has to compute:

- **One beach per stretch of sand.** OSM features that map the same sand twice are merged into one beach carrying every OSM id; beaches that only share an edge stay apart. Beaches outside the state (by the Census TIGER/Line state polygon) are left to that state's pack. Unnamed beaches get a display name, "Unnamed stretch near <place>".
- **The boundary.** The outline simplified to about 3 m, as rings of latitude and longitude, plus the area and the **water edge**: the stretch of the outline that meets the coastline or a lake or river.
- **The grid.** An anchor at the centroid, a heading that points +y up the beach (away from the water edge), 5 m cells shaped to the sand, and one 8-byte record per cell: height above the beach's lowest cell, distance to the water edge, volatility band (wash, wet, dry, back), slope, and build and edge flags.
- **A score and a tier**: primary, secondary, or minor, from name, wiki presence, size, public land, lifeguards, and what is nearby. Primary beaches are the ones the app seeds a Space for.
- **The enrichment.** Water kind, nearest tide station with its datums, wave margin, buoy, time zone, county and place, public access and land manager, forecast zone, terrain source and flight dates, description, deep links back to OpenStreetMap and Wikidata, and every raw OSM tag untouched.
- **Overrides.** Corrections from the admin review map in `overrides/<st>.json` (name, tier, water edge, with a reason and a date) are applied last, so they survive every re-pull. `"drop": true` leaves out a thing that is no beach.

Every block has its own hash per beach and a cadence. On a later run `pull --due` fetches only lapsed blocks, a beach whose hash has not changed is reused from the previous pack without recomputing, and `diff` lists what was added, removed, renamed, moved, or re-tiered.

### 3. Pack, folded by country then state

The committed pack is JSON per state under `pack/us/<st>/` (lower-case postal code), readable and diffable in git, with `pack/index.json` listing every state pack. `dist` turns a state into one pack file holding a `.db` and a `.index`, `dist/us-<st>.pak`, and lists it in `dist/index.json` with its size, sha256, pack hash, beach count, and dates. `dist/` holds exactly the files of a release and is git-ignored. The app starts from `https://github.com/apphaus2/BeachX.pack/releases/latest/download/index.json`.

### 4. The phone

On launch and on refresh, the phone works out its state, reads the index, and downloads that state's file if it is missing or its sha256 changed. It keeps every state it has downloaded and opens each read-only. When someone arrives at a catalog beach, the phone registers the beach's grid as a Space, taking the anchor, heading, and cells exactly as the pack gives them. Tide colour per cell is one comparison: the cell's height plus the beach's `datum_offset_m` (metres above the tide station's mean high water) against the next predicted high tide (CO-OPS, datum MHW) plus `wave_margin_m`. AR measurement of the real sand still wins over the stored height.

### 5. A year later

`python3 -m beachx_pack run --state HI` per state. The osm queue reads a new snapshot, the sources queue refreshes what is due, hashes skip what did not change, `diff` shows what did. Read the top of the list and a random sample, commit the pack, build the state file, publish, and phones pick up the changed states next time they look.

## Reference

Everything below describes the pipeline as it exists today.

## Requirements

Python 3.13, standard library only. No `pip install`. The osm queue also needs `osmium` (macOS: `brew install osmium-tool`; WSL: `sudo apt install osmium-tool`).

## Commands

All commands run from the repo root as `python3 -m beachx_pack <command> --state XX`, where `XX` is a USPS code (HI, KS, CA, PR, ...).

| Command | What it does |
|---|---|
| `pull --state XX [--queue osm\|sources\|both] [--tiles ...] [--run-month YYYY-MM] [--force] [--blocks a,b] [--skip-blocks a,b] [--due] [--sources a,b] [--skip-sources a,b] [--limit N] [--wikidata-limit N] [--wikipedia-limit N]` | Fetches the chosen blocks into `raw/<st>/<run-month>/`. `--queue osm` writes the beach, nearby, and water tiles from the state's Geofabrik `.osm.pbf` snapshot, filtered with osmium (see `GEOFABRIK.md`); `--queue sources` fetches everything else from the tiles on disk; the default runs both in that order. A coastal state's tiles are its coastal tiles plus inland tiles over the rest of its box (see [Tiles](#tiles)). `--tiles coastal` takes the state's coastal tiles only; otherwise `--tiles` overrides the state's tiles with a region (`hawaii`, `alaska`, `atlantic`, `gulf`, `pacific`, `great_lakes`, `territories`) or a comma list of regions and USPS codes. `--due` keeps only blocks whose cadence has elapsed since the manifest's `last_run` (every block is due when there is no pack). `--snapshot YYMMDD` uses a Geofabrik snapshot already on the share and downloads nothing. `--limit` caps per-point calls per source (and terrain beaches). Sources: `osm`, `osm_nearby`, `osm_water`, `tides`, `buoys`, `datums`, `waves`, `census`, `timezone`, `gazetteer`, `zcta`, `padus`, `nws`, `wikidata`, `wikipedia`, `commons`, `terrain`. |
| `build --state XX [--run-month YYYY-MM]` | `raw/<st>/<run-month>/` (default: the latest), from whatever tiles it holds, merged over the previous `pack/us/<st>/` and `overrides/<st>.json`, written back to `pack/us/<st>/`, and the state's entry in `pack/index.json`. Then rewrites `pack/world/` from every state pack on disk. |
| `run --state XX` | `pull`, then `build`. Same options as `pull`; it builds only once every selected tile is on disk, so on a month pulled before a coastal state had inland tiles it fetches those first (`--tiles coastal` builds from the coastal tiles alone). |
| `dist --state XX` | `pack/us/<st>/` to `dist/us-<st>.pak`, and its entry in `dist/index.json`. See [The db](#the-db). |
| `diff --state XX [--against old/beaches.json]` | Compares `pack/us/<st>/` with a previous pack (default: git `HEAD`; a HEAD from before the per-state layout is read from `pack/` and filtered to the state). Per block: unchanged, changed, added, removed. For changed geometry: renamed, moved more than 250 m, with old and new `osm_version` and timestamp. Tier changes for every beach. Nearby items added or removed by name. Samples of each. |
| `photos` | Downloads the photo files the packs hold into `raw/downloads/photos/`, only the missing ones, one a second. Run it before `dist` or `publish`. |
| `publish [--dry-run] [--tag T] [--remote origin]` | Refuses while `pack/` or `overrides/` has uncommitted changes, or when the commit is not on GitHub. Empties `dist/`, builds every state in `pack/index.json` into it, writes the release's tag and address into `dist/index.json`, and runs `gh release create` on the source commit (tag `packs-<UTC date>`, `.2`, `.3` when taken), marked latest, with every file in `dist/`. `--dry-run` stops before the release. |
| `map --state XX` or `map --all` | `maps/<st>.svg`: outline, tiles pulled and not yet pulled (grey), beaches by tier, and a summary. See [Coverage maps](#coverage-maps). |
| `stats --state XX` | The block table (last run, cadence, due, beaches covered, per-source calls), counts by tier, state, state confidence, surface, water kind, and orientation, coverage of each field, cells by volatility, the top 25 by score, and the five largest grids by cell count. |
| `show --state XX <beach id>` | One beach's record, boundary, and grid with its rows decoded, as JSON. |
| `export --state XX --dart PATH [--tier primary] [--class-name PackBeaches]` | A Dart seed class in the app's `StarterBeaches` style. Unnamed beaches are skipped. |
| `export --state XX --json PATH --tier primary\|secondary\|minor\|all [--boundaries] [--grids] [--nearby]` | A trimmed app asset (see [App JSON](#app-json)). |

## Blocks

Each beach's data is split into named blocks. A pull runs or skips whole blocks. `build` always rebuilds every record. It first reads the previous pack from disk (`pack/us/<st>/`: `beaches.json` plus `boundaries.json`, `grids.json`, and `nearby.json`). A block pulled in this run comes from `raw/<st>/<run-month>/`; every other block is carried forward from the previous pack with its old hash and `pulled_at`; a block that was never pulled is null (listed as `never run` in the manifest). The new pack is written at the end. There is no separate cache: the pack is the cache. The table lives in `beachx_pack/blocks.py`.

| Block | Cadence | Sources | Who gets it | Fields |
|---|---|---|---|---|
| `geometry` | 365 days | OSM `natural=beach`, `leisure=beach_resort`, and the coastline, water polygons, and river centre lines within 500 m of them (Geofabrik) | every beach | the core fields, boundary with water edge, area, water kind, orientation, grid frame and cells; score and tier are computed from all blocks |
| `nearby` | 90 days | OSM webcams, amenities, food, shops, lifeguard posts, surf spots, launches, reefs, rocky shore, piers, and courts (Geofabrik) | every beach | `nearby_counts`, `has_webcam`, `has_surf_spot`, `has_camera`, `nearby.json`, and from it `places.json`, `features.json`, `cameras.json` |
| `photo` | 365 days | Wikimedia Commons | Wikidata and OSM links: every beach; search within 500 m: named primary and secondary | `photo_url`, `photo_page_url`, `photo_author`, `photo_license`, `photo_license_url`, `photo_source` |
| `stations` | 365 days | NOAA CO-OPS tide station list and datums, NOAA NDBC station table and standard meteorological history | every beach | `tide_station_*`, `tide_datum_station_id`, `tide_mhw_above_msl_m`, `tide_mhw_above_navd88_m`, `tide_hat_above_mhw_m`, `tide_navd88_station_id`, `tide_hat_station_id`, `wave_buoy_*`, `wave_typical_m`, `wave_margin_m`, `wave_margin_source` |
| `places` | 730 days | US Census Geocoder (per point), built-in time zone table, Census Gazetteer places (one download) | Census: primary and secondary; time zone and nearest place: every beach | `county`, `county_fips`, `place`, `place_fips`, `census_state`, `timezone`, `nearest_place`, `nearest_place_km` |
| `land` | 365 days | USGS PAD-US 4.1 state download (Combined layer), looked up locally | every beach | `public_access`, `land_manager_type`, `land_manager_name`, `designation`, `padus_unit_name` |
| `weather` | 365 days | NWS `api.weather.gov/points` (per point) | primary and secondary | `nws_forecast_zone`, `nws_county_zone`, `nws_office`, `nws_grid` |
| `wiki` | 90 days | Wikidata (batches of 50), Wikipedia extracts (per point) | Wikidata: primary and secondary with a `wikidata` tag; Wikipedia: primary with a `wikipedia` tag | `wikidata_label`, `wikidata_sitelinks`, `wikidata_is_beach`, `wikidata_is_park`, `description`, `description_license`, `description_source_url` |
| `underwater` | 365 days | Florida FWC artificial reef list (one download, Florida only), NOAA NCEI CUDEM depth (one request per mapped snorkel or dive point), NOAA NCCOS benthic habitat map (Hawaii only) | beaches with a Florida snorkel reef or a mapped spot nearby; Hawaii's sea beaches | `snorkel_reefs`, `spot_depths`, `bottom`; from them `snorkel_reefs.json` and the depths in `features.json` |
| `terrain` | 730 days | USGS 3DEP bare-earth DEM, one raster per 20 km cluster at 5 m | every beach with a grid | `terrain_source`, `terrain_project`, `terrain_flight_start`, `terrain_flight_end`, `terrain_resolution_m`, `terrain_datum`, `terrain_lowest_m`, `terrain_water_m`, and one height per cell in the grid rows |

`geometry` is the primary block: everything keys off its beach ids. Per-point blocks need tiers, so `pull` ranks the beaches first (from this run's geometry and whatever blocks are already cached) and looks up primary beaches first, then secondary, by score. The terrain pull takes only beaches whose grid has no heights yet, or whose grid changed since its heights were measured.

Every beach record carries `blocks: {"geometry": {"hash": "...", "pulled_at": "YYYY-MM-DD"}, ..., "terrain": {"hash", "pulled_at", "grid_key"}}` (null for a block it does not have). The manifest carries, per block, `pack_hash`, `last_run`, `cadence_days`, `beaches`, `status`, and per-source call counts and timings.

### Hashes

- `geometry`: SHA-256 over the OSM element's type, id, sorted tags, and geometry (node point, way points, relation members with role and points), floats fixed to 7 decimals, computed at pull time and stored on the raw element as `source_hash`. A merged beach hashes its members' hashes. When water lies within 500 m, the hash also covers each water feature's id, hash, and kind (a river centre line also marked `river_line`), and an override water edge. When the hash matches the previous pack (and the shape settings, recorded as `derive` in the manifest, are unchanged), the beach's area, boundary, and grid frame and cells are taken from the previous pack instead of recomputed. `build` prints how many shapes were reused versus computed.
- `nearby`: SHA-256 over the attached items' type, id, version, and sorted tags. Kept apart from geometry, so a webcam appearing or a shop closing never invalidates a grid.
- `terrain`: SHA-256 over the fields and every cell's height. The block also carries `grid_key`, a hash of the anchor, heading, and cell set the heights were measured for; heights are reused only for the same grid.
- Every other block: SHA-256 over the block's output fields for that beach.
- Each raw per-point response is stored with its own `response_hash`; each Wikidata entity with a `source_hash`.
- `manifest.json` has a `pack_hash` per block (SHA-256 over sorted `[id, hash]` pairs) and a top-level `pack_hash` over all of them, so two packs compare with one string.

### How long a run takes, and resuming

Measured on Hawaii (2026-10-20 and 21, 4 tiles, 472 elements; the OSM row on 7 December 2026):

| Step | Calls | Time |
|---|---|---|
| osm: beaches, nearby, water | 1 download (27.8 MB) | 38 s, 7 s of it osmium |
| stations: tide list, buoy table | 1 + 1 | under 1 s each |
| stations: CO-OPS datums | 32 stations (+ reference stations) | about 15 s |
| stations: NDBC wave history | 20 buoys, 40 files | about 30 s |
| places: Census geocoder | 219 (primary and secondary) | 184 s |
| places: Gazetteer, time zone | 1 download (1.2 MB) | 1 s |
| land: PAD-US state zip | 1 download (150 MB) | 20 s, then 10 s to read and look up 463 beaches |
| weather: NWS | 219 | 179 s |
| wiki: Wikidata, Wikipedia | 2 batches, 7 | about 5 s |
| terrain: 3DEP | 441 beaches, 38 clusters, 189 requests | 3 to 15 minutes depending on the service; re-measuring from kept rasters takes 70 s |
| build | | 3 s reusing shapes, 32 s recomputing them |
| dist | | 1 s |

A first run of a state is dominated by 3DEP: an hour or more for a big state (California), and it resumes. The OSM side is one download (California 1.2 GB) and a few minutes.

Every pull is resumable. Tile files go to `raw/<st>/<run-month>/osm/<tile>.json`, `osm_nearby/<tile>.json`, and `osm_water/<tile>.json`, per-point responses to `raw/<st>/<run-month>/<source>/<beach id>.json`, heights to `terrain/<beach id>.json` with the raster pieces in `terrain/rasters/`, each written atomically as soon as it arrives. A run is a month (UTC): anything already in this month's folder is never fetched again unless you pass `--force`, so a pull that dies or a tile that fails after its retries is resumed by running the same command again any day that month; in a later month pass `--run-month`. To write a month's tiles again after an extractor rule changes, run `pull --state XX --queue osm --force`. The build stamps the newest day in the run's status files as the run date. `run` refuses to build until every selected tile is present. A source that is unreachable (three failures in a row, or a failed download) is skipped with a note in `raw/<st>/<run-month>/_status/<source>.json` and in the manifest; it never stops the pull.

## Outputs

`raw/` and `dist/` are git-ignored. `raw` is a link to the network share; `RAW.md` has the macOS and Windows commands that make it, and the layout inside. `pack/` and `overrides/` are committed.

| Path | What |
|---|---|
| `pack/index.json` | One entry per state pack: path, beaches, primary, grid cells, pack hash, run date, cell record version. |
| `pack/us/<st>/beaches.json` | One record per beach, sorted by name, then id. A JSON array with one record per line, so git diffs stay readable. |
| `pack/us/<st>/beaches.csv` | The same records without `tags`, `blocks`, `nearby_counts`, `merged_from`, and `nws_grid` (bbox split into four columns, lists joined with `; `). |
| `pack/us/<st>/boundaries.json` | Simplified boundaries with their water edges, keyed by beach id, one beach per line. |
| `pack/us/<st>/grids.json` | Official grids keyed by beach id, one beach per line, the cells as a base64 rows blob. |
| `pack/us/<st>/nearby.json` | Nearby items keyed by beach id. |
| `pack/us/<st>/places.json`, `features.json`, `cameras.json` | What the app shows, derived from `nearby.json` at every build (`beachx_pack/appkinds.py`). `cameras.json` also takes the cameras in `overrides/cameras_added.json`. |
| `pack/world/beaches.json`, `manifest.json` | The world pack: a light row for the well-known beaches of every state built, rewritten by every build. |
| `pack/us/<st>/manifest.json` | Country, state, run date, pipeline version, `cell_record_version`, `pack_hash`, sources with URLs, licenses and attribution, the block table, tile ids, counts (including cells by volatility and overrides applied). No wall-clock time, so rebuilding the same inputs gives identical files. |
| `overrides/<st>.json` | Review corrections. See [Overrides](#overrides). |
| `dist/index.json`, `dist/us-<st>.pak` | The phone downloads. See [The db](#the-db). |

Size, 30 December 2026, photos inside (`.pak` / unpacked): California 49.1 / 85.9 MB; Hawaii 20.4 / 27.6; Ohio 1.57 / 6.49; Kansas 0.08 / 0.60; the world pack 9.62 / 10.35 for 1,252 beaches. A whole release is 218 MB. Photos are nearly all of it: without them California is 8.5 MB and Hawaii 1.7. The kept 3DEP raster pieces in `raw/` are about 280 MB for Hawaii.

### Coverage maps

`python3 -m beachx_pack map --state XX` draws `maps/<st>.svg`; `map --all` draws every state in `pack/index.json` plus any state with raw tiles but no pack yet. Each map shows the TIGER state outline, every tile the state's pull walks (faint blue: pulled in the latest raw month; grey, hatched and dashed: not yet pulled), and the pack's beaches as dots by tier (primary dark and large, minor light and small; hollow grey: no grid). The panel lists the run date, pack hash, tiers, water kinds, grid, terrain, and tide counts, tiles pulled N of M, and skipped sources. The output depends only on the pack and the raw tiles (same inputs, same bytes) and is committed so it renders on GitHub. Redraw after every build.

## Sources

| Source | Block | Endpoint | License | Attribution |
|---|---|---|---|---|
| OpenStreetMap via Geofabrik state extracts | geometry, nearby | `https://download.geofabrik.de/north-america/us/<slug>/<slug>-<YYMMDD>.osm.pbf` (md5 checked, at most 7 days old when pulled) | ODbL 1.0 | "© OpenStreetMap contributors" |
| NOAA CO-OPS tide prediction stations | stations | `https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=tidepredictions` | US public domain | NOAA CO-OPS |
| NOAA CO-OPS tidal datums | stations | `https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations/<id>/datums.json?units=metric` | US public domain | NOAA CO-OPS |
| NOAA NDBC station table | stations | `https://www.ndbc.noaa.gov/data/stations/station_table.txt` | US public domain | NOAA NDBC |
| NOAA NDBC standard meteorological data | stations | `https://www.ndbc.noaa.gov/data/historical/stdmet/<id>h<year>.txt.gz`, then `realtime2/<ID>.txt` | US public domain | NOAA NDBC |
| US Census Geocoder | places | `https://geocoding.geo.census.gov/geocoder/geographies/coordinates` (`benchmark=Public_AR_Current`, `vintage=Current_Current`) | US public domain | US Census Bureau |
| US Census Gazetteer, places (2025) | places | `https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2025_Gazetteer/2025_Gaz_place_national.zip` | US public domain | US Census Bureau |
| US Census ZIP Code Tabulation Areas (2020) | places | `https://www2.census.gov/geo/tiger/GENZ2020/shp/cb_2020_us_zcta520_500k.zip` (one download, 66.7 MB) | Public domain | US Census Bureau |
| Wikimedia Commons | photo | `https://commons.wikimedia.org/w/api.php`, and Wikidata for the picture on a beach's item | per photo: public domain, CC0, CC BY, or CC BY-SA, in `photo_license` | per photo: `photo_author`, `photo_license`, link to `photo_page_url` |
| Time zone table | places | built in (`sources/timezone.py`) | n/a | IANA zone names |
| USGS PAD-US 4.1 state downloads | land | ScienceBase item `6759abcfd34edfeb8710a004`, `PADUS4_1_State_<ST>_GDB_KMZ.zip`; it now needs a sign-in, so in practice: the PAD-US Public Access feature service, for the units near the beaches | US public domain | USGS Gap Analysis Project |
| NWS API | weather | `https://api.weather.gov/points/<lat>,<lng>` | US public domain | NOAA National Weather Service |
| Wikidata | wiki | `https://www.wikidata.org/w/api.php` (`wbgetentities`) | CC0 1.0 | Wikidata |
| Wikipedia | wiki | `https://<lang>.wikipedia.org/w/api.php` (`prop=extracts`, `exintro`, `explaintext`) | CC BY-SA 4.0 | Wikipedia contributors; each `description` carries `description_source_url` |
| USGS 3DEP bare-earth DEM | terrain | `https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer` (`exportImage`, `query`) | US public domain | U.S. Geological Survey, 3D Elevation Program |
| Artificial Reef Locations in Florida, FWC | underwater | `https://gis.myfwc.com/mapping/rest/services/Open_Data/Artificial_Reef_Locations_in_Florida/MapServer/12` | no formal licence stated; credit to FWC-FWRI requested; not for navigation | Florida Fish and Wildlife Conservation Commission (FWC-FWRI) |
| NOAA NCEI CUDEM, 1/9 arc-second | underwater | `https://gis.ngdc.noaa.gov/arcgis/rest/services/DEM_mosaics/DEM_all/ImageServer/identify` | US public domain | NOAA NCEI |
| NOAA NCCOS benthic habitats of the main Hawaiian Islands, 2007 | underwater | `https://gis.ngdc.noaa.gov/arcgis/rest/services/nccos/BenthicMapping_Hawaii_Dynamic/MapServer/10` | US government work, no licence stated; not for navigation | NOAA NCCOS |
| US Census TIGER/Line states (2024) | state assignment | `https://www2.census.gov/geo/tiger/TIGER2024/STATE/tl_2024_us_state.zip` | US public domain | US Census Bureau |

Nominatim is not used. Every request sends `User-Agent: BeachX.pack catalog, hello@apphaus.us`. Per-point sources run one request at a time with a short pause (Census and NWS 0.5 s, Wikipedia 0.5 s, CO-OPS 0.3 s, NDBC 0.5 s) and 3 tries with backoff. 3DEP gets one request at a time, a 1 s pause between clusters, and 5 tries with doubling backoff from 20 s. Wikidata sends `maxlag=5`. Whole files (PAD-US, TIGER, the Gazetteer) are downloaded once into `raw/downloads/` and kept.

Wikipedia text is CC BY-SA 4.0, which is share-alike. It sits in `description` with its license and source URL on every record; keep that attribution wherever the app shows it.

### Dropped

EPA BEACON (swimming advisories) was dropped on 20 October 2026. It is live advisory data, not catalog data, and EPA publishes no stable list of monitored beaches with coordinates to match against. The app can show advisories later as a live pull if a source appears. The per-point PAD-US feature service query was replaced by the state download.

### Tiles

A coastal state walks its hand-written tiles in `beachx_pack/tiles.py`, drawn from each state's coastal extent: roughly 2° by 2°, and 2° by 4° in Alaska (at 51–72° N that is about the same ground size); the Aleutians are split at the 180° meridian and the Northwestern Hawaiian Islands are not covered. There are 128 hand-written tiles: Hawaii 4, Atlantic 20, Gulf 13, Pacific 16, Great Lakes 20, Alaska 52, territories 3. A state with none of its own (an inland state such as Kansas) walks 2° tiles on even degrees over its TIGER/Line box, region `inland`, each clipped to the box grown by 0.03° (a little over the 2 km rule), so Kansas's 350 m north of 40° N is a thin strip, not a row of Nebraska. Tile ids keep the even-degree corner (`KS_36N_104W`). Tiles overlap in places; elements are deduplicated by OSM type and id, and beaches outside the state are left to that state's run.

A coastal state also walks inland tiles over the rest of its box in the table in `tiles.py`: the same even-degree tiles, region `inland` (2° by 4° in Alaska), each cut down to the box around what its coastal tiles leave uncovered, and dropped when they cover all of it. So southern Ohio (Buckeye Lake, Caesar Creek) and inland California are covered. The ids cannot meet a coastal tile's: coastal tiles sit on odd degrees or half degrees, and an inland tile on the same corner as an even-degree coastal tile lies wholly inside it and is dropped. Hawaii, Puerto Rico, and the Virgin Islands take none: their tiles hold every island. The inland tiles add 371 to the coastal states' 179 tile walks, most in Alaska (112) and Texas (53); `--tiles coastal` walks the coastal tiles alone. A box is a rectangle, so some inland tiles are a neighbour's ground or open Great Lakes water, and those beaches are left to their own state's run.

Tiles also reach into Canada, Mexico, the Bahamas, and the British Virgin Islands. Geofabrik's file stops just past the state line, so few foreign beaches arrive. The state a beach belongs to comes from TIGER/Line (below).

## Fields

Every field comes from a source or from a rule written here. Unknown is `null`, never a guess.

### geometry

| Field | Source or rule |
|---|---|
| `id` | `beach_osm_w<id>` for ways, `beach_osm_r<id>` for relations, `beach_osm_n<id>` for nodes; for a merged beach, its primary member's. Stable across pulls. |
| `osm_type`, `osm_id` | OSM element (the primary member of a merged beach) |
| `osm_ids` | every member, as `type/id`, primary first |
| `merged_from` | the other members of a merged beach: type, id, URL, version, timestamp, changeset, name, and every tag; `[]` otherwise |
| `osm_url`, `osm_edit_url` | `https://www.openstreetmap.org/<type>/<id>`, `https://www.openstreetmap.org/edit?<type>=<id>` |
| `osm_version`, `osm_timestamp`, `osm_changeset` | OSM metadata (`out meta`). The editor's user name and uid stay in `raw/` only. |
| `name` | `name` tag (on a merged beach, the first member that has one); an override can correct it |
| `display_name` | `name`, else "Unnamed stretch near <nearest_place>", else "Unnamed stretch" |
| `alt_names` | `alt_name` (split on `;`), `official_name`, `name:en`, and every other member's names, minus duplicates of `name`; `null` when empty |
| `latitude`, `longitude` | Nodes: the node. Ways and relations: the centre of the bounding box (of every member, for a merged beach). |
| `bbox` | `[south, west, north, east]` from the element's bounds; `null` for nodes |
| `area_m2` | Shoelace area of the unsimplified outer ring(s) minus inner rings, in the local frame below, around `latitude`/`longitude`; for a merged beach, the union, estimated on a lattice. `null` for nodes, open ways, and relations whose rings do not close. |
| `state`, `state_confidence`, `country` | See [State](#state). |
| `surface`, `access`, `fee`, `dog`, `wheelchair`, `operator` | the tag of the same name (gaps filled from other members) |
| `lifeguard` | `lifeguard` tag, else `supervised` |
| `nudist` | `nudism` tag |
| `website` | `website` tag, else `contact:website` |
| `wikipedia` | the tag, as is |
| `wikipedia_url` | `<lang>:<title>` becomes `https://<lang>.wikipedia.org/wiki/<title>` with spaces as underscores, percent-encoded; `null` without a language prefix |
| `wikidata`, `wikidata_url` | the tag when it is exactly one QID (else `null`; the raw value stays in `tags`), and `https://www.wikidata.org/wiki/<QID>` |
| `is_resort` | `leisure=beach_resort` on any member |
| `protected_area_hint` | `name` or `operator` contains (case-insensitive) one of: state park, state beach, state recreation area, state seashore, national park, national seashore, national lakeshore, national recreation area, national wildlife refuge, wildlife refuge, national monument, county park, regional park, recreation area, beach park, nature preserve, preserve, reserve, wildlife area, park service, parks and recreation, department of parks, department of natural resources, fish and wildlife; or the element is tagged `boundary=protected_area`, `boundary=national_park`, `leisure=nature_reserve`, or `leisure=park`. (`PROTECTED_WORDS` in `normalize.py`.) |
| `osm_tags_count` | number of OSM tags |
| `has_boundary`, `boundary_points`, `has_grid`, `cell_count` | see [Boundaries](#boundaries) and [Grids](#grids) |
| `water_kind` | `sea`, `lake`, or `river`: the kind of water the water edge meets (longest stretch), else of the nearest water within 500 m, else `null`. See [Water](#water). |
| `great_lakes` | `true` when that water is the Great Lakes shore: OSM `natural=coastline` in a Great Lakes tile, or water opening onto it (`water_kind` is then `lake`); `false` otherwise, including an inland lake inside a Great Lakes tile. Only a Great Lakes beach takes a Great Lakes buoy and its wave margin. |
| `water_source` | where that water came from: `coastline` (OSM `natural=coastline`), `area` (a water polygon), or `river_line` (a river, canal, or stream mapped only as a centre line, taken as a strip; see [Water](#water)); `null` when `water_kind` is. Like `water_kind`, the source of the longest stretch of water edge of that kind, else of the nearest water. |
| `water_edge_m` | length of the water edge, metres |
| `orientation` | how the grid's heading was found: `water`, `nearby_water`, `ambiguous_nearby`, `override`, or `outline` |
| `score`, `tier`, `seed_space` | see [Tiers](#tiers) |
| `override` | `null`, or what an override changed: `fields`, `reason`, `date`, and `osm_name` when the name was corrected |
| `tiles` | ids of the tiles the element came from (a beach whose tiles are re-pulled and that is no longer there is removed) |
| `last_pulled` | the geometry block's `pulled_at` |
| `tags` | the primary element's full raw OSM tag map, unchanged |

### Other blocks

| Field | Source or rule |
|---|---|
| `nearby_counts` | items within 300 m, by kind (only kinds with at least one) |
| `has_webcam`, `has_surf_spot` | at least one item of that kind |
| `has_camera` | a webcam with an address that is not known to look at something else, from OSM or `overrides/cameras_added.json` |
| `city`, `city_is_nearest` | `place`, else `nearest_place` when it is in the beach's own state |
| `postal_code` | the Census ZIP Code Tabulation Area (2020) holding the lookup point, else the nearest within 1 km |
| `sea_bearing_degrees` | the grid's heading plus 180°: the way you face looking over the water. `null` when `orientation` is `ambiguous_nearby` or `outline` |
| `photo_url`, `photo_page_url`, `photo_author`, `photo_license`, `photo_license_url`, `photo_source` | one free-licensed Commons photo and its credit (`beachx_pack/sources/commons.py` has the ranking) |
| `snorkel_reefs` | Florida's artificial reefs for snorkelling within 300 m, with depth, height, and date (`beachx_pack/sources/snorkelreefs.py`) |
| `spot_depths` | metres of water at mean sea level at each mapped snorkel or dive point, by OSM element (`spotdepth.py`) |
| `bottom` | `sand`, `mud`, `hard`, or `mixed` straight out from the beach, Hawaii only (`bottom.py`) |
| `tide_station_id`, `tide_station_name`, `tide_station_distance_km` | nearest NOAA CO-OPS tide prediction station (great-circle distance from `latitude`/`longitude`); `null` on a lake or river, and on a beach with no water within 500 m when the station is more than 100 km away |
| `tide_mhw_above_msl_m`, `tide_mhw_above_navd88_m`, `tide_hat_above_mhw_m` | mean high water above mean sea level and above NAVD 88, and the highest astronomical tide above mean high water, metres. Each comes from the tide station, or its reference station when it is subordinate; a difference neither publishes comes from the nearest station within 50 km that does (at most 10 asked); `null` when none does |
| `tide_datum_station_id`, `tide_navd88_station_id`, `tide_hat_station_id` | the station that gave mean sea level, NAVD 88, and HAT: the tide station, its reference station, or the neighbour that filled the gap |
| `wave_buoy_id`, `wave_buoy_name`, `wave_buoy_distance_km` | nearest NDBC station whose type contains "buoy", excluding DART, drifting, Atlas, and tsunami types. It may not report waves. `null` on a lake or river unless `great_lakes`, and on a beach with no water within 500 m when the buoy is more than 100 km away. |
| `wave_typical_m`, `wave_margin_m`, `wave_margin_source` | median WVHT over the last full year at the nearest buoy within 100 km that reports waves; the margin is half of it, 0.2 to 2.0 m; without one, 0.5 m on the sea and 0.3 m on a lake or river (`default`) |
| `county`, `county_fips` | Census geocoder `Counties` NAME and GEOID (5 digits) |
| `place`, `place_fips` | Census `Incorporated Places`, else `Census Designated Places`, NAME and GEOID (7 digits) |
| `census_state` | Census `States` STUSAB (kept as a field; it no longer changes `state`) |
| `timezone` | IANA zone from the built-in table. Splits: Florida west of -85.0 is America/Chicago (the Apalachicola River approximated by -85.0; Port St. Joe, Cape San Blas, and the St. Joseph Peninsula are, as far as we know, Eastern but fall west of it); Alaska west of -169.5 and south of 55° N, or east of 180°, is America/Adak (the Pribilofs and St. Lawrence Island stay America/Anchorage); Michigan's Menominee County shore (south of 46° N, west of -87.35) and Gogebic County shore (west of -89.36) are America/Menominee; Indiana's Lake Michigan shore (west of -86.52) is America/Chicago; Kansas west of -101.45 between 37.73 and 39.57° N and Texas west of -104.9 are America/Denver. Hawaii Pacific/Honolulu, PR America/Puerto_Rico, VI America/St_Thomas. |
| `nearest_place`, `nearest_place_km`, `nearest_place_state` | nearest Census incorporated place or CDP (Gazetteer internal point, LSAD suffix dropped) within 30 km |
| `public_access`, `land_manager_type`, `land_manager_name`, `designation`, `padus_unit_name` | PAD-US `Pub_Access` (OA, RA, XA, UK become Open, Restricted, Closed, Unknown), manager type and name and designation type (decoded from the state geodatabase's coded-value domains), and unit name, for Combined-layer units within 30 m of the lookup point. When several units match: Fee before Easement before Designation before Proclamation, then the smallest `GIS_Acres`. All null when no unit matches. |
| `nws_forecast_zone`, `nws_county_zone`, `nws_office`, `nws_grid` | NWS points: last path segment of `forecastZone` and `county`, `cwa`, and `{gridId, gridX, gridY}`. A 404 (no forecast at that point) gives nulls. |
| `wikidata_label`, `wikidata_sitelinks` | English label, number of sitelinks |
| `wikidata_is_beach` | `P31` includes beach (Q40080) or state beach (Q35800652) |
| `wikidata_is_park` | `P31` includes park, urban park, protected area, national park, nature reserve, state park, county park, regional park, National Seashore, National Recreation Area, state recreation area, National Wildlife Refuge, or marine protected area (QIDs in `sources/wikidata.py`) |
| `description`, `description_license`, `description_source_url` | first paragraph of the article's plain-text intro, "CC BY-SA 4.0", and the article URL (after redirects) |
| `terrain_source`, `terrain_project`, `terrain_flight_start`, `terrain_flight_end`, `terrain_resolution_m` | "USGS 3DEP", and the finest 3DEP catalog dataset under the lookup point: its name, flight start and end dates, and ground resolution |
| `terrain_datum` | `NAVD88`, or `LMSL` (local mean sea level) in Hawaii, Puerto Rico, the Virgin Islands, and the Pacific territories |
| `terrain_lowest_m` | height of the beach's lowest cell in `terrain_datum`; cell heights are 0.1 m steps above it |
| `terrain_water_m` | median height 15 m seaward of the water-edge vertices: the hydro-flattened water surface at the time of the flight |
| `datum_offset_m` | `terrain_lowest_m` minus mean high water in the same datum (the water surface on a lake or river): a cell is `height / 10 + datum_offset_m` metres above mean high water |
| `wet_limit_m` | metres above mean high water that count as wet: `tide_hat_above_mhw_m` plus `wave_margin_m` (the margin alone on a lake or river) |
| `tide_reference` | what mean high water was measured from: `MHW over NAVD88`, `MHW over MSL`, `MHW over the flattened sea`, `water surface at flight`, or `lowest cell`. NAVD 88 terrain without a NAVD 88 tie is never read against mean sea level: the offset, wet limit, and bands stay unknown |

Per-point lookups use a point inside the beach polygon (the middle of the widest inside span on a latitude line through the polygon), not the bounding-box centre, which can sit offshore. Nodes and open ways use `latitude`/`longitude`.

### State

A beach belongs to the state whose Census TIGER/Line 2024 polygon holds its lookup point (`state_confidence` `tiger`). TIGER/Line state polygons include coastal and territorial water out to three nautical miles, so a beach on the shore is inside its state. A beach in no state but within 2 km of the state being built belongs to it (`tiger_near`). Every other beach in the state's tiles is left to its own state's run and counted as `other_state` in the manifest. `country` is `US`, or `PR` / `VI` for those packs.

## Merging

Same sand mapped twice is one beach (`beachx_pack/merge.py`): two polygons when at least half of the smaller lies inside the larger (estimated on a lattice of about 400 points); a node, or an open way's middle vertex, inside a polygon; two same-named pins within 100 m. Members merge only when their names agree or one is unnamed, and an unnamed outline that touches two or more different names merges with none of them, so a long unnamed stretch with several named beach pins keeps every beach. The primary member (polygons first, then the largest, then named, then way before relation before node, then the lowest id) gives the beach its id, tags, and fields; gaps are filled from the others, and every member is listed in `osm_ids` and `merged_from`. Hawaii: 472 elements become 463 beaches (9 merges of 18 elements).

## Boundaries

For each way and multipolygon relation:

1. Build the outer ring(s) from `out geom` coordinates as `[lat, lng]` pairs. Relation members with role `inner` become holes; all other way members are outer. Pieces are joined end to end (reversing when needed). Pieces that never close are dropped.
2. Close each ring and drop duplicate consecutive points. A ring needs 3 distinct points.
3. Simplify with Douglas–Peucker in local metres at a 3 m tolerance. A closed ring is split at its first point and the point farthest from it, and each half is simplified. Coordinates are rounded to 7 decimals.

An open way (a beach drawn as a line) gets no boundary and no area; it is not closed artificially. Nodes have no boundary.

```json
{"beach_osm_w123": {"rings": [[[21.27, -157.82], ...]], "point_count": 42, "simplified_from": 310,
  "holes": [[[...]]], "parts": [{"rings": [0], "holes": []}, ...],
  "water_edge": [[[21.27, -157.82], [21.271, -157.821], ...]]}}
```

`holes` appears only when the beach has inner rings. `parts` appears only on a merged beach: which rings and holes belong to which member (rings may overlap; a point is on the beach when it is inside any member). `water_edge` is the polylines of the outline that meet the water (see [Water](#water)), `[]` when none does. Raw, unsimplified geometry stays in `raw/`.

The local frame uses the app's constants: `east = (lng - lng0) * 111320 * cos(lat0)`, `north = (lat - lat0) * 110540`.

## Water

The `osm_water` tile files hold every `natural=coastline` way, every water polygon (`natural=water`, `waterway=riverbank`, and the older `landuse=reservoir`), and every `waterway=river|stream|canal` way (a centre line) within 500 m of a beach, with full geometry (`beachx_pack/water.py`, `beachx_pack/shore.py`). The extractor measures the 500 m to the beach's lines (`beachx_pack/geofabrik.py`).

- **Kinds.** `sea`: the coastline, water tagged `water=lagoon|harbour|bay|cove|tidal_pool`, `salt=yes`, or `tidal=yes`, and any water polygon whose outline comes within 10 m of the coastline (it opens to the sea). `river`: `waterway=riverbank` and river-like `water=*`. `lake`: other water, including `landuse=reservoir`. Great Lakes coastline, and water within 10 m of it, is `lake` with `great_lakes` true; an inland lake in a Great Lakes tile is an ordinary `lake`. A lake or river beach has no tide station.
- **River centre lines.** A river, canal, or stream mapped only as a line (no area) is a strip of `river` water centred on it, as wide as its `width` tag in metres (`12`, `12 m`, `12m`; anything else is ignored), else 20 m for a river, 10 m for a canal, 5 m for a stream (`LINE_WIDTH_M` in `water.py`). A point within half the width of the line is in it; its banks are the line offset by half the width. A strip only fills in where there is no area: a line segment whose midpoint lies in a water polygon or on the coastline's water side is dropped, and a point in both is the polygon's or the sea's. A line never opens to the sea or a Great Lake: one ending at the coastline stays `river`. Such beaches carry `water_source` `river_line`. Water tiles pulled before 5 December 2026 have no lines and build as they did.
- **Which side is water** comes from the water itself: the OSM coastline keeps land on its left, a water polygon holds its water inside, and so does a river-line strip. Many OSM beaches are drawn seaward of the coastline (between high and low water), so the outline's own shape never decides it.
- **Water edge.** An outline segment is water edge when at least half of its sample points (every 2.5 m) lie within 10 m of a coastline or water outline, or in the water.
- **Orientation.** The water-side normals of the coastline and water outlines within 60 m of the beach, weighted by length, point to the water; the grid's +y is the opposite direction. Of a river-line strip's two banks only the one nearer the beach counts when it is at least half the width nearer (both count when the strip crosses the beach). Without water that close, or when the normals cancel, the direction from the beach's centre to the nearest water within 500 m stands in.
- **Water distance.** From each cell centre to the nearest coastline or water outline; 0 in the water or within one cell (5 m) of its edge.

## Grids

Grids are official, fixed, and computed here. The app registers a beach's grid as a Space on arrival and never generates cells. It takes the anchor, heading, cell size, and cell set exactly as given, and then only maps its own GPS and AR pose into that fixed frame to know which cell it is standing on and where to draw. A grid is shaped to the sand; it is never a bounding square.

For every beach with a boundary:

- `cell_size_m` = 5.
- `anchor` = the area-weighted centroid of the simplified outer ring(s), rounded to 7 decimals.
- `heading_degrees` = +y up the beach: the direction away from the water (see [Water](#water)), degrees clockwise from true north in [0, 360), rounded to 0.1°. +x runs along the shore, so a row is a band parallel to the water. With no water at all, +y is across the outline's long axis (its first principal axis plus 90°, folded into [0, 180)).
- Frame, with `h` the heading in radians and east/north from the anchor as above: `x = east*cos(h) - north*sin(h)`, `y = east*sin(h) + north*cos(h)`; inverse `east = x*cos(h) + y*sin(h)`, `north = -x*sin(h) + y*cos(h)`.
- A cell `(cx, cy) = (floor(x/5), floor(y/5))` is in the grid when its centre `(cx*5 + 2.5, cy*5 + 2.5)` lies inside an outer ring and outside every hole (ray casting, even-odd); on a merged beach, inside any member.
- The computation uses the rounded anchor, the rounded heading, and the rounded simplified rings, so the stored numbers reproduce the cell set exactly.

```json
{"beach_osm_w123": {"anchor": {"latitude": 21.2767, "longitude": -157.8278, "heading_degrees": 210.0},
  "cell_size_m": 5, "cell_count": 320, "x_min": -20, "x_max": 19, "y_min": -4, "y_max": 3,
  "cell_record_version": 1, "rows": "<base64>"}}
```

### Cell records

`rows` is the base64 of a little-endian blob: `[y int16, x0 int16, count uint16, count × record]` repeated, rows in ascending y, runs in ascending x0 (a row split by a hole has two runs). Each record is 8 bytes (`beachx_pack/cells.py`):

| Byte | Field | Meaning |
|---|---|---|
| 0–1 | `height` int16 | 0.1 m above the beach's lowest cell; -32768 unknown |
| 2–3 | `water` int16 | 0.1 m from the cell centre to the water; 0 in the water or within 5 m of it; clamped at 32767 (also: no water within 500 m) |
| 4 | `volatility` uint8 | 0 wash (below mean high water), 1 wet (up to `wet_limit_m` above it), 2 dry (above), 3 back (a dry cell rising at least 20° from the cell on its water side, and every dry cell above it in the same column: dune face, wall, cliff), 255 unknown (no terrain or no tidal datums) |
| 5 | `slope` uint8 | whole degrees to the steepest of the eight neighbours, 255 unknown |
| 6 | `flags` uint8 | bit 0 build (wet or dry, beach `surface` absent or `sand`, slope at most 10°, not edge), bit 1 edge (the boundary crosses the cell's square) |
| 7 | reserved | 0 |

A cell is `height / 10 + datum_offset_m` metres above mean high water, so the phone colours the tide per cell by comparing that with the next predicted high tide (CO-OPS, `datum=MHW`) plus `wave_margin_m`. `python3 -m beachx_pack show --state HI <beach id>` prints a beach's rows decoded; `tests/rows_fixture.json` keeps one small beach's rows as JSON beside its blob. No beach is skipped for size.

## Nearby

The `osm_nearby` tile files hold, each with its tags, version, and centre point:

| Kind | OSM |
|---|---|
| `webcam` | `man_made=surveillance` + `surveillance:type=webcam`, or any element with `contact:webcam`, `webcam`, or `url:webcam` |
| `lifeguard` | `emergency=lifeguard` |
| `surf_shop` | `shop=surf`, `amenity=surf_school`, or `sport=surfing` on something with a `shop` or `club` tag |
| `surf_spot` | other `sport=surfing` (also inside a `;` list), or a named `natural=reef` whose tags do not say it is something else |
| `food`, `shop`, `boat_ramp`, `kayak_launch`, `snorkel`, `dive`, `reef`, `rocky_shore`, `tide_pool`, `pier`, `volleyball` | the first that fits, by the rules in `beachx_pack/appkinds.py`; also listed in [docs/app-contract.md](docs/app-contract.md) |
| `parking`, `toilets`, `shower`, `drinking_water` | `amenity=` the same |

An item gets the first kind that matches in that order. The extractor keeps the items within 300 m of a beach's lines; the build then measures the exact distance in local metres from the item's point to the nearest boundary edge (0 inside the polygon), or, for nodes and open ways (which have no polygon), to the beach point, and attaches the item to every beach within 300 m.

`pack/us/<st>/nearby.json`, keyed by beach id, sorted by kind, distance, and id:

```json
{"kind": "webcam", "osm_type": "node", "osm_id": 1, "osm_url": "https://www.openstreetmap.org/node/1", "osm_version": 3,
 "name": "...", "latitude": 21.27, "longitude": -157.82, "distance_m": 41.5, "website": null,
 "webcam_url": "https://...", "tags": {...}}
```

`webcam_url` is the first of `contact:webcam`, `webcam`, `url:webcam` that starts with `http://` or `https://`. OSM webcam URLs are often the publisher's own page, which is what the app wants: it opens the publisher page and never embeds a stream it does not own.

## Tiers

Every number lives in the `SCORE` table in `beachx_pack/score.py`.

| Condition | Points |
|---|---|
| has a name | +3 |
| has a `wikipedia` or `wikidata` tag | +3 |
| `wikidata_sitelinks` ≥ 5 | +2 |
| `wikidata_sitelinks` ≥ 20 | +2 more |
| `area_m2` ≥ 50,000 | +2 |
| `area_m2` ≥ 200,000 | +1 more |
| protected: PAD-US found a unit and its public access is Open; when PAD-US has no unit, `protected_area_hint` | +1 |
| PAD-US unit whose designation contains "Preserve", "Park", "Seashore", or "Recreation" (any access) | +1 more |
| `lifeguard` tag = `yes` (not `seasonal`) | +1 |
| `is_resort` | +1 |
| within 300 m (nearby block): a lifeguard post +2, parking +1, toilets +1, a shower +1, a webcam +1 | capped at +4 for the group |

A name containing "beach", "shore", or "strand" gets no bonus and no penalty.

`primary` is score ≥ 8, `secondary` is 4 to 7, `minor` is below 4. Unnamed beaches are always `minor`. `seed_space` is `true` for primary beaches: the list the app creates named Spaces for.

The nearby and PAD-US signals let a well-known beach with thin OSM tags rise: in Hawaii, Hanauma Beach (no wiki tags, 14,000 m²) gets +4 from its lifeguard post, parking, and toilets.

PAD-US is looked up for every beach, so every named beach on open public land gets its protection points. That moved Hawaii from 56 to 83 primary beaches on 20 October 2026; Kailua, Big Beach, Hanauma, and Kamaole II are among those that rose.

The per-point blocks pick their beaches by tier before they run, so the tier used for that choice comes from the data available at that moment (for the first run, without PAD-US and Wikidata sitelinks). A named beach with a `wikidata` tag scores at least 6, so it is never left out of the Wikidata lookup.

## App JSON

`export --state XX --json PATH --tier T` writes `{"run_date", "attribution", "count", "beaches": [...]}` with, per beach: `id, name, latitude, longitude, state, tier, surface, access, lifeguard, seed_space, osm_type, osm_id, osm_url, osm_version, osm_timestamp, wikidata, wikipedia_url, timezone, tide_station_id, wave_buoy_id, county, place, public_access, land_manager_type, designation, nws_forecast_zone, nws_grid, description, display_name, water_kind, datum_offset_m, wet_limit_m, wave_margin_m`. `--boundaries`, `--grids`, and `--nearby` add `boundary`, `grid`, and `nearby` for the selected tier.

## Dart export

`python3 -m beachx_pack export --state HI --dart raw/PackBeaches.dart --tier primary` writes the app's seed shape. The app side wires it in later, next to `lib/src/catalog/starter_beaches.dart`:

```dart
// GENERATED by BeachX.pack (python3 -m beachx_pack export --dart). Do not edit.
// Data © OpenStreetMap contributors, ODbL-1.0. Pack run 2026-10-20.
import '../core/device_stamp.dart';
import '../models/beach.dart';

/// Catalog beaches from BeachX.pack. Missing rows are inserted. Existing rows stay.
abstract final class PackBeaches {
  static final stamp = DeviceStamp(
    deviceComputedAt: DateTime.utc(2026, 10, 20),
    deviceId: 'catalog',
    revision: 1,
    localOnly: false,
  );

  static List<Beach> beaches() {
    Beach beach(String id, String name, double latitude, double longitude) {
      return Beach(
        id: id,
        name: name,
        latitude: latitude,
        longitude: longitude,
        official: true,
        stamp: stamp,
      );
    }

    return [
      beach('beach_osm_w123', 'Waikiki Beach', 21.27670, -157.82780),
    ];
  }
}
```

## The db

`python3 -m beachx_pack dist --state HI` writes `dist/us-hi.pak` (`beachx_pack/dist.py`), the file the phone downloads and unpacks once. It is a tar compressed with xz, holding `us-hi.index` (JSON: what the pack is and the files in it), the beach photos, and `us-hi.db`, which the phone opens read-only:

| Table | Columns |
|---|---|
| `manifest` | one row: country, state, run date, pack hash, `cell_record_version`, `schema_version`, attribution, and the whole manifest as `json` |
| `beaches` | `id` (primary key), `name`, `display_name`, `latitude`, `longitude`, `state`, `country`, `tier`, `score`, `seed_space`, `surface`, `access`, `lifeguard`, `water_kind`, `water_source`, `orientation`, `area_m2`, `cell_count`, `timezone`, `tide_station_id`, `wave_buoy_id`, `datum_offset_m`, `wet_limit_m`, `wave_margin_m`, `osm_type`, `osm_id`, `osm_url`, `wikidata`, `wikipedia_url`, `description`, `description_source_url`, and the whole record as `json`; index `beaches_latitude_longitude` |
| `boundaries` | `beach_id`, `rings`, `holes`, `parts`, `water_edge` (JSON) |
| `grids` | `beach_id`, `anchor_latitude`, `anchor_longitude`, `heading_degrees`, `cell_size_m`, `cell_count`, `x_min`, `x_max`, `y_min`, `y_max`, `cell_record_version`, `rows` (the blob, as bytes) |
| `places`, `features`, `cameras` | see [docs/app-contract.md](docs/app-contract.md); index on `beach_id` |
| `nearby` | `beach_id`, `kind`, `osm_type`, `osm_id`, `name`, `latitude`, `longitude`, `distance_m`, `website`, `webcam_url`, `tags` (JSON); index on `beach_id` |

[docs/app-contract.md](docs/app-contract.md) is the contract the app builds its loader from. `dist` also writes `dist/world.pak` and the `world` entry in the index.

`dist/index.json` lists every state file with its path, sizes, sha256, pack hash, beach, grid, and cell counts, `cell_record_version`, `schema_version`, run date, and built date. The same pack gives the same bytes, so the sha256 changes only with the pack. `dist/` is git-ignored.

## Overrides

`overrides/<st>.json` holds corrections from the admin review map, keyed by beach id, applied at build (`beachx_pack/overrides.py`):

```json
{"beach_osm_w123": {"name": "Queen's Beach", "tier": "primary",
                    "water_edge": [[[21.27, -157.82], [21.27, -157.81]]],
                    "reason": "two beaches mapped as one", "date": "2026-10-20"}}
```

`reason` and `date` are required; `name`, `tier`, and `water_edge` are each optional, and the file is validated on load. A name is applied before scoring and the OSM name is kept in `override.osm_name`; a tier is applied after scoring and wins; a water edge replaces the detected one, turns +y away from it, and is what water distance is measured to. Ids that match no beach are listed in the manifest's `counts.overrides.unmatched` and printed by `build`. `overrides/hi.json` ships empty.

## Review before you commit

1. `python3 -m beachx_pack diff --state HI`. Large `removed` or `moved` counts usually mean a tile failed or a mapper restructured a beach. Open the changesets it prints.
2. `python3 -m beachx_pack stats --state HI`. Check the block table (every block you pulled shows today's date, nothing unexpected is `never run`, source notes make sense), the tier counts against the last manifest, water kinds and orientations, terrain and datum coverage, the volatility split, and `other_state` in the manifest.
3. Look at the top 25 (from `stats`) and a random 25:
   `python3 -c "import json,random; b=json.load(open('pack/us/hi/beaches.json')); [print(r['tier'], r['display_name'], r['osm_url']) for r in random.sample(b, 25)]"`.
4. Spot-check a few grids with `show`: +y should point away from the water (the water-0 cells in the lowest rows), heights should be plausible, and the volatility bands should run wash, wet, dry, back away from the water.
5. `BEACHX_TESTS=full python3 -m unittest`.
6. Commit `pack/` and any overrides and code changes. Do not commit `raw/` or `dist/`. The committed pack is also what the next build reuses.

## Tests

Two tiers. `python3 -m unittest` runs the quick tier only: a dozen contract checks that build nothing (the cell record layout, ids, score and tiers, block due dates, override validation, run months, publish URLs and notes), in milliseconds. `BEACHX_TESTS=full python3 -m unittest` (PowerShell: `$env:BEACHX_TESTS='full'`) runs every test; run it before committing a pack or code. A new test is `@full` (`from tests import full`) unless it is a fast check of a contract the phone or the pipeline depends on. The full tier runs offline on fixture snippets: tiles (hand-written and generated), state polygons and the shapefile reader, ids and links, score and tier thresholds, the ring builder, the simplifier, grids (heading across the long axis without water, holes, merged unions), merging (same sand, adjacent beaches, names that disagree, an unnamed stretch with several named pins), the water edge and orientation (a beach on the coastline, a beach drawn seaward of it, a lake, no water), the cell record and rows blob (byte layout, round trip, and `tests/rows_fixture.json`), volatility bands, back cells, slope and flags, the GeoTIFF reader (plain, deflate, LZW), PAD-US KML and lookup, the Gazetteer and generated names, a second build that reuses every shape and writes a byte-identical `beaches.json`, a block carried forward with its old date, block cadence and `--due`, time zones, the NDBC parser, nearest-station search, Census and NWS field extraction, overrides (validation, name, tier, water edge, and restoring the OSM name), the SQLite export (tables, index, blob, identical bytes on a rebuild), publishing (what a release holds, free tags, refusing an uncommitted or unpushed pack), diff categories, nearby and water asked by box (cells, widened boxes, the rewritten query, the count check, the merge, resuming a tile part by part), and tidal datum gaps filled from the nearest station.
