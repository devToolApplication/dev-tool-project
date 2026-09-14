# Quant Candle Data Management Design

## Status

Approved architecture amendment for `ARCH-02` on September 13, 2026.

This document supersedes only the candle-data contracts below. It does not
authorize a service rewrite, a new scheduler, cross-service database access, or
production changes outside the implementation task that follows.

## 1. Scope and Service Boundaries

The Candle Data workspace provides:

- Direct browser access to Quant dataset inventory, candles, and deletion.
- Job Service-owned creation and tracking of backfill and incremental dataset
  jobs.
- Quant-owned immutable dataset versions, canonical 1-minute bars, server-side
  higher-timeframe aggregation, and physical dataset deletion.
- Job Service-owned scheduling, retries, timeouts, job-run state, job-reference
  aggregation, and deletion-reservation leases.

The deployed topology remains a Python/FastAPI Quant modular monolith and a
Node/Express Job Service. The browser is not a scheduler client and never
receives a service-account credential.

```text
Browser
  | user JWT: aud=quant-backtest, azp=develop_tool_web
  +--> Quant public API
  |      GET datasets, GET candles, DELETE dataset
  |
  | user JWT: aud=job-service, azp=develop_tool_web
  +--> Job Service dataset-job API
          |
          | M2M JWT: aud=quant-backtest, azp=job-service-quant-client
          +--> Quant internal ingestion command

Quant
  |
  | M2M JWT: aud=job-service, azp=quant-backtest-service
  +--> Job Service internal references and deletion reservations
```

## 2. Bounded Client Exception

The repository-wide Java/Spring rule requiring `FeignClient` applies to Java
services only. It cannot apply to the existing Python FastAPI Quant service or
Node/Express Job Service.

For this integration only:

- Quant uses typed `httpx.AsyncClient` adapters for Job Service calls.
- Job Service uses typed Axios adapters for Quant calls.
- Both adapters obtain Keycloak client-credentials tokens from the caller
  service's own secret store and use explicit request/response DTOs.
- `X-Service-Token`, `INTERNAL_SERVICE_TOKEN`, a plaintext bearer-token secret,
  and raw-token fallback are forbidden for this Quant/Job Service flow.
- This exception does not authorize rewriting either service into Java or
  changing unrelated outbound integrations.

ADR: `docs/superpowers/adrs/2026-09-13-quant-candle-service-client-exception.md`.

## 3. Authentication, Caller Contracts, and CORS

### 3.1 Required token claims

Each resource server verifies signature, issuer, expiry, and the required
audience. The `azp` check is an additional caller boundary, not a substitute
for audience validation.

| Direction | Required audience | Required `azp` | Receiver |
| --- | --- | --- | --- |
| Browser -> Quant public data APIs | `quant-backtest` | `develop_tool_web` | Quant |
| Browser -> Job Service dataset-job APIs | `job-service` | `develop_tool_web` | Job Service |
| Job Service -> Quant internal ingestion | `quant-backtest` | `job-service-quant-client` | Quant |
| Quant -> Job Service internal references/reservations | `job-service` | `quant-backtest-service` | Job Service |

An access token whose `aud` claim is an array is valid only when it contains the
receiver's required audience. No route accepts a token minted for the other
receiver merely because `azp` is known.

### 3.1.1 Authentication method precedence

`API_TOKEN`, `INTERNAL_SERVICE_TOKEN`, `X-Service-Token`, and any equivalent
legacy static-token mechanism are not authentication methods for this feature.
The configured `API_TOKEN` value must not enable a route, even in development.

Authentication middleware checks for a legacy static-token credential before it
attempts JWT verification. A request presenting that credential is rejected
with `401` and stable error code `LEGACY_STATIC_TOKEN_REJECTED`; the JWT
verifier is not called. This rule also applies when a request contains both a
legacy static credential and a JWT, so a stale header cannot fall through to a
different authentication method.

The required route-level tests are:

| Route set | Accepted credential | Static-token test |
| --- | --- | --- |
| Quant user routes: `GET /api/v1/datasets`, `GET /api/v1/datasets/{datasetVersion}/candles`, `DELETE /api/v1/datasets/{datasetVersion}` | user JWT `aud=quant-backtest`, `azp=develop_tool_web` | `test_quant_user_routes_reject_api_token_before_jwt` |
| Quant internal ingestion: `POST /internal/v1/market-data/ingestion/execute` | M2M JWT `aud=quant-backtest`, `azp=job-service-quant-client` | `test_quant_internal_route_rejects_static_token_before_jwt` |
| Job user routes: `POST /v1/quant-backtest/dataset-jobs`, `GET /v1/quant-backtest/dataset-jobs/{jobRunId}` | user JWT `aud=job-service`, `azp=develop_tool_web` | `test_job_user_routes_reject_api_token_before_jwt` |
| Job internal routes: references, reserve, release | M2M JWT `aud=job-service`, `azp=quant-backtest-service` | `test_job_internal_routes_reject_static_token_before_jwt` |

Each test covers the configured `API_TOKEN` value in its legacy bearer/header
form, and the combined legacy-token-plus-valid-JWT case. The assertion includes
`401`, `LEGACY_STATIC_TOKEN_REJECTED`, and zero JWT-verifier invocations.

### 3.2 Keycloak and secret ownership

Keycloak provisioning must create or configure:

| Client | Flow | Audience mapper | Credential owner |
| --- | --- | --- | --- |
| `develop_tool_web` | browser authorization code flow | `quant-backtest` for Quant calls and `job-service` for Job Service calls | portal; no service secret is exposed to the browser |
| `job-service-quant-client` | client credentials | `quant-backtest` | Job Service's own `secrets` collection |
| `quant-backtest-service` | client credentials | `job-service` | Quant's own `quant_service_secrets` collection |

Job Service reads only its `quant-backtest-keycloak-service-account` typed
`KEYCLOAK_CLIENT_CREDENTIALS` record. Quant reads only its
`quant-job-reference-check` typed Keycloak record. Client secrets never appear
in Angular configuration, ConfigMaps, manifests, source code, logs, or test
output.

### 3.3 Quant CORS

Quant permits browser requests with `Authorization` only from exactly:

```text
http://localhost:4200
https://devtool.169.58.153.62.nip.io
```

The API host is not a browser origin and must not be in the allowlist.
Wildcard origins, origin reflection, and fallback origins are forbidden.

## 4. Dataset Data Contract

### 4.1 Immutable metadata

`marketType` is a first-class dataset field. Quant persists it on
`MarketDataset`, includes it in deterministic version identity, indexes it for
inventory filtering, and returns it from all dataset representations.

`assetClass` remains its existing independent classification. Do not derive,
overwrite, or serialize `marketType` as `assetClass`.

```text
marketType: SPOT | USD_M_FUTURES | COIN_M_FUTURES | PERPETUAL_FUTURES
assetClass: existing independent classification
```

Existing dataset lifecycle remains:

```text
PENDING -> PROCESSING -> READY
                     \-> FAILED
```

Only `READY` datasets may be used in backtests. A sync creates a new immutable
dataset with `ingestionMode` and `parentDatasetVersion`; it never mutates a
`READY` parent.

### 4.2 Inventory query semantics

```http
GET /api/v1/datasets?status=READY&status=FAILED&marketType=USD_M_FUTURES
```

- Repeated `status` query parameters are OR semantics.
- Omitted `status` means every lifecycle status; it is not shorthand for
  `READY`.
- `marketType`, `provider`, and `instrumentId` are additional AND filters.
- A legacy Job BFF inventory route may retain an explicitly documented default
  independently. The Candle Data page does not call that BFF route and must not
  inherit its default.

The Quant response contains `datasetVersion`, `provider`, `venue`,
`assetClass`, `marketType`, `instrumentIds`, `timeframe`, `start`, `end`,
`barCount`, `status`, `createdAt`, `completedAt`, `ingestionMode`, and
`parentDatasetVersion`.

Inventory success is returned as this exact envelope:

```json
{
  "traceId": "trace-123",
  "path": "/api/v1/datasets",
  "status": 200,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "items": [
      {
        "datasetVersion": "binance-usdm-btcusdt-202601-abc123",
        "provider": "BINANCE",
        "venue": "BINANCE",
        "assetClass": "CRYPTO",
        "marketType": "USD_M_FUTURES",
        "instrumentIds": ["BTCUSDT-PERP"],
        "timeframe": "1m",
        "start": "2026-01-01T00:00:00Z",
        "end": "2026-01-31T23:59:00Z",
        "barCount": 44640,
        "status": "READY",
        "createdAt": "2026-02-01T00:00:00Z",
        "completedAt": "2026-02-01T00:05:00Z",
        "ingestionMode": "BACKFILL",
        "parentDatasetVersion": null
      }
    ],
    "metadata": {
      "nextCursor": "opaque-cursor",
      "hasMore": true,
      "direction": "after",
      "limit": 500
    }
  }
}
```

`items` is an array of the listed dataset fields. `marketType` uses the
canonical uppercase enum values and is required after migration cutover.
`parentDatasetVersion` and `completedAt` are nullable. All timestamps are
RFC3339 UTC strings ending in `Z`; `barCount` and `limit` are JSON integers.
`traceId`, `path`, `status`, `errorCode`, and `errorMessage` have the same
meaning as the Job Service envelope defined in section 6.1.1.

### 4.3 Candle query

```http
GET /api/v1/datasets/{datasetVersion}/candles
```

Required query parameters:

```text
instrumentId
timeframe=1m|5m|15m|1h|4h
```

Optional parameters are `start`, `end`, `cursor`, and `limit` (`1..5000`,
default `500`). With no range, Quant returns the newest 500 completed candles
in ascending timestamp order. Higher timeframes are derived from canonical
1-minute bars; incomplete or gapped aggregate windows are omitted.

Candle success is returned as this exact envelope:

```json
{
  "traceId": "trace-124",
  "path": "/api/v1/datasets/binance-usdm-btcusdt-202601-abc123/candles",
  "status": 200,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "items": [
      {
        "timestamp": "2026-01-31T23:58:00Z",
        "instrumentId": "BTCUSDT-PERP",
        "open": "42000.10000000",
        "high": "42010.20000000",
        "low": "41990.00000000",
        "close": "42005.50000000",
        "volume": "12.34000000"
      }
    ],
    "metadata": {
      "nextCursor": "opaque-cursor",
      "previousCursor": null,
      "hasMore": true,
      "direction": "before",
      "limit": 500,
      "range": {
        "start": "2026-01-01T00:00:00Z",
        "end": "2026-01-31T23:59:00Z",
        "inclusive": true
      }
    }
  }
}
```

`open`, `high`, `low`, `close`, and `volume` are decimal strings on the wire.
They use plain decimal notation without exponent notation; no JSON floating
point value is accepted or emitted. `timestamp` is the candle open timestamp.
For every timeframe, the range is inclusive: a candle is included when
`start <= timestamp <= end`. An aggregated candle is included only when its
complete source window is present, gap-free, and its open timestamp is inside
that inclusive range.

`cursor` is opaque and binds `datasetVersion`, `instrumentId`, `timeframe`,
normalized `start`, normalized `end`, and the boundary timestamp. The optional
`direction` is `after` or `before`. Without a cursor, a request with no range
returns the newest `limit` items in ascending order and reports
`direction=before`; a request with a range starts at the earliest item and
reports `direction=after`. With a cursor, `direction` is required and selects
timestamps strictly after or strictly before the cursor boundary. Returned
items remain ascending in both cases.

Range predicates are applied before cursor traversal. A cursor never expands
the requested range. When a cursor is supplied, `start` and `end` must either
be omitted or exactly match the bounds encoded in that cursor; otherwise the
request returns `400 CURSOR_RANGE_MISMATCH`. A cursor for another dataset,
instrument, timeframe, or direction returns `400 INVALID_CURSOR`.

## 5. Atomic Deletion Reservation

### 5.1 Required flow

A Job Service pre-check followed by a Quant delete is prohibited because it
leaves a time-of-check/time-of-use race. Quant must use this flow:

1. Authenticate the browser request and load the target dataset.
2. Ask Job Service to atomically reserve deletion for the dataset.
3. Job Service atomically verifies there are no non-terminal dataset-job runs
   and no enabled dataset-job configurations, then records an exclusive lease.
4. While an unexpired lease exists, every Job Service dataset-job creation path
   rejects that dataset with `409 DATASET_DELETION_RESERVED`.
