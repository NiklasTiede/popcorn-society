"""Local macOS/Linux worktree commands. Run from the repository root."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import shutil
import socket
import sys
import subprocess
import tempfile

from diagnostics import require_frontend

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
            if all(p not in used and available(p) for p in range(start, start + 8)):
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


def default_base():
    return (
        os.getenv("BASE")
        or subprocess.check_output(
            ["git", "symbolic-ref", "--short", "refs/remotes/origin/HEAD"], text=True
        ).strip()
    )


def merge_base(base=None, cwd=ROOT):
    return subprocess.check_output(
        ["git", "merge-base", base or default_base(), "HEAD"], text=True, cwd=cwd
    ).strip()


def changed(base=None, cwd=ROOT):
    ancestor = merge_base(base, cwd)
    paths = set()
    for args in (
        ("diff", "--no-renames", "--name-only", ancestor),
        ("ls-files", "--others", "--exclude-standard"),
    ):
        paths.update(
            filter(
                None,
                subprocess.check_output(["git", *args, "-z"], cwd=cwd).split(b"\0"),
            )
        )
    return [os.fsdecode(p) for p in paths]


ARCHITECTURE_TESTS = (
    "src/frontendArchitecture.test.ts",
    "src/app/AppRoutesArchitecture.test.ts",
)


def checks(command, paths, base="HEAD"):
    """Commands with their working directory, cheapest feedback first."""
    fast = command == "check-fast"
    full = command == "verify-feature"
    broad = any(
        not p.startswith(("frontend/", "src/", "agent/", "docs/", "infrastructure/"))
        and not p.endswith(".md")
        for p in paths
    )

    def touches(*prefixes):
        return any(p.startswith(prefixes) for p in paths)

    selected = [(("python3", "scripts/architecture_guard.py"), ROOT)]
    if broad or touches("frontend/"):
        selected.append((("yarn", "lint"), "frontend"))
        if fast:
            selected.append(
                (("yarn", "vitest", "run", *ARCHITECTURE_TESTS), "frontend")
            )
            selected.append((("yarn", "test", "--changed", base), "frontend"))
        else:
            selected.append((("make", "quality-check"), ROOT))
            selected.append((("yarn", "test", "--maxWorkers=2"), "frontend"))
        if full:
            selected.append((("yarn", "build"), "frontend"))
            selected.append((("make", "verify-journey"), ROOT))
    # The Java suites also verify the ownership guide and both contract files.
    contracts = (
        "agent/contracts/",
        "docs/agents/backend-architecture.md",
        "frontend/src/client/popcorn-society-backend.yaml",
    )
    if broad or touches("src/", *contracts):
        tasks = ["spotlessCheck", "test", "architectureTest"]
        if not fast:
            tasks.append("jacocoTestCoverageVerification")
        if full or touches("src/main/resources/db/migration/"):
            tasks.append("integrationTest")
        elif not fast and any(
            p == contracts[2]
            or (p.startswith("src/main/java/") and ("/web/" in p or "/api/" in p))
            for p in paths
        ):
            tasks += ["integrationTest", "--tests", "*OpenApiContractIntegrationTest"]
        # Report formatting and test failures together instead of one per run.
        selected.append((("./gradlew", "--max-workers=2", "--continue", *tasks), ROOT))
    if broad or touches("agent/"):
        if fast:
            targets = (
                "verify-agent-format",
                "verify-agent-lint",
                "verify-agent-types",
                "verify-agent-architecture",
            )
        else:
            targets = ("verify-agent",)
        selected.append((("make", *targets), ROOT))
    if touches("infrastructure/"):
        selected.append((("make", "verify-kubernetes-schema"), ROOT))
    if not fast and any(
        p.startswith(("scripts/", "compose.", ".github/")) or p == "Makefile"
        for p in paths
    ):
        selected.append((("make", "test-orchestrator"), ROOT))
    return selected


def verify(command):
    paths = changed()
    if not paths:
        print("Clean worktree relative to base")
        return
    selected = checks(command, paths, merge_base())
    if any(cwd == "frontend" for _, cwd in selected):
        require_frontend()
    for args, cwd in selected:
        run(*args, cwd=cwd)


def orca(*args):
    cli = os.environ.get("ORCA_CLI_COMMAND") or (
        "orca-ide"
        if sys.platform.startswith("linux")
        and not os.environ.get("ORCA_TERMINAL_HANDLE")
        else "orca"
    )
    data = subprocess.check_output([cli, *args, "--json"])
    return json.loads(data)["result"]


def revision(ref):
    return subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        text=True,
    ).strip()


def review():
    if not shutil.which("codex"):
        raise SystemExit("Install and sign in to Codex CLI before requesting a review")
    if subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=all"]
    ):
        raise SystemExit(
            "Commit the feature and account for untracked files before review"
        )
    base = revision(default_base())
    head = revision("HEAD")
    if not changed(base):
        raise SystemExit("No changes to review against " + base)
    directory = STATE / "reviews"
    directory.mkdir(parents=True, exist_ok=True)
    report = directory / f"{base[:12]}-{head[:12]}.md"
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        output = Path(scratch) / "review.md"
        run(
            "codex",
            "exec",
            "--sandbox",
            "read-only",
            "review",
            "--ephemeral",
            "--base",
            base,
            "--output-last-message",
            output,
        )
        if not output.is_file() or not output.read_text().strip():
            raise SystemExit("Review returned no report")
        if revision("HEAD") != head or subprocess.check_output(
            ["git", "status", "--porcelain"]
        ):
            raise SystemExit(
                "Workspace changed during review. Repeat against the new state"
            )
        output.replace(report)
    print("Review saved for human triage:", report)


def board():
    repo = orca("worktree", "current")["worktree"]["repoId"]
    trees = orca("worktree", "list", "--repo", "id:" + repo)["worktrees"]
    agents = orca("agent", "list")["agents"]
    owners = {}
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
            if stage == "completed" or tree.get("hostId") != "local":
                continue
            path = Path(tree["path"])
            if not (path / ".git").exists():
                print("    Local checkout unavailable")
                continue
            base = tree.get("baseRef") or default_base()
            try:
                files = changed(base, path)
            except subprocess.CalledProcessError:
                print(f"    Cannot compare to {base}")
                continue
            print(f"    {len(files)} files vs {base}")
            for file in files:
                owners.setdefault(file, []).append(name)
    for file, names in sorted(owners.items()):
        if len(names) > 1:
            print(f"OVERLAP {file}: {', '.join(names)}")


def chrome(journey, ports, output=None, real=False):
    if (
        not journey.replace("-", "").isalnum()
        or not Path("frontend/e2e", journey + ".spec.ts").is_file()
    ):
        raise SystemExit("Use a spec name such as movie-search")
    os.environ.update(
        {f"ADE_{key.upper()}_PORT": str(port) for key, port in ports.items()}
    )
    os.environ["ADE_PREVIEW"] = "1" if journey == "movie-search" and not real else "0"
    if real:
        os.environ["ADE_STORAGE_PORT"] = str(ports["frontend"] + 7)
    run(
        "yarn",
        "playwright",
        "test",
        f"e2e/{journey}.spec.ts",
        "--workers=1",
        "--reporter=list",
        *([f"--output={output}"] if output else []),
        cwd="frontend",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "task",
        choices=[
            "workspace-setup",
            "board",
            "review-feature",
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
    if task == "review-feature":
        review()
        return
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
        if task == "dev-preview":
            os.environ["VITE_POPCORN_SOCIETY_BACKEND_ADDRESS"] = ""
        run("yarn", "start", cwd="frontend")
    elif task == "verify-journey":
        chrome(os.getenv("JOURNEY", "movie-search"), ports)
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
