# Tradebot AI Flows Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.
>
> Người dùng đã chọn cách thực thi: `codex-orchestrator`. Codex viết test case, test và code; Claude review, chạy lại lệnh và commit.

**Goal:** Đưa các việc AI của trade-bot sang flow trên ai-agent-mcrs, và cho tạo backtest chạy được cả đồng bộ lẫn bất đồng bộ.

**Architecture:** ai-agent-mcrs giữ flow và prompt, gọi API khối của trade-bot giống cách đang gọi translate. trade-bot thêm module `aiflow` (đưa dữ liệu, kiểm và lưu kết quả, chạy backtest) và giao job qua flow thay cho agent task.

**Tech Stack:** Java 21, Spring Boot 4.2, core-lib (trade-bot 1.x, ai-agent 1.3.0), MongoDB, Flowable (chỉ ở ai-agent), Angular (web).

**Spec:** `docs/superpowers/specs/2026-12-31-tradebot-ai-flows-design.md`

## Trạng thái

| Phase | Task | Bước hiện tại | Commit | Session Codex |
|---|---|---|---|---|
| B3 Test case | tất cả | xong, đã review | | 01a2ccec-70ae-7b80-a66e-ab0a0236c6d6 |
| 0 Backtest sync/async | 1 | xong (test đỏ: 150e510, code: 97b87f1) | | 01a2cd16-f7f8-7b92-96cf-c00168b51546 |
| 1 Nối thông + review | 2–6 | Code xong. AG: đỏ d6d52a6, code 4284c56. TB: đỏ bb380f7, 31c8aac, 0b24fa3; code 5593ac6, df95b49. Chạy thật trên stack local: job review SUCCEEDED ngay lượt đầu (TB fb56ac8). Chờ script E2E (B6) | | TB 01a2cd6c-4680-7511-bb88-67d75ebbb699 ; AG 01a2cd6c-4682-7161-b7a4-5138f63d6575 |
| 2 compare + reply | 7–8 | Code xong. AG: đỏ 7a8d6b6, code b000128 (403 test xanh). TB: đỏ 655074b, f8c8731, 3d857fb; code c71c142, 769e0bd, fb56ac8 (1345 test, 0 đỏ, 1 skip). Chạy thật: compare và reply SUCCEEDED. Chờ script E2E (B6) | | TB 01a2ced3-ac08-7e70-b66d-18e40186e9ef ; AG 01a2ced3-ac0c-7a51-9519-c896a271aff5 |
| 3 draft + explore | 9–12 | Code xong. TB: đỏ 19d6a37, 985eb25, 32f2205, 261a434, 1fa7df5; code 9f3ca6a, d24fc44, 7b4344c, bff703d (1376 test, 0 đỏ, 1 skip). AG: đỏ 9fc67ac, 346ab6c, 5b99938; code b8f2f83, 9e5324c, 9cb42ee (413 test xanh). Chạy thật: job DRAFT_RULE và EXPLORE_IDEA SUCCEEDED (nến giả). Chờ script E2E (B6) | | TB 01a2cfff-7c42-7781-8be8-051ac90960b0 ; AG 01a2cfff-7c42-7051-b570-1d6d7ce188fd |
| 4 signal-grade + setup-watch | 13–16 | Code xong. TB: đỏ c9630e6, 82d1ffc, 6bc4c17; code 4d8ebc2, 35d1bb3, 5251264, 4faa4ac (1411 test, 0 đỏ, 1 skip). AG: đỏ e0c9b3d, 0e5b8a7; code f59b5f7, dcdd4dd (421 test xanh). Web: đỏ f1115ad, code e7fa092 (2377 test xanh). Chạy thật: tín hiệu được chấm grade; tick mở đúng một luồng, tick lại mở 0. Chờ script E2E (B6) | | TB 01a2d1f1-965d-7882-ad38-2ebe0b73c5d4 ; AG 01a2d1f1-965f-77e1-97f5-eb34300a06aa ; web 01a2d1f9-7137-7013-b64b-3363d3c010c4 |
| B6–B7 E2E trước merge | E2E-01…17 | 17/17 đạt trên stack local: lượt 9 đạt 16 ca, E2E-05 và nhánh "hết 10 vòng" của E2E-10 đạt ở lượt chạy riêng (bản sửa ca này chưa commit). Suite: TB 917f7ac. Bằng chứng: `docs/superpowers/evidence/tradebot-ai-flows/` | 917f7ac | 01a2d31b-bc95-7992-a545-82bc6dbff647 |
| B8 chuẩn bị (merge `master` vào 3 nhánh) | toàn bộ | Test sau merge: AG 473, TB 1411 (1 skip), web 2420, 0 đỏ. E2E đầy đủ trên code đã merge (`20270102-0725-merged-full`): 16 đạt, E2E-05 SKIP. E2E-05 chạy riêng vẫn SKIP (`20270102-0725-merged-e2e05`): ở lượt 2 model đọc `previousErrors` trong dữ liệu đính kèm rồi tự sửa output, nên nhánh "hết lượt, không lưu review" chưa kiểm lại được trên code đã merge (đã đạt trước merge; có unit test). Lưu ý deploy: `ai-agent-mcrs` trên `master` cần `ai-agent-sdk-service` bản nhận `usageContext` | TB bb4e509, AG 520f0f8, web 67805d0 | |
| B8 merge và deploy | toàn bộ | Xong. E2E trên đúng commit ghép (`20270102-0940-release`): đạt, trừ E2E-05 SKIP. Deploy SDK `7317f58-182`, trade-bot `7ae0e7a-60` rồi `6a39056-61` (bật cờ), ai-agent `619f808-217`, web `cc8f3ca-160` | SDK 7317f58, TB 6a39056, AG 619f808, web cc8f3ca | |
| B9 kiểm sau deploy | smoke | Xong phần kiểm được: flow đã publish, agent có trong SDK, job `ai-watch` chạy SUCCESS, không rollback. Chưa có lời gọi AI trade-bot nào chạy trên môi trường thật (`20270102-1135-deploy`) | | |

