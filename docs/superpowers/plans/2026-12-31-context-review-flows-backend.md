# Luồng soát chương (backend) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nút Soát chạy hai luồng trên `ai-agent-mcrs` (rà từng chương, soát cả đợt), tự sửa câu đáng sửa và hoàn lại được.

**Architecture:** `ai-agent-mcrs` thêm hai luồng và prompt, không đổi engine. `novel-translate-service` thêm module `modules/chapter-check` làm bên cung cấp dữ liệu cho các block mới, giữ kết quả từng bước trong collection riêng (không tạo `TranslationJob`, nên trạng thái chương không bị ảnh hưởng), và nối A → B → sửa câu lệch bằng hàng đợi.

**Tech Stack:** Java 21 / Spring / Flowable / Mongo; Node 24 / TypeScript / Express / Zod / `node:test`.

**Spec:** `docs/superpowers/specs/2026-12-31-context-review-flows-design.md`

## Trạng thái phase

| Phase | Task | Test đỏ | Code xanh | Session Codex (test / code) |
|---|---|---|---|---|
| 1 | 1–2 | b0c1c3f | fc7bd05 | 01a2ccf4-3b39-7662-91d7-6c0db317b1bb / 01a2cd03-e49c-7191-b731-05eeb6f2fcd6 |
| 2 | 3–4 | d395e3f | 83da29e | 01a2cd12-a321-7d41-b4ac-b93f068514d3 / 01a2cd23-33c9-74c0-8f80-89a31ae53f5d |
| 3 | 5 | c809aff | f0db61c | 01a2cd7d-7edc-7142-824b-c6fd74269e7a / 01a2cd85-3c12-7e70-afff-73cd10a86efd |
| 4 | 6 | 5527e74 | c189e9b | 01a2cdb3-2f81-70e3-aa6d-d42c93bf8c49 / 01a2cdcd-45cc-74b0-8b78-608d301e72e7 |
| 5 | 7 | 803a901 | e47c51d | 01a2ce56-edd3-7452-b58d-e7fe8753f5fd (code) |
| 6 | 8 (ai-agent-mcrs) | 36c7e1f | 13b1f7a, 7abd7f3 | 01a2ce46-098c-73a1-9d77-8c92a7b79c9b / 01a2ce62-55ca-7a62-a5b9-994b01c71ed3 |

## Global Constraints

- Đọc trước khi code: `docs/standards/rules/be-code-structure-rules.md`, `backend-nodejs-coding-rules.md`, `AGENTS.md` của từng repo.
- Nhánh `feature/20261231_luong_soat_chuong` ở cả hai repo; không push `master`, không deploy.
- TDD: test trước, thấy nó hỏng, rồi mới code.
- 1–50 chương mỗi đợt; tối đa 9 cụm; cụm theo `NOVEL_TRANSLATE_REVIEW_MAX_CHARS` (120000).
- Chờ model tối đa `11520` phút.
- Chương đã duyệt: không rà, không sửa; luồng cả đợt vẫn đọc.
- Câu chỉ đổi khi `verify` trả `keep = NEW`; bản sau soát giữ `status` của bản nền.
- Soát không đổi trạng thái chương.
- Prompt chép **nguyên văn** từ phụ lục của spec.
- Luồng dịch và quét tên riêng giữ nguyên hành vi.
- Mã lỗi: ném exception chuẩn của core; không tự viết error handler.

## Review Focus

- Người dùng sửa hoặc dịch lại chương trong lúc đang soát: kết quả soát bị bỏ, bản của người không bị đè (Task 4).
- AI trả `segmentId` không có trong chương, hoặc sửa câu không được phép: bỏ câu đó, không hỏng cả chương (Task 4).
- Luồng hỏng giữa `fix` và `verify`: không bản nào mới xuất hiện (Task 4).
- Huỷ đợt khi có chương đang chạy hoặc đang chờ quota: run trên engine bị huỷ, B không chạy (Task 6).
- Engine gọi lại `prepare`/`result` cùng một bước: trả đúng kết quả cũ, không lưu hai lần (Task 3).

---

## File Structure

`novel-translate-service/src/modules/chapter-check/`

