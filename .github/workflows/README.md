# CI/CD Workflows

The repository has three independently verified deployables: the Spring Boot backend, React
frontend, and Python Movie Concierge. Production infrastructure is reconciled from Git by Argo CD.

## Continuous integration

The `branch-name` job checks pull-request source branches: use `feature/<kebab-case-name>` for
features and planned improvements, or `bugfix/<kebab-case-name>` for fixes. The CD workflow's
`release/v<major>.<minor>.<patch>-deployment` branches and `dependabot/*` branches authored by
`dependabot[bot]` are exceptions. Merge queue and manual
runs skip this check because they do not have a pull-request source branch.

Add `branch-name` as a required status check in the protection rule or ruleset for `master` to
block merges with invalid branch names. CI reports violations but does not prevent local branch
creation; `AGENTS.md` instructs coding agents to choose the correct prefix before creating branches.

Dependabot security updates are grouped per deployable/package ecosystem in
[`../dependabot.yml`](../dependabot.yml). Version-only update PRs for application dependencies are disabled with
`open-pull-requests-limit: 0`; this does not disable security update PRs. Security updates must
remain enabled in GitHub repository settings. These PRs run the same CI gates and require a merge;
the configuration does not enable automatic merging or release new application images. GitHub Actions
version updates have a separate limit of five grouped PRs so reviewed updates keep the release
workflow's full commit SHA pins current. Readable comments identify the pinned upstream versions.

Every pull request targeting `master`, every merged `master` commit, and a deliberate manual run
starts separate jobs for:

- Java 25 backend architecture gate, build, behavior/module/integration tests, JaCoCo, compiler
  checks, and dependency safety. `architectureTest` runs first and is also required by Gradle `check`.
- React client generation, linting, tests, strict TypeScript, and production build.
- Python 3.14 locked dependency sync, Ruff, Pyright, architecture contracts, deterministic tests and
  evals, non-root image build, and container smoke test without provider credentials.
- The [architecture guard](../../docs/agents/architecture-guardrails.md), ticket automation tests,
  home-cluster manifest contracts, pinned observability Helm rendering, Alloy validation, and
  Kubernetes schema validation.

## Playwright regression suite

[E2E - Isolated Chromium](e2e.yaml) runs on Tuesdays at 04:17 UTC on the default branch.
Use **Actions → E2E - Isolated Chromium → Run workflow** to select a branch and run both
projects or just `desktop-chromium` or `mobile-chromium`. Pull requests keep the fast fixture
search check. The weekly job has a 45-minute limit and a separate 18-minute browser timeout.
The full suite pins Ubuntu 24.04 because Playwright 1.59.1 cannot install bundled Chromium
on Ubuntu 26.04. Recheck the runner and browser cache key when upgrading Playwright.

