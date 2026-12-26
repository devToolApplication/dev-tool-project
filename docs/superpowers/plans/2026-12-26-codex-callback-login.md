# Đăng nhập Codex bằng link callback và lưu vào Kho tài khoản Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm đăng nhập Codex bằng cách dán link callback, và liên kết mỗi tài khoản với một mục trong Kho tài khoản.

**Architecture:** `ai-agent-sdk-service` mở đăng nhập `chatgpt` của `codex app-server`, nhận link người dùng dán, chuyển `code/state` vào cổng loopback của chính Codex. Portal gọi `tool-mcrs` bằng quyền của người dùng để tìm hoặc tạo mục, rồi ghi `credentialId` vào tài khoản. `tool-mcrs` không đổi.

**Tech Stack:** Node 24, TypeScript, express 5, `node:test`, `@devtoolapplication/core-*` 1.1.0, Codex CLI 0.180.0; Angular (NgModule), `app-*`, Vitest, Playwright.

**Spec:** [`docs/superpowers/specs/2026-12-26-codex-callback-login-design.md`](../specs/2026-12-26-codex-callback-login-design.md)

## Global Constraints

- Service: repo `devToolApplication/ai-agent-sdk-service`, nhánh `feature/20261226_provider_account_callback_login` từ `master` (`425a50a`). Portal: repo `devToolApplication/dev-tool-web`, cùng tên nhánh, từ `master` (`1a1c5b1e`). Đường dẫn tính từ gốc repo của task.
- Đọc trước: `backend-nodejs-coding-rules.md` (service), `fe-code-structure-rules.md` + skill UI/UX Pro Max và Taste (portal).
- Mật khẩu và khoá 2FA không đi qua `ai-agent-sdk-service`, không nằm trong state của store, không vào log.
- Service chỉ gọi `http://127.0.0.1:<cổng lấy từ redirect_uri của authUrl>/auth/callback`; không bao giờ gọi host hay path của link được dán.
- Không gửi `method` thì là `DEVICE` (như cũ). Portal mặc định `CALLBACK`.
- Đăng nhập chờ 15 phút; tối đa 3 lượt chờ; **một** lượt `CALLBACK` mỗi lúc.
- Mục kho mới: `site = chatgpt.com`, `username = email`, `title = tên tài khoản`.
- Giới hạn kích thước như repo: file ≤ 400 dòng, hàm ≤ 40, ≤ 4 tham số.
- Portal: chỉ `app-*`; chữ qua i18n `aiAgent.*` đủ `vi` + `en`; mobile-first, không cuộn ngang ở 375px; component mới dùng `standalone: false`, OnPush, `input()`/`model()`; component sửa giữ kiểu `@Input` đang có.

## Review Focus

1. Bấm **Hoàn tất** hai lần hoặc gửi trùng: mã đăng nhập chỉ được đổi một lần. (Task 3)
2. Kho đã có mục ghi `https://www.chatgpt.com/...` hoặc email khác chữ hoa: liên kết, không tạo mục trùng. (Task 6)
3. Đóng hộp thoại khi đang tìm hoặc lưu kho: phản hồi về muộn bị bỏ, không liên kết nhầm. (Task 6)
4. Đóng hộp rồi đăng nhập tài khoản khác: ô mật khẩu và 2FA phải trống. (Task 7)
5. Codex thoát giữa chừng hoặc service khởi động lại: báo lỗi, không quay mãi. (Task 3, Task 4)

## Quyết định của plan

| Quyết định | Lý do | Nếu sai thì |
|---|---|---|
| Body callback là `{ callbackSecretUrl }` (spec đã sửa theo) | log request che theo tên field; tên có `secret` thì bị che | mã đăng nhập vào log |
| Kiểm `state` trước khi gọi Codex | link của lượt khác không chạm tới Codex | — |
| Gọi callback: theo redirect, không retry, tắt log payload | Codex chỉ xong sau `/success`; URL thành công chứa token | — |
| Gọi callback lỗi kiểu gì cũng là link không hợp lệ | Codex chết thì lượt tự `FAILED` qua thông báo của app-server | báo lỗi kém rõ |
| Portal chép phần gọi API kho vào `ai-agent` | quy tắc FE 2.3: không import nội bộ feature khác | hai chỗ cùng gọi một API |
| `accountEmail` xuất hiện trong log response của service | email của chính người dùng, không phải bí mật | đổi tên field để che |
| Nút **Mở trong kho** hiện khi có liên kết; thiếu quyền thì guard chặn | giữ đơn giản | người không có quyền bấm vào bị từ chối |

