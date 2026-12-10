"""Tests for ingest/gcd_snapshot.py. No network: HTTP is faked.

The fixture below is made up. It copies the shape of the real export (a
"Last Update:" row, the header, team blocks, empty divider rows, no trailing
newline) but every name and value in it is fake.
"""

import json
import sys
import tempfile
import unittest
import urllib.error
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "ingest"))

import gcd_snapshot as g  # noqa: E402

HEADER = (
    'League,Team,Official Tournament Handle,Role,Legal First Name,Legal Family Name,'
    '"End Date (Month Day, Year)",Resident Status,Roster Status,Team Tag,Team Contact Information'
)
FIXTURE = "\r\n".join(
    [
        "Last Update:,05/12/2026,,,,,,,,,",
        HEADER,
        "TESTLEAGUE,TEAM ONE,handleA,PLAYER,FAKEFIRST,FAKELAST,2027,Resident,Active,T1,Fake Manager <fake@example.invalid>",
        "TESTLEAGUE,TEAM ONE,,,,,,,,T1,Fake Manager <fake@example.invalid>",
        "TESTLEAGUE,TEAM ONE,handleB,HEAD COACH,FAKEFIRST,FAKELAST,2028,Non-Resident,Staff,T1,Fake Manager <fake@example.invalid>",
        ",,,,,,,,,,",
        "TESTLEAGUE,TEAM TWO,handleC,PLAYER,FAKEFIRST,FAKELAST,2027 Season End,Resident,Reserve,T2,Other Fake <other@example.invalid>",
    ]
).encode("utf-8")


def fake_get(body=FIXTURE, content_type="text/csv; charset=utf-8"):
    calls = []

    def get(url):
        calls.append(url)
        return g.Fetched(status=200, content_type=content_type, body=body)

    get.calls = calls
    return get


class Clock:
    def __init__(self, start):
        self.now = start

    def __call__(self):
        return self.now


class PrepareTests(unittest.TestCase):
    def test_drops_contact_column_and_keeps_everything_else(self):
        p = g.prepare(FIXTURE, "text/csv; charset=utf-8")
        text = p.body.decode("utf-8")
        self.assertNotIn("example.invalid", text)
        self.assertNotIn("Team Contact Information", text)
        lines = text.split("\r\n")
        self.assertEqual(lines[0], "Last Update:,05/12/2026,,,,,,,,")
        self.assertEqual(lines[1], HEADER.rsplit(",", 1)[0])  # quoting kept as Google writes it
        self.assertEqual(
            lines[2], "TESTLEAGUE,TEAM ONE,handleA,PLAYER,FAKEFIRST,FAKELAST,2027,Resident,Active,T1"
        )
        self.assertEqual(lines[5], ",,,,,,,,,")  # divider row kept
        self.assertFalse(text.endswith("\n"))  # no trailing newline, like the source
        self.assertEqual(p.sheet_last_update, "05/12/2026")
        self.assertEqual(p.data_rows, 5)

    def test_round_trip_is_byte_identical_when_nothing_is_dropped(self):
        old = g.DROPPED_COLUMNS
        try:
            g.DROPPED_COLUMNS = []
            self.assertEqual(g.prepare(FIXTURE, "text/csv").body, FIXTURE)
        finally:
            g.DROPPED_COLUMNS = old

    def test_rejects_html(self):
        with self.assertRaises(g.SnapshotError):
            g.prepare(b"<html>sign in</html>", "text/html; charset=utf-8")

    def test_rejects_changed_header(self):
        changed = FIXTURE.replace(b"Team Contact Information", b"Team Contact Email")
        with self.assertRaisesRegex(g.SnapshotError, "header changed"):
            g.prepare(changed, "text/csv")

    def test_rejects_missing_header(self):
        with self.assertRaisesRegex(g.SnapshotError, "header row not found"):
            g.prepare(b"a,b,c\r\n1,2,3", "text/csv")


