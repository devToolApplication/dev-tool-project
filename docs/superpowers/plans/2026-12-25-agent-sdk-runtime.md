# Agent SDK Runtime Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thay hai runtime spawn CLI trong `ai-agent-sdk-service` bằng `@openai/codex-sdk` và `@anthropic-ai/claude-agent-sdk`, giữ đủ tham số hiện tại.

**Architecture:** Port `AgentRuntime` giữ nguyên. Hai adapter mới ở `src/integrations/{codex,claude}` đổi event của SDK thành `ProviderOutcome`; một policy thuần đổi tiếp thành `AgentExecutionResult`. `main.ts` lắp ghép.

**Tech Stack:** TypeScript (NodeNext, ESM), `node:test`, Codex SDK 0.180.0, Claude Agent SDK 0.3.357.

**Spec:** `docs/superpowers/specs/2026-12-25-agent-sdk-runtime-design.md`

Mọi đường dẫn dưới đây tính từ `services/ai-agent-sdk-service` (commit gốc `acbd323`).

## Global Constraints

- Nhánh trong repo service: `feature/20261225_agent_sdk_runtime`, tách từ `master`. Chỉ push khi người yêu cầu đồng ý.
- Trước khi code đọc `docs/standards/rules/backend-nodejs-coding-rules.md` (repo cha): file mới đặt tên PascalCase, hàm ≤ 40 dòng, ≤ 4 tham số, không `any`, không `!`, không `JSON.parse` (dùng `JsonCodec`), comment tiếng Việt, log/error tiếng Anh.
- Phiên bản ghim: `@openai/codex-sdk@0.180.0`, `@anthropic-ai/claude-agent-sdk@0.3.357`, `@anthropic-ai/sdk@1.25.0`, `@modelcontextprotocol/sdk@^1.29.0`.
- Token không được xuất hiện trong argv, log hay response. stderr của provider không được trả ra ngoài (`stderr` của kết quả luôn là `""`).
- `src/modules/ai-task/aiTaskService.ts` đang đúng 400 dòng (mức tối đa): không thêm dòng.
- Test CLI giả của Codex cần shebang POSIX: đặt `{ skip: process.platform === "win32" }`.
- Cài đặt trong phiên cloud: `NODE_AUTH_TOKEN="$GITHUB_TOKEN" npm ci` (không in token).
- Baseline: `npm test` = 253 pass, 3 skip, 0 fail (+10 test script). `npm run lint` đang fail 2 lỗi trong `agentCliRuntime.test.ts` (file này bị xoá ở Task 6). `typecheck`, `arch:check`, `verify:openapi` pass.

## Review Focus

1. Codex phát event `error` khi tự kết nối lại rồi vẫn xong → phải là `COMPLETED` (Task 3).
2. CLI không chịu thoát khi nhận SIGTERM → task vẫn kết thúc `TIMEOUT`, không giữ slot hàng đợi (Task 3).
3. CLI thoát mã 0 mà không có event kết thúc → `FAILED`, không phải thành công rỗng (Task 3, 4).
4. Claude báo lỗi API bằng `subtype: "success"` + `is_error: true` → `FAILED`, không có `finalText` (Task 4).
5. Agent home tự tạo còn header `Bearer ${X}` → task `FAILED` với message bắt đầu bằng `BLOCKED_CONFIG:`, không spawn, không gửi chuỗi chưa bung (Task 3).

## Sự thật đã kiểm chứng (không cần dò lại)

- `codex` 0.180.0: `sandboxMode: "danger-full-access"` + `approvalPolicy: "never"` chạy được tool MCP như cờ bypass; thiếu hai tuỳ chọn thì tool call bị huỷ.
- `codex` 0.180.0 tự dọn tiến trình MCP con và cháu khi nhận SIGTERM. Không cần wrapper.
- MCP server được mở ở thư mục `--cd`, dù SDK không đặt `cwd` cho tiến trình `codex`.
- MCP server giả phải trả lỗi `-32601` cho method lạ (`server/discover`), nếu không Codex bỏ server.
- Claude SDK: prompt qua stdin, giao thức `stream-json` hai chiều. Không đặt `systemPrompt` thì SDK gửi prompt rỗng `[""]`. `env` truyền vào thay hẳn `process.env`.
- Với `spawnClaudeCodeProcess`, message lỗi của SDK không kèm stderr: adapter tự thu.
- `agentHomeTemplateSync` ghi đè `config.toml` mỗi lần khởi động (`cp force`).
- Cài hai SDK phải cùng một lệnh với MCP SDK mới, nếu không `npm` báo `ERESOLVE`.

---

### Task 1: Nâng phụ thuộc

**Package:** gốc service, `modules/mcp`

**Files:**
- Modify: `package.json`, `package-lock.json`, `.dockerignore`
- Create: `test/fixtures/fake-mcp-server.mjs`, `src/modules/mcp/mcpHealthChecker.test.ts`

**Produces:** `test/fixtures/fake-mcp-server.mjs <logPath>`: MCP stdio có một tool `write_thing`; ghi `PID <pid>` và `CALLED <tool>` vào `logPath`.

- [ ] **Step 1: Viết fixture**

