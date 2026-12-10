"""Turn stored GCD snapshots into a handles-only contracts file for the site.

Input: the private data folder that `ingest/gcd_snapshot.py` writes to
(`gcd/fetch_log.jsonl` and `gcd/<TAB>/<fetched_at>.csv`).

Output, written into that same private folder:

    mappings/gcd_players.csv     our player ID <-> GCD handle
    mappings/gcd_teams.csv       our team ID   <-> GCD league + team name
    normalized/contracts.json    current contracts, handles only

PRIVACY: the snapshots contain legal names. This script reads columns by name
from a fixed allow-list (KEPT_COLUMNS) and never reads the legal name columns,
so nothing it writes can contain them. contracts.json is the only file the
public site is allowed to read.

IDs: players and teams get our own IDs (p0001, t0001), never a GCD value.
The mapping tables are the memory of which handle got which ID, so they are
kept and committed. To assign IDs, every stored snapshot is replayed in time
order and only keys never seen before get a new ID, so rebuilding from the
snapshots alone gives the same IDs as long as nobody edited the mappings.

What the GCD cannot tell us (say so on the site, don't guess):
- Only signed players are listed, so it cannot tell who is a free agent.
- A handle change looks like a new player. Fix by hand: add a row to
  mappings/gcd_players.csv with the old player_id and the new handle key.
- Same for a team rename, in mappings/gcd_teams.csv.
- End dates are a year only. CN writes "2027 Season End"; we keep the year.
- Each tab has its own "Last Update" date. CN's can be months old.

Python 3.10+, standard library only.

Usage:
    python normalize/gcd_contracts.py --data <private data folder>
    (or set GCD_SNAPSHOT_DIR instead of --data)
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import unicodedata
from pathlib import Path

SOURCE = "riot_gcd"
TABS = ["AMERICAS", "CN", "EMEA", "PACIFIC"]

# The only columns this script ever reads. Legal First Name and Legal Family
# Name are deliberately absent.
COL_LEAGUE = "League"
COL_TEAM = "Team"
COL_HANDLE = "Official Tournament Handle"
COL_ROLE = "Role"
COL_END = "End Date (Month Day, Year)"
COL_RESIDENT = "Resident Status"
COL_STATUS = "Roster Status"
COL_TAG = "Team Tag"
KEPT_COLUMNS = [COL_LEAGUE, COL_TEAM, COL_HANDLE, COL_ROLE, COL_END, COL_RESIDENT, COL_STATUS, COL_TAG]

# Raw value -> our value. Values seen on 2026-12-10. An unknown value stops the
# run instead of being guessed: look at it, then add it here.
ROLES = {
    "PLAYER": "player",
    "ACTIVE PLAYER": "player",  # CN
    "RESERVE PLAYER": "player",  # CN; Roster Status says Reserve
    "HEAD COACH": "head_coach",
    "ASSISTANT COACH": "assistant_coach",  # CN only
}
RESIDENCY = {
    "RESIDENT": "resident",
    "NON-RESIDENT": "non_resident",
    "NON-RESIDENT-": "non_resident",  # AMERICAS typo
    "/": None,  # CN, EMEA: not stated (seen on coaches)
    "": None,
}
ROSTER_STATUS = {
    "ACTIVE": "active",
    "RESERVE": "reserve",
    "STAFF": "staff",
    "INELIGIBLE": "ineligible",
    "INELIGIBLE(LOAN)": "ineligible_loan",
    "": None,  # EMEA: one coach row left blank on 2026-12-10
}

PLAYER_MAP_COLUMNS = ["player_id", "gcd_handle_key", "gcd_handle", "source", "first_seen_at"]
TEAM_MAP_COLUMNS = ["team_id", "gcd_team_key", "league", "gcd_team", "source", "first_seen_at"]

REPO_ROOT = Path(__file__).resolve().parent.parent


class NormalizeError(Exception):
    """The snapshot holds something we don't know how to read. Never guess."""


# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------


def clean(value: str) -> str:
    return unicodedata.normalize("NFC", value).strip()


def handle_key(handle: str) -> str:
    """Two handles that differ only in case are the same player."""
    return clean(handle).casefold()


def team_key(league: str, team: str) -> str:
    return f"{clean(league).upper()}|{clean(team).casefold()}"


def parse_end_year(raw: str) -> int | None:
    value = clean(raw)
    if not value:
        return None
    year = value.removesuffix("Season End").strip()
    if len(year) == 4 and year.isdigit():
        return int(year)
    raise NormalizeError(f"unknown end date format {raw!r}")


