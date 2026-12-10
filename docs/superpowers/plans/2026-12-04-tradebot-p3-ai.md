# trade-bot-mcrs Phase 3: AI job, review, thảo luận, ghi chú, chart và realtime — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người dùng bấm nút để giao việc cho agent `tradebot-analyst`; tradebot giới hạn và ghi nhật ký mọi lời gọi của agent, nhận callback, phát trạng thái qua STOMP; có review AI có bằng chứng, luồng thảo luận, ghi chú setup, và API chart cho giao diện.

**Architecture:** Module `aijob` (job, playbook, runner, guard filter, callback, timeout), `discussion` (review, thread, note, kiểm bằng chứng), `chart` (API đọc nến/indicator/lớp phủ, STOMP publisher). Gọi `ai-agent-mcrs` qua port `AgentTaskPort`, cài bằng Feign của `core-client` (mode `SERVICE`, client `trade-bot-mcrs`) ở `integrations/aiagent`. `AiJobGuardFilter` ở `common/security` chạy sau xác thực, chỉ với token có role `TRADE_BOT_AI`.

**Tech Stack:** Java 21, Spring Boot 3.5, Spring Data MongoDB, Spring WebSocket (STOMP, simple broker), core 1.0.0 (`core-client`), WireMock, Testcontainers Mongo 7.

**Spec:** `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md` (§7.11–7.13, §13.8, API-013–017), `discussion.md` (API-002–004), `chart.md` (API-010, 011), `security.md` §14, `decisions/ADR-001-ai-agent-integration.md`, `../dev-tool-web/README.md` REQ-022–024 (kiểu bằng chứng, chỗ gắn), `README.md` §21 mục 4–5.

**Phụ thuộc:** P0, P1, P2 xong. Bên ngoài: `2026-12-04-tradebot-ai-agent-mcrs.md` (API nội bộ chạy/huỷ task, secret `tradebot-callback-auth`), `2026-12-04-tradebot-ai-agent-sdk-service.md` (agent, huỷ), `2026-12-04-tradebot-mcp.md`, realm (client `trade-bot-ai`, `ai-agent-mcrs` có `TRADE_BOT_SERVICE`).

**Nhánh:** `feature/20261202_tradebot_service` trong `services/trade-bot-mcrs`.

## Global Constraints

- Loại job và quyền tạo: `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` → `TRADE_BOT_OPERATOR`; `DRAFT_RULE`, `EXPLORE_IDEA` → `TRADE_BOT_ADMIN`.
- Giới hạn mặc định (apiCalls/backtests/timeoutMinutes): REVIEW_RUN 60/0/15; REPLY_THREADS 80/0/15; EXPLORE_IDEA 300/`budget` (≤ 200)/30; DRAFT_RULE 40/0/10; COMPARE_RUNS 60/0/15.
- Trạng thái job: `QUEUED → RUNNING → SUCCEEDED | FAILED | STOPPED | TIMED_OUT`; một job đang chạy mỗi `targetKey` (unique partial index `status ∈ {QUEUED, RUNNING}`) → `409 AI_JOB_ALREADY_RUNNING` kèm `jobId`.
- Guard: thiếu/sai `X-AI-Job-Id` hoặc job không `RUNNING` → `403 AI_JOB_NOT_RUNNING`; ngoài `allowedEndpoints` hoặc thuộc danh sách đen (approve, disable, `force`, `/v1/admin/**`, `/v1/ai-jobs/**`) → `403 AI_JOB_FORBIDDEN_ENDPOINT`; target ngoài phạm vi → `403 AI_JOB_TARGET_MISMATCH`; `usage.apiCalls ≥ limits.apiCalls` → `429 AI_JOB_LIMIT_EXCEEDED`; tạo run khi hết `backtests` hoặc ngân sách → 429. Chỉ lời gọi qua job, endpoint/target và quota mới tăng `usage.apiCalls`; request bị từ chối có job hợp lệ vẫn được log với `rejected`, còn thiếu/không tồn tại job chỉ ghi WARN ứng dụng theo AGT-Q1/Q2.
- Token `trade-bot-ai` không bao giờ gọi được `/v1/internal/**` (role); callback chỉ nhận token có `TRADE_BOT_SERVICE` **và** `azp == ai-agent-mcrs`.
- Callback tới job đã `STOPPED`/`TIMED_OUT` → chỉ lưu `result`, không đổi trạng thái.
- `ai_job_logs` giữ 180 ngày (TTL index trên `at`); không lưu nguyên body.
- Nội dung do AI viết lưu nguyên văn dạng text/markdown; không render HTML phía server.
- Mỗi controller có test 401/403/2xx.

## Review Focus

1. Callback tới trước khi runner kịp ghi `agentTaskId`/`RUNNING` (agent rất nhanh) → callback phải tìm job theo `id` trong URL và chấp nhận cả khi đang `QUEUED`→ chuyển thẳng trạng thái cuối. Task 8 test.
2. Gọi `ai-agent-mcrs` thất bại (503) khi khởi động job → job `FAILED` với `AGENT_UNAVAILABLE`, `targetKey` được nhả (job khác tạo được ngay). Task 6 test.
3. Agent gọi đồng thời nhiều tool → `usage.apiCalls` tăng atomic, không vượt giới hạn quá 0 (dùng `findOneAndUpdate` với điều kiện `usage.apiCalls < limits.apiCalls`). Task 7 test.
4. Bằng chứng trỏ `tradeNo` không tồn tại hoặc `dimension` lạ → 400 `EVIDENCE_INVALID` với đường dẫn trường; review không được lưu một phần. Task 1 test.
5. Người dùng thường (không role AI) gửi header `X-AI-Job-Id` giả → guard bỏ qua (không áp, không ghi log AI), tin nhắn vẫn là của người. Task 7 test.

## Quyết định trong plan (README §21 mục 4–5, cần chủ dự án rà)

- **Schema** (Task 1–3):
  - `run_reviews`: `{ _id "rev_<ulid>", runId, version (tăng theo run), author {type: AI|USER, id, name}, aiJobId, summary, sections { strengths[], weaknesses[], lossCauses[], suggestions[] } mỗi phần tử { id (s1, w1, c1, g1…), text, evidence[] }, createdAt }`; index `{runId:1, version:-1}` unique.
  - `discussion_threads`: như discussion.md API-003, thêm `anchor {type, ref}` theo REQ-023, `aiJobIds[]`; index `{runId:1, status:1}`, `{setupCode:1, status:1}`, `{status:1, updatedAt:1}`.
  - `setup_notes`: `{ _id "note_<ulid>", setupCode, runId, threadId, conclusion, createdBy {id, name, type}, createdAt, updatedAt, updatedBy }`; index `{setupCode:1, createdAt:-1}`.