```js
// MCP stdio giả. Trả -32601 cho method lạ để client lùi về `initialize`.
import { appendFileSync } from "node:fs";
import readline from "node:readline";

const logPath = process.argv[2];
appendFileSync(logPath, `PID ${process.pid}\n`);
const lines = readline.createInterface({ input: process.stdin });
lines.on("line", (line) => {
  const message = JSON.parse(line);
  if (message.id === undefined) return;
  if (message.method === "tools/call") appendFileSync(logPath, `CALLED ${message.params.name}\n`);
  const results = {
    initialize: () => ({ protocolVersion: message.params.protocolVersion, capabilities: { tools: {} }, serverInfo: { name: "fake", version: "1" } }),
    "tools/list": () => ({ tools: [{ name: "write_thing", description: "writes", inputSchema: { type: "object", properties: {} } }] }),
    "tools/call": () => ({ content: [{ type: "text", text: "done" }] })
  };
  const result = results[message.method];
  const reply = result ? { result: result() } : { error: { code: -32601, message: "Method not found" } };
  process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", id: message.id, ...reply })}\n`);
});
lines.on("close", () => process.exit(0));
```

- [ ] **Step 2: Viết test đặc tả trước khi nâng** `mcpHealthChecker.test.ts`, test `stdio health check lists the tools of a server`: gọi `new StdioMcpHealthChecker(5000).check(server)` với `server = { agentCode: "a", provider: "codex", name: "S", configured: true, transport: "stdio", command: process.execPath, args: [fixture, logPath], required: true, requiredTools: [], configHash: "h" }`.

```ts
assert.equal(result.connected, true);
assert.deepEqual(result.tools, ["write_thing"]);
```

- [ ] **Step 3: Chạy** `node --test --import tsx src/modules/mcp/mcpHealthChecker.test.ts`. Expected: PASS (đang dùng MCP SDK 0.5).
- [ ] **Step 4: Cài trong một lệnh** `npm install --save-exact @openai/codex-sdk@0.180.0 @anthropic-ai/claude-agent-sdk@0.3.357 @anthropic-ai/sdk@1.25.0 '@modelcontextprotocol/sdk@^1.29.0'`, rồi sửa `package.json` để MCP SDK là `^1.29.0` (`--save-exact` ghi số cứng) và chạy `npm install` lần nữa.
- [ ] **Step 5: Thêm vào `.dockerignore`** dòng `node_modules/@anthropic-ai/claude-agent-sdk-*` (binary 312 MB không dùng, service luôn trỏ tới binary của `claude-code`).
- [ ] **Step 6: Kiểm tra** `npm ci && npm run typecheck && npm run arch:check && npm test`. Expected: pass, 254 pass, 3 skip.
- [ ] **Step 7: Commit** `build: add the official agent SDKs and MCP SDK 1.x`

---

### Task 2: Phần dùng chung của hai adapter

**Package:** `modules/agent-runtime/domain`, `common/task`, `common/util`, `integrations/filesystem`

**Files:**
- Modify: `src/modules/agent-runtime/agentRuntime.ts`
- Create: `src/modules/agent-runtime/domain/model/ProviderOutcome.ts`, `domain/model/EventCapture.ts`, `domain/policy/ExecutionResultPolicy.ts` (+ `.test.ts`), `src/common/task/ExecutionDeadline.ts` (+ `.test.ts`), `src/common/util/JsonOutputUtils.ts` (+ `.test.ts`), `src/integrations/filesystem/RequestContextFile.ts`

**Produces:**

```ts
// agentRuntime.ts
export type AgentUsage = { inputTokens: number; outputTokens: number; cachedInputTokens: number };
// AgentExecutionResult thêm: finalText?: string; usage?: AgentUsage; errorMessage?: string;

// ProviderOutcome.ts
export type ProviderOutcome = {
  stdout: string;
  finalText?: string;
  structuredOutput?: unknown;   // chỉ Claude có sẵn
  threadId?: string;
  usage?: AgentUsage;
  errorMessage?: string;        // lỗi provider báo trong event: được trả ra ngoài
  diagnostics: string;          // stderr / message của SDK: chỉ để phân loại
  exitCode: number | null;      // 0 khi và chỉ khi thành công
  signal: NodeJS.Signals | null;
  timedOut: boolean;
  aborted: boolean;
  durationMs: number;
};

// EventCapture.ts
export const MAX_CAPTURED_OUTPUT_BYTES = 1_000_000;
export class EventCapture {
  constructor(onStdout?: (chunk: string) => void);
  append(event: unknown): void;   // một dòng JSON + "\n"; cắt theo byte; onStdout nhận đúng phần đã giữ
  toText(): string;
}

// ExecutionResultPolicy.ts
export function toExecutionResult(outcome: ProviderOutcome, request: AgentExecutionRequest, context: AgentRuntimeContext): AgentExecutionResult;
export function isSessionLost(request: AgentExecutionRequest, outcome: ProviderOutcome): boolean;
export function buildPrompt(prompt: string, requestContextFilePath: string | undefined): string;

// JsonOutputUtils.ts — bỏ rào ```json rồi JsonCodec.tryParse
export function parseJsonOutput(text: string): unknown | undefined;

// ExecutionDeadline.ts
export type ExecutionDeadline = {
  signal: AbortSignal;                                // abort khi hết giờ hoặc bị huỷ
  isTimedOut(): boolean;
  isAborted(): boolean;                               // người gọi huỷ
  waitUntilAbandoned(graceMs: number): Promise<void>; // resolve graceMs sau khi signal abort
  dispose(): void;
};
export function createExecutionDeadline(timeoutMs: number | undefined, callerSignal?: AbortSignal): ExecutionDeadline;

