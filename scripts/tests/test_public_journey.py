import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
PROBE = ROOT / "scripts/public-journey"
FRONTEND = ROOT / "frontend"
STEPS = ["https", "search", "detail", "poster"]


# The infrastructure CI job runs unittest discovery on a checkout without Node dependencies.
@unittest.skipUnless(
    (FRONTEND / "node_modules/.bin/vite").is_file(), "needs workspace-setup"
)
class PublicJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if (
            not shutil.which("node")
            or not (FRONTEND / "node_modules/@playwright/test").is_dir()
        ):
            raise unittest.SkipTest("needs Node and Playwright")
        if not (FRONTEND / "src/client/movies/generator-output/index.ts").is_file():
            raise unittest.SkipTest("needs generated movie client")
        # Headless Chromium can use a different executable from chromium.executablePath().
        probe = subprocess.run(
            [
                "node",
                "-e",
                """
              require('@playwright/test').chromium.launch().then(b => b.close())
                .catch(error => {
                  if (error.message.includes("Executable doesn't exist")) process.exit(77);
                  throw error;
                });
            """,
            ],
            cwd=FRONTEND,
            timeout=45,
        )
        if probe.returncode == 77:
            raise unittest.SkipTest("needs Playwright Chromium")
        probe.check_returncode()
        build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(build.cleanup)
        cls.directory = build.name
        subprocess.run(
            ["node_modules/.bin/vite", "build", "--outDir", cls.directory],
            cwd=FRONTEND,
            env={
                **os.environ,
                "VITE_POPCORN_SOCIETY_BACKEND_ADDRESS": "",
                "VITE_POPCORN_SOCIETY_OBJECT_STORAGE_ADDRESS": "https://object-storage.imdb-clone.the-coding-lab.com",
            },
            check=True,
            capture_output=True,
            timeout=90,
        )

    def check_run(self, fixture, failure=None):
        run = subprocess.run(
            [PROBE, "--fixture", self.directory, fixture],
            text=True,
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, int(bool(failure)), run.stdout + run.stderr)
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        expected = STEPS[: STEPS.index(failure) + 1] if failure else STEPS
        self.assertEqual([row["step"] for row in rows], expected, run.stderr)
        for row in rows:
            self.assertEqual(row["ok"], row["step"] != failure, rows)
            self.assertGreaterEqual(row["ms"], 0)
            self.assertLessEqual(row["requests"], 100)

        return rows

    def test_pending_poster(self):
        for fixture in ("slow-broken", "slow-valid", "slow-jpeg"):
            with self.subTest(fixture=fixture):
                rows = self.check_run(
                    fixture, "poster" if fixture == "slow-broken" else None
                )
                self.assertGreaterEqual(rows[-1]["ms"], 250)

    def test_catalog_identity(self):
        # Both catalogs include a same-title decoy ahead of the IMDb match.
        self.check_run("seed")
        self.check_run("healthy")  # Public catalog ID 234 from #164
        self.check_run("missing", "search")
        self.check_run("wrong-id", "detail")
        self.check_run("wrong-imdb", "detail")

    def test_outages_and_recovery(self):
        self.check_run("healthy")
        for fault, step in [
            ("html", "https"),
            ("api", "search"),
            ("poster", "poster"),
            ("detail", "detail"),
        ]:
            with self.subTest(fault=fault):
                self.check_run(fault, step)
                self.check_run("healthy")


class DraftSafety(unittest.TestCase):
    def test_schedule_is_inert(self):
        draft = (ROOT / ".github/workflows/public-journey.yaml").read_text()
        self.assertNotRegex(draft, r"(?m)^\s*schedule:")
        self.assertIn(
            "if: github.event_name == 'schedule' && vars.PUBLIC_JOURNEY_ENABLED == 'true'",
            draft,
        )

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_live_requires_explicit_opt_in(self):
        for args in [[], ["--fixture"], ["--live", "unexpected"]]:
            run = subprocess.run([PROBE, *args], capture_output=True, timeout=10)
            self.assertEqual(run.returncode, 2)
            self.assertFalse(run.stdout)
