# AI Session Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm module "AI Agent" trên `dev-tool-web` với màn "AI session": danh sách session và khung chat đọc lại nội dung hội thoại của AI agent (codex, claude) do SDK chạy.

**Architecture:** SDK (`ai-agent-sdk-service`) nhóm các run theo `threadId`, parse stdout JSON lines của CLI thành `messages[]` chuẩn hoá, lọc theo `ownerId`. `ai-agent-mcrs` proxy hai endpoint đọc bằng service account của nó và bảo vệ bằng role người dùng `AI_AGENT_VIEWER`. `dev-tool-web` thêm module `aiAgent` vào `APP_MODULES`, feature `ai-sessions`, và component shared `app-chat-thread`.

**Tech Stack:** Node/TypeScript + Express + Mongo + vitest (SDK); Java 21, Spring Boot 3.5, OpenFeign, JUnit 5 (mcrs); Angular 21 + Signals + vitest (web); Keycloak YAML (server-install).

**Spec:** `docs/superpowers/specs/2026-12-11-ai-session-viewer-design.md` (trong `dev-tool-project`). Mockup: `docs/superpowers/specs/ai-session-viewer/mockups/*.png` (đọc ảnh trước, HTML để xem cấu trúc).

## Điều chỉnh so với spec (đã tìm thấy khi đọc code, executor làm theo plan này)

1. **Role dùng `AI_AGENT_VIEWER`**, không tạo `AI_AGENT_SESSION_READ`. Lý do: FE đã có `AI_AGENT_VIEWER`/`AI_AGENT_READ` (`permission.service.ts`), quy tắc Keycloak đặt tiền tố `AI_AGENT` cho `ai-agent-mcrs`. Role này chưa được định nghĩa trong `server-install` nên Task 4 thêm.
2. **Không thêm `ngx-markdown`.** Repo đã có `parseMarkdownLite` (cây node, không `innerHTML`) trong trade-bot. Task 7 đưa nó lên shared và bọc thành `app-markdown-text`. Hệ quả: chỉ hỗ trợ đoạn văn, danh sách, code block, `**đậm**`, `*nghiêng*`, `` `code` ``, link. Không có heading/bảng (chấp nhận ở v1).

## Global Constraints

- Branch: `claude/intelligent-tesla-atqse5` ở mỗi repo; không push nhánh khác; không tạo PR.
- BE Java: theo `docs/standards/rules/be-code-structure-rules.md` (module `modules/<nghiệp vụ>/{api,application,domain,infrastructure}`, `domain` không import Spring, chỉ `integrations/` import thư viện ngoài, record cho DTO, enum cho trạng thái, mapping viết tay `from`/`to`, lỗi qua `<Service>ErrorCode` + exception chuẩn của core, không log nội dung hội thoại).
- Keycloak: `be-keycloak-authorization-rules.md` — một class `Permissions`, mỗi controller có test 401/403/2xx, role khai báo trong `server-install/platform/110-keycloak/realm/`.
- SDK Node: `backend-nodejs-coding-rules.md`; lọc mọi truy vấn theo `ownerId` (= `clientId` service account, qua `requireTaskOwnerId`).
- FE: `fe-code-structure-rules.md`; 100% shared `app-*`, không import `primeng/*` ngoài `shared/ui`, i18n `vi` + `en` cùng bộ key, responsive mobile-first, token `--app-*`, mọi thay đổi shared có spec + story, `npm run test` pass toàn app.
- File UTF-8 không BOM. Không commit secret. Commit message kết thúc bằng dòng `Co-Authored-By` và `Claude-Session` theo hướng dẫn của phiên.
- Kích thước: method ≤ 40 dòng, class/file ≤ 400 dòng.

## Review Focus

Các tình huống spec không nêu rõ nhưng dễ vỡ nhất (test nằm ở task ghi trong ngoặc):
1. Một dòng JSON bị cắt ngang giữa hai chunk stdout, hoặc dòng cuối chưa hoàn chỉnh khi run đang chạy: không được văng lỗi, không mất dòng đã đủ (Task 1).
2. Dòng không phải JSON, event lạ, `events` rỗng, provider không biết: bỏ qua dòng đó, không làm hỏng cả session (Task 1).
3. Run chưa có `threadId` phải thành session một run với khoá `taskId`; hai run khác `ownerId` cùng `threadId` không được lẫn vào nhau (Task 2).
4. Session có rất nhiều run hoặc tool output rất dài: chi tiết tối đa 100 run mới nhất kèm `truncatedRuns`, mỗi message `text` tối đa 20 000 ký tự kèm `truncated: true` (Task 2).
5. Nội dung agent chứa HTML/`<script>`/link `javascript:`: hiển thị dạng chữ, không thực thi (Task 7).
6. Người dùng rời trang hoặc run kết thúc: polling phải dừng (Task 12).

