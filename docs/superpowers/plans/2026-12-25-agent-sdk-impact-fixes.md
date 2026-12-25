# Agent SDK Impact Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nối lại luồng AI job của trade bot và giữ translate chạy được trên runtime SDK mới.

**Architecture:** Giữ đường đi trade bot → `ai-agent-mcrs` → `ai-agent-sdk-service` → agent `tradebot-analyst` → MCP trong trade bot. Chỉ sửa đúng chỗ đứt: địa chỉ, thư mục làm việc mặc định, template agent, schema kết quả.

**Tech Stack:** Java 21 / Spring Boot (`trade-bot-mcrs`, `ai-agent-mcrs`), TypeScript ESM + `node:test` (`ai-agent-sdk-service`).

**Spec:** `docs/superpowers/specs/2026-12-25-agent-sdk-impact-fixes-design.md`

Plan đi cùng: `docs/superpowers/plans/2026-12-25-agent-sdk-runtime.md` (gọi là "plan runtime").

## Global Constraints

- Task 1, 2 làm được ngay. **Task 3, 4, 5 làm sau khi plan runtime xong**, cùng nhánh `feature/20261225_agent_sdk_runtime` của `ai-agent-sdk-service`.
- Nhánh của `trade-bot-mcrs` và `ai-agent-mcrs`: `feature/20261225_tradebot_agent_chain`, tách từ `master`. `trade-bot-mcrs` yêu cầu **hỏi trước khi tạo nhánh**. Push, merge chỉ khi người dùng đồng ý.
- Đọc trước khi code: `docs/standards/rules/be-code-structure-rules.md`, `be-keycloak-authorization-rules.md` (Java); `backend-nodejs-coding-rules.md` (Node). Comment tiếng Việt, log tiếng Anh, UTF-8 không BOM.
- `aiTaskService.ts` đã đủ 400 dòng: không thêm dòng. Hàm ≤ 40 dòng, ≤ 4 tham số.
- Không ghi giá trị secret vào repo hay log.
- URL MCP là HTTP nội bộ cluster (người dùng duyệt ngày 2026-12-25).
- Không xử lý task bị mất khi deploy hoặc crash.
- Secret trên cluster đã đặt xong (spec mục 6).
- Chưa thử trong phiên cloud: Maven tải được artifact `core-*` hay không. Nếu `./mvnw test` lỗi tải dependency thì dừng và báo.

## Review Focus

1. `agentCode` chứa ký tự đường dẫn (`../x`) → 400, không tạo thư mục (Task 3).
2. `<workspaceRoot>/<agentCode>` là symlink trỏ ra ngoài → 400 (Task 3).
3. Hai request cùng lúc cho một agent chưa có thư mục → cả hai chạy (Task 3).
4. Agent `EXPLORE_IDEA` không tìm được run nào tốt nhất, trả `bestRunId: null` → job `COMPLETED` (Task 1).
5. Thiếu `TRADEBOT_MCP_TOKEN` → không gửi header `Bearer` rỗng; agent bị chặn ở preflight (Task 4).

---

### Task 1: Schema kết quả dạng chặt, playbook version 2

**Repo:** `trade-bot-mcrs`. **Package:** `modules/aijob/infrastructure/config`, `resources/playbooks`

**Files:**
- Modify: `src/main/resources/playbooks/{REVIEW_RUN,REPLY_THREADS,COMPARE_RUNS,DRAFT_RULE,EXPLORE_IDEA}.json`
- Modify: `modules/aijob/infrastructure/config/AiPlaybookSeeder.java` (hàm `validate`)
- Test: `src/test/java/.../modules/aijob/infrastructure/config/AiPlaybookSeederTest.java`

**Produces:** năm playbook `version = 2`; `CHAT_SESSION` giữ `version = 1`. `AiJobCommandService` đã tự lấy bản `ACTIVE` cao nhất, không sửa.

- [ ] **Step 1: Sửa test.** Trong `seedsSixActivePlaybooksOnceWithoutOverwritingExistingContent`: khoá mong đợi là `CHAT_SESSION:1` và năm loại còn lại `:2`; `assertRequired` đọc version 2; `EXPLORE_IDEA` có `required` = `experimentId, bestRunId, summary, passCount`. Thêm ba test:

