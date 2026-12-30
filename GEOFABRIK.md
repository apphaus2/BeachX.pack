# Geofabrik route

Status, 29 December 2026: this is the only way the pack gets OSM data. The Overpass code is deleted and the queue is `pull --queue osm`. What follows is the plan and its record as written on 7 December, when both routes existed.

Status, 7 December 2026: built and checked on Hawaii (see **Hawaii, 7 December 2026** below); Kansas, California, and Ohio passed on 7 December too (see below); making it the default is step 6. It replaces the Overpass queue's three queries (`osm`, `osm_nearby`, `osm_water`) with one download per state from Geofabrik, filtered on this machine with `osmium`. Nothing after the Overpass queue changes. Sky chose osmium over a pure-Python reader on 7 December: minutes per state instead of hours, at the cost of one program to install per machine.

Since 29 December 2026 the extractor is version 2: it also keeps food, beach shops, slipways, put-ins, reefs, bare rock, piers, and courts, and `--snapshot YYMMDD` reads a snapshot already on the share without downloading.

## Why

overpass-api.de has failed on and off since October and has answered every query with an instant 502 since early December, for other projects too. It also refuses default User-Agents with 406 since mid-November. The mirrors are stale (openstreetmap.fr about 12 days, kumi.systems months) or broken. Missing today: 3 California water tiles, 1 Kansas, 3 Hawaii, and in Ohio 7 water, 2 beach, and 5 nearby tiles. The national pull would need thousands more queries from the same server.

Geofabrik publishes every US state as an `.osm.pbf` file, refreshed daily, with dated snapshots. One download per state per month, filtered locally, has no rate limit, no overload, and no stale-server check to fail.

## What Geofabrik gives

- **Files.** `https://download.geofabrik.de/north-america/us/<slug>/<slug>-<YYMMDD>.osm.pbf` (dated) or `<slug>-latest.osm.pbf`, each with a `.md5`, and a `<slug>.poly` clipping boundary. 50 states, DC, Puerto Rico, and the US Virgin Islands. Sizes: Hawaii 26.5 MB, Kansas 113 MB, Ohio 314 MB, California 1.2 GB; all 53 together about 11.5 GB.
- **Border objects are whole.** "The Osmium extract function that we use keeps ways and multipolygon relations that cross an extract border complete." So a Lake Erie multipolygon or a river crossing a state line arrives with all its nodes.
- **Metadata.** Version and timestamp stay; user, uid, and changeset are removed from the public files (since May 2018). The record's `osm_changeset` becomes null for beaches pulled this way.
- **Not stated on Geofabrik's pages:** whether `natural=coastline` ways are in the state files. Step 2 checks Hawaii's file before anything else is built.

## osmium

`osmium-tool` (libosmium's command line) filters an `.osm.pbf` by tag and by area in C++.

- **This Windows machine:** none installed. WSL's Ubuntu 24.04 has the official package, version 1.16.0: `wsl -d Ubuntu-24.04 -- sudo apt install -y osmium-tool` (needs Sky's sudo password). The pipeline calls `wsl -d Ubuntu-24.04 osmium` here.
- **The Mac:** `brew install osmium-tool`; the pipeline calls `osmium`.
- **Paths.** `raw` is a network share WSL cannot see, so the pipeline streams every file through osmium's stdin and stdout (`osmium ... - -F pbf -f opl -o -`), never handing it a path.
- **Finding it.** `BEACHX_OSMIUM` names the command when set; otherwise `osmium` on the PATH, then WSL on Windows. `pull` fails at once with the install line when none answers `osmium --version`.

## Design

