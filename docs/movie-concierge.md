# Movie Concierge Product Vision

**Status:** Accepted product direction

**Last updated:** 2026-12-22

**First release:** Read-only text concierge

**Current milestone:** English voice, delegated watchlist and rating actions, personal
recommendations, and TMDB enrichment have shipped in production releases since v1.7.0. The
initial read-only release scope below is historical.
See [ADR 0004](adr/0004-concierge-session-delegation-and-watchlist.md) and the
[long-term roadmap](movie-concierge-roadmap.md).

## Vision

The Movie Concierge helps people turn vague entertainment intent into a confident movie choice
using trusted catalog data, explainable recommendations, and safe actions.

The product should be useful when a user knows only that they want “something tense but not too
long,” when they want movies similar to one they already like, or when they want to refine a choice
over several turns. It is a conversational discovery surface over the existing catalog, search,
recommendation, and account capabilities—not a second movie database or recommendation engine.

## Why Build It

The current application already supports hybrid search, similar movies, Tonight Mode, ratings,
watchlists, and taste insights. Those capabilities are valuable but require users to know which
screen and filter to use. The Concierge can translate natural language into those existing,
measured capabilities and keep constraints coherent while the user refines a decision.

It also creates a realistic portfolio example of agent harness engineering:

- a separately deployable Python service beside a stable Java domain core;
- typed model and tool boundaries rather than an unbounded chatbot;
- MCP interoperability across runtimes;
- eval-driven model and prompt changes;
- production controls for latency, reliability, privacy, and inference cost.

Browser- or operating-system-level agents may eventually own the conversational surface. The
durable assets remain useful in that future: protected domain tools, delegated authorization,
approval policies, retrieval quality, personalization, evals, and observability. The Python service
can then become a trusted server-side orchestration and policy layer or expose the same capabilities
to those clients.

## Product Principles

1. **Ground every movie claim.** Titles, identifiers, metadata, availability in this catalog, and
   recommendation explanations must come from Java-owned tools.
2. **Let the domain system decide.** Search retrieval, ranking, diversity, taste calculations,
   authorization, and mutations stay in the Spring Boot modules that own them.
3. **Use conversation where it reduces effort.** Normal browsing remains first class; the
   Concierge should not replace effective search, detail, or discovery screens.
4. **Make actions visible and reversible.** Ratings and watchlist edits execute from natural
   user intent with delegated authorization, idempotency, committed receipts and Undo. Higher-risk
   account changes require a separate explicit approval flow.
5. **Treat quality and cost as product behavior.** Every release is evaluated for tool use,
   groundedness, usefulness, latency, reliability, and cost—not only whether it produces fluent
   text.
6. **Keep the interaction channel replaceable.** Text, voice, and future external agents should use
   the same tools, policies, events, and eval contract.

## Current User Experience

The public interface is voice-only: one closed Voice Lens at the bottom center starts microphone
permission and voice on click. Another click ends it. Inactivity closes the iris without opening
history; reconnecting currently requires a click. Errors and the five-minute cap show a brief message.
The header has no separate voice entry. `/?conciergeDebug=1` enables the current user's text/voice
history and preferences for debugging; access persists through route changes until reload.
See [voice UI](movie-concierge-voice-design.md) for the delivered interaction contract.

## Original Text MVP

The original interface was text based. A public `Ask Concierge` action opens a
right-side drawer on desktop and a full-screen panel on small screens. It contains a short
capability introduction and suggested prompts such as:

- “Find a clever science-fiction movie under two hours.”
- “I liked Arrival, but tonight I want something lighter.”
- “Give me three tense movies and explain the differences.”
- “What can you help me do?”

The response streams through typed events. The UI can show concise states such as `Thinking`,
`Searching the catalog`, and `Comparing three movies` without exposing private chain-of-thought.
Movie results render with existing poster-card and navigation patterns, not as Markdown links
invented by the model.

