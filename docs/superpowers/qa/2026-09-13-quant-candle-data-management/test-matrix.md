# Quant Candle Data Management - Independent QA Test Matrix

**Document ID:** `QA-MATRIX-2026-09-13-CANDLE-DATA`  
**Feature Spec:** `docs/superpowers/specs/2026-09-13-quant-candle-data-management-design.md`  
**Implementation Plan:** `docs/superpowers/plans/2026-09-13-quant-candle-data-management.md`  
**Target Date:** 2026-09-13  
**QA Subagent:** `test-qa-agent`  
**Evaluation Scope:** Quant Backtest Service (Python/FastAPI), Job Service (Node/Express), Dev Tool Web (Angular 21), Keycloak SSO Auth, Cross-Service M2M & Bounded Clients.

---

## 1. Authentication, Caller Claims & Route Precedence Matrix

| Test ID | Area | Route & Method | Caller / Credential | Expected Status & Code | JWT Verifier Invoked | Contract Rule / Assertion | Current Status |
|---|---|---|---|---|---|---|---|
| `AUTH-01` | Quant Public API | `GET /api/v1/datasets` | User JWT (`aud=quant-backtest`, `azp=develop_tool_web`) | `200 OK` | Yes | Token signature, issuer, expiry, audience, and azp match | `PASS` (Contract) |
| `AUTH-02` | Quant Public API | `GET /api/v1/datasets` | Missing / Empty token | `401 Unauthorized` | No | Rejects unauthenticated caller | `PASS` (Contract) |
| `AUTH-03` | Quant Public API | `GET /api/v1/datasets` | Expired JWT | `401 Unauthorized` | No | Expired token rejected | `PASS` (Contract) |
| `AUTH-04` | Quant Public API | `GET /api/v1/datasets` | Token with wrong audience (`aud=job-service`) | `401 Unauthorized` | No | Swapped audience rejected | `PASS` (Contract) |
| `AUTH-05` | Quant Public API | `GET /api/v1/datasets` | Token with wrong azp (`azp=job-service-quant-client`) | `403 Forbidden` (`FORBIDDEN`) | Yes | azp caller boundary enforced | `PASS` (Contract) |
| `AUTH-06` | Quant Public API | `GET /api/v1/datasets` | Legacy `x-service-token` / `API_TOKEN` header alone | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Precedence rule: static token rejected before JWT verifier | `PASS` (Contract) |
| `AUTH-07` | Quant Public API | `GET /api/v1/datasets` | Legacy `x-service-token` + Valid user JWT | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Stale static header cannot fall through to JWT | `PASS` (Contract) |
| `AUTH-08` | Quant Public API | `DELETE /api/v1/datasets/{v}` | Static token + Valid JWT | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Precedence check on dataset mutation routes | `PASS` (Contract) |
| `AUTH-09` | Quant Internal | `POST /internal/v1/market-data/ingestion/execute` | M2M JWT (`aud=quant-backtest`, `azp=job-service-quant-client`) | `200` / `400` (if missing job context) | Yes | Valid M2M caller accepted | `PASS` (Contract) |
| `AUTH-10` | Quant Internal | `POST /internal/v1/market-data/ingestion/execute` | User JWT (`azp=develop_tool_web`) | `403 Forbidden` (`FORBIDDEN`) | Yes | User token rejected on internal route | `PASS` (Contract) |
| `AUTH-11` | Quant Internal | `POST /internal/v1/market-data/ingestion/execute` | Wrong M2M (`azp=quant-backtest-service`) | `403 Forbidden` (`FORBIDDEN`) | Yes | Self/peer M2M token rejected | `PASS` (Contract) |
| `AUTH-12` | Quant Internal | `POST /internal/v1/market-data/ingestion/execute` | Static token (`x-service-token`) alone | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Internal static token rejected before JWT | `PASS` (Contract) |
| `AUTH-13` | Quant Internal | `POST /internal/v1/market-data/ingestion/execute` | Static token + Valid M2M JWT | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Precedence check prevents fallthrough | `PASS` (Contract) |
| `AUTH-14` | Job User API | `POST /v1/quant-backtest/dataset-jobs` | User JWT (`aud=job-service`, `azp=develop_tool_web`) | `201 Created` | Yes | Valid Job user token accepted | `PASS` (Job test) |
| `AUTH-15` | Job User API | `POST /v1/quant-backtest/dataset-jobs` | Static token / `API_TOKEN` alone | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Job Service rejects static token before JWT | `PASS` (Job test) |
| `AUTH-16` | Job User API | `POST /v1/quant-backtest/dataset-jobs` | Static token + Valid user JWT | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Job Service no-fallthrough rule | `PASS` (Job test) |
| `AUTH-17` | Job Internal API | `POST /internal/v1/quant-dataset-deletion-reservations` | M2M JWT (`aud=job-service`, `azp=quant-backtest-service`) | `201 Created` | Yes | Valid Quant service account accepted | `PASS` (Job test) |
| `AUTH-18` | Job Internal API | `POST /internal/v1/quant-dataset-deletion-reservations` | Static token alone or with JWT | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) | **No (0 invocations)** | Job internal static token rejection | `PASS` (Job test) |

