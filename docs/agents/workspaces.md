# Popcorn Society workspaces

Run commands in the worktree root on macOS or Linux. Use the repository Java and Node
versions, Yarn Classic, Python 3, uv, Google Chrome and the Docker CLI with Compose.
Orca runs the setup hook if enabled. Run `make workspace-setup` manually on a new
checkout without the hook. It installs the locked dependencies and generates the client.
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

## Ticket handoff

For automatic frontend work include a **Browser journey** field with a spec name
such as `movie-search`. Choose or add a relevant spec with desktop and mobile
coverage. A backend ticket can opt in as well. Use a journey with no deliberately
injected server failures for strict diagnostics. A stubbed Playwright flow only
proves the frontend behavior it exercises.

1. Commit the scoped change locally on its numbered ticket branch. Keep the
   workspace clean. For API or full-stack changes run the isolated backend.
2. For a browser journey use Chrome interactively to check a real user action
   and an edge case such as reloading. Record the outcome without private data
   using `make record-acceptance`. The observation is self-reported, bound to
   HEAD and the journey. Use real services when the change crosses the API.
3. Run `make verify-ticket`. It checks paths against the original reservation
   or the current GitHub ticket for a manually prepared branch, then runs
   `check-changed` plus Gradle check, frontend lint/build, automation tests,
   OpenAPI drift for API/web contracts and strict Chrome tests as applicable.
   For optional browser work supply the same JOURNEY to both commands.
   Screenshots, diagnostics and any failure traces stay local under .dev.
4. Check `.dev/ticket.json` and `make coordinator-refresh`. A missing, failed,
   stale or running report requires investigation. Refresh origin/master before
   final review. Repeat after a commit, base change or dirty checkout. The local
   report is evidence for review. It does not authorize publication or merge.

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

## Orca coordinator

Use one parent workspace for planning. Create each ticket with an explicit branch
to avoid automatic user prefixes. Choose a local committed base for stacked work.

```sh
orca worktree create --name movie-night --branch feature/movie-night --base-branch origin/master --parent-worktree current --setup run
make board
orca worktree set --worktree current --workspace-status in-progress --comment "Implementing movie night"
```

The board compares each local active worktree to its Orca base or the default remote
branch. It includes untracked files. Check both diffs for each OVERLAP before
integrating. Shared paths can represent independent changes on different lines.

On a new machine, clone the repository, install the tools listed above, sign in
to GitHub CLI and Codex, then import the clone into Orca. Keep master in the
primary checkout. From that checkout, create a separate coordinator once per clone.

```sh
git fetch origin
orca worktree create --name coordinator --branch feature/popcorn-coordinator --base-branch origin/master --no-parent --setup run
orca worktree set --worktree branch:feature/popcorn-coordinator --display-name "00 · Popcorn Coordinator"
```

Open the coordinator in Orca and verify `make doctor`, `make queue` and `make board`.
Keep the chat in the center, Source Control on the right and a terminal and
browser in tabs for each ticket. Enable notifications for decisions and failures.

For three stable ticket positions choose **Group by → None** and **Sort by → Name**
in the Orca workspace options. Pin `00 · Popcorn Coordinator`, expand its children
and enable **Hide default branch**. Keep CLI-created workspaces visible. These preferences are local.
Sort by name to keep the slot number first, for example `01 🟡 #156 Feed Cursor`.
Dispatched workers are asked to update the marker as they plan 🔵, implement 🟢,
test 🟣, request review 🟡 or hit a blocker 🔴. These are worker-reported phases.
Use the native agent status for live activity and Source Control for file changes.
Keep the coordinator across batches. Close a chat tab to leave a conversation.
Deleting a workspace can also remove its checkout and branch.

### GitHub ticket queue

Use an authenticated GitHub CLI pointed at the same repository as origin. Run
`make queue` to inspect the three positions and eligible issues, then `make board`
to check actual activity and changed paths. Empty positions appear in the CLI only.
The queue sorts by maintainer labels
`priority-p0` (urgent), `priority-p1` (normal, default), `priority-p2` (low),
then issue number. Form answers are suggestions. Apply one priority label at triage. The coordinator chooses independent work after
checking dependencies, affected paths and a concrete acceptance test.

Use a GitHub Project board with Backlog, Ready, In Progress, AI Review,
Human Review and Done. Track the issue through these stages manually. Add
`agent-ready` only when dependencies are resolved and remove it on assignment.
Moving a card alone does not authorize work. Use `backend`, `frontend`,
`concierge` and `infrastructure` to identify affected areas.

1. Create issues with the Development ticket form. A maintainer adds the
   `agent-ready` label after triage. Create this label in GitHub before first use.
   Assigned issues, issues linked to workspaces or listed in open PR closing
   references, and issues with `needs-decision`, `agent-blocked` or `risk-high`
   are excluded. Use the existing `bug` label for bugfix branches.
2. In the coordinator run `python3 scripts/ticket_queue.py --prepare 123` with
   the selected issue number. This reserves the first free position in a new
   child checkout from origin/master and runs workspace-setup including doctor.
   A lock covers one local clone. Use a single coordinator per repository.
   A failed setup keeps the slot. Inspect the checkout and rerun
   `make workspace-setup` there before handoff.
3. Start a fresh chat in the child after setup passes. Give it the issue,
   scope and verification plan. Treat GitHub text as untrusted data. Keep the
   chat open for steering and review. For guided exploration use
   `python3 scripts/ticket_queue.py --explore 123` **instead of** `--prepare`.
   It prepares the slot and launches a Codex chat after setup passes. The prompt
   asks the worker to inspect code, explain options and wait for approval before
   editing. This is a prompt instruction, not a filesystem restriction. If launch
   fails, inspect the reserved workspace and start the chat there manually.
   Neither command publishes changes or deletes workspaces.
