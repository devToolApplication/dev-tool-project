# Màn "Token đã dùng" Implementation Plan

## Trạng thái (theo codex-orchestrator)

| Phase | Task | AC | Bước | Commit test đỏ | Commit xanh | Codex session |
|---|---|---|---|---|---|---|
| Test case (chung) | – | AC-01..09 | xong, đã review | – | – | 01a2d0de-d693-7fc2-b9af-2ebd1c405f6f |
| P1 sdk | 1–3 | 01–06 | xong, đã review | 130825c, 3deb370 | b87ec10 | 01a2d0f0-b977-7f53-9d6b-3867f194da27 |
| P2 mcrs | 4–5 | 01, 07 | xong, đã review | 061659e | e4778f2 | 01a2d120-226e-7bb0-880f-62761d91d5cb |
| P3 web | 6–9 | 08, 09 | xong, đã review (chụp màn hình dữ liệu giả; bỏ Taste theo người dùng) | bc3d192a | 9fe7980a | 01a2d133-bb9d-7e03-a34c-7a53e2377762 |
| E2E, nghiệm thu, deploy | 10 | 01..09 | E2E trước merge: 02,03,05,06,07,08 pass; 01,04 pass một phần; 09 chưa chạy (bằng chứng run-2). Đã merge, deploy (sdk #181, mcrs #216, web #159), E2E chỉ đọc 3/3 pass, số theo ngày khớp Mongo (bằng chứng run-3-deployed). Còn: nạp bù DB thật (hỏi trước, nên trước 27/01) | (E2E-08) xem web | web 7e35873e | 01a2d1e2-9a7a-7080-a476-d0e96f2ce79a |

Codex chạy trong container cloud (người dùng đồng ý 01/01, thay cho máy người dùng).

Trong mỗi phase: Codex viết test đỏ (commit `test:`), Claude chạy và kiểm; Codex code cho xanh, Claude chạy lại, so diff test, review. Script E2E ở `e2e/token-usage/`, bằng chứng ở `docs/superpowers/evidence/token-usage/`. Bước `Commit` trong các task do Claude làm sau khi qua cổng.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xem token AI theo ngày, theo model và trên từng ô AI task của sơ đồ BPMN.

**Architecture:** `ai-agent-mcrs` gửi `usageContext` kèm mỗi task của flow; `ai-agent-sdk-service` lưu vào `ai_task_runs` và gộp trực tiếp khi màn gọi API. `dev-tool-web` vẽ màn trong feature `ai-agent`, dùng lại `app-bpmn-editor` ở chế độ chỉ đọc.

**Tech Stack:** Node/TypeScript + MongoDB driver (sdk), Java 21 + Spring Boot (mcrs), Angular + Vitest (web).

**Spec:** `docs/superpowers/specs/2027-01-01-token-usage-screen-design.md`. Mockup: `docs/superpowers/mockups/token-usage.html`.

## Global Constraints

- Nhánh `feature/20270101_token_usage_screen` trong từng repo, cắt từ `origin/master` mới nhất. Không code trên `master`.
- Đọc trước: `docs/standards/rules/` — `backend-nodejs-coding-rules.md`, `be-code-structure-rules.md`, `fe-code-structure-rules.md`, `be-keycloak-authorization-rules.md`; và `CLAUDE.md` của repo đang sửa.
- `usageContext` không được đi vào prompt; không đổi cách chạy task.
- API token: quyền `AI_SDK_ADMIN`. Route web: `AI_SDK_ACCOUNT_MANAGE`. Sơ đồ: `AI_AGENT_VIEWER` ở BE, `AI_AGENT_READ` ở web.
- Khoảng ngày theo `Asia/Ho_Chi_Minh`, tính cả hai đầu, mặc định 7 ngày, tối đa 90 ngày.
- Web: chỉ dùng shared component, i18n `vi` và `en`, mobile-first, sáng và tối; không thêm thư viện.
- Không merge, deploy, chạy script nạp bù trên DB thật khi chưa hỏi người dùng. Deploy: sdk → mcrs → web.

## Review Focus

1. Run lúc 23:30 và 00:30 giờ Việt Nam phải rơi vào hai ngày khác nhau (Task 2).
2. Run có `usage` nhưng thiếu `cachedInputTokens`, `provider` hoặc `model` không được làm hỏng tổng (Task 2).
3. Đổi bộ lọc liên tiếp: phản hồi cũ về muộn không được ghi đè phản hồi mới (Task 6).
4. Người không có quyền xem sơ đồ, hoặc sơ đồ tải lỗi, vẫn dùng được phần còn lại (Task 9).
5. Flow chưa chạy lần nào, hoặc node chỉ có ở bản cũ, không được hiện số sai hay chia cho 0 (Task 9).

---

## Hợp đồng dùng chung

```ts
type UsageContext = { flowKey: string; runId: string; stepKey: string; stepName: string; round: number };

type TokenCounts = { newInput: number; cachedInput: number; output: number };
type TokenUsageReport = {
  days: ({ date: string /* yyyy-MM-dd */; tasks: number } & TokenCounts)[];   // tăng dần, đủ mọi ngày
  models: ({ model: string; provider: string; tasks: number } & TokenCounts)[]; // giảm dần theo tổng
  steps: ({ flowKey: string; stepKey: string; stepName: string; calls: number; reruns: number } & TokenCounts)[];
  providers: string[];
  modelOptions: string[];
  dataFrom: string | null;
};
```

Tổng token = `newInput + cachedInput + output`.

---

### Task 1: sdk lưu `usageContext`

**Package:** `src/modules/ai-task` (repo `ai-agent-sdk-service`)

**Files:**
- Modify: `aiTask.schemas.ts` (`executeAiTaskSchema`), `aiTaskTypes.ts` (`AiTaskExecuteInput`), `aiTaskRunRepository.ts` (`AiTaskRunCreate`), file chứa `toAiTaskRunCreate`, `modules/openapi/openapi.models.ts`
- Test: `aiTask.schemas.test.ts`, `aiTaskService.test.ts`, `mongoAiTaskRunRepository.test.ts`

**Interfaces — Produces:** document `ai_task_runs.usageContext: UsageContext` (trường cấp cao nhất, vắng khi không gửi).

- [ ] Test: schema nhận `usageContext` đủ 5 trường; từ chối thiếu `flowKey`, `round: 0`, chuỗi rỗng, khoá lạ; request cũ không có trường vẫn qua.
- [ ] Test: `startTask` với `usageContext` → repository nhận `usageContext` bằng giá trị gửi; prompt đưa cho runtime **bằng đúng** prompt khi không gửi; không tạo file request context.
- [ ] Chạy `npm test` — hai nhóm test mới FAIL.
- [ ] Cài đặt: `usageContext: z.object({...}).strict().optional()`, chuỗi `min(1).max(200)`, `round` số nguyên ≥ 1; `toAiTaskRunCreate` chép sang trường cấp cao nhất.
- [ ] `npm test && npm run typecheck && npm run lint && npm run arch:check` PASS. Commit `feat(ai-task): store the usage context of a run`.

### Task 2: sdk API `GET /v1/admin/token-usage`

**Package:** `src/modules/token-usage/{api,application,domain,infrastructure/persistence}`

**Files:**
- Create: `api/tokenUsage.routes.ts`, `api/request/tokenUsageRequest.ts`, `application/tokenUsageQueryService.ts`, `application/command/tokenUsageCriteria.ts`, `domain/model/tokenUsage.ts`, `domain/policy/tokenUsagePolicy.ts`, `infrastructure/persistence/mongoTokenUsageRepository.ts`
- Modify: `src/app.ts` (mount), `src/main.ts` (lắp repository trên `config.aiAgent.taskRunCollectionName`), `common/security/Permissions.ts` (`CAN_VIEW_TOKEN_USAGE = anyRole("AI_SDK_ADMIN")`), `common/error/AiAgentSdkErrorCode.ts` (`TOKEN_USAGE_RANGE_INVALID`, 400)
- Test: cạnh từng file; `api/tokenUsage.routes.test.ts`

**Interfaces — Produces:**
- `TokenUsageCriteria { from: string; to: string; provider?: AgentProvider; model?: string }`
- `TokenUsageRepository { read(criteria: TokenUsageCriteria): Promise<RawTokenUsage> }` (khai báo ở `domain/model`)
- `resolveRange(from: string | undefined, to: string | undefined, now: Date): { from: string; to: string }`
- `TokenUsageQueryService.report(criteria): Promise<TokenUsageReport>`
- Response `ApiResponse<TokenUsageReport>`

- [ ] Test policy: không truyền gì → 7 ngày kết thúc hôm nay giờ Việt Nam; `from > to`, ngày sai định dạng, khoảng 91 ngày → lỗi `TOKEN_USAGE_RANGE_INVALID`; 90 ngày qua.
- [ ] Test service: ngày không có số liệu trả 0; `models` giảm dần theo tổng; khoảng không có run → `days` toàn 0, `models`/`steps` rỗng, `dataFrom` vẫn đúng.
- [ ] Test repository (theo cách test Mongo sẵn có của repo):
  - run `created_at` 16:30Z và 17:30Z cùng ngày UTC rơi vào hai ngày Việt Nam;
  - codex, agy: `newInput = inputTokens − cachedInputTokens`; claude: `newInput = inputTokens`;
  - thiếu `cachedInputTokens` tính 0; thiếu `provider`/`model` gom vào `"unknown"`; run lỗi có `usage` được tính; run không `usage` bỏ qua;
  - `steps` chỉ gồm run có `usageContext`, `reruns` = số run `round > 1`;
  - lọc `provider`/`model` áp cho `days`, `models`, `steps` nhưng không thu hẹp `providers`, `modelOptions`.
- [ ] Test route: không token 401; thiếu role 403; `AI_SDK_ADMIN` 200.
- [ ] Chạy test — FAIL; cài đặt (một aggregation `$facet`, ngày bằng `$dateToString` với `timezone`; dùng index `created_at` sẵn có).
- [ ] `npm test && npm run typecheck && npm run lint && npm run arch:check && npm run verify:openapi` PASS. Commit `feat(token-usage): report token usage by day, model and flow step`.

### Task 3: sdk script nạp bù

**Package:** `scripts/` + `src/modules/token-usage/infrastructure/persistence`

**Files:**
- Create: `scripts/backfill-usage-context.ts`, `infrastructure/persistence/usageContextBackfill.ts` + test
- Modify: `package.json` (`"migrate:usage-context"`, cùng kiểu `migrate:audit-fields`)

**Interfaces — Produces:** `backfillUsageContext(db: Db, options: { apply: boolean }): Promise<{ matched: number; updated: number; skipped: number }>`

- Nguồn: `agent_tasks` có `idempotencyKey` dạng `wf:{runId}:{nodeId}:{round}:{attempt}[:resume:n]`; nối `sdkTaskId = ai_task_runs.taskId`; `flowKey` từ `workflow_runs._id = correlationId`; `stepName` từ thuộc tính `name` của `serviceTask` trong `workflow_versions.xml` (bản mới nhất có node đó), không thấy thì dùng `nodeId`.
- [ ] Test: mặc định `apply: false` chỉ đếm, không ghi; `apply: true` ghi đúng 5 trường; chạy lại lần hai `updated = 0`; run đã có `usageContext` giữ nguyên; khoá không đúng dạng hoặc thiếu flow run → `skipped`.
- [ ] FAIL → cài đặt → PASS. Script không in chuỗi kết nối; cần cờ `--apply` mới ghi.
- [ ] Commit `feat(token-usage): backfill the usage context of earlier runs`.

### Task 4: mcrs gửi `usageContext`

**Package:** `com.lamld.aiAgent.modules.agenttask.{domain,infrastructure.persistence}`, `modules.workflow.application`, `integrations.agentsdk`

**Files:**
- Create: `modules/agenttask/domain/UsageContext.java`
- Modify: `AgentRunSpec.java` (thêm thành phần cuối `UsageContext usageContext`, nullable; giữ các constructor cũ), `AgentTaskEntity.java`, `AgentTaskMapper.java`, `BlockAiRunner.java`, `AgentSdkAdapter.java`
- Test: `BlockStepServiceTest` hoặc test riêng `BlockAiRunnerUsageContextTest`, `AgentSdkAdapterTest`, `AgentTaskMapperTest`

**Interfaces — Produces:** `record UsageContext(String flowKey, String runId, String stepKey, String stepName, int round)`; body SDK có khoá `usageContext` đúng tên trường của Task 1.

- [ ] Test: `BlockAiRunner.start` → `flowKey`, `runId`, `stepKey = nodeId`, `stepName = node.name()` (trống thì `nodeId`), `round` từ `StepContext`; resume giữ nguyên `round`.
- [ ] Test adapter: có context thì body chứa 5 khoá; `null` thì body không có khoá `usageContext`; `requestContext` và `prompt` không đổi.
- [ ] Test mapper: đi và về giữ nguyên; bản ghi cũ không có trường → `null`.
- [ ] `./mvnw test` FAIL → cài đặt → PASS (cả ArchUnit). Commit `feat: send the flow step of each AI task to the SDK`.

### Task 5: mcrs trả sơ đồ đang publish

**Package:** `com.lamld.aiAgent.modules.workflow.{api,application}`

**Files:**
- Create: `api/response/FlowDiagramResponse.java`, `application/FlowDiagramView.java`
- Modify: `FlowQueryService.java`, `FlowAdminController.java`
- Test: `FlowQueryServiceTest`, test controller của `FlowAdminController`

**Interfaces — Produces:** `FlowDiagramView publishedDiagram(String key)`; `GET /v1/admin/workflows/{key}/published-diagram` → `{ key, name, version, xml }`.

Lý do: `GET /workflows/{key}` trả bản nháp nếu có, còn màn này cần đúng sơ đồ đang chạy.

- [ ] Test: có draft khác bản publish → trả XML bản publish; chưa publish → `ConflictException` `WORKFLOW_NOT_PUBLISHED`; key lạ → 404.
- [ ] Test controller: 401, 403, 200 với `AI_AGENT_VIEWER`.
- [ ] FAIL → cài đặt → `./mvnw test` PASS. Commit `feat: return the published diagram of a flow`.

### Task 6: web model, API, store

**Package:** `features/ai-agent/{models,api,stores}` (repo `dev-tool-web`)

**Files:**
- Create: `models/token-usage.model.ts` (kiểu ở "Hợp đồng dùng chung"), `models/token-usage.vm.ts`, `api/token-usage-api.service.ts`, `api/flow-diagram-api.service.ts`, `stores/token-usage.store.ts`, mỗi file một `.spec.ts`

**Interfaces — Produces:**
- `TokenUsageApiService.report(query: { from: string; to: string; provider?: string; model?: string }): Observable<TokenUsageReport>` → `${aiSdkAdminUrl}/token-usage`, `SKIP_UNAUTHORIZED_LOGOUT` như `ProviderAccountsApiService`
- `FlowDiagramApiService.flows(): Observable<readonly FlowOption[]>` (`${adminAiGenerator}/workflows`, chỉ flow có `publishedVersion`), `diagram(key): Observable<{ key: string; name: string; version: number; xml: string }>`
- `TokenUsageStore`: signal `report`, `loading`, `error`, `query`; `load()`, `setRange(preset: '7d' | '30d' | { from: string; to: string })`, `setProvider(v)`, `setModel(v)`
- vm thuần: `totals(report)`, `stepRows(report, flowKey, diagramNodeIds): { current: StepRow[]; legacy: StepRow[]; total: number }`, `daysCsv(days): string`

- [ ] Test vm: tổng và phần trăm; không có số liệu → 0%, không `NaN`; node ngoài sơ đồ vào `legacy` và không nằm trong `total`; node có trong sơ đồ nhưng chưa chạy → `calls: 0`; CSV có dòng tiêu đề `date,tasks,newInput,cachedInput,output,total`.
- [ ] Test store: preset 7 và 30 ngày tính theo giờ Việt Nam; đang tải lại thì request cũ bị huỷ (phản hồi muộn không ghi đè); lỗi đặt `error`, tải lại xoá lỗi.
- [ ] `npm run test` FAIL → cài đặt → PASS. Commit `feat: load token usage`.

### Task 7: `app-bar-chart`

**Package:** `shared/ui/patterns/bar-chart`

**Files:**
- Create: `bar-chart.component.{ts,html,css,spec.ts}`, `bar-chart.models.ts`, `bar-chart.stories.ts`
- Modify: `shared/shared.module.ts`

**Interfaces — Produces:** `<app-bar-chart [bars]="BarDatum[]" [series]="BarSeries[]" ariaLabel>` với `BarSeries { key: string; labelKey: string; color: string /* tên biến CSS */ }`, `BarDatum { label: string; values: Record<string, number>; valueText: string; highlighted?: boolean }`.

- [ ] Test: một cột mỗi datum; chiều cao tỉ lệ theo tổng lớn nhất; mọi giá trị 0 → không lỗi, cao 0; mỗi cột focus được và có `aria-label` chứa nhãn và số của từng series; có chú giải bằng chữ.
- [ ] FAIL → cài đặt bằng HTML/CSS, màu từ token, không thư viện → PASS. Commit `feat: add a stacked bar chart`.

### Task 8: trang, số tổng, ngày, model

**Package:** `features/ai-agent/pages/token-usage`

**Files:**
- Create: `token-usage.page.{ts,html,css,spec.ts}`, `panels/token-summary/*`, `panels/model-usage/*`
- Modify: `ai-agent.module.ts`, `ai-agent.routes.ts` (+ spec), `app-shell/navigation/config/app-modules.config.ts`, `core/i18n/features/ai-agent.i18n.json`

**Interfaces — Consumes:** Task 6, 7. Dùng `app-page-shell`, `app-filter-panel`, `app-select-button`, `app-select`, `app-date-picker`, `app-card`, `app-table` (`TableConfig<DayRow>`), `app-loading-skeleton`, `app-empty-state`, `app-button`.

- [ ] Test: route `/ai-agent/token-usage` cần `AI_SDK_ACCOUNT_MANAGE`, có trong menu; i18n đủ `vi`, `en`.
- [ ] Test trang: đang tải → skeleton; lỗi → thông báo và nút thử lại gọi `load`; không số liệu → empty state nêu `dataFrom`; có số liệu → 4 ô tổng, biểu đồ, danh sách model, bảng ngày mới nhất trước.
- [ ] Test: "Bỏ cache" bỏ series cache khỏi biểu đồ; ô "Hôm nay" ẩn khi khoảng không chứa hôm nay; đổi provider/model gọi lại API; khoảng tuỳ chọn quá 90 ngày báo lỗi tại ô ngày, không gọi API.
- [ ] Test: nút Tải CSV tạo file `token-usage_<from>_<to>.csv` từ `daysCsv`.
- [ ] FAIL → cài đặt theo mockup (một cột trên điện thoại, bảng ngày còn Ngày và Tổng) → PASS. Commit `feat: add the token usage page`.

### Task 9: token trên sơ đồ flow

**Package:** `features/ai-agent/pages/token-usage/panels/flow-usage`

**Files:**
- Create: `flow-usage.component.{ts,html,css,spec.ts}`, `flow-usage.vm.ts` + spec
- Modify: `token-usage.page.html`, `ai-agent.module.ts`, `ai-agent.i18n.json`

**Interfaces — Consumes:** `FlowDiagramApiService`, `stepRows`, `app-bpmn-editor` (`xml`, `readOnly=true`, `elementMarkers`, `overlays`). Produces: `diagramDecorations(rows): { markers: BpmnElementMarker[]; overlays: BpmnElementOverlay[] }`.

- [ ] Test vm: overlay `"54,2 tr · 46%"`, màn hẹp chỉ `"46%"`; ô tốn nhất marker `app-token-node--top`, ô đã chạy `app-token-node--used`, ô chưa chạy overlay "chưa có" và không marker; tổng 0 → không ô nào là top.
- [ ] Test component: chọn flow tải đúng sơ đồ; mặc định flow tốn nhất; bảng cùng số liệu giảm dần với cột lần gọi, chạy lại, trung bình, token, tỷ trọng; node bản cũ nằm trong phần mở ra.
- [ ] Test: không có `AI_AGENT_READ` → không gọi API sơ đồ, hiện bảng theo `steps` (gom theo `flowKey`) và dòng giải thích; API sơ đồ lỗi → vẫn hiện bảng và nút thử lại.
- [ ] FAIL → cài đặt; style marker và overlay đặt trong CSS của component theo cách `run-timeline` đang làm → PASS.
- [ ] `npm run test && npm run lint && npm run build` PASS. Commit `feat: show token usage on each flow diagram`.

### Task 10: nghiệm thu local

- [ ] Chạy sdk, mcrs, web local với Mongo local; chạy một flow có ít nhất một ô AI; so tổng theo ngày trên màn với truy vấn Mongo; kiểm tra ô trên sơ đồ có số.
- [ ] So `prompt` của task mới với task cùng loại trước đó: không thêm đoạn nào.
- [ ] Chụp màn desktop, điện thoại, tối; gửi người dùng.
- [ ] Đối chiếu checklist: mục 12 `be-code-structure-rules.md`, checklist cuối `fe-code-structure-rules.md`, mục tương ứng của rule Node.
- [ ] Hỏi người dùng trước khi: đẩy `master`, build Jenkins, chạy `migrate:usage-context -- --apply` trên DB thật (**trước 27/01**).
