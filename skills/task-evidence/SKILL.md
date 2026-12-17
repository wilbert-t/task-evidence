---
name: task-evidence
description: Capture concise evidence from tests, builds, and lint checks in a Git project. Use for noisy verification, handoffs between coding agents, or resuming work after context compaction.
license: MIT
---

# Task Evidence

Use Git and Python 3.11 or later. Run a finite check from the Git worktree under test after its first commit. Resolve `scripts/task_evidence.py` relative to this skill directory and keep the working directory in the project.

```sh
python3 /path/to/task-evidence/scripts/task_evidence.py run checkout-fix --reporter pytest -- python3 -m pytest tests -q
```

Use `--reporter vitest` for Vitest or omit `--reporter` for other commands. The helper prints one JSON record with the real command exit and any recognized test totals. It saves the details under `task-evidence/<task>/` in the shared Git metadata directory. The run is local to this clone, including its linked worktrees. A zero exit alone does not prove every required check ran.

A routine pass saves metadata only. For output safe to store, pass `--capture-output` before `--` to retain up to 32 KiB at the end of a failed run. Add `--pin` to keep the excerpt for a successful milestone or protect a failure excerpt from expiry. Keep secrets and personal data out of arguments and captured output. Capture performs no redaction. If the runner reports `evidence_error`, the exit outcome still applies, but verify which evidence was saved.

## Handoff

Update the existing task handoff with the goal, worktree, evidence path, remaining checks, and one next action. Link the result rather than pasting full output. Copy the compact result into an approved shared handoff when moving to a different clone or machine.

Before reusing a result, run `python3 /path/to/task-evidence/scripts/task_evidence.py snapshot` in the target worktree. Compare it with both saved fingerprints. The fingerprint describes the Git state sampled before and after the check, including staged, unstaged, and non-ignored untracked files. Check ignored dependencies, configuration, databases, and intervening edits separately when they matter.

## Retention

Run `python3 /path/to/task-evidence/scripts/task_evidence.py preview-expiry checkout-fix` to list unpinned excerpts older than 30 days and the space they occupy. The preview leaves files in place. Preserve logs still needed by an open handoff, release, or incident.
