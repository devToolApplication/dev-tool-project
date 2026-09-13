# Quant Candle Data Management Design

## Status

Approved design from the brainstorming session on September 13, 2026.

## 1. Purpose

Add a Candle Data Management workspace to the Quant Backtest feature. Users
must be able to inspect stored OHLCV data, view a candlestick chart, start
historical backfills or incremental syncs, and physically delete unused
datasets.

The workspace is a chart-first data explorer. It uses the existing canonical
1-minute MongoDB bars and derives `5m`, `15m`, `1h`, and `4h` bars on the
server. It does not add a charting dependency; it extends the installed
ECharts usage.

## 2. Approved Scope

### In scope

- New Quant navigation item and route: `/quant-backtest/candles`.
- Dataset inventory for every lifecycle status.
- Direct, Keycloak-authenticated Quant API calls from the browser for dataset
  inventory, candle retrieval, and deletion.
- Candlestick chart and synchronized, paginated OHLCV table.
- Timeframes `1m`, `5m`, `15m`, `1h`, and `4h`.
- Default chart window of the latest 500 candles and custom UTC date range.
- Backfill and incremental-sync actions through Job Service.
- Automatic dataset-version generation in Quant.
- Duplicate detection for identical ingestion requests.
- Physical deletion only when the dataset has no backtest or active scheduled
  job reference.
- Keycloak for every Quant endpoint, including Job Service to Quant calls.
- Unit, contract, integration, Angular, and Playwright coverage.

### Out of scope

- Tick or order-book data.
- Live exchange streaming.
- Candle editing.
- Dataset repair in place.
- A second scheduler, queue, or worker owned by Quant.
- Role-based access control for the new workspace.
- A custom chart-builder or a new frontend chart package.

## 3. Architecture

```text
Browser / Keycloak user token
    |                       \
    |                        \-- Quant public data API
    |                            - inventory
    |                            - candles
    |                            - delete
    v
Job Service / Keycloak user token
    |
    | creates and monitors a Job Service run
    v
Job Service / Keycloak service-account token
    |
    v
Quant internal command API
    |
    v
MongoDB
  market_datasets
  market_bars_1m
  backtest_*
```

Job Service remains the sole owner of scheduling, retries, timeouts,
concurrency, and authoritative job-run state. Quant owns dataset lifecycle,
canonical candle persistence, candle queries, aggregation, and backtest
reference checks.

No user-facing role split is introduced: every authenticated user can use the
workspace. This does not weaken internal command protection: only the Job
Service Keycloak client identity may call Quant `/internal/*` endpoints.

## 4. Authentication and Network Boundary

### 4.1 Quant resource server

Quant becomes a Keycloak resource server:

- Validate JWT signature through the configured JWKS.
- Require the configured issuer, expiry, and Quant audience.
- Accept user tokens for `/api/v1/*` dataset operations.
- Accept only the configured Job Service `azp`/client identity for
  `/internal/v1/*`.
- Return `401` for absent or invalid JWTs and `403` for a valid caller that is
  not the Job Service client on internal endpoints.

`INTERNAL_SERVICE_TOKEN`, `X-Service-Token`, the Quant Kubernetes token
secret, and raw-token fallback behavior are removed. Any previously deployed
token is revoked during deployment.

### 4.2 Job Service authentication

Job Service keeps its user-facing Keycloak authentication. For outbound Quant
calls it resolves its Keycloak `client_credentials` configuration from the Job
Service `secret` collection, uses the existing token cache, and sends the
resulting Bearer token to Quant.

The browser never receives a service-account credential.

### 4.3 Browser access

Add an external Quant API base URL to the Angular environment configuration.
The existing HTTP auth interceptor attaches the user Bearer token.

Quant CORS permits only configured portal origins. It must not use wildcard
origins when Authorization headers are accepted.

## 5. Data Model and Invariants

### 5.1 Dataset lifecycle

Existing lifecycle states remain authoritative:

```text
PENDING -> PROCESSING -> READY
                     \-> FAILED
```

Only `READY` datasets can be used in a backtest. `READY` datasets remain
immutable: a sync never appends to or mutates a published dataset.

Add immutable lineage metadata to a dataset when applicable:

```text
ingestion_mode: BACKFILL | INCREMENTAL
parent_dataset_version: string | null
```

### 5.2 Version generation and deduplication

Quant generates `dataset_version` after canonicalizing:

```text
provider
market_type
sorted instrument_ids
timeframe = 1m
start
end
parent_dataset_version for incremental sync
```

