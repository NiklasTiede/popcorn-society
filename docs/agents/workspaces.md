# Popcorn Society workspaces

Run commands in the worktree root on macOS or Linux. Use the repository Java and Node
versions, Yarn Classic, Python 3, uv, Google Chrome and the Docker CLI with Compose.
Run `make workspace-setup` once in a new checkout. It installs the locked dependencies
and generates the client. `orca.yaml` lets the Orca IDE run the same command as a setup hook.
Use `make doctor` for tool versions, dependencies and Docker reachability.

## Local runtime

`make dev-status` allocates a stable block in ignored `.dev/runtime.json` under a lock
shared by linked worktrees. A port marked occupied may belong to another program.
Run each service in a separate terminal and use Ctrl-C to stop it.

- `make dev-preview` serves fixture search and details for Nightcrawler and It Follows.
  Open the printed frontend URL with `/movie-search?query=Nightcrawler`.
  Images still use the configured object storage. Auth and writes require the real backend.
- For real data start `make docker-compose-dev-up` once, then `make dev-backend`
  and `make dev-web`. Use `make dev-concierge` for the deterministic fake.
  Compose data, media and the search index are shared. One dev-backend at a time
  per clone. Direct bootRun bypasses the lock. Use Testcontainers for isolated writes
  and migration tests. Use separate Chrome contexts because localhost cookies span ports.
- `make check-api` compares the active workspace backend to the checked-in specification
  and generated client. For intentional changes pass the printed backend URL as
  `POPCORN_SOCIETY_OPENAPI_BASE_URL` to the spec update command in verification.md.

## Isolated runtime for ticket work

Use the following sequence for each ticket that needs real data. Run from its
worktree, with Docker Compose supporting `!override` and `!reset`.

1. Run `make isolated-config` and `make isolated-up`. This starts PostgreSQL,
   OpenSearch, RustFS and bucket initialization with project-specific named
   volumes and a separate bridge. Published ports are loopback only, at offsets
   5, 6 and 7 in the worktree block. The project ID derives from the checkout
   path. Reusing that path reuses its data. Never copy .dev between checkouts.
2. In another terminal start `make isolated-backend`. Wait for migrations and
   readiness. The dev profile runs with Spring Compose discovery disabled.
   For embeddings use the existing read-only inference endpoint on port 8082.
3. On a new stack run `make isolated-seed` after readiness. This reapplies
   local demo accounts (including their demo credentials), inserts two fixture
   films without overwriting existing movies and queues the initial index if
   absent. It does not provide a full catalog or poster assets.
4. Start `make dev-concierge` for fake voice/model endpoints and
   `make isolated-web` for interactive testing. Use the displayed local URL
   in a fresh Chrome session per ticket. Do not share browser profiles.
5. Stop the foreground processes with Ctrl-C. Run `make isolated-stop`
   before removing a checkout. Volumes are retained. Never use shared seed
   or reindex commands in this flow.

The default dev commands still target shared services. Only one shared backend
can run at a time. Limit concurrent isolated stacks to available Docker memory.

### Full Playwright regression

Use the worktree's services for the full suite. After installing the frontend dependencies and
generating the client, run `cd frontend && yarn playwright install chromium` once. Return to the
repository root. In a fresh worktree, start `make isolated-up` and leave
`make isolated-e2e-backend` running in a separate terminal. This test launcher uses the same
deterministic embeddings as the Java integration tests. It needs no inference service on 8082.
After readiness, run `make isolated-seed` **on a fresh stack** as described above.
Keep these test vectors separate from worktrees used to evaluate real recommendations.
For those worktrees use the regular `make isolated-backend` and its embedding service.
Then run the following commands from the root of the regression worktree.

```sh
make check-api
make isolated-e2e
```

