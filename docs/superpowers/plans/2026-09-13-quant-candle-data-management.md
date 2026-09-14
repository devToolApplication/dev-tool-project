# Quant Candle Data Management Implementation Plan

> Contract amendment for `ARCH-02`, approved September 13, 2026. This plan is
> executable only after the contracts in the companion spec and ADR are treated
> as locked.

## Goal

Deliver the Candle Data workspace across the existing Python/FastAPI Quant
service, Node/Express Job Service, and Angular portal without rewriting either
backend or introducing cross-service database reads.

## Locked Constraints

- Quant remains a FastAPI modular monolith; Job Service remains Node/Express.
- Quant uses typed `httpx`; Job Service uses typed Axios. The bounded exception
  to the Java `FeignClient` rule is documented in the ADR. No raw bearer-token
  fallback is permitted.
- Browser -> Quant requires `aud=quant-backtest`, `azp=develop_tool_web`.
- Browser -> Job Service requires `aud=job-service`, `azp=develop_tool_web`.
- Job Service -> Quant requires `aud=quant-backtest`,
  `azp=job-service-quant-client`.
- Quant -> Job Service requires `aud=job-service`,
  `azp=quant-backtest-service`.
- Legacy `API_TOKEN`/static-token credentials are rejected before JWT
  verification on both user and internal route sets with
  `LEGACY_STATIC_TOKEN_REJECTED`.
- Quant CORS allows exactly `http://localhost:4200` and
  `https://devtool.169.58.153.62.nip.io`.
- `marketType` is persisted and exposed independently from `assetClass`.
- Quant inventory repeats `status` with OR semantics; omitted status means all.
- Inventory and candle success envelopes, decimal strings, cursor direction,
  inclusive ranges, and cursor/range matching are locked in the design.
- Dataset deletion uses a Job Service-owned atomic reservation lease with a
  bounded TTL. Quant reserves, deletes under the lease, and releases in
  success/failure cleanup.
- Internal reference and reservation JSON fields are camelCase and exact as
  specified in the design. Job Service uses stable `errorCode` values and
  requires HTTP status to equal envelope `status`.
- Dataset-job idempotency is scoped by `(ownerSubject, route, key)`, uses a
  canonical request fingerprint, and persists atomically with job creation.
- Dataset-job details are scoped by Keycloak `sub`; a mismatch returns `404`.
- The browser calls Quant directly only for inventory, candles, and delete.
  Strategy UX remains on the authenticated Job BFF; Quant's legacy strategy URI
  is internal-only and has no public unauthenticated route.
- Legacy market-data migration is an explicit operator/backfill step. The
  canonical source is `market_datasets.market_type`, with a verified v2
  identity hash before duplicate reuse.
- No production code, manifest, lockfile, or user file is changed by this
  documentation task.

## Task Graph

```text
T0 Contract lock and test fixture preparation
  -> T1 Quant auth, CORS, and public route boundary
  -> T2 Job Service auth and typed Quant client
       -> T3 Job Service dataset jobs and owner-scoped details
       -> T4 Job Service aggregate references and deletion reservations
  -> T5 Quant market-data query, marketType, and versioning
T1 + T4 + T5 -> T6 Quant deletion orchestration
T1 + T3 + T5 + T6 -> T7 Angular API/state and Candle Data page
T1 + T2 + T3 + T4 + T5 + T6 + T7 -> T8 cross-service tests and live verification
T1 + T2 + T3 + T4 + T5 + T6 + T7 -> T9 deployment prerequisites and rollout gate
T8 + T9 -> T10 final independent contract/security review
```

`T1` and `T2` can run in parallel after `T0`. `T3` follows `T2`; `T4` follows
`T2` and `T3`; `T5` follows `T1` and can run in parallel with `T2`-`T4`.
`T6` follows `T1`, `T4`, and `T5`. `T7` follows `T1`, `T3`, `T5`, and `T6`.
`T8` and `T9` preparation can run in parallel with implementation, but their
runtime/deployment execution waits for the declared dependencies. Shared route
registration and deployment files are single-owner fan-in work.

