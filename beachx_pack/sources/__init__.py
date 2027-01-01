"""Enrichment sources. Each module exposes:

NAME, BLOCK, FIELDS, SOURCE (manifest entry with URL and license),
pull(raw_dir, records, opts, log) -> status dict   (fetch into raw/<st>/<run-month>/<NAME>/)
fresh(raw_dir, records) -> {beach id: fields}       (only beaches this run covers)
"""

from __future__ import annotations

from .common import targets  # noqa: F401  (re-exported)
from . import (bottom, buoys, census, commons, datums, gazetteer, nws, padus, snorkelreefs,
               spotdepth, terrain, tides, timezone, waves, wikidata, wikipedia, zcta)

MODULES = {m.NAME: m for m in (tides, buoys, datums, waves, census, timezone, gazetteer, zcta,
                               padus, nws, wikidata, wikipedia, commons, snorkelreefs, spotdepth,
                               bottom, terrain)}
ORDER = tuple(MODULES)

