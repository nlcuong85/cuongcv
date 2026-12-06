# Test Specification: Job MCP Privacy and Web Overhaul

**Status:** Proposed acceptance cases; **not run against a new implementation**. See [requirements](requirements.md) and [design](design.md). The earlier Chrome audit is baseline evidence only.

## Test scope and evidence

Use the rebuilt local service (default planned URL `http://127.0.0.1:5943`), its real `/mcp`, a synthetic dataset, a disposable workspace and SQLite database, and a private fixture dashboard. Record repo SHA/dirty patch, service and kit versions, endpoint, browser/device/client versions, fixture seed, viewport, command, status, observed result and evidence. Keep evidence under `output/playwright/job-mcp-privacy-and-web-overhaul/<run-id>/` and update its UX matrix. Never use directly identifiable applicant material, real credentials, production analytics dumps or private documents.

Test labels: **B** browser, **C** CLI/actual client, **A** API/transport, **I** integration/database/log inspection, **H** human review. Result states: **PASS**, **FAIL**, **BLOCKED**, **NOT RUN**, **N/A** with reason. All proposed cases start at **NOT RUN**. Browser emulation is not proof of actual client capabilities. At least one real supported desktop client must prove the managed confirmation path; label untested clients and do not claim their support. Review gates based on legal documents, artwork, or readable copy require human review as well as automation where appropriate.

### Fixtures

| Fixture | Contains | Purpose |
|---|---|---|
| Share packet | Fictional CV, JD, selected text, sensitive-looking and contact markers, photo/signature filenames, unrelated samples, long text and edge punctuation | Exact preview versus transport comparison and redaction checks |
| Workspace pair | Clean fixture and outdated fixture with custom AGENTS text, candidate-owned files, prior receipts and a path containing a fictional name | Bootstrap, safe upgrade, manifest minimization |
| Transport modes | Capture endpoint, explicit rejection, slow success, connection failure before send, disconnect after upload, partial response and HTTP 200 blocked result | Determine whether bytes left and whether a result was received |
| Metrics seed | 30 eligible MCP requests from one city with 12 completed ATS checks; include setup, discovery, failed/blocked checks; add separate website views and Unknown-origin rows | Compare dashboard and homepage denominators without mixing event families |
| Analytics migration | Old/new producer boundaries, rotation/replay, suppressed cities, old backup, invalid and stale snapshots | Verify aggregation, purge boundaries, rollback and stale UI |
| Visual fixtures | Approved baseline screenshots, new candidate SVGs, long city name, broken optional asset, two CV examples, reduced-motion preference | Responsive, accessible, side-by-side review |

## Manual acceptance cases

### Privacy, retention and logging

| Case | Requirement | Execute | Expected result and proof |
|---|---|---|---|
| PRIV-01 · B/H | R1.1–2, R1.5 | In a clean desktop and phone context, open Home, footer privacy, Start and managed confirmation. Check storage and requests before interaction. Check the no-optional-tracking path. | User reaches notice without signing in or accepting optional tracking. Operator/contact present; data, purposes, bases, recipients, transfers, retention, rights and complaints can be found. Save sanitized network/storage evidence; check edge behavior separately. |
| PRIV-02 · H/I | R1.2–4, R11.1 | Compare claims on all named pages and managed prompts against the operator-approved inventory and actual configuration. Verify processor, region/transfer, retention and special-category decisions. | Each claim has a source and owner; original files and derived text are not conflated, direct-host limits disclosed, unresolved facts not published as guarantees. Document Impressum decision separately. |
| PRIV-03 · B/H | R1.5 | Check the release lacks optional device tracking by default. If a separate consent feature is later approved, check refusal, granular choice, reload and withdrawal before checking any analytics call. | No optional tracking without the applicable choice; accept and reject equally accessible, unrelated functionality still usable. Banner-specific steps N/A for a verified no-banner release. |
| OPS-01 · I | R4.1–2 | Trace synthetic markers through valid checks, invalid requests, exceptions and ambiguous failures; inspect app, proxy, collector, public snapshot and available edge/backup evidence. | No payload, authorization secrets or approval text persisted in tested paths. Unreachable vendor settings marked BLOCKED, never “verified.” |
| OPS-02 · I/H | R2.7, R4.4 | Seed rows immediately before/after proposed expiry; exercise retention and approved exceptions under a test clock. | Only in-scope, expired records are affected. Logs/backups have independently verified handling. Real deletion is not part of test execution. |
| OPS-03 · C/A | R3.4, R4.3 | Bootstrap empty workspace, then upgrade a stale one with user-owned files and old approval. Compare hashes of user-owned inputs/outputs before and after. | Managed files only updated; user files unchanged; new policy visible across supported clients; old approvals not silently re-used. |
| OPS-04 · I | R4.4 | Rehearse restoring pre-release config and database from synthetic backup while enforcing current privacy mode. | Service and dashboard recover without restoring fingerprint collection or losing data. Record restore duration and what was not restored. |