## T0 - Contract Lock and Fixture Preparation

**Owner:** `architect-agent` / `test-qa-agent`
**Write paths:** implementation test-plan artifacts only; no production paths
**Depends on:** none

Read the approved spec, this plan, `docs/note/be-note.md`, the existing Quant
and Job Service topology, and the portal auth/interceptor conventions. Record
the exact endpoint matrix:

```text
GET  /api/v1/datasets
GET  /api/v1/datasets/{datasetVersion}/candles
DELETE /api/v1/datasets/{datasetVersion}
POST /v1/quant-backtest/dataset-jobs
GET  /v1/quant-backtest/dataset-jobs/{jobRunId}
POST /internal/v1/market-data/ingestion/execute
GET  /internal/v1/quant-datasets/{datasetVersion}/references
POST /internal/v1/quant-dataset-deletion-reservations
POST /internal/v1/quant-dataset-deletion-reservations/{reservationId}/release
GET  /v1/quant-backtest/strategies
GET  /v1/quant-backtest/strategies/configs/{configId}
POST /v1/quant-backtest/strategies/validate
```

Create test fixtures for the four token claim combinations, exact CORS origins,
camelCase reservation payloads, a `READY` dataset with independent
`marketType`/`assetClass`, repeated statuses, owner subjects, terminal
downstream errors, reservation expiry, legacy `asset_class` mapping, v2
identity hashes, exact response envelopes, decimal strings, cursor directions,
and idempotency replays/mismatches. Do not add application fallback data.

**Acceptance:**

- Every endpoint has an owner, caller claims, request schema, response schema,
  error behavior, and test owner.
- No task depends on inventing a missing field or choosing a different auth
  boundary.

## T1 - Quant Auth, CORS, and Public Boundary

**Owner:** `dev-be-agent`
**Write paths:** `services/quant-backtest/app/api/**`,
`services/quant-backtest/app/config/**`, related Quant auth/contract tests
**Depends on:** `T0`

Implement JWKS JWT verification and caller classification. Public data routes
accept only the portal user contract; internal ingestion accepts only
`job-service-quant-client`. Remove the old service-token dependency and do not
retain a compatibility bearer-token path.

Configure CORS with an exact allowlist:

```text
http://localhost:4200
https://devtool.169.58.153.62.nip.io
```

The API host `https://api.169.58.153.62.nip.io` is not a browser origin and is
not an allowed origin.

Keep strategy reads outside the browser data boundary. If an existing Job BFF
strategy route is retained, keep it browser-facing with
`aud=job-service`, `azp=develop_tool_web`, and call Quant with
`aud=quant-backtest`, `azp=job-service-quant-client`. Keep Quant strategy
routes cluster-local and off public ingress; do not expose a browser-direct
Quant strategy route.

**Required tests:**

- `test_public_api_accepts_valid_user_jwt`
- `test_public_api_rejects_missing_expired_wrong_issuer_wrong_audience_jwt`
- `test_public_api_rejects_wrong_azp`
- `test_quant_user_routes_reject_api_token_before_jwt`
- `test_internal_api_accepts_job_service_quant_client`
- `test_internal_api_rejects_portal_user_and_quant_backtest_service`
- `test_quant_internal_route_rejects_static_token_before_jwt`
- `test_cors_allows_localhost_and_actual_portal_origin`
- `test_cors_rejects_api_host_wildcard_and_reflected_origin`
- strategy route test proving anonymous/user/static-token access is rejected
  and the internal BFF caller is accepted

**Acceptance:** status codes and stable error codes are `401` for missing or
invalid JWTs and `403` for a valid but unauthorized caller; no
`X-Service-Token` or `INTERNAL_SERVICE_TOKEN` path remains active.

## T2 - Job Service Auth and Typed Quant Client

