"""Reject erosion that still compiles and passes tests. Compares the diff to its base.

The rules need no baseline file: they apply to what a change adds, so existing code can stay
until someone touches it.
"""

from dataclasses import dataclass, field
import os
from pathlib import Path
import re
import subprocess
import sys

import workspace as ws

MIGRATIONS = "src/main/resources/db/migration/"
SOURCES = (".java", ".ts", ".tsx", ".mjs", ".py")
PRODUCTION = ("src/main/java/", "frontend/src/", "agent/src/", "scripts/")
MAX_LINES = 500
MAX_GROWTH = 20

DISABLED_TEST = re.compile(
    r"@Disabled\b"
    r"|\b(?:it|test|describe)(?:\.\w+)*\.(?:skip|only|todo|fixme)\b"
    r"|\b(?:xit|xdescribe|fit|fdescribe)\("
    r"|\bpytest\.(?:mark\.)?(?:skip|xfail)\b"
    r"|@unittest\.skip\b"
)
ISSUE = re.compile(r"#\d+")
SUPPRESSION = re.compile(
    r"@SuppressWarnings\b|(?:eslint|oxlint|react-doctor)-disable|#\s*(?:noqa|type:\s*ignore|pyright:)"
)
INLINE_REASON = re.compile(
    r"(?:-disable\S*.*\s--\s|#\s*(?:noqa|type:|pyright:).*\s-\s|@SuppressWarnings\(.*\)\s*//)\s*\w"
)
COMMENT = re.compile(r"\s*(?://|#|/?\*)\s*\w")

# Editing these files changes what the gates accept. Reviewers should see that first.
POLICY = (
    "agent/pyproject.toml",
    "agent/tests/test_architecture.py",
    "build.gradle",
    "docs/agents/backend-architecture.md",
    "frontend/.dependency-cruiser.cjs",
    "frontend/.oxlintrc.json",
    "frontend/eslint.config.mjs",
    "frontend/quality-baseline.txt",
    "frontend/src/frontendArchitecture.test.ts",
    "scripts/architecture_guard.py",
    "scripts/frontend_quality.py",
    "scripts/workspace.py",
    "src/test/java/app/popcornsociety/ModulithArchitectureTest.java",
    "src/test/java/app/popcornsociety/architecture/",
)


@dataclass
class Change:
    path: str
    before: list[str] | None
    after: list[str] | None
    added: list[int] = field(default_factory=list)
    """One-based line numbers in the new version."""


def git(*args):
    return subprocess.check_output(["git", *args], text=True, errors="replace")


def lines_at(revision, path):
    return git("show", f"{revision}:{path}").splitlines()


def added_lines(base, *paths):
    numbers = []
    diff = git("diff", "--find-renames", "--unified=0", base, "--", *paths)
    for start, count in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", diff, re.M):
        numbers.extend(range(int(start), int(start) + int(count or 1)))
    return numbers


def changes(base):
    fields = iter(
        git("diff", "--find-renames", "--name-status", "-z", base).split("\0")
    )
    result = []
    for status in filter(None, fields):
        old = next(fields)
        path = next(fields) if status[0] in "RC" else old
        if not path.endswith((*SOURCES, ".sql")):
            result.append(Change(path, None, None))
            continue
        before = None if status == "A" else lines_at(base, old)
        if status[0] == "R":
            result.append(Change(old, before, None))
        after = None
        if status != "D":
            after = Path(path).read_text(errors="replace").splitlines()
        result.append(Change(path, before, after, added_lines(base, *{old, path})))
    for path in filter(
        None, git("ls-files", "--others", "--exclude-standard", "-z").split("\0")
    ):
        after = None
        if path.endswith((*SOURCES, ".sql")):
            after = Path(path).read_text(errors="replace").splitlines()
        result.append(Change(path, None, after, list(range(1, len(after or []) + 1))))
    return result


def version(path):
    match = re.fullmatch(r"V(\d+)__\w+\.sql", Path(path).name)
    return int(match[1]) if match else None


def migration_problems(changed, base_files, current_files):
    """base_files may include migrations merged since this branch started."""
    problems = []
    for change in changed:
        if change.path in base_files and change.before is not None:
            problems.append(
                f"{change.path}: applied migrations are immutable, because deployed databases"
                " verify their checksum. Add a new version instead"
            )
    names = {}
    for path in sorted({*base_files, *current_files}):
        names.setdefault(version(path), []).append(Path(path).name)
    problems += [
        f"Migration version {number} is used by {' and '.join(files)}. Renumber the new file"
        for number, files in names.items()
        if number is not None and len(files) > 1
    ]
    latest = max((version(path) or 0 for path in base_files), default=0)
    for path in sorted(set(current_files) - set(base_files)):
        number = version(path)
        if number is None:
            problems.append(f"{path}: use V<number>__<snake_case>.sql")
        elif number < latest and len(names[number]) == 1:
            problems.append(
                f"{path}: Flyway skips versions below V{latest}. Use the next free number"
            )
    return problems


def is_test(path):
    return (
        path.startswith(
            ("src/test/", "frontend/e2e/", "agent/tests/", "scripts/tests/")
        )
        or re.search(r"\.(?:test|spec)\.tsx?$", path) is not None
    )


def source_problems(change):
    if change.after is None or not change.path.endswith(SOURCES):
        return
    for number in change.added:
        line = change.after[number - 1]
        where = f"{change.path}:{number}"
        if (
            is_test(change.path)
            and DISABLED_TEST.search(line)
            and not ISSUE.search(line)
        ):
            yield f"{where}: fix the test, or name the issue that tracks it (#123) on this line"
        if SUPPRESSION.search(line):
            previous = change.after[number - 2] if number > 1 else ""
            if not INLINE_REASON.search(line) and not COMMENT.match(previous):
                yield f"{where}: explain this suppression on the same line or in a comment above"
    if change.path.startswith(PRODUCTION) and not is_test(change.path):
        before, after = len(change.before or []), len(change.after)
        if after > MAX_LINES and after - before > MAX_GROWTH:
            yield (
                f"{change.path}: grew from {before} to {after} lines. Above {MAX_LINES} lines,"
                f" put more than {MAX_GROWTH} new lines into a focused module"
            )


def inspect(changed, base_files, current_files):
    # The guard and its tests spell out the patterns that it rejects.
    sources = (
        c
        for c in changed
        if Path(c.path).stem.removeprefix("test_") != Path(__file__).stem
    )
    return [
        *migration_problems(changed, base_files, current_files),
        *(problem for change in sources for problem in source_problems(change)),
    ]


def migrations_at(revision):
    names = git("ls-tree", "-r", "--name-only", "-z", revision, "--", MIGRATIONS)
    return set(filter(None, names.split("\0")))


def main():
    explicit = os.environ.get("QUALITY_BASE")
    target = explicit or ws.default_base()
    base = explicit or git("merge-base", target, "HEAD").strip()
    changed = changes(base)
    policy = sorted(c.path for c in changed if c.path.startswith(POLICY))
    if policy:
        message = "This change edits architecture policy: " + ", ".join(policy)
        print(f"::warning::{message}" if os.environ.get("GITHUB_ACTIONS") else message)
    current = {path.as_posix() for path in Path(MIGRATIONS).glob("*.sql")}
    problems = inspect(changed, migrations_at(base) | migrations_at(target), current)
    for problem in problems:
        print(problem, file=sys.stderr)
    if problems:
        raise SystemExit(1)
    print(f"Architecture guard: {len(changed)} changed files, no erosion found")


if __name__ == "__main__":
    main()
