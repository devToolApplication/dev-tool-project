# Flowable phần 2: translate service làm nhà cung cấp khối — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Để `ai-agent-mcrs` chạy luồng dịch bằng cách gọi vào `novel-translate-service`, sau cờ `NOVEL_TRANSLATE_ENGINE`, và web hiện được tên khối đang chạy.

**Architecture:** Module mới `workflow-provider` giữ bốn API nội bộ và bản ghi lượt chạy. Mỗi lần chạy một khối AI vẫn tạo một `TranslationJob` như cũ (thêm `runId`), nên bản nháp, QA, ghi chú, ghi nhớ và MCP dùng lại nguyên. Phần dựng nội dung và lưu kết quả tách khỏi `PipelineService` để hai kiểu chạy dùng chung.

**Tech Stack:** Node.js 24, TypeScript ESM, Express 5, MongoDB driver 7, zod 4, `@devtoolapplication/core-*` 1.1.0, `node --test` + mongodb-memory-server. Web: Angular trong `dev-tool-web`.

**Spec:** `docs/superpowers/specs/2026-12-27-flowable-workflow-server-design.md` (§6–§8, §11–§13)

## Global Constraints

- Repo `novel-translate-service`, nhánh `feature/20261227_flowable_workflow` tách từ `origin/master`. Web: `dev-tool-web`, nhánh cùng tên tách từ `origin/master`. Không push `master`, không deploy, không tạo PR.
- Cờ `NOVEL_TRANSLATE_ENGINE=legacy|flow`, mặc định `legacy`. Lượt chạy bắt đầu theo kiểu nào đi hết kiểu đó: callback kiểu cũ và bốn API mới luôn hoạt động, cờ chỉ quyết định lúc **bắt đầu**.
- `NOVEL_TRANSLATE_WORKFLOW_KEY=translation.chapter`; `AI_AGENT_MCRS_BASE_URL=http://ai-agent-mcrs:31001/ai-agent-mcrs`; `NOVEL_TRANSLATE_RUN_QUIET_MS=300000`.
- API nội bộ: `GET /v1/internal/workflow-blocks`, `POST /v1/internal/workflow-runs/{runId}/blocks/{blockKey}/prepare`, `POST /v1/internal/workflow-runs/{runId}/jobs/{jobId}/result`, `POST /v1/internal/workflow-runs/{runId}/end`. Mọi trả lời bọc `ApiResponse`; `blocks`, `prepare`, `result` phải có `data`.
- Engine thử lại mọi lỗi 5xx (30 lần, cách 1 phút) và coi 4xx là lỗi hỏng luồng. Từ chối vì nghiệp vụ thì trả `{action:"STOP"}`, không trả lỗi HTTP.
- Gọi mcrs: `POST /v1/internal/workflow-runs` `{workflowKey, runId, businessKey, startAt[]}` → 202; `GET /v1/internal/workflow-runs/{runId}`. `businessKey` = `novelId/chapterId`. Lỗi 409 `AI_AGENT_WORKFLOW_NO_START_BLOCK`, 409 `AI_AGENT_WORKFLOW_NOT_PUBLISHED`, 404 `AI_AGENT_WORKFLOW_NOT_FOUND`.
- Kết quả khối: `translate`, `fix`, `context`, `summary`, `relations`, `events` → `done`; `qa` → `pass|fail|blocked`; mọi khối có thể `unusable`. Khối không AI bỏ qua trả `{action:"SKIP", outcome}`.
- Kiểu cũ không đổi hành vi: prompt gửi SDK giữ nguyên từng trường và thứ tự; test cũ không được sửa assertion.
- Code theo `docs/standards/rules/backend-nodejs-coding-rules.md` và `be-keycloak-authorization-rules.md` (dev-tool-project). Mỗi route có test 401/403/2xx. Không log, không commit secret.
- Kiểm tra trước mỗi commit: `npm run typecheck && npm test`.

## Review Focus