- **Kiểm tra bằng chứng** (`EvidenceValidator`): `evidence[] = {type, label, count?, params}`; theo `type` (REQ-022):
  - `TRADES_FILTER`: `params` chỉ gồm khoá lọc của `GET /runs/{id}/trades`, giá trị hợp lệ; số lệnh khớp > 0; nếu có `count` thì phải bằng số thật.
  - `LOSS_GROUP`: `dimension` thuộc `Dimension`, `bucket` có trong loss-analysis của run; `count` khớp.
  - `TRADE`: `{instrumentId, tradeNo}` tồn tại trong `backtest_trades` của run.
  - `WINDOW`: `windowIndex` trong `perWindow`.
  - `INSTRUMENT`: mã thuộc universe run.
  - `CHART_RANGE`: `{instrumentId, tf, from, to}` hợp lệ, mã thuộc universe, `from < to`.
- **Giả thuyết trước mỗi lần chạy**: run do token AI tạo phải có `hypothesis` (10–1000 ký tự), lưu vào `backtest_runs.hypothesis` và tự thêm một note vào experiment; thiếu → 400 `RUN_HYPOTHESIS_REQUIRED`. Người dùng không bắt buộc.
- **Playbook**: seed 5 playbook `version 1, ACTIVE` khi khởi động nếu chưa có (`AiPlaybookSeeder`), nội dung ở `src/main/resources/playbooks/<TYPE>.md` + `<TYPE>.json` (`defaultLimits`, `allowedEndpoints`, `outputSchema`). `allowedEndpoints` là mẫu `METHOD /v1/path/{var}`; `{target.*}` ràng buộc biến với target của job. Bảng ở Task 4.

### Chốt khi viết test case P3 (2026-12-06, mã AGT-Q trong `test-cases/tradebot/40-ai-job-backend.md`)

| Mã | Quyết định | Task |
|---|---|---|
| AGT-Q1 | Lời gọi token AI thiếu `X-AI-Job-Id` hoặc job không tồn tại: không ghi `ai_job_logs`; chỉ log ứng dụng WARN `AI_JOB_NOT_RUNNING` kèm `azp`, `path`. | 7 |
| AGT-Q2 | Lời gọi bị guard từ chối **không** tăng `usage.apiCalls` (giữ thứ tự job → endpoint → tăng); vẫn ghi một dòng log `rejected`. Câu "kể cả bị từ chối… tăng `usage`" ở `aijob.md` §13.3 cần sửa cho khớp. | 7 |
| AGT-Q3, Q8 | Thêm `AI_JOB_NOT_FOUND` (404) vào `TradeBotErrorCode`; dùng cho `GET /v1/ai-jobs/{id}`, `/log`, `/stop` và callback. Run không tồn tại khi tạo job vẫn là `422 AI_JOB_TARGET_INVALID`. Xác nhận sdk-service không retry callback khi nhận 4xx. | 5, 8 |
| AGT-Q4 | Anchor của luồng sai (lệnh, cửa sổ, nhóm không tồn tại, `type` lạ) → `400 EVIDENCE_INVALID`, `field` bắt đầu `anchor.`; dùng chung `EvidenceValidator`. | 2 |
| AGT-Q5 | `windowIndex` đếm từ 0 (bằng chứng, anchor, overlay); ghi vào REQ-022, giao diện hiển thị "cửa sổ 1" cho index 0. | 1, 2, 10 |
| AGT-Q6 | `POST /v1/ai-jobs/{id}/stop` trả 200 kèm job đã `STOPPED`. | 8 |
| AGT-Q7 | `GET /v1/ai-jobs` mặc định sắp `createdAt` giảm dần. | 5 |
| AGT-Q9 | `COMPARE_RUNS` với `runA = runB` → `422 AI_JOB_TARGET_INVALID`. | 4 |
| AGT-Q10 | Mỗi phần tử `weaknesses` và `lossCauses` phải có ít nhất 1 bằng chứng, thiếu → `400 EVIDENCE_INVALID`; `strengths`, `suggestions` tuỳ chọn. | 1 |
| AGT-Q11 | Độ dài tối đa: `body` tin nhắn 4000, `conclusion` 2000, `note` của job 1000 ký tự; vượt → `400 PARAM_OUT_OF_RANGE`. | 2, 3, 5 |
| AGT-Q12 | `GET /v1/charts/indicators` nhận tối đa 10 spec; vượt → `400 INDICATOR_SPEC_INVALID`. | 10 |
| AGT-Q13 | `EXPLORE_IDEA` thiếu `target.budget` → `400 PARAM_INVALID` (`field = target.budget`); không có budget mặc định. | 4, 5 |

---

### Task 1: Review AI có bằng chứng (API-002)

**Package:** `modules.discussion.*`.

**Files:**
- Create: `modules/discussion/domain/model/{RunReview,ReviewItem,Evidence,Author,EvidenceRunView}.java`, `domain/type/{EvidenceType,AuthorType,ReviewSection}.java`, `domain/evidence/EvidenceValidator.java`
- Create: `modules/discussion/infrastructure/persistence/{RunReviewEntity,RunReviewRepository}.java`
- Create: `modules/discussion/application/{ReviewCommandService,ReviewQueryService,EvidenceRunViewLoader}.java`
- Create: `modules/discussion/api/ReviewController.java`, `api/request/ReviewCreateRequest.java`, `api/response/ReviewResponse.java`
- Test: `EvidenceValidatorTest`, `ReviewCommandServiceTest`, `ReviewControllerTest`

**Interfaces:**
- Produces:
  - `record Evidence(EvidenceType type, String label, Integer count, Map<String,Object> params)`; `enum EvidenceType { TRADES_FILTER, LOSS_GROUP, TRADE, WINDOW, INSTRUMENT, CHART_RANGE }`.
  - `record EvidenceRunView(String runId, List<InstrumentId> universe, int windowCount, Map<Dimension, Map<String,Integer>> lossBuckets, Predicate<TradeRef> tradeExists, ToIntFunction<Map<String,Object>> countTrades)` — nạp bởi `EvidenceRunViewLoader` từ `RunQueryService`, `LossAnalysisQueryService`, `backtest_trades`.
  - `EvidenceValidator.validate(List<ReviewItem> items, String sectionPath, EvidenceRunView run): List<FieldError>` — quy tắc ở mục Quyết định; `field` dạng `sections.weaknesses[0].evidence[1].params.bucket`.
  - `ReviewCommandService.create(String runId, ReviewCreateCommand cmd, Actor actor): RunReview` — run phải `DONE`; kiểm bằng chứng (lỗi → `ValidationException(EVIDENCE_INVALID 400, errors)`); version = max+1; `author.type = AI`, `aiJobId` từ header; `resultLinks` của job thêm `{kind: REVIEW, ref}` (qua `AiJobLinkPort`, Task 5 cài; trước đó no-op).
  - Endpoint: `POST /v1/runs/{runId}/reviews` (`hasRole('TRADE_BOT_AI')`, hằng `Permissions.AI`), `GET /v1/runs/{runId}/reviews`, `GET /v1/runs/{runId}/reviews/latest` (READ; chưa có → 404 `REVIEW_NOT_FOUND`).
  - `TradeBotErrorCode` thêm: `EVIDENCE_INVALID` 400, `REVIEW_NOT_FOUND` 404, `THREAD_NOT_FOUND` 404, `THREAD_INVALID_STATE` 409, `NOTE_NOT_FOUND` 404, `NOTE_FORBIDDEN` 403, `RUN_NOT_DONE` 422 (nếu P2 chưa thêm).

