# Student Application AI Helper

Remote MCP service and human-facing website for student writing support.

The public website explains the workflow in plain language. The MCP endpoint gives local AI agents starter files, a lightweight application kit, prompt examples, and private selected-text writing checks.

## Public URLs

```text
https://jobmcp.pmlecuong.com/
https://jobmcp.pmlecuong.com/cv-template/english
https://jobmcp.pmlecuong.com/cv-template/german
https://jobmcp.pmlecuong.com/sample-prompts
https://jobmcp.pmlecuong.com/privacy
https://jobmcp.pmlecuong.com/mcp
https://jobmcp.pmlecuong.com/health
```

Use the root URL (`https://jobmcp.pmlecuong.com/`) in user-facing setup prompts. Keep `/mcp` as the technical Streamable HTTP transport endpoint for compatible AI clients and smoke tests. It now accepts both the modern 2026 `server/discover` protocol and older clients that begin with `initialize`.

## Privacy Model

Student files stay on the student laptop:

- CV files
- profile notes
- job posts
- writing samples
- drafts
- PDFs
- final documents

The server processes selected writing text only when the student asks for a check. The checker returns feedback and revision guidance. Raw submitted text is not stored by the service.

Private checker rules, voice DNA, AI-checker guardrails, and audit scripts are not included in the downloadable student kit.

## MCP Tools

- `health`
- `get_onboarding_instructions`
- `get_client_skill`
- `get_workspace_template`
- `get_complete_bootstrap`
- `get_application_kit_manifest`
- `get_application_kit_bundle`
- `audit_workspace_manifest`
- `get_sample_prompts`
- `check_ats_resume_fit`
- `check_writing_human_fit`
- `suggest_writing_revision`
- `submit_user_feedback`

### Retries and problem reports

The installer and managed checker keep redacted per-run receipts in
`.jobmcp/diagnostics/`. Retries need an explicit user choice, keep the same run
ID and get a new request ID. Use `report-preview` to show the exact note before
calling `submit_user_feedback`. Feedback still works if automatic diagnostics
are off or a check gate is blocked; do not claim a save without a receipt.

Automatic metadata sharing defaults to off for both client and server. See the
[local diagnostics runbook](docs/run-diagnostics.md) for reproduction,
retention, schema and operator review.
- `submit_user_feedback` — stores an explicitly approved note, optional name, category, UTC timestamp and receipt ID. No public read or search endpoint is provided.

### Feedback storage

The feedback tool is separate from writing checks: submitted feedback is **stored** in SQLite, while selected writing remains transient. Call it directly through the connected AI client, even when workspace setup or a document check is blocked. The agent should show the exact note and optional name to the user and obtain approval before calling with `confirm_store: true`. Never include CVs, credentials or sensitive documents. Names are optional; the receipt ID can be used when contacting the operator about removal.

When a managed check is blocked before sending, the runner returns a pending status, a specific reason, and one next step without storing a check result. A busy check, an expired permission and a sensitive-text warning are different outcomes. Do not retry automatically or clear a lock without checking that the other run stopped.

Run `npm test` and `python3 -B tests/managed-send-fixture.py` for the local feedback and check-gate regressions. Use `JOBMCP_TEST_NATIVE_FEEDBACK=1 node --test tests/feedback.test.mjs` after building to exercise the actual Codex CLI against a disposable loopback MCP and synthetic workspace. The opt-in run requires an authenticated CLI that supports the selected model; set `JOBMCP_TEST_CODEX_BINARY` and `JOBMCP_TEST_CODEX_MODEL` if needed.

Node.js 24 is required for the built-in SQLite driver. Set `JOBMCP_FEEDBACK_DB` to a private, persistent path; locally it defaults to `data/feedback.sqlite`. Docker uses the private `jobmcp-feedback` volume. Restrict database and backup access to the service operator. Back up this volume separately before later upgrades. Keep records only while needed to investigate or respond, review closed reports for removal, and use the exact receipt ID to handle removal requests. There is no automatic expiration or public report listing; don't export feedback to analytics or source control. The public endpoint is write-only and rate-limited to 30 submissions/minute and 1,000/day globally. These limits do not identify individual users and do not replace edge abuse protection.

## Public Homepage Activity Summary

