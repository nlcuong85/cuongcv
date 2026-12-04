import importlib.util
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

SCRIPT = Path(__file__).resolve().parents[1] / "traffic_dashboard.py"
HTML = SCRIPT.with_name("traffic_dashboard.html").read_text(encoding="utf-8")
SPEC = importlib.util.spec_from_file_location("traffic_dashboard_analytics", SCRIPT)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


def timestamp(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=timezone.utc).timestamp())


class AnalyticsChartTests(unittest.TestCase):
    def test_dashboard_groups_three_city_views_and_exposes_operation_details(self):
        self.assertIn('id="cityRanking"', HTML)
        self.assertIn('id="cityPie"', HTML)
        self.assertIn('class="city-chart-card city-scatter"', HTML)
        self.assertNotIn('<h3>City activity</h3>', HTML)
        self.assertIn("function cityColor(city)", HTML)
        self.assertIn("background:'+item.color", HTML)
        self.assertIn("fill=\"'+cityColor(city)+'\"", HTML)
        self.assertIn('id="tools"', HTML)
        self.assertIn('id="protocol"', HTML)
        self.assertIn("See every named tool and protocol operation", HTML)
        self.assertIn("data-chart-tip", HTML)
        self.assertIn("focusin", HTML)

    def test_dashboard_defaults_to_seven_days_and_hides_removed_sections(self):
        self.assertIn('<option value="7d" selected>Last 7 days</option>', HTML)
        self.assertIn("rangeMode').value='7d'", HTML)
        self.assertNotIn("YouTube / Invidious network traffic", HTML)
        self.assertNotIn("$('invidious')", HTML)
        self.assertNotIn("sinewiz.me", dashboard.LOGS)

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        db_patch = patch.object(dashboard, "DB", self.root / "traffic.sqlite")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        self.connection = dashboard.db()
        self.addCleanup(self.connection.close)

    def add_tool(self, bucket, name, calls=1):
        self.connection.execute(
            "insert into mcp_tools values(?,?,?,0)", (bucket, name, calls)
        )

    def add_visit(self, bucket, visitor, city, hits=1, country="DE"):
        self.connection.execute(
            "insert into mcp_visits values(?,?,?,?,?,?,?,?,?,?,?,?)",
            (bucket, visitor, country, "BW", city, "Europe/Berlin", "FRA",
             "browser", "mcp", "POST", 200, hits),
        )

    def test_feature_support_protocol_and_origin_series_are_separate(self):
        day_one = timestamp("2026-12-01T10:00:00")
        day_two = timestamp("2026-12-02T10:00:00")
        self.add_tool(day_one, "check_ats_resume_fit", 2)
        self.add_tool(day_one, "get_complete_bootstrap", 3)
        self.add_tool(day_two, "tools/list", 4)
        self.add_visit(day_one, "hash-1", "Heilbronn", 5)
        self.add_visit(day_two, "hash-2", "Stuttgart", 7)
        self.connection.commit()
        result = dashboard.analytics_series(self.connection, day_one - 1, day_two + 60,
                                            now=day_two + 60)
        self.assertEqual(result["timezone"], "Europe/Berlin")
        self.assertEqual(result["period"], "day")
        self.assertEqual(len(result["series"]), 2)
        self.assertEqual(result["series"][0]["featureToolCalls"], 2)
        self.assertEqual(result["series"][0]["setupToolCalls"], 3)
        self.assertEqual(result["series"][0]["protocolOperations"], 0)
        self.assertEqual(result["series"][0]["endpointRequests"], 5)
        self.assertEqual(result["series"][1]["protocolOperations"], 4)
        self.assertEqual(result["series"][1]["endpointRequests"], 7)
        self.assertEqual(len(result["weekdayHours"]), 7 * 24)
        berlin = datetime.fromtimestamp(day_one, ZoneInfo("Europe/Berlin"))
        cell = next(cell for cell in result["weekdayHours"]
                    if cell["weekday"] == berlin.strftime("%A") and cell["hour"] == berlin.hour)
        self.assertEqual(cell["requests"], 5)

    def test_custom_range_excludes_events_outside_bounds(self):
        start = timestamp("2026-12-03T00:00:00")
        self.add_tool(start - 60, "check_writing_human_fit", 10)
        self.add_tool(start, "suggest_writing_revision", 2)
        self.add_visit(start - 60, "old", "Heilbronn", 100)
        self.add_visit(start, "in-range", "Heilbronn", 3)
        self.connection.commit()
        result = dashboard.analytics_series(self.connection, start, start + 60,
                                            now=start + 60)
        self.assertEqual(len(result["series"]), 1)
        self.assertEqual(result["series"][0]["featureToolCalls"], 2)
        self.assertEqual(result["series"][0]["endpointRequests"], 3)
        self.assertEqual(sum(cell["requests"] for cell in result["weekdayHours"]), 3)

    def test_long_range_uses_month_buckets_and_handles_year_rollover(self):
        start = timestamp("2025-07-01T00:00:00")
        nov = timestamp("2025-11-30T12:00:00")
        dec = timestamp("2025-12-15T12:00:00")
        jan = timestamp("2026-01-02T12:00:00")
        self.add_tool(nov, "check_ats_resume_fit", 1)
        self.add_tool(dec, "check_ats_resume_fit", 2)
        self.add_tool(jan, "check_ats_resume_fit", 3)
        self.connection.commit()
        result = dashboard.analytics_series(self.connection, start, jan + 86400,
                                            now=jan + 86400)
        self.assertEqual(result["period"], "month")
        self.assertEqual([row["period"] for row in result["series"]],
                         ["2025-07", "2025-08", "2025-09", "2025-10",
                          "2025-11", "2025-12", "2026-01"])
        self.assertEqual([row["featureToolCalls"] for row in result["series"]],
                         [0, 0, 0, 0, 1, 2, 3])

    def test_empty_invalid_range_returns_empty_chart_series(self):
        now = timestamp("2026-12-04T12:00:00")
        result = dashboard.analytics_series(self.connection, now, now, now=now)
        self.assertEqual(result["series"], [])
        self.assertEqual(result["weekdayHours"], [])

    def test_summary_endpoint_payload_includes_analytics_before_closing_database(self):
        now = timestamp("2026-12-04T12:00:00")
        self.add_tool(now - 60, "check_ats_resume_fit", 1)
        self.add_visit(now - 60, "visitor", "Heilbronn", 2)
        self.connection.commit()
        self.connection.close()
        with patch.object(dashboard, "mcp_healthy", return_value=True):
            result = dashboard.payload(now - 3600, now)
        self.assertEqual(result["analytics"]["series"][0]["endpointRequests"], 2)
        self.assertEqual(result["analytics"]["series"][0]["featureToolCalls"], 1)


if __name__ == "__main__":
    unittest.main()