- [x] **Step 1: Test validator** — mỗi `type` một ca hợp lệ, một ca sai (`bucket` không có, `tradeNo` 999, `windowIndex` = windowCount, mã ngoài universe, `count` lệch); nhiều lỗi trả cùng lúc với đường dẫn đúng.
- [x] **Step 2: Test service/controller** — review hợp lệ lưu version 1 rồi 2; một bằng chứng sai → 400 và không lưu; VIEWER POST → 403; AI POST → 201; latest trả bản mới nhất.
- [x] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(discussion): ai run reviews with validated evidence"`

### Task 2: Luồng thảo luận (API-003)

**Package:** `modules.discussion.*`.

**Files:**
- Create: `domain/model/{DiscussionThread,ThreadMessage,Anchor,Assessment}.java`, `domain/type/{ThreadStatus,AnchorType}.java`, `domain/thread/ThreadStateMachine.java`
- Create: `infrastructure/persistence/{DiscussionThreadEntity,DiscussionThreadRepository,DiscussionThreadRepositoryCustom,DiscussionThreadRepositoryImpl}.java`
- Create: `application/{ThreadCommandService,ThreadQueryService,ThreadAwaitingCounter}.java` (`ThreadAwaitingCounter implements ThreadCountPort` của P2)
- Create: `api/ThreadController.java`, `api/request/{ThreadCreateRequest,ThreadMessageRequest,ThreadResolveRequest,ThreadListQuery}.java`, `api/response/{ThreadResponse,AwaitingThreadResponse}.java`
- Test: `ThreadStateMachineTest`, `ThreadCommandServiceTest`, `ThreadControllerTest`

**Interfaces:**
- Produces:
  - `enum ThreadStatus { AWAITING_AI, AI_REPLIED, RESOLVED }`; `enum AnchorType { RUN, REVIEW_ITEM, LOSS_GROUP, TRADE, WINDOW, INSTRUMENT }`.
  - `ThreadStateMachine.onUserMessage(ThreadStatus) → AWAITING_AI` (RESOLVED → lỗi `THREAD_INVALID_STATE`); `onAiMessage → AI_REPLIED`; `resolve → RESOLVED` (đã RESOLVED → lỗi); `reopen` RESOLVED → `AWAITING_AI` (khác → lỗi).
  - `ThreadCommandService.create(runId, Anchor, body, Actor)` — anchor kiểm như bằng chứng (`REVIEW_ITEM` phải có trong review mới nhất); `setupCode` lấy từ run.
  - `postMessage(threadId, body, Assessment, Actor)` — tác giả AI khi role `TRADE_BOT_AI` + job hợp lệ (guard đã kiểm), ngược lại USER; `assessment` chỉ AI (USER gửi → 400 `ASSESSMENT_AI_ONLY`); bằng chứng trong `assessment` kiểm bằng `EvidenceValidator`; push message bằng `$push` + đổi `status` có điều kiện trạng thái hiện tại.
  - `resolve(threadId, conclusion, Actor)` — OPERATOR; tạo note (Task 3) trong cùng luồng xử lý (ghi note trước, rồi đổi trạng thái; note mồ côi được dọn bởi kiểm tra `threadId` khi đọc — comment ghi lý do không dùng transaction).
  - `reopen(threadId, Actor)` — OPERATOR.
  - `ThreadQueryService.awaitingAi(Collection<String> threadIds | null)` — trả luồng `AWAITING_AI` kèm ngữ cảnh: `run` (setup, mode, verdict tóm tắt), anchor đã giải (ý review, nhóm lệnh…), toàn bộ tin nhắn, ghi chú setup mới nhất (10).
  - Endpoint: `GET /v1/threads?runId=&setupCode=&status=&page=&size=` (READ), `GET /v1/threads/{id}` (READ), `POST /v1/threads` (OPERATE, 201), `POST /v1/threads/{id}/messages` (`hasAnyRole('TRADE_BOT_OPERATOR','TRADE_BOT_AI')`), `POST /v1/threads/{id}/resolve` (OPERATE), `POST /v1/threads/{id}/reopen` (OPERATE), `GET /v1/threads/awaiting-ai` (`hasAnyRole('TRADE_BOT_VIEWER','TRADE_BOT_AI')`).

- [x] **Step 1: Test** — chuyển trạng thái đúng bảng; tin USER vào RESOLVED → 409; USER gửi `assessment` → 400; AI trả lời → `AI_REPLIED`; resolve tạo note; awaiting-ai chỉ trả luồng chờ, kèm ngữ cảnh; `ThreadAwaitingCounter` đếm theo setup; 401/403/2xx từng endpoint.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(discussion): discussion threads with ai and user messages"`

### Task 3: Ghi chú setup (API-004)

**Package:** `modules.discussion.*`.

**Files:**
- Create: `domain/model/SetupNote.java`, `infrastructure/persistence/{SetupNoteEntity,SetupNoteRepository}.java`, `application/{SetupNoteCommandService,SetupNoteQueryService}.java`, `api/SetupNoteController.java`, `api/request/SetupNoteUpdateRequest.java`, `api/response/SetupNoteResponse.java`
- Test: `SetupNoteCommandServiceTest`, `SetupNoteControllerTest`

**Interfaces:**
- Produces:
  - `SetupNoteCommandService.createFromThread(DiscussionThread t, String conclusion, Actor actor): SetupNote`.
  - `update(code, noteId, conclusion, Actor)`, `delete(code, noteId, Actor)` — OPERATOR chỉ ghi chú của mình (`createdBy.id == actor.id`), ADMIN mọi ghi chú; sai → `403 NOTE_FORBIDDEN`. Ghi `audit_log` khi ADMIN sửa/xoá ghi chú người khác.
  - Endpoint: `GET /v1/setups/{code}/notes` (READ; AI đọc được), `PATCH /v1/setups/{code}/notes/{id}` (OPERATE), `DELETE /v1/setups/{code}/notes/{id}` (OPERATE).