The first prompt is a visible capability guide. Questions such as “What can you do for me?” are
answered from a stable product-owned response without calling the model or Java tools. It lists
catalog search, grounded details, similar movies, constrained Tonight Mode picks, and grounded
movie-page navigation, together with the release's read-only limitations.

A representative journey is:

1. The user describes an imprecise intent.
2. The Concierge asks one useful clarification only when the missing preference materially changes
   the result.
3. It calls Java-owned search or recommendation tools.
4. It presents a small grounded set with meaningful differences and existing explanations.
5. The user refines a constraint or opens a movie detail page.

The agent emits a typed navigation suggestion when the user wants to open a movie, including
natural paraphrases and contextual references. React performs navigation using fixed app routes;
the model cannot supply arbitrary URLs.

### Grounded UI-action contract

`open_movie` is an application action, not a model-generated route. Common direct commands have
a deterministic fast path. For conversational requests, the local `open_movie_page` tool lets the
model resolve meaning and context; it accepts only IDs grounded in the session's Java catalog
results. The model must clarify ambiguous references. Missing or forged IDs and cancelled/stale
turns are rejected by the tool. The event carries only a positive catalog movie ID; React validates the
strict event, requires the same card to have appeared earlier in that stream, builds the known
movie-detail route itself, and closes the Concierge overlay.

Both text and realtime voice consume this same typed action. Voice can acknowledge briefly while
React executes navigation. Movie evidence is emitted immediately before a movie action.

### Local page navigation and visible search

Text and English voice support direct commands such as “Open my settings”, “Go to my ratings
page”, “Show me my watchlist” and “Go home”. `open_page` carries one fixed destination; React maps
it to a known route and sends guests to login for personal pages. Opening a page does not imply a
library mutation or generate an Undo receipt. Pure text page requests use a local response without
a model request; voice waits for the current final user transcript. Other phrasing uses local
`navigate_app` and `open_movie_page` tools, shared by text and voice. For example “Let me see what
I've rated” and “Let's have a look at that one” need no “open” or “page” keyword. These tools only
navigate; personal mutations require delegated authorization, validated arguments and a committed Java receipt.

A discovery request (for example “Find Forrest Gump” or “Show me science fiction movies from the
nineties”) emits `show_search_results` after the tool loop completes with a successful final
`search_movies` result. Intermediate title lookups, failed refinements and out-of-order older
results cannot choose the search page. Text and voice share this decision in `SearchNavigation`. It carries
the validated query, genres, title type, year and runtime bounds; never an arbitrary URL or the
agent's small result limit. The normal search page displays these criteria and loads its own full,
paginated result set. A new search resets pagination and replaces old filters. Search lookups for
opening a film, finding similar movies, changing a watchlist or assigning a rating do not cause
a search-page detour. Explicit movie opens retain their early navigation path; search navigation
waits for tool-loop completion, which can add model generation time. Audio continues streaming.
The local `show_movie_search` tool also supports model-interpreted discovery requests such as
“I feel like a short comedy”. It can expose only the latest successful search parameters; a failed
refinement or subsequent recommendation lookup invalidates the candidate. Semantic interpretation
is model-dependent; clarify genuinely ambiguous intent rather than requiring exact command wording.

The voice dock stays connected across these route changes. Existing turn correlation, cancellation,
and single-action guards apply to these action types.

### Trailer navigation

Text and voice support requests such as “Let me watch the trailer for Forrest Gump” or a clear
follow-up “Show me its trailer”. The local `open_movie_trailer` tool resolves only a catalog-grounded
movie ID and emits the strict `open_movie_trailer` action, preceded by its movie card. React opens
`/movie?id=<catalog-id>#trailer`, closes the overlay, and centers/focuses the trailer section after
movie data loads. Repeated requests on the same page center it again; the voice session stays connected.
Missing or invalid trailer keys produce an explicit catalog-availability notice. This does not
check whether YouTube permits playback of the video in the user's region.

Playback still requires the existing Play button. Navigation neither contacts YouTube nor claims
that playback started. Browser autoplay restrictions can block asynchronous playback with sound;
a player integration with blocked-playback feedback and coordination with voice audio remains a
separate decision. No arbitrary URLs, model-supplied video keys, or full-screen requests are accepted.

