"""Local macOS/Linux worktree commands. Run from the repository root."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import tempfile

ROOT = Path.cwd()
STATE = ROOT / ".dev"
RUNTIME = STATE / "runtime.json"
PORTS = ("frontend", "backend", "management", "concierge", "browser")
COMMON = Path(
    subprocess.check_output(["git", "rev-parse", "--git-common-dir"], text=True).strip()
).resolve()


def run(*args, cwd=ROOT):
    print("+", *args, flush=True)
    subprocess.run(args, cwd=cwd, check=True)


def available(port):
    for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        with socket.socket(family) as sock:
            # Match Vite's reuse of recently closed connections during repeated profiles.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                sock.bind((address, port))
                sock.listen()
            except OSError:
                return False
    return True


def allocate():
    STATE.mkdir(exist_ok=True)
    with (COMMON / "popcorn-ports.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if RUNTIME.exists():
            return json.loads(RUNTIME.read_text())
        used = set()
        trees = subprocess.check_output(
            ["git", "worktree", "list", "--porcelain", "-z"]
        )
        for entry in trees.split(b"\0"):
            if entry.startswith(b"worktree "):
                other = Path(os.fsdecode(entry[9:])) / ".dev/runtime.json"
                if other.exists():
                    used.update(json.loads(other.read_text()).values())
        for start in range(13100, 23000, 10):
            ports = dict(zip(PORTS, range(start, start + len(PORTS))))
            if all(p not in used and available(p) for p in ports.values()):
                with tempfile.NamedTemporaryFile(
                    dir=STATE, mode="w", delete=False
                ) as out:
                    json.dump(ports, out, indent=2)
                Path(out.name).replace(RUNTIME)
                return ports
    raise SystemExit("No free workspace ports")


def doctor():
    checks = {
        tool: shutil.which(tool) for tool in ("java", "node", "yarn", "uv", "git")
    }
    checks.update(
        {
            "quality tools": all(
                Path("frontend/node_modules/.bin", name).exists()
                for name in ("react-doctor", "knip", "depcruise")
            ),
            "frontend dependencies": Path("frontend/node_modules/.bin/vite").exists(),
            "generated client": Path(
                "frontend/src/client/movies/generator-output/index.ts"
            ).exists(),
            "Python environment": Path("agent/.venv/bin/python").exists(),
            "Chrome": Path("/Applications/Google Chrome.app").exists()
            or shutil.which("google-chrome"),
        }
    )
    for name, value in checks.items():
        print("OK" if value else "MISSING", name)
    for tool in ("java", "node", "yarn", "uv"):
        if checks[tool]:
            subprocess.run([tool, "--version"])
    docker = (
        shutil.which("docker")
        and subprocess.run(
            ["docker", "info"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        ).returncode
        == 0
    )
    print(
        "chrome-devtools",
        shutil.which("chrome-devtools") or "optional, see docs/agents/workspaces.md",
    )
    print("Docker:", "ready" if docker else "offline (needed for integration)")
    if not all(checks.values()):
        raise SystemExit(1)


def changed():
    base = (
        os.getenv("BASE")
        or subprocess.check_output(
            ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], text=True
        ).strip()
    )
    ancestor = subprocess.check_output(
        ["git", "merge-base", base, "HEAD"], text=True
    ).strip()
    paths = set()
    for args in (
        ("diff", "--no-renames", "--name-only", ancestor),
        ("ls-files", "--others", "--exclude-standard"),
    ):
        paths.update(
            filter(None, subprocess.check_output(["git", *args, "-z"]).split(b"\0"))
        )
    return [os.fsdecode(p) for p in paths]


def verify(command):
    paths = changed()
    if not paths:
        print("Clean worktree relative to base")
        return
    broad = any(
        not p.startswith(("frontend/", "src/", "agent/", "docs/", "infrastructure/"))
        and not p.endswith(".md")
        for p in paths
    )
    full = command == "verify-feature"
    for prefix in ("frontend/", "src/", "agent/", "infrastructure/"):
        if not broad and not any(p.startswith(prefix) for p in paths):
            continue
        if prefix == "frontend/":
            run("yarn", "lint" if full else "lint:fast", cwd="frontend")
            if command != "check-fast":
                run("make", "quality-check")
                run("yarn", "test", "--maxWorkers=2", cwd="frontend")
            if full:
                run("yarn", "build", cwd="frontend")
                run("make", "verify-journey")
        elif prefix == "src/":
            tasks = ["test", "architectureTest"]
            if full or any("db/migration/" in p for p in paths):
                tasks.append("integrationTest")
            run("./gradlew", "--max-workers=2", *tasks)
        elif prefix == "agent/":
            run(
                "make",
                "verify-agent-lint" if command == "check-fast" else "verify-agent",
            )
        elif any(p.startswith("infrastructure/") for p in paths):
            run("make", "verify-kubernetes-schema")


def orca(*args):
    data = subprocess.check_output(["orca", *args, "--json"])
    return json.loads(data)["result"]


def board():
    repo = orca("worktree", "current")["worktree"]["repoId"]
    trees = orca("worktree", "list", "--repo", "id:" + repo)["worktrees"]
    agents = orca("agent", "list")["agents"]
    stages = ["todo", "in-progress", "in-review", "completed"]
    for stage in dict.fromkeys(stages + [tree["workspaceStatus"] for tree in trees]):
        group = [tree for tree in trees if tree["workspaceStatus"] == stage]
        if not group:
            continue
        print(stage.upper())
        for tree in group:
            states = [a["state"] for a in agents if a["worktreeId"] == tree["id"]]
            name = tree["displayName"] or Path(tree["path"]).name
            print(f"  {name} [{', '.join(states) or 'idle'}] {tree['comment'] or ''}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "task",
        choices=[
            "workspace-setup",
            "board",
            "doctor",
            "dev-status",
            "dev-preview",
            "dev-backend",
            "dev-concierge",
            "dev-web",
            "verify-journey",
            "check-fast",
            "check-changed",
            "verify-feature",
            "check-api",
        ],
    )
    task = parser.parse_args().task
    if task == "board":
        board()
        return
    if task == "doctor":
        doctor()
        return
    if task in ("check-fast", "check-changed", "verify-feature"):
        verify(task)
        return
    ports = allocate()
    if task == "workspace-setup":
        run("make", "check-local-tools", "check-agent-tools")
        run("yarn", "install", "--frozen-lockfile", cwd="frontend")
        run("yarn", "run", "build:moviesGen", cwd="frontend")
        run("make", "agent-sync")
        doctor()
    for name, port in ports.items():
        print(
            f"{name:12} http://localhost:{port}  {'free' if available(port) else 'occupied'}",
            flush=True,
        )
    os.environ.update(
        {f"ADE_{name.upper()}_PORT": str(port) for name, port in ports.items()}
    )
    backend = f"http://localhost:{ports['backend']}"
    frontend = f"http://localhost:{ports['frontend']}"
    if task == "dev-backend":
        # Local Compose data is shared. Only one development JVM may own it.
        with (COMMON / "popcorn-backend.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise SystemExit(
                    "Another workspace is using the shared development backend"
                )
            run(
                "./gradlew",
                "bootRun",
                "--args="
                + " ".join(
                    [
                        f"--server.port={ports['backend']}",
                        f"--management.server.port={ports['management']}",
                        f"--popcorn-society.identity.backend-host={backend}",
                        f"--popcorn-society.identity.frontend-host={frontend}",
                        f"--popcorn-society.identity.webauthn.allowed-origins={frontend}",
                    ]
                ),
            )
    elif task == "dev-concierge":
        os.environ["POPCORN_SOCIETY_AGENT_MCP_URL"] = backend + "/mcp"
        run("make", "run-agent-fake", f"AGENT_PORT={ports['concierge']}")
    elif task in ("dev-web", "dev-preview"):
        os.environ["ADE_PREVIEW"] = "1" if task == "dev-preview" else "0"
        run("yarn", "start", cwd="frontend")
    elif task == "verify-journey":
        journey = os.getenv("JOURNEY", "movie-search")
        if journey == "movie-search":
            os.environ["ADE_PREVIEW"] = "1"
        if not journey.replace("-", "").isalnum():
            raise SystemExit("Use a spec name such as movie-search")
        run(
            "yarn",
            "playwright",
            "test",
            f"e2e/{journey}.spec.ts",
            "--workers=1",
            "--reporter=list",
            cwd="frontend",
        )
    elif task == "check-api":
        run(
            "make",
            "verify-openapi-drift",
            f"POPCORN_SOCIETY_OPENAPI_BASE_URL={backend}",
        )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
