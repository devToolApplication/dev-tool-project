# Flowable Workflow Engine (phần 1: ai-agent-mcrs) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ai-agent-mcrs` lưu, phát hành và chạy được luồng vẽ trên web bằng Flowable, giữ lời dặn cho AI, và gọi AI cho từng khối; `ai-agent-sdk-service` có agent dùng cho các lượt đó.

**Architecture:** Hai module mới `modules/prompt` và `modules/workflow`, cùng phần mở rộng `modules/agenttask`. Khi phát hành, sơ đồ web được đọc thành `FlowGraph`, kiểm bằng hàm thuần, rồi đổi thành `BpmnModel` của Flowable. Service khai báo khối (translate service) đứng sau port `BlockProvider`; phần này được thử bằng bản giả.

**Tech Stack:** Java 21, Spring Boot 4.2.0, `develop-tool-core-lib` 1.3.0 (`core-flowable` → Flowable 7.2.0), MongoDB, PostgreSQL (riêng cho Flowable), H2 (test). Task 9: Node/TypeScript.

**Spec:** `docs/superpowers/specs/2026-12-27-flowable-workflow-server-design.md` (bước 1 của mục 12). Hợp đồng web: `docs/superpowers/specs/2026-12-26-workflow-editor-ui-design.md` mục 6–10.

Phần 2 (translate service) và phần 3 (web) viết kế hoạch riêng, sau khi phần này chạy được.

## Global Constraints

- Repo: `/home/user/ai-agent-mcrs` (nhánh `feature/20261227_flowable_workflow` từ `origin/master`) và, ở Task 9, `/home/user/ai-agent-sdk-service` (nhánh cùng tên từ `origin/master`; bản đang checkout ở máy chậm hơn). Không push `master`/`main`, không tạo PR, không deploy.
- Đọc trước khi code: `/home/user/dev-tool-project/docs/standards/rules/be-code-structure-rules.md`, `be-flowable-rules.md`, `be-keycloak-authorization-rules.md`.
- Package gốc `com.lamld.aiAgent`. `domain` không import Spring, Mongo, Flowable, HTTP. Flowable chỉ xuất hiện trong `modules/workflow/infrastructure`. DTO là `record`, trạng thái là `enum`, mapping viết tay `from`/`to`.
- Không dùng `ObjectMapper` trong `modules/`; đổi chuỗi JSON qua `JsonCodec` của core. Lỗi ném exception của `core-common`; không viết `@RestControllerAdvice`.
- Bí mật chỉ nằm ở Secret; không ghi vào repo.
- Nội dung truyện (dữ liệu khối gửi sang) **không** nằm trong biến process.
- Mọi bean cần engine có `@ConditionalOnProperty(name = "workflow.flowable.enabled", havingValue = "true")`. Cờ tắt thì service vẫn khởi động, API agent task chạy như cũ.
- Khoá lời dặn: `translation.common`, `translation.translate`, `translation.fix`, `translation.qa`, `translation.context`, `translation.summary`, `translation.relations`, `translation.events`.
- Vai trò model → model: `translate`→`translate-model`, `review`→`review-translate-model`, `cheap`→`translate-model`, `fast`→`translate-model`.
- Mặc định khi sơ đồ không ghi: `retry` = 1 (như web), `maxRounds` = 5. Hợp lệ: `retry` ∈ {0, 1, 3}, `maxRounds` 1–10.
- Gọi provider lỗi kỹ thuật: thử lại `R30/PT1M`. Đây là ngoại lệ có chủ ý so với `R3/PT30S` chung (spec mục 7).
- Quyền: `CAN_READ = hasRole('AI_AGENT_VIEWER')`, `CAN_WRITE_WORKFLOW = hasRole('AI_AGENT_ADMIN')`, API nội bộ `hasRole('AI_AGENT_SERVICE')`.
- Lỗi phát hành: HTTP 422, `errorCode = WORKFLOW_INVALID`, `data.errors[]` là `FieldError` của core với `field` = id phần tử. (Web hiện đọc `elementId`; phần 3 đổi web theo `field`.)
- Test: `mvn -q test`. Mỗi task kết thúc bằng một commit, message kết bằng hai dòng ghi công của phiên.

## Review Focus

1. **Cấu hình cũ trên cụm:** `cicd/k8s/config.env` đang có `WORKFLOW_FLOWABLE_ENABLED=true` và `FLOWABLE_DB_NAME=flowable` của code đã bỏ. Deploy code mới phải không đụng DB đó và không chết vì thiếu DB. → test ở Task 1.
2. **Web gọi từ trình duyệt:** `application.yml` đọc `CORS_ALLOWED_ORIGINS`, còn `config.env` ghi `CORS_ALLOW_URL`. Preflight từ web phải qua. → test ở Task 1 và Task 5.
3. **Service khởi động lại khi đang chờ AI:** lượt phải chạy tiếp, không kẹt. → test ở Task 8.
4. **Provider trả kết quả lạ** (outcome không nằm trong các kết quả của khối, `RUN` thiếu `jobId`): coi là kết quả không dùng được, không đi nhầm nhánh, không quay vòng vô hạn. → test ở Task 6.
5. **Sơ đồ sửa tay ngoài giao diện** (`maxRounds=0` hoặc chữ, `retry=99`, có DOCTYPE, hai đường cùng id): phát hành bị từ chối bằng 422, không 500, không đọc file ngoài. → test ở Task 4.

## File Structure

```
modules/agenttask/                         sửa: model, phiên nối, thư mục làm việc, sessionId
modules/prompt/
  api/            PromptAdminController, request/, response/
  application/    PromptQueryService, PromptCommandService, PromptSeeder
  domain/model/   PromptText, PromptRevision
  infrastructure/persistence/  PromptVersionEntity, PromptVersionRepository
modules/workflow/
  api/            FlowAdminController, RunInternalController, request/, response/
  application/    FlowQueryService, FlowCommandService, RunCommandService, RunQueryService,
                  BlockStepService, BlockAiRunner, RunSweeper, FlowSeeder
  domain/model/   FlowGraph, FlowNode, FlowEdge, BlockSpec (+ record con), FlowRules, FlowProblem,
                  BlockProvider, FlowEngine, FlowSteps (port) và record đi kèm
  domain/type/    NodeKind, BlockKind, ProblemCode, RunStatus, EndReason, PrepareAction, AiStatus,
                  Route, WorkflowErrorCode
  domain/validation/  FlowValidator
  domain/execution/   BlockRouting, PromptComposer, StartNodeResolver
  infrastructure/persistence/  WorkflowDefinition*, WorkflowVersion*, WorkflowRun* (Entity + Repository)
  infrastructure/bpmn/         FlowXmlParser, FlowBpmnBuilder
  infrastructure/engine/       FlowableFlowEngine, DisabledFlowEngine, RunBlockDelegate,
                               DeliverResultDelegate, CheckRoundsDelegate, FinishRunDelegate, FlowVariables
  infrastructure/config/       WorkflowProperties
integrations/noveltranslate/   NovelTranslateFeignClient, NovelTranslateBlockProvider, cấu hình
resources/prompts/*.md, resources/flows/translation.chapter.bpmn
```

