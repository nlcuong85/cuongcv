#!/usr/bin/env python3
"""Take a consistent SQLite snapshot without stopping a writer or copying WAL files."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile


def verify(path: Path) -> None:
    with sqlite3.connect(path.resolve(strict=True).as_uri() + '?mode=ro', uri=True) as db:
        rows = db.execute('pragma quick_check').fetchall()
    if rows != [('ok',)]:
        raise ValueError(f'SQLite integrity check failed for {path.name}.')


def snapshot(source: Path, destination: Path) -> None:
    if source.resolve(strict=True) == destination.resolve():
        raise ValueError('Snapshot and source must not be the same file.')
    # Create a private, new output; do not overwrite a previous backup.
    fd = os.open(destination, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    with sqlite3.connect(source.resolve(strict=True).as_uri() + '?mode=ro', uri=True) as original:
        with sqlite3.connect(destination) as backup:
            original.backup(backup)
            backup.execute('pragma journal_mode=delete')
    verify(destination)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', nargs='?', help='A new snapshot path, or "-" for stdout.')
    args = parser.parse_args()
    if not args.destination:
        verify(args.source)
    elif args.destination == '-':
        with tempfile.TemporaryDirectory(prefix='mezzo-sqlite-') as tmp:
            target = Path(tmp) / 'snapshot.sqlite'
            snapshot(args.source, target)
            with target.open('rb') as binary:
                shutil.copyfileobj(binary, sys.stdout.buffer)
    else:
        snapshot(args.source, Path(args.destination))


if __name__ == '__main__':
    main()
