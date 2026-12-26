# Kho tài khoản provider (giai đoạn Codex, phần service) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `ai-agent-sdk-service` tự giữ nhiều tài khoản Codex, tự chọn tài khoản còn hạn mức, hết thì đổi và nối tiếp đúng hội thoại, không cần 9router.

**Architecture:** Module mới `provider-account` giữ tài khoản (MongoDB, mã hoá) và bọc `CodexSdkRuntime` bằng `PooledAgentRuntime`. Mỗi lần chạy dựng một `CODEX_HOME` tạm có `auth.json` của tài khoản được chọn, còn hội thoại nằm ở thư mục chung trên PVC. Đăng nhập, đọc hạn mức, làm mới token đi qua `codex app-server` trong `integrations/codex`.

**Tech Stack:** Node 24, TypeScript ESM, express 5, `node:test` + tsx, `@devtoolapplication/core-*` 1.1.0, `@openai/codex-sdk` / `@openai/codex` 0.180.0, mongodb 7, zod 4, tsoa.

**Spec:** [`docs/superpowers/specs/2026-12-26-provider-account-pool-design.md`](../specs/2026-12-26-provider-account-pool-design.md)

Plan portal (đi kèm): [`2026-12-26-provider-account-pool-portal.md`](2026-12-26-provider-account-pool-portal.md). Phần này phải xong trước.

## Global Constraints

- Repo `devToolApplication/ai-agent-sdk-service`, nhánh `feature/20261226_provider_account_pool` từ `master` (`e3ba8d7`). Đường dẫn trong plan tính từ gốc repo đó.
- Đọc trước: `CLAUDE.md`, `docs/standards/rules/backend-nodejs-coding-rules.md`, `be-keycloak-authorization-rules.md`, `deployment-k8s-rules.md` (trong repo `dev-tool-project`).
- Refresh token, access token, API key không được xuất hiện trong log, request log, response, dòng lệnh, message lỗi.
- `maxConcurrent`: số nguyên 1–50 (spec: ≥ 1; trần 50 do plan đặt), mặc định **3**, riêng từng tài khoản.
- Mã hoá `v1` AES-256-GCM, khoá `SECRET_ENCRYPTION_KEY` (cùng tên với các service Java). Callback secret vẫn dùng `AI_AGENT_SECURITY_SECRET_KEY`. Collection `provider_accounts`.
- Quyền: mọi route `/v1/admin/provider-accounts` chỉ role `AI_SDK_ADMIN`; `anyRole` chỉ gọi trong `src/common/security/Permissions.ts`.
- Đăng nhập chờ tối đa **15 phút**. Đọc hạn mức lúc khởi động, **mỗi 10 phút**, và sau mỗi lần chạy. Làm mới token **mỗi giờ** cho access token còn dưới **48 giờ**. Không biết giờ reset thì chờ **1 giờ**.
- Câu nối tiếp sau khi hết hạn mức, đúng nguyên văn: `Lượt trước bị ngắt do hết hạn mức. Làm tiếp, không lặp lại việc đã làm.`
- Không có tài khoản nào khác `DISABLED` thì chạy y như hiện nay (9router). Có mà không tài khoản nào dùng được thì lỗi, **không** quay về 9router.
- Tên file theo repo hiện có: camelCase trong `modules/`, `common/`; PascalCase trong `integrations/`, `common/security`, `common/task`.
- `scripts/check-size.mjs`: file ≤ 400 dòng, hàm ≤ 40, ≤ 4 tham số (ESLint `max-params` tính cả constructor), lồng ≤ 3; cấm tên method `process|handle|doWork|execute|run` (trừ danh sách hợp đồng) và class chứa `Helper|Manager|Processor|Common|New|Old|V2`.
- `scripts/architecture-check.mjs`: `process.env` chỉ ở `config/`, `bootstrap/`, `main.ts`; không `JSON.parse` trong `modules/`; không `Router()` trong `modules/`. `application` không import `infrastructure` hay `integrations`.

## Review Focus

1. Câu trả lời của agent hoặc lỗi của một MCP server có chữ "usage limit" / "401": tài khoản không được bị phạt. (Task 2, Task 8)
2. Lỗi xảy ra trước khi lượt chạy bắt đầu: gửi lại **prompt gốc**, không gửi câu "làm tiếp" (nếu không, việc được giao bị mất). (Task 8)
3. Hai task cùng phát hiện token hỏng: chỉ làm mới **một lần** (dùng lại refresh token đã xoay sẽ làm hỏng tài khoản). (Task 7)
4. Khởi động lại service: `_providers/` còn nguyên và không hiện thành agent. (Task 1)
5. Mọi tài khoản đang chờ reset: lỗi ngay kèm giờ reset, không gọi 9router. (Task 8)

## Quyết định của plan (spec không nói hoặc nói khác)

| Quyết định | Lý do | Nếu sai thì |
|---|---|---|
| `externalId` = `<account_id>:<sub trong id_token>` | tài khoản Team chung `account_id` | đăng nhập lại có thể tạo bản ghi thừa |
| Body dùng field `apiKey` (không phải `secret`) | core log và request log che theo tên field | — |
| Làm mới token xong được thử lại **cùng** tài khoản một lần | spec: "làm mới một lần" | — |
| Đọc hạn mức thấy chạm trần thì đặt `cooldownUntil`; không tự gỡ | hết giờ tự mở; muốn mở sớm thì tắt rồi bật | tài khoản nghỉ lâu hơn cần |
| Lỗi xác thực của tài khoản `LOGIN` sau khi làm mới vẫn lỗi: đọc hạn mức được thì coi tài khoản còn tốt | tránh đánh `NEEDS_LOGIN` nhầm | một task lỗi thay vì đổi tài khoản |
| `GET /` phân trang (mặc định 100, tối đa 100 — trần của core-web) | checklist Node: list phải phân trang | — |
| Tối đa 3 đăng nhập chờ cùng lúc | mỗi cái là một tiến trình app-server | — |
| Bỏ cả `CODEX_OPENAI_BASE_URL` khi dùng kho | đó là địa chỉ 9router | — |
| Một `AccountMaintenanceRunner` cho cả hạn mức và token (spec ghi `TokenRefreshRunner`) | một chỗ đặt timer | — |

## File Structure

```
src/common/security/Permissions.ts, SecretCrypto.ts        (secretCrypto chuyển từ modules/ai-task)
src/common/task/KeyedLock.ts
src/modules/agent-catalog/reservedDirectories.ts
src/modules/provider-account/
  domain/type/providerAccountTypes.ts
  domain/model/{providerAccount, providerAccountRepository, providerAccountGateway, runHomes}.ts
  domain/policy/{accountSelectionPolicy, runFailurePolicy}.ts
  application/{accountSecretCodec, accountPool, accountStateService, pooledAgentRuntime,
               accountLoginService, providerAccountCommandService, providerAccountQueryService,
               accountMaintenanceRunner}.ts
  api/{providerAccount.routes, request/providerAccountRequests, response/providerAccountResponse}.ts
  infrastructure/persistence/mongoProviderAccounts.ts
  testing/{inMemoryProviderAccounts, fakeAccountGateway}.ts
src/integrations/codex/{CodexRunHomes, CodexAppServerClient, CodexAccountGateway}.ts
src/config/properties/providerAccountProperties.ts
src/bootstrap/providerAccountBootstrap.ts
test/fixtures/fake-codex-app-server.mjs
```

