# Job MCP privacy and web overhaul — manual cases

PRIV-01–03, SEND-01–06, HOME-01–04, FIG-01–03, NAV-01–03, OPS-01/03 and REL-01. Use the rebuilt loopback service and synthetic workspace; do not use production for confirmation or logging tests.

Source of truth: the named case rows in the local Kiro spec `kiro/specs/job-mcp-privacy-and-web-overhaul/tests.md`. Each row defines the actions, expected result and evidence to collect. Save runtime identity, fixture revision, pass/fail/blocked status and artifact paths. A prior production screenshot or a mocked API response is not a pass for this release.

FIG-04: On Technical Flow, the detailed review and bootstrap NexCanvas sequences preserve the old diagrams' technical depth, not their format. Both show a full happy path, separate stop or recovery branches, and a safety boundary. Open the full-size PNG and download the editable Draw.io for both; on phone only the diagram panes scroll. Check the standing permission, distinct review loops and checksum-verified installer. In Docs, compare the different shapes of the setup path, package split, ATS merge, interview branch and data boundary.

HOME-05: Verify the Astra-authored Vũ Môn seal renders at header and favicon scale. Check the larger wordmark and maker credit at 390px and 1440px without horizontal page scroll or a hidden navigation item.

FIG-05: Compare the seven public diagrams in reading view and Fit entire diagram at 390px and 1440px. Confirm larger titles and descriptions, arrows readable, local pane scroll only, whole-figure view restores reading view, and editable downloads match the heavier arrows.

CITY-06: With a populated snapshot containing city data, Home shows the two separate 30-day measures: total MCP calls and successful checks. No city information appears. Missing coverage remains unknown rather than zero.

FEEDBACK-01: From the homepage footer, open Privacy at desktop and mobile widths. The feedback notice explains separate storage, optional name, no public lookup, and how to ask the operator for removal. Reading this notice must not submit feedback or contact MCP.