- [x] **Step 1: Test** — OPERATOR A sửa note của B → 403; ADMIN sửa được + audit; xoá trả 204; note của code khác → 404.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(discussion): setup notes with ownership rules"`

### Task 4: Mô hình AI job và playbook

**Package:** `modules.aijob.domain.*`, `modules.aijob.infrastructure.persistence`.

**Files:**
- Create: `modules/aijob/domain/model/{AiJob,AiJobTarget,AiJobLimits,AiJobUsage,Playbook,EndpointPattern,AgentTaskPort,AgentTaskRequest,ResultLink}.java`
- Create: `modules/aijob/domain/type/{AiJobType,AiJobStatus,ResultLinkKind}.java`
- Create: `modules/aijob/domain/policy/{AiJobTargetPolicy,EndpointMatcher,AiJobStatusTransitions}.java`
- Create: `modules/aijob/infrastructure/persistence/{AiJobEntity,AiJobRepository,AiJobRepositoryCustom,AiJobRepositoryImpl,AiJobLogEntity,AiJobLogRepository,AiPlaybookEntity,AiPlaybookRepository}.java`
- Create: `modules/aijob/infrastructure/config/{AiJobIndexInitializer,AiPlaybookSeeder}.java`
- Create: `src/main/resources/playbooks/{REVIEW_RUN,REPLY_THREADS,EXPLORE_IDEA,DRAFT_RULE,COMPARE_RUNS}.{md,json}`
- Test: `EndpointMatcherTest`, `AiJobTargetPolicyTest`, `AiJobStatusTransitionsTest`, `AiPlaybookSeederTest`, `AiJobRepositoryImplTest`

**Interfaces:**
- Produces:
  - `record AiJob(String id, AiJobType type, AiJobTarget target, String targetKey, String note, AiJobStatus status, PlaybookRef playbook, AiJobLimits limits, AiJobUsage usage, String agentTaskId, String lastStep, Map<String,Object> result, List<ResultLink> resultLinks, String errorCode, String errorMessage, Actor createdBy, Instant createdAt, Instant startedAt, Instant finishedAt, Instant deadlineAt)`.
  - `AiJobTarget` là `Map<String,Object>` có kiểu theo loại (record con: `RunTarget(runId)`, `ThreadsTarget(List<String> threadIds, boolean allAwaiting)`, `IdeaTarget(idea, budget, universe, timeframe)`, `DraftRuleTarget(kind, description, baseRef)`, `CompareTarget(runA, runB)`).
  - `AiJobTargetPolicy.targetKey(type, target)`: `RUN:<runId>`, `THREADS:<sorted ids>|THREADS:ALL`, `IDEA:<sha1(idea)>`, `DRAFT_RULE:<sha1(description)>`, `COMPARE:<a>|<b>` (sắp a,b).
  - `AiJobTargetPolicy.validate(type, target, TargetLookup)` → lỗi `422 AI_JOB_TARGET_INVALID` (run chưa DONE, thread không AWAITING_AI, budget > 200…).
  - `EndpointPattern.parse("POST /v1/runs/{target.runId}/reviews")`; `EndpointMatcher.match(List<EndpointPattern> allowed, String method, String path, AiJob job): MatchResult` (`ALLOWED`, `FORBIDDEN`, `TARGET_MISMATCH`); danh sách đen cứng: `**/approve`, `**/disable`, query `force`, `/v1/admin/**`, `/v1/ai-jobs/**`, `/v1/internal/**`.
  - `AiJobStatusTransitions.canMove(from, to)`.
  - `AiJobRepositoryCustom`: `Optional<AiJob> claimQueued(Instant now)`; `boolean incrementApiCalls(String jobId)` (điều kiện `status=RUNNING && usage.apiCalls < limits.apiCalls`); `boolean incrementBacktests(String jobId)`; `boolean moveStatus(String jobId, Set<AiJobStatus> from, AiJobStatus to, Update extra)`; `int nextLogSeq(String jobId)` (`$inc` trường `logSeq`).
  - Index: `ai_jobs` unique partial `{targetKey:1}` `status ∈ {QUEUED,RUNNING}`; `{status:1, deadlineAt:1}`; `ai_job_logs` `{jobId:1, seq:1}` unique, TTL `{at:1}` 180 ngày; `ai_playbooks` `{code:1, version:-1}` unique.
  - **Bảng `allowedEndpoints` của playbook v1** (quyết định trong plan):

| Loại | Cho phép (ngoài các GET đọc chung: `/v1/catalog/**`, `/v1/instruments**`, `/v1/rules**`, `/v1/setups/**` GET, `/v1/signals**`, `/v1/charts/**`) |
|---|---|
| REVIEW_RUN | GET `/v1/runs/{target.runId}`, `/v1/runs/{target.runId}/trades`, `/v1/runs/{target.runId}/loss-analysis`, `/v1/runs/{target.runId}/reviews**`, `/v1/setups/*/notes`; POST `/v1/runs/{target.runId}/reviews`, `/v1/runs/{target.runId}/report` |
| REPLY_THREADS | GET `/v1/threads/awaiting-ai`, `/v1/threads/{target.threadIds}`, `/v1/runs/*`, `/v1/runs/*/trades`, `/v1/runs/*/loss-analysis`, `/v1/setups/*/notes`; POST `/v1/threads/{target.threadIds}/messages` |
| EXPLORE_IDEA | GET mọi `/v1/experiments/**`, `/v1/runs/**`, `/v1/reports/**`; POST `/v1/experiments`, `/v1/experiments/*/notes`, `/v1/experiments/*/runs`, `/v1/experiments/*/report`, `/v1/runs/*/report`, `/v1/rules`, `/v1/rules/validate`, `/v1/rules/*/versions/*/activate`, `/v1/rules/preview`, `/v1/setups`, `/v1/setups/validate`, `/v1/setups/estimate-signals`; DELETE `/v1/runs/*` |
| DRAFT_RULE | POST `/v1/rules`, `/v1/rules/validate`, `/v1/rules/preview`, `/v1/setups`, `/v1/setups/validate` |
| COMPARE_RUNS | GET `/v1/runs/{target.runA}**`, `/v1/runs/{target.runB}**`, `/v1/runs/{target.runA}/compare/{target.runB}`, `/v1/setups/*/notes` |

  - **`outputSchema` v1**: REVIEW_RUN `{reviewId, verdictOpinion: AGREE|DISAGREE|UNSURE, headline}`; REPLY_THREADS `{replied: [threadId], skipped: [{threadId, reason}]}`; EXPLORE_IDEA `{experimentId, bestRunId?, summary, passCount}`; DRAFT_RULE `{ruleRefs: [code@version], setupRefs: [code@version], summary}`; COMPARE_RUNS `{winner: A|B|NONE, summary, keyDifferences: [string]}`. Mọi trường bắt buộc trừ dấu `?`.
  - Prompt `.md` dùng biến `{{jobId}}`, `{{type}}`, `{{target}}`, `{{note}}`, `{{limits}}`; câu bắt buộc: "Mọi tool `tradebot_*` phải truyền `jobId = {{jobId}}`", "Đọc ghi chú setup trước khi đề xuất", "Mọi nhận định kèm bằng chứng", "Không thử duyệt hay tắt setup".

