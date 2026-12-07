# Measurement and recovery contract

## What the numbers mean

- **Endpoint requests**: non-monitor HTTP requests to /mcp, including connection and discovery. Not people.
- **Operations**: recorded JSON-RPC operations, including tool calls. Not every HTTP request produces one operation.
- **Check calls**: invocations of ATS, writing or revision tools.
- **Recorded outcomes**: check calls with an explicit boolean completion result.
- **Completed checks**: recorded checker results returned over successful HTTP. Not a quality verdict, external detector result or submitted application.
- **Unknown outcomes**: check calls minus recorded outcomes. Never counted as failures.
- **City**: coarse network origin provided by trusted edge routing, never residence or customer identity.
- **City comparison**: request volume and completions only from the city-operation recording period; full historical request totals remain above it.
- **Page loads**: successful GETs of the enumerated public pages, excluding recognized monitors; not unique visitors.

Each report is a single SQLite read snapshot. The cutover watermark is persisted once and survives retention. Historic and current counts are disjoint at this minute boundary; the original mid-minute migration cannot be reconstructed at sub-minute precision.

## Reliability targets

Collect every minute; warn after 3 minutes without successful ingestion/publishing and fail after 10 minutes without ingestion. These are alert thresholds, not a retrospectively measured SLA. Quiet customer traffic is not an ingestion failure.

Requests must equal the client, trend and heatmap sums. Page loads must equal route sums. Operations must equal classified tool and protocol sums. Completed <= recorded outcomes <= check calls. City outcome reconciliation uses the same covered interval, not the full global history.

Daily telemetry files are host-mounted at /var/lib/jobmcp-telemetry and flushed by the MCP. UUIDs deduplicate events without identifying users. The collector checkpoints file position and inode; reading the same event twice does not add it twice. Malformed, duplicate, synthetic and missing-outcome diagnostics are visible.

If a telemetry write fails, stdout emits MCP_TELEMETRY_WRITE_FAILED. Durable spool mode must not merge stdout and spool blindly. Investigate and replay missing fallback events by event ID. Disk saturation is alarmed at 85%; no automatic deletion of historical aggregates or legacy records is enabled. Log and backup cleanup requires an operator-reviewed retention plan, preserving uncollected data.

## Synthetic traffic

An operator-only random credential (minimum 32 characters) enables x-jobmcp-synthetic-key. A public flag, User-Agent or arbitrary header value cannot exclude a product call. The secret never enters the event or analytics database. Set the credential in a root-readable environment file; never commit it or capture it in browser traces.

Historical tests cannot reliably be separated from real traffic. Network requests cannot substantiate unique customers, conversion or retention. Future claims require a separately approved identity/cohort measurement design.

## Deployment and recovery

- Ship the exact SHA; /etc/mezzo-traffic-release.env supplies MEZZO_RELEASE_SHA.
- Dashboard exposes file SHA256 values so deployment can be compared with the checkout.
- Daily traffic-backup.service uses SQLite's online backup API and restores into a disposable database. It compares all table counts and numeric sums, including cursors, without overwriting production.
- traffic-reliability.timer runs every two minutes and writes /var/lib/mezzo-traffic/reliability-status.json; failures are visible in systemd/journal and on the dashboard. Off-host push notifications need an operator-supplied notification destination; none is silently configured.
- Keep an off-host private backup using scripts/backup-db.sh and test that copy too. Never commit analytics DBs.
- A database restore test is not a full-host disaster recovery exercise. Rebuild the service, spool mount, tunnel and systemd configuration in an isolated host before claiming an end-to-end recovery guarantee.

## Rollback

Before deploying, preserve the current checkout tag, MCP image, active Compose files, systemd units and a consistent DB snapshot. Stop collectors before restoring databases. Prefer code rollback with additive tables preserved; never restore an old DB over newer collected data without an explicit loss/replay plan.

## Required tests

Run Python unittest discovery, MCP npm test, protocol smoke, fresh installed-kit consent acceptance, browser date filters/tooltips/mobile layout, synthetic exclusion, spool restart/replay/partial records, and a consistent production snapshot restore rehearsal. Confirm deployed source hashes equal Git.