---

## Phần A — `ai-agent-sdk-service` (repo `/home/user/ai-agent-sdk-service`)

### Task 1: Parser chuẩn hoá stdout thành messages

**Files:**
- Create: `src/modules/ai-session/sessionMessage.types.ts`, `src/modules/ai-session/jsonLines.ts`, `src/modules/ai-session/codexMessageParser.ts`, `src/modules/ai-session/claudeMessageParser.ts`, `src/modules/ai-session/parseRunMessages.ts`
- Test: `src/modules/ai-session/parseRunMessages.test.ts`, `jsonLines.test.ts`, `codexMessageParser.test.ts`, `claudeMessageParser.test.ts`; fixtures `src/modules/ai-session/__fixtures__/codex-stream.jsonl`, `claude-stream.jsonl`

**Interfaces:**
- Produces:
  - `type SessionMessageRole = "user" | "assistant" | "tool_call" | "tool_result" | "system"`
  - `type SessionMessage = { role: SessionMessageRole; text: string; at: string; toolName?: string; truncated?: boolean }`
  - `splitJsonLines(chunks: string[]): unknown[]` — nối các chunk, tách theo `\n`, bỏ dòng rỗng/không parse được, dòng cuối không có `\n` chỉ giữ nếu parse được.
  - `parseRunMessages(input: { provider: AgentProvider; prompt: string; promptAt: string; events: AiTaskRunEvent[]; result?: AiTaskExecuteResult }): SessionMessage[]` — luôn bắt đầu bằng message `user` từ `prompt`; trả `[user, assistant(final result)]` khi không có stdout JSON lines (run `outputSchema`).
  - `MAX_MESSAGE_TEXT = 20_000` (cắt + `truncated: true`).

- [ ] **Step 1: Lấy fixture thật.** Lấy stdout của một run codex (`--json`) và một run claude (`stream-json`) từ collection `<tên>_events` của môi trường dev (sự kiện `type: "stdout"`, sắp theo `sequence`), hoặc chạy CLI một lần với prompt đơn giản có gọi 1 tool. Lưu nguyên văn vào `__fixtures__/` (xoá token/đường dẫn nhạy cảm). Ghi trong đầu file test các `type` thật gặp được; đây là nguồn chân lý cho các bước sau, thay thế mọi giả định về định dạng.
- [ ] **Step 2: Viết test thất bại.** Tên test và khẳng định:
  - `jsonLines.test.ts`: `reassembles a JSON line split across two chunks` (`['{"a":', '1}\n{"b":2}\n']` → `[{a:1},{b:2}]`); `skips non-JSON lines and keeps the rest`; `drops an incomplete trailing line`.
  - `codexMessageParser.test.ts` / `claudeMessageParser.test.ts` (dùng fixture): `maps agent text to assistant`, `maps a tool invocation to tool_call with toolName`, `maps tool output to tool_result`, `ignores partial/streaming delta events` (claude `--include-partial-messages` phát delta: không được nhân đôi nội dung), `ignores unknown event types`.
  - `parseRunMessages.test.ts`: `starts with the user prompt`; `schema-mode run (no stdout lines) yields user + assistant(result structured output as JSON text)`; `truncates text over MAX_MESSAGE_TEXT and sets truncated`; `unknown provider yields only the user message`; `empty events yields user message only`.
- [ ] **Step 3: Chạy test, thấy fail.** Run: `npx vitest run src/modules/ai-session` — Expected: FAIL (module chưa có).
- [ ] **Step 4: Implement** các file trên theo interface. `codexMessageParser`/`claudeMessageParser` mỗi file export `parseCodexLines(lines: unknown[], baseTime: string): SessionMessage[]` và `parseClaudeLines(...)`; `parseRunMessages` chọn theo `provider`. Thời gian `at` lấy từ `event.at` của chunk chứa dòng (hoặc `promptAt` nếu không xác định được).
- [ ] **Step 5: Chạy test, thấy pass.** Run: `npx vitest run src/modules/ai-session` — Expected: PASS.
- [ ] **Step 6: Commit** `feat(ai-session): parse CLI stdout into normalized session messages`.

