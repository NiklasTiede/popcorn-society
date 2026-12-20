import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import ticket_queue as queue  # noqa: E402


def ticket(number, *labels):
    return dict(
        id=f"local-{number}",
        number=number,
        title="Test",
        assignees=[],
        labels=[{"name": x} for x in labels],
    )


def tree(slot, number, status="todo"):
    return dict(
        branch=f"refs/heads/feature/slot-{slot}-issue-{number}", workspaceStatus=status
    )


class TicketQueueTests(unittest.TestCase):
    def test_compact_sidebar_name_keeps_the_slot_first(self):
        issue = dict(ticket(156), title="Cover home feed cursor payloads")
        self.assertEqual(queue.sidebar_name(1, issue), "01 🔵 #156 home feed cursor")
        issue["title"] = "  Fix   Movie\nGenres "
        self.assertEqual(queue.sidebar_name(3, issue), "03 🔵 #156 Movie Genres")

    def test_only_unassigned_ready_tickets_in_number_order(self):
        issues = [ticket(8, "agent-ready"), ticket(2), ticket(3, "agent-ready")]
        issues.extend(ticket(4, "agent-ready", label) for label in queue.BLOCKED)
        issues.append(dict(ticket(5, "agent-ready"), assignees=[{"login": "a"}]))
        _, ready = queue.plan([], issues, [])
        self.assertEqual([i["number"] for i in ready], [3, 8])

    def test_maintainer_priority_precedes_issue_number(self):
        issues = [
            ticket(1, "agent-ready", "priority-p2"),
            ticket(3, "agent-ready"),
            ticket(7, "agent-ready", "priority-p0"),
            ticket(4, "priority-p0"),
        ]
        _, ready = queue.plan([], issues, [])
        self.assertEqual([i["number"] for i in ready], [7, 3, 1])

    def test_skip_existing_pr_and_linked_work(self):
        prs = [{"closingIssuesReferences": [{"id": "local-8", "number": 8}]}]
        trees = [dict(branch="refs/heads/other", linkedIssue=7), tree(1, 6)]
        self.assertEqual(
            queue.plan(trees, [ticket(n, "agent-ready") for n in (6, 7, 8)], prs)[1], []
        )

    def test_slot_is_stable_through_review_and_reusable_after_completion(self):
        trees = [tree(1, 7), tree(2, 8, "in-review"), tree(3, 9)]
        self.assertEqual(set(queue.plan(trees, [], [])[0]), {1, 2, 3})
        trees[1]["workspaceStatus"] = "completed"
        self.assertIn(2, queue.plan(trees, [], [])[0])
        with patch.object(queue, "merged_and_clean", return_value=True):
            self.assertEqual(set(queue.plan(trees, [], [])[0]), {1, 3})

    def test_reused_slot_keeps_active_owner_even_if_old_pr_is_unavailable(self):
        old = tree(1, 7, "completed")
        active = tree(1, 9)
        with patch.object(queue, "merged_and_clean", return_value=False) as verify:
            for trees in ([old, active], [active, old]):
                slots, ready = queue.plan(trees, [ticket(7, "agent-ready")], [])
                self.assertEqual(slots, {1: active})
                self.assertFalse(ready)
            verify.assert_not_called()

    def test_release_requires_matching_pr_head_and_clean_checkout(self):
        with tempfile.TemporaryDirectory() as path:
            Path(path, ".git").touch()
            child = dict(tree(1, 7), linkedPR=9, path=path, hostId="local")
            pr = b'{"state":"MERGED","baseRefName":"master","headRefName":"feature/slot-1-issue-7","headRefOid":"abc","isCrossRepository":false}'
            for head, status, expected in [
                ("abc", b"", True),
                ("other", b"", False),
                ("abc", b"?? notes", False),
            ]:
                with patch.object(
                    subprocess, "check_output", side_effect=[pr, head, status]
                ):
                    self.assertEqual(queue.merged_and_clean(child), expected)

    def test_incomplete_inventory_cannot_allocate_slots(self):
        inventory = dict(
            worktrees=[],
            totalCount=0,
            truncated=False,
            hostScope={"omittedHostIds": []},
        )
        for change in (
            dict(truncated=True),
            dict(totalCount=1),
            dict(hostScope={"omittedHostIds": ["remote"]}),
        ):
            with patch.object(
                queue,
                "orca",
                side_effect=[{"worktree": {"repoId": "repo"}}, inventory | change],
            ):
                with self.assertRaisesRegex(SystemExit, "Incomplete Orca inventory"):
                    queue.snapshot()

    def test_detached_ticket_retains_slot(self):
        child = dict(tree(2, 8), branch=None, path="/tmp/slot-2-issue-8")
        slots, ready = queue.plan([child], [ticket(8, "agent-ready")], [])
        self.assertEqual(slots, {2: child})
        self.assertFalse(ready)

    def test_unavailable_pr_only_blocks_its_slot(self):
        child = dict(tree(2, 8, "completed"), path="/tmp/slot-2-issue-8")
        with (
            patch.object(
                queue,
                "verify_checkout",
                side_effect=subprocess.CalledProcessError(1, "gh"),
            ),
            patch.object(sys, "stderr"),
        ):
            slots, ready = queue.plan([child], [ticket(9, "agent-ready")], [])
        self.assertEqual(slots, {2: child})
        self.assertEqual(ready[0]["number"], 9)

    def test_conflicting_slots_stop_planning(self):
        with self.assertRaises(SystemExit):
            queue.plan([tree(2, 3), tree(2, 4)], [], [])

    def test_other_repository_does_not_reserve_local_number(self):
        prs = [{"closingIssuesReferences": [{"id": "foreign-8", "number": 8}]}]
        issue = ticket(8, "agent-ready")
        self.assertEqual(queue.plan([], [issue], prs)[1], [issue])

    def test_branch_collision_stops_before_creation(self):
        current = dict(displayName="00 · Popcorn Coordinator", isMainWorktree=False)
        with (
            patch.object(queue, "run"),
            patch.object(subprocess, "check_output", return_value=b"existing"),
            patch.object(queue, "orca") as orca,
        ):
            with self.assertRaisesRegex(SystemExit, "exists"):
                queue.prepare(2, ticket(8), current)
            orca.assert_not_called()

    @patch.object(subprocess, "check_output", return_value=b"")
    def test_failed_setup_keeps_reservation(self, _branches):
        current = dict(displayName="00 · Popcorn Coordinator", isMainWorktree=False)
        with tempfile.TemporaryDirectory() as path:
            Path(path, ".git").touch()
            child = dict(
                tree(2, 8), linkedIssue=8, hostId="local", id="child", path=path
            )
            with (
                patch.object(queue, "registry", return_value=None),
                patch.object(queue, "snapshot", return_value=(current, [child])),
                patch.object(queue, "orca") as orca,
                patch.object(queue, "run") as run,
            ):
                run.side_effect = [None, subprocess.CalledProcessError(1, "make")]
                with self.assertRaises(subprocess.CalledProcessError):
                    queue.prepare(2, ticket(8), current)
                self.assertEqual(
                    [c.args[1] for c in orca.call_args_list], ["create", "set"]
                )
                self.assertIn("todo", orca.call_args.args)
