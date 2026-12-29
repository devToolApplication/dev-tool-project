# AI Task Designer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Màn thiết kế flow theo kiểu BPMN gốc, chỉ thêm khối AI Task có model thật và prompt có biến; workflow dùng được cho nhiều service.

**Architecture:** SDK trả danh sách model; translate service khai báo biến prompt trong danh mục khối; mcrs ghép prompt, lưu `provider` + `model`, đếm lượt theo gateway và gọi đúng service sở hữu flow; web thay bảng thuộc tính tự làm bằng `bpmn-js-properties-panel`.

**Tech Stack:** Node 22 + TypeScript (SDK, translate), Java 21 + Spring Boot + Flowable (mcrs), Angular 22 + bpmn-js 18.33.1 (web).

**Spec:** `docs/superpowers/specs/2026-12-29-ai-task-designer-design.md`

## Global Constraints

- Nhánh ở mỗi repo service: `feature/20261229_ai_task_designer`, cắt từ `master` mới nhất. Không push `master`, không deploy, không đổi cụm.
- Không đổi `FlowVariables.serialVersionUID`; chỉ thêm trường. Lượt đang chạy trên flow bản 1 và 2 phải chạy tiếp được.
- Mọi bước tương thích với bước sau chưa lên. Thứ tự: SDK → translate → mcrs → web.
- Không cho nhập class, biểu thức hay script tự do chạy trên máy chủ.
- FE: chỉ dùng `app-*`, trừ bảng thuộc tính của màn thiết kế (ngoại lệ đã duyệt). Thư viện ngoài chỉ import trong `shared/ui/patterns/bpmn-editor/`. Mọi chữ qua i18n (vi, en).
- BE Java: chỉ `integrations/` import thư viện ngoài; DTO là `record`; method ≤ 40 dòng, class ≤ 400 dòng.
- Commit kết thúc bằng hai dòng ghi công của phiên; không ghi tên model ở chỗ khác.
- Chưa làm trong kế hoạch này: event "AI Quota Refresh" (thuộc spec hai tầng chấm, chưa duyệt). Chỉ thêm `provider` vào lượt đang chờ (Task 4 và 5).

## Review Focus

1. Nội dung truyện chứa `{{segments}}` phải giữ nguyên trong prompt, không bị thay. (test ở Task 3)
2. Flow cũ mở ra rồi Lưu mà không sửa gì: XML giữ `dt:modelRole`, không tự thêm `dt:model`. (Task 8)
3. SDK không trả được danh sách model: khối vẫn mở được, giữ model đang chọn, không xoá. (Task 8)
4. Vòng lặp có điều kiện `round != 3` hoặc dây quay lại là dây mặc định: phải bị chặn phát hành. (Task 6)
5. Service khác gọi xem hoặc khởi chạy lượt của flow không thuộc nó: nhận 404. (Task 7)

---

## Phần A — Máy chủ

### Task 1: SDK trả danh sách model

**Repo/package:** `ai-agent-sdk-service`, `src/modules/ai-task`, `src/modules/provider-account`, `src/config/properties`.

**Files:**
- Create: `src/modules/ai-task/modelCatalog.ts`, `modelCatalog.test.ts`
- Modify: `src/modules/ai-task/aiTask.routes.ts`, `aiTask.routes.test.ts`, `src/modules/openapi/openapi.tsoa.ts`, `src/main.ts`, `cicd/k8s/config.env`

**Interfaces:**
- Produces: `GET /v1/ai/tasks/models?agentCode=<code>` (cùng quyền với `POST runs`) trả `{ models: { provider: "codex"|"claude"|"agy", model: string }[], aliases: Record<string,string> }`.
- `buildModelCatalog(input: { providers: AgentProvider[]; activeProviders: ReadonlySet<AgentProvider>; codexModels: string[]; codexAliases: Readonly<Record<string,string>>; claudeModel?: string; agyModel: string }): ModelCatalog`

- [ ] **Step 1: Test hỏng**

