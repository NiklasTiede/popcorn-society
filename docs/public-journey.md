# Public catalog check (#168)

Local draft. The schedule is commented out. Manual dispatch cannot run the job because
it requires a scheduled event and the repository variable PUBLIC_JOURNEY_ENABLED set
to true. No notifier, credentials or external state store are configured.

## Reproduce offline

Use the prepared workspace (Node from .node-version, frozen frontend dependencies,
generated movie client and Playwright Chromium). From the repository root run

```sh
python3 -m unittest -v scripts/tests/test_public_journey.py
actionlint .github/workflows/public-journey.yaml
```

Check that all five tests ran in a prepared workspace. Infrastructure-only discovery
skips the browser tests when Node, Vite, the generated client, Playwright or its
Chromium executable is missing. Other browser launch failures fail the suite.
The workflow guard runs even without Node. To exercise the missing-browser case
without changing the installed browsers, point PLAYWRIGHT_BROWSERS_PATH at an
empty directory for the unittest command.

The test builds the actual SPA in a temporary directory
with a same-origin API and the public media address. Each invocation uses a fresh,
offline Chromium context. Routes serve local files and the existing Nightcrawler
fixture or abort. No DNS override, personal profile, external media or login is needed.
Delayed fixtures withhold each detail image for 300 ms after the element becomes
visible. They cover a valid WebP, a broken WebP followed by a valid JPEG, and two
broken responses. The outage sequence restores a healthy run after each fault.

| Fault | First failed step | Evidence |
| --- | --- | --- |
| HTML 503 | https | Entry rejected before search |
| API connection refused | search | HTML still returns 200 |
| Corrupt WebP and JPEG responses with HTTP 200 | poster | Local placeholder cannot pass |
| Incorrect detail title | detail | Search result still present |

## Probe contract

Live traffic requires the explicit --live argument and separate approval. Use a
GitHub-hosted runner outside the home cluster. Keep normal DNS and Chromium
certificate verification. Per #164, use the application origin for API traffic.
Only poster delivery requires the external legacy host.

1. **https** opens https://popcornsociety.app/movie-search?query=Nightcrawler
   and checks the exact final URL and HTTP 200 HTML at navigation commit.
2. **search** checks the read-only POST to
   https://popcornsociety.app/api/v1/search/movies?query=Nightcrawler
   with the app’s pagination parameters. Find IMDb ID `tt2872718`, title Nightcrawler
   and year 2014. Require a positive numeric catalog ID and a visible grid link to
   that ID. The offline tests put a different movie with the same title first.
3. **detail** clicks that link and checks same-origin GET `/api/v1/movies/{id}`,
   the returned catalog ID, IMDb ID, title and year, the app route `/movie?id={id}`
   and heading. The numeric ID comes from search on every run. Tests cover both
   234 (observed in #164) and 2872718 (local seed), missing IMDb matches and
   mismatched detail IDs.
4. **poster** checks the visible image against the returned token under
   https://object-storage.imdb-clone.the-coding-lab.com/imdb-clone/movies/posters/
   and polls synchronously for a complete WebP or JPEG with positive dimensions.
   It then awaits `decode()` on that same element and rechecks attachment, URL,
   completion and dimensions. A working JPEG fallback counts as healthy.
   A pending image at the step deadline and a local placeholder both fail.

One cold journey per run, no probe retries. Block service workers, sockets,
unrelated API calls and telemetry. Allow at most 100 intercepted requests including
static assets (browser preflights and redirects can add network exchanges).
No saved state, traces, screenshots or response dumps. Each attempted step emits
one JSON line with step, ok, elapsed ms and cumulative requests. Times are incremental
waits, so an already downloaded poster can decode quickly. Stop at the first failure
(exit 1). Invalid invocation exits 2. Each step has 10 seconds, browser launch has
10 seconds, the workflow allows one minute for the probe and eight including setup.

## Proposed operator policy (pending approval)

Run every 15 minutes at minutes 07, 22, 37 and 52 UTC. This limits traffic to
96 journeys per day and avoids the top of the hour. Scheduling may drift.
After two consecutive failed journeys open one incident (roughly 15–30 minutes
from onset). Two consecutive complete successes resolve it. Reset the opposite
streak on every observation. This filters transient network errors and flapping.
Group by journey across step changes and retain the first failed step and latency.

Propose an external hosted heartbeat service with email to an operator mailbox
independent of the home cluster. Have the hosted runner submit one outcome per
run with run ID, UTC time, failed step and latency. Keep deduplication, streaks
and incident state at the service across ephemeral runners. Alert separately after
45 minutes without an outcome, covering runner/setup failures or a stopped
schedule. The service must deliver both alarm and recovery without cluster DNS,
Grafana or in-cluster mail. Check the run log first, then compare the affected
host with #164 and follow the incident procedure in operations.md.

The operator must approve provider, recipient, thresholds, runner budget and
secret handling. Implement and test the route separately before scheduling.
Verify externally with an approved hosted run against real DNS, TLS, CORS,
catalog and poster delivery. Use a separate test monitor with synthetic failures,
missing heartbeats and recovery to confirm receipt and deduplication. Keep
production healthy throughout. Offline tests cannot establish these results.
