"""Two tiers. Quick runs by default: `python3 -m unittest`. Full adds every other test:
`BEACHX_TESTS=full python3 -m unittest` (PowerShell: `$env:BEACHX_TESTS='full'`).

Quick is a handful of contract checks that need no pack build (the cell record layout,
ids, scoring, block due dates, override validation, run months, publish URLs). Everything
that builds a pack, walks tiles, or reads fixtures from disk is `@full`.
"""

import os
import unittest

FULL = os.environ.get("BEACHX_TESTS", "").lower() == "full"
full = unittest.skipUnless(FULL, "full tier: set BEACHX_TESTS=full")