1. Engine chạy xong hoặc chết mà lệnh `end` không tới → chương không được kẹt "đang dịch"; translate tự hỏi lại mcrs và đóng (Task 6).
2. Giữa hai khối không có job nào chạy → chương vẫn là "đang dịch", không cho bấm dịch lần hai, ghi chú không quay về "chưa gửi" (Task 5).
3. Engine gọi lại `prepare`/`result` → không tạo job, bản nháp, báo cáo QA hay ghi nhớ thứ hai (Task 3, 4).
4. Người dùng phát hành luồng không có QA, không có khối sửa hoặc không có khối ghi nhớ → chương về đúng trạng thái, chương sau không bị chặn mãi (Task 5, 6).
5. Đổi cờ về `legacy` khi lượt `flow` đang chạy → lượt đó vẫn đi hết (Task 6).

## File Structure

`novel-translate-service/src/`:

| File | Trách nhiệm |
|---|---|
| `modules/translation-job/application/stageContent.ts` (mới) | Dựng nội dung một bước, lưu kết quả một bước. Chuyển từ `pipelineService.ts` |
| `modules/workflow-provider/domain/blocks.ts` (mới) | Danh sách khối, ánh xạ khối ↔ `Workflow` |
| `modules/workflow-provider/domain/contract.ts` (mới) | zod schema và kiểu của hợp đồng |
| `modules/workflow-provider/domain/workflowRun.ts` (mới) | Kiểu lượt chạy, đổi kết cục lượt thành kết cục hàng đợi |
| `modules/workflow-provider/infrastructure/workflowRunRepository.ts` (mới) | Collection `workflowRuns` |
| `modules/workflow-provider/infrastructure/workflowEngineClient.ts` (mới) | Gọi mcrs |
| `modules/workflow-provider/application/blockStepService.ts` (mới) | `prepare`, `result` |
| `modules/workflow-provider/application/runLifecycleService.ts` (mới) | Bắt đầu, kết thúc, dò lượt im lặng |
| `modules/workflow-provider/api/workflowProviderRoutes.ts` (mới) | Bốn route |
| `testUtils/contracts/translate/*.json` (mới) | Bản sao nguyên văn từ `ai-agent-mcrs/src/test/resources/contracts/translate/` |

---

### Task 1: Tách `StageContent` khỏi `PipelineService`

**Package:** `modules/translation-job/application`

**Files:** Create `stageContent.ts`, `stageContent.test.ts`; Modify `pipelineService.ts`, `translation-job/domain/reReview.ts` (nếu cần chuyển `isResend`), `app.ts`.

**Interfaces — Produces:**

```ts
export type StageRequest = { data: Record<string, unknown>; outputSchema: object; resumeSessionId?: string };
export type StageOutcome = "PASSED" | "FAILED" | "BLOCKED";
export class UnusableResultError extends Error {}
export class StageContent {
  constructor(deps: StageContentDeps); // các repository mà code chuyển sang đang dùng
  build(job: TranslationJob, resume?: string): Promise<StageRequest>;
  save(job: TranslationJob, result: unknown): Promise<StageOutcome>;
  editableSegments(job: TranslationJob): Promise<Set<unknown>>;
}
```

- [ ] **Step 1:** Viết test `build trả dữ liệu prompt không kèm replyInstruction và replyFormat`: với job TRANSLATE, `Object.keys(data)` chứa `workflow, novelId, chapterId, jobId, segments`; không chứa `replyInstruction`, `replyFormat`; `outputSchema` bằng `outputSchemaFor("TRANSLATE")`.
- [ ] **Step 2:** `node --import tsx --test src/modules/translation-job/application/stageContent.test.ts` → FAIL (chưa có module).
- [ ] **Step 3:** Chuyển nguyên `editableSegments`, `novelContext`, `recheckChain`, `draftFor`, `bindingNotes`, phần dựng `prompt` trong `enqueueStage`, `saveResult` và các hàm `save*` sang `StageContent`. `build` trả `data` **không** có `replyInstruction`/`replyFormat`; `enqueueStage` tự nối hai trường đó vào cuối như cũ. `save` vẫn ném `ZodError`/`UnusableResultError`.
- [ ] **Step 4:** `npm run typecheck && npm test` → toàn bộ pass, không sửa test cũ.
- [ ] **Step 5:** Commit `refactor: separate stage content from pipeline`.

### Task 2: Bản ghi lượt chạy, danh sách khối, API `workflow-blocks`

**Package:** `modules/workflow-provider/{domain,infrastructure,api}`

