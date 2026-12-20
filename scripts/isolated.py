"""Worktree-specific local data services. Never attach the shared dev volumes."""

import argparse
import fcntl
import hashlib
from http.client import HTTPConnection
import time
import json
import os
from pathlib import Path
import subprocess
import sys

from workspace import STATE, allocate, run

SERVICES = [
    "popcorn-society-" + s
    for s in ("postgresql", "opensearch", "rustfs", "rustfs-init")
]


def config(ports):
    start = ports["frontend"]
    if not isinstance(start, int) or start not in range(13100, 23000, 10):
        raise SystemExit("Invalid workspace port block")
    project = "ps-" + hashlib.sha256(os.fsencode(Path.cwd().resolve())).hexdigest()[:16]
    return dict(
        WS_PROJECT=project,
        WS_DB=str(start + 5),
        WS_SEARCH=str(start + 6),
        WS_MEDIA=str(start + 7),
    )


def validate(model, env):
    name = env["WS_PROJECT"]
    services = model["services"]
    if (
        model["name"] != name
        or set(services) != set(SERVICES)
        or {v["name"] for v in model["volumes"].values()}
        != {name + "-" + k for k in ("db", "media", "search")}
        or [v["name"] for v in model["networks"].values()] != [name + "-network"]
    ):
        raise SystemExit("Unexpected Compose resources")
    for key, port in zip(SERVICES, ["WS_DB", "WS_SEARCH", "WS_MEDIA", None]):
        service = services[key]
        bindings = service.get("ports", [])
        if (
            service.get("container_name")
            or any(v["type"] != "volume" for v in service.get("volumes", []))
            or [(p.get("host_ip"), p.get("published")) for p in bindings]
            != ([("127.0.0.1", env[port])] if port else [])
        ):
            raise SystemExit("Unsafe service configuration: " + key)


def compose(ports):
    env = config(ports)
    os.environ.update(env, COMPOSE_PROFILES="")
    cmd = [
        "docker",
        "compose",
        "-p",
        env["WS_PROJECT"],
        "-f",
        "compose.yaml",
        "-f",
        str(Path(__file__).resolve().parents[1] / "compose.workspace.yaml"),
    ]
    validate(
        json.loads(subprocess.check_output([*cmd, "config", "--format", "json"])), env
    )
    return cmd


def ensure_running(ports):
    cmd = compose(ports)
    active = subprocess.check_output(
        [*cmd, "ps", "--status", "running", "--services"], text=True
    )
    if set(active.splitlines()) != set(SERVICES):
        raise SystemExit("Run make isolated-up first")
    return cmd


