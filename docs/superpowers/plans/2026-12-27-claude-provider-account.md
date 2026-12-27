# Claude Provider Account Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Tài khoản Claude trong kho của `ai-agent-sdk-service`: đăng nhập trên portal hoặc API key, service tự chọn, làm mới token và đổi tài khoản khi hết hạn mức.

**Architecture:** Dùng lại `PooledAgentRuntime`, `AccountPool` và `AccountLoginService`; phần riêng của Claude nằm trong `integrations/claude` (CLI đăng nhập, thư mục chạy) và một port `ClaudeLoginGateway`. Portal thêm lựa chọn provider vào hai hộp thoại sẵn có.

**Tech Stack:** Node 24, TypeScript, `node:test`, Claude Code 2.1.357, `@anthropic-ai/claude-agent-sdk` 0.3.357, MongoDB; Angular, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-12-27-claude-provider-account-design.md`

## Global Constraints

- Repo: `ai-agent-sdk-service`, `dev-tool-web`; nhánh `feature/20261227_claude_provider_account`, tạo từ `origin/master`.
- Token, API key, mã đăng nhập không được xuất hiện trong log, request log, response, argv, thông báo lỗi.
- Trường gửi mã đăng nhập tên đúng là `loginSecretCode`.
- Codex chạy như cũ: không sửa ý nghĩa test Codex hiện có.
- Không có tài khoản Claude nào khác `DISABLED` thì chạy y như hiện nay.
- BE theo `docs/standards/rules/backend-nodejs-coding-rules.md`; FE theo `fe-code-structure-rules.md` (`app-*`, i18n vi + en, mobile-first, `.spec.ts`). UTF-8 không BOM.
- Không thêm thư viện mới.
- Kiểm service: `npm run typecheck && npm run lint && npm run arch:check && npm test && npm run build && npm run verify:openapi`.
- Kiểm portal: `npm run test -- --watch=false && npm run typecheck && npm run lint && npm run e2e && npm run build-prod` (lint có sẵn 2 lỗi ở `features/novel-translate`; E2E chỉ Chromium).

## Review Focus

- Dán mã kèm khoảng trắng hoặc xuống dòng: được cắt bỏ, đăng nhập vẫn được (Task 2).
- Hai task cùng thấy token sắp hết hạn: chỉ làm mới một lần, không đốt refresh token (Task 4).
- Cùng email có mục `chatgpt.com` trong kho: tài khoản Claude không được gắn vào mục đó (Task 6).
- Đăng nhập lại Claude mà chọn nhầm tài khoản khác: tạo/cập nhật đúng tài khoản theo `accountId`, không ghi đè bản đang đăng nhập lại (Task 3).
- `projects/` đã là thư mục thật do lượt chạy qua 9router: chuyển nội dung sang PVC, không mất hội thoại (Task 4).

---

### Task 1: Kiểm bằng tài khoản thật (không viết code sản phẩm)

**Files:** Modify: file plan này (mục "Kết quả kiểm thật" ở cuối).

**Produces:** tên trường thật, tuổi access token, dạng `rate_limit_event`, câu lỗi. Task 2–5 dùng đúng các giá trị ghi ở đây thay cho mặc định trong plan.

- [ ] **Step 1:** Chạy `node_modules/.bin/claude auth login --claudeai` với `HOME`, `CLAUDE_CONFIG_DIR` là thư mục tạm quyền 0700, stdin qua FIFO; gửi link cho người dùng, nhận mã, ghi vào FIFO. Expected: exit 0, có `.credentials.json`.
- [ ] **Step 2:** In **tên** trường (không in giá trị) của `.credentials.json` và `oauthAccount` trong `.claude.json`; tính `expiresAt - now`. Expected: có `claudeAiOauth.{accessToken,refreshToken,expiresAt,scopes}` và một mã tài khoản ổn định.
- [ ] **Step 3:** Chạy một prompt ngắn bằng Agent SDK với `CLAUDE_CODE_OAUTH_TOKEN` và `CLAUDE_CONFIG_DIR` rỗng khác; ghi lại `session_id` và `rate_limit_event`. Expected: có câu trả lời.
- [ ] **Step 4:** Làm mới bằng `CLAUDE_CODE_OAUTH_REFRESH_TOKEN` + `CLAUDE_CODE_OAUTH_SCOPES` (cách nhau bằng dấu cách) vào thư mục tạm thứ ba. Ghi: refresh token có đổi không, access token cũ còn gọi được không.
- [ ] **Step 5:** Có tài khoản thứ hai thì đăng nhập và `resume` session ở Step 3 (cùng `projects/`). Không có thì ghi "chưa kiểm".
- [ ] **Step 6:** Xoá mọi thư mục tạm, ghi kết quả vào plan, commit.

**Cổng:** Step 1–4 không đạt thì dừng và bàn lại với người dùng.

---

### Task 2: Cổng đăng nhập Claude

**Files:**
- Create: `src/integrations/claude/ClaudeAccountGateway.ts`, `test/fixtures/fake-claude-auth.mjs`
- Modify: `src/modules/provider-account/domain/model/providerAccount.ts`, `.../providerAccountGateway.ts`, `.../domain/type/providerAccountTypes.ts`, `.../application/accountSecretCodec.ts`, `.../testing/fakeAccountGateway.ts`
- Test: `src/integrations/claude/ClaudeAccountGateway.test.ts`

**Produces:**
```ts
export type LoginMethod = "CALLBACK" | "DEVICE" | "CODE";
export type ClaudeLoginSecret = { kind: "CLAUDE_LOGIN"; accessToken: string; refreshToken: string; scopes: string[]; accountId: string };
export type AccountSecret = CodexLoginSecret | ClaudeLoginSecret | ApiKeySecret;
export type ClaudeLoginOutcome = { externalId: string; secret: ClaudeLoginSecret; tokenExpiresAt?: Date; email?: string };
export type CodeLogin = { authUrl: string; completed: Promise<ClaudeLoginOutcome>; cancel(): Promise<void>; submitCode(code: string): Promise<void> };
export interface ClaudeLoginGateway {
  startCodeLogin(): Promise<CodeLogin>;
  refreshTokens(secret: ClaudeLoginSecret): Promise<{ secret: ClaudeLoginSecret; tokenExpiresAt?: Date }>;
}
```
`ClaudeAccountGateway(options: { workDirectory: string; environment: Readonly<Record<string,string>>; executablePath?: string; timeoutMs?: number })`. Thư mục tạm 0700 trong `workDirectory`, làm cả `HOME` lẫn `CLAUDE_CONFIG_DIR`, `BROWSER=/bin/false`; bỏ `ANTHROPIC_*` và `CLAUDE_CODE_*` khỏi môi trường thừa hưởng.

- [ ] **Step 1: Viết test (fail)**
  - `returns the sign-in link` → `authUrl` bắt đầu `https://claude.ai/`.
  - `completes with the pasted code, trimmed` → `submitCode("  good-code#state \n")`; `outcome.secret.kind === "CLAUDE_LOGIN"`, `externalId === accountId`, `email`, `tokenExpiresAt`.
  - `fails without echoing a wrong code` → `completed` reject; message không chứa mã.
  - `cancel kills the CLI and removes the temp folder`; `gives up after the timeout`.
  - `refresh passes the token in the environment only` → fixture ghi log: env có `CLAUDE_CODE_OAUTH_REFRESH_TOKEN`, `CLAUDE_CODE_OAUTH_SCOPES="user:inference user:profile"`, argv không chứa token.
  - `refresh failure does not leak the token`.
  - codec: `opens a sealed Claude login secret`.