For a targeted rerun use `make isolated-e2e PLAYWRIGHT_PROJECT=mobile-chromium` or
`PLAYWRIGHT_PROJECT=desktop-chromium` with the same target. The command checks backend ownership,
type-checks the browser suite and runs bundled Chromium with one worker and no retries.
The real catalog test needs the indexed Nightcrawler fixture. It reads the search response and
opens the movie from the results. The fixture-only search preview cannot verify this path.

Inspect failure screenshots, traces and diagnostics under `.dev/isolated-e2e/` before rerunning.
The next invocation replaces these private results. Stop the backend with Ctrl-C, then run
`make isolated-stop`. See the [CI workflow guide](../../.github/workflows/README.md#playwright-regression-suite)
for scheduling and failure ownership.

## Verify a committed change

`make verify-change` is the final gate for a change that is ready for review. It works for
any branch and needs no ticket tooling.

1. Commit the scoped change and keep the workspace clean. For API or full-stack changes
   run the isolated backend.
2. For frontend changes choose or add a relevant spec with desktop and mobile coverage and
   pass its name as `JOURNEY`, for example `movie-search`. A backend change can opt in as well.
   Use a journey with no deliberately injected server failures for strict diagnostics.
   A stubbed Playwright flow only proves the frontend behavior it exercises.
3. For a browser journey use Chrome interactively to check a real user action and an edge
   case such as reloading. Record the outcome without private data using
   `make record-acceptance JOURNEY=movie-search`. The observation is self-reported, bound to
   HEAD and the journey. Use real services when the change crosses the API.
4. Run `make verify-change JOURNEY=movie-search`. It runs `check-changed` plus Gradle check,
   frontend lint/build, OpenAPI drift for API/web contracts and strict Chrome tests as
   applicable. Screenshots, diagnostics and any failure traces stay local under .dev.
5. Read `.dev/verification.json`. It names head, base, changed files and each check. Repeat
   after a commit, base change or dirty checkout. The local report is evidence for review.
   It does not authorize publication or merge.

## Handoff

`make check-fast` selects by deployable and always includes the matching
[architecture rules](architecture-guardrails.md). It runs lint, types and affected tests for the
frontend, formatting and unit tests for the backend, and format, lint and types for the agent.
`make check-changed` adds all frontend tests, quality ratchets, backend coverage thresholds, the
deterministic agent gate, the suite on the other side of a changed contract file and the
automation tests for changes to scripts or workflows. `make verify-feature` includes frontend
build, Chrome search and backend integration tests for selected deployables. Selection includes
untracked files and compares to the merge base with origin/HEAD. Override with
`BASE=feature/parent`.
Run additional checks for changed contracts and infrastructure per verification.md.
Use `make verify-journey JOURNEY=personal-library` or the default movie-search journey
for Google Chrome on desktop and emulated mobile. Screenshots and failure traces go to
frontend/test-results. Other journeys may require a running backend.

## Independent review

1. Run `make check-changed` and the appropriate broader gates. Commit the intended
   scope locally. Resolve any remaining untracked files before requesting review.
2. With an authenticated Codex CLI run `make review-feature BASE=origin/master`.
   Fetch the latest base first. For stacked work pass the local parent branch.
   This starts a separate ephemeral review with a read-only shell sandbox. It uses
   your Codex account and is intentionally opt-in.
3. Read the report under `.dev/reviews/<base>-<head>.md`. A successful exit means
   the report was generated. Evaluate each finding, fix confirmed regressions,
   verify and repeat after changes. Only use a report matching both revisions.
4. Summarize verified behavior, unresolved risks and decisions. Publish on request,
   then check GitHub checks for the exact PR head.

## Tool selection

Prefer scoped CLI output from git, rg, jq, gh, Gradle, Yarn, uv, Docker and kubectl.
For interactive inspection use an approved connected browser or the optional
[Playwright CLI](https://github.com/microsoft/playwright-cli). Keep the upstream skill in
user scope if desired. A local CLI example for a unique session follows. Replace the
session name per worktree and supply the actual preview URL from `make dev-status`.

```sh
playwright-cli -s=ps-ticket-123 open --browser=chrome
playwright-cli -s=ps-ticket-123 goto "$PREVIEW_URL"
playwright-cli -s=ps-ticket-123 snapshot
playwright-cli -s=ps-ticket-123 close
```

Exercise the acceptance criteria on the correct build before closing. Keep authentication
state and sensitive artifacts out of Git. Store repeatable journeys under `frontend/e2e/`
and use the Yarn commands in [verification](verification.md). On a browser ticket,
`make record-acceptance` still records an actual walkthrough for the current commit.
Prefer a targeted snapshot or one failure trace over full logs.
Use Context7 for library documentation per AGENTS.md. Use the GitHub connector for
review context when CLI access is unavailable. Keep account tokens and machine-specific
MCP configuration outside the repository.

## Chrome and React diagnostics

Install once per developer machine with
`npm install --global chrome-devtools-mcp@1.17.0`.
The Chrome package supplies the CLI. It starts an isolated temporary daemon for each
profile, without registering an MCP server. Run `make doctor` to check the binaries.

- `make react-doctor` scans the frontend in advisory mode. Scoring, telemetry and
  dependency reputation checks are disabled. Inspect `.dev/react-doctor.json` for the
  full baseline. For changed files run
  `yarn --cwd frontend react-doctor --scope changed --base origin/master --include-untracked --no-telemetry --no-supply-chain --blocking none`.
- `make browser-check` runs the default movie search in Google Chrome. It fails on
  unhandled exceptions, application console errors, HTTP 5xx and failed requests
  except cancelled loads. HTTP error messages from Chrome are handled by the
  network listener so expected anonymous 401s are allowed. Set JOURNEY to another
  standard spec only if it does not deliberately simulate failures.
- Standard E2E specs import test from `./browser-test`. Regular `make verify-journey`
  records issues without enforcing strict mode. Each run replaces frontend/test-results.
  Keep local diagnostics, screenshots and traces private.
- `make browser-profile` starts a temporary Vite fixture server and profiles one reload
  of the Nightcrawler search. Run it separately from browser tests in the same tree.
  Consult `.dev/performance/summary.json` first, then insights.md or trace.json.gz.
  React spans use development-only User Timing annotations. Nested measurements
  overlap. Compare repeated runs under similar conditions. These are local developer
  measurements, not production web vitals.
- `make diagnose` reads the latest saved results without starting browsers or scans.
  Reports can originate from different runs.

## Frontend quality ratchets

After updating a pre-existing workspace run `yarn --cwd frontend install --frozen-lockfile`.
The project pins React Doctor, Knip and dependency-cruiser in the Yarn lockfile.
Keep the direct playwright-core peer aligned with @playwright/test when upgrading.

Run `make quality-check` from the root. The same check runs in the frontend PR job
and during `make check-changed` for frontend changes. Read the matching report under
`.dev/` to locate a finding.

| Report | What an entry identifies |
| --- | --- |
| react-doctor.json | Rule, file and diagnostic fingerprint |
| knip.json | Unused file, export, type, enum member or dependency |
| depcruise.json | Forbidden import or directed runtime cycle |

Shared code must stay independent of features and app wiring. Features may import
other features through their top-level index.ts. Runtime cycle checks exclude type-only
cycles. Knip includes the voice previews, brand tooling and browser tests as entry
points. The generated client is excluded. CSS loads both font packages directly.
Review unused exports for external callers before removing them.

Fix each new finding. After removing an old finding run `make quality-prune` and
review the deletions in `frontend/quality-baseline.txt`. Commit those deletions with
the fix. Prune rejects new findings before writing. CI also compares the inventory
to the target revision via QUALITY_BASE once that revision contains the baseline.
The initial inventory requires manual review. A file move can change the identity
of an existing finding, so resolve it before moving the code.
