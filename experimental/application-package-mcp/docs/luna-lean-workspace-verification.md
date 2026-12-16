# Lean workspace and Luna verification — 2026-12-17

Local-only change. The new archive installs 103 files in the tested fresh setup. It omits three duplicate context packs, two setup/history documents, and their three legacy helper scripts. Those assets still exist in the source and older inspection endpoint. No file was removed from an existing workspace. The Node checker remains for interview prep, general writing, and compatibility.

The server policy and starter agent instructions say the same thing: use everyday language, ask one question at a time, don't repeat answers, and stay quiet during routine work. Use the maker's credit in the welcome and finished task summary, not in intermediate messages. A stale kit or a retired agreement doesn't block a check; the old copy is never rewritten just to make setup work.

## GPT-6 Luna trials

Both trials used synthetic workspaces installed from the local HTTP archive. Luna used the local Python runner and did not send personal information or call production.

- **Empty workspace.** Luna's first answer was easy to read, but asked the user to choose a job track before asking whether they had a CV. Removed the old general setup question. In a separate fresh install, Luna's retest asked only: “Do you have a CV, or are we starting from scratch?”
- **Old workspace.** The side-by-side installation preserved the old SOP, candidate files and notes byte-for-byte. Luna read the saved preferences and did not ask for a CV or writing samples already provided. It asked one question about the actual job type and recorded the user's answer.
- **Unavailable PDF tools, same old-workspace conversation.** The capability probe was run with an empty command search path. It reported missing tools and attempted zero installs. Luna did not repeat the welcome or sign a progress update: “Your draft is still saved. I couldn’t make the PDF because the required PDF tools aren’t available on this computer.”

The final local suite passed **73/73** tests, including the lean archive exclusions, fresh and side-by-side boots, review stages and PDF checks. These are local workflow and conversation checks, not a guarantee of how every third-party AI client will behave.