### Task 2: Repository nhóm session

**Files:**
- Create: `src/modules/ai-session/aiSessionRepository.ts` (types + interface + in-memory), `src/modules/ai-session/mongoAiSessionRepository.ts`
- Modify: `src/modules/ai-task/mongoAiTaskRunRepository.ts:278-287` (thêm index `{ ownerId: 1, threadId: 1, created_at: 1 }` tên `idx_ai_task_run_owner_thread_created_at`)
- Test: `src/modules/ai-session/aiSessionRepository.test.ts` (in-memory), `mongoAiSessionRepository.test.ts` (theo mẫu `mongoAiTaskRunRepository.test.ts`)

**Interfaces:**
- Consumes: `AiTaskRunRepository` types (`AiTaskRunSummary`, `AiTaskRunEvent`, `AiTaskRunStatus`) từ `../ai-task/aiTaskRunRepository.js`.
- Produces:
  - `type AiSessionListQuery = { page?: number; size?: number; q?: string; agentCode?: string; provider?: AgentProvider; status?: AiTaskRunStatus; createdFrom?: string; createdTo?: string }`
  - `type AiSessionSummary = { sessionKey: string; threadId?: string; agentCode: string; provider?: AgentProvider; model?: string; runCount: number; status: AiTaskRunStatus /* của run mới nhất */; firstPrompt: string; createdAt: string; updatedAt: string }`
  - `type AiSessionRunRecord = AiTaskRunDetail` (có `request.prompt`, `events`, `result`)
  - `interface AiSessionRepository { list(query: AiSessionListQuery, ownerId: string): Promise<{ items: AiSessionSummary[]; page: number; size: number; total: number }>; findRuns(sessionKey: string, ownerId: string, maxRuns: number): Promise<{ runs: AiSessionRunRecord[]; totalRuns: number } | null> }`
  - `sessionKeyOf(run: { threadId?: string; taskId: string }): string` = `threadId ?? taskId`.

- [ ] **Step 1: Viết test thất bại** (chạy được cho cả in-memory và mongo): `groups runs sharing a threadId into one session with runCount and latest status`; `run without threadId is its own session keyed by taskId`; `never returns another ownerId's runs even with the same threadId`; `filters by agentCode, provider, status of latest run, date range, and q matching firstPrompt or sessionKey`; `orders sessions by updatedAt desc and paginates with total`; `findRuns returns runs oldest-first, at most maxRuns most recent, with totalRuns`; `findRuns returns null for unknown or foreign sessionKey`.
- [ ] **Step 2: Chạy test, thấy fail.** Run: `npx vitest run src/modules/ai-session/aiSessionRepository.test.ts`.
- [ ] **Step 3: Implement** in-memory theo interface; Mongo bằng aggregation: `$match {ownerId, ...}` → `$addFields {sessionKey: {$ifNull: ["$threadId","$taskId"]}}` → `$sort {created_at:1}` → `$group` (`$first` prompt đầu từ `promptPreview`, `$last` status/updated_at, `$sum` count) → lọc `status`/`q` sau group → `$sort {updatedAt:-1}` → `$facet` phân trang + đếm. `findRuns`: lấy run theo `sessionKey` (`threadId` hoặc `taskId`) + `ownerId`, sort `created_at` desc limit `maxRuns` rồi đảo thứ tự, nạp events từ `<collection>_events` theo `taskId` (một query `$in`, không lặp theo run).
- [ ] **Step 4: Chạy test, thấy pass**, kèm `npx vitest run src/modules/ai-task` để chắc index mới không làm hỏng test cũ.
- [ ] **Step 5: Commit** `feat(ai-session): group task runs into sessions per owner`.

### Task 3: Service, route, OpenAPI

**Files:**
- Create: `src/modules/ai-session/aiSessionService.ts`, `src/modules/ai-session/aiSession.controller.ts`, `src/modules/ai-session/aiSession.schemas.ts`
- Modify: `src/modules/ai-task/aiTask.routes.ts:19-28` (thêm 2 route vào `createAiTaskRouter`), `src/app.ts:44-48` (khởi tạo service/repo), `src/modules/openapi/openapiDocument.ts:~100` (khai báo 2 path)
- Test: `src/modules/ai-session/aiSessionService.test.ts`, `src/modules/ai-session/aiSession.routes.test.ts` (theo mẫu `aiTask.routes.test.ts`)

