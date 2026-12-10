# CLAUDE.md

Standing rules for any coding session in this repository. Read this first, then `docs/PLAN.md` for phases, architecture and open questions.

## What this is

A free, non-commercial Valorant esports data site, VCT first. A student side project: no ads, no paywall, no betting, no monetization of any kind. Both GRID's and Riot's terms require it to stay non-commercial.

The goal is to be the best place to see how pro Valorant rosters change over time: player and team pages, current contracts, a free-agent board, a roster simulator, a roster-history and teammate graph, and how roster stability relates to results.

## Data sources

Only these, all free. Do not add any other source without asking the owner first.

1. **Riot Global Contract Database (GCD).** A published Google Sheet with tabs AMERICAS, CN, EMEA, PACIFIC. It is edited in place and holds the current state only, so contract history comes only from our own stored snapshots.
2. **GRID Open Access.** Central Data and Series State GraphQL APIs. Use them for series, games and rounds, and to derive roster stints from series participation. Check what Open Access actually covers before assuming a field, tournament or tier exists.
3. **Curated transfers.** Hand-logged from official team announcements. Every transfer has a source link.

Ruled out:

- No scraping of any site whose terms forbid it.
- No X/Twitter scraping.
- VLR.gg only for private prototyping on a local machine. VLR-derived data is never committed as published data, never shown on the site, and never mixed into production tables.
- Liquipedia's API is Enterprise-only. Do not plan around it.

## Data rules

- **Every record stores `source` and `fetched_at`.** No exceptions, including derived and curated rows (curated rows use the announcement URL as their source and the time they were logged).
- **Raw data is stored untouched.** Raw responses and snapshots are kept exactly as fetched. Normalization and derived tables must be rebuildable from raw data alone. Never edit raw data to fix a problem; fix the normalizer.
- **Our own IDs.** Players and teams get our own stable IDs. Each source has its own mapping table (for example GCD handle to player ID, GRID player ID to player ID, GRID team ID to team ID). Never use a source's ID as our primary key.
- **Handles only.** Never publish legal names anywhere: pages, APIs, exports, images, logs that ship, or commits. Do not store legal names unless a concrete feature needs them. The GCD contains legal first and family names; drop those columns when normalizing. If the raw GCD snapshot must keep them to stay untouched, the raw store stays private and is never committed to the repo or served.
- **Say what's missing.** If a source lacks a field or coverage, say so in code comments, docs or the UI. Never guess, mock or fabricate data to fill the gap, and never ship placeholder data as if it were real.

## Ingestion rules

- Cache responses and rate-limit every source. Never hit a source more often than needed (the GCD changes rarely; daily is the most it needs).
- Respect each source's documented rate limits. Back off on errors instead of retrying in a tight loop.
- Fetch one GCD tab at a time.
- Secrets live in environment variables only, for example `GRID_API_KEY`. Never commit an API key, token or `.env` file, and never print a key in logs or test output.

## Branding and legal

- No Riot logos, game logos, agent art or other Riot trademarks in the site's branding or assets.
- The site shows Riot's required fan-content notice (under Riot's "Legal Jibber Jabber" policy) and credits GRID as a data source. Check the current required wording before shipping.
- Riot can revoke fan-content permission at any time. Do not build anything that would break that permission.

## Scope

Current phases are in `docs/PLAN.md`. Build only the current phase.

Deferred, do not build yet:

- Team, map or roster "setup cards" (broadcast-style position diagrams)
- Lineup content and other content assets
- Collegiate and lower-tier coverage
- Round search with VOD timestamp jumps
- Community features (looking-for-team boards, comments, accounts), because of moderation and minors' safety

## Working style

- Propose before starting large pieces of work. Keep each change small enough to finish.
- Treat anything marked UNVERIFIED in `docs/PLAN.md` as unknown until it is tested. When a test answers a question, update the plan with what was found and the date.
- Don't commit generated or raw data dumps to the repo unless the plan says to.
