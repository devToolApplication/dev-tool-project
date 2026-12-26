# Kho tài khoản provider (giai đoạn Codex, phần portal) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trang "AI Agent › Tài khoản provider" trên portal: xem, đăng nhập, thêm API key, sửa, tắt, xoá tài khoản Codex.

**Architecture:** Feature mới `ai-agent` trong `dev-tool-web` (api → store signals → page), gọi thẳng `ai-agent-sdk-service`. Keycloak cấp thêm audience và role cho client `develop_tool_web`.

**Tech Stack:** Angular (NgModule, `standalone: false`, signals), shared `app-*`, Vitest, Playwright; keycloak-config-cli.

**Spec:** [`docs/superpowers/specs/2026-12-26-provider-account-pool-design.md`](../specs/2026-12-26-provider-account-pool-design.md) · **Mockup:** [`mockups/2026-12-26-provider-accounts`](../specs/mockups/2026-12-26-provider-accounts/README.md)

Làm sau [plan service](2026-12-26-provider-account-pool-service.md); hợp đồng API nằm ở Task 11 của plan đó.

## Global Constraints

- Repo `devToolApplication/dev-tool-web`, nhánh `feature/20261226_provider_accounts_portal` từ `master` mới nhất (đã đối chiếu `6c0ee054`). Task 1 ở repo `devToolApplication/server-install`, nhánh `feature/20261226_ai_sdk_portal_access`.
- Đọc trước: `docs/standards/rules/fe-code-structure-rules.md`; chạy skill UI/UX Pro Max và Taste trước khi làm giao diện; đọc input và story của mỗi `app-*` trước khi dùng.
- Chỉ dùng `app-*`; không `primeng/*`, không thẻ thô. Cột nút dùng `TableConfig.rowActions`; không `[breadcrumb]` trên màn menu; ngày giờ qua `shared/utils/date-time` (`src/theme/ui-consistency.spec.ts` kiểm).
- Chữ qua i18n `vi` + `en`, key `aiAgent.*`. Mobile-first, không cuộn ngang ở 375px. Selector tiền tố `aa-`.
- Quyền xem trang: `AI_SDK_ACCOUNT_MANAGE`, chỉ role `AI_SDK_ADMIN`.
- API key không lưu ở đâu trong trình duyệt ngoài ô đang nhập; xoá ô sau khi gửi hoặc đóng.
- Trang chờ đăng nhập hỏi `GET /logins/:loginId` **mỗi 3 giây**, dừng khi đóng.
- `maxConcurrent` 1–50, mặc định 3.
- Ba chỗ khác mockup: số tổng dùng `app-stat-strip` (chuẩn màn danh sách mới của portal, thay cho thẻ rời); hộp đăng nhập không có nút chọn provider (giai đoạn này chỉ Codex); hộp thêm key chỉ có Codex API key.

## Review Focus

1. Token người dùng chưa có audience `ai-agent-sdk-service` (chưa đăng nhập lại): trang báo lỗi, **không** đá người dùng ra khỏi portal. (Task 2)
2. Đóng hộp đăng nhập hoặc rời trang khi đang chờ: dừng hỏi và huỷ đăng nhập ở server. (Task 3)
3. "Đăng nhập lại" nhưng người dùng đăng nhập nhầm tài khoản khác: báo là đã thêm tài khoản mới, không im lặng. (Task 5)
4. Tài khoản API key hoặc chưa đọc được hạn mức: hiện `—`, không hiện `0%`. (Task 4)
5. Mạng chập chờn lúc đang chờ xác nhận: tiếp tục hỏi; server khởi động lại (404) thì báo thất bại. (Task 3)

## File Structure

```
src/app/features/ai-agent/
  ai-agent.module.ts, ai-agent.routes.ts, ai-agent.constants.ts
  api/provider-accounts-api.service.ts
  models/provider-account.{dto,model,mapper}.ts, account-state.ts
  stores/provider-accounts.store.ts, account-login.store.ts
  pages/provider-accounts/
    provider-accounts.page.{ts,html,css}, provider-accounts.vm.ts
    panels/{login-dialog, api-key-dialog, account-drawer}/
src/app/core/i18n/features/ai-agent.i18n.json
e2e/provider-accounts.spec.ts
```

Mọi file `.ts` ở trên có `.spec.ts` theo bảng 13.1 của quy tắc FE. Test: `npm run test -- --watch=false`.

## Tên mà test đã chốt