- [ ] **Step 2:** `node --test --import tsx src/integrations/claude/ClaudeAccountGateway.test.ts` → FAIL.
- [ ] **Step 3:** Viết gateway. Lệnh `auth login --claudeai`; lấy link `https://claude.ai/...` đầu tiên trên stdout; refresh chạy `auth login` với hai biến môi trường. `refreshTokens` giữ `accountId` cũ nếu CLI không trả lại.
- [ ] **Step 4:** Chạy lại → PASS; `npm run typecheck` PASS.
- [ ] **Step 5:** `git commit -m "feat(claude): sign in and refresh tokens through the CLI"`

---

### Task 3: API đăng nhập và API key

**Files:**
- Modify: `application/accountLoginService.ts`, `application/providerAccountCommandService.ts`, `api/providerAccount.routes.ts`, `api/request/providerAccountRequests.ts`, `src/modules/openapi/openapi.tsoa.ts`, `openapi.models.ts`, `src/common/error/AiAgentSdkErrorCode.ts`, `src/bootstrap/providerAccountBootstrap.ts`
- Test: `application/providerAccountService.test.ts`, `api/providerAccount.routes.test.ts` (hoặc file test route hiện có), test request log

**Consumes:** `ClaudeLoginGateway`, `CodeLogin` (Task 2).