def backend_lock():
    lock = (STATE / "isolated-backend.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        return None
    return lock


def ensure_backend(ports):
    ensure_running(ports)
    lock = backend_lock()
    if lock:
        lock.close()
        raise SystemExit("Start make isolated-backend in this workspace")
    conn = HTTPConnection("127.0.0.1", ports["management"], timeout=5)
    try:
        conn.request("GET", "/actuator/health/readiness")
        if conn.getresponse().status != 200:
            raise SystemExit("Isolated backend is not ready")
    finally:
        conn.close()


def bootstrap_search(ports):
    # Queue the same durable work as the application, only on a fresh index.
    def indexed():
        conn = HTTPConnection("127.0.0.1", int(config(ports)["WS_SEARCH"]), timeout=5)
        try:
            conn.request("GET", "/movies/_count")
            response = conn.getresponse()
            if response.status == 404:
                return None
            if response.status != 200:
                raise SystemExit("Cannot inspect isolated search")
            return json.load(response)["count"]
        finally:
            conn.close()

    count = indexed()
    if count is not None:
        if count < 2:
            raise SystemExit(
                "Incomplete existing index. Inspect the local indexing job"
            )
        return
    sql(
        ports,
        b"""insert into movie_search_reindex_job(id,total_movies)
        select gen_random_uuid(), count(*) from movie on conflict do nothing;""",
    )
    for _ in range(90):
        if (indexed() or 0) >= 2:
            print("Isolated search ready")
            return
        time.sleep(1)
    raise SystemExit("Check isolated-backend and the local indexing job")


def sql(ports, statement):
    cmd = ensure_running(ports)
    subprocess.run(
        [
            *cmd,
            "exec",
            "-T",
            SERVICES[0],
            "psql",
            "-1",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            "myroot",
            "-d",
            "movie_db",
        ],
        input=statement,
        check=True,
    )


def e2e(ports):
    project = os.getenv("PLAYWRIGHT_PROJECT") or "all"
    if project not in ("all", "desktop-chromium", "mobile-chromium"):
        raise SystemExit("Unknown PLAYWRIGHT_PROJECT")
    ensure_backend(ports)
    os.environ.update(
        ADE_PREVIEW="0",
        ADE_STRICT_BROWSER="1",
        ADE_ISOLATED_E2E="1",
        ADE_STORAGE_PORT=config(ports)["WS_MEDIA"],
    )
    reporters = "list,json" if os.getenv("PLAYWRIGHT_JSON_OUTPUT_FILE") else "list"
    run("yarn", "typecheck:e2e", cwd="frontend")
    run(
        "yarn",
        "playwright",
        "test",
        "--workers=1",
        "--retries=0",
        f"--reporter={reporters}",
        f"--output={STATE / 'isolated-e2e'}",
        *([] if project == "all" else [f"--project={project}"]),
        cwd="frontend",
    )


def main(action):
    ports = allocate()
    env = config(ports)
    cmd = compose(ports)
    if action == "up":
        run(*cmd, "up", "--detach", "--wait", "--wait-timeout", "180", *SERVICES)
    elif action == "stop":
        run(*cmd, "stop", *SERVICES)
    elif action == "seed":
        ensure_backend(ports)
        users = Path("src/main/resources/sql/local-users.sql").read_bytes()
        movies = Path(__file__).with_name("workspace-movies.sql").read_bytes()
        sql(ports, users + b"\n" + movies)
        bootstrap_search(ports)
    elif action == "config":
        print(env)
    else:
        os.environ.update({f"ADE_{k.upper()}_PORT": str(v) for k, v in ports.items()})
        if action == "e2e":
            return e2e(ports)
        ensure_running(ports)
        ui = f"http://localhost:{ports['frontend']}"
        browser = f"http://localhost:{ports['browser']}"
        api = f"http://localhost:{ports['backend']}"
        media = f"http://localhost:{env['WS_MEDIA']}"
        if action == "web":
            os.environ.update(
                ADE_PREVIEW="0",
                VITE_POPCORN_SOCIETY_BACKEND_ADDRESS="",
                VITE_POPCORN_SOCIETY_OBJECT_STORAGE_ADDRESS=media,
            )
            run("yarn", "start", cwd="frontend")
        elif action in ("backend", "e2e-backend"):
            args = [
                "--spring.profiles.active=dev",
                "--spring.docker.compose.enabled=false",
                "--server.address=127.0.0.1",
                f"--server.port={ports['backend']}",
                "--management.server.address=127.0.0.1",
                f"--management.server.port={ports['management']}",
                f"--spring.datasource.url=jdbc:postgresql://127.0.0.1:{env['WS_DB']}/movie_db",
                f"--opensearch.uris=http://127.0.0.1:{env['WS_SEARCH']}",
                f"--popcorn-society.media.storage.uri={media}",
                f"--popcorn-society.identity.backend-host={api}",
                f"--popcorn-society.identity.frontend-host={ui}",
                f"--popcorn-society.identity.webauthn.allowed-origins={ui},{browser}",
            ]
            task = "bootRun"
            if action == "e2e-backend":
                task = "bootTestRun"
                args.append("--popcorn-society.catalog.search.embedding.model=e2e-test")
            lock = backend_lock()
            if not lock:
                raise SystemExit("Another isolated backend is starting or running")
            with lock:
                run(
                    "./gradlew",
                    "--max-workers=2",
                    task,
                    "--args=" + " ".join(args),
                )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=["up", "stop", "seed", "backend", "web", "config", "e2e-backend", "e2e"],
    )
    try:
        main(parser.parse_args().action)
    except subprocess.CalledProcessError as exc:
        sys.exit(exc.returncode)
