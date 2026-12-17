# MCP server `tradebot-mcp` — Implementation Plan

> **SUPERSEDED (2026-12-12):** hướng server Node riêng đã bỏ; MCP nay nằm trong `trade-bot-mcrs`. Xem `2026-12-12-tradebot-mcp-embedded.md`.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** MCP server chuyển tiếp mỗi tool `tradebot_*` thành một lời gọi REST tới `trade-bot-mcrs` bằng token client `trade-bot-ai`, gắn `X-AI-Job-Id`.

**Architecture:** Mọi tool khai báo trong một bảng dữ liệu `TOOL_SPECS` (tên, method, đường dẫn mẫu, schema zod cho path/query/body, loại đọc/ghi). Một `ToolForwarder` chung dựng request từ spec, gọi `TradebotHttpClient` (token cache, timeout, retry cho đọc), đổi lỗi envelope thành MCP tool error. Transport Streamable HTTP ở `/mcp`, chặn đầu vào bằng Bearer tĩnh.

**Tech Stack:** Node.js 24, TypeScript (ESM), `@modelcontextprotocol/sdk ^1.21.1`, zod 3, Express 5 (đã có trong SDK peer), vitest.

**Spec:** `docs/superpowers/specs/tradebot/tradebot-mcp.md`. Đường dẫn API: `docs/superpowers/specs/tradebot/trade-bot-mcrs/aijob.md` §13, `discussion.md`, `chart.md`, `rule.md` (preview). Rule: `docs/standards/rules/backend-nodejs-coding-rules.md`, `deployment-k8s-rules.md`.

**Nhánh:** `feature/20261204_tradebot_mcp` trong `services/mcp-platform`.

## Global Constraints

- Thư mục `services/mcp-platform/tradebotmcp`; cổng 8080; `/mcp` (Streamable HTTP), `/healthz`.
- Env: `TRADEBOT_BASE_URL` (ConfigMap, ví dụ `http://trade-bot-mcrs.dev-tool-application.svc.cluster.local:8080/trade-bot-mcrs`); Secret `tradebot-mcp-secret`: `KEYCLOAK_TOKEN_URL`, `TRADEBOT_AI_CLIENT_ID`, `TRADEBOT_AI_CLIENT_SECRET`, `TRADEBOT_MCP_TOKEN`. Thiếu biến nào thì không khởi động.
- Token cache tới 30 s trước `expires_in`. Lấy token lỗi → tool lỗi, không gọi tradebot.
- Mọi tool có `jobId: string` (min 1) bắt buộc → header `X-AI-Job-Id`. `correlationId?: string` → `X-Correlation-Id`, không có thì `randomUUID()`.
- Timeout 30 s mỗi lời gọi. Ghi (POST/PATCH/DELETE): không retry. Đọc (GET): retry tối đa 2 lần khi lỗi mạng hoặc 503.
- Không có tool cho approve/disable setup, `/v1/admin/**`, `/v1/ai-jobs/**`, `/v1/internal/**`.
- Kết quả tool = `data` của envelope; lỗi = tool error `{ status, errorCode, errorMessage, errors? }`.
- Không log token, `Authorization`, client secret.
- Image non-root, không Ingress.

## Review Focus

1. Tradebot trả lỗi không phải JSON (502 từ proxy, HTML) → tool error `status` + `errorCode: "UPSTREAM_INVALID_RESPONSE"`, không ném crash. Task 2 test.
2. Hai tool call đồng thời khi token hết hạn → chỉ một request token (dùng chung promise). Task 2 test.
3. Path param chứa `/` hoặc `..` (`runId: "../admin"`) → `encodeURIComponent`, không đi lệch đường dẫn. Task 2 test.
4. Agent gửi tham số thừa không có trong schema → zod `strict()` từ chối, không chuyển tiếp mù. Task 3 test.
5. So sánh `TRADEBOT_MCP_TOKEN` bằng `timingSafeEqual`; header thiếu "Bearer " → 401. Task 4 test.

---