Test đã viết sẵn trên nhánh `feature/20261226_provider_accounts_portal` (đang đỏ). Cài đặt phải dùng đúng các tên sau:

- Ô nhập nhãn: `input[name="label"]`. Nút: `app-button[data-testid="…"]`, test bấm vào `button` bên trong.
- `data-testid`: `aa-login-start`, `aa-login-retry`, `aa-api-key-save`, `aa-api-key-close`, `aa-account-save`, `aa-account-relogin`.
- i18n: `aiAgent.nav.providerAccounts` (vi: "Tài khoản provider"), `aiAgent.providerAccounts.title`, `aiAgent.login.otherAccount`.
- Đếm ngược dạng `05:00`; chưa có hạn mức hiện `—`, có thì `N%`.
- Trang: hàm `onRowAction`, `onEdit`, `onLoginDone(expected, created)`, `onDelete`; signal `editing()`, `initialLabel()`.
- Đăng nhập ra tài khoản khác: `toast.info('aiAgent.login.otherAccount')`. Xác nhận xoá dùng variant `danger`.
- Drawer render qua overlay nên nội dung nằm dưới `document.body`.

---

### Task 1: Keycloak cho portal gọi SDK service

**Package:** `server-install` · `platform/110-keycloak/realm`

**Files:**
- Modify: `clients/dev-tool-web.yaml`, `roles/ai-agent-sdk.yaml`, `verify-ai-agent-sdk.mjs`, `clients/README.md`

**Interfaces:**
- Produces: access token của `develop_tool_web` có `aud` chứa `ai-agent-sdk-service` và realm role `AI_SDK_ADMIN` cho thành viên group `ai-sdk-admins`.

- [ ] **Step 1:** Thêm vào `verify-ai-agent-sdk.mjs` (đọc thêm `clients/dev-tool-web.yaml`): client `develop_tool_web` có `oidc-audience-mapper` với `included.client.audience === "ai-agent-sdk-service"` và `access.token.claim === "true"`; `scopeMappings` của nó chứa `AI_SDK_ADMIN`; `roles/ai-agent-sdk.yaml` có group `ai-sdk-admins` với `realmRoles: ["AI_SDK_ADMIN"]`.
- [ ] **Step 2:** `node platform/110-keycloak/realm/verify-ai-agent-sdk.mjs` → FAIL.
- [ ] **Step 3:** Thêm mapper `ai-agent-sdk-service-audience` (cùng dạng `tool-mcrs-audience`), scope mapping, group; ghi một dòng vào `clients/README.md`.
- [ ] **Step 4:** Chạy lại → PASS; `node platform/110-keycloak/realm/verify-all.mjs` → PASS; `bash platform/110-keycloak/realm/merge.sh | jq .` không lỗi.
- [ ] **Step 5:** Commit `feat(keycloak): let the portal manage AI SDK provider accounts`.

---

### Task 2: Cấu hình, quyền, model, API

**Package:** `core/auth`, `features/ai-agent/{api, models}`

**Files:**
- Modify: `src/enviroment/environment.ts`, `environment.prod.ts`, `core/auth/permission.service.ts`
- Create: `api/provider-accounts-api.service.ts`, `models/provider-account.dto.ts`, `provider-account.model.ts`, `provider-account.mapper.ts`, `account-state.ts`
- Test: spec cạnh từng file, `permission.service.spec.ts`

**Interfaces:**
- Produces:

```ts
// environment.apiUrl.aiSdkAdminUrl = 'https://api.169.58.153.62.nip.io/ai-agent-sdk-service/v1/admin'
// AppPermission thêm 'AI_SDK_ACCOUNT_MANAGE'; AppRole thêm AI_SDK_ADMIN: ['ADMIN_OVERVIEW_READ', 'AI_SDK_ACCOUNT_MANAGE']

export type AccountProvider = 'CODEX' | 'CLAUDE' | 'AGY';
export type AuthType = 'LOGIN' | 'API_KEY' | 'TOKEN';
export type AccountStatus = 'ACTIVE' | 'DISABLED' | 'NEEDS_LOGIN';
export type LoginStatus = 'PENDING' | 'COMPLETED' | 'FAILED' | 'EXPIRED';
// ProviderAccount và DeviceLogin: đúng field của ProviderAccountResponse và LoginResponse ở plan service, readonly.
export interface NewApiKeyAccount { readonly label: string; readonly apiKey: string; readonly maxConcurrent: number }
export interface NewLogin { readonly label: string; readonly maxConcurrent?: number }
export interface AccountChanges { readonly label?: string; readonly enabled?: boolean; readonly maxConcurrent?: number }

export type AccountState = 'READY' | 'COOLING' | 'NEEDS_LOGIN' | 'DISABLED';
export function accountState(account: ProviderAccount, now: Date): AccountState;
export const ACCOUNT_STATE_VARIANT: Record<AccountState, 'success' | 'warning' | 'danger' | 'muted'>;

export class ProviderAccountsApiService {
  list(): Observable<readonly ProviderAccount[]>;            // GET ?size=100 (trần của backend), lấy data.data
  createApiKey(input: NewApiKeyAccount): Observable<ProviderAccount>; // thêm provider:'CODEX', authType:'API_KEY'
  update(id: string, changes: AccountChanges): Observable<ProviderAccount>;
  remove(id: string): Observable<void>;
  startLogin(input: NewLogin): Observable<DeviceLogin>;
  getLogin(loginId: string): Observable<DeviceLogin>;
  cancelLogin(loginId: string): Observable<void>;
}
```

Mọi request đặt `context: new HttpContext().set(SKIP_UNAUTHORIZED_LOGOUT, true)`.

- [ ] **Step 1: Test**
  - `"only AI_SDK_ADMIN may manage accounts"` trong `permission.service.spec.ts`.
  - API: mỗi method đúng method, URL, body (`HttpTestingController`); `"a 401 does not log the user out"` — request có `SKIP_UNAUTHORIZED_LOGOUT === true`.
  - `accountState`: `DISABLED` → DISABLED; `NEEDS_LOGIN` → NEEDS_LOGIN; `ACTIVE` + `cooldownUntil` tương lai → COOLING; quá khứ hoặc null → READY.
  - Mapper: giữ nguyên `windows`, field thiếu thành `null`.
- [ ] **Step 2:** `npm run test -- --watch=false` → FAIL.
- [ ] **Step 3:** Cài.
- [ ] **Step 4:** `npm run test -- --watch=false && npm run typecheck && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat(ai-agent): provider account api and permission`.

---

### Task 3: Store

**Package:** `features/ai-agent/stores`

**Files:**
- Create: `provider-accounts.store.ts`, `account-login.store.ts` + spec

**Interfaces:**
- Consumes: `ProviderAccountsApiService`.
- Produces (mẫu: `features/tool-mcrs/stores/machines.store.ts`):

```ts
export class ProviderAccountsStore {
  readonly accounts: Signal<readonly ProviderAccount[]>;
  readonly loading: Signal<boolean>;
  readonly error: Signal<string | null>;
  readonly busyId: Signal<string | null>;
  load(): void;
  createApiKey(input: NewApiKeyAccount): Promise<boolean>;   // thành công thì load lại
  update(id: string, changes: AccountChanges): Promise<boolean>;
  remove(id: string): Promise<boolean>;
}
export type LoginState =
  | { readonly step: 'FORM' }
  | { readonly step: 'WAITING'; readonly login: DeviceLogin }
  | { readonly step: 'DONE'; readonly accountId: string }
  | { readonly step: 'FAILED'; readonly message: string | null }
  | { readonly step: 'EXPIRED' };
export class AccountLoginStore {
  readonly state: Signal<LoginState>;
  start(input: NewLogin): Promise<void>;
  cancel(): void;   // đang WAITING thì gọi cancelLogin; luôn dừng hỏi và về FORM
}
```

`AccountLoginStore` hỏi mỗi 3000 ms khi `WAITING`; bị huỷ cùng store (`DestroyRef`) thì cũng gọi `cancelLogin`. Lỗi khi hỏi: 404 → `FAILED`; lỗi khác bỏ qua, hỏi tiếp. Lỗi API được hiện bằng `errorMessage` của BE (toast), không nuốt.

- [ ] **Step 1: Test** (`vi.useFakeTimers`)
  - `"load exposes accounts, and the backend message on failure"`.
  - `"a successful change reloads the list"`; `"a failed change returns false and keeps the list"`.
  - `"polls every 3 seconds until completed"` → `DONE` với `accountId`, sau đó không gọi thêm.
  - `"expired and failed stop polling"`.
  - `"cancel stops polling and cancels on the server"`; `"destroying the store while waiting cancels too"`.
  - `"a network error keeps polling, a 404 fails"`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài.