**Owner:** `dev-be-agent`
**Write paths:** `services/job-service/src/modules/outbound-auth/**`,
`src/config/**`, Quant adapter tests
**Depends on:** `T0`

Use the existing `SecretRepository` and Keycloak token cache. For Quant calls,
`SECRET_REF` must resolve a typed `KEYCLOAK_CLIENT_CREDENTIALS` record named
`quant-backtest-keycloak-service-account`; unresolved references and plaintext
bearer secrets fail closed. The Axios adapter sends only
`Authorization: Bearer <token>` plus the reserved job-context headers.

Set Job Service's user resource-server audience to `job-service`. Add an
internal caller guard for Quant's `azp=quant-backtest-service` on internal
reference and reservation routes.

**Required tests:**

- typed secret resolves client credentials and returns a Bearer header
- missing secret, malformed secret, and plaintext secret are rejected
- captured Quant calls contain no `X-Service-Token`
- browser user token with `aud=job-service`, `azp=develop_tool_web` is accepted
- `test_job_user_routes_reject_api_token_before_jwt`
- `aud=quant-backtest`, wrong `azp`, and service token on user routes are
  rejected
- Quant service token with `aud=job-service`,
  `azp=quant-backtest-service` is accepted only on internal routes
- `test_job_internal_routes_reject_static_token_before_jwt`

**Acceptance:** Job Service never treats a secret code or secret value as a
bearer token and never persists an access token.

## T3 - Job Service Dataset Jobs and Owner-Scoped Details

**Owner:** `dev-be-agent`
**Write paths:** `services/job-service/src/modules/quant-backtest/**`,
`src/shared/middleware/**`, related tests and OpenAPI registration
**Depends on:** `T2`

Create the user-facing dataset-job routes:

```text
POST /v1/quant-backtest/dataset-jobs
GET  /v1/quant-backtest/dataset-jobs/{jobRunId}
```

Request fields are `mode`, `provider`, `marketType`, `instrumentIds`, optional
`start`/`end`, and optional `baseDatasetVersion`. `INCREMENTAL` requires
`baseDatasetVersion` and rejects browser `start`. Persist `ownerSubject` from
the validated Keycloak `sub`; never accept it from the request.

Build Quant command bodies with the locked existing snake_case internal command
contract, while keeping all reference/reservation payloads camelCase. Preserve
`X-Job-Run-Id`, `X-Correlation-Id`, and `Idempotency-Key`.

The detail handler filters by both `jobRunId` and `ownerSubject`. A mismatch
returns the same `404` shape as an unknown ID. A terminal Quant domain failure
is mapped under `data.downstreamError` with unchanged `code`, `message`,
`correlationId`, and `fieldErrors`.

**Required tests:**

- valid backfill creates one run and a `quant-dataset-job-` config
- incremental without `baseDatasetVersion` returns `400` field validation
- incremental with `start` returns `400`
- same `Idempotency-Key` replays the original run
- replay returns the original status/body and does not call Quant
- same key with a different canonical fingerprint returns
  `409 IDEMPOTENCY_PAYLOAD_MISMATCH`
- idempotency record, job run, and job configuration commit atomically
- key scope separates owner subject and route
- different subject receives `404` and no detail fields
- terminal Quant error remains under `data.downstreamError`
- error responses have stable `errorCode`, `data: null`, and HTTP status equal
  to envelope `status`
- browser route accepts only `aud=job-service`, `azp=develop_tool_web`
- existing strategy BFF keeps the browser JWT contract and calls Quant with the
  required M2M claims

**Acceptance:** no user can enumerate another user's dataset-job detail, and
the detail contract does not collapse a Quant domain error into a generic
message.

## T4 - Job Service Aggregate References and Atomic Deletion Reservations

**Owner:** `dev-be-agent`
**Write paths:** `services/job-service/src/modules/quant-backtest/**`,
`src/modules/job-config/**`, reservation repository/tests
**Depends on:** `T2`, `T3`

