# Restore the Popcorn Society work environment

Start with a trusted, full clone of the repository. Read [workspace operations](workspaces.md)
for ticket lifecycle and isolation. On macOS use a running Orca IDE and its CLI,
Java 25, Node 24, Yarn Classic, Python 3.11+, Git, make, uv, curl, Google Chrome,
Docker with Compose, GitHub CLI and Codex. Sign into GitHub, Codex and Orca.
GitHub Projects editing requires the project scope. No credentials live here.

## Mac

1. Run `make bootstrap-check` to verify tool versions, Docker and logins.
2. Run `make bootstrap` in the main checkout. It installs locked dependencies,
   generates the API client, tests the automation, registers the project if
   necessary, sets up two separate worktrees and opens missing Codex chats.
   This can consume tokens. The Coordinator uses origin/master and Product
   uses the planning branch only if it contains unmerged work. Existing branches are
   never reset. Review any changes on these branches before setup.
3. Run `make bootstrap-layout` to inspect the resulting layout. The CLI cannot
   pin entries. Pin 00 · Popcorn Coordinator and Product manually. Keep the
   Product chat titles starting with Product Lead, Product Research and
   Backlog Refinement. The first existing Coordinator chat is reused.
   `make bootstrap-restore` repeats layout setup without redoing the main clone.
   Resolve ambiguous, renamed or hidden workspaces before retrying.
4. In the Coordinator run `make board`, `make queue` and `make dispatcher-preview`.
   The three numbered slots appear when tickets are assigned. No fake tickets
   or placeholders are created.

A restored role starts with a fresh context. Chats, pins, personal settings, local
databases, ignored files and work in progress are not backups. Push planning
changes deliberately. Never transfer .dev, tokens or pending claims between clones.

## Activate automatic assignment on one Mac

Before moving, stop the old Mac's dispatcher and monitor with
`make dispatcher-stop coordinator-stop`. Finish or reconcile outstanding tickets.
Older dispatchers only have local locks. Inspect the preview before starting
because the new timer runs immediately and can launch paid work.

Use one dedicated private GitHub repository with an initialized main branch for
all machines coordinating this project. In the Coordinator run the following,
substituting its owner and name.

```sh
git config --local popcorn.registry OWNER/PRIVATE-REPO
make coordinator-install
make dispatcher-install
make coordinator-refresh
make dispatcher-preview
```

Each ticket reservation creates a lightweight tag in that private repository,
`popcorn-dispatch/issue-N`, pointing to its main commit. GitHub rejects duplicate
creation. Automatic preparation requires a registry. Manual preparation also uses
it when configured. Preview does not write or guarantee availability. This guards
individual ticket numbers, not the global slot count or overlapping edits to
different tickets across hosts. Keep only one active dispatcher.

Claims survive failed or uncertain launches. If paused, inspect the private tag,
all machines, local worktrees, open PRs and the issue first. Keep successful
claims. Only after confirming no competing work remains, remove a stranded tag
in the registry with owner approval and use `make dispatcher-resume`. Never
bulk-clear claims. Reinstall timers after script updates or changes to tool paths.

## Windows preparation for this application

Use Ubuntu in WSL2 with the checkout under the Linux home directory, the same
Linux CLI tools, Docker Desktop WSL integration and Linux Chrome. Run
`make bootstrap` inside Ubuntu for dependency setup and tests. Local Orca layout
creation and launchd timers are macOS-only. This limitation applies to the Popcorn bootstrap and timers. Personal user-scope
skills for other native Windows projects are independent of this application. The
Linux container tests cover Python automation, not WSL host integration.

## Workspace configuration

Edit `popcorn-workspace.toml` for the setup and automation. Orca itself
reads `orca.yaml` for the per-worktree hook. Python 3.11+ is required.
The first Product role owns discovery, the last owns refinement. Existing
Product Strategy chats are recognized as the Lead. Keep stable names after
installation. Renaming a role or a branch is a migration, never a reset.
The three slot identities are stable. Lowering slots only affects new starts.
Changing ready_label changes which issues are eligible. Review the queue first.
Use make bootstrap-layout to check reality against the desired layout.
Reinstall both timers from a clean Coordinator after changing automation or
configuration. Each service takes a snapshot for safety. The Codex agent and
manual approvals are intentional invariants. See [discovery](../product/discovery.md).