### Task 1: Khung dự án và cấu hình

**Files:**
- Create: `tradebotmcp/{package.json, tsconfig.json, vitest.config.ts, .gitignore, README.md}`
- Create: `tradebotmcp/src/config.ts`
- Test: `tradebotmcp/tests/config.test.ts`

**Interfaces:**
- Produces: `type AppConfig = { port: number; baseUrl: string; tokenUrl: string; clientId: string; clientSecret: string; inboundToken: string; requestTimeoutMs: number }`; `loadConfig(env: NodeJS.ProcessEnv): AppConfig` — ném `Error("Missing env: <KEY>")`; `baseUrl` bỏ `/` cuối; `port` mặc định 8080; `requestTimeoutMs` 30000.

- [ ] **Step 1:** `package.json` theo `facebookmcp` (ESM, `"build": "tsc"`, `"start": "node dist/server.js"`, `"test": "vitest run"`, `"typecheck": "tsc --noEmit"`), deps `@modelcontextprotocol/sdk ^1.21.1`, `zod ^3.25.76`, `express ^5`; dev `typescript`, `tsx`, `vitest`, `@types/node`, `@types/express`.
- [ ] **Step 2: Test**

```ts
it("loads required env", () => { expect(loadConfig(fullEnv()).baseUrl).toBe("http://tb/trade-bot-mcrs"); });
it.each(["TRADEBOT_BASE_URL","KEYCLOAK_TOKEN_URL","TRADEBOT_AI_CLIENT_ID","TRADEBOT_AI_CLIENT_SECRET","TRADEBOT_MCP_TOKEN"])
  ("throws when %s missing", (key) => { expect(() => loadConfig({ ...fullEnv(), [key]: "" })).toThrow(`Missing env: ${key}`); });
```

- [ ] **Step 3:** `npm install && npx vitest run tests/config.test.ts` → FAIL; cài `loadConfig` → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(tradebotmcp): scaffold project and config"`

### Task 2: Token và HTTP client ra tradebot

**Files:**
- Create: `tradebotmcp/src/tradebot/tokenProvider.ts`
- Create: `tradebotmcp/src/tradebot/tradebotHttpClient.ts`
- Test: `tradebotmcp/tests/tokenProvider.test.ts`, `tradebotmcp/tests/tradebotHttpClient.test.ts`

**Interfaces:**
- Produces:
  - `class TokenProvider { constructor(cfg: Pick<AppConfig,"tokenUrl"|"clientId"|"clientSecret">, fetchImpl = fetch, now = Date.now); getToken(): Promise<string> }` — cache tới `expires_in*1000 - 30000`; request đang chạy được dùng chung.
  - `type TradebotRequest = { method: "GET"|"POST"|"PATCH"|"DELETE"; path: string; query?: Record<string, string|number|boolean|undefined>; body?: unknown; jobId: string; correlationId?: string }`
  - `type TradebotResult = { ok: true; data: unknown } | { ok: false; status: number; errorCode: string; errorMessage: string; errors?: unknown }`
  - `class TradebotHttpClient { constructor(cfg: AppConfig, tokens: TokenProvider, fetchImpl = fetch); send(req: TradebotRequest): Promise<TradebotResult> }`
  - Lỗi lấy token → `{ ok:false, status: 503, errorCode: "TOKEN_UNAVAILABLE" }`, không gọi tradebot. Timeout → `errorCode: "UPSTREAM_TIMEOUT"`, status 504. Body không phải JSON → `UPSTREAM_INVALID_RESPONSE`. Envelope lỗi tradebot (Problem Details của core 1.0.0: `status`, `errorCode`, `errorMessage`, `data.errors`) → giữ nguyên các trường.

- [ ] **Step 1: Test token**

```ts
it("caches token until 30s before expiry", async () => { /* expires_in 300; now +269s → 1 lần fetch; now +271s → 2 lần */ });
it("shares one in-flight token request", async () => { /* 2 getToken() song song → fetch gọi 1 lần */ });
it("rejects when token endpoint fails", async () => { /* 401 → reject */ });
```

