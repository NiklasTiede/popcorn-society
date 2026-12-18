"""Install a per-user macOS timer for a private copy of the coordinator monitor."""

import argparse
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

from workspace import orca

LABEL = "app.popcornsociety.coordinator"
DOMAIN = f"gui/{os.getuid()}"
PLIST = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
DIRECTORY = Path.home() / "Library/Application Support" / LABEL


def configure(action):
    if sys.platform != "darwin":
        raise SystemExit(
            "Requires macOS. Use make coordinator-refresh on other systems."
        )
    target = f"{DOMAIN}/{LABEL}"
    if action == "stop":
        if not PLIST.exists():
            return
        if (
            subprocess.run(
                ["launchctl", "print", target], stdout=subprocess.DEVNULL
            ).returncode
            == 0
        ):
            subprocess.run(["launchctl", "bootout", target], check=True)
        PLIST.unlink()
        return
    if PLIST.exists():
        raise SystemExit(
            "Already installed. Run make coordinator-stop before reinstalling."
        )
    current = orca("worktree", "current")["worktree"]
    if (
        current["isMainWorktree"]
        or current["displayName"] != "00 · Popcorn Coordinator"
    ):
        raise SystemExit("Install from the coordinator workspace.")
    paths = []
    for tool in ("orca", "gh", "git"):
        exe = shutil.which(tool)
        if not exe:
            raise SystemExit(f"Missing {tool}")
        paths.append(str(Path(exe).parent))
    DIRECTORY.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in ("coordinator.py", "ticket_queue.py", "workspace.py"):
        shutil.copyfile(Path(__file__).with_name(name), DIRECTORY / name)
    config = dict(
        Label=LABEL,
        WorkingDirectory=str(Path.cwd()),
        ProgramArguments=[
            sys.executable,
            "-Es",
            str(DIRECTORY / "coordinator.py"),
            "tick",
        ],
        EnvironmentVariables={"PATH": os.pathsep.join(paths + ["/usr/bin", "/bin"])},
        StartInterval=60,
        RunAtLoad=True,
        ProcessType="Background",
    )
    PLIST.parent.mkdir(parents=True, exist_ok=True)
    with PLIST.open("xb") as handle:
        plistlib.dump(config, handle)
    subprocess.run(["launchctl", "bootstrap", DOMAIN, str(PLIST)], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "stop"])
    configure(parser.parse_args().action)