Test đặt cạnh file (`*.test.ts`). Lệnh chạy một file: `node --test --import tsx <đường dẫn>`.

---

### Task 1: Thư mục dành riêng sống qua khởi động

**Package:** `modules/agent-catalog`

**Files:**
- Create: `src/modules/agent-catalog/reservedDirectories.ts`
- Modify: `agentHomeTemplateSync.ts` (`pruneStaleAgents`), `aiAgentRepository.ts` (`isValidAgentCode`)
- Test: `src/modules/agent-catalog/reservedDirectories.test.ts`

**Interfaces:**
- Produces: `isReservedRuntimeName(name: string): boolean` — `true` khi tên bắt đầu bằng `_` hoặc `.`.

- [ ] **Step 1: Viết test lỗi trước**
  - `"startup sync keeps reserved folders"`: `runtimeRoot` có `_providers/codex/sessions/a/x.jsonl`, `_runs/r1/`, `old-agent/`; template có một agent `a`. Sau `syncAgentHomeTemplates`, file trong `_providers` và `_runs/r1` còn, `old-agent` mất.
  - `"reserved folders are not agents"`: có `_providers/codex/`. `new FileSystemAiAgentRepository(root).list()` không chứa `_providers`; `findByCode("_providers")` reject `/Invalid agent code/`.
- [ ] **Step 2:** `node --test --import tsx src/modules/agent-catalog/reservedDirectories.test.ts` → FAIL (file `_providers` bị xoá).
- [ ] **Step 3:** Cài `isReservedRuntimeName` và dùng ở hai chỗ.
- [ ] **Step 4:** Chạy lại → PASS; `npm test` → PASS.
- [ ] **Step 5:** `git add src/modules/agent-catalog && git commit -m "fix(agent-catalog): keep reserved runtime folders"`

---

### Task 2: Kiểu dữ liệu và chính sách thuần

**Package:** `modules/provider-account/domain`

**Files:**
- Create: `domain/type/providerAccountTypes.ts`, `domain/model/providerAccount.ts`, `domain/policy/accountSelectionPolicy.ts`, `domain/policy/runFailurePolicy.ts`
- Test: `domain/policy/accountSelectionPolicy.test.ts`, `runFailurePolicy.test.ts`

**Interfaces:**
- Produces:

```ts
// providerAccountTypes.ts
export type AccountProvider = "CODEX" | "CLAUDE" | "AGY";
export type AuthType = "LOGIN" | "API_KEY" | "TOKEN";
export type AccountStatus = "ACTIVE" | "DISABLED" | "NEEDS_LOGIN";
export const DEFAULT_MAX_CONCURRENT = 3;
export const DEFAULT_COOLDOWN_MS = 3_600_000;

// providerAccount.ts
export type QuotaWindow = { usedPercent: number; windowMinutes?: number; resetsAt?: Date };
export type AccountQuota = { windows: QuotaWindow[]; limitReached: boolean; plan?: string; readAt: Date };
export type CodexLoginSecret = { kind: "CODEX_LOGIN"; idToken: string; accessToken: string; refreshToken: string; accountId: string };
export type ApiKeySecret = { kind: "API_KEY"; apiKey: string };
export type AccountSecret = CodexLoginSecret | ApiKeySecret;
export type ProviderAccount = {
  id: string; provider: AccountProvider; authType: AuthType; label: string; externalId?: string;
  sealedSecret: string; status: AccountStatus; maxConcurrent: number;
  cooldownUntil?: Date; quota?: AccountQuota; tokenExpiresAt?: Date; lastUsedAt?: Date;
  createdAt: Date; createdBy: string; updatedAt: Date; updatedBy: string;
};

// accountSelectionPolicy.ts
export type Selection =
  | { kind: "SELECTED"; account: ProviderAccount }
  | { kind: "BUSY" }
  | { kind: "UNAVAILABLE"; earliestReset?: Date };
export function selectAccount(input: { accounts: readonly ProviderAccount[]; running: ReadonlyMap<string, number>; excluded: ReadonlySet<string>; now: Date }): Selection;
export function isPoolInUse(accounts: readonly ProviderAccount[]): boolean;
export function usedPercentOf(account: ProviderAccount, now: Date): number;
export function cooldownFromQuota(quota: AccountQuota, now: Date): Date | undefined;

// runFailurePolicy.ts
export type RunFailure = "QUOTA" | "AUTH" | "OTHER";
export function classifyRunFailure(errorTexts: readonly (string | undefined)[]): RunFailure;
```

- [ ] **Step 1: Viết test lỗi trước**
  - `"picks the lowest of the two windows' maximum"`: A windows 10% và 80%, B 30% và 40% → B.
  - `"a window past its reset counts as unused"`: cửa sổ 100% có `resetsAt` < now → `usedPercentOf` = 0.
  - `"ties go to fewer running tasks, then least recently used"`: chưa từng dùng đứng trước.
  - `"skips disabled, needs-login, cooling and excluded accounts"`.
  - `"busy when every eligible account is at maxConcurrent"` → `{kind:"BUSY"}`.
  - `"unavailable reports the earliest future reset"`: hai tài khoản chờ tới 10:00 và 09:00 → `earliestReset` 09:00.
  - `isPoolInUse`: `[]` và toàn `DISABLED` → `false`; một `NEEDS_LOGIN` → `true`.
  - `cooldownFromQuota`: `limitReached:false` → `undefined`; hai cửa sổ ≥ 100% → `resetsAt` muộn hơn; `limitReached:true` không cửa sổ nào đầy → `now + 3_600_000`.
  - `classifyRunFailure`:

| Chuỗi | Kết quả |
|---|---|
| `You’ve hit your usage limit. Upgrade to Pro ...` (dấu ’ cong) | QUOTA |
| `unexpected status 401 Unauthorized: x, url: https://chatgpt.com/backend-api/codex/responses` | AUTH |
| `Your access token could not be refreshed because your refresh token has expired. Please log out and sign in again.` | AUTH |
| `Incorrect API key provided: sk-***` | AUTH |
| `unexpected status 401 Unauthorized: x, url: https://mcp.example.test/sse` | OTHER |
| `stream disconnected before completion`, `[undefined]` | OTHER |

- [ ] **Step 2:** Chạy hai file test → FAIL (module chưa có).
- [ ] **Step 3:** Cài theo chữ ký trên. Mẫu lỗi:

```ts
const QUOTA = /your usage limit|usage_limit_reached|insufficient_quota|exceeded your current quota/i;
const AUTH = /access token could not be refreshed|log out and sign in again|unexpected status 401 Unauthorized[^\n]*url: https:\/\/(api\.openai\.com|chatgpt\.com)|Incorrect API key provided|invalid_api_key/i;
```