| File | Việc |
|---|---|
| `domain/chapterCheck.ts` | kiểu `ChapterCheck` và các kiểu con |
| `domain/checkSchema.ts` | Zod + output schema của `read`, `judge`, `verify`, `report` |
| `domain/checkPolicy.ts` | hàm thuần: việc cần sửa, ghép câu giữ, hoàn lại |
| `infrastructure/chapterCheckRepository.ts` | collection `chapter_checks` |
| `application/checkStepService.ts` | `prepare`/`result` cho `read judge fix verify report` |
| `application/auditStepService.ts` | `prepare`/`result` cho `audit` |
| `application/checkBatchService.ts` | mở đợt, mở lượt sửa câu lệch |
| `application/checkRevertService.ts` | hoàn lại |
| `api/chapterCheckRoutes.ts` | đọc kết quả và hoàn lại |

---

### Task 1: Lưu lỗi nhẹ theo từng bước chấm

**Files:** Modify `modules/quality/domain/qualityReport.ts`, `modules/quality/infrastructure/qualityRepository.ts`, `modules/translation-job/application/stageContent.ts`; Test `modules/translation-job/application/stageContent.minor.test.ts`

**Interfaces — Produces:**
```ts
type MinorIssues = { pipelineId: string; issues: { segmentId: string; note: string }[] };
// QualityReport.minorByStage?: Partial<Record<"QA"|"MEANING"|"STYLE", MinorIssues>>
QualityRepository.saveMinor(novelId: string, chapterId: string, stage: "QA"|"MEANING"|"STYLE", minor: MinorIssues): Promise<void>
```

- [ ] Test `a style verdict keeps the minor issues of the meaning verdict`: save MEANING có 1 `MINOR` ở `s1`, rồi STYLE có 1 `MINOR` ở `s2` → `minorByStage.MEANING.issues[0].segmentId === "s1"` và `.STYLE` chứa `s2`.
- [ ] Test `a new verdict without minor issues clears that stage only`.
- [ ] Chạy `node --test --import tsx src/modules/translation-job/application/stageContent.minor.test.ts` → FAIL.
- [ ] `saveMinor` dùng `$set: { ["minorByStage." + stage]: minor }`; `StageContent.save` gọi nó trong nhánh judge khi `verdict !== "BLOCKED"`.
- [ ] Chạy lại → PASS. Commit `feat(quality): keep minor issues per judge stage`.

### Task 2: Kiểu, schema, chính sách thuần và repository

**Files:** Create `chapter-check/domain/{chapterCheck,checkSchema,checkPolicy}.ts`, `chapter-check/infrastructure/chapterCheckRepository.ts`; Test `checkPolicy.test.ts`, `chapterCheckRepository.test.ts`

**Interfaces — Produces:**
```ts
type CheckStatus = "RUNNING" | "READY" | "NEEDS_LOOK" | "FAILED" | "STALE";
type Finding = { segmentId: string; quote: string; problem: string };
type Verdict = { segmentId: string; source: "MINOR"|"READER"|"AUDIT"; problem: string; valid: boolean; worthFixing: boolean; reason: string; instruction: string };
type SentenceCheck = { segmentId: string; keep: "NEW"|"OLD"; reason: string };
type Change = { segmentId: string; before: string; after: string };
type ChapterCheck = { id: string; novelId: string; chapterId: string; chapter: number; batchId: string; baseJobId: string;
  resultJobId?: string; status: CheckStatus; findings: Finding[]; verdicts: Verdict[]; auditFixes: { segmentId: string; instruction: string; reason: string }[];
  proposed: Segment[]; checks: SentenceCheck[]; changes: Change[]; highlights: { segmentId: string; why: string }[]; summary: string;
  steps: Record<string, PrepareReply>; createdAt: Date };

issuesToFix(verdicts: Verdict[], segmentIds: ReadonlySet<string>): { segmentId: string; severity: "MINOR"; note: string }[]
keptSegments(base: Segment[], proposed: Segment[], checks: SentenceCheck[]): { segments: Segment[]; changes: Change[] }
revertSegments(current: Segment[], changes: Change[], segmentIds?: string[]): Segment[]
CHECK_OUTPUT_SCHEMAS: Record<"read"|"judge"|"verify"|"report", object>   // strict object như outputSchema.ts, tên trường theo prompt
ChapterCheckRepository.open(input): Promise<ChapterCheck>      // upsert theo (batchId, chapterId), xoá `steps`
ChapterCheckRepository.findById(id) / listByBatch(novelId, batchId) / update(id, patch) / savePrepared(id, stepKey, reply)
```

