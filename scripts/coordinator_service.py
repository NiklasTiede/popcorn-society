"""Install a per-user macOS timer for a private copy of the coordinator monitor."""

import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

from workspace_config import COORDINATOR
from workspace import orca
from ticket_queue import registry, registry_head

LABEL = "app.popcornsociety.coordinator"
DOMAIN = f"gui/{os.getuid()}"


def configure(action):
    dispatcher = action.startswith("dispatcher-")
    action = action.removeprefix("dispatcher-")
    label = LABEL + (".dispatcher" if dispatcher else "")
    plist = Path.home() / "Library/LaunchAgents" / (label + ".plist")
    directory = Path.home() / "Library/Application Support" / label
    if sys.platform != "darwin":
        raise SystemExit(
            "Requires macOS. Use make coordinator-refresh on other systems."
        )
    target = f"{DOMAIN}/{label}"
    if action == "stop":
        if not plist.exists():
            return
        if (
            subprocess.run(
                ["launchctl", "print", target], stdout=subprocess.DEVNULL
            ).returncode
            == 0
        ):
            subprocess.run(["launchctl", "bootout", target], check=True)
        plist.unlink()
        return
    if plist.exists():
        raise SystemExit(
            "Already installed. Stop the corresponding timer before reinstalling."
        )
    current = orca("worktree", "current")["worktree"]
    if current["isMainWorktree"] or current["displayName"] != COORDINATOR["name"]:
        raise SystemExit("Install from the coordinator workspace.")
    paths = [str(Path(sys.executable).parent)]
    tools = ["orca", "gh", "git"]
    if dispatcher:
        registry_head(registry(required=True))
        tools.extend(["codex", "docker", "java", "node", "yarn", "uv", "make"])
    for tool in tools:
        exe = shutil.which(tool)
        if not exe:
            raise SystemExit(f"Missing {tool}")
        paths.append(str(Path(exe).parent))
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    from workspace_config import CONFIG

    shutil.copyfile(CONFIG, directory / CONFIG.name)
    for name in (
        "workspace_config.py",
        "coordinator.py",
        "ticket_queue.py",
        "workspace.py",
        "dispatcher.py",
        "verify_ticket.py",
        "ticket_review.py",
    ):
        shutil.copyfile(Path(__file__).with_name(name), directory / name)
    config = dict(
        Label=label,
        WorkingDirectory=str(Path.cwd()),
        ProgramArguments=[
            sys.executable,
            "-Es",
            str(directory / ("dispatcher.py" if dispatcher else "coordinator.py")),
            "run" if dispatcher else "tick",
        ],
        EnvironmentVariables={
            "PATH": os.pathsep.join(paths + ["/usr/bin", "/bin", "/usr/sbin", "/sbin"])
        },
        StartInterval=60,
        RunAtLoad=True,
        # Background throttles filesystem operations during dependency installs.
        ProcessType="Standard",
    )
    plist.parent.mkdir(parents=True, exist_ok=True)
    with plist.open("xb") as handle:
        plistlib.dump(config, handle)
    subprocess.run(["launchctl", "bootstrap", DOMAIN, str(plist)], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["install", "stop", "dispatcher-install", "dispatcher-stop"]
    )
    configure(parser.parse_args().action)
