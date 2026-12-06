# Requirements Document: Job MCP Privacy and Web Overhaul

## Introduction

**Status:** Approved for local implementation; production gates are tracked in the readiness checklist.
**Workflow:** Requirements-first. This document does not approve design, tasks, implementation, data deletion, or deployment.

Job MCP should let people understand the product on their first visit, decide what their local agent sends, and get useful checks without exposing their entire workspace. The operator should still see which tools people use and where requests appear to originate, without maintaining a persistent fingerprint for each visitor.

The redesign is concentrated on the homepage. Preserve the substance and navigation of Start, Examples, Docs, and Technical Flow. Replace the documentation figures on Docs and Technical Flow with editable NexCanvas figures; do not rebuild those pages from scratch. Keep the approved Cá chép vượt Vũ Môn animation and the local-agent-versus-checker comparison.

### Current state and why it matters

Baseline: GitHub `main` at `caa65e9`, Job MCP v0.2.37, reviewed source and prior live release evidence. No new runtime or legal sign-off is implied.

| What exists | Why change it | Intended result |
|---|---|---|
| [Job MCP server and pages](../../../experimental/application-package-mcp/src/index.ts) hash IP, user agent and language server-side, record visit metrics including geography, and show a short privacy summary | A stable hash enables repeat recognition; the current summary does not explain the complete flow | Count activity without visitor fingerprints; publish an accurate notice |
| [Mezzo collector/dashboard](../../../ops/mezzo-traffic-dashboard/traffic_dashboard.py) counts distinct hashes; public city rows currently require ten distinct hashes | Removing only the hash breaks city visibility and unique-count queries | Aggregate by geography, period and operation; remove unsupported people counts without losing city reporting |
| [Managed instructions](../../../experimental/application-package-mcp/resources/workspace-template/AGENTS.md) already limit what may be shared; the [local MCP client](../../../experimental/application-package-mcp/resources/application-kit/scripts/mcp_check_client.mjs) and Python SOP are enforcement points | Text instructions alone do not prove preview, approval or that the approved content was sent | Require observable local send controls and prove zero outbound tool calls on denial |
| The homepage uses a slogan-led hero, repetitive modules and briefcase branding; other routes already provide detailed guidance | A new visitor should understand one real outcome before seeing feature counts and protocol detail | Maker-led copy, one clear action, fewer visuals competing for attention |
| Docs uses inline figures; Technical Flow has existing explanatory diagrams and editable-source links | The owner wants the readable, icon-led NexCanvas style without losing existing explanation | Route-specific editable diagrams with titles, descriptions, labeled boundaries and accessible alternatives |

Related scope: [Resilient Application MCP](../resilient-application-mcp/requirements.md) and [Free-user Onboarding](../free-user-onboarding/requirements.md). Preserve their application evidence, workspace update, compatibility and finalization rules. No redesign of the separately deployed personal CV site, no account system, no advertising or new tracking vendor, and no global Blog Writer skill rewrite are included.

### Live product-owner audit

Chrome on production v0.2.37, desktop 1440 × 1000 and phone 390 × 844. Opened Home, Start, Examples, Docs, Technical Flow, Privacy, the legacy prompt URL, and both CV previews. Followed Home → Start → Back, verified the setup prompt reaches the clipboard, opened manual connection help and the cover-letter PDF, followed the Docs privacy anchor, and checked both full-size diagram assets. No browser page errors observed. Evidence: `output/playwright/job-mcp-privacy-and-web-overhaul/` (local screenshots). No application data was sent; real-client authorization and retention were not tested in this browser pass.

