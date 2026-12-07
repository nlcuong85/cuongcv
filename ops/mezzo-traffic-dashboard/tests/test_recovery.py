import importlib.util
import sys
import tempfile
import unittest
import sqlite3
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0,str(SCRIPTS))
from restore_rehearsal import rehearse
from reliability_check import assess

class RecoveryTests(unittest.TestCase):
    def test_isolated_restore_preserves_source(self):
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/'fixture.sqlite'
            with sqlite3.connect(path) as c:
                c.execute('create table counters (bucket integer, calls integer)')
                c.execute('insert into counters values(1,7)')
            before=path.read_bytes()
            self.assertTrue(rehearse(path)['ok'])
            self.assertEqual(before,path.read_bytes())

    def test_stalled_collectors_and_failed_reconciliation_alarm(self):
        data={'reliability':{'collectorState':'critical','publisherAgeSeconds':900,
                            'revision':'abc','reconciliation':{'request_totals':False}}}
        self.assertIn('collector_critical',assess(data))
        self.assertIn('request_totals',assess(data))
        self.assertIn('public_snapshot_stale',assess(data))

if __name__ == '__main__': unittest.main()
