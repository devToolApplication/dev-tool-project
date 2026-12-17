# Job "phiên chat" cho backtest qua MCP — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cho Claude trong chat mở một AI job `CHAT_SESSION` ở trạng thái `RUNNING` (không gọi SDK) để dùng `jobId` đó chạy backtest qua `tradebot-mcp`, với hạn mức và vết như mọi AI job.

**Architecture:** Thêm loại job `CHAT_SESSION` (target `{budget}`, `targetKey = "SESSION"`), playbook riêng, một method `createSession` trong `AiJobCommandService` dựng job `RUNNING` thẳng nên `AiJobRunner` (chỉ nhặt `QUEUED`) bỏ qua. Mở qua `POST /v1/ai-jobs/sessions` (quyền `AI`) và tool MCP `tradebot_start_ai_session` ánh xạ endpoint đó. Guard, bộ đếm, call log, job quá giờ dùng lại nguyên.

**Tech Stack:** Java 21, Spring Boot 3.5, core-lib Java 1.0.0 (`ApiResponse`, exception chuẩn), MongoDB, JUnit 5 + Mockito + AssertJ.

**Spec:** `docs/superpowers/specs/2026-12-15-tradebot-chat-session-job-design.md` (đọc kèm `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md`).

**Repo / nhánh:** `services/trade-bot-mcrs`, nhánh `feature/20261215_mcp_chat_session_job` (đã tạo từ `master`). Mọi đường dẫn bên dưới tính từ `src/main/java/com/lamld/tradebotmcrs/` (main) và `src/test/java/com/lamld/tradebotmcrs/` (test). Chạy test: `mvn -q test -Dtest=<Class>`; cuối cùng `mvn test` toàn bộ.

## Global Constraints

- Phiên **không** gọi `ai-agent-mcrs` / SDK: job tạo thẳng `RUNNING`, `startedAt = now`, `deadlineAt = now + timeoutMinutes`.
- Mỗi lần **một** phiên đang chạy: `targetKey = "SESSION"`; mở lần hai trả `AI_JOB_ALREADY_RUNNING` kèm `jobId` cũ.
- `target = { "budget": <1..200> }`; vượt 200 → `EXPERIMENT_BUDGET_EXCEEDED` (như `EXPLORE_IDEA`); thiếu / không nguyên / < 1 → `AI_JOB_TARGET_INVALID` (hoặc `PARAM_INVALID` khi thiếu, giống `validateIdea`).
- Hạn mức mặc định: `apiCalls 300`, `timeoutMinutes 30`; `backtests = budget` (qua `AiJobLimits.withBacktests`).
- Chỉ role `TRADE_BOT_AI` mở phiên. Role khác → 403. Tạo `CHAT_SESSION` qua `POST /v1/ai-jobs` (đường QUEUED) bị từ chối.
- `allowedEndpoints` của playbook = của `EXPLORE_IDEA`, **không** chứa `/v1/ai-jobs` (seeder đã chặn cứng chuỗi này).
- Class ≤ 400 dòng, method ≤ 40 dòng, ≤ 4 tham số, ≤ 7 dependency (`AiJobCommandService` đang đúng 7: không thêm dependency). Enum cho loại, record cho DTO, comment tiếng Việt nói "tại sao", file UTF-8 không BOM.
- Không đổi hành vi luồng giao diện (`QUEUED` → SDK).

## Review Focus

1. Hai lần mở phiên liền nhau (kể cả đua nhau) → cùng một `jobId`, không tạo hai job (Task 3).
2. `budget` = 0, âm, 201, thiếu, chuỗi, số thực → từ chối đúng mã lỗi, không lưu job (Task 1, 4).
3. Phiên quá hạn / bị Dừng rồi AI gọi tiếp `tradebot_create_run` bằng `jobId` cũ → `AI_JOB_NOT_RUNNING` (Task 6).
4. Dùng `jobId` của phiên để gọi lại `POST /v1/ai-jobs/sessions` hoặc `POST /v1/ai-jobs` → bị guard chặn `AI_JOB_FORBIDDEN_ENDPOINT` (Task 6).
5. Người dùng OPERATOR / ADMIN gọi `/sessions`, và AI tạo `CHAT_SESSION` qua `POST /v1/ai-jobs` → bị từ chối, không có job nào bị dispatch sang SDK (Task 3, 4).
6. Dừng phiên không có `agentTaskId` → không gọi `agentTaskPort.cancelTask` (Task 3).

