# Job MCP run diagnostics and feedback

Local candidate: 0.2.44 / 2026.12.17-workspace.5. No production changes.

## What users and agents do

1. The installer or managed ATS/CV/cover-letter runner reports a failure and prints a local run ID. It does not silently reattempt the operation. Existing workspaces use the side-by-side installer and keep their original files.
2. The agent explains the stop in simple language. If the user wants a retry, it reuses the same command with `--retry-run <run_id>`. A changed draft needs a new check and all existing text-sharing approvals still apply. Each outbound attempt has a new request ID.
3. Use the runner's `report-preview --run-id <run_id>`, or the reviewed installer with `--root <folder> --report-preview <run_id>` if setup did not finish. This reads the latest local receipt and returns a fixed, copyable note. No request goes out.
4. After the user approves the exact note and optional identifying fields, the agent invokes the native `submit_user_feedback` tool with `confirm_store: true`. The client must still enforce its own approval controls; a tool parameter is not proof of human consent. If the native tool is unreachable the report stays unsent, and the same text can be copied to the operator.
5. If the client refused to start the connection or installer, no runner can log that step automatically. The agent can offer a manually written preview without faking a run ID.

## Data and operations

- Local receipts are workspace-scoped, not account-scoped. The local matching hash prevents reusing a draft retry ID for a different file revision; it is not part of any network diagnostic event. Local receipts are separate from user content and automatic sharing is off.
- Separate permission is required for `diagnostics-sharing on` (workspace) or the installer's `--share-diagnostics` (one attempt). `diagnostics-sharing off` stops automatic sends. Events made before opt-in are not sent retroactively. A previously opted-in but unacknowledged event gets at most one replay, with the same event ID, on an opted-in retry. This never repeats a document check.
- `JOBMCP_DIAGNOSTICS_ENABLED=1` is an explicit server-side flag for `POST /diagnostics`. This is a separate, bounded write-only route, off by default. It takes up to 2 KiB of allowlisted metadata; no uploaded files, free text, URLs, paths, IPs, user identifiers or document hashes. Browser-origin submissions are rejected, and the existing server token rule is respected.
- The existing private feedback SQLite file stays in place. Its `feedback` table gains a nullable `run_id` on first write. Historical rows and receipts are unchanged. Opted-in events go in a separate `diagnostic_events` table; logs and public analytics are unchanged. The private SQL view `diagnostic_run_status` distinguishes completed, failed then recovered, user declined, and no completion recorded. It is not connected to the Mezzo UI in this change.
- Budget is 60 accepted events per minute and 2,000 per day. Events past 30 days are pruned on the next ingest (no idle-time purge job yet). Operator release review must decide whether to schedule independent pruning and add ingress-level throttling before powering on the endpoint. As with all opt-in anonymous telemetry, counts are not a population report or proof that a session is abandoned.

## Local verification

`npm test` includes a real loopback service, downloaded installer and archive,
fresh and side-by-side legacy workspaces, request IDs across retries, report
preview and approval with diagnostics off, a persisted receipt comparison,
HTTP errors and tool-level errors inside HTTP 200, opt-in and server-disabled
checks, an additive migration, and rejection of oversized and unexpected data.

Security review: approved for local sandbox testing only. No new dependencies,
credentials, production writes, container images or CI changes. The test
fixtures use synthetic data and a disposable SQLite database. Production
enablement/retention, a deployed ingress rate limit, and browser/AI-host
acceptance remain separate review steps.