// RequestContextFile.ts — chuyển nguyên createRequestContextFile từ agentCliFiles.ts
export function createRequestContextFile(value: AgentExecutionRequest["requestContext"]): Promise<{ path: string; cleanup(): Promise<void> } | undefined>;
```

- [ ] **Step 1: Viết test cho policy** (`outcome()` là helper trả outcome thành công rồi ghi đè)

```ts
test("status and errorCode follow the outcome", () => {
  const cases = [
    [{}, "COMPLETED", undefined, 0],
    [{ exitCode: null, timedOut: true }, "TIMEOUT", "TIMEOUT", null],
    [{ exitCode: null, aborted: true }, "FAILED", "TASK_ERROR", null],
    [{ exitCode: 1, errorMessage: "MCP server disconnected" }, "FAILED", "MCP_ERROR", 1],
    [{ exitCode: 1, diagnostics: "model overloaded" }, "FAILED", "MODEL_ERROR", 1],
    [{ exitCode: 1, diagnostics: "boom" }, "FAILED", "CLI_ERROR", 1]
  ] as const;
  // assert status, errorCode, exitCode cho từng dòng; result.stderr luôn ""
});
test("structured output comes from finalText and must satisfy the schema", () => {
  // schema { type:"object", properties:{name:{type:"string"}}, required:["name"] }
  // finalText '```json\n{"name":"a"}\n```' → structuredOutput {name:"a"}
  // finalText '{"name":42}' → FAILED, OUTPUT_SCHEMA_INVALID, structuredOutput undefined
  // không có outputSchema → structuredOutput undefined
});
test("threadId prefers the requested thread", () => { /* request "t-req" thắng outcome "t-new" */ });
test("a lost or full session is only reported when resuming", () => {
  // threadId + exit 1 + diagnostics chứa "no rollout found" | "thread/resume failed" | "No conversation found with session ID" → true
  // errorMessage hoặc stdout chứa "Error running remote compact task" → true
  // không threadId, exit 0, timedOut, hoặc lỗi khác → false
});
```

- [ ] **Step 2: Viết test cho `parseJsonOutput`, `EventCapture`, `createExecutionDeadline`**: chuỗi có rào và không rào; text thường → `undefined`; 2 MB event → `toText()` đúng `1_000_000` byte và tổng byte `onStdout` bằng thế; timeout 50 ms → `isTimedOut()`; huỷ từ ngoài → `isAborted()`, không `isTimedOut()`; signal đã huỷ sẵn → `signal.aborted` ngay; `waitUntilAbandoned(20)` resolve sau khi abort.
- [ ] **Step 3: Chạy** `node --test --import tsx "src/modules/agent-runtime/domain/**/*.test.ts" "src/common/**/*.test.ts"`. Expected: FAIL, không tìm thấy module.
- [ ] **Step 4: Cài đặt** theo các chữ ký trên. Quy tắc giữ nguyên từ `agentCliOutput.ts` và `agentCliRuntime.ts`: thứ tự ưu tiên status, kiểm schema bằng `z.fromJSONSchema`, hai danh sách chuỗi mất session, nội dung `buildPrompt`.
- [ ] **Step 5: Chạy lại** lệnh Step 3 và `npm run typecheck`. Expected: PASS.
- [ ] **Step 6: Commit** `feat: add the shared outcome model for SDK runtimes`

---

### Task 3: Codex SDK runtime

**Package:** `integrations/codex`

**Files:**
- Create: `src/integrations/codex/CodexSdkRuntime.ts` (+ `.test.ts`, `.real.test.ts`), `src/integrations/codex/CodexConfigOverrides.ts` (+ `.test.ts`), `test/fixtures/fake-codex.mjs` (mode 755)
- Modify: `.dependency-cruiser.cjs`, `scripts/check-size.mjs`

**Consumes:** Task 2; `fake-mcp-server.mjs`.

**Produces:**

```ts
export type CodexSdkRuntimeOptions = {
  environment?: Readonly<Record<string, string>>;
  executablePath?: string;   // codexPathOverride, dùng cho test
  cancelGraceMs?: number;    // mặc định 5_000
};
export class CodexSdkRuntime implements AgentRuntime { constructor(options?: CodexSdkRuntimeOptions); }
export function loadCodexConfigOverrides(homeDirectory: string, environment: Readonly<Record<string, string>>): Promise<CodexOptions["config"]>;
```

- [ ] **Step 1: Cho phép `src/integrations`.** Trong `.dependency-cruiser.cjs`: `no-provider-imports-outside-integrations` dùng `pathNot: "^src/(modules/.+/)?integrations/"`; `domain-no-outer-layers` cấm thêm `^src/integrations/`. Thêm `"src/integrations/codex/CodexSdkRuntime.ts:execute"` vào `CONTRACT_METHODS`.
- [ ] **Step 2: Viết fixture**

```js
#!/usr/bin/env node
// codex giả: ghi lại đúng những gì SDK truyền, rồi phát event theo FAKE_CLI_MODE.
import { appendFileSync, readFileSync } from "node:fs";

