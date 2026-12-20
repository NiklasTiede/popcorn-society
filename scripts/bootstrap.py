"""Recover a local checkout and optional Orca layout, never start a dispatcher implicitly."""

import argparse
import fcntl
from pathlib import Path
import shutil
import subprocess
import sys

from workspace import COMMON, orca, run

from workspace_config import COORDINATOR, PRODUCT as DESK

COORD = COORDINATOR["name"]
PRODUCT = DESK["name"]
ROLES = tuple(DESK["roles"])
BRANCH = DESK["branch"]


def preflight():
    tools = [
        "java",
        "node",
        "yarn",
        "make",
        "uv",
        "docker",
        "git",
        "gh",
        "codex",
        "curl",
    ]
    missing = [name for name in tools if not shutil.which(name)]
    if missing:
        raise SystemExit("Missing tools: " + ", ".join(missing))
    for command, prefix in [
        (("java", "--version"), "25"),
        (("node", "-v"), "v24"),
        (("yarn", "--version"), "1."),
    ]:
        version = subprocess.check_output(command, text=True).splitlines()[0]
        if not (
            version.split()[1].startswith(prefix + ".")
            if command[0] == "java"
            else version.startswith(prefix)
        ):
            raise SystemExit(
                f"Check {command[0]} version: {version}. Source environment.sh first."
            )
    for command in (
        ["docker", "info"],
        ["docker", "compose", "version"],
        ["gh", "auth", "status"],
        ["codex", "login", "status"],
    ):
        if subprocess.run(
            command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        ).returncode:
            raise SystemExit("Check " + " ".join(command))
    print("Tools, Docker and CLI logins OK")


def listing(repo):
    result = orca("worktree", "list", "--repo", "id:" + repo)
    if (
        result.get("truncated") is not False
        or result["totalCount"] != len(result["worktrees"])
        or result["hostScope"]["omittedHostIds"]
    ):
        raise SystemExit("Incomplete workspace inventory")
    return result["worktrees"]


def find(trees, name, branch):
    matches = [
        t
        for t in trees
        if t["displayName"] == name or t["branch"] == "refs/heads/" + branch
    ]
    if not matches:
        return None
    t = matches[0]
    if (
        len(matches) != 1
        or t.get("hostId") != "local"
        or t["isMainWorktree"]
        or (name == PRODUCT and t["branch"] != "refs/heads/" + BRANCH)
    ):
        raise SystemExit("Inspect ambiguous workspace: " + name)
    return t


def layout(repo, name, branch, base, apply):
    tree = find(listing(repo), name, branch)
    if not tree:
        print("Missing", name)
        if not apply:
            return
        if subprocess.check_output(["git", "branch", "--list", branch]):
            raise SystemExit("Inspect existing local branch " + branch)
        orca(
            "worktree",
            "create",
            "--repo",
            "id:" + repo,
            "--name",
            "popcorn-" + branch.split("/")[-1],
            "--branch",
            branch,
            "--base-branch",
            base,
            "--no-parent",
            "--setup",
            "skip",
        )
        tree = find(listing(repo), name, branch)
        if not tree:
            raise SystemExit("Inspect newly created branch in Orca")
    path = Path(tree["path"])
    if (
        not (path / ".git").is_file()
        or Path(
            subprocess.check_output(
                ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                cwd=path,
                text=True,
            ).strip()
        ).resolve()
        != COMMON
    ):
        raise SystemExit("Unexpected checkout for " + name)
    selector = "id:" + tree["id"]
    if tree["displayName"] != name and apply:
        orca("worktree", "set", "--worktree", selector, "--display-name", name)
    print(name, path, "pinned" if tree.get("isPinned") else "pin in Orca")
    if apply:
        if subprocess.check_output(["git", "status", "--porcelain"], cwd=path):
            raise SystemExit("Inspect uncommitted changes in " + str(path))
        run("make", "workspace-setup", cwd=path)
    agents = [
        a
        for a in orca("agent", "list")["agents"]
        if a.get("worktreeId") == tree["id"] and a.get("kind") == "chat"
    ]
    for role in ROLES if name == PRODUCT else ("Coordinator",):
        if any(
            name == COORD
            or (a.get("title") or "").startswith(
                (role, "Product Strategy") if role == ROLES[0] else role
            )
            for a in agents
        ):
            print(role, "chat present")
            continue
        print(role, "chat missing")
        if apply:
            skill = (DESK if name == PRODUCT else COORDINATOR)["skill"]
            prompt = f"{role} · Popcorn Society. Lies AGENTS.md und .agents/skills/{skill}/SKILL.md. Bestätige deine Rolle kurz auf Deutsch. Keine Änderungen, Veröffentlichungen oder weiteren Starts."
            result = orca(
                "agent",
                "launch",
                "--agent",
                "codex",
                "--surface",
                "chat",
                "--worktree",
                selector,
                "--prompt",
                prompt,
            )["outcome"]
            if result.get("kind") != "structured" or not result.get("sessionId"):
                raise SystemExit("Check agent launch manually")


def restore(apply):
    if sys.platform != "darwin":
        raise SystemExit(
            "Orca restore requires a local Mac. On WSL use make bootstrap."
        )
    root = COMMON.parent

    def repositories():
        return [
            r
            for r in orca("repo", "list")["repos"]
            if r.get("path") and Path(r["path"]).resolve() == root
        ]

    repos = repositories()
    if not repos and apply:
        orca("repo", "add", "--path", str(root))
        repos = repositories()
    if len(repos) != 1:
        raise SystemExit("Register one Orca project for " + str(root))
    repo = repos[0]["id"]
    base = "origin/master"
    # Allow a recovery rehearsal from the setup branch before it lands on master.
    if subprocess.run(
        ["git", "cat-file", "-e", "origin/master:scripts/bootstrap.py"],
        stderr=subprocess.DEVNULL,
    ).returncode:
        base = "origin/feature/reproducible-setup"
    layout(repo, COORD, COORDINATOR["branch"], base, apply)
    base = "origin/master"
    if (
        subprocess.run(
            ["git", "show-ref", "--verify", "--quiet", "refs/remotes/origin/" + BRANCH]
        ).returncode
        == 0
    ):
        base = "origin/" + BRANCH
    # A merged planning branch can lag behind updated scripts on master.
    if (
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", base, "origin/master"]
        ).returncode
        == 0
    ):
        base = "origin/master"
    layout(repo, PRODUCT, BRANCH, base, apply)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["check", "bootstrap", "layout", "restore"])
    action = parser.parse_args().action
    with (COMMON / "popcorn-bootstrap.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action != "layout":
            preflight()
        if action == "bootstrap":
            run("make", "workspace-setup")
            run("make", "test-orchestrator")
            if sys.platform == "darwin":
                restore(True)
        elif action in ("layout", "restore"):
            restore(action == "restore")