**Interfaces:**
- Consumes: `AiSessionRepository`, `parseRunMessages`, `requireTaskOwnerId`.
- Produces (HTTP, mount `/v1/ai/tasks`, bọc `ApiResponse`/`PageResponse` như `listRuns`):
  - `GET /sessions?page&size&q&agentCode&provider&status&createdFrom&createdTo` → `PageResponse<AiSessionSummary>`
  - `GET /sessions/:sessionKey` → `AiSessionDetail = AiSessionSummary & { workingDirectory?: string; reasoningEffort?: string; truncatedRuns: boolean; runs: AiSessionRun[] }`, `AiSessionRun = { taskId; status; createdAt; completedAt?; durationMs?; error?; schemaMode: boolean; messages: SessionMessage[] }`; 404 khi không thấy.
  - `AiSessionService.list(query, ownerId)`, `AiSessionService.get(sessionKey, ownerId): Promise<AiSessionDetail>` (ném `HttpError(404)`), hằng `MAX_RUNS_PER_SESSION = 100`. `schemaMode` = `request.outputSchema` có giá trị.

- [ ] **Step 1: Viết test thất bại.** Service: `get maps runs to messages and sets schemaMode for outputSchema runs`; `get sets truncatedRuns when totalRuns > 100`; `get throws 404 for unknown key`. Route: `GET /sessions returns 200 with page for AI_SDK_SERVICE service account`, `returns 401 without token`, `returns 403 for a user token or a service account without AI_SDK_SERVICE`, `GET /sessions/:key returns 404 for another owner's session`, `invalid page size is rejected with 400`.
- [ ] **Step 2: Chạy, thấy fail.** Run: `npx vitest run src/modules/ai-session`.
- [ ] **Step 3: Implement** service/controller/schemas (zod, theo `aiTask.schemas.ts`), route vào `secureRoutes` hiện có (chung `defaultPermission: isAiAgentMcrsServiceAccount`), `sessionKey` qua `requireParam`. Cập nhật OpenAPI; chạy lại bước sinh/đối chiếu openapi nếu repo có (`openapi.test.ts`).
- [ ] **Step 4: Chạy toàn bộ.** Run: `npm test` và `npm run lint` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(ai-session): list and read sessions endpoints`.

---

## Phần B — `server-install`

### Task 4: Role `AI_AGENT_VIEWER`

**Files:**
- Modify: `platform/110-keycloak/realm/roles/ai-agent.yaml`, `platform/110-keycloak/realm/verify-trade-bot-ai-agent.mjs` (hoặc script verify tương ứng), thêm group nếu `trade-bot` có mẫu group.

- [ ] **Step 1:** Đọc `roles/trade-bot.yaml` làm mẫu. Thêm `AI_AGENT_VIEWER` ("Read-only access to AI agent sessions"), `AI_AGENT_OPERATOR` (composite ⊃ VIEWER), `AI_AGENT_ADMIN` (composite ⊃ OPERATOR) theo mục 2.4/3.1 của `be-keycloak-authorization-rules.md`. Giữ nguyên `AI_AGENT_SERVICE`.
- [ ] **Step 2:** Cập nhật script verify để kiểm tra 3 role mới tồn tại và composite đúng; chạy script như README của thư mục chỉ dẫn. Expected: PASS.
- [ ] **Step 3: Commit** `feat(keycloak): AI_AGENT viewer/operator/admin roles`.

---

## Phần C — `ai-agent-mcrs` (repo `/home/user/ai-agent-mcrs`)

### Task 5: Domain, port và adapter SDK

**Files:**
- Create: `src/main/java/com/lamld/aiAgent/modules/agentsession/domain/{AgentSessionPort,SessionQuery,SessionSummaryView,SessionDetailView,SessionRunView,SessionMessageView,MessageRole,AgentSessionErrorCode}.java`
- Modify: `integrations/agentsdk/AgentSdkFeignClient.java` (thêm 2 method), tạo `integrations/agentsdk/AgentSessionAdapter.java`
- Test: `src/test/java/com/lamld/aiAgent/integrations/agentsdk/AgentSessionAdapterTest.java` (theo mẫu `AgentSdkAdapterTest`)

**Interfaces:**
- Produces:
  - `interface AgentSessionPort { PageResult<SessionSummaryView> list(SessionQuery query); SessionDetailView get(String sessionKey); }` — `PageResult` là record `(List<T> items, int page, int size, long total)` của module.
  - `record SessionQuery(String q, String agentCode, String provider, String status, Instant from, Instant to, int page, int size)`
  - `record SessionSummaryView(String sessionKey, String threadId, String agentCode, String provider, String model, int runCount, String status, String firstPrompt, Instant createdAt, Instant updatedAt)`
  - `record SessionDetailView(SessionSummaryView summary, String workingDirectory, String reasoningEffort, boolean truncatedRuns, List<SessionRunView> runs)`; `record SessionRunView(String taskId, String status, Instant createdAt, Instant completedAt, Long durationMs, String error, boolean schemaMode, List<SessionMessageView> messages)`; `record SessionMessageView(MessageRole role, String text, Instant at, String toolName, boolean truncated)`; `enum MessageRole { USER, ASSISTANT, TOOL_CALL, TOOL_RESULT, SYSTEM }`
  - `AgentSessionErrorCode`: `SESSION_NOT_FOUND` (404), tái dùng `AgentTaskErrorCode.SDK_UNAVAILABLE` cho lỗi SDK.
  - Feign: `GET /v1/ai/tasks/sessions` (query params) và `GET /v1/ai/tasks/sessions/{sessionKey}`.

- [ ] **Step 1: Viết test thất bại.** `list maps SDK page response to PageResult and forwards filters as query params`; `get maps messages roles (user→USER, tool_call→TOOL_CALL...)`; `get translates SDK 404 into NotFoundException(SESSION_NOT_FOUND)`; `list translates SDK 5xx/connection error into SDK_UNAVAILABLE`; `unknown message role maps to SYSTEM instead of failing`.
- [ ] **Step 2: Chạy, thấy fail.** Run: `./mvnw -q test -Dtest=AgentSessionAdapterTest`.
- [ ] **Step 3: Implement** record/enum/port ở `domain` (không import Spring), adapter ở `integrations/agentsdk` mapping tay `from`/map → record, dịch exception Feign.
- [ ] **Step 4: Chạy test, thấy pass. Step 5: Commit** `feat(agentsession): SDK session port and adapter`.

### Task 6: Application, controller và quyền

**Files:**
- Create: `modules/agentsession/application/AgentSessionQueryService.java`, `modules/agentsession/api/AgentSessionController.java`, `api/response/{AgentSessionSummaryResponse,AgentSessionDetailResponse}.java`
- Modify: `common/security/Permissions.java` (thêm `CAN_READ_SESSIONS = "hasRole('AI_AGENT_VIEWER')"`; composite Keycloak lo bậc trên)
- Test: `.../agentsession/application/AgentSessionQueryServiceTest.java`, `.../agentsession/api/AgentSessionControllerTest.java` (theo mẫu test controller trong `modules/agenttask/api`)

**Interfaces:**
- Consumes: `AgentSessionPort`, `Permissions`.
- Produces: `GET /v1/agent-sessions?page&size&q&agentCode&provider&status&from&to` → `ApiResponse<PageResponse<AgentSessionSummaryResponse>>`; `GET /v1/agent-sessions/{sessionKey}` → `ApiResponse<AgentSessionDetailResponse>`. `AgentSessionQueryService.list(SessionQuery)`/`.get(String)`; `size` mặc định 10, tối đa 100 (ném `ValidationException` nếu vượt); response record có `static from(view)`.

- [ ] **Step 1: Viết test thất bại.** Service: `list rejects size over 100`, `get returns detail from port`. Controller: `401 without token`, `403 for AI_AGENT_SERVICE service account`, `403 for user without AI_AGENT_VIEWER`, `200 for AI_AGENT_VIEWER on list and detail`, `404 envelope when port throws SESSION_NOT_FOUND`, `response never includes ownerId or internal fields`.
- [ ] **Step 2: Chạy, thấy fail.** Run: `./mvnw -q test -Dtest='AgentSession*Test'`.
- [ ] **Step 3: Implement.** Controller không try/catch, không log nội dung hội thoại (chỉ log `sessionKey`).
- [ ] **Step 4: Chạy toàn bộ.** Run: `./mvnw -q test` (gồm ArchUnit nếu có) — Expected: PASS. Cập nhật `CLAUDE.md` mục Cấu trúc: thêm `modules/agentsession` và API `/v1/agent-sessions`.
- [ ] **Step 5: Commit** `feat(agentsession): read-only session API for AI_AGENT_VIEWER`.

---

## Phần D — `dev-tool-web` (repo `/home/user/dev-tool-web`, app tại `web/dev-tool-web` nếu là monorepo; đường dẫn dưới đây tính từ `src/app`)

### Task 7: Markdown an toàn dùng chung

**Files:**
- Move: `features/trade-bot/utils/markdown-lite.ts` (+ spec) → `shared/utils/markdown-lite.ts`; để file cũ re-export để trade-bot không đổi
- Create: `shared/ui/data-display/markdown-text/markdown-text.component.{ts,html,css,spec.ts,stories.ts}` (`app-markdown-text`)

**Interfaces:**
- Produces: `app-markdown-text` input `value: string` (signal `input()`); render từ cây node của `parseMarkdownLite`, không `innerHTML`, link chỉ nhận `http(s):`/`mailto:` (còn lại render chữ thường), `target="_blank" rel="noopener noreferrer"`.

- [ ] **Step 1: Viết test thất bại:** `renders paragraph, list, fenced code block, bold, italic, inline code`; `renders <script>alert(1)</script> as literal text`; `does not create an anchor for javascript: links`; `external link has rel noopener noreferrer`; `empty value renders nothing`.
- [ ] **Step 2: Chạy, thấy fail.** Run: `npm run test -- markdown-text`.
- [ ] **Step 3: Implement** component (OnPush, standalone như shared mới), thêm story; di chuyển util và cập nhật import của `tb-md-text`.
- [ ] **Step 4: Chạy** `npm run test` toàn app (shared đổi). Expected: PASS. **Step 5: Commit** `feat(shared-ui): app-markdown-text`.

### Task 8: `app-chat-thread`

**Files:**
- Create: `shared/ui/data-display/chat-thread/chat-thread.component.{ts,html,css,spec.ts,stories.ts}`, `chat-thread.models.ts`

**Interfaces:**
- Consumes: `app-markdown-text`, `app-tag`.
- Produces: `app-chat-thread` với `groups: input.required<readonly ChatGroup[]>()`; `ChatGroup = { id: string; title: string; status: 'running' | 'ok' | 'bad' | 'warn' | 'neutral'; notice?: string; messages: readonly ChatMessage[] }`; `ChatMessage = { id: string; role: 'user' | 'assistant' | 'tool_call' | 'tool_result' | 'system'; text: string; at: string; toolName?: string; truncated?: boolean }`; tool_call kèm tool_result kế tiếp hiển thị thành một khối `<details>` gập được, mặc định đóng, rút gọn 400 ký tự đầu kèm nút "Hiện toàn bộ" (nhãn qua input `labels` có mặc định i18n key do feature truyền). Bubble user bên phải, assistant bên trái (markdown), `notice` hiện thành banner vàng; nhóm đang `running` hiện chỉ báo gõ.

- [ ] **Step 1: Viết test thất bại:** `renders user and assistant bubbles in order`; `pairs tool_call with the following tool_result into one collapsed block`; `long tool output is cut at 400 chars until expanded`; `shows group separator with title and status`; `renders notice banner`; `shows typing indicator for running group`; `assistant text goes through app-markdown-text`.
- [ ] **Step 2: Chạy, thấy fail.** **Step 3: Implement** theo mockup `session-detail.png`; màu bằng token `--app-*` (ai: `--app-ai-*`), không `::ng-deep`, a11y (`role="log"`, `aria-live="polite"` chỉ khi có nhóm đang chạy). Thêm story: chat đầy đủ, run schema-mode, đang chạy.
- [ ] **Step 4: `npm run test`** toàn app PASS. **Step 5: Commit** `feat(shared-ui): app-chat-thread`.

### Task 9: Models, API service, store

**Files:**
- Create: `features/ai-sessions/models/ai-session.model.ts`, `ai-session.mapper.ts` (+ spec), `api/ai-sessions-api.service.ts` (+ spec), `stores/ai-sessions-list.store.ts`, `stores/ai-session-detail.store.ts` (+ spec), `ai-sessions.constants.ts`
- Mẫu: `features/trade-bot/api/ai-jobs-api.service.ts`, `stores/ai-jobs-list.store.ts`

**Interfaces:**
- Produces:
  - `AiSessionSummary`, `AiSessionDetail`, `AiSessionRun`, `AiSessionMessage` (camelCase, thời gian là `string` ISO) khớp response Task 6; `AiSessionSearchCriteria = { page: number; size: number; q?: string; agentCode?: string; provider?: 'codex' | 'claude'; status?: AiSessionStatus; from?: string; to?: string }`; `AiSessionStatus = 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED' | 'TIMEOUT' | 'CANCELED' | 'BLOCKED_CONFIG' | 'BLOCKED_MCP' | 'FAILED_DEPENDENCY'` (dùng `AI_SESSION_STATUS_META` map sang nhãn + tone).
  - `AiSessionsApiService.search(c): Observable<Page<AiSessionSummary>>`, `.get(sessionKey): Observable<AiSessionDetail>`; base URL `environment.apiUrl.aiGenerator + '/agent-sessions'`.
  - `AiSessionsListStore.loadPage(c)`; `AiSessionDetailStore.load(key)`, `.refresh()`, signals `detail`, `isLoading`, `error`, `isRunning` (có run `QUEUED|RUNNING`).

