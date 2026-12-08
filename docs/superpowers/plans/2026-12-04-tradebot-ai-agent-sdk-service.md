# ai-agent-sdk-service: huỷ task và agent `tradebot-analyst` — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm API huỷ task đang chạy (dừng tiến trình CLI, trạng thái `CANCELLED`, vẫn gửi callback) và khai báo agent `tradebot-analyst` dùng MCP `TradebotMcp`.

**Architecture:** `AiTaskService.startTask` đăng ký một `AbortController` theo `taskId` trong `TaskAbortRegistry`; signal đi qua `runTask` → `AgentRuntime.execute` → `CliProcessRunner.run`, nơi nó giết cả nhóm tiến trình. Route huỷ nằm trên router nội bộ `/v1/internal/ai/tasks` do plan migration tạo. Agent mới là một thư mục trong `agent-home/source/agents/` theo mẫu `facebook-agent`, sinh bằng `npm run agent-home:sync`.

**Tech Stack:** Node.js 24, TypeScript, Express 5, `node:test` + `tsx`, Mongo (repository có sẵn).

**Spec:** `docs/superpowers/specs/tradebot/ai-agent-sdk-service.md`. Rule: `docs/standards/rules/backend-nodejs-coding-rules.md`. Phụ thuộc: `docs/superpowers/plans/2026-12-04-ai-agent-sdk-service-migration.md` Task 4 (router nội bộ, role `AI_SDK_SERVICE`) phải xong trước Task 2.

**Nhánh:** `feature/20261204_tradebot_ai_task_cancel` trong `services/ai-agent-sdk-service`.

## Global Constraints

- Đường dẫn huỷ: `POST /v1/internal/ai/tasks/runs/{taskId}/cancel`, role `AI_SDK_SERVICE`.
- Task đã kết thúc: 200, không đổi gì. Không tồn tại: 404 theo envelope Problem Details hiện có.
- Task huỷ vẫn gửi callback với `status: "CANCELLED"`.
- Lưu `cancelledAt` và `cancelledBy` (= claim `azp` của token).
- `TRADEBOT_MCP_TOKEN` chỉ lấy từ env/Secret; không ghi vào repo, không xuất hiện trong log.
- `execution_timeout_ms` của `tradebot-analyst` ≥ 1 800 000 (30 phút).
- `npm run typecheck` và `npm test` pass.

## Review Focus

1. Huỷ đúng lúc task vừa kết thúc → hai lần ghi trạng thái, hai callback. Bên nào ghi trước thắng; chỉ một callback. Task 1 test `cancel racing with completion sends one callback`.
2. CLI sinh tiến trình con (MCP stdio, shell) không chết khi giết tiến trình cha → `detached: true` và giết theo nhóm (`process.kill(-pid)`), trên Windows dùng `taskkill /T /F`. Task 1.
3. Huỷ task không có trong registry (pod khác, pod đã khởi động lại) nhưng DB vẫn `RUNNING` → chuyển `CANCELLED` trong DB và gửi callback, không 404. Task 2.
4. `executeTask` đồng bộ (`/execute`) không đăng ký abort → huỷ không dừng được; ghi rõ chỉ task chạy qua `startTask` huỷ được. Task 2.
5. Header MCP chứa token bị log khi preflight lỗi → test log không chứa giá trị token. Task 3.

---

### Task 1: Abort tới tận tiến trình CLI

**Files:**
- Create: `src/modules/ai-task/taskAbortRegistry.ts`
- Modify: `src/modules/agent-runtime/cliProcessRunner.ts` (thêm `signal`, kết quả `aborted`)
- Modify: `src/modules/agent-runtime/agentRuntime.ts` (`AgentExecutionRequest.signal?: AbortSignal`; `AgentExecutionStatus` thêm `"CANCELLED"`)
- Modify: `src/modules/agent-runtime/agentCliRuntime.ts:60-145` (truyền `request.signal` vào cả 3 chỗ `runner.run`; `aborted` → status `CANCELLED`, không retry)
- Modify: `src/modules/ai-task/aiTaskService.ts` (union status thêm `"CANCELLED"`; `startTask` đăng ký/gỡ abort; `cancelTask`)
- Modify: `src/modules/ai-task/aiTaskRunRepository.ts`, `mongoAiTaskRunRepository.ts` (`cancel`)
- Test: `cliProcessRunner.test.ts`, `aiTaskService.test.ts`, `mongoAiTaskRunRepository.test.ts`