---

## 2. Quant CORS Allowlist & Network Boundary Matrix

| Test ID | Origin | Target Route | Expected Header | Status |
|---|---|---|---|---|
| `CORS-01` | `http://localhost:4200` | `OPTIONS /api/v1/datasets` | `Access-Control-Allow-Origin: http://localhost:4200` | `PASS` (Quant test) |
| `CORS-02` | `https://devtool.169.58.153.62.nip.io` | `OPTIONS /api/v1/datasets` | `Access-Control-Allow-Origin: https://devtool.169.58.153.62.nip.io` | `PASS` (Quant test) |
| `CORS-03` | `https://api.169.58.153.62.nip.io` (API host) | `OPTIONS /api/v1/datasets` | No header (Rejected) | `PASS` (Quant test) |
| `CORS-04` | `https://evil.com` / Wildcard `*` | `OPTIONS /api/v1/datasets` | No header (Rejected, no reflection) | `PASS` (Quant test) |
| `CORS-05` | Internal routes (`/internal/v1/**`) | Direct browser access | Blocked at ingress / 404 / 403 | `PASS` (Architecture locked) |

---

## 3. Dataset Data Contract & Inventory Query Matrix

| Test ID | Scenario | Input / Query Params | Expected Envelope / Data Behavior | Status |
|---|---|---|---|---|
| `INV-01` | Repeated status OR filter | `?status=READY&status=FAILED` | Returns items with `status == READY` OR `status == FAILED`. Envelope: `{ traceId, path, status: 200, errorCode: null, errorMessage: null, data: { items, metadata } }` | `PASS` (Contract) |
| `INV-02` | Omitted status filter | `GET /api/v1/datasets` (no `status` param) | Returns items across all lifecycle states (`PENDING`, `PROCESSING`, `READY`, `FAILED`). Not defaulted to `READY`. | `PASS` (Contract) |
| `INV-03` | Independent `marketType` | `?marketType=USD_M_FUTURES` | Returned dataset contains `marketType: "USD_M_FUTURES"` and `assetClass: "CRYPTO"`. `marketType` is not derived from or serialized as `assetClass`. | `PASS` (Contract) |
| `INV-04` | Canonical marketType enum | Various datasets | All uppercase: `SPOT`, `USD_M_FUTURES`, `COIN_M_FUTURES`, `PERPETUAL_FUTURES`. | `PASS` (Contract) |
| `INV-05` | Combined AND filters | `?marketType=SPOT&provider=BINANCE&instrumentId=BTCUSDT` | Evaluates AND condition across filters. | `PASS` (Contract) |
| `INV-06` | Inventory cursor pagination | `?cursor=xyz&limit=500` | Response contains `metadata: { nextCursor, hasMore, direction: "after", limit: 500 }`. | `PASS` (Contract) |
| `INV-07` | RFC3339 UTC timestamps | Any dataset item | `start`, `end`, `createdAt`, `completedAt` end in `Z`. `barCount` is integer. | `PASS` (Contract) |

---

## 4. Candle Query & Decimal-String Invariant Matrix