1. **Download once per snapshot.** A run fetches the newest dated snapshot into `raw/downloads/geofabrik/<YYMMDD>/<slug>-<YYMMDD>.osm.pbf`, checks its `.md5`, and keeps it until the month's build is done, so a resumed run reads the same data. The header's replication timestamp replaces the stale-server check: refuse a snapshot older than 7 days. Older snapshots are deleted once their filtered files exist; the share never holds more than one full set (about 11.5 GB).
2. **Filter in two osmium passes, then finish in Python.**
   - Pass 1, beaches: `osmium tags-filter` keeps `nwr/natural=beach` and `nwr/leisure=beach_resort` with the nodes their ways and relations need, written as OPL (one object a line: id, version, timestamp, tags, coordinates or node refs or members).
   - Python reads the beaches and writes a GeoJSON MultiPolygon of every beach's box grown by 500 m, the same boxes the Overpass parts use today.
   - Pass 2, the surroundings: `osmium extract --polygon <boxes> --strategy smart` cuts the state down to those boxes, keeping crossing ways and multipolygons whole, and `osmium tags-filter` keeps the water (coastline, water areas, riverbanks, reservoirs, river lines) and the nearby filters (webcams, surf spots and shops, lifeguards, parking, toilets, showers, drinking water). The polygon goes through a temporary file in the scratch directory, which WSL can read under `/mnt/`.
   - Both results are saved beside the snapshot as `<slug>.beaches.opl.gz` and `<slug>.near.opl.gz`, a few MB each. Re-running the tile step needs no osmium.
3. **Write the same tile files the Overpass queue writes.** For every tile of the state, Python applies each query's rule to the filtered objects and writes `raw/<st>/<month>/osm|osm_nearby|osm_water/<tile>.json` in Overpass's JSON shape (`out meta geom` for beaches and water, `out center` for nearby):
   - beaches: `natural=beach` or `leisure=beach_resort` with geometry in the tile's box;
   - water: coastline, water areas, riverbanks, reservoirs, and river lines within 500 m of a beach in the tile;
   - nearby: the nearby filters within 300 m of a beach.
   `normalize`, `build`, `dist`, and the maps read these files unchanged. Each payload records `endpoint: geofabrik:<slug>-<YYMMDD>.osm.pbf` and `query` as an extractor version, so `--force` re-extracts exactly when the rules change, as it re-asks Overpass cells today.