```java
@Test
void jobSchemasAreStrictForTheModel() { /* seed, rồi assertStrict mọi playbook trừ CHAT_SESSION */ }

private static void assertStrict(Object node) {
    if (!(node instanceof Map<?, ?> schema)) return;
    if (schema.get("properties") instanceof Map<?, ?> properties) {
        assertThat(schema.get("additionalProperties")).isEqualTo(false);
        assertThat(schema.get("required")).asInstanceOf(InstanceOfAssertFactories.LIST)
                .containsExactlyInAnyOrderElementsOf(properties.keySet());
        properties.values().forEach(AiPlaybookSeederTest::assertStrict);
    }
    assertStrict(schema.get("items"));
}

@Test
void addsVersionTwoNextToAStoredVersionOne() {
    // nạp sẵn REVIEW_RUN:1 vào map giả, gọi seed()
    // persisted chứa cả REVIEW_RUN:1 (cùng đối tượng cũ) và REVIEW_RUN:2
}

@Test
void exploreIdeaAcceptsAResultWithoutABestRun() {
    // result: experimentId="e1", bestRunId=null (dùng HashMap), summary="s", passCount=0
    // new NetworkntParamSchemaValidator(new ObjectMapper()).validate(schemaJson, result, "result") -> isEmpty()
}
```

- [ ] **Step 2: Chạy** `./mvnw test -Dtest=AiPlaybookSeederTest`. Expected: FAIL (thiếu khoá `:2`).
- [ ] **Step 3: Sửa.** Năm file JSON: `"version": 2`; mọi object (kể cả `items` của `skipped`) thêm `"additionalProperties": false`; `EXPLORE_IDEA.bestRunId` thành `{"type": ["string", "null"]}` và nằm trong `required`. Trong `validate`: `data.version() != 1` thành `data.version() < 1`.
- [ ] **Step 4: Chạy** `./mvnw test`. Expected: PASS toàn bộ.
- [ ] **Step 5: Commit** `fix: make AI job result schemas strict and publish playbook version 2`

---

### Task 2: Địa chỉ giữa các service

**Repo:** `trade-bot-mcrs`, `ai-agent-mcrs`. **Package:** `cicd/k8s` (chỉ cấu hình, không có test đơn vị; kiểm thật ở Task 6)

**Files:**
- Modify: `trade-bot-mcrs/cicd/k8s/config.env`, `trade-bot-mcrs/cicd/k8s/secret.keys`
- Modify: `ai-agent-mcrs/cicd/k8s/config.env`

- [ ] **Step 1: `trade-bot-mcrs`.** `AI_AGENT_MCRS_BASE_URL=http://ai-agent-mcrs:31001/ai-agent-mcrs`. Trong `secret.keys` bỏ `# ` trước `TRADEBOT_MCP_CLIENT_SECRET` (khoá đã có trên cluster).
- [ ] **Step 2: `ai-agent-mcrs`.** `AGENT_SDK_BASE_URL=http://ai-agent-sdk-service:8080/ai-agent-sdk-service`; thêm `TRADE_BOT_MCRS_BASE_URL=http://trade-bot-mcrs:80/trade-bot-mcrs`.
- [ ] **Step 3: Kiểm** `grep -n "BASE_URL" cicd/k8s/config.env` ở cả hai repo. Expected: đúng ba giá trị trên, không còn `31030` hay `:8080/ai-agent-mcrs`.
- [ ] **Step 4: Commit** ở mỗi repo `fix: point the AI job chain at the services that exist`

---

### Task 3: Thư mục làm việc mặc định theo agent

**Repo:** `ai-agent-sdk-service`. **Package:** `modules/ai-task`

**Files:**
- Modify: `src/modules/ai-task/aiTaskServiceOperations.ts`
- Test: `src/modules/ai-task/aiTaskService.test.ts`

**Interfaces:**
- Consumes: fake `AgentRuntime` của plan runtime Task 6 (thư mục chạy là `request.workingDirectory`).
- Produces: chữ ký `withWorkspaceDirectory(input: AiTaskExecuteInput): Promise<AiTaskExecuteInput>` giữ nguyên; thêm `private defaultAgentDirectory(agentCode: string, provider?: AgentProvider): Promise<string>`. `validateTaskWorkingDirectory` không đổi (API health vẫn bắt buộc thư mục).

- [ ] **Step 1: Sửa test.** Xoá ba test `... rejects an omitted workingDirectory ...`, thêm (dùng lại `createService`, `mkdtemp` như các test cạnh đó):

| Test | Assert |
|---|---|
| `executeTask runs in a per-agent folder when workingDirectory is omitted` | `COMPLETED`; thư mục chạy = `path.join(await realpath(workspaceRoot), "reviewer")` |
| `executeTaskStream and startTask default the folder too` | cùng đường dẫn đó |
| `rejects an unsafe agent code without creating a folder` | `agentCode: "../escape"` → `statusCode 400`; `readdir(workspaceRoot)` rỗng; runtime không được gọi |
| `answers 404 for an unknown agent without creating a folder` | `statusCode 404`; `readdir(workspaceRoot)` rỗng |
| `rejects a per-agent folder that links outside the workspace` | symlink `<root>/reviewer` ra ngoài (junction trên win32) → `statusCode 400`; runtime không được gọi |
| `two omitted-directory runs for one agent both succeed` | `Promise.all` hai `executeTask` → cả hai `COMPLETED` |