## File Structure

```
ai-agent-sdk-service/src
  modules/provider-account/{domain, application, api, infrastructure, testing}   (sửa)
  modules/openapi/{openapi.models, openapi.tsoa}.ts                              (sửa)
  integrations/codex/CodexAccountGateway.ts (sửa), loginCallback.ts (mới)
  common/error/AiAgentSdkErrorCode.ts (sửa)
  ../test/fixtures/fake-codex-app-server.mjs (sửa)

dev-tool-web/src/app/features
  ai-agent/models/            provider-account.* (sửa), vault-entry.model.ts, vault-match.ts (mới)
  ai-agent/api/               provider-accounts-api (sửa), credential-vault-api.service.ts (mới)
  ai-agent/stores/            account-login.store (sửa), vault-link.store.ts (mới)
  ai-agent/pages/provider-accounts/  page, vm, panels/login-dialog (sửa), panels/vault-fields (mới)
  tool-mcrs/pages/credentials/       credentials.page.ts (sửa: mở theo ?view=)
```

Test đặt cạnh file. Service chạy một file: `node --test --import tsx <file>`. Portal: `npm run test -- --watch=false`.

---

### Task 1: Tài khoản giữ `credentialId`

**Package:** `modules/provider-account` (domain/model, infrastructure/persistence, application, api), `modules/openapi`

**Files:** `domain/model/providerAccount.ts`, `domain/model/providerAccountRepository.ts`, `infrastructure/persistence/mongoProviderAccounts.ts` (+ `providerAccountPersistence.test.ts`), `testing/inMemoryProviderAccounts.ts`, `application/providerAccountCommandService.ts`, `api/request/providerAccountRequests.ts`, `api/response/providerAccountResponse.ts`, `api/providerAccount.routes.test.ts`, `../openapi/openapi.models.ts`

**Interfaces — Produces:**
- `ProviderAccount.credentialId?: string`
- `ProviderAccountChanges.credentialId?: string | null` (`null` thì `$unset`)
- `PATCH /:id` nhận `credentialId?: string (uuid) | null`; response có `credentialId: string | null`

- [ ] **Step 1:** Thêm vào hàm `contract` của `providerAccountPersistence.test.ts`: `update(id, { credentialId: CRED })` trả `credentialId === CRED`; `update(id, { credentialId: null })` thì `"credentialId" in findById(id)` là `false` (`CRED = "9b2f6c1e-1c0a-4e0a-9d2e-1f2a3b4c5d6e"`).
- [ ] **Step 2:** Thêm vào `providerAccount.routes.test.ts`: `PATCH stores and clears credentialId` (`data.credentialId` bằng `CRED`, rồi `null`); `PATCH rejects a credentialId that is not a UUID` (400).
- [ ] **Step 3:** Chạy hai file → FAIL.
- [ ] **Step 4:** Thêm field theo Interfaces.
- [ ] **Step 5:** `npm test && npm run typecheck` → PASS. Commit `feat(provider-account): link an account to a vault entry`.

---

### Task 2: Đăng nhập callback trong adapter Codex

**Package:** `integrations/codex`, `modules/provider-account/domain/model`

**Files:** Modify `domain/model/providerAccountGateway.ts`, `integrations/codex/CodexAccountGateway.ts` (+ test), `test/fixtures/fake-codex-app-server.mjs`, `testing/fakeAccountGateway.ts`. Create `integrations/codex/loginCallback.ts` (+ test).

**Interfaces — Produces:**
```ts
export type LoginOutcome = { externalId: string; secret: CodexLoginSecret; tokenExpiresAt?: Date; email?: string };
export type CallbackResult = "ACCEPTED" | "INVALID";
export type CallbackLogin = { authUrl: string; completed: Promise<LoginOutcome>; cancel(): Promise<void>; submitCallback(callbackUrl: string): Promise<CallbackResult> };
// ProviderAccountGateway thêm:
startCallbackLogin(): Promise<CallbackLogin>;
// integrations/codex/loginCallback.ts
export type CallbackTarget = { port: number; query: Record<string, string> };
export function parseCallbackUrl(callbackUrl: string, authUrl: string): CallbackTarget | undefined;
export function forwardCallback(target: CallbackTarget): Promise<CallbackResult>;
```
`FakeAccountGateway` thêm `startCallbackLogin`, tuỳ chọn `callbackResult` (mặc định `ACCEPTED`), `callbackUrls: string[]`; khi `ACCEPTED` thì `completed` resolve với `email: "owner@example.test"`; `pendingLogin` thì không resolve.