- [ ] **Step 4:** Chạy → PASS.
- [ ] **Step 5:** Commit `feat(ai-agent): account and login stores`.

---

### Task 4: Trang danh sách, route, menu, i18n

**Package:** `features/ai-agent`, `core/i18n`, `app-shell`

**Files:**
- Create: `ai-agent.module.ts`, `ai-agent.routes.ts`, `ai-agent.constants.ts`, `pages/provider-accounts/provider-accounts.page.{ts,html,css}`, `provider-accounts.vm.ts`, `core/i18n/features/ai-agent.i18n.json`, spec route và i18n
- Modify: `features/app-feature.module.ts`, `core/i18n/i18n.service.ts`, `app-shell/navigation/config/app-modules.config.ts`, `theme/ui-consistency.spec.ts` (`menuScreens` thêm `provider-accounts`)

**Interfaces:**
- Consumes: Task 2, 3. Mẫu trang: `features/tool-mcrs/pages/machines/`.
- Produces:

```ts
export const AI_AGENT_ROUTES = { root: '/ai-agent', providerAccounts: '/ai-agent/provider-accounts' } as const;
export type AccountFilter = 'ALL' | AccountState;
export function shortWindow(account: ProviderAccount): QuotaWindow | null; // windowMinutes ≤ 1440
export function longWindow(account: ProviderAccount): QuotaWindow | null;  // > 1440
export function percentText(window: QuotaWindow | null): string;           // 'N%' hoặc '—'
export function codexSummary(accounts: readonly ProviderAccount[], now: Date): { ready: number; total: number };
export function quickFilters(accounts: readonly ProviderAccount[], now: Date): readonly QuickFilter[];
export function filterAccounts(accounts: readonly ProviderAccount[], filter: AccountFilter, now: Date): readonly ProviderAccount[];
export function buildAccountsTableConfig(now: Date, busyId: string | null): TableConfig<ProviderAccount>;
```

Trang dùng `app-list-page`: `page-actions` = "Đăng nhập tài khoản" (chính), "Thêm API key", "Tải lại"; `page-summary` = `app-stat-strip` ba mục (Codex sẵn sàng `ready/total`; Claude "Đang chạy qua 9router"; agy "Chưa hỗ trợ"); lọc nhanh Tất cả / Sẵn sàng / Đang chờ reset / Cần đăng nhập / Đã tắt kèm số; cột: tài khoản (tên + loại đăng nhập + gói `plan` nếu có), provider, trạng thái (chip có biểu tượng; COOLING hiện "Mở lại HH:mm"), 5 giờ, tuần (`app-progress-meter` + số), đang chạy `running/maxConcurrent`, dùng lần cuối (`formatRelativeTime`); `rowActions`: `edit`, `relogin` (chỉ `authType === 'LOGIN'`). `mobileLayout: 'cards'`. Menu: module `aiAgent`, mục "Tài khoản provider", quyền `AI_SDK_ACCOUNT_MANAGE`; route có `permissionGuard`.

- [ ] **Step 1: Test**
  - vm: `"picks the 5h and weekly windows by length"`; `"an account without quota shows a dash, not 0%"`; `"counts ready codex accounts"`; `"filters by state and counts each filter"`; `"only login accounts get the re-login action"`.
  - page (template ghi đè, store giả): `"loads on open"`, `"opens the drawer for the edited row"`, `"a re-login row action starts the login dialog with that account"`.
  - route: đúng path và `data.permissions`; i18n: `vi` và `en` cùng bộ key; menu: mục mới chỉ hiện khi có quyền (theo spec sẵn có của navigation).
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài và đăng ký feature theo mục 2.6 quy tắc FE.
- [ ] **Step 4:** `npm run test -- --watch=false && npm run typecheck && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat(ai-agent): provider accounts screen`.

---

### Task 5: Đăng nhập, thêm key, sửa

**Package:** `features/ai-agent/pages/provider-accounts/panels`

**Files:**
- Create: `panels/login-dialog/`, `panels/api-key-dialog/`, `panels/account-drawer/` (component + template + css + spec; story cho `login-dialog` vì có ≥ 3 trạng thái)
- Modify: page, module, i18n

**Interfaces:**
- Consumes: `LoginState`, `ProviderAccount`, các model của Task 2.
- Produces (component trình bày, không inject store hay API):

