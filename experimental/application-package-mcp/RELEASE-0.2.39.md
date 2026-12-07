# Job MCP 0.2.39 — analytics reliability

- Durable host-mounted, flushed telemetry with server-generated event IDs.
- Operator-authenticated synthetic checks excluded from product aggregates.
- Reconciled private historical/current request reporting and explicit migration watermark.
- Outcome coverage, completion semantics, aligned city comparisons and collector diagnostics.
- Versioned runtime hashes, recurring checks, consistent backups and isolated restore rehearsal.
- No historical facts relabelled; no new person identifiers, IP addresses, request text or candidate data collected.

The managed client kit is intentionally unchanged at 2026.12.06-privacy-preview.1: this release changes service telemetry and private operations, not client files.

## Limits

Historical missing outcomes and synthetic events cannot be reconstructed. A SQLite restore rehearsal does not prove full-host recovery. Off-host database copying requires explicit approval; external notifications require an operator-owned destination. No blanket uptime or losslessness claim is made.