---

### Task 1: Loại job, target và policy (domain)

**Package:** `modules.aijob.domain.type`, `modules.aijob.domain.model`, `modules.aijob.domain.policy`.

**Files:**
- Modify: `modules/aijob/domain/type/AiJobType.java`, `modules/aijob/domain/model/AiJobTarget.java`, `modules/aijob/domain/policy/AiJobTargetPolicy.java`
- Test: `modules/aijob/domain/policy/AiJobTargetPolicyTest.java` (thêm), `modules/aijob/domain/model/AiJobTargetTest.java` (thêm hoặc tạo)

**Interfaces:**
- Produces: `AiJobType.CHAT_SESSION`; `AiJobTarget.SessionTarget(Integer budget)` với `toMap()` = `{"budget": budget}`; `AiJobTarget.fromMap(CHAT_SESSION, map)` đọc `budget` dạng `Number`; `AiJobTargetPolicy.validate(CHAT_SESSION, rawTarget, lookup)` trả `SessionTarget`; `AiJobTargetPolicy.targetKey(CHAT_SESSION, target)` = `"SESSION"`.

- [ ] **Step 1: Viết test fail** trong `AiJobTargetPolicyTest`: `sessionTargetAcceptsBudgetInRange` (1 và 200 → `SessionTarget`), `sessionTargetRejectsMissingBudget` (→ `PARAM_INVALID`), `sessionTargetRejectsZeroNegativeAndNonInteger` (0, -1, 1.5, "10" → `AI_JOB_TARGET_INVALID`), `sessionTargetRejectsBudgetAbove200` (201 → `EXPERIMENT_BUDGET_EXCEEDED`), `sessionTargetKeyIsConstant` (`"SESSION"`). Trong `AiJobTargetTest`: `fromMapRoundTripsSessionTarget`.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=AiJobTargetPolicyTest,AiJobTargetTest`. Expected: lỗi biên dịch / FAIL vì `CHAT_SESSION` chưa có.
- [ ] **Step 3: Thêm** `CHAT_SESSION` vào `AiJobType`; `SessionTarget` vào danh sách `permits` và `fromMap` của `AiJobTarget`; hai nhánh `switch` trong `AiJobTargetPolicy` (`validateSession` tái dùng cách kiểm `budget` của `validateIdea`: tách phần kiểm ngân sách dùng chung thành method private để không lặp lần thứ 2).
- [ ] **Step 4: Chạy lại** cùng lệnh. Expected: PASS. Rồi `mvn -q test` để thấy mọi `switch` khác trên `AiJobType` còn biên dịch; sửa nếu có `switch` thiếu nhánh.
- [ ] **Step 5: Commit** `feat(aijob): loại job CHAT_SESSION, target và policy`.

---

### Task 2: Playbook seed cho `CHAT_SESSION`

**Package:** `src/main/resources/playbooks`, `modules.aijob.infrastructure.config` (test seeder).

**Files:**
- Create: `src/main/resources/playbooks/CHAT_SESSION.json`, `src/main/resources/playbooks/CHAT_SESSION.md`
- Test: `modules/aijob/infrastructure/config/AiPlaybookSeederTest.java` (thêm ca)

**Interfaces:**
- Consumes: `AiJobType.CHAT_SESSION` (Task 1). `AiPlaybookSeeder` lặp `AiJobType.values()` và **bắt buộc** có `.json` + `.md` cho từng loại, `code == tên loại`, `version == 1`, `status == "ACTIVE"`, `outputSchema != null`.
- Produces: playbook `CHAT_SESSION` v1 ACTIVE.

- [ ] **Step 1: Viết test fail** `chatSessionPlaybookIsSeededWithExploreIdeaEndpointsAndNoAiJobEndpoint`: seed, đọc playbook `CHAT_SESSION`, kiểm `defaultLimits == (300, 0, 30)`, `allowedEndpoints` bằng tập của `EXPLORE_IDEA`, và không endpoint nào chứa `/v1/ai-jobs`.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=AiPlaybookSeederTest`. Expected: FAIL `Cannot load playbook seed for CHAT_SESSION`.
- [ ] **Step 3: Tạo** `CHAT_SESSION.json` (sao `allowedEndpoints` từ `EXPLORE_IDEA.json`, `defaultLimits {apiCalls 300, backtests 0, timeoutMinutes 30}`, `outputSchema` là object rỗng hợp lệ `{"type":"object"}`) và `CHAT_SESSION.md` (một đoạn mô tả "phiên chat do người dùng điều khiển", **giữ nguyên các câu bắt buộc** trong `REQUIRED_PROMPT_SENTENCES` và đủ 5 placeholder `{{jobId}} {{type}} {{target}} {{note}} {{limits}}` — sao khuôn từ `EXPLORE_IDEA.md`).
- [ ] **Step 4: Chạy lại** `AiPlaybookSeederTest`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(aijob): playbook CHAT_SESSION`.

---

### Task 3: `AiJobCommandService.createSession` (application)

**Package:** `modules.aijob.application`.

**Files:**
- Modify: `modules/aijob/application/AiJobCommandService.java`
- Test: `modules/aijob/application/AiJobCommandServiceTest.java` (thêm ca), `modules/aijob/application/AiJobStopCommandServiceTest.java` (thêm ca nếu chưa có)

**Interfaces:**
- Consumes: `AiJobTarget.SessionTarget`, `AiJobTargetPolicy` (Task 1), playbook `CHAT_SESSION` (Task 2), `AiJobCreateOutcome.Created/Duplicate`.
- Produces: `AiJobCreateOutcome createSession(Integer budget, String note, Actor actor)`.
- Thay đổi hành vi: `create(type, ...)` (đường QUEUED) với `type == CHAT_SESSION` ném `ForbiddenException(AI_JOB_TYPE_FORBIDDEN)` trước mọi truy vấn DB.

- [ ] **Step 1: Viết test fail** trong `AiJobCommandServiceTest`: 
  - `aiCallerStartsRunningSessionWithoutQueueing` — `hasRole("TRADE_BOT_AI")=true`; kết quả `Created`, job `status == RUNNING`, `startedAt == now`, `deadlineAt == now + 30 phút`, `limits == (300, budget, 30)`, `targetKey == "SESSION"`, `playbook == CHAT_SESSION@1`.
  - `sessionRejectsCallerWithoutAiRole` — operator và admin → `AI_JOB_TYPE_FORBIDDEN`, `verify(jobRepository, never()).save`.
  - `secondSessionReturnsDuplicateWithExistingJobId` — `findFirstByTargetKeyAndStatusIn("SESSION", ...)` có job → `Duplicate(id)`, không `save`.
  - `concurrentSessionInsertFallsBackToDuplicate` — `save` ném `DuplicateKeyException`, lần tìm lại có job → `Duplicate`.
  - `queuedCreateRejectsChatSessionType` — `create(CHAT_SESSION, Map.of("budget", 5), null, aiActor)` → `AI_JOB_TYPE_FORBIDDEN`, không `save`.
  
  Trong `AiJobStopCommandServiceTest`: `stoppingSessionWithoutAgentTaskDoesNotCallAgent` — job `RUNNING`, `agentTaskId == null` → `verify(agentTaskPort, never()).cancelTask(any())`.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=AiJobCommandServiceTest,AiJobStopCommandServiceTest`. Expected: FAIL / lỗi biên dịch (`createSession` chưa có).
