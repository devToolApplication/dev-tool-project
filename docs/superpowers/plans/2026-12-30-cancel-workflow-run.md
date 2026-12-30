# Huỷ lượt dịch đang chạy — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người dùng huỷ được một lượt dịch đang chạy, hoặc dừng tất cả lượt của một truyện.

**Architecture:** Web gọi novel-translate-service; service bỏ hàng đợi và gọi API huỷ của ai-agent-mcrs cho từng lượt. ai-agent-mcrs huỷ tác vụ AI, bỏ process Flowable, rồi báo lại lượt `STOPPED` / `USER_CANCELLED` qua callback kết thúc sẵn có.

**Tech Stack:** Java/Spring + Flowable + Mongo; Node.js/TypeScript + Mongo; Angular.

**Spec:** `docs/superpowers/specs/2026-12-30-cancel-workflow-run-design.md`

## Global Constraints

- Nhánh ở cả ba repo: `feature/20261230_huy_luot_chay`, tách từ nhánh mặc định mới nhất. Không code trên main/master.
- Đọc trước khi code: `be-code-structure-rules.md`, `be-flowable-rules.md`, `backend-nodejs-coding-rules.md`, `fe-code-structure-rules.md`, `be-keycloak-authorization-rules.md` (trong `docs/standards/rules/` của dev-tool-project) và `CLAUDE.md` của repo đang sửa.
- Chuỗi hợp đồng: `status = "STOPPED"`, `reason = "USER_CANCELLED"`.
- Quyền phía người dùng: `NOVEL_TRANSLATE_EXECUTE`.
- Không xoá bản nháp, không tự chạy lại.
- Web chỉ dùng shared component `app-*`, chữ qua i18n (vi, en), mobile-first.
- TDD: test fail trước, rồi mới code.

## Review Focus

1. Huỷ đúng lúc một bước đang thực thi: không được ghi đè lại trạng thái đã dừng, không khởi tạo tác vụ AI mới (Task 1).
2. Huỷ khi ai-agent-sdk-service lỗi: lượt vẫn phải dừng được sau khi sweeper thử lại, không kẹt `RUNNING` (Task 1).
3. Bấm huỷ hai lần, hoặc huỷ lượt đã xong: không lỗi, không đổi kết quả cũ (Task 1, 2).
4. Lượt còn `STARTING`, engine chưa biết tới (404): vẫn đóng được ở novel-translate (Task 2).
5. Dừng tất cả khi một lượt huỷ lỗi: các lượt còn lại vẫn được huỷ và người dùng biết số lỗi (Task 2).

---

### Task 1: ai-agent-mcrs — API huỷ lượt

Package: `com.lamld.aiAgent.modules.workflow.{api,application,domain,infrastructure.persistence}`

**Files:**
- Modify: `domain/type/EndReason.java`, `application/WaitLifecycleService.java`, `application/BlockStepService.java`, `api/RunInternalController.java`, `infrastructure/persistence/WorkflowRunRepository.java`, `WorkflowRunEntity.java`, `docs/workflow-runtime.md`
- Test: `WaitLifecycleServiceTest`, `BlockStepServiceTest`, `RunInternalControllerTest`, `RunSweeperTest`

**Interfaces:**
- Produces: `POST /v1/internal/workflow-runs/{runId}/cancel` → `ApiResponse<Void>`; quyền và kiểm chủ sở hữu giống `cancel-wait`.
- `EndReason.USER_CANCELLED`; `WorkflowRunEntity.stopRequested : boolean`.
- `WaitLifecycleService.cancelRun(String runId, String callerService)`.
- `@Query/@Update long requestStopIfRunning(String runId)` đặt `cancelRequested=true, stopRequested=true` khi `status=RUNNING`.

- [ ] **Step 1: Viết test fail**
  - `cancelRun_runningWithAiTask_cancelsTaskDiscardsAndReportsStopped`: task `waitingTaskId` bị huỷ, `engine.discard(runId)`, `provider.end` nhận `STOPPED`/`USER_CANCELLED`, entity `STOPPED`.
  - `cancelRun_parkedRun_stops`
  - `cancelRun_finishedRun_doesNothing`
  - `cancelRun_taskCancelFails_keepsRequestAndSweepRetries`: sau lỗi, `cancelRequested` còn `true`; `sweep()` lần sau kết thúc.
  - `cancelRun_wrongCaller_notFound`
  - `start_whenCancelRequested_returnsStopWithoutAiTask` (BlockStepService)
  - `start_cancelRequestedWhileAiStarting_cancelsNewTask`: yêu cầu huỷ xuất hiện giữa lúc khởi tạo → tác vụ mới bị huỷ, không lưu đè `cancelRequested`.
  - `deliver_whenCancelRequested_doesNotReportResult`
  - `finish_whenStopRequested_keepsStopped`
  - `cancel_401_403_2xx` (controller)
