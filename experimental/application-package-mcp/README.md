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

### Current-check hard gate

The three checker tools (`check_ats_resume_fit`, `check_writing_human_fit`, and `suggest_writing_revision`) require a current privacy-safe workspace manifest in every call. The server compares the reported kit version, required roots, and managed-file hashes before it scores or revises anything. A missing or stale manifest returns a plain-language update message and no score. The supplied `mcp_check_client.mjs` runs the local audit and attaches the manifest automatically.

Workspace updates are copy-and-backup only. They never delete, move, rename, or overwrite candidate-owned files. Detailed folder inventories stay local; only bounded managed paths, required roots, version state, and hashes are sent for the audit.

The local kit includes workflow gates, optional interview prep, general writing review, and a public client, but **not** checker logic: one recorded CV review loop, three distinct cover-letter review loops, and two interview-prep review loops are required before an agent describes those artifacts as ready. General writing can use one, two, or three review loops. Interview prep is optional; if accepted, the local agent asks for interview details, culture-fit/outside-work context, concerns, and real examples before creating `interview-prep.md`, then sends only selected prep sections to the MCP checker. The public `audit_workspace_manifest` tool receives only a structure/version manifest; it cannot read a student's disk or document content.

The four agent entry files and GitHub Copilot's native `.github/copilot-instructions.md` have the same marked mandatory Job MCP policy block. Updates preserve user-authored text outside those blocks. The Copilot path instructions and prompt file are whole-file managed and backed up before updating. The marked section of `profile/agent-style-guide.md` is also refreshed while preserving added text outside it. Existing candidate profile, voice, job, application, and output files stay protected.

For a fresh or stale workspace, call `get_complete_bootstrap`. It returns the installer URL and SHA-256 of the complete public archive, including fonts and visual assets. The installer writes only inside a user-approved dedicated folder, preserves candidate data, and produces a privacy-safe manifest. Require `workspace_current` from `audit_workspace_manifest` before application work; the older text-only template and kit calls are not complete-install proof. For every new JD, the local SOP prints a mandatory employment-type question and refuses to record the decision without the user's answer tied to the current JD hash.

## Development

```bash
npm ci
npm test
# Start the local service on port 5943 in another terminal before this regression.
APPLICATION_MCP_URL=http://127.0.0.1:5943/mcp python3 samples/local-kit-regression/run_regression.py
npm run start:http
```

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