- [ ] **Step 1:** `loginCallback.test.ts`, với `authUrl = "https://a.test/o?state=st-1&redirect_uri=" + encodeURIComponent("http://127.0.0.1:1455/auth/callback")`:
  - `keeps only code, state, error and error_description`: `"http://evil.test:9/x?code=c&state=st-1&extra=1"` → `{ port: 1455, query: { code: "c", state: "st-1" } }`
  - `accepts a link without a scheme`: `"127.0.0.1:1455/auth/callback?code=c&state=st-1"` → cùng kết quả
  - `refuses a link of another login or without code`: `state=st-2`, thiếu `?`, thiếu cả `code` lẫn `error` → `undefined`
  - `keeps a refusal from the provider`: `?error=access_denied&state=st-1` → query có `error`
  - `refuses a redirect_uri that is not loopback`: `redirect_uri=http://example.test/cb` → `assert.throws`
- [ ] **Step 2:** Sửa fixture: chế độ `callback`, khi `account/login/start` nhận `type: "chatgpt"` thì mở HTTP server ở `127.0.0.1:0`, trả `{ type: "chatgpt", loginId: "login-1", authUrl }` với `state=st-1` và `redirect_uri` trỏ vào server. `/auth/callback`: ghi query vào log; `code=good` → 302 `/success`, khác → 400 `State mismatch`. `/success`: 200, ghi `auth.json` (id token có thêm `email: "owner@example.test"`), gửi `account/login/completed` thành công.
- [ ] **Step 3:** Thêm vào `CodexAccountGateway.test.ts`:
  - `a callback login forwards the pasted code and returns the account with its email`: `submitCallback("http://127.0.0.1:1455/auth/callback?code=good&state=st-1&extra=1")` → `"ACCEPTED"`; query server nhận đúng `{ code: "good", state: "st-1" }`; `externalId "acc-1:sub-1"`, `email "owner@example.test"`; home đã xoá.
  - `a link from another login is INVALID and reaches nothing`: `state=other` → `"INVALID"`, server không nhận request.
  - `a code Codex refuses is INVALID and the login stays pending`: `code=bad` → `"INVALID"`; sau đó `code=good` vẫn `"ACCEPTED"`.
  - `cancel rejects a callback login and removes the home`.
- [ ] **Step 4:** Chạy hai file test → FAIL.
- [ ] **Step 5:** Cài đặt. `startCallbackLogin` gửi `account/login/start { type: "chatgpt" }`; tách phần chờ `account/login/completed`, huỷ và dọn home của `beginLogin` thành một hàm dùng chung cho cả hai kiểu. `authOutcome` lấy claim `email` của id token khi là chuỗi. `forwardCallback` dùng `createApiClient({ baseUrl: "http://127.0.0.1:<port>", auth: "NONE", followRedirects: true, retry: { maxAttempts: 1 }, payload: { enabled: false, maxChars: 1 } })`, `GET /auth/callback` với `query`; ném lỗi thì trả `"INVALID"`.
- [ ] **Step 6:** `npm test && npm run typecheck && npm run arch:check` → PASS. Commit `feat(codex): sign in with a pasted callback link`.

---

### Task 3: Lượt đăng nhập và API

**Package:** `modules/provider-account` (domain/type, application, api), `modules/openapi`, `common/error`

**Files:** `domain/type/providerAccountTypes.ts`, `application/accountLoginService.ts` (+ test), `api/providerAccount.routes.ts` (+ test), `api/request/providerAccountRequests.ts`, `common/error/AiAgentSdkErrorCode.ts`, `../openapi/openapi.models.ts`, `openapi.tsoa.ts`

