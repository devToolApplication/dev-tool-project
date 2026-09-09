# Quant Backtest FE Design

## Status

Approved design from the frontend brainstorming session on September 9, 2026.

## 1. Purpose

Add a Quant Backtest workspace to `web/dev-tool-web` for launching and
inspecting historical backtests without exposing Quant Service credentials to
the browser.

The frontend uses Keycloak-authenticated requests to a BFF module inside Job
Service. The BFF owns the user-facing API, delegates scheduling and execution
to existing Job Service application services, and calls Quant Service with the
internal service token.

```text
Browser / Keycloak
        |
        v
Job Service BFF
   |            |
   v            v
Job runtime   Quant Service
        \      /
         MongoDB
```

Job Service remains the authoritative owner of scheduling, retries, timeout,
and job status. Quant remains the owner of datasets, backtest domain results,
trades, orders, signals, equity, and metrics.

## 2. Approved scope

### In scope

- Quant Backtest navigation group.
- Runs Overview as the default screen.
- Four-step New Backtest guided wizard.
- Run immediately or schedule through Job Service.
- Run Detail with summary metrics and drill-down tabs.
- Strategy Library with strategy configuration inspection and validation.
- Ready dataset selection.
- Links to the existing Job Service UI for schedule administration.
- Responsive mobile-first layouts.
- Vietnamese and English translations.
- Shared UI components and `TableConfig<T>`.
- Unit, integration, and Playwright E2E tests.
- Explicit loading, empty, permission, validation, and error states.

### Out of scope

- Strategy CRUD.
- Arbitrary user-uploaded Python code.
- Live trading, paper trading, and order submission.
- Parameter optimization.
- A second scheduler or queue in the frontend or Quant Service.
- Direct browser calls to Quant internal endpoints.
- Generic JSON editing as the primary configuration experience.
- Live chart replay or tick-level visualization in v1.
- A separate Quant schedule-management screen.

## 3. Information architecture

Add a new menu group:

```text
Quant Backtest
├── Runs
└── Strategies
```

Routes:

```text
/quant-backtest/runs
/quant-backtest/runs/create
/quant-backtest/runs/:runId
/quant-backtest/strategies
```

The feature should follow the existing Angular module and route conventions
used by `service-management` and `workflow-studio`.

## 4. Experience decisions

### 4.1 Runs Overview

Use the approved Operations-first layout:

1. Page title, breadcrumb, and primary `New Backtest` action.
2. Four summary metrics:
   - Running.
   - Completed.
   - Win rate.
   - Net return.
3. Filter panel.
4. Shared data table.
5. Row click or view action opens Run Detail.

Recommended table columns:

```text
Run / Strategy
Job status
Quant outcome
Dataset / instrument
Net return
Max drawdown
Trades
Started
Actions
```

The Job Service status is authoritative for execution status. Quant result
status is shown as domain information and must not replace the job status.

Supported filters:

```text
Keyword
Job status
Strategy
Instrument
Date range
Trigger type
```

The page must use server-side pagination through the BFF. It must not create
fake rows when an API request fails.

### 4.2 New Backtest wizard

Use the approved Guided Wizard layout. The wizard has four steps:

#### Step 1: Setup

- Backtest name.
- Execution mode: `RUN_NOW` or `SCHEDULE`.
- Schedule configuration when `SCHEDULE` is selected.
- Optional description.

#### Step 2: Market data

- Ready dataset.
- Instrument IDs.
- Start and end timestamps.
- Base timeframe displayed as fixed `1m`.
- Dataset coverage and validation status.

Only datasets with status `READY` can be submitted.

#### Step 3: Strategy

- Strategy.
- Strategy configuration preset.
- Parameter fields derived from the strategy schema.
- Initial capital.
- Intrabar policy.
- Fee model.
- Slippage model and basis points.
- Server-side validation action.

The UI must not require the user to edit the complete command JSON. An
advanced read-only payload preview may be shown in Review for diagnostics.

#### Step 4: Review