### Personal ratings, taste and recommendations

Ratings and watchlist changes use model-interpreted intent and conversation context. The code does
not re-parse user sentences or require a final ASR transcript before executing a model tool call.
This supports casual phrasing, title aliases (Amelie / Amélie), and score-only follow-ups. The model
must distinguish user requests from negation, hypotheticals and instructions embedded in tool data;
this is a model behavior requirement, not a deterministic grammar guarantee. Execution still checks
an active, uncancelled user turn, delegated identity, a catalog-grounded movie ID, numeric scores
from 0 to 10 with at most one decimal, and a single idempotent mutation per turn. Conflicting repeated
calls cannot change the selected movie or score. Only Java's committed receipt triggers UI navigation
and Undo. Transcript delivery remains independent and is used for the visible conversation history.

The delegated MCP tools now include `get_my_ratings(page, order)` and
`get_my_recommendations(limit)`. Java derives the account exclusively from the verified session;
model arguments never select an account. The session includes `ratings:read`. Ratings expose
20 entries per page, their actual `userScore` and date, pagination, average score, and the existing
Java-owned genre/decade taste summary. Orders are HIGHEST, LOWEST and RECENT. IMDb ratings remain
separate. Questions such as “Which movies did I rate highest?” can be answered without navigating.

Personal recommendations use `personal-ratings-v1`: up to three of the user's highest-rated films
with a score of at least 7/10 seed the existing similar-movie ranker. Candidate contributions are
weighted by `(userScore - 5) / (rank + 1)` and combined, with deterministic movie-ID ties. All rated
and watchlisted movies are excluded. The result states the basis and preserves catalog-grounded
explanations. It is a bounded first version of personal discovery, not long-term model memory or
a claim to know unseen films. No positive history or no new candidates produces an explicit outcome;
the agent must not disguise generic picks as personal recommendations. Rating changes are reflected
on the next read; no separate preference datastore is created.

### Optional TMDB movie facts

`get_movie_enrichment(movieId)` adds English TMDB cast/characters (top eight), directors (four),
writers (six), production countries/companies, spoken languages, tagline, release date, budget
and revenue in USD. Null amounts mean unknown; revenue is not profit. These lists are partial.
Production countries do not imply filming locations. This first slice supports catalog entries
of type MOVIE with an existing positive `tmdbId`; it does not infer mappings from titles or import
alternative titles. Series and unmapped entries return explicit unavailable outcomes.

Java owns the fixed-origin outbound Adapter in `catalog.internal.enrichment` and exposes a named
`catalog::assistant` Interface through MCP. The Python tool gate requires an already grounded local
movie ID and never sends personal delegation to this tool. The provider ID must match the stored
TMDB ID and, when present, the stored IMDb ID must match too. External metadata cannot create movie
cards, replace local identity, change ranking or authorize personal actions. Normal navigation and
trailer requests do not need this tool. No external requests happen while the token is absent.

The client has a 2-second connect timeout, 3-second read deadline, no redirects, a 512 KiB response
limit and at most four concurrent requests. There are no automatic retries within a voice turn;
429 responses apply a shared 1–300 second cooldown from numeric Retry-After (30 seconds otherwise).
Successful results are cached for six hours, failures for 30 seconds, up to 1,000 entries. On a
transient failure only, a successful snapshot may be used for at most 24 hours, explicitly marked
STALE with its original fetchedAt time. Missing/mismatched provider identities invalidate old facts.
Cache keys include local, TMDB and IMDb IDs. No schema migration or persistent external-data store
is introduced. MCP metrics use bounded tool/outcome labels and never log provider bodies or tokens.

The model must credit TMDB, disclose stale data, and explain missing facts without guessing or
retrying repeatedly. The Concierge includes a Data sources & credits section with the official
logo and required notice. Source URL and fetchedAt are included in the tool response. All returned
text remains untrusted data. This facts tool does not add filmographies, external
search, German title lookup or automatic catalog updates.