- [ ] **Step 1: Test** — matcher: `POST /v1/runs/run_8f2/reviews` với job target `run_8f2` → ALLOWED, `run_x` → TARGET_MISMATCH, `/approve` → FORBIDDEN dù playbook có ghi; targetKey hai thread khác thứ tự → giống nhau; seeder chạy hai lần chỉ tạo một bản; `incrementApiCalls` 100 luồng song song với limit 60 → đúng 60 `true`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(aijob): ai job model, playbooks and endpoint policy"`

### Task 5: API AI job cho giao diện (API-013, 014, 016)

**Package:** `modules.aijob.application`, `modules.aijob.api`.

**Files:**
- Create: `application/{AiJobCommandService,AiJobQueryService,AiJobLinkRecorder}.java` (`AiJobLinkRecorder implements AiJobLinkPort` dùng ở Task 1)
- Create: `api/AiJobController.java`, `api/request/{AiJobCreateRequest,AiJobListQuery}.java`, `api/response/{AiJobResponse,AiJobLogItemResponse}.java`
- Test: `AiJobCommandServiceTest`, `AiJobControllerTest`

**Interfaces:**
- Produces:
  - `AiJobCommandService.create(AiJobType type, Map<String,Object> target, String note, Actor actor): AiJob` — quyền theo loại (OPERATOR/ADMIN; kiểm thêm trong service vì `@PreAuthorize` không biết `type`: sai → `403 AI_JOB_TYPE_FORBIDDEN`); validate target; `EXPLORE_IDEA` kiểm ngân sách ≤ 200 (`422 EXPERIMENT_BUDGET_EXCEEDED`); playbook ACTIVE mới nhất; limits = `defaultLimits` (EXPLORE: `backtests = budget`); insert (trùng `targetKey` → `409 AI_JOB_ALREADY_RUNNING` với `data.jobId`); phát STOMP `/topic/ai-jobs` (Task 9); trả 202.
  - `AiJobQueryService.list(type, status, targetRef, from, to, page)`, `get(id)`, `log(id, page)`.
  - Endpoint: `POST /v1/ai-jobs` (OPERATE) → 202; `GET /v1/ai-jobs`, `GET /v1/ai-jobs/{id}`, `GET /v1/ai-jobs/{id}/log` (READ). Token AI gọi `/v1/ai-jobs/**` → 403 (role + guard).

- [ ] **Step 1: Test** — OPERATOR tạo `DRAFT_RULE` → 403 `AI_JOB_TYPE_FORBIDDEN`; ADMIN được; trùng target → 409 có `jobId`; run chưa DONE → 422; response đúng API-013; log trả theo `seq`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(aijob): ai job create, list, get and log api"`

### Task 6: Giao job cho agent: `AgentTaskPort`, Feign, `AiJobRunner`

**Package:** `modules.aijob.application`, `integrations.aiagent`.

**Files:**
- Create: `integrations/aiagent/{AiAgentTaskFeignClient,AiAgentTaskAdapter,AiAgentProperties}.java`
- Create: `modules/aijob/application/{AiJobRunner,PromptBuilder}.java`
- Modify: `pom.xml` (`core-client` nếu migration chưa thêm), `application.yml` (`tradebot.ai.agentCode`, `callbackBaseUrl`, `callbackAuthSecretCode: tradebot-callback-auth`, `aiAgent.baseUrl: http://ai-agent-mcrs.<ns>.svc.cluster.local:8080/ai-agent-mcrs`; client theo `core-client` mode `SERVICE`)
- Test: `PromptBuilderTest`, `AiAgentTaskAdapterTest` (WireMock), `AiJobRunnerTest`

**Interfaces:**
- Produces:
  - `interface AgentTaskPort { String startTask(AgentTaskRequest req); void cancelTask(String taskId); }`; `record AgentTaskRequest(String agentCode, String prompt, Map<String,Object> outputSchema, Map<String,Object> requestContext, String callbackUrl, String callbackAuthSecretCode)`.
  - `AiAgentTaskFeignClient` (core-client Feign, mode SERVICE): `POST /v1/internal/sdk/tasks/runs`, `POST /v1/internal/sdk/tasks/runs/{taskId}/cancel`. Adapter đọc `data.taskId`; 404 khi cancel → bỏ qua (task đã mất); 5xx/không kết nối → `ExternalServiceException(AGENT_UNAVAILABLE 503)`.
  - `PromptBuilder.build(Playbook p, AiJob job): String` — thay biến; `target` dạng JSON gọn; không chèn token/URL nội bộ ngoài base URL tradebot.
  - `AiJobRunner`: `@Scheduled(fixedDelay=2s)` `claimQueued` (không thêm trạng thái mới; claim bằng trường `dispatchingUntil` = now + 1 phút trên job QUEUED, để hai pod không gửi trùng) → `startTask` với `requestContext {jobId, targetKey}`, `callbackUrl = callbackBaseUrl + /v1/internal/ai-jobs/{id}/callback` → `moveStatus(QUEUED → RUNNING, agentTaskId, startedAt, deadlineAt = now + timeoutMinutes)`; lỗi → `FAILED` `AGENT_UNAVAILABLE` (giải phóng `targetKey` vì unique index chỉ áp QUEUED/RUNNING); phát STOMP.

- [ ] **Step 1: Test** — prompt chứa `jobId` và câu bắt buộc; adapter gửi đúng body, đúng đường dẫn, Bearer từ core-client (WireMock kiểm header có); runner: thành công → RUNNING với `deadlineAt`; 503 → FAILED, tạo job mới cùng target được ngay; callback đã tới trước khi runner ghi RUNNING (job đã SUCCEEDED) → runner không ghi đè trạng thái.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(aijob): dispatch jobs to ai-agent-mcrs via core-client"`

### Task 7: `AiJobGuardFilter`