| Finding | What Chrome showed | Product decision |
|---|---|---|
| UX-01 · High · First impression | The activity panel precedes the headline. On desktop, it and a second poster-sized headline dominate the first view; the primary CTA is below it. On phone, city rows push the CTA to the very bottom of the viewport. | Put the user task and setup link first. Keep city activity, but move it down and prevent optional data from affecting the first-action position. |
| UX-02 · High · Editorial voice | “Real evidence. Stronger applications.”, “One checker boundary. Five useful outputs.” and “Use the menu. Keep the homepage light.” make visitors decode abstract product language or read instructions about the site itself. | Use one real example and a short owner-approved reason for building the tool. Write headings that make sense on their own. Keep the blue identity and Dragon Gate scene. |
| UX-03 · High · Promise consistency | The homepage says the CV stays on the device while also mentioning ATS text being sent. Privacy already separates the two ideas, but does not give a processing inventory. | Say “the original file stays here” separately from “the selected text can be sent.” Use the same phrasing at the site, in setup, and before the send. |
| UX-04 · Medium · Examples and device fit | Examples has a useful cover-letter preview and actual PDF. Both A4 CV previews loaded, but both exceeded the phone viewport; surrounding pages did not. | Preserve the examples and exact print geometry. Add an intentional phone preview or a clearly labeled contained full-size view, rather than changing the template layout. |
| UX-05 · Medium · Diagram levels | Docs has five compact figures and a useful contents list. Technical Flow has two dense diagrams with working full-size links and existing PlantUML source links. | Keep one figure per question. Make technical detail available on demand, pair it with a readable mobile summary, and keep existing shared links working. |
| UX-06 · Preserve · Setup works | The homepage CTA reaches Start; the prompt copies; fallback details open; the old prompt URL reaches Start. | Reuse that onboarding path. Do not invent a second setup flow or remove recovery guidance in the redesign. |

### Who does what

| Actor | Owns | Must not do |
|---|---|---|
| Website visitor | Read, start setup, open examples and privacy information | Be forced to accept analytics to browse or run tools |
| Applicant | Choose what to share, preview it, approve or decline, continue locally | Be told a remote check passed when no check ran |
| Managed local agent / SOP | Prepare minimal inputs, enforce the approval boundary, keep local evidence | Infer approval, broaden the approved scope, or let a kit update overwrite private files |
| Job MCP | Validate tool requests, compute feedback, return results, emit minimized metrics | Read the applicant's workspace directly, reuse payloads for unrelated purposes, or claim to know what a third-party host displayed |
| Operator | Review aggregate usage, approve retention and notice, respond to privacy requests | Present requests or client estimates as verified people |
| Maintainer | Update copy, editable diagram sources and tests against the runtime | Publish private operational details, candidate data, or mismatched diagrams |

```text
Applicant -> local agent prepares a minimized preview
                 |-- keep local / no answer -> no remote check; local draft only
                 '-- approve scope -> managed send gate -> Job MCP -> result returns
                                                           |
                                              coarse counts, not content or people
                                                           |
                                      private Mezzo -> filtered 30-day public totals
```

## Requirements

### Requirement 1: Privacy notice that matches the actual service

**User Story:** As an applicant, I want to know what the operator receives and keeps before I run a check, so that I can decide what to share.

#### Acceptance Criteria

1. WHEN a user opens the site footer, setup instructions, or first remote-check confirmation, THEN Job MCP SHALL provide a direct privacy-notice link without requiring tracking or sign-in.
2. WHEN the notice is published, THEN it SHALL identify the approved operator and contact; distinguish browsing, aggregate analytics, security logs, workspace audits and each check type; and explain data categories, purpose, legal basis, recipients, applicable transfers, retention, rights and complaints.
3. WHEN the operator reviews the notice, THEN an internal data map SHALL reconcile the actual edge, proxy, app, collector, backups and local client with the notice. It SHALL distinguish Job MCP from the user's AI provider and durable logs from transient processing.
4. IF lawful basis, processor terms, transfer safeguards, retention, special-category handling or operator disclosure are unresolved, THEN the release SHALL not claim compliance or publish an invented answer. The operator SHALL approve those items and assess any required Impressum separately.
5. IF no optional device tracking operates and necessary storage exceptions have been verified, THEN the site SHALL not show a mandatory cookie prompt. IF optional tracking is later proposed, THEN it SHALL be a separate decision and remain off pending applicable consent, with rejection and withdrawal as easy as acceptance.

### Requirement 2: Preserve city and tool analytics without tracking individual visitors

**User Story:** As the operator, I want to see which tools were used and where calls appeared to originate, so that I can measure adoption without recognizing individuals.

#### Acceptance Criteria

