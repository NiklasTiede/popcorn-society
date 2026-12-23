import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import isolated  # noqa: E402


class IsolatedServices(unittest.TestCase):
    def test_isolation_rejects_shared_volumes_or_public_bindings(self):
        env = isolated.config({"frontend": 13100})
        project = env["WS_PROJECT"]
        services = {name: dict(ports=[]) for name in isolated.SERVICES}
        for i, key in enumerate(isolated.SERVICES[:3]):
            services[key]["ports"] = [
                dict(host_ip="127.0.0.1", published=str(13105 + i))
            ]
        model = dict(
            name=project,
            services=services,
            volumes={
                v: dict(name=project + "-" + v) for v in ("db", "media", "search")
            },
            networks={"net": dict(name=project + "-network")},
        )
        isolated.validate(model, env)
        model["volumes"]["db"]["name"] = "legacy"
        with self.assertRaises(SystemExit):
            isolated.validate(model, env)
        model["volumes"]["db"]["name"] = project + "-db"
        services[isolated.SERVICES[0]]["ports"][0]["host_ip"] = "0.0.0.0"
        with self.assertRaises(SystemExit):
            isolated.validate(model, env)

    def test_isolated_start_waits_for_rustfs_bucket_initialization(self):
        with (
            patch.object(isolated, "allocate", return_value=dict(frontend=13100)),
            patch.object(isolated, "compose", return_value=["docker", "compose"]),
            patch.object(isolated, "run") as run,
        ):
            isolated.main("up")
            self.assertIn("--wait", run.call_args.args)
            self.assertIn("popcorn-society-rustfs-init", run.call_args.args)

    def test_only_the_e2e_backend_uses_test_embeddings(self):
        ports = dict(frontend=13100, browser=13104, backend=13101, management=13102)
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ),
            patch.object(isolated, "STATE", Path(tmp)),
            patch.object(isolated, "allocate", return_value=ports),
            patch.object(isolated, "compose"),
            patch.object(isolated, "ensure_running"),
            patch.object(isolated, "run") as run,
        ):
            for action, task in (("backend", "bootRun"), ("e2e-backend", "bootTestRun")):
                run.reset_mock()
                isolated.main(action)
                run.assert_called_once()
                self.assertIn(task, run.call_args.args)
                args = run.call_args.args[-1]
                self.assertIn("--spring.profiles.active=dev", args)
                self.assertIn("--opensearch.uris=http://127.0.0.1:13106", args)
                self.assertIn("jdbc:postgresql://127.0.0.1:13105/movie_db", args)
                self.assertEqual("embedding.model=e2e-test" in args, action == "e2e-backend")

    def test_isolated_e2e_requires_the_workspace_backend_and_strict_browsers(self):
        ports = dict(frontend=13100, backend=13101, browser=13104)
        with (
            patch.dict(os.environ, {"ADE_PREVIEW": "1", "PLAYWRIGHT_PROJECT": "all"}),
            patch.object(isolated, "allocate", return_value=ports),
            patch.object(isolated, "compose"),
            patch.object(isolated, "ensure_backend") as ready,
            patch.object(isolated, "run") as run,
        ):
            ready.side_effect = SystemExit("No isolated backend")
            with self.assertRaisesRegex(SystemExit, "No isolated backend"):
                isolated.main("e2e")
            run.assert_not_called()
            ready.side_effect = None
            isolated.main("e2e")
            ready.assert_called_with(ports)
            self.assertEqual(os.environ["ADE_PREVIEW"], "0")
            self.assertEqual(os.environ["ADE_STRICT_BROWSER"], "1")
            self.assertEqual(os.environ["ADE_BACKEND_PORT"], "13101")
            self.assertEqual(os.environ["ADE_BROWSER_PORT"], "13104")
            self.assertEqual(os.environ["ADE_STORAGE_PORT"], "13107")
            self.assertEqual(run.call_args_list[0].args, ("yarn", "typecheck:e2e"))
            args = run.call_args.args
            self.assertEqual(args[:3], ("yarn", "playwright", "test"))
            self.assertIn("--retries=0", args)
            self.assertFalse(any(arg.startswith("--project") for arg in args))

    def test_isolated_e2e_limits_manual_selection_to_known_projects(self):
        with (
            patch.dict(os.environ, {"PLAYWRIGHT_PROJECT": "--pass-with-no-tests"}),
            patch.object(isolated, "allocate", return_value=dict(frontend=13100)),
            patch.object(isolated, "compose"),
            patch.object(isolated, "ensure_backend"),
            patch.object(isolated, "run") as run,
        ):
            with self.assertRaisesRegex(SystemExit, "PLAYWRIGHT_PROJECT"):
                isolated.main("e2e")
            run.assert_not_called()
            for device in ("desktop-chromium", "mobile-chromium"):
                os.environ["PLAYWRIGHT_PROJECT"] = device
                isolated.main("e2e")
                self.assertIn("--project=" + device, run.call_args.args)

    def test_isolated_backend_required(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(isolated, "STATE", Path(tmp)),
            patch.object(isolated, "ensure_running"),
        ):
            with self.assertRaises(SystemExit):
                isolated.ensure_backend({})
            with isolated.backend_lock():
                self.assertIsNone(isolated.backend_lock())