---

### Task 1: Nền Flowable và cấu hình

**Files:**
- Modify: `pom.xml`, `src/main/resources/application.yml`, `cicd/k8s/config.env`
- Test: `src/test/java/com/lamld/aiAgent/StartupTest.java`, `DeployConfigTest.java`

**Interfaces:**
- Produces: cờ `workflow.flowable.enabled` (mặc định `false`); datasource `workflow.flowable.datasource.{host,port,database,username,password}` từ `FLOWABLE_DB_HOST`, `FLOWABLE_DB_PORT`, `FLOWABLE_DB_NAME`, `FLOWABLE_DB_USERNAME`, `FLOWABLE_DB_PASSWORD`.

Đã thử ngày 2026-12-27 trên bản sao repo: phải loại `org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration` (`spring.autoconfigure.exclude`), nếu không tắt cờ vẫn đòi database. Khi tắt cần thêm `flowable.process.enabled=${workflow.flowable.enabled}`. Luôn tắt `flowable.{cmmn,dmn,idm,eventregistry,app}.enabled`.

- [ ] **Step 1: Test khởi động, cờ tắt và bật** (`@SpringBootTest`; property giả cho OAuth, Mongo lấy theo `AgentTaskInternalControllerTest`; cờ bật dùng `workflow.flowable.datasource.url=jdbc:h2:mem:startup`):
  - `startsWithoutDatabaseWhenFlowableOff`: không có bean `DataSource` và `ProcessEngine`.
  - `startsEngineWhenFlowableOn`: có đúng một `ProcessEngine`.
- [ ] **Step 2: Test cấu hình deploy** `DeployConfigTest` đọc `cicd/k8s/config.env`:
  - `WORKFLOW_FLOWABLE_ENABLED` là `false`;
  - `FLOWABLE_DB_NAME` là `ai_agent_flowable`;
  - có `CORS_ALLOWED_ORIGINS` chứa `https://devtool.169.58.153.62.nip.io`;
  - không có khoá nào chứa `PASSWORD` hoặc `SECRET`;
  - `NOVEL_TRANSLATE_BASE_URL` là `http://novel-translate-service:31040/novel-translate-service`.
- [ ] **Step 3:** `mvn -q test -Dtest='StartupTest,DeployConfigTest'` → FAIL.
- [ ] **Step 4:** Thêm dependency `com.devToolApplication:core-flowable:${develop-tool-core.version}`, `org.postgresql:postgresql` (runtime), `com.h2database:h2` (test); sửa `application.yml` và `config.env` (bỏ biến `WORKFLOW_AI_TASK_CALLBACK_BASE_URL` không còn ai đọc). `flowable.database-schema-update=${FLOWABLE_DATABASE_SCHEMA_UPDATE:true}`, `flowable.async-executor-activate=true`.
- [ ] **Step 5:** `mvn -q test` → PASS. Commit `feat(workflow): add Flowable behind a flag`.

`core-flowable` phải có sẵn trong Maven local khi chạy test ở máy này: `mvn -q install -DskipTests` trong một bản sao của `develop-tool-core-lib` nếu chưa có. Không sửa repo đó.

---

### Task 2: Giao việc AI: model, phiên nối, thư mục làm việc

**Files:**
- Modify: `modules/agenttask/domain/{AgentRunSpec,AgentTask,SdkRunView}.java`, `infrastructure/persistence/{AgentTaskEntity,AgentTaskMapper}.java`, `api/request/StartAgentTaskRequest.java`, `api/response/AgentTaskResponse.java`, `api/AgentTaskInternalController.java`, `application/{AgentTaskView,AgentTaskReconciler}.java`, `integrations/agentsdk/AgentSdkAdapter.java`
- Test: các test sẵn có tương ứng

**Interfaces:**
- Produces: `AgentRunSpec(agentCode, prompt, outputSchema, requestContext, model, resumeSessionId, workingDirectory)` (giữ thêm constructor 4 tham số cũ, ba trường mới là `null`); `AgentTaskView(..., String sessionId)`; request nội bộ nhận thêm `model`, `resumeSessionId`, `workingDirectory` (đều tuỳ chọn).

- [ ] **Step 1: Test** `AgentSdkAdapterTest`:
  - `sendsModelThreadAndWorkingDirectoryWhenSet`: body có `model`, `threadId` (= `resumeSessionId`), `workingDirectory`;
  - `omitsThemWhenNull`: không có ba khoá đó;
  - `readsSessionIdFromExecutionThreadId`: `result.execution.threadId = "t-1"` → `SdkRunView.sessionId()` là `t-1`.
- [ ] **Step 2: Test** mapper đi một vòng giữ đủ bốn trường mới; reconciler hoàn tất task thì `AgentTaskView.sessionId` có giá trị; controller chuyển ba trường request vào `AgentRunSpec`.
- [ ] **Step 3:** `mvn -q test -Dtest='AgentSdkAdapterTest,AgentTask*Test'` → FAIL.
- [ ] **Step 4:** Cài đặt. `AgentTask.recordSession(String sessionId)` gọi trước `complete`/`fail`.
- [ ] **Step 5:** `mvn -q test` → PASS. Commit `feat(agenttask): pass model, session and working directory to the SDK`.

---

### Task 3: Lời dặn cho AI

