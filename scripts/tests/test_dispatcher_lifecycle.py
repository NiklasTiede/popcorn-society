"""Exercise successive dispatcher polls and ticket verification without external processes."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import dispatcher as d
import verify_ticket as verifier
import workspace as ws


class Lifecycle(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.current = dict(
            id="coordinator",
            displayName=d.COORDINATOR["name"],
            branch="refs/heads/" + d.COORDINATOR["branch"],
            isMainWorktree=False,
            path=str(self.root),
        )
        self.trees = {0: self.current}
        self.issues = [
            dict(
                number=n,
                id=f"issue-{n}",
                title="Fixture",
                assignees=[],
                labels=[dict(name="agent-ready")],
                body=f"### Acceptance criteria\nPositive count\n### Automatic dispatch paths\ncounts/{n}",
            )
            for n in range(901, 905)
        ]
        self.tags = set()
        self.sessions = []
        self.head = "a" * 40
        self.base = "b" * 40
        self.pr = {}
        self.enterContext(patch.dict(os.environ, {"JOURNEY": ""}))
        for module, name, value in [
            (d, "STATE", self.root / "claims"),
            (d, "PENDING", self.root / "claims/pending"),
            (d, "COMMON", self.root),
            (d.queue, "snapshot", lambda: (self.current, list(self.trees.values()))),
            (d.queue, "github", self.github),
            (d.queue, "registry", self.registry),
            (d.queue, "registry_head", lambda repo: self.base),
            (d.queue, "orca", self.orca),
            (d, "orca", self.orca),
            (d, "changed", self.changed),
            (subprocess, "check_output", self.output),
            (subprocess, "run", self.command),
        ]:
            self.enterContext(patch.object(module, name, value))
        self.enterContext(patch.object(subprocess, "Popen", side_effect=AssertionError))
        self.setup = self.enterContext(
            patch.object(d.queue, "run", side_effect=self.prepare_command)
        )
        self.enterContext(patch.object(d.signal, "alarm"))

    def github(self, kind, fields):
        return {"issue": self.issues, "pr": []}[kind]

    def registry(self, required):
        self.assertTrue(required)
        return "test/claims"

    def prepare_command(self, *args, **kwargs):
        if list(args) == ["git", "fetch", "origin", "master"]:
            return
        if list(args) == ["make", "workspace-setup"]:
            self.assertEqual(kwargs["cwd"].parent, self.root)
            return
        self.fail(args)

    def command(self, args, **kwargs):
        if args[:5] == ["gh", "api", "--method", "POST", "repos/test/claims/git/refs"]:
            tag = args[6]
            self.assertIn(
                tag,
                {f"ref=refs/tags/popcorn-dispatch/issue-{i}" for i in range(901, 905)},
            )
            self.assertEqual(args[5:], ["-f", tag, "-f", "sha=" + self.base])
            conflict = tag in self.tags
            self.tags.add(tag)
            return subprocess.CompletedProcess(args, int(conflict))
        self.fail(args)

    def output(self, args, cwd=None, **kwargs):
        if args[:3] == ["git", "branch", "--list"]:
            return b""
        if args == ["git", "status", "--porcelain", "-uall"]:
            self.assertEqual(cwd.parent, self.root)
            return b"?? notes" if (cwd / "notes").exists() else b""
        if args[:4] == ["gh", "pr", "view", "77"]:
            if self.pr is None:
                raise OSError("fixture unavailable")
            return json.dumps(self.pr).encode()
        if args == ["git", "rev-parse", "HEAD"]:
            self.assertEqual(cwd, Path(self.trees[902]["path"]))
            return self.head
        self.fail(args)

    def orca(self, *args):
        def option(key):
            return args[args.index("--" + key) + 1]

        if args[:2] == ("worktree", "create"):
            n = int(option("issue"))
            self.assertNotIn(n, self.trees)
            path = self.root / option("name")
            self.assertEqual(path.parent, self.root)
            path.mkdir()
            (path / ".git").touch()
            self.trees[n] = dict(
                id=str(n),
                linkedIssue=n,
                path=str(path),
                branch="refs/heads/" + option("branch"),
                hostId="local",
                workspaceStatus="todo",
                isMainWorktree=False,
            )
        elif args[:2] == ("worktree", "set"):
            self.assertEqual(option("worktree"), "id:" + str(max(self.trees)))
        elif args == ("agent", "list"):
            return dict(agents=[dict(worktreeId=s) for s in self.sessions])
        elif args[:2] == ("agent", "launch"):
            worker = option("worktree").removeprefix("id:")
            self.assertNotIn(worker, self.sessions)
            self.sessions.append(worker)
            self.trees[int(worker)]["workspaceStatus"] = "in-progress"
            return dict(outcome=dict(kind="structured", sessionId=worker))
        else:
            self.fail(args)

    def poll(self, action="run"):
        with patch.object(sys, "argv", ["dispatcher", action]):
            d.main()
        return (d.STATE / "status").read_text().strip()

    def fill(self):
        for slot, n in enumerate(range(901, 904), 1):
            self.assertEqual(self.poll(), f"Started Slot {slot:02} issue #{n}")
            self.assertEqual(len(self.sessions), slot)
        self.assertEqual(self.poll(), "Full")
        self.assertEqual(len(self.tags), 3)

    def test_setup_writes_block_handoff(self):
        def dirty(*args, **kwargs):
            self.prepare_command(*args, **kwargs)
            if args == ("make", "workspace-setup"):
                (kwargs["cwd"] / "notes").write_text("preserve")

        self.setup.side_effect = dirty
        with self.assertRaisesRegex(SystemExit, "Reservation changed"):
            self.poll()
        self.assertIn("Paused", self.poll())
        self.assertEqual(self.sessions, [])
        self.assertEqual(
            (Path(self.trees[901]["path"]) / "notes").read_text(), "preserve"
        )

    def test_interrupted_setup_and_registry_conflict(self):
        def interrupted(*args, **kwargs):
            self.prepare_command(*args, **kwargs)
            if args == ("make", "workspace-setup"):
                raise InterruptedError()

        self.setup.side_effect = interrupted
        with self.assertRaises(InterruptedError):
            self.poll()
        self.assertIn("Paused", self.poll())
        self.poll("resume")
        self.assertEqual(self.poll(), "Manual slot active")
        self.assertEqual(self.setup.call_count, 2)
        # Even if inventory loses the checkout, the durable registry refuses a retry.
        self.trees.pop(901)
        with self.assertRaisesRegex(SystemExit, "Cannot reserve"):
            self.poll()
        self.assertIn("Paused", self.poll())
        self.assertEqual(len(self.tags), 1)
        self.assertEqual(self.sessions, [])

    def test_lost_launch_receipt(self):
        def lost(*args):
            result = self.orca(*args)
            return dict(outcome={}) if args[:2] == ("agent", "launch") else result

        with (
            patch.object(d, "orca", lost),
            self.assertRaisesRegex(SystemExit, "manually"),
        ):
            self.poll()
        self.assertIn("Paused", self.poll())
        self.assertTrue(d.claim(self.trees[901]).exists())
        self.poll("resume")
        self.assertIn("Slot 02 issue #902", self.poll())
        self.assertEqual(self.sessions, ["901", "902"])

    def changed(self, base, cwd=None):
        return ["notes"] if cwd and (cwd / "notes").exists() else []

    def worker(self, n):
        tree = self.trees[n]
        state = Path(tree["path"]) / ".dev"
        self.count = state.parent / "counts" / str(n)
        self.count.parent.mkdir()
        self.count.write_text("0")
        self.report = state / "ticket.json"
        self.reviews = state / "reviews" / str(n)
        original = self.output

        def git(args, **kwargs):
            if args == ["git", "symbolic-ref", "HEAD"]:
                return tree["branch"]
            if args == ["git", "status", "--porcelain", "--untracked-files=all"]:
                return b""
            return original(args, **kwargs)

        self.enterContext(patch.object(subprocess, "check_output", git))
        self.enterContext(patch.object(ws, "orca", return_value=dict(worktree=tree)))
        self.enterContext(
            patch.object(
                ws,
                "revision",
                side_effect=lambda ref: {"HEAD": self.head, "origin/master": self.base}[
                    ref
                ],
            )
        )
        self.enterContext(patch.object(ws, "STATE", state))
        self.enterContext(patch.object(verifier, "REPORT", self.report))
        self.enterContext(patch.object(ws, "changed", return_value=[f"counts/{n}"]))

        def check(*args):
            self.assertIn(
                args,
                [
                    ("git", "diff", "--check", "origin/master...HEAD"),
                    ("make", "check-changed"),
                ],
            )

        self.checks = self.enterContext(patch.object(ws, "run", side_effect=check))
        self.review = self.enterContext(
            patch.object(
                verifier.ticket_review, "independent", side_effect=self.inspect
            )
        )

    def inspect(self, version, criteria, directory):
        self.assertEqual(criteria, "Positive count")
        self.assertEqual(version, dict(head=self.head, base=self.base))
        self.assertEqual(directory, self.reviews)
        bad = int(self.count.read_text()) <= 0
        return dict(
            verdict="fix" if bad else "pass",
            summary="Checked count",
            findings=["Line 1 must be positive"] if bad else [],
        )

    def failed_review(self, error):
        with self.assertRaisesRegex(SystemExit, error):
            verifier.verify()
        report = json.loads(self.report.read_text())
        self.assertEqual(
            (report["result"], report["failed_stage"]), ("failed", "ai-review")
        )

    def test_correction_merge_and_refill(self):
        self.fill()
        self.worker(902)
        self.failed_review("Verify, fix")
        self.assertLessEqual(int(self.count.read_text()), 0)
        self.failed_review("Verify, fix")
        self.review.assert_called_once()
        self.count.write_text("1")
        self.head = "c" * 40
        verifier.verify()
        report = json.loads(self.report.read_text())
        self.assertEqual(
            (report["result"], report["head"], report["base"]),
            ("passed", self.head, self.base),
        )
        self.assertEqual(self.review.call_count, 2)
        self.assertEqual(self.checks.call_count, 6)

        tree = self.trees[902]
        tree.update(workspaceStatus="in-review", linkedPR=77)
        self.pr = None
        self.assertEqual(self.poll(), "Full")
        self.pr = dict(
            state="OPEN",
            headRefName=tree["branch"].removeprefix("refs/heads/"),
            baseRefName="master",
            headRefOid=self.head,
            isCrossRepository=False,
        )
        self.assertEqual(self.poll(), "Full")
        self.pr.update(state="MERGED", headRefOid="a" * 40)
        self.assertEqual(self.poll(), "Full")
        self.pr.update(headRefOid=self.head)
        notes = Path(tree["path"]) / "notes"
        notes.write_text("preserve")
        self.assertEqual(self.poll(), "Full")
        self.assertEqual(notes.read_text(), "preserve")
        notes.unlink()
        self.assertEqual(self.poll(), "Started Slot 02 issue #904")
        self.assertEqual(self.poll(), "Full")
        slots, ready = d.queue.plan(list(self.trees.values()), self.issues, [])
        self.assertEqual(
            {s: t["linkedIssue"] for s, t in slots.items()}, {1: 901, 2: 904, 3: 903}
        )
        self.assertFalse(ready)
        self.assertEqual(self.sessions, ["901", "902", "903", "904"])
        self.assertEqual(len(self.tags), 4)

    def test_two_corrections_then_human(self):
        self.fill()
        self.worker(901)
        for i in range(3):
            self.head = str(i + 1) * 40
            self.count.write_text(str(i - 2))
            self.failed_review("Verify, fix" if i < 2 else "human decision")
        saved = self.reviews / f"{self.base}-{self.head}.json"
        self.assertEqual(json.loads(saved.read_text())["verdict"], "human")
        self.head = "4" * 40
        self.failed_review("budget exhausted")
        self.assertEqual(self.review.call_count, 3)
        self.assertEqual(self.poll(), "Full")

    def test_stale_pass_and_outage_consume_attempts(self):
        self.fill()
        self.worker(903)
        self.count.write_text("1")

        def move(*args):
            result = self.inspect(*args)
            self.head = "d" * 40
            return result

        self.review.side_effect = move
        self.failed_review("Revision changed during review")
        self.review.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            verifier.verify()
        self.assertEqual(json.loads(self.report.read_text())["result"], "failed")
        self.assertFalse(list(self.reviews.glob("*.json")))
        self.review.side_effect = self.inspect
        verifier.verify()
        verifier.verify()
        self.assertEqual(self.review.call_count, 3)
        self.assertEqual(len(list(self.reviews.glob("*.attempt"))), 3)
        self.base = "e" * 40
        self.failed_review("budget exhausted")
