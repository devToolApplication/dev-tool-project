# Parallel chapter translation — plan

**Spec:** `docs/superpowers/specs/2026-12-28-parallel-chapter-translation-design.md`
**Repo:** novel-translate-service, branch `feature/20261228_parallel_translation`. Flow engine only (`NOVEL_TRANSLATE_ENGINE=flow`); the legacy engine keeps today's sequential behaviour. No new dependencies. Tests first.

## Rulings (differences from the spec, decided for this delivery)
- Name scan is a translate-service work item (like a context review, direct SDK task), not a flow.
- Scan is rolling: each scanned part unlocks its chapters; translation does not wait for the whole book.
- No per-novel cap. `NOVEL_TRANSLATE_MAX_RUNNING` goes from 5 to 6 (account capacity is 8; more would sit in the SDK and time out).
- Until the wait block exists: a batch chapter whose run ends with an AI error or AI timeout goes back to WAITING for 15 minutes (up to 96 times) instead of "needs look".

## Task 1: queue order
- `pickNext`: batch `TRANSLATE` items of one novel may run at the same time, once `scanned === true`; never two active items for one chapter.
- `MEMORY` items of a novel run one at a time, in position order, and only when no lower-position batch `TRANSLATE` item of the same batch is still WAITING or RUNNING (cancelled / needs-look ones do not block). Due memory is picked before new translations.
- Chapter work without a batch behaves as today.
- A slot-full or waiting-out item never blocks a later chapter of a parallel batch.

## Task 2: batch chapters translate without remembering
- A parallel batch chapter runs with the memory blocks in `skipBlocks`, skips the previous-chapter memory gate, and does not reuse the batch's shared agent thread.
- When such a run ends accepted: do not mark it remembered and do not advance progress; queue a helper `MEMORY` item for that chapter in the same batch. Memory runs as today's REMEMBER run.
- Single-chapter clicks keep running the whole flow.

## Task 3: name scan
- New `WorkKind` `SCAN`, `helper: true`, `chapterIds` = the batch's unscanned chapters, processed in position order in parts bounded by `NOVEL_TRANSLATE_REVIEW_MAX_CHARS` (source text only).
- Each part: one SDK task (same agent and model as translate) returning new terms/names (with Vietnamese rendering and type), relations and address rules, each with the first chapter it appears in. Only entries the novel does not have are added; existing and person-edited entries are never overwritten.
- A finished part marks its chapters' `TRANSLATE` items `scanned: true`.
- Whenever a batch has WAITING unscanned `TRANSLATE` items and no active `SCAN`, the queue adds one — this also picks up batches queued before this change (a production batch of 1623 chapters is waiting now).
- AI unavailable or task error: the part is retried (1, 5, then every 15 minutes), the batch waits. Unusable answer 5 times in a row: that part's chapters go to "needs look" with reason `SCAN_FAILED`.
- Cancelling the batch cancels the scan and its SDK task.
- The batch view and web app must not break on the new kind (helper items are not counted).

## Task 4: config
- `cicd/k8s/config.env`: `NOVEL_TRANSLATE_MAX_RUNNING=6`.

## Review focus
- Two parallel chapters of one batch: no shared thread, no 409 from the memory gate.
- Restart mid-batch: scan part and running chapters recover; nothing is scanned or remembered twice.
- Cancel batch mid-run.
- A chapter that fails QA does not block memory for later chapters.
- 1600+ waiting items: `drain` must not reload everything once per started item in a way that takes seconds.