Add these internal routes, protected by
`aud=job-service`, `azp=quant-backtest-service`:

```text
GET  /internal/v1/quant-datasets/{datasetVersion}/references
POST /internal/v1/quant-dataset-deletion-reservations
POST /internal/v1/quant-dataset-deletion-reservations/{reservationId}/release
```

Use the exact payloads from the spec:

- Reference response `data` fields:
  `datasetVersion`, `referenced`, `activeJobRunIds`,
  `enabledJobConfigCodes`.
- Reserve request `data` fields: `datasetVersion`.
- Reserve response `data` fields: `reservationId`, `datasetVersion`,
  `leaseToken`, `expiresAt`.
- Release path field: `reservationId`.
- Release request `data` fields: `datasetVersion`, `leaseToken`.
- Release response `data` fields: `reservationId`, `datasetVersion`,
  `released`.

The reference route exposes aggregate data only. It never returns job bodies,
headers, owner subjects, or secrets.

Implement the Job Service-owned `quant_dataset_deletion_reservations`
collection and one `quant_dataset_access_locks` document per `datasetVersion`.
Reservation acquisition and every dataset-job creation path must update the
same access-lock document and create its own record inside one MongoDB
transaction. The lock write serializes a new dataset job against reservation
acquisition. The reservation record has a hashed lease token, `expiresAt`, a
unique active dataset key, and a TTL index. Both paths evaluate expiry
directly instead of waiting for the TTL monitor. Release is idempotent for the
matching lease token.

**Required tests:**

- aggregate reference IDs/codes include enabled configs and non-terminal runs
- reserve rejects existing references with `409`
- concurrent reserve permits one active lease only
- dataset-job creation is rejected with `409 DATASET_DELETION_RESERVED`
  while the lease is active
- expired lease is reclaimable without waiting for TTL cleanup
- invalid release token and dataset mismatch are rejected without disclosure
- invalid lease returns `409 DELETION_LEASE_INVALID`
- expired lease returns `409 DELETION_LEASE_EXPIRED`
- valid release is idempotent
- released/expired tombstone retention and TTL cleanup are verified
- reference and reservation JSON is exactly camelCase
- user token and `job-service-quant-client` are rejected on these routes

**Acceptance:** no race allows a new dataset job between reference validation
and lease creation; Job Service reads only its own database.

## T5 - Quant Market Data Query, Metadata, and Versioning

**Owner:** `dev-be-agent`
**Write paths:** `services/quant-backtest/app/application/**`,
`app/domain/market_data/**`, `app/infrastructure/mongodb/**`, Quant tests
**Depends on:** `T1`

Implement dataset inventory, candle retrieval, and deterministic versioning.
Persist `market_type` and expose it as `marketType`; preserve `asset_class` as
an independent field. Inventory filters use repeated `status` values as OR and
omit the status predicate when no status is supplied.

Implement the exact inventory/candle envelopes, item schemas, decimal-string
wire representation, cursor metadata/direction, inclusive UTC ranges, and
cursor/range mismatch behavior. Implement latest-500 ascending candle reads,
cursor pagination, and complete `1m`, `5m`, `15m`, `1h`, and `4h` aggregation
without emitting incomplete or gap-containing windows. Incremental sync creates
a new immutable child version and never mutates a `READY` parent.

Run the approved operator migration/backfill for legacy `asset_class` values;
do not infer `marketType` automatically at read time or claim startup
migration. Add and validate `versionIdentityVersion=2` and
`versionIdentityHash` before enabling the unique identity index.

**Required tests:**

- repeated status values produce OR results
- omitted status returns `PENDING`, `PROCESSING`, `READY`, and `FAILED`
- `marketType` round-trips through persistence/API and does not alter
  `assetClass`