**Files:** Create `domain/{blocks,contract,workflowRun}.ts`, `infrastructure/workflowRunRepository.ts`, `api/workflowProviderRoutes.ts` + test, `testUtils/contracts/translate/*.json`; Modify `common/security/permissions.ts` + test, `translationJobRepository.ts`, `app.ts`, `main.ts`.

**Interfaces — Produces:**

```ts
// domain/blocks.ts
export function blockCatalogue(live: boolean): BlockDefinition[]; // cùng hình dạng blocks.json
export function workflowOf(blockKey: string): Workflow | undefined; // fix → "EDIT", translate → "TRANSLATE", qa → "QA", context → "CONTEXT", summary, relations, events
export const MEMORY_BLOCKS = ["context", "summary", "relations", "events"] as const;

// domain/workflowRun.ts
export type RunKind = "TRANSLATE" | "FIX" | "REMEMBER";
export type RunStatus = "STARTING" | "RUNNING" | "DONE" | "STOPPED" | "FAILED";
export type WorkflowRun = {
  runId: string; pipelineId: string; novelId: string; chapterId: string; chapter: number;
  kind: RunKind; status: RunStatus; reason?: string; version?: number;
  blocks?: { key: string; name: { vi: string; en: string } }[];
  currentBlockKey?: string; currentBlockName?: string; skipBlocks: string[];
  threadId?: string; accepted?: boolean; checked?: boolean; rememberedDraftJobId?: string;
  createdAt: Date; updatedAt: Date;
};

// infrastructure
class WorkflowRunRepository {
  ensureIndexes(): Promise<void>; // runId unique
  insert(run: Omit<WorkflowRun, "createdAt" | "updatedAt">): Promise<WorkflowRun>;
  findById(runId: string): Promise<WorkflowRun | null>;
  findOpenByChapter(novelId: string, chapterId: string): Promise<WorkflowRun | null>; // STARTING|RUNNING
  findOpenByPipeline(pipelineId: string): Promise<WorkflowRun | null>;
  listByNovel(novelId: string): Promise<WorkflowRun[]>;
  listQuiet(before: Date): Promise<WorkflowRun[]>; // open, updatedAt < before
  update(runId: string, patch: Partial<WorkflowRun>): Promise<void>; // chạm updatedAt
  markRunning(runId: string, patch: Pick<WorkflowRun, "version" | "blocks">): Promise<void>; // luôn lưu version/blocks, chỉ đổi STARTING → RUNNING
  closeIfOpen(runId: string, patch: Partial<WorkflowRun>): Promise<boolean>;
}
// TranslationJob thêm: runId?, stepKey?, blockKey?, blockName?, prepared?, outcome?, promptVersions?
// TranslationJobRepository thêm: findByStep(runId, stepKey), listByRun(runId), failOpenByRun(runId),
//   ensureIndexes() (unique {runId,stepKey}, partial theo runId tồn tại)
```

Quyền: thêm `NOVEL_TRANSLATE_WORKFLOW_PROVIDE` vào role `NOVEL_TRANSLATE_SERVICE` (theo chuẩn: một role `_SERVICE` mỗi service). Hệ quả: service account của `ai-agent-sdk-service` (đang có role này cho audio) cũng gọi được API luồng.

- [ ] **Step 1:** Test: `GET /v1/internal/workflow-blocks` không token → 401; `NOVEL_TRANSLATE_ADMIN` → 403; `NOVEL_TRANSLATE_SERVICE` → 200 và `data` `deepEqual` `blocks.json` sau khi đặt `live:false` cho mọi khối (cờ mặc định `legacy`); app với `engine:"flow"` → `live:true`.
- [ ] **Step 2:** Test repository: `markRunning` sau khi đã `closeIfOpen` không mở lại lượt; `closeIfOpen` lần hai trả `false`; `listRunningOlderThan` bỏ qua job có `runId`.
- [ ] **Step 3:** Chạy các test → FAIL.
- [ ] **Step 4:** Cài đặt. `AppDeps` thêm `engine?: "legacy" | "flow"` (mặc định đọc `NOVEL_TRANSLATE_ENGINE`; giá trị lạ → `legacy`). `main.ts` gọi hai `ensureIndexes`. Khối `approve` (kind `human`) có trong danh sách như `blocks.json`; engine hiện không cho phát hành luồng chứa nó.
- [ ] **Step 5:** `npm run typecheck && npm test` → pass. Commit `feat: workflow block catalogue and run records`.

