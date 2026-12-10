"""Snapshot Riot's VALORANT Champions Tour Global Contract Database (GCD).

The GCD is a published Google Sheet that Riot edits in place. It only shows the
current state, so contract history exists only in the snapshots this script
stores. Run it at most once a day.

What it does, per tab (AMERICAS, CN, EMEA, PACIFIC), one tab at a time:

1. Download the tab's published CSV export.
2. Check that it really is the GCD CSV (content type and header row).
3. Drop the "Team Contact Information" column (team staff names and emails).
   This is the one deliberate deviation from "raw data is stored untouched":
   we do not need that column, so we never store it. Every other cell is kept
   exactly as fetched, including the "Last Update:" row above the header and
   the empty divider rows between teams.
4. If the result differs from the last stored snapshot of that tab, write it
   to <out>/gcd/<TAB>/<fetched_at>.csv with a .meta.json file beside it.
5. Append one line per fetch to <out>/gcd/fetch_log.jsonl, changed or not, so
   we can tell "unchanged on this date" apart from "not checked on this date".

PRIVACY: the stored snapshots still contain players' legal names. They must
never be committed to the public code repository or served by the site. The
script refuses to write inside this repository for that reason.

Python 3.10+, standard library only.

Usage:
    python ingest/gcd_snapshot.py --out <private data folder>
    (or set GCD_SNAPSHOT_DIR instead of --out)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

SOURCE = "riot_gcd"

PUBLISHED_ID = (
    "2PACX-1vRmmWiBmMMD43m5VtZq54nKlmj0ZtythsA1qCpegwx-iRptx2HEsG0T3cQlG1r2AIiKxBWnaurJZQ9Q"
)
CSV_URL = "https://docs.google.com/spreadsheets/d/e/" + PUBLISHED_ID + "/pub?output=csv&gid={gid}"

# Tab name -> gid, read from the published sheet's tab list on 2026-12-10.
TABS: dict[str, str] = {
    "AMERICAS": "1856086064",
    "CN": "1474170664",
    "EMEA": "0",
    "PACIFIC": "1819901194",
}

# Header row as seen on all four tabs on 2026-12-10.
EXPECTED_COLUMNS = [
    "League",
    "Team",
    "Official Tournament Handle",
    "Role",
    "Legal First Name",
    "Legal Family Name",
    "End Date (Month Day, Year)",
    "Resident Status",
    "Roster Status",
    "Team Tag",
    "Team Contact Information",
]
DROPPED_COLUMNS = ["Team Contact Information"]

USER_AGENT = "valproject-gcd-snapshot/0.1 (free non-commercial fan project)"
SECONDS_BETWEEN_TABS = 5
RETRY_WAITS = (30, 120)  # seconds to wait before the 2nd and 3rd attempt
DEFAULT_MIN_INTERVAL_HOURS = 20
REQUEST_TIMEOUT = 60

REPO_ROOT = Path(__file__).resolve().parent.parent


class SnapshotError(Exception):
    """A tab could not be fetched or did not look like the GCD."""


@dataclass
class Fetched:
    status: int
    content_type: str
    body: bytes


def utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(ts: datetime) -> str:
    return ts.strftime("%Y-%m-%dT%H:%M:%SZ")


def file_stamp(ts: datetime) -> str:
    # No colons, so the names are valid on Windows too.
    return ts.strftime("%Y-%m-%dT%H%M%SZ")


# --------------------------------------------------------------------------
# Fetching
# --------------------------------------------------------------------------


def http_get(url: str) -> Fetched:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        return Fetched(
            status=resp.status,
            content_type=resp.headers.get("Content-Type", ""),
            body=resp.read(),
        )


def fetch_with_backoff(url: str, get=http_get, sleep=time.sleep) -> Fetched:
    """Fetch once, retrying only on network errors and 5xx/429, with long waits."""
    last_error: Exception | None = None
    for attempt in range(len(RETRY_WAITS) + 1):
        if attempt:
            sleep(RETRY_WAITS[attempt - 1])
        try:
            return get(url)
        except urllib.error.HTTPError as e:
            last_error = e
            if e.code != 429 and e.code < 500:
                break  # 4xx other than 429 will not fix itself; don't retry.
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            last_error = e
    raise SnapshotError(f"fetch failed: {describe_error(last_error)}")


def describe_error(e: Exception | None) -> str:
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, urllib.error.URLError):
        return f"network error ({e.reason})"
    return type(e).__name__ if e else "unknown error"


# --------------------------------------------------------------------------
# Parsing and the one column we drop
# --------------------------------------------------------------------------


@dataclass
class Prepared:
    body: bytes  # what we store
    sheet_last_update: str | None  # raw "Last Update:" value, DD/MM/YYYY as shown
    data_rows: int  # rows below the header, including empty divider rows


def prepare(raw: bytes, content_type: str) -> Prepared:
    """Validate a fetched tab and drop the columns we never store."""
    if not content_type.lower().startswith("text/csv"):
        # Google serves an HTML page when something is wrong (moved, unpublished,
        # sign-in wall). Never store that as a snapshot.
        raise SnapshotError(f"unexpected content type {content_type!r}")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        raise SnapshotError("body is not UTF-8") from e

    rows = list(csv.reader(io.StringIO(text, newline="")))
    header_index = next(
        (i for i, r in enumerate(rows) if "Official Tournament Handle" in [c.strip() for c in r]),
        None,
    )
    if header_index is None:
        raise SnapshotError("header row not found")
    header = [c.strip() for c in rows[header_index]]
    if header != EXPECTED_COLUMNS:
        # Fail loudly rather than guess: a renamed or new column could hold
        # personal data we have not agreed to store. Update EXPECTED_COLUMNS
        # (and DROPPED_COLUMNS if needed) after looking at the change.
        missing = [c for c in EXPECTED_COLUMNS if c not in header]
        extra = [c for c in header if c not in EXPECTED_COLUMNS]
        raise SnapshotError(f"header changed: missing={missing} extra={extra}")

    drop = sorted((header.index(c) for c in DROPPED_COLUMNS), reverse=True)
    kept = []
    for r in rows:
        r = list(r)
        for i in drop:
            if i < len(r):
                del r[i]
        kept.append(r)

    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\r\n").writerows(kept)
    body = out.getvalue()
    if not text.endswith(("\n", "\r")) and body.endswith("\r\n"):
        body = body[:-2]  # Google's export has no trailing newline; keep it that way.

    last_update = None
    for r in rows[:header_index]:
        if r and r[0].strip().lower().startswith("last update") and len(r) > 1:
            last_update = r[1].strip() or None

    return Prepared(
        body=body.encode("utf-8"),
        sheet_last_update=last_update,
        data_rows=len(rows) - header_index - 1,
    )


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------


def check_out_dir(out: Path) -> Path:
    out = out.expanduser().resolve()
    if out == REPO_ROOT or REPO_ROOT in out.parents:
        raise SystemExit(
            f"Refusing to write snapshots inside the code repository ({REPO_ROOT}). "
            "They contain legal names; use a private folder outside it."
        )
    return out


def read_log(log_path: Path) -> list[dict]:
    if not log_path.exists():
        return []
    entries = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            entries.append(json.loads(line))
    return entries


def last_ok(entries: list[dict], tab: str) -> dict | None:
    ok = [e for e in entries if e.get("tab") == tab and e.get("ok")]
    return ok[-1] if ok else None


def append_log(log_path: Path, entry: dict) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def snapshot_tab(
    out: Path,
    tab: str,
    gid: str,
    entries: list[dict],
    now: datetime,
    get=http_get,
    sleep=time.sleep,
) -> dict:
    """Fetch one tab and store it if it changed. Returns the log entry."""
    url = CSV_URL.format(gid=gid)
    entry: dict = {
        "source": SOURCE,
        "source_url": url,
        "tab": tab,
        "gid": gid,
        "fetched_at": iso(now),
        "dropped_columns": DROPPED_COLUMNS,
    }
    try:
        fetched = fetch_with_backoff(url, get=get, sleep=sleep)
        prepared = prepare(fetched.body, fetched.content_type)
    except SnapshotError as e:
        entry.update(ok=False, error=str(e))
        return entry

    digest = hashlib.sha256(prepared.body).hexdigest()
    previous = last_ok(entries, tab)
    changed = previous is None or previous.get("sha256") != digest

    if changed:
        rel = Path("gcd") / tab / f"{file_stamp(now)}.csv"
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(prepared.body)
        stored = rel.as_posix()
    else:
        stored = previous["stored_file"]

    entry.update(
        ok=True,
        http_status=fetched.status,
        content_type=fetched.content_type,
        sheet_last_update=prepared.sheet_last_update,
        data_rows=prepared.data_rows,
        bytes=len(prepared.body),
        sha256=digest,
        changed=changed,
        stored_file=stored,
    )
    if changed:
        meta_path = (out / stored).with_suffix(".meta.json")
        meta_path.write_text(
            json.dumps(entry, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    return entry


def run(
    out: Path,
    tabs: list[str],
    force: bool,
    min_interval_hours: float,
    get=http_get,
    sleep=time.sleep,
    clock=utc_now,
) -> int:
    log_path = out / "gcd" / "fetch_log.jsonl"
    entries = read_log(log_path)
    failures = 0
    fetched_any = False

    for tab in tabs:
        previous = last_ok(entries, tab)
        if previous and not force:
            age = clock() - datetime.fromisoformat(previous["fetched_at"].replace("Z", "+00:00"))
            if age < timedelta(hours=min_interval_hours):
                print(f"{tab}: skipped, last fetched {previous['fetched_at']} (use --force to override)")
                continue

        if fetched_any:
            sleep(SECONDS_BETWEEN_TABS)  # one tab at a time, with a pause between
        fetched_any = True

        entry = snapshot_tab(out, tab, TABS[tab], entries, clock(), get=get, sleep=sleep)
        append_log(log_path, entry)
        entries.append(entry)

        # Never print row contents: they include legal names.
        if entry["ok"]:
            state = "changed, stored" if entry["changed"] else "unchanged"
            print(
                f"{tab}: {state}; sheet last update {entry['sheet_last_update']}; "
                f"{entry['data_rows']} rows; sha256 {entry['sha256'][:12]}"
            )
        else:
            failures += 1
            print(f"{tab}: FAILED: {entry['error']}", file=sys.stderr)

    return 1 if failures else 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument(
        "--out",
        default=os.environ.get("GCD_SNAPSHOT_DIR"),
        help="Private folder for snapshots, outside this repo (or set GCD_SNAPSHOT_DIR).",
    )
    p.add_argument("--tab", action="append", choices=list(TABS), help="Only this tab (repeatable).")
    p.add_argument(
        "--force",
        action="store_true",
        help=f"Fetch even if the tab was fetched in the last {DEFAULT_MIN_INTERVAL_HOURS} hours.",
    )
    p.add_argument("--min-interval-hours", type=float, default=DEFAULT_MIN_INTERVAL_HOURS)
    args = p.parse_args(argv)
    if not args.out:
        p.error("set --out or GCD_SNAPSHOT_DIR")
    out = check_out_dir(Path(args.out))
    return run(out, args.tab or list(TABS), args.force, args.min_interval_hours)


if __name__ == "__main__":
    sys.exit(main())