- [ ] **Step 2: Test client** (fetch giả ghi lại request):

```ts
it("sends bearer, X-AI-Job-Id and correlation id", async () => {
  await client.send({ method: "GET", path: "/v1/runs/r1", jobId: "aij-1", correlationId: "c-1" });
  expect(calls[1].url).toBe("http://tb/trade-bot-mcrs/v1/runs/r1");
  expect(calls[1].headers["authorization"]).toBe("Bearer tok");
  expect(calls[1].headers["x-ai-job-id"]).toBe("aij-1");
  expect(calls[1].headers["x-correlation-id"]).toBe("c-1");
});
it("generates correlation id when absent", ...);
it("drops undefined query values and encodes the rest", ...);       // ?a=1&b=x%20y
it("does not call tradebot when token fails", ...);                  // result TOKEN_UNAVAILABLE, calls tới tradebot = 0
it("retries GET twice on 503 then returns error", ...);              // 3 lần gọi
it("does not retry POST on 503", ...);                               // 1 lần gọi
it("maps problem envelope to error result", ...);                    // 400 { errorCode: "RULE_VALIDATION_FAILED", data: { errors: [...] } }
it("maps non-json body to UPSTREAM_INVALID_RESPONSE", ...);
it("aborts after timeout", ...);                                     // AbortSignal.timeout, fake timers → UPSTREAM_TIMEOUT
```

- [ ] **Step 3:** Chạy → FAIL. Cài đặt. Path dựng sẵn ở Task 3 (client chỉ ghép `baseUrl + path`).
- [ ] **Step 4:** `npx vitest run` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(tradebotmcp): add token provider and tradebot http client"`

### Task 3: Bảng tool và forwarder

**Files:**
- Create: `tradebotmcp/src/tools/toolSpecs.ts`
- Create: `tradebotmcp/src/tools/toolForwarder.ts`
- Create: `tradebotmcp/src/mcp/createMcpServer.ts`
- Test: `tradebotmcp/tests/toolSpecs.test.ts`, `tradebotmcp/tests/toolForwarder.test.ts`

**Interfaces:**
- Produces:
  - `type ToolSpec = { name: string; description: string; method: TradebotRequest["method"]; path: string /* "/v1/runs/{runId}" */; pathParams?: Record<string, ZodTypeAny>; query?: Record<string, ZodTypeAny>; body?: ZodTypeAny }`
  - `TOOL_SPECS: readonly ToolSpec[]`
  - `buildRequest(spec: ToolSpec, args: Record<string, unknown>): TradebotRequest` — thay `{x}` bằng `encodeURIComponent(args.x)`.
  - `inputSchemaOf(spec): ZodObject` — `{ jobId: z.string().min(1), correlationId: z.string().optional(), ...pathParams, ...query, body? }` với `.strict()`.
  - `createMcpServer(client: TradebotHttpClient): McpServer` — đăng ký mỗi spec bằng `server.registerTool(name, { description, inputSchema }, handler)`; handler trả `{ content: [{ type: "text", text: JSON.stringify(data) }], structuredContent: data }` hoặc `{ isError: true, content: [{ type:"text", text: JSON.stringify(error) }] }`.

Bảng tool (đường dẫn tương đối `TRADEBOT_BASE_URL`, nguồn: aijob.md §13, discussion.md, chart.md, rule.md):

