# Local release evidence

Candidate: `codex/jobmcp-privacy-web` on base `caa65e9`, service `0.2.38`, kit `2026.12.06-privacy-preview.1`. Job MCP: `http://127.0.0.1:15956/`; seeded fixture Mezzo: `http://127.0.0.1:15957/traffic`. No production writes or candidate-data migration.

| Area | Verified locally | Not proved or not approved |
|---|---|---|
| Workspace and managed permission | Fresh download and checksum, strict boot, remote local-service audit, preserve candidate note on reinstall, detect tampered policy. Capture proves decline has zero sends; SEND authorizes one; ALLOW WORKSPACE enables later non-interactive audit, ATS, writing and revision calls. Sensitive alert, changed destination, concurrent dispatch, expiry and revoke stop sending. Redirect and incomplete replies neither forward nor retry, create no review file, and release the dispatch lock. The bundled Codex CLI (0.174.0-alpha.17, GPT-6.2 Sol) independently ran the installed managed ATS caller for a second synthetic job under the existing grant; the capture verified the call and real score. | No manual desktop UI registration or non-Codex client verified. An agent that bypasses the managed caller does not get this guarantee. Final authorization duration and category scope pending owner signoff. |
| SOP | Installed SOP takes the real local MCP writing result, checks risk and blocks finalization after the artifact changes. Unit coverage exercises job-type confirmation, CV/ATS and review gates, interview, and cover-letter export. | No full approved onboarding-to-PDF replay driven by a native desktop agent. Do not equate local artifact hashing with authenticated provenance of a result file. |
| HTTP and graphics | Modern and legacy MCP discovery; Chrome verifies the mark, mobile page width, motion pause/reduced motion, Docs, technical sequences, full-size assets, editable downloads and text alternatives. Astra's technical sequences passed NexCanvas postflight. | Owner visual review not implied. |
| Count-only telemetry | Disposable dashboard tests; local browser filters and tooltips; homepage checks view. SQLite restore fixture preserves its replay cursor, processes a partial line exactly once, resumes rotation, and excludes legacy identifiers from the new summary. No private candidate files were needed. | Live trusted-edge configuration, actual log cutover, retention and rollback rehearsal against the approved operator plan, and public city policy. |
| Privacy notice and release | Preview describes which excerpts are sent, permission, and revocation without an acceptance wall. Retention inspection is read-only. App omits error content from service logs. Current public Home, Start and Privacy returned no Set-Cookie headers in an anonymous GET probe. Verified the new analytics-off switch keeps health, initialization and the homepage online while suppressing usage events and stale figures. | Reviewed operator/processor/rights wording, approved retention and treatment of historical data, geo ingress and explicit production approval. See [production readiness and conservative defaults](production-readiness.md). |

Repeat the non-interactive consent acceptance only on the synthetic local fixture:

```sh
TEST_MANAGED_SEND=1 MCP_URL=http://127.0.0.1:15956/mcp npm run test:onboarding-workspace
MCP_URL=http://127.0.0.1:15956/mcp npm run smoke:remote
BASE_URL=http://127.0.0.1:15956 MEZZO_TEST_URL=http://127.0.0.1:15957/traffic PLAYWRIGHT_BROWSER_CHANNEL=chrome npm run test:browser
```

The test runner emulates an authorization response in an isolated pseudo-terminal for synthetic data. A real user's approval must never be scripted.

Final local regression summary: 71 MCP tests, 28 Chrome checks (including the seeded real dashboard), 14 Mezzo tests and seven successful NexCanvas postflight reports for the served figures.

Owner follow-up: the updated preview at `http://127.0.0.1:15958/` displays no city/request-origin breakdown by default, even with a populated legacy-compatible snapshot; the verified successful-check count remains. The privacy preview links the approved owner/reviewer email. Chrome confirmed Home → Start → Back → Privacy at 390px and 1440px. Both public CV samples were visually inspected and rendered to one A4 page each; before/after output was pixel-identical under the same settings. The 71-test MCP suite passed after these changes.

The homepage Start setup button was within the first viewport with no page overflow at 320, 390, 768 and 1440 px. Motion evidence: `/private/tmp/jobmcp-motion-390.mp4`, `/private/tmp/jobmcp-motion-1180.mp4`, and `/private/tmp/jobmcp-motion-reduced.png`. These captures do not replace the human tab chrome and before/after print checks.

Retention policy rehearsal: in `ops/mezzo-traffic-dashboard`, run `python3 scripts/retention_rehearsal.py`. The 14-day operational-log, 90-day aggregate and 30-day backup cutoff rules passed. The script tests exclusions and restores a disposable SQLite snapshot after simulating removal in memory. It does not activate or verify production expiry, or read provider logs.

Website logo follow-up: Astra compared a thin ink line, a heavy relief, and a refined antique-gold silhouette at header scale. The third is integrated in the local preview at `http://127.0.0.1:15963/`. Chrome captures: `/private/tmp/jobmcp-gold-logo-390.png`, `/private/tmp/jobmcp-gold-logo-1440.png`, and `/private/tmp/jobmcp-gold-favicon-tabs.png` (light/dark surface comparison, not native tab UI). Logo source and favicon changed; diagram-icon experiments are not served.
