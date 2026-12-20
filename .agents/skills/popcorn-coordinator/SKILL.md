---
name: popcorn-coordinator
description: Coordinate Popcorn Society feature workspaces in Orca when the user requests parallel development, a status report or review triage.
---

Use `make coordinator-status` for a quick overview when the monitor is installed.
Run `make queue` for the three numbered GitHub ticket slots. Run `make board` in the
coordinator workspace. Use the lifecycle and CLI examples in
`docs/agents/workspaces.md`. Inspect each relevant worktree with scoped git status and
diff summaries, including untracked files. Compare stacked branches to their actual base.
Report the owner, stage, evidence and next decision in a short table.

Check `make dispatcher-preview` before manual assignment. With the timer active,
`agent-ready` plus acceptance criteria and Automatic dispatch paths opts into
automatic local implementation. Leave paths blank for manual exploration.

For requested parallel work, define a concrete acceptance check and disjoint paths per
ticket. Use the documented `--prepare` command for eligible GitHub tickets. For requested guided exploration use `--explore` instead, which starts
one interactive planning chat after setup. Use explicit
feature/ or bugfix/ branches and the current coordinator as parent.
Wait for each setup to pass doctor before launching a worker. Prefer fixture previews
and headless Chrome. Only one workspace may run the shared development backend.
For real-data tickets use the isolated runtime in docs/agents/workspaces.md.
Before recommending publication check the current commit, scoped diff and
ticket verification report. Inspect browser evidence on interactive features.
When requested, run `make review-feature BASE=<target>` on a clean committed
worktree for an independent Codex review. Read the resulting report, verify each
finding and rerun affected checks. A generated report is not merge approval. Verify failing checks and overlapping
changes before proposing integration. Ask before publishing anything externally.

Route planning to Product using docs/product/README.md. For dispatched tickets
inspect the ai-review check and the matching report before handoff. After two
corrections escalate outstanding findings to the user. Never auto-approve a PR.

For product work start with the owner-approved experiment and refinement packet
in docs/product/discovery.md. A prototype or draft alone never authorizes dispatch.