1. WHEN a request is processed, THEN analytics SHALL not derive, store or use a persistent visitor identifier from IP, browser, language, cookies or session IDs. An unavoidable security log SHALL have a separately approved purpose, access policy and retention period.
2. WHEN a trusted edge supplies coarse geography, THEN traffic counts SHALL use city and country as estimated request origin; missing, untrusted or unusable values SHALL go to Unknown. No location shall be described as residence or personal identity.
3. WHEN a filter or date range is applied, THEN Mezzo SHALL distinguish public page views, MCP requests, setup/protocol operations, tool attempts, failed/blocked checks and successfully completed checks. It SHALL preserve usable city and tool filters, charts, and request-origin views without showing unsupported new unique-user counts.
4. WHEN a fixture produces 30 requests from one city, including 12 successful ATS checks, THEN the UI and API SHALL show the correct request and check counts and SHALL NOT claim 30 people or 12 different applicants. A successful transport carrying a blocked check SHALL NOT count as a successful check.
5. WHEN the homepage shows rolling 30-day city data, THEN its privacy suppression SHALL use approved event-count thresholds and grouping rather than distinct visitor hashes. Requests and successful checks SHALL have separate labels and denominators. Low, unknown, stale and unavailable data SHALL have honest states instead of invented zeroes. A request threshold is not proof of distinct people.
6. IF a period spans old and new storage, THEN the dashboard SHALL show a coverage boundary and SHALL NOT double count, silently relabel old unique figures, or infer missing locations. Aggregate historical backfill, if approved, SHALL use documented replay and deduplication rules.
7. WHEN retention expires, THEN approved enforcement SHALL cover old individual-level analytics, operational logs and backups as applicable, with a recorded exception process and synthetic-fixture proof. No historical deletion is authorized by this requirements document.

### Requirement 3: Confirm remote sharing in the managed local workflow

**User Story:** As an applicant, I want to decide what leaves my computer without understanding MCP internals, so that I can get feedback without exposing unrelated material.

#### Acceptance Criteria

1. WHEN a managed agent is about to send data without an applicable permission, THEN it SHALL show the action, destination, categories and purpose in plain language and offer **Send once**, **Let my agent handle these checks**, and **Keep it local**. Only an affirmative user action creates permission; silence, website cookie choices and the agent's own decision do not.
2. WHEN preview opens, THEN it SHALL show the actual minimized payload locally, without sending it. ATS SHALL use the relevant CV and job-description text; writing and interview reviews SHALL use selected text; audits SHALL use an allowlisted structure manifest with no real filenames containing personal details or secrets.
3. WHEN preparing a payload, THEN the client SHALL omit unnecessary contact details and never attach photos, signatures, identity papers, whole folders or unrelated voice samples. If a necessary field is ambiguous or likely sensitive, it SHALL pause for review or redaction; automated redaction SHALL NOT be described as infallible.
4. WHEN applying the managed policy, THEN public setup guidance, AGENTS.md, CLAUDE.md, Gemini and Copilot support SHALL agree. The Python SOP and maintained client SHALL enforce the rule at dispatch. Missing approval, corrupted receipts, stale policy or payload mismatches SHALL fail closed. Logs or approval receipts SHALL NOT copy the payload.
5. IF the user grants standing workspace permission, THEN the agent SHALL be able to handle normal checks, later rounds and later jobs unattended in that workspace for the stated endpoint, approved tool types, data categories and duration. Each packet SHALL still be minimized and checked before transmission. A different workspace, endpoint, purpose, unapproved tool/data category, expired or revoked permission, or suspected sensitive content outside that scope SHALL stop unattended sending. A single-send approval SHALL NOT carry forward.
6. WHEN a user declines, cancels, goes offline or asks for local-only work, THEN the agent SHALL make no remote check, preserve private files, and explain which local work can continue and which remote receipts are not complete. Existing review/finalization rules SHALL NOT be bypassed.
7. WHEN a third-party client calls the public endpoint directly, THEN the server SHALL apply its own schema, limits, and logging controls; it SHALL NOT claim the user saw the managed preview. Any protocol acknowledgement proposed later must be assessed for compatibility and cannot prove informed human approval on its own.

### Requirement 4: Enforce data handling at runtime

**User Story:** As the solo operator, I want straightforward controls I can verify, so that the privacy notice does not promise more than production does.

#### Acceptance Criteria

