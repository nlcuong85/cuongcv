# Mezzo six analytics views — manual acceptance cases

Run against a temporary seeded dashboard database before release, then repeat the key checks against production.

1. **City ranking and interactive share pie** — choose 30 days; confirm the city bars and pie use the same request totals and percentages. Select a legend item and a slice; the city table should open and filter to that location. “Other / unknown” should filter to suppressed/small/unknown locations. Clear the filter and confirm all rows return. Locations under 10 visitor hashes must be grouped in the pie.
2. **Tool usage by category** — confirm ATS match, writing check, revision suggestions, setup/support tools, and protocol operations have separate totals. Counts represent invocations, not people. No city-level tool attribution should be implied.
3. **Daily / monthly activity** — confirm endpoint requests, feature checks, setup/support, and protocol operations follow the selected date range. Each row has its own vertical scale, so compare trends within a row, not heights between rows. Long ranges use month buckets.
4. **City scatter** — confirm each dot is one city, with visitor-hash estimates on the horizontal axis and MCP endpoint requests on the vertical axis. Hover/focus should expose city and values; page must explain that hashes are not people.
5. **Weekday/hour heatmap** — confirm seven weekday rows and 24 hours, with Europe/Berlin explicitly named. Empty ranges should show a clear no-data message instead of a blank chart.
6. **Country comparison bars** — confirm country shares are based on `/mcp` requests in the selected range and match the country table; remaining rows are grouped as Other countries.
7. **City-filtered MCP usage** — choose a city in “What the MCP was used for in each city”; verify the bars and operation table show only that city for the selected date range. Confirm ATS, writing, revision, setup/support, other tools, and protocol methods are separated, and each share is calculated from all recorded MCP operations in that city/range. Verify feature-check attempts and successful outcomes remain separate. The table must not show visitor hashes, IPs, sessions, or submitted text. Before telemetry coverage begins, show a clear no-data message; do not backfill old calls by matching minute timestamps to city visits.

Cross-view checks:

- 30-day is the initial selection; all charts use the same date bounds.
- Changing the range or refreshing resets any old city filter so the note, legend, and table stay in sync.
- Test 1 day, 30 days, all time, and custom dates, including a one-day range.
- Test seeded data, empty data, unknown-only location data, and a range with no feature calls.
- City-attributed operation counts begin only when the updated MCP telemetry is collected; historical tool calls must not be assigned to cities by timestamp matching.
- At 1440px, 768px, 390px, and 320px widths, there is no document-level horizontal overflow or clipped chart. Tables may scroll within their own container.
- No browser console errors, failed summary requests, or server error state.
- This dashboard is counts/usage analytics only. It does not show real monetary cost, user conversion, or a link between city origin and specific tool calls.