**Files:**
- Create: `modules/prompt/**` như File Structure; `src/main/resources/prompts/translation.{common,translate,fix,qa,context,summary,relations,events}.md`
- Modify: `common/security/Permissions.java`
- Test: `modules/prompt/application/PromptCommandServiceTest.java`, `PromptQueryServiceTest.java`, `PromptSeederTest.java`, `api/PromptAdminControllerTest.java`

**Interfaces:**
- Produces:
  - `record PromptText(String key, int version, String text)`
  - `PromptQueryService.latest(List<String> keys): List<PromptText>` — đúng thứ tự `keys`; thiếu khoá nào thì `NotFoundException(AI_AGENT_PROMPT_MISSING)`
  - `PromptQueryService.existingKeys(): Set<String>`
  - `PromptQueryService.get(String key): PromptView(key, version, text, updatedBy, updatedAt, List<PromptRevision> history)`; khoá chưa có → version 0, text rỗng
  - `PromptCommandService.save(String key, String text, int baseVersion, String actor): PromptView`
- API: `GET /v1/admin/workflow-prompts/{key}` (`CAN_READ`), `PUT` cùng đường dẫn `{text, baseVersion}` (`CAN_WRITE_WORKFLOW`); `text` `@NotBlank @Size(max = 20000)`; `actor` lấy từ `RequestContext` của core.

Mỗi lần lưu là một document mới trong `agent_prompts`, unique `(key, version)`.

Nội dung bản đầu lấy từ `/home/user/ai-agent-sdk-service/.agents/skills/`, chép nguyên văn phần tương ứng, bỏ frontmatter:

| File | Lấy từ |
|---|---|
| `common` | `novel-translation/SKILL.md`: "Ngữ cảnh", "Viết", "Xưng hô", "Soát lại" |
| `translate` | cùng file: "Workflow: TRANSLATE" |
| `fix` | cùng file: "Workflow: EDIT" và câu cuối file |
| `qa` | `novel-translation-qa/SKILL.md`, cả thân file |
| `context` | `references/context.md`: đoạn mở đầu, "Context in the task prompt", đoạn mở đầu "The four context steps", mục "CONTEXT"; rồi cả `references/glossary.md` |
| `summary`, `relations` | ba phần mở đầu như trên, rồi mục cùng tên |
| `events` | ba phần mở đầu, mục "EVENTS", rồi "EVENTS: what counts as a fact" của `references/memory.md` |

Câu nào trỏ sang file khác ("đọc `references/context.md`", "See `memory.md`", "in `glossary.md`") thì bỏ hoặc thay bằng "bên dưới".

- [ ] **Step 1: Test**
  - `saveCreatesNextVersion`: đang 2, `save(key, "mới", 2, "lam")` → version 3, lịch sử còn 1 và 2.
  - `saveWithStaleBaseVersionIsConflict`: đang 3, baseVersion 2 → `ConflictException` `AI_AGENT_PROMPT_CONFLICT`; `DuplicateKeyException` khi ghi cũng ra lỗi này.
  - `saveCreatesUnknownKeyFromBaseVersionZero`.
  - `latestKeepsRequestedOrderAndFailsOnMissingKey`.
  - `seederInsertsVersionOneOnlyWhenKeyHasNone`: đủ 8 khoá, text không rỗng; chạy lần hai không ghi.
  - Controller: GET và PUT mỗi cái 401, 403, 200; PUT text rỗng → 400.
- [ ] **Step 2:** `mvn -q test -Dtest='Prompt*Test'` → FAIL.
- [ ] **Step 3:** Cài đặt; `PromptSeeder` là `ApplicationRunner`.
- [ ] **Step 4:** `mvn -q test` → PASS. Commit `feat(prompt): store versioned AI instructions`.

---

### Task 4: Đọc và kiểm sơ đồ

**Files:**
- Create: `domain/model/{FlowGraph,FlowNode,FlowEdge,FlowRules,FlowProblem,BlockSpec,BlockOutcome,DataTag,LocalizedText,PromptRef}.java`, `domain/type/{NodeKind,BlockKind,ProblemCode}.java`, `domain/validation/FlowValidator.java`, `infrastructure/bpmn/FlowXmlParser.java`, `src/test/resources/flows/`, `src/main/resources/flows/translation.chapter.bpmn`
- Test: `domain/validation/FlowValidatorTest.java`, `infrastructure/bpmn/FlowXmlParserTest.java`

**Interfaces:**
- Produces:
  - `record FlowNode(String id, String name, NodeKind kind, String block, String modelRole, Integer retry, Integer maxRounds)`; `record FlowEdge(String id, String source, String target, String when)`; `record FlowGraph(List<FlowNode> nodes, List<FlowEdge> edges)`
  - `enum NodeKind {START, TASK, USER_TASK, BRANCH, ROUNDS, DONE, STOP, END_UNSET, NOTE, UNSUPPORTED}`
  - `record BlockSpec(String key, String service, LocalizedText group, LocalizedText name, LocalizedText description, BlockKind kind, List<DataTag> needs, List<DataTag> gives, List<String> revokes, List<BlockOutcome> outcomes, boolean usesAi, String defaultModelRole, List<PromptRef> prompts, boolean live, Integer maxPerFlow)`; `BlockKind {SERVICE, HUMAN}` ghi ra JSON là `service`, `human`
  - `record FlowRules(Map<String,BlockSpec> blocks, Set<String> roleKeys, List<String> startGives, List<String> endNeeds, Set<String> promptKeys)`
  - `record FlowProblem(ProblemCode code, String elementId, String item)`
  - `FlowValidator.validate(FlowGraph, FlowRules): List<FlowProblem>`
  - `FlowXmlParser.parse(String xml): FlowGraph` — XML hỏng ném `ValidationException(WORKFLOW_INVALID)`

**Nguồn để port:** `/home/user/dev-tool-web/src/app/features/workflow/models/flow-check.ts` (cùng các ca trong `flow-check.spec.ts`) và `/home/user/dev-tool-web/src/app/shared/ui/patterns/bpmn-editor/bpmn-graph.ts`. Giữ nguyên hành vi từng mã lỗi.