```ts
test("lists configured models of the agent's providers that have an active account", () => {
  const catalog = buildModelCatalog({
    providers: ["codex", "claude"], activeProviders: new Set(["codex"]),
    codexModels: ["gpt-6-luna"], codexAliases: { "translate-model": "gpt-6-luna", "review-translate-model": "gpt-6.1-terra" },
    claudeModel: "claude-sonnet-5", agyModel: "gemini-4-hydrogen-low" });
  assert.deepEqual(catalog.models, [
    { provider: "codex", model: "gpt-6-luna" }, { provider: "codex", model: "gpt-6.1-terra" }]);
  assert.equal(catalog.aliases["translate-model"], "gpt-6-luna");
});
```
Route test: agentCode lạ → 404; không token → 401; JSON trả về không chứa khoá `secret`, `token`, `email`.

- [ ] **Step 2:** `npm test` → FAIL (`buildModelCatalog` chưa có).
- [ ] **Step 3:** Viết `modelCatalog.ts` (gộp, bỏ trùng, bỏ giá trị mặc định giả `DEFAULT_CODEX_MODEL_VALUE`), thêm route và khai báo OpenAPI. "Active" = có ít nhất một tài khoản bật của nhà cung cấp đó, hỏi qua `accountPool`.
- [ ] **Step 4:** `npm test && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat: list the models an agent can run`.

### Task 2: Translate service khai báo biến và dữ liệu mẫu

**Repo/package:** `novel-translate-service`, `src/modules/workflow-provider/domain`.

**Files:**
- Modify: `domain/blocks.ts`, `domain/blocks.test.ts`, `domain/contract.ts`

**Interfaces:**
- Produces: mỗi khối trong `GET /v1/internal/workflow-blocks` có thêm `variables: { key: string; label: { vi: string; en: string } }[]` và `sample: Record<string, unknown>`.
- Khoá biến = đúng tên trường của `data` trong `stageContent.build` (ví dụ `segments`, `title`, `sourceLanguage`, `targetLanguage`, `translation`, `issues`, `notes`, `relations`, `addressRules`), cộng `schema`. Danh sách lấy từ code, không lấy theo ví dụ trong spec nếu khác tên.

- [ ] **Step 1: Test hỏng**

```ts
test("every AI block declares variables that cover its sample data", () => {
  for (const block of blockCatalogue(false).filter((item) => item.usesAi)) {
    const keys = new Set(block.variables.map((v) => v.key));
    assert.ok(keys.has("schema") && keys.has("segments"), block.key);
    for (const field of Object.keys(block.sample)) assert.ok(keys.has(field), `${block.key}.${field}`);
  }
});
```
Thêm test ở `blockStepService.test.ts`: với mỗi khối AI, mọi khoá của `reply.data` do `prepare` trả đều nằm trong `variables`.

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Thêm `variables`, `sample` (dữ liệu bịa ngắn, không lấy chương thật) và cập nhật `blockDefinitionSchema`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5:** Commit `feat: declare prompt variables per workflow block`.

### Task 3: mcrs ghép prompt có biến, kiểm tra và xem trước

**Repo/package:** `ai-agent-mcrs`: `modules/workflow/{domain,application,api}`, `modules/prompt/{domain,application}`, `integrations/noveltranslate`.

**Files:**
- Modify: `domain/execution/PromptComposer.java`, `domain/model/BlockSpec.java`, `application/BlockAiRunner.java`, `integrations/noveltranslate/TranslateBlockDto.java`, `modules/prompt/application/PromptCommandService.java`, `modules/prompt/domain/PromptErrorCode.java`, `modules/workflow/api/FlowAdminController.java`
- Create: `modules/workflow/domain/model/PromptVariable.java`, `modules/prompt/domain/PromptVariableCatalog.java` (port), `modules/workflow/application/BlockPromptVariables.java` (cài port), `modules/workflow/application/PromptPreviewService.java`, `api/request/PromptPreviewRequest.java`, `api/response/PromptPreviewResponse.java`
- Test: `PromptComposerTest`, `PromptCommandServiceTest`, `PromptPreviewServiceTest`, `FlowAdminControllerTest`