- [ ] **Step 3: Implement `createSession`** theo `create`: kiểm `actorResolver.hasRole("TRADE_BOT_AI")`; validate qua `targetPolicy.validate(CHAT_SESSION, Map.of("budget", budget), targetLookup)`; dò trùng `targetKey`; dựng job qua một method private `runningSessionJob(...)` (giống `queuedJob` nhưng `RUNNING`, có `startedAt`, `deadlineAt`, `limits = playbook.defaultLimits().withBacktests(budget)`); `insert(job)` dùng chung. Thêm vào đầu `authorize(type)` nhánh chặn `CHAT_SESSION`. Giữ comment tiếng Việt nêu lý do "tạo thẳng RUNNING để AiJobRunner bỏ qua".
- [ ] **Step 4: Chạy lại** hai class test. Expected: PASS.
- [ ] **Step 5: Commit** `feat(aijob): tạo phiên chat RUNNING không qua SDK`.

---

### Task 4: REST `POST /v1/ai-jobs/sessions` (api)

**Package:** `modules.aijob.api`, `modules.aijob.api.request`, `common.security`.

**Files:**
- Create: `modules/aijob/api/request/AiSessionCreateRequest.java`
- Modify: `modules/aijob/api/AiJobController.java`; `Permissions` không đổi (dùng `Permissions.AI`); `common/security/AiJobGuardFilter.java` (miễn guard cho đúng đường dẫn này)
- Test: `modules/aijob/api/AiJobControllerTest.java` (hoặc tên controller test hiện có), `common/security/AiJobGuardFilterTest.java` và `AiJobGuardFilterWebTest.java` (thêm ca)