- latest query returns exactly the newest 500 completed bars ascending
- each supported timeframe has exact OHLCV aggregation
- missing canonical minute prevents the aggregate from being emitted
- range outside coverage and non-UTC input return stable validation errors
- inventory and candle success envelopes match exactly
- candle decimals are strings and never JSON numbers
- cursor direction, inclusive bounds, cursor/range mismatch, and wrong-scope
  cursors return the specified results/errors
- identical backfill reuses a dataset
- incremental creates a child with `parentDatasetVersion`
- failed child sync leaves the `READY` parent unchanged
- legacy asset-class mapping is explicit, uppercase, and independently stored
- unmapped legacy records are quarantined
- legacy version IDs remain stable and v2 identity collisions fail before index

**Acceptance:** no endpoint or serializer maps `marketType` into `assetClass`,
and no public route inherits a legacy BFF status default.

## T6 - Quant Deletion Orchestration

**Owner:** `dev-be-agent`
**Write paths:** `services/quant-backtest/app/application/market_data/**`,
`app/application/backtest/**`, `app/infrastructure/mongodb/**`,
`app/infrastructure/job_service/**`, Quant delete tests
**Depends on:** `T1`, `T4`, `T5`

Change Quant deletion to:

1. request the Job Service reservation;
2. reject if the response is missing fields, already expired, or leaves less
   than the configured deletion safety margin;
3. check Quant-local backtest references;
4. delete `market_bars_1m` and `market_datasets` in one MongoDB transaction;
5. release the reservation in `finally` after success or failure.

Quant uses typed `httpx` and the Quant-owned
`quant-job-reference-check` Keycloak secret. Network errors, `401`, `403`,
malformed responses, and expired leases fail closed. No Job Service collection
is queried from Quant.

**Required tests:**

- reserve request uses exact camelCase field names
- referenced Job Service response maps to `409 DATASET_REFERENCED_BY_JOB`
- competing reservation maps to `409 DATASET_DELETION_IN_PROGRESS`
- Quant backtest reference maps to `409 DATASET_REFERENCED_BY_BACKTEST`
- a new Quant backtest cannot acquire the local dataset guard after deletion
  starts
- successful delete commits both collections and releases the lease
- Mongo transaction failure releases the lease and performs zero deletes
- release is attempted after every success or failure path
- expired/malformed/unavailable lease response never deletes
- only Quant-owned collections are touched

**Acceptance:** deletion has no pre-check/then-delete TOCTOU path and never
reports success after partial cleanup.

## T7 - Angular API, State, and Candle Data Page

**Owner:** `dev-fe-agent`
**Write paths:** `web/dev-tool-web/src/app/features/quant-backtest/**`,
environment/i18n/routes/menu and FE tests
**Depends on:** `T1`, `T3`, `T5`, `T6`

Use the existing auth interceptor and shared `app-*` components. Use Quant's
public base URL only for inventory, candles, and delete. Use Job Service's user
base URL only for dataset-job create/detail. No strategy read is redirected
through the Candle Data page.

The page uses Angular Signals, modern control flow, `TableConfig<T>`, ECharts,
design tokens, `vi`/`en` i18n, and mobile-first layout. It preserves real error
codes/messages, shows stale state after failed refresh, and never creates fake
rows or fallback success.

**Required tests:**

- API service uses Quant URL for the three direct endpoints
- API service uses Job Service URL only for dataset jobs
- no request contains `X-Service-Token` or service credentials
- existing strategy UX uses Job BFF with the browser JWT contract
- `marketType` maps independently from `assetClass`
- repeated status params serialize correctly
- latest request sends `limit=500` without range parameters
- timeframe/range changes reload candles
- backend error envelope remains visible with no fallback rows
- exact dataset version is required before delete
- backfill/incremental submit once with idempotency key and refresh after
  terminal success
- mobile layout remains usable at 390px

**Acceptance:** browser callers match the two user-token contracts, and the
strategy boundary remains internal/service-account protected.

## T8 - Cross-Service Contract, Chromium, and Local Live Verification

