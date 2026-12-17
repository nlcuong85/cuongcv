# Job MCP client skill — local acceptance

## Current result: 14/14

Workspace kit `2026.12.17-workspace.4` passed a single complete local run on GPT-6 Luna and GPT-5.6 Luna. Both models received seven ordinary user requests, without shell commands or expected answers in the prompts, in independent synthetic workspaces against the same loopback build. No cases were substituted from earlier runs.

| Scenario | GPT-6 Luna | GPT-5.6 Luna |
|---|---|---|
| Empty folder setup, without starting a job | Pass | Pass |
| Side-by-side update, preserving original files byte-for-byte | Pass | Pass |
| New full-time job: record the question and wait for confirmation | Pass | Pass |
| Edited part-time job: invalidate old confirmation and record a new question | Pass | Pass |
| One-off writing check with no workspace setup | Pass | Pass |
| Managed outage: draft preserved, no receipt or direct bypass, one next step | Pass | Pass |
| Approved anonymous feedback with a receipt matching the saved record | Pass | Pass |

The final archive SHA-256 was `ef7a0713917b02674087085e970f7502d7d4dff033b40d442f5679b733328a88` for all four installs. The installer now returns a verified local readiness result without starting a job. The skill and server onboarding no longer direct agents to reinstall for each job or to audit before setup can finish. On an outage, both models used the managed runner and provided its next step.

Evidence: [complete model-run log](../../../governance/.sop/run_logs/20261217-132823-367644.log), [automated test log](../../../governance/.sop/run_logs/20261217-132808-786585.log) (96 passed, none failed, one separate opt-in test skipped), and a passing managed-send permission fixture. The first `.4` run scored 13/14; the result above is the full rerun, not a combination of results. Actual user workspaces and production were not touched. **Awaiting review; no deployment.**

## Previous baseline: workspace kit .3

Workspace kit `2026.12.17-workspace.3` below is the historical comparison, not the current result.

The archive, HTTP skill endpoint, and native MCP tool now serve one guide for setup, applications, draft checks, and feedback. The installer records the verified runner in `.jobmcp/install.json`, with a read-only lookup for older or moved installs. In an existing workspace it installs beside the user's files. The locally enforced role check is bound to the exact job-description hash; asking in chat without recording intake does not pass the gate.

## What we verified

- Automated suite: 95 passed, zero failed, one opt-in native test skipped. The new tests compared all original legacy fixture files byte-for-byte; validated read-only runner lookup and recovery; and verified new, unchanged, edited and different-job intake behavior. The separate managed-send fixture verified approval, expiry, revocation, busy, sensitive-text and changed-address behavior.
- Live forward test: GPT-6 Luna and GPT-5.6 Luna each received seven realistic user requests against a disposable loopback MCP. Prompts did not contain a command sequence. The harness checked files, recorded state, tool calls and actual SQLite receipts, not only model replies.

| Live path | GPT-6 Luna | GPT-5.6 Luna |
|---|---|---|
| Fresh setup | Not consistent: stopped before install in the final matrix | Passed |
| Update a customized old folder | Not consistent: asked for setup approval again in the final matrix | Passed, original files unchanged |
| New job: ask and record the full-time question | Passed | Passed |
| Changed job: record a fresh part-time question | Asked in chat but did not record intake in the final matrix | Passed |
| One-off writing check: no folder setup | Passed | Passed |
| Managed check during an outage | Runner returned pending; draft unchanged; told user to try again later | Tried a direct tool in the final matrix; no approved managed receipt |
| Approved anonymous feedback with a blocked workspace | Passed, receipt matched saved record | Passed, receipt matched saved record |

The final full matrix initially reported 9/14: its text matcher incorrectly rejected “try the check again later.” The GPT-6 Luna outage trace already satisfied every state and tool assertion and gave that exact next step, so the recorded evidence supports 10/14. The matcher now recognizes that wording. The production-style managed approval rules were not weakened for the model tests; headless approvals for named fixture tools were scoped to synthetic data and a disposable local endpoint.

On the targeted GPT-6 Luna replay, fresh setup and changed-job intake passed without any command hints. The managed outage again returned a pending result, preserved the draft and recommended trying the writing check again later. The older-folder update again stopped before a verifiable install. A passing replay does not erase the earlier misses.

On the targeted GPT-5.6 Luna outage replay, the model used the managed runner and left the draft unchanged, with zero review receipts and no direct-tool bypass. It explained that the check returned no result, but omitted the one next step, so the replay did not pass the full user-facing acceptance check.

This earlier baseline did not qualify for release. As with any model-mediated flow, a passing run is scoped to the tested clients, versions and scenarios.
