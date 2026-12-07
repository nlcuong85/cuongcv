# Design

- One SQLite read snapshot per report; count-only legacy projection with a durable cutover watermark.
- A host-mounted daily append-only telemetry spool survives MCP container replacement. Standard output remains an operational fallback, never a second counting source.
- Server-generated event IDs deduplicate telemetry retries; IDs identify events, not people. No request body or correlation-to-person storage.
- Synthetic traffic uses a secret host-controlled credential, compared at the server, never stored in telemetry. It is excluded from product aggregates but counted in pipeline diagnostics.
- Versioned validation; invalid records and missing explicit outcomes counted visibly.
- Separate recorded attempts, completions, historical unknown outcomes and city coverage.
- Health checks assert freshness of collection rather than interpreting quiet product traffic as an outage.
- Runtime provenance and consistent SQLite snapshots support a reversible, evidence-backed release.
- Targets: collection heartbeat warning after 3 minutes, critical after 10; report reconciliation exact; restore rehearsal must preserve aggregate totals and ingestion cursor state. These are engineering targets, not a measured SLA.
