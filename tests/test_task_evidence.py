"""End-to-end checks against disposable Git source trees."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

HELPER = (
    Path(__file__).resolve().parents[1]
    / "skills/task-evidence/scripts/task_evidence.py"
)


class TaskEvidenceTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.git("init")
        (self.root / "source.py").write_text("value = 1\n")
        self.git("add", "source.py")
        self.git(
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "Fixture",
        )

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, capture_output=True, check=True)

    def call(self, *args, cwd=None):
        return subprocess.run(
            [sys.executable, str(HELPER), *args],
            cwd=cwd or self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def run_check(self, source, *options, cwd=None, expected=0):
        process = self.call(
            "run", "demo", *options, "--", sys.executable, "-c", source, cwd=cwd
        )
        self.assertEqual(process.returncode, expected, process.stderr)
        brief = json.loads(process.stdout)
        path = Path(brief["result"])
        return brief, path, json.loads(path.read_text())

    def test_success_keeps_only_metadata(self):
        brief, path, result = self.run_check(
            "print('=== 12 passed, 2 skipped in 0.01s ===')", "--reporter", "pytest"
        )
        self.assertEqual(brief["test_counts"], {"passed": 12, "skipped": 2})
        self.assertTrue(brief["source_stable"])
        self.assertIsNone(result["excerpt"])
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertEqual(self.call("snapshot").stdout.strip(), result["source_after"])

    def test_failure_returns_original_exit_and_bounds_output(self):
        brief, path, result = self.run_check(
            "print('x' * 70000); print('Tests  4 passed | 1 failed (5)'); raise SystemExit(6)",
            "--reporter",
            "vitest",
            "--capture-output",
            expected=6,
        )
        self.assertEqual(brief["test_counts"], {"passed": 4, "failed": 1})
        self.assertGreater(result["output_bytes"], 32768)
        self.assertTrue(result["excerpt_truncated"])
        self.assertEqual(path.with_name(result["excerpt"]).stat().st_size, 32768)

    def test_medium_captures_failed_output_only(self):
        _, passed_path, passed = self.run_check("print('ok')", "--mode", "medium")
        self.assertEqual(passed["mode"], "medium")
        self.assertIsNone(passed["excerpt"])
        self.assertEqual(list(passed_path.parent.iterdir()), [passed_path])

        _, failed_path, failed = self.run_check(
            "print('x' * 70000); raise SystemExit(1)", "--mode", "medium", expected=1
        )
        self.assertFalse(failed["pinned"])
        self.assertTrue(failed["excerpt_truncated"])
        self.assertEqual(failed_path.with_name(failed["excerpt"]).stat().st_size, 32768)

    def test_strong_pins_bounded_output_on_success(self):
        brief, path, result = self.run_check("print('x' * 150000)", "--mode", "strong")
        self.assertEqual(brief["mode"], "strong")
        self.assertTrue(result["pinned"])
        self.assertTrue(result["excerpt_truncated"])
        self.assertEqual(path.with_name(result["excerpt"]).stat().st_size, 131072)

    def test_source_changes_invalidate_fingerprint(self):
        _, _, result = self.run_check("print('ok')")
        path = self.root / "untracked.py"
        path.write_text("value = 2\n")
        untracked = self.call("snapshot").stdout.strip()
        self.assertNotEqual(result["source_after"], untracked)
        self.git("add", "untracked.py")
        self.assertNotEqual(self.call("snapshot").stdout.strip(), untracked)
        brief, _, _ = self.run_check(
            "from pathlib import Path; Path('source.py').write_text('x')"
        )
        self.assertFalse(brief["source_stable"])

    def test_worktrees_share_evidence_root(self):
        sibling = self.root / "linked"
        self.git("worktree", "add", "--detach", str(sibling))
        _, path, result = self.run_check("print('ok')", cwd=sibling)
        self.assertEqual(result["worktree"], str(sibling))
        self.assertTrue(path.is_relative_to(self.root / ".git/task-evidence/demo"))

    def test_expiry_preview_preserves_pinned_evidence(self):
        _, path, expired = self.run_check(
            "print('failure'); raise SystemExit(1)", "--capture-output", expected=1
        )
        _, pin_path, pinned = self.run_check(
            "print('saved')", "--capture-output", "--pin"
        )
        for record_path, record in ((path, expired), (pin_path, pinned)):
            record["created_at"] = 0
            record_path.write_text(json.dumps(record))
        preview = self.call("preview-expiry", "demo")
        self.assertEqual(preview.returncode, 0, preview.stderr)
        self.assertIn(str(path.with_name(expired["excerpt"])), preview.stdout)
        self.assertNotIn(str(pin_path.parent), preview.stdout)
        self.assertTrue(path.with_name(expired["excerpt"]).exists())

    def test_storage_failure_does_not_replace_child_exit(self):
        spec = importlib.util.spec_from_file_location("runner", HELPER)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        args = module.argparse.Namespace(
            capture_output=True, pin=False, reporter=None, mode="light"
        )
        with (
            patch.object(module.tempfile, "mkdtemp", side_effect=OSError("Disk full")),
            patch("builtins.print") as printer,
        ):
            code = module.run(
                args,
                self.root,
                self.root / "evidence",
                [
                    sys.executable,
                    "-c",
                    "raise SystemExit(6)",
                ],
            )
        self.assertEqual(code, 6)
        brief = json.loads(printer.call_args.args[0])
        self.assertEqual(brief["exit_code"], 6)
        self.assertEqual(brief["evidence_error"], "Disk full")
        self.assertIsNone(brief["result"])


if __name__ == "__main__":
    unittest.main()