The generated value is human-readable and ends with a stable short fingerprint.
The same canonical ingestion identity returns the existing dataset rather than
creating a duplicate. Different coverage or a different incremental parent
creates a new version.

### 5.3 Incremental sync

The user selects a `READY` base dataset. Quant:

1. Creates a new immutable dataset version with the selected dataset as parent.
2. Copies canonical bars from the base version into the new version.
3. Fetches only the previously uncovered interval through the most recently
   closed 1-minute candle.
4. Validates continuity, duplicates, and OHLCV invariants across the complete
   new coverage.
5. Publishes the new version only after validation succeeds.

The base dataset is never changed. A failed sync leaves the base dataset
usable and marks only the new version as `FAILED`.

### 5.4 Physical deletion

`DELETE` is irreversible and removes the dataset record and its
`market_bars_1m` documents in one guarded operation.

Deletion is blocked with `409 DATASET_REFERENCED_BY_BACKTEST` when either:

- Quant has a `backtest_runs` record referencing the dataset, or
- Job Service reports a non-terminal or enabled scheduled Quant job
  configuration referencing the dataset.

Quant obtains the second answer through a small internal Job Service reference
check protected by Keycloak service-account authentication. Quant never reads
Job Service collections directly.

## 6. API Contracts

All timestamps are ISO-8601 UTC. Error responses use the existing stable
`code`, `message`, `correlationId`, and optional `fieldErrors` envelope.

### 6.1 Quant public dataset APIs

```http
GET /api/v1/datasets
```

Supported query parameters:

```text
status           zero or more lifecycle values; omitted means all statuses
provider
marketType
instrumentId
cursor
limit            1..100, default 50
```

The response includes dataset version, provider, venue, asset class,
instruments, timeframe, coverage, bar count, status, creation/completion
timestamps, ingestion mode, and parent version.

```http
GET /api/v1/datasets/{datasetVersion}/candles
```

Required query parameters:

```text
instrumentId
timeframe        1m | 5m | 15m | 1h | 4h
```

Optional query parameters:

```text
start
end
limit            default 500, maximum 5000
cursor
```

With no `start` or `end`, Quant returns the latest 500 completed candles. The
response is ordered chronologically and includes `open`, `high`, `low`,
`close`, `volume`, `timestamp`, and cursor metadata. Higher timeframes are
derived server-side from canonical 1m bars; incomplete aggregate windows and
windows containing a 1m gap are never emitted.

```http
DELETE /api/v1/datasets/{datasetVersion}
```

Success returns `204 No Content`. The request is rejected with:

```text
404 DATASET_NOT_FOUND
409 DATASET_REFERENCED_BY_BACKTEST
409 DATASET_REFERENCED_BY_JOB
```

### 6.2 Job Service ingestion APIs

```http
POST /v1/quant-backtest/dataset-jobs
GET  /v1/quant-backtest/dataset-jobs/{jobRunId}
```

`POST` requires an `Idempotency-Key` and accepts:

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

For `INCREMENTAL`, the request also requires `baseDatasetVersion`; `start` is
derived from the base coverage and must not be supplied by the browser.

Job Service creates a system-owned, audit-retained immediate job configuration,
queues one execution, and returns:

```json
{
  "jobRunId": "68c04b0c2a6f36e5129c0001",
  "jobConfigCode": "quant-dataset-job-01...",
  "status": "STARTED"
}
```

The detail endpoint returns Job Service status and the terminal Quant response,
including `datasetVersion`, `barCount`, `reused`, validation summary, or the
preserved Quant error code.

### 6.3 Quant internal command change

`POST /internal/v1/market-data/ingestion/execute` retains the locked
job-context headers and becomes Keycloak service-account authenticated. Its
body adds:

```text
mode: BACKFILL | INCREMENTAL
base_dataset_version: required for INCREMENTAL
dataset_version: removed; generated by Quant
```

The command remains synchronous from Job Service's perspective and returns a
terminal result. It does not create a Quant-owned queue or scheduler.

## 7. Frontend Experience

### 7.1 Navigation and route

Add `Dữ liệu nến` / `Candle Data` under the existing Quant Backtest menu:

```text
/quant-backtest/runs
/quant-backtest/strategies
/quant-backtest/candles
```

### 7.2 Chart-first layout

The first viewport contains one primary focus: the selected candlestick chart.

1. Breadcrumb, title, and action toolbar: `Refresh`, `Backfill`,
   `Incremental sync`.
