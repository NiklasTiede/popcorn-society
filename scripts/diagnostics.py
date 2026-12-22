"""Compact, local-only diagnostics for the Popcorn development workspace."""

from collections import Counter
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import uuid

STATE = Path(".dev").resolve()
DOCTOR = STATE / "react-doctor.json"
PERFORMANCE = STATE / "performance"


def require(tool):
    if not shutil.which(tool):
        raise SystemExit(
            f"Missing {tool}. See docs/agents/workspaces.md for installation."
        )


def require_frontend():
    """Fail with the fix when node_modules is missing or older than yarn.lock."""
    installed = subprocess.run(
        ["yarn", "check", "--integrity"], cwd="frontend", capture_output=True
    )
    if installed.returncode:
        raise SystemExit(
            "Frontend dependencies do not match yarn.lock. "
            "Run: yarn --cwd frontend install --frozen-lockfile"
        )


def doctor_summary():
    report = json.loads(DOCTOR.read_text())
    if (
        not report["ok"]
        or not report["projects"]
        or not all(p["complete"] for p in report["projects"])
    ):
        raise SystemExit(f"Incomplete React scan. See {DOCTOR}")
    counts = report["summary"]
    print(
        f"React Doctor: {counts['errorCount']} errors, {counts['warningCount']} warnings"
    )
    for item in report["diagnostics"]:
        if item["severity"] == "error":
            print(f"  {item['filePath']}:{item['line']} {item['rule']}")
    print(
        "  Top rules:", Counter(d["rule"] for d in report["diagnostics"]).most_common(4)
    )

    return report


def scan():
    require_frontend()
    STATE.mkdir(exist_ok=True)
    subprocess.run(
        [
            "frontend/node_modules/.bin/react-doctor",
            "frontend",
            "--yes",
            "--scope",
            "full",
            "--no-telemetry",
            "--no-supply-chain",
            "--blocking",
            "none",
            "--json",
            "--json-out",
            DOCTOR,
        ],
        check=True,
    )
    return doctor_summary()


def component_samples(trace):
    # React development builds annotate User Timing spans with a DevTools track.
    starts = {}
    samples = []
    with gzip.open(trace) as stream:
        events = json.load(stream)["traceEvents"]
    for event in events:
        if event.get("cat") != "blink.user_timing" or "id2" not in event:
            continue
        key = (event["pid"], event["id2"].get("local"), event["name"])
        if event["ph"] == "b":
            detail = event["args"].get("detail", "")
            # Named components carry a zero-width prefix. Exclude lifecycle spans like Mount.
            if "Components ⚛" in detail and event["name"].startswith("\u200b"):
                starts[key] = event["ts"]
        elif event["ph"] == "e" and key in starts:
            duration = (event["ts"] - starts.pop(key)) / 1000
            samples.append(
                {"component": event["name"].lstrip("\u200b"), "ms": duration}
            )
    return sorted(samples, key=lambda item: item["ms"], reverse=True)


def profile():
    require("chrome-devtools")
    PERFORMANCE.mkdir(exist_ok=True)
    port = json.loads((STATE / "runtime.json").read_text())["browser"]
    url = f"http://localhost:{port}/movie-search?query=Nightcrawler"
    session = uuid.uuid4().hex
    trace = PERFORMANCE / "trace.json.gz"

    def chrome(*args):
        return subprocess.check_output(
            ["chrome-devtools", *args, "--sessionId", session], text=True
        )

    env = dict(
        os.environ,
        ADE_PREVIEW="1",
        ADE_FRONTEND_PORT=str(port),
        VITE_POPCORN_SOCIETY_BACKEND_ADDRESS="",
    )
    with (
        (PERFORMANCE / "vite.log").open("w") as log,
        subprocess.Popen(
            ["node_modules/.bin/vite"],
            cwd="frontend",
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        ) as server,
    ):
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise SystemExit("Preview failed. See .dev/performance/vite.log")
                try:
                    with urllib.request.urlopen(url, timeout=1):
                        break
                except OSError:
                    time.sleep(0.1)
            else:
                raise SystemExit("Timed out waiting for Vite")
            chrome(
                "start",
                "--isolated",
                "--headless",
                "--usageStatistics=false",
                "--performanceCrux=false",
            )
            try:
                pages = json.loads(chrome("list_pages", "--output-format", "json"))[
                    "pages"
                ]
                page = str(pages[0]["id"])
                chrome("navigate_page", page, "--url", url)
                result = json.loads(
                    chrome(
                        "performance_start_trace",
                        page,
                        "--reload",
                        "--autoStop",
                        "--filePath",
                        str(trace),
                        "--output-format",
                        "json",
                    )
                )
            finally:
                chrome("stop")
        finally:
            server.terminate()
    insights = result["traceSummary"]
    (PERFORMANCE / "insights.md").write_text(insights)
    samples = component_samples(trace)
    summary = {
        "metrics": [
            line.split(",")[0].strip()
            for line in insights.splitlines()
            if line.strip().startswith(("- LCP:", "- CLS:", "- INP:"))
        ],
        "componentSpans": len(samples),
        "longestSpans": samples[:5],
    }
    (PERFORMANCE / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, ensure_ascii=False))


def diagnose():
    if DOCTOR.exists():
        doctor_summary()
    summary = PERFORMANCE / "summary.json"
    if summary.exists():
        print("Last profile:", json.loads(summary.read_text()))
    reports = list(Path("frontend/test-results").glob("*/diagnostics.json"))
    print(f"Browser reports: {len(reports)}")
    for path in reports:
        report = json.loads(path.read_text())
        issues = report["errors"] + report["consoleErrors"] + report["requests"]
        if issues:
            print(report["project"], report["title"], len(issues), issues[:2])


if __name__ == "__main__":
    STATE.mkdir(exist_ok=True)
    try:
        {"react-doctor": scan, "browser-profile": profile, "diagnose": diagnose}[
            sys.argv[1]
        ]()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
