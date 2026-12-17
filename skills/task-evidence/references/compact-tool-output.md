# Compact tool output

Decide what question the output needs to answer. Select and count results locally, then return the scope, the finding, and evidence pointers. Use a file and line, test ID, commit, trace ID, or artifact path that another agent can open. Expand only the evidence needed for the current decision.

| Source | First result to return |
|---|---|
| File search | State the worktree, folders, and query. List matching paths first, then show relevant lines for likely hits. Report zero hits with the searched scope. Check path, spelling, or file filters before concluding a symbol is absent. |
| Code diff or release comparison | State the two revisions or snapshots. Start with changed files and diff size. Extract hunks that affect the reviewed behavior, including deletions and conflicts. Carry forward open checks and any evidence invalidated by the change. |
| API contract | Compare the actual response or fixture with the documented contract. Show added, removed, or changed fields, types, status codes, and error meanings. Include checked versions and example IDs. |
| Runtime logs | State service, environment, and time range. Group repeated errors by type or cause, report counts, and keep one representative trace or timestamp. Retain the first relevant failure and surrounding causal events. |
| Conversation evaluation | Report scenario counts and failures by category. For each material failure, keep the scenario ID, expected behavior, and the decisive turn. Open earlier turns when intent or state depends on them. |

Label samples and capped results. If an exact total matters, calculate it before limiting displayed lines. Distinguish a successful search with zero hits from a failed or incomplete query. Keep excerpts free of secrets and personal data and follow the project's artifact retention rules.
