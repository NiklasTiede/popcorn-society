"""Compare frontend diagnostics to a reviewed, shrink-only inventory."""

from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys

from diagnostics import scan, STATE

BASELINE = Path("frontend/quality-baseline.txt")


def analyze(name, *args):
    result = subprocess.check_output(
        [f"node_modules/.bin/{name}", *args], cwd="frontend"
    )
    (STATE / f"{name}.json").write_bytes(result)
    return json.loads(result)


def findings():
    report = scan()
    for item in report["diagnostics"]:
        yield f"react {item['rule']} {item['filePath']} {item['fingerprint']}"

    knip = analyze("knip", "--reporter", "json", "--no-exit-code")
    for issue in knip["issues"]:
        for category in (
            "files",
            "exports",
            "types",
            "enumMembers",
            "dependencies",
            "devDependencies",
        ):
            for item in issue[category]:
                symbol = ".".join(filter(None, (item.get("namespace"), item["name"])))
                suffix = "" if category == "files" else f" {symbol}"
                yield f"knip {category} {issue['file']}{suffix}"

    graph = analyze(
        "depcruise",
        "--config",
        ".dependency-cruiser.cjs",
        "--output-type",
        "json",
        "src",
    )
    if not graph["summary"]["totalCruised"]:
        raise SystemExit("Empty dependency graph")
    for edge in graph["summary"]["violations"]:
        path = [edge["from"], edge["to"]]
        if edge["type"] == "cycle":
            # The same directed cycle can be reported from a different starting file.
            cycle = [step["name"] for step in edge["cycle"]]
            first = cycle.index(min(cycle))
            path = cycle[first:] + cycle[:first]
        yield f"imports {edge['rule']['name']} {' -> '.join(path)}"


def reject(title, items):
    if items:
        print(f"{title} ({sum(items.values())})", file=sys.stderr)
        for line in sorted(items)[:15]:
            print(f"  {line}", file=sys.stderr)
        raise SystemExit(1)


def main():
    prune = sys.argv[1:] == ["--prune"]
    if sys.argv[1:] and not prune:
        raise SystemExit("Usage: frontend_quality.py [--prune]")
    allowed = Counter(BASELINE.read_text().splitlines())
    base = os.environ.get("QUALITY_BASE") or "HEAD"
    if subprocess.check_output(["git", "ls-tree", base, "--", str(BASELINE)]):
        previous = subprocess.check_output(
            ["git", "show", f"{base}:{BASELINE}"], text=True
        )
        reject("Baseline grew", allowed - Counter(previous.splitlines()))

    current = Counter(findings())
    print(
        "Current findings:",
        dict(Counter(line.split()[0] for line in current.elements())),
    )
    reject("New findings (see .dev reports)", current - allowed)
    if prune:
        BASELINE.write_text("".join(line + "\n" for line in sorted(current.elements())))
    else:
        reject("Resolved findings: run make quality-prune", allowed - current)


if __name__ == "__main__":
    main()