| Tool | Method + path | Path / query / body |
|---|---|---|
| `tradebot_list_rule_types` | GET `/v1/catalog/rule-types` | — |
| `tradebot_list_concepts` | GET `/v1/catalog/concepts` | — |
| `tradebot_list_exit_types` | GET `/v1/catalog/exit-types` | — |
| `tradebot_get_criteria_defaults` | GET `/v1/catalog/criteria-defaults` | — |
| `tradebot_list_instruments` | GET `/v1/instruments` | q: `source, active, status, tag` |
| `tradebot_list_rules` | GET `/v1/rules` | q: `concept, status, q` |
| `tradebot_get_rule_version` | GET `/v1/rules/{code}/versions/{version}` | p: `code`, `version` (int) |
| `tradebot_create_rule` | POST `/v1/rules` | body: object (passthrough) |
| `tradebot_validate_rule` | POST `/v1/rules/validate` | body |
| `tradebot_activate_rule` | POST `/v1/rules/{code}/versions/{version}/activate` | p |
| `tradebot_preview_rule` | POST `/v1/rules/preview` | body |
| `tradebot_list_setups` | GET `/v1/setups` | q: `status` |
| `tradebot_get_setup_version` | GET `/v1/setups/{code}/versions/{version}` | p |
| `tradebot_create_setup` | POST `/v1/setups` | body |
| `tradebot_validate_setup` | POST `/v1/setups/validate` | body |
| `tradebot_get_live_vs_backtest` | GET `/v1/setups/{code}/live-vs-backtest` | p: `code` |
| `tradebot_list_setup_notes` | GET `/v1/setups/{code}/notes` | p: `code` |
| `tradebot_create_experiment` | POST `/v1/experiments` | body `{ title, intent, criteria?, walkForward?, search?, budget? }` |
| `tradebot_get_experiment` | GET `/v1/experiments/{id}` | p |
| `tradebot_add_experiment_note` | POST `/v1/experiments/{id}/notes` | p, body |
| `tradebot_create_run` | POST `/v1/experiments/{id}/runs` | p, body `{ setup:{code,version}, mode, searchSpace?, universe?, period?, seed? }` |
| `tradebot_get_run` | GET `/v1/runs/{id}` | p |
| `tradebot_cancel_run` | DELETE `/v1/runs/{id}` | p |
| `tradebot_get_leaderboard` | GET `/v1/experiments/{id}/leaderboard` | p; q: `verdict, sort, limit` |
| `tradebot_compare_runs` | GET `/v1/runs/{a}/compare/{b}` | p: `a`, `b` |
| `tradebot_list_trades` | GET `/v1/runs/{id}/trades` | p; q: `instrument, exitReason, window, year, minR, maxR, page, size` (size ≤ 500) |
| `tradebot_get_loss_analysis` | GET `/v1/runs/{id}/loss-analysis` | p; q: `dims` |
| `tradebot_create_run_report` | POST `/v1/runs/{id}/report` | p |
| `tradebot_create_experiment_report` | POST `/v1/experiments/{id}/report` | p |
| `tradebot_get_report` | GET `/v1/reports/{id}.json` | p |
| `tradebot_list_signals` | GET `/v1/signals` | q: `setup, instrument, status, from, to` |
| `tradebot_get_signal` | GET `/v1/signals/{id}` | p |
| `tradebot_get_chart_candles` | GET `/v1/charts/candles` | q: `instrumentId, tf, from, to, limit` |
| `tradebot_get_chart_indicators` | GET `/v1/charts/indicators` | q: `instrumentId, tf, from, to, specs` |
| `tradebot_create_review` | POST `/v1/runs/{runId}/reviews` | p, body |
| `tradebot_get_latest_review` | GET `/v1/runs/{runId}/reviews/latest` | p |
| `tradebot_list_awaiting_threads` | GET `/v1/threads/awaiting-ai` | — |
| `tradebot_get_thread` | GET `/v1/threads/{id}` | p |
| `tradebot_post_thread_message` | POST `/v1/threads/{id}/messages` | p, body |

Body là `z.record(z.unknown())` (tradebot kiểm chi tiết; MCP chỉ giữ hình dạng), riêng `create_experiment`/`create_run` khai báo trường như bảng để agent thấy trong `tools/list`. Mỗi `description` một câu nói tool làm gì và nhắc "truyền jobId nhận trong prompt".

- [ ] **Step 1: Test bảng**