**Interfaces:**
- `record PromptVariable(String key, LocalizedText label)`; `BlockSpec` thêm `List<PromptVariable> variables, Map<String,Object> sample` (thiếu từ provider → rỗng).
- `PromptComposer.compose(List<String> segments, String schemaJson, Map<String,Object> data, Set<String> declared, Function<Object,String> toJson): String`
- `interface PromptVariableCatalog { Set<String> variablesFor(String promptKey); }`
- `POST /v1/admin/workflow-blocks/{blockKey}/prompt-preview` body `{ "drafts": { "<promptKey>": "<text>" } }` → `{ "prompt": "..." }`, quyền `CAN_WRITE_WORKFLOW`.
- Lỗi mới `PromptErrorCode.PROMPT_UNKNOWN_VARIABLE` (400), message chứa tên biến.

- [ ] **Step 1: Test hỏng**

```java
@Test void withoutVariablesOutputIsUnchanged() {
    String out = PromptComposer.compose(List.of("A", "B"), "{S}", Map.of("title", "T"), Set.of("title"), v -> "{D}");
    assertThat(out).isEqualTo("A\n\nB\n\n## Mẫu trả lời\nTrả đúng một object JSON theo JSON Schema dưới đây:"
            + " đúng tên trường, không thêm không bớt.\n{S}\n\n## Dữ liệu\n{D}");
}
@Test void replacesOnceAndNeverRescansInsertedText() {
    String out = PromptComposer.compose(List.of("X {{title}} Y {{notes}} {{schema}}"), "{S}",
            Map.of("title", "{{notes}}"), Set.of("title", "notes"), v -> "{}");
    assertThat(out).isEqualTo("X {{notes}} Y (không có) {S}");
}
```
Thêm: biến không khai báo giữ nguyên chữ; danh sách chèn dạng JSON; trường đã đặt không lặp lại ở "## Dữ liệu"; lưu prompt có `{{khong_co}}` → `PROMPT_UNKNOWN_VARIABLE`; text không có `{{` thì lưu được cả khi provider chết; preview không gọi `AgentTaskCommandService`.

- [ ] **Step 2:** `mvn test` → FAIL.
- [ ] **Step 3:** Thay biến bằng một lượt `Matcher.appendReplacement` với mẫu `\{\{([A-Za-z][A-Za-z0-9]*)\}\}` và `Matcher.quoteReplacement`. Bỏ mục "## Dữ liệu" khi không còn trường nào.
- [ ] **Step 4:** `mvn test` → PASS.
- [ ] **Step 5:** Commit `feat: prompt variables with validation and preview`.

### Task 4: mcrs lưu và gửi `provider` + `model`

**Repo/package:** `ai-agent-mcrs`: `modules/workflow`, `modules/agenttask/domain`, `integrations/agentsdk`.

**Files:**
- Modify: `domain/model/FlowNode.java`, `infrastructure/bpmn/FlowXmlParser.java`, `domain/validation/FlowValidator.java`, `application/{BlockAiRunner,BlockStepService,WaitLifecycleService}.java`, `AgentRunSpec`, `integrations/agentsdk/{AgentSdkFeignClient,AgentSdkAdapter}.java`, `infrastructure/persistence/WorkflowRunEntity.java`, `api/response/WaitingModelResponse.java`, `FlowAdminController.java`
- Create: `modules/workflow/domain/model/ModelCatalog.java`, `ModelCatalogPort.java`

**Interfaces:**
- XML: `dt:provider`, `dt:model` trên AI Task. `FlowNode` thêm `String provider, String model`.
- `AgentRunSpec` thêm `String provider` (null = mặc định của agent); body gửi SDK thêm `provider` khi khác null.
- `interface ModelCatalogPort { ModelCatalog models(String agentCode); }`, `record ModelCatalog(List<Option> models, Map<String,String> aliases)`.
- `GET /v1/admin/workflow-blocks/{blockKey}/models` → `ModelCatalog`.
- `waiting-models` trả thêm `provider` (có thể null).

