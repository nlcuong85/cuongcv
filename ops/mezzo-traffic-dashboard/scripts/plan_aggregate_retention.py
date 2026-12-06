#!/usr/bin/env python3
"""Dry-run a proposed date cutoff against the new Job MCP aggregate tables."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3


TABLES = ('mcp_traffic_v2', 'mcp_city_operations', 'mcp', 'mcp_tools',
          'mcp_check_outcomes', 'mcp_cover_check_counts')


def plan(db_path: Path, cutoff: datetime) -> dict:
    if cutoff.tzinfo is None or cutoff >= datetime.now(timezone.utc):
        raise ValueError('The cutoff must be in the past and include a timezone.')
    uri = db_path.resolve(strict=True).as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True) as db:
        db.execute('begin')
        counts = {table: db.execute(f'select count(*) from {table} where bucket < ?',
                                   (int(cutoff.timestamp()),)).fetchone()[0] for table in TABLES}
    return {'mode': 'inspection_only', 'cutoff': cutoff.astimezone(timezone.utc).isoformat(),
            'rows_by_table': counts, 'changed': False,
            'excluded': ['raw logs', 'legacy visitor data', 'backups', 'collector cursors',
                         'non-MCP tables', 'workspace data']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, required=True)
    parser.add_argument('--before', required=True, help='ISO 8601 timestamp, including its timezone')
    args = parser.parse_args()
    print(json.dumps(plan(args.db, datetime.fromisoformat(args.before)), indent=2))