**Interfaces — Consumes:** `CallbackLogin`, `FakeAccountGateway` (Task 2). **Produces:**
```ts
export type LoginMethod = "CALLBACK" | "DEVICE";
type LoginView = { loginId; status; method: LoginMethod; verificationUrl?: string; userCode?: string; authUrl?: string; expiresAt: Date; accountId?: string; accountEmail?: string; errorMessage?: string };
start(input: { label: string; maxConcurrent?: number; method?: LoginMethod }, actor: string): Promise<LoginView>;
submitCallback(loginId: string, callbackUrl: string): Promise<LoginView>;
```
HTTP: `POST /logins` nhận `method?`; `POST /logins/:loginId/callback` body `{ callbackSecretUrl: string (1..4000) }`; response đăng nhập thêm `method`, `authUrl`, `accountEmail`; `verificationUrl`, `userCode`, `authUrl`, `accountEmail` không có thì `null`.
Mã lỗi mới: `PROVIDER_LOGIN_CALLBACK_INVALID` = `ACCOUNT_07`, `"Callback link is not valid for this login"`, 400.

- [ ] **Step 1:** Thêm vào `accountLoginService.test.ts`:
  - `a callback login exposes the auth URL and no device code`
  - `a new callback login replaces the pending one`: lượt cũ `FAILED`, `errorMessage "Replaced by a newer login"`, `cancelCalls 1`; lượt mới `PENDING`; lượt `DEVICE` đang chờ không bị đụng.
  - `a submitted link completes the login and reports the email`: `accountEmail "owner@example.test"`
  - `an invalid link is refused and the login stays pending`: mã `ACCOUNT_07`, `status PENDING`
  - `a device login refuses a callback link`: `ACCOUNT_07`
  - `a second submit while one is in flight forwards once`: `callbackUrls.length === 1`
  - `a callback login whose Codex process exits ends FAILED`: `loginError: new Error("app-server exited")`
- [ ] **Step 2:** Thêm vào `providerAccount.routes.test.ts`: `POST /logins/:loginId/callback` đủ ba case 401, 403, 200; `the callback link is masked in logs`: `redactLogFields({ callbackSecretUrl: "http://127.0.0.1:1455/auth/callback?code=abc" }).callbackSecretUrl === "[REDACTED]"` (import từ `@devtoolapplication/core-logging`).
- [ ] **Step 3:** Chạy hai file → FAIL.
- [ ] **Step 4:** Cài đặt. Đánh dấu lượt cũ `FAILED` và huỷ nó **trước** khi mở lượt mới, để lỗi "Login cancelled" của Codex không ghi đè thông báo. Thêm route vào tsoa (`ProviderLoginCallback = { callbackSecretUrl: string }`).
- [ ] **Step 5:** `npm run typecheck && npm run lint && npm run arch:check && npm test && npm run build && npm run verify:openapi` → PASS. Commit `feat(provider-account): callback login endpoints`.

---

### Task 4: Portal — model, API, store đăng nhập

**Package:** `features/ai-agent` (models, api, stores)

**Files:** `models/provider-account.{dto,model,mapper}.ts`, `api/provider-accounts-api.service.ts` (+ spec), `stores/account-login.store.ts` (+ spec)

**Interfaces — Consumes:** HTTP của Task 1, 3. **Produces:**
```ts
export type LoginMethod = 'CALLBACK' | 'DEVICE';
// LoginDto thêm method, authUrl, accountEmail; verificationUrl/userCode thành string | null
// ProviderAccountDto và ProviderAccount thêm credentialId: string | null
// NewLogin thêm method?: LoginMethod;  AccountChanges thêm credentialId?: string | null
submitCallback(loginId: string, callbackSecretUrl: string): Observable<DeviceLogin>;   // API
submitCallback(callbackUrl: string): Promise<void>;                                     // AccountLoginStore
type LoginState = … | { step: 'WAITING'; login; submitting?: boolean; callbackError?: string | null }
                    | { step: 'DONE'; accountId: string; accountEmail: string | null } | …
```

- [ ] **Step 1:** Spec API: `submitCallback: POST logins/{id}/callback with callbackSecretUrl`.
- [ ] **Step 2:** Spec store: thêm `method`, `authUrl`, `accountEmail` vào fixture, sửa kỳ vọng `DONE` có `accountEmail`. Thêm:
  - `submitting a link keeps waiting until the poll says completed`
  - `an invalid link shows aiAgent.login.callbackInvalid and keeps waiting` (lỗi `errorCode ACCOUNT_07`)
  - `a login that no longer exists ends FAILED` (404 khi gửi link)
- [ ] **Step 3:** `npm run test -- --watch=false` → FAIL.
- [ ] **Step 4:** Cài đặt. Mapper: `credentialId: dto.credentialId ?? null`.
- [ ] **Step 5:** `npm run test -- --watch=false && npm run typecheck && npm run lint` → PASS. Commit `feat(ai-agent): callback login state`.

