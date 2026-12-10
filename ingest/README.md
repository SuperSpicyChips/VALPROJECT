# Ingest

## `gcd_snapshot.py`: Global Contract Database snapshots

Downloads the published CSV export of each GCD tab (AMERICAS, CN, EMEA, PACIFIC), one tab at a time, and stores a snapshot whenever a tab has changed. Python 3.10+, standard library only.

```
python ingest/gcd_snapshot.py --out <private folder outside this repo>
```

Or set `GCD_SNAPSHOT_DIR` instead of passing `--out`. Options: `--tab EMEA` (repeatable) to fetch only some tabs, `--force` to ignore the 20-hour minimum between fetches.

**The output contains legal names.** Keep it in a private location. The script refuses to write inside this repository, and `.gitignore` blocks `*.csv` and `/data/` as a second guard.

### What gets stored

```
<out>/gcd/fetch_log.jsonl                  one line per tab per run, changed or not
<out>/gcd/<TAB>/<fetched_at>.csv           the tab, only when it changed
<out>/gcd/<TAB>/<fetched_at>.meta.json     source, source_url, fetched_at, sha256, ...
```

Every log line and meta file has `source` (`riot_gcd`), `source_url`, `fetched_at` (UTC), the sheet's own "Last Update" value, a row count and the SHA-256 of the stored file.

The stored CSV is the export exactly as fetched, cell for cell, with one exception: the **Team Contact Information** column (team staff names and emails) is dropped before anything is written. Nothing else is cleaned up; normalizing happens later, from these files.

### Politeness

- At most one fetch per tab per 20 hours unless `--force`.
- 5 seconds between tabs.
- On a network error, HTTP 429 or 5xx: wait 30 s, then 120 s, then give up for this run. Other 4xx errors are not retried.
- If the response is not CSV or the header row has changed, nothing is stored and the run exits with code 1. Update `EXPECTED_COLUMNS` after checking what changed (a new column might hold personal data).

### Tests

```
python -m unittest discover -s tests
```