1. WHEN a request succeeds, fails validation, times out or produces an exception, THEN app and collector telemetry SHALL omit document text, request/response bodies, secrets, and approval contents. Edge, proxy, exception logging, backups and caches SHALL be independently checked before making a matching public statement.
2. WHEN testing sanitization, THEN fixtures SHALL contain synthetic marker strings and evidence SHALL prove those markers are not present in exposed logs, dashboard, or public snapshot. The audit SHALL explicitly distinguish unverified third-party settings from verified paths.
3. WHEN upgrading an existing workspace, THEN managed instructions and scripts SHALL update through the kit process without replacing user-owned content or reusing an old permission as approval for the new scope. Fresh and drifted workspaces SHALL both be covered.
4. IF rollout or rollback fails, THEN the operator SHALL have a documented recovery path that preserves the analytics database and user workspaces without quietly re-enabling fingerprint collection.

### Requirement 5: A homepage that sounds like its maker

**User Story:** As a first-time visitor, I want to understand what Job MCP does and where to start, so that I can try it without reading a sales page.

#### Acceptance Criteria

1. WHEN the homepage first renders, THEN a visitor SHALL be able to identify the audience, intended outcome, and a single primary next action without learning MCP terminology. The hero SHALL use plain, concrete copy, not stacked slogans, stat strips or repeated feature claims.
2. WHEN writing homepage copy, THEN the author SHALL review owner-approved public writing and use the Blog Writer voice principles selectively: a real reason for building it, natural sentence rhythm, concrete examples and honest limitations. Long-form blog structure, private writing samples and detector scores SHALL NOT be used as approval standards. The owner SHALL approve a before/after copy comparison.
3. WHEN explaining product value, THEN the home page SHALL distinguish draft and review, keep the approved checker comparison and use-case coverage, and link detail to Start, Examples, Docs or Technical Flow. It SHALL NOT promise an ATS pass, employment outcome, or proof of human authorship.
4. WHEN presenting product proof, THEN the page SHALL use at least one illustrative output or specific workflow example with a visible example label where needed. Usage counts SHALL appear below the primary message, without making unsupported claims about people.

### Requirement 6: Coherent branding and restrained motion

**User Story:** As a returning visitor, I want the site to feel intentional and familiar, so that the redesign improves the home page without degrading pages I already use.

#### Acceptance Criteria

1. WHEN reviewing branding, THEN the homepage and shared chrome SHALL replace the repetitive briefcase with an original Job MCP SVG mark inspired by Cá chép vượt Vũ Môn. The proposed direction is one rising silhouette whose carp tail curves into a dragon head, not two tiny illustrations side by side. The owner SHALL approve the artwork before implementation. This mark is separate from the existing narrative animation, which SHALL be preserved.
2. WHEN motion is enabled, THEN the existing Dragon Gate scene SHALL remain recognizable and the only substantial narrative animation. Preserve the gate, waterfall, distinct lower pool and upper river, and the dragon transformation; extend the scene with the multi-carp choreography below. Other motion SHALL serve hierarchy or interaction feedback. WHEN reduced motion is requested, THEN the story and controls SHALL remain available without movement; ongoing motion SHALL have a user-operable pause/stop where applicable.
3. WHEN tested at 390px, 768px and 1440px, THEN content SHALL remain readable without clipping, body overflow, color-only cues or keyboard traps. Header/focus order, CTA visibility, touch targets, contrast and long strings SHALL receive visual and keyboard review.
4. WHEN shared chrome changes, THEN Start, Examples, Docs and Technical Flow SHALL retain current routes, usable navigation, prompts, examples and section anchors unless a requirement specifically changes them. Regressions SHALL be checked on direct load, reload and navigation back.
5. WHEN the mark appears beside the Job MCP wordmark or as a favicon, THEN both SHALL be recognizable as the same design. Review the header at 24–32 CSS px and the favicon at 16 and 32 px in actual browser tabs, including light and dark browser chrome. IF the small version loses definition, THEN use a simplified SVG from the same silhouette rather than shrinking the detailed version. Use editable, self-contained SVG source with a viewBox, no remote assets, and no animation in the favicon. Keep the Job MCP by pmlecuong name and an accessible home-link label.
6. WHEN watching one complete animation cycle, THEN the viewer SHALL see several carp in visibly distinct colorways, with three readable outcomes: some keep swimming in the lower pool, at least one leaps and falls back into the water, and one clears Vũ Môn before transforming above the falls. Fish SHALL also differ in silhouette, scale, position, or movement so color alone does not carry the story.
7. WHEN the fish swim and jump, THEN their tail motion, turns, depth, timing and splashes SHALL match their individual paths. Background carp SHALL feel part of the pool, leaps SHALL follow distinct arcs, and a failed leap SHALL end in a readable re-entry rather than a disappearance. Stagger the action so the fish do not move in sync and the successful crossing is still the focal point. Avoid visible snap-backs at the loop boundary.
8. WHEN reviewing on desktop and phone, THEN capture a full cycle plus stills of the swim, failed leap and successful crossing. The story SHALL remain legible on a phone without crowding the artwork or delaying the homepage CTA. The reduced-motion composition and accessible description SHALL convey the same three outcomes without relying on motion or color.

