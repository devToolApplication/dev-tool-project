# ADR: Bounded Client Exception for Quant and Job Service

## Status

Accepted on September 13, 2026 for `ARCH-02`.

## Decision IDs

- `ARCH-BOUNDARY-02`: Existing FastAPI and Express boundaries remain unchanged.
- `ARCH-CONTRACT-02`: Each caller uses a receiver-specific Keycloak
  `aud`/`azp` pair.
- `ARCH-CONTRACT-03`: Dataset deletion is protected by a Job Service-owned
  atomic reservation lease.
- `ARCH-OPTIONS-02`: Three inter-service client strategies were evaluated.
- `ARCH-ADR-02`: The exception is limited to typed `httpx` and Axios clients.

## Context

The repository backend rule mandates Java `FeignClient` for Java
service-to-service REST calls. Quant is an existing Python FastAPI service and
Job Service is an existing Node/Express service. Applying the Java rule
literally would require an unapproved rewrite and would not improve the
existing runtime boundaries.

The current integration also needs to close four risks: incorrect token
audiences, API-host CORS misuse, raw-token fallback, and delete
time-of-check/time-of-use races.

## Options and Trade-offs

| Option | Pros | Cons | Complexity | Performance/scalability | Maintainability |
| --- | --- | --- | --- | --- | --- |
| A. Rewrite Quant and Job Service to Java + FeignClient | Uniform repository rule; one client standard | Large rewrite, migration risk, no product value, delays delivery | Very high | New runtime overhead and migration capacity required | Two rewrites and duplicated operational risk |
| B. Keep services and use typed `httpx`/Axios with Keycloak M2M | Smallest change; matches installed stacks; explicit DTOs; preserves ownership | Two client libraries and two local auth adapters | Low | Existing async HTTP behavior; scales with current services | Clear bounded exception; adapters remain locally testable |
| C. Keep services but use generic raw HTTP/token forwarding | Fast initial patch | Raw token leakage, weak contracts, unclear caller identity, unsafe retries | Low initially | No meaningful gain; failures are harder to diagnose | High long-term cost and prohibited fallback behavior |

## Decision

Select **Option B**. The exception is bounded to this existing Quant/Job Service
integration:

- Quant uses typed `httpx.AsyncClient` adapters.
- Job Service uses typed Axios adapters.
- Both resolve Keycloak client-credentials from the caller service's own
  database-backed secret record.
- Both use explicit request/response DTOs and stable error mapping.
- No `FeignClient`, Java rewrite, new service, or stack change is introduced.

Reject Option A because the user-approved scope explicitly preserves the
existing services. Reject Option C because raw token forwarding and fallback
would violate the security and contract requirements.

## Deletion Reservation Options

| Option | Pros | Cons | Complexity | Performance/scalability | Maintainability |
| --- | --- | --- | --- | --- | --- |
| D. Reference pre-check, then Quant delete | Smallest apparent change | TOCTOU race permits a Job Service reference after the check; unsafe deletion | Low | Fast but incorrect under concurrency | Incidents require manual reconciliation |
| E. Job Service-owned atomic reservation lease | Keeps Job Service job ownership; blocks new dataset jobs; Quant remains database-isolated | Requires a lease store, expiry handling, and cleanup call | Medium | One small transaction per reserve/create; horizontal-safe with a unique key | Explicit, testable lifecycle with bounded recovery |
| F. Cross-service database read or distributed transaction | Centralized transaction illusion | Violates ownership; couples databases/runtimes; high operational failure surface | Very high | Poor failure behavior and cross-service lock contention | Expensive to evolve and prohibited by the service boundary |

Select **Option E**. Reject Option D because it cannot eliminate the approved
deletion race. Reject Option F because it violates the no-cross-service-database
contract and would make availability and rollback worse.

## Locked Authentication Contract

| Caller | Receiver | Required `aud` | Required `azp` | Secret owner |
| --- | --- | --- | --- | --- |
| Browser | Quant public data API | `quant-backtest` | `develop_tool_web` | browser has no service secret |
| Browser | Job Service dataset-job API | `job-service` | `develop_tool_web` | browser has no service secret |
| Job Service | Quant internal ingestion API | `quant-backtest` | `job-service-quant-client` | Job Service `secrets` collection |
| Quant | Job Service internal reference/reservation API | `job-service` | `quant-backtest-service` | Quant `quant_service_secrets` collection |

Keycloak provisioning must give `develop_tool_web` both audience mappers,
`job-service-quant-client` the `quant-backtest` audience, and
`quant-backtest-service` the `job-service` audience. Resource servers validate
issuer, signature, expiry, receiver audience, and exact caller `azp`.

Job Service reads the typed secret code
`quant-backtest-keycloak-service-account`. Quant reads
`quant-job-reference-check`. `PLAINTEXT`, `X-Service-Token`,
`INTERNAL_SERVICE_TOKEN`, and treating a secret code as a bearer token are not
valid for this flow.

Legacy static-token detection runs before JWT verification. A configured
`API_TOKEN` value, static bearer token, or legacy static-token header is always
rejected with `401 LEGACY_STATIC_TOKEN_REJECTED` on both user and internal
routes; the JWT verifier is not called, even when a valid JWT is also present.

