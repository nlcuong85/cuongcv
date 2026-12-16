# Local managed-runner verification — 2026-12-16

Local development checkout only. No commit, push, production change or user-workspace migration was performed. Verify parity with the current production Git checkout before proposing a release; this checkout had pre-existing changes and did not have the recorded production commit object.

## What passed

Run: `JOB_MCP_EXISTING_WORKSPACE=<private application-system path> npm test` from the service root. The full suite passed 73 tests.

- A new empty temporary workspace downloaded and installed the exact archive from a loopback Job MCP server.
- A second workspace copied two existing local reference files (the application-layer instructions and writing-mode guide). The side-by-side installer preserved those and the fixture's old SOP and memory byte-for-byte. The runner found a legacy memory fixture and read the registered writing guide locally. The real workspace was checked read-only for Python and PDF capabilities; no live application files were changed.
- Both fixtures used synthetic documents for server calls. ATS and CV writing checks completed; three cover-letter rounds returned low risk. Cached ATS skipped an unchanged call. JD and artifact changes made earlier evidence stale. A hand-written result file did not satisfy managed finalization. A refused local connection returned pending and preserved the draft.
- Both fixtures rendered one-page cover-letter PDFs with embedded Latin Modern Roman regular and bold. The suite also exercised Unicode names and existing renderer validation.
- A simulated empty PATH returned the missing PDF tools and the editable fallback without running an installer. Existing tests also cover unavailable PDF extraction and DOCX dependencies.
- Confirmed lasting preferences survived a new job; the same-job exception did not. The test registered older memory from an unusual path and rejected a symlink.
- Public checkers accepted valid requests with missing/stale manifests and rejected invalid input. No workspace-wide agreement was needed. Kits and memory were not uploaded; remote checks received selected synthetic reader-facing text and the managed-only manifest.

## Limits

The managed runner verifies observable checks; it cannot force an arbitrary AI client to follow its commands. This suite did not run a separate Luna agent, test fresh Windows/Linux machines, or verify browser-rendered output visually. It did not send private materials through the public MCP or run the separate real-profile/application corpus benchmark. Before production, run client-specific and supported-OS trials and verify the release checkout.