---

### Task 5: Portal — chọn cách đăng nhập và dán link

**Package:** `features/ai-agent/pages/provider-accounts`

**Files:** `panels/login-dialog/*` (ts, html, css, spec, stories), `provider-accounts.page.{ts,html}`, `core/i18n/features/ai-agent.i18n.json`

**Interfaces — Consumes:** Task 4. **Produces:** `LoginDialogComponent.@Output() callbackSubmitted: EventEmitter<string>`; `started` luôn kèm `method`.

FORM: thêm `app-select-button` (`allowEmpty` false) hai lựa chọn, mặc định `CALLBACK`. WAITING + `CALLBACK`: link `authUrl` (tab mới, `noopener noreferrer`), dòng nhắc trang lỗi là bình thường, `app-input-text` để dán, nút chân hộp `data-testid="aa-login-finish"` có `loading` theo `submitting`, `app-alert` khi `callbackError`. WAITING + `DEVICE`: như hiện nay.

| Key `aiAgent.` | vi | en |
|---|---|---|
| `login.method` | Cách đăng nhập | Sign-in method |
| `login.methodCallback` | Dán link callback | Paste callback link |
| `login.methodDevice` | Mã thiết bị | Device code |
| `login.callbackInstructions` | Mở trang đăng nhập, đăng nhập xong thì copy cả thanh địa chỉ và dán vào đây. | Open the sign-in page, then copy the whole address bar and paste it here. |
| `login.callbackNotice` | Trang 127.0.0.1 báo không mở được là bình thường. | It is normal that the 127.0.0.1 page fails to load. |
| `login.openSignIn` | Mở trang đăng nhập | Open sign-in page |
| `login.callbackField` | Link sau khi đăng nhập | Link after sign-in |
| `login.callbackInvalid` | Link không đúng với lượt đăng nhập này. Hãy copy lại cả thanh địa chỉ. | This link does not belong to this sign-in. Copy the whole address bar again. |
| `login.callbackError` | Không gửi được link. Hãy thử lại. | Could not send the link. Try again. |
| `action.finishLogin` | Hoàn tất | Finish |

- [ ] **Step 1:** Spec dialog: thêm `method: 'CALLBACK'` vào các kỳ vọng `started` đang có. Thêm: `callback waiting shows the sign-in link, the paste box and the notice`; `emits the trimmed pasted link and ignores an empty one`; `sends DEVICE when chosen`; `shows the callback error and keeps the paste box`.
- [ ] **Step 2:** `npm run test -- --watch=false` → FAIL.
- [ ] **Step 3:** Cài đặt; page nối `(callbackSubmitted)` vào `loginStore.submitCallback`. Thêm story `WaitingCallback`.
- [ ] **Step 4:** `npm run test -- --watch=false && npm run typecheck && npm run lint` → PASS. Commit `feat(ai-agent): paste a callback link to sign in`.

---

### Task 6: Portal — tìm, tạo và liên kết mục trong kho

**Package:** `features/ai-agent` (models, api, stores)

**Files:** Create `models/vault-entry.model.ts`, `models/vault-match.ts`, `api/credential-vault-api.service.ts`, `stores/vault-link.store.ts` (mỗi file logic có spec). Modify `ai-agent.module.ts` (providers).

**Interfaces — Consumes:** `ProviderAccountsApiService.update(id, { credentialId })`. **Produces:**
```ts
export interface VaultEntry { readonly id: string; readonly site: string; readonly username: string }
export interface NewVaultEntry { readonly title: string; readonly site: 'chatgpt.com'; readonly username: string; readonly password: string; readonly totp?: string }
export function matchesLogin(entry: VaultEntry, email: string): boolean;
// CredentialVaultApiService
findByLogin(email: string): Observable<VaultEntry | null>;
create(entry: NewVaultEntry): Observable<VaultEntry>;
// VaultLinkStore
type VaultLinkState = { step: 'IDLE' } | { step: 'CHECKING' }
  | { step: 'FORM'; email: string; saving: boolean; error: string | null; totpError: string | null }
  | { step: 'LINKED'; existed: boolean } | { step: 'FAILED'; message: string; retryable: boolean };
begin(target: { accountId: string; label: string; email: string }): Promise<void>;
save(secret: { password: string; totp: string }): Promise<void>;
retry(): Promise<void>;
reset(): void;
```
API: URL `${environment.apiUrl.toolMcrsAdminUrl}/credentials`, context `SKIP_UNAUTHORIZED_LOGOUT`. Tìm: `q = email.slice(0, 100)`, `page=0`, `size=100`, lọc bằng `matchesLogin`.

