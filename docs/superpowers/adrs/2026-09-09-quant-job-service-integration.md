# ADR: Quant Integration with Job-Service Outbound HTTP Execution

## Status

Accepted on 2026-09-09 for `QUANT-BACKTEST-V1`.

## Decision IDs

- `ARCH-BOUNDARY-QBT-001`: `job-service` remains sole owner of schedule, queue,
  retry, timeout, concurrency and authoritative job status.
- `ARCH-CONTRACT-QBT-001`: Quant commands are synchronous terminal HTTP calls.
- `ARCH-CONTRACT-QBT-002`: Per-run context is injected as reserved HTTP headers.
- `ARCH-OPTIONS-QBT-001`: Three execution-ID transport options were evaluated.
- `ARCH-MODULE-STRUCT-QBT-001`: Integration code remains inside existing module
  boundaries.

## Context

`job-service` currently creates a `job_runs` record before outbound execution,
then invokes Axios with configured `target.url`, static `target.headers`, static
`target.body` and a resolved request timeout. The same execution method owns
retry and records `RUNNING`, `SUCCESS`, `FAILED` or `SKIPPED`.

The static target configuration cannot provide values that change for each job
run. Therefore it cannot directly supply a unique `jobRunId`,
`correlationId` or `idempotencyKey`. Quant requires stable per-run values so a
lost response or retried HTTP attempt cannot create duplicate datasets or
backtests.

The approved topology remains one Quant modular monolith and one `quant-api`
process. This ADR does not approve a Quant scheduler, worker, Redis, Celery,
message queue or `202 Accepted` job API.

## Options

| Option | Advantages | Disadvantages | Complexity | Performance and scalability | Maintainability and operations |
|---|---|---|---|---|---|
| A. Static configured body/headers | No `job-service` code change; works with the current configuration model | Cannot carry per-run IDs; retries across scheduled executions share values; unsafe idempotency; weak trace correlation | Low initial effort, high downstream workaround cost | No runtime overhead, but duplicate prevention does not scale safely | Operationally ambiguous; every job config must invent static identifiers |
| B. Job-context templating or reserved header injection | Uses the existing run created before HTTP; retries reuse one identity; preserves generic outbound execution; no Quant job API | Requires a small `job-service` executor change and contract tests | Low | Constant header overhead; scales with existing executor; no new runtime component | Centralized and testable; reserved headers avoid template syntax and config drift |
| C. Quant-generated execution IDs | No dynamic request fields required; Quant can generate domain IDs | Quant cannot know the authoritative job run ID; a lost first response makes retries ambiguous; risks a second job identity/state model | Medium | Requires fingerprint reconciliation or lookup logic under concurrency | Cross-service diagnostics weaken; ownership and incident handling become harder |

## Decision

Select **Option B: reserved job-context header injection**, limited to three
system-owned headers. Header injection is selected instead of general body
templating because v1 needs only execution context, and a generic expression
language would add validation, escaping and security surface without another
approved use case. Injection is explicitly enabled per target with
`target.injectJobContext: true`; the field defaults to `false`.

Reject Option A because static values cannot satisfy per-run correlation or
idempotency. Reject Option C because Quant-generated IDs are valid only as
domain identifiers; they cannot replace the authoritative `job-service` run ID
or safely identify a retried outbound attempt after a lost response.

## Locked Contract

After `job-service` creates `job_runs`, every Quant command attempt includes:

```http
X-Job-Run-Id: <String(job_runs._id)>
X-Correlation-Id: <same value as X-Job-Run-Id in v1>
Idempotency-Key: job-run:<X-Job-Run-Id>
```

The `JobTarget` contract adds:

```text
injectJobContext: boolean = false
```

Quant job configurations set it to `true`. The executor reuses the exact header
values for all retries of one run. Reserved headers override configured target
and authentication headers and cannot be provided by job configuration.
Authentication is resolved normally; system context injection occurs last.

Quant command bodies remain static domain input. Quant validates the headers,
persists them as trace metadata, and generates only domain identifiers:
`datasetVersion` and `backtestRunId`.

Quant success returns `200`. It must not return `202`. Result bodies avoid the
generic top-level fields `runId`, `status` and `progressTopic` because current
`job-service` interprets them as asynchronous downstream task metadata.

## Timeout and Status Mapping

The job configuration schema caps `target.timeoutMs` at `300000` ms. Quant has
a hard internal deadline of `285000` ms. The 15-second margin covers response
serialization and transport before the outbound Axios timeout.