- [ ] **Step 4:** Chạy lại → PASS; `npm run arch:check` → PASS.
- [ ] **Step 5:** Commit `feat(provider-account): domain types and selection policies`.

---

### Task 3: Mã hoá, quyền, mã lỗi, khoá

**Package:** `common`, `modules/provider-account/application`

**Files:**
- Create: `src/common/security/SecretCrypto.ts`, `src/common/security/Permissions.ts`, `src/common/task/KeyedLock.ts`, `application/accountSecretCodec.ts`
- Delete: `src/modules/ai-task/callbackSecretCrypto.ts` (nội dung chuyển sang `SecretCrypto.ts`, sửa import ở `callbackSecretMigration.ts`, `aiTaskCallbackService.ts` và test)
- Modify: `src/common/error/AiAgentSdkErrorCode.ts`
- Test: `src/common/task/KeyedLock.test.ts`, `application/accountSecretCodec.test.ts`

**Interfaces:**
- Consumes: `AccountSecret` (Task 2).
- Produces:

```ts
export function encryptV1Secret(value: string, secretKey: string): string;   // giữ nguyên
export function decryptSecretValue(value: string, secretKey: string): string; // giữ nguyên
export function decryptV1Secret(value: string, secretKey: string): string;    // chỉ nhận "v1.", sai thì throw
export const CAN_MANAGE_PROVIDER_ACCOUNT = anyRole("AI_SDK_ADMIN");
export class KeyedLock { acquire(key: string, signal?: AbortSignal): Promise<(() => void) | undefined>; }  // undefined khi signal abort
export class AccountSecretCodec {
  constructor(secretKey: string | undefined);
  get isConfigured(): boolean;
  seal(secret: AccountSecret): string;   // thiếu khoá: AppException ACCOUNT_03
  open(sealed: string): AccountSecret;
}
```

Mã lỗi mới trong `AiAgentSdkErrorCode`:

| Tên | code | status |
|---|---|---|
| `PROVIDER_ACCOUNT_NOT_FOUND` | `ACCOUNT_01` | 404 |
| `PROVIDER_ACCOUNT_UNSUPPORTED` | `ACCOUNT_02` | 400 |
| `PROVIDER_ACCOUNT_KEY_MISSING` | `ACCOUNT_03` | 503 |
| `PROVIDER_LOGIN_NOT_FOUND` | `ACCOUNT_04` | 404 |
| `PROVIDER_LOGIN_LIMIT` | `ACCOUNT_05` | 429 |
| `PROVIDER_LOGIN_FAILED` | `ACCOUNT_06` | 502 |

- [ ] **Step 1: Test**
  - `"a second holder waits until release"`, `"different keys do not block"`, `"an aborted wait returns undefined and does not block the next holder"`.
  - `"seals and opens a login secret"`: chuỗi mã hoá bắt đầu `v1.` và không chứa access token; `open` trả đúng object.
  - `"rejects a value that is not v1"`: `open("plaintext")` throw.
  - `"without a key sealing fails with ACCOUNT_03"`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài. Codec dùng `JsonCodec` của core để chuyển object ↔ chuỗi.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run arch:check` → PASS (test callback secret cũ vẫn xanh).
- [ ] **Step 5:** Commit `feat(provider-account): secret codec, permission, error codes, keyed lock`.

---

### Task 4: Lưu tài khoản

**Package:** `modules/provider-account/{domain/model, infrastructure/persistence, testing}`

**Files:**
- Create: `domain/model/providerAccountRepository.ts`, `infrastructure/persistence/mongoProviderAccounts.ts`, `testing/inMemoryProviderAccounts.ts`
- Test: `infrastructure/persistence/providerAccountPersistence.test.ts` (theo mẫu `modules/audio/infrastructure/persistence/audioPersistence.test.ts`: một hợp đồng, chạy với bản giả luôn luôn và với Mongo khi có `MONGODB_TEST_URI`)

**Interfaces:**
- Produces:

```ts
export type NewProviderAccount = Omit<ProviderAccount, "id">;
export type ProviderAccountChanges =
  Partial<Pick<ProviderAccount, "label" | "sealedSecret" | "status" | "maxConcurrent" | "quota" | "tokenExpiresAt" | "lastUsedAt">>
  & { cooldownUntil?: Date | null; updatedBy?: string };   // null = xoá
export interface ProviderAccountRepository {
  list(provider?: AccountProvider): Promise<ProviderAccount[]>;   // theo createdAt tăng dần
  findById(id: string): Promise<ProviderAccount | undefined>;
  findByExternalId(provider: AccountProvider, externalId: string): Promise<ProviderAccount | undefined>;
  insert(account: NewProviderAccount): Promise<ProviderAccount>;
  update(id: string, changes: ProviderAccountChanges): Promise<ProviderAccount | undefined>;
  remove(id: string): Promise<boolean>;
}
export function createMongoProviderAccounts(db: Db, now?: () => Date): Promise<ProviderAccountRepository>;
export class InMemoryProviderAccounts implements ProviderAccountRepository { constructor(now?: () => Date) }
```

Document: `_id` là `randomUUID()`; audit là `created_at`, `created_by`, `updated_at`, `updated_by`; còn lại camelCase. Index unique `{provider:1, externalId:1}` với `partialFilterExpression: { externalId: { $type: "string" } }`. `update` tự ghi `updated_at`.

- [ ] **Step 1:** Viết hợp đồng: insert → `findById` trả đủ field kể cả `quota.windows[0].resetsAt` là `Date`; `findByExternalId`; `list("CODEX")` lọc và giữ thứ tự; `update(id, {cooldownUntil: null})` xoá field; update id lạ → `undefined`; `remove` → `true` rồi `false`; insert trùng `externalId` reject; hai tài khoản không có `externalId` insert được.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài hai bản.
- [ ] **Step 4:** Chạy → PASS. Chạy thêm với Mongo thật: `docker run -d --rm -p 27017:27017 --name pa-mongo mongo:7`, `MONGODB_TEST_URI=mongodb://localhost:27017 node --test --import tsx src/modules/provider-account/infrastructure/persistence/providerAccountPersistence.test.ts` → PASS, rồi `docker stop pa-mongo`.
- [ ] **Step 5:** Commit `feat(provider-account): account repository`.

---

### Task 5: CodexSdkRuntime chạy được bằng tài khoản của kho

**Package:** `modules/agent-runtime`, `integrations/codex`

**Files:**
- Modify: `agentRuntime.ts`, `domain/model/ProviderOutcome.ts`, `domain/policy/ExecutionResultPolicy.ts`, `integrations/codex/CodexSdkRuntime.ts`, `test/fixtures/fake-codex.mjs`
- Test: `integrations/codex/CodexSdkRuntime.test.ts`

**Interfaces:**
- Produces (thêm vào `agentRuntime.ts`):

