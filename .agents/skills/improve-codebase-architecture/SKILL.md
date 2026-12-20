---
name: improve-codebase-architecture
description: Identify evidence-backed refactoring opportunities in Popcorn Society and design focused improvements. Use when the user asks to improve architecture, reduce coupling, or make code easier to understand and test. Use architecture-guardian for drift audits.
---

# Improve Popcorn Society architecture

Start with the user's scope, repository-root AGENTS.md and the applicable decisions in
docs/adr/. Read agent/AGENTS.md for the Python deployable and docs/design.md for UI changes.
For discovery, return findings only. Work directly unless the user requests delegation.

Follow one real behavior from the caller to its tests and identify the smallest boundary
that can hide complexity. Cite paths and symbols. Compare one local change with keeping
the current design. Check compatibility, error mapping, data ownership, side effects
and how much a caller must know. Avoid introducing a layer solely to forward calls.

- For Spring modules, check named API dependencies and internal package visibility.
  Preserve the Spring Modulith architecture tests and ProblemDetail contract.
- For Movie Concierge, verify the Java-owned behavior through the MCP boundary.
  Keep the Python policy independent of HTTP, persistence and the provider.
- For React, keep feature state local and protect the shared API wrapper and generated
  client boundary. Check the OpenAPI contract with all consumers before changing it.
- For persistence and search changes, trace the authoritative record, index projection
  and failure recovery. Preserve Flyway history and existing regression coverage.

For a requested refactor, characterize existing behavior first. Test through the public
contract and verify concrete adapters separately. Follow docs/agents/verification.md.
Report the affected contracts, the risks, checks actually run and any open decision.
Update an ADR only when the task includes a durable architecture decision.