| Quant/transport outcome | HTTP | Retry with current default policy | Final `job-service` status |
|---|---:|---|---|
| Terminal success | `200` | No | `SUCCESS` |
| Deterministic validation/not-found failure | `400`, `404`, `422` | No | `FAILED` |
| Idempotency conflict | `409` | No | `FAILED` |
| Rate limited | `429` | Yes | `FAILED` after attempts exhaust |
| Backtest engine or result persistence failure | `500` | Yes | `FAILED` after attempts exhaust |
| Provider unavailable | `502` | Yes | `FAILED` after attempts exhaust |
| Database unavailable or duplicate still running | `503` | Yes | `FAILED` after attempts exhaust |
| Quant internal deadline | `504` | Yes | `FAILED` after attempts exhaust |
| Network/Axios timeout | No response | Yes | `FAILED` after attempts exhaust |

The current executor does not map Axios timeout to the declared `TIMEOUT`
status. This ADR locks documentation to current behavior rather than requiring
a status-model change. Quant does not write or mirror job status.

Commands estimated not to complete within 285 seconds are split into smaller
job configurations or rejected with
`422 COMMAND_TOO_LARGE_FOR_SYNC_WINDOW`. Long-running asynchronous execution is
outside v1.

## Idempotency and Failure Semantics

The Quant fingerprint includes endpoint, canonical JSON body and
`X-Job-Run-Id`.

- Same key and fingerprint after completion returns the stored terminal result.
- Same key with a different fingerprint returns
  `409 IDEMPOTENCY_KEY_REUSED`.
- Same key and fingerprint while executing returns
  `503 COMMAND_IN_PROGRESS` with `Retry-After`.
- Quant cancels domain work by its 285-second deadline and does not continue
  detached work.
- Raw exceptions stay in logs; HTTP errors use the stable envelope documented
  in the Quant design.

## Ownership Boundaries

| Concern | Owner |
|---|---|
| Cron schedule, manual trigger, queueing and concurrency | `job-service` |
| HTTP attempts, backoff, outbound timeout and job status | `job-service` |
| `jobRunId`, `correlationId`, `idempotencyKey` generation | `job-service` |
| Binance ingestion and dataset publication | Quant `market_data` module |
| Backtest execution and result persistence | Quant `backtest` module |
| `datasetVersion` and `backtestRunId` | Quant |
| Java/BPMN job monitoring | `job-service` APIs |
| Domain result retrieval | Quant result query APIs |

The authoritative ingestion run is the `job-service.job_runs` record. Quant
stores source job metadata on `market_datasets`; it does not own an
`ingestion_runs` scheduler collection. `backtest_runs` is a domain execution
record, not a second scheduler state machine.

## Module Folder Blueprint

No new service or cross-module dependency is introduced.

```text
services/job-service/src/modules/
|-- job-execution/
|   |-- jobExecutionService.ts
|   `-- policies/
|-- job-config/
|   |-- jobScheduler.ts
|   `-- jobScheduler.schemas.ts
`-- outbound-auth/
```

The reserved header injection belongs in `job-execution` after run creation and
authentication resolution. `job-config` owns the opt-in
`target.injectJobContext` type and validation with a backward-compatible
`false` default. Authentication remains isolated in `outbound-auth`.

```text
services/quant-backtest/app/
|-- api/v1/
|   `-- internal_commands.py
|-- application/
|   |-- market_data/
|   |-- backtest/
|   `-- ports/
|-- domain/
|   |-- market_data/
|   `-- simulation/
|-- infrastructure/
|   |-- binance/
|   |-- mongodb/
|   `-- nautilus/
`-- config/
```

The Quant `api/` layer validates HTTP and header contracts,
`application/` coordinates command use cases, `domain/` owns deterministic
rules, `infrastructure/` implements external ports, and `config/` owns settings.
Dependencies point inward; neither domain module imports `job-service`, FastAPI
or infrastructure adapters.

No frontend module is approved for this feature, so the frontend
`components/`, `pages/`, `services/`, `models/` and `utils/` layout is not
applicable to this ADR.

## Compatibility, Migration and Rollback

Migration is additive:

1. Add `target.injectJobContext` with default `false`, reserved header injection
   and executor contract tests in `job-service`.
2. Deploy Quant command endpoints that require the headers.
3. Create Quant job configurations with static bodies,
   `target.injectJobContext: true` and a 300-second timeout.
4. Enable schedules only after an end-to-end terminal call passes.

Existing jobs default to `target.injectJobContext: false` and receive no new
headers. No existing target body or header set is changed.

Rollback disables Quant job configurations and schedules, then reverts header
injection and the optional schema field. Quant domain records remain diagnostic
data; they do not affect `job-service` status history. Rollback must not
introduce a static identifier fallback or a Quant-owned scheduler.

## Consequences and Risks

- One small `job-service` change is required before Quant integration can run.
- Retry identity is deterministic without adding a queue or expression engine.
- The synchronous ceiling constrains v1 workload size; job definitions must
  partition larger ranges.
- A process crash can leave a domain record non-terminal. Quant startup or
  command retry must mark an expired domain execution failed before reclaiming
  the same idempotency key; it must not report independent job status.
- Future asynchronous messaging requires a new ADR. It must preserve
  `job-service` ownership of scheduling, retry, timeout and authoritative status.
