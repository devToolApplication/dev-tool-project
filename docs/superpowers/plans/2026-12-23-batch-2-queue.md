# Hàng đợi và dịch hàng loạt — Implementation Plan (2/3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (or subagent-driven-development) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Chọn nhiều chương để tự dịch, tối đa 5 việc AI cùng lúc.

**Architecture:** Module mới `work-queue` trong novel-translate-service giữ mọi việc có gọi AI ở Mongo; một bộ phát việc tuần tự chọn việc bằng hàm thuần; `PipelineService` báo khi pipeline kết thúc. Web thêm chọn chương, khung tiến độ.

**Tech Stack:** Node 24 / Express 5 / Zod 4 / MongoDB / node:test; Angular, shared UI.

**Spec:** `docs/superpowers/specs/2026-12-23-batch-translate-review-design.md` (mục 1, 2, "Giới hạn và vận hành")

## Global Constraints

- Nhánh `feature/20261223_batch_translate`; không push `master`.
- `NOVEL_TRANSLATE_MAX_RUNNING` mặc định 5, kẹp trong 1..5.
- Một truyện: một việc dịch/gửi ghi chú/ghi nhớ tại một thời điểm, theo số chương tăng dần.
- Tối đa 500 chương một loạt. Loạt dịch mặc định chỉ chương chưa có bản dịch; chương đã duyệt không bao giờ bị loạt dịch đè.
- Service chạy một bản. `domain` không import Express/Mongo. Endpoint mới có test 401/403/2xx (xem: `READ`, làm: `EXECUTE`).
- Test cũ của pipeline vẫn pass; đổi hành vi cũ chỉ ở chỗ spec nêu.

## Review Focus

- Hai lượt `kick` chồng nhau (callback đến cùng lúc người bấm): không việc nào chạy hai lần, không quá giới hạn.
- Khởi động lại đúng lúc giữa "đã đánh dấu RUNNING" và "đã tạo job": việc quay lại chờ, không kẹt.
- Callback đến muộn cho việc đã huỷ hoặc đã tính quá hạn: không làm sai trạng thái việc mới.
- Chương bị xoá khỏi nguồn khi đang chờ: việc đó `NEEDS_LOOK`, hàng chạy tiếp.
- Bấm Dừng loạt khi một chương đang chạy: chương đó chạy nốt, không chương nào mới bắt đầu.

---

### Task 1: Miền và kho việc (`modules/work-queue/{domain,infrastructure}`)

**Files:** Create `domain/workItem.ts`, `domain/pickNext.ts`, `infrastructure/workItemRepository.ts`; Test `domain/pickNext.test.ts`, `infrastructure/workItemRepository.test.ts`

**Interfaces — Produces:**
```ts
export type WorkKind = "TRANSLATE" | "RESEND" | "MEMORY" | "REVIEW" | "STYLE";
export type WorkStatus = "WAITING" | "RUNNING" | "DONE" | "NEEDS_LOOK" | "CANCELLED";
export type WorkItem = { id: string; novelId: string; chapterId?: string; position: number; kind: WorkKind; status: WorkStatus;
  chapterIds?: string[];                        // REVIEW: cả danh sách trong một việc
  threadId?: string; part?: number; parts?: number;   // REVIEW (plan 3)
  priority: 0 | 1; batchId?: string; confirm?: boolean; pipelineId?: string; reason?: string; attempts: number; createdAt: Date; updatedAt: Date };
export const isChapterWork: (kind: WorkKind) => boolean; // TRANSLATE, RESEND, MEMORY
export function pickNext(waiting: WorkItem[], running: WorkItem[], max: number): WorkItem[];
// repo: add(items), findById, listActive(), listByBatch(novelId, batchId), findActiveByChapter(novelId, chapterId, kinds),
//       claim(id): boolean (WAITING→RUNNING, nguyên tử), update(id, patch), cancelWaiting(filter): number
```

- [ ] **Step 1: Test `pickNext`:** `never exceeds max counting what runs`; `one chapter work per novel, lowest position first` (bấm lẻ chương 50 khi chương 10 đang chờ → chọn 10); `priority decides which novel goes first`; `review and style do not block a novel`. Test repo: `claim succeeds once`.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `npm test && npm run typecheck` PASS. **Step 5:** commit `feat: work items and the rule for picking the next one`.

### Task 2: Điểm nối ở pipeline (`modules/translation-job`)

**Files:** Modify `application/pipelineService.ts`, `infrastructure/agentSdkClient.ts`; Test `application/pipelineHooks.test.ts`

