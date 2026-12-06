# Local hard-gate benchmark — 2026-12-04

This report is local-only. It was run against the local MCP at `http://127.0.0.1:5943/mcp`; nothing was deployed.

## Test setup

- Benchmark CV: the current two-page Mercedes application CV already in this repository.
- Job descriptions: three existing application intakes — Mercedes-Benz Insurance Services, SAP Threat Modelling, and Vishay Semiconductor Controlling.
- Local MCP build: service `0.2.34`; workspace kit `2026.12.04-hard-gate.4.0-lmroman`.
- The MCP received only extracted CV/JD text or selected writing text. The report does not store those raw texts.

## Three rounds

| Round | What it checked | Result |
| --- | --- | --- |
| 1 — ATS fit | Current CV against all three JDs, including matched and missing keyword lists | 3/3 completed; scores 42, 0, and 57; all passed the current-workspace gate |
| 2 — Writing fit | Selected cover-letter text for reader fit, evidence risk, and AI-like patterns | 3/3 completed; all returned an honest `high` risk result requiring revision |
| 3 — Revision plan | Separate revision advice path for the same three applications | 3/3 completed; one low-risk plan and two high-risk plans |

The high-risk writing results are not a system failure. They show that the supplied drafts still need editing before a user should call them ready.

## Gate and safety proof

- A current manifest passed before every valid ATS, writing, and revision call.
- A deliberately stale manifest was blocked with `workspace_update_required` before scoring.
- The local update policy is copy-and-backup-only. User CVs, profiles, voice samples, photos, signatures, jobs, applications, outputs, and unrelated instructions are protected from delete, move, rename, and overwrite operations.
- Plain-language guidance is installed in `profile/agent-style-guide.md` and referenced by the managed agent files.

## Layout check

- The benchmark CV is two pages and A4.
- The reference profile is Latin Modern Roman. New application PDFs must embed `LMRoman10-Regular` and `LMRoman10-Bold`; older benchmark PDFs may still show the pre-gate Inter/Menlo mix until regenerated.
- The local kit's cover-letter contract uses the historical Latin Modern Roman profile from the Mercedes reference; generated PDFs must embed `LMRoman10-Regular` and `LMRoman10-Bold`, render to a PNG, and be opened for visual review.

## Automated evidence

- `npm test`: 68 passed, 0 failed.
- `samples/local-kit-regression/run_regression.py`: 3/3 application scenarios passed, including generator output, interview-prep reviews, manifest checks, and layout checks.
