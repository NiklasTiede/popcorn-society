import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
import architecture_guard as guard  # noqa: E402 - scripts are not an installed package
import workspace  # noqa: E402 - scripts are not an installed package

DB = guard.MIGRATIONS


def added(path, *lines):
    return guard.Change(path, None, list(lines), list(range(1, len(lines) + 1)))


class SourceRules(unittest.TestCase):
    def problems(self, change):
        return list(guard.source_problems(change))

    def test_disabled_and_focused_tests_need_an_issue(self):
        for path, line in (
            ("src/test/java/x/ATest.java", "  @Disabled"),
            ("frontend/src/a.test.ts", 'it.skip("x", () => {});'),
            ("frontend/src/a.test.tsx", 'describe.only("x", () => {});'),
            ("frontend/e2e/a.spec.ts", 'test.describe.fixme("x", () => {});'),
            ("agent/tests/test_a.py", "@pytest.mark.skip"),
            ("agent/tests/test_a.py", "@pytest.mark.xfail(strict=True)"),
        ):
            with self.subTest(line):
                self.assertEqual(len(self.problems(added(path, line))), 1)
                self.assertFalse(
                    self.problems(added(path, line + " // tracked in #12"))
                )

    def test_ordinary_code_is_not_a_disabled_test(self):
        for path, line in (
            ("frontend/src/a.test.ts", 'it("skips the intro", () => {});'),
            ("agent/tests/test_a.py", "@pytest.mark.skipif(not DOCKER, reason='x')"),
            ("src/main/java/x/A.java", "stream.skip(1);"),
        ):
            with self.subTest(line):
                self.assertFalse(self.problems(added(path, line)))

    def test_suppressions_need_a_reason(self):
        for path, line, reason in (
            (
                "src/main/java/A.java",
                '@SuppressWarnings("x")',
                " // Hibernate reads it",
            ),
            (
                "frontend/src/a.ts",
                "// eslint-disable-next-line no-x",
                " -- Rebound below",
            ),
            ("agent/src/a.py", "import x  # noqa: TC001", " - Pydantic needs it"),
            ("agent/src/a.py", "import x  # pyright: ignore[y]", " - no stubs"),
        ):
            with self.subTest(line):
                self.assertEqual(len(self.problems(added(path, line))), 1)
                self.assertFalse(self.problems(added(path, line + reason)))
                self.assertFalse(self.problems(added(path, "# Why this is safe", line)))

    def test_only_added_lines_are_judged(self):
        legacy = guard.Change("agent/src/a.py", ["x  # noqa"], ["x  # noqa", "y"], [2])
        self.assertFalse(self.problems(legacy))

    def test_large_files_may_shrink_or_take_a_small_fix(self):
        def change(before, after, path="frontend/src/a.ts"):
            return guard.Change(path, ["x"] * before if before else None, ["x"] * after)

        self.assertFalse(self.problems(change(0, 500)))
        self.assertFalse(self.problems(change(680, 700)))
        self.assertFalse(self.problems(change(900, 700)))
        self.assertTrue(self.problems(change(0, 501)))
        self.assertTrue(self.problems(change(680, 701)))
        self.assertFalse(self.problems(change(0, 900, "frontend/src/a.test.ts")))


class MigrationRules(unittest.TestCase):
    base = {DB + "V1__a.sql", DB + "V2__b.sql"}

    def problems(self, *new, changed=()):
        return guard.migration_problems(changed, self.base, self.base | set(new))

    def test_next_version_is_accepted(self):
        self.assertFalse(self.problems(DB + "V3__c.sql"))

    def test_edited_and_deleted_migrations_are_rejected(self):
        for after in (["edited"], None):
            change = guard.Change(DB + "V1__a.sql", ["a"], after)
            self.assertIn("immutable", self.problems(changed=[change])[0])

    def test_collisions_gaps_and_bad_names_are_rejected(self):
        self.assertIn("used by", self.problems(DB + "V2__c.sql")[0])
        self.assertIn("V<number>", self.problems(DB + "later.sql")[0])
        self.base = {DB + "V1__a.sql", DB + "V3__b.sql"}
        self.assertIn("skips", self.problems(DB + "V2__c.sql")[0])


