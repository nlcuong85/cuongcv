# Design Document: Job MCP Privacy and Web Overhaul

## Overview

**Status:** Proposed design; owner review required. Companion: [requirements](requirements.md) and [test specification](tests.md). This phase does not authorize implementation, deletion, or deployment.

The design changes three things together: what is sent for each remote check, what is recorded about traffic, and how the website explains both. Keep the existing Node HTTP/MCP service, managed workspace kit, local Python SOP, SQLite collector and site routes. No new account service, analytics vendor, or general-purpose consent platform.

Baseline: production v0.2.37, GitHub `main` evidence at `caa65e9`, prior desktop and mobile Chrome audit. Public pages, setup copy and local workspace checks exist. The new confirmation, anonymous-count cutover, notice, homepage, mark and diagrams are **proposed, not implemented or verified**. The two existing NexCanvas projects are visual references, not proof of the new workflow.

## Architecture

```text
Browser ── GET /, /start, /docs, /examples, /technical-flow, /privacy ──┐
                                                                    v
Applicant ── Local agent ── Prepare / preview / approve ── POST /mcp ── Job MCP
   |              |          ├─ Decline -> local work only             |
   |              |          └─ Confirm -> validated, minimized input   ├─ Result -> local SOP receipt
   |              └─ Private workspace + local approval                |
   └─ Original files, photos, signatures, drafts stay in workspace     └─ Count-only event
                                                                          |
                                             trusted coarse origin ───────┤
                                                                          v
                                       Collector + SQLite -> private Mezzo -> filtered public snapshot
```

HTTPS ingress provides the request origin estimate; the app only trusts geography from a verified ingress path. Do not equate origin with a person's location. The existing public protocol and tool surface remain separate from HTML navigation and asset routes. Keep support for both discovery paths verified in the prior release. An MCP host is a separate system with its own data handling; this design cannot attest to what every host displays or retains.

### Runtime and ownership

| Surface | Authoritative owner | Proposed change |
|---|---|---|
| Public HTTP and MCP | `experimental/application-package-mcp/src/index.ts`, task-specific tool schemas and checker code | Privacy content, minimized telemetry, typed outcomes, homepage and diagram integration |
| Managed client | `resources/application-kit/scripts/mcp_check_client.mjs`, Python SOP and workspace audit scripts | Prepare a shareable packet, gate dispatch, bind receipts to the actual local output |
| Workspace policy | Managed instructions, onboarding resources, kit manifest/version | Explain the active policy consistently; upgrade only managed files |
| Analytics | `ops/mezzo-traffic-dashboard/`, private SQLite and generated snapshot | Add count-only inputs and coverage-aware projections; retire visitor-identification reporting |
| Visual assets | `src/dragon-gate.ts`, site branding/assets, approved NexCanvas source projects | Extend motion, replace briefcase, publish same-source figure exports |