**Interfaces:**
- Produces:
  - `CliRunRequest.signal?: AbortSignal`; `CliExecutionResult.aborted: boolean`.
  - `class TaskAbortRegistry { register(taskId: string): AbortSignal; abort(taskId: string): boolean; release(taskId: string): void }`.
  - `AiTaskRunRepository.cancel(taskId: string, cancelledBy: string, cancelledAt: string): Promise<boolean>` — đổi `RUNNING` → `CANCELLED` có điều kiện (`findOneAndUpdate({taskId, status:"RUNNING"})`), trả `true` nếu chính lệnh này đổi.
  - `AiTaskRunRepository.complete`/`fail` chỉ ghi khi đang `RUNNING`, trả `Promise<boolean>`.
  - `AiTaskService.cancelTask(taskId: string, cancelledBy: string): Promise<{ taskId: string; status: AiTaskRunStatus; changed: boolean }>`; ném `NotFoundError` (lớp lỗi 404 hiện có của service) khi không có task.

- [ ] **Step 1: Test runner**

```ts
test("abort signal kills the process tree and reports aborted", async () => {
  const controller = new AbortController();
  const runner = new CliProcessRunner();
  const pending = runner.run({ command: process.execPath, args: ["-e", "setInterval(()=>{},1000)"], cwd: process.cwd(), env: process.env, signal: controller.signal });
  setTimeout(() => controller.abort(), 100);
  const result = await pending;
  assert.equal(result.aborted, true);
  assert.equal(result.timedOut, false);
});

test("already aborted signal does not spawn", async () => {
  const controller = new AbortController(); controller.abort();
  const result = await new CliProcessRunner().run({ command: process.execPath, args: ["-e", ""], cwd: process.cwd(), env: process.env, signal: controller.signal });
  assert.equal(result.aborted, true);
  assert.equal(result.exitCode, null);
});
```

- [ ] **Step 2: Chạy, xác nhận lỗi** — Run: `node --import tsx --test src/modules/agent-runtime/cliProcessRunner.test.ts` → FAIL (`aborted` undefined).

- [ ] **Step 3: Sửa `CliProcessRunner.run`**

Spawn với `detached: process.platform !== "win32"`. Hàm `killTree(child)`: Linux `process.kill(-child.pid, "SIGTERM")`, sau 5 s còn sống thì `SIGKILL`; Windows `spawn("taskkill", ["/pid", String(child.pid), "/T", "/F"])`. Dùng `killTree` cho cả timeout. `signal.addEventListener("abort", …, { once: true })`, gỡ listener khi settle.

- [ ] **Step 4: Test service**

Trong `aiTaskService.test.ts`, dùng runtime giả chờ `signal` abort rồi trả `{ status: "CANCELLED" }`, repository trong bộ nhớ (`InMemoryAiTaskRunRepository`), callback giả đếm lần gọi:

```ts
test("cancelTask stops a running task, marks CANCELLED and sends one callback", async () => {
  const { service, callbacks, repo } = buildServiceWithBlockingRuntime();
  const run = await service.startTask(input({ callbackUrl: "http://cb" }));
  const res = await service.cancelTask(run.taskId, "ai-agent-mcrs");
  assert.deepEqual(res, { taskId: run.taskId, status: "CANCELLED", changed: true });
  await waitFor(() => callbacks.length === 1);
  assert.equal(callbacks[0].status, "CANCELLED");
  const saved = await repo.findById(run.taskId);
  assert.equal(saved?.status, "CANCELLED");
  assert.equal(saved?.cancelledBy, "ai-agent-mcrs");
});

test("cancelTask on finished task returns changed=false and sends no callback", async () => { /* status COMPLETED → changed false, callbacks.length giữ nguyên */ });
test("cancelTask on unknown task throws NotFoundError", async () => { /* assert.rejects(..., NotFoundError) */ });
test("cancelTask on RUNNING task missing from registry still cancels in DB", async () => { /* repo.create trực tiếp, registry trống → CANCELLED, 1 callback */ });
test("cancel racing with completion sends one callback", async () => { /* runtime trả COMPLETED ngay khi abort; tổng callback = 1 */ });
```