**Package:** `common.security`, `modules.aijob.application`.

**Files:**
- Create: `common/security/AiJobGuardFilter.java` (`OncePerRequestFilter`, đăng ký sau filter xác thực của core-starter)
- Create: `modules/aijob/application/{AiJobGuardService,AiJobCallLogger,RequestSummaryBuilder}.java`
- Create: `modules/aijob/application/AiBacktestRunService.java` (kiểm `hypothesis` 10–1000 trước quota; transaction giữ quota, tạo run, note experiment và result link RUN; hết quota → 429 `AI_JOB_LIMIT_EXCEEDED`)
- Modify: `modules/backtest/{api/request/RunCreateRequest,application/command/RunCreateCommand,domain/model/BacktestJob,infrastructure/persistence/BacktestRunEntity}.java` (nhận/lưu `hypothesis` và `aiJobId`; `RunCommandService` giữ trách nhiệm tạo run)
- Modify: các service tạo đối tượng (rule, setup, experiment, report, review, thread message) gọi `AiJobLinkPort.record(jobId, kind, ref)` khi có `X-AI-Job-Id`; `REPORT` được bổ sung vào `ResultLinkKind` và API-014 vì report là output do agent có thể tạo.
- Test: `AiJobGuardFilterTest` (MockMvc + security thật), `AiJobGuardServiceTest`, `AiBacktestRunServiceTest`, `RunCommandServiceTest`, `RequestSummaryBuilderTest`

**Interfaces:**
- Produces:
  - `AiJobGuardService.check(String jobId, String method, String path, String query): GuardDecision` — `record GuardDecision(boolean allowed, int status, TradeBotErrorCode code, AiJob job)`; thứ tự: job tồn tại + RUNNING → endpoint (matcher) → `incrementApiCalls` (false → 429).
  - `AiJobGuardFilter`: chỉ chạy khi principal có role `TRADE_BOT_AI`; bị từ chối → ghi log + trả envelope lỗi core (403/429) và dừng chuỗi; được phép → chạy tiếp, sau khi response xong ghi `ai_job_logs {jobId, seq, at, method, path, query, status, elapsedMs, summary, createdRefs[]}`, cập nhật `lastStep`, phát STOMP `/topic/ai-jobs.{jobId}` (bản rút gọn).
  - `RequestSummaryBuilder.summarize(method, path, query, status): String` — ví dụ `loss-analysis 2 chiều`, `tạo review`; không chứa body.
  - Người dùng thường gửi `X-AI-Job-Id`: filter bỏ qua header.

- [ ] **Step 1: Test** — thiếu header/job không tồn tại → 403 `AI_JOB_NOT_RUNNING`, WARN `azp/path`, không tạo `ai_job_logs`; job STOPPED → 403; `POST /v1/setups/X/versions/6/approve` → 403 `AI_JOB_FORBIDDEN_ENDPOINT` (và log đúng như ví dụ API-016); review cho run khác target → 403 `AI_JOB_TARGET_MISMATCH`; lời gọi thứ 61 → 429; AGT-037: hypothesis thiếu/ngoài 10–1000 → 400 trước khi tăng backtests; hai run hợp lệ lưu hypothesis/aiJobId, note và result link; lần thứ ba → 429; ADMIN tạo run không hypothesis vẫn được; token AI gọi `/v1/internal/candles/sync` → 403 (role, không tới guard); USER có header giả → bỏ qua; log `seq` tăng liên tục khi 20 lời gọi song song.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(aijob): guard filter, usage limits and call log"`

### Task 8: Callback, dừng, quá giờ

**Package:** `modules.aijob.application`, `modules.aijob.api`.

**Files:**
- Create: `application/{AiJobCallbackCommandService,AiJobStopCommandService,AiJobTimeoutRunner}.java`
- Create: `api/AiJobCallbackInternalController.java`, `api/request/AiJobCallbackRequest.java`
- Modify: `api/AiJobController.java` (`POST /v1/ai-jobs/{id}/stop`)
- Modify: `modules/backtest/application/RunCommandService.java` (`cancelQueuedByAiJob(String jobId): int`)
- Test: `AiJobCallbackCommandServiceTest`, `AiJobStopCommandServiceTest`, `AiJobTimeoutRunnerTest`, `AiJobCallbackInternalControllerTest`

**Interfaces:**
- Produces:
  - Callback body (định dạng `aiTaskCallbackService` của sdk-service): `{ taskId, status: COMPLETED|FAILED|TIMEOUT|CANCELLED|BLOCKED_MCP|BLOCKED_CONFIG|FAILED_DEPENDENCY, result?, errorMessage? }` (đối chiếu `toCallbackBody` trong sdk-service khi code; `result.structuredOutput` hoặc `result.output` chứa JSON theo `outputSchema`).
  - `AiJobCallbackCommandService.handle(String jobId, AiJobCallbackRequest req, String azp)` — `azp != ai-agent-mcrs` → `403 AI_JOB_CALLBACK_FORBIDDEN`; job `STOPPED`/`TIMED_OUT` → lưu `result` vào `lateResult`, không đổi trạng thái; `COMPLETED` → kiểm `outputSchema` (`ParamSchemaValidator`): đạt → `SUCCEEDED`, không đạt → `FAILED` `AI_RESULT_INVALID` (vẫn lưu result thô); các trạng thái khác → `FAILED` với `errorCode` = `AGENT_` + status; chấp nhận job đang `QUEUED`/`RUNNING`; callback lặp (đã kết thúc) → 200 không đổi gì. Phát STOMP.
  - `AiJobStopCommandService.stop(String jobId, Actor actor, AiJobStatus finalStatus)` — job đã kết thúc → `409 AI_JOB_ALREADY_FINISHED`; `moveStatus(RUNNING|QUEUED → STOPPED)` trước (guard chặn ngay), rồi `agentTaskPort.cancelTask` (lỗi chỉ log WARN), `cancelQueuedByAiJob`; dùng chung cho timeout với `TIMED_OUT`.
  - `AiJobTimeoutRunner`: `@Scheduled(cron = "0 * * * * *")` job `RUNNING` có `deadlineAt < now` → `stop(…, TIMED_OUT)`.
  - Endpoint: `POST /v1/internal/ai-jobs/{id}/callback` (`Permissions.SERVICE`), `POST /v1/ai-jobs/{id}/stop` (OPERATE).

- [ ] **Step 1: Test** — callback từ `azp=job-service` → 403; result sai schema → FAILED `AI_RESULT_INVALID`; callback sau STOPPED → chỉ lưu `lateResult`; callback khi job còn QUEUED → SUCCEEDED; stop gọi cancel + huỷ 2 run QUEUED; stop job đã xong → 409; timeout runner chuyển TIMED_OUT; token AI gọi callback → 403.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(aijob): callback, stop and timeout handling"`