**Owner:** `test-qa-agent`
**Write paths:** existing contract/integration test paths and
`web/dev-tool-web/e2e/quant-candle-data.spec.ts`
**Depends on:** `T1`, `T2`, `T3`, `T4`, `T5`, `T6`, `T7`

Run the exact acceptance matrix:

```text
Quant:
- auth claims, CORS, repeated status OR, omitted-status all
- marketType/assetClass separation
- latest 500, cursor/range, all five timeframes, gap omission
- duplicate reuse and immutable incremental lineage
- explicit legacy market-data backfill and v2 identity index checks
- delete success, both reference conflicts, lease expiry, release cleanup

Job Service:
- user and service caller claims
- typed secret resolution and no raw-token fallback
- API_TOKEN/static-token rejection before JWT on user/internal routes
- owner-scoped detail 404
- idempotent create and incremental validation
- exact error envelope/status parity and downstreamError placement
- aggregate-only reference response
- atomic reserve/create exclusion, TTL reclaim, idempotent release
- terminal Quant error preserved under data.downstreamError

Frontend:
- direct Quant inventory/candle/delete and Job Service job calls
- no service credential or legacy token header
- real error/no fallback, delete confirmation, responsive layout
- Keycloak login and Chromium flow
```

Required commands, from each owning directory:

```powershell
uv run pytest -q
uv run ruff check app tests
uv run mypy app
npm test
npm run typecheck
npm run build
npm test -- --watch=false
npx playwright test e2e/quant-candle-data.spec.ts --project=chromium
```

For local live verification, run MongoDB, Quant, Job Service, and the portal
with real Keycloak tokens and no route mocks. Verify:

```text
health -> unauthenticated Quant health is 200
unauthenticated Quant dataset request -> 401
authenticated portal dataset request -> 200
authenticated portal candle request -> 200
referenced delete -> 409
dataset job create -> 201
owner mismatch detail -> 404
Job Service -> Quant -> terminal result with service JWT claims
Quant -> Job Service reference/reserve/release with service JWT claims
```

Capture status codes, stable error codes, IDs, and statuses only. Never print
tokens, client secrets, Mongo URIs, or Redis URLs. Audit BE logs for zero
uncaught errors and preserved correlation IDs.

## T9 - Deployment Prerequisites and Rollout Gate

**Owner:** `devops-agent`
**Write paths:** deployment/config files owned by the implementation branch;
operator Keycloak/secret records are external prerequisites
**Depends on:** `T1`, `T2`, `T3`, `T4`, `T5`, `T6`, `T7`

Before deployment, operators must complete all of the following in
`develop_tool_realm`:

1. Configure `develop_tool_web` audience mappers for both `quant-backtest` and
   `job-service`.
2. Create confidential service-account clients
   `job-service-quant-client` and `quant-backtest-service`.
3. Configure the first client with audience `quant-backtest`; configure the
   second with audience `job-service`.
4. Store the first credentials in Job Service's `secrets` collection under
   `quant-backtest-keycloak-service-account`.
5. Store the second credentials in Quant's `quant_service_secrets` collection
   under `quant-job-reference-check`.
6. Verify each service account can request a token and that the token claims
   have the exact `aud` and `azp` pair required by the receiver.
7. Keep client secrets out of ConfigMaps, manifests, `.env.example`, source,
   logs, shell history, and test output.

Required non-secret runtime settings:

```text
Quant:
KEYCLOAK_ISSUER_URI=<develop_tool_realm issuer>
KEYCLOAK_JWKS_URI=<develop_tool_realm JWKS>
KEYCLOAK_AUDIENCE=quant-backtest
KEYCLOAK_JOB_SERVICE_CLIENT_ID=job-service-quant-client
CORS_ALLOWED_ORIGINS=http://localhost:4200,https://devtool.169.58.153.62.nip.io
JOB_SERVICE_SERVICE_ACCOUNT_SECRET_CODE=quant-job-reference-check
SERVICE_ACCOUNT_SECRET_COLLECTION=quant_service_secrets

Job Service:
KEYCLOAK_AUDIENCE=job-service
QUANT_SERVICE_AUTH_SECRET_CODE=quant-backtest-keycloak-service-account
KEYCLOAK_QUANT_REFERENCE_CLIENT_ID=quant-backtest-service
DATASET_DELETION_LEASE_TTL_SECONDS=120
```