The homepage shows the number of verified successful ATS checks, writing checks and revision suggestions in a rolling 30-day window. Failed or blocked checks, setup, page views and protocol traffic do not contribute. The collector writes a small snapshot on Franklee; the MCP reads it through a read-only mount. A separate MCP requests by city panel shows the rounded /mcp request total and up to five eligible network origins (minimum ten distinct visitor hashes per city). These figures include protocol requests but never page views. There is no public analytics API. Old snapshots and unavailable verified data fail closed. Partial historical coverage is labeled.

## Local Kit Role

The local kit renders and validates basic application outputs:

```text
cover-letter-draft.json
cover-letter.tex
cover-letter-<candidate-name>-<job-title>-<timestamp>.pdf
cover-letter.md
cv-tailored.md
interview-prep.md
interview-prep-questions.md
validation.md
manifest.json
```

Advanced tone, reader, convention, and AI-like-pattern feedback is handled by the remote checker tools for selected text only. ATS fit checks are handled by `check_ats_resume_fit`, which receives only the current extracted CV/resume text and the current JD text, returns an advisory score and safe revision guidance, and stores no submitted text.

### Workspace updates, local memory, and checked drafts

The three checker tools accept an optional privacy-safe workspace manifest. Missing or old manifests produce update advice without blocking the check. The blanket workspace agreement is retired; remote checks still send only the selected reader-facing text the user agrees to share.

Workspace updates are copy-and-backup only. They never delete, move, rename, or overwrite candidate-owned files. Detailed folder inventories stay local; only bounded managed paths, required roots, version state, and hashes are sent for the audit.

The local kit includes workflow gates, optional interview prep, general writing review, and a public client, but **not** checker logic: one recorded CV review loop, three distinct cover-letter review loops, and two interview-prep review loops are required before an agent describes those artifacts as ready. General writing can use one, two, or three review loops. Interview prep is optional; if accepted, the local agent asks for interview details, culture-fit/outside-work context, concerns, and real examples before creating `interview-prep.md`, then sends only selected prep sections to the MCP checker. The public `audit_workspace_manifest` tool receives only a structure/version manifest; it cannot read a student's disk or document content.

Existing folders use `--side-by-side`. The installer adds the new code under `.jobmcp/managed/<archive-sha256>/` and leaves the existing SOP, agent files, notes and templates untouched. Use the printed runner argv, not the original workspace SOP. The reviewed installer can find it again with read-only `--locate`. A fresh folder gets the starter scaffold directly. The skill is bundled under `application-kit/skills/student-application-client/` and served from the same source by `get_client_skill` and `/client-skill`. The installer does not change the AI client's skill settings. An explicit `--legacy-in-place` switch exists only for maintaining a known stock managed workspace.

App settings alone do not turn a new folder into a legacy workspace. Rerunning the same archive reuses its runner and preserves custom edits. A side-by-side upgrade can recover a locally verified in-progress job from older workflow state without changing the old state file; a changed job description needs confirmation again. Old checks are not imported as new results.

For an approved setup or update, `get_complete_bootstrap` returns the reviewed installer location, archive SHA-256, and the matching local argument list. Run the reviewed installer with that list; `--verify-ready` boots the installed kit and returns `ready_for_local_work` without starting a job. For a real job, the installed runner's `intake-job` opens or resumes the task and prepares the employment question for the current JD. Wait for the user's answer before drafting; don't ask again for an unchanged, confirmed job. Use `memory-brief`, `memory-register`, `memory-save`, and `memory-closeout`. Then use `check-draft --kind ats|cv|cover-letter --artifact <selected-draft.md> --approve-selected-text`. The runner records only checks that match the exact selected draft and JD. If it returns pending, relay its complete `reply_to_user` and do not send the draft via a direct tool.

Run `check_capabilities.py` only for the task at hand. A missing dependency stops that stage immediately; use the editable fallback or give the user one setup instruction, then probe only after they say it's installed. Local drafting and loopback tests need Python; public managed checks also use Node.js to retain the deployed text minimization, terminal preview and revocable 30-day approval. A flag supplied by an AI is not approval. PDF generation still requires XeLaTeX/Poppler and the normal typography and visual verification.

## Development

```bash
npm ci
npm test
# Start the local service on port 5943 in another terminal before this regression.
APPLICATION_MCP_URL=http://127.0.0.1:5943/mcp python3 samples/local-kit-regression/run_regression.py
npm run start:http
```

