"""Tests for normalize/gcd_contracts.py.

The fixture is made up. It copies the shape of a stored snapshot (the Team
Contact Information column is already gone) but every name is fake. The
FAKELEGAL values stand in for legal names and must never reach the output.
"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "normalize"))

import gcd_contracts as n  # noqa: E402

HEADER = (
    'League,Team,Official Tournament Handle,Role,Legal First Name,Legal Family Name,'
    '"End Date (Month Day, Year)",Resident Status,Roster Status,Team Tag'
)


def snapshot(*rows: str, last_update: str = "05/12/2026") -> str:
    return "\r\n".join([f"Last Update:,{last_update},,,,,,,,", HEADER, *rows])


DAY1 = snapshot(
    "TESTLEAGUE,TEAM ONE,handleA,PLAYER,FAKELEGALA,FAKELEGALB,2027,Resident,Active,T1",
    "TESTLEAGUE,TEAM ONE,,,,,,,,T1",
    "TESTLEAGUE,TEAM ONE,coachB,HEAD COACH,FAKELEGALC,FAKELEGALD,2028,/,Staff,T1",
    ",,,,,,,,,",
    "TESTLEAGUE,TEAM TWO,handleC,ACTIVE PLAYER,FAKELEGALE,FAKELEGALF,2027 Season End,NON-RESIDENT,Reserve,T2",
)
# Day 2: handleA renamed its case, handleC left, handleD joined TEAM TWO.
DAY2 = snapshot(
    "TESTLEAGUE,TEAM ONE,HANDLEA,PLAYER,FAKELEGALA,FAKELEGALB,2028,Resident,Active,T1",
    "TESTLEAGUE,TEAM ONE,coachB,HEAD COACH,FAKELEGALC,FAKELEGALD,2028,/,Staff,T1",
    ",,,,,,,,,",
    "TESTLEAGUE,TEAM TWO,handleD,PLAYER,FAKELEGALG,FAKELEGALH,,Non-Resident-,Ineligible(Loan),T2",
)


class DataDir:
    """A fake private data folder with a fetch log and stored snapshots."""

    def __init__(self, root: Path):
        self.root = root
        self.log = []

    def store(self, tab: str, stamp: str, text: str, changed: bool = True) -> None:
        rel = f"gcd/{tab}/{stamp.replace(':', '')}.csv"
        if changed:
            path = self.root / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="")
        else:
            rel = [e for e in self.log if e["tab"] == tab][-1]["stored_file"]
        entry = {
            "ok": True,
            "tab": tab,
            "fetched_at": stamp,
            "changed": changed,
            "stored_file": rel,
            "source": "riot_gcd",
            "source_url": f"https://example.invalid/{tab}",
            "sheet_last_update": "05/12/2026",
        }
        if changed:
            (self.root / rel).with_suffix(".meta.json").write_text(json.dumps(entry), encoding="utf-8")
        self.log.append(entry)
        log = self.root / "gcd" / "fetch_log.jsonl"
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text("".join(json.dumps(e) + "\n" for e in self.log), encoding="utf-8")


class NormalizeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = DataDir(Path(self.tmp.name))

    def tearDown(self):
        self.tmp.cleanup()

    def test_never_outputs_legal_names(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        out = json.dumps(n.build(self.data.root))
        self.assertNotIn("FAKELEGAL", out)
        for f in (self.data.root / "mappings").iterdir():
            self.assertNotIn("FAKELEGAL", f.read_text(encoding="utf-8"))

    def test_normalizes_values_and_skips_empty_slots(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        result = n.build(self.data.root)
        handles = {p["id"]: p["handle"] for p in result["players"]}
        by_handle = {handles[c["player_id"]]: c for c in result["contracts"]}
        self.assertEqual(set(by_handle), {"handleA", "coachB", "handleC"})
        self.assertEqual(by_handle["handleA"]["end_year"], 2027)
        self.assertEqual(by_handle["coachB"]["role"], "head_coach")
        self.assertIsNone(by_handle["coachB"]["residency"])  # "/" means not stated
        self.assertEqual(by_handle["handleC"]["end_year"], 2027)  # "2027 Season End"
        self.assertEqual(by_handle["handleC"]["residency"], "non_resident")
        self.assertEqual(by_handle["handleC"]["roster_status"], "reserve")

    def test_every_record_has_source_and_fetched_at(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        result = n.build(self.data.root)
        for kind in ("teams", "players", "contracts"):
            for record in result[kind]:
                self.assertEqual(record["source"], "riot_gcd")
                self.assertEqual(record["fetched_at"], "2026-12-01T03:05:00Z")

    def test_ids_are_ours_and_stable_across_snapshots(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        first = n.build(self.data.root)
        id_a = next(p["id"] for p in first["players"] if p["handle"] == "handleA")
        self.assertRegex(id_a, r"^p\d{4}$")

        self.data.store("EMEA", "2026-12-02T03:05:00Z", DAY2)
        second = n.build(self.data.root)
        players = {p["handle"]: p["id"] for p in second["players"]}
        self.assertEqual(players["HANDLEA"], id_a)  # case change keeps the ID
        self.assertNotIn("handleC", players)  # left: no current contract
        self.assertNotIn(players["handleD"], {p["id"] for p in first["players"]})

    def test_rebuild_from_snapshots_alone_gives_same_ids(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        self.data.store("EMEA", "2026-12-02T03:05:00Z", DAY2)
        before = n.build(self.data.root)
        for f in (self.data.root / "mappings").iterdir():
            f.unlink()
        self.assertEqual(n.build(self.data.root), before)

    def test_unchanged_fetch_updates_fetched_at_only(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        self.data.store("EMEA", "2026-12-02T03:05:00Z", DAY1, changed=False)
        result = n.build(self.data.root)
        emea = next(l for l in result["leagues"] if l["league"] == "EMEA")
        self.assertEqual(emea["fetched_at"], "2026-12-02T03:05:00Z")
        self.assertEqual(emea["content_since"], "2026-12-01T03:05:00Z")

    def test_missing_tab_is_reported_not_invented(self):
        self.data.store("EMEA", "2026-12-01T03:05:00Z", DAY1)
        result = n.build(self.data.root)
        cn = next(l for l in result["leagues"] if l["league"] == "CN")
        self.assertEqual(cn, {"league": "CN", "available": False})

    def test_unknown_value_stops_the_run(self):
        self.data.store(
            "EMEA",
            "2026-12-01T03:05:00Z",
            snapshot("TESTLEAGUE,TEAM ONE,handleA,PLAYER,X,Y,2027,Resident,Benched,T1"),
        )
        with self.assertRaises(n.NormalizeError):
            n.build(self.data.root)

    def test_duplicate_handle_stops_the_run(self):
        self.data.store(
            "EMEA",
            "2026-12-01T03:05:00Z",
            snapshot(
                "TESTLEAGUE,TEAM ONE,same,PLAYER,X,Y,2027,Resident,Active,T1",
                "TESTLEAGUE,TEAM TWO,SAME,PLAYER,X,Y,2027,Resident,Active,T2",
            ),
        )
        with self.assertRaises(n.NormalizeError):
            n.build(self.data.root)

    def test_refuses_data_folder_inside_repo(self):
        with self.assertRaises(SystemExit):
            n.check_data_dir(n.REPO_ROOT / "data")


if __name__ == "__main__":
    unittest.main()