The public Quant ingress exposes only `/api/v1/**`. Internal Quant and Job
Service routes remain reachable through cluster-local service DNS and are not
published as browser endpoints. Render manifests and inspect them before
applying; reject any rendered raw token or client secret.

**Acceptance:** Keycloak provisioning, secret ownership, CORS, ingress, TTL
index, and service-account smoke checks pass before enabling the portal route.

## T10 - Independent Review and Handoff

**Owner:** `reviewer`, `api-reviewer`
**Depends on:** `T8`, `T9`

Review the implementation against the spec, ADR, and this plan. Block handoff
for any of:

- wrong audience or `azp`;
- API host in CORS;
- raw-token fallback;
- Job Service reference read outside its service;
- non-atomic reservation/job creation;
- delete without reserve/release cleanup;
- `marketType` mapped to `assetClass`;
- non-camelCase internal reservation payload;
- owner mismatch returning anything other than `404`;
- domain error moved outside `data`;
- static-token fallback or JWT verification after `API_TOKEN` detection;
- browser strategy access bypassing the Job BFF or browser service credentials;
- public unauthenticated Quant strategy route;
- HTTP status differing from envelope `status`;
- missing idempotency scope, fingerprint, atomic persistence, replay, mismatch,
  or retention rule;
- unverified automatic legacy market-data migration;
- missing exact test or deployment evidence.

## Handoff Evidence

Return the structured evidence shape from
`C:\Users\Hello\.codex\skills\autonomous-dev-workflow\contracts\task-result.md`:

```yaml
task_id: ARCH-03
agent: architect-agent
status: COMPLETE
requirements_verified:
  - legacy-static-token-rejection-before-jwt
  - strategy-route-compatibility-migration
  - exact-job-error-envelope-and-release-semantics
  - exact-inventory-candle-envelopes-and-pagination
  - atomic-idempotency-scope-fingerprint-and-retention
  - explicit-legacy-market-data-migration-source-of-truth
  - internally-consistent-t5-t6-t7-dag
  - bounded-client-exception
  - exact-cors-origins
  - four-token-caller-contracts
  - atomic-deletion-reservation
  - repeated-status-or
  - market-type-first-class
  - camel-case-internal-payloads
  - strategy-caller-boundary
  - owner-scoped-job-details
  - stable-error-envelope-under-data
  - corrected-dag-tests-and-deployment-prerequisites
files_changed:
  - docs/superpowers/specs/2026-09-13-quant-candle-data-management-design.md
  - docs/superpowers/plans/2026-09-13-quant-candle-data-management.md
  - docs/superpowers/adrs/2026-09-13-quant-candle-service-client-exception.md
workflow_evidence:
  steps:
    - id: READ_REQUIREMENTS
      status: PASS
    - id: CURRENT_SYSTEM
      status: PASS
    - id: MULTI_OPTIONS_TRADEOFF
      status: PASS
    - id: SELECT_OPTIMAL
      status: PASS
    - id: MODULE_STRUCTURE_DESIGN
      status: PASS
    - id: DESIGN_CONTRACTS
      status: PASS
    - id: RISK
      status: PASS
    - id: ADR
      status: PASS
    - id: SELF_REVIEW
      status: PASS
    - id: HANDOFF
      status: PASS
verification:
  commands:
    - git diff --check
    - git status --short
  passed:
    - only the three owned documentation paths changed
  failed: []
integration_requests: []
risks:
  - submodule update was blocked by pre-existing local changes
open_questions: []
```