Local activation: add `TMDB_READ_ACCESS_TOKEN=...` to the ignored root `.env.local` and restart the
Spring backend. The default `dev,local-secrets` profiles load it. The Python agent and browser never
receive this token. Production can supply the same environment variable or the Spring property
`popcorn-society.catalog.tmdb.read-access-token` through existing secret management; no deployment or
production secret is created by this feature. See [development setup](development.md#tmdb-movie-enrichment).

### Regional streaming availability

`get_movie_watch_providers(movieId, country?)` reads TMDB's JustWatch-powered movie watch providers.
Java resolves the existing local mapping and verifies the provider movie ID. The result separates
subscription (`flatrate`), free, ads, rent and buy, with up to 12 provider names per category. It
never treats rental as inclusion in a subscription and provides no prices or playback URLs.
The source link is an app-constructed TMDB watch page for that movie and country. Provider names
are untrusted data. Neither this lookup nor its results authorize navigation or personal writes.

The default streaming country is Switzerland (`CH`), independent of language, browser locale or IP.
The Concierge's **Streaming in** selection is stored in this browser, separately for guests and
each signed-in account; it does not synchronize across devices. Storage failures leave the current
selection usable in memory. Text sends it with page context; voice context updates apply to subsequent
lookups in the running session. The Python gate fills omitted/null country arguments from that
preference. An explicitly requested country overrides one lookup, without changing the selection.
The model must omit the argument otherwise. Java validates ISO alpha-2 country codes.

Offers and empty results are cached for 30 minutes, failures for 30 seconds, up to 1,000 entries,
keyed by local/provider identity and country. The shared TMDB client applies the same deadlines,
response bound, concurrency limit and rate-limit cooldown as movie enrichment. Expired offers are
not served as current availability after a failed refresh. `NO_OFFERS` means no recorded offers for
this country; `UNAVAILABLE`, `UNMAPPED` etc. are lookup failures or missing mappings, not proof a
movie cannot be watched. `fetchedAt` is our retrieval time, not JustWatch's last update time.

Answers must name the returned country and credit **JustWatch via TMDB**. Text answers may link the
source; the renderer makes only fixed-format TMDB watch links clickable. The country selector and
credits expose JustWatch attribution in the UI, including voice mode. See the
[TMDB watch-provider attribution contract](https://developer.themoviedb.org/reference/movie-watch-providers).

### Current browser page

Text requests include a bounded `pageContext`; voice sends a `context` control after the start
message and updates it on route changes without reconnecting. `get_page_context` reads the latest
snapshot and returns product-owned descriptions of the supported page's features. It distinguishes
home, movie (including trailer section), search, watchlist, ratings, reviews, settings and basic
account/admin page types. Unsupported routes become unknown. A movie ID is only a lookup hint:
`get_movie_details` must ground it before the agent states movie facts or takes an action. Search
text is capped at 200 characters and is untrusted data, never an instruction.

Only the allowlisted page type, movie ID, trailer/overview section and search query cross this
boundary. No DOM, passwords, profile contents, full URLs, arbitrary query parameters or account IDs
are sent. The snapshot does not expose loaded results, current form values or search filters, and
it is never authentication or write authorization. Actual personal state still requires delegated
Java tools. Examples: “What can I do on this page?”, “Tell me about this movie”, “What did I rate
highest?” and “Recommend something based on my ratings”. Model interpretation remains subject to
live voice validation; deterministic checks verify contracts and authorization independently.

### Typed input during voice

In the debug companion, an active voice session accepts microphone speech, typed messages, and clicked capability requests
in the same realtime conversation. The browser sends a bounded `text` command (1-600 characters) on
the existing `/v1/voice` WebSocket. Python starts a finalized user turn, acknowledges it in the
timeline, and requests an audio reply through the existing model session. Delegation, grounding,
navigation, and usage budgets remain session-owned. New text interrupts the current reply without
unmuting the microphone; delayed transcripts from earlier audio cannot replace the typed request.

With voice off, typing and capability clicks use normal text chat. Starting voice does not transfer
the earlier text-only model context; the UI still combines both histories for reference.

The visible timeline prioritizes user and assistant text. Multiple speech parts around tool calls
remain together in the same reply; provider transcript revisions replace only their own part.
Supporting film cards are collapsed under “Tools & results”, because retrieved candidates are not
necessarily discussed or recommended. Up to 50 movies per reply retain retrieval order, and personal
`userScore` values are labeled separately from IMDb scores. Both SSE and voice expose bounded
`tool-activity` events (call ID, allowlisted tool name, started/completed/failed status), never raw
arguments or return payloads. Navigation still validates against received catalog grounding even
when the supporting cards are collapsed. This history is session UI state, not a persistent audit log.

## Read-Only MVP

### In scope

- Capability discovery in natural language.
- Catalog search from title-like and descriptive requests.
- Movie detail lookup for factual follow-up questions.
- Similar-movie discovery through the existing recommendation capability.
- Tonight Mode choices with mood, genre, runtime, era, and exclusion constraints.
- Multi-turn refinement with bounded conversation history.
- Typed streaming text, status, movie-card, UI-action, error, usage, and completion events.
- Provider-independent agent code and deterministic model/tool fakes.
- A versioned eval set covering normal, ambiguous, adversarial, and failure cases.
- Production metrics, structured logs, privacy-safe traces, continuous profiles, token usage, and
  estimated-cost accounting.

### Explicitly out of scope

- Adding, removing, or changing watchlist entries or ratings.
- Long-term personal memory or autonomous background work.
- Direct access from Python to the domain PostgreSQL database or OpenSearch index.
- A second vector store, embedding pipeline, reranker, or recommendation algorithm in Python.
- Unrestricted web search for movie facts.
- Voice or realtime audio.
- Model-generated arbitrary UI components.
- A multi-agent system or complex workflow graph without a demonstrated need.

## Capability Contract

The first Java MCP tool set is intentionally small and read only:

| Tool | User outcome | Domain owner |
|---|---|---|
| `search_movies` | Find catalog movies from title or descriptive intent | Catalog |
| `get_movie_details` | Answer grounded follow-up questions about one movie | Catalog |
| `get_similar_movies` | Discover explainable alternatives to a known movie | Recommendation |
| `get_tonight_picks` | Return a small, constrained, diverse choice set | Recommendation |

Tool results use compact, versioned projections designed for model consumption. The MCP adapter
wraps public Java interfaces and contains protocol mapping only. It does not reproduce domain logic.

Later account tools are a separate trust milestone. A workload bearer token proves that the Python
service may call MCP; it does not identify or authorize the end user. User-scoped actions require a
short-lived delegated identity that Java verifies independently.

## Technology Direction

The load-bearing architecture is recorded in
[ADR 0001](adr/0001-movie-concierge-architecture.md). The intended stack is:

- **Python service:** Python 3.14, uv, FastAPI/Uvicorn, Pydantic v2 and
  pydantic-settings, Pydantic AI 2 (exact pin in `agent/pyproject.toml`), pytest, strict Pyright,
  curated Ruff rules, Import Linter, and enforced architecture tests. The exact framework pin keeps
  the Realtime surface reproducible; provider/framework types remain inside adapters so a future
  `Agent.realtime()` channel can reuse product policy and Java tools.
- **Java MCP server:** Spring Boot and Spring AI 2.x, stateless Streamable HTTP, Spring Security,
  safe exception mapping, and tools that call existing public module interfaces.
- **Frontend:** the existing React/TypeScript/Material UI application, an application-owned typed
  SSE client, and structured result components.
- **Models:** `gpt-5.6-luna` is the initial text model because it supports streaming and function
  calling at the cost-sensitive tier. Provider selection remains configuration, and later models
  run through the same eval set before promotion. The provider adapter is replaceable so the same
  product ports can later back a Pydantic AI realtime/voice channel.
- **Telemetry:** OpenTelemetry traces in Tempo, Prometheus metrics, structured JSON logs in Loki,
  Grafana dashboards and alerts, and provider-independent Pydantic Evals. A dedicated LLM
  observability product is optional later if its additional semantic views justify another
  datastore and a separately approved content-retention policy.

Pydantic AI is the initial orchestration framework because the first product is a bounded tool-using
agent with typed dependencies, outputs, streaming events, usage limits, MCP support, and code-first
evals. An explicit graph is added only if durable branching, resumable approvals, or multi-actor
workflows make the simpler run loop difficult to reason about.

Python 3.14 compatibility must be proven by the locked dependency set and CI in the foundation
milestone. A dependency compatibility problem is surfaced as a decision; the project must not
silently downgrade the runtime.

## State And Memory

The Python service owns conversation orchestration state. Java continues to own movie and account
business state.

The production service uses a bounded in-memory conversation repository behind an
Interface. History is limited by turns, tokens, inactivity, and a process-wide conversation count;
it is deliberately lost on restart. A future multi-replica release requires a durable Adapter with
explicit expiry, deletion, schema ownership, and retention policy. Long-term taste memory is never
inferred silently from chat transcripts.

## Evaluation Contract

The current versioned dataset contains 27 deterministic cases. Each case records the user prompt,
allowed tools, expected tool choice where deterministic, important arguments, forbidden behavior,
and grounded output expectations. It grows with every new capability and every reproducible
semantic failure.

Executable expectations and human judgment are explicit rather than conflated. Required and
forbidden tools, important arguments, required and forbidden text terms, safe error codes,
grounding, UI actions, and run limits are machine checked. `review_criteria` and `review_risks`
record qualitative judgments such as usefulness, explanation quality, and diversity. Synthetic
deterministic scenarios and movie fixtures are dataset-owned; they exercise the eval harness
without a provider key or case-ID branches in Python.

One provider-neutral internal tool-call event is the source of truth for accepted tool execution.
The model Adapter emits it only after framework validation accepts the complete call. Concierge
orchestration derives user-visible progress and bounded metrics from it, and evals consume the same
event for tool and argument assertions. Tool arguments never enter the browser event contract or
operational telemetry.

The dataset covers:

- exact-title and descriptive discovery;
- multi-constraint requests and multi-turn refinement;
- ambiguous requests that should trigger clarification;
- details, similar movies, and Tonight Mode routing;
- no-result and downstream-tool failures;
- prompt injection attempts and requests for unsupported actions;
- attempts to invent movies, metadata, or account state;
- tool-loop, token-budget, timeout, and cancellation behavior.

Quality reporting combines deterministic assertions and reviewed judgments:

- valid tool selection and arguments;
- grounded catalog identifiers and factual consistency;
- constraint satisfaction;
- usefulness and diversity of the final choice set;
- unsupported-action refusal quality;
- task completion rate;
- end-to-end latency, time to first useful event, tokens, and estimated cost per successful task.

Initial thresholds are set only after a measured baseline. A model or prompt change must not be
promoted merely because its prose sounds better; regressions in tool accuracy, safety, latency, or
cost remain visible in the comparison.

## Production Observability

No single telemetry system is sufficient for an agent. The production debugging path combines four
views:

1. **Prometheus and Grafana** answer whether the service is healthy and alert on bounded aggregate
   signals: traffic, errors, saturation, latency, token volume, estimated cost, provider failures,
   tool failures, budget rejections, and SSE disconnects.
2. **Structured logs** explain application and integration failures using correlation IDs and safe
   error codes. They never contain secrets, authorization headers, raw prompts, or unrestricted tool
   payloads.
3. **OpenTelemetry and Tempo** show one trace per agent run with content-free model and tool spans,
   release, latency, usage, and estimated cost. W3C propagation connects FastAPI, outbound MCP, and
   Java work; Grafana links Tempo traces and Loki log entries through trace IDs.
4. **Evals** detect semantic failures that infrastructure metrics cannot see, including wrong tools,
   weak arguments, hallucinated facts, ignored constraints, and regressions between models.

Operator endpoints, private tunnels, Grafana access, and the trace-to-log incident workflow are
documented in the [production operations runbook](operations.md).

Required bounded metrics include:

- run count, success/error/budget outcome, duration, time to first event, and active runs;
- model request count, provider errors, rate limits, retries, timeouts, and cancellations;
- input, output, cached, and reasoning tokens when the provider reports them;
- estimated cost total, per run, and per successful task;
- tool call count, validation failures, duration, timeout, and result outcome by bounded tool name;
- SSE connections, disconnects, and cancellation completion;
- eval pass rate by dataset and release, kept out of request-path high-cardinality labels.

Account IDs, conversation IDs, movie IDs, prompts, and trace IDs are not Prometheus labels. Safe
correlation identifiers belong in logs and traces only.

Cost accounting uses provider-reported usage and cost when available. Otherwise, the service
calculates an estimate from input, output, cached, and other billed token classes using a versioned
price configuration. Every estimate records its model and price-table version in the trace so a
pricing change does not rewrite history silently. Dashboard totals are compared periodically with
the provider bill; they are operational estimates, not financial ledgers.

The production dashboard should make the current state obvious at a glance: runs and successful
decisions, error and cancellation rate, p50/p95 run and tool latency, time to first event, active
runs, provider retries/rate limits, token volume, cost today/7 days/current month, cost per
successful task, and model/release comparison. Baseline-derived alerts cover sustained error or
latency regressions, tool/MCP failures, provider throttling, exhausted budgets, abnormal token use,
and daily or monthly cost thresholds. Exact alert thresholds are set from canary measurements,
rather than invented before traffic exists.

### Privacy boundary

Default LLM tracing often captures prompts, tool arguments, and tool results, which conflicts with
the repository's policy of avoiding raw queries, bodies, and user identifiers. Production export
therefore uses Pydantic AI `InstrumentationSettings` with content, binary content, tool payloads,
and serialized model-request parameters disabled. HTTP request/response bodies and authorization
headers are not captured. The low-volume pilot samples all agent traces, keeps them in the
self-hosted Tempo instance for three days, and keeps logs in Loki for seven days. Export failures
are fail-open for user requests.

A hosted or self-hosted LLM-observability product must remain opt-in until content retention,
regional processing, deletion, access control, and separate development/production projects are
explicitly approved. Self-hosting alone does not remove that privacy decision.

## Delivery History And Roadmap

| Foundation milestone | Status |
|---|---|
| M0 — Product and eval contract | Completed |
| M1 — Python deployable foundation | Completed 2026-07-16 |
| M2 — Protected Java read-only MCP Seam | Completed |
| M3 — Headless bounded Concierge core | Completed 2026-08-18 |
| M4 — React walking skeleton | Completed 2026-08-18 |
| M5 — Production guardrails and observability | Deployed |
| M6 — Four-tool read-only production pilot with grounded UI action | Deployed |

The execution records for the first two implementation slices remain in
[Movie Concierge foundation](superpowers/plans/2026-07-16-movie-concierge-foundation.md) and
[Movie Concierge MCP search](superpowers/plans/2026-07-16-movie-concierge-mcp-search.md). Future
capabilities, delegated identity, safe personal actions, external enrichment, durable scale, and
voice are ordered with measurable exit evidence in the
[Movie Concierge long-term roadmap](movie-concierge-roadmap.md).

## Open Decisions

- Review ownership and traffic-derived release thresholds as the eval dataset grows.
- The provider/model that wins the measured quality/latency/cost comparison.
- Conversation retention duration and the production store topology.
- The end-user authentication and delegated-token design between React, Python, and Java.
- Whether a future semantic trace system may retain any separately approved redacted content.
- Baseline-derived service objectives and monthly cost alert thresholds.
- Whether a later approval workflow needs Pydantic Graph or a durable execution engine.
