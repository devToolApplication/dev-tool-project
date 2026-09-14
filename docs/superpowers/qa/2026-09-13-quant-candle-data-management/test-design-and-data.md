# Quant Candle Data Management - Test Design & Data Fixtures

**Document ID:** `QA-DESIGN-2026-09-13-CANDLE-DATA`  
**Feature Spec:** `docs/superpowers/specs/2026-09-13-quant-candle-data-management-design.md`  
**Plan:** `docs/superpowers/plans/2026-09-13-quant-candle-data-management.md`  
**QA Subagent:** `test-qa-agent`  

---

## 1. Locked Data Contracts & Schemas

### 1.1 Quant Inventory Response Envelope (`GET /api/v1/datasets`)

```json
{
  "traceId": "trace-quant-inv-001",
  "path": "/api/v1/datasets",
  "status": 200,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "items": [
      {
        "datasetVersion": "binance-usdm-btcusdt-202601-ready01",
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
      },
      {
        "datasetVersion": "binance-spot-ethusdt-202601-failed01",
        "provider": "BINANCE",
        "venue": "BINANCE",
        "assetClass": "CRYPTO",
        "marketType": "SPOT",
        "instrumentIds": ["ETHUSDT"],
        "timeframe": "1m",
        "start": "2026-01-01T00:00:00Z",
        "end": "2026-01-15T23:59:00Z",
        "barCount": 21600,
        "status": "FAILED",
        "createdAt": "2026-02-01T01:00:00Z",
        "completedAt": null,
        "ingestionMode": "BACKFILL",
        "parentDatasetVersion": null
      }
    ],
    "metadata": {
      "nextCursor": "cursor-inv-page-2",
      "hasMore": false,
      "direction": "after",
      "limit": 500
    }
  }
}
```

### 1.2 Quant Candle Response Envelope (`GET /api/v1/datasets/{datasetVersion}/candles`)

**Invariant:** All price and volume fields MUST be plain decimal strings without exponents.