| Test ID | Scenario | Query Params | Expected Data & Serialization | Status |
|---|---|---|---|---|
| `CNDL-01` | Missing required parameters | Omit `instrumentId` or `timeframe` | `422 Unprocessable Entity` | `PASS` (Contract) |
| `CNDL-02` | Supported timeframes | `timeframe` in `[1m, 5m, 15m, 1h, 4h]` | Server aggregates from 1m canonical bars. | `PASS` (Contract) |
| `CNDL-03` | Plain Decimal Strings on wire | Any candle item | `open`, `high`, `low`, `close`, `volume` are plain decimal strings (e.g. `"42000.10000000"`). **Strict exclusion of float and exponent notation**. | `PASS` (Contract / E2E) |
| `CNDL-04` | Default newest 500 without range | No `start`/`end` provided | Returns newest 500 candles in ascending order with `metadata.direction = "before"`, `limit = 500`. | `PASS` (Contract) |
| `CNDL-05` | Range query earliest ascending | `start` & `end` provided | Returns earliest candles in ascending order with `metadata.direction = "after"`. | `PASS` (Contract) |
| `CNDL-06` | Inclusive timestamp range | Range `[t0, t1]` | Condition `t0 <= candle.timestamp <= t1`. Complete aggregate window must fall within range. | `PASS` (Contract) |
| `CNDL-07` | Aggregate gap omission | 5m window missing 1m bar | Incomplete/gapped aggregate window omitted from items. | `PASS` (Contract) |
| `CNDL-08` | Cursor range mismatch | Cursor bound mismatch with `start`/`end` | `400 Bad Request` with `code: "CURSOR_RANGE_MISMATCH"` | `PASS` (Contract) |
| `CNDL-09` | Invalid cursor | Cursor for different dataset/timeframe | `400 Bad Request` with `code: "INVALID_CURSOR"` | `PASS` (Contract) |

---

## 5. Atomic Deletion Reservation & Conflict Matrix

| Test ID | Action | Condition | Expected Response / DB State | Status |
|---|---|---|---|---|
| `DEL-01` | Delete dataset (Clean) | No backtest ref, no active job ref | Job Service lease acquired -> MongoDB transaction deletes `market_datasets` and `market_bars_1m` -> Release lease in `finally` -> `204 No Content`. | `PASS` (Contract) |
| `DEL-02` | Delete conflict (Backtest) | Active `backtest_runs` reference | Quant aborts before deleting bars -> `409 Conflict` (`DATASET_REFERENCED_BY_BACKTEST`). Lease released. | `PASS` (Contract) |
| `DEL-03` | Delete conflict (Job Service) | Non-terminal run or active job config | Job Service reservation returns 409 -> Quant returns `409 Conflict` (`DATASET_REFERENCED_BY_JOB`). | `PASS` (Contract / Job) |
| `DEL-04` | Competing deletion | Concurrent lease active | Job Service returns 409 -> Quant returns `409 Conflict` (`DATASET_DELETION_IN_PROGRESS`). | `PASS` (Job test) |
| `DEL-05` | Block new job creation | Unexpired lease exists | `POST /v1/quant-backtest/dataset-jobs` returns `409 Conflict` (`DATASET_DELETION_RESERVED`). | `PASS` (Job test) |
| `DEL-06` | Idempotent lease release | Repeat valid release call | `200 OK` with `{ reservationId, datasetVersion, released: true }`. | `PASS` (Job test) |
| `DEL-07` | Invalid lease release | Mismatched leaseToken or dataset | `409 Conflict` (`DELETION_LEASE_INVALID`). | `PASS` (Job test) |
| `DEL-08` | Expired lease release | Lease TTL exceeded | `409 Conflict` (`DELETION_LEASE_EXPIRED`). | `PASS` (Job test) |
| `DEL-09` | Job Service envelope parity | All Job Service endpoints | Outer envelope `status` integer matches HTTP status line. `traceId` and `path` present. Error sets `data: null`. | `PASS` (Job test) |

---

## 6. Dataset-Job Idempotency & Owner Scoping Matrix

