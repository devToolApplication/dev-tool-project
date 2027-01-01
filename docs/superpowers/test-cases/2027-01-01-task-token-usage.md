# Test cases: token usage

## Unit

- **UT-01 — Codex fresh run.** Given a completed turn with input 10, cached input 4, output 2, cache-write input 3; run once. Expect `usage` = `{inputTokens:10, outputTokens:2, cachedInputTokens:4, cacheWriteInputTokens:3}`.
- **UT-02 — Codex resumed thread.** Given rollout baseline `{1000,10,100,2}` and final thread total `{1300,20,150,9}` in input/output/cache-read/cache-write order; resume. Expect this run `{300,10,50,7}`.
- **UT-03 — Codex unknown baseline.** Given a resumed thread with missing, unreadable, or unrecognized rollout; complete a turn. Expect `usage` omitted.
- **UT-04 — Claude cache conversion.** Given result usage input 1, cache-read 5, cache-write 3, output 2; complete. Expect `{inputTokens:9, outputTokens:2, cachedInputTokens:5, cacheWriteInputTokens:3}`.
- **UT-05 — agy resumed steps.** Given DONE steps `(input, output, cache-read)=(2426,20,10123)` and `(100,5,900)` plus a larger cumulative result usage; resume. Expect `{13549,25,11023,0}`.
- **UT-06 — agy resumed without numeric step index.** Given a resumed conversation, a DONE usage step with missing or nonnumeric `step_index`, and cumulative result usage; complete. Expect `usage` omitted.
- **UT-07 — agy new conversation without step indexes.** Given two DONE usage steps `(4,1,2)` and `(6,1,2)`, with no resume ID; complete. Expect `{14,2,4,0}`.
- **UT-08 — agy failure after completed step.** Given a resumed conversation with a DONE indexed step `(4,1,2)`, followed by provider failure. Expect FAILED and usage `{6,1,2,0}`.
- **UT-09 — task result serialization.** Given known usage; map execution result. Expect exact values under `execution.usage`; when unknown, serialized result has no `usage` key.
- **UT-10 — callback contract.** Given known usage; send callback. Expect top-level `usage` next to `result`; with unknown usage, expect no `usage` key.

## End-to-end

- **E2E-01 — fresh run per provider.** Execute completed Codex, Claude, and agy tasks; compare callback and task-status `execution.usage` to each provider's measured run usage, including cache fields.
- **E2E-02 — consecutive thread turns.** Execute two turns on the same thread for each provider; expect turn two usage to equal only its own run, not the cumulative total of both turns.
- **E2E-03 — retry after lost session/account.** Cause the first attempt to lose its session, then complete a fresh attempt. Expect usage only from the completed final attempt; do not include abandoned-attempt tokens.
- **E2E-04 — concurrent Codex resume.** Start two tasks on one Codex thread. Expect the second attempt to move to a fresh thread after active-writer rejection and report only that fresh thread's usage.
- **E2E-05 — failed task and callback.** Fail each provider after any usage events allowed by the contract. Expect Codex/Claude failure without usage; agy failure retains completed-step usage; callback mirrors the execution usage exactly.