**Interfaces — Produces:**
```ts
// PipelineServiceDeps
queue?: { ended(pipelineId: string, result: "finished"|"failed"|"blocked"|"timeout", lastWorkflow: Workflow): Promise<void>;
          quiet(pipelineId: string): Promise<boolean>;            // thuộc loạt → không notify từng chương
          remember(novelId: string, chapterId: string): Promise<void> };  // approve() xin ghi nhớ
startPipeline(novelId, chapterId, confirm?, options?: { skipMemoryGate?: boolean })
memoryGap(novelId, chapterId): Promise<{ chapterId: string; position: number } | null>
// AgentSdkClient
cancelTask(agentTaskId: string): Promise<void>   // POST /v1/internal/ai/tasks/runs/{id}/cancel
```
Không có `queue` thì hành vi y như cũ (approve tự enqueue).

- [ ] **Step 1: Test:** `reports the end of a pipeline once` (đạt, QA fail hết vòng, callback FAILED); `is quiet for a batch chapter`; `cancels the SDK run of a timed-out job and reports timeout`; `a failing cancel still times the job out`; `asks the queue to remember on approval`; `skipMemoryGate starts despite an unremembered previous chapter`.
- [ ] **Step 2–4:** FAIL → `emitFinished` thành async và gọi `queue.ended`; `reconcileTimeouts` gọi `cancelTask` (nuốt lỗi, log) → `npm test` PASS.
- [ ] **Step 5:** commit `feat: pipeline reports its end and cancels timed-out runs`.

### Task 2b: Một thread cho mỗi lô dịch

**Files:** Modify `novel-translate-service/src/modules/translation-job/{application/pipelineService.ts,infrastructure/translationJobRepository.ts}`; `ai-agent-sdk-service/src/modules/agent-runtime/{agentCliRuntime.ts,agentCliOutput.ts}`; `ai-agent-sdk-service/.agents/skills/novel-translation/SKILL.md`; Test `translation-job/application/translationThread.test.ts`, test runtime và skill hiện có của SDK

**Interfaces — Produces:**
```ts
startPipeline(novelId, chapterId, confirm?, options?: { skipMemoryGate?: boolean; threadId?: string })  // chỉ TRANSLATE dùng threadId
TranslationJobRepository.latestTranslateThread(pipelineIds: string[]): Promise<string | undefined>
```
`EDIT` giữ nguyên cách hiện tại (thread đã dịch chương đó); `QA` và ghi nhớ không truyền thread. SDK trả `threadId` thật của lượt đã chạy, kể cả khi resume hỏng và mở phiên mới. Resume hỏng vì không còn phiên thì SDK chạy lại ngay không resume, cho cả `CodexCliRuntime` và `ClaudeCliRuntime` (hiện Claude chưa có, Codex chỉ nhận hai câu lỗi ở stderr). Khi viết test, lấy câu lỗi bằng cách chạy CLI thật với một mã phiên không tồn tại, không đoán. Task 3 lấy `threadId` cho việc `TRANSLATE` từ các `pipelineId` của những việc cùng `batchId`; việc không có `batchId` mở thread mới.

