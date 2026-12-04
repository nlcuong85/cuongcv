import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "traffic_dashboard.py"
SPEC = importlib.util.spec_from_file_location("traffic_dashboard", SCRIPT)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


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
        self.assertEqual(set(result), {"generatedAt", "windowDays", "coverageStartedAt", "successfulChecks", "mcpRequests"})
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
            self.connection.execute("insert into mcp_visits values(?,?,?,?,?,?,?,?,?,?,?,?)",
                (ts, visitor, country, "unknown", "unknown", "unknown", "unknown", "browser", route, method, status, hits))
        self.connection.commit()
        with patch.object(dashboard, "mcp_healthy", return_value=True):
            result = dashboard.payload(0, 200)
        self.assertEqual(result["website"]["pageViews"], 2)
        self.assertEqual(result["website"]["visitorHashes"], 1)
        self.assertEqual(result["requestOrigin"]["requests"], 7)
        self.assertEqual([x["country"] for x in result["requestOrigin"]["countries"]], ["US"])
        self.assertIsNone(result["mcp"]["checks"]["coverageStartedAt"])

    def test_public_city_estimates_use_only_mcp_and_suppress_small_locations(self):
        for route, city, count, hits in [("landing", "Website Only", 12, 100), ("mcp", "Smalltown", 9, 60), ("mcp", "Proxy City", 20, 12)]:
            self.connection.executemany("insert into mcp_visits values(?,?,?,?,?,?,?,?,?,?,?,?)", [
                (120, f"{route}-{city}-{i}", "DE", "unknown", city, "unknown", "unknown", "browser", route, "GET", 200, hits)
                for i in range(count)
            ])
        summary = dashboard.public_usage_summary(self.connection, now=200)
        self.assertIsNone(summary["coverageStartedAt"])
        self.assertEqual(summary["successfulChecks"], 0)
        self.assertEqual(summary["mcpRequests"], {"total": 780,
            "topCities": [{"city": "Proxy City", "country": "DE", "requests": 240}]})