Quy tắc đọc XML: DOM của JDK, `disallow-doctype-decl`, tối đa 500 000 ký tự. Phần tử BPMN: `startEvent`, `endEvent`, `task`, `serviceTask`, `userTask`, `exclusiveGateway`, `textAnnotation`, `sequenceFlow`; bỏ qua `dataObject`, `dataObjectReference`, `association`; thứ khác trong `process` và `participant` → `UNSUPPORTED`; start/end có `*EventDefinition` → `UNSUPPORTED`. Thuộc tính mở rộng namespace `urn:devtool:flow`: `block`, `modelRole`, `retry`, `maxRounds`, `when`. Gateway: `block` trống hoặc `branch` → `BRANCH`, `rounds` → `ROUNDS`. End: `done` → `DONE`, `stop` → `STOP`, trống → `END_UNSET`.

Quy tắc kiểm thêm so với web:

| Mã | Khi nào |
|---|---|
| `HUMAN_NOT_SUPPORTED` | khối có `kind = HUMAN` hoặc phần tử `userTask` |
| `TOO_MANY_OF_BLOCK` | số ô cùng khối lớn hơn `maxPerFlow` |
| `INVALID_SETTING` | `retry` ngoài {0,1,3}, `maxRounds` ngoài 1–10 hoặc không phải số, id phần tử trùng hoặc trống |
| `PROMPT_MISSING` | khối đang dùng có khoá lời dặn không nằm trong `promptKeys` (`item` = khoá) |

`translation.chapter.bpmn` = XML của `DEMO_FLOW_XML` trong `/home/user/dev-tool-web/src/app/features/workflow/api/demo/demo-flow.xml.ts`, đổi id process và `bpmnElement` của plane thành `translation.chapter`. Khối thử của test lấy theo `demo-catalog.ts` (đủ 8 khối), thêm `prompts`: translate → common, translate; qa → qa; fix → common, fix; bốn khối ghi nhớ → khoá cùng tên. `fix` có `maxPerFlow = 1`.

- [ ] **Step 1: Test parser**
  - `parsesShippedTranslationFlow`: 13 nút, 13 dây; `rounds` có `maxRounds` 5; dây `f4` có `when` = `pass`.
  - `rejectsDoctype`; `rejectsOversize`; `marksTimerStartAsUnsupported`.
- [ ] **Step 2: Test validator** — port mọi ca của `flow-check.spec.ts`, cộng:
  - `shippedFlowHasNoProblems`;
  - `flowWithoutReviewIsAllowed`: Bắt đầu → translate → Xong không có lỗi nào;
  - mỗi mã mới một ca, `INVALID_SETTING` có cả `maxRounds=0`, `retry=99`, hai dây trùng id.
- [ ] **Step 3:** `mvn -q test -Dtest='FlowXmlParserTest,FlowValidatorTest'` → FAIL.
- [ ] **Step 4:** Cài đặt. Validator quá 400 dòng thì tách lớp phân tích dữ liệu (`NEED_MISSING`, `END_NEED_MISSING`) ra `domain/validation/DataFlowAnalysis`.
- [ ] **Step 5:** `mvn -q test` → PASS. Commit `feat(workflow): parse and check flow diagrams`.

---

### Task 5: Luồng: nháp, phát hành, danh sách khối, API cho web

**Files:**
- Create: `domain/model/{BlockProvider,FlowEngine}.java` và record đi kèm; `domain/type/{WorkflowErrorCode,PrepareAction,AiStatus,RunStatus,EndReason}.java`; `application/{FlowQueryService,FlowCommandService,FlowSeeder}.java`; `infrastructure/persistence/{WorkflowDefinition,WorkflowVersion}{Entity,Repository}.java`; `infrastructure/config/WorkflowProperties.java`; `api/FlowAdminController.java` + request/response; `integrations/noveltranslate/{NovelTranslateFeignClient,NovelTranslateBlockProvider,NovelTranslateConfiguration}.java`; `src/test/resources/contracts/translate/{blocks,prepare-run,prepare-skip,prepare-stop,result,end}.json`
- Modify: `application.yml` (`ai-agent.workflow.*`)
- Test: `FlowCommandServiceTest`, `FlowQueryServiceTest`, `FlowAdminControllerTest`, `NovelTranslateBlockProviderTest`

**Interfaces:**
- Consumes: `FlowXmlParser.parse`, `FlowValidator.validate` (Task 4), `PromptQueryService.existingKeys` (Task 3).
- Produces:

```java
public interface BlockProvider {
    List<BlockSpec> blocks();
    PrepareReply prepare(String runId, String blockKey, PrepareRequest request);
    String result(String runId, String jobId, ResultReport report);   // outcome
    void end(String runId, EndReport report);
}
record PrepareRequest(String nodeId, String blockName, int round, int attempt)
record PrepareReply(PrepareAction action, String jobId, Map<String,Object> data, Map<String,Object> outputSchema,
                    String resumeSessionId, String outcome, String reason)          // RUN | SKIP | STOP
record ResultReport(AiStatus status, Map<String,Object> result, String sessionId,
                    Map<String,Integer> promptVersions, String errorCode, String errorMessage)
record EndReport(RunStatus status, EndReason reason, String nodeId, String blockKey, String blockName)

enum AiStatus {COMPLETED, FAILED, TIMED_OUT}
enum RunStatus {RUNNING, DONE, STOPPED, FAILED}
enum EndReason {COMPLETED, BLOCKED, ROUNDS_EXCEEDED, FLOW_STOP, PROVIDER_STOP, AI_ERROR, AI_TIMEOUT,
                UNUSABLE_RESULT, PROVIDER_UNREACHABLE, ENGINE_ERROR}

record StartRun(String definitionId, String flowKey, int version, String runId,
                String startNodeId,                 // null = từ đầu
                String correlationId)

public interface FlowEngine {
    String deploy(String flowKey, int version, FlowGraph graph);              // process definition id
    void start(StartRun run);
    void resume(String runId);                                                 // không chờ thì không làm gì
    boolean isActive(String runId);
    List<String> deadRunIds();
    void discard(String runId);
}
```

  - `FlowQueryService.published(String key, int version): PublishedFlow(key, version, definitionId, FlowGraph graph, Map<String,BlockSpec> blocksByKey)`; `latestPublished(String key): PublishedFlow`
  - Provider API (translate service sẽ làm ở phần 2), trả `ApiResponse`: `GET /v1/internal/workflow-blocks`; `POST /v1/internal/workflow-runs/{runId}/blocks/{blockKey}/prepare`; `POST .../jobs/{jobId}/result` → `{outcome}`; `POST .../end`. Feign `name = "novel-translate-service"`, `url = ${ai-agent.workflow.providers.novel-translate-service.base-url}`; xác thực dùng mặc định SERVICE của `core-client`.