### Task 3: `prepare`

**Package:** `modules/workflow-provider/application`

**Files:** Create `blockStepService.ts` + test; Modify `workflowProviderRoutes.ts`, `contract.ts`, `app.ts`.

**Interfaces:**
- Consumes: `StageContent.build/editableSegments`, hai repository của Task 2.
- Produces: `prepare(runId: string, blockKey: string, req: {nodeId: string; blockName: string; round: number; attempt: number}): Promise<PrepareReply>` với `PrepareReply = {action:"RUN"|"SKIP"|"STOP"; jobId: string|null; data: object; outputSchema: object; resumeSessionId: string|null; outcome: string|null; reason: string|null}`.

`stepKey = ` `${nodeId}:${round}:${attempt}` (spec ghi "khối"; dùng nút vì một khối có thể nằm ở hai nút).

| Điều kiện (xét theo thứ tự) | Trả về |
|---|---|
| Không có lượt, hoặc lượt đã đóng | `STOP`, reason `run closed` |
| Đã có job cùng `runId`+`stepKey` | đúng `prepared` đã lưu |
| Khối lạ hoặc `approve` | `STOP` |
| `qa`, `fix` mà chương chưa có bản dịch | `STOP`, `no translation` |
| `fix` mà `editableSegments` rỗng | `STOP`, `nothing to fix` |
| Khối ghi nhớ mà bản dịch chưa đạt và chưa duyệt | `SKIP`, outcome `done` |
| Khối nằm trong `run.skipBlocks` | `SKIP`, outcome `done` |
| Còn lại | tạo job `RUNNING`, `build`, lưu `prepared`, trả `RUN` |

`translate` dùng `run.threadId` làm `resumeSessionId`. Mỗi lần gọi cập nhật `currentBlockKey`, `currentBlockName`, chạm `updatedAt`; lượt còn `STARTING` vẫn được phục vụ.

- [ ] **Step 1:** Test, mỗi dòng bảng trên một test, thêm:
  - `gọi prepare hai lần cùng nodeId/round/attempt trả cùng jobId, chỉ một job` (`listByRun(runId).length === 1`, hai reply `deepEqual`).
  - `hai lời gọi song song cùng khoá chỉ tạo một job` (`Promise.all`).
  - `round 2 tạo job mới`.
  - `reply RUN có đúng tập khoá của prepare-run.json`.
  - Route: 401/403/200; body thiếu `nodeId` → 400.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài đặt. Song song: bắt lỗi trùng khoá của index `{runId,stepKey}` rồi đọc lại job; job tồn tại mà `prepared` chưa có → ném lỗi 503 để engine gọi lại. `build` ném lỗi → xoá job vừa tạo.
- [ ] **Step 4:** `npm run typecheck && npm test` → pass. Commit `feat: prepare workflow blocks`.

### Task 4: `result`

**Package:** `modules/workflow-provider/application`

**Files:** Modify `blockStepService.ts` + test, `workflowProviderRoutes.ts`, `contract.ts`.

**Interfaces:**
- Consumes: `StageContent.save`, `TranslationJobRepository.claim/release/finishIfRunning`.
- Produces: `result(runId: string, jobId: string, report: {status:"COMPLETED"|"FAILED"|"TIMED_OUT"; result: object; sessionId: string|null; promptVersions: Record<string,number>; errorCode: string|null; errorMessage: string|null}): Promise<{outcome: "done"|"pass"|"fail"|"blocked"|"unusable"}>`

Ánh xạ: `save` trả `PASSED` → `pass` với `qa`, `done` với khối khác; `FAILED` → `fail`; `BLOCKED` → `blocked`; `ZodError`/`UnusableResultError` → `unusable`, job `FAILED`. `status` `FAILED` → `unusable`, job `FAILED`; `TIMED_OUT` → `unusable`, job `TIMEOUT`. Lưu `outcome`, `threadId = sessionId`, `promptVersions` lên job.

