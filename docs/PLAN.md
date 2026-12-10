# Plan

Last updated: 2026-12-10. Standing rules are in `/CLAUDE.md`. Anything marked **UNVERIFIED** is unknown until tested; when a test answers it, record the result and the date here.

## Goal

A free, non-commercial Valorant esports data site, VCT first. By the next VCT offseason, anyone can open the site and see where every pro player is, their contract status, who they have played with, and whether stable rosters win more.

The raw data mostly exists elsewhere (VLR.gg, Liquipedia, TheSpike, bo3.gg, rib.gg, Sheep Esports and others). What sets this site apart is the lens: contracts and roster history over time, stability vs. results, the free-agent board, the roster simulator and a clean teammate graph.

## Phases

### Phase 0: sources and snapshots

| Step | Status |
| --- | --- |
| Get GRID Open Access | Done (2026-12-10). Key is kept in the `GRID_API_KEY` environment variable, never in the repo. |
| GRID test 1: Central Data, list Valorant tournaments; note tiers covered and earliest dates | Next |
| GRID test 2: Series State, one past VCT series down to round segments; record every field returned | Next |
| GRID test 3: File Download list endpoint for that series; does an Open Access key get the events file or a permissions error? | Next |
| Open the GCD CSV export, one tab at a time, and confirm the full header row | Done (2026-12-10). See the GCD section below. |
| Start scheduled GCD snapshots (daily at most) | Running (2026-12-10). `ingest/gcd_snapshot.py` runs daily at 03:05 UTC (9:05 PM Houston in winter, 10:05 PM in summer) from a GitHub Action in the private repo `SuperSpicyChips/valproject-data`, which also stores the snapshots. First snapshot of all four tabs taken 2026-12-10. |
| Decide whether the code is open source | Decided 2026-12-10: open source. This repo is public; data stays in the private data repo. |

Phase 0 is done when the three GRID tests are written up here, the GCD columns are confirmed, and snapshots are running.

### Phase 1: pages, contracts, free agents, simulator

Slice 1 (started 2026-12-10): team and player pages from current GCD contracts.

| Step | Status |
| --- | --- |
| `normalize/gcd_contracts.py`: latest snapshots to a handles-only `contracts.json`, plus our player/team ID mapping tables. Runs in the data repo's daily Action. | In review |
| `web/`: Next.js 16 static site, layout with Riot's notice, home page with data freshness, teams list | In review |
| Team page `/teams/[id]` | Warick (see `web/ASSIGNMENTS.md`) |
| Player page `/players/[id]` | Warick |
| Deploy to Vercel Hobby at `valproject.vercel.app`, rebuilt by a deploy hook when data changes | Warick, steps in `web/README.md` |

Later in Phase 1:

- Player pages and team pages (slice 1 above).
- Current contracts from the latest GCD snapshot.
- Free-agent board. The GCD lists signed people only, so it cannot say who is a free agent; this needs GRID participation or curated transfers.
- Roster simulator. Verify Riot's current roster construction rules first (roster size, import limits, contract and registration rules) and cite the source.

### Phase 2: roster history

- Roster stints derived from GRID series participation, combined with GCD snapshots and curated transfers.
- Roster-history graph per team.
- Teammate network per player.

### Phase 3: analytics

- Roster stability vs. results.
- Economy analytics, only if GRID round data actually supports it (see test 2).

### Deferred (do not build yet)

Setup cards, lineup content, collegiate and lower tiers, round search with VOD jumps, community features.

## Architecture

1. **Ingest.** One scheduled job per source. Store raw data untouched, each record with `source` and `fetched_at`. Cache and rate-limit.
2. **Normalize.** Map every source record to our own player and team IDs through per-source mapping tables (GCD handle, GRID player ID, GRID team ID). Drop legal names here.
3. **Store.** For now, JSON files in the private data repo (slice 1 needs nothing more). Postgres later, when GRID data and history need queries. Planned tables: `players`, `teams`, `roster_stints`, `contract_snapshots`, `transfers`, `series`, `games`, `rounds`, plus the mapping tables and raw-data tables.
4. **Derive.** Roster stints and stability metrics, rebuildable from raw data at any time.
5. **Web app.** Next.js, built ahead of time as a static export (`output: "export"`), so any static host can serve it. Hosting: Vercel Hobby (decided 2026-12-10). Shareable images and embeds later.

Because every record carries `source`, any one source can be swapped out without rebuilding the others.

## Data sources

### Riot Global Contract Database (GCD)

