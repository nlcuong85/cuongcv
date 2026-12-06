# Job MCP user journey

This folder contains the editable draw.io source for the Job MCP user journey.

## Visual language

- Six color-matrix swimlanes match the Job MCP infrastructure diagram.
- Each role lane has an architecture-style icon in its header.
- The seven phase rail shows the user journey from an empty folder through job 2, job 3, and later jobs.
- Amber diamonds are hard gates; purple dashed rails represent MCP request/response; pink marks the review/privacy boundary.

## Source of truth

`job-mcp-user-journey.drawio` is the canonical editable artifact. The diagram is deliberately provider-neutral and documents the local-first privacy boundary, bootstrap, manifest audit, employment-type decision, ATS checks, writing loops, render gate, receipts, and copy-and-keep migration.

## Verification

The NexCanvas composition QA profile passes with zero errors. The remaining warnings are advisory explicit-port warnings on the horizontal flow rails. The diagram was synchronized and visually reviewed in draw.io after the icon pass.

No production files were changed by this diagram task.