### Requirement 7: NexCanvas technical and documentation figures

**User Story:** As a technical reader or a new applicant, I want diagrams I can read at the right level of detail, so that I can see what runs locally and what crosses the boundary.

#### Acceptance Criteria

1. WHEN reviewing diagram design, THEN use the [infrastructure reference](../../../nexcanvas-output/job-mcp-reference/artifacts/diagram.drawio) and the [detailed journey reference](../../../nexcanvas-output/job-mcp-user-journey/detailed/artifacts/diagram.drawio) for gray bands, role-specific icons, numbered arrows, decision diamonds and explanatory notes. Reuse their visual grammar, not their historical version labels or as-is flow.
2. WHEN viewing Technical Flow, THEN the diagrams SHALL show connection and bootstrap, exact verified protocol calls, local folder/SOP ownership, minimized preview and approval, denied/stale/unavailable paths, transient processing, and the distinct telemetry route. Local, public and private operations SHALL be distinguishable without color alone. Do not publish host administration, IPs, secrets, or checker internals.
3. WHEN viewing Docs, THEN figures SHALL separately explain the application journey, ATS and review loops, privacy boundary, and activity metrics wherever those subjects already need a visual. Each figure SHALL have a title, one-sentence description, semantically chosen icons and labels, and avoid copying a dense technical swimlane into every section. Start and Examples remain unchanged except shared chrome or necessary cross-links.
4. WHEN publishing a figure, THEN a maintained NexCanvas project, editable Draw.io source, same-source web export and meaningful text equivalent SHALL exist. Record provenance, render identity, icon licensing and QA results. Provide an accessible path to the text and full-size view; no missing images or clipped connectors, labels and icons at desktop or phone size.
5. IF the spec, source and served diagram disagree on endpoints, steps, payloads, privacy choices or owner roles, THEN the release SHALL stop until the diagram is regenerated from reconciled evidence and reviewed against the shipped behavior.

### Requirement 8: Proof before release

**User Story:** As the operator, I want to approve a working local version before publication, so that changes to privacy and copy do not break a service people already use.

#### Acceptance Criteria

1. WHEN implementing this spec later, THEN author or update manual test cases first and link focused browser/API/CLI tests. Verify the rebuilt runtime identity, health JSON, actual browser journeys and typed tool results; an HTTP 200 returning the wrong content type is a failure.
2. WHEN testing the interactive surfaces, THEN verify intentional control ownership, meaningful focus and names, empty/stale/failed/populated states, close/back/reload behavior and diagram links. Use semantic selectors first and stable `data-testid` hooks only where needed. Home owns the primary Start CTA; the managed local workflow owns the send decision.
3. WHEN handing off for owner review, THEN provide local URLs, desktop/mobile screenshots, reduced-motion evidence, actual network assertions for accept/decline and before/after city fixtures. Manual visual and copy review SHALL accompany automation results. Capture screenshots and traces under `output/playwright/job-mcp-privacy-and-web-overhaul/`.
4. WHEN production release is separately approved, THEN verify backups, rollback, exact version and privacy configuration; run public browser checks and compatible MCP bootstrap/discovery checks; verify the private Mezzo route and projection separately. Do not use real applicant documents or overwrite persisted personal data for validation.

### Requirement 9: Make the first visit useful even when optional parts fail

**User Story:** As someone with a job posting in front of me, I want to see a practical next step immediately, so that I can tell whether this tool fits my situation.

#### Acceptance Criteria