```ts
/** Có giá trị khi lượt chạy dùng tài khoản của kho: bỏ khoá và địa chỉ provider trong môi trường. */
export type AccountAuth = { apiKey?: string };
// AgentRuntimeContext:   accountAuth?: AccountAuth;
// AgentExecutionRequest: resumeOnly?: boolean;          // mất phiên thì lỗi, không mở phiên mới
// AgentExecutionResult:  turnStarted?: boolean;         // provider đã nhận prompt
//                        failureDetail?: string;        // chẩn đoán khi lỗi; không đưa ra API
//                        errorCode thêm "ACCOUNT_UNAVAILABLE"
```

Khi `context.accountAuth` có giá trị: env bỏ `CODEX_API_KEY`, `OPENAI_*`, `CODEX_OPENAI_BASE_URL`, `ANTHROPIC_AUTH_TOKEN`, `ANTHROPIC_BASE_URL`; `config.model_provider = "openai"`; `new Codex({ apiKey: accountAuth.apiKey })`. `turnStarted` đặt khi có event `turn.started`. `failureDetail` = `diagnostics` khi `exitCode !== 0`.

- [ ] **Step 1: Test**
  - `"pooled run drops provider env and forces the openai provider"`: environment có sáu biến trên và `TRADEBOT_MCP_TOKEN`, context `accountAuth: {}` → env của tiến trình con không có sáu biến, còn `TRADEBOT_MCP_TOKEN`; `argv` chứa `model_provider="openai"`.
  - `"an api key account passes its key through the SDK"`: `accountAuth:{apiKey:"sk-a"}` → `env.CODEX_API_KEY === "sk-a"`, `argv` không chứa `sk-a`.
  - `"resumeOnly never starts a fresh session"`: mode `lost`, `threadId`, `resumeOnly:true` → đúng 1 lần gọi, `status: "FAILED"`.
  - `"reports whether the turn started"`: mode `ok` → `turnStarted === true`; mode `exit-early` → không `true`, có `failureDetail`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài. Trong fake, `thread_id` phát ra bằng id được `resume` (phần tử cuối của `argv`), không có thì `t-1`.
- [ ] **Step 4:** `npm test && npm run typecheck` → PASS. `aiTaskResultMapper.ts` không đổi: `turnStarted`, `failureDetail` không ra API.
- [ ] **Step 5:** Commit `feat(codex): run with a pool account`.

---

### Task 6: Thư mục chạy

**Package:** `modules/provider-account/domain/model`, `integrations/codex`

**Files:**
- Create: `domain/model/runHomes.ts`, `src/integrations/codex/CodexRunHomes.ts`
- Test: `src/integrations/codex/CodexRunHomes.test.ts`

**Interfaces:**
- Consumes: `AccountSecret`.
- Produces:

```ts
export type RunHome = { path: string; remove(): Promise<void> };
export interface RunHomes {
  create(input: { agentCode: string; agentHome: string; secret: AccountSecret }): Promise<RunHome>;
  removeStale(): Promise<void>;
}
export class CodexRunHomes implements RunHomes { constructor(options: { homeRoot: string }) }
// runs: <homeRoot>/_runs/<uuid>/ ; hội thoại: <homeRoot>/_providers/codex/sessions/<agentCode>/
export function codexAuthJson(secret: CodexLoginSecret, refreshToken: string, now: Date): string;
```

`codexAuthJson` trả `{"auth_mode":"chatgpt","OPENAI_API_KEY":null,"tokens":{"id_token","access_token","refresh_token","account_id"},"last_refresh":<ISO>}`. Thư mục chạy truyền `refreshToken = "unused-refresh-token"`; thư mục 0700, file 0600.

- [ ] **Step 1: Test** (đặt `homeRoot` trong thư mục tạm)
  - `"writes a login file without the real refresh token"`: quyền 0600; đọc mọi file trong thư mục chạy, không file nào chứa refresh token thật.
  - `"links only the agent configuration"`: agent home có `config.toml`, `agent-runtime.toml`, `AGENTS.md`, `skills/`, `auth.json`, `state_5.sqlite`, `sessions/` → thư mục chạy chỉ symlink bốn mục đầu; thiếu mục nào thì bỏ qua mục đó.
  - `"sessions survive removal of the run folder"`: ghi file qua `<run>/sessions/`, `remove()`, file còn ở `_providers/codex/sessions/a/`; file của agent home còn nguyên.
  - `"an api key account gets no login file"`.
  - `"rejects an agent code that is not one path segment"`: `"../x"`, `""`, `".."` reject.
  - `"removeStale clears leftover run folders only"`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài. `agentCode` hợp lệ: `/^[A-Za-z0-9][A-Za-z0-9._-]*$/`.
- [ ] **Step 4:** Chạy → PASS.
- [ ] **Step 5:** Commit `feat(codex): per-run CODEX_HOME with shared sessions`.

---

### Task 7: Cấp tài khoản và cập nhật trạng thái

**Package:** `modules/provider-account/{application, domain/model, testing}`

**Files:**
- Create: `domain/model/providerAccountGateway.ts`, `application/accountPool.ts`, `application/accountStateService.ts`, `testing/fakeAccountGateway.ts`
- Test: `application/accountPool.test.ts`, `accountStateService.test.ts`

**Interfaces:**
- Consumes: Task 2, 3, 4.
- Produces:

```ts
export type LoginOutcome = { externalId: string; secret: CodexLoginSecret; tokenExpiresAt?: Date };
export type DeviceLogin = { verificationUrl: string; userCode: string; completed: Promise<LoginOutcome>; cancel(): Promise<void> };
export type RefreshOutcome = { secret: CodexLoginSecret; tokenExpiresAt?: Date };
export interface ProviderAccountGateway {
  startDeviceLogin(): Promise<DeviceLogin>;
  readQuota(secret: CodexLoginSecret): Promise<AccountQuota>;
  refreshTokens(secret: CodexLoginSecret): Promise<RefreshOutcome>;
}

export type AccountLease = { account: ProviderAccount; secret: AccountSecret; release(): void };
export type AcquireResult =
  | { kind: "LEASED"; lease: AccountLease }
  | { kind: "UNAVAILABLE"; earliestReset?: Date }
  | { kind: "ABORTED" };
export class AccountPool {
  constructor(repository: ProviderAccountRepository, codec: AccountSecretCodec, now?: () => Date, pollMs?: number); // pollMs mặc định 5_000
  isInUse(provider: AccountProvider): Promise<boolean>;
  acquire(provider: AccountProvider, excluded: ReadonlySet<string>, signal: AbortSignal): Promise<AcquireResult>;
  runningCount(accountId: string): number;
  wake(): void;   // cấu hình tài khoản vừa đổi
}

export class AccountStateService {
  constructor(repository: ProviderAccountRepository, gateway: ProviderAccountGateway, codec: AccountSecretCodec, now?: () => Date);
  refreshQuota(accountId: string): Promise<AccountQuota | undefined>;   // chỉ LOGIN; lưu quota và cooldown; lỗi thì log, trả undefined
  coolDown(accountId: string, until?: Date): Promise<void>;              // thiếu until: now + DEFAULT_COOLDOWN_MS
  markNeedsLogin(accountId: string): Promise<void>;
  refreshTokens(accountId: string, staleAccessToken: string): Promise<CodexLoginSecret>; // khoá theo tài khoản
}
```