5. Quant verifies the returned lease has enough remaining lifetime, verifies
   Quant-local backtest references, and deletes bars and the dataset in one
   MongoDB transaction with a bounded deadline shorter than the lease.
6. Quant releases the lease in `finally`, after either commit or failure. TTL
   expiry is recovery only, never the normal completion path.

Job Service owns a `quant_dataset_deletion_reservations` collection with one
unique active reservation per `datasetVersion`, plus a
`quant_dataset_access_locks` collection with one lock document per
`datasetVersion`. Reservation acquisition and every dataset-job creation path
must update the same access-lock document and create their own records inside
one MongoDB transaction. The lock write serializes reservation acquisition
against new job creation; the reservation transaction then validates Job
Service references before commit. The reservation collection has an
`expiresAt` TTL index. Every operation evaluates `expiresAt` itself and clears
expired state; it must not depend on the delayed TTL monitor. If Job Service
cannot establish this atomic guarantee, it fails closed and Quant returns a
dependency failure without deleting.

Quant's transaction checks for its own `backtest_runs` references and deletes
only Quant-owned `market_datasets` and `market_bars_1m`. Quant backtest-start
and dataset-delete paths use the same Quant-local dataset access guard so a new
backtest reference cannot be created after the delete check. Neither service
reads the other service's database.

### 5.2 Internal Job Service contracts

All business fields in these internal payloads are camelCase. Job Service keeps
its existing outer `BaseResponse` envelope; the listed response object is its
required `data` value.

#### Aggregate references

```http
GET /internal/v1/quant-datasets/{datasetVersion}/references
Authorization: Bearer <Quant M2M token>
```

Required request field: path parameter `datasetVersion`. There is no request
body.

```json
{
  "datasetVersion": "binance-usdm-btcusdt-202601-abc123",
  "referenced": false,
  "activeJobRunIds": [],
  "enabledJobConfigCodes": []
}
```

This endpoint exposes aggregate reference IDs/codes only. It does not expose
job records, owner subjects, request bodies, headers, or secret data.

#### Reserve deletion

```http
POST /internal/v1/quant-dataset-deletion-reservations
Authorization: Bearer <Quant M2M token>
Content-Type: application/json
```

Required request body:

```json
{
  "datasetVersion": "binance-usdm-btcusdt-202601-abc123"
}
```

Success (`201`) requires:

```json
{
  "reservationId": "8c93af58-9f94-48cf-a79e-3d1aa9c6b5e6",
  "datasetVersion": "binance-usdm-btcusdt-202601-abc123",
  "leaseToken": "opaque-lease-token",
  "expiresAt": "2026-09-13T12:00:00Z"
}
```

`leaseToken` is opaque, stored hashed by Job Service, and never logged. It is
retryable for the matching release operation. Job Service owns the configured
lease TTL; Quant cannot request a longer TTL.

`409` is returned when the dataset has Job references or an unexpired
reservation. Quant maps a reference conflict to
`DATASET_REFERENCED_BY_JOB`; a competing deletion maps to
`DATASET_DELETION_IN_PROGRESS`.

#### Release deletion reservation

```http
POST /internal/v1/quant-dataset-deletion-reservations/{reservationId}/release
Authorization: Bearer <Quant M2M token>
Content-Type: application/json
```

Required path field: `reservationId`.

Required request body:

```json
{
  "datasetVersion": "binance-usdm-btcusdt-202601-abc123",
  "leaseToken": "opaque-lease-token"
}
```

Success (`200`) requires:

```json
{
  "reservationId": "8c93af58-9f94-48cf-a79e-3d1aa9c6b5e6",
  "datasetVersion": "binance-usdm-btcusdt-202601-abc123",
  "released": true
}
```

The release operation is idempotent for the same reservation and lease token.
An invalid token, dataset mismatch, or a reservation owned by a different
dataset is rejected and logged without revealing the token.