**Phát hiện khi chạy stack local (`tools/local-e2e`), 2027-01-01:**
- `ReviewFlowBlock` khai outcome `done` → `AG` từ chối publish `tradebot.review` (`BRANCH_REQUIRED`). Khối đi thẳng phải để `outcomes` rỗng. Sửa trong phase 2.
- Image `ai-agent-sdk-service` chỉ tạo workspace `novel-translate`; `AG` giao việc với thư mục `trade-bot` → 400. Khi khai agent `trade-bot-flow-agent` (mục deploy 1) phải thêm thư mục này vào `Dockerfile` và volume.
- `AG` chỉ publish flow seed lúc khởi động và cần đọc được danh sách khối của `TB`: deploy `TB` trước, `AG` sau (hoặc khởi động lại `AG`).
- Role và audience cần cho luồng này đã có sẵn trong realm thật (mục deploy 2).
- Lỗi chỉ lộ khi chạy thật phase 3 (test hai bên đều xanh vì mỗi bên tự mock bên kia): output AI có trường `null` làm task treo (UT-60), bước soạn không được cấp danh sách mã (UT-61), `outcome` chữ hoa khiến `AG` coi là `unusable` (UT-62). E2E (B6) phải đi qua cả hai service thật.
- `AG` không publish lại flow khi danh sách biến của khối ở `TB` đổi; prompt chỉ được seed khi chưa có. Sau lần deploy đầu, đổi biến hoặc prompt phải publish/cập nhật tay.
- Lỗi chỉ lộ khi chạy thật phase 4: `data` của khối chứa object domain nên `TB` trả 500 (UT-64); `AG` không lưu được khoá có dấu chấm như `trend.maSlow` (UT-65, cần Mongo ≥ 5.0 ở môi trường thật).

**Lỗi có sẵn trên `master` (code liên quan không đổi so với `master`), đã tái hiện trên stack local ngày 2027-01-02, chưa sửa vì ngoài phạm vi:**
1. Tạo backtest đồng thời trên một experiment trả 500 (8 request: 1×200, 7×500). `AiBacktestRunService.create` đặt `@Transactional` cho mọi người gọi; `reserveRun` cập nhật cùng một document experiment trong transaction nên transaction đến sau bị MongoDB trả WriteConflict (112), không ai thử lại.
2. Walk-forward `INTERNAL_ERROR`. `ExitPlanResolver` kiểm `minSlAtr` theo giá đóng nến tín hiệu, còn `TradeSimulator` vào lệnh ở giá mở nến sau và chỉ chặn `risk <= 0`. Vào sát stop-loss (risk 0.00247) thì phí và trượt giá thành -62R; hai lệnh cùng lúc làm vốn âm; cửa sổ sau ném `invalid portfolio simulation configuration`. Kèm theo: vốn cuối âm thì `cagrPct` trả 0 (`PerformanceCalculator.cagr`).

**Giới hạn của E2E:** dữ liệu nến giả; E2E-14 chỉ chứng minh thông báo đến trước khi grade được lưu, không đo được mốc flow bắt đầu.

**Quy tắc cho mọi khối mới (rút ra từ chạy thật):**
- Khối đi thẳng tới end không khai `outcomes`; khối có `outcomes` phải có nút rẽ nhánh phía sau.
- Schema đầu ra phải strict: mọi object có `additionalProperties: false`, `required` đủ mọi key, trường tuỳ chọn cho `null` (`FlowBlockOutputSchemaTest` phủ cả khối mới). Không có object tự do.
- Khoá mang ngữ nghĩa mà AI không tự đoán được thì ghi vào `description` của schema hoặc vào prompt.
- `InstrumentId` trong dữ liệu gửi AI dùng `value()`, không `toString()`.
- `ai-agent` gửi `{"waiting": null}` khi hết chờ.

## Global Constraints

- AI không duyệt, tắt hay sửa setup đã duyệt. AI chỉ tạo bản nháp.
- Thông báo tín hiệu không được chậm hay mất vì chờ AI.
- Đổi lời dặn AI không cần deploy.
- `CHAT_SESSION` và MCP `/mcp` giữ nguyên hành vi (chỉ thêm field `execution` tuỳ chọn).
- API khối: quyền `TRADE_BOT_SERVICE` **và** `azp = ai-agent-mcrs`.
- `runId = jobId`, `businessKey = targetKey`; lượt không có job: `grade-<signalId>`, `watch-<setupCode>-<yyyymmdd>`.
- Thời hạn job: `EXPLORE_IDEA` 360 phút, loại khác 60 phút.
- Backtest trong flow: mỗi lần `prepare` chờ 20 giây; quá 25 phút thì huỷ run, trả `fail`; mã tạm `TRADE_BOT_FLOW_STEP_PENDING` (503).
- `SYNC` chỉ trả 200 khi run đã xong; chặn trên `TRADE_BOT_BACKTEST_SYNC_MAX_WAIT` (mặc định 65m), quá thì 504 `TRADE_BOT_RUN_WAIT_TIMEOUT`, không huỷ run.
- `ASYNC` (mặc định) trả 200 ngay; tạo run đơn và theo lô đổi từ 202 sang 200.
- Số vòng đặt trên flow (`dt:maxRounds`: draft/check 3, backtest 10). trade-bot không ghi cứng số vòng.
- Cờ `TRADE_BOT_AI_SIGNAL_GRADE_ENABLED`, `TRADE_BOT_AI_SETUP_WATCH_ENABLED` mặc định `false`.
- Chuẩn code: `docs/standards/rules/be-code-structure-rules.md`, `be-keycloak-authorization-rules.md`, `be-flowable-rules.md`, `fe-code-structure-rules.md`. File UTF-8 không BOM, comment tiếng Việt, log `EVENT key=value`.
- Nhánh: `feature/20261231_tradebot_ai_flows` ở repo gốc và từng repo bị sửa. **Hỏi người dùng trước khi tạo.**
- Dữ liệu E2E có tiền tố `e2e-tradebot-ai-flows-` và tự dọn.

## Review Focus