`AccountPool`: đọc danh sách trước, rồi **chọn và tăng số đang chạy trong cùng một nhịp đồng bộ** (không `await` ở giữa). `release()` gọi hai lần chỉ trừ một lần. Cấp được thì ghi `lastUsedAt`.

`refreshTokens`: vào khoá, đọc lại tài khoản; access token đã khác `staleAccessToken` thì trả bản hiện có, không gọi gateway. Gọi được thì **lưu ngay**. Gateway lỗi: `classifyRunFailure` ra `AUTH` hoặc message chứa `refresh token` thì `NEEDS_LOGIN`; lỗi khác giữ nguyên trạng thái. Cả hai đều ném lại.

- [ ] **Step 1: Test**
  - `"never exceeds maxConcurrent"`: hai tài khoản `maxConcurrent` 2, năm `acquire` đồng thời → bốn `LEASED`, cái thứ năm chờ; `release` một cái thì cái thứ năm được cấp.
  - `"an aborted wait returns ABORTED"`.
  - `"all cooling returns UNAVAILABLE with the reset"`.
  - `"wake picks up a raised limit"`: tăng `maxConcurrent` trong repo, `wake()` → cái đang chờ được cấp.
  - `"refreshQuota stores windows and sets the cooldown when reached"`; `"a gateway error keeps the old quota"`.
  - `"two callers with the same stale token refresh once"` → `gateway.refreshCalls === 1`, cả hai nhận token mới.
  - `"an expired refresh token marks the account NEEDS_LOGIN"`; `"a network error does not"`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài. Dùng `KeyedLock` cho làm mới.
- [ ] **Step 4:** Chạy → PASS; `npm run arch:check` → PASS.
- [ ] **Step 5:** Commit `feat(provider-account): account pool and state`.

---

### Task 8: PooledAgentRuntime

**Package:** `modules/provider-account/application`

**Files:**
- Create: `application/pooledAgentRuntime.ts`
- Modify: `test/fixtures/fake-codex.mjs` (mode `by-account`), `scripts/check-size.mjs` (`CONTRACT_METHODS` thêm `src/modules/provider-account/application/pooledAgentRuntime.ts:execute`)
- Test: `application/pooledAgentRuntime.test.ts` — ghép thật `CodexSdkRuntime` + fake codex + `CodexRunHomes` + `AccountPool` + `InMemoryProviderAccounts` + `FakeAccountGateway`

**Interfaces:**
- Consumes: Task 5, 6, 7.
- Produces:

```ts
export const CONTINUE_AFTER_QUOTA_PROMPT = "Lượt trước bị ngắt do hết hạn mức. Làm tiếp, không lặp lại việc đã làm.";
export const CONTINUE_AFTER_AUTH_PROMPT = "Lượt trước bị ngắt giữa chừng. Làm tiếp, không lặp lại việc đã làm.";
export type PooledRuntimeDependencies = {
  inner: AgentRuntime; pool: AccountPool; state: AccountStateService;
  runHomes: RunHomes; now?: () => number;
};
export class PooledAgentRuntime implements AgentRuntime {
  constructor(dependencies: PooledRuntimeDependencies);
  execute(request: AgentExecutionRequest, context: AgentRuntimeContext): Promise<AgentExecutionResult>;
}
```

Luật (quyết định trong lớp này):

1. `!pool.isInUse("CODEX")` → `inner.execute(request, context)` nguyên vẹn.
2. Một deadline `createExecutionDeadline(executionTimeoutMs, request.signal)` cho cả task; mỗi lần thử truyền `executionTimeoutMs` = thời gian còn lại. Có `threadId` thì giữ khoá `KeyedLock` theo nó suốt task.
3. Mỗi lần thử: `acquire` → `runHomes.create` → `inner.execute` với `{...context, homeDirectory: runHome.path, accountAuth}` → `remove()` và `release()` trong `finally`. Thành công thì `void state.refreshQuota(id)`; lỗi thì bước 5–7 tự đọc khi cần.
4. Trả ngay khi `COMPLETED`, timeout, hoặc bị huỷ.
5. Lỗi: `classifyRunFailure([errorMessage, failureDetail])`. **Không** đọc `stdout` (chứa lời của agent). `OTHER` trên tài khoản `LOGIN`: `await state.refreshQuota(id)`, `limitReached` thì coi là `QUOTA`; không thì trả kết quả.
6. `QUOTA`: `quota = await state.refreshQuota(id)`, `coolDown(id, quota && cooldownFromQuota(quota, now))`, loại tài khoản, thử tài khoản khác.
7. `AUTH`, tài khoản `LOGIN` chưa làm mới trong task này: `refreshTokens`, được thì thử lại **ngay trên tài khoản đó** (giữ nguyên lease, chỉ dựng run home mới với secret mới), hỏng thì loại. Đã làm mới mà vẫn `AUTH`: `state.refreshQuota` ra số liệu thì trả kết quả; `undefined` thì `markNeedsLogin` rồi loại. Tài khoản `API_KEY`: `markNeedsLogin` rồi loại.
8. Lần thử sau, khi lần trước `turnStarted`: `{threadId: result.threadId, prompt: CONTINUE_*, resumeOnly: true}`, giữ `outputSchema` và `requestContext` (file context của lượt trước đã bị xoá, runtime dựng file mới). Chưa `turnStarted`: gửi lại request y nguyên.
9. `UNAVAILABLE` → `{status:"FAILED_DEPENDENCY", errorCode:"ACCOUNT_UNAVAILABLE", errorMessage:"No Codex account is available. Earliest reset: <ISO>."}` (không biết giờ: `... Log in again on the provider account screen.`), giữ `threadId`, `stdout` của lần thử cuối.
10. `ABORTED` khi đang chờ: hết giờ → `TIMEOUT`; bị huỷ → `FAILED` + `TASK_ERROR`. `durationMs` là tổng cả task.

- [ ] **Step 1:** Mode `by-account` của fake đọc `$CODEX_HOME/auth.json`, chọn theo tiền tố `access_token`, ghi thêm `accessToken` vào log: `quota-` phát `thread.started`, `turn.started`, `turn.failed` usage limit; `auth-` tương tự với 401 `url: https://chatgpt.com/...`; `mcp401-` với 401 của MCP; `early-` không phát event nào, in `Your access token could not be refreshed` ra stderr rồi thoát 1; `talk-` thành công, câu trả lời chứa `your usage limit`; còn lại thành công.
- [ ] **Step 2: Test**
  - `"with no enabled account the request is untouched"`: không tài khoản / toàn `DISABLED` → `CODEX_HOME` là agent home, `CODEX_API_KEY` còn.
  - `"runs on the least used account in a temporary home"`: `CODEX_HOME` nằm dưới `_runs`, đã bị xoá sau khi chạy.
  - `"quota switches account and resumes the same thread"`: lần 2 có `resume <thread id lần 1>`, prompt đúng `CONTINUE_AFTER_QUOTA_PROMPT`, cùng `outputSchema`; `threadId` trả về không đổi; tài khoản 1 có `cooldownUntil`.
  - `"a failure before the turn starts resends the original prompt"`.
  - `"every account cooling fails fast without falling back"`: fake không được gọi; `errorCode` `ACCOUNT_UNAVAILABLE`; message có giờ reset.
  - `"a busy pool waits, then times out"` → `TIMEOUT`.
  - `"two concurrent tasks use two accounts"`: `maxConcurrent` 1 mỗi cái → hai `accessToken` khác nhau trong log.
  - `"two tasks on one thread run one after the other"`.
  - `"an auth error refreshes once and retries the same account"`; `"still failing and unreadable marks NEEDS_LOGIN and switches"`.
  - `"agent text and MCP 401 bench no account"`: `talk-` và `mcp401-` → mọi tài khoản vẫn `ACTIVE`, không `cooldownUntil`.
  - `"a lost session on a continuation does not start over"`.
  - `"an aborted task is not retried"`.
