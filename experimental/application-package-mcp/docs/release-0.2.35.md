# Job MCP 0.2.35 — Verified checks and safer workspace updates

Previous production version: 0.2.31. Workspace kit: `2026.12.04-agent-policy-sync.1`.

## What users will notice

- The homepage now counts completed ATS checks, writing reviews and revision suggestions over the last 30 days. It does not count page views, setup, handshakes, failed checks or checks blocked by an outdated workspace.
- The private Mezzo dashboard separates tool use, website traffic and MCP network origin. It shows the share of successful calls by checker, the completion rate among tracked attempts and the cover-letter subset without counting it twice. Date selection includes a rolling 30 days, custom dates and all recorded time.
- Request origin is where a connection reached the service from. A hosted AI client or proxy can make it appear in another country. It is not a user's residence, how they found Job MCP, or a measure of visitor-to-user conversion.
- Workspace refreshes now keep the same core rules across AGENTS, CLAUDE, COPILOT, GEMINI and GitHub Copilot's native instructions. Copilot's supporting files and the plain-language style guide are checked for drift. Managed updates make backups and preserve personal files and notes outside managed sections.
- Fresh workspaces no longer include a fake job or candidate writing sample. The examples remain available in the repository documentation.
- The ATS, writing and revision tools require a current workspace manifest. The bundled local wrapper attaches it automatically. If it is stale or missing, update the kit in the existing workspace before retrying.
- The bundled public templates use Latin Modern Roman. The cover-letter gate checks the embedded fonts and requires review of the rendered file before release.

## Data and rollback

The collector adds outcome tables without replacing historical traffic. Older HTTP-only logs remain visible as operational activity, but are never backfilled as successful checks. Until verified outcomes arrive, the homepage displays an unavailable state; it labels partial coverage once checks are recorded.

No candidate text, identity, raw IP or geography is included in the public snapshot. The private dashboard retains only the existing coarse origin data and aggregate counts. No public analytics API was added.

Deploy the MCP container and Franklee collector/dashboard as a coordinated release; the Mezzo relay does not need changing. The public snapshot format changes with this release. For rollback, restore the previous container image and Franklee dashboard files together, then let the previous collector regenerate its snapshot. The additive SQLite tables do not require restoring an old database unless data recovery is necessary.