- [ ] **Step 1: Test hỏng** — `FlowXmlParserTest`: đọc đủ `dt:provider`, `dt:model`. `FlowValidatorTest`: có một trong hai → `INVALID_SETTING`. `BlockStepServiceTest`: node có model mới → spec mang đúng cặp đó; node chỉ có `modelRole` → giữ hành vi cũ, `provider == null`; lượt park lưu `waitingProvider`. `AgentSdkAdapterTest`: body có/không có `provider`. Controller: 401/403/2xx.
- [ ] **Step 2:** `mvn test` → FAIL.
- [ ] **Step 3:** Cài đặt; model trên node thắng `modelRole`.
- [ ] **Step 4:** `mvn test` → PASS.
- [ ] **Step 5:** Commit `feat: run an AI task on the chosen provider and model`.

### Task 5: SDK đánh thức theo `provider` của lượt chờ

**Repo/package:** `ai-agent-sdk-service`, `src/modules/waiting-model`.

**Files:** Modify `waitingModelWakeRunner.ts`, `infrastructure/mcrsWaitingModelsClient.ts`, hai file test tương ứng.

**Interfaces:** `WaitingModel = { model: string; agentCode: string; provider?: WaitingAgentProvider }`.

- [ ] **Step 1: Test hỏng** — lượt `{provider:"claude"}` của agent mặc định `codex` chỉ hỏi tài khoản `claude`; không có `provider` thì hỏi theo agent như cũ; mcrs cũ (không trả `provider`) vẫn đọc được.
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Cài đặt.
- [ ] **Step 4:** `npm test && npm run lint` → PASS.
- [ ] **Step 5:** Commit `fix: check the waiting run's own provider`.

### Task 6: mcrs đếm lượt theo gateway và phần tử BPMN chuẩn

**Repo/package:** `ai-agent-mcrs`: `modules/workflow/{domain,infrastructure}`.

**Files:**
- Create: `domain/execution/BackEdges.java`, `BackEdgesTest`
- Modify: `domain/validation/FlowLoopValidator.java`, `infrastructure/bpmn/{FlowBpmnAssembler,FlowXmlParser}.java`, `infrastructure/engine/{EvaluateBranchDelegate,FlowVariables}.java`

**Interfaces:**
- `BackEdges.of(FlowGraph): Set<String>` — id dây quay lại, tính bằng DFS từ start theo thứ tự dây.
- `FlowVariables` thêm `HashMap<String,Integer> gatewayRounds`.
- Assembler gắn field `backEdge:<edgeId>` và `gatewayId` cho gateway rẽ nhánh.

Quy tắc:
- Gateway có dây quay lại: `round` = `gatewayRounds[id]`; đi theo dây quay lại thì tăng 1.
- Gateway không có dây quay lại: `round` như hiện nay (tổng `roundsUsed`).
- Vòng lặp hợp lệ khi dây quay lại không phải dây mặc định, biểu thức sai với mọi `round` từ 10 đến 50 và mọi `result` có thể, và gateway có đường thoát.

- [ ] **Step 1: Test hỏng** — `round < 5` hợp lệ; `round != 3`, `result == 'fail'`, dây quay lại là mặc định → `LOOP_WITHOUT_LIMIT`; vòng lặp kiểu khối `rounds` cũ vẫn hợp lệ. Engine test: flow `round < 2` chạy bước lặp đúng 3 lần rồi thoát; hai gateway đếm độc lập; `FlowVariables` tuần tự hoá từ bản cũ đọc được với `gatewayRounds` rỗng. Parser: signal catch không có `dt:block` → `WAIT`; end không có `dt:block` → `END_UNSET`.
- [ ] **Step 2:** `mvn test` → FAIL.
- [ ] **Step 3:** Cài đặt.
- [ ] **Step 4:** `mvn test` → PASS.
- [ ] **Step 5:** Commit `feat: count loop rounds per gateway`.

### Task 7: mcrs cho nhiều service dùng chung workflow, và danh sách hàm

**Repo/package:** `ai-agent-mcrs`: `integrations/blockprovider` (đổi tên từ `noveltranslate`), `modules/workflow`.