1. Hai `prepare` cùng một bước đến cùng lúc (engine gọi lại khi lần đầu chưa xong) → chỉ một bản ghi, một run backtest; lần sau nhận 503. (Task 3, 10)
2. Đối tượng biến mất giữa lúc tạo job và `prepare` (run không còn, luồng đã đóng) → `STOP` hoặc bỏ qua kèm lý do, không lặp 30 lần rồi `PROVIDER_UNREACHABLE`. (Task 5, 7)
3. Run backtest `FAILED`/`CANCELLED` trong lúc đang chờ → trả ngay trạng thái và mã lỗi, không chờ hết giờ. (Task 1, 10)
4. `waiting` có `until = null` → hạn job = bây giờ + thời hạn, không `TIMED_OUT` ngay. (Task 4)
5. AI trả chuỗi JSON, hoặc JSON bọc trong rào ```` ``` ```` → chuỗi JSON thì đọc được; có rào thì `unusable` kèm lỗi, không 500. (Task 3)

## Quy ước dùng trong plan

- `TB` = repo `trade-bot-mcrs`, gốc Java `src/main/java/com/lamld/tradebotmcrs/`; `A/` = `modules/aiflow/`.
- `AG` = repo `ai-agent-mcrs`, gốc `src/main/java/com/lamld/aiAgent/`; `W/` = `modules/workflow/`.
- Test đặt cùng package dưới `src/test/java`. Test trade-bot cần Docker.
- Lệnh một lớp test: `TB`: `mvn -q test -Dtest=<Class>`; `AG`: `mvn -o -q test -Dtest=<Class>`.
- Mỗi task đi đủ 5 bước: viết test đỏ → chạy thấy fail đúng lý do → code → chạy xanh → commit. Cuối mỗi phase chạy toàn bộ `mvn test`.

---

## Phase 0: Backtest sync/async (chỉ `TB`)

### Task 1: `execution = SYNC | ASYNC` khi tạo run (AC-17)

**Files:**
- Create: `modules/backtest/domain/type/RunExecution.java`, `modules/backtest/application/RunWaitQueryService.java`, `modules/backtest/application/RunSubmitCommandService.java`
- Modify: `modules/backtest/api/request/RunCreateRequest.java`, `api/request/RunBatchCreateRequest.java`, `api/response/RunCreatedResponse.java`, `api/RunController.java`, `infrastructure/config/BacktestProperties.java`, `common/error/TradeBotErrorCode.java` (`RUN_WAIT_TIMEOUT` 504), `modules/mcp/api/run/CreateRunTool.java`, `src/main/resources/application.yml`, `cicd/k8s/deployment.yaml`
- Test: `RunWaitQueryServiceTest`, `RunSubmitCommandServiceTest`, `RunControllerTest` (file test controller đang có)

**Interfaces (Produces):**
- `enum RunExecution { ASYNC, SYNC }`
- `BacktestJob RunWaitQueryService.awaitFinished(String runId, Duration maxWait)`: hỏi lại DB mỗi 1 giây (chạy được nhiều replica); trả bản mới nhất, xong hay chưa. Đồng hồ và việc ngủ được tiêm vào để test không chờ thật.
- `record SubmittedRun(String runId, RunStatus status, BacktestJob finished)`; `finished == null` chỉ khi `ASYNC`. `SYNC` mà hết `syncMaxWait` run chưa xong thì `submit` ném `ExternalServiceException(RUN_WAIT_TIMEOUT)`, message có `runId`.
- `SubmittedRun RunSubmitCommandService.submit(String experimentId, RunCreateCommand command, Actor actor, RunExecution execution)`. **Không** `@Transactional`: run phải được commit (qua `AiBacktestRunService.create`) trước khi chờ.
- `record RunCreatedResponse(String runId, RunStatus status, RunResponse run)`

- [ ] **Step 1: Test đỏ**

```
awaitFinished_returnsWhenDone          : lần đọc 3 là DONE → trả DONE, ngủ đúng 2 lần
awaitFinished_returnsFailedImmediately : FAILED ở lần đọc 1 → trả ngay, không ngủ
awaitFinished_returnsUnfinishedAtLimit : luôn RUNNING, maxWait 3s → trả RUNNING sau 3 lần ngủ
submit_async_doesNotWait               : finished == null, không gọi RunWaitQueryService
submit_sync_waitsSyncMaxWait           : gọi awaitFinished(runId, PT65M)
submit_sync_unfinishedAtLimit_throws   : RUN_WAIT_TIMEOUT, message có runId, không gọi cancel
post_withoutExecution_returns200       : body có runId, không có run
post_syncDone_returns200_withRun       : data.run.status == "DONE"
post_syncTimeout_returns504            : mã TRADE_BOT_RUN_WAIT_TIMEOUT
postBatch_async_returns200
postBatch_sync_returns400              : mã PARAM_INVALID, không tạo run nào
mcpCreateRun_sync_returnsRun           : kết quả tool có run
```

- [ ] **Step 2:** chạy ba lớp test, thấy fail vì chưa có hành vi.
- [ ] **Step 3: Code.** `execution` là component cuối của `RunCreateRequest`, `null` → `ASYNC`, giữ constructor cũ. Controller chỉ gọi `submit` (bỏ dependency `AiBacktestRunService` khỏi controller). Cả `create` và `createBatch` bỏ `@ResponseStatus(ACCEPTED)`. `trade-bot.backtest.sync-max-wait: ${TRADE_BOT_BACKTEST_SYNC_MAX_WAIT:65m}`. Ingress `proxy-read-timeout: "3930"`. Các test đang chờ 202 khi tạo run (`RunControllerTest`, `BacktestE2ETest`) sửa sang 200 ở bước test đỏ; 202 của AI job và marketdata giữ nguyên. Mô tả MCP tool nói rõ hai chế độ.
- [ ] **Step 4:** ba lớp test và `mvn test` pass.
- [ ] **Step 5: Commit** `feat: backtest run supports sync and async execution`

---

## Phase 1: Nối thông và `tradebot.review`

### Task 2: Danh sách khối, lưu trữ, phân quyền (AC-01)

**Files:**
- Create: `A/domain/type/{FlowBlockKey,PrepareAction,FlowOutcome,FlowSubjectKind}.java`
- Create: `A/domain/model/{LocalizedText,LabeledKey,OutcomeSpec,BlockDescriptor,FlowSubject,AiFlowRun}.java`
- Create: `A/application/block/{FlowBlock,BlockContext,PreparedBlock,AppliedBlock}.java`, `A/application/{BlockCatalogueQueryService,FlowCallerPolicy}.java`
- Create: `A/api/WorkflowBlockController.java`, `A/api/response/WorkflowBlockResponse.java`
- Create: `A/infrastructure/persistence/{AiFlowRunEntity,AiFlowRunRepository,AiFlowStepEntity,AiFlowStepRepository}.java`
- Modify: `common/error/TradeBotErrorCode.java` (`FLOW_CALLER_FORBIDDEN` 403, `FLOW_STEP_PENDING` 503, `FLOW_RUN_NOT_FOUND` 404, `FLOW_BLOCK_UNKNOWN` 404)
- Test: `WorkflowBlockControllerTest`, `BlockCatalogueQueryServiceTest`

**Interfaces (Produces):**

```java
enum FlowBlockKey  // key(): tradebot-review, -compare, -reply, -draft, -check, -backtest, -explore-report, -signal-grade, -setup-watch
enum PrepareAction { RUN, SKIP, STOP }
enum FlowOutcome { DONE, PASS, FAIL, EXHAUSTED, BLOCKED, UNUSABLE }   // key() chữ thường
enum FlowSubjectKind { JOB, SIGNAL, SETUP }

interface FlowBlock {
    BlockDescriptor descriptor();
    PreparedBlock prepare(BlockContext context);
    AppliedBlock apply(BlockContext context, Map<String, Object> preparedData, Map<String, Object> output); // mặc định ném UnsupportedOperationException
}
record BlockContext(AiFlowRun run, String stepId, int round, int attempt, List<String> previousErrors,
                    String resourceRef, Instant startedAt)
