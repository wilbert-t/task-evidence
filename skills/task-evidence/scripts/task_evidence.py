"""Record local verification results without streaming test logs into the chat."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CAPTURE_BYTES = 32 * 1024
STRONG_CAPTURE_BYTES = 128 * 1024
EXPIRY_SECONDS = 30 * 24 * 60 * 60
COUNTS = re.compile(
    r"(\d+) (passed|failed|skipped|xfailed|xpassed|deselected|errors?|todo)\b"
)
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")


def git(*args: str, cwd: Path | None = None) -> bytes:
    return subprocess.check_output(
        ["git", *args], cwd=cwd, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    )


def snapshot(worktree: Path) -> str:
    digest = hashlib.sha256()
    digest.update(git("rev-parse", "HEAD", cwd=worktree))
    for index in (("--cached",), ()):
        command = [
            "git",
            "diff",
            "--binary",
            "--no-ext-diff",
            "--no-textconv",
            "--ignore-submodules=none",
            *index,
            "--",
        ]
        with subprocess.Popen(
            command,
            cwd=worktree,
            stdout=subprocess.PIPE,
            env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
        ) as child:
            assert child.stdout is not None
            diff_digest = hashlib.sha256()
            while chunk := child.stdout.read(64 * 1024):
                diff_digest.update(chunk)
            if code := child.wait():
                raise subprocess.CalledProcessError(code, command)
        digest.update(diff_digest.digest())
    names = git("ls-files", "--others", "--exclude-standard", "-z", cwd=worktree)
    for name in filter(None, names.split(b"\0")):
        path = worktree / os.fsdecode(name)
        mode = path.lstat().st_mode
        if stat.S_ISLNK(mode):
            content_digest = hashlib.sha256(os.fsencode(os.readlink(path)))
        elif stat.S_ISREG(mode):
            with path.open("rb") as source:
                content_digest = hashlib.file_digest(source, "sha256")
        else:
            raise ValueError(f"Unsupported untracked Git entry: {path}")
        digest.update(name + b"\0" + str(mode).encode() + b"\0")
        digest.update(content_digest.digest())
    return digest.hexdigest()


def evidence_root(task: str, worktree: Path) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,79}", task):
        raise ValueError("Use a lowercase task slug with letters, numbers, or hyphens")
    common = Path(
        os.fsdecode(
            git(
                "rev-parse", "--path-format=absolute", "--git-common-dir", cwd=worktree
            ).strip()
        )
    ).resolve()
    root = common / "task-evidence" / task
    if root.resolve() != root:
        raise ValueError(
            "Evidence directory must stay inside the Git metadata directory"
        )
    return root


def test_counts(tail: bytes | bytearray, reporter: str) -> dict[str, int] | None:
    lines = ANSI.sub("", tail.decode(errors="replace")).splitlines()
    for line in reversed(lines):
        summary = line.strip().strip("=").strip()
        if reporter == "vitest":
            if not re.match(r"Tests\s+", summary):
                continue
        elif not re.fullmatch(
            r"(?:\d+ (?:passed|failed|skipped|xfailed|xpassed|"
            r"deselected|errors?|warnings?),? )+"
            r"in \d+(?:\.\d+)?s(?: \([^\r\n]*\))?",
            summary,
        ):
            continue
        counts = {name: int(count) for count, name in COUNTS.findall(summary)}
        return counts or None
    return None


def run(
    args: argparse.Namespace, worktree: Path, root: Path, command: list[str]
) -> int:
    mode = args.mode
    pin = args.pin or mode == "strong"
    capture_output = args.capture_output or mode != "light"
    capture_bytes = STRONG_CAPTURE_BYTES if mode == "strong" else CAPTURE_BYTES
    cwd = Path.cwd()
    before = snapshot(worktree)
    store_error = None
    directory = None
    try:
        root.mkdir(parents=True, exist_ok=True)
        directory = Path(tempfile.mkdtemp(prefix="run-", dir=root))
    except OSError as error:
        store_error = str(error)
    tail = bytearray()
    output_bytes = 0
    interrupted = False
    try:
        with subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        ) as child:
            assert child.stdout is not None
            try:
                while chunk := child.stdout.read(CAPTURE_BYTES):
                    output_bytes += len(chunk)
                    tail.extend(chunk)
                    del tail[:-capture_bytes]
                code = child.wait()
            except KeyboardInterrupt:
                interrupted = True
                child.terminate()
                try:
                    child.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
                code = 130
    except OSError as error:
        interrupted = True
        code = 127
        print(f"Could not run {command[0]}: {error}", file=sys.stderr)
    status = "passed" if code == 0 else "failed"
    if interrupted or code < 0:
        status = "incomplete"
    exit_code = code if code >= 0 else 128 - code
    excerpt = None
    if directory and capture_output and tail and (code != 0 or pin):
        try:
            (directory / "output-tail.log").write_bytes(tail)
            excerpt = "output-tail.log"
        except OSError as error:
            store_error = str(error)
    try:
        after = snapshot(worktree)
    except (OSError, ValueError, subprocess.CalledProcessError):
        after = None
    counts = (
        test_counts(tail, args.reporter) if args.reporter and not interrupted else None
    )
    record = {
        "command": command,
        "cwd": str(cwd),
        "worktree": str(worktree),
        "status": status,
        "exit_code": exit_code,
        "source_before": before,
        "source_after": after,
        "test_counts": counts,
        "output_bytes": output_bytes,
        "excerpt": excerpt,
        "excerpt_truncated": bool(excerpt and output_bytes > capture_bytes),
        "mode": mode,
        "pinned": pin,
        "created_at": int(time.time()),
    }
    record_path = None
    if directory:
        try:
            temporary = directory / "result.json.tmp"
            temporary.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
            record_path = temporary.replace(directory / "result.json")
        except OSError as error:
            store_error = str(error)
    print(
        json.dumps(
            {
                "status": status,
                "mode": mode,
                "exit_code": exit_code,
                "test_counts": record["test_counts"],
                "source_stable": before == after,
                "result": str(record_path) if record_path else None,
                **({"evidence_error": store_error} if store_error else {}),
            }
        )
    )
    return exit_code


def preview_expiry(root: Path) -> None:
    cutoff = time.time() - EXPIRY_SECONDS
    total = 0
    for directory in sorted(root.glob("run-*")):
        record_path = directory / "result.json"
        excerpt = directory / "output-tail.log"
        if any(path.is_symlink() for path in (directory, record_path, excerpt)):
            continue
        if not (directory.is_dir() and record_path.is_file() and excerpt.is_file()):
            continue
        try:
            record = json.loads(record_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            print(f"Unreadable record: {record_path}", file=sys.stderr)
            continue
        if not isinstance(record, dict):
            print(f"Invalid record: {record_path}", file=sys.stderr)
            continue
        created_at = record.get("created_at")
        if (
            record.get("pinned") is False
            and record.get("excerpt") == excerpt.name
            and isinstance(created_at, int)
            and created_at < cutoff
        ):
            size = excerpt.stat().st_size
            total += size
            print(f"{size:>8}  {excerpt}")
    print(f"{total} bytes eligible for review")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    runner = actions.add_parser("run")
    runner.add_argument("task")
    runner.add_argument("--reporter", choices=("pytest", "vitest"))
    runner.add_argument(
        "--mode",
        choices=("light", "medium", "strong"),
        default="light",
        help="light: metadata; medium: failed output; strong: pinned output",
    )
    runner.add_argument("--capture-output", action="store_true")
    runner.add_argument("--pin", action="store_true")
    actions.add_parser("snapshot")
    actions.add_parser("preview-expiry").add_argument("task")
    argv = sys.argv[1:]
    separator = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_args(argv[:separator])
    command = argv[separator + 1 :]
    if (args.action == "run") != bool(command):
        parser.error("Use 'run TASK [options] -- COMMAND [arguments]' to run a check")
    worktree = Path(os.fsdecode(git("rev-parse", "--show-toplevel").strip())).resolve()
    if args.action == "snapshot":
        print(snapshot(worktree))
        return 0
    root = evidence_root(args.task, worktree)
    if args.action == "preview-expiry":
        preview_expiry(root)
        return 0
    return run(args, worktree, root, command)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Task evidence: {error}") from error
