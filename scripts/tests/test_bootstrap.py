import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import bootstrap as b  # noqa: E402
import ticket_queue as q  # noqa: E402


class RecoveryTests(unittest.TestCase):
    def test_restore_creates_three_roles_once(self):
        tree = dict(
            id="product",
            branch="refs/heads/" + b.BRANCH,
            displayName=b.PRODUCT,
            hostId="local",
            isMainWorktree=False,
            path="/fake",
        )
        agents = []

        def api(*args):
            if args[:2] == ("agent", "list"):
                return dict(agents=agents)
            self.assertEqual(args[:2], ("agent", "launch"))
            agents.append(dict(worktreeId="product", kind="chat", title=args[-1]))
            return dict(outcome=dict(kind="structured", sessionId=str(len(agents))))

        with (
            patch.object(b, "listing", return_value=[tree]),
            patch.object(b, "orca", side_effect=api),
            patch.object(b, "run"),
            patch.object(Path, "is_file", return_value=True),
            patch.object(
                subprocess, "check_output", side_effect=[str(b.COMMON), b""] * 2
            ),
        ):
            for _ in range(2):
                b.layout("repo", b.PRODUCT, b.BRANCH, "origin/master", True)
        self.assertEqual(len(agents), 3)

    def test_layout_accepts_coordinator_on_another_branch(self):
        tree = dict(
            displayName=b.COORD,
            branch="refs/heads/feature/other",
            hostId="local",
            isMainWorktree=False,
        )
        self.assertIs(b.find([tree], b.COORD, "feature/popcorn-coordinator"), tree)
        with self.assertRaises(SystemExit):
            b.find([tree, tree], b.COORD, "feature/popcorn-coordinator")
        with self.assertRaises(SystemExit):
            b.find([dict(tree, displayName=b.PRODUCT)], b.PRODUCT, b.BRANCH)

    @patch.object(subprocess, "run")
    def test_missing_registry_blocks_automatic_mode(self, run):
        run.return_value = subprocess.CompletedProcess([], 1, "")
        self.assertIsNone(q.registry())
        with self.assertRaises(SystemExit):
            q.registry(required=True)

    @patch.object(
        subprocess,
        "check_output",
        return_value=b'{"private":false,"permissions":{"push":true}}',
    )
    def test_public_registry_is_rejected(self, _):
        with self.assertRaises(SystemExit):
            q.registry_head("test/registry")

    @patch.object(q, "registry_head", return_value="a" * 40)
    @patch.object(subprocess, "run")
    def test_remote_collision_never_overwrites(self, run, _):
        run.side_effect = [
            subprocess.CompletedProcess([], 0),
            subprocess.CompletedProcess([], 1),
        ]
        q.reserve("test/registry", 9)
        with self.assertRaises(SystemExit):
            q.reserve("test/registry", 9)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertIn("POST", call.args[0])
            self.assertIn("ref=refs/tags/popcorn-dispatch/issue-9", call.args[0])