const argv = process.argv.slice(2);
const mode = process.env.FAKE_CLI_MODE ?? "ok";
const emit = (event) => process.stdout.write(`${JSON.stringify(event)}\n`);
const fail = (message) => { process.stderr.write(`${message}\n`); process.exit(1); };
if (argv.includes("--help")) { process.stdout.write("  --effort <level>\n"); process.exit(0); } // codex 0.180.0 thật có --effort
const schemaAt = argv.indexOf("--output-schema");
const stdin = readFileSync(0, "utf8");
const contextPath = stdin.match(/Structured request context file:\n(.+)\n/)?.[1];
appendFileSync(process.env.FAKE_CLI_LOG, `${JSON.stringify({
  argv, stdin, env: process.env, pid: process.pid,
  schema: schemaAt < 0 ? undefined : readFileSync(argv[schemaAt + 1], "utf8"),
  context: contextPath ? readFileSync(contextPath, "utf8") : undefined
})}\n`);

const resuming = argv.includes("resume");
if (mode === "lost" && resuming) fail("Error: thread/resume: thread/resume failed: no rollout found for thread id gone (code -32600)");
if (mode === "full" && resuming) {
  emit({ type: "thread.started", thread_id: "t-full" });
  emit({ type: "turn.failed", error: { message: "Error running remote compact task: boom" } });
  process.exit(1);
}
if (mode === "model-error") fail("model overloaded");
if (mode === "ignore-sigterm") process.on("SIGTERM", () => {});
if (mode === "hang" || mode === "ignore-sigterm") setInterval(() => {}, 1000);
else answer();

function answer() {
  emit({ type: "thread.started", thread_id: "t-1" });
  emit({ type: "turn.started" });
  if (mode === "no-turn") return;
  if (mode === "reconnect") emit({ type: "error", message: "Reconnecting... 1/5" });
  if (mode === "big") for (let i = 0; i < 2000; i++) emit({ type: "item.completed", item: { id: `r${i}`, type: "reasoning", text: "x".repeat(1000) } });
  emit({ type: "item.completed", item: { id: "m", type: "agent_message", text: process.env.FAKE_CLI_TEXT ?? "{\"ok\":true}" } });
  emit({ type: "turn.completed", usage: { input_tokens: 1, cached_input_tokens: 0, output_tokens: 2 } });
}
```

- [ ] **Step 3: Viết test chuyển từ `agentCliRuntime.test.ts`.** Helper: `run(mode, requestOverrides, contextOverrides)` tạo thư mục tạm, chạy runtime với `environment: { PATH, FAKE_CLI_LOG, FAKE_CLI_MODE }`, trả `{ result, calls }`.

```ts
test("passes every setting to codex exec", ...)  // model "gpt-5", effort "high", threadId "t-9", outputSchema
  assert.equal(argv[0], "exec"); assert.equal(argv[1], "--experimental-json");
  assert.equal(argv[argv.indexOf("--cd") + 1], "/work");
  assert.equal(argv[argv.indexOf("--model") + 1], "gpt-5");
  assert.equal(argv[argv.indexOf("--effort") + 1], "high");
  assert.ok(argv.includes("--skip-git-repo-check"));
  assert.deepEqual(JSON.parse(schema), outputSchema);
  assert.deepEqual(argv.slice(-3), ["resume", "--", "t-9"]);
  assert.equal(stdin, "review this");
  assert.equal(env.CODEX_HOME, home); assert.equal(env.CODEX_PROJECT_HOME, home);
  assert.equal(env.CODEX_AUTH_CREDENTIALS_STORE, "file");
test("sandbox and approvals are opened only for agents with MCP requirements", ...)
  // có requirements: "--sandbox","danger-full-access" và 'approval_policy="never"'; không có: cả hai vắng
test("child env holds only the allowlisted variables and no secret reaches argv", ...)
  // environment thêm CODEX_API_KEY="k-1"; process.env.MONGODB_URI đặt sẵn
  // env.CODEX_API_KEY === "k-1"; env.MONGODB_URI === undefined; argv.join(" ") không chứa "k-1"
test("a long prompt goes on stdin", ...)          // "soát ".repeat(50_000); mọi argv < 1000 ký tự
test("request context is written to a file the prompt points at", ...)
  // stdin chứa "Structured request context file:", không chứa '"campaignId": "camp-1"'; context chứa nó
test("reports answer, thread, usage and JSON lines", ...)
  // finalText '{"ok":true}', threadId "t-1", usage {inputTokens:1,outputTokens:2,cachedInputTokens:0},
  // stdout: mỗi dòng parse được JSON; onStdout nhận cùng nội dung