- [ ] **Step 1: Viết test thất bại:** mapper `maps unknown message role to system`; api `search sends filters as query params and encodes sessionKey`; list store `ignores stale response when a newer loadPage started` (theo `seq`); detail store `isRunning true when any run is RUNNING`, `error message set on failure`.
- [ ] **Step 2: Chạy, thấy fail.** **Step 3: Implement** theo mẫu trade-bot (`BaseResponse`, `unwrapData`, `toHttpParams`). **Step 4: PASS. Step 5: Commit** `feat(ai-sessions): models, api service and stores`.

### Task 10: Đăng ký module "AI Agent", route, quyền, i18n

**Files:**
- Create: `features/ai-sessions/ai-sessions.module.ts`, `ai-sessions.routes.ts`, `ai-sessions.routes.spec.ts`, `ai-sessions.i18n.spec.ts`; `core/i18n/features/ai-sessions.i18n.json`
- Modify: `features/app-feature.module.ts:12-15` (thêm route `ai-agent` lazy load), `app-shell/navigation/config/app-modules.config.ts` (thêm module `aiAgent`), `core/i18n/i18n.service.ts` (`TRANSLATIONS`), `core/auth/permission.service.ts` (không đổi kiểu; dùng `AI_AGENT_READ` đã có), `app-shell/navigation/module-rail/` spec nếu đếm số module