**Produces:**
- `new AccountLoginService(gateway, claudeGateway, repository, codec, options)`.
- `start({ label, provider?: "CODEX"|"CLAUDE", maxConcurrent?, method? }, actor)`; `provider` mặc định `CODEX`; Claude luôn `method = "CODE"`.
- `submitCode(loginId: string, code: string): Promise<LoginView>` — chờ đăng nhập xong rồi trả view.
- `POST /logins/:loginId/code` body `{ loginSecretCode: string }` (1–4000).
- `POST /` nhận `CLAUDE` + `API_KEY`.

- [ ] **Step 1: Viết test (fail)**
  - `starts a Claude login with the code method` → `method "CODE"`, có `authUrl`, không có `userCode`.
  - `saves the Claude account after the code` → account `provider "CLAUDE"`, `authType "LOGIN"`, `externalId`, `tokenExpiresAt`.
  - `updates the same Claude account by account id and leaves others alone`.
  - `a new Claude login replaces the pending one`.
  - `rejects a code for a Codex login` → `ACCOUNT_07`.
  - `creates a Claude API key account`; `still rejects AGY and TOKEN`.
  - route: 401 không token, 403 thiếu quyền, 200 có quyền; response và request log không chứa giá trị `loginSecretCode` (dùng chuỗi `LOGMARK`).
- [ ] **Step 2:** `node --test --import tsx "src/modules/provider-account/**/*.test.ts"` → FAIL.
- [ ] **Step 3:** Cài đặt. Đổi message `ACCOUNT_07` thành `Login input is not valid for this login`. Đăng nhập xong tra `findByExternalId("CLAUDE", …)`.
- [ ] **Step 4:** Toàn bộ lệnh kiểm service → PASS.
- [ ] **Step 5:** `git commit -m "feat(provider-account): Claude login and API key endpoints"`

---

### Task 4: Pool chạy Claude

**Files:**
- Create: `src/integrations/claude/ClaudeRunHomes.ts`
- Modify: `agent-runtime/agentRuntime.ts`, `domain/model/ProviderOutcome.ts`, `domain/policy/ExecutionResultPolicy.ts`, `integrations/claude/ClaudeSdkRuntime.ts`, `application/pooledAgentRuntime.ts`, `application/accountStateService.ts`, `domain/policy/runFailurePolicy.ts`, `test/fixtures/fake-claude.mjs`
- Test: `ClaudeRunHomes.test.ts`, `ClaudeSdkRuntime.test.ts`, `pooledAgentRuntime` test, `accountStateService` test, policy test

**Consumes:** `ClaudeLoginGateway.refreshTokens` (Task 2).