- [ ] **Step 1:** Spec `vault-match`: khớp `("https://www.chatgpt.com/auth", "Owner@Example.test")` với `owner@example.test`; không khớp `chat.openai.com`; không khớp `xowner@example.test`.
- [ ] **Step 2:** Spec API: URL, params của tìm; body của tạo đúng `{ title, site, username, password, totp }`, không gửi `totp` rỗng.
- [ ] **Step 3:** Spec store:
  - `links an existing entry without asking` → `update` nhận `{ credentialId }`, state `LINKED existed true`
  - `asks for a password when the vault has none, then creates and links` → `LINKED existed false`
  - `a 409 on save links the existing entry`
  - `saving again after a failed link ends linked` (tạo được, `update` lỗi → `FORM`; lưu lại → 409 → liên kết)
  - `a 403 is not retryable` → `FAILED`, `message 'aiAgent.vault.noPermission'`
  - `TOOL_11 with a 2FA key puts the error on that field` → `totpError 'aiAgent.vault.totpInvalid'`
  - `other failures can be retried` → `FAILED retryable true`, `message 'aiAgent.vault.error'`; `retry()` tìm lại
  - `a reply after reset is ignored` → state giữ `IDLE`, `update` không được gọi
- [ ] **Step 4:** `npm run test -- --watch=false` → FAIL.
- [ ] **Step 5:** Cài đặt. State không chứa mật khẩu hay khoá 2FA.
- [ ] **Step 6:** `npm run test -- --watch=false && npm run typecheck && npm run lint` → PASS. Commit `feat(ai-agent): link provider accounts to the vault`.

---

### Task 7: Portal — bước lưu kho và Mở trong kho

**Package:** `features/ai-agent/pages/provider-accounts`, `features/tool-mcrs/pages/credentials`, `e2e`

**Files:** Create `panels/vault-fields/*` (ts, html, css, spec). Modify `panels/login-dialog/*`, `provider-accounts.page.{ts,html,spec.ts}`, `provider-accounts.vm.{ts,spec.ts}`, `ai-agent.constants.ts`, `ai-agent.module.ts`, i18n, `tool-mcrs/pages/credentials/credentials.page.{ts,html}` (+ spec mới), `e2e/provider-accounts.spec.ts`

**Interfaces — Consumes:** `VaultLinkStore`, `VaultLinkState` (Task 6).
- `aa-vault-fields`: `email = input.required<string>()`, `totpError = input<string | null>(null)`, `password = model('')`, `totp = model('')`; email chỉ đọc, hai ô bí mật dùng `app-password` (`feedback` false).
- Dialog thêm `@Input() vault: VaultLinkState`, `@Output() vaultSaved: { password: string; totp: string }`, `@Output() vaultRetried: void`.
- `AI_AGENT_ROUTES.vault = '/tool-mcrs/credentials'`.

Dialog ở `DONE`: luôn báo đăng nhập xong; `CHECKING` thì skeleton/trạng thái chờ; `FORM` thì ô nhập + **Bỏ qua** và **Lưu vào kho** (`aa-vault-save`, khoá khi mật khẩu trống); `LINKED` thì báo theo `existed` + **Đóng**; `FAILED` thì báo lỗi + **Đóng**, thêm **Thử lại** nếu `retryable`.

Page: khi login `DONE`, **không đóng hộp**; cảnh báo `otherAccount` như cũ; có `accountEmail` thì `vault.begin(...)` với tên đã nhập, không có thì đóng như cũ. Đóng hộp: `vault.reset()`, `loginStore.cancel()`, `store.load()`. Bảng thêm action `vault` (`pi pi-lock`), hiện khi `credentialId !== null`, điều hướng `?view=<credentialId>`.

