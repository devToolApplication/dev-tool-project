# "Chờ model" wait block — plan

**Spec:** `docs/superpowers/specs/2026-12-28-translation-retry-wait-design.md`
**Repos / branch:** ai-agent-mcrs, ai-agent-sdk-service, novel-translate-service, dev-tool-web — branch `feature/20261228_wait_model`. No new dependencies. Tests first. Follow `docs/standards/rules/*` for the stack.

## Rulings (where this differs from or fills in the spec)
- Waiting is a Flowable ReceiveTask per AI step plus run fields; wake-up is an application call by model, not a Flowable signal. Same drawing, same behaviour.
- Max wait on the translation flow is 8 days (owner's decision), so 11520 minutes.
- The reset time shown to people is parsed from the SDK's message `Earliest reset: <ISO>`; the SDK result gets no new field.
- "Other error" retry delays apply only to steps connected to the wait block; flows without one behave as today.

## Contracts (all repos use exactly these)
Flow XML (`dt` = `urn:devtool:flow`):
- Wait node: `bpmn:intermediateCatchEvent` with a `signalEventDefinition`, `dt:block="wait"`, optional `dt:maxWaitMinutes`; 0 or 1 outgoing flow, to an end event (taken when the wait expires; without it expiry ends the run as failed).
- Connection: `bpmn:boundaryEvent` with `errorEventDefinition`, `attachedToRef` an AI task, one flow to the wait node.
- AI task: optional `dt:retryDelays="1,5,15"` (minutes; that is the default).

translate → provider API, called by mcrs:
- `POST /v1/internal/workflow-runs/{runId}/waiting` body `{ "waiting": { "stepNodeId": string, "stepName": string, "reason": "MODEL_UNAVAILABLE" | "AI_RETRY", "until": string|null, "message": string|null } | null }` → 200. `null` clears. Idempotent; closed or unknown run → 200, ignored.

mcrs API, same base and service auth as `/v1/internal/workflow-runs`:
- `GET  /v1/internal/workflow-runs/waiting-models` → `data: [{ "model": string, "agentCode": string }]` (only MODEL_UNAVAILABLE waits that may be woken now).
- `POST /v1/internal/workflow-runs/wake` body `{ "model": string }` → `data: { "woken": number }`.
- `POST /v1/internal/workflow-runs/{runId}/resume` → retry this run now.
- `POST /v1/internal/workflow-runs/{runId}/cancel-wait` → stop waiting; the run ends failed, no further AI task.

translate public API, called by web (same auth as the other chapter actions):
- `POST /v1/novels/{novelId}/chapters/{chapterId}/waiting/retry`
- `POST /v1/novels/{novelId}/chapters/{chapterId}/waiting/stop`
- Chapter status rows and the batch view's running chapter gain `waiting?: { stepName, reason, until }`.

## Task 1 — ai-agent-mcrs
- Parser/validator/assembler: the wait node and boundary connections above; at most one wait node; boundary only on AI tasks and only to the wait node; publish errors use existing problem codes where they fit.
- On a delivered result for a connected step: errorCode `ACCOUNT_UNAVAILABLE` (verify it survives the SDK→mcrs mapping) → do not call `result`; park the run (MODEL_UNAVAILABLE, model, until). Other FAILED / TIMED_OUT → park with AI_RETRY until the next delay; delays used up → today's behaviour. COMPLETED but unusable → unchanged.
- Resume re-runs the same node, round and attempt (the provider's prepare returns the same job), creates a NEW agent task (idempotency key includes a resume counter), reading model and prompt at that moment.
- Parked state is in the database and survives restart; the sweeper resumes due AI_RETRY waits and expires waits older than `maxWaitMinutes` (provider gets the failed result, run ends FAILED).
- A run that fails again within 10 minutes of being woken by `wake` is not woken by it again for 30 minutes (`resume` ignores this).
- Report `waiting` to the provider on park and `null` on resume/expire/cancel; a failed report never loses the park (retried by the sweeper).
- `translation.chapter.bpmn`: wait node "Chờ model" (`dt:maxWaitMinutes="11520"`, flow to a new stop end "Dừng: chờ quá hạn"), boundary connection on all seven AI tasks, DI shapes so bpmn-js draws it readably. The seeder publishes it as a new version when the latest published version was seeded (not edited by a person) and differs.

## Task 2 — ai-agent-sdk-service
- Job every 60 s: ask mcrs `waiting-models`; if empty, do nothing else. Otherwise re-read quota of resting accounts (cooling down or limit reached; also before their announced time), then for each waiting model that has at least one account able to run it, call `wake`. Alias → provider/model resolution as tasks use it.
- A failed call is logged and retried next tick; ticks never overlap; no secrets in logs.
- Config for the mcrs base URL and the service token the same way existing outbound calls do it; add non-secret keys to `cicd/k8s/config.env`.

## Task 3 — novel-translate-service
- The `waiting` endpoint stores it on the workflow run; the step's next prepare clears it too.
- A waiting run is not hung, lost or timed out: its open job does not time out, the run-quiet check and the queue's recovery leave it, it keeps its queue slot.
- A run that ended with AI_ERROR or AI_TIMEOUT is no longer re-run as a whole chapter (the flow has already waited): NEEDS_LOOK "TECHNICAL". Lost/restart/no-answer cases are re-run as today. The name scan keeps its own retries.
- Retry and stop endpoints call mcrs `resume` / `cancel-wait` for the chapter's open run.

## Task 4 — dev-tool-web
- Chapter state: `Chờ model · thử lại lúc HH:mm` (or without a time) with the step name; `Thử ngay` and `Dừng chờ` (confirm dialog). Also in the batch progress area when the running chapter waits.
- Shared `app-*` components only, i18n keys for every string, works on a phone, specs.

## Acceptance
1. Quota gone at "Chấm", then back: the run continues from "Chấm"; "Dịch" does not run again.
2. mcrs restarted while waiting: it still continues.
3. Repeated ordinary errors: exactly the configured retries, then "cần xem".
4. "Dừng chờ": no further AI task for that run.
5. Changing max wait or connections and publishing changes new runs without a rebuild.
6. Three runs waiting on one model all continue when it opens; a run waiting on another model stays.

## Deploy order (needs approval)
translate → web → mcrs (publishes the new flow) → sdk. Each step is compatible with the previous versions of the others.