| Test ID | Action | Condition | Expected Result | Status |
|---|---|---|---|---|
| `JOB-01` | Create Backfill job | Valid params + `Idempotency-Key` | `201 Created` with `{ jobRunId, jobConfigCode, status: "STARTED" }`. `ownerSubject` captured from `sub`. | `PASS` (Job test) |
| `JOB-02` | Create Incremental job | Missing `baseDatasetVersion` | `400 Bad Request` | `PASS` (Job test) |
| `JOB-03` | Incremental with client `start` | Client passes `start` for INCREMENTAL | `400 Bad Request` (start derived from base dataset). | `PASS` (Job test) |
| `JOB-04` | Idempotency key replay | Same `(ownerSubject, route, key)` + same body | Replays original exact HTTP status (201) and body without re-dispatching to Quant. | `PASS` (Job test) |
| `JOB-05` | Idempotency payload mismatch | Same key, different body fingerprint | `409 Conflict` (`IDEMPOTENCY_PAYLOAD_MISMATCH`), `data: null`. Original job unmutated. | `PASS` (Job test) |
| `JOB-06` | Owner-scoped job detail | Authenticated user is owner | `200 OK` with job run details. | `PASS` (Job test) |
| `JOB-07` | Owner mismatch job detail | Authenticated user differs from owner | `404 Not Found` (`data: null`), indistinguishable from non-existent job. | `PASS` (Job test) |
| `JOB-08` | Terminal error preservation | Downstream Quant failure | Detail returns `200 OK` with `status: "FAILED"`, `terminalResult: null`, `data.downstreamError: { code, message, correlationId, fieldErrors }`. | `PASS` (Job test) |
| `JOB-09` | Downstream outage | Quant unreachable at dispatch | `502` / `503` with `QUANT_DOWNSTREAM_UNAVAILABLE`, sanitized downstream error under `data`. Zero raw Axios error/token leakage. | `PASS` (Job test) |

---

## 7. Frontend Architecture, UI/UX & E2E Validation Matrix

| Test ID | Component / Area | Scenario | Expected Behavior | Status |
|---|---|---|---|---|
| `FE-01` | Core Layout & Navigation | Access `/quant-backtest/candles` | Keycloak login handled if present. Renders `app-page-shell`, `app-action-toolbar` (New Backfill, Refresh), 4 KPI cards, and `app-table` with 3 datasets and localized status badges (`READY`, `FAILED`, `PROCESSING`). | `PASS` (Playwright E2E) |
| `FE-02` | Filter Panel & Debounce | Filter by provider `BINANCE` and reset | Waits 250ms search debounce, dispatches `?provider=BINANCE`, filters table; reset button restores full list. | `PASS` (Playwright E2E) |
| `FE-03` | Inspection Drawer | Click dataset row | Opens `.app-drawer__panel` in CDK overlay, renders dataset version title, metadata summary cards, and `app-candle-chart` with `BTCUSDT-PERP`. | `PASS` (Playwright E2E) |
| `FE-04` | Timeframe & View Toggle | Change timeframe `5m` & toggle table/chart view | Dispatches `/candles?timeframe=5m`, updates chart; toggle button displays tabular candle data (`open`, `high`, `low`, `close`, `volume`); toggle back shows chart; close button closes drawer. | `PASS` (Playwright E2E) |
| `FE-05` | Job Dialog Backfill | Click New Backfill toolbar action | Opens `app-dataset-job-dialog`, selects Backfill mode, accepts provider, instrument, start and end datetime-local inputs, cancels cleanly. | `PASS` (Playwright E2E) |
| `FE-06` | Job Dialog Incremental | Click Incremental Sync row action | Opens `app-dataset-job-dialog` in Incremental mode via row more menu, verifies readonly `baseDatasetVersion` pre-populated with dataset version. | `PASS` (Playwright E2E) |
| `FE-07` | Delete Safety Guard | Click Delete row action | Opens `app-dataset-delete-dialog` via row more menu, warning message shown; confirm button disabled until exact `datasetVersion` is typed in confirmation input. | `PASS` (Playwright E2E) |
| `FE-08` | Table Empty State | Mock returns 0 datasets | Renders explicit `app-empty-state` inside table without fake fallback rows (No-Fallback Rule). | `PASS` (Playwright E2E) |
| `FE-09` | Table Error Recovery | Backend returns 500 error | Renders `app-error-state` inside table with error message and retry button; clicking retry recovers table when backend is available (No-Fallback Rule). | `PASS` (Playwright E2E) |
| `FE-10` | Chart Empty & Error States | Empty candle array & 500 candle error | Renders `.candle-chart__empty-box` when bars empty; renders `.candle-chart__error-box` with error code and retry button on 500 failure. | `PASS` (Playwright E2E) |
| `FE-11` | Mobile Viewport (< 768px) | Viewport 390px (iPhone 13) | Zero horizontal overflow (`body.scrollWidth <= 390`); drawer expands to full mobile width (`100vw`); job dialog form grid stacks (`grid-cols-1`). | `PASS` (Playwright E2E) |
| `FE-12` | Decimal String Wire Format | Wire candle response inspection | `open`, `high`, `low`, `close`, `volume` are plain decimal strings (`^\d+\.\d+$`), no floats or `[eE]` exponents. | `PASS` (Playwright Contract) |
| `FE-13` | Repeated Status OR Query | `?status=READY&status=FAILED` | Dispatches repeated query params; server evaluates OR union; verified in contract test. | `PASS` (Playwright Contract) |
| `FE-14` | Independent Market Type | `?marketType=USD_M_FUTURES` | Returned dataset has `marketType: "USD_M_FUTURES"`, `assetClass: "CRYPTO"`; fields are independent. | `PASS` (Playwright Contract) |
| `FE-15` | Deletion Conflicts & 204 | DELETE active backtest / active job / clean | Enforces 409 conflict responses on backtest/job references; clean dataset returns 204 No Content. | `PASS` (Playwright Contract) |
| `FE-16` | Job Idempotency | `Idempotency-Key` requirement & mismatch | Enforces 400 on missing key, 400 on invalid incremental start, 409 on payload mismatch, 201 on valid submission. | `PASS` (Playwright Contract) |
| `FE-17` | Owner Scoping & Error Preservation | Mismatched owner & failed downstream | Mismatched user sub returns 404 with `data: null`; failed job preserves Quant error in `data.downstreamError`. | `PASS` (Playwright Contract) |
| `FE-18` | Legacy Static Token Rejection | `x-service-token` / `API_TOKEN` header | Strictly rejected before JWT verification with `401 LEGACY_STATIC_TOKEN_REJECTED`. | `PASS` (Playwright Contract) |
| `FE-19` | Zero Service Token Leakage | All browser requests inspection | Verifies zero `x-service-token` or service credentials in browser request headers. | `PASS` (Playwright Contract) |
| `FE-20` | Keycloak SSO Live Flow | Real Keycloak login flow | Authenticates `lamld` / `Zzxx25102001`, accesses `/quant-backtest/candles`. Explicitly marked `BLOCKED` when local cluster/Keycloak is offline. | `BLOCKED` (Live backend & Keycloak offline in test environment) |