`WorkflowProperties` (`ai-agent.workflow`): `providers.<service>.{base-url (${NOVEL_TRANSLATE_BASE_URL}), agent-code = novel-translation-flow-agent, working-directory = novel-translate}`, `model-roles.<key>.{model, name.vi, name.en, hint.vi, hint.en}` (chữ chép từ `DEMO_ROLES`), `provider-retry-cycle = R30/PT1M`, `sweep-interval = PT5S` (chỗ dùng ghi `${ai-agent.workflow.sweep-interval:PT5S}`).

API web (đúng hợp đồng giao diện mục 9): `GET /v1/admin/workflow-blocks`, `GET /workflow-model-roles`, `GET /workflows`, `GET /workflows/{key}`, `PUT /workflows/{key}/draft`, `DELETE /workflows/{key}/draft`, `POST /workflows/{key}/publish`. GET dùng `CAN_READ`, còn lại `CAN_WRITE_WORKFLOW`.

Hành vi:
- `FlowSeeder`: chưa có `translation.chapter` thì tạo, tên "Dịch một chương", `startGives ["source"]`, `endNeeds ["translation"]`, bản gốc = file seed, **chưa phát hành**.
- `xml` trả về = nháp nếu có, không thì bản phát hành mới nhất, không có nữa thì bản gốc.
- `revision` tăng mỗi lần lưu nháp, không giảm. Lưu nháp và phát hành với revision cũ → `ConflictException` `AI_AGENT_WORKFLOW_DRAFT_CONFLICT`.
- Phát hành: parse → kiểm → `engine.deploy` → lưu phiên bản (XML, definitionId, khối đang dùng) → tăng `publishedVersion`, xoá nháp. Có lỗi kiểm thì không deploy.
- Câu lỗi tiếng Việt chép từ khoá `workflow.check.problem.*` trong `/home/user/dev-tool-web/src/app/core/i18n/features/workflow.i18n.json`; `{name}` = tên ô, không có thì id. Mã mới: "{name}: khối chờ người duyệt chưa chạy được trong luồng.", "{name}: luồng chỉ được có một khối loại này.", "{name}: số lượt hoặc số lần thử không hợp lệ.", "{name}: chưa có lời dặn “{item}”.".
- Cờ bật: task này tạo `FlowableFlowEngine` tạm, mọi method ném `UnsupportedOperationException`, để service khởi động được; Task 7 viết thật.
- Cờ tắt: bean `DisabledFlowEngine` ném `ExternalServiceException` `AI_AGENT_WORKFLOW_DISABLED` (503).
- Provider không gọi được → `ExternalServiceException` `AI_AGENT_BLOCK_PROVIDER_UNAVAILABLE` (502).

- [ ] **Step 1: Test adapter** dùng các file trong `contracts/translate/`: mỗi file đọc ra đúng record; `end.json`, `result.json` khớp đúng JSON gửi đi. Đây là ví dụ chung phần 2 sẽ chép sang translate service.
- [ ] **Step 2: Test service**: `publishRejectsInvalidDiagramWithoutDeploying`; `publishStoresVersionAndClearsDraft`; `saveDraftWithStaleRevisionConflicts`; `discardFallsBackToSeedWhenNeverPublished`; `publishedKeepsOldVersionAfterNewPublish`; `publishWithDisabledEngineIs503`.
- [ ] **Step 3: Test controller**: mỗi endpoint 401, 403, 2xx; phát hành lỗi → 422, `errorCode` `WORKFLOW_INVALID`, `data.errors[0].field` là id phần tử; preflight `OPTIONS` từ `https://devtool.169.58.153.62.nip.io` được cho qua.
- [ ] **Step 4:** `mvn -q test -Dtest='Flow*ServiceTest,FlowAdminControllerTest,NovelTranslate*Test'` → FAIL.
- [ ] **Step 5:** Cài đặt. Đăng ký `DisabledFlowEngine` bằng `@ConditionalOnProperty(name="workflow.flowable.enabled", havingValue="false", matchIfMissing=true)`.
- [ ] **Step 6:** `mvn -q test` → PASS. Commit `feat(workflow): draft, check and publish flows`.

---

### Task 6: Logic một bước khối

**Files:**
- Create: `domain/type/Route.java`, `domain/execution/{BlockRouting,PromptComposer}.java`, `domain/model/FlowSteps.java`, `application/{BlockStepService,BlockAiRunner}.java`, `infrastructure/persistence/WorkflowRun{Entity,Repository}.java`
- Test: `BlockRoutingTest`, `PromptComposerTest`, `BlockStepServiceTest`

**Interfaces:**
- Consumes: `BlockProvider`, `FlowQueryService.published`, `PromptQueryService.latest`, `AgentTaskCommandService.start`, `AgentTaskQueryService.get`, `JsonCodec`.
- Produces:

```java
public interface FlowSteps {                       // BlockStepService implements
    StepOutcome start(StepContext context);
    StepOutcome deliver(StepContext context, String jobId, String agentTaskId,
                        Map<String,Integer> promptVersions);
    void finish(String runId, RunStatus status, EndReason reason, String nodeId);
}
record StepContext(String runId, String flowKey, int version, String nodeId, int round, int attempt)
record StepOutcome(Route route, String outcome, EndReason failure,           // failure chỉ có khi FAILED
                   String jobId, String agentTaskId, Map<String,Integer> promptVersions)
enum Route {WAIT, NEXT, RETRY, FAILED, BLOCKED, STOP}
BlockRouting.after(String outcome, int attempt, int maxRetry, boolean hasBlockedEdge): Route
PromptComposer.compose(List<String> segments, String schemaJson, String dataJson): String
```

`WorkflowRunEntity` (`workflow_runs`): `runId` (id), `flowKey`, `version`, `businessKey`, `status`, `reason`, `nodeId`, `blockKey`, `blockName`, `waitingTaskId`, `createdAt`, `finishedAt`.

`compose` trả đúng:

```
<đoạn 1>

<đoạn 2>

## Mẫu trả lời
Trả đúng một object JSON theo JSON Schema dưới đây: đúng tên trường, không thêm không bớt.
<schemaJson>

## Dữ liệu
<dataJson>
```