- [ ] Tests: `issuesToFix` chỉ lấy `valid && worthFixing` có `segmentId` thuộc chương, gộp nhiều verdict cùng câu thành một `note`; `keptSegments` giữ câu cũ khi `keep = OLD`, khi không có dòng check, và bỏ id lạ; `revertSegments` không truyền id thì hoàn hết, truyền id thì chỉ hoàn id đó.
- [ ] Test repository (theo kiểu test repository sẵn có của repo): `open` lần hai cùng `(batchId, chapterId)` giữ `changes`, xoá `steps`.
- [ ] Chạy → FAIL; code; chạy → PASS. Commit.

### Task 3: Khai block và các bước `read`, `judge`, `report`

**Files:** Modify `workflow-provider/domain/{blocks,contract,workflowRun}.ts`, `workflow-provider/application/blockStepService.ts`, `modules/context-mcp/mcpServer.ts` hoặc chỗ lắp `jobLookup` trong `app.ts`; Create `chapter-check/application/checkStepService.ts`; Test `checkStepService.test.ts`, cập nhật `blocks` test

**Interfaces:**
- Consumes: Task 1, Task 2.
- Produces:
```ts
type RunKind = "TRANSLATE" | "FIX" | "REMEMBER" | "CHECK" | "CHECK_FIX" | "AUDIT";
CheckStepService.prepare(run: WorkflowRun, blockKey: string, req: PrepareRequest): Promise<PrepareReply>
CheckStepService.result(run: WorkflowRun, jobId: string, report: ResultReport): Promise<ResultReply>
// jobId = `check:<checkId>:<nodeId>:<round>:<attempt>`
// run.pipelineId = WorkItem.pipelineId; ChapterCheck tìm theo (batchId, chapterId) của work item đang chạy run đó
```

Block mới trong catalogue:

| key | needs | gives | outcomes | role | prompts |
|---|---|---|---|---|---|
| `read` | translation | findings | — | review | `translation.read` |
| `judge` | source, translation, findings | — | `pass` (không gì đáng sửa), `fail` (gives review-notes) | review | `translation.judge` |
| `verify` | source, translation | — | — | review | `translation.verify` |
| `report` | translation | report | — | cheap | `translation.report` |
| `audit` | source, translation | proposals | `more`, `done` | review | `translation.audit` |

- [ ] Test `read gets the translation and never the source sentences`: `data.translation` có, `data.segments === undefined`, `data.guide/samples/previousSummaries` có khi truyện có.
- [ ] Test `judge is skipped with pass when there is nothing to judge` → `{action:"SKIP", outcome:"pass"}`.
- [ ] Test `judge answers fail only when something is worth fixing`; verdict `valid:false, worthFixing:true` bị coi là không đáng sửa.
- [ ] Test `the same step prepared or reported twice answers the same and stores once`.
- [ ] Test `an approved chapter run is stopped` → `{action:"STOP"}`.
- [ ] Test `report marks NEEDS_LOOK or READY` theo `status` AI trả; `result.status = FAILED` → outcome `unusable`.
- [ ] Test `the MCP job lookup resolves a check jobId to its novel and chapter`.
- [ ] Test `BlockStepService hands CHECK, CHECK_FIX and AUDIT runs to their own service` và không tạo `TranslationJob`.
- [ ] Chạy → FAIL. Code: `contract.ts` thêm `"more"` vào hai enum `outcome`; `BlockStepService.prepare/result` rẽ theo `run.kind`.
- [ ] Chạy `npm test` → PASS. Commit `feat(chapter-check): read, judge and report steps`.

### Task 4: Bước `fix` và `verify`

**Files:** Modify `checkStepService.ts`, `translation/infrastructure/translationRepository.ts`, `translation-job/application/stageContent.ts`; Test `checkStepService.fix.test.ts`

**Interfaces — Produces:**
```ts
TranslationRepository.saveChecked(t: Omit<Translation,"createdAt">): Promise<void>   // ghi đúng status truyền vào
StageContent.novelContextFor(novelId: string, chapter: number, segments: Segment[]): Promise<Record<string, unknown>>
```
Dữ liệu `fix`: `workflow:"EDIT"`, `segments`, `translation` (bản nền), `issues` = `issuesToFix(verdicts)` (run `CHECK_FIX`: từ `auditFixes`), `editableSegmentIds`, ngữ cảnh truyện; schema `outputSchemaFor("EDIT")`.
Dữ liệu `verify`: `segments`, `translation` (đã ghép `proposed`), `previousTranslation`, `changedSegmentIds`, `issues`.

