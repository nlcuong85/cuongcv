# Implementation Plan

Design and local batch execution approved. See [requirements](requirements.md), [design](design.md), [acceptance cases](tests.md), and [local verification](local-verification.md). Completion is recorded per acceptance gate. Production approval is separate.

**Model ownership:** GPT-6 Luna at high reasoning or GPT-6.2 Sol handles code, data, integration, and tests. GPT-6.2 Astra owns the bespoke SVG mark, Dragon Gate animation, and NexCanvas assets. If Astra is unavailable, flag it before reassigning the visual work. The integrating model still verifies the assets in the actual served application.

**Inputs that must not be guessed:** Approved retention and handling of historical hash data; public city thresholds and rounding; reviewed privacy notice and processor facts; send scope, review-round and retry policy; approved visual/copy direction. Track unresolved inputs against the task they block. A synthetic fixture may use labeled sample values; production must not inherit them. No production deploy, real-data deletion, or change to operator disclosures is authorized by this plan.

## Tasks

- [x] 1. Create the local baseline and manual QA fixtures
  - Pin the source revision, service/kit identity, and comparison screenshots. Create the scoped manual testcase sources under `experimental/application-package-mcp/qa/manual-testcases/` for privacy, managed send, homepage, navigation and diagrams, and `ops/mezzo-traffic-dashboard/qa/manual-testcases/` for city counts and cutover. Map case IDs from `tests.md` before updating automation. Seed a disposable SQLite database, fresh/drifted synthetic workspaces, document markers, and capture endpoints. Record exact BASE_URL and identify existing coverage to preserve.
  - _Requirements: R2, R3, R4, R6, R7, R8, R9, R10, R11_

- [ ] 2. Implement count-only telemetry, migration and analytics projection
  - Local count-only projections, no-hash fallback and SQLite cursor restore passed. Operator approved 30-day call and successful-check totals with no city rows even if an input snapshot includes them. Production cutover remains pending; no live changes.
  - In the service producer, remove persistent visitor identification; emit separate website, MCP-request and tool-outcome events, with trusted city/country or Unknown. Preserve success semantics: HTTP 200 from a blocked check is not a completed check. Reject untrusted geography and ensure logging contains no document payloads or credentials.
  - Update the collector, SQLite aggregation and versioned public snapshot together. Record the cutover boundary and commit source checkpoints with aggregates. Test restart, rotation, overlapping producers, repeated events, schema mismatch and no-hash rollback. Do not query or re-label legacy visitor hashes in the new dashboard; no historical import or removal without approval.
  - Update private dashboard filters/labels and public activity rendering. Preserve a seven-day dashboard default and 30-day public scope, clearly separating requests from checks and stale/unavailable from real zero. Add threshold and suppression tests, including inference across displayed aggregates, using the approved rule.
  - _Requirements: R2, R4, R8, R9, R11_

- [x] 3. Implement and verify the managed local send gate
  - Local proof includes a real independent bundled Codex CLI on the downloaded kit. This does not claim coverage of every desktop GUI or set the production permission policy.
  - In the kit client, Python SOP, workspace audit and managed instructions, add local packet preparation, exact preview and scoped affirmative approval. Minimize ATS, writing, interview and manifest data separately. Preserve local eligibility, distinct existing quality loops, and receipt requirements. Keep policy, kit manifest/version and all managed agent entrypoints aligned; exercise fresh and drifted workspace installs without replacing user-owned files.
  - Bind dispatch to an exact single request or an explicit, revocable standing permission for the local workspace, selected tools, categories, destination, policy version and expiry. Allow ordinary later jobs and review rounds unattended under a valid workspace grant. Validate destination and prevent forwarding document payloads to another origin. Serialize duplicate submissions. Distinguish no send, rejection, confirmed result and uncertain result; stop on mismatch or denial and never stamp an uncertain or blocked result. Do not weaken existing server validation or claim third-party tools use the managed flow.
  - Add synthetic capture/CLI integration tests and a real supported desktop-client check for SEND-01–06 and OPS-03. Prove refusal transmits no payload, the first packet matches the preview, changes in scope require new approval, and timeouts cannot silently retry or mark a result ready.
  - _Requirements: R3, R4, R8, R11_

- [ ] 4. Implement the notice, shared claims and technical retention controls
  - Operator approved the public contact: Le Cuong Nguyen, nlcuong999@gmail.com. Notice draft, protected read-only retention audit and log boundary tested. The 14/90/30-day policy passed local rehearsal; production enforcement, provider settings, the lawful basis and final rights wording remain open.
  - Replace the existing privacy summary with content backed by the approved data map; link from the footer, setup and local pre-send flow. Preserve site access without an acceptance wall. Encode and test the approved retention policy in a disposable environment, with dry-run/inspection and protected exclusions. Do not enable live historical deletion here.
  - Update runtime logging and failure handling so synthetic payload markers cannot reach application or analytics stores. Map edge, proxies, backups and vendor settings to verification status. Keep direct-client limitations and original-files-versus-selected-text wording consistent across owned surfaces. Add PRIV and OPS coverage; a blocker in any required live configuration remains a blocker, not a passing mocked test.
  - _Requirements: R1, R3, R4, R8, R11_

