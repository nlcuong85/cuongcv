# Execution and evidence

- [x] Preserve deployed reporting fixes in the release checkout.
- [x] Persist cutover and align outcome semantics.
- [x] Add durable telemetry, validation, replay protection, trusted synthetic separation.
- [x] Add ingestion health, reconciliation and revision diagnostics.
- [x] Add local operational alerts, backup, restore rehearsal and release verification.
- [x] Test malformed/partial records, replay, rotation, cutover, coverage and browser paths.
- [x] Back up, deploy pinned revision, validate production and document remaining limits.

Evidence: 73 MCP tests, 26 analytics/recovery tests, local installed-kit protocol smoke, synthetic dashboard browser acceptance, four-window on-server snapshot reconciliation, and isolated SQLite restore passed.

Production evidence: service 0.2.39; durable telemetry enabled and last write succeeded; trusted synthetic public and loopback probes generated four excluded events; reliability monitor succeeded; five public homepage tests and the private dashboard browser test passed. Backup/config rollback root: /var/backups/mezzo-release-20261207T110134Z. Daily backup and two-minute reliability timers are enabled.

The full bootstrap, workspace_current audit, checker/ATS and modern/legacy discovery smoke also passed through the public host using a temporary named synthetic relay. The relay has been stopped.

- [ ] Off-host private database copy: requires explicit approval for destination and sensitive historical payload; execution was blocked by the safety reviewer.
- [ ] External push alerts: requires an operator-owned notification destination. Systemd/journal and dashboard alerts are implemented.
- [ ] Full-host replacement drill: distinct from the completed SQLite restore exercise.