- Published Google Sheet, "VALORANT Champions Tour Global Contract Database".
- URL: https://docs.google.com/spreadsheets/d/e/2PACX-1vRmmWiBmMMD43m5VtZq54nKlmj0ZtythsA1qCpegwx-iRptx2HEsG0T3cQlG1r2AIiKxBWnaurJZQ9Q/pubhtml#gid=1819901194
- Tabs: AMERICAS, CN, EMEA, PACIFIC.
- CSV export works for every tab (checked 2026-12-10): `https://docs.google.com/spreadsheets/d/e/<published id>/pub?output=csv&gid=<gid>`. It redirects to a `googleusercontent.com` host, returns `text/csv; charset=utf-8`, sends `Cache-Control: private, max-age=300`, and has no ETag or Last-Modified (so no conditional requests).
- Tab gids: AMERICAS `1856086064`, CN `1474170664`, EMEA `0`, PACIFIC `1819901194`.
- Row 1 is `Last Update:,<DD/MM/YYYY>`. Each tab has its own date. On 2026-12-10: AMERICAS 05/12/2026, CN 02/07/2026, EMEA 07/12/2026, PACIFIC 16/11/2026. CN's is months old, so CN data may be stale.
- Row 2 is the header, identical on all four tabs: League, Team, Official Tournament Handle, Role, Legal First Name, Legal Family Name, End Date (Month Day, Year), Resident Status, Roster Status, Team Tag, Team Contact Information.
- Team Contact Information holds team staff names and emails. We do not need it, so the snapshot script drops it before storing. This is the one deliberate exception to "raw data is stored untouched".
- Layout: each team is a block of rows (players, empty slots that have only League, Team and Team Tag filled, then a HEAD COACH row), separated by fully empty rows. The CSV has no trailing newline. Only the header row uses quotes.
- Quirks the normalizer must handle (seen 2026-12-10):
  - End Date is a year only (`2027`), despite the header. CN writes `2027 Season End`.
  - Role: `PLAYER` and `HEAD COACH` on AMERICAS, EMEA and PACIFIC. CN uses `ACTIVE PLAYER`, `RESERVE PLAYER`, `HEAD COACH` and `ASSISTANT COACH`.
  - Roster Status: `Active`, `Reserve`, `Staff`; also `STAFF` (PACIFIC), `Ineligible` and `Ineligible(Loan)` (EMEA).
  - Resident Status: `Resident`, `Non-Resident`; also `Non-Resident-` (AMERICAS), `RESIDENT` / `NON-RESIDENT` (CN), and `/` (CN, EMEA).
- Current state only, no history. Contracts appear only after league approval.
- Contains legal names. Never publish them; drop them when normalizing.
- The HTML view renders as a canvas, so text scraping fails.

### GRID Open Access

- Free, non-commercial program. Covers LoL and VCT. Live data is delayed about 5 minutes.
- GraphQL, authenticated with an `x-api-key` header (value from `GRID_API_KEY`).
- Endpoints:
  - Central Data: `https://api-op.grid.gg/central-data/graphql` (players, teams, titles, tournaments, series; no roster or lineup support yet)
  - Series State: `https://api-op.grid.gg/live-data-feed/series-state/graphql` (series, games, segments/rounds with buy phase nested, teams, players; end-of-series state stays available for past series)
  - Statistics Feed: `https://api-op.grid.gg/statistics-feed/graphql` (aggregates only; some filters may need permissions Open Access lacks)
- Series Events API is not in Open Access.
- File Download API (`https://api.grid.gg/file-download/list/{seriesId}`) is on the commercial host.
- Docs: https://docs.grid.gg/public/documentation/api-documentation/getting-started/overview

### Curated transfers

- Hand-logged from official team announcements, each with a source link. Roughly 100+ moves per offseason.

### Ruled out or limited

- Liquipedia API: Enterprise-only.
- VLR.gg: terms bar commercial exploitation without written permission. Private prototyping only, never published.
- X/Twitter: scraping violates terms; the official API is paid. Skipped.

## Open questions (UNVERIFIED)

GCD:

- Answered 2026-12-10: the CSV export works on all tabs; header row and gids are recorded above.
- How reliably can team blocks be parsed (divider rows, empty slots, HEAD COACH rows)? Answer when the normalizer is written.
- Answered 2026-12-10: raw snapshots live in the private repo `SuperSpicyChips/valproject-data`, never in this public repo, and the daily job is a GitHub Action there.

GRID:

- Which Valorant tournaments and tiers does Open Access cover, and how far back?
- What are the rate limits?
- Which round fields exist in Series State: buy type, plant site, agents, timestamps, economy values?
- Do Open Access keys work on the File Download API?
- Which Statistics Feed filters (`timeWindow`, `tournamentIds`) are allowed?
- What attribution and publishing terms apply to GRID-derived data on a public site?

Site and legal:

- Answered 2026-12-10 (https://www.riotgames.com/en/legal): "<Project> was created under Riot Games' "Legal Jibber Jabber" policy using assets owned by Riot Games. Riot Games does not endorse or sponsor this project." Shown conspicuously; it's in the site footer. Riot also forbids its trademarks in domain names.
- GRID's required attribution wording, before GRID data first appears on the site.
- Riot's current VCT roster construction rules (for the simulator).

Decisions:

- Answered 2026-12-10: open source.
- Ingestion language and where the scheduled jobs run. The GCD script is Python (standard library only); this is not yet a decision for the other jobs.
- Web app hosting answered 2026-12-10: Vercel Hobby, static export so we can move hosts. Postgres hosting still open.