**Interfaces:**
- Produces: module `{ id: 'aiAgent', label: 'aiAgent.nav.module', icon: 'sparkle', rootRoute: '/ai-agent', groups: [{ id: 'conversations', label: 'aiAgent.nav.group.conversations', collapsible: false, items: [{ id: 'aiAgent.sessions', label: 'aiAgent.nav.sessions', icon: 'bot', route: '/ai-agent/sessions', permissions: ['AI_AGENT_READ'] }] }] }`; routes `ai-agent/sessions` (`AiSessionsListPage`) và `ai-agent/sessions/:sessionKey` (`AiSessionDetailPage`), cả hai `canActivate: [permissionGuard]` với `permissions: ['AI_AGENT_READ']`; redirect `ai-agent` → `ai-agent/sessions`. `AI_AGENT_READ` đã thuộc `AI_AGENT_VIEWER/OPERATOR/ADMIN` trong `APP_ROLE_PERMISSIONS`.

- [ ] **Step 1: Viết test thất bại:** routes spec `has list and detail routes guarded by AI_AGENT_READ`, `redirects ai-agent to sessions`; i18n spec `vi and en have identical key sets`; nav spec `APP_MODULES contains aiAgent after tradeBot` và `module hidden for user without AI_AGENT_READ`.
- [ ] **Step 2: Chạy, thấy fail** (`npm run test -- ai-sessions app-modules`). **Step 3: Implement** theo `fe-code-structure-rules.md` mục 2.6 (page là placeholder tối thiểu đủ để route compile; hai page thật ở Task 11–12). **Step 4: PASS** (gồm toàn bộ spec shell). **Step 5: Commit** `feat(ai-sessions): register AI Agent module, routes and i18n`.

