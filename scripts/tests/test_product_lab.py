import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import product_lab as lab  # noqa: E402
import product_preview as preview  # noqa: E402
import workspace_config as config  # noqa: E402


class ProductTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "trial"

    def test_limits(self):
        for invalid in ["../secret", "../../", "foo/bar", "-"]:
            with self.assertRaises(ValueError):
                lab.slug(invalid)
        for names in [
            [],
            ["user", "user"],
            ["bogus"],
            ["baseline"],
            ["user", "innovation", "critic", "market"],
        ]:
            with self.assertRaises(ValueError):
                lab.perspectives(names)

    def test_config_rejects_unsafe_settings(self):
        for old, new in [
            ("slots = 3", "slots = 4"),
            ("5103", "5102"),
            ("innovation", "bad-role"),
            ("agent-ready", "agent-blocked"),
        ]:
            self.folder.write_text(config.CONFIG.read_text().replace(old, new))
            with self.assertRaises(ValueError):
                config.load(self.folder)

    def test_independent_parallel_results(self):
        barrier = threading.Barrier(3, timeout=4)

        def worker(k):
            barrier.wait()
            return dict(proposal=k)

        names = ["user", "critic", "innovation"]
        with patch.dict(lab.PRODUCT, researchers=3):
            lab.batch(self.folder, names, worker)
        mapping = json.loads((self.folder / "reveal.json").read_text())
        self.assertEqual(set(mapping.values()), set(names))
        for letter, name in mapping.items():
            self.assertEqual(
                json.loads((self.folder / (letter + ".json")).read_text()),
                dict(proposal=name),
            )
        with self.assertRaises(FileExistsError):
            lab.batch(self.folder, names, worker)

    def test_failed_worker_holds_comparison(self):
        with self.assertRaises(SystemExit):
            lab.batch(self.folder, ["ok", "bad"], lambda k: {"ok": 1}[k])
        self.assertFalse((self.folder / "reveal.json").exists())

    def test_blind_summary(self):
        self.folder.mkdir()
        with patch.object(lab, "generate", return_value={"proposal": "panel idea"}):
            lab.compare(
                self.folder,
                "brief",
                {"baseline": {"proposal": "solo idea"}},
                {"critic": {}},
            )
        self.assertEqual(
            set(json.loads((self.folder / "reveal.json").read_text()).values()),
            {"panel", "solo"},
        )

    def test_handoff_requires_approval_and_evidence(self):
        self.folder.mkdir()
        note = self.folder / "validation.json"
        info = dict(
            status="pending",
            owner="tester",
            date="2026-01-01",
            decision="mock",
            success="metric",
            risks="bias",
        )
        (self.folder / "handoff.md").write_text("Local demo")
        with patch.object(
            preview,
            "Path",
            side_effect=lambda p: (
                self.folder / "out" if p == ".dev/product" else Path(p)
            ),
        ):
            for status in ["pending", "approved"]:
                info["status"] = status
                note.write_text(json.dumps(info))
                with self.assertRaises(SystemExit):
                    preview.handoff(self.folder)
            info["evidence"] = "synthetic fixture"
            note.write_text(json.dumps(info))
            preview.handoff(self.folder)
            self.assertIn(
                "Local demo", (self.folder / "out/trial/refinement.md").read_text()
            )

    def test_pending_refinement_never_contacts_orca(self):
        self.folder.mkdir()
        (self.folder / "validation.json").write_text('{"status":"pending"}')
        with patch("workspace.orca") as api, self.assertRaises(SystemExit):
            preview.refine(self.folder)
        api.assert_not_called()

    def test_refinement_only_to_one_idle_product_chat(self):
        tree = dict(
            id="here",
            displayName=config.PRODUCT["name"],
            branch="refs/heads/" + config.PRODUCT["branch"],
            path=str(Path.cwd()),
        )
        target = dict(
            worktreeId="here",
            kind="chat",
            state="idle",
            orcaSessionId="recipient",
            title=config.PRODUCT["roles"][-1] + " · Popcorn Society",
        )
        other = dict(target, worktreeId="elsewhere", orcaSessionId="wrong")
        with patch.object(
            preview, "handoff", return_value=self.folder / "refinement.md"
        ):
            for targets in [[other], [target, target], [dict(target, state="running")]]:
                with (
                    patch(
                        "workspace.orca",
                        side_effect=[dict(worktree=tree), dict(agents=targets)],
                    ) as api,
                    self.assertRaises(SystemExit),
                ):
                    preview.refine(self.folder)
                self.assertEqual(api.call_count, 2)
            with patch(
                "workspace.orca",
                side_effect=[
                    dict(worktree=tree),
                    dict(agents=[target, other]),
                    dict(requestId="ok"),
                ],
            ) as api:
                preview.refine(self.folder)
                self.assertEqual(api.call_args.args[:3], ("agent", "send", "recipient"))
                self.assertIn("refinement.md", api.call_args.args[3])