**Interfaces:**
- Consumes: `AiJobCommandService.createSession` (Task 3).
- Produces: `record AiSessionCreateRequest(@NotNull @Min(1) @Max(200) Integer budget, @Size(max = 1000) String note)`; `POST /v1/ai-jobs/sessions` → `202` + `ApiResponse<AiJobResponse>` khi tạo mới; `409` + `jobId` trong `data` khi trùng (cùng cấu trúc với `create`).
- Phương thức controller nằm sau `@PreAuthorize(Permissions.AI)` ở mức method (ghi đè `HUMAN_READ` mức class).

- [ ] **Step 1: Viết test fail** — controller (theo be-keycloak-authorization-rules: 401/403/2xx): `sessionsRequires401WithoutToken`, `sessionsReturns403ForOperatorAdminViewer`, `sessionsReturns202ForAiRole`, `sessionsReturns409WithExistingJobIdWhenDuplicate`, `sessionsReturns400ForBudgetBelowOneOrMissing`. Filter: `guardFilterLetsAiCreateSessionWithoutJobId` (POST `/v1/ai-jobs/sessions` không có `X-AI-Job-Id` → tới controller) và `guardFilterStillRejectsOtherAiCallsWithoutJobId` (ví dụ `POST /v1/experiments`).
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=AiJobControllerTest,AiJobGuardFilterTest,AiJobGuardFilterWebTest`. Expected: FAIL.
- [ ] **Step 3: Implement** request record, method controller `createSession` (chỉ gọi `commandService.createSession(request.budget(), request.note(), actorResolver.current(null))` rồi dựng response y như `create`; tách phần dựng 202/409 dùng chung thành method private để không lặp), và miễn guard cho `POST /v1/ai-jobs/sessions` trong `AiJobGuardFilter` bằng hằng đường dẫn đặt trong `common/security` (một nơi, tool MCP ở Task 5 dùng lại).
- [ ] **Step 4: Chạy lại.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(aijob): endpoint mở phiên chat cho role AI`.

---

### Task 5: Tool MCP `tradebot_start_ai_session` và hợp đồng test

**Package:** `modules.mcp.api.aijob`, `modules.mcp.application`.