The first valid release marks the lease released and returns `released: true`.
Repeating the same release with the same reservation ID, dataset version, and
lease token returns the same `200` response and does not create a new record.
An invalid token, dataset mismatch, or a reservation owned by a different
dataset returns `409 DELETION_LEASE_INVALID` with `data: null`; an expired
matching lease returns `409 DELETION_LEASE_EXPIRED` with `data: null`. Both are
logged without revealing the token. Release failure never changes the primary
Quant deletion result; it is recorded as cleanup failure for retry/alerting.
Release and expiry tombstones retain only a token hash and metadata for the
configured idempotency-retention window, then TTL cleanup removes them.

### 5.3 Quant delete response

```http
DELETE /api/v1/datasets/{datasetVersion}
```

Success returns `204 No Content`. Quant returns its stable error envelope for:

```text
404 DATASET_NOT_FOUND
409 DATASET_REFERENCED_BY_BACKTEST
409 DATASET_REFERENCED_BY_JOB
409 DATASET_DELETION_IN_PROGRESS
409 DELETION_LEASE_INVALID
409 DELETION_LEASE_EXPIRED
503 JOB_SERVICE_UNAVAILABLE
503 DATABASE_TRANSACTIONS_UNAVAILABLE
```

### 5.4 Job Service response and error contract

Every Job Service response, including the user dataset-job routes and internal
reference/reservation routes, uses this exact outer envelope:

```json
{
  "traceId": "trace-123",
  "path": "/v1/quant-backtest/dataset-jobs",
  "status": 201,
  "errorCode": null,
  "errorMessage": null,
  "data": {}
}
```

`status` is an integer and must equal the HTTP status code. Successful
responses set `errorCode` and `errorMessage` to `null`. Error responses set
`data` to `null`, use a stable `errorCode`, and retain the same integer in the
HTTP status line and envelope. The required reservation mappings are:

| Condition | HTTP/envelope status | `errorCode` |
| --- | ---: | --- |
| Job reference or enabled config blocks reservation | 409 | `DATASET_REFERENCED_BY_JOB` |
| Active deletion lease blocks dataset-job creation | 409 | `DATASET_DELETION_RESERVED` |
| Competing deletion reservation | 409 | `DATASET_DELETION_IN_PROGRESS` |
| Invalid lease token, reservation ID, or dataset binding | 409 | `DELETION_LEASE_INVALID` |
| Matching lease is expired | 409 | `DELETION_LEASE_EXPIRED` |
| Idempotency payload differs for an existing key | 409 | `IDEMPOTENCY_PAYLOAD_MISMATCH` |

`errorMessage` is human-readable and not a contract key. `traceId` is the
request trace identifier; `path` is the normalized route path without query
parameters.

## 6. Dataset-Job Contracts

### 6.1 Browser-facing Job Service routes

```http
POST /v1/quant-backtest/dataset-jobs
GET  /v1/quant-backtest/dataset-jobs/{jobRunId}
```

These routes require `aud=job-service` and `azp=develop_tool_web`. A static
API token, a service account, and a user token minted only for Quant are
rejected.

Creation requires `Idempotency-Key` and this body:

```json
{
  "mode": "BACKFILL",
  "provider": "BINANCE",
  "marketType": "USD_M_FUTURES",
  "instrumentIds": ["BTCUSDT-PERP"],
  "start": "2026-01-01T00:00:00Z",
  "end": "2026-01-31T23:59:00Z"
}
```

For `INCREMENTAL`, `baseDatasetVersion` is required and browser-supplied
`start` is rejected. Job Service persists `ownerSubject` from the validated
Keycloak `sub`; it is never accepted from the request body.

The successful create response uses Job Service's base envelope with:

```json
{
  "jobRunId": "68c04b0c2a6f36e5129c0001",
  "jobConfigCode": "quant-dataset-job-01...",
  "status": "STARTED"
}
```

The full successful response is `201` with `status: 201`, `errorCode: null`,
`errorMessage: null`, and the object above under `data`. A replayed create uses
the original HTTP status and exact response body, including the original
`traceId`, `path`, and `data`; it does not create a second job or call Quant
again.

The detail route permits only the same `ownerSubject`. A different authenticated
subject receives the standard `404` response with `data: null`, indistinguishable
from an unknown ID. Internal aggregate endpoints are not owner-scoped because
they never return a user-specific job detail.

For a terminal downstream failure, the detail response preserves Quant's
domain error without rewriting it into an unstable Job Service message:

```json
{
  "jobRunId": "68c04b0c2a6f36e5129c0001",
  "jobConfigCode": "quant-dataset-job-01...",
  "status": "FAILED",
  "terminalResult": null,
  "downstreamError": {
    "code": "INVALID_DATE_RANGE",
    "message": "Start must not be after end",
    "correlationId": "68c04b0c2a6f36e5129c0001",
    "fieldErrors": []
  }
}
```

`downstreamError` is under the outer base response's `data` field and retains
Quant's `code`, `message`, `correlationId`, and optional `fieldErrors` names.
It is `null` until a terminal domain error exists.

### 6.1.1 Job response error schema

The response contract is:

```text
BaseResponse<T> {
  traceId: string
  path: string
  status: integer
  errorCode: string | null
  errorMessage: string | null
  data: T | null
}
```

For a terminal Quant domain failure, the detail request itself succeeds with
`HTTP 200` and `status: 200`; the job remains `FAILED` and
`data.downstreamError` is the only preserved downstream error:

```json
{
  "traceId": "trace-125",
  "path": "/v1/quant-backtest/dataset-jobs/68c04b0c2a6f36e5129c0001",
  "status": 200,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "jobRunId": "68c04b0c2a6f36e5129c0001",
    "jobConfigCode": "quant-dataset-job-01...",
    "status": "FAILED",
    "terminalResult": null,
    "downstreamError": {
      "code": "INVALID_DATE_RANGE",
      "message": "Start must not be after end",
      "correlationId": "68c04b0c2a6f36e5129c0001",
      "fieldErrors": []
    }
  }
}
```

If Quant fails before a terminal domain result can be stored, Job Service
returns the stable outer error `QUANT_DOWNSTREAM_UNAVAILABLE` with `502` or
`503` as appropriate and places a sanitized
`downstreamError: { code, message, correlationId, fieldErrors }` object under
`data`; it never returns a raw Axios error, token, or stack trace.

### 6.1.2 Idempotency contract

Idempotency applies to `POST /v1/quant-backtest/dataset-jobs` and is scoped by
the exact tuple `(ownerSubject, route, Idempotency-Key)`. The key is required,
opaque to the server, and limited to `1..128` characters. Job Service stores a
request fingerprint as SHA-256 of canonical JSON for the normalized request
body: object keys are sorted recursively, optional absent fields are
normalized to `null`, and array order is preserved.

The idempotency record and the job run/configuration records are inserted in
one MongoDB transaction with a unique index on
`{ ownerSubject, route, idempotencyKey }`. The transaction commits before any
downstream dispatch. A concurrent unique-key loser rereads the committed
record and applies the same replay or mismatch rule.

| Replay condition | Result |
| --- | --- |
| Existing record has the same fingerprint | Replay the original HTTP status and exact response body; create no job and make no Quant call |
| Existing record has a different fingerprint | `409` with `errorCode=IDEMPOTENCY_PAYLOAD_MISMATCH`, `data: null`; do not mutate the original record |
| No record exists | Persist fingerprint, original response body, and job identity atomically with job creation |

Records are retained for 30 days from first persistence, including the
original response body needed for replay, then removed by TTL cleanup. A
request after retention is a new idempotency window and may create a new job.

### 6.2 Job Service to Quant command

```http
POST /internal/v1/market-data/ingestion/execute
```

This Quant route requires `aud=quant-backtest` and
`azp=job-service-quant-client`, plus the existing locked job context:

```text
X-Job-Run-Id
X-Correlation-Id
Idempotency-Key
```

Its command body uses the existing Python-facing snake_case contract:

```text
mode: BACKFILL | INCREMENTAL
base_dataset_version: required only for INCREMENTAL
provider
market_type
instrument_ids
start/end: required only for BACKFILL
dataset_version: forbidden; Quant generates it
```

## 7. Strategy Caller Boundary and Compatibility Migration

The browser-to-Quant direct boundary is deliberately limited to:

```text
GET    /api/v1/datasets
GET    /api/v1/datasets/{datasetVersion}/candles
DELETE /api/v1/datasets/{datasetVersion}
```