### Task 9: STOMP realtime (API-011, API-017)

**Package:** `common.config`, `modules.chart.application`, `modules.aijob.application`.

**Files:**
- Create: `common/config/StompConfig.java` (endpoint `/trade-bot-mcrs/ws` SockJS tắt, simple broker `/topic`, xác thực JWT ở `CONNECT` bằng `JwtDecoder` của core-starter, chỉ cho subscribe khi có `TRADE_BOT_VIEWER`)
- Create: `common/realtime/{RealtimePublisher,StompRealtimePublisher}.java` (port + cài đặt; module gọi port)
- Create: `modules/chart/application/LiveCandlePublisher.java` (sau mỗi flush `candles_live`, gửi cho topic có người đăng ký — theo dõi bằng `SessionSubscribeEvent`/`SessionUnsubscribeEvent`)
- Modify: `modules/signal/application/{SignalScanCommandService,SignalTrackCommandService}.java` (phát `/topic/signals`), các service aijob (phát `/topic/ai-jobs`, `/topic/ai-jobs.{jobId}`)
- Test: `StompConfigTest` (`WebSocketStompClient` với token giả), `LiveCandlePublisherTest`

**Interfaces:**
- Produces: `interface RealtimePublisher { void publish(String topic, Object payload); }`. Topic: `/topic/candles.live.{instrumentId}` (payload như `candles_live`), `/topic/signals` (`{signalId, setup, instrumentId, status, outcomeState}`), `/topic/ai-jobs` (`{id, type, status, targetKey}` khi tạo/kết thúc), `/topic/ai-jobs.{jobId}` (`{kind: STATUS|CALL|USAGE, …}`).

- [ ] **Step 1: Test** — CONNECT không token → bị từ chối; có VIEWER → nhận `/topic/signals` khi scan tạo signal; chỉ topic nến có người đăng ký mới được gửi; ai-jobs nhận STATUS khi callback.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(chart): stomp realtime for live candles, signals and ai jobs"`

### Task 10: API chart (API-010)

**Package:** `modules.chart.*`.

**Files:**
- Create: `modules/chart/application/{ChartQueryService,IndicatorSpecParser}.java`, `modules/chart/domain/model/{IndicatorSpec,ChartOverlay}.java`
- Create: `modules/chart/api/ChartController.java`, `api/response/{ChartCandleResponse,ChartIndicatorResponse,ChartOverlayResponse,ChartSignalResponse}.java`
- Test: `IndicatorSpecParserTest`, `ChartQueryServiceTest`, `ChartControllerTest`

**Interfaces:**
- Produces:
  - `GET /v1/charts/candles?instrumentId=&tf=&from=&to=&limit=` — dựng bằng `Resampler`, tối đa 5000 (vượt → 400), kèm cờ `incomplete`.
  - `GET /v1/charts/indicators?…&specs=ema:50,sma:20,rsi:14,atr:14,sr:pivot(3,3,200,2,0.3)` — `IndicatorSpecParser.parse(String): List<IndicatorSpec>`; tính bằng đúng lớp indicator của rule (`MaCalculator`, `RsiCalculator`, `AtrCalculator`, `PivotDetector` + `LevelZoneDetector` với tham số `left,right,lookback,minTouches,zoneWidthAtr`); nạp thêm warmup trước `from` để giá trị đầu không `NaN`; spec sai → 400 `INDICATOR_SPEC_INVALID`.
  - `GET /v1/charts/overlays?runId=&instrumentId=&from=&to=` — lệnh OOS của run (kèm facts, SL/TP, exitReason) + ranh giới cửa sổ walk-forward.
  - `GET /v1/charts/signals?setupCode=&instrumentId=&from=&to=` — signal thật.
  - Quyền: READ.

- [ ] **Step 1: Test** — parser đọc đủ 5 loại, lỗi cú pháp → 400; giá trị EMA của chart trùng giá trị `MaCalculator` dùng trong `PriceMaEvaluator` tại cùng nến; overlays đúng số lệnh; 401/403/2xx.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(chart): candles, indicators, overlays and signals api"`

### Task 11: E2E AI job với agent giả

**Files:**
- Create: `src/test/java/.../e2e/AiJobE2ETest.java`

- [ ] **Step 1: Kịch bản** (WireMock giả `ai-agent-mcrs`; "agent" là đoạn test gọi API tradebot bằng token AI giả + `X-AI-Job-Id`):
  1. OPERATOR `POST /v1/ai-jobs {REVIEW_RUN, runId}` → 202 QUEUED; runner gọi WireMock → RUNNING.
  2. Agent: `GET /v1/runs/{id}/loss-analysis` → 200; `POST /v1/setups/X/versions/1/approve` → 403 `AI_JOB_FORBIDDEN_ENDPOINT`; `POST /v1/runs/{id}/reviews` với bằng chứng hợp lệ → 201.
  3. Callback (token `azp=ai-agent-mcrs`, role SERVICE) `COMPLETED` với output đúng schema → SUCCEEDED, `resultLinks` có REVIEW.
  4. `GET /v1/ai-jobs/{id}/log` → 3 dòng, dòng approve có `rejected.code`.
  5. Job thứ hai cùng run → tạo được (job đầu đã xong). Stop job thứ hai → WireMock nhận cancel, guard chặn lời gọi tiếp.
- [ ] **Step 2:** `mvn -B verify` → PASS.
- [ ] **Step 3: Commit** — `git commit -m "test(aijob): end-to-end ai job flow with fake agent"`

### Task 12: Chạy thật trên dev

- [ ] Tạo AI job `REVIEW_RUN` từ giao diện (hoặc curl với token OPERATOR) trên một run WF thật; agent `tradebot-analyst` gọi qua `tradebot-mcp`; nhật ký job hiện các bước; review có bằng chứng bấm được.
- [ ] Bấm Dừng giữa chừng → task bên sdk-service `CANCELLED`, job `STOPPED`, callback đến sau chỉ lưu `lateResult`.

### Task 13: API đọc bổ sung cho giao diện (web P4/P5)

**Quyết định trong plan.** Spec web cần các endpoint dưới đây nhưng spec backend chưa có, nên plan bổ sung. Sau khi xong task này, phải ghi các endpoint vào spec module tương ứng: `backtest.md` §13.4, `setup.md`, `rule.md`, `signal.md` và một mục mới "Vận hành" trong `README.md` của trade-bot-mcrs.

**Package:** `modules.backtest.api`, `modules.setup.api`, `modules.rule.api`, `modules.signal.api`, `modules.operations.{api,application}`.