`BlockStepService` gọi provider, đọc luồng và ghi run; phần giao và đọc agent task (lời dặn, model, `JsonCodec`) nằm ở `BlockAiRunner`, để không class nào quá 7 dependency.

Hành vi `start`: gọi `prepare`. `SKIP` → route tính bằng `BlockRouting.after(reply.outcome, …)`; `STOP` → `STOP`; `RUN` → `WAIT` và ghép prompt từ lời dặn mới nhất của khối, model theo `node.modelRole` (trống thì `defaultModelRole`), giao agent task với caller `workflow`, idempotency `wf:{runId}:{nodeId}:{round}:{attempt}`, `callback = null`, `correlationId = runId`, `resumeSessionId` từ reply; ghi `nodeId/blockKey/blockName/waitingTaskId` vào run. `RUN` thiếu `jobId` thì coi outcome là `unusable`. `start` của agent task ném `ExternalServiceException` thì gọi lại một lần cùng khoá để lấy task đã lưu ở trạng thái `FAILED`, không để lỗi nổi lên.

`deliver`: đọc task (không còn → coi là `FAILED`); `COMPLETED` → báo provider và lấy outcome; `FAILED`/`CANCELED` → báo `FAILED`, outcome `unusable`; `TIMED_OUT` → báo `TIMED_OUT`, outcome `unusable`. Outcome không thuộc {outcomes của khối, hoặc `done` nếu khối không có; `blocked`; `unusable`} → `unusable`. Xoá `waitingTaskId`, rồi route = `BlockRouting.after(...)`; `maxRetry` = `node.retry` (trống = 1), `hasBlockedEdge` = ô rẽ nhánh sau nút có dây `blocked`. Route `FAILED` kèm `failure` theo lần này: `FAILED` → `AI_ERROR`, `TIMED_OUT` → `AI_TIMEOUT`, còn lại `UNUSABLE_RESULT`.

`finish`: ghi trạng thái run **trước**, rồi gọi `end`. Run đã kết thúc thì giữ trạng thái cũ và chỉ gọi `end` lại.

Lỗi từ provider mã 4xx (`AppException` status < 500) và `AI_AGENT_PROMPT_MISSING` được ném tiếp nguyên dạng; delegate ở Task 7 đổi thành lỗi nghiệp vụ. Lỗi khác để engine thử lại.

- [ ] **Step 1: Test `BlockRouting`**: `unusable` với `attempt 1, maxRetry 1` → RETRY; `attempt 2, maxRetry 1` → FAILED; `maxRetry 0, attempt 1` → FAILED; `blocked` không có đường → BLOCKED; có đường → NEXT; `pass` → NEXT.
- [ ] **Step 2: Test `PromptComposer`** khớp nguyên chuỗi trên với hai đoạn.
- [ ] **Step 3: Test `BlockStepService`** (mock port):
  - `runSendsLatestPromptsModelAndSession`;
  - `skipAndStopDoNotCallAi`: `SKIP pass` → `NEXT`, `STOP` → `STOP`;
  - `runReplyWithoutJobIdIsRetried`: attempt 1 → `RETRY`, outcome `unusable`;
  - `unknownOutcomeBecomesUnusable` (`"maybe"` → `RETRY`);
  - `failedAndTimedOutTasksAreReported`;
  - `sdkDownStillReturnsTaskToDeliver`;
  - `finishStoresStatusBeforeNotifying`, `finishTwiceKeepsFirstStatus`.
- [ ] **Step 4:** `mvn -q test -Dtest='BlockRoutingTest,PromptComposerTest,BlockStepServiceTest'` → FAIL.
- [ ] **Step 5:** Cài đặt.
- [ ] **Step 6:** `mvn -q test` → PASS. Commit `feat(workflow): run one block through provider and agent`.

---

### Task 7: Đổi sơ đồ thành process Flowable và chạy

**Files:**
- Create: `infrastructure/bpmn/FlowBpmnBuilder.java`, `infrastructure/engine/{FlowableFlowEngine,RunBlockDelegate,DeliverResultDelegate,CheckRoundsDelegate,FinishRunDelegate,FlowVariables}.java`, `domain/execution/StartNodeResolver.java`
- Test: `FlowBpmnBuilderTest`, `FlowEngineTest` (engine thật trên H2, `FlowSteps` giả), `StartNodeResolverTest`

**Interfaces:**
- Consumes: `FlowSteps` (Task 6), `FlowGraph` (Task 4), `FlowEngine` (Task 5).
- Produces: `FlowableFlowEngine implements FlowEngine` (thay bản tạm của Task 5); `StartNodeResolver.resolve(FlowGraph, List<String> startAt): Optional<String>` — bên gọi chỉ gọi khi `startAt` không trống; duyệt theo chiều rộng từ nút Bắt đầu, trả id nút `TASK` đầu tiên có `block` trong `startAt`, không có thì rỗng.

**Hình process.** Key `aiAgent.flow.<flowKey>`; business key = `runId`; một biến gốc `flowData` (`FlowData<FlowVariables>`), `_correlationId`. Delegate gọi bằng `delegateExpression`, id phần tử `<tiền tố>_<id nút>` (tách ở dấu `_` đầu tiên).

```
evtStart → gwStartAt ── startNodeId = N ──▶ taskRunBlock_N        (mặc định: nút sau Bắt đầu)

TASK N:
taskRunBlock_N (async, retry cycle) → gwPrepared_N
    WAIT → evtWaitResult_N (receiveTask) → taskDeliver_N (async, retry cycle) → gwDelivered_N
    NEXT · RETRY · FAILED · BLOCKED → như gwDelivered_N
    STOP → taskFinish_providerStop
gwDelivered_N:  NEXT → gwNext_N · RETRY → taskRunBlock_N · FAILED → taskFinish_failed · BLOCKED → taskFinish_blocked
gwNext_N → nút kế (ô rẽ nhánh hoặc đầu nút đích)
lỗi nghiệp vụ trên taskRunBlock_N, taskDeliver_N (boundaryEvent) → taskFinish_failed

BRANCH B: gwBranch_B, mỗi dây một điều kiện outcome == when
ROUNDS R: taskCheckRounds_R → gwRounds_R (route = retry | over)
DONE/STOP E: taskFinish_E → evtEnd_E
```

