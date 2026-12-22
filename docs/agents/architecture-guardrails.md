# Architecture guardrails

Coding agents optimize for passing checks. These rules make structural erosion fail a check, so that
features and fixes keep their shape over many small changes. Run `make check-architecture` for all of
them. `make check-fast` runs the ones that match your edits.

## What catches what

| Erosion | Rule | Where |
| --- | --- | --- |
| Module reaches into another module | Modulith verification, `moduleInternals` | `ModulithArchitectureTest`, `BackendArchitectureRules` |
| Type outside `api`, `web` and `internal`, where layer rules cannot see it | `layerPlacement` | `BackendArchitectureRules` |
| Implementation depends on its HTTP adapter | `internalIndependence` | `BackendArchitectureRules` |
| Packages of one module become mutually dependent | `packageCycles` with a shrinking list | `ModulithArchitectureTest` |
| SQL on another module's table, or a table without an owner | Compiled SQL against the ownership table | `BackendOwnershipGuideTest` |
| Ownership guide describes code that no longer exists | Guide tables against bytecode and migrations | `BackendOwnershipGuideTest` |
| REST contract and frontend client differ | OpenAPI comparison | `OpenApiContractIntegrationTest` |
| Java MCP tools and the agent's strict models differ | `agent/contracts/java-mcp-tools.json`, checked on both sides | `McpProtocolContractTest`, `test_java_tool_contract.py` |
| Feature depends on one more feature | `featureDependencies` | `frontendArchitecture.test.ts` |
| Model, API or hook code imports UI | `layersAbove` | `frontendArchitecture.test.ts` |
| New cycle, dead export or React finding | Shrinking baseline | `make quality-check` |
| Agent module without a layer, or a framework in the Concierge Module | Exhaustive import layers, standard library and Pydantic only | `agent/pyproject.toml`, `test_architecture.py` |
| Applied migration edited, renumbered or colliding | Diff rule | `scripts/architecture_guard.py` |
| Test disabled or focused | Diff rule. Name an issue such as `#123` on the line to quarantine a test | `scripts/architecture_guard.py` |
| Suppression without a reason | Diff rule | `scripts/architecture_guard.py` |
| File above 500 lines grows by more than 20 lines in one change | Diff rule | `scripts/architecture_guard.py` |

Diff rules judge only what a change adds. Existing code stays valid until someone extends it.

## When a rule fails

1. Read the message. It names the type, file or edge and usually the intended alternative.
2. Move the code: call the owner's named interface, pass data in from the page, extract a module.
3. If the design should change, ask for approval first. Then edit the rule or its exception with the
   reason next to it. The guard prints every policy file a change touches, as a warning in CI.
4. Remove an exception or baseline entry as soon as it is unused. The lists are compared exactly.

Do not disable a test, widen a pattern or raise a limit to get past a failure.

## Adding a rule

Add one only for erosion that happened or that a deliberate violation proves possible. Prove the
rule with a failing fixture: `architecturefixtures` for Java, a table case in
`frontendArchitecture.test.ts`, a modified schema in the agent suite or a constructed change in
`test_architecture_guard.py`. A rule without a violation may silently match nothing.

## Limits

- The SQL scan reads complete statements from compiled constants. Statements built from fragments at
  runtime need a test with a restricted role.
- The MCP comparison covers names, types, required fields and enumerations. Value constraints such as
  lengths and patterns stay in the runtime models and their own tests.
- Pull requests may merge without being up to date with master. Two of them can then introduce the
  same migration version. The next run of the guard reports the collision.