- [ ] Test `fix stores the proposal on the check and writes no translation`.
- [ ] Test `fix drops sentences it was not allowed to change and unknown ids`.
- [ ] Test `verify writes one new draft with the kept sentences and the base status` (cả `PASSED` lẫn `REJECTED`); `jobId = check:…`, `resultJobId` và `changes` được lưu.
- [ ] Test `verify keeping nothing writes no draft`.
- [ ] Test `a chapter edited meanwhile is marked STALE and nothing is written` (bản đang xuất bản khác `baseJobId`).
- [ ] Test `a failed verify leaves the published draft as it was`.
- [ ] Test `novel chapter state is the same before and after a check` qua `AdminViewService.chapterRows`, gồm cả lúc run `CHECK` đang `RUNNING` (lọc `runs` kiểu soát trong `adminViewService.ts` và `review/domain/reviewNote.ts`).
- [ ] Chạy → FAIL; code; `npm test` → PASS. Commit.

### Task 5: Bước `audit`

**Files:** Create `chapter-check/application/auditStepService.ts`; Modify `context-review/domain/proposal.ts`; Test `auditStepService.test.ts`

**Interfaces — Consumes:** `splitParts`, `usable`, `proposalRepo.upsert`, `loadCurrent`, `ChapterCheckRepository`. **Produces:** `AuditStepService.prepare/result` cùng chữ ký `CheckStepService`; `REVIEW_SCHEMA` thêm `fixes: [{chapter, segmentId, instruction, reason}]`; `reviewResult` thêm `fixes` mặc định `[]`.

Work item `AUDIT` giữ `slices`, `part`, `earlier` như việc `REVIEW` hiện nay; dữ liệu mỗi cụm giống `ReviewService.prompt` cũ (bỏ `replyInstruction`, `replyFormat`) thêm `editableChapters`.

- [ ] Test `proposals are saved after every part`.
- [ ] Test `more while parts remain, done on the last`.
- [ ] Test `fixes are kept only for editable chapters and real segment ids`, ghi vào `auditFixes` của check tương ứng.
- [ ] Test `a failed part keeps the proposals of the earlier parts`.
- [ ] Chạy → FAIL; code; PASS. Commit.

### Task 6: Hàng đợi, vòng đời run, bỏ đường cũ

**Files:** Create `chapter-check/application/checkBatchService.ts`; Modify `work-queue/domain/{workItem,pickNext}.ts`, `work-queue/application/{batchService,starters,workDispatcher}.ts`, `work-queue/api/batchRoutes.ts`, `workflow-provider/application/runLifecycleService.ts`, `workflow-provider/domain/workflowRun.ts`, `app.ts`, `cicd/k8s/config.env`; Delete `context-review/application/reviewService.ts`, `addReviewCallbackRoute`; Test `pickNext.test.ts`, `checkBatch.test.ts`, `runLifecycle.check.test.ts`

**Interfaces — Produces:**
```ts
type WorkKind = … | "CHECK" | "CHECK_FIX" | "AUDIT";      // giữ "REVIEW" cho bản ghi cũ
CheckBatchService.start(novelId: string, chapterIds: string[]): Promise<{ batchId: string; queued: number; skipped: number }>
CheckBatchService.queueFixes(novelId: string, batchId: string): Promise<number>
RunLifecycleService.start: kind "CHECK" → workflow "translation.check"; "CHECK_FIX" → cùng workflow, startAt ["fix"]; "AUDIT" → "translation.audit"
```
`AUDIT` có `chapterId = "audit:<batchId>"` trên run. Khoá luồng đọc từ env `NOVEL_TRANSLATE_CHECK_WORKFLOW_CODE`, `NOVEL_TRANSLATE_AUDIT_WORKFLOW_CODE` (mặc định là hai khoá trên).

- [ ] Test `pickNext holds an AUDIT while its batch still has a CHECK waiting or running`, và cho chạy khi CHECK đều `DONE`/`NEEDS_LOOK`.
- [ ] Test `check chapters of one batch run in parallel`; `CHECK` là `isChapterWork`.
- [ ] Test `start queues one CHECK per unapproved translated chapter and one AUDIT`; chương đã duyệt tính vào `skipped` nhưng vẫn nằm trong `chapterIds` của AUDIT.
- [ ] Test `more than 9 parts is refused with 409 and queues nothing`.
- [ ] Test `a finished audit queues CHECK_FIX for chapters with fixes, once`.
- [ ] Test `cancelling the batch cancels the engine runs and the AUDIT never starts`.
- [ ] Test `the end of a check run settles only its queue item`: không gọi memory, không đổi progress; `DONE`→`finished`, `USER_CANCELLED`→`cancelled`, `FAILED` sau khi chờ→`ai-failed`; hỏng hẳn thì check `FAILED`.
- [ ] Test batch view: đợt soát vẫn trả `review` với `part/parts` như web đang đọc.
- [ ] Chạy → FAIL; code; `npm run build && npm test` → PASS. Commit `feat(chapter-check): run the review button as flows`.