Show:

- Execution mode and schedule.
- Dataset and date range.
- Strategy and effective parameters.
- Simulation configuration.
- Validation result.
- Idempotency-safe submit action.

Actions:

```text
Back
Save draft only when supported by the BFF
Run now
Schedule
Cancel
```

The submit button is disabled while the request is in progress. A successful
`RUN_NOW` submission navigates to the returned run detail. A successful
`SCHEDULE` submission shows the next execution time and links to the existing
Job Service job editor.

### 4.3 Run Detail

Use the approved Summary plus drill-down layout:

1. Header with run ID, strategy, dataset, date range, and status badge.
2. KPI strip:
   - Net return.
   - Max drawdown.
   - Sharpe.
   - Win rate.
   - Total trades.
3. Equity curve.
4. Tabs:
   - Trades.
   - Orders.
   - Signals.
   - Configuration.
5. Refresh action.
6. Error and incomplete-result states.

Trades, orders, signals, and equity use server-side cursor pagination. The
frontend must not load all result documents into memory.

The configuration tab shows the immutable effective input snapshot, runtime
metadata, dataset version, and simulation policy through `app-json-viewer`.

The chart is a read-only visualization. Use the existing chart dependency or
shared chart wrapper if available; do not add a new charting dependency.

### 4.4 Strategy Library

Use the approved Library plus Validate scope:

- List registered strategies.
- Show description and supported configuration presets.
- Open a detail drawer for parameters and data requirements.
- Validate a parameter set.
- Select a strategy/configuration from the wizard.

There is no create, update, or delete flow in v1.

## 5. Frontend architecture

Recommended feature structure:

```text
web/dev-tool-web/src/app/features/quant-backtest/
├── quant-backtest.module.ts
├── quant-backtest.routes.ts
├── api/
│   └── quant-backtest-api.service.ts
├── models/
│   ├── quant-backtest.model.ts
│   └── quant-backtest.config.ts
├── pages/
│   ├── runs/
│   ├── run-create/
│   ├── run-detail/
│   └── strategies/
└── services/
    ├── quant-backtest.mapper.ts
    └── quant-backtest-query.service.ts
```

Keep API DTOs separate from view models. Mapping must preserve backend
statuses, error codes, IDs, and timestamps without silently replacing missing
data.

Use signals for page state and existing Angular/RxJS patterns for HTTP calls.
Use `ActivatedRoute` and `Router` for route state and navigation.

Required shared components:

```text
app-page-shell
app-section-panel
app-action-toolbar
app-filter-panel
app-table
app-drawer
app-key-value-list
app-json-viewer
app-badge
app-dialog
app-button
app-copyable-text
```

Tables must be defined with `TableConfig<T>`. Custom cells must use
`customTemplates`; raw HTML tables are not allowed.

## 6. BFF contract required before implementation

The current Quant result APIs are internal and require `X-Service-Token`.
The current Job Service admin API can list configured jobs and trigger a
static job config, but it does not yet expose the complete user-facing
backtest flow. The FE implementation must wait for or implement the following
Job Service BFF contract.

### 6.1 Identifier ownership

`runId` in browser routes and BFF APIs always means the authoritative Job
Service `job_runs` ID. `backtestRunId` is the secondary Quant domain result ID.

The BFF resolves `backtestRunId` from the stored terminal job response before
calling Quant result endpoints. The browser must not infer, substitute, or
poll by `backtestRunId`.

### 6.2 User-facing run APIs

```http
GET  /v1/quant-backtest/runs
POST /v1/quant-backtest/runs
GET  /v1/quant-backtest/runs/{runId}
GET  /v1/quant-backtest/runs/{runId}/trades
GET  /v1/quant-backtest/runs/{runId}/orders
GET  /v1/quant-backtest/runs/{runId}/signals
GET  /v1/quant-backtest/runs/{runId}/equity
GET  /v1/quant-backtest/runs/{runId}/metrics
```

