# Mezzo six analytics views — manual acceptance cases

Run against a temporary seeded dashboard database before release, then repeat the key checks against production.

1. **Three city views in one section** — confirm “MCP requests by city” contains exactly the request ranking, interactive share pie, and visitor-versus-request scatter. Every named city must use the same color in all three views; grouped small/unknown locations share the muted “Other” color. Select a legend item and a slice; the city table should open and filter to that location. “Other / unknown” should filter to suppressed/small/unknown locations. Clear the filter and confirm all rows return. Locations under 10 visitor hashes must be grouped in the pie.
2. **Tool usage and named operations** — confirm the main bars show only ATS match, writing check, and revision suggestions. Setup/support and protocol totals are separate. Expand “See every named tool and protocol operation”; confirm each row has a plain-language explanation, calls, and HTTP errors. In particular, `tools/list` (available tools discovery), `tools/call` (tool invocation), initialization, and resource/prompt operations should no longer be hidden inside one unexplained total. Counts represent calls, not people.
3. **Daily / monthly activity and hover** — confirm endpoint requests, feature checks, setup/support, and protocol operations follow the selected date range. Each row has its own vertical scale, so compare trends within a row, not heights between rows. Hover and keyboard-focus several points and confirm the exact date, category, and count appear. Long ranges use month buckets.
4. **City scatter and hover** — confirm each dot is one city, with visitor-hash estimates on the horizontal axis and MCP endpoint requests on the vertical axis. Hover and keyboard-focus expose city and exact values; the page explains that hashes are not people.
5. **Weekday/hour heatmap and hover** — confirm seven weekday rows and 24 hours, with Europe/Berlin explicitly named. Hover and keyboard-focus cells to expose weekday, hour, timezone, and exact request count. Empty ranges should show a clear no-data message instead of a blank chart.
6. **Country comparison bars** — confirm country shares are based on `/mcp` requests in the selected range and match the country table; remaining rows are grouped as Other countries.

Cross-view checks:

- 7-day is the initial selection and reset target; all charts use the same date bounds.
- The YouTube / Invidious section is absent. The WordPress table contains no `sinewiz.me` row.
- Changing the range or refreshing resets any old city filter so the note, legend, and table stay in sync.
- Test 1 day, 30 days, all time, and custom dates, including a one-day range.
- Test seeded data, empty data, unknown-only location data, and a range with no feature calls.
- At 1440px, 768px, 390px, and 320px widths, there is no document-level horizontal overflow or clipped chart. Tables may scroll within their own container.
- No browser console errors, failed summary requests, or server error state.
- This dashboard is counts/usage analytics only. It does not show real monetary cost, user conversion, or a link between city origin and specific tool calls.
