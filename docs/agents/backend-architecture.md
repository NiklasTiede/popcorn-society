# Backend boundaries and how to test them

Follow [ADR 0002](../adr/0002-backend-consistency-and-module-contracts.md) when a change crosses
module boundaries. `BackendOwnershipGuideTest` compares the transaction, controller and
SQL tables below to the bytecode and the migrations, so update the affected row in the same change.
The [verification matrix](verification.md#backend-checks)
lists the full build commands.

## Choose the test by the failure it should catch

| Change | Evidence to add | Fastest relevant check |
| --- | --- | --- |
| Domain decision or calculation | A behavior test with the failing input and a neighboring valid case | `./gradlew test` |
| Dependency, annotation or exported contract | A compiled violation and a valid example in `BackendArchitectureRulesTest`. Run the same rule on production classes in `ModulithArchitectureTest` | `./gradlew architectureTest` |
| Transaction, lock or cross-module call | Exercise the Spring bean through its proxy. Test failure and rollback without wrapping the test in another transaction | `./gradlew integrationTest --tests '*EngagementModuleIntegrationTest'` for personal actions |
| New table or SQL on another table | Name the owner under [SQL ownership](#sql-ownership). The scan of compiled SQL needs no database | `./gradlew architectureTest` |
| New query on a sensitive path | Exercise the real query under the table owner's restricted test role. Include a denied foreign-table control | `./gradlew integrationTest --tests '*EngagementSqlOwnershipIntegrationTest'` for ratings and watchlists |
| Concurrent updates or deletion across modules | Check committed state with real collaborating modules and independent transactions | `./gradlew integrationTest --tests '*RatingConsistencyIntegrationTest'` for rating aggregates |

Run the appropriate integration tests explicitly when changing persistence or transaction behavior.
For ordinary Java changes, `make check-changed` runs formatting, the fast tests, architecture rules
and coverage thresholds only. It adds the OpenAPI contract test for `api` and `web` types and the whole suite for migrations.
The full backend build includes the integration suite.

## Transaction ownership

`BackendArchitectureRules.transactionBoundaries` restricts Spring and Jakarta `@Transactional`
(including composed annotations), Spring transaction operations and managers, and Jakarta user
transactions and managers to `<module>.internal..`. Public contracts describe the consistency
promise. Implementations select propagation. The rule examines compiled dependencies and cannot
prove proxy interception, self-invocation behavior, or rollback.

| Module | Types declaring transactions or using a transaction template |
| --- | --- |
| Account | `AccountIdentities`, `AccountImages`, `AccountManagement`, `AccountRoles` |
| Catalog | `MovieCatalog`, `PersistentMovieDiscoveryThemeEmbeddings`, `MovieSearchReindexJobs`, `MovieSearchReindexRetention`, `MovieSearchReindexWorker`, `MovieSearchProjectionTaskHandler`, `MovieSearchProjectionTasks`, `MovieSearchProjectionWork` |
| Engagement | `AssistantActionReceipts`, `AssistantRatingActions`, `AssistantWatchlists`, `RatingPreferences`, `Ratings`, `Watchlist`, `RatingAccountLock`, `WatchlistAccountLock` |
| Identity | `IdentityAccess`, `VerificationTokenCleanupScheduler`, `AccountUserDetails`, `SecurityAuditEventCleanupScheduler`, `SocialAccountProvisioningService`, `PasskeyManagementService` |
| Media | `MediaCleanup`, `MediaFiles`, `MediaTokenLocks`, `MediaWork` |
| Notification | `NotificationDelivery`, `NotificationOutbox`, `NotificationRetention` |
| Recommendation | `DiscoveryEventRetention`, `DiscoveryEvents` |
| Assistant and Shared | None |

- `MANDATORY` keeps lock acquisition, receipts, projection work, outbox writes and lifecycle
  updates inside the caller's transaction. This covers both Engagement account locks,
  `AssistantActionReceipts.execute`, `Ratings.removeAccountRatings`, the transactional operations
  on `MovieSearchProjectionWork`, `MediaTokenLocks`, `MediaWork` and `NotificationOutbox`.
- `REQUIRES_NEW` isolates `MediaWork.registerUpload`, `MediaCleanup.process` and
  `NotificationDelivery.process`. `MovieSearchReindexWorker` uses a new transaction per step via
  `TransactionTemplate`. `MediaFiles` uses the default template propagation to attach an upload
  after registration.
- Other annotated entry points use default propagation, including read-only queries and timed
  retention operations. Framework-supplied repository transactions are outside this inventory.

## HTTP adapters

Spring controllers, including `@RestController`, belong in `<module>.web..`. Web code uses API
contracts. ArchUnit checks direct bytecode dependencies on internal types even within the same
module. Existing repository, persistence, external storage and Modulith checks still apply.

| Controller | Service dependencies | Reason for any direct internal access |
| --- | --- | --- |
| `AccountController` | `AccountService`, `RoleService` | — |
| `AccountEngagementController` | `AccountIdentityService`, `AccountActivityService`, `AccountLibraryService` | — |
| `MovieController` | `MovieService` | — |
| `SearchController` | `MovieSearch`, `MovieSearchReindexJobs` | Admin reindex operations use the local job service and map `MovieSearchReindexAlreadyRunningException` to HTTP 409 |
| `CommentController` | `CommentService` | — |
| `RatingController` | `RatingService` | — |
| `WatchedMovieController` | `WatchedMovieService` | — |
| `AuthenticationController` | `AuthenticationService`, Spring `AuthenticationManager` and `SecurityContextRepository` | — |
| `ConciergeDelegationController` | `SessionConciergeDelegation` | Issuing a delegation needs the current servlet session |
| `PasskeyManagementController` | `PasskeyManagementService` | Credential management stays local to Identity |
| `FileStorageController` | `MediaService` | The upload interface accepts `MultipartFile`, which stays out of public APIs |
| `RecommendationController` | `RecommendationService`, `HomeFeedService`, `DiscoveryEventService`, `TonightModeService`, `WatchlistTonightService` | — |
| `FrontendTelemetryController` | `FrontendTelemetryMetrics` | The telemetry endpoint records local technical metrics |

`ModulithArchitectureTest.LOCAL_WEB_ACCESS` lists those six exact source and target pairs.
Implementations never depend on `web`, and every module type belongs in `api`, `web` or `internal`.
Retire a pair when its dependency disappears. A new exception requires an explicit local pair
and rationale. Cross-module access still goes through named interfaces.

## SQL ownership

| Owner | Tables |
| --- | --- |
| Account | `account`, `account_roles`, `role`, `local_credential`, `account_identity_provider` |
| Catalog | `movie`, `movie_discovery_theme_embedding`, `movie_projection_work`, `movie_search_reindex_job` |
| Engagement | `rating`, `watched_movie`, `comment`, `engagement_action_receipt` |
| Identity | `verification_token`, `security_audit_event`, `user_entities`, `user_credentials` |
| Media | `media_object_work`, `media_retired_token` |
| Notification | `notification_delivery` |
| Recommendation | `discovery_event` |
| Assistant and Shared | No domain tables |
| Infrastructure | Spring Session owns `spring_session` and `spring_session_attributes`, the scheduler owns `scheduled_tasks`, Flyway owns `flyway_schema_history` |

There is no general exception for cross-module application queries. Engagement calls
`catalog::reference` for movies and `catalog::ratings` for aggregate deltas. Catalog executes the
native update on `movie`. Account calls `engagement::lifecycle` before deletion. Foreign keys and
cascades enforce database integrity. V20 binds passkeys to `account.username` this way, because
Spring Security resolves a passkey by username alone. Identity's `SessionReferences` reads
`spring_session` to translate between session IDs and internal session keys; it never writes there.
Flyway V13 reconciled historical aggregates across the two owners. Migration SQL and fixture loading run separately from application calls.

`EngagementSqlOwnershipIntegrationTest` seeds the PostgreSQL test container, creates a
`NOLOGIN` role and uses [SET LOCAL ROLE](https://www.postgresql.org/docs/18/sql-set-role.html)
inside each rolled-back test transaction. JDBC and JPA both verify the effective role. The test
grants writes on `rating` and `watched_movie` plus reads and inserts on `engagement_action_receipt`.
It flushes real writes, replays requests, removes entries and verifies the Catalog contract.
A direct Account read and Catalog update must both fail with
[SQLSTATE 42501](https://www.postgresql.org/docs/18/errcodes-appendix.html).

`BackendOwnershipGuideTest` reads SQL from the constant pool of every production class and rejects
tables of another owner. List a reviewed exception with its reason in `REVIEWED_FOREIGN_TABLES`.
The scan cannot see statements assembled from fragments at runtime. The restricted role covers
executed SQL, including dynamically generated queries, on that transaction's connection. Other branches, connections, new transactions, privileged functions, migrations
and production grants remain outside the check. Add a focused scenario for each new sensitive
path. Use a separate test without an outer transaction for commit and rollback behavior.