The workflow uses the [same isolated services and commands as local development](../../docs/agents/workspaces.md#full-playwright-regression).
The seeded catalog journey exercises Vite, Spring, OpenSearch and persisted movie details.
The test launcher supplies deterministic embeddings so a fresh index needs no model download.
Use a separate development stack with real embeddings to assess ranking quality.
The remaining browser scenarios use controlled responses for features such as authentication,
media and Concierge conversations. Voice tests use synthetic audio. Live model providers and
production data are outside this suite. The Python agent has separate contract and smoke tests.

The repository owner (NiklasTiede) triages failed runs. Check the first failing stage, reproduce
the affected project locally and verify the fix with both projects on the same revision.
Missing projects, skips, retries that hide failures and unexpected browser errors fail the check.
The seven-day `e2e-summary` artifact contains stage outcomes and numeric test counts.
Keep traces, screenshots, API payloads, full Playwright reports and service logs local.

## Container vulnerability scans

Every backend, frontend and Movie Concierge image built in CI is scanned with Grype before
exporting the verified image artifact. Manual CD builds use the same local composite action before
publication. Automatic CD promotes the already-scanned artifacts without rebuilding them.

The `Security - Production container images` workflow rescans the three production app images every
three UTC days. Its daily 04:17 UTC cron tick uses an epoch-day modulo-three gate, preserving the
interval across month/year boundaries; off days skip the scan jobs. GitHub's scheduler is best effort.
Merging app image-reference or scanner configuration changes also triggers a scan immediately.
Scanner PRs exercise the production scan path, and **Actions → Security - Production container
images → Run workflow** provides an on-demand scan without waiting for the scheduled day.

Production targets come from `backend.yaml`, `frontend.yaml` and `agent.yaml` under
`infrastructure/clusters/home/apps`. The selector requires the service's version tag and immutable
SHA-256 digest, then reads the image directly from Docker Hub without running it. This checks the
GitOps desired production versions; it does not query the live cluster or prove Argo CD has finished
deploying them. Infrastructure and seed images are outside this app-image scan scope.

Grype findings are available under **Actions → workflow run → Artifacts** for 14 days.
Build reports use `container-build-{backend,frontend,agent}` and production reports use
`container-production-{backend,frontend,agent}`. The reports are SARIF files. This applies
to PRs, including forks, and to push, scheduled, and manual runs. No registry secret is needed.

The scanner covers supported OS and application packages in the final runtime image. It reports all
severities and findings without a published fix; a finding is a triage candidate, not proof of an
exploitable application path. Findings alone do not fail the build or update/deploy anything.
Scanner, vulnerability database update, registry and artifact upload errors still fail visibly. The action
refreshes its vulnerability database on every run, even when the database cache is restored.

External scan/report actions are pinned to full commit SHAs, with Grype pinned separately in
`.github/actions/container-scan/action.yml`. Dependabot tracks the action pins; scanner version bumps
need a reviewed change to that file. `make verify-release-workflows` checks scan wiring and the
production selector's cadence and digest validation.

See the upstream [Grype documentation](https://github.com/anchore/grype) and
[scan action](https://github.com/anchore/scan-action).

## Version-gated application releases

`VERSION` is the shared backend/frontend/agent release version. A semantic-version change on
`master`, or a deliberate manual CD dispatch, performs the release:

1. Re-run backend, frontend, agent, and GitOps validation.
2. Build Linux AMD64 images for all three deployables.
3. Push `v<VERSION>` and `latest` tags to Docker Hub.
4. Resolve immutable image digests.
5. Update only `backend.yaml`, `frontend.yaml`, and `agent.yaml` in the home-cluster GitOps tree.
6. Strictly verify that all three manifests use the requested release version and immutable digest.
7. Commit the digest update to `release/v<VERSION>-deployment` and create the annotated release tag.
8. Open a deployment pull request instead of pushing directly to protected `master`.
9. Approve the bot-created PR's CI run, review the three digest changes, and merge it.
10. Let Argo CD reconcile the cluster from the merged Git state.

Pull-request CI permits manifests to keep referencing the last released digests while `VERSION`
prepares the next release. The strict version match is enabled only inside CD after the new images
exist, preventing Argo CD from attempting to pull a not-yet-published tag.

The repository must allow GitHub Actions to create pull requests under **Settings → Actions →
General → Workflow permissions**. Pull-request CI created with the repository `GITHUB_TOKEN` needs
one manual approval from a user with write access. No personal access token or protected-branch
bypass is required.

The workflow defaults to `contents: read`. Only the release job receives `actions: read` (verified
image artifact downloads), `contents: write` (deployment branch and release tag),
`pull-requests: write` (deployment PR).
Checkout uses `persist-credentials: false`; the two Git
push steps supply a transient credential helper through process environment only. Build and
validation steps therefore have no persisted checkout credentials. The release job still has
write-capable `GITHUB_TOKEN` permissions, and Docker publishing still uses the existing
`DOCKERHUB_TOKEN`; this change does not create a new restricted publishing identity.

Provider and MCP credentials are not available to GitHub Actions. The agent build and deterministic
verification path requires neither an OpenAI key nor a running Java service.

Infrastructure-only changes under `infrastructure/clusters/home` do not require a `VERSION` bump or
new application images. After pull-request CI and review, a merge to `master` lets Argo CD reconcile
those manifests directly.

Movie seed images are independent data releases. Their Argo CD Application has automated sync
disabled, so normal releases never reseed PostgreSQL or RustFS.

## Production topology

There is one production application namespace plus dedicated `databases`, `observability`,
`argocd`, and supporting system namespaces. There is no duplicated canary database environment.
See the [k3s guide](../../infrastructure/kubernetes/README.md) for GitOps details and the
[operations runbook](../../docs/operations.md) for URLs, private access, and incident handling.

## Popcorn Society image repositories

New app releases publish `popcorn-society-backend`, `popcorn-society-frontend` and
`popcorn-society-agent` under the configured Docker Hub account. Prepare public repositories and
token push permissions before the first renamed release. The checked-in 1.6.1 image references
remain under their existing repositories until replacement images have been published.

`scripts/update-release-manifests.py` validates all three digests and source references before
editing manifests. The generated deployment PR pins the new images and switches runtime env keys
and backend telemetry identities together. It accepts both legacy and renamed source image refs,
so subsequent releases follow the same path. Namespace, services, PVCs and secrets stay stable.
`make verify-release-workflows` includes updater tests; strict production verification with
`EXPECTED_APP_VERSION` requires the new repositories and environment keys.