| Key `aiAgent.` | vi | en |
|---|---|---|
| `vault.title` | Lưu vào Kho tài khoản | Save to the vault |
| `vault.hint` | Nhập mật khẩu để lần sau đăng nhập lại còn tra được. Đăng nhập bằng Google thì bỏ qua. | Enter the password so you can look it up next time. Skip if you sign in with Google. |
| `vault.email` | Email | Email |
| `vault.password` | Mật khẩu | Password |
| `vault.totp` | Khoá 2FA (không bắt buộc) | 2FA key (optional) |
| `vault.linkedExisting` | Đã liên kết mục có sẵn trong kho. | Linked to the existing vault entry. |
| `vault.linkedNew` | Đã lưu vào kho và liên kết. | Saved to the vault and linked. |
| `vault.noPermission` | Cần quyền TOOL_ADMIN để ghi vào kho. | The TOOL_ADMIN role is needed to write to the vault. |
| `vault.totpInvalid` | Khoá 2FA không hợp lệ. | The 2FA key is not valid. |
| `vault.error` | Không ghi được vào kho. | Could not write to the vault. |
| `action.saveToVault` | Lưu vào kho | Save to vault |
| `action.skip` | Bỏ qua | Skip |
| `action.close` | Đóng | Close |
| `action.openVault` | Mở trong kho | Open in vault |

- [ ] **Step 1:** Spec `vault-fields`: hiện email chỉ đọc; nhập thì `password`/`totp` đổi; `totpError` hiện ở ô 2FA.
- [ ] **Step 2:** Spec dialog: `DONE with FORM asks for the password and cannot save it empty`; `emits the password and 2FA key`; `clears both fields when closed and reopened`; `a failed vault step keeps the success message and offers retry`.
- [ ] **Step 3:** Spec page (thêm mock `VaultLinkStore`, `Router`): `a completed login starts the vault step and keeps the dialog open`; `without an email the dialog closes as before`; `closing resets the vault step`; `the vault action opens the entry`. Sửa test `otherAccount` theo luồng mới. Spec vm: action `vault` chỉ hiện khi có `credentialId`.
- [ ] **Step 4:** Tạo `credentials.page.spec.ts`: `opens the entry named by ?view=`; `closing the drawer removes view from the URL`.
- [ ] **Step 5:** `npm run test -- --watch=false` → FAIL.
- [ ] **Step 6:** Cài đặt; thêm story `VaultForm`.
- [ ] **Step 7:** `e2e/provider-accounts.spec.ts`: ở cả 375px và 1440px thêm `callback login saves the password to the vault` (mock cả `**/tool-mcrs/v1/admin/credentials**`: tìm trả rỗng, tạo trả id; dán link → Hoàn tất → nhập mật khẩu → Lưu; kiểm body tạo có `site: 'chatgpt.com'`, không cuộn ngang). Sửa test mã thiết bị cũ: chọn **Mã thiết bị** trước.
- [ ] **Step 8:** `npm run test -- --watch=false && npm run typecheck && npm run lint && npm run e2e -- --trace off provider-accounts && npm run build-prod` → PASS; không còn dev server. Chụp hộp thoại ở 375px và 1440px gửi người dùng. Commit `feat(ai-agent): save signed-in accounts to the vault`.

---

## Triển khai và thử thật

Cần người dùng đồng ý trước khi đẩy `master` hai repo (Jenkins tự build và deploy). Service lên trước, portal sau.

- [ ] Jenkins hai job `SUCCESS`, pod mới `Running`.
- [ ] Người dùng đăng nhập lại **một** tài khoản bằng link callback và lưu vào kho. Kiểm: trạng thái tài khoản `ACTIVE`, có `credentialId`, log service không chứa `code=`.
- [ ] Nếu bước đổi mã lỗi, giữ nguyên đăng nhập mã thiết bị và điều tra theo log app-server.
- [ ] Đổi giờ lịch kiểm tra làm mới token theo hạn của token mới.

## Đối chiếu checklist review

| Checklist | Ở đâu |
|---|---|
| Node 14.3 — tầng, port, không Mongo/HTTP trong application | Task 1–3; `arch:check` |
| Node 14.3 — schema mọi input, envelope, OpenAPI | Task 1, 3; `verify:openapi` |
| Node 14.3 — 401/403/2xx, không log bí mật, gọi HTTP qua `createApiClient` | Task 2, 3 |
| FE 16 — thư mục, không import chéo feature, store giữ state private | Task 4, 6 |
| FE 16 — chỉ `app-*`, i18n đủ, a11y, 375px | Task 5, 7 |
| FE 16 — spec mọi file, story, E2E, test/lint/typecheck | Task 4–7 |
