# Popcorn Society product desk

Open **Product** in Orca. Use Product Lead for a new idea, Product Research
for evidence, and Backlog Refinement for a technical breakdown. Use the
`popcorn-product` skill in each chat. The Lead owns the durable notes.
Research and Refinement supply recommendations. Start with the user's problem.

[Discovery workflow and memory](discovery.md) · [Compare two ideas](experiments/watchlist/vergleich.md) · [Watchlist pilot](experiments/watchlist/results.md)

[Vision](vision.md) · [Principles](principles.md) · [User hypotheses](personas.md) ·
[Roadmap](roadmap.md) · [Decision log](decisions/README.md) · [Ticket](ticket.md)

[GitHub Project](https://github.com/users/NiklasTiede/projects/4/views/1)
tracks progress. Product documentation records rationale. GitHub Issues hold
the implementable slice and acceptance tests.

| Stage | Exit condition |
| --- | --- |
| Ideas | A user and a problem are identified |
| Discovery | Evidence and uncertainties are recorded |
| Specification | Success, failure and scope are agreed |
| Backlog | Issue drafted, dependencies and verification known |
| Ready | Owner approves the individual ticket and its paths |
| In Progress | Coordinator reserves one workspace |
| AI Review | Commit-specific tests passed and independent review started |
| Human Review | Review and correction evidence inspected, or decision needed |
| Done | PR merged and closing issue confirmed |

Board movement is manual. The dispatcher reads GitHub issue labels. Keep
`agent-ready` off drafts and blocked tickets. Add it last, only after explicit
approval. Remove it on assignment. The coordinator handles development.
