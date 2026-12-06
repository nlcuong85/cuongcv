#!/usr/bin/env python3
"""Verify the Job MCP retention policy using a disposable database and dummy records.

This command deliberately accepts no database or filesystem scope from callers.
It creates its own fixture. It neither purges nor schedules production data.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
import sys
import tempfile

from plan_aggregate_retention import TABLES, plan
from sqlite_snapshot import snapshot, verify


LIMITS_DAYS = {"operational_log": 14, "count_only_aggregate": 90, "release_backup": 30}
EXCLUDED = {"provider_log", "legacy_visitor_record", "candidate_file", "collector_cursor"}


def cutoff(category: str, as_of: datetime) -> datetime:
    if as_of.tzinfo is None:
        raise ValueError("Retention requires a timezone-aware clock.")
    return as_of - timedelta(days=LIMITS_DAYS[category])


def eligible(category: str, recorded_at: datetime, as_of: datetime, *, on_hold: bool = False) -> bool:
    if category not in LIMITS_DAYS or on_hold:
        return False
    if recorded_at.tzinfo is None:
        raise ValueError("Retention requires a timezone-aware record time.")
    return recorded_at < cutoff(category, as_of)


def rehearse() -> dict:
    as_of = datetime.now(timezone.utc).replace(microsecond=0)
    for category in LIMITS_DAYS:
        border = cutoff(category, as_of)
        assert eligible(category, border - timedelta(seconds=1), as_of)
        assert not eligible(category, border, as_of)
        assert not eligible(category, border + timedelta(seconds=1), as_of)
        assert not eligible(category, border - timedelta(days=1), as_of, on_hold=True)
    for category in EXCLUDED:
        assert not eligible(category, as_of - timedelta(days=1000), as_of)

    with tempfile.TemporaryDirectory(prefix="jobmcp-retention-rehearsal-") as work:
        work = Path(work)
        fixture_path = work / "fixture.sqlite"
        fixture_backup = work / "pre-retention.sqlite"
        border = int(cutoff("count_only_aggregate", as_of).timestamp())
        with sqlite3.connect(fixture_path) as db:
            for table in TABLES:
                db.execute(f"create table {table} (bucket integer, count integer)")
                db.executemany(f"insert into {table} values (?,?)", [(border - 1, 1), (border, 2), (border + 1, 3)])
            for name in ("legacy_visitor_fixture", "cursor_fixture", "candidate_fixture"):
                db.execute(f"create table {name} (value text)")
                db.execute(f"insert into {name} values ('synthetic protected marker')")

        report = plan(fixture_path, cutoff("count_only_aggregate", as_of))
        assert report["rows_by_table"] == dict.fromkeys(TABLES, 1)
        snapshot(fixture_path, fixture_backup)
        verify(fixture_backup)

        # Any simulated removal runs only in an independent in-memory copy.
        with sqlite3.connect(fixture_path) as original, sqlite3.connect(":memory:") as scratch:
            original.backup(scratch)
            for table in TABLES:
                scratch.execute(f"delete from {table} where bucket < ?", (border,))
                assert scratch.execute(f"select count(*) from {table}").fetchone()[0] == 2
                assert original.execute(f"select count(*) from {table}").fetchone()[0] == 3
            for name in ("legacy_visitor_fixture", "cursor_fixture", "candidate_fixture"):
                assert scratch.execute(f"select count(*) from {name}").fetchone()[0] == 1
            scratch.commit()
            with sqlite3.connect(fixture_backup) as backup:
                backup.backup(scratch)
            for table in TABLES:
                assert scratch.execute(f"select count(*) from {table}").fetchone()[0] == 3

    return {
        "mode": "synthetic_rehearsal_only",
        "limits_days": LIMITS_DAYS,
        "boundary": "Strictly older than the cutoff; holds and unknown categories excluded.",
        "log_and_backup_behavior": "Cutoff selection tested; no real files targeted.",
        "aggregate_behavior": "Read-only plan, in-memory removal, protected rows, and snapshot restore verified.",
        "deployed": False,
    }


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit("Synthetic only: this command does not accept paths or apply flags.")
    print(json.dumps(rehearse(), indent=2))