## Locked CORS Contract

Quant allows exactly:

```text
http://localhost:4200
https://devtool.169.58.153.62.nip.io
```

`https://api.169.58.153.62.nip.io` is an API host, not the portal browser
origin, and must not be included.

## Locked Deletion Contract

Quant must not perform a Job Service reference check followed later by delete.
That sequence is a TOCTOU race.

Job Service owns an atomic reservation lease keyed by `datasetVersion`, stored
in `quant_dataset_deletion_reservations`, and a matching
`quant_dataset_access_locks` document:

1. Quant calls `POST /internal/v1/quant-dataset-deletion-reservations` with
   `{ "datasetVersion": "..." }`.
2. Job Service atomically checks its own enabled configs and non-terminal runs,
   then creates one exclusive lease with a hashed `leaseToken` and
   `expiresAt`.
3. Dataset-job creation uses the same atomic gate and returns
   `409 DATASET_DELETION_RESERVED` while the lease is active.
4. Quant checks its own backtest references under the same Quant-local dataset
   access guard used by backtest creation, then deletes its dataset and bars in
   one MongoDB transaction before `expiresAt`.
5. Quant always calls
   `POST /internal/v1/quant-dataset-deletion-reservations/{reservationId}/release`
   with the matching dataset and lease token, after success or failure.

The reference response is aggregate-only:

```json
{
  "datasetVersion": "dataset-v1",
  "referenced": false,
  "activeJobRunIds": [],
  "enabledJobConfigCodes": []
}
```

Reserve and release payloads use camelCase:

```json
{
  "datasetVersion": "dataset-v1"
}
```

```json
{
  "reservationId": "uuid",
  "datasetVersion": "dataset-v1",
  "leaseToken": "opaque",
  "expiresAt": "2026-09-13T12:00:00Z"
}
```

```json
{
  "datasetVersion": "dataset-v1",
  "leaseToken": "opaque"
}
```

The release response is:

```json
{
  "reservationId": "uuid",
  "datasetVersion": "dataset-v1",
  "released": true
}
```

The TTL monitor is cleanup only. Each operation evaluates expiry directly.
Failure to establish the atomic gate, an expired lease, an invalid lease, or an
unavailable dependency fails closed and never deletes.

## Module Boundary

```text
services/quant-backtest/app/
|-- api/v1/                 # FastAPI routes, auth dependencies, DTO aliases
|-- application/market_data # query, versioning, deletion orchestration
|-- domain/market_data      # immutable dataset rules and values
|-- infrastructure/
|   |-- mongodb/            # Quant repositories and transactions
|   |-- job_service/        # typed httpx adapter
|   `-- secrets/            # Quant-owned secret adapter
`-- config/                 # Keycloak, CORS, and lease settings

services/job-service/src/modules/quant-backtest/
|-- api/                    # user and internal Express routes
|-- application/            # job and reservation use cases
|-- domain/                 # typed contracts and ownership rules
|-- infrastructure/         # Mongoose repositories and Axios adapter
`-- config/                 # constants and module settings
```

No service imports the other service's database model. The Quant domain does
not import FastAPI, `httpx`, or MongoDB; Job Service domain code does not import
Express or Axios.

## Consequences and Verification

- Two typed client adapters must be maintained, but both match the existing
  runtimes and are covered by contract tests.
- Service-account secrets are owned by the caller service and never placed in
  browser configuration or manifests.
- Dataset-job details are filtered by Keycloak `sub`; a mismatch returns `404`.
- Job Service terminal responses preserve Quant's domain error under outer
  `data.downstreamError`.
- Browser-direct Quant access is limited to inventory, candles, and delete.
  Strategy reads remain on the authenticated Job BFF. The legacy Quant
  `GET /api/v1/strategies` URI is retained only for the cluster-local
  `aud=quant-backtest`, `azp=job-service-quant-client` call and is excluded
  from public ingress; there is no public unauthenticated strategy route.
- Job response `status` equals HTTP status, reservation errors have stable
  `errorCode` values, and idempotent job replays preserve the original body.
- Required gates are exact claim tests, CORS tests, camelCase payload tests,
  concurrent reservation tests, TTL-expiry tests, release-on-failure tests,
  owner-scope `404` tests, no-fallback tests, Chromium E2E, and authenticated
  local live verification.

Rollback removes the portal entry and dataset-job callers first. It must not
restore raw tokens, API-host CORS, cross-service database reads, or the
pre-check/then-delete flow.

## ARCH-03 Compatibility Clarification

The browser strategy UX remains on these authenticated Job BFF routes:

```text
GET  /v1/quant-backtest/strategies
GET  /v1/quant-backtest/strategies/configs/{configId}
POST /v1/quant-backtest/strategies/validate
```

The browser sends `aud=job-service`, `azp=develop_tool_web`. The BFF calls the
existing Quant strategy URI with `aud=quant-backtest`,
`azp=job-service-quant-client`. The public unauthenticated Quant behavior is
removed at the ARCH-03 rollout with no grace period; the internal compatibility
URI is reviewed for removal on November 12, 2026 after telemetry proves there
are no unregistered callers. No frontend migration to direct Quant strategy
calls is part of this decision.