**Files:**
- Modify: `modules/backtest/api/RunController.java`, `modules/backtest/application/RunQueryService.java`, `api/request/RunListQuery.java` (mới), `api/response/RunResponse.java`
- Modify: `modules/setup/api/SetupController.java`, `modules/setup/application/SetupQueryService.java`
- Modify: `modules/rule/api/RuleController.java`, `modules/rule/application/RuleQueryService.java`, `api/response/RuleDetailResponse.java` (mới)
- Modify: `modules/signal/api/SignalController.java` (thêm lọc `outcome`)
- Create: `modules/operations/application/OpsOverviewQueryService.java`, `modules/operations/api/OpsController.java`, `api/response/OpsOverviewResponse.java`, `modules/marketdata/application/MarketDataOpsQueryService.java`, `modules/marketdata/domain/model/ExchangeWeightPort.java` (cài đặt trong `integrations/binance`)
- Test: `RunQueryServiceTest`, `RunControllerTest`, `SetupControllerTest`, `RuleControllerTest`, `SignalControllerTest`, `OpsOverviewQueryServiceTest`, `OpsControllerTest`

**Interfaces:**
- Produces:
  - `GET /v1/runs?setupCode=&version=&mode=&status=&pass=&page=&size=` (READ). Mới nhất trước. Mỗi dòng gồm `runId, setupCode, version, mode, status, pass, failedChecks, cagrPct, maxDrawdownPct, profitableInstrumentsPct, stability, threadCount, createdAt, finishedAt`.
  - `GET /v1/runs/{id}` (READ) có thêm khối `result` cho tab Chỉ số và Theo coin: `checks[{code, label, op, threshold, actual, pass}]`, `metrics`, `yearly[]`, `windows[{index, trainFrom, trainTo, testFrom, testTo, params, trainMetrics, testMetrics}]`, `stability[{param, values[], cv}]`, `exitReasons{SL,TP,TIME}`, `instruments[{instrumentId, trades, winRate, totalR, avgR, windows}]`.
  - `GET /v1/setups/{code}/versions` (READ) trả `[{version, status, createdAt, createdBy, approvedRunId?}]`.
  - `GET /v1/rules/{code}` (READ) trả `{code, name, concept, evaluator, description, versions[{version, status, createdAt}], usedBySetups[{code, version, status}]}`. Code không tồn tại → 404 `RULE_NOT_FOUND`.
  - `GET /v1/signals?…&outcome=WAITING|OPEN|WIN|LOSS|TIME_EXIT`.
  - `GET /v1/admin/ops/overview` (`Permissions.OPERATE`):
    - Khối:
      - `websocket {connections, streams, reconnects24h, lagMs, staleInstruments[]}`;
      - `sync {lastRunAt, failing[{instrumentId, errorCode, at}], weightUsed, weightLimit, http429_24h, http418_24h}`;
      - `backfill[{instrumentId, monthsDone, monthsTotal}]`;
      - `queue {active[{runId, setupCode, version, status, progress, startedAt}], failedRecent[…10]}`;
      - `aiJobs {running[], recent[…50]}`.
    - `OpsOverviewQueryService` chỉ gọi các query service công khai của từng module:
      - `MarketDataOpsQueryService` (tạo mới trong `modules.marketdata.application`): đọc trạng thái `LiveStreamRunner` (P0 Task 10), `sync_states` (P0 Task 7) và `BinanceWeightLimiter` qua port `ExchangeWeightPort { WeightSnapshot snapshot(); }`. Bộ đếm 429/418 trong 24 giờ lấy từ metric của P0 Task 12;
      - `RunQueryService`;
      - `AiJobQueryService`.
    - Không đọc thẳng repository của module khác.

- [ ] **Step 1: Test**
  - `RunControllerTest`: `GET /runs?setupCode=X&mode=WALK_FORWARD&status=DONE&pass=true` trả đúng dòng, sắp mới nhất trước; `size=501` → 400.
  - `RuleControllerTest`: `GET /rules/NOPE` → 404 `RULE_NOT_FOUND`.
  - `OpsOverviewQueryServiceTest`: dùng port giả, đủ năm khối.
  - `OpsControllerTest`: VIEWER → 403, OPERATOR → 200, không token → 401.
  - Mỗi endpoint mới có test 401/403/2xx.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3:** Cập nhật các file spec nêu ở phần Quyết định.
- [ ] **Step 4: Commit** — `git commit -m "feat(api): read endpoints for web screens and ops overview"`

## Checklist review (mục 12 `be-code-structure-rules.md`)

| Mục | Kết quả trong plan |
|---|---|
| Core lib | Feign của `core-client` mode SERVICE; exception/mã core + `TradeBotErrorCode`; handler của core cho lỗi của filter (filter tự dựng envelope bằng `ApiResponse.error` vì chạy ngoài DispatcherServlet — comment ghi lý do) |
| Cấu trúc | Port `AgentTaskPort`, `RealtimePublisher`, `ThreadCountPort`, `AiJobLinkPort`; Feign chỉ ở `integrations/aiagent`; filter ở `common/security` |
| Đặt tên | `…CommandService`/`…QueryService`/`…Runner`/`…Validator`/`…Matcher`/`…Policy`; không `Manager`, `Helper` |
| Kích thước | `AiJobGuardFilter` mỏng, logic ở `AiJobGuardService`; record cho target theo loại |
| Dễ đọc | enum cho loại, trạng thái, kiểu bằng chứng, chỗ gắn; comment lý do (không transaction khi resolve, chấp nhận callback khi QUEUED) |
| Thư viện thứ ba | Feign/core-client trong `integrations`; STOMP là Spring (được phép ở `common/config`) |
| Spring | Constructor injection; `@ConfigurationProperties` `AiAgentProperties`; test 401/403/2xx, guard, callback, E2E |

## Self-Review

- aijob §7.11 → Task 4, 5; §7.12 → Task 4, 7; §7.13 → Task 4; §13.8 luồng 1–4 → Task 5, 6, 7, 8; guard → Task 7; giới hạn → Task 4, 7; dừng/quá giờ → Task 8; API-013–016 → Task 5, 8; API-017 → Task 9.
- Các API đọc mà web P4/P5 cần nhưng spec backend chưa có (runs list, versions, rule detail, signal outcome, ops overview) → Task 13.
- discussion API-002 → Task 1; API-003 → Task 2; API-004 → Task 3. chart API-010 → Task 10; API-011 → Task 9.
- README §15 quyền AI (thiếu/sai header, job kết thúc, ngoài allowedEndpoints, approve, internal) → Task 7. §21 mục 4–5 → mục Quyết định + Task 1, 4, 7.
