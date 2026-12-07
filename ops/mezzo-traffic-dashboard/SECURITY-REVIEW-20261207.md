# Scoped source security review — analytics release

Verdict: PASS for this authored change, with inherited dependency warning.

Scope: changed TypeScript telemetry/HTTP integration, Python collector/reporting/recovery, private HTML, systemd and tests. Manual source/data-flow review plus behavioral tests; not a penetration test or certification.

Checked: SQL parameterization for HTTP dates and event values; date-range bounds; output escaping; trusted source paths; fixed subprocess argument arrays; no arbitrary HTTP-triggered command execution or file writes; root-only synthetic credential handling; timing-safe exact comparison; no credential in event payloads; private backup file mode; tailnet-only dashboard; loopback-only origin; no request text, IP addresses or person identifiers in new events; atomic aggregate publication and transactional cursors.

No new third-party dependencies. Existing npm audit reports one moderate finding, not remediated by changing dependency versions in this release. Review that advisory in the next dependency-only change.

Operational trust: host root controls the spool, credentials and expected hashes. Root compromise is outside this feature's guarantees. Invalid input is counted and rejected. Restores execute only in disposable directories; live DB replacement is not automatic.

Storage: spool and backups are private and retained; disk alerts do not replace capacity planning. No silent raw-log/aggregate deletion is enabled.