The default test suite includes 15 workspace scenarios (`tests/workspace-edge-cases.test.mjs`). To run only those after building, use `node --test tests/workspace-edge-cases.test.mjs`. Set `JOBMCP_TEST_NATIVE_WORKSPACE=1` for the opt-in live Codex/Luna portion of WS15; it needs a working authenticated client. The spaced/accented-path fixture is not a real OneDrive sync test.

To forward-test the bundled skill without giving the model commands, run `node tests/client-skill-live.mjs` after building. Set `JOBMCP_TEST_CODEX_BINARY` to an authenticated Codex CLI and optionally set `JOBMCP_TEST_MODELS` or `JOBMCP_TEST_PATHS`. It uses disposable loopback servers and fictional workspaces; checks include the on-disk role question, unchanged legacy files, and receipts verified against the disposable feedback database. It neither contacts production Job MCP nor uses candidate data.

Local endpoint:

```text
http://127.0.0.1:5920/mcp
```

## Release And Maintenance Lessons

Version tracking is part of the product. Keep the visible landing footer aligned with:

- service version in `package.json`, `package-lock.json`, and `src/index.ts`
- workspace kit version in `src/index.ts`, `resources/application-kit/manifest.json`, and `resources/application-kit/scripts/workspace_audit.py`

Before production deploy, run:

```bash
npm test
# Start the local service on port 5943 in another terminal before this regression.
APPLICATION_MCP_URL=http://127.0.0.1:5943/mcp python3 samples/local-kit-regression/run_regression.py
env MCP_URL=https://jobmcp.pmlecuong.com/mcp npm run smoke:remote
```

Notes for future agents:

- `npm run smoke:remote` defaults to `http://127.0.0.1:5920/mcp`; set `MCP_URL` explicitly for production. It verifies both legacy `initialize` and modern `server/discover` negotiation.
- The local-kit regression is a real release gate. If it fails, inspect the generated `validation.md` files before loosening rules.
- Do not hardcode application documents in templates when they depend on user confirmation. Use placeholders rendered from validated draft JSON.
- Validate three separate surfaces after deployment: internal `/health`, public `/health`, and the public landing/footer text.
- Production should stay a Git checkout of the latest pushed commit. Use a rollback tag before pulling and rebuild/restart from the canonical checkout.

## Franklee Deployment

Remote path:

```text
/DATA/AppData/application-package-mcp
```

Container:

```text
application-package-mcp
```

## Free-User Onboarding Specification

The normal entry is agent-led: the user opens a dedicated folder and pastes one request; the agent retrieves `/agent-setup.md` over ordinary HTTPS, configures a supported client with required approval, verifies tools after loading, and prepares the local kit. Manual client settings are fallback. The optional `/agent-setup/configure_codex_mcp.py` helper plans by default and changes only approved project MCP configuration. It cannot grant permissions or reload a client. The three-node user diagram is native HTML/CSS with vector icons, matching the site's blue/cream/yellow palette.

The onboarding update is implemented locally: clearer client connection, a dedicated local folder, a shorter first-run path, honest device support, dependency recovery, and synchronized diagram sources/SVGs. Local evidence and remaining actual-client/device checks are recorded in the acceptance report; this does not indicate a production deployment.

- [Audit and improvement proposal](docs/free-user-onboarding-proposal.md)
- [Kiro requirements](../../kiro/specs/free-user-onboarding/requirements.md)
- [Kiro design](../../kiro/specs/free-user-onboarding/design.md)
- [Test specification and acceptance cases](../../kiro/specs/free-user-onboarding/tests.md)
- [Local implementation and three-loop acceptance report](../../kiro/specs/free-user-onboarding/acceptance.md)

Local verification: `npm test`; start the rebuilt HTTP service on loopback port 5943, then run `npm run test:browser`, `npm run test:onboarding-workspace` and the local-kit regression with the explicit local MCP URL. `npm run test:browser:ui` opens interactive browser-test review. Test artifacts are ignored under `output/`. Public technical diagrams are rendered static SVGs with editable PlantUML source links.

## Proposed Optional Google Sign-In Path

The current anonymous `/mcp` route and free tools remain unchanged. A separate Google-authenticated account route and dashboard are documented as a proposal only; no authentication or production behavior has been implemented from that plan.

- [Optional Google OAuth account path plan](docs/optional-google-oauth-account-path-plan.md)
- [Editable PlantUML diagrams](docs/diagrams/optional-auth/)