### Task 7: API xem kết quả và hoàn lại

**Files:** Create `chapter-check/application/checkRevertService.ts`, `chapter-check/api/chapterCheckRoutes.ts`; Modify `app.ts`; Test `chapterCheckRoutes.test.ts`

**Interfaces — Produces** (dùng đúng guard quyền của `batchRoutes.ts`, cùng tiền tố đường dẫn):
```text
GET  …/novels/:novelId/chapter-checks?batchId=…   → ChapterCheck[] (không có `steps`)
POST …/novels/:novelId/chapter-checks/:checkId/revert  {segmentIds?: string[]} → { jobId }
```
- [ ] Tests: 401, 403, 200 cho cả hai route; hoàn một câu tạo bản mới giữ `status`; bản đang xuất bản khác `resultJobId` → 409; check của truyện khác → 404.
- [ ] Chạy → FAIL; code; `npm run build && npm test` → PASS. Commit.

### Task 8: `ai-agent-mcrs` — prompt và hai luồng

**Files:** Create `src/main/resources/prompts/translation.{read,judge,verify,report,audit}.md`, `src/main/resources/flows/translation.{check,audit}.bpmn`; Modify `modules/prompt/application/PromptSeeder.java`, `modules/workflow/application/FlowSeeder.java`; Test cạnh test seeder/validator sẵn có

**Interfaces — Consumes:** block `read judge fix verify report audit` của Task 3.

Luồng `translation.check` (giống cú pháp `translation.chapter.bpmn`): `read → judge → branch(fail → fix → verify → report; pass → report) → end`; năm task đều có boundary `accountUnavailable` → `wait` (`dt:maxWaitMinutes="11520"`) → `stop`.
Luồng `translation.audit`: `audit → branch(more → rounds(dt:maxRounds="9"; retry → audit; over → stop); done → end)`, cùng cơ chế chờ.

`FlowSeed("translation.check", "Rà một chương", …, List.of("source","translation"), List.of(), true)`; `FlowSeed("translation.audit", "Soát cả đợt", …, List.of("source","translation"), List.of(), true)`.

- [ ] Test `the check and audit flows validate without problems` với catalogue chứa 6 block trên.
- [ ] Test `the check flow can start at fix` (`StartNodeResolver`).
- [ ] Test `a nine part audit reaches done`: đi đường `more` 8 lần rồi `done` không rơi vào `over`.
- [ ] Test seeder: 5 prompt mới được nạp, nội dung trùng phụ lục spec.
- [ ] `mvn -q -o clean test` → FAIL; thêm file; PASS. Commit `feat(workflow): chapter check and batch audit flows`.

## Triển khai (khi được duyệt)

1. Không còn việc `REVIEW` nào đang chờ hoặc chạy.
2. Deploy `novel-translate-service` trước (mcrs cần catalogue mới để publish luồng), rồi `ai-agent-mcrs` ngay sau. Giữa hai bước, bấm Soát sẽ báo lỗi.
3. Chạy thử một đợt 2 chương.

## Đối chiếu checklist (mục 12 rule Java / mục 14 rule Node)

- Module mới đúng `modules/chapter-check/{api,application,domain,infrastructure}`; `domain` không import Mongo/Express.
- Module khác chỉ gọi qua service/repository được lắp ở `app.ts`, theo mẫu `context-review` hiện có.
- File mới ≤ 400 dòng, hàm ≤ 40 dòng; không thêm vào `stageContent.ts` ngoài hai chỗ đã nêu.
- mcrs chỉ thêm resource và hai danh sách seed; không thêm class.
- Mỗi route mới có test 401/403/2xx.

## Web đi cùng đợt deploy

Backend chỉ còn nhận `kind: 'CHECK'` (1–50 chương). `dev-tool-web` nhánh `feature/20261231_nut_soat_chuong` (59f56c75) sửa nút Soát; phải deploy cùng `novel-translate-service`. Màn xem lại kết quả chưa làm (chờ duyệt mockup).
