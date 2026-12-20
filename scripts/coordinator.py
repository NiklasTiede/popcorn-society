"""Read-only coordinator snapshot for the local Orca workspace."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from ticket_queue import github, plan, priority, snapshot, visible_slots
from workspace_config import COORDINATOR
from workspace import COMMON, orca

STATUS = Path(".dev/coordinator.json")


def checks(pr):
    rows = pr.get("statusCheckRollup") or []
    if not rows:
        return "unknown"
    states = {row.get("conclusion") or row.get("state") for row in rows}
    if states & {
        "FAILURE",
        "ERROR",
        "CANCELLED",
        "TIMED_OUT",
        "ACTION_REQUIRED",
        "STARTUP_FAILURE",
    }:
        return "failed"
    if states <= {"SUCCESS", "SKIPPED", "NEUTRAL"} and "SUCCESS" in states:
        return "passed"
    return "pending"


def verification(tree):
    if tree.get("hostId") != "local" or not tree.get("path"):
        return "unavailable"
    path = Path(tree["path"])
    report = path / ".dev/ticket.json"
    try:
        if not report.is_file():
            return "missing"
        data = json.loads(report.read_text())
        if data.get("checks", {}).get("ai-review") == "running":
            return "AI review"
        if data.get("failed_stage") == "ai-review":
            return "review needs attention"
        if data.get("result") in ("failed", "running"):
            return data["result"]
        if (
            data.get("result") != "passed"
            or not data.get("checks")
            or any(value != "passed" for value in data["checks"].values())
        ):
            return "invalid"

        def git(*args):
            return subprocess.check_output(
                ["git", *args], cwd=path, text=True, stderr=subprocess.DEVNULL
            ).strip()

        if (
            data.get("issue") != tree.get("linkedIssue")
            or data.get("head") != git("rev-parse", "HEAD")
            or data.get("base") != git("rev-parse", "origin/master")
            or git("status", "--porcelain", "--untracked-files=all")
        ):
            return "stale"
        return "passed"
    except (OSError, ValueError, AttributeError, subprocess.CalledProcessError):
        return "unavailable"


def summarize(trees, agents, issues, prs):
    slots, ready = plan(trees, issues, prs)
    result = []
    for slot in visible_slots(slots):
        tree = slots.get(slot)
        if not tree:
            result.append(dict(slot=slot, status="available"))
            continue
        workers = [
            a for a in agents if a["worktreeId"] == tree["id"] and a["kind"] == "chat"
        ]
        entry = dict(
            slot=slot,
            status=tree["workspaceStatus"],
            verification=verification(tree),
            issue=tree.get("linkedIssue"),
            agents=[a["state"] for a in workers],
        )
        linked = tree.get("linkedPR")
        pr = next((p for p in prs if p["number"] == linked), None)
        if linked and not pr:
            # A missing open PR is not evidence of a merge.
            entry.update(pr=linked, ci="verify closed PR")
        elif pr:
            entry.update(
                pr=linked,
                ci=checks(pr),
                review=pr["reviewDecision"],
                draft=pr["isDraft"],
            )
        result.append(entry)
    return dict(
        slots=result,
        ready=[dict(issue=i["number"], priority=priority(i)) for i in ready],
    )


def collect():
    current, trees = snapshot()
    if current["isMainWorktree"] or current["displayName"] != COORDINATOR["name"]:
        raise SystemExit("Run from the coordinator workspace.")
    return summarize(
        trees,
        orca("agent", "list")["agents"],
        github("issue", "id,number,labels,assignees"),
        github(
            "pr",
            "number,closingIssuesReferences,statusCheckRollup,reviewDecision,isDraft",
        ),
    )


def attention(data):
    if "error" in data:
        return {"monitor"}
    return ({"dispatcher"} if data.get("dispatcher_alert") else set()) | {
        (row["slot"], row.get("issue"), row.get("ci"), row.get("review"))
        for row in data["slots"]
        if row["status"] == "in-review"
        or row.get("ci") == "failed"
        or row.get("review") == "CHANGES_REQUESTED"
    }


def tick():
    # Bound a stalled CLI and keep provider output out of the persistent status file.
    try:
        data = json.loads(
            subprocess.check_output(
                [sys.executable, str(Path(__file__).resolve()), "collect"],
                timeout=50,
                stderr=subprocess.DEVNULL,
            )
        )
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        data = {"error": type(exc).__name__}
    dispatch = COMMON / "popcorn-dispatch/status"
    if dispatch.exists() and dispatch.read_text().startswith(
        ("Paused", "Check dispatcher")
    ):
        data["dispatcher_alert"] = True
    data["checked"] = datetime.now(timezone.utc).isoformat()
    STATUS.parent.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=STATUS.parent, mode="w", delete=False) as out:
        json.dump(data, out, indent=2)
    try:
        previous = attention(json.loads(STATUS.read_text()))
    except (OSError, ValueError, KeyError, TypeError):
        previous = set()
    os.replace(out.name, STATUS)
    if sys.platform == "darwin" and attention(data) - previous:
        try:
            subprocess.run(
                [
                    "/usr/bin/osascript",
                    "-e",
                    'display notification "Review, CI oder Dienste prüfen · make coordinator-status" with title "Popcorn Society"',
                ],
                timeout=5,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
    return int("error" in data)


def show():
    if not STATUS.exists():
        raise SystemExit("No snapshot yet. Run make coordinator-refresh.")
    data = json.loads(STATUS.read_text())
    when = datetime.fromisoformat(data["checked"])
    print("Last check", when.astimezone().isoformat(timespec="seconds"))
    if "error" in data:
        raise SystemExit(
            f"Check failed ({data['error']}). Run python3 scripts/coordinator.py collect for diagnostics."
        )
    stale = (datetime.now(timezone.utc) - when).total_seconds() > 150
    if stale:
        print("STALE — refresh before assigning work.")
    for row in data["slots"]:
        parts = [f"{row['slot']:02}", row["status"]]
        if "agents" in row:
            parts += [f"#{row['issue']}", ", ".join(row["agents"]) or "no chat"]
        if "verification" in row:
            parts.append("local " + row["verification"])
        if "pr" in row:
            parts += [f"PR #{row['pr']}", row["ci"], row.get("review") or ""]
            if row.get("draft"):
                parts.append("draft")
        print(" · ".join(filter(None, parts)))
    print(
        "Ready",
        ", ".join(f"P{i['priority']} #{i['issue']}" for i in data["ready"]) or "—",
    )
    status = COMMON / "popcorn-dispatch/status"
    if status.exists():
        checked = datetime.fromtimestamp(status.stat().st_mtime).astimezone()
        print(
            "Last dispatcher result",
            checked.isoformat(timespec="seconds"),
            status.read_text().strip(),
        )
    return int(stale)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["collect", "tick", "status"])
    action = parser.parse_args().action
    if action == "collect":
        print(json.dumps(collect()))
    else:
        sys.exit(tick() if action == "tick" else show())