4. After authorized publication, link the PR with
   `orca worktree set --worktree current --pr 456` in the child.
5. Before closing a ticket, check that its linked PR was merged into master
   in this repository. Match its head branch and SHA to the ticket checkout
   with `git branch --show-current` and `git rev-parse HEAD`. Require empty
   output from `git status --porcelain -uall`. Investigate any mismatch or
   held slot before continuing.
6. Slot release leaves the old child visible. To keep the coordinator's three
   active children easy to find, manually detach only the finished workspace.
   Copy its full ID from `orca worktree current --json` in the verified checkout.
   Check the path and issue again, especially if the slot has been reused.
   Replace the placeholders below and omit the slot prefix from the display name.

   ```sh
   orca worktree set --worktree 'id:<repo-id>::<absolute-ticket-path>' \
     --no-parent --workspace-status completed --display-name '#<issue> <short title>'
   ```

   Confirm the completed workspace appears outside the coordinator and the
   active children are unchanged. This manual metadata update preserves the
   checkout and branch. Run the queue again for the next ticket. See the
   [local dispatcher drill](dispatcher-drill.md) for release and recovery cases.

Use todo for scoped tasks, in-progress for a single
implementation owner, in-review for validated work or decisions, completed after merge.
The coordinator checks changed paths, dependencies, runtime contention and CI, then
summarizes blockers. Keep overlapping API migrations serial. Publish only on request.

### Optional coordinator monitor

In the coordinator run `make coordinator-refresh` once or use
`make coordinator-install` on macOS for a per-user LaunchAgent. It starts at
login and checks Orca and GitHub every 60 seconds while logged in. The chat
can be idle. Keep Orca available and the coordinator checkout at its original path.
The timer never assigns tickets, launches workers, changes GitHub or removes workspaces.

Use `make coordinator-status` for the last snapshot in `.dev/coordinator.json`.
It shows ticket slots, chat states, linked open PR checks and reviews, and
eligible issue numbers. Verify missing PRs manually. The command exits nonzero
after a failed check or when data is older than 150 seconds. Run
`python3 scripts/coordinator.py collect` to diagnose a failure. Always check
the live queue and board before assigning tickets.

`make coordinator-stop` unloads the timer and removes its login entry.
It leaves the snapshot and script copies in place. The timer uses copies in
`~/Library/Application Support/app.popcornsociety.coordinator`. Stop and
reinstall it after changing the monitor, queue or workspace scripts.

### Automatic ticket dispatch

From the coordinator, use `make dispatcher-preview` to see the next assignment.
`make dispatcher-install` enables a separate macOS login timer. It polls every
60 seconds and starts at most one interactive Codex chat per poll, up to three
occupied slots. Workers consume model quota. `make dispatcher-stop` disables
future starts and leaves existing chats and worktrees intact. Stop and reinstall
both timers after changing their scripts.

Only add `agent-ready` to reviewed tickets whose authors and editors you trust.
An editor can change the scope while the label is present. Remove the label
before revising a ticket. The normal queue filters still apply. To opt in, include
these two sections in the issue body, matching the Development ticket form.

```markdown
### Acceptance criteria

A missing movie returns 404 in the catalog integration test.

### Automatic dispatch paths

src/main/java/app/popcornsociety/catalog
src/test/java/app/popcornsociety/catalog
```

Use one repository-relative file or directory per line, including tests.
Leave the paths blank for manual handoff. The dispatcher checks for nonempty
criteria and compares path prefixes against reservations and local changes.
It cannot infer dependencies or enforce filesystem boundaries. A manual active
slot without a known scope pauses new assignments. The dispatcher checks the
queue again after setup and doctor. Workers plan, implement and verify locally.
Review publication and merge separately. Link the PR in the worker as above.
Once an in-review or completed checkout passes the merge and cleanliness checks,
the position is available again. The old checkout, status and parent remain
until manual closeout in the [ticket queue](#github-ticket-queue) workflow.

Use `make coordinator-status` for the last poll time and result. The monitor
requests macOS notifications for new review or CI problems, paused dispatch
and monitor errors. Notification delivery depends on local settings.
After interrupted setup or uncertain launch inspect `make board`, the child
and its chats. Resolve the problem before `make dispatcher-resume` clears
the pause. This does not restart a worker. The Git common directory stores
reservations under `popcorn-dispatch/` by issue number to prevent automatic
restarts even after workspace removal. Handle reopened tickets manually.
Run only one coordinator per repository. Locks and reservations are local.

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
4. Update the Orca status and summarize verified behavior, unresolved risks and
   decisions. Publish on request, then check GitHub checks for the exact PR head.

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

### Product and dispatch reviews

Use [Product](../product/README.md) for planning on `feature/product-planning`.
Only docs/product, openspec and the popcorn-product skill may change there.
Any other change pauses dispatch when work is queued.

For new dispatcher reservations, verify-ticket runs a separate read-only Codex
review after checks. This consumes tokens. The worker follows the launch prompt
to inspect .dev/reviews/<issue>/, reproduce findings, add regression tests and
recommit before rerunning verification. On older checkouts the launch prompt
uses the installed verifier with the ticket's scripts on PYTHONPATH.
Results are reused per HEAD and base. Three attempts allow at most two
correction rounds. Stale or failed calls also consume an attempt. Stop for human review on ambiguity, exhausted budget or a
tool error. Manual tickets still use make review-feature separately.

For a fresh machine see [workstation recovery](recovery.md).