test("starts a new thread when the session is gone or full", ...)  // mode lost, full: 2 lần gọi, lần 2 không "resume", threadId "t-1"
test("does not retry other failures", ...)        // model-error: 1 lần gọi, FAILED, MODEL_ERROR, result không chứa stderr
test("a reconnect notice followed by a finished turn is a success", ...)  // COMPLETED, errorMessage undefined
test("exit 0 without a finished turn is a failure", ...)          // no-turn → FAILED
test("an answer past the output cap is still returned", ...)      // big: finalText đủ, byteLength(stdout) <= 1_000_000
test("times out", ...)                             // hang, executionTimeoutMs 500 → TIMEOUT, pid đã chết
test("gives up on a CLI that ignores SIGTERM", ...) // ignore-sigterm, cancelGraceMs 200 → TIMEOUT trong < 3 s; test tự SIGKILL pid
test("does not start when already cancelled", ...)  // calls rỗng, FAILED, TASK_ERROR
```

- [ ] **Step 4: Viết test cho `loadCodexConfigOverrides`**

```ts
// url = "${NOVEL_TRANSLATE_MCP_URL}" + bearer_token_env_var
assert.deepEqual(overrides, { mcp_servers: { NovelTranslateMcp: { url: "https://x.invalid/mcp" } } });
// không có config.toml hoặc không placeholder → undefined
// "[mcp_servers.F.http_headers]\nAuthorization = \"Bearer ${TOKEN}\"" → rejects /BLOCKED_CONFIG/
// placeholder trong env, args, command, headers, bearer_token → cũng rejects /BLOCKED_CONFIG/
```

- [ ] **Step 5: Chạy** `node --test --import tsx "src/integrations/codex/*.test.ts"`. Expected: FAIL, không tìm thấy module.
- [ ] **Step 6: Cài đặt `CodexConfigOverrides.ts`.** Đọc bằng `smol-toml`; chỉ `mcp_servers.<name>.url` được bung và đưa vào overrides. Lỗi là `Error("BLOCKED_CONFIG: …")` chỉ nêu tên server và tên biến; `AgentExecutionResult` không có status này nên task thành `FAILED` với message đó.
- [ ] **Step 7: Cài đặt `CodexSdkRuntime.ts`.**
  - `new Codex({ env: { ...environment, CODEX_HOME, CODEX_PROJECT_HOME, CODEX_AUTH_CREDENTIALS_STORE: "file" }, config, codexPathOverride })`.
  - `ThreadOptions`: `workingDirectory`, `skipGitRepoCheck: true`, `model`, `modelReasoningEffort` (ép kiểu chuỗi), và khi `mcpRequirements` không rỗng thì thêm `sandboxMode`, `approvalPolicy`.
  - `resumeThread(threadId)` nếu có, ngược lại `startThread`; `runStreamed(prompt, { outputSchema, signal: deadline.signal })`.
  - `thread.started` → `threadId`; `agent_message` hoàn tất → `finalText`; `turn.completed` → `usage`; `turn.failed`, `error` → `errorMessage`. Thành công = có `turn.completed` và iterator không throw; khi đó bỏ `errorMessage`.
  - Lỗi throw: `diagnostics = error.message`; `exitCode`/`signal` lấy từ `exited with code N` / `signal X`, mặc định 1.
  - `Promise.race([consume, deadline.waitUntilAbandoned(cancelGraceMs)])`; nhánh bỏ cuộc log warning và gắn `.catch` cho promise còn lại.
  - Mỗi lần thử có deadline riêng; thử lại theo `isSessionLost`.
- [ ] **Step 8: Viết `CodexSdkRuntime.real.test.ts`** (binary `codex` thật, model giả; skip trên win32)

```ts
// Model giả của Responses API: lượt 1 gọi tool MCP nếu có trong request.tools, lượt sau trả "ok".
function answer(response: ServerResponse, request: { tools?: { type: string; name: string }[] }, turn: number) {
  const tool = request.tools?.some((t) => t.type === "namespace" && t.name === "mcp__S");
  const item = turn === 1 && tool
    ? { type: "function_call", call_id: "c1", arguments: "{}", namespace: "mcp__S", name: "write_thing" }
    : { type: "message", role: "assistant", id: "m1", content: [{ type: "output_text", text: "ok" }] };
  const usage = { input_tokens: 1, input_tokens_details: null, output_tokens: 1, output_tokens_details: null, total_tokens: 2 };
  const events = [{ type: "response.created", response: { id: `r${turn}` } }, { type: "response.output_item.done", item },
    { type: "response.completed", response: { id: `r${turn}`, usage } }];
  response.writeHead(200, { "content-type": "text/event-stream" });
  for (const event of events) response.write(`event: ${event.type}\ndata: ${JSON.stringify(event)}\n\n`);
  response.end();
}
// config.toml trong home tạm: model_provider="fake", model="gpt-5.2",
// [model_providers.fake] name, base_url="http://127.0.0.1:<port>/v1", wire_api="responses";
// [mcp_servers.S] command=process.execPath, args=[fake-mcp-server.mjs, logPath]
test("an MCP agent may call its tools", ...)   // mcpRequirements { S } → log có "CALLED write_thing", COMPLETED, finalText "ok"
test("cancelling leaves no MCP process", ...)  // model không trả lời; huỷ sau khi nhận request; sau 3 s pid trong log đã chết
```

- [ ] **Step 9: Chạy** `node --test --import tsx "src/integrations/codex/*.test.ts" && npm run typecheck && npm run arch:check`. Expected: PASS.
- [ ] **Step 10: Commit** `feat: run Codex agents through the Codex SDK`

---

### Task 4: Claude SDK runtime

**Package:** `integrations/claude`

**Files:**
- Create: `src/integrations/claude/ClaudeSdkRuntime.ts` (+ `.test.ts`), `src/integrations/claude/ClaudeProcess.ts` (+ `.test.ts`), `test/fixtures/fake-claude.mjs` (mode 755)
- Modify: `scripts/check-size.mjs` (thêm `"src/integrations/claude/ClaudeSdkRuntime.ts:execute"`)

**Consumes:** Task 2.

**Produces:**

```ts
export type ClaudeSdkRuntimeOptions = { environment?: Readonly<Record<string, string>>; executablePath?: string; cancelGraceMs?: number };
export class ClaudeSdkRuntime implements AgentRuntime { constructor(options?: ClaudeSdkRuntimeOptions); }
export function resolveClaudeExecutable(rootDirectory?: string, platform?: NodeJS.Platform): string | undefined;

