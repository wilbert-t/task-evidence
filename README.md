# Task Evidence

**Run tests without filling your agent's context with test logs.** Task Evidence wraps an existing check and returns the real exit code, recognized pytest or Vitest totals, and a path to a compact result. A second agent can pick up the task with evidence tied to the source that was checked.

## Install

```sh
npx skills add wilbert-t/task-evidence --skill task-evidence
```

You can also copy [`skills/task-evidence/`](skills/task-evidence/) into your agent's skills directory, or give an agent the [online instructions](https://raw.githubusercontent.com/wilbert-t/task-evidence/main/skills/task-evidence/SKILL.md) and ask it to use the bundled script. A web-only chat can read the instructions. Running checks requires an agent or terminal with local shell access, Python 3.11+, and a Git checkout with at least one commit.

## Try it

Ask your agent to use the **Task Evidence** skill for an existing check and leave a short handoff. To use it directly, run the wrapper from the project under test and supply the script's installed path.

```sh
python3 /path/to/task-evidence/scripts/task_evidence.py \
  run checkout-fix --reporter pytest -- python3 -m pytest tests -q
```

### Modes

| Mode | What it saves | Best for |
|---|---|---|
| `light` (default) | Command, exit code, recognized counts, and Git source fingerprint | Routine checks and the smallest footprint |
| `medium` | The same record plus up to 32 KiB of output on failure | Debugging and review |
| `strong` | The same record plus up to 128 KiB on success or failure, pinned | Release, migration, or incident evidence |

Set `--mode medium` or `--mode strong` before the command separator. The same test command runs in every mode. Use Light when tool output might contain sensitive data. Capture performs no redaction.

For **handoffs**, link the JSON result and state the next step. Compare `snapshot` with the saved fingerprints before reusing a result. Dependencies and ignored files need their own checks.

For **retention**, use `preview-expiry <task>` to list unpinned excerpts beyond their retention period. The preview leaves files in place. Records are shared among worktrees of the same clone through the local Git metadata directory.

For searches, diffs, API contracts, runtime logs, and conversation evaluations, see the [compact output guide](skills/task-evidence/references/compact-tool-output.md).

## Development

Run `python3 -m unittest discover -s tests -v`. Tests use disposable Git repositories and Python subprocesses, with no network or additional packages.

This is an original implementation informed by [Context Mode](https://github.com/mksglu/context-mode), [pytest-reportlog](https://github.com/pytest-dev/pytest-reportlog), [Codex Session Handoff](https://github.com/lifang336/codex-session-handoff), and [restic's retention preview](https://restic.readthedocs.io/en/stable/060_forget.html).

[MIT License](LICENSE)