sealed interface PreparedBlock {
    record Ai(Map<String,Object> data, Map<String,Object> outputSchema)
    record Done(FlowOutcome outcome, Map<String,Object> jobResult, String reason)
    record Stop(String reason)
    record Pending(String resourceRef)
}
record AppliedBlock(Map<String,Object> jobResult)   // khối AI luôn outcome DONE
```

- Danh mục lấy từ mọi bean `FlowBlock`; task sau chỉ cần thêm bean.
- JSON của `WorkflowBlockResponse` khớp từng tên field với `BlockDto` của `AG` (`integrations/blockprovider/BlockDto.java`): `service = "trade-bot-mcrs"`, `kind = "service"`, `live = true`, `maxPerFlow = null`, `revokes = []`. Mọi key trong `prepare.data` phải có trong `variables`.
- `AiFlowStepEntity`: `id` (`afs_…`, chính là `jobId` trả cho engine), `stepKey` unique = `runId:nodeId:round:attempt`, `runId`, `blockKey`, `action`, `outcome`, `data`, `outputSchema`, `jobResult`, `error`, `resourceRef`, `claimedUntil`, `createdAt`.

- [ ] **Step 1: Test đỏ**

```
blocks_noToken_401 ; blocks_wrongRole_403 ; blocks_serviceRoleWrongAzp_403 (azp "other" → FLOW_CALLER_FORBIDDEN)
blocks_aiAgent_200_matchesBlockDtoShape : có đủ 17 field của BlockDto
catalogue_rejectsDuplicateKey           : hai bean cùng key → lỗi khi khởi động
```

- [ ] **Step 2–4:** đỏ → code (`GET /v1/internal/workflow-blocks`, `@PreAuthorize(Permissions.SERVICE)` mức class, `azp` lấy như `AiJobCallbackInternalController`) → xanh, gồm `ArchitectureRulesTest`.
- [ ] **Step 5: Commit** `feat: tradebot workflow block catalogue`

### Task 3: `prepare`, `result`, `waiting`, `end` (AC-02, AC-10)

**Files:**
- Create: `A/application/{FlowStepCommandService,FlowRunCommandService,FlowRunEventCommandService,FlowSubjectHandler,AiOutputReader}.java`, `A/application/command/{PrepareStepCommand,StepResultCommand,RunWaitingCommand,RunEndCommand}.java`
- Create: `A/api/WorkflowRunCallbackController.java`, `A/api/request/…Request.java`, `A/api/response/{PrepareBlockResponse,BlockResultResponse}.java`
- Test: `FlowStepCommandServiceTest`, `AiOutputReaderTest`, `WorkflowRunCallbackControllerTest`

**Interfaces:**
- Consumes: Task 2.
- Produces:

```java
PrepareResult FlowStepCommandService.prepare(String runId, FlowBlockKey block, PrepareStepCommand command)
   // PrepareStepCommand(nodeId, blockName, round, attempt); PrepareResult khớp PrepareReply của AG:
   // (action, jobId, data, outputSchema, resumeSessionId=null, outcome, reason)