1. GIVEN a cold visit at 390 × 844 or 1440 × 900, WHEN Home renders, THEN the brand, a plain-language outcome and the primary Start action SHALL be in the first viewport. At 320px width and enlarged text, the action SHALL remain readable and reachable without horizontal scrolling. City activity, animation and examples SHALL not push the action down.
2. WHEN the public snapshot is slow, missing, stale or populated with long city labels, THEN the homepage SHALL still render its core copy and navigation. The optional module SHALL not generate a noticeable layout jump or show a false zero. WHEN motion or an example image fails to load, THEN the user SHALL still be able to start and read what the feature does.
3. WHEN writing the hero and supporting copy, THEN lead with a real situation and action, for example: “Found a job you want to apply for? Start with your CV and the job posting.” Use a labeled sample to show what changes after review, including one thing the tool won't invent. Owner review SHALL reject any paragraph that could describe a generic AI product unchanged. Suggested copy here is not approved publication copy.
4. WHEN reviewing before-and-after prototypes, THEN ask a first-time reader to explain what the tool does, what stays on the computer, and where to start without coaching. Record where they hesitate and revise the copy before approval. Do not use an AI detector percentage as an editorial or usability gate.

### Requirement 10: Preserve working journeys, links and print layouts

**User Story:** As someone returning through a saved link or looking at a sample on my phone, I want to land on useful content without losing my place or changing the printed document.

#### Acceptance Criteria

1. WHEN coming from Home, a bookmark, navigation back, or a footer link, THEN Start, Examples, Docs, Technical Flow and Privacy SHALL load their intended content. Maintain the legacy prompt redirect and existing public section anchors, or supply an explicit tested redirect. Primary setup SHALL continue to use Start.
2. WHEN copying a setup prompt, THEN verify the clipboard contains the displayed prompt. IF clipboard permission is unavailable, THEN provide selectable text and a clearly visible manual fallback; the page SHALL NOT claim “Copied” when the clipboard did not change.
3. WHEN opening a CV preview on a phone, THEN keep the full document accessible without body-level horizontal overflow, through a readable preview or a clearly marked, scrollable document viewport. The source A4 print geometry, fonts, and output pagination SHALL remain unchanged.
4. WHEN replacing diagrams, THEN inventory existing SVG and PlantUML URLs and Docs anchors. Each shall keep its meaning, redirect with a tested path to the replacement, or be clearly marked as a dated historical artifact. Review all five Docs figures explicitly, including the interview-prep figure; do not silently drop it.

### Requirement 11: Keep product claims and approval behavior consistent after launch

**User Story:** As the operator, I want future updates to preserve the same privacy and workflow promises, so that a marketing refresh, kit update, or network failure cannot quietly change what users agreed to.

#### Acceptance Criteria

1. WHEN copy or behavior changes, THEN a reviewable claims inventory SHALL tie each promise on Home, Start, Docs, Technical Flow, Privacy and the managed prompts to an owner and evidence. Test that original-file storage, transmitted text, repeat review, retention and origin counting use consistent language. Claims about the user's AI provider must not be inferred from what the Job MCP server does.
2. IF a request times out after transmission may have begun, THEN the managed client SHALL distinguish “not sent” from “result not confirmed,” avoid silent retries of document payloads outside the approved retry policy, and never mint a successful review receipt for an unknown result. A failure message SHALL say what the user can safely do next.
3. WHEN deploying the analytics cutover, THEN verify counts and privacy invariants across producer, collector, dashboard, and public cache using synthetic events. Proof SHALL cover restart/replay, old and new process overlap, and rollback without reintroducing hashes. The operator SHALL have a way to tell stale data from actual zero use.

## Traceability and planned proof

Manual cases below are planned, not present or passed. Website cases belong under `experimental/application-package-mcp/qa/manual-testcases/`, matching focused suites under `qa/automation/playwright/`; collector cases belong under `ops/mezzo-traffic-dashboard/qa/manual-testcases/`.