- [ ] **Step 2: Chạy** `node --test --import tsx src/modules/ai-task/aiTaskService.test.ts`. Expected: FAIL với `Working directory is required`.
- [ ] **Step 3: Cài đặt.** Chỉ khi `input.workingDirectory === undefined`: kiểm `agentCode` khớp `^[a-z0-9][a-z0-9_-]*$` (sai: `HttpError(400, "Invalid agent code.")`), tìm agent bằng `agentRepository.findByCode` (không có: `HttpError(404, ...)`), `mkdir` đệ quy `<workspaceRoot>/<agentCode>`, rồi đưa qua `resolveWorkspaceDirectory` để giữ kiểm tra thoát khỏi workspace.
- [ ] **Step 4: Chạy** lệnh Step 2, rồi `npm run typecheck && npm run lint && npm run arch:check && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `feat: default the working directory to a per-agent folder`

---

### Task 4: Agent `tradebot-analyst`

**Repo:** `ai-agent-sdk-service`. **Package:** `agent-home`, `config`, `cicd`

**Files:**
- Create: `agent-home/agents/tradebot-analyst/{agent.json,agent.toml,AGENTS.md,codex/config.toml,codex/agent-runtime.toml}`
- Modify: `src/config/codexProperties.ts`, `cicd/k8s/{config.env,secret.keys,secret.example.env}`, `.env.example`
- Test: `src/integrations/codex/AgentHomeTemplates.test.ts`, `src/config/env.test.ts`

**Interfaces:**
- Consumes: plan runtime Task 5 (`McpConfigResolver` hiểu `bearer_token_env_var`; `AgentHomeTemplates.test.ts`).
- Produces: agent code `tradebot-analyst`, MCP server tên `tradebot`; biến `TRADEBOT_MCP_URL`, `TRADEBOT_MCP_TOKEN`.

- [ ] **Step 1: Viết test.** `context(dir)` dựng như trong `mcpConfigResolver.novelTranslate.test.ts`, với `dir` = `agent-home/agents/tradebot-analyst/codex`.

```ts
test("tradebot-analyst declares its required tradebot tools and a 30 minute limit", async () => {
  const config = await new RuntimeConfigLoader().load(dir);
  assert.equal(config.executionTimeoutMs, 1_800_000);
  assert.equal(config.mcpRequirements?.tradebot?.required, true);
  assert.equal(config.mcpRequirements?.tradebot?.requiredTools.length, 11);
});

test("tradebot MCP takes its url and token from the environment", async () => {
  // env: TRADEBOT_MCP_URL="http://tradebot.test/mcp", TRADEBOT_MCP_TOKEN="t-secret"
  assert.equal(entry?.url, "http://tradebot.test/mcp");
  assert.equal(entry?.headers?.Authorization, "Bearer t-secret");
});

test("tradebot MCP sends no Authorization header without a token", async () => {
  // env chỉ có TRADEBOT_MCP_URL
  assert.equal(entry?.headers?.Authorization, undefined);
});

// env.test.ts
assert.equal(config.agentCli.codex.TRADEBOT_MCP_URL, "http://tradebot.test/mcp");
assert.equal(config.agentCli.codex.TRADEBOT_MCP_TOKEN, "t-secret");
```

- [ ] **Step 2: Chạy** `node --test --import tsx src/integrations/codex/AgentHomeTemplates.test.ts src/config/env.test.ts`. Expected: FAIL (không có thư mục agent).
- [ ] **Step 3: Tạo template.**

`agent.json`:
```json
{ "code": "tradebot-analyst", "name": "Tradebot Analyst", "default_provider": "codex",
  "providers": ["codex"], "skills": [], "mcp": ["tradebot"] }
```

`agent.toml`: `code`, `name`, `default_provider`, `providers` như `agent.json`.

`codex/config.toml`:
```toml
model_provider = "OpenAI"
model = "gpt-6-luna"
model_reasoning_effort = "xhigh"
cli_auth_credentials_store = "file"

[mcp_servers.tradebot]
url = "${TRADEBOT_MCP_URL}"
bearer_token_env_var = "TRADEBOT_MCP_TOKEN"