`FlowVariables extends BaseVariableData`: `flowKey`, `version`, `startNodeId`, `route`, `outcome`, `nodeId`, `attempt`, `HashMap<String,Integer> visits`, `HashMap<String,Integer> roundsUsed`, `jobId`, `agentTaskId`, `HashMap<String,Integer> promptVersions`, `endReason`.

Đếm: vào một nút `TASK` mới thì `visits[N]++`, `attempt = 1`; vào lại do RETRY thì `attempt++`, giữ `visits[N]`. `round` gửi đi = `visits[N]`. `taskCheckRounds_R`: `roundsUsed[R] < maxRounds` thì tăng và `route = retry`, không thì `over`.

Lý do kết thúc: `DONE` → `DONE/COMPLETED`; `STOP` → `STOPPED` với `ROUNDS_EXCEEDED` nếu tới từ `over`, `BLOCKED` nếu outcome là `blocked`, còn lại `FLOW_STOP`; `blocked` không nối → `STOPPED/BLOCKED`; `providerStop` → `STOPPED/PROVIDER_STOP`; hết lần thử → `FAILED` với `AI_ERROR`, `AI_TIMEOUT` hoặc `UNUSABLE_RESULT` theo lần cuối; lỗi nghiệp vụ → `FAILED/ENGINE_ERROR`.

Delegate chỉ gọi `FlowSteps` rồi chép `route`, `outcome`, `failure` (vào `endReason`), `jobId`, `agentTaskId`, `promptVersions` vào `flowData`. Lỗi nghiệp vụ (`AppException` status < 500) đổi thành `WorkflowException("AI_AGENT_FLOW_STEP_REJECTED", stage, message)`.

`resume`: tìm execution của lượt có activity `evtWaitResult_*` rồi `trigger`; không có thì thôi. `deadRunIds`: business key của các process có dead-letter job. `discard`: xoá process instance.

- [ ] **Step 1: Test `StartNodeResolver`** trên `translation.chapter`: `[fix]` → `fix`; `[context,summary,relations,events]` → `context`; `[approve]` → rỗng.
- [ ] **Step 2: Test builder**: `BpmnModel` của luồng seed không có lỗi khi validate bằng `ProcessValidator` của Flowable; không có `flowable:class`; mọi service task gọi provider là async và có boundary error.
- [ ] **Step 3: Test engine**, mỗi ca khẳng định thứ tự lời gọi `FlowSteps` và `finish`:
  - `passGoesThroughMemoryBlocksAndFinishesDone`;
  - `failThenFixThenPassUsesOneRound`;
  - `sixthFailureStopsWithRoundsExceeded` (5 lần fix rồi `STOPPED/ROUNDS_EXCEEDED`);
  - `blockedWithoutRouteStops` và `blockedRouteIsFollowed`;
  - `unusableRetriesThenFails` (`retry=1` → hai lần `start`, `attempt` 1 rồi 2, cùng `round`);
  - `timedOutLastAttemptFailsWithAiTimeout`;
  - `skipAdvancesWithoutWaiting`, `providerStopEndsStopped`;
  - `startsAtFixAndDoesNotCountARound`;
  - `businessErrorEndsFailed`;
  - `technicalErrorIsRetriedByEngine` (ném một lần, job chạy lại, `provider-retry-cycle=R30/PT1S` trong test);
  - `flowWithoutReviewFinishesDone`;
  - `runningRunKeepsOldDefinitionAfterRedeploy`.
- [ ] **Step 4:** `mvn -q test -Dtest='StartNodeResolverTest,FlowBpmnBuilderTest,FlowEngineTest'` → FAIL.
- [ ] **Step 5:** Cài đặt.
- [ ] **Step 6:** `mvn -q test` → PASS. Commit `feat(workflow): execute flow diagrams on Flowable`.

---

### Task 8: Lượt chạy: API nội bộ và quét định kỳ

**Files:**
- Create: `application/{RunCommandService,RunQueryService,RunSweeper}.java`, `api/RunInternalController.java` + request/response
- Test: `RunCommandServiceTest`, `RunSweeperTest`, `RunInternalControllerTest`

**Interfaces:**
- Consumes: `FlowQueryService.latestPublished`, `StartNodeResolver`, `FlowEngine`, `FlowSteps.finish`, `AgentTaskQueryService.get`, `WorkflowRunRepository`.
- Produces API (translate service gọi ở phần 2), `hasRole('AI_AGENT_SERVICE')`:
  - `POST /v1/internal/workflow-runs` `{workflowKey, runId, businessKey, startAt: [blockKey]}`, header `X-Correlation-Id` tuỳ chọn → 202 `{runId, workflowKey, version, blocks: [{key, name}]}`
  - `GET /v1/internal/workflow-runs/{runId}` → `{runId, status, reason, version, nodeId, blockKey, blockName}`

Lỗi: luồng không có → 404 `AI_AGENT_WORKFLOW_NOT_FOUND`; chưa phát hành → 409 `AI_AGENT_WORKFLOW_NOT_PUBLISHED`; `startAt` không khớp khối nào → 409 `AI_AGENT_WORKFLOW_NO_START_BLOCK`; không có lượt → 404 `AI_AGENT_WORKFLOW_RUN_NOT_FOUND`; cờ tắt → 503.

`start` cùng `runId` lần hai trả lượt đã có (kể cả khi đua: bắt `DuplicateKeyException`). `engine.start` hỏng thì xoá bản ghi run và ném lại.

`RunSweeper` (`@Scheduled(fixedDelayString = "${ai-agent.workflow.sweep-interval}")`, chỉ khi cờ bật):
1. Run `RUNNING` có `waitingTaskId` mà task đã kết thúc hoặc không còn → `engine.resume(runId)`.
2. `engine.deadRunIds()`: run còn `RUNNING` thì `finish(FAILED, PROVIDER_UNREACHABLE)`; `end` lỗi thì ghi log `warn`; rồi `discard`.
3. Run `RUNNING` quá 5 phút mà `!engine.isActive(runId)` → `finish(FAILED, ENGINE_ERROR)`.

Mỗi run xử lý riêng: một run lỗi không chặn run khác.