def lookup(table: dict, raw: str, what: str):
    key = clean(raw).upper()
    if key not in table:
        raise NormalizeError(f"unknown {what} {raw!r}; add it to the table in this script")
    return table[key]


# --------------------------------------------------------------------------
# Reading snapshots
# --------------------------------------------------------------------------


def read_rows(csv_text: str) -> list[dict[str, str]]:
    """Rows below the header, as {column: value} for KEPT_COLUMNS only."""
    rows = list(csv.reader(io.StringIO(csv_text, newline="")))
    header_index = next(
        (i for i, r in enumerate(rows) if COL_HANDLE in [c.strip() for c in r]), None
    )
    if header_index is None:
        raise NormalizeError("header row not found")
    header = [c.strip() for c in rows[header_index]]
    missing = [c for c in KEPT_COLUMNS if c not in header]
    if missing:
        raise NormalizeError(f"columns missing: {missing}")
    index = {c: header.index(c) for c in KEPT_COLUMNS}

    out = []
    for r in rows[header_index + 1 :]:
        out.append({c: (r[i] if i < len(r) else "") for c, i in index.items()})
    return out


def contract_rows(csv_text: str, tab: str) -> list[dict]:
    """Normalized rows for people with a handle. Empty slots are skipped."""
    out = []
    for row in read_rows(csv_text):
        handle = clean(row[COL_HANDLE])
        if not handle:
            # Divider rows, empty roster slots, and a coach slot with no name.
            continue
        league = clean(row[COL_LEAGUE]) or tab
        team = clean(row[COL_TEAM])
        if not team:
            raise NormalizeError(f"{tab}: a row with a handle has no team")
        out.append(
            {
                "handle": handle,
                "league": league,
                "team": team,
                "team_tag": clean(row[COL_TAG]) or None,
                "role": lookup(ROLES, row[COL_ROLE], "role"),
                "end_year": parse_end_year(row[COL_END]),
                "residency": lookup(RESIDENCY, row[COL_RESIDENT], "resident status"),
                "roster_status": lookup(ROSTER_STATUS, row[COL_STATUS], "roster status"),
            }
        )
    seen: dict[str, str] = {}
    for c in out:
        k = handle_key(c["handle"])
        if k in seen:
            # Two people with the same handle would share one ID. Stop and
            # decide by hand rather than merge two players.
            raise NormalizeError(f"{tab}: handle {c['handle']!r} appears twice")
        seen[k] = c["team"]
    return out


def read_log(data: Path) -> list[dict]:
    path = data / "gcd" / "fetch_log.jsonl"
    if not path.exists():
        raise NormalizeError(f"no fetch log at {path}")
    entries = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            entries.append(json.loads(line))
    return entries


def stored_snapshots(entries: list[dict]) -> list[dict]:
    """One log entry per stored file (the fetch that stored it), oldest first."""
    stored = [e for e in entries if e.get("ok") and e.get("changed") and e.get("tab") in TABS]
    return sorted(stored, key=lambda e: (e["fetched_at"], e["tab"]))


def latest_ok(entries: list[dict], tab: str) -> dict | None:
    ok = [e for e in entries if e.get("tab") == tab and e.get("ok")]
    return max(ok, key=lambda e: e["fetched_at"]) if ok else None


# --------------------------------------------------------------------------
# Mapping tables (our IDs)
# --------------------------------------------------------------------------


class IdMap:
    def __init__(self, path: Path, columns: list[str], id_col: str, key_col: str, prefix: str):
        self.path, self.columns, self.id_col, self.key_col, self.prefix = (
            path, columns, id_col, key_col, prefix,
        )
        self.rows: list[dict] = []
        if path.exists():
            with path.open(encoding="utf-8", newline="") as f:
                self.rows = list(csv.DictReader(f))
        self.by_key = {r[key_col]: r[id_col] for r in self.rows}
        numbers = [int(r[id_col][len(prefix):]) for r in self.rows]
        self.next_number = max(numbers, default=0) + 1

    def get_or_add(self, key: str, extra: dict) -> str:
        if key in self.by_key:
            return self.by_key[key]
        new_id = f"{self.prefix}{self.next_number:04d}"
        self.next_number += 1
        self.rows.append({self.id_col: new_id, self.key_col: key, **extra})
        self.by_key[key] = new_id
        return new_id

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=self.columns, lineterminator="\n")
            w.writeheader()
            w.writerows(self.rows)


