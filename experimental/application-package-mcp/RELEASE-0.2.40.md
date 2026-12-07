# 0.2.40 — 256 KiB complete request limit

Both HTTP adapter and MCP handler allow a maximum 262,144-byte body.
The installed managed client enforces the identical byte ceiling before sending.
New workspace kit: 2026.12.07-payload-256.1. Existing clients must update managed files.

ATS CV, JD and section text, writing checks and revision text each allow up to
262,144 characters, subject to the stricter combined 262,144-byte HTTP envelope.
The installed client uses the same ceiling and rejects oversize packets without truncating.
This does not permit uploading raw documents or private profiles.
Boundary regression: 65,537 and 262,144 bytes pass transport; 262,145 returns 413.