### Local sharing and real MCP outcomes

| Case | Requirement | Execute | Expected result and proof |
|---|---|---|---|
| SEND-01 · C/A | R3.1–3 | Prepare ATS preview with marker fields, inspect history and capture endpoint before approval, then approve. Repeat for writing, interview and audit. | No outbound payload during preview. Approved normalized content matches captured bytes; sensitive/irrelevant markers and candidate filenames not transmitted. Approved manifest still verifies the kit. |
| SEND-02 · C/A | R3.1, R3.4, R3.6 | Refuse, cancel, reply vaguely, supply incomplete approval, remove or tamper with the receipt, and attempt dispatch directly through the maintained client. | Zero content-check requests and zero stamped receipts. Existing files preserved and local-only path accurately labeled. |
| SEND-03 · C/A | R3.4–5 | Approve narrowly; try an in-scope round, then change job, tool purpose, destination, policy version, allowed categories or expiry. Revoke during review. | Only valid scoped approvals pass. New scope requires new confirmation. Verify edited content is checked again; unsafe redirect does not forward data. |
| SEND-04 · C/A | R3.6, R11.2 | Exercise offline-before-send, timeout after capture, partial response, explicit block, malformed response and rapid duplicate action. | Distinguish not sent from possibly sent. No silent duplicate or unauthorized retry, no invalid receipt and a specific safe next step. |
| SEND-05 · A | R3.7, R8.1 | Exercise direct-client discovery (both supported modes), valid minimized request, invalid fields, limits and transport-success/tool-block case. | Existing public tool contract remains usable. Machine-readable result reflects actual check state; system makes no claim that direct client asked the user. |
| SEND-06 · C/H | R3.1–6, R4.3 | In a real compatible desktop client, compare decline, send-once and standing permission. Run a later job in the same workspace, revoke, then retry; also try another workspace or endpoint. | Send-once never carries forward. A standing grant enables the intended unattended later job only within scope. Revocation and out-of-scope attempts send nothing. Capture safe interaction evidence and inspect the network trace. |

### Request counts and city reporting

| Case | Requirement | Execute | Expected result and proof |
|---|---|---|---|
| CITY-01 · I/B | R2.1, R2.3–4 | Ingest fixture of 30 requests and 12 completed ATS checks. Filter by city and dates in Mezzo and compare raw aggregates, private API and homepage. | 30 requests and 12 completed checks, not 30 people. Setup, discovery, website views and blocked outcomes remain separately labeled. |
| CITY-02 · I/A/B | R2.2, R2.5 | Feed trusted, absent and untrusted geo; exercise threshold boundary, safe grouping, rounding and long international city names. | Unknown is explicit; suppressed rows not individually revealed; city is estimated request origin; public snapshot never carries a persistent visitor ID. |
| CITY-03 · B/A | R2.5, R9.2 | Feed populated, legitimate zero, missing, stale, malformed, slow and wrong-content-type snapshots. | Distinguish zero from unavailable and coverage gaps. No exposed raw error body or false empty-city label. Measured primary CTA does not move below the fold. |
| CITY-04 · I | R2.6, R11.3 | Pause collector mid-batch, rotate source, replay it, then overlap pre/post-cutover emitters under a disposable DB. | Aggregates equal oracle results, with no duplication or geographic inference. Verify old/new periods are separately identified and after rollback no hashes are recorded. |
| CITY-05 · B/I | R2.3, R2.7 | Verify no user-count labels in new data; exercise range changes, city filters, chart details, reload and older coverage. | Seven-day default retained; filter scope and denominators agree. Old user estimates aren't passed off as new. Counter retention fits the approved windows. |

### Homepage, artwork, diagrams and navigation