### Task 11: Trang danh sách

**Files:**
- Create: `features/ai-sessions/pages/ai-sessions-list/ai-sessions-list.{page.ts,page.html,page.css,vm.ts,vm.spec.ts,page.spec.ts}`
- Mẫu: `features/trade-bot/pages/ai-jobs-list/*`; mockup `sessions-list.png`

**Interfaces:**
- Consumes: `AiSessionsListStore`, `buildSessionsTableConfig(): TableConfig<AiSessionSummary>`, `criteriaFromQuery(q: ParamMap): AiSessionSearchCriteria` (bộ lọc đồng bộ vào query string).
- Produces: cột `session` (link tới `/ai-agent/sessions/:sessionKey`, `app-copyable-text`, tag provider), `agent`, `firstPrompt` (ẩn trên mobile), `runCount`, `status` (tag theo `AI_SESSION_STATUS_META`), `updatedAt`; bộ lọc `q`, `agentCode`, `provider`, `status`, `from`, `to` bằng `app-filter-panel`; `app-page-shell` + nút Làm mới.

- [ ] **Step 1: Viết test thất bại:** vm `criteriaFromQuery parses filters and defaults page 0 size 10`; vm `table config has the columns and hides firstPrompt on mobile`; page `renders rows from store`, `shows empty state, error state and skeleton`, `changing a filter updates query params and reloads`, `row link points to /ai-agent/sessions/<key>`.
- [ ] **Step 2: Chạy, thấy fail. Step 3: Implement** (không viết UI thô). **Step 4: PASS.** **Step 5: Commit** `feat(ai-sessions): sessions list page`.