- [ ] **Step 2:** `mvn test` — các test mới FAIL.
- [ ] **Step 3:** Cài đặt. `retryCancellation` rẽ theo `stopRequested`: huỷ tác vụ (bỏ qua nếu không có hoặc `NotFoundException`) → `engine.discard` → cập nhật nguyên tử → `provider.end`. `completeCancellationIfRequested` giữ nguyên cho "dừng chờ"; thêm truy vấn riêng cho `STOPPED`. Entity không có `@Version`, nên mọi `runs.save` trong `BlockStepService` phải đọc lại và không lưu khi đã `cancelRequested`; nếu không đủ, chuyển các ghi đó thành `@Update` theo trường.
- [ ] **Step 4:** `mvn test` PASS.
- [ ] **Step 5:** Commit `feat(workflow): cancel a running flow run`.

### Task 2: novel-translate-service — huỷ một lượt và dừng cả truyện

Package: `src/modules/workflow-provider/{application,infrastructure,domain}`, `src/modules/work-queue/{application,api}`

**Files:**
- Create: `workflow-provider/application/runCancelService.ts`, `workflow-provider/api/runCancelRoutes.ts`
- Modify: `infrastructure/workflowEngineClient.ts`, `domain/workflowRun.ts`, `infrastructure/workflowRunRepository.ts`, `work-queue/application/workDispatcher.ts`, `src/app.ts`, OpenAPI
- Test: `runCancelService.test.ts`, `runCancelRoutes.test.ts`, `workflowRun.test.ts`, `workDispatcher.test.ts`

**Interfaces:**
- Consumes: Task 1 endpoint.
- Produces:
  - `WorkflowEngineClient.cancel(runId: string): Promise<"accepted" | "unknown">` (404 → `"unknown"`).
  - `POST /novels/:novelId/workflow-runs/:runId/cancel` → `{ runId }`.
  - `POST /novels/:novelId/stop` → `{ dequeued: number; cancelled: number; failed: number }`.
  - `PipelineEnd` thêm `"cancelled"`.

- [ ] **Step 1: Viết test fail**
  - `cancel_openRun_callsEngine`; `cancel_closedRun_isNoop`; `cancel_runOfOtherNovel_notFound`
  - `cancel_engineUnknown_closesRunStoppedUserCancelled`
  - `stop_dropsQueueBeforeCancellingRuns` (thứ tự gọi)
  - `stop_oneCancelFails_othersStillCancelled` → `failed: 1`
  - `queueEnd_userCancelled_isCancelled` (kể cả khi `accepted`)
  - `settle_cancelled_closesItemCancelledWithoutRetryOrBell`
  - `dispatcherCancel_byNovel_alsoStopsRunningReviewAndScan`
  - `lateResult_forCancelledRun_isIgnored`
  - routes: 401/403/2xx
- [ ] **Step 2:** `npm test` — FAIL.
- [ ] **Step 3:** Cài đặt. `stop` = `dispatcher.cancel({ novelId })` rồi huỷ từng run `STARTING|RUNNING` của truyện; thêm `listOpenByNovel(novelId)`.
- [ ] **Step 4:** `npm test` và `npm run build` PASS.
- [ ] **Step 5:** Commit `feat(translate): cancel a run or stop a whole novel`.

### Task 3: dev-tool-web — nút Huỷ và Dừng tất cả

Feature: `src/app/features/novel-translate`, `src/app/features/workflow/pages/run-timeline`, `src/app/core/integrations`

**Files:**
- Modify: `novel-translate/api/translation-pipeline-api.service.ts`, `stores/translation-pipeline.store.ts`, `pages/novel-detail/*`, `panels/run-history/*`, `workflow/pages/run-timeline/*`, i18n vi/en
- Test: `.spec.ts` tương ứng

**Interfaces:**
- Consumes: hai API của Task 2.
- Produces: `cancelRun(novelId: string, runId: string): Observable<void>`; `stopNovel(novelId: string): Observable<{ dequeued: number; cancelled: number; failed: number }>`.

- [ ] **Step 1: Viết test fail**
  - api: đúng method và URL cho hai lệnh.
  - ngăn lịch sử: nút "Huỷ" chỉ hiện khi `RUNNING` và có quyền; bấm → hộp xác nhận → mới gọi API → tải lại.
  - màn dòng thời gian: như trên, chỉ với `flowKey` bắt đầu `translation.`; `novelId` lấy từ phần đầu của `businessKey`.
  - màn truyện: nút "Dừng tất cả" có xác nhận; `failed > 0` thì báo số lượt chưa huỷ được.
  - lý do `USER_CANCELLED` hiện "Người dùng huỷ" / "Cancelled by user".
- [ ] **Step 2:** `npm run test` — FAIL.
- [ ] **Step 3:** Cài đặt theo component sẵn có (`app-button`, `app-dialog`). Nếu API dòng thời gian chưa trả `businessKey`, thêm trường đó vào `WorkflowTimelineResponse` ở Task 1.
- [ ] **Step 4:** `npm run test` và build PASS.
- [ ] **Step 5:** Commit `feat(web): cancel translation runs`.

---

## Đối chiếu checklist review
- Đúng module, `domain` không import Spring/Mongo/HTTP; DTO là `record`; trạng thái là `enum`.
- Controller mới có test 401/403/2xx; không thêm role mới.
- Không `any`; lỗi không bị nuốt.
- Web: shared component, i18n, test.
- Triển khai (cần duyệt riêng): ai-agent-mcrs → novel-translate-service → web.