- [ ] **Step 5: Chạy, xác nhận lỗi**, rồi **cài đặt**:
  - `startTask`: `const signal = this.abortRegistry.register(taskId)`; truyền `signal` xuống `executeTaskStream`/`runTask`/`runtime.execute`; `finally` → `release(taskId)`.
  - Nhánh `.then`: `const changed = await repo.complete(...)`; chỉ gửi callback khi `changed`. Nhánh `.catch` tương tự với `fail`.
  - `cancelTask`: tìm task (không có → `NotFoundError`); không `RUNNING` → `{changed:false}`; `changed = await repo.cancel(...)`; `abortRegistry.abort(taskId)`; nếu `changed` gửi callback `{ taskId, status: "CANCELLED" }` (nhánh `.then` của task sẽ thấy `complete` trả `false` nên không gửi lần hai).
  - `AiTaskCallbackPayload.status` nhận thêm `"CANCELLED"`.

- [ ] **Step 6: Chạy** `npm run typecheck && npm test` → PASS.

- [ ] **Step 7: Commit** — `git commit -m "feat(ai-task): abort running cli process and cancel task"`

### Task 2: API huỷ trên router nội bộ

**Files:**
- Modify: `src/modules/ai-task/internalAiTask.routes.ts` (tạo bởi plan migration Task 4)
- Modify: `src/modules/ai-task/aiTask.controller.ts` (handler `cancelRun`)
- Test: `src/modules/ai-task/internalAiTask.routes.test.ts`

**Interfaces:**
- Consumes: `AiTaskService.cancelTask` (Task 1); middleware xác thực và `requireRole("AI_SDK_SERVICE")` của plan migration.
- Produces: `POST /v1/internal/ai/tasks/runs/:taskId/cancel` → 200 `{ taskId, status, changed }` theo envelope thành công hiện có.

- [ ] **Step 1: Test** (supertest + token giả theo cách test route nội bộ của plan migration):

```ts
test("cancel without token returns 401", ...);           // status 401, body type Problem Details
test("cancel with token lacking AI_SDK_SERVICE returns 403", ...);
test("cancel running task returns 200 CANCELLED", ...);   // body.data.status === "CANCELLED", cancelledBy lấy từ azp
test("cancel finished task returns 200 changed=false", ...);
test("cancel unknown task returns 404 problem", ...);
```

- [ ] **Step 2: Chạy, xác nhận lỗi** → 404 route.
- [ ] **Step 3: Cài đặt** — handler đọc `req.params.taskId`, `cancelledBy = req.auth.azp` (tên thuộc tính theo middleware của plan migration), gọi service. Không try/catch: lỗi đi qua error middleware.
- [ ] **Step 4: Chạy** `npm test` → PASS.
- [ ] **Step 5: Ghi vào README service:** chỉ task tạo bằng `POST /runs` (bất đồng bộ) huỷ được; `/execute` đồng bộ không huỷ được.
- [ ] **Step 6: Commit** — `git commit -m "feat(ai-task): add internal cancel endpoint"`

### Task 3: Agent `tradebot-analyst`

**Files:**
- Create: `agent-home/source/agents/tradebot-analyst/{agent.toml, agent.json, agent_sync.yaml, AGENTS.md}`
- Create: `agent-home/source/agents/tradebot-analyst/runtime/{codex,claude}.agent-runtime.toml`
- Create: `agent-home/source/agents/tradebot-analyst/settings/{codex.toml, claude.json}`
- Create: `agent-home/source/agents/tradebot-analyst/tools/{codex,claude}.yaml`
- Create: `agent-home/source/mcp/TradebotMcp.json` (cùng dạng các file trong `agent-home/source/mcp/`) và thêm mục vào `agent-home/source/mcp.json`
- Modify: `cicd/k8s/` (biến `TRADEBOT_MCP_TOKEN` lấy từ Secret `ai-agent-sdk-secret`; `TRADEBOT_MCP_URL` trong ConfigMap)
- Test: `src/modules/mcp/mcpConfigResolver.test.ts`, `src/modules/agent-runtime/runtimeConfigLoader.test.ts`

- [ ] **Step 1: Viết file agent** (copy cấu trúc `facebook-agent`, đổi tên):

```toml
# agent.toml
code = "tradebot-analyst"
name = "Tradebot Analyst"
default_provider = "codex"
providers = ["codex", "claude"]
```

```toml
# runtime/codex.agent-runtime.toml (claude giống hệt)
execution_timeout_ms = 1800000
required_mcp = ["TradebotMcp"]
```

