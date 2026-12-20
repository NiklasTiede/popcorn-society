"""Shared configuration for the CLI and the installed launchd snapshot."""

import re
import tomllib
from pathlib import Path


RESEARCH_ROLES = {"user", "feasibility", "innovation", "critic", "market"}


def load(path):
    with path.open("rb") as f:
        data = tomllib.load(f)
    c, p, e = data["coordinator"], data["product"], data["engineering"]
    for group in (c, p):
        if (
            not re.fullmatch("feature/[a-z0-9-]+", group["branch"])
            or not re.fullmatch("[a-z0-9-]+", group["skill"])
            or not group["name"].strip()
        ):
            raise ValueError("Invalid workspace identity")
    if c["name"] == p["name"] or c["branch"] == p["branch"]:
        raise ValueError("Duplicate workspace identity")
    if (
        len(set(p["roles"])) != 3
        or len(p["roles"]) != 3
        or any(not r.strip() for r in p["roles"])
    ):
        raise ValueError("Expected three distinct Product roles")
    for key, value in [
        ("slots", e["slots"]),
        ("max_corrections", e["max_corrections"]),
        ("researchers", p["researchers"]),
    ]:
        if type(value) is not int or not (
            0 if key == "max_corrections" else 1
        ) <= value <= (2 if key == "max_corrections" else 3):
            raise ValueError("Invalid " + key)
    names = p["perspectives"]
    if (
        not names
        or not set(names) <= RESEARCH_ROLES
        or len(set(names)) != len(names)
        or len(names) > p["researchers"]
    ):
        raise ValueError("Invalid research defaults")
    ports = p["preview_ports"]
    if (
        len(set(ports)) != 3
        or len(ports) != 3
        or any(type(v) is not int or not 1024 <= v <= 65535 for v in ports)
    ):
        raise ValueError("Choose three distinct unprivileged ports")
    if (
        not re.fullmatch("agent-[a-z0-9-]+", e["ready_label"])
        or e["ready_label"] == "agent-blocked"
    ):
        raise ValueError("Invalid dispatch label")
    return c, p, e


HERE = Path(__file__).resolve().parent
CONFIG = (
    HERE.parent / "popcorn-workspace.toml"
    if HERE.name == "scripts"
    else HERE / "popcorn-workspace.toml"
)
COORDINATOR, PRODUCT, ENGINEERING = load(CONFIG)
