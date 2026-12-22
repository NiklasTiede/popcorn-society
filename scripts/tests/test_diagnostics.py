from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import diagnostics  # noqa: E402 - scripts are not an installed package


class FrontendInstall(unittest.TestCase):
    def check(self, returncode):
        result = subprocess.CompletedProcess([], returncode)
        with patch.object(diagnostics.subprocess, "run", return_value=result):
            diagnostics.require_frontend()

    def test_stale_dependencies_name_the_fix(self):
        self.check(0)
        with self.assertRaisesRegex(SystemExit, "--frozen-lockfile"):
            self.check(1)


if __name__ == "__main__":
    unittest.main()