```json
{
  "traceId": "trace-quant-cndl-002",
  "path": "/api/v1/datasets/binance-usdm-btcusdt-202601-ready01/candles",
  "status": 200,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "items": [
      {
        "timestamp": "2026-01-01T00:00:00Z",
        "instrumentId": "BTCUSDT-PERP",
        "open": "42000.10000000",
        "high": "42010.20000000",
        "low": "41990.00000000",
        "close": "42005.50000000",
        "volume": "12.34000000"
      },
      {
        "timestamp": "2026-01-01T00:01:00Z",
        "instrumentId": "BTCUSDT-PERP",
        "open": "42005.50000000",
        "high": "42025.00000000",
        "low": "42001.00000000",
        "close": "42018.75000000",
        "volume": "8.76500000"
      }
    ],
    "metadata": {
      "nextCursor": "cursor-cndl-page-2",
      "previousCursor": null,
      "hasMore": false,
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

### 1.3 Job Service User Dataset-Job Creation (`POST /v1/quant-backtest/dataset-jobs`)

Headers: `Idempotency-Key: idemp-backfill-001`, `Authorization: Bearer <user-jwt>`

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

Response (`201 Created`):

```json
{
  "traceId": "trace-job-create-001",
  "path": "/v1/quant-backtest/dataset-jobs",
  "status": 201,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "jobRunId": "68c04b0c2a6f36e5129c0001",
    "jobConfigCode": "quant-dataset-job-01",
    "status": "STARTED"
  }
}
```

### 1.4 Job Service User Job Detail with Terminal Downstream Error (`GET /v1/quant-backtest/dataset-jobs/{id}`)

Response (`200 OK`):

```json
{
  "traceId": "trace-job-detail-002",
  "path": "/v1/quant-backtest/dataset-jobs/68c04b0c2a6f36e5129c0001",
  "status": 200,
  "errorCode": null,
  "errorMessage": null,
  "data": {
    "jobRunId": "68c04b0c2a6f36e5129c0001",
    "jobConfigCode": "quant-dataset-job-01",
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

### 1.5 Quant Deletion Reservation Internal Contracts

#### Acquire Reservation: `POST /internal/v1/quant-dataset-deletion-reservations`
Response (`201 Created`):
```json
{
  "reservationId": "8c93af58-9f94-48cf-a79e-3d1aa9c6b5e6",
  "datasetVersion": "binance-usdm-btcusdt-202601-ready01",
  "leaseToken": "opaque-lease-token-12345",
  "expiresAt": "2026-09-13T12:02:00Z"
}
```

#### Release Reservation: `POST /internal/v1/quant-dataset-deletion-reservations/{reservationId}/release`
Request:
```json
{
  "datasetVersion": "binance-usdm-btcusdt-202601-ready01",
  "leaseToken": "opaque-lease-token-12345"
}
```
Response (`200 OK`):
```json
{
  "reservationId": "8c93af58-9f94-48cf-a79e-3d1aa9c6b5e6",
  "datasetVersion": "binance-usdm-btcusdt-202601-ready01",
  "released": true
}
```

---

## 2. Test Fixture Collections

### Fixture Set A: Datasets
- `DS-READY-USDM`: `binance-usdm-btcusdt-202601-ready01`, `marketType: USD_M_FUTURES`, `assetClass: CRYPTO`, `status: READY`, `barCount: 44640`.
- `DS-READY-SPOT`: `binance-spot-btcusdt-202601-ready02`, `marketType: SPOT`, `assetClass: CRYPTO`, `status: READY`, `barCount: 44640`.
- `DS-PROCESSING`: `binance-usdm-ethusdt-202602-proc01`, `marketType: USD_M_FUTURES`, `status: PROCESSING`, `barCount: 1200`.
- `DS-FAILED`: `binance-spot-solusdt-202601-fail01`, `marketType: SPOT`, `status: FAILED`, `barCount: 0`.

### Fixture Set B: Decimal String Validator Function
All assertions check wire format:
```typescript
function assertPlainDecimalString(value: unknown): void {
  expect(typeof value).toBe('string');
  expect(value).toMatch(/^\d+\.\d+$/);
  expect(value).not.toMatch(/[eE]/);
}
```


---

## 3. Playwright E2E UI Testing Design (QA-T8-REPAIR)

### 3.1 Test Architecture & Harness
- **Test File:** `web/dev-tool-web/e2e/quant-candle-data.spec.ts`
- **Runner:** Playwright Chromium (headless / real browser DOM engine)
- **Target Route:** `/quant-backtest/candles`
- **Auth Strategy:**
  - `handleKeycloakLoginIfPresent`: Automatically detects Keycloak login form (`#username`, `#password`, `#kc-login`), populates test credentials `lamld` / `Zzxx25102001`, submits authentication form.
  - Development bypass fallback: Injects `dangerously-skip-permissions: true` and `app-language: en` via `page.addInitScript`.
  - Live flow: Dedicated live suite executed when `RUN_LIVE_QUANT_CANDLE_E2E=true`; explicitly marked `BLOCKED` when local cluster is offline.

### 3.2 UI Component Coverage & Interaction Selectors
1. **Layout & Navigation:**
   - Page shell: `app-page-shell` with title and breadcrumb.
   - Action toolbar: `app-action-toolbar` with `new-backfill` and `refresh` actions.
   - Summary cards: 4 `app-summary-metric-card` components displaying Total Datasets, Ready Datasets, Total Bars, Active Ingestion.
   - Table: `app-table` with dataset versions, localized status badges, and action buttons.
2. **Filter Panel (`app-filter-panel`):**
   - Inputs: Provider text input with 250ms debounce (`searchDebounceMs`).
   - Actions: Apply button dispatches `provider=BINANCE`; reset button clears filter.
3. **Inspection Drawer & Multi-Timeframe Chart:**
   - Drawer: `app-drawer` rendered inside `.cdk-overlay-container` (`.app-drawer__panel`).
   - Chart: `app-candle-chart` with instrument ID header, timeframe selector group (`1m`, `5m`, `15m`, `1h`, `4h`), and table/chart view toggle.
4. **Dataset Job Dialog (`app-dataset-job-dialog`):**
   - Backfill mode: Activated from toolbar New Backfill; inputs for provider, instrument, start, and end datetime-local.
   - Incremental mode: Activated from row action menu; pre-populated readonly `baseDatasetVersion`.
5. **Dataset Delete Dialog (`app-dataset-delete-dialog`):**
   - Activated from row action menu.
   - Safety guard: Confirmation input requires typing exact dataset version; confirm button disabled until exact match.
6. **No-Fallback Rule Verification:**
   - Table empty state: Explicit `app-empty-state` rendered on empty array; zero fake fallback rows.
   - Table error state: `app-error-state` rendered with retry button; clicking retry recovers table.
   - Chart empty and error states: `.candle-chart__empty-box` and `.candle-chart__error-box` with retry.
7. **Mobile Viewport (< 768px):**
   - Viewport: 390x844px (iPhone 13).
   - Layout check: `document.body.scrollWidth <= 390` (zero horizontal overflow).
   - Drawer check: Expands to full mobile width (`100vw`).
   - Modal check: Dialog grid stacks (`grid-cols-1`).