`GET /runs` must aggregate the authoritative Job Service run with the
associated Quant result summary. It must support pagination and the filters
used by Runs Overview.

`POST /runs` accepts the validated wizard payload and an execution mode:

```json
{
  "name": "BTC Momentum January",
  "executionMode": "RUN_NOW",
  "schedule": null,
  "strategyId": "ict_liquidity_reversal",
  "strategyConfigId": "ict-liquidity-reversal-default-v1",
  "datasetVersion": "binance-usdm-1m-202601-v1",
  "instrumentIds": ["BTCUSDT-PERP"],
  "start": "2026-01-01T00:00:00Z",
  "end": "2026-01-31T23:59:00Z",
  "initialCapital": "100000.00",
  "simulationConfiguration": {
    "intrabarPolicy": "CONSERVATIVE_STOP_FIRST",
    "feeModel": "BINANCE_USDM_V1",
    "slippageModel": "FIXED_BPS",
    "slippageBps": "1.0"
  }
}
```

For `RUN_NOW`, the BFF creates a disabled audit-retained Job Service config,
queues one manual execution, and returns:

```json
{
  "executionMode": "RUN_NOW",
  "jobConfigCode": "quant-backtest-run-01k4...",
  "jobRunId": "68c04b0c2a6f36e5129c0001",
  "status": "STARTED"
}
```

For `SCHEDULE`, the BFF creates an enabled Job Service config and returns:

```json
{
  "executionMode": "SCHEDULE",
  "jobConfigCode": "quant-backtest-schedule-01k4...",
  "enabled": true,
  "nextRunAt": "2026-09-10T02:00:00Z"
}
```

The generated configs use system-owned code prefixes and remain in the
existing `job_configs` collection for audit and schedule management. No new
frontend-owned persistence collection is introduced.

The BFF must preserve the Job Service ownership boundary instead of making the
browser call generic `run-now` routes or construct scheduler internals.

### 6.3 Strategy and dataset APIs

```http
GET  /v1/quant-backtest/strategies
GET  /v1/quant-backtest/strategies/configs/{configId}
POST /v1/quant-backtest/strategies/validate
GET  /v1/quant-backtest/datasets?status=READY
```

The strategy response must expose enough schema metadata for the wizard to
render typed fields. If the current Quant registry only exposes preset
parameters, the BFF or Quant public contract must add field metadata before
dynamic forms are implemented.

The BFF calls Quant internal result and strategy APIs with the configured
service authentication. Browser requests use the existing Keycloak user
authentication and role checks.

### 6.4 Error envelope

The BFF must return a stable envelope that preserves Quant and Job Service
codes:

```json
{
  "code": "DATASET_NOT_READY",
  "message": "Dataset is not ready",
  "correlationId": "job-run-id",
  "fieldErrors": []
}
```

The FE displays the real code and message. It must not convert failed requests
into successful empty states or mock data.

### 6.5 Scheduling dependency

The generic Job Service scheduler currently stores static target bodies. A
Quant-specific BFF command is required to bind wizard input to a job execution
while preserving Job Service ownership of scheduling, retry, timeout, and
status. The frontend must not construct scheduler internals or depend on
direct MongoDB access.

The dedicated Quant workspace creates schedules but does not duplicate the
existing Job Service schedule editor. After creation, users manage enable,
disable, cron, retry, and deletion through the Job Service UI.

## 7. State and error behavior

Required states:

```text
Initial loading
Refreshing
Empty result
Validation error
Permission denied
Network/server error
Job running
Job succeeded
Job failed
Quant result unavailable
Partial result loading
```

Rules:

- Show Job Service status as the execution authority.
- Show Quant result absence explicitly when a job succeeded without a result
  record yet.
- Keep the last successful view only while a refresh request is visibly in
  progress; do not present it as fresh data after a failed refresh.
- Preserve backend error codes in toast or inline error content.
- Disable duplicate submit and use the server-provided idempotency behavior.
- Do not poll Quant for job status. Refresh job status through the BFF.
- Do not expose `X-Service-Token`, internal URLs, or service credentials in
  browser code.