```ts
// aa-login-dialog: inputs open: boolean, state: LoginState, initialLabel: string
//                  outputs started: NewLogin, closed: void
// aa-api-key-dialog: inputs open: boolean, saving: boolean
//                    outputs saved: NewApiKeyAccount, closed: void
// aa-account-drawer: inputs account: ProviderAccount | null, saving: boolean
//                    outputs saved: AccountChanges, reloginRequested: void, deleteRequested: void, closed: void
```

- Login dialog: bước nhập tên và số task tối đa; bước chờ có link `verificationUrl` (`target="_blank" rel="noopener"`), `userCode` trong `app-copyable-text`, đếm ngược tới `expiresAt`, nút huỷ; bước lỗi/hết hạn có "Thử lại". Đóng hộp = `closed`, page gọi `loginStore.cancel()`.
- Đăng nhập lại: mở với `initialLabel` là tên tài khoản, không gửi `maxConcurrent`. `DONE` mà `accountId` khác id dòng đã bấm → toast cảnh báo `aiAgent.login.otherAccount`.
- Drawer: hạn mức từng cửa sổ kèm giờ reset (`formatDateTime`), tên, số task tối đa, công tắc bật/tắt, Lưu (chỉ gửi field đã đổi), Đăng nhập lại (chỉ `LOGIN`), Xoá qua `ConfirmDialogService` (`variant: 'danger'`).
- Ô API key dùng `app-password` (`feedback=false`), xoá giá trị khi `saved` hoặc đóng.

- [ ] **Step 1: Test**
  - `"shows the code, link and countdown while waiting"`; `"emits closed from every step"`.
  - `"emits a trimmed label and maxConcurrent, default 3"`; `"does not submit an empty label"`.
  - `"clears the key after saving and closing"`.
  - `"emits only the changed fields"`; `"re-login is hidden for api key accounts"`.
  - page: `"warns when re-login created a different account"`; `"deletes only after confirmation"`.
- [ ] **Step 2:** Chạy → FAIL.
- [ ] **Step 3:** Cài.
- [ ] **Step 4:** `npm run test -- --watch=false && npm run typecheck && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat(ai-agent): login, api key and edit panels`.

---

### Task 6: E2E và so với mockup

**Package:** `e2e`

**Files:**
- Create: `e2e/provider-accounts.spec.ts` (theo `e2e/tool-mcrs-machines.spec.ts`, mock `**/ai-agent-sdk-service/v1/admin/provider-accounts**`)

- [ ] **Step 1:** Viết hai kịch bản, mỗi cái chạy ở 375px và 1440px: (a) danh sách có đủ bốn trạng thái, lọc nhanh, không cuộn ngang; (b) đăng nhập: điền tên → thấy mã → mock trả `COMPLETED` → tài khoản hiện trong danh sách.
- [ ] **Step 2:** `npm run e2e -- --trace off provider-accounts` → PASS.
- [ ] **Step 3:** Chụp ảnh bốn màn (danh sách, đăng nhập, thêm key, sửa) ở hai kích thước, đặt cạnh mockup; sửa chỗ lệch ngoài ba chỗ đã ghi ở Global Constraints.
- [ ] **Step 4:** `npm run build-prod` → thành công; không còn dev server nào chạy.
- [ ] **Step 5:** Commit `test(ai-agent): provider accounts e2e`.

---

## Thứ tự đưa lên

1. Áp Keycloak (`platform/110-keycloak/post-install.sh <keycloak-clients.env>`), thêm người quản trị vào group `ai-sdk-admins`, đăng xuất rồi đăng nhập lại portal. **Cần người dùng.**
2. Deploy service (plan service).
3. Deploy portal.

## Đối chiếu checklist review (FE §16)

| Mục | Ở đâu |
|---|---|
| Thư mục, hướng phụ thuộc, đăng ký feature | File Structure, Task 4 |
| Vùng có tiêu đề là một component; lá không inject store | Task 5 |
| `standalone: false`, OnPush, `input()`/`output()`, `inject()` | mọi component mới |
| DTO rõ, mapper viết tay, union cho trạng thái | Task 2 |
| Store `private` state, `takeUntilDestroyed` | Task 3 |
| API service không `catchError`; lỗi hiện `errorMessage` | Task 2, 3 |
| Chỉ `app-*`, token màu, mobile-first | Global Constraints, Task 4–6 |
| Loading / empty / error | `app-list-page`, Task 4 |
| i18n `vi` + `en`, `ariaLabel`, bàn phím | Task 4, 5 |
| Spec, story, E2E 375px và 1440px; test, lint, typecheck | Task 2–6 |
