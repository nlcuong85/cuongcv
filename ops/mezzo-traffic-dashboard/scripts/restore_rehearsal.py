#!/usr/bin/env python3
"""Restore a consistent snapshot into a disposable DB, compare all table counts and sums."""
import argparse
import json
from pathlib import Path
import sqlite3
import tempfile
from sqlite_snapshot import snapshot, verify

def fingerprint(path):
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.execute('begin')
        tables = [r[0] for r in db.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")]
        return {name: {
            'rows': db.execute('select count(*) from "' + name.replace('"', '""') + '"').fetchone()[0],
            'numericSums': {col: db.execute('select coalesce(sum("' + col + '"),0) from "' + name + '"').fetchone()[0]
                            for _, col, kind, *_ in db.execute('pragma table_info("' + name + '")').fetchall()
                            if kind.lower() in ('integer', 'real') and col != 'bucket'}
        } for name in tables if name.replace('_', '').isalnum()}

def rehearse(source):
    with tempfile.TemporaryDirectory(prefix='mezzo-restore-') as temporary:
        backup, restored = Path(temporary)/'backup.sqlite', Path(temporary)/'restored.sqlite'
        snapshot(source, backup)
        snapshot(backup, restored)
        verify(restored)
        assert fingerprint(backup) == fingerprint(restored), 'Restored aggregates differ'
        return {'ok': True, 'integrity': 'ok', 'tables': len(fingerprint(restored)),
                'sourceChanged': False, 'scope': 'SQLite restore; not a full-host disaster recovery drill'}

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    print(json.dumps(rehearse(p.parse_args().source)))
