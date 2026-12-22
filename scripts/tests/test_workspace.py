from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import diagnostics  # noqa: E402
import workspace as ws  # noqa: E402


class VerificationLanes(unittest.TestCase):
    def commands(self, command, *paths):
        with (
            patch.object(ws, "changed", return_value=list(paths)),
            patch.object(ws, "merge_base", return_value="abc123"),
            patch.object(ws, "require_frontend"),
            patch.object(ws, "run") as run,
        ):
            ws.verify(command)
        return [" ".join(call.args) for call in run.call_args_list]

    def test_fast_lane_type_checks_and_runs_only_affected_frontend_tests(self):
        self.assertEqual(
            self.commands("check-fast", "frontend/src/a.ts", "agent/src/b.py"),
            [
                "yarn lint",
                "yarn test --changed abc123",
                "make verify-agent-format verify-agent-lint verify-agent-types",
            ],
        )

    def test_handoff_lane_covers_the_backend_checks_ci_can_fail_on(self):
        (command,) = self.commands("check-changed", "src/main/java/A.java")
        for task in (
            "spotlessCheck",
            "test",
            "architectureTest",
            "jacocoTestCoverageVerification",
        ):
            self.assertIn(task, command.split())
        self.assertNotIn("integrationTest", command)
        (migration,) = self.commands(
            "check-changed", "src/main/resources/db/migration/V99__x.sql"
        )
        self.assertIn("integrationTest", migration)

    def test_stale_frontend_dependencies_name_the_fix(self):
        for code in (0, 1):
            result = subprocess.CompletedProcess([], code)
            with patch.object(diagnostics.subprocess, "run", return_value=result):
                if code:
                    with self.assertRaisesRegex(SystemExit, "--frozen-lockfile"):
                        diagnostics.require_frontend()
                else:
                    diagnostics.require_frontend()


if __name__ == "__main__":
    unittest.main()
