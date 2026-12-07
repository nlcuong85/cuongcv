import importlib.util
import json
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('reliability_dashboard', ROOT/'traffic_dashboard.py')
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)

class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.mock = patch.object(d, 'DB', self.root/'db.sqlite'); self.mock.start(); self.addCleanup(self.mock.stop)
        self.c = d.db(); self.addCleanup(self.c.close)
        self.path = self.root/'events.ndjson'

    def packet(self, **changes):
        event = dict(timestamp='2026-12-01T10:00:00Z', status=200, schemaVersion=3,
                     eventId=str(uuid.uuid4()), method='POST', routeGroup='mcp', client='agent_or_api',
                     city='Fixture', country='DE')
        event.update(changes)
        return 'MCP_TRAFFIC_V2 '+json.dumps(event)+'\n'

    def collect(self, text):
        self.path.write_text(text)
        d.collect_mcp_file(self.c,self.path); self.c.commit()

    def total(self):
        return self.c.execute('select coalesce(sum(hits),0) from mcp_traffic_v2').fetchone()[0]

    def test_replayed_event_id_counts_once(self):
        event = self.packet(); self.collect(event+event)
        self.assertEqual(self.total(),1)
        self.assertEqual(dict(self.c.execute('select * from analytics_diagnostics'))['duplicate_events'],1)

    def test_rotation_tracks_inode(self):
        self.collect(self.packet())
        rotated = self.root/'old.ndjson'; self.path.rename(rotated)
        d.collect_mcp_file(self.c,rotated)
        self.path.write_text(self.packet()); d.collect_mcp_file(self.c,self.path)
        self.c.commit(); self.assertEqual(self.total(),2)

    def test_partial_line_not_consumed(self):
        event=self.packet(); self.collect(event[:-1]); self.assertEqual(self.total(),0)
        with self.path.open('a') as f: f.write('\n')
        d.collect_mcp_file(self.c,self.path); self.assertEqual(self.total(),1)

    def test_synthetic_excluded(self):
        self.collect(self.packet(synthetic=True)+self.packet())
        self.assertEqual(self.total(),1)
        self.assertEqual(dict(self.c.execute('select * from analytics_diagnostics'))['synthetic_events_excluded'],1)

    def test_schema_status_future_and_bad_json_rejected(self):
        self.collect(self.packet(schemaVersion=99)+self.packet(status=900)+
                     self.packet(timestamp='2099-01-01T00:00:00Z')+'MCP_METRIC {\n')
        self.assertEqual(self.total(),0)
        self.assertEqual(dict(self.c.execute('select * from analytics_diagnostics'))['rejected_events'],4)

    def test_cutover_is_stable_when_current_rows_removed(self):
        self.collect(self.packet())
        old=self.c.execute("select value from analytics_meta where key='traffic_cutover'").fetchone()[0]
        self.c.execute('delete from mcp_traffic_v2'); self.c.commit()
        self.c.close(); self.c=d.db(); self.addCleanup(self.c.close)
        self.assertEqual(old,self.c.execute("select value from analytics_meta where key='traffic_cutover'").fetchone()[0])

    def test_outcome_semantics_identical(self):
        events=[]
        for value in (None,False,True):
            event=dict(timestamp='2026-12-01T10:00:00Z',status=200,rpcMethod='tools/call',
                       tool='check_ats_resume_fit',durationMs=2,checkSucceeded=value)
            events.append('MCP_METRIC '+json.dumps(event)+'\n')
        self.collect(''.join(events))
        self.assertEqual(self.c.execute('select sum(attempts),sum(successes) from mcp_check_outcomes').fetchone(),(2,1))
        self.assertEqual(self.c.execute('select sum(check_attempts),sum(check_successes) from mcp_city_operations').fetchone(),(2,1))

    def test_durable_spool_avoids_docker_double_count(self):
        self.path.write_text(self.packet())
        with patch.dict(d.os.environ,{'MEZZO_MCP_SPOOL':str(self.root)}), patch.object(d.subprocess,'run') as command:
            d.collect_mcp(self.c)
            command.assert_not_called()
        self.assertEqual(self.total(),1)

    def test_report_contains_reconciliation_and_coverage(self):
        self.collect(self.packet())
        with patch.object(d,'mcp_healthy',return_value=True):
            report=d.payload()
        self.assertTrue(all(report['reliability']['reconciliation'].values()))
        self.assertEqual(report['reliability']['collectorState'],'unknown')

if __name__ == '__main__': unittest.main()
