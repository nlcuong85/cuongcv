# Job MCP production readiness — review copy

This is the privacy rollout gate, not a published privacy notice. The operator approved shipping the tested website, count-only analytics and managed client separately, without changing production retention or publishing an unverified final notice. Preserve existing log rotation, leave geography off, and do not delete any historical logs or records.

## What we verified

- Franklee: checkout `caa65e9`, running Job MCP `0.2.37`, healthy on port 5920 at the previous check. Read-only recheck confirmed the same revision, active dashboard, collector and Cloudflare tunnel. Docker still reports JSON logs capped by size (50 MB × 3 files); that is **not** an age-based retention period. No identifiable Job MCP age-based cleanup timer appeared in the inspected systemd timer inventory; this does not exclude other maintenance mechanisms or provider policies.
- Docker publishes port 5920 on IPv4 and IPv6 wildcard binds. A prior Cloudflare location transform is not proof that every request enters through controlled ingress. Keep geography off unless alternate ingress is isolated and original geography headers are stripped/replaced.
- Local candidate: original documents remain in the workspace; the managed CLI previews an allowlisted safe manifest or a selected text packet, using a local approval or scoped standing permission. Server review is transient in the candidate app. App-level telemetry excludes request content and persistent visitor identifiers. This does not verify edge, host, AI client, or vendor settings.
- Local tests covered an online SQLite snapshot, restart from the saved cursor, handling a partial trailing log line, rotation and excluding legacy identifiers from public output. The new retention inspection tool is read-only and excludes raw logs, backups, candidate files and legacy data.

## User-facing notice draft

**Who to contact.** Job MCP is operated by Le Cuong Nguyen, who reviews privacy questions. Email `nlcuong999@gmail.com`. The operator approved publishing this name and email. Do not reuse a private address or phone number from a candidate CV. Assess any additional legally required provider details separately.

**What stays on your device.** Job MCP cannot open your folder. Original CVs, photos, signatures, drafts and writing samples stay in your workspace. Your AI app may process those separately under its own policy.

**When you ask for a remote check.** Job MCP receives the selected text and review mode, or the relevant CV text and job description for an ATS check. A managed folder audit sends only its safe version and structure fields. The app processes the selection to return feedback; it does not save that selection to the local Job MCP service database or its application analytics. Review and remove details you do not want to send. This is not a guarantee about your AI app, network provider or ingress logs.

**Your choice in the managed client.** You can approve one request, let your agent send in-scope requests from that workspace for the stated duration, or continue locally. You can revoke permission at any time for future sends. This product control authorizes the agent’s action; it does not by itself determine the operator’s GDPR lawful basis. Direct MCP clients may not use this managed approval flow.

**Service and usage logs.** Publish only the validated fields, purposes, recipients and retention periods for ingress/security logs, usage aggregates, the active snapshot, operational backups and legacy data. The operator approved two 30-day homepage metrics: total MCP calls (rounded, includes setup and connection) and successful checks. No city or person breakdown is shown. Confirm processor and transfer facts before saying where processing occurs or who may receive data.

**Rights.** Add the applicable access, correction, deletion, restriction, portability, objection and complaint details, accounting for purpose and lawful basis. Name the appropriate supervisory authority after confirming operator facts. Do not promise deletion from third-party clients or systems outside the operator’s control.

Primary official references for review: [GDPR, especially Arts. 5, 6, 9, 12–14, 28 and 44–49](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), [TDDDG § 25: access to or storage on a user’s device](https://www.gesetze-im-internet.juris.de/ttdsg/__25.html), [DDG § 5: provider information, where applicable](https://www.gesetze-im-internet.juris.de/ddg/__5.html). Check the complete web ingress for device storage before deciding whether a website banner is needed. A server-side count does not, by itself, establish whether a banner is required.

## Operator decisions before release

| Decision | Conservative recommendation | What needs confirmation |
|---|---|---|
| Workspace authorization | Keep the tested opt-in 30-day grant scoped to the current workspace, endpoint and managed check types, with revocation and no automatic retry after uncertain results. | Duration, categories and disclosure text. |
| Public and private geography | Operator approved homepage call and check totals without geography. Keep origin collection off until ingress is verified. The private dashboard retains city support; the public renderer ignores city fields even if a snapshot supplies them. | Verify ingress and approve minimum-volume/suppression rules before any geographic rollout. |
| Logs and aggregates | Set separate age limits for edge/security logs, new aggregates and backups; dry-run the aggregate limit before application. Do not migrate or delete legacy records in this release. | Actual periods, processor settings and authority to delete. Docker byte/file rotation alone is insufficient to confirm an age limit. |
| Notice | Public name and email approved. Publish the final notice only after review of purposes and legal bases, recipients, transfers and rights. | The processor and transfer facts, confirmed retention limits, rights and any appropriate legal review. |
| Supported clients | The bundled Codex CLI completed a later check under the existing workspace grant. Treat this as the supported command-line path tested locally. | Manual client registration/UI acceptance is still distinct; do not claim every client passed. |

### Limits approved for local testing (not active)

- Operational logs under our control: 14 days; confirm the Cloudflare and hosting-provider policies separately before making any claim about their logs.
- New private count-only aggregates: 90 days; expose only the existing 30-day public totals.
- Release database/config backups: 30 days, except approved incident/legal holds. Existing historical visitor records and backup files are outside this cleanup; inventory them and agree a separate treatment.
- Start with a read-only count of what would be affected, verify a fresh restorable backup, and review provider terms and the notice. Do not schedule deletion or publish these durations until the controls support them.
- Local rehearsal passed on 6 December 2026: 14/90/30-day cutoffs, exactly-on-cutoff preservation, holds/exclusions, read-only aggregate plan, in-memory removal and online SQLite restore. The rehearsal accepts no production path and touches no real logs or backups. The live age limits and provider facts remain unverified.

## Cutover and rollback

1. Pin candidate app SHA/image, current private dashboard artifact, Franklee checkout revision and runtime health. Back up the Compose and systemd configuration separately; use the repo’s online SQLite backup and verify it without fetching raw request logs. Record snapshot time and collector cursor.
2. Leave live data unchanged during rehearsal. In a clone of the SQLite database, confirm the new reader does not emit historical user identifiers, rebuild the public v2 snapshot from counts, and compare the private and public windows. Separately verify same-origin public browser requests and whether any edge injects tracking scripts or cookies.
3. Roll out the new reader and writer as a coordinated change after approval. Keep geo disabled unless ingress is verified. Record the new request event coverage boundary. Verify both MCP protocol eras, archive bootstrap, homepage and dashboard/relay, using synthetic requests with distinct markers that must not appear in analytics data.
4. If analytics misbehaves, pause collection/public publication and set `APPLICATION_MCP_DISABLE_USAGE=1` on the **new** service. It keeps core operations online, stops both usage event streams, and hides numbers from existing snapshots. Disable before restarting any unresolved path. Do not restart the old writer as-is: it may resume identifier logging. If application code itself must roll back, first build and test a compatible no-hash writer or stop the service until safe.
5. Restore only if the database is actually damaged, using a verified snapshot and its cursor together. Preserve current data separately before restoring. Recheck replay once and verify no unapproved legacy-data history or geographic rows appear.