```ts
it("exposes exactly the spec tool list", () => {
  expect(TOOL_SPECS.map(t => t.name).sort()).toEqual(EXPECTED_39_NAMES.sort());
});
it("never targets forbidden paths", () => {
  for (const t of TOOL_SPECS) expect(t.path).not.toMatch(/^\/v1\/(admin|ai-jobs|internal)\/|\/approve$|\/disable$/);
});
it("names are unique and prefixed tradebot_", ...);
```

- [ ] **Step 2: Test forwarder**

```ts
it("builds GET with path and query", () => {
  const spec = find("tradebot_list_trades");
  expect(buildRequest(spec, { jobId: "j", id: "r1", year: 2024, page: 0 }))
    .toMatchObject({ method: "GET", path: "/v1/runs/r1/trades", query: { year: 2024, page: 0 }, jobId: "j" });
});
it("encodes path params", () => { expect(buildRequest(find("tradebot_get_run"), { jobId:"j", id:"../admin" }).path).toBe("/v1/runs/..%2Fadmin"); });
it("rejects missing jobId", () => { expect(inputSchemaOf(find("tradebot_get_run")).safeParse({ id: "r1" }).success).toBe(false); });
it("rejects unknown fields", () => { expect(inputSchemaOf(find("tradebot_get_run")).safeParse({ jobId:"j", id:"r1", foo:1 }).success).toBe(false); });
it("trades size above 500 rejected", ...);
it("handler returns isError with errorCode on upstream error and does not throw", ...);
```

- [ ] **Step 3:** Chạy → FAIL; cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(tradebotmcp): add tool table and forwarder"`

### Task 4: HTTP server, xác thực đầu vào

**Files:**
- Create: `tradebotmcp/src/http/inboundAuth.ts`
- Create: `tradebotmcp/src/server.ts`
- Test: `tradebotmcp/tests/server.test.ts`

**Interfaces:**
- Produces: `inboundAuth(expected: string): RequestHandler` — so `Authorization: Bearer <x>` bằng `crypto.timingSafeEqual` (độ dài khác → 401 ngay), 401 body `{ status: 401, errorCode: "UNAUTHORIZED" }`. `createApp(cfg, client): Express` — `GET /healthz` (không cần token) → `{ status: "UP" }`; `POST|GET|DELETE /mcp` qua `inboundAuth` rồi `StreamableHTTPServerTransport` ở chế độ stateless (`sessionIdGenerator: undefined`, mỗi request tạo server + transport mới theo ví dụ stateless của SDK).

- [ ] **Step 1: Test** (supertest hoặc `fetch` tới `app.listen(0)`; client MCP thật từ SDK: `Client` + `StreamableHTTPClientTransport` với header):

```ts
it("healthz is open", ...);                                   // 200 UP
it("mcp without token returns 401", ...);
it("mcp with wrong token returns 401", ...);
it("tools/list returns all 39 tools", async () => { const { tools } = await mcpClient(token).listTools(); expect(tools).toHaveLength(39); });
it("tool call forwards to fake tradebot with X-AI-Job-Id", async () => {
  // fake tradebot: http server ghi request, trả { status:200, data:{ runId:"r1" } }
  const res = await mcpClient(token).callTool({ name: "tradebot_get_run", arguments: { jobId: "aij-1", id: "r1" } });
  expect(fakeTradebot.last.headers["x-ai-job-id"]).toBe("aij-1");
  expect(res.structuredContent).toEqual({ runId: "r1" });
});
it("tool call without jobId fails validation and fake tradebot receives nothing", ...);
```

- [ ] **Step 2:** Chạy → FAIL; cài đặt; `server.ts` đọc `loadConfig(process.env)`, log `listening port=8080` (không log config).
- [ ] **Step 3:** `npm run typecheck && npm test && npm run build` → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(tradebotmcp): serve streamable http with static bearer"`

### Task 5: Đóng gói, catalog, K8s