// ClaudeProcess.ts — thay signalProcessTree của cliProcessRunner.ts
export type ClaudeProcess = {
  spawn(options: SpawnOptions): SpawnedProcess;  // detached ngoài Windows; thu stderr ≤ 1 MB
  kill(): void;                                  // SIGTERM cả nhóm, SIGKILL sau 1 s (Windows: taskkill /T)
  exitCode(): number | null;
  exitSignal(): NodeJS.Signals | null;
  stderr(): string;
};
export function createClaudeProcess(): ClaudeProcess;
```

- [ ] **Step 1: Viết fixture**

```js
#!/usr/bin/env node
// claude giả: nói đủ giao thức stream-json để SDK chạy, ghi lại argv/env/stdin.
import { appendFileSync } from "node:fs";
import { spawn } from "node:child_process";
import readline from "node:readline";

const argv = process.argv.slice(2);
const mode = process.env.FAKE_CLI_MODE ?? "ok";
const text = process.env.FAKE_CLI_TEXT ?? "{\"ok\":true}";
const log = (entry) => appendFileSync(process.env.FAKE_CLI_LOG, `${JSON.stringify(entry)}\n`);
const emit = (event) => process.stdout.write(`${JSON.stringify(event)}\n`);
const fail = (message) => { process.stderr.write(`${message}\n`); process.exit(1); };
log({ argv, env: process.env, cwd: process.cwd(), pid: process.pid });

const lines = readline.createInterface({ input: process.stdin });
lines.on("line", (line) => {
  const message = JSON.parse(line);
  log({ stdin: message });
  if (message.type === "control_request") {
    emit({ type: "control_response", response: { subtype: "success", request_id: message.request_id, response: { commands: [], models: [], account: {} } } });
  }
  if (message.type === "user") answer();
});
lines.on("close", () => { if (mode !== "hang") setTimeout(() => process.exit(0), 50); });

function answer() {
  const resuming = argv.some((arg) => arg.startsWith("--resume="));
  const lost = "No conversation found with session ID: gone";
  if (mode === "lost" && resuming) fail(lost);
  if (mode === "lost-result" && resuming) {
    emit({ type: "result", subtype: "error_during_execution", is_error: true, errors: [lost], session_id: "gone", usage: {} });
    process.exit(1);
  }
  if (mode === "model-error") fail("model overloaded");
  if (mode === "hang") {
    log({ grandchild: spawn(process.execPath, ["-e", "setInterval(() => {}, 1000)"], { stdio: "ignore" }).pid });
    setInterval(() => {}, 1000);
    return;
  }
  emit({ type: "system", subtype: "init", session_id: "s-1" });
  if (mode === "no-result") process.exit(0);
  if (mode === "big") for (let i = 0; i < 2000; i++) emit({ type: "assistant", session_id: "s-1", message: { role: "assistant", content: [{ type: "text", text: "x".repeat(1000) }] } });
  const apiError = mode === "api-error";
  emit({ type: "result", subtype: "success", is_error: apiError, session_id: "s-1", usage: { input_tokens: 1, output_tokens: 2 },
    result: apiError ? "API Error: 529 model overloaded" : text, structured_output: apiError ? undefined : JSON.parse(text) });
}
```

- [ ] **Step 2: Viết test**

```ts
test("passes every setting to claude", ...)  // settings.json trong home, outputSchema, resume "abc", model "m1", effort "medium"
  assert.ok(argv.includes("--resume=abc")); assert.ok(argv.includes("--model=m1")); assert.ok(argv.includes("--effort=medium"));
  assert.ok(argv.includes(`--json-schema=${JSON.stringify(outputSchema)}`));
  assert.equal(argv[argv.indexOf("--mcp-config") + 1], path.join(home, "settings.json"));
  assert.ok(argv.includes("--strict-mcp-config"));
  assert.ok(!argv.some((a) => a.startsWith("--setting-sources") || a.startsWith("--permission-mode")));
  assert.equal(env.CLAUDE_CONFIG_DIR, home); assert.equal(cwd, workdir);
  // stdin: message "user" mang đúng prompt; request "initialize" KHÔNG có khoá systemPrompt
test("asks for partial messages only when streaming without a schema", ...)  // 3 trường hợp --include-partial-messages
test("passes no MCP flags without settings.json", ...)
test("child env holds only the allowlisted variables and no secret reaches argv", ...)  // ANTHROPIC_API_KEY, MONGODB_URI
test("long prompt and request context go through stdin and a file", ...)
test("reports answer, structured output, thread and usage", ...)
  // finalText '{"ok":true}', structuredOutput {ok:true}, threadId "s-1", usage {1,2,0}, stdout là JSON theo dòng