| Case | Requirement | Execute | Expected result and proof |
|---|---|---|---|
| HOME-01 · B/H | R5.1–4, R9.1, R9.3–4 | Cold-load at 390 × 844 and 1440 × 900. Read hero and sample, then ask a first-time reader what the tool does, what leaves the machine and where to start. | Visible primary action, grounded maker voice and example with no claims of guaranteed results. Owner compares old/new copy and reviews hesitation notes. |
| HOME-02 · B/H | R6.1, R6.3–5 | Check 24–32px header mark and 16/32px tab favicon in light and dark browser chrome; navigate all routes, use keyboard and enlarged text. | One recognizable mark system, no repetitive briefcase; accessible home link, no horizontal overflow/clipping in normal pages, visible focus. Capture actual tab appearance manually if DOM screenshot omits browser chrome. |
| HOME-03 · B | R6.3, R9.1–2 | At 320, 390, 768 and desktop widths, delay or reject optional assets and snapshot. Test navigation before optional content completes. | Main message and CTA remain accessible and stable; first-viewport geometry passes specified sizes; no dependency on motion or optional data. |
| HOME-04 · B/H | R6.2, R6.6–8 | Record one full cycle at phone and desktop: background carp swimming; one failed jump and visible return; one successful crossing and dragon reveal. Pause/resume; emulate reduced motion. | Multiple distinct carp and all three outcomes discernible, no synchronized motion or abrupt resets, pause works, still description conveys outcome. Get Astra asset evidence and independent integrated visual review. |
| FIG-01 · B/H | R7.1–2, R7.4–5 | Open both Technical Flow diagrams in-page and full size, open editable sources, inspect arrows/decision branches at desktop and phone, verify methods against runtime. | NexCanvas visual grammar and clear local/public/private roles; approval, rejection, audit and telemetry are distinguishable; no internal details exposed or collisions. |
| FIG-02 · B/H | R7.3–5, R10.4 | Check all five Docs figures by heading and deep link, including interview prep. Read mobile text alternative, then open full-view version. | Each figure has an explanatory title, description and semantic icons. Text equivalent carries same meaning; existing section links survive. |
| FIG-03 · I/B | R7.4–5, R10.4 | Re-export updated editable source, compare version/provenance to served SVG; check failed asset, historical asset and invalid URL behavior. | Same-source export, truthful historical labels/redirects, intentional accessible fallback, and source/served mismatch blocks release. |
| NAV-01 · B | R6.4, R10.1 | Follow Home → Start → Back; open privacy, docs anchors, examples and technical surfaces directly then reload. Hit legacy prompt URL. | Correct destinations, no competing primary setup flow, no broken or looping redirects. |
| NAV-02 · B | R10.2 | Copy prompt with clipboard permission, then repeat when blocked. Read clipboard and inspect status. | Exact prompt value on success; selectable fallback and truthful feedback on failure. |
| NAV-03 · B/H | R10.3 | Open both CV examples on phone and desktop. Inspect scroll boundaries, then print before/after under same settings. Open the sample cover-letter PDF. | Preview is reachable without page-level spill; A4 geometry, fonts, pagination and original sample assets remain intact. |

### Release checks

| Case | Requirement | Execute | Expected result and proof |
|---|---|---|---|
| REL-01 · B/A/C | R8.1–3 | Rebuild local artifact; assert correct BASE_URL, service/kit identity, health JSON, actual protocol tool result, first-run kit and focused browser/CLI journeys. Review screenshots and traces by case. | All blocking local cases have evidence, not just passing typechecks. Any skipped or untested variant has an explicit reason and no unsupported public claim. |
| REL-02 · I/B/A | R8.4, R11.1–3 | After separate release authorization, verify backup and rollback, confirm exact production build, run public browser and safe synthetic MCP check, verify private dashboard and public snapshot, then compare claims against final settings. | Correct served artifact, telemetry privacy gate passes, live user journeys work, rollback remains available and does not restore fingerprints. No real user data used or cleanup outside approval. |

## Automation and ownership

- Write or update manual-case source in the service or dashboard QA folders first. Reuse existing `branding.spec.mjs`, `dragon-gate.spec.mjs`, `public-activity.spec.mjs`, onboarding, Docs and Mezzo tests where they already own a journey. Add focused privacy, route and diagram tests only where coverage is missing.
- Browser locators: accessible role and name, heading, link or label first. Existing activity and figure test hooks are appropriate for states without semantic locators. Do not select by color, long CSS paths, numerical order or the currently marketed headline except when testing exact copy.
- Candidate validation stack: service `npm ci` and `npm test`; workspace onboarding check and local-kit regression pointed at the exact local endpoint; focused Playwright runs; dashboard Python fixture/integration tests; NexCanvas source/export and rendered visual QA. Document test commands with URLs and expected artifact paths before implementation.
- **Visual ownership:** Astra supplies artwork/source and a craft review; Luna at high reasoning or Sol provides browser/integration proof. Developer and owner reviews must include actual-size favicon, paused and reduced-motion views, full-cycle phone recording and each NexCanvas figure. Do not count status alone as visual proof.
- **Acceptance:** Block release for any payload sent without managed approval, misleading receipt, persistent visitor hash, sensitive-data leak, broken setup route, incorrect public count semantics, unapproved privacy claim, or mismatched technical diagram. Reopen the earliest affected requirement and rerun downstream tests. Cosmetic exceptions require explicit owner acceptance and a documented follow-up.