- [ ] **Step 1:** Test:
  - `translate hợp lệ → done, có bản nháp CANDIDATE`.
  - `qa: PASS→pass (bản nháp PASSED), có lỗi MAJOR→fail, BLOCKED→blocked`.
  - `segment id sai → unusable, không có bản nháp`.
  - `FAILED và TIMED_OUT → unusable, job FAILED/TIMEOUT`.
  - `gọi result lần hai trả cùng outcome, số bản nháp và báo cáo QA không đổi` (gửi lần hai với result khác).
  - `lưu hỏng do repository → ném, job vẫn RUNNING và gọi lại được`.
  - `jobId không thuộc runId → 404`.
  - `job đã bị đóng khi lượt kết thúc, không có outcome → unusable`.
  - `jobId đang được claim → 503`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài đặt; phát sự kiện `changed` cho web như `handleCallback`.
- [ ] **Step 4:** `npm run typecheck && npm test` → pass. Commit `feat: accept workflow block results`.

### Task 5: `end` và trạng thái chương theo lượt chạy

**Package:** `modules/workflow-provider/{domain,application}`, `modules/admin-view`, `modules/review`, `modules/work-queue`

**Files:** Create `runLifecycleService.ts` + test; Modify `workflowRun.ts`, `chapterState.ts` + test, `reviewNote.ts`, `adminViewService.ts`, `reviewRoutes.ts`, `pipelineService.ts`, `workDispatcher.ts` + test, `workItem.ts`, `app.ts`.

**Interfaces — Produces:**

```ts
// runLifecycleService.ts
end(runId: string, report: { status: RunStatus; reason: string | null; nodeId: string | null; blockKey: string | null; blockName: string | null }): Promise<void>;
type OnClosed = (run: WorkflowRun, result: PipelineEnd, lastWorkflow: Workflow) => Promise<void>; // tham số constructor

// workflowRun.ts
export function queueEnd(run: WorkflowRun): { result: PipelineEnd; lastWorkflow: Workflow };

// chapterState.ts
export type ReviewReason = "QA_FAIL" | "QA_BLOCKED" | "TECHNICAL" | "TIMEOUT" | "NOT_CHECKED";
export function chapterState(jobs: TranslationJob[], now?: Date, runs?: WorkflowRun[]): ChapterStatus;
export function noteStatus(note: ReviewNote, jobs: TranslationJob[], now?: Date, runs?: WorkflowRun[]): NoteStatus;

// pipelineService.ts
isRemembered(novelId: string, chapterId: string, draft: Translation): Promise<boolean>;
reportFinished(target: { novelId; chapterId; chapter; pipelineId; workflow }, result: PipelineEnd): Promise<void>; // emitFinished đổi thành public
```

**Lượt nào quyết định trạng thái:** lượt mới nhất của chương, trừ khi có job kiểu cũ (không `runId`) tạo sau nó.

| Lượt | Trạng thái chương | Kết cục hàng đợi |
|---|---|---|
| mở, lượt `REMEMBER` hoặc job cuối là khối ghi nhớ | `QA_PASSED` | — |
| mở, còn lại | `TRANSLATING` (`step` = workflow khối đang chạy) | — |
| `DONE`, `accepted` | `QA_PASSED` | `finished` |
| `DONE`, không đạt, `checked` | `NEEDS_REVIEW` `QA_FAIL` | `failed`, lastWorkflow `QA` |
| `DONE`, không đạt, chưa chấm | `NEEDS_REVIEW` `NOT_CHECKED` | `unchecked` (mới) |
| `STOPPED`/`FAILED` mà `accepted` | `QA_PASSED` | `error`, lastWorkflow = khối ghi nhớ cuối |
| `STOPPED` `BLOCKED` | `NEEDS_REVIEW` `QA_BLOCKED` | `blocked` |
| `STOPPED` lý do khác | `NEEDS_REVIEW` `QA_FAIL` nếu `checked`, không thì `TECHNICAL` | `failed` |
| `FAILED` `AI_TIMEOUT` | `NEEDS_REVIEW` `TIMEOUT` | `timeout` |
| `FAILED` khác | `NEEDS_REVIEW` `TECHNICAL` | `error` |

`end`: lượt lạ, đã đóng, hoặc `status:"RUNNING"` → bỏ qua, trả 200. `accepted` = bản nháp mới nhất `PASSED` hoặc đã duyệt đúng bản đó; `checked` = lượt có job QA `PASSED|FAILED|BLOCKED`. `DONE` và `accepted`: `memoryRepo.confirmByChapter`, `progressRepo.advanceTo`, đặt `rememberedDraftJobId`. Rồi `failOpenByRun`, `closeIfOpen`; chỉ người thắng gọi `onClosed`, **không await** (hàng đợi có thể đang giữ khoá; lỗi chỉ ghi log).