**Files:**
- Create: `modules/mcp/api/aijob/StartAiSessionTool.java`
- Modify: `modules/mcp/application/McpCallerPolicy.java` (miễn guard cho endpoint mở phiên), `test/.../modules/mcp/api/McpToolContractTest.java`
- Test: `modules/mcp/api/aijob/StartAiSessionToolTest.java`, `modules/mcp/application/McpAiJobGuardTest.java` hoặc `McpCallerPolicyTest` (thêm ca)

**Interfaces:**
- Consumes: `AiJobCommandService.createSession`, hằng đường dẫn Task 4.
- Produces: `StartAiSessionTool implements ToolHandler<Input, Output>`; `record Input(@NotNull @Min(1) @Max(200) Integer budget, @Size(max = 1000) String note)`; `record Output(String jobId, boolean alreadyRunning, AiJobLimits limits, Instant deadlineAt)`; `descriptor()` = `("tradebot_start_ai_session", "Mở phiên chat có hạn mức để chạy backtest qua MCP. Trả jobId dùng cho các tool khác; nếu đã có phiên đang chạy thì trả jobId đó.", Input.class, "POST /v1/ai-jobs/sessions")`; `@PreAuthorize(Permissions.AI)` trên `call` (trùng controller).

- [ ] **Step 1: Viết test fail** — `StartAiSessionToolTest`: `createdSessionReturnsJobIdLimitsAndDeadline`, `duplicateReturnsExistingJobIdFlaggedAlreadyRunning`, `endpointIsPostSessions`. `McpCallerPolicy` test: `startSessionEndpointSkipsJobGuardEvenWhenJobIdRequired`, `otherEndpointsStillRequireJobId`. `McpToolContractTest`: đổi số tool 42 → 43; `FORBIDDEN_FRAGMENTS` giữ `/v1/ai-jobs` nhưng cho phép đúng `/v1/ai-jobs/sessions` (so khớp chính xác, không phải "chứa").
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=StartAiSessionToolTest,McpCallerPolicyTest,McpToolContractTest`. Expected: FAIL.
- [ ] **Step 3: Implement** tool (gọi service, ánh xạ `Created`/`Duplicate` sang `Output`), và `McpCallerPolicy.requiresJobGuard(String jobId, ToolEndpoint endpoint)` (hoặc cách tương đương ≤ 4 tham số) để endpoint mở phiên được miễn; cập nhật chỗ gọi trong `McpAiJobGuard`.
- [ ] **Step 4: Chạy lại** ba class. Expected: PASS.
- [ ] **Step 5: Commit** `feat(mcp): tool tradebot_start_ai_session`.

---

### Task 6: Kiểm thử đầu-cuối qua MCP

**Package:** `test/.../e2e`.

**Files:**
- Modify: `test/java/com/lamld/tradebotmcrs/e2e/McpEndToEndTest.java`

**Interfaces:**
- Consumes: mọi thứ ở Task 1–5; hạ tầng test sẵn có của class này (đọc cách nó dựng Mongo và gọi `/mcp` trước khi viết).

- [ ] **Step 1: Viết các ca fail:** `startSessionThenCreateRunUsesSessionJobAndCountsBacktest` (mở phiên budget 2 → tạo experiment + run với `jobId` → `usage.backtests == 1`, `resultLinks` có RUN); `runBeyondBudgetIsRejectedWithLimitExceeded` (run thứ 3 → `AI_JOB_LIMIT_EXCEEDED`); `secondStartReturnsSameJobId`; `expiredOrStoppedSessionRejectsNewRun` (đặt `deadlineAt` quá khứ + chạy `AiJobTimeoutRunner`, hoặc Dừng → run → `AI_JOB_NOT_RUNNING`); `sessionJobIdCannotStartAnotherSession` (gọi start với `jobId` phiên → bị guard chặn); `noAgentTaskIsEverStarted` (`verify(agentTaskPort, never()).startTask(any())` sau khi chờ một chu kỳ `AiJobRunner.dispatchNext`).
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=McpEndToEndTest`. Expected: các ca mới FAIL nếu có chỗ hở; sửa code (không sửa test) cho tới khi PASS.
- [ ] **Step 3: Chạy toàn bộ** `mvn test`. Expected: 100% PASS.
- [ ] **Step 4: Commit** `test(mcp): e2e phiên chat chạy backtest`.