- [x] 5. Author and integrate the refreshed homepage and original visual assets
  - Local logo, artwork, full motion captures, phone and desktop setup CTA, navigation and pause/reduced-motion verified. Reviewed phone/desktop screenshots and both one-page A4 CV samples. Before/after print pixels match under identical Chrome settings. Browser tab appearance in actual light/dark chrome remains unverified.
  - Astra: produce the carp-to-dragon SVG and small favicon variant, plus a self-contained Dragon Gate animation with a swimming group, a visible failed leap/re-entry and a distinct successful transformation. Provide editable sources, light/dark tab previews, full-cycle phone and desktop recordings and a reduced-motion still. No external assets or changes to protocol and data contracts.
  - Luna/Sol: implement the approved plain-language hero, example, maker note and single first-viewport setup CTA. Preserve the checker comparison and feature coverage, keep counts below the main message, integrate the mark and accessible pause/reduced-motion controls, and keep secondary route changes scoped. Maintain the Examples PDF and both A4 print layouts while making phone previews usable.
  - Add focused HOME/NAV browser checks using roles and names, stable hooks where needed, stale or missing snapshot and asset states, keyboard and clipboard refusal, responsive first viewport, and desktop/mobile visual evidence. Compare the rendered copy and assets with the approved previews.
  - _Requirements: R5, R6, R8, R9, R10, R11_

- [x] 6. Author and integrate NexCanvas diagrams for Docs and Technical Flow
  - Astra: author the two technical views and all five Docs figures using the approved visual references. Include distinct role icons, labeled arrows, required approval/failure paths and useful titles/descriptions; keep public figures free of private operations and internals. Deliver validated NexCanvas contracts, editable Draw.io, same-source exports, source revision/asset provenance and render evidence.
  - Luna/Sol: wire source and exports into the rebuild, supply text equivalents and mobile full-size access, preserve section anchors and explicitly handle old SVG/PlantUML URLs. Add FIG-01–03 plus route regression proof in Chrome; visually inspect every figure rather than relying on asset availability alone.
  - Review correction: Docs must use different structures for linear setup, two application outputs, two ATS inputs, the optional interview path and the selected-text boundary. Technical Flow must use the two detailed native NexCanvas sequences as primary diagrams, with protocol, permission, error/recovery and local SOP steps preserved. Old PlantUML remains accessible at legacy asset routes only, not displayed on Technical Flow. Verify FIG-04 against the rebuilt route.
  - Legibility follow-up: larger type, heavier arrow shafts and heads, high-resolution PNGs rendered from the shipped editable sources, contained reading mode with Fit entire diagram, and text alternatives at both phone and desktop sizes (FIG-05).
  - _Requirements: R6, R7, R8, R10, R11_

- [ ] 7. Build repeatable release verification and rollback safeguards
  - Local rollout/rollback procedure, consistent backup, disposable restore, safe usage-off fallback and full browser suite verified. Final release reconciliation depends on the open notice, geo/cutover policy and applicable owner review.
  - Add or update checks that verify the release SHA and health response, both public MCP discovery modes, complete fresh workspace bootstrap, maintained-client boundaries, route/assets and private-dashboard/public-snapshot parity. Exercise failure and recovery in fixtures. Rehearse restoring disposable state without reviving hashes, double-counting, or rewriting a candidate workspace.
  - Reconcile every criterion against its evidence; mark blocked and unverified paths explicitly. Verify each UI case on the rebuilt local artifact and record screenshots, copy review, protocol traces, and origins of any legitimate remaining gaps. Live deployment is a later separately authorized action, not part of this coding task.
  - _Requirements: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11_

## Milestone review stops

Use the fresh local service at `http://127.0.0.1:5943` unless another loopback port is documented; run the collector against a throwaway database. At each stop, rebuild/restart, assert runtime identity, run the focused checks, inspect the actual UI or client flow, and hand over a short manual pack with the exact URL or CLI entry point. Record evidence under `output/playwright/job-mcp-privacy-and-web-overhaul/<run-id>/` and update the UX matrix and runtime proof. If a failure belongs to an earlier task, fix it there and rerun affected downstream checks.

| Stop | Local review | Manual cases and automated proof |
|---|---|---|
| A · After 2 | Read homepage activity and fixture dashboard. Compare request and successful-check counts; choose a different city/date, then see the stale state. | CITY-01–05; SQLite collector/oracle and Playwright activity specs; prior dashboard filter regression |
| B · After 4 | In a real local client, preview and decline, then approve a synthetic check; compare what went out. Open `/privacy` and compare the stated boundary. | SEND-01–06, PRIV-01–03, OPS-01–03; request capture, workspace and log tests; prior onboarding and document checks |
| C · After 5 | Open Home on phone and desktop, start setup, inspect mark and favicon, then pause or disable motion and open an example. | HOME-01–04, NAV-01–03; focused Playwright and human screenshot, full-cycle, voice and print review |
| D · After 7 | Open `/docs` and `/technical-flow`, check full-size views/sources, and replay the bundled release checks on the rebuilt artifact. | FIG-01–03, OPS-04 and local REL-01 plus earlier gates; local recovery rehearsal and documented REL-02 plan for later production approval |

Local validation before deploy: `npm ci`, `npm test`, `MCP_URL=<local MCP URL> npm run test:onboarding-workspace`, `APPLICATION_MCP_URL=<local MCP URL> python3 samples/local-kit-regression/run_regression.py`, focused `BASE_URL=<local origin> npm run test:browser -- <suite>`, and dashboard Python test discovery. Apply the repository's SOP when executing approved Kiro tasks. Do not convert a green build or an older production audit into a pass for this release.