4. **State membership from TIGER, not Overpass areas.** Overpass answered "which of these beaches lie in Ohio" with its area database. The extractor builds the same `beachx_area` markers by testing each beach's lookup point against `raw/downloads/tiger/tl_2024_us_state.zip` (read with `states.read_shp`). TIGER state polygons reach into the Great Lakes and coastal water, so a beach on the shore falls in its state. A point in no US polygon is foreign, as Overpass's country area made it. The Waikiki canary becomes a test.
5. **A state reads only its own file.** Overpass tiles crossed state lines (Ohio's `PA_41N_81W`, `MI_41N_85W`) and brought back the neighbour's beaches, which the build then dropped as `other_state`. A Geofabrik file is clipped to a buffer around its state, so it holds every beach in the state and the water just across the line. Tiles that reach beyond the buffer simply find nothing there. Each of the 53 files is filtered once per snapshot. The buffer's width is not published: step 5 measures the distance from Ohio's TIGER outline to its `.poly`, which must exceed the 500 m water reach, and reads the neighbour's file only if it does not.
6. **Overpass is gone** (29 December 2026). It was first kept as an option for a single-tile fix; Sky dropped it.

## Steps

1. Done 7 December 2026. **Install osmium** in WSL here (1.16.0); on the Mac with brew when it pulls.
2. Done. **Look at Hawaii's file.** Coastline is included (642 ways), with versions and timestamps. Downloaded 7 December 2026: `hawaii-261206.osm.pbf`, 27.8 MB, md5 checked. Count beaches, coastline ways, water areas, river lines, and nearby items with osmium; confirm version and timestamp are present and coastline is included. If coastline is missing, add `osmdata.openstreetmap.de` coastline lines (also a download) before going further.
3. Done: `beachx_pack/geofabrik.py`, `pull --via geofabrik`, `tests/test_geofabrik.py`. **The osmium wrapper and the extractor to tile files**, with the TIGER markers. Unit tests on small OPL fixtures, no osmium needed: in box, within 500 m, within 300 m, a crossing multipolygon, a foreign point. One full-tier test runs osmium on a tiny `.osm.pbf` made by `osmium cat` from an OPL fixture, skipped when osmium is absent.
4. Done, see above. **Hawaii against its Overpass pull.** Extract Hawaii into a new month folder and build it. Every element id in October's Overpass tiles should be in the extract's tiles, except edits made since; the built pack should keep its 463 beaches, tiers, water kinds, and stations. Write down every difference and its cause.
5. Done 7 December 2026, see below. **Kansas, then California, then Ohio.** Kansas checks inland tiles and reservoirs, California the big file and the speed, Ohio the Great Lakes and the border buffer. Ohio's Lake Erie beaches should come out `great_lakes`, with 45xxx buoys and no tide station, which is NEXT.md step 12's test.
6. Done 29 December 2026, and further: Geofabrik is the only route. **Make Geofabrik the default**, update `RAW.md`, `DECISIONS.md`, `README.md`, and NEXT.md step 13 (the national pull becomes 53 downloads and 53 filters instead of thousands of queries).

## Hawaii, 7 December 2026

`pull --state HI --queue overpass --via geofabrik --run-month 2026-12` took 38 s, 7 s of it osmium, against hours from Overpass. Against October's Overpass tiles:

- **Beaches:** identical, 474 of 474 element ids in every tile, with the same state markers.
- **Water:** the same but for edits since October (5 ponds deleted, a few new), and one tile where the December Overpass re-pull returned 33 more: `subbox.py` asks for widened, merged boxes around the beaches, wider than 500 m, while the extractor keeps exactly what lies within 500 m. The build reads only water within 500 m, so nothing is lost.
- **Nearby:** the same but for edits since October (8 items deleted, 2 retagged `disused:amenity`, a few new) and one parking lot exactly 300 m away.
- **Built pack:** the same 463 beaches, water kinds, and water sources. Two beaches rose to primary on amenities mapped since October (Hookipa Park Beach a shower, Kōkī Beach a toilet). 215 shapes were recomputed, mostly for river lines Overpass never returned for three of the four tiles, and their 68 grids need terrain pulled again before the pack is committed. `osm_changeset` is null, as Geofabrik strips it; nothing else in a record changes.

The sources queue for `2026-12` then re-measured terrain for the 68 new grids from rasters already on disk, and the pack was rebuilt and committed: no grid without terrain, no tide station or wiki entry lost.

## Decisions for Sky

- **TIGER for state lines.** TIGER is the Census's own boundary and already on the share; OSM's admin areas, which Overpass used, can differ near water. Beaches near a state line may change state, and step 4 lists them.
- **Downloads.** About 1.65 GB for Hawaii, Kansas, California, and Ohio, then about 11.5 GB a month for the national run, all on the share.

## Kansas and California, 7 December 2026

One background run pulled both from their 6 December snapshots, then ran the sources queue and built. Kansas took 4 minutes, California 33.

- **Kansas:** every beach and field as in the committed pack, plus one beach mapped on 21 November. The two neighbour elements Overpass tiles brought back are not in Kansas's file, as step 5 of the design expects.
- **California:** inland tiles were walked for the first time (20 of 38 tiles held a beach), adding 176 beaches, 135 on lakes and rivers. Six October beaches are gone: four were merged into polygons mapped since, two were deleted or retagged in OSM. 80 grids changed size, mostly coastline beaches; 13 were redrawn in OSM. One inland beach near Auburn now has a river and so no tide station (it had borrowed one 55 km away). Out-of-state elements fell from 128 to 9.
- **A bug found on Ohio:** a beach whose terrain was measured for an earlier grid but that has no grid now was sent to be measured again and crashed the build. `assemble._terrain` now skips beaches without a grid (`tests/test_assemble_terrain.py`).

## Ohio, 7 December 2026

All 9 tiles in 11 minutes, replacing the partial Overpass pull: 684 beaches (63 more, none lost), every one with water but 9, no unknown cells.

- **Great Lakes:** the first build flagged none. Ohio's file has no `natural=coastline` at all: OSM maps the Great Lakes as water multipolygons (Lake Erie is relation 4039900), and the 5 December rule looked only for coastline. The rule now takes the five lakes' polygons by Wikidata id or name, and the polygons within 10 m of them (DECISIONS.md). Then 292 Lake Erie beaches came out `great_lakes`, all with 45xxx buoys and no tide station: NEXT.md step 12's test. Hawaii, Kansas, and California rebuilt under the new derive key with no beach changed.
- **Border buffer:** Geofabrik's `ohio.poly` (181 points) comes within 500 m of 11 beaches, the nearest 172 m, by the Michigan line and on the Ohio River at Steubenville. Ways and multipolygons crossing the edge are whole, so the Ohio River and the Michigan lakes were found; only water lying wholly across the line within 500 m could be missed. If that matters, filter the neighbour's file for those beaches' boxes.