- [ ] **Step 1: Test command**: `startReturnsBlockListOfPublishedVersion`; `secondStartWithSameRunIdDoesNotStartAgain`; `startAtWithoutMatchingBlockIsConflict`; `engineFailureRemovesRunRecord`.
- [ ] **Step 2: Test sweeper**: `resumesRunWhoseTaskFinished`; `leavesRunningTaskAlone`; `resumesRunPersistedBeforeRestart` (sweeper mới, engine mới trên cùng H2: chạy tiếp tới `DONE`); `deadJobEndsRunAsUnreachable`; `orphanRunIsFailedAfterFiveMinutes`; `oneFailingRunDoesNotStopOthers`.
- [ ] **Step 3: Test controller**: hai endpoint mỗi cái 401, 403, 2xx.
- [ ] **Step 4:** `mvn -q test -Dtest='Run*Test'` → FAIL.
- [ ] **Step 5:** Cài đặt.
- [ ] **Step 6:** `mvn -q test` → PASS. Commit `feat(workflow): start, watch and close runs`.

---

### Task 9: Agent cho lượt chạy theo luồng (`ai-agent-sdk-service`)

**Files:**
- Create: `agent-home/agents/novel-translation-flow-agent/{AGENTS.md,agent.json,agent.toml,codex/agent-runtime.toml,codex/config.toml}`
- Modify: `src/modules/agent-catalog/agentHomePackaging.test.ts`

**Interfaces:**
- Produces: agent code `novel-translation-flow-agent`, provider `codex` và `claude` như agent cũ, `skills: []`, `mcp: ["NovelTranslateMcp"]`. Hai file trong `codex/` chép nguyên từ `novel-translation-agent`.

`AGENTS.md` (nguyên văn):

```markdown
---
name: novel-translation-flow-agent
description: Runs one workflow block for one novel chapter; the task prompt carries the instructions and the data.
required_mcp:
  - NovelTranslateMcp
---

# Novel Translation Flow Agent

Lời dặn, mẫu trả lời và dữ liệu đều nằm trong prompt của task. Làm đúng và chỉ đúng việc trong đó.

- Cần thêm ngữ cảnh truyện thì gọi tool của `NovelTranslateMcp` với `jobId` trong phần dữ liệu.
- Không dùng shell hay file để tìm, đọc hoặc ghi nội dung truyện.
- Trả đúng một object JSON theo mẫu, không thêm lời.
```

- [ ] **Step 1:** Thêm `"novel-translation-flow-agent": []` vào `skillsByAgent` và `["codex"]` vào `providersByAgent`; thêm test `flow agent gets no translation skills`: thư mục `skills` của nó rỗng.
- [ ] **Step 2:** `npm test` → FAIL ở agent chưa có.
- [ ] **Step 3:** Tạo file.
- [ ] **Step 4:** `npm test` và `npm run build` → PASS. Commit `feat(agents): add novel translation flow agent`.

---

### Task 10: Kiểm chung và tài liệu

**Files:**
- Modify: `AGENTS.md` (`ai-agent-mcrs`): phiên bản thật (Spring Boot 4.2.0, core 1.3.0), module `prompt`, `workflow`, `integrations/noveltranslate`
- Create: `docs/design/workflow-engine.md`: bảng endpoint → quyền, hình process ở Task 7, mục "Việc phải làm khi deploy"
- Test: `src/test/java/com/lamld/aiAgent/WorkflowEndToEndTest.java`

- [ ] **Step 1: Test nối đầu cuối** (engine H2, repository thật thay bằng bản trong bộ nhớ, `BlockProvider` và `AgentSdkPort` giả): phát hành luồng seed → `POST` lượt → provider giả cho QA rớt một lần rồi đạt, SDK giả trả `COMPLETED` → lượt `DONE`; prompt giao SDK ở bước dịch chứa lời dặn đã sửa ngay trước đó qua `PromptCommandService.save`.
- [ ] **Step 2:** `mvn -q test` → PASS toàn bộ.
- [ ] **Step 3:** Viết `docs/design/workflow-engine.md`, mục deploy gồm (mỗi việc cần người dùng duyệt):
  1. Kiểm GitHub Packages có `core-flowable` 1.3.0 (build Jenkins).
  2. Tạo database `ai_agent_flowable`; thêm `FLOWABLE_DB_PASSWORD` vào Secret `ai-agent-mcrs-secret`; đổi `WORKFLOW_FLOWABLE_ENABLED=true`.
  3. Keycloak: realm role `AI_AGENT_VIEWER`, `AI_AGENT_ADMIN` (composite); `AI_AGENT_SERVICE` cho service account của translate service; role nội bộ của translate service cho `ai-agent-mcrs`; audience `ai-agent-mcrs` cho token của web.
  4. Mongo của SDK service, collection `ai_agents`: thêm `{code: "novel-translation-flow-agent", name: "Novel Translation Flow Agent", provider: "codex", enabled: true}`.
- [ ] **Step 4:** Đi qua checklist dưới. Commit `docs(workflow): describe the engine and deploy steps`.

## Đối chiếu checklist review (be-code-structure-rules mục 12, be-flowable-rules mục 14)

- [ ] Pom chỉ thêm `core-flowable`, driver PostgreSQL, H2 cho test; không ghim version thư viện mà parent đã quản lý
- [ ] Trả `ApiResponse` của core; lỗi qua exception chuẩn; mã lỗi ở `WorkflowErrorCode`
- [ ] Class đúng tầng; không trả `Entity`; `workflow` chỉ gọi `agenttask` và `prompt` qua service `application`
- [ ] Method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số (quá thì gom `record`; `FlowEngine.start` gom thành `record StartRun`), ≤ 7 dependency
- [ ] Trạng thái là `enum`, dữ liệu là `record`; thời điểm là `Instant`
- [ ] Không `ObjectMapper` trong `modules/`; không log nội dung truyện, prompt, secret
- [ ] Một cờ bật tắt; DB Flowable riêng; một biến gốc `flowData`, không chứa nội dung truyện
- [ ] Delegate kế thừa `AbstractWorkflowDelegate`, chỉ gọi `FlowSteps`; boundary error trên task gọi ngoài
- [ ] Có test engine, test delegate, test quy tắc BPMN

Hai chỗ cố ý khác rule: retry `R30/PT1M` cho lời gọi provider (spec mục 7); không đặt timer trên bước chờ AI, vì agent task đã có hạn và `RunSweeper` đọc trạng thái thật.
