# agy Provider Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Provider `agy` trong `ai-agent-sdk-service`: đăng nhập trên portal, chạy task, nối tiếp hội thoại, đổi tài khoản và hiện quota.

**Architecture:** Runtime và cổng đăng nhập mới ở `integrations/agy`, dùng lại `PooledAgentRuntime`, `AccountPool`, `AccountLoginService`. Mỗi lượt chạy có `HOME` riêng, hội thoại chung trên PVC.

**Tech Stack:** Node 24, TypeScript, `node:test`, agy 1.6.4, MongoDB; Angular, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-27-agy-provider-design.md`

## Global Constraints

- Repo `ai-agent-sdk-service`, `dev-tool-web`; nhánh `feature/20261227_agy_provider` từ `origin/master`.
- Token, mã đăng nhập không xuất hiện trong log, response, argv, thông báo lỗi.
- Không cho agy chạy shell hay tool ngoài MCP của agent. Không bao giờ truyền `--dangerously-skip-permissions`.
- Codex và Claude không đổi hành vi.
- BE theo `backend-nodejs-coding-rules.md`, FE theo `fe-code-structure-rules.md`. UTF-8 không BOM. Không thêm thư viện npm.
- Kiểm service: `npm run typecheck && npm run lint && npm run arch:check && npm test && npm run build && npm run verify:openapi`. Kiểm portal: `npm run test -- --watch=false && npm run typecheck && npm run lint && npm run e2e && npm run build-prod`.

## Review Focus

- Prompt bắt đầu bằng `-` hoặc dài hàng trăm KB: vẫn chạy đúng (Task 4).
- agy trả `status SUCCESS`, `response` rỗng, có `denied_actions`: task báo lỗi, không báo hoàn thành (Task 4).
- Hai lượt cùng tài khoản cùng ghi file token: bản có `expiry` mới hơn thắng (Task 5).
- Đầu ra có dòng không phải JSON xen giữa: bỏ qua, không hỏng lượt (Task 4).
- Lượt bị huỷ: thư mục chạy chứa token vẫn được xoá (Task 4).

---

### Task 1: Kiểm trên CLI thật (không viết code sản phẩm)

**Files:** Modify: mục "Kết quả kiểm" cuối file này.

- [ ] **Step 1:** Đăng nhập một tài khoản (người dùng dán mã), `HOME` tạm 0700.
- [ ] **Step 2:** Với `settings.json` chỉ có `permissions.allow` cho MCP thử, yêu cầu agent đọc file token của chính lượt, chạy `ls`, ghi một file. Expected: cả ba bị từ chối. Nếu không, thêm luật `permissions.deny` và thử lại.
- [ ] **Step 3:** Gửi prompt qua `--input-format stream-json --output-format stream-json`; ghi lại dạng message đầu vào, đầu ra, sự kiện kết quả và lỗi.
- [ ] **Step 4:** Chạy binary trong `node:24-alpine`; không được thì ghi là dùng `node:24-slim`.
- [ ] **Step 5:** Tìm URL tải đúng phiên bản và checksum từ `install.sh`; tìm cách tắt tự cập nhật.
- [ ] **Step 6:** Lùi `expiry` trong file token, chạy lại: ghi agy có tự làm mới và ghi file không.
- [ ] **Step 7:** Xoá đăng nhập tạm, ghi kết quả, commit.

**Cổng:** Step 2 không chặn được cả ba thì dừng, bàn lại. Step 6 không tự làm mới thì dừng.

---

### Task 2: Khai báo provider agy

**Files:**
- Modify: `agent-runtime/agentRuntime.ts`, `ai-task/aiTask.schemas.ts`, `aiTaskTypes.ts`, `mcp/mcpTypes.ts`, `mcp/mcpConfigResolver.ts`, `mcp/mcpHealthChecker.ts`, `agent-catalog/agentHomeTemplateSync.ts`, `openapi/openapi.{models,tsoa}.ts`, cấu hình env và catalog trong `src/config/`
- Create: `agent-home/agents/{facebook-agent,playwright-agent}/agy/{settings.json,agent-runtime.toml}`
- Test: test sẵn có của từng file

**Produces:** `AgentProvider = "codex" | "claude" | "agy"`; home `agent-home/agents/<agent>/agy/`, `settings.json.mcpServers` cùng dạng với Claude; config `agentCli.agy` (allowlist như Claude, không có biến `ANTHROPIC_*`); `AGY_MODEL`, mặc định `gemini-4-hydrogen-low`.

- [ ] **Step 1: Test (fail):** `resolves agy MCP servers from settings.json` (cùng kết quả với Claude trên cùng file); `accepts provider agy in a task request`; `syncs the agy home`; `agy environment has no Anthropic or OpenAI keys`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài đặt. Agent không có thư mục `agy/` thì gọi `provider=agy` trả `BLOCKED_CONFIG`.
- [ ] **Step 4:** Lệnh kiểm service → PASS. **Step 5:** commit `feat(agy): declare the provider`.

---

### Task 3: Đăng nhập và đọc quota

**Files:**
- Create: `integrations/agy/AgyAccountGateway.ts`, `test/fixtures/fake-agy.mjs`
- Modify: `provider-account/domain/**`, `accountSecretCodec.ts`, `accountLoginService.ts`, request/route nếu cần, `AiAgentSdkErrorCode` không đổi
- Test: `AgyAccountGateway.test.ts`, login service, routes

**Produces:**
```ts
export type AgyLoginSecret = { kind: "AGY_LOGIN"; tokenFile: string; accountId: string }; // tokenFile = nội dung file
export interface AgyLoginGateway {
  startCodeLogin(): Promise<CodeLogin>; // outcome.externalId = email = id_token_email
  readQuota(secret: AgyLoginSecret): Promise<{ quota: AccountQuota; secret: AgyLoginSecret }>;
}
```
`CodeLogin.completed` trả outcome với `AgyLoginSecret`. `provider: "AGY"` ép `method = "CODE"`; mỗi lần chỉ một đăng nhập `CODE` đang chờ cho mỗi provider.

`windowMinutes`: `weekly` → 10080, cửa sổ 5 giờ → 300. `usedPercent = (1 - remaining_fraction) * 100`.

- [ ] **Step 1: Test (fail):** `returns the Google sign-in link only once the line is complete`; `completes with the pasted code and keeps the token file`; `never echoes a wrong code`; `maps usage buckets` (0.96 → 4, weekly → 10080); `removes the temp home on success, failure and cancel`; `an AGY login does not cancel a pending Claude login`.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt (`login --no-browser`, `usage --output-format json`, `BROWSER=/bin/false`). **Step 4:** PASS. **Step 5:** commit `feat(agy): sign in and read quota`.

---

### Task 4: Runtime và thư mục chạy

**Files:**
- Create: `integrations/agy/{AgyRuntime.ts,AgyRunHomes.ts}` và test
- Modify: `Dockerfile` (cài đúng phiên bản, checksum; image theo Task 1)

**Consumes:** `AgyLoginSecret`; kết quả stream ở Task 1.

**Produces:** `AgyRuntime implements AgentRuntime`; `AgyRunHomes implements RunHomes`, `create()` ghi token vào `_runs/<id>/.gemini/antigravity-cli/antigravity-oauth-token-unified` (0600), `mcp_config.json`, `settings.json` (allow `mcp(<server>/*)`, deny theo Task 1), symlink `conversations`, `brain` → `_providers/agy/{conversations,brain}/<agent>`; `remove()` đọc lại file token trước khi xoá và trả qua `onTokenFile(content)`.

- [ ] **Step 1: Test (fail):** `sends the prompt on stdin`; `a prompt starting with a dash runs`; `returns threadId and structured output`; `resumes with --conversation`; `ignores non JSON lines`; `denied actions with an empty response fail the task`; `cancel and timeout kill the process tree and remove the home`; `never passes dangerously-skip-permissions`; `keeps conversations in the shared folder`.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt. **Step 4:** PASS. **Step 5:** commit `feat(agy): run tasks`.

---

### Task 5: Pool, token, quota và nối vào service

**Files:** Modify: `pooledAgentRuntime.ts`, `accountStateService.ts`, `accountMaintenanceRunner.ts`, `runFailurePolicy.ts`, `providerAccountBootstrap.ts`, `main.ts`, `agentRuntimeResolver.ts`

**Consumes:** Task 3, 4.

**Produces:** `provider: "AGY"` trong pool; `saveTokenFile(accountId, content)` dưới khoá theo tài khoản, chỉ ghi khi `expiry` mới hơn; job đọc quota AGY mỗi 10 phút.

- [ ] **Step 1: Test (fail):** `an agy task without an account returns ACCOUNT_UNAVAILABLE`; `an older token file does not overwrite a newer one`; `quota error cools down until reset and switches account`; `login error marks NEEDS_LOGIN`; `quota is read after login, after a run and every 10 minutes`. Câu lỗi lấy từ Task 1.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt. **Step 4:** PASS. **Step 5:** commit `feat(agy): pool accounts`.

---

### Task 6: Portal

**Files:** `features/ai-agent/{models,api,stores,pages/provider-accounts}`, i18n, spec, `e2e/provider-accounts.spec.ts`

**Consumes:** `provider: "AGY"` ở `/logins`; `/logins/:loginId/code`.

**Produces:** `LoginProvider` thêm `'AGY'`; `VaultSite` thêm `'google.com'`.

- [ ] **Step 1: Test (fail):** chọn `agy` thì ẩn "Cách đăng nhập" và hiện ô dán mã; hộp API key không có `agy`; ô tổng agy là `sẵn sàng/tổng`, không có tài khoản thì "Chưa có tài khoản"; kho dùng `google.com`; e2e đăng nhập agy.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt. **Step 4:** lệnh kiểm portal → PASS. **Step 5:** commit `feat(ai-agent): agy accounts`.

---

## Triển khai và thử thật

Hỏi người dùng trước khi gộp `master`. Service trước, portal sau, build Jenkins bằng tay. Đăng nhập một tài khoản, chạy task `facebook-agent` với `provider=agy` có gọi MCP, nối tiếp, xem quota và log. Lùi phiên bản thì xoá tài khoản agy trước.

## Kết quả kiểm

Kiểm ngày 2026-12-27, agy 1.6.4, tài khoản Starter. **Cổng đạt.**

- Mặc định (không luật) agy **cho** chạy shell, ghi file, đọc file trong thư mục làm việc; chỉ chặn đọc ngoài đó. Phải có luật cấm.
- `$HOME/.gemini/antigravity-cli/settings.json`: `{"permissions":{"allow":["mcp(<server>/*)"],"deny":["command(*)","write_file(*)","read_url(*)","read_file(<HOME của lượt>)"]}}`. Đã thử chặn được: shell, shell qua subagent, ghi file, đọc và grep file token, đường dẫn tương đối, tác vụ nền. Không có luật `unsandboxed(*)`.
- Công cụ còn lại gồm `search_web`, nhóm `browser_*`, `open_browser_url`, `generate_image`: không đọc được token; chưa thử cấm.
- Stream: chạy `--input-format stream-json --output-format stream-json` (không kèm `-p`). Đầu vào một dòng `{"event":"user","message":{"content":"…"}}`. Đầu ra `event` = `init` (có `conversation_id`), `step_update` (`text_delta`), `result` (`result.{conversation_id,status,response,error,usage}`). Prompt bắt đầu bằng `-` chạy được.
- Token hết hạn: agy tự làm mới và ghi lại file; refresh token giữ nguyên.
- Binary glibc: đổi image sang `node:24-slim`.
- Bản ghim: `https://storage.googleapis.com/antigravity-public/antigravity-cli/1.6.4-4620199824064512/linux-x64/cli_linux_x64.tar.gz`, sha512 `ec5844c3130cd78b9ccdb10ec9bf6f6ec960933b4cc3efe7c23c6a80b4635591d2a4b3cc9d8e25c5afe0b60adddca3452cbea67112bade42f09240ad5e1d3272`. Tắt tự cập nhật: `AGY_CLI_DISABLE_AUTO_UPDATE=true`.
- Chưa có: câu lỗi hết quota và token bị thu hồi; dùng mặc định `/quota|RESOURCE_EXHAUSTED|429/i` và `/UNAUTHENTICATED|invalid_grant|not signed in|401/i`.