test("starts a new session when the old one is gone", ...)   // lost và lost-result: 2 lần spawn, threadId "s-1"
test("does not retry other failures", ...)                   // model-error → FAILED, MODEL_ERROR, kết quả không chứa stderr
test("an API error reported as a successful subtype fails", ...)  // api-error → FAILED, finalText undefined, errorMessage chứa "529"
test("exit 0 without a result is a failure", ...)            // no-result
test("an answer past the output cap is still returned", ...) // big
test("timing out kills claude and its children", ...)        // hang, executionTimeoutMs 1000 → TIMEOUT; pid và grandchild đã chết
test("does not start when already cancelled", ...)
test("uses the CLI bundled in node_modules", ...)
  // resolveClaudeExecutable(root, "linux") → root/node_modules/.bin/claude
  // (root, "win32") → root/node_modules/@anthropic-ai/claude-code/bin/claude.exe; không tồn tại → undefined
```

`ClaudeProcess.test.ts`: chuyển các test dọn process group và cap 1 MB của `cliProcessRunner.test.ts` sang `createClaudeProcess()`.

- [ ] **Step 3: Chạy** `node --test --import tsx "src/integrations/claude/*.test.ts"`. Expected: FAIL, không tìm thấy module.
- [ ] **Step 4: Cài đặt `ClaudeProcess.ts`**, rồi `ClaudeSdkRuntime.ts`:

```ts
query({ prompt, options: {
  pathToClaudeCodeExecutable, cwd,
  env: { ...environment, CLAUDE_CONFIG_DIR: context.homeDirectory },
  systemPrompt: { type: "preset", preset: "claude_code" },
  extraArgs,   // có settings.json: { "mcp-config": <path>, "strict-mcp-config": null }
  outputFormat, includePartialMessages, resume, model, effort, abortController,
  spawnClaudeCodeProcess: claudeProcess.spawn
} })
```
  - Không đặt `settingSources`, `permissionMode`.
  - `deadline.signal` abort → `abortController.abort()` và `claudeProcess.kill()` ngay.
  - `session_id` đầu tiên → `threadId`. `result` thành công (`subtype === "success" && !is_error`) → `finalText`, `structuredOutput`, `usage`; ngược lại `errorMessage = errors?.join("; ") || result || subtype`.
  - Thành công = có result thành công, không throw, mã thoát 0 hoặc chưa thoát. `diagnostics` = stderr + message lỗi của SDK.
  - Cùng cơ chế bỏ cuộc và thử lại như Task 3.
- [ ] **Step 5: Chạy** lệnh Step 3, `npm run typecheck`, `npm run arch:check`. Expected: PASS.
- [ ] **Step 6: Commit** `feat: run Claude agents through the Claude Agent SDK`

---

### Task 5: Token MCP của Codex

**Package:** `agent-home`, `modules/mcp`, `config`

**Files:**
- Modify: `agent-home/agents/{facebook-agent,novel-translation-agent,playwright-agent}/codex/config.toml`, `src/modules/mcp/mcpConfigResolver.ts`, `src/modules/mcp/mcpConfigResolver.novelTranslate.test.ts`, `src/config/codexProperties.ts`, `src/config/env.test.ts`, `cicd/k8s/secret.keys`, `cicd/k8s/secret.example.env`, `.env.example`
- Create: `src/integrations/codex/AgentHomeTemplates.test.ts`

Làm trước khi chuyển runtime vẫn an toàn: CLI hiện tại đã hiểu `bearer_token_env_var`.

- [ ] **Step 1: Viết test**

```ts
test("no codex template carries a token or an unexpandable placeholder", ...)
  // với mỗi agent-home/agents/*/codex: source không match /Bearer\s/ ; loadCodexConfigOverrides(dir, env giả) resolve