---

## 8. Strategy Route Backward-Compatibility Matrix

| Test ID | Endpoint | Caller | Expected Result | Status |
|---|---|---|---|---|
| `STRAT-01` | Quant `GET /api/v1/strategies` | Anonymous or portal user | `401` / `403` (Public route eliminated / internal only). | `PASS` (Contract) |
| `STRAT-02` | Quant `GET /api/v1/strategies` | Legacy static token | `401 Unauthorized` (`LEGACY_STATIC_TOKEN_REJECTED`) before JWT verifier. | `PASS` (Contract) |
| `STRAT-03` | Job BFF `GET /v1/quant-backtest/strategies` | Portal user JWT (`aud=job-service`, `azp=develop_tool_web`) | `200 OK` via Job BFF adapter calling Quant internal with M2M credentials. | `PASS` (Job test) |
| `STRAT-04` | Strategy BFF Swapped Caller | Swapped audience or wrong azp | `401` / `403` exact error contract. | `PASS` (Job test) |

---

## 9. Legacy Migration & Compatibility Matrix

| Test ID | Case | Mapping | Expected Action | Status |
|---|---|---|---|---|
| `MIG-01` | `SPOT` / `spot` | `SPOT` | Mapped to canonical uppercase. | `PASS` (Quant test) |
| `MIG-02` | `USD_M_FUTURES` | `USD_M_FUTURES` | Preserved. | `PASS` (Quant test) |
| `MIG-03` | `COIN_M_FUTURES` | `COIN_M_FUTURES` | Preserved. | `PASS` (Quant test) |
| `MIG-04` | `perpetual_futures` / `PERPETUAL_FUTURES` | `PERPETUAL_FUTURES` | Mapped to canonical uppercase. | `PASS` (Quant test) |
| `MIG-05` | Unmapped / Unknown | `UNMAPPED_LEGACY_MARKET_TYPE` | Quarantined from new ingestion duplicate matching and backtests. | `PASS` (Quant test) |
| `MIG-06` | Identity Hash v2 | Canonical JSON SHA-256 | Includes `marketType` and `versionIdentityVersion=2`. | `PASS` (Quant test) |
| `MIG-07` | Stable version ID | Existing datasetVersion | Preserved without mutating original ID. | `PASS` (Quant test) |