**Files:**
- Create: `domain/model/BlockProviderRegistry.java`, `integrations/blockprovider/{HttpBlockProviderRegistry,HttpBlockProvider,BlockProviderFeignClient,BlockDto}.java`
- Modify: `BlockStepService`, `FlowQueryService`, `FlowCommandService`, `WaitLifecycleService`, `RunCommandService`, `RunQueryService`, `RunInternalController`, `FlowAdminController`, `FlowSeeder`, `WorkflowDefinitionEntity`, `WorkflowProperties`
- Delete: bốn lớp `NovelTranslate*`, `ResultOutcome`, `TranslateBlockDto` sau khi chuyển.

**Interfaces:**
- `interface BlockProviderRegistry { BlockProvider forService(String service); }` — service không cấu hình → `BLOCK_PROVIDER_UNAVAILABLE`.
- `WorkflowDefinitionEntity.service`; `getService()` trả `"novel-translate-service"` khi null.
- `GET /v1/admin/workflow-blocks?service=<name>` (không truyền → `novel-translate-service`, web cũ chạy như trước).
- `GET /v1/admin/workflow-functions` → `[]`.
- `FlowDetailResponse` thêm `service`; web tải khối theo service đó (Task 8).
- Khởi chạy, xem, resume, cancel-wait: người gọi phải là service sở hữu flow (xác định người gọi giống `AgentTaskInternalController`), sai → 404. `waiting-models` và `wake` giữ nguyên (SDK gọi).

- [ ] **Step 1: Test hỏng** — với hai provider giả `novel-translate-service` và `demo-service`: `prepare/result/waiting/end` của mỗi flow đi đúng provider; `demo-service` chết không ảnh hưởng flow dịch; phát hành flow dịch chứa khối của demo → `UNKNOWN_BLOCK`; `demo-service` gọi xem lượt của flow dịch → 404; flow cũ không có `service` chạy như trước. Adapter test: request mang service token (cùng interceptor với client hiện tại).
- [ ] **Step 2:** `mvn test` → FAIL.
- [ ] **Step 3:** Dựng client cho từng mục `providers` bằng `FeignClientBuilder` để giữ interceptor và log của core. Không tạo HTTP client tự viết.
- [ ] **Step 4:** `mvn test` → PASS, gồm ArchUnit.
- [ ] **Step 5:** Commit `refactor: route workflow calls to the owning service`.

## Phần B — Web (`dev-tool-web`)

### Task 8: Thử thư viện, rồi bảng thuộc tính và AI Task

**Package:** `src/app/shared/ui/patterns/bpmn-editor`, `src/app/features/workflow`.

**Files:**
- Modify: `bpmn-editor.{adapter,component}.ts/.html/.css`, `bpmn-editor.models.ts`, `dt-moddle.ts`, `bpmn-graph.ts`, `package.json`, `src/assets` i18n vi/en, `features/workflow/api/*`, `models/workflow.dto.ts`
- Create: `bpmn-editor/properties/{ai-task.provider.ts,sequence-flow.provider.ts,end-event.provider.ts,service-task.provider.ts,filter-groups.provider.ts}` và spec

**Interfaces:**
- `dt-moddle`: thêm `provider`, `model`.
- Component thêm input `panel: BpmnPanelContext` (`blocks`, `modelsByBlock`, `functions`, nhãn đã dịch) và output `promptRequested({ nodeId, promptKey })`, `blockChosen(blockKey)`.
- `FlowNode`, `FlowNodePatch` thêm `provider`, `model`.