### Task 12: Trang chi tiết (khung chat)

**Files:**
- Create: `features/ai-sessions/pages/ai-session-detail/ai-session-detail.{page.ts,page.html,page.css,vm.ts,vm.spec.ts,page.spec.ts}`, `panels/session-info.component.ts`, `panels/session-runs.component.ts` (+ spec)
- Mẫu: `features/trade-bot/pages/ai-job-detail/*`; mockup `session-detail.png`, `session-detail-mobile.png`

**Interfaces:**
- Consumes: `AiSessionDetailStore`, `app-chat-thread`, `app-summary-metric-card`, `app-key-value-list`, `app-copyable-text`.
- Produces: `toChatGroups(detail: AiSessionDetail, t: (k: string) => string): ChatGroup[]` (mỗi run một group; `schemaMode` → `notice` i18n; group `status` từ trạng thái run); thẻ số liệu (số run, tin nhắn, tool call, tổng thời gian); polling mỗi 5 000 ms bằng `interval` khi `isRunning()`, dừng khi hết run chạy hoặc khi `DestroyRef` huỷ; nút Làm mới gọi `store.refresh()`; cảnh báo khi `truncatedRuns`.

- [ ] **Step 1: Viết test thất bại:** vm `toChatGroups maps one group per run and adds notice for schema runs`; vm `counts messages and tool calls`; page `polls every 5s while a run is RUNNING` (fake timers), `stops polling once all runs are terminal`, `stops polling on destroy`, `refresh button reloads`, `shows truncated-runs warning`, `shows error state on 404`.
- [ ] **Step 2: Chạy, thấy fail. Step 3: Implement**, thứ tự cột phải theo mockup (Thông tin session, Các run, Session gần đây lấy 5 session từ `AiSessionsListStore`), mobile xếp dọc dưới khung chat. **Step 4: PASS.** **Step 5: Commit** `feat(ai-sessions): session detail chat page`.

### Task 13: Kiểm chứng cuối và tài liệu

- [ ] **Step 1:** SDK `npm test && npm run lint`; mcrs `./mvnw -q test`; web `npm run test` và `npm run lint` và `npm run build`; đều PASS.
- [ ] **Step 2: Chạy thử đầu cuối** với Mongo dev: tạo 1 run codex và 1 run claude có gọi tool qua mcrs, mở `/ai-agent/sessions`, xác nhận khung chat hiện đủ prompt, tool call gập được và câu trả lời; kiểm tra user thiếu `AI_AGENT_VIEWER` bị 403 và không thấy module AI Agent. Nếu không có môi trường thật, ghi rõ trong báo cáo là chưa chạy.
- [ ] **Step 3:** Cập nhật tài liệu: `docs/superpowers/specs/2026-12-11-ai-session-viewer-design.md` mục 6 (role `AI_AGENT_VIEWER`, dùng `parseMarkdownLite` thay `ngx-markdown`), README SDK (2 endpoint mới), `ai-agent-mcrs/CLAUDE.md`.
- [ ] **Step 4: Đối chiếu checklist** mục 12 của `be-code-structure-rules.md` (mcrs) và mục tương ứng của `fe-code-structure-rules.md` (web), đánh dấu từng dòng trong mô tả PR/báo cáo cuối.
- [ ] **Step 5: Commit** `docs: AI session viewer design and READMEs`.