`isRemembered`: có lượt `rememberedDraftJobId === draft.jobId`, **hoặc** `memoryStatus(jobs, draft) === "DONE"` và job ghi nhớ mới nhất của bản đó không có `runId` (đường cũ, kể cả ghi nhớ lại sau khi đổi cờ về `legacy`). Dùng ở `openMemory`, `memoryOpen`, `approve`. `unchecked` → `WorkReason` `NOT_CHECKED`, không chạy lại.

Mọi chỗ "chương đang bận" (`checkTranslate`, `checkResend`, `approve`, `checkMemory`) xét thêm `findOpenByChapter`. `lostPipeline` trong `app.ts` trả `null` khi `findOpenByPipeline` còn lượt. `ChapterReading.running` cũng đúng khi còn lượt mở.

- [ ] **Step 1:** Test `chapterState`: mỗi dòng bảng một test; thêm `giữa hai khối (mọi job PASSED, quá 60 giây) vẫn TRANSLATING`, `lượt TRANSLATE vừa tạo chưa có job → TRANSLATING`, `lượt REMEMBER chưa có job → QA_PASSED`, `job kiểu cũ mới hơn lượt thì theo quy tắc cũ`.
- [ ] **Step 2:** Test `noteStatus`: ghi chú đang gửi trong lượt mở giữa hai khối → `SENDING`.
- [ ] **Step 3:** Test `end` và tích hợp:
  - `DONE đạt → memory CONFIRMED, progress tiến, onClosed("finished") đúng một lần dù gọi end hai lần`.
  - `end đóng job còn chạy`.
  - `end trả về ngay cả khi onClosed không bao giờ xong`.
  - `checkTranslate khi lượt mở giữa hai khối → ConflictError`.
  - `lượt DONE không có khối ghi nhớ, đã đạt → memoryGap của chương sau là null`.
  - `DONE không QA → NOT_CHECKED; duyệt được; chương sau dịch được`.
- [ ] **Step 4:** Chạy → FAIL. Cài đặt. `npm run typecheck && npm test` → pass.
- [ ] **Step 5:** Commit `feat: close workflow runs and derive chapter status`.

### Task 6: Bắt đầu lượt chạy sau cờ, dò lượt im lặng

**Package:** `modules/workflow-provider/{infrastructure,application}`, `modules/translation-job`, `modules/work-queue`

**Files:** Create `workflowEngineClient.ts` + test, `src/workflow.e2e.test.ts`; Modify `runLifecycleService.ts` + test, `pipelineService.ts`, `starters.ts`, `app.ts`, `main.ts`, `cicd/k8s/config.env`, `.env.example`.

**Interfaces — Produces:**

```ts
export class FlowRefusedError extends Error { constructor(readonly code: string) }
export type WorkflowEngineClient = {
  start(input: { workflowKey: string; runId: string; businessKey: string; startAt: string[] }):
    Promise<{ version: number; blocks: { key: string; name: { vi: string; en: string } }[] }>;
  get(runId: string): Promise<{ status: RunStatus; reason: string | null; nodeId: string | null; blockKey: string | null; blockName: string | null } | null>; // 404 → null
};
export function createHttpWorkflowEngineClient(config: { baseUrl: string; credentials: ClientCredentials; fetcher?: typeof fetch }): WorkflowEngineClient; // timeout 30s, theo mẫu agentSdkClient.ts

// runLifecycleService.ts
start(input: { kind: RunKind; novelId: string; chapterId: string; pipelineId: string; threadId?: string; skipBlocks: string[] }): Promise<"started" | "done">;
reconcileQuiet(now: Date, quietMs: number): Promise<void>;
// PipelineServiceDeps thêm: startFlow?: RunLifecycleService["start"] (chỉ truyền khi engine = "flow"), runRepo
// resumeMemory trả { step, pipelineId, done?: boolean }
```

