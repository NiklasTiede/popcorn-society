# Feature specifications

For a change spanning modules create `changes/<slug>/proposal.md` (problem,
impact and exclusions), `design.md` (contracts, data, privacy, rollout and
alternatives), `tasks.md` (ordered GitHub issues and verification) and
`specs/<capability>/spec.md` for each affected capability. Use the following
format for each addition. Preserve existing scenarios for modified requirements.

```markdown
## ADDED Requirements
### Requirement: Shortlist visibility
A private shortlist SHALL be visible only to its owner.
#### Scenario: Another user requests the shortlist
- **WHEN** a different account requests it
- **THEN** no saved titles are disclosed
```

After implementation and approval, reconcile the affected requirements into
`specs/<capability>/spec.md` and archive the change. Small isolated fixes can
stay in GitHub Issues. The example is illustrative.
