# Job MCP privacy and web overhaul — manual cases

CITY-01–05 and OPS-02/04. Use a disposable SQLite database, controlled clock and synthetic events. Verify exact counts through the private summary and public projection; use no production records.

Source of truth: the named case rows in the local Kiro spec `kiro/specs/job-mcp-privacy-and-web-overhaul/tests.md`. Each row defines the actions, expected result and evidence to collect. Save runtime identity, fixture revision, pass/fail/blocked status and artifact paths. A prior production screenshot or a mocked API response is not a pass for this release.