**Produces:**
```ts
export type AccountAuth = { apiKey?: string; oauthToken?: string };
export type RateLimitSignal = { windowMinutes: 300 | 10080; usedPercent?: number; resetsAt?: Date; rejected: boolean };
// AgentExecutionResult.rateLimits?: RateLimitSignal[]
// ClaudeRunHomes implements RunHomes; new ClaudeRunHomes({ homeRoot }); create() trả { path: agentHome, remove: noop }
// PooledRuntimeDependencies thêm provider: "CODEX" | "CLAUDE"
// AccountStateService(repository, gateway, claudeGateway, codec, now?); recordRateLimits(accountId, signals): Promise<void>
```
`five_hour` → 300; mọi loại `seven_day*` → 10080; `utilization` (0–1) nhân 100.

- [ ] **Step 1: Viết test (fail)**
  - `links projects to the shared folder` → `agentHome/projects` là symlink tới `_providers/claude/projects/<agent>`; `moves an existing projects folder before linking`; gọi hai lần không lỗi.
  - `an account token replaces router settings` → có `accountAuth.oauthToken` thì env con có `CLAUDE_CODE_OAUTH_TOKEN`, không có `ANTHROPIC_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_API_KEY`; `apiKey` thì ngược lại. Token không ở argv.
  - `reports rate limit events`.
  - `switches account and resumes when Claude rejects for quota` → tài khoản đầu cooldown tới `resetsAt`, lượt sau có `threadId` cũ, `resumeOnly`.
  - `stores usage after a completed run` → `quota.windows` có 300 và 10080.
  - `refreshes a token about to expire before running` (còn < timeout + 10 phút; timeout không đặt thì tính 60 phút); `two tasks refresh once`.
  - `marks needs login when a refreshed token is still rejected`; `keeps the account on a network refresh error`.
  - `names the provider when no account is available` → "No Claude account is available…".
  - `never reads Codex quota for a Claude account`.
- [ ] **Step 2:** Chạy các file test trên → FAIL.
- [ ] **Step 3:** Cài đặt. Phân loại lỗi Claude: `rejected` là QUOTA; câu lỗi lấy từ Task 1, mặc định QUOTA `/usage limit|hit your limit/i`, AUTH `/authentication_error|OAuth token (has )?expired|invalid x-api-key|401 Unauthorized/i`. Regex Codex giữ nguyên.
- [ ] **Step 4:** Toàn bộ lệnh kiểm service → PASS.
- [ ] **Step 5:** `git commit -m "feat(claude): run tasks on pooled accounts"`

---

### Task 5: Nối vào service và job làm mới

**Files:**
- Modify: `src/bootstrap/providerAccountBootstrap.ts`, `src/main.ts`, `application/accountMaintenanceRunner.ts`
- Test: runner test, test bootstrap/app hiện có

**Consumes:** Task 2–4.

**Produces:** `createProviderAccountModule({ …, claudeRuntime, claudeEnvironment })` trả `{ codexRuntime, claudeRuntime, createRouter, stop }`.

- [ ] **Step 1: Viết test (fail)**
  - `refreshes Claude tokens that expire within two hours` (ngưỡng = 2 giờ, hoặc nửa tuổi token đo ở Task 1 nếu token sống dưới 4 giờ; khi đó đổi chu kỳ job tương ứng).
  - `skips disabled and API key Claude accounts`; `Codex threshold stays 48 hours`; `does not read quota for Claude`.
  - `runs through the inner runtime when no Claude account is enabled`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài đặt; `main.ts` đưa `claude: providerAccounts.claudeRuntime` vào resolver.
- [ ] **Step 4:** Toàn bộ lệnh kiểm service → PASS.
- [ ] **Step 5:** `git commit -m "feat(provider-account): wire Claude accounts into the service"`

---

### Task 6: Portal

**Files (dưới `src/app/features/ai-agent/`):**
- Modify: `models/provider-account.{dto,model}.ts`, `models/vault-match.ts`, `api/provider-accounts-api.service.ts`, `api/credential-vault-api.service.ts`, `stores/account-login.store.ts`, `stores/vault-link.store.ts`, `pages/provider-accounts/**`, `src/app/core/i18n/features/ai-agent.i18n.json`
- Test: `.spec.ts` tương ứng, `e2e/provider-accounts.spec.ts`