`start`: `insert` lượt `STARTING` **trước** khi gọi mcrs (engine có thể gọi `prepare` ngay), `runId = randomUUID()`; gọi; `markRunning`. `startAt`: `TRANSLATE` → `[]`, `FIX` → `["fix"]`, `REMEMBER` → `MEMORY_BLOCKS`. Lỗi: đóng lượt `FAILED` rồi ném; riêng 409 `NO_START_BLOCK`:
- `FIX` → `ConflictError("Luồng hiện không có bước sửa")`, lượt đóng không báo gì.
- `REMEMBER` → lượt `DONE`, `rememberedDraftJobId`, `confirmByChapter`, `advanceTo`, trả `"done"` (luồng không có ghi nhớ: duyệt là xong).

404 và 409 khác → `ConflictError` (hàng đợi coi là từ chối). Lỗi mạng/5xx → ném nguyên (hàng đợi thử lại).

`PipelineService` khi có `startFlow`: `startPipeline` → `TRANSLATE`; `sendNotes` → `FIX` (vẫn xoá duyệt và gắn ghi chú trước khi gọi; hỏng thì khôi phục duyệt); `resumeMemory` → `REMEMBER` với `pipelineId` của bản nháp, `skipBlocks` = các khối ghi nhớ đã xong cho bản nháp đó, hoặc `[]` nếu đã xong hết; `approve` không có hàng đợi cũng đi đường này. Starter `MEMORY` trả `"done"` khi `done`.

`reconcileQuiet`: với `listQuiet(now - quietMs)`: `get` → null: `end` như `FAILED`/`ENGINE_ERROR`; đã kết thúc: `end` với kết quả đó; `RUNNING`: chạm `updatedAt`; gọi lỗi: để nguyên, sang lượt khác. Gọi trong vòng 60 giây sẵn có ở `main.ts` qua `app.reconcileTimeouts`, chạy cả khi cờ là `legacy`.

- [ ] **Step 1:** Test client: đúng đường dẫn, bearer token, thân yêu cầu; 409 → `FlowRefusedError` mang `errorCode`; 404 của `get` → null.
- [ ] **Step 2:** Test `start` với engine giả:
  - `lượt đã có trong DB lúc engine được gọi`.
  - `engine gọi end trước khi trả lời start → lượt vẫn DONE, không bị markRunning mở lại`.
  - `NO_START_BLOCK khi gửi ghi chú → ConflictError, ghi chú về UNSENT, duyệt còn nguyên`.
  - `NO_START_BLOCK khi ghi nhớ → "done", isRemembered true`.
  - `mất kết nối → lượt FAILED, chương không bận, hàng đợi để WAITING`.
  - `ghi nhớ dở: skipBlocks = bước đã xong; xong hết: []`.
- [ ] **Step 3:** Test `reconcileQuiet`: bốn nhánh ở trên; lượt mới cập nhật không bị hỏi; `reconcileTimeouts` không đóng job của lượt.
- [ ] **Step 4:** Test `workflow.e2e`: cờ `flow`, engine giả ghi lại lời gọi; qua HTTP: translate → `prepare`/`result` cho translate, qa (fail), fix, qa (pass), context, summary, relations, events → `end DONE`. Assert trạng thái `QA_PASSED`, `memoryDone` 4, progress = 1, hàng đợi `DONE`, `agentSdkClient.startTask` **không** được gọi. Test thứ hai: tạo lượt khi `flow`, dựng lại app với `legacy`, `prepare`/`result`/`end` vẫn chạy hết; bấm dịch chương khác thì đi đường cũ.
- [ ] **Step 5:** Chạy → FAIL. Cài đặt, thêm vào `config.env`: `NOVEL_TRANSLATE_ENGINE=legacy`, `NOVEL_TRANSLATE_WORKFLOW_KEY`, `AI_AGENT_MCRS_BASE_URL`, `NOVEL_TRANSLATE_RUN_QUIET_MS`. `npm run typecheck && npm test` → pass.
- [ ] **Step 6:** Commit `feat: run chapters on the workflow engine behind a flag`.

### Task 7: Trả tên khối cho web, ghi tài liệu

**Package:** `modules/admin-view`, `modules/work-queue`

**Files:** Modify `adminViewService.ts`, `adminViewRoutes.test.ts`, `batchService.ts` + test, `README.md`.

**Interfaces — Produces** (chỉ thêm trường, không đổi trường cũ):
- `ChapterStatusRow.stepName?: string`, `.memoryTotal?: number`
- `ChapterReading.stepName?: string`; `memory` của bản dịch theo luồng: `{step: "CONTEXT"|…, status, name: {vi,en}}[]`, chỉ các khối ghi nhớ có trong `run.blocks`; đã `isRemembered` → tất cả `DONE`
- `BatchView.running.stepName?: string`