```toml
# settings/codex.toml
[mcp_servers.TradebotMcp]
url = "${TRADEBOT_MCP_URL}"

[mcp_servers.TradebotMcp.http_headers]
Authorization = "Bearer ${TRADEBOT_MCP_TOKEN}"
```

```json
// settings/claude.json
{ "mcpServers": { "TradebotMcp": { "type": "http", "url": "${TRADEBOT_MCP_URL}", "headers": { "Authorization": "Bearer ${TRADEBOT_MCP_TOKEN}" } } } }
```

`agent.json`: `"skills": []`, `"mcp": ["TradebotMcp"]`. `TradebotMcp.json` khai báo `required_tools` đúng danh sách spec 1.3: `tradebot_list_rule_types`, `tradebot_get_run`, `tradebot_list_trades`, `tradebot_get_loss_analysis`, `tradebot_create_review`, `tradebot_list_awaiting_threads`, `tradebot_post_thread_message`, `tradebot_create_rule`, `tradebot_create_setup`, `tradebot_preview_rule`, `tradebot_create_run` (đúng khoá mà `RuntimeConfigLoader` đọc để sinh `[mcp_requirements.TradebotMcp] required_tools`; kiểm tra tên khoá trong `runtimeConfigLoader.ts` trước khi viết).

`AGENTS.md` (prompt chung, chi tiết từng loại job do tradebot gửi trong `prompt`): agent chỉ thao tác qua tool `tradebot_*`; luôn truyền `jobId` nhận trong prompt; không bịa số liệu, mọi nhận định dẫn `runId`/`tradeId`; trả kết quả cuối đúng `outputSchema` nhận trong prompt.

URL trong cụm: `TRADEBOT_MCP_URL=http://tradebot-mcp.dev-tool-application.svc.cluster.local:8080/mcp`.

- [ ] **Step 2: Test resolver mở rộng header và không lộ token**

```ts
test("expands TRADEBOT_MCP_TOKEN in http headers", () => {
  process.env.TRADEBOT_MCP_TOKEN = "tok-123";
  const cfg = resolveMcpServer({ url: "http://x/mcp", headers: { Authorization: "Bearer ${TRADEBOT_MCP_TOKEN}" } });
  assert.equal(cfg.headers?.Authorization, "Bearer tok-123");
});
test("preflight failure log does not contain header value", async () => { /* bắt logger, preflight với MCP lỗi, assert log không chứa "tok-123" */ });
test("tradebot-analyst runtime requires TradebotMcp tools", async () => { /* load generated runtime, required=true, required_tools đủ 11 tên */ });
```

Tên hàm resolver lấy theo export thật trong `mcpConfigResolver.ts` (đã có `expandEnvRecord` cho `headers`). Nếu log lộ giá trị thì che header trong chỗ log.

- [ ] **Step 3: Sinh và chạy**

Run: `npm run agent-home:sync && npm run typecheck && npm test`
Expected: `agent-home/generated/tradebot-analyst/{codex,claude}` có `config.toml`/`settings.json` với biến chưa mở rộng; test PASS.

- [ ] **Step 4: Test preflight với MCP giả** — dựng HTTP MCP giả bằng `@modelcontextprotocol/sdk` trong test (hoặc fake client theo test preflight có sẵn): thiếu `tradebot_create_run` → `BLOCKED_MCP`; đủ → `READY`.

- [ ] **Step 5: Commit** — `git commit -m "feat(agent-home): add tradebot-analyst agent using TradebotMcp"`

### Task 4: Kiểm tra trên dev

- [ ] Sau khi `tradebot-mcp` chạy: `GET /v1/admin/ai-agents/tradebot-analyst/health` → MCP `UP`, không thiếu tool.
- [ ] Tạo task dài bằng `POST /v1/internal/ai/tasks/runs`, gọi cancel: pod không còn tiến trình `codex`/`node` con (`kubectl exec … ps -ef`), callback nhận `CANCELLED`.

## Self-Review

- Spec 1.1 → Task 1, 2. Spec 1.2 → không đổi (ECB thuộc plan migration). Spec 1.3 → Task 3. Spec 2 → test ở Task 1–3, kiểm tra tay Task 4.
- Quyết định trong plan: dùng tên MCP `TradebotMcp` (theo quy ước tên server `FacebookMcp`), không phải `tradebot` như ví dụ trong spec; tool vẫn tên `tradebot_*`.