Local test coordinates: proposed `http://127.0.0.1:5943` and `/mcp`, a throwaway collector database and a synthetic snapshot. Record an alternate port if occupied. Confirm service/kit version and build SHA before evidence capture. Production targets, after separate approval: public [Job MCP](https://jobmcp.pmlecuong.com/), existing Franklee container/check-out and private Mezzo dashboard against its real collector. Verify the direct service and the relay separately; a working direct path does not prove a healthy relay.

## Components and Interfaces

### Managed data-sharing flow

```text
Prepare exact packet locally -> Preview -> User confirms
                          |                    |
                   No / edit / cancel         v
                      -> no request    Validate intent + scope + current kit
                                              |
                               mismatch ------+---- valid -> Dispatch
                                  |                           |
                           regenerate preview           confirmed outcome?
                                                  yes -> record real receipt
                                                   no -> unknown outcome; no receipt
```

1. **Prepare:** Normalize and validate on-device; display the exact redacted payload and explain any fields excluded. ATS: relevant CV and job-post text; writing: selected content only; workspace audit: allowlisted version, managed paths or path categories, and necessary managed-file hashes only. Preserve enough evidence for the actual check. Omit candidate file names or identifiers if not needed; fix any existing structure-audit dependency before publishing a narrower claim. Bootstrap discovery and ordinary kit downloads do not need a document-confirmation prompt. If the bootstrap journey later sends a manifest, explain and authorize that scope before the first upload.
2. **Confirm:** Show the destination, purpose, data categories, round limit where applicable, and `Preview what is sent` / `Run remote check` / `Keep it local`. For an audit, use `Send workspace audit`. The user chooses before dispatch. Silence, cookie choices, the agent's own interpretation and previous jobs never constitute approval. A user can edit the preview; edits produce a new checked packet.
3. **Dispatch:** The maintained client validates the prepared packet immediately before transmission. Send-once approval binds to the displayed packet. First-time standing approval is a separate, explicit human choice; it defines the workspace, endpoint, permitted checks/data categories and expiry, including whether future jobs are covered. An agent may then dispatch ordinary packets unattended after fresh scope and minimization checks on each send. A local status/revoke control keeps the permission visible and reversible; mode-restricted local storage is not a security barrier against arbitrary code running as the same user. Do not follow a payload-bearing redirect to another origin. Serialize the local dispatch decision so a double-click does not duplicate it.
4. **Record:** Do not invent a successful score or release receipt. Mark blocked or declined checks explicitly. If a timeout occurs after dispatch might have begun, report **Possibly sent; result not confirmed**, do not resend silently, and do not claim a result. Existing evidence, review-round and ATS rules keep their meaning.

This is enforcement in the **maintained local workflow**, not a claim that arbitrary clients are forced to use it. Server schemas and size limits apply to all calls; disclosure should not imply that a flag supplied by a direct client proves human approval. A product permission to transmit is distinct from the legal basis. The legal basis and policy for special-category data remain operator decisions before publication.

### Telemetry and retention

- **Producer:** For each eligible event use coarse period, route group or verified tool operation, outcome, and trusted country/city or Unknown. Never build a persistent visitor hash. No raw requests, text, client specifics, free-form filenames, network identifiers, or per-person sequence in analytics. Standardize labels across server and dashboard. Count a completed check from the tool outcome, never just from HTTP 2xx.
- **Collector:** Read new minimized events through a versioned input. Process an input cursor and aggregate counts in the same SQLite transaction. Handle log rotation, restarts and replay with a source checkpoint or short-lived server-event deduplication that is not a visitor identifier. Keep separate event families for website views, MCP requests, and operations; never sum the same request across families to get one total.
- **Projection:** Publish an atomic, versioned snapshot with `generatedAt`, window, coverage since cutover, completed-check count, rounded request-origin summary, and safe city rows. Keep legacy hash storage out of the new read path. City suppression is based on an approved minimum event count, with low-volume rows grouped only where safe; unknown origin remains explicitly unknown. Do not use suppressed figures in public labels that make hidden counts trivially recoverable. Private Mezzo keeps tool and city filters and seven-day default, but removes new unique-user counts. No inferred legacy city-tool joins.
- **Migration:** First validate consumer support and a bounded write cutover; switch to new events and record the coverage boundary; then retire old readers. Default to no historical backfill unless approved and proven non-overlapping. Retention and historical deletion are separate approved operations. Security logs, analytics rows, backups and edge logs each need their own schedule, scope and owner. Use a rollback path that retains a no-hash writer or disables analytics; never roll back by quietly restarting fingerprint collection.

### Site composition and editorial direction

**Visual thesis:** Keep the blue and distinctive illustrated river, but let a job seeker's actual next decision set the hierarchy.

| Route | Owns | Design decision |
|---|---|---|
| Home | Explain what it does and send users to Start | Headline about one real application; setup CTA visible first; one labeled example; short maker note; existing checker comparison and Dragon Gate; traffic deliberately below the core content |
| Start | Folder setup, copy prompt and fallback | Preserve single onboarding path; add a short preview/approval explanation and notice link; make copy errors recoverable |
| Examples and CV templates | Sample documents and how they look | Keep example content and PDF; contain or adapt the phone preview without modifying A4 print geometry |
| Docs | Task-oriented reference | Keep navigation and links; replace five figures: start, package flow, ATS, interview prep, privacy. Explain metrics where needed without inventing a new mandatory illustration |
| Technical Flow | Protocol and local/remote boundary | Two NexCanvas views: bootstrap/ownership and review/approval/telemetry. Keep endpoint table, clear source links, and mobile summaries |
| Privacy | Processing and operator information | Human-readable summary then purpose/recipient/retention details. No consent banner unless verified storage/tracking requires a separate approved choice |

Drafting starts from the owner's public work and confirmed build story, using Blog Writer principles rather than long-form blog formatting. Provide before/after copy and one synthetic example showing evidence the tool preserves and a claim it refuses to invent. Maintain a claims register linking public statements to owners and verification. Use language such as **the original CV stays in your folder** and **your approved CV text can be sent** consistently. Keep `/sample-prompts` redirect and existing anchors. Existing diagram source URLs require either a same-purpose tested replacement or explicit historical labeling.

### Visual asset specification and handoff

- **Mark:** One original rising carp-to-dragon SVG, static and legible with the wordmark. Simplified SVG for 16/32 px browser tabs. Shared silhouette, self-contained viewBox, no remote assets. The mark is not a miniature animation.
- **Animation:** Preserve the blue-page integration, two river levels, gate, and dragon reveal. Use at least three distinguishable carp as a proposed minimum: a background swimmer, a failed jumper returning visibly to water, and a successful jumper emerging above the falls as a dragon. Give them different colors and distinctive silhouettes or movement; stagger paths, tail beats, splash timing and depth. Keep the crossing as the focal point. Scope CSS to the scene and keep it outside the critical CTA path. Provide a real pause/resume state and a reduced-motion still conveying all outcomes. Never require motion or fine icon detail to understand the page.
- **NexCanvas:** Use approved gray swimlanes, recognizable role icons, numbered arrows, decision diamonds and short titled descriptions. Use editable Draw.io and NexCanvas source, same-source web exports, provenance, asset licenses, and render QA. Keep each diagram focused on its audience and content. Do not publish production administration details. Provide accessible text, a full-size view, and contained scroll only where useful. Technical diagrams depict approved behavior; do not present a proposed backend feature as already live.
- **Model ownership:** Astra owns animation, mark/favicon and NexCanvas authoring; deliver editable assets, export manifest, snapshots and design notes. Luna at high reasoning or Sol owns the app, policies, telemetry, tests and integration. Verify visual handoff in the real site before accepting it. No model invocation, parallel work, or implementation is authorized by this document.

## Data Models

These are logical contracts, not finalized wire keys or migrations.

| Model | Minimum fields | Boundary |
|---|---|---|
| Local prepared packet | Tool, endpoint, purpose, authorized job/document scope, normalized minimized payload, local digest | Transient/local until approved; preview and network bytes reconciled through canonical serialization |
| Local approval record | Scope, policy version, allowed data categories/rounds, decision and expiry/revocation, first-packet digest | Local only; no copied document, persistent remote identity, or approval text in telemetry |
| Check dispatch result | Not sent, rejected, result received, or possibly sent/result unknown; valid receipt only after expected tool success | Local SOP owns receipt; transport is not completion |
| Aggregate event / SQLite bucket | Schema version, bucket, route/operation family, geography, outcome, count; optional short-lived non-user source checkpoint | No join to a person; separate from necessary security logs |
| Public snapshot | Version, generation/coverage/window, aggregate totals, eligible city rows and availability | Read-only and bounded; no raw events, unique counts, timestamps per user or payload |
| Privacy inventory and claims register | Purpose, data, source, recipient, retention, access, legal-basis decision, verification link and review owner | Internal reference; publish approved facts, not private runbooks |

## Error Handling

| Condition | Product behavior |
|---|---|
| Missing consent for a managed send, changed scope, invalid packet, stale kit | Do not dispatch. State the reason and the safe next step: preview, approve, redact or update |
| Network or request outcome ambiguous | Report uncertainty, don't auto-retry outside approved policy, don't issue a receipt |
| Optional analytics missing or schema invalid | Homepage stays usable; show unavailable or omit the optional module, never invent a zero |
| No trusted city | Count the event as Unknown where applicable; never derive a person or guess a city |
| Native client or clipboard blocked | Show the actual limitation and a manual alternative; stay on the same setup path |
| Export missing, diagram stale or SVG not usable on phone | Render accessible explanation and safe link; fail release acceptance until source and served export agree |

### Operational UI hardening

The homepage owns one prominent Start action in the first viewport; Start owns copy and fallback; the managed local workflow alone owns the approval action, never a global website checkbox. Use same-tab internal navigation, deliberately labeled new-tab/full-size examples where preserving reading context warrants it, and tested anchor/Back behavior. Do not add persistent browser preferences for this release. Privacy approval is local and scoped, not browser storage. Dashboard range and city filters shall behave consistently on refresh as documented. Validate visible errors and required fields with the same boundaries as actual dispatch. Prefer semantic roles, labels and meaningful headings; preserve existing test IDs where contracts already rely on them.

## Testing Strategy

See [tests.md](tests.md) for executable acceptance intent. Update manual testcase sources first, then focused browser/API/CLI automation and UX matrix. Verify local build and seeded data before browser runs; record exact artifact, health, browser viewport and screenshots. Test fresh and drifted workspace installs, synthetic payloads, legacy/modern discovery, and discrepancies between successful protocol transport and blocked content checks. A browser page cannot prove that a CLI sent nothing; inspect captured synthetic traffic for that case.

| Requirement | Design owner and invariant | Proof group |
|---|---|---|
| R1 | Notice, processor inventory and no unsupported consent promises | PRIV-01–03 |
| R2 | Non-identifying counters, coverage and true outcomes | CITY-01–05 |
| R3 | Local preview, refusal and dispatch boundary | SEND-01–06 |
| R4 | Retention, logs and safe managed upgrades | OPS-01–04 |
| R5 | Concrete homepage and honest voice | HOME-01 |
| R6 | Scalable mark and multi-carp choreography | HOME-02–04 |
| R7 | Source parity and accessible NexCanvas | FIG-01–03 |
| R8 | Same build verified across surfaces before release | REL-01–02 |
| R9 | First viewport and optional module failure | HOME-01, HOME-03 |
| R10 | Deep links, clipboard and print regression | NAV-01–03 |
| R11 | Cross-surface claims, uncertain send and cutover consistency | PRIV-02, SEND-04, CITY-04, REL-02 |

### Review and release checkpoints

Review four local slices: **counts without hashes → managed send and notice → homepage/mark/motion → NexCanvas and route integration**. Each review requires a rebuilt localhost preview, evidence and a list of failed or blocked cases. Reopen the earliest affected slice if something fails. Production remains a separate authorization: backup configuration and SQLite, verify a no-hash rollback, record exact SHA and artifact, run the established public health/MCP bootstrap and browser checks, then verify private Mezzo and the public snapshot separately. Use synthetic data only. Do not destroy old data as part of rollback or cleanup without the approved retention plan.

### Playwright handoff and operational verification

- **Selector contract:** Use accessible roles and names for navigation, headings, copy and animation controls. Use explicit stable hooks for the snapshot states and diagram figures. Native agent confirmation is an actual-client or CLI check, not a Playwright mock pass.
- **UX coverage matrix:** Map each browser journey to the cases above and save the matrix under `output/playwright/job-mcp-privacy-and-web-overhaul/ux-matrix.md`. Track failures and blocked paths explicitly.
- **Local validation and browser validation:** Run the service build/tests, kit bootstrap and regression, collector fixtures and focused Playwright suites against a freshly rebuilt artifact. Review real desktop and phone screenshots and network traces.
- **Live health:** Only after deploy approval, confirm the exact served version, public health JSON, MCP negotiation and bootstrap, direct and relay dashboard availability, and public browser behavior. A healthy API does not prove a usable homepage or dashboard.

### Open owner decisions

- Approve minimum public city volume, rounding and suppression rules; decide whether any historical aggregate import is worthwhile.
- Confirm retention periods and deletion authority, operator details, lawful basis per purpose, processor/transfer facts and Impressum applicability. Do not substitute example values for decisions.
- Approve the send scope and maximum repeat window, retry behavior, homepage copy, icon thumbnail proof and final animation storyboard.
- Agree which supported desktop client environments are release gates and which can be labeled unverified without blocking a local review.

| Lesson applied | Result |
|---|---|
| Live homepage puts city data ahead of the user task | Optional analytics is moved below the primary action and tested when stale or unavailable |
| Existing city suppression depends on visitor hashes | New collector/projection are designed together with cutover proof |
| MCP clients differ in how they present tools | Managed gate has explicit authority; arbitrary direct clients do not inherit its promises |
| Existing NexCanvas art is useful but tied to older labels | Reuse the visual style and verify every exported claim against the actual candidate behavior |