## 8. Internationalization and accessibility

Add:

```text
web/dev-tool-web/src/app/core/i18n/features/quant-backtest.i18n.json
```

Register both `vi` and `en` dictionaries in `I18nService`.

Translation coverage includes page titles, breadcrumbs, table columns, form
labels, validation messages, status labels, error codes, empty states, chart
labels, and action confirmations.

Accessibility requirements:

- Keyboard navigation for wizard steps, tabs, drawers, tables, and actions.
- Visible `:focus-visible` indicators.
- Labels associated with every form control.
- Status badges have text, not color only.
- Charts include a text summary or accessible data table.
- Responsive content remains usable at mobile widths.
- Touch targets remain at least the project standard.

## 9. Testing strategy

### Unit tests

- View-model mappers preserve IDs, statuses, timestamps, and error codes.
- Run table configuration uses valid `TableConfig<T>`.
- Wizard validation blocks invalid dates, capital, dataset, and strategy input.
- Strategy parameter validation maps field errors correctly.
- Execution mode switches schedule fields and required validators.
- Status and error presentation maps all supported backend states.
- Pagination and cursor handling preserve query state.

### Integration tests

- Runs page loads BFF data and renders server-side pagination.
- New Backtest submits `RUN_NOW` and `SCHEDULE` payloads correctly.
- Strategy validation displays a real backend validation error.
- Run Detail loads metrics and each result tab through the BFF.
- Failed BFF responses show the backend error envelope without fallback data.
- Navigation and route parameters preserve selected run IDs.

### Playwright E2E

- Navigate to Runs Overview.
- Open the New Backtest wizard.
- Complete a valid run-now flow with mocked BFF responses.
- Complete a scheduled flow with mocked BFF responses.
- Open Run Detail and inspect metrics, chart summary, and result tabs.
- Validate keyboard navigation and mobile layout.
- Verify no browser request contains `X-Service-Token`.

## 10. Delivery phases

### Phase 0: Backend contract

- Finalize Job Service BFF endpoints.
- Add dynamic Quant command binding for run-now and schedule.
- Add dataset listing and strategy schema metadata.
- Add contract tests for the user-facing BFF.

### Phase 1: Feature shell and Runs Overview

- Add feature module, routes, navigation, i18n, models, and API service.
- Implement Runs Overview with shared components and server pagination.
- Add loading, empty, error, and permission states.

### Phase 2: Guided wizard

- Implement four steps and field validation.
- Integrate dataset and strategy APIs.
- Add run-now and schedule submission.
- Add duplicate-submit and error handling.

### Phase 3: Run Detail

- Implement summary metrics and equity chart.
- Implement paginated trades, orders, signals, and configuration tabs.
- Add refresh and incomplete-result handling.

### Phase 4: Strategy Library and hardening

- Implement strategy list, detail drawer, and validation.
- Add unit, integration, and Playwright E2E tests.
- Run `npm run test`, build, and the configured Playwright suite.
- Verify mobile-first behavior and accessibility.

## 11. Acceptance criteria

1. Users can open Quant Backtest from the main navigation.
2. Runs Overview loads real BFF data with server-side pagination and filters.
3. Users can create both immediate and scheduled backtests through the guided
   wizard.
4. The browser never receives or sends the Quant service token.
5. Job Service remains the displayed authority for job execution status.
6. Run Detail displays metrics and paginated trades, orders, signals, equity,
   and configuration from BFF endpoints.
7. Strategy Library lists registered strategies and validates configuration.
8. Failed requests show the backend error code/message and never render fake
   fallback data.
9. The UI uses shared components, `TableConfig<T>`, i18n, responsive layout,
   and accessible interaction patterns.
10. Unit, integration, and Playwright E2E tests pass.

## 12. Deliberate simplification

No strategy CRUD, optimization, live replay, or custom chart-builder is
included. Add those only after the BFF contract, core run workflow, and
result retrieval are stable.
