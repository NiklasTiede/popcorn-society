"""Verify a clean, committed ticket against its original dispatcher reservation."""

import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from datetime import datetime, timezone

import dispatcher
import isolated
import ticket_review
import workspace as ws
from ticket_queue import BRANCH

REPORT = ws.STATE / "ticket.json"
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
        raise SystemExit(
            "Commit the intended ticket changes and inspect untracked files first"
        )
    return dict(head=ws.revision("HEAD"), base=ws.revision("origin/master"))


def reservation():
    branch = subprocess.check_output(["git", "symbolic-ref", "HEAD"], text=True).strip()
    match = BRANCH.fullmatch(branch)
    if not match:
        raise SystemExit("Expected a numbered ticket branch")
    number = int(match[2])
    path = dispatcher.STATE / f"{number}.json"
    if path.exists():
        claim = json.loads(path.read_text())
        current = ws.orca("worktree", "current")["worktree"]
        if current["id"] != claim["id"] or current.get("linkedIssue") != number:
            raise SystemExit("Workspace does not own this ticket")
        return number, claim["paths"], claim.get("journey", "")
    # Manual tickets have no dispatcher reservation.
    issue = json.loads(
        subprocess.check_output(["gh", "issue", "view", str(number), "--json", "body"])
    )
    return number, dispatcher.scope(issue), dispatcher.journey(issue)


def plan(files, paths, journey):
    if not files or not paths:
        raise SystemExit("No changes or missing ticket scope")
    outside = [
        f for f in files if not any(f == p or f.startswith(p + "/") for p in paths)
    ]
    if outside:
        raise SystemExit("Outside ticket scope: " + ", ".join(outside))
    ui = any(f.startswith("frontend/") and not f.endswith(".md") for f in files)
    api = any(
        f.startswith("frontend/src/client/")
        or (f.startswith("src/main/") and ("/web/" in f or "/api/" in f))
        for f in files
    )
    if ui and not journey:
        raise SystemExit(
            "Select an affected Browser journey in the ticket or set JOURNEY"
        )
    if journey and (
        not re.fullmatch("[a-z0-9-]+", journey)
        or not Path("frontend/e2e", journey + ".spec.ts").is_file()
    ):
        raise SystemExit("Unknown browser journey")
    checks = [
        ("diff", ["git", "diff", "--check", "origin/master...HEAD"]),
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
    if any(
        f.startswith(("scripts/", "compose.", ".github/")) or f == "Makefile"
        for f in files
    ):
        checks.append(("automation", ["make", "test-orchestrator"]))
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
        number, paths, journey = reservation()
        journey = journey or os.environ.get("JOURNEY", "")
        files = sorted(ws.changed(version["base"]))
        report.update(**version, issue=number, files=files, journey=journey)
        checks = plan(files, paths, journey)
        os.environ["BASE"] = version["base"]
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
            if not ACCEPTANCE.is_file():
                raise SystemExit(
                    "Record the Chrome walkthrough with make record-acceptance"
                )
            note = json.loads(ACCEPTANCE.read_text())
            if (
                note.get("head") != version["head"]
                or note.get("journey") != journey
                or not note.get("observation", "").strip()
            ):
                raise SystemExit("Chrome walkthrough missing or stale")
            report["exploratory"] = note
        claim = dispatcher.STATE / f"{number}.json"
        if claim.exists():
            stage = "ai-review"
            report["checks"][stage] = "running"
            write(REPORT, report)
            criteria = json.loads(claim.read_text()).get("criteria")
            if not criteria:
                raise SystemExit(
                    "No reserved acceptance criteria. Request manual review."
                )
            report["review"] = ticket_review.review(
                ws.STATE, version, number, criteria, snapshot, write
            )
            report["checks"][stage] = "passed"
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
    _, _, journey = reservation()
    journey = journey or os.environ.get("JOURNEY", "")
    if not journey:
        raise SystemExit("Choose a browser journey")
    note = input(
        "Chrome walkthrough, observed outcome and edge case (no secrets): "
    ).strip()
    if not note:
        raise SystemExit("No observation")
    write(ACCEPTANCE, dict(head=version["head"], journey=journey, observation=note))


if __name__ == "__main__":
    import sys

    if sys.argv[1:] == ["record"]:
        record()
    else:
        verify()