| Requirement | Contract owner and failure to exercise | Manual case | Focused proof |
|---|---|---|---|
| R1 | Notice, client setup and privacy data map; no undeclared tracking on first visit | PRIV-01 notice and no forced choice | Browser first-load/storage/network audit; reviewer checks notice against runtime inventory |
| R2 | Edge → collection → SQLite → Mezzo → public snapshot; absent/low/mixed-period data | CITY-01 counts, filters, cutover | SQLite fixtures, dashboard and homepage browser cases; verify legacy aggregation cannot double count |
| R3 | Managed instructions, Python SOP, MCP client; decline, broadened scope, expired receipt, direct client | SEND-01 preview, approve, deny | Capture request bytes from synthetic payload; assert zero check requests on denial; fixture legacy and new clients |
| R4 | Errors, proxy logs, backups and upgrades; leaking markers and unsafe rollback | OPS-01 retention and no raw payload | Inspect test logs/SQLite, run upgrade and restore drills in disposable environment |
| R5 | Public homepage and voice brief; CTA buried, repeated slogans, unsupported claims | HOME-01 first impression | Before/after review, exact copy and CTA navigation assertions |
| R6 | Shared chrome and Dragon Gate; broken mobile nav, stale favicon, indistinguishable fish outcomes, motion preference | HOME-02 responsive and motion | Multi-width screenshots, full-cycle recording for all three fish outcomes, keyboard and reduced-motion cases, route regression |
| R7 | NexCanvas contract and public assets; stale source, overlap, broken mobile text alternative | FIG-01 each figure desktop and mobile | Editable source/export validation, actual browser screenshots and text equivalence alongside manual review |
| R8 | Local build, public Docker service and private dashboard; wrong runtime or fake readiness | REL-01 release replay | Health/build identity, MCP and kit smoke, public and private browser proof, rollback notes |
| R9 | Homepage hierarchy and optional content; late snapshot or missing asset blocks first action | HOME-03 first viewport and fallback | Cold-load viewport geometry, disabled/failed assets, owner and first-time reader review |
| R10 | Setup clipboard, public links and example Print/Preview; broken legacy links, overflow, false copy | NAV-01 deep links, clipboard and CV previews | Browser navigation, denied clipboard fixture, phone geometry and desktop PDF print comparison |
| R11 | Public claims, local request states and analytics cutover; duplicate retry, stale count, promise drift | REL-02 consistency and ambiguous recovery | Source-to-copy review with CLI timeout fixture and collector restart/replay integration tests |

## Model handoff for future implementation

| Work | Preferred model | Handoff and acceptance |
|---|---|---|
| Dragon Gate animation, custom carp-to-dragon SVG mark and favicon, Docs and Technical Flow NexCanvas diagrams | GPT-6.2 Astra | Own visual concepts, editable artwork and diagram sources, web exports, and visual QA against R6–R7. Hand off approved assets, dimensions, motion behavior, and reviewed previews. |
| General coding, privacy and analytics controls, local SOP and client enforcement, web integration, regression tests and release preparation | GPT-6 Luna at high reasoning, or GPT-6.2 Sol | Own the working integration. Verify visual assets in the rebuilt site at their actual sizes, run the privacy and workflow tests, and preserve the signed-off artwork and diagrams. |

These are model preferences, not permission to start implementation, run agents in parallel, or deploy. Confirm model availability at execution time; if Astra is unavailable, flag that before substituting a model for the visual work. The same requirements and review gates apply regardless of model.

## Lessons applied and decisions for approval

| Source or lesson | Requirement consequence |
|---|---|
| Approved NexCanvas renders show the value of lanes and local/remote boundaries, but their labels predate this change | R7 uses them as visual references and requires revalidation against code before embedding |
| Existing kit version gate protects stale workspaces but does not prove a user's decision | R3 and R4 bind approval to actual dispatch and preserve private workspace data |
| Public dashboard previously conflated requests and usage; hashing currently underpins city visibility | R2 keeps separate denominators and verifies a named migration boundary |
| Blog Writer work mode favors practical reasoning over generic slogans | R5 requires evidence-led landing-page copy with human approval, not a global writing-skill modification |
| Prior runtime release verified site, MCP and dashboard separately | R8 requires that separation plus a local review gate |

Decisions requested now: approve the **no persistent visitor hash** direction and accept loss of new unique-user estimates; approve retaining the Dragon Gate artwork and checker comparison; approve keeping the four secondary routes intact except shared chrome, updated figures and necessary privacy links. Exact retention periods, public city suppression threshold, final notice language, icon choice and scope/retry details will be proposed in design and need explicit owner review. None are authorized for rollout here.

Primary references: [Kiro Feature Specs](https://kiro.dev/docs/specs/feature-specs/), [MCP tool interaction](https://modelcontextprotocol.io/specification/2025-11-25/server/tools), [GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng), and [§ 25 TDDDG](https://www.gesetze-im-internet.de/ttdsg/__25.html). The privacy requirements are product controls and review gates, not a legal determination.