def assign_ids(data: Path, snapshots: list[dict], players: IdMap, teams: IdMap) -> None:
    for entry in snapshots:
        text = (data / entry["stored_file"]).read_text(encoding="utf-8")
        for c in contract_rows(text, entry["tab"]):
            players.get_or_add(
                handle_key(c["handle"]),
                {"gcd_handle": c["handle"], "source": SOURCE, "first_seen_at": entry["fetched_at"]},
            )
            teams.get_or_add(
                team_key(c["league"], c["team"]),
                {
                    "league": c["league"],
                    "gcd_team": c["team"],
                    "source": SOURCE,
                    "first_seen_at": entry["fetched_at"],
                },
            )


# --------------------------------------------------------------------------
# Building contracts.json
# --------------------------------------------------------------------------


def build(data: Path) -> dict:
    entries = read_log(data)
    players = IdMap(data / "mappings" / "gcd_players.csv", PLAYER_MAP_COLUMNS, "player_id", "gcd_handle_key", "p")
    teams = IdMap(data / "mappings" / "gcd_teams.csv", TEAM_MAP_COLUMNS, "team_id", "gcd_team_key", "t")
    assign_ids(data, stored_snapshots(entries), players, teams)

    leagues, team_out, player_out, contracts = [], {}, {}, []
    for tab in TABS:
        last = latest_ok(entries, tab)
        if last is None:
            # Say it's missing; the site shows the region as having no data.
            leagues.append({"league": tab, "available": False})
            continue
        stored = last["stored_file"]
        meta = json.loads((data / stored).with_suffix(".meta.json").read_text(encoding="utf-8"))
        # Every record carries source and fetched_at (the last time we fetched
        # this tab and confirmed this content). The URL is on the league entry.
        provenance = {"source": SOURCE, "fetched_at": last["fetched_at"]}
        leagues.append(
            {
                "league": tab,
                "available": True,
                # Riot's own "Last Update" date on the tab, DD/MM/YYYY as shown.
                "sheet_last_update": last.get("sheet_last_update"),
                # When this exact content was first fetched.
                "content_since": meta["fetched_at"],
                "source_url": last["source_url"],
                **provenance,
            }
        )
        for c in contract_rows((data / stored).read_text(encoding="utf-8"), tab):
            pid = players.by_key[handle_key(c["handle"])]
            if pid in player_out:
                # Same handle in two regions: maybe two people. Decide by hand.
                raise NormalizeError(f"{tab}: handle {c['handle']!r} is also listed in another region")
            tid = teams.by_key[team_key(c["league"], c["team"])]
            player_out[pid] = {"id": pid, "handle": c["handle"], **provenance}
            team_out[tid] = {
                "id": tid,
                "name": c["team"],
                "tag": c["team_tag"],
                "league": c["league"],
                **provenance,
            }
            contracts.append(
                {
                    "player_id": pid,
                    "team_id": tid,
                    "league": c["league"],
                    "role": c["role"],
                    "end_year": c["end_year"],
                    "residency": c["residency"],
                    "roster_status": c["roster_status"],
                    **provenance,
                }
            )

    players.save()
    teams.save()
    return {
        "about": (
            "Current VCT contracts from Riot's Global Contract Database. Handles only. "
            "Lists signed players and staff; it does not list free agents."
        ),
        "leagues": leagues,
        "teams": sorted(team_out.values(), key=lambda t: t["id"]),
        "players": sorted(player_out.values(), key=lambda p: p["id"]),
        "contracts": contracts,
    }


def check_data_dir(data: Path) -> Path:
    data = data.expanduser().resolve()
    if data == REPO_ROOT or REPO_ROOT in data.parents:
        raise SystemExit(
            f"Refusing to use a data folder inside the code repository ({REPO_ROOT}). "
            "Snapshots contain legal names; keep them in the private data folder."
        )
    return data


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument(
        "--data",
        default=os.environ.get("GCD_SNAPSHOT_DIR"),
        help="Private data folder holding gcd/ (or set GCD_SNAPSHOT_DIR).",
    )
    args = p.parse_args(argv)
    if not args.data:
        p.error("set --data or GCD_SNAPSHOT_DIR")
    data = check_data_dir(Path(args.data))
    try:
        result = build(data)
    except NormalizeError as e:
        print(f"FAILED: {e}", file=sys.stderr)
        return 1
    out = data / "normalized" / "contracts.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    # Counts only; never print row contents.
    print(
        f"wrote {out.relative_to(data)}: {len(result['teams'])} teams, "
        f"{len(result['players'])} people, {len(result['contracts'])} contracts"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
