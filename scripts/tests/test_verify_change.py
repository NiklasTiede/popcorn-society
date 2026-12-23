import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import verify_change as change  # noqa: E402 - scripts are not an installed package


class ChangeChecks(unittest.TestCase):
    def test_checks_follow_the_changed_paths(self):
        with self.assertRaises(SystemExit):
            change.plan([], "", "b")
        self.assertEqual(
            set(dict(change.plan(["docs/a.md"], "", "b"))), {"diff", "changed"}
        )
        self.assertIn("backend", dict(change.plan(["src/web/a"], "", "b")))
        full = change.plan(
            ["src/main/java/x/web/Movies.java", "frontend/search.ts"],
            "movie-search",
            "b",
        )
        self.assertEqual(
            set(dict(full)),
            {"diff", "changed", "backend", "api", "lint", "build", "chrome"},
        )

    def test_no_silent_browser_fallback(self):
        for value in ("", "../x", "missing-spec", "movie-search --list"):
            with self.assertRaises(SystemExit):
                change.plan(["frontend/a"], value, "b")

    def test_both_projects_must_supply_clean_screenshots(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("desktop-chromium", "mobile-chromium"):
            with self.assertRaises(SystemExit):
                change.browser_evidence(root)
            path = root / name
            path.mkdir()
            result = dict(
                project=name, status="passed", errors=[], requests=[], consoleErrors=[]
            )
            (path / "diagnostics.json").write_text(json.dumps(result))
            (path / "screen.png").touch()
        self.assertEqual(len(change.browser_evidence(root)), 4)
        result["requests"] = ["500 /movies"]
        (path / "diagnostics.json").write_text(json.dumps(result))
        with self.assertRaises(SystemExit):
            change.browser_evidence(root)

    def test_walkthrough_is_bound_to_head_and_journey(self):
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "a.json"
        with patch.object(change, "ACCEPTANCE", file):
            with self.assertRaisesRegex(SystemExit, "record-acceptance"):
                change.walkthrough("a", "movie-search")
            note = dict(head="a", journey="movie-search", observation="Reload works")
            change.write(file, note)
            self.assertEqual(change.walkthrough("a", "movie-search"), note)
            for head, journey in (("b", "movie-search"), ("a", "home")):
                with self.assertRaisesRegex(SystemExit, "stale"):
                    change.walkthrough(head, journey)

    def test_report_records_failure_and_revision_drift(self):
        file = Path(self.enterContext(tempfile.TemporaryDirectory())) / "report.json"
        version = dict(head="a", base="b")
        with (
            patch.dict(os.environ, {"JOURNEY": ""}),
            patch.object(change, "REPORT", file),
            patch.object(change, "snapshot", return_value=version) as snapshot,
            patch.object(change.ws, "changed", return_value=["docs/x"]),
            patch.object(change.ws, "run") as run,
        ):
            change.verify()
            report = json.loads(file.read_text())
            self.assertEqual(
                {k: report[k] for k in ("result", "head", "base", "files")},
                dict(version, result="passed", files=["docs/x"]),
            )
            snapshot.side_effect = [version, dict(version, head="x")]
            with self.assertRaises(SystemExit):
                change.verify()
            self.assertEqual(json.loads(file.read_text())["failed_stage"], "revision")
            snapshot.side_effect = None
            run.side_effect = subprocess.CalledProcessError(1, "check")
            with self.assertRaises(subprocess.CalledProcessError):
                change.verify()
            self.assertEqual(json.loads(file.read_text())["result"], "failed")
