"""Verify a clean, committed change and record evidence bound to its revision."""

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

import isolated
import workspace as ws

REPORT = ws.STATE / "verification.json"
ACCEPTANCE = ws.STATE / "acceptance.json"


def write(path, data):
    path.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(data, tmp, indent=2)
    os.replace(tmp.name, path)


def snapshot():
    if subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all"]
    ):
        raise SystemExit("Commit the intended changes and inspect untracked files first")
    return dict(head=ws.revision("HEAD"), base=ws.revision(ws.default_base()))


def plan(files, journey, base):
    if not files:
        raise SystemExit("No changes relative to " + base)
    ui = any(f.startswith("frontend/") and not f.endswith(".md") for f in files)
    api = any(
        f.startswith("frontend/src/client/")
        or (f.startswith("src/main/") and ("/web/" in f or "/api/" in f))
        for f in files
    )
    if ui and not journey:
        raise SystemExit("Set JOURNEY to the affected frontend/e2e spec")
    if journey and (
        not re.fullmatch("[a-z0-9-]+", journey)
        or not Path("frontend/e2e", journey + ".spec.ts").is_file()
    ):
        raise SystemExit("Unknown browser journey")
    checks = [
        ("diff", ["git", "diff", "--check", base + "...HEAD"]),
        ("changed", ["make", "check-changed"]),
    ]
    if any(f.startswith("src/") or f.endswith(".gradle") for f in files):
        checks.append(("backend", ["./gradlew", "--max-workers=2", "check"]))
    if ui:
        checks.extend(
            [
                ("lint", ["yarn", "--cwd", "frontend", "lint"]),
                ("build", ["yarn", "--cwd", "frontend", "build"]),
            ]
        )
    if api:
        checks.append(("api", ["make", "check-api"]))
    if journey:
        checks.append(("chrome", []))
    return checks


def browser_evidence(root):
    projects = set()
    files = []
    for diagnostic in root.rglob("diagnostics.json"):
        result = json.loads(diagnostic.read_text())
        if any(result[key] for key in ("errors", "requests", "consoleErrors")):
            raise SystemExit("Unresolved Chrome diagnostics")
        shots = list(diagnostic.parent.glob("*.png"))
        if shots and result.get("status") == "passed":
            projects.add(result["project"])
            files.extend([str(diagnostic), *map(str, shots)])
    if not {"desktop-chromium", "mobile-chromium"} <= projects:
        raise SystemExit("Missing desktop or mobile Chrome evidence")
    return files


def walkthrough(head, journey):
    if not ACCEPTANCE.is_file():
        raise SystemExit("Record the Chrome walkthrough with make record-acceptance")
    note = json.loads(ACCEPTANCE.read_text())
    if (
        note.get("head") != head
        or note.get("journey") != journey
        or not note.get("observation", "").strip()
    ):
        raise SystemExit("Chrome walkthrough missing or stale")
    return note


def verify():
    report = {
        "result": "running",
        "checks": {},
        "started": datetime.now(timezone.utc).isoformat(),
    }
    write(REPORT, report)
    stage = "scope"
    try:
        version = snapshot()
        base = version["base"]
        journey = os.environ.get("JOURNEY", "")
        files = sorted(ws.changed(base))
        report.update(**version, files=files, journey=journey)
        checks = plan(files, journey, base)
        os.environ["BASE"] = base
        for stage, cmd in checks:
            report["checks"][stage] = "running"
            write(REPORT, report)
            if stage == "api":
                isolated.ensure_backend(ws.allocate())
            if stage == "chrome":
                output = Path(
                    tempfile.mkdtemp(dir=ws.STATE, prefix="chrome-")
                ).resolve()
                os.environ["ADE_STRICT_BROWSER"] = "1"
                real = "backend" in report["checks"] or "api" in report["checks"]
                if real:
                    isolated.ensure_backend(ws.allocate())
                ws.chrome(journey, ws.allocate(), output, real)
                report["artifacts"] = browser_evidence(output)
            else:
                ws.run(*cmd)
            report["checks"][stage] = "passed"
        if journey:
            stage = "exploratory"
            report["exploratory"] = walkthrough(version["head"], journey)
        stage = "revision"
        if snapshot() != version:
            raise SystemExit("Commit or base changed during verification")
        report["result"] = "passed"
    except BaseException:
        report.update(result="failed", failed_stage=stage)
        report["checks"][stage] = "failed"
        raise
    finally:
        report["finished"] = datetime.now(timezone.utc).isoformat()
        write(REPORT, report)
        print(REPORT, report["result"], flush=True)


def record():
    version = snapshot()
    journey = os.environ.get("JOURNEY", "")
    if not journey:
        raise SystemExit("Set JOURNEY to the affected frontend/e2e spec")
    note = input(
        "Chrome walkthrough, observed outcome and edge case (no secrets): "
    ).strip()
    if not note:
        raise SystemExit("No observation")
    write(ACCEPTANCE, dict(head=version["head"], journey=journey, observation=note))


if __name__ == "__main__":
    if sys.argv[1:] == ["record"]:
        record()
    else:
        verify()