The selected backward-compatible path is to keep browser strategy UX on the
authenticated Job BFF and make the existing Quant strategy route internal-only.
There is no public unauthenticated strategy route and no frontend migration to
direct Quant strategy calls.

| Route | Current behavior | Locked target behavior | Migration and deprecation |
| --- | --- | --- | --- |
| Quant `GET /api/v1/strategies` | Unauthenticated legacy route | Retain the URI only for the cluster-local Job BFF call; require `aud=quant-backtest`, `azp=job-service-quant-client`; exclude from public ingress | Anonymous direct access returns `401 AUTHENTICATION_REQUIRED`; a portal user JWT returns `403 CALLER_NOT_ALLOWED`; static token returns `401 LEGACY_STATIC_TOKEN_REJECTED`. Public unauthenticated behavior is removed at the ARCH-03 rollout with no grace period |
| Job BFF `GET /v1/quant-backtest/strategies` | Browser-facing BFF | Keep URI and response shape; browser requires `aud=job-service`, `azp=develop_tool_web`; BFF calls Quant with `aud=quant-backtest`, `azp=job-service-quant-client` | Existing FE continues unchanged. Retain through November 12, 2026 while caller telemetry and contract tests confirm migration safety |
| Job BFF `GET /v1/quant-backtest/strategies/configs/{configId}` | Browser-facing BFF | Same authenticated browser and internal M2M path as the list route | Same November 12, 2026 review date |
| Job BFF `POST /v1/quant-backtest/strategies/validate` | Browser-facing BFF | Same authenticated browser and internal M2M path as the list route | Same November 12, 2026 review date |
| Browser `/quant-backtest/strategies` page | Calls Job BFF | Continues calling only the three Job BFF routes above | No direct Quant call is permitted; removal or replacement requires a new approved contract |

The public Quant ingress allowlist is the three dataset routes listed above,
not the broad `/api/v1/**` prefix. The internal strategy compatibility route
is reachable through cluster-local service DNS only. Its removal after
November 12, 2026 requires zero unregistered callers in telemetry and a
separate approved change; the browser BFF contract is not removed as part of
ARCH-03.

Required strategy compatibility tests:

- anonymous and portal-user calls to Quant `/api/v1/strategies` never return
  strategy data;
- `API_TOKEN` and static tokens are rejected before JWT verification on that
  route;
- the browser strategy page sends all list/config/validate calls to Job BFF;
- Job BFF accepts only `aud=job-service`, `azp=develop_tool_web`;
- Job BFF's Quant adapter sends only `aud=quant-backtest`,
  `azp=job-service-quant-client`;
- swapped audience, wrong `azp`, and service tokens on the browser BFF return
  the exact auth error contract;
- the external ingress rejects Quant strategy paths while cluster-local BFF
  calls continue to pass.

## 8. Module Boundaries

No empty folders are created solely for compliance. New code follows these
boundaries where it is needed:

```text
services/quant-backtest/app/
|-- api/v1/                 # HTTP DTO aliases, auth dependencies, routes
|-- application/market_data # inventory, candle, version, delete use cases
|-- domain/market_data      # datasets, values, immutable lifecycle rules
|-- infrastructure/
|   |-- mongodb/            # repositories and transactions
|   |-- job_service/        # typed httpx reference/reservation client
|   `-- secrets/            # Quant-owned Keycloak credential adapter
`-- config/                 # settings and CORS/auth configuration

services/job-service/src/modules/quant-backtest/
|-- api/                    # user and internal Express routers/controllers
|-- application/            # dataset-job and deletion-reservation orchestration
|-- domain/                 # DTOs, owner and lease/reference rules
|-- infrastructure/         # Mongoose repositories and Axios Quant adapter
`-- config/                 # module constants and typed configuration

web/dev-tool-web/src/app/features/quant-backtest/
|-- components/             # chart and presentational controls
|-- pages/candle-data/      # routed smart page
|-- services/               # state and mapping
|-- models/                 # API/domain models
`-- api/                    # Quant and Job Service HTTP clients
```

Dependencies point inward. The Quant domain never imports FastAPI, `httpx`, or
MongoDB. Job Service domain/application code never imports Express or Axios.
No service accesses another service's database.

## 9. Acceptance and Delivery Gates

Implementation is acceptable only when:

1. Each of the four caller/audience/`azp` combinations succeeds only at its
   designated receiver; swapped audience, `azp`, static token, raw token, and
   missing token fail.
2. Quant CORS accepts only `http://localhost:4200` and
   `https://devtool.169.58.153.62.nip.io`, and rejects the API host.
3. Repeated Quant `status` values are OR-filtered, omitted status returns every
   lifecycle state, and `marketType` persists and returns independently from
   `assetClass`.
4. A delete lease prevents concurrent dataset-job creation, checks references
   atomically, expires safely, and is released on both deletion success and
   failure.
5. A dataset-job detail is visible only to its Keycloak `sub`; another user
   receives `404`. Internal reference routes return aggregate data only.
6. Job Service preserves a Quant terminal error envelope under `data`.
7. The Angular page uses Quant directly only for inventory/candles/delete and
   Job Service only for dataset jobs; it includes no service credential or
   fallback data path.
8. Quant, Job Service, Angular, and Chromium Playwright tests pass, followed
   by an authenticated local live flow and deployment prerequisite checks.

## 10. Migration and Rollback

Legacy market-data migration is an explicit operator/backfill step, not an
automatic startup or read-time conversion. Before enabling the new inventory
contract, operators must:

1. Run a dry-run report over every legacy `asset_class` value and approve the
   mapping in section 10.1.
2. Backfill `market_type` and version-identity fields for mapped records,
   preserving each existing `datasetVersion`.
3. Resolve or quarantine unmapped records; the service must not infer a value
   or silently expose a null `marketType` after cutover.
4. Validate duplicate/collision reports, then create the v2 identity index.
5. Record the migration run ID and counts before enabling new writers.

Deploy in dependency order: Keycloak audience mappers and service secret
records, explicit legacy market-data backfill and v2 index, Job Service
internal reservation/API support, Quant JWT and reservation-aware deletion,
then the Angular workspace. Do not expose the browser route until the four
token paths, strategy BFF path, and migration checks are verified.

### 10.1 Legacy market-data mapping and source of truth

After cutover, `market_datasets.market_type` is the sole source of truth for
market type. `asset_class` remains a separate classification and is not
rewritten, derived, or used as a fallback on reads.

The approved legacy mapping is:

| Legacy `asset_class` value | Canonical `marketType` |
| --- | --- |
| `spot` or `SPOT` | `SPOT` |
| `USD_M_FUTURES` | `USD_M_FUTURES` |
| `COIN_M_FUTURES` | `COIN_M_FUTURES` |
| `perpetual_futures` or `PERPETUAL_FUTURES` | `PERPETUAL_FUTURES` |

Any other value, missing value, or conflicting dataset metadata is
`UNMAPPED_LEGACY_MARKET_TYPE`. It requires an operator decision and is
quarantined from new ingestion duplicate matching and backtest selection until
resolved. No automatic migration claim is made.

New and backfilled records use `versionIdentityVersion=2` and
`versionIdentityHash`, a SHA-256 hash of canonical JSON containing
`provider`, `venue`, canonical uppercase `marketType`, sorted
`instrumentIds`, `timeframe`, inclusive UTC `start`/`end`, and the identity
version. Existing dataset version IDs remain stable. The operator creates and
validates a unique v2 identity index after backfill; unresolved v1 records are
not silently aliased or reused. A new request may reuse a legacy dataset only
when its approved backfill produced the same v2 identity hash.

Migration compatibility tests are mandatory:

- `test_legacy_asset_class_mapping_is_explicit_and_uppercase`;
- `test_unmapped_legacy_market_type_is_quarantined`;
- `test_market_type_is_not_derived_from_asset_class_after_cutover`;
- `test_legacy_dataset_version_id_remains_stable`;
- `test_v2_identity_hash_includes_market_type_and_identity_version`;
- `test_duplicate_detection_reuses_only_verified_v2_identity`;
- `test_migration_dry_run_reports_conflicts_before_unique_index`.

Rollback disables the Candle Data navigation and dataset-job entry points before
removing callers. Existing datasets, job runs, and expired reservations remain
diagnostic records. Rollback must not restore `X-Service-Token`, plaintext
service tokens, a cross-service database query, or a delete pre-check flow.
