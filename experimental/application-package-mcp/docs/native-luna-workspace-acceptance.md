# Live Luna workspace acceptance — 2026-12-17

Scope: GPT-6 Luna through the bundled Codex CLI, using disposable synthetic folders and a local Job MCP build. No production service or private application files were used.

The original timeout was before model execution. An A/B prompt using the same binary and model returned `LUNA_OK` with stdin closed. With the pipe open the CLI reported that it was reading additional stdin, emitted no JSON events, and timed out. Both opt-in test launchers now finish the input pipe after passing their prompts as arguments.

The first live workspace rerun then completed the runner commands but reported old folder names. The current guide and the managed runner now identify `candidate/source/` for originals and `applications/` for new drafts and finished applications. Existing files are left in place, and the user's confirmed folder preferences take priority.

| Live WS15 journey | Result |
|---|---|
| Fresh folder with the root runner | Closed first job, started second job, correct folders, exactly one next question, original draft unchanged. |
| Existing folder with the side-by-side runner | Closed first job, started second job, correct folders, exactly one next question, original draft unchanged. |

Both journeys passed in the full test invocation using workspace kit `2026.12.17-workspace.2`. WS15 verifies the workflow state on disk in addition to the model's final response.

Headless Codex correctly cancelled the separate write-capable feedback call because interactive approval was unavailable. The follow-up interactive Codex test passed with the user's one-time approval: receipt `de1b0ed3-84e0-4ee7-ade6-b714e4d97db6` matched the single anonymous SQLite row, and the synthetic draft and lock stayed unchanged. The test database was not deployed.

To retest locally after building, set `JOBMCP_TEST_NATIVE_WORKSPACE=1`, select the bundled CLI with `JOBMCP_TEST_CODEX_BINARY`, and run `node --test --test-name-pattern=WS15 tests/workspace-edge-cases.test.mjs`. The fixture defaults to `gpt-6-luna`.