- [ ] **Step 3:** Chạy → FAIL.
- [ ] **Step 4:** Cài theo mười luật trên, tách method để mỗi hàm ≤ 40 dòng.
- [ ] **Step 5:** `npm test && npm run arch:check && npm run lint` → PASS.
- [ ] **Step 6:** Commit `feat(provider-account): pooled Codex runtime`.

---

### Task 9: Cổng `codex app-server`

**Package:** `integrations/codex`

**Files:**
- Create: `CodexAppServerClient.ts`, `CodexAccountGateway.ts`, `test/fixtures/fake-codex-app-server.mjs`
- Test: `CodexAccountGateway.test.ts`

**Interfaces:**
- Consumes: `ProviderAccountGateway`, `codexAuthJson`.
- Produces:

```ts
export type CodexAppServerOptions = { codexHome: string; environment: Readonly<Record<string, string>>; executablePath?: string; timeoutMs?: number }; // mặc định 30_000
export class CodexAppServerClient {
  static open(options: CodexAppServerOptions): Promise<CodexAppServerClient>;  // spawn + initialize + initialized
  request(method: string, params?: unknown): Promise<unknown>;                 // lỗi JSON-RPC → reject(message)
  notification(method: string, matches: (params: unknown) => boolean): Promise<unknown>; // reject khi tiến trình thoát
  close(): Promise<void>;                                                      // đóng stdin, quá 5s thì kill cả nhóm
}
export class CodexAccountGateway implements ProviderAccountGateway {
  constructor(options: { workDirectory: string; environment: Readonly<Record<string, string>>; executablePath?: string; timeoutMs?: number });
}
```

Giao thức: mỗi dòng một JSON trên stdio, không có field `jsonrpc` (khung `initialize` → `initialized` → request và dạng lỗi đã thử với 0.180.0; hình dạng từng lệnh lấy từ `codex app-server generate-ts`, đăng nhập và làm mới chưa chạy thật). Lệnh: `node <@openai/codex/bin/codex.js> app-server -c cli_auth_credentials_store="file"`, `shell:false`, `detached:true`, env = `environment` + `CODEX_HOME`. `initialize` params `{clientInfo:{name,title,version}, capabilities:null}`, sau đó gửi `{"method":"initialized"}`.

| Việc | Gọi | Đọc |
|---|---|---|
| Đăng nhập | `account/login/start` `{type:"chatgptDeviceCode"}` → `{loginId, verificationUrl, userCode}`; chờ `account/login/completed` `{loginId, success, error}` | `<home>/auth.json` `tokens.{id_token, access_token, refresh_token, account_id}` |
| Huỷ | `account/login/cancel` `{loginId}` | |
| Hạn mức | `account/rateLimits/read` | `{ordinaryUsageAllowed, rateLimits:{primary, secondary, planType, rateLimitReachedType, spendControlReached}}`; cửa sổ `{usedPercent, windowDurationMins, resetsAt}` (`resetsAt` là giây Unix) |
| Làm mới | ghi `auth.json` có refresh token thật; `account/read` `{refreshToken:true}` | đọc lại `auth.json` |

`externalId` = `` `${account_id}:${sub}` `` (`sub` lấy từ phần payload của `id_token`, không kiểm chữ ký); `tokenExpiresAt` = `exp` của `access_token`. `limitReached` = `ordinaryUsageAllowed === false` hoặc `rateLimitReachedType` khác null hoặc `spendControlReached === true` hoặc một cửa sổ ≥ 100. Mỗi thao tác dùng một thư mục tạm trong `workDirectory` và xoá trong `finally`. Đọc hạn mức ghi `auth.json` với refresh token giả. `cancel()` gọi `account/login/cancel` rồi **tự** reject `completed` bằng lỗi "login cancelled", không chờ app-server báo lại (tiến trình bị đóng trước thì `completed` sẽ lỗi "app-server exited"). Đăng nhập không bắt đầu được thì đóng tiến trình và xoá thư mục tạm.

- [ ] **Step 1:** Fake app-server đọc `FAKE_APP_MODE` (`login-ok`, `login-fail`, `login-hang`, `quota`, `quota-reached`, `refresh-rotate`, `refresh-same`, `error`, `silent`), ghi mọi request, `auth.json` và env vào `FAKE_APP_LOG`. Gateway nhận `environment` chứa hai biến đó khi test.
- [ ] **Step 2: Test**
  - `"device login returns the code and then the account"`: `externalId` `"acc-1:sub-1"`, `tokenExpiresAt` theo `exp`; thư mục tạm đã xoá.
  - `"a rejected login rejects completed with the provider's reason"`; `"cancel rejects completed and stops the process"`.
  - `"maps rate limit windows"` (giây → `Date`, `plan`); `"marks a reached limit"`.
  - `"reading quota never writes the real refresh token"`.
  - `"refresh returns the rotated tokens"`; `"an unchanged auth.json returns the same secret"`.
  - `"an error response rejects"`; `"a silent server times out and is killed"`.
  - `"the app-server never sees provider keys"`: env trong log không có `CODEX_API_KEY`.
- [ ] **Step 3:** Chạy → FAIL.
- [ ] **Step 4:** Cài. Message lỗi ném ra không kèm nội dung `auth.json` hay dòng stdout thô.
- [ ] **Step 5:** Chạy → PASS; `npm run arch:check` → PASS.
- [ ] **Step 6:** Commit `feat(codex): account gateway over app-server`.

---

### Task 10: Đăng nhập, thêm, sửa, xoá, liệt kê

**Package:** `modules/provider-account/application`

**Files:**
- Create: `accountLoginService.ts`, `providerAccountCommandService.ts`, `providerAccountQueryService.ts`
- Test: `accountLoginService.test.ts`, `providerAccountService.test.ts`

**Interfaces:**
- Consumes: Task 4, 7.
- Produces:

```ts
export type LoginStatus = "PENDING" | "COMPLETED" | "FAILED" | "EXPIRED";
export type LoginView = { loginId: string; status: LoginStatus; verificationUrl: string; userCode: string; expiresAt: Date; accountId?: string; errorMessage?: string };
export class AccountLoginService {
  constructor(gateway: ProviderAccountGateway, repository: ProviderAccountRepository, codec: AccountSecretCodec,
              options: { onSaved: (accountId: string) => void; now?: () => Date });
  start(input: { label: string; maxConcurrent?: number }, actor: string): Promise<LoginView>;
  get(loginId: string): LoginView;                 // lạ: ACCOUNT_04
  cancel(loginId: string): Promise<void>;          // huỷ và quên luôn
  stop(): Promise<void>;                           // huỷ mọi đăng nhập đang chờ
}
export class ProviderAccountCommandService {
  constructor(repository: ProviderAccountRepository, codec: AccountSecretCodec, onChanged: () => void);
  create(input: { provider: AccountProvider; authType: AuthType; label: string; apiKey: string; maxConcurrent?: number }, actor: string): Promise<ProviderAccount>;
  update(id: string, input: { label?: string; enabled?: boolean; maxConcurrent?: number }, actor: string): Promise<ProviderAccount>;
  remove(id: string): Promise<void>;
}
export class ProviderAccountQueryService {
  constructor(repository: ProviderAccountRepository, runningCount: (accountId: string) => number);
  list(page: { page: number; size: number }): Promise<{ items: { account: ProviderAccount; running: number }[]; total: number }>;
  get(id: string): Promise<{ account: ProviderAccount; running: number }>;
}
```

`create` chỉ nhận `CODEX` + `API_KEY`, còn lại `ACCOUNT_02`. `enabled:true` → `ACTIVE` và `cooldownUntil: null`; `enabled:false` → `DISABLED`. Đăng nhập trùng `externalId`: cập nhật secret, `label`, `ACTIVE`, xoá cooldown; không gửi `maxConcurrent` thì giữ.

- [ ] **Step 1: Test** (dùng `FakeAccountGateway`, `mock.timers` của `node:test`)
  - `"a completed login stores a sealed account with maxConcurrent 3"`.
  - `"logging in the same account again updates it and keeps maxConcurrent"`.
  - `"a provider refusal ends as FAILED with the reason"`.
  - `"after 15 minutes the login is EXPIRED and cancelled"`.
  - `"a fourth pending login is refused"` → `ACCOUNT_05`.
  - `"cancel forgets the login"`; `"without a key no login is started"` → `ACCOUNT_03`, gateway không được gọi.
  - `"creates a codex api key account"`; `"refuses other providers and auth types"`.
  - `"enabling clears the cooldown"`; `"changing maxConcurrent wakes the pool"`; `"unknown id is ACCOUNT_01"`.
  - `"list reports running tasks"`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài. Phiên đăng nhập xong được giữ thêm 15 phút cho portal hỏi rồi bỏ.
- [ ] **Step 4:** Chạy → PASS.
- [ ] **Step 5:** Commit `feat(provider-account): login and account services`.

---

### Task 11: API và OpenAPI

**Package:** `modules/provider-account/api`, `modules/openapi`

**Files:**
- Create: `api/providerAccount.routes.ts`, `api/request/providerAccountRequests.ts`, `api/response/providerAccountResponse.ts`
- Modify: `modules/openapi/openapi.tsoa.ts`, `openapi.models.ts`, `generated/openapi.json`
- Test: `api/providerAccount.routes.test.ts` (theo mẫu `modules/audio/api/audio.routes.test.ts`)

**Interfaces:**
- Consumes: Task 3, 10.
- Produces: `createProviderAccountRouter(services: { commands; queries; logins }, router?: Router): Router`, gắn ở `/v1/admin/provider-accounts`.

| Method | Path | Body / query | `data` |
|---|---|---|---|
| GET | `/` | `page`, `size` (mặc định 100, tối đa 100) | `PageResponse<ProviderAccountResponse>` |
| POST | `/` | `{provider, authType, label, apiKey, maxConcurrent?}` | `ProviderAccountResponse` |
| PATCH | `/:id` | `{label?, enabled?, maxConcurrent?}` (ít nhất một) | `ProviderAccountResponse` |
| DELETE | `/:id` | | `{id}` |
| POST | `/logins` | `{label, maxConcurrent?}` | `LoginResponse` |
| GET | `/logins/:loginId` | | `LoginResponse` |
| DELETE | `/logins/:loginId` | | `{loginId}` |

```ts
type ProviderAccountResponse = {
  id: string; provider: "CODEX" | "CLAUDE" | "AGY"; authType: "LOGIN" | "API_KEY" | "TOKEN"; label: string;
  status: "ACTIVE" | "DISABLED" | "NEEDS_LOGIN"; maxConcurrent: number; running: number;
  cooldownUntil: string | null; plan: string | null;
  windows: { usedPercent: number; windowMinutes: number | null; resetsAt: string | null }[];
  quotaReadAt: string | null; lastUsedAt: string | null; createdAt: string; updatedAt: string;
};
type LoginResponse = { loginId: string; status: "PENDING" | "COMPLETED" | "FAILED" | "EXPIRED"; verificationUrl: string; userCode: string; expiresAt: string; accountId: string | null; errorMessage: string | null };
```

`parsePageRequest` dùng `pageSize: 100, maxPageSize: 100` (core-web ném `RangeError` nếu trần > 100) và `allowedSortFields: ["createdAt"]` (sort mặc định là `createdAt`, để rỗng thì mọi GET trả 400).

Schema `z.strictObject`; `label` trim 1–80; `apiKey` 10–500; `maxConcurrent` int 1–50. `actor` = `authContext.userId ?? authContext.clientId`. Mapping viết tay `ProviderAccountResponse.from`, không spread account.

- [ ] **Step 1: Test**
  - `"401 without a token, 403 without AI_SDK_ADMIN"` cho cả bảy route (token chỉ có `AI_SDK_SERVICE` cũng 403).
  - `"an admin gets 2xx on every route"`.
  - `"responses never carry secrets"`: sau khi tạo, mọi response không chứa `apiKey`, `sealedSecret`, `externalId`, giá trị key.
  - `"rejects unknown fields, maxConcurrent 0 and an empty patch"` → 400.
  - `"the api key never reaches the logs"`: app test gắn `createRequestLoggingFilter` của core-web và `createRequestLogMiddleware` với `storeBody` bật; POST key `sk-test-LOGMARK`; output log và bản ghi request log không chứa `LOGMARK`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài route bằng `secureRoutes({ defaultPermission: CAN_MANAGE_PROVIDER_ACCOUNT, ... })`; khai route trong `openapi.tsoa.ts` như controller sẵn có; `npm run openapi:generate`.
- [ ] **Step 4:** `npm test && npm run verify:openapi && npm run arch:check && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat(provider-account): admin API`.

---

### Task 12: Ghép vào service và triển khai

**Package:** `bootstrap`, `config`, `modules/provider-account/application`, `cicd/k8s`

