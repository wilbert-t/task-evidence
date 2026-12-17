# Task Evidence

**Run tests without filling your agent's context with test logs.** Task Evidence wraps an existing check and returns the real exit code, recognized pytest or Vitest totals, and a path to a compact result. A second agent can pick up the task with evidence tied to the source that was checked.

## Install

```sh
npx skills add wilbert-t/task-evidence --skill task-evidence
```

You can also copy [`skills/task-evidence/`](skills/task-evidence/) into your agent's skills directory. The runner itself requires only Python 3.11+ and Git. It works from a Git checkout with at least one commit.

## Try it

Ask your agent to use the **Task Evidence** skill for an existing check and leave a short handoff. To use it directly, run the wrapper from the project under test and supply the script's installed path.

```sh
python3 /path/to/task-evidence/scripts/task_evidence.py \
  run checkout-fix --reporter pytest -- python3 -m pytest tests -q
```

- **Passes** retain the command, exit status, test totals when recognized, and a fingerprint of the Git state.
- **Failures** can retain the last 32 KiB of output with `--capture-output`. Capture is opt-in and does not redact secrets.
- **Handoffs** link to the JSON result and state the next step. Compare `snapshot` with the saved fingerprints before reusing a result. Dependencies and ignored files need their own checks.
- **Retention** previews expired unpinned excerpts with `preview-expiry <task>`. It never deletes artifacts. Records are shared among worktrees of the same clone through the local Git metadata directory.

## Development

Run `python3 -m unittest discover -s tests -v`. Tests use disposable Git repositories and Python subprocesses, with no network or additional packages.

This is an original implementation informed by [Context Mode](https://github.com/mksglu/context-mode), [pytest-reportlog](https://github.com/pytest-dev/pytest-reportlog), [Codex Session Handoff](https://github.com/lifang336/codex-session-handoff), and [restic's retention preview](https://restic.readthedocs.io/en/stable/060_forget.html).

[MIT License](LICENSE)
