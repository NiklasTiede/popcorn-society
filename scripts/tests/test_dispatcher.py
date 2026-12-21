import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dispatcher as d  # noqa: E402
import coordinator  # noqa: E402


def issue(n, path):
    return dict(
        id=str(n),
        number=n,
        labels=[dict(name="agent-ready")],
        assignees=[],
        title="private-issue-sentinel",
        body=f"### Acceptance criteria\r\n\r\nTest passes\r\n### Automatic dispatch paths\r\n{path}\r\n### Notes\r\nprivate-issue-sentinel",
    )


def child(slot, n):
    return dict(
        id=f"w{n}",
        linkedIssue=n,
        branch=f"refs/heads/feature/slot-{slot}-issue-{n}",
        workspaceStatus="todo",
        isMainWorktree=False,
        hostId="local",
        path="/tmp/example",
    )


class DispatchTests(unittest.TestCase):
    def test_product_does_not_consume_slot_or_hide_code_changes(self):
        tree = dict(
            child(1, 22), branch="refs/heads/feature/product-planning", linkedIssue=None
        )
        with patch.object(
            d,
            "changed",
            side_effect=[
                [],
                ["docs/product/vision.md", ".agents/skills/popcorn-product/SKILL.md"],
            ],
        ):
            selected, _ = d.select(self.current, [tree], [self.issue], [])
            self.assertEqual(selected[0], 1)
        with patch.object(d, "changed", side_effect=[[], ["scripts/workspace.py"]]):
            self.assertIsNone(d.select(self.current, [tree], [self.issue], [])[0])

    def test_product_branch_cannot_hide_slot_paths(self):
        tree = dict(
            child(1, 22),
            branch="refs/heads/feature/product-planning",
            path="/tmp/slot-1-issue-22",
        )
        d.claim(tree).write_text(json.dumps(dict(id=tree["id"], paths=["src/main"])))
        self.assertIsNone(d.select(self.current, [tree], [self.issue], [])[0])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        state = Path(tmp.name)
        for mock in [
            patch.object(d.queue, "checkout_dirty", return_value=False),
            patch.object(d, "STATE", state),
            patch.object(d, "PENDING", state / "pending"),
            patch.object(d, "changed", return_value=[]),
        ]:
            mock.start()
            self.addCleanup(mock.stop)
        self.current = dict(id="c")
        self.issue = issue(1, "src/main\nsrc/test")
        self.before = (self.current, [], [self.issue], [])
        self.after = (self.current, [child(1, 1)], [self.issue], [])

    def test_invalid_scope(self):
        for path in (
            "",
            "_No response_",
            "/root",
            "../outside",
            "src/*",
            "src/../test",
            ".git/config",
        ):
            self.assertFalse(d.scope(issue(1, path)))
        self.assertFalse(
            d.scope(dict(self.issue, body="### Automatic dispatch paths\nsrc"))
        )

    def test_conflict_skips_to_independent_ticket(self):
        tree = child(1, 1)
        self.assertIsNone(d.select(self.current, [tree], [issue(2, "docs")], [])[0])
        d.claim(tree).write_text(json.dumps(dict(id="w1", paths=["src/main"])))
        d.changed.return_value = ["docs/a"]
        choice, _ = d.select(
            self.current,
            [tree],
            [issue(2, "SRC/main/a"), issue(3, "docs"), issue(4, "src/main2")],
            [],
        )
        self.assertEqual((choice[0], choice[1]["number"]), (2, 4))

    def test_full_then_verified_merge(self):
        trees = [child(i, i) for i in (1, 2, 3)]
        for t in trees:
            d.claim(t).write_text(json.dumps(dict(id=t["id"], paths=["src"])))
        trees[1].update(workspaceStatus="in-review", linkedPR=15)
        with patch.object(d.queue, "merged_and_clean", return_value=False) as check:
            args = (self.current, trees, [issue(4, "docs")], [])
            self.assertIsNone(d.select(*args)[0])
            check.return_value = True
            self.assertEqual(d.select(*args)[0][0], 2)

    @patch.object(d, "orca")
    @patch.object(d.queue, "prepare", return_value="id:w1")
    @patch.object(d, "inventory")
    def test_single_launch(self, inventory, prepare, orca):
        inventory.side_effect = [self.before, self.before, self.after, self.after]
        orca.side_effect = [
            dict(agents=[]),
            dict(outcome=dict(kind="structured", sessionId="session")),
        ]
        d.dispatch(False)
        prepare.assert_not_called()
        self.assertIn("Started", d.dispatch(True))
        self.assertIn("No eligible", d.dispatch(True))
        self.assertTrue(prepare.call_args.kwargs["automatic"])
        self.assertEqual(orca.call_count, 2)
        self.assertNotIn("private-issue-sentinel", orca.call_args.args[-1])
        self.assertFalse(d.PENDING.exists())

    @patch.object(d, "orca")
    @patch.object(d.queue, "prepare", return_value="id:w1")
    @patch.object(d, "inventory")
    def test_changed_issue_pauses(self, inventory, prepare, orca):
        inventory.side_effect = [self.before, (self.current, [child(1, 1)], [], [])]
        with self.assertRaises(SystemExit):
            d.dispatch(True)
        self.assertIn("Paused", d.dispatch(True))
        orca.assert_not_called()

    @patch.object(d, "orca", side_effect=[dict(agents=[]), dict(outcome={})])
    @patch.object(d.queue, "prepare", return_value="id:w1")
    @patch.object(d, "inventory")
    def test_uncertain_launch_never_retried(self, inventory, prepare, orca):
        inventory.side_effect = [self.before, self.after]
        with self.assertRaises(SystemExit):
            d.dispatch(True)
        self.assertIn("Paused", d.dispatch(True))
        prepare.assert_called_once()

    def test_deleted_workspace_does_not_trigger_a_second_launch(self):
        d.claim(child(1, 1)).write_text("{}")
        self.assertIsNone(d.select(*self.before)[0])

    def test_review_and_ci_attention(self):
        row = dict(slot=1, status="in-progress")
        self.assertFalse(coordinator.attention(dict(slots=[row])))
        for update in [
            dict(status="in-review"),
            dict(ci="failed"),
            dict(review="CHANGES_REQUESTED"),
        ]:
            self.assertTrue(coordinator.attention(dict(slots=[dict(row, **update)])))


