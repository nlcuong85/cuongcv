# Analytics reliability

Approved scope: harden the private Franklee analytics system without changing historical facts.

1. Requests, operations, and completed checks must remain different measures.
2. All private request projections must reconcile over identical date bounds.
3. Missing outcomes must never become failures or zero-valued completions.
4. Persist the historical/current migration boundary; never derive it anew after retention.
5. Ingestion must survive process restarts and rotation, expose lag/rejections, and avoid replay duplicates.
6. Trusted synthetic checks must remain separate from product KPIs, without accepting public opt-out headers.
7. Release and runtime hashes, collector health and source coverage must be inspectable.
8. Restore a consistent live backup into an isolated location and reconcile counts without replacing production.
9. No raw text, IP addresses, visitor identifiers, or job materials in new telemetry.
10. Ship source, tests, migration/runbook and operator safeguards together.

Historical missing outcomes and deleted logs cannot be recovered by inference. No new customer identity tracking is authorized.