[model_providers.OpenAI]
requires_openai_auth = true
name = "OpenAI"
base_url = "https://9router.169.58.153.62.nip.io/v1"
```

`codex/agent-runtime.toml`: chép đúng khối ở spec mục 5.3 (timeout 1800000, 11 tool).

`AGENTS.md`: frontmatter `name`, `description`, `required_mcp: [tradebot]`; bốn luật: chỉ dùng tool `tradebot_*` (không tự gọi REST); luôn truyền `jobId` lấy từ prompt; không duyệt, không tắt setup; câu trả lời cuối là JSON đúng schema.

- [ ] **Step 4: Cấu hình.** Thêm hai biến vào `MCP_AGENT_CLI_ENVIRONMENT_NAMES`. `config.env`: `TRADEBOT_MCP_URL=http://trade-bot-mcrs:80/trade-bot-mcrs/mcp`. `secret.keys`: thêm `# TRADEBOT_MCP_TOKEN` (để comment: thiếu khoá không được chặn deploy). `secret.example.env`, `.env.example`: thêm khoá với giá trị rỗng.
- [ ] **Step 5: Chạy** lệnh Step 2, rồi `npm run arch:check && npm test`. Expected: PASS.
- [ ] **Step 6: Commit** `feat: add the tradebot-analyst agent`

---

### Task 5: Giữ `errorMessage` mà translate đang nhận

**Repo:** `ai-agent-sdk-service`. **Package:** `modules/ai-task`

**Files:**
- Test: `src/modules/ai-task/aiTaskCallbackService.test.ts`

**Consumes:** plan runtime Task 6 (`errorMessage = payload.errorMessage || execution.errorMessage || stderr || errorCode`).

- [ ] **Step 1: Viết test** `callback keeps the errorMessage values the translate service reads`, dựng callback như test `callback service parses final Codex agent message...`, chạy ba trường hợp `FAILED`:

| `execution` | `errorMessage` trong body |
|---|---|
| `errorCode: "TASK_ERROR"` | `TASK_ERROR` |
| `errorCode: "OUTPUT_SCHEMA_INVALID"` | `OUTPUT_SCHEMA_INVALID` |
| `errorCode: "MODEL_ERROR"`, `errorMessage: "Error running remote compact task: boom"` | `Error running remote compact task: boom` |

- [ ] **Step 2: Chạy** `node --test --import tsx src/modules/ai-task/aiTaskCallbackService.test.ts`. Expected: PASS. FAIL nghĩa là plan runtime Task 6 lệch: sửa `aiTaskCallbackService.ts` cho đúng thứ tự trên.
- [ ] **Step 3: Commit** `test: pin the callback error messages used by novel translation`

---

### Task 6: Kiểm chạy thật (sau khi người dùng merge và deploy)

**Package:** không có code. Mọi bước ghi lại kết quả thật; bước hỏng thì dừng, báo, không sửa trên cluster.

- [ ] **Step 1:** `GET /v1/admin/ai-agents/tradebot-analyst/health?workingDirectory=/app/.codex-workspaces` (role `AI_SDK_ADMIN`). Expected: MCP `tradebot` `UP`, `missingTools` rỗng.
- [ ] **Step 2:** `POST /v1/ai-jobs` loại `REVIEW_RUN` cho một lần chạy đã xong. Expected: job dùng playbook version 2, kết thúc `COMPLETED`, review xuất hiện. Nếu hỏng, xem log theo thứ tự trade bot → `ai-agent-mcrs` → SDK service.
- [ ] **Step 3:** Tạo job thứ hai rồi bấm dừng. Expected: task bên SDK `CANCELED`.
- [ ] **Step 4:** Chạy một chương dịch có bước resume thread. Expected: pipeline hoàn tất.

---

## Đối chiếu checklist review

Đây là đối chiếu trên thiết kế của plan, chưa phải kết quả chạy. Người làm kiểm lại sau khi code.

**Java (mục 12, chỉ Task 1 có code):**

- [x] Class đúng tầng và package: sửa `AiPlaybookSeeder` tại `infrastructure/config`, không thêm class.
- [x] Trạng thái, dữ liệu có hình dạng: không thêm; `outputSchema` vẫn là JSON Schema dạng `Map` như hiện có.
- [x] Method ≤ 40 dòng, class ≤ 400 dòng, không thêm dependency.
- [x] Không endpoint, cache, mã lỗi mới.
- [x] Có test cho code đã sửa; Task 1 Step 4 chạy `./mvnw test`.
- Không áp dụng: phân trang, job nền, mapping.

**Node (Task 3, 4, 5):**

- [x] File ≤ 400 dòng (không chạm `aiTaskService.ts`), hàm ≤ 40 dòng, ≤ 4 tham số.
- [x] Không file nguồn mới; test nằm cạnh code.
- [x] Token chỉ đi qua biến môi trường; không log giá trị.
- [x] `npm run arch:check`, `npm test` chạy ở Task 3 và 4.
