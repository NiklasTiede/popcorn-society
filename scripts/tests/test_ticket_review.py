import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ticket_review as review  # noqa: E402
from verify_ticket import write  # noqa: E402


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.version = dict(head="a", base="b")

    def run_review(self, snapshot=None):
        return review.review(
            self.root,
            self.version,
            1,
            "test",
            snapshot or (lambda: self.version),
            write,
        )

    @patch.object(review, "independent")
    def test_pass_cached_only_for_same_revision(self, run):
        run.return_value = dict(verdict="pass", summary="ok", findings=[])
        self.assertEqual(self.run_review(), self.run_review())
        run.assert_called_once()
        self.version["base"] = "c"
        self.run_review()
        self.assertEqual(run.call_count, 2)

    @patch.object(review, "independent")
    def test_two_fixes_then_human(self, run):
        run.side_effect = lambda *_: dict(
            verdict="fix", summary="bug", findings=["missing test"]
        )
        for head, message in zip("acde", ("Verify", "Verify", "Stop", "exhausted")):
            self.version["head"] = head
            with self.assertRaisesRegex(SystemExit, message):
                self.run_review()
        self.assertEqual(run.call_count, 3)

    @patch.object(review, "independent")
    def test_changed_revision_cannot_pass(self, run):
        run.return_value = dict(verdict="pass", summary="ok", findings=[])
        for _ in range(3):
            with self.assertRaisesRegex(SystemExit, "during review"):
                self.run_review(iter([self.version, {}]).__next__)
        with self.assertRaisesRegex(SystemExit, "exhausted"):
            self.run_review()
        self.assertEqual(run.call_count, 3)
        self.assertFalse(list(self.root.rglob("*.json")))

    def test_invalid_results(self):
        for value in (
            {},
            dict(verdict="pass", summary="ok", findings=["defect"]),
            dict(verdict="fix", summary="bug", findings=[]),
        ):
            with self.assertRaises(SystemExit):
                review.validate(value)