class CommandLine(unittest.TestCase):
    def test_real_diff_with_renames_and_untracked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def git(*args):
                identity = ("-c", "user.name=t", "-c", "user.email=t@example.test")
                subprocess.run(
                    ["git", *identity, *args], cwd=root, check=True, capture_output=True
                )

            def write(path, text):
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                (root / path).write_text(text)

            def run():
                env = {k: v for k, v in os.environ.items() if k != "GITHUB_ACTIONS"}
                return subprocess.run(
                    [sys.executable, SCRIPTS / "architecture_guard.py"],
                    cwd=root,
                    env={**env, "QUALITY_BASE": "HEAD"},
                    capture_output=True,
                    text=True,
                )

            git("init", "-q")
            write(DB + "V1__a.sql", "create table a (id int);\n")
            write(
                "frontend/src/large.ts",
                "".join(f"const a{n} = {n};\n" for n in range(600)),
            )
            git("add", ".")
            git("commit", "-qm", "base")
            self.assertEqual(run().returncode, 0)

            git("mv", "frontend/src/large.ts", "frontend/src/moved.ts")
            write(DB + "V2__b.sql", "create table b (id int);\n")
            result = run()
            self.assertEqual(result.returncode, 0, result.stderr)

            git("mv", DB + "V1__a.sql", DB + "V3__a.sql")
            write("agent/src/a.py", "import a  # noqa\n")
            result = run()
            self.assertEqual(result.returncode, 1)
            self.assertIn("V1__a.sql: applied migrations are immutable", result.stderr)
            self.assertIn("agent/src/a.py:1: explain", result.stderr)


class CheckSelection(unittest.TestCase):
    def commands(self, command, *paths):
        return [" ".join(args) for args, _ in workspace.checks(command, paths)]

    def test_fast_checks_include_the_architecture_rules_of_each_deployable(self):
        self.assertIn(
            "yarn vitest run " + " ".join(workspace.ARCHITECTURE_TESTS),
            self.commands("check-fast", "frontend/src/a.ts"),
        )
        self.assertIn(
            "make verify-agent-format verify-agent-lint verify-agent-types"
            " verify-agent-architecture",
            self.commands("check-fast", "agent/src/a.py"),
        )
        self.assertIn(
            "./gradlew --max-workers=2 --continue spotlessCheck test architectureTest",
            self.commands("check-fast", "src/main/java/A.java"),
        )
        for test in workspace.ARCHITECTURE_TESTS:
            self.assertTrue((SCRIPTS.parent / "frontend" / test).is_file())

    def test_contract_files_select_the_suite_on_the_other_side(self):
        self.assertTrue(
            any(
                "gradlew" in c
                for c in self.commands("check-changed", "agent/contracts/x.json")
            )
        )
        for path in (
            "frontend/src/client/popcorn-society-backend.yaml",
            "src/main/java/app/popcornsociety/catalog/api/Movie.java",
        ):
            self.assertTrue(
                any(
                    "OpenApiContract" in c for c in self.commands("check-changed", path)
                ),
                path,
            )

    def test_migrations_run_all_integration_tests(self):
        path = DB + "V9__a.sql"
        self.assertIn(
            "./gradlew --max-workers=2 --continue spotlessCheck test architectureTest"
            " jacocoTestCoverageVerification integrationTest",
            self.commands("check-changed", path),
        )

    def test_fast_frontend_checks_run_only_affected_tests(self):
        selected = workspace.checks("check-fast", ["frontend/src/a.ts"], "abc123")
        self.assertIn((("yarn", "test", "--changed", "abc123"), "frontend"), selected)

    def test_automation_changes_run_the_automation_tests(self):
        self.assertIn(
            "make test-orchestrator", self.commands("check-changed", "scripts/a.py")
        )
        self.assertNotIn(
            "make test-orchestrator", self.commands("check-changed", "agent/a.py")
        )

    def test_guard_always_runs_first(self):
        self.assertEqual(
            self.commands("check-fast", "docs/a.md"),
            ["python3 scripts/architecture_guard.py"],
        )


if __name__ == "__main__":
    unittest.main()