**Files:**
- Create: `application/accountMaintenanceRunner.ts`, `config/properties/providerAccountProperties.ts`, `bootstrap/providerAccountBootstrap.ts`
- Modify: `config/env.ts`, `envTypes.ts`, `main.ts`, `app.ts`, `cicd/k8s/deployment.yaml`, `secret.keys`, `secret.example.env`, `scripts/verify-k8s.mjs`, `.env.example`, `README.md`
- Test: `application/accountMaintenanceRunner.test.ts`, `bootstrap/providerAccountBootstrap.test.ts`, `app.test` hiện có

**Interfaces:**
- Produces:

```ts
export class AccountMaintenanceRunner {
  constructor(repository: ProviderAccountRepository, state: AccountStateService, now?: () => Date);
  start(): void;                        // đọc hạn mức + làm mới ngay, rồi mỗi 600_000 / 3_600_000 ms
  stop(): void;
  refreshAllQuotas(): Promise<void>;    // tài khoản LOGIN khác NEEDS_LOGIN, lần lượt
  refreshDueTokens(): Promise<void>;    // LOGIN, khác NEEDS_LOGIN, tokenExpiresAt < now + 48h
}
export type ProviderAccountModule = { codexRuntime: AgentRuntime; createRouter(router: Router): Router; stop(): Promise<void> };
export function assertSecretsReadable(accounts: readonly ProviderAccount[], codec: AccountSecretCodec): void;
export function createProviderAccountModule(input: {
  secretKey: string | undefined; db: Db; homeRoot: string;
  environment: Readonly<Record<string, string>>; codexRuntime: AgentRuntime;
}): Promise<ProviderAccountModule>;
```

Bootstrap làm theo thứ tự: repository → `assertSecretsReadable` (có tài khoản mà thiếu khoá, hoặc mở không được secret nào đó, thì ném lỗi chứa `SECRET_ENCRYPTION_KEY`) → `runHomes.removeStale()` → `runner.start()`. Gateway chỉ nhận `PATH`, `HOME` từ `config.agentCli.codex`; `workDirectory` = `<homeRoot>/_runs`. `onSaved` của login = `state.refreshQuota` rồi `pool.wake()`; `onChanged` của command = `pool.wake()`; `module.stop()` = `runner.stop()` và `logins.stop()`. `main.ts` dùng `providerAccounts.codexRuntime` trong `AgentSdkRuntimeResolver`; `app.ts` gắn router và `onShutdown(() => providerAccounts.stop())`. `providerAccountProperties.ts` đọc `SECRET_ENCRYPTION_KEY` (rỗng thì `undefined`), truyền vào làm `secretKey`.

- [ ] **Step 1: Test**
  - `"reads quota for usable login accounts only"`; `"refreshes only tokens that expire within 48 hours"`; `"stop clears the timers"`.
  - `"refuses to start with accounts and no key"` (gọi thẳng `assertSecretsReadable`, không cần Mongo).
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài và ghép vào `main.ts`, `app.ts`.
- [ ] **Step 4:** k8s: thêm PVC `${SERVICE_NAME}-providers` (`storageClassName: longhorn`, `ReadWriteOnce`, `5Gi`) và mount `/app/agent-runtime/_providers`; `secret.keys` thêm `SECRET_ENCRYPTION_KEY`; `secret.example.env`, `.env.example` thêm dòng rỗng; `verify-k8s.mjs` thêm yêu cầu mount đó (kèm test trong `scripts/`).
- [ ] **Step 5:** README: thêm mục "Tài khoản provider" (đường rollback: tắt hết tài khoản; đổi `SECRET_ENCRYPTION_KEY` thì phải đăng nhập lại mọi tài khoản).
- [ ] **Step 6:** `npm test && npm run lint && npm run typecheck && npm run arch:check && npm run verify:openapi && npm run build` → PASS hết.
- [ ] **Step 7:** Chạy thử local với Mongo trong docker và fake codex: `npm start` lên được, `curl` không token vào `/ai-agent-sdk-service/v1/admin/provider-accounts` → 401.
- [ ] **Step 8:** Commit `feat(provider-account): wire the account pool and persist sessions`.

---

## Trước khi đưa lên production

Cần người dùng, không tự làm được:

1. Thêm `SECRET_ENCRYPTION_KEY` (`openssl rand -base64 32`) vào secret `ai-agent-sdk-service-secret` **trước** khi build: `secret.keys` có khoá mà secret thiếu thì pipeline dừng.
2. **Trước khi build:** áp role deploy mới của Jenkins (`server-install`, `charts/4.jenkins-agent`, đã thêm quyền `persistentvolumeclaims`); role cũ không có quyền này nên pipeline bị `forbidden`. Deploy xong kiểm PVC `Bound`, và pod gọi ra được `auth.openai.com`, `chatgpt.com`.
3. Đăng nhập hai tài khoản thật qua API (chưa bật cho agent nào khác ngoài agent thử), rồi kiểm các mục spec ghi "chưa kiểm":
   - đăng nhập device code từ đầu tới cuối (bắt đầu và huỷ đã chạy được với Codex 0.180.0 thật; bước người dùng nhập mã thì chưa);
   - `account/read {refreshToken:true}` đổi được token (gọi `refreshDueTokens` bằng cách hạ `tokenExpiresAt` trong DB);
   - agent dùng `gpt-5.2` (facebook-agent, playwright-agent) chạy được trên tài khoản trực tiếp; không được thì đổi `model` trong `config.toml` của agent;
   - phiên của 9router còn sống sau khi đăng nhập mới.
4. Không copy token từ 9router. Ổn rồi mới gỡ tài khoản đó khỏi 9router.

Lưu ý: bật kho nghĩa là hội thoại mới nằm ở `_providers/`; hội thoại đang dở bằng 9router không nối tiếp được (hiện nay cũng mất mỗi lần restart).

## Đối chiếu checklist review (Node §14.3)

| Mục | Ở đâu trong plan |
|---|---|
| Dùng core, không viết lại envelope/logger/JWT | Task 11 (`secureRoutes`, `sendResponse`, `PageResponse`, `JsonCodec`); không thêm package |
| Chia theo nghiệp vụ, domain thuần, port cho hệ ngoài | File Structure; `ProviderAccountGateway`, `RunHomes`, `ProviderAccountRepository` |
| Không dùng concrete adapter của module khác | `provider-account` chỉ dùng kiểu công khai `agent-runtime/agentRuntime.ts`; mã hoá chuyển sang `common` (Task 3) |
| List phân trang, không trả document Mongo | Task 11 |
| Kích thước, tên | Global Constraints; `arch:check` ở mỗi task |
| Không `any`, union cho trạng thái, validate dữ liệu ngoài | Task 2, 11 (zod strict), Task 9 (kiểm hình dạng JSON của app-server) |
| Không nuốt lỗi bắt buộc | `refreshQuota` là chỗ duy nhất log rồi bỏ qua (hạn mức không bắt buộc) |
| `secureRoutes`, OpenAPI khớp | Task 11 |
| Field audit Mongo, index | Task 4 |
| Biến môi trường, probe, Recreate, secret tách riêng | Task 12 |
| 401/403/2xx | Task 11 |