- [ ] **Step 1 (spike, có điểm dừng):** `npm install bpmn-js-properties-panel @bpmn-io/properties-panel`, gắn bảng General vào khung hiện có, `npm run build-prod`. Không build được hoặc lỗi với bpmn-js 18.33.1 → **dừng, báo người dùng** (cách B trong spec), không tự đổi hướng.
- [ ] **Step 2: Test hỏng** (adapter spec, chạy với bpmn-js thật):
  - palette gốc hiển thị, có thêm đúng một mục "AI Task";
  - nhóm AI có dòng "Cần gì, cho ra gì" lấy từ `needs`, `gives` của khối; khối và model tải theo `service` của flow;
  - chọn AI Task → thấy nhóm AI và nhóm Lời dặn; Service Task thường → General, Documentation, Implementation; không có nhóm Camunda;
  - chọn model ghi `dt:provider` + `dt:model` và xoá `dt:modelRole`;
  - mở XML cũ rồi `exportXml()` không đổi gì: còn `dt:modelRole`, không có `dt:model`;
  - `modelsByBlock` rỗng: ô model vẫn hiện giá trị đang lưu;
  - khối `rounds` cũ vẫn sửa được `dt:maxRounds`; dây ra khỏi gateway vẫn sửa được điều kiện, thứ tự, mặc định; End event chọn được "xong / dừng, báo người".
- [ ] **Step 3:** `npm run test` → FAIL.
- [ ] **Step 4:** Cài đặt. AI Task là `bpmn:serviceTask` có `dt:block` và biểu tượng "AI". Phần tử chờ: kéo Signal catch event và Error boundary event từ công cụ BPMN.
- [ ] **Step 5:** `npm run test && npm run lint` → PASS. Commit `feat(workflow): bpmn properties panel with AI task`.

### Task 9: Ngăn prompt, gỡ bảng cũ, kiểm tra responsive

**Package:** `features/workflow/{components,pages/flow-editor,models}`.

**Files:**
- Create: `components/prompt-drawer/*` và spec
- Modify: `flow-editor.page.*`, `models/flow-check.ts`, `flow-routes.ts`, API service và demo
- Delete: `wf-block-palette`, `wf-node-panel`, `wf-edge-panel` và spec của chúng, sau khi Task 8 phủ đủ

**Interfaces:**
- Consumes: `promptRequested`, API preview (Task 3), `workflow-blocks/{key}/models` (Task 4).

Ngăn prompt (`app-drawer`): ô soạn, danh sách biến bấm để chèn (đánh dấu biến đã đặt), các bản trước, "Xem toàn bộ", cảnh báo khi prompt dùng cho nhiều việc, Lưu gửi `baseVersion`.

- [ ] **Step 1: Test hỏng** — bấm biến chèn đúng `{{segments}}` tại con trỏ; lỗi biến lạ hiện tên biến và giữ nguyên chữ đang soạn; 409 hiện thông báo tải lại, không mất chữ; prompt `translation.common` có cảnh báo; đóng ngăn khi đang sửa dở thì hỏi lại. `flow-check`: cảnh báo vòng lặp theo quy tắc Task 6.
- [ ] **Step 2:** `npm run test` → FAIL.
- [ ] **Step 3:** Cài đặt; ở màn hẹp bảng thuộc tính nằm trong `app-drawer`, không cuộn ngang ở 360 px.
- [ ] **Step 4:** `npm run test && npm run lint && npm run build-prod` → PASS. Chụp ảnh bản demo ở 1440 và 390 px, không gọi API thật.
- [ ] **Step 5:** Commit `feat(workflow): edit prompts inside the AI task`.

---

## Đối chiếu checklist review (mục 12 quy tắc BE, mục 16 quy tắc FE)

| Mục | Task |
|---|---|
| Class đúng tầng, không import ngược chiều (prompt dùng port, không gọi workflow) | 3, 4, 7 |
| Chỉ `integrations/` dùng Feign; không tự tạo HTTP client | 4, 7 |
| Lỗi qua exception chuẩn + `ErrorCode` riêng; DTO `record`; mapping viết tay | 3, 4, 7 |
| Test 401/403/2xx cho endpoint mới | 1, 3, 4, 7 |
| Thư viện FE chỉ import trong component bọc; chỉ dùng `app-*` (trừ bảng thuộc tính) | 8, 9 |
| i18n, responsive, a11y, `.spec.ts` cho service và component | 8, 9 |

## Triển khai (cần duyệt riêng)

SDK → translate → mcrs → web. Trước khi deploy mcrs: kiểm tra Keycloak để `novel-translate-service` gọi được và được nhận ra là chủ flow.