- [ ] **Step 1: Test:** `startPipeline resumes the given thread for translate only`; `editing resumes the thread that translated the chapter`; `latest thread is the newest among the given pipelines`; (SDK) `returns the new thread id when resume fails`; `codex and claude run without resume when the session is gone`; `other failures are not retried as a lost session`; `documents that only the current chapter is answered and current terms win over memory`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm test` ở cả hai repo PASS.
- [ ] **Step 5:** commit `feat: translate a batch in one thread` (mỗi repo).

### Task 3: Bộ phát việc (`modules/work-queue/application`)

**Files:** Create `application/workDispatcher.ts`; Modify `src/app.ts`, `src/main.ts`, `cicd/k8s/config.env` (`NOVEL_TRANSLATE_MAX_RUNNING=5`); Test `application/workDispatcher.test.ts`

**Interfaces — Consumes:** Task 1, 2. **Produces:**
```ts
type Starter = (item: WorkItem) => Promise<{ pipelineId?: string } | "done">;
class WorkDispatcher { // thoả PipelineServiceDeps["queue"]
  constructor(deps: { repo, starters: Partial<Record<WorkKind, Starter>>, memoryGap, chapterState, onBatchDone, max: number })
  submit(item: NewWorkItem): Promise<WorkItem>   // thêm, kick, trả bản mới nhất
  kick(): Promise<void>                          // nối tiếp nhau qua một chuỗi promise
  ended(...), quiet(...), remember(...), recover(): Promise<void>
  finish(itemId: string, result: "DONE"|"NEEDS_LOOK", reason?: string): Promise<void>  // REVIEW, STYLE
}
```
Quy tắc:
- Starter ném `ConflictError` / "không tìm thấy" → `NEEDS_LOOK` kèm message; lỗi gọi AI SDK → `WAITING`, `attempts+1`, đủ 5 → `NEEDS_LOOK`; việc bị hoãn không được thử lại trong cùng lượt kick.
- `ended`: `finished` → `DONE`; kết thúc hỏng ở bước ghi nhớ và `attempts < 1` → đổi thành `MEMORY` `WAITING`; `timeout` và `attempts < 1` → `WAITING`; còn lại `NEEDS_LOOK`. Bỏ qua khi `pipelineId` không khớp việc đang `RUNNING`.
- `TRANSLATE` trong loạt: có `memoryGap` và chương trước không có việc `NEEDS_LOOK` → thêm việc `MEMORY` cho chương trước, việc hiện tại quay lại chờ; nếu đã `NEEDS_LOOK` → `skipMemoryGate`.
- `recover` (lúc khởi động và mỗi phút): `RUNNING` không có `pipelineId` quá 60s → `WAITING`; pipeline không còn job mở quá 60s → `DONE` nếu chương `QA_PASSED|APPROVED`, ngược lại như `timeout`.
- Loạt không còn việc `WAITING|RUNNING` → `onBatchDone(batchId)` đúng một lần (phát `translation.batch.finished`, titleKey `notification.translation.batchFinished`).

- [ ] **Step 1: Test (kho thật trên Mongo test, starter giả):** `runs at most max and fills a freed slot`; `concurrent kicks start each item once`; `marks a refused start and moves on`; `retries an unreachable SDK five times`; `runs missing memory first`; `goes on past a chapter that needs a look`; `retries memory once`; `ignores the end of a stale pipeline`; `recovers an item lost on restart`; `announces a finished batch once`; `the next chapter of a batch resumes its thread`; `another batch and a single click start their own`; `follows the new thread after a lost session`.
- [ ] **Step 2–4:** FAIL → cài đặt, nối ở `app.ts`, `main.ts` gọi `recover` → `npm test && npm run build` PASS.
- [ ] **Step 5:** commit `feat: dispatcher for AI work`.

### Task 4: Mọi lối vào đi qua hàng đợi (`modules/{translation-job,review,style-guide}/api`, `style-guide/application`)

**Files:** Modify `translationJobRoutes.ts`, `reviewRoutes.ts`, `styleSuggestionRoutes.ts`, `styleSuggestionService.ts`, `app.ts`; Test `modules/work-queue/api/entryPoints.test.ts`

**Interfaces — Produces:** `POST .../translate`, `.../memory`, `.../actions/send-notes` trả `201 {workItemId, pipelineId?}`; `GET suggestion` trả `status: "RUNNING"` cả khi đang chờ.

- Kiểm tra lúc bấm như cũ (đã duyệt cần `confirm`, chương đang chờ/đang chạy → 409, cổng ghi nhớ chỉ áp khi chương trước không có việc đang chờ/chạy); tác động chỉ xảy ra lúc bắt đầu.
- `approve` và `send-notes` huỷ việc `TRANSLATE` đang chờ của chương.
- `STYLE`: starter gọi `styleService.start`; callback của style gọi `dispatcher.finish`; bản nháp quá hạn coi như xong.

- [ ] **Step 1: Test:** `a click runs at once when a slot is free`; `a click waits when five are running and returns no pipelineId`; `approving cancels a waiting translation`; `a second click on a waiting chapter is a conflict`; `a style suggestion takes a slot`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm test` PASS (gồm toàn bộ test cũ).
- [ ] **Step 5:** commit `feat: every AI request goes through the queue`.

### Task 5: API loạt (`modules/work-queue/{application,api}`, `admin-view`)

**Files:** Create `application/batchService.ts`, `api/batchRoutes.ts`; Modify `admin-view/application/adminViewService.ts`, `app.ts`; Test `api/batchRoutes.test.ts`