2. Dataset, instrument, timeframe, and UTC range controls.
3. ECharts candlestick chart with volume and accessible textual summary.
4. Coverage and dataset status metrics.
5. OHLCV table using `app-table` and cursor pagination.
6. Dataset inventory using `app-table`, filters, row selection, and a guarded
   `Delete` action.

On small screens, filters stack first, the chart remains full width, and
inventory/table sections follow vertically.

### 7.3 Backfill and sync

`Backfill` opens an `app-dialog` with:

```text
Binance market: Spot | USD-M Futures
Instrument IDs
Start UTC
End UTC
```

`Incremental sync` is enabled only for a selected `READY` dataset and displays
the source coverage it will extend. Both actions submit once with an
idempotency key, show Job Service status, and refresh inventory after terminal
success. They never fabricate a successful dataset while the job is pending or
failed.

### 7.4 Delete

The delete dialog displays the dataset version, affected bar count, and an
irreversibility warning. The user must type the exact dataset version to enable
confirmation. A `409` response remains visible with its actual backend
message; the UI does not offer a forced delete.

### 7.5 Angular structure

Keep existing run and strategy APIs unchanged. Add a focused market-data API
service and page under the existing feature:

```text
features/quant-backtest/
├── api/quant-market-data-api.service.ts
├── components/candlestick-chart/
├── pages/candle-data/
├── models/quant-market-data.dto.ts
└── services/quant-market-data.mapper.ts
```

Use Angular signals, modern control flow, `app-*` shared UI components,
`TableConfig<T>`, design tokens, and feature i18n keys. Do not add direct
PrimeNG imports, raw tables, `::ng-deep`, mock data, or fallback data paths.

## 8. Error and State Behavior

Required states:

```text
Initial loading
Chart loading
Inventory empty
No candles in selected window
Job queued or running
Job success with new dataset
Job success reusing an existing dataset
Job failure
Dataset referenced
Network or server error
Permission/authentication error
```

The current selection remains visible only while a refresh is explicitly in
progress. A failed refresh shows the real error and marks displayed data as
stale; it must not masquerade as fresh data.

## 9. Testing and Delivery Gates

### Quant

- JWT validation: valid user, expired token, invalid signature, wrong issuer,
  wrong audience, and non-Job-Service caller on internal routes.
- Dataset inventory filters and all lifecycle statuses.
- Latest-500 default window, custom range, cursor pagination, and exact OHLCV
  serialization.
- Complete 1m-to-higher-timeframe aggregation with no incomplete or gapped
  bars.
- Deterministic version generation, duplicate reuse, and immutable incremental
  lineage.
- Physical delete success, backtest reference block, scheduled job reference
  block, and atomic bar cleanup.
- CORS allowlist behavior.

### Job Service

- Keycloak client-credentials resolution from its own secret store.
- No raw Quant service token fallback or Kubernetes secret dependency.
- Backfill and incremental job creation, idempotency, terminal response
  mapping, and Job Service ownership of retries/timeouts.
- Job-reference check contract for deletion.

### Frontend

- API services use the Quant base URL for public data endpoints and Job Service
  only for dataset jobs.
- Candlestick mapper, timeframe/range state, `TableConfig<T>`, real errors,
  and delete-confirmation validation.
- `npm test` and production build pass.
- Playwright on Chromium authenticates through Keycloak, loads the chart,
  changes timeframe/range, submits backfill with intercepted real-shaped API
  responses, observes job status, validates delete handling, and verifies the
  mobile layout.

## 10. Acceptance Criteria

1. Any authenticated user can open `/quant-backtest/candles`.
2. The inventory shows existing datasets and their real lifecycle state.
3. The selected dataset renders 1m, 5m, 15m, 1h, and 4h candles without
   incomplete aggregation.
4. The default request loads the newest 500 candles; users can select a UTC
   range.
5. Backfill and incremental sync create Job Service runs, and Quant generates
   the returned dataset version.
6. Identical ingestion input reuses its existing dataset.
7. Incremental sync creates a new immutable complete dataset version.
8. Delete physically removes only unreferenced datasets and their bars.
9. All Quant access uses Keycloak; no `X-Service-Token` remains.
10. The browser never receives service-account credentials.
11. Unit, contract, integration, Angular, and Playwright gates pass.

## 11. Deliberate Simplification

The workspace supports Binance Spot and USD-M Futures because those are the
currently certified providers. Add more venues, candle annotations, and
dataset repair workflows only after the Keycloak migration and dataset-job
workflow are stable.