class FetchTests(unittest.TestCase):
    def test_retries_5xx_then_gives_up(self):
        waits = []

        def get(url):
            raise urllib.error.HTTPError(url, 503, "busy", {}, None)

        with self.assertRaisesRegex(g.SnapshotError, "HTTP 503"):
            g.fetch_with_backoff("u", get=get, sleep=waits.append)
        self.assertEqual(waits, list(g.RETRY_WAITS))

    def test_does_not_retry_404(self):
        waits = []

        def get(url):
            raise urllib.error.HTTPError(url, 404, "gone", {}, None)

        with self.assertRaisesRegex(g.SnapshotError, "HTTP 404"):
            g.fetch_with_backoff("u", get=get, sleep=waits.append)
        self.assertEqual(waits, [])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name)
        self.clock = Clock(datetime(2026, 12, 10, 12, 0, 0, tzinfo=timezone.utc))
        self.sleeps = []

    def tearDown(self):
        self.tmp.cleanup()

    def log(self):
        path = self.out / "gcd" / "fetch_log.jsonl"
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]

    def run_once(self, get, **kw):
        return g.run(
            self.out,
            kw.pop("tabs", list(g.TABS)),
            kw.pop("force", False),
            kw.pop("min_interval_hours", 20),
            get=get,
            sleep=self.sleeps.append,
            clock=self.clock,
        )

    def test_first_run_stores_every_tab_with_source_and_fetched_at(self):
        get = fake_get()
        self.assertEqual(self.run_once(get), 0)
        self.assertEqual(len(get.calls), 4)
        self.assertEqual(self.sleeps, [g.SECONDS_BETWEEN_TABS] * 3)  # pauses between tabs
        for entry in self.log():
            self.assertTrue(entry["ok"])
            self.assertTrue(entry["changed"])
            self.assertEqual(entry["source"], "riot_gcd")
            self.assertEqual(entry["fetched_at"], "2026-12-10T12:00:00Z")
            csv_path = self.out / entry["stored_file"]
            self.assertTrue(csv_path.exists())
            meta = json.loads(csv_path.with_suffix(".meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["source_url"], entry["source_url"])
            self.assertNotIn(b"example.invalid", csv_path.read_bytes())

    def test_skips_tabs_fetched_recently(self):
        self.run_once(fake_get())
        self.clock.now += timedelta(hours=5)
        get = fake_get()
        self.run_once(get)
        self.assertEqual(get.calls, [])

    def test_unchanged_tab_is_logged_but_not_stored_again(self):
        self.run_once(fake_get(), tabs=["EMEA"])
        self.clock.now += timedelta(days=1)
        self.run_once(fake_get(), tabs=["EMEA"])
        first, second = self.log()
        self.assertFalse(second["changed"])
        self.assertEqual(second["stored_file"], first["stored_file"])
        self.assertEqual(len(list((self.out / "gcd" / "EMEA").glob("*.csv"))), 1)

    def test_contact_only_change_does_not_create_a_new_snapshot(self):
        self.run_once(fake_get(), tabs=["CN"])
        self.clock.now += timedelta(days=1)
        self.run_once(fake_get(FIXTURE.replace(b"fake@", b"new@")), tabs=["CN"])
        self.assertFalse(self.log()[1]["changed"])

    def test_changed_tab_gets_a_new_file(self):
        self.run_once(fake_get(), tabs=["PACIFIC"])
        self.clock.now += timedelta(days=1)
        self.run_once(fake_get(FIXTURE.replace(b"handleC", b"handleD")), tabs=["PACIFIC"])
        self.assertTrue(self.log()[1]["changed"])
        self.assertEqual(len(list((self.out / "gcd" / "PACIFIC").glob("*.csv"))), 2)

    def test_bad_response_is_logged_as_failure_and_not_stored(self):
        code = self.run_once(fake_get(b"<html></html>", "text/html"), tabs=["AMERICAS"])
        self.assertEqual(code, 1)
        (entry,) = self.log()
        self.assertFalse(entry["ok"])
        self.assertFalse((self.out / "gcd" / "AMERICAS").exists())

    def test_refuses_to_write_inside_the_repo(self):
        with self.assertRaises(SystemExit):
            g.check_out_dir(g.REPO_ROOT / "data")


if __name__ == "__main__":
    unittest.main()