class CheckoutTests(unittest.TestCase):
    def test_dirty_index_and_worktree_with_local_git(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict(
            os.environ,
            {"PATH": os.environ["PATH"], "HOME": str(root), "GIT_CONFIG_NOSYSTEM": "1"},
            clear=True,
        ):

            def git(*args):
                return subprocess.check_output(["git", *args], cwd=root)

            git("init", "-q", "--template=")
            file = root / "count"
            file.write_text("1")
            git("add", "count")
            git(
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=test@example.invalid",
                "commit",
                "-qm",
                "baseline",
            )
            self.assertFalse(git("remote"))
            self.assertFalse(d.queue.checkout_dirty(root))

            file.write_text("2")
            self.assertTrue(d.queue.checkout_dirty(root), "unstaged")
            git("add", "count")
            self.assertTrue(d.queue.checkout_dirty(root), "staged")

            # The working file now matches HEAD, but the index still holds 2.
            file.write_text("1")
            self.assertFalse(git("diff", "HEAD"))
            self.assertTrue(d.queue.checkout_dirty(root), "opposing changes")
            self.assertEqual(git("show", ":count"), b"2")
            self.assertEqual(file.read_text(), "1")
            git("add", "count")
            self.assertFalse(d.queue.checkout_dirty(root))
            (root / "notes").touch()
            self.assertTrue(d.queue.checkout_dirty(root), "untracked")