`stepName` = `run.currentBlockName` (nhãn nút trên sơ đồ) khi lượt đang mở.

- [ ] **Step 1:** Test: lượt mở ở `qa` → `stepName` = nhãn nút; luồng chỉ có `context` → `memoryTotal` 1; luồng không ghi nhớ → `memory` `[]`, `memoryTotal` 0; chương kiểu cũ → không có `stepName`, `memoryTotal`.
- [ ] **Step 2:** Chạy → FAIL. Cài đặt. `npm run typecheck && npm test` → pass.
- [ ] **Step 3:** README: cờ, bốn API, biến môi trường; danh sách việc trước khi bật: (1) gán role `NOVEL_TRANSLATE_SERVICE` cho service account `ai-agent-mcrs`; (2) gán `AI_AGENT_SERVICE` cho service account `novel-translate-service`, token có audience `ai-agent-mcrs`; (3) `ai_agents` có `novel-translation-flow-agent`; (4) `WORKFLOW_FLOWABLE_ENABLED=true` bên mcrs; (5) phát hành `translation.chapter`; (6) so hai kiểu trên vài chương rồi mới đổi cờ.
- [ ] **Step 4:** Commit `feat: expose workflow step names`.

### Task 8: Web hiện tên khối

**Package:** `dev-tool-web/src/app/features/novel-translate`

**Files:** Modify `models/{novel,batch,reading}.model.ts`, `models/{novel,reading}.mapper.ts` + spec, `models/chapter-status.mapper.ts`, `pages/novel-detail/panels/{chapter-table,batch-progress}/*`, `pages/chapter-reading/panels/reading-toolbar/*`, `pages/chapter-reading/chapter-reading.page.ts`, file i18n vi/en của feature.

Trước khi sửa: đọc `docs/standards/rules/fe-code-structure-rules.md`, chỉ dùng component `app-*`, chữ qua i18n.

- `stepName` có thì hiện nó thay cho `chapters.step.*` / `batch.step.*`; không có thì như cũ.
- `memory[].name` có thì hiện theo ngôn ngữ đang chọn; số chấm = `memoryTotal ?? 4`; `memoryTotal === 0` thì ẩn chấm và menu ghi nhớ.
- Thêm khoá `NOT_CHECKED` cho `chapters.reason`, `todo.list`, `batch.reason`: "Chưa chấm" / "Not reviewed"; việc cần làm: "Đọc rồi duyệt hoặc dịch lại" / "Read it, then approve or retranslate".
- Gửi ghi chú bị 409 thì hiện `errorMessage` của server.

- [ ] **Step 1:** Spec: mapper giữ `stepName`, `memoryTotal`, `memory[].name`, `NOT_CHECKED`; chapter-table hiện `stepName`; `memoryTotal` 0 không có chấm; dữ liệu không có trường mới hiển thị như cũ.
- [ ] **Step 2:** `npm run test` → FAIL ở spec mới.
- [ ] **Step 3:** Cài đặt, giữ bố cục hiện có; kiểm tra ở bề rộng 375px không tràn chữ với tên khối 40 ký tự.
- [ ] **Step 4:** `npm run test && npm run build` → pass. Commit `feat(novel-translate): show workflow block names`.

---

## Đối chiếu trước khi giao (checklist review)

- [ ] `workflow-provider` theo `api/application/domain/infrastructure`; `domain` không import Express, Mongo, HTTP client.
- [ ] Gọi mcrs qua `createApiClient` của core; không tự viết `fetch`.
- [ ] Route `/v1/internal/**` không nằm trong public routes; có test 401/403/2xx.
- [ ] Đầu vào kiểm bằng zod; DTO không dùng `any`.
- [ ] Không secret trong `config.env`, log, test.
- [ ] Sáu file JSON hợp đồng giống hệt bản bên `ai-agent-mcrs` (`diff -r`).
- [ ] `npm run typecheck && npm test` pass ở translate; `npm run test && npm run build` pass ở web.

## Ngoài phạm vi

Màn thiết kế luồng và sửa prompt trên web (phần 3), bật cờ `flow` (phần 4), xoá đường cũ, khối chờ người duyệt.
