import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import coordinator as monitor  # noqa: E402
import ticket_queue as queue  # noqa: E402


class MonitorTests(unittest.TestCase):
    def test_lower_capacity_preserves_running_slot_and_caps_new_starts(self):
        with patch.dict(queue.ENGINEERING, slots=1):
            self.assertEqual(queue.visible_slots({3: {}}), [3])
            self.assertEqual(queue.visible_slots({2: {}, 3: {}}), [2, 3])
            self.assertEqual(queue.visible_slots({}), [1])
        with patch.dict(queue.ENGINEERING, slots=2):
            self.assertEqual(queue.visible_slots({3: {}}), [1, 3])

    def test_checks(self):
        for states, expected in [
            ([], "unknown"),
            ([{"state": "SUCCESS"}, {"conclusion": "SKIPPED"}], "passed"),
            ([{"state": "SUCCESS"}, {"conclusion": ""}], "pending"),
            ([{"state": "PENDING"}, {"conclusion": "FAILURE"}], "failed"),
        ]:
            self.assertEqual(monitor.checks(dict(statusCheckRollup=states)), expected)

    def test_only_slot_chat_states_and_eligible_numbers(self):
        tree = dict(
            id="a",
            branch="refs/heads/feature/slot-1-issue-7",
            workspaceStatus="in-progress",
            linkedIssue=7,
            linkedPR=15,
        )
        agents = [
            dict(worktreeId=worker, kind=kind, state=state, message="private")
            for worker, kind, state in [
                ("a", "chat", "waiting"),
                ("b", "chat", "busy"),
                ("a", "terminal", "open"),
            ]
        ]
        issues = [
            dict(
                number=n,
                id=str(n),
                title="private",
                assignees=[],
                labels=[dict(name="agent-ready"), dict(name=f"priority-p{p}")],
            )
            for n, p in [(7, 1), (1, 2), (2, 0)]
        ]
        data = monitor.summarize([tree], agents, issues, [])
        self.assertEqual(data["slots"][0]["agents"], ["waiting"])
        self.assertEqual(data["slots"][0]["ci"], "verify closed PR")
        self.assertEqual(data["slots"][1]["status"], "available")
        self.assertEqual([i["issue"] for i in data["ready"]], [2, 1])
        self.assertNotIn("private", json.dumps(data))
        pr = dict(
            number=15,
            closingIssuesReferences=[],
            reviewDecision="APPROVED",
            isDraft=False,
            statusCheckRollup=[dict(state="SUCCESS")],
        )
        slot = monitor.summarize([tree], agents, [], [pr])["slots"][0]
        self.assertEqual((slot["ci"], slot["review"]), ("passed", "APPROVED"))

    @patch("builtins.print")
    @patch.object(monitor.subprocess, "run")
    def test_stale_and_timeout_invalidate_ready_status(self, run, output):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(monitor, "STATUS", Path(tmp) / "status"),
        ):
            monitor.STATUS.write_text(
                '{"checked":"2020-01-01T00:00:00+00:00","slots":[],"ready":[]}'
            )
            self.assertEqual(monitor.show(), 1)
            with patch.object(
                subprocess,
                "check_output",
                side_effect=subprocess.TimeoutExpired("private", 50),
            ):
                self.assertEqual(monitor.tick(), 1)
            data = json.loads(monitor.STATUS.read_text())
            self.assertEqual(data["error"], "TimeoutExpired")
            self.assertNotIn("ready", data)
            self.assertNotIn("private", str(data))
            with self.assertRaises(SystemExit):
                monitor.show()

    @patch("builtins.print")
    @patch.object(queue, "orca", return_value={"outcome": {"kind": "structured"}})
    def test_explore_targets_selected_chat(self, launch, output):
        queue.explore("id:abc", 11)
        args = launch.call_args.args
        self.assertEqual(
            args[:-1],
            (
                "agent",
                "launch",
                "--agent",
                "codex",
                "--surface",
                "chat",
                "--worktree",
                "id:abc",
                "--prompt",
            ),
        )
        self.assertIn("#11", args[-1])
        self.assertIn("warte auf meine Freigabe", args[-1])