// mcpConfigResolver.novelTranslate.test.ts: đổi fixture sang bearer_token_env_var = "NOVEL_TRANSLATE_MCP_TOKEN"
assert.equal(entry?.headers?.Authorization, "Bearer novel-secret");
// env.test.ts
assert.equal(config.agentCli.codex.GMAIL_MCP_TOKEN, "gmail-token");
assert.equal(config.agentCli.claude.GMAIL_MCP_TOKEN, "gmail-token");
```

- [ ] **Step 2: Chạy** `node --test --import tsx src/integrations/codex/AgentHomeTemplates.test.ts src/modules/mcp/*.test.ts src/config/env.test.ts`. Expected: FAIL.
- [ ] **Step 3: Sửa.** Trong ba `config.toml`, bỏ bảng `http_headers` chứa `Authorization`, thêm `bearer_token_env_var` = `FACEBOOK_MCP_TOKEN` / `NOVEL_TRANSLATE_MCP_TOKEN` / `GMAIL_MCP_TOKEN`. `parseNativeServer` thêm `Authorization: Bearer <env>` khi có `bearer_token_env_var` và biến không rỗng. Thêm `GMAIL_MCP_TOKEN` vào `MCP_AGENT_CLI_ENVIRONMENT_NAMES`, `secret.keys`, `secret.example.env`, `.env.example`.
- [ ] **Step 4: Chạy** lệnh Step 2 và `npm run arch:check`. Expected: PASS.
- [ ] **Step 5: Commit** `fix: take MCP tokens from the environment, not from agent templates`

---

### Task 6: Chuyển sang runtime mới, xoá code cũ

**Package:** composition root, `modules/agent-runtime`, `modules/ai-task`, `modules/openapi`

**Files:**
- Modify: `src/main.ts`, `src/modules/agent-runtime/agentRuntimeResolver.ts`, `src/modules/ai-task/{aiTaskTypes,aiTaskResultMapper,aiTaskCallbackService}.ts`, `src/modules/ai-task/{aiTaskService,aiTaskCallbackService,LegacyContract}.test.ts`, `src/modules/openapi/openapi.models.ts`, `src/modules/openapi/generated/openapi.json` (sinh lại), `scripts/check-size.mjs`
- Delete: `src/modules/agent-runtime/{agentCliRuntime,agentCliRuntime.test,agentCliOutput,agentCliFiles,cliProcessRunner,cliProcessRunner.test}.ts`
- Giữ: `codexCliPath.ts` (`runtimeSupervisor` còn dùng)

**Consumes:** Task 3, 4.

**Produces:** `export class AgentSdkRuntimeResolver implements AgentRuntimeProvider { constructor(runtimes: Readonly<Record<AgentProvider, AgentRuntime>>); }`

- [ ] **Step 1: Đổi test callback.** Trong test "parses final Codex agent message…" và fixture của `LegacyContract.test.ts`, thêm `finalText` mang đúng JSON đang nằm trong `stdout`; phần assert body callback giữ nguyên. Thêm test `callback reports the provider error message`: `execution.errorMessage = "quota"`, status `FAILED` → body `errorMessage === "quota"`.
- [ ] **Step 2: Đổi fake của `aiTaskService.test.ts`** từ `ProcessRunner` sang `AgentRuntime`; fake trả `toExecutionResult(outcome, request, context)` để giữ đúng ngữ nghĩa. Ánh xạ assert: `env.CODEX_HOME`/`CLAUDE_CONFIG_DIR` → `context.homeDirectory`; `cwd` → `request.workingDirectory`; `args` có `--output-schema` → `request.outputSchema`; assert stdin về file context → `request.requestContext` (phần ghi file đã test ở Task 3); `McpFailingRunner` → outcome `exitCode: 1, errorMessage: "MCP server disconnected"`. `createService` dùng `runtimeResolver: { resolve: () => runtime }`.
- [ ] **Step 3: Chạy** `npm test`. Expected: FAIL ở test callback mới.
- [ ] **Step 4: Sửa code.**
  - Resolver trả `runtimes[provider]` (hết kiểu "không phải codex thì là claude").
  - `main.ts`: `new AgentSdkRuntimeResolver({ codex: new CodexSdkRuntime({ environment: config.agentCli.codex }), claude: new ClaudeSdkRuntime({ environment: config.agentCli.claude }) })`.
  - `aiTaskTypes`, `aiTaskResultMapper`, `openapi.models`: thêm `finalText`, `usage`, `errorMessage`.
  - Callback: kết quả = `structuredOutput ?? parseJsonOutput(finalText)`; lỗi = `payload.errorMessage || execution.errorMessage || stderr || errorCode`. Xoá `parseGateResult`, `lastOutputText`, `lastErrorMessage` và các hàm chỉ chúng dùng.
  - Xoá file cũ; bỏ hai dòng tương ứng trong `CONTRACT_METHODS`.
- [ ] **Step 5: Chạy** `npm run openapi:generate && npm run typecheck && npm run lint && npm run arch:check && npm test`. Expected: pass hết, lint 0 lỗi. Commit luôn `openapi.json` sinh lại, sau đó `npm run verify:openapi` pass.
- [ ] **Step 6: Commit** `refactor: replace the CLI runtimes with the SDK runtimes`

---

### Task 7: Kiểm tra cuối

**Package:** toàn service

- [ ] **Step 1:** `npm run build && npm test && npm run lint && npm run typecheck && npm run arch:check && npm run verify:openapi`. Expected: pass, chạy trên Node 24 nếu có (phiên cloud có Node 22).
- [ ] **Step 2:** `docker build .` nếu có Docker; expected: bước kiểm `claude --version` và `codex --version` pass, image không chứa `claude-agent-sdk-linux-*`. Không có Docker thì ghi rõ là chưa chạy.
- [ ] **Step 3: Chạy thử trên môi trường dev** (người có quyền làm): mỗi agent một task có MCP; một lần resume; một lần có `outputSchema`; huỷ một task Playwright rồi kiểm không còn tiến trình MCP.
- [ ] **Step 4:** Đối chiếu checklist dưới đây, ghi kết quả.

### Việc ngoài code trước khi deploy
- Thu hồi Bearer token Google MCP đang nằm trong lịch sử git và cấp token mới.
- Thêm `GMAIL_MCP_TOKEN` vào secret `ai-agent-sdk-service-secret`.

## Đối chiếu checklist review (mục 14.3)

| Nhóm | Cách plan đáp ứng |
|---|---|
| Cấu trúc | SDK chỉ import trong `src/integrations/<provider>`; logic thuần ở `domain`; `arch:check` ở Task 3, 6 |
| Đặt tên, kích thước | File mới PascalCase; file cũ chỉ sửa, không đổi tên; `check-size` và ESLint |
| Type và lỗi | Không `any`; lỗi provider tách `errorMessage` (trả ra) và `diagnostics` (không trả) |
| CLI và async | Env allowlist, secret không vào argv, timeout/kill, output có trần, parser cô lập theo provider |
| Test | CLI giả thay cho "fake ProcessRunner"; thêm test với binary `codex` thật |
| Express, Mongo, phân quyền | Không thêm endpoint, không đổi quyền hay schema Mongo |
| Ngoại lệ | Giữ `AgentRuntime.execute` (đã có trong danh sách của rule) |
