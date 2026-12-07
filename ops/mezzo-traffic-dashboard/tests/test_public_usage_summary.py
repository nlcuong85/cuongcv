import importlib.util
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "traffic_dashboard.py"
SPEC = importlib.util.spec_from_file_location("traffic_dashboard", SCRIPT)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)
SNAPSHOT_SPEC = importlib.util.spec_from_file_location("sqlite_snapshot", SCRIPT.parent / "scripts/sqlite_snapshot.py")
sqlite_snapshot = importlib.util.module_from_spec(SNAPSHOT_SPEC)
SNAPSHOT_SPEC.loader.exec_module(sqlite_snapshot)
RETENTION_SPEC = importlib.util.spec_from_file_location("aggregate_retention", SCRIPT.parent / "scripts/plan_aggregate_retention.py")
retention = importlib.util.module_from_spec(RETENTION_SPEC)
RETENTION_SPEC.loader.exec_module(retention)


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        mock_db = patch.object(dashboard, "DB", self.root / "traffic.sqlite")
        mock_db.start()
        self.addCleanup(mock_db.stop)
        self.connection = dashboard.db()
        self.addCleanup(self.connection.close)

    def test_collector_counts_only_explicitly_successful_checks_in_window(self):
        logfile = self.root / "container.log"
        def metric(date, method, tool, status, **outcome):
            return json.dumps({"log": "MCP_METRIC " + json.dumps(dict(
                timestamp=date, rpcMethod=method, tool=tool, status=status, **outcome
            ))})
        end = 1796400000
        from datetime import datetime, timezone
        inside = datetime.fromtimestamp(end - 120, timezone.utc).isoformat()
        old = datetime.fromtimestamp(end - 31 * 86400, timezone.utc).isoformat()
        tool = "check_writing_human_fit"
        logfile.write_text("\n".join([
            metric(old, "tools/call", tool, 200, checkSucceeded=True),
            metric(inside, "tools/call", tool, 200, checkSucceeded=True, coverLetter=True),
            metric(inside, "tools/call", tool, 200, checkSucceeded=False, coverLetter=True),
            metric(inside, "tools/call", tool, 500, checkSucceeded=True),
            metric(inside, "tools/call", tool, 200),
            metric(inside, "tools/call", "get_complete_bootstrap", 200, checkSucceeded=True),
            metric(inside, "initialize", tool, 200, checkSucceeded=True),
        ]) + "\n")
        with patch.object(dashboard.subprocess, "run") as docker:
            docker.return_value.stdout = str(logfile)
            dashboard.collect_mcp(self.connection)
            dashboard.collect_mcp(self.connection)
        result = dashboard.public_usage_summary(self.connection, now=end)
        self.assertEqual(result["successfulChecks"], 1)
        self.assertEqual(set(result), {"snapshotVersion", "generatedAt", "windowDays", "coverageStartedAt", "successfulChecks", "mcpRequests"})
        checks = dashboard.verified_checks(self.connection, end - 86400, end)
        self.assertEqual(checks["tools"], [{"tool": tool, "successes": 1, "attempts": 3}])
        self.assertEqual(checks["coverLetterChecks"], 1)
        self.assertEqual(checks["attempts"], 3)

    def test_collector_attributes_tool_to_city_from_the_same_metric_event(self):
        logfile = self.root / "container.log"
        from datetime import datetime, timezone
        stamp = datetime.fromtimestamp(1796400000 - 120, timezone.utc).isoformat()
        metric = {"timestamp": stamp, "rpcMethod": "tools/call", "tool": "check_ats_resume_fit",
                  "status": 200, "checkSucceeded": True, "country": "de", "region": "BW",
                  "city": "Heilbronn"}
        logfile.write_text(json.dumps({"log": "MCP_METRIC " + json.dumps(metric)}) + "\n")
        with patch.object(dashboard.subprocess, "run") as docker:
            docker.return_value.stdout = str(logfile)
            dashboard.collect_mcp(self.connection)
            dashboard.collect_mcp(self.connection)
        rows = self.connection.execute(
            "select country,region,city,category,operation,calls,check_attempts,check_successes from mcp_city_operations"
        ).fetchall()
        self.assertEqual(rows, [("DE", "BW", "Heilbronn", "feature_check", "check_ats_resume_fit", 1, 1, 1)])
        self.assertNotIn("visitorHash", {row[1] for row in self.connection.execute("pragma table_info(mcp_city_operations)")})

    def test_dashboard_separates_website_from_mcp_network_origin(self):
        rows = [
            (100, "x", "DE", "landing", "GET", 200, 2),
            (100, "y", "US", "mcp", "POST", 200, 7),
            (100, "z", "FR", ".well-known", "GET", 200, 3),
            (100, "z", "FR", "docs", "GET", 404, 3),
            (100, "z", "FR", "apple-touch-icon.png", "GET", 200, 3),
        ]
        for ts, visitor, country, route, method, status, hits in rows:
            self.connection.execute("insert or ignore into mcp_traffic_v2 values(?,?,?,?,?,?,?,?,?)",
                (ts, country, "unknown", "unknown", "browser", route, method, status, hits))
        self.connection.commit()
        with patch.object(dashboard, "mcp_healthy", return_value=True):
            result = dashboard.payload(0, 200)
        self.assertEqual(result["website"]["pageViews"], 2)
        self.assertNotIn("visitorHashes", result["website"])
        self.assertEqual(result["requestOrigin"]["requests"], 7)
        self.assertEqual([x["country"] for x in result["requestOrigin"]["countries"]], ["US"])
        self.assertIsNone(result["mcp"]["checks"]["coverageStartedAt"])

    def test_public_city_estimates_use_only_mcp_and_suppress_small_locations(self):
        for route, city, hits in [("landing", "Website Only", 1200), ("mcp", "Smalltown", 9), ("mcp", "Proxy City", 240)]:
            self.connection.execute("insert into mcp_traffic_v2 values(?,?,?,?,?,?,?,?,?)",
                (120, "DE", "unknown", city, "browser", route, "GET", 200, hits))
        with patch.dict(dashboard.os.environ, {"MEZZO_PUBLIC_CITY_MIN_REQUESTS": "10"}):
            summary = dashboard.public_usage_summary(self.connection, now=200)
        self.assertIsNone(summary["coverageStartedAt"])
        self.assertEqual(summary["successfulChecks"], 0)
        self.assertEqual(summary["mcpRequests"], {"total": 250, "coverageStartedAt": "1970-01-01T00:02:00+00:00",
            "topCities": [{"city": "Proxy City", "country": "DE", "requests": 240}]})

    def test_snapshot_restore_keeps_cursor_and_excludes_legacy_visitor_data(self):
        logfile = self.root / "container.log"
        def traffic(kind, route):
            event = dict(timestamp="2026-12-06T14:00:00Z", routeGroup=route, status=200,
                         method="POST" if route == "mcp" else "GET", client="agent_or_api",
                         country="DE", city="Fixture City", visitorHash="legacy-identifier-fixture")
            return (json.dumps({"log": kind + " " + json.dumps(event)}) + "\n").encode()
        self.connection.execute("create table legacy_fixture (visitorHash text)")
        self.connection.execute("insert into legacy_fixture values ('legacy-identifier-fixture')")
        self.connection.commit()
        line = traffic("MCP_TRAFFIC_V2", "mcp")
        # A partial trailing line cannot be counted or advanced past.
        logfile.write_bytes(traffic("MCP_TRAFFIC", "mcp") + line + line[:25])
        with patch.object(dashboard.subprocess, "run") as docker:
            docker.return_value.stdout = str(logfile)
            dashboard.collect_mcp(self.connection)
            self.connection.commit()
            snapshot = self.root / "restored.sqlite"
            sqlite_snapshot.snapshot(self.root / "traffic.sqlite", snapshot)
            sqlite_snapshot.verify(snapshot)
            with sqlite3.connect(snapshot) as restored:
                dashboard.collect_mcp(restored)
                self.assertEqual(restored.execute("select sum(hits) from mcp_traffic_v2").fetchone()[0], 1)
                with logfile.open("ab") as stream:
                    stream.write(line[25:])
                dashboard.collect_mcp(restored)
                restored.commit()
                self.assertEqual(restored.execute("select sum(hits) from mcp_traffic_v2").fetchone()[0], 2)
                logfile.rename(self.root / "container.log.1")
                logfile.write_bytes(line)
                dashboard.collect_mcp(restored)
                restored.commit()
                dashboard.collect_mcp(restored)
                self.assertEqual(restored.execute("select sum(hits) from mcp_traffic_v2").fetchone()[0], 3)
                self.assertEqual(restored.execute("select count(*) from legacy_fixture").fetchone()[0], 1)
                summary = dashboard.public_usage_summary(restored, now=1796565600)
                self.assertNotIn("legacy-identifier-fixture", json.dumps(summary))

    def test_retention_plans_only_named_aggregates_without_writes(self):
        from datetime import datetime, timezone
        self.connection.execute("create table legacy_do_not_touch (bucket integer, user_identifier text)")
        self.connection.execute("insert into legacy_do_not_touch values (0,'fixture')")
        self.connection.execute("insert into mcp_traffic_v2 values (0,'DE','BW','Fixture','browser','mcp','POST',200,10)")
        self.connection.commit()
        result = retention.plan(self.root / "traffic.sqlite", datetime.fromtimestamp(60, timezone.utc))
        self.assertEqual(result["rows_by_table"]["mcp_traffic_v2"], 1)
        self.assertNotIn("legacy_do_not_touch", result["rows_by_table"])
        self.assertEqual(self.connection.execute("select count(*) from mcp_traffic_v2").fetchone()[0], 1)
        self.assertEqual(self.connection.execute("select count(*) from legacy_do_not_touch").fetchone()[0], 1)
        with self.assertRaises(ValueError):
            retention.plan(self.root / "traffic.sqlite", datetime(2001, 1, 1))

    def test_unconfigured_public_policy_never_shows_a_city(self):
        self.connection.execute("create table mcp_visits(bucket, city, country, hits, route_group, client, visitor_hash)")
        self.connection.executemany("insert into mcp_visits values (?,?,?,?,?,?,?)", [
            (60, "Old City", "DE", 3, "mcp", "browser", "fixture-secret"),
            (120, "Old City", "DE", 99, "mcp", "browser", "fixture-secret"),
        ])
        self.connection.execute("insert into mcp_traffic_v2 values (120,'DE','BW','Fixture','browser','mcp','POST',200,2000000000)")
        self.connection.commit()
        with patch.object(dashboard, "mcp_healthy", return_value=True):
            origin = dashboard.payload(0, 200)["requestOrigin"]
            self.assertEqual(origin["historicalCities"], [{"city": "Old City", "country": "DE", "visits": 3}])
            self.assertNotIn("fixture-secret", json.dumps(origin))
        for invalid in ("", "²", "dont-show"):
            with patch.dict(dashboard.os.environ, {"MEZZO_PUBLIC_CITY_MIN_REQUESTS": invalid}):
                summary = dashboard.public_usage_summary(self.connection, now=200)
                self.assertEqual(summary["mcpRequests"]["topCities"], [])