---

### Task 7: Cập nhật tài liệu

**Package:** không (tài liệu repo cha, `docs/superpowers/specs/tradebot/...`).

**Files:**
- Modify: `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md` (§7.11 danh sách loại job và ví dụ `CHAT_SESSION`; §13 thêm `POST /v1/ai-jobs/sessions`), `docs/superpowers/specs/tradebot/tradebot-mcp.md` (thêm tool `tradebot_start_ai_session`, số tool 43, cách dùng `jobId`).

- [ ] **Step 1: Sửa hai file** đúng các mục trên; ghi rõ "không gọi SDK" và quy tắc một phiên.
- [ ] **Step 2: Commit** ở repo cha: `docs: cập nhật spec cho phiên chat AI` (chỉ hai file này, `git add -- <path>`).

---

### Task 8 (tuỳ chọn, repo `web/dev-tool-web`): nhãn loại job mới

**Chỉ làm khi người dùng đồng ý và đặt tên nhánh cho `web/dev-tool-web`** (AGENTS.md: hỏi trước khi tạo nhánh). Thêm `CHAT_SESSION` vào kiểu `AiJobType` của FE (`models/ai-job/ai-job-target.ts`, `models/status.ts`, mock `testing/mock-db.ts`) và nhãn i18n `vi` "Phiên chat" / `en` "Chat session" trong `core/i18n/features/trade-bot.i18n.json`; test `ai-job-model.spec.ts` kiểm nhãn và target `{budget}`. Chưa có phiên thì danh sách job hiện loại lạ như thế nào phải được kiểm trước khi làm (nếu FE đã hiện được chuỗi thô thì task này chỉ là trang trí).

---

## Đối chiếu checklist review (mục 12 `be-code-structure-rules.md`)

**Core lib**
- [x] Không đổi pom; trả `ApiResponse` của core; lỗi qua `ForbiddenException`/`ValidationException`/`ConflictException` của core.
- [x] Mã lỗi dùng sẵn trong `TradeBotErrorCode` (`AI_JOB_TYPE_FORBIDDEN`, `AI_JOB_ALREADY_RUNNING`, `AI_JOB_TARGET_INVALID`, `EXPERIMENT_BUDGET_EXCEEDED`); không thêm mã mới.
- [x] Không cache mới.

**Cấu trúc**
- [x] `AiJobType`/`SessionTarget`/policy ở `aijob.domain.*`; service ở `application`; controller + request ở `api`; tool ở `mcp.api.aijob`; seed ở `resources/playbooks`.
- [x] Không import ngược chiều; không trả Entity ra API (dùng `AiJobResponse`).
- [x] `mcp.api` chứa 43 tool theo nhóm thư mục; không thêm lớp chỉ chuyển tiếp.
- [ ] "Mỗi tài nguyên một endpoint danh sách có phân trang": không áp dụng (không thêm tài nguyên mới; danh sách job có sẵn).

**Đặt tên**
- [x] Hậu tố `Tool`, `Request`, `Policy`, `Service`; method `createSession`, `validateSession`; không dùng tên bị cấm.

**Kích thước**
- [x] `AiJobCommandService` giữ 7 dependency, thêm một method ngắn; tách method dùng chung để không lặp lần thứ 3 (kiểm ngân sách, dựng response 202/409).

**Dễ đọc và an toàn**
- [x] Loại job là enum; target là record; không `Map<String,Object>` mới cho dữ liệu có hình dạng (target vào/ra qua `SessionTarget`).
- [x] Thời điểm dùng `Instant` từ `Clock`; ID do `BacktestIdGenerator` sinh.

**Thư viện bên thứ ba**
- [x] Không thêm thư viện.

**Spring**
- [x] Constructor injection; không `@Value`; controller không try/catch.
- [ ] `@Transactional`: `createSession` ghi một document nên không cần.
