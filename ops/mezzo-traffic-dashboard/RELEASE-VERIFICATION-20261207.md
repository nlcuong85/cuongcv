# Analytics release evidence

## Verified

- 26 Python tests: reconciliation, explicit outcome semantics, replay, partial lines, rotation, invalid records, synthetic exclusion, stable watermark, restore and monitor failures.
- 73 MCP tests; no new dependencies.
- Local complete-kit/protocol smoke passed in legacy and modern modes.
- On-server production snapshot: request/client/trend/heatmap, page-route, operation, outcome-bound and aligned city assertions passed for 1, 7, 30 and 90 days.
- A private on-server SQLite backup was restored into a disposable database; table counts and numeric sums matched. No live restore occurred.
- Private dashboard browser test: four presets, city filtering, keyboard tooltip, invalid-range response and 390px fit.
- Five public browser tests: desktop/mobile branding, reduced motion and animation timing.
- Production telemetry reports durableEnabled=true and lastWriteSucceeded=true.
- Public and loopback operator-authenticated synthetic initialize probes returned 200; four telemetry events were excluded. Secret was not printed or stored in events.
- Full public bootstrap/tool smoke passed in legacy and modern protocol modes through a temporary loopback verification relay on Franklee. The relay used the fixed public hostname and operator-authenticated synthetic tagging, retained the modern method/name headers, and was stopped after testing. No edge rule was weakened.
- Reliability monitor returned ok=true; daily backup and two-minute monitor timers enabled.

## Explicitly not claimed

- No retrospective reconstruction of missing historical outcomes or customer identity.
- No off-host database copy: safety review requires explicit approval of sensitive historical payload and destination.
- No external alert delivery without a notification destination. Current alerts are local systemd/journal, status JSON and dashboard.
- No independent replacement-host disaster recovery drill. Database restore verification is narrower.
- The legacy Cuong job-replay script stops at its missing permission fixture; no consent gate was disabled. The maintained installed-kit protocol and managed-send acceptance paths were verified separately during this release work.
- Earlier direct public smoke attempts stalled; the script now has a deadline. The completed public workflow verification used the named release client via the temporary relay, not an unrestricted claim about every third-party client or user agent.