**Interfaces — Produces:**
```
POST /v1/novels/:novelId/batches {kind:"TRANSLATE", chapterIds?: string[≤500], next?: 1..500, retranslate?: boolean}
   → 201 {batchId, queued, skipped}
GET  /v1/novels/:novelId/batches → [{batchId, kind, createdAt, counts: Record<WorkStatus,number>,
   needsLook: [{chapterId, position, reason}]}]  (mới nhất trước, tối đa 10)
POST /v1/novels/:novelId/batches/:batchId/cancel → {cancelled}
ChapterStatusRow.queued?: boolean
```
Để khung tiến độ đúng mockup, mỗi loạt trả thêm `total`, `running?: {chapterId, position, step}` (`step` là workflow đang chạy), và `needsLook[].reason` là **mã** để web dịch: `QA_FAIL | QA_BLOCKED | TECHNICAL | TIMEOUT | AI_UNAVAILABLE | CHAPTER_MISSING | REFUSED`. `WorkItem.reason` lưu đúng mã này (Task 3 ghi, message gốc chỉ vào log).
(`kind: "REVIEW"` thêm ở plan 3.) Đúng một trong `chapterIds` / `next`.

- [ ] **Step 1: Test:** `queues the next N untranslated chapters in order`; `skips approved, translated and already queued ones`; `retranslate includes passed and needs-review but never approved`; `rejects both or neither of chapterIds and next`; `cancel drops only what waits`; `lists counts and what needs a look`; `401/403/2xx`.
- [ ] **Step 2–4:** FAIL → cài đặt → PASS. **Step 5:** commit `feat: translation batches`.

### Task 6: Web (`features/novel-translate`, package `pages/novel-detail`)

**Files:** Create `api/batch-api.service.ts`, `pages/novel-detail/panels/batch-bar/*`, `pages/novel-detail/panels/batch-progress/*`; Modify `chapter-table` (ô chọn `app-check-box`), `novel-detail.page.{ts,html}`, `stores/translation-pipeline.store.ts`, `api/translation-pipeline-api.service.ts`, mapper chapter-status, module, i18n (kể cả `notification.translation.batchFinished`); Test `.spec.ts` cho từng component/service mới và store

**Interfaces — Consumes:** Task 4, 5.
- Chọn chương giữ qua các trang (tập `chapterId` ở page); "chọn N chương chưa dịch tiếp theo" gửi `next`; ô tick "dịch lại cả chương đã có bản dịch" kèm câu cảnh báo ghi chú chưa gửi.
- Khung tiến độ: đã xong / đang chạy / đang chờ / cần xem (bấm vào thì nhảy tới chương), nút Dừng; hỏi lại 5 giây khi còn việc, thôi hỏi khi hết hoặc rời màn.
- Trả về không có `pipelineId` → báo "đang chờ", không theo dõi.

- Giao diện theo mockup đã duyệt ở `docs/superpowers/specs/mockups/2026-12-23-batch-translate-review/`, màn 1 và 2: thanh hành động dính dưới màn hình; chọn theo khoảng "Từ chương … đến …" (kể cả chương ở trang khác, qua `chapter-status` với `size` ≤ 200). Test thêm: `selects a chapter range across pages`.

- [ ] **Step 1: Test:** `keeps the selection across pages`; `starts a batch from a selection and from N`; `shows progress and stops polling when done`; `cancel calls the API`; `a waiting translate shows a message and watches nothing`; `no batch controls without execute`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm run test && npm run build`, eslint không lỗi mới.
- [ ] **Step 5:** commit `feat: batch translation on the novel page`.

### Task 7: AI SDK và deploy (hỏi người dùng trước)

**Files:** Modify `ai-agent-sdk-service/cicd/k8s/config.env` (`AI_SDK_TASK_MAX_ACTIVE`)

- [ ] Đo RAM pod SDK (`/sys/fs/cgroup/memory.current`) và node với 2 lượt chạy, rồi đặt 5 và đo lại với 5. Sắp đầy hoặc pod bị khởi động lại → hạ cả hai biến xuống mức chịu được và báo người dùng.
- [ ] Deploy SDK → service → web (khi không còn lượt dịch nào đang chạy); thử loạt 3 chương.

## Đối chiếu checklist review

- [ ] BE (rule Node 14.3): module `work-queue` đúng tầng; domain thuần; repo nguyên tử khi claim; không promise trôi; test hàng đầy, giới hạn, khởi động lại, đua huỷ/xong; 401/403/2xx.
- [ ] FE (mục 16): component lá không inject API; page giữ state; không `!`; timer huỷ khi rời màn; i18n vi/en.
- [ ] Deploy (rule K8s): biến mới nằm ở `config.env`, `rollout status`.