**Files:**
- Create: `tradebotmcp/Dockerfile`, `tradebotmcp/.dockerignore`
- Create: `tradebot.yaml`; Modify: `catalog.yaml`
- Create: `tradebotmcp/cicd/k8s/{deployment.yaml, service.yaml, config.env, networkpolicy.yaml, secret.keys, deploy.sh}` (theo cấu trúc `cicd/k8s/` của `docs/standards/rules/deployment-k8s-rules.md`)
- Modify: `README.md` của `mcp-platform` (mục tradebot)

- [ ] **Step 1: Dockerfile** — `node:24-alpine` hai giai đoạn (build `npm ci && npm run build`, runtime `npm ci --omit=dev`, copy `dist`), `USER node`, `EXPOSE 8080`, `CMD ["node","dist/server.js"]`.
- [ ] **Step 2: K8s**
  - Deployment `tradebot-mcp`, ns `dev-tool-application`, 1 replica, `runAsNonRoot: true`, `readOnlyRootFilesystem: true`, probe `/healthz`, `envFrom` ConfigMap `tradebot-mcp-config` (từ `config.env`: `TRADEBOT_BASE_URL`) và Secret `tradebot-mcp-secret`, resources request 50m/64Mi limit 300m/256Mi, image `…/tradebotmcp:<git-sha>`.
  - Service ClusterIP 8080. Không Ingress.
  - NetworkPolicy ingress: chỉ pod `app.kubernetes.io/name: ai-agent-sdk-service` cùng namespace (đối chiếu nhãn thật của deployment sdk-service), cổng 8080; egress: DNS, `trade-bot-mcrs:8080`, Keycloak (namespace `authentication`).
  - `deploy.sh`: `kubectl apply`, `kubectl rollout status deploy/tradebot-mcp --timeout=180s || { kubectl rollout undo deploy/tradebot-mcp; exit 1; }`.
  - `secret.keys`: liệt kê 4 khoá Secret (không giá trị).
- [ ] **Step 3: Catalog** — `tradebot.yaml` theo mẫu `kubernetes.yaml`: `name: "Tradebot"`, `entryKey: "tradebot-mcp"`, mô tả, `env` chỉ khai báo khoá (`sensitive: true` cho secret, không giá trị), URL trong cụm `http://tradebot-mcp.dev-tool-application.svc.cluster.local:8080/mcp`. Thêm vào `catalog.yaml`: `id: "tradebot"`, `file: "tradebot.yaml"`, `category: "Trading"`.
- [ ] **Step 4: Kiểm tra** — `docker build -t tradebotmcp:test tradebotmcp && docker run --rm -e …giả… -p 8080:8080 tradebotmcp:test` rồi `curl localhost:8080/healthz` → `{"status":"UP"}`; `kubectl apply --dry-run=client -f tradebotmcp/cicd/k8s/` → không lỗi.
- [ ] **Step 5: Commit** — `git commit -m "feat(tradebotmcp): add image, catalog entry and k8s manifests"`. PR ghi lý do lệch rule Keycloak: Bearer tĩnh vì CLI agent chỉ gửi header tĩnh; bù bằng NetworkPolicy.

### Task 6: Kiểm tra trên dev (sau Phase 3 của tradebot)

- [ ] Từ pod `ai-agent-sdk-service`: `curl -H "Authorization: Bearer $TRADEBOT_MCP_TOKEN" …/mcp` (initialize) → 200; từ pod khác → timeout (NetworkPolicy).
- [ ] `GET /v1/admin/ai-agents/tradebot-analyst/health` bên sdk-service → MCP `UP`, không thiếu tool.
- [ ] Tạo AI job `REVIEW_RUN` trên tradebot; log job (API-016) có các bước `GET /v1/runs/...` do tool gọi.

## Self-Review

- Spec 2 → Task 2. Spec 3 → Task 4, 5 (NetworkPolicy). Spec 4 → Task 3 (39 tool, không tool cấm). Spec 5 → Task 5. Spec 6 → test Task 1–4.
- Quyết định trong plan: transport stateless (mỗi request một server), vì agent không cần phiên và pod một replica có thể khởi động lại; body tool là object tự do, tradebot kiểm chi tiết.