FlowOutcome FlowStepCommandService.applyResult(String runId, String stepId, StepResultCommand command)
AiFlowRun FlowRunCommandService.requireRun(String runId)   // chưa có: "grade-"→SIGNAL, "watch-"→SETUP, còn lại là job id → JOB
interface FlowSubjectHandler {
    FlowSubjectKind kind();
    boolean isActive(AiFlowRun run);
    void waiting(AiFlowRun run, Instant until);
    void ended(AiFlowRun run, RunEndCommand end);      // end(status, reason, nodeId, blockKey, blockName)
}
```

- Body/response các endpoint theo `BlockProviderFeignClient` của `AG` (bọc `ApiResponse`).

- [ ] **Step 1: Test đỏ**

```
prepare_twice_sameReply_blockRunsOnce
prepare_concurrent_secondGets503          : stepKey đang claim → FLOW_STEP_PENDING
prepare_staleClaim_isRetaken              : claimedUntil đã qua (claim 2 phút) → chạy lại
prepare_pending_keepsResourceRef_releasesClaim
prepare_inactiveSubject_returnsStop
prepare_previousAttemptError_passedToContext  : attempt 2 thấy lỗi của attempt 1 cùng node, round
result_twice_sameOutcome_appliedOnce
result_statusFailedOrTimedOut_unusable
result_schemaInvalid_unusable_errorStored ; result_applyThrowsValidation_unusable_errorStored
result_inactiveSubject_unusable_nothingApplied
output_structuredOutputString_parsed ; output_fencedJson_unusable
end_marksRunEnded_callsHandlerOnce
endpoints: 401 / 403 sai role / 403 sai azp / 2xx cho prepare, result, waiting, end
```

- [ ] **Step 2–4:** đỏ → code → xanh. `AiOutputReader.read(Map<String,Object> raw)` theo thứ tự `structuredOutput`, `output`, chính `raw` (giống `AiJobCallbackCommandService`), kiểm bằng `ParamSchemaValidator`.
- [ ] **Step 5: Commit** `feat: tradebot workflow step endpoints`

### Task 4: Giao job qua flow và vòng đời job (AC-03, AC-10, AC-11)

**Files:**
- Create: `common/port/FlowRunPort.java`, `integrations/aiagent/{AiAgentWorkflowFeignClient,AiAgentWorkflowAdapter}.java`
- Create: `modules/aijob/domain/policy/AiJobFlowPolicy.java`, `modules/aijob/application/AiJobFlowCommandService.java`, `application/command/AiJobFlowEnd.java`, `A/application/JobFlowSubjectHandler.java`
- Modify: `modules/aijob/application/{AiJobRunner,AiJobStopCommandService,AiJobCommandService}.java`, `integrations/aiagent/AiAgentClientConfiguration.java`
- Test: `AiJobFlowPolicyTest`, `AiJobRunnerTest`, `AiJobFlowCommandServiceTest`, `AiAgentWorkflowAdapterTest`, `JobFlowSubjectHandlerTest`

**Interfaces (Produces):**

```java
interface FlowRunPort { void start(String workflowKey, String runId, String businessKey); void cancel(String runId); }
Optional<String> AiJobFlowPolicy.workflowKey(AiJobType type)   // task này: REVIEW_RUN → "tradebot.review"; loại chưa chuyển → empty, chạy đường cũ
int AiJobFlowPolicy.timeoutMinutes(AiJobType type)             // EXPLORE_IDEA 360, còn lại 60
enum FlowEndKind { SUCCEEDED, FAILED, STOPPED }
record AiJobFlowEnd(FlowEndKind kind, String reason, Map<String,Object> result)
void AiJobFlowCommandService.finish(String jobId, AiJobFlowEnd end)
void AiJobFlowCommandService.extendDeadline(String jobId, Instant until)
```

- Adapter: `POST /v1/internal/workflow-runs` body `{workflowKey, runId, businessKey, startAt: null}`; `POST /v1/internal/workflow-runs/{runId}/cancel`. Đổi lỗi như `AiAgentTaskAdapter` (5xx → `AGENT_UNAVAILABLE`, 4xx giữ nguyên; cancel 404 bỏ qua).
- Job loại đã chuyển: không đọc playbook; `PlaybookRef(workflowKey, 0)`, `AiJobLimits(0, budget hoặc 0, timeoutMinutes)`.
- Ánh xạ `end`: `DONE` → SUCCEEDED (result = `jobResult` của bước cuối cùng có kết quả); `FAILED` → FAILED; `STOPPED`+`USER_CANCELLED` → STOPPED; `STOPPED` khác → FAILED, `errorCode` = lý do. Job đã kết thúc thì bỏ qua.

- [ ] **Step 1: Test đỏ**

```
runner_flowType_startsRun_runIdEqualsJobId_businessKeyEqualsTargetKey, status RUNNING, deadlineAt = now+60m
runner_legacyType_usesAgentTask
runner_agentDown_failsWith_AGENT_UNAVAILABLE ; runner_rejected_failsWith_AGENT_REJECTED
stop_flowJob_cancelsFlowRun_andQueuedBacktests
end_done_succeeded_withResult ; end_failed_failedWithReason
end_userCancelled_stopped ; end_roundsExceeded_failed_errorCode_ROUNDS_EXCEEDED
end_afterStop_isIgnored
waiting_untilGiven_deadline = until+60m ; waiting_untilNull_deadline = now+60m
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: dispatch review jobs through workflow runs`

### Task 5: Khối `review` (AC-03, AC-04)

**Files:**
- Create: `A/application/block/ReviewFlowBlock.java`
- Test: `ReviewFlowBlockTest`, `ReviewFlowIntegrationTest` (đặt cùng chỗ test e2e sẵn có: prepare → result → end với Mongo thật)

**Interfaces:**
- Consumes: `FlowBlock`; `ReviewCommandService.create(runId, ReviewCreateCommand(summary, ReviewSections), Actor)`; service đang phục vụ `GET /v1/runs/{id}/loss-analysis`; `RunQueryService`, `TradeQueryService`, `SetupNoteQueryService`.
- Data: `runSummary, metrics, verdict, lossGroups, losingTrades` (tối đa 30, lỗ nhiều nhất trước), `setupNotes, note, previousErrors`.
- Output schema: `{summary, sections{strengths,weaknesses,lossCauses,suggestions}, verdictOpinion: AGREE|DISAGREE|UNSURE, headline}`; phần tử của `sections` có hình dạng như `ReviewCreateRequest` (gồm bằng chứng).
- Actor: `new Actor("ai-flow", true, jobId)`. `jobResult`: `{reviewId, verdictOpinion, headline}`. Prompt key `tradebot.review`, vai model `review`.

- [ ] **Step 1: Test đỏ**

```
prepare_doneRun_returnsDataKeys (đủ 8 key) ; losingTrades tối đa 30
prepare_runMissingOrNotDone_returnsStop_withReason
apply_valid_savesReview_linksREVIEW, jobResult có reviewId
apply_unknownEvidence_unusable_noReviewSaved, lỗi có trong previousErrors của lần sau
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: tradebot review block`

### Task 6: `AG` chạy được flow của trade-bot, `tradebot.review` (AC-03, AC-14, AC-15)

**Files (`AG`):**
- Modify: `src/main/resources/application.yml`, `cicd/k8s/config.env`, `W/application/{FlowSeeder,BlockStepService,FlowQueryService,BlockPromptVariables}.java`, `modules/prompt/application/PromptSeeder.java`
- Create: `src/main/resources/flows/tradebot.review.bpmn`, `src/main/resources/prompts/tradebot.review.md`
- Test: `FlowSeederTest`, `BlockStepServiceTest`, `BlockPromptVariablesTest`, `TradebotFlowDefinitionTest`

**Interfaces:**
- Consumes: danh mục khối của Task 2.
- Produces: provider `trade-bot-mcrs` = `{base-url: ${TRADE_BOT_MCRS_BASE_URL}, agent-code: ${TRADE_BOT_FLOW_AGENT_CODE:trade-bot-flow-agent}, working-directory: trade-bot}`; `FlowSeed` thêm `String service`; `List<BlockSpec> FlowQueryService.allBlocks()` (mọi provider đã cấu hình; provider lỗi thì bỏ qua và log `WORKFLOW_PROVIDER_SKIPPED`).
- BPMN theo mẫu `flows/translation.memory.bpmn`: start → task `dt:block="tradebot-review" dt:modelRole="review" dt:retry="1"` → end; có boundary `accountUnavailable` → wait `modelAvailable` (`dt:maxWaitMinutes="11520"`); có `BPMNDiagram`. Seed `startGives` và `endNeeds` rỗng, `publishWhenUnpublished = true`.
- `PromptSeeder` phải chạy trước `FlowSeeder` (thứ tự runner). Hiện không có thứ tự, nên publish lúc khởi động có thể lỗi `PROMPT_MISSING`; `WorkflowEndToEndTest.memoryFlowIsPublishedAtStartup…` chập chờn sẵn trên `master` (đo 3/6 lần đỏ) vì vậy.
- Prompt: chỉ tiếng Việt, giữ các ý của `playbooks/REVIEW_RUN.md` (nhận định phải kèm bằng chứng, đọc ghi chú setup, không đề xuất duyệt hay tắt setup), bỏ phần nói về tool.

- [ ] **Step 1: Test đỏ**

```
seed_tradebot_setsServiceTradeBotMcrs ; seed_translation_keepsNovelTranslateService
skip_nonAiBlock_logsFINISHED ; skip_aiBlock_logsSKIPPED
variablesFor_tradebotPrompt_returnsTradebotVariables ; translateProviderDown_tradebotStillListed
tradebotReviewBpmn_publishValidation_noProblems   (dùng FlowValidator với danh mục giả giống Task 2)
```

- [ ] **Step 2–4:** đỏ → code → `mvn -o -q test` pass.
- [ ] **Step 5: Commit** `feat: trade-bot provider and review flow`

**Cổng phase 1:** `mvn test` cả hai repo; E2E `REVIEW_RUN` trên môi trường thật (cần agent `trade-bot-flow-agent`, xem mục Deploy).

---

## Phase 2: compare và reply

### Task 7: Khối `compare`, `reply` (AC-05, AC-06)

**Files (`TB`):**
- Create: `A/application/block/{CompareFlowBlock,ReplyFlowBlock}.java`
- Modify: `AiJobFlowPolicy` (thêm `COMPARE_RUNS → tradebot.compare`, `REPLY_THREADS → tradebot.reply`)
- Test: `CompareFlowBlockTest`, `ReplyFlowBlockTest`, `AiJobFlowPolicyTest`

**Interfaces:**
- Consumes: `FlowBlock`, `ThreadCommandService.postMessage(threadId, body, Assessment, Actor)`.
- `compare` data: `runA, runB` (tóm tắt, metrics, verdict), `paramDiff, note, previousErrors`. Output và `jobResult`: `{winner: A|B|NONE, summary, keyDifferences[]}`.
- `reply` data: `threads` (tối đa 20; `allAwaiting` thì lấy luồng `AWAITING_AI`, gồm tin nhắn và mốc neo), `setupNotes, note, previousErrors`. Output `{replies:[{threadId, body, assessment?}], skipped:[{threadId, reason}]}`; `assessment` như `ThreadMessageRequest.AssessmentRequest`. Đề xuất ghi chú viết trong `body` (ghi chú chỉ tạo khi người đóng luồng). `jobResult`: `{replied[], skipped[]}`.

- [ ] **Step 1: Test đỏ**

```
compare_apply_winnerOutsideEnum_unusable ; compare_prepare_missingRun_stop
reply_prepare_max20 ; reply_prepare_noAwaiting → Done(DONE, {replied:[], skipped:[]})
reply_apply_postsEachThread
reply_apply_threadClosedMeanwhile → vào skipped kèm lý do, luồng khác vẫn được trả lời
reply_apply_threadNotInPrepared → skipped, không ghi
reply_apply_unansweredThread → skipped
reply_apply_repliesAndSkippedEmpty → unusable
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: tradebot compare and reply blocks`

### Task 8: `AG` flow `tradebot.compare`, `tradebot.reply`

**Files:** Create `flows/tradebot.{compare,reply}.bpmn`, `prompts/tradebot.{compare,reply}.md`; Modify `FlowSeeder`, `PromptSeeder`; Test `TradebotFlowDefinitionTest`, `FlowSeederTest`.

Cùng khuôn với `tradebot.review` (Task 6); `compare` vai `review`, `reply` vai `cheap`. Prompt giữ ý của `COMPARE_RUNS.md`, `REPLY_THREADS.md`.

- [ ] **Step 1:** thêm hai key vào test định nghĩa và seeder (đỏ).
- [ ] **Step 2–4:** đỏ → thêm file và seed → `mvn -o -q test` pass.
- [ ] **Step 5: Commit** `feat: tradebot compare and reply flows`

---

## Phase 3: draft và explore

### Task 9: Khối `draft`, `check` (AC-07)

**Files (`TB`):**
- Create: `A/application/block/{DraftFlowBlock,CheckFlowBlock,ExploreRoundQueryService}.java`, `A/domain/model/ExploreRound.java`
- Modify: `AiJobFlowPolicy` (thêm `DRAFT_RULE → tradebot.draft`)
- Test: `DraftFlowBlockTest`, `CheckFlowBlockTest`

**Interfaces (Produces):**
- `record ExploreRound(int round, String setupCode, Integer setupVersion, String backtestRunId, Boolean pass, String failReason, Map<String,Object> metrics)`; `List<ExploreRound> ExploreRoundQueryService.rounds(String runId)` đọc từ `ai_flow_steps`.
- `draft` data: `kind, description` (hoặc `idea`), `base, universe, timeframe, catalog, existingRules, previousRounds, previousErrors, note, instruments` (mã active + READY, UT-61). Output `{rules:[{code,name,description,concepts,specJson}], setupJson | null, hypothesis, searchSpaceJson, summary}`: `specJson`, `setupJson` (hình dạng `SetupCreateRequest`), `searchSpaceJson` là **chuỗi JSON** vì schema strict không cho object tự do; `description` của từng trường nêu đủ hình dạng và toán tử DSL để model viết được, `apply` parse rồi mới validate, JSON hỏng → `unusable` kèm vị trí lỗi; `hypothesis` dài theo ràng buộc của `AiBacktestRunService`. `jobResult`: `{ruleRefs[], setupRefs[], summary}`; link `RULE`/`SETUP`, không ghi link trùng.
- Job `EXPLORE_IDEA` bắt buộc có `setup`; thiếu thì `unusable`.
- Thứ tự `apply`: validate mọi rule → tạo (code đã có thì tạo phiên bản mới như `RuleCommandService.create` đang làm) → kích hoạt phiên bản setup cần → validate setup → `createDraft`. Lỗi validate → `unusable`, message vào `previousErrors`.
- `check` (không AI): validate bản nháp mới nhất; có setup thì `SignalEstimateQueryService.estimate` trên universe của setup; 0 tín hiệu → `fail`; còn lại `pass`. `reason` là message cho vòng sau.

- [ ] **Step 1: Test đỏ**

```
draft_apply_createsDraftSetup_statusDRAFT ; draft_apply_invalidRule_unusable_nothingWritten
draft_apply_newRuleVersion_doesNotChangeApprovedSetup : setup APPROVED dùng cùng rule code giữ nguyên rule đã biên dịch
draft_prepare_includesPreviousRoundFailReason
check_validSetupWithSignals_pass ; check_zeroSignals_fail_reason ; check_ruleKindValid_pass
check_noDraft_fail
draft_apply_exploreWithoutSetup_unusable
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: tradebot draft and check blocks`

### Task 10: Khối `backtest`, `explore-report` (AC-08, AC-09, AC-10)

**Files (`TB`):**
- Create: `A/application/block/{BacktestFlowBlock,ExploreReportFlowBlock}.java`, `A/infrastructure/config/AiFlowProperties.java`
- Modify: `AiJobFlowPolicy` (thêm `EXPLORE_IDEA → tradebot.explore`), `application.yml` (`trade-bot.ai.flow.backtest-wait: 20s`, `backtest-limit: 25m`)
- Test: `BacktestFlowBlockTest`, `ExploreReportFlowBlockTest`, `ExploreFlowIT`

**Interfaces:**
- Consumes: `ExploreRoundQueryService`, `RunWaitQueryService.awaitFinished` (Task 1), `AiBacktestRunService.create` (trừ ngân sách job), `ExperimentCommandService.create` (một experiment cho cả lượt, `budget.maxRuns` = budget của `IdeaTarget`), `RunCommandService.cancel`.
- Run tạo với `RunMode.WALK_FORWARD`, `searchSpace` và `hypothesis` từ bước `draft`; `resourceRef` = run id.
- Outcome: `verdict.pass` → `pass`; không pass, `FAILED`, `CANCELLED` → `fail`; `AI_JOB_LIMIT_EXCEEDED` hoặc `BUDGET_EXCEEDED` → `exhausted`; chưa xong → `Pending(runId)`; quá `backtest-limit` tính từ `startedAt` → huỷ run, `fail`.
- `explore-report` data: `idea, rounds, previousErrors`; output `{summary}`; `jobResult` `{experimentId, bestRunId, summary, passCount}`. `passCount` = số vòng pass; `bestRunId` = run pass có `portfolio.expectancyR` cao nhất, không có thì `null`.

- [ ] **Step 1: Test đỏ**

```
backtest_firstPrepare_createsRun_waits20s
backtest_stillRunning_pending ; backtest_nextPrepare_reusesRun_noSecondRun (kể cả sau khi khởi động lại: chỉ dựa vào resourceRef trong Mongo)
backtest_verdictPass_pass ; backtest_verdictFail_fail ; backtest_runFailed_fail_reason_errorCode
backtest_budgetUsedUp_exhausted ; backtest_over25m_cancels_fail
backtest_jobStopped_prepareStop_noRun
report_counts_and_bestRunId ; report_noPass_bestRunIdNull
ExploreFlowIT: draft → check → backtest(fail) → draft → check → backtest(pass) → report → end DONE → job SUCCEEDED, passCount 1
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: tradebot backtest and explore report blocks`

### Task 11: `AG` flow `tradebot.draft`, `tradebot.explore` (AC-07, AC-08, AC-15)

**Files:** Create `flows/tradebot.{draft,explore}.bpmn`, `prompts/tradebot.{draft,explore-report}.md`; Modify `FlowSeeder`, `PromptSeeder`; Test `TradebotFlowDefinitionTest`, `TradebotExploreEngineTest` (engine in-memory, provider giả).

Hình dạng (khuôn nút `rounds`, `branch` như `translation.chapter.bpmn`):

```
draft:   draft → check → branch{pass → end; fail → rounds(3){retry → draft; over → stop}}
explore: draft → check → branch{pass → backtest; fail → rounds(3){retry → draft; over → report}}
         backtest → branch{pass → report; exhausted → report; fail → rounds(10){retry → draft; over → report}}
         report → end