**Consumes:** API Task 3.

**Produces:** `NewLogin.provider`, `NewApiKeyAccount.provider` (`'CODEX' | 'CLAUDE'`); `LoginMethod` thêm `'CODE'`; `submitCode(loginId, loginSecretCode)`; `matchesLogin(entry, email, site)`; `findByLogin(email, site)`; vault `begin({ accountId, label, email, site })` với `site` = `chatgpt.com` | `claude.ai`.

- [ ] **Step 1: Viết test (fail)**
  - api: body có `provider`; `submitCode` gửi `{ loginSecretCode }`.
  - store: login `CODE` thì nộp qua `/code`; phản hồi `FAILED` chuyển bước `FAILED`.
  - hộp đăng nhập: chọn Claude thì ẩn "Cách đăng nhập", bước chờ có link, ô dán mã, nút Hoàn tất (≥ 44px); đăng nhập lại khoá provider của tài khoản; ô mã trống lại ở lượt mới.
  - hộp API key: gửi provider đã chọn.
  - vault: `does not link a Claude account to a chatgpt.com entry with the same email`.
  - trang: tổng Claude là `sẵn sàng/tổng` khi có tài khoản, không có thì "Đang chạy qua 9router".
  - e2e: đăng nhập Claude bằng mã, lưu vào kho.
- [ ] **Step 2:** `npm run test -- --watch=false` → FAIL.
- [ ] **Step 3:** Cài đặt theo mục "Portal" của spec. Chuỗi i18n vi + en; tiêu đề hộp đổi thành "Đăng nhập tài khoản".
- [ ] **Step 4:** Toàn bộ lệnh kiểm portal → PASS; chụp màn 375px và 1440px bước dán mã.
- [ ] **Step 5:** `git commit -m "feat(ai-agent): sign in to Claude accounts"`

---

## Triển khai và thử thật

1. Đẩy nhánh feature, gộp `master` service trước, portal sau; Jenkins không tự chạy nên bấm build tay.
2. Kiểm: pod Running đúng image, API mới trả 401 khi không token, log không có mã.
3. Người dùng đăng nhập một tài khoản Claude trên portal. Kiểm `ACTIVE`, có `tokenExpiresAt`.
4. Chạy một task `facebook-agent` hoặc `playwright-agent` với `provider = claude`, rồi nối tiếp; kiểm thư mục `_providers/claude/projects` và log.
5. Sau khi access token đầu hết hạn: kiểm job đã làm mới (đặt lịch kiểm).

Lùi: xoá tài khoản Claude trên portal rồi mới lùi image.

## Kết quả kiểm thật

Đăng nhập thật ngày 2026-12-27 (gói Pro):

- `.credentials.json` → `claudeAiOauth`: `accessToken`, `refreshToken`, `expiresAt` (ms), `refreshTokenExpiresAt`, `scopes`, `subscriptionType`, `rateLimitTier`, `accountUuid`, `organizationUuid`.
- `.claude.json` → `oauthAccount`: `accountUuid`, `emailAddress`, `organizationUuid`.
- `externalId` = `accountUuid`; email = `oauthAccount.emailAddress`.
- Access token sống 8 giờ: ngưỡng job 2 giờ và chu kỳ 1 giờ giữ nguyên.
- Refresh token có hạn khoảng 29 ngày. Chưa biết làm mới có gia hạn không: nếu không, mỗi tháng phải đăng nhập lại.
- Scopes: `user:file_upload user:inference user:mcp_servers user:plugins user:privacy_consents:write user:profile user:sessions:claude_code`.

Ruling: người dùng bảo không chạy thử trên tài khoản, nên Step 3–5 (chạy bằng access token, làm mới, nối tiếp chéo) **chưa kiểm**. Sai thì phải sửa sau khi triển khai. Dùng mặc định trong plan cho `rate_limit_event` và câu lỗi.
