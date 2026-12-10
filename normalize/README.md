# Normalize

## `gcd_contracts.py`: current contracts, handles only

Reads the private GCD snapshots and writes, into the same private folder:

```
mappings/gcd_players.csv     our player ID (p0001) <-> GCD handle
mappings/gcd_teams.csv       our team ID (t0001)   <-> GCD league + team name
normalized/contracts.json    current contracts, handles only; the site reads this
```

```
python normalize/gcd_contracts.py --data <private data folder>
```

The daily Action in `SuperSpicyChips/valproject-data` runs it right after the
snapshot and commits the results there.

- **No legal names.** Columns are read by name from an allow-list that leaves
  out the legal name columns. `web/scripts/fetch-data.mjs` also rejects any
  unexpected key before the site builds.
- **Our own IDs.** Every stored snapshot is replayed oldest first and only new
  handles or teams get a new ID, so deleting `mappings/` and rerunning gives the
  same IDs. Handles match case-insensitively.
- **No guessing.** An unknown role, status, residency or end-date format, or
  the same handle twice, stops the run with an error. Add the new value to the
  tables at the top of the script after checking what it means.
- **Fixing a rename by hand.** A handle change or team rename shows up as a new
  ID. To merge, add a row to the mapping file with the old ID and the new key.

What the GCD cannot tell us: who is a free agent (it lists signed people only),
exact end dates (year only), or anything before our first snapshot on
2026-12-10.

Tests: `python -m unittest discover -s tests`