```

`rounds(N)` = tối đa N lượt **làm lại** (`CheckRoundsDelegate`), nên draft tối đa 4 lần soạn, explore tối đa 11 backtest; ngân sách job vẫn là trần.

Task AI: `dt:retry="1"`, có nhánh chờ model. `draft` vai `review`, `explore-report` vai `cheap`. Một prompt `tradebot.draft` dùng cho cả hai flow.

- [ ] **Step 1: Test đỏ**

```
bpmn_draft_and_explore_noProblems
engine_explore_failThenPass_visitsDraftTwice_endsDONE
engine_explore_alwaysFail_10backtests_thenReport_DONE
engine_draft_checkFails3Rounds_stops
engine_backtest_503_thenSkip_continues          (provider giả trả lỗi 2 lần rồi SKIP)
```

- [ ] **Step 2–4:** đỏ → thêm file và seed → `mvn -o -q test` pass. Nếu validator từ chối hình dạng trên, DỪNG và báo người dùng, không tự đổi flow.
- [ ] **Step 5: Commit** `feat: tradebot draft and explore flows`

### Task 12: Bỏ đường giao việc cũ (AC-16)

**Files (`TB`):**
- Delete: `modules/aijob/application/PromptBuilder.java`, `resources/playbooks/{REVIEW_RUN,COMPARE_RUNS,REPLY_THREADS,DRAFT_RULE,EXPLORE_IDEA}.{json,md}`
- Modify: `AiJobFlowPolicy` (`String workflowKey(AiJobType)`; `CHAT_SESSION` ném lỗi), `AiJobRunner` (bỏ phần gọi agent task), `AiPlaybookSeeder`, `AiJobStopCommandService`
- Giữ: `CHAT_SESSION.*`, guard và log theo job, callback `/v1/internal/ai-jobs/{id}/callback` (job cũ có thể còn gọi về), `AgentTaskPort.cancelTask` cho job cũ.

- [ ] **Step 1: Test đỏ:** `policy_everyQueuedType_hasWorkflowKey`; `seeder_seedsOnlyChatSession`; test MCP phiên chat hiện có vẫn xanh.
- [ ] **Step 2–4:** đỏ → xoá và sửa → `mvn test` pass. Test cũ của phần bị xoá được xoá cùng; không xoá test khác.
- [ ] **Step 5: Commit** `refactor: drop playbook dispatch for flow job types`

---

## Phase 4: chấm tín hiệu và theo dõi setup

### Task 13: Chấm tín hiệu ở `TB` (AC-12)

**Files:**
- Create: `modules/signal/domain/type/SignalGradeLevel.java`, `domain/model/SignalGrade.java`, `application/SignalGradeCommandService.java`, `application/NewSignalsAnnounced.java`
- Create: `A/application/{SignalGradeFlowStarter,SignalFlowSubjectHandler}.java`, `A/application/block/SignalGradeFlowBlock.java`
- Modify: `signal/application/SignalScanCommandService.java`, `signal/domain/model/Signal.java`, `infrastructure/persistence/SignalEntity.java`, `api/response/SignalResponse.java`, `AiFlowProperties`, `application.yml`, `cicd/k8s/config.env`
- Test: `SignalScanCommandServiceTest`, `SignalGradeFlowStarterTest`, `SignalGradeFlowBlockTest`, `SignalGradeCommandServiceTest`

**Interfaces (Produces):**
- `enum SignalGradeLevel { STRONG, NORMAL, WEAK }`; `record SignalGrade(SignalGradeLevel level, String comment, Instant gradedAt)`; `SignalResponse.grade` (null khi chưa chấm).
- `record NewSignalsAnnounced(List<String> signalIds)` phát **sau** `announcer.announce`.
- Starter nghe sự kiện, nếu cờ bật thì gọi `FlowRunPort.start("tradebot.signal-grade", "grade-"+id, "SIGNAL:"+id)` trên executor có giới hạn; lỗi chỉ log `AI_SIGNAL_GRADE_START_FAILED`.
- Khối data: `signal, candles` (50 nến trigger gần nhất), `setupStats, previousErrors`; output `{grade, comment}`.

- [ ] **Step 1: Test đỏ**

```
scan_announcesBeforePublishingEvent ; scan_flowStartThrows_resultUnchanged_notified
starter_flagOff_noRun ; starter_flagOn_oneRunPerSignal
block_apply_setsGrade ; block_apply_unknownLevel_unusable ; block_prepare_signalMissing_stop
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: grade new signals through a flow`

### Task 14: Theo dõi setup đã duyệt ở `TB` (AC-13)

**Files:**
- Create: `A/api/AiWatchController.java`, `A/application/{SetupWatchCommandService,SetupFlowSubjectHandler}.java`, `A/application/block/SetupWatchFlowBlock.java`, `A/domain/policy/SetupWatchPolicy.java`
- Modify: `modules/discussion/application/ThreadCommandService.java`, `AiFlowProperties`, `application.yml`, `config.env`
- Test: `SetupWatchPolicyTest`, `SetupWatchCommandServiceTest`, `SetupWatchFlowBlockTest`, `ThreadCommandServiceTest`, `AiWatchControllerTest`

**Interfaces:**
- `boolean SetupWatchPolicy.shouldAnalyze(int closedSignals, Double deltaExpectancyR, Instant lastWatchedAt, Instant now)`: `>= 10`, `<= -0.2`, chưa phân tích trong 7 ngày; `delta == null` → false.
- `POST /v1/internal/ai-watch/tick` (`Permissions.SERVICE`) → `{opened: [setupCode], skipped: int}`; cờ tắt → `opened: []`. Số liệu từ `LiveVsBacktestQueryService.compare(code)`.
- `DiscussionThread ThreadCommandService.openByAi(ThreadCreateCommand command, Actor actor, String flowRunId)` (chống trùng theo `flowRunId`): chỉ actor AI; luồng ở trạng thái "chờ người" (trạng thái `ThreadStateMachine.onAiMessage` trả ra từ `AWAITING_AI`); neo `AnchorType.RUN` vào `setup.approval().runId()`.
- Khối data: `setupCode, comparison, recentSignals` (20 đã đóng gần nhất), `previousErrors`; output `{summary, suggestion}`.

- [ ] **Step 1: Test đỏ**

```
policy: (10, -0.2, null) true ; (9, -1.0, null) false ; (10, -0.19, null) false ; lastWatched 6 ngày false, 7 ngày true ; delta null false
tick_twiceSameDay_oneRun ; tick_flagOff_opensNothing ; tick: 401/403/2xx
openByAi_humanActor_403 ; openByAi_createsThread_statusWaitingForUser
block_apply_oneThread_setupStatusStillAPPROVED
```

- [ ] **Step 2–4:** đỏ → code → xanh.
- [ ] **Step 5: Commit** `feat: watch approved setups through a flow`

### Task 15: `AG` flow `tradebot.signal-grade`, `tradebot.setup-watch`

**Files:** Create `flows/tradebot.{signal-grade,setup-watch}.bpmn`, `prompts/tradebot.{signal-grade,setup-watch}.md`; Modify `FlowSeeder`, `PromptSeeder`; Test `TradebotFlowDefinitionTest`, `FlowSeederTest`.

Cùng khuôn Task 6; `signal-grade` vai `cheap`, `setup-watch` vai `review`.

- [ ] **Step 1:** thêm hai key vào test (đỏ); test `seeder_hasSevenTradebotFlows`.
- [ ] **Step 2–4:** đỏ → thêm file và seed → `mvn -o -q test` pass.
- [ ] **Step 5: Commit** `feat: tradebot signal grade and setup watch flows`

### Task 16: Web hiện `grade` (AC-12)

**Files (`dev-tool-web`):** Modify `src/app/features/trade-bot/models/signal/signal.model.ts`, mapper và DTO tín hiệu, `pages/signals/panels/{open-signals,signal-history}.component.ts`, file i18n mà `trade-bot.i18n.spec.ts` kiểm; Test: spec sẵn có của hai panel và mapper.

**Interfaces:** `Signal.grade?: { level: 'STRONG' | 'NORMAL' | 'WEAK'; comment: string }`.

- [ ] **Step 1: Test đỏ:** `mapper_readsGrade`; `openSignals_showsGradeLabelAndComment`; `signalWithoutGrade_showsNothing`.
- [ ] **Step 2–4:** đỏ → code (đọc `fe-code-structure-rules.md`, chỉ dùng shared component, có i18n, mobile) → `npm test` pass.
- [ ] **Step 5: Commit** `feat: show signal grade`

---

## Deploy và hạ tầng

Mỗi phase: merge và deploy `trade-bot-mcrs` trước, rồi `ai-agent-mcrs` (phát hành flow cần danh sách khối; seed lỗi thì khởi động lại `ai-agent-mcrs`). Theo B8–B9 của `codex-orchestrator`; hỏng thì `rollout undo`.

Hỏi người dùng trước từng việc:

- [x] Khai agent `trade-bot-flow-agent` (không MCP) trong `ai-agent-sdk-service` (trước phase 1).
- [x] Kiểm role: client `trade-bot-mcrs` có `AI_AGENT_SERVICE`; service account `ai-agent-mcrs` có `TRADE_BOT_SERVICE`; job-service gọi được `TRADE_BOT_SERVICE`.
- [x] Thêm job `ai-watch` mỗi ngày ở job-service (phase 4).
- [x] Bật hai cờ AI sau khi E2E phase 4 pass.

## Đối chiếu checklist review

`be-code-structure-rules.md` mục 12:

- [x] Core lib: không thêm dependency; `ApiResponse`, exception và `TradeBotErrorCode` như hiện có; không cache mới.
- [x] Cấu trúc: class theo tầng ở bảng 2.2; module khác đi qua service (không dùng repository chéo); không lớp chỉ chuyển tiếp. `aijob` chỉ biết `common/port/FlowRunPort`, không phụ thuộc ngược vào `aiflow`; `signal` phát sự kiện thay vì gọi `aiflow`.
- [x] Cấu trúc, endpoint danh sách có phân trang: lệch có lý do — `GET /v1/internal/workflow-blocks` trả cả danh mục (9 khối) theo hợp đồng `BlockProvider`.
- [x] Đặt tên: hậu tố `Controller`, `CommandService`, `QueryService`, `Policy`, `Adapter`, `Entity`, `Repository`; port đặt theo nghiệp vụ. `…FlowBlock`, `…Handler`, `…Starter`, `…Reader` là hậu tố ngoài bảng 4.1, dùng cho vai không có trong bảng.
- [x] Kích thước: mỗi khối một lớp; `FlowStepCommandService` chỉ lo idempotent và chuyển outcome. Khi code vượt 250 dòng hoặc 5 dependency thì tách.
- [x] Dễ đọc và an toàn: trạng thái là `enum`, dữ liệu vào ra là `record`; `Map<String,Object>` chỉ ở `data`/`output` vì hợp đồng với engine là JSON tự do.
- [x] Job nền qua executor có giới hạn (Task 13); ID do server sinh.
- [x] Thư viện ngoài: gọi ai-agent qua `@FeignClient` trong `integrations/aiagent`.
- [x] Spring: constructor injection, `@ConfigurationProperties`, `Instant`, controller không try/catch, unit test cho mọi service mới.

`be-flowable-rules.md` mục 14 (chỉ thêm định nghĩa flow dạng dữ liệu, không thêm delegate hay user task): cấu hình engine, biến, delegate, message giữ nguyên; có test quy tắc BPMN và test engine (Task 6, 11); key flow mới, không đổi tên flow đang chạy.

`be-keycloak-authorization-rules.md` mục 14: mọi controller mới có `@PreAuthorize` mức class, chỉ dùng hằng `Permissions`, test 401/403/2xx; không thêm role mới.
