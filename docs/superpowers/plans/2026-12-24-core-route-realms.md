# Realm theo đường dẫn trong core Node.js — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Core Node.js chọn realm theo đường dẫn từ env; novel-reader-service dùng realm người đọc mặc định và realm quản trị cho `/v1/internal/**`.

**Architecture:** `core-security` đọc cấu hình và so đường dẫn; package mới `core-gateway` dựng một bộ lọc xác thực cho mỗi realm và chọn theo đường dẫn; `core-starter` gắn `core-gateway` thay cho bộ lọc đơn hiện tại. Không chuyển tiếp request.

**Tech Stack:** Node 24, TypeScript, Express 5, jose, node:test; Angular (web).

**Spec:** `docs/superpowers/specs/2026-12-24-core-route-realms-design.md`

## Global Constraints

- Nhánh `feature/20261224_route_realms` trong `develop-tool-nodejs-core-lib`, `novel-reader-service`, `novel-convert-web`. Không code trên `main`/`master`.
- Mọi package core cùng version **1.3.0**, phụ thuộc nội bộ ghim đúng `1.3.0`.
- Không khai `SECURITY_REALMS` thì hành vi y như 1.2.0.
- Giới hạn (`npm run arch:check`): file ≤ 400 dòng, hàm ≤ 40 dòng, ≤ 4 tham số, lồng ≤ 3; `process.env` chỉ trong file config.
- Jenkins chỉ build `master`; không sửa nhánh của job.
- Không commit secret. Commit kèm trailer của phiên làm việc.

## Review Focus

- Tham số mã hoá phần trăm (`/v1/internal/stories/a%20b`) vẫn phải ở realm admin (Task 2).
- `/V1/Internal/…` và dấu `/` thừa cuối đường dẫn vẫn phải ở realm admin (Task 2).
- Người đọc tên `service-account-x` gửi header `userId` không được thành người khác (Task 3).
- Keycloak của một realm không trả lời thì chỉ đường của realm đó lỗi (Task 3).
- Gõ sai tên biến (`SECURITY_REALM_ADMIN_ROUTE`) thì service không khởi động và báo đúng tên biến thiếu (Task 1).

---

### Task 1: Cấu hình nhiều realm (`core-security`, `config/`)

**Files:**
- Create: `packages/core-security/src/config/RealmProperties.ts`
- Modify: `packages/core-security/src/config/SecurityProperties.ts`, `src/model/AuthContext.ts`, `src/index.ts`
- Test: `packages/core-security/test/realms.test.ts`

**Interfaces — Produces:**
- `interface RealmConfiguration { readonly name: string; readonly routes: readonly string[]; readonly issuerUri: string; readonly audience: string; readonly forwardedIdentity: boolean }`
- `SecurityConfiguration` thêm ba trường tuỳ chọn: `forwardedIdentity?: boolean; realms?: readonly RealmConfiguration[]; realmName?: string`
- `AuthContext` thêm `readonly realm?: string`
- `parseRealms(env: NodeJS.ProcessEnv): readonly RealmConfiguration[]`

- [ ] **Step 1: Test đỏ.** `SecurityProperties.fromEnv` với `base = { OAUTH2_ISSUER_URI, OAUTH2_AUDIENCE }`:
  - không khai gì → `realms` là `[]`, `forwardedIdentity === true`.
  - `OAUTH2_FORWARDED_IDENTITY: "false"` → `false`; `"no"` → ném lỗi chứa tên biến.
  - `SECURITY_REALMS: "admin,partner"` đủ biến → hai phần tử đúng thứ tự; `SECURITY_REALM_ADMIN_ROUTES: "/v1/internal/**, /v1/admin/**"` → `["/v1/internal/**", "/v1/admin/**"]`; `forwardedIdentity` mặc định `true`.
  - thiếu lần lượt `_ROUTES`, `_ISSUER_URI`, `_AUDIENCE` → lỗi chứa đúng tên biến thiếu.
  - tên `default`, `Admin`, `a-b`, hoặc trùng nhau → ném lỗi chứa `SECURITY_REALMS`.
- [ ] **Step 2:** `npm test -w @devtoolapplication/core-security` → FAIL.
- [ ] **Step 3:** Cài đặt. Issuer và audience kiểm bằng đúng quy tắc của `OAUTH2_*` (chuyển `parseIssuerUri`, `parseAudience` thành hàm dùng chung nhận tên biến để lỗi nêu đúng biến).
- [ ] **Step 4:** Chạy lại → PASS. Commit `feat: read extra realms from the environment`.

### Task 2: So đường dẫn của realm (`core-security`, `filter/`)

**Files:**
- Create: `packages/core-security/src/filter/RealmRouteMatcher.ts`
- Modify: `src/filter/PublicRouteMatcher.ts` (tách phần dịch mẫu để dùng chung), `src/index.ts`
- Test: `packages/core-security/test/realms.test.ts`

**Interfaces — Produces:** `class RealmRouteMatcher { constructor(patterns: readonly string[]); matches(path: string): boolean }`

- [ ] **Step 1: Test đỏ.** Với `["/v1/internal/**", "/v1/admin/tick"]`:
  - khớp: `/v1/internal`, `/v1/internal/`, `/v1/internal/stories/a%20b`, `/V1/Internal/Stories`, `/v1/internal/../x`, `/v1/admin/tick`, `/v1/admin/tick/`.
  - không khớp: `/v1/internals`, `/v1/me/state`, `/v1//internal`, `/v1/admin/tick/x`.
  - mẫu sai ném lỗi: `/internal/**`, `/v2/x`, `/v1/**/x`, `/v1/a*`, mảng rỗng.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Cài đặt: mẫu phải bắt đầu `/v1/`; so trên **đường dẫn thô**, cờ không phân biệt hoa thường, cho phép một `/` cuối. Không dùng `isSafeRequestPath`: bộ so công khai từ chối là đóng cửa, còn ở đây từ chối sẽ đẩy đường admin về realm mặc định. `PublicRouteMatcher` giữ nguyên hành vi.
- [ ] **Step 4:** PASS, test cũ của `PublicRouteMatcher` vẫn xanh. Commit `feat: match the routes of a realm the way Express routes them`.

### Task 3: Package `core-gateway`

**Files:**
- Create: `packages/core-gateway/{package.json,tsconfig.json,tsconfig.test.json}`, `src/index.ts`, `src/gateway/Gateway.ts`, `test/gateway.test.ts`
- Modify: `packages/core-security/src/jwt/KeycloakClaimsMapper.ts`, root `package.json` (workspaces, đứng trước `core-starter`), `scripts/architecture-check.mjs` (`REQUIRED_PACKAGES`; cho `core-gateway` phụ thuộc `core-common`, `core-security`; cho `core-starter` phụ thuộc `core-gateway`)

**Interfaces — Consumes:** Task 1, 2; `createAuthenticationFilter(config, options)`.
**Produces:**
- `realmNameFor(config: SecurityConfiguration, path: string): string` — tên realm khớp đầu tiên theo thứ tự khai, không có thì `"default"`.
- `createGateway(config: SecurityConfiguration, options?: AuthenticationFilterOptions): RequestHandler` — đường dẫn tính từ sau context path.

- [ ] **Step 1: Test đỏ** (hai `createTestJwks`: `readers` mặc định, `admins` cho `/v1/internal/**`; app Express nhỏ trả `request.authContext`):
  - token `readers` ở `/v1/me` → 200, `realm === "default"`; ở `/v1/internal/x` và `/V1/INTERNAL/x` → 401.
  - token `admins` ở `/v1/internal/x` → 200, `realm === "admin"`; ở `/v1/me` → 401.
  - `/v1/public/x` không token → 200.
  - hai realm chồng đường dẫn → realm khai trước thắng.
  - `forwardedIdentity: false`: token `preferred_username: "service-account-x"`, header `userId: victim` → `userId` là `sub`. `true` → `victim`.
  - issuer của `admins` trỏ cổng đã đóng → `/v1/internal/x` 503, `/v1/me` vẫn 200.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Cài đặt: một `createAuthenticationFilter` cho realm mặc định và mỗi realm phụ (cùng `publicRoutes`, `devBypass`, `clientRolesEnabled`; khác issuer, audience, `forwardedIdentity`, `realmName`), handler chọn theo `realmNameFor`. `KeycloakClaimsMapper.map` gắn `realm: config.realmName ?? "default"` và chỉ dùng header khi `isServiceAccount && config.forwardedIdentity !== false`.
- [ ] **Step 4:** PASS. Commit `feat: add core-gateway, one authentication filter per realm`.

### Task 4: Gắn vào `core-starter`

**Files:**
- Modify: `packages/core-starter/src/config/CorePropertiesSchema.ts`, `src/bootstrap/ApplicationLifecycle.ts` (chỗ gán `authenticationFilter`), `package.json`
- Test: `packages/core-starter/test/CreateApplication.test.ts`

**Interfaces — Consumes:** `createGateway`, `RealmConfiguration`.

- [ ] **Step 1: Test đỏ:** app thật, env có `SECURITY_REALMS=admin`: `application.router` có `GET /v1/me` và `GET /v1/internal/x`; bốn cặp token–đường dẫn cho 200/401/200/401 (đường dẫn có `CONTEXT_PATH`). `createCoreProperties` chấp nhận env này.
- [ ] **Step 2:** FAIL (schema `strict` từ chối trường mới).
- [ ] **Step 3:** Thêm `forwardedIdentity`, `realms`, `realmName` (tuỳ chọn) vào schema; thay `createAuthenticationFilter` bằng `createGateway`.
- [ ] **Step 4:** PASS. Commit `feat: the starter authenticates through the gateway`.

### Task 5: Phát hành 1.3.0

**Files:** mọi `packages/*/package.json`, `package-lock.json`, `scripts/architecture-check.mjs`, `scripts/verify-publish.mjs` (version, `PACKAGE_ORDER` thêm `core-gateway` sau `core-security`, dòng import trong hai file consumer), `.github/workflows/release.yml` (vòng lặp publish), `README.md`

- [ ] **Step 1:** Đổi `1.2.0` → `1.3.0`, thêm `core-gateway` vào các danh sách; `npm install`.
- [ ] **Step 2:** README: mục cấu hình nhiều realm (chép khối env trong spec), ghi rõ WebSocket của `core-websocket` chỉ dùng realm mặc định.
- [ ] **Step 3:** `npm run ci` → PASS. Commit `chore: release core 1.3.0`, push nhánh.

**Cổng dừng:** merge core vào `master` và chạy workflow release (chạy tay) cần chủ repo duyệt. Task 6 cần package 1.3.0 đã publish.

### Task 6: novel-reader-service

**Files:**
- Modify: `package.json` (mọi `@devtoolapplication/*` → `1.3.0`), lockfile, `src/app.ts`, `src/main.ts`, `src/common/security/Permissions.ts`, `src/modules/reader/api/{ReaderStateController,ReaderStateRoutes}.ts`, `test/support/TestApp.ts`, `cicd/k8s/config.env`, `cicd/k8s/deployment.yaml`, `README.md`
- Delete: `src/common/config/ReaderAuthProperties.ts`
- Test: `src/modules/reader/api/ReaderStateRoutes.test.ts`, `src/modules/publishing/api/*.test.ts`

**Interfaces — Produces:** `PUT /v1/me/state`; `buildApp(properties: CoreProperties, db: Db)`; `createReaderStateRouter(router: Router, controller: ReaderStateController): Router`; `Permissions.CAN_SYNC_READER_STATE = (principal) => principal.realm === "default"`.

- [ ] **Step 1: Test đỏ:** `TestApp` đặt `OAUTH2_*` là realm người đọc, `OAUTH2_FORWARDED_IDENTITY=false`, `SECURITY_REALMS=admin` và bộ biến admin. Test: đường `/v1/me/state`; token admin → 401; `/v1/public/me/state` → 404; token người đọc có role `NOVEL_READER_SERVICE` gọi `/v1/internal/stories/...` → 401.
- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** Route qua `secureRoutes`, mount `application.router.use("/v1/me", …)`; controller lấy `req.authContext!.userId`, bỏ `JwtValidator`. `config.env`: khối env trong spec với URL Keycloak thật đang có, bỏ `READER_*`. `deployment.yaml`: thêm path `/${SERVICE_NAME}/v1/me` cho cả hai host; không thêm `/v1/internal`.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run lint && npm run arch:check` → PASS. Commit `feat: readers authenticate through the core gateway`, push.

### Task 7: novel-convert-web

**Files:** `src/app/core/sync/sync.service.ts`, `sync.service.spec.ts`, `src/server.ts`

- [ ] **Step 1:** Đổi `URL_STATE` trong spec sang `/v1/me/state`; `npx ng test --watch=false` → FAIL.
- [ ] **Step 2:** Đổi đường dẫn trong `sync.service.ts` và proxy ở `server.ts`.
- [ ] **Step 3:** `npx ng test --watch=false` → PASS, `npm run build` → thành công. Commit `feat: sync through /v1/me/state`, push.

**Cổng dừng:** merge service rồi web vào `main` theo đúng thứ tự, mỗi lần cần duyệt. Sau deploy kiểm: đăng nhập trên web đọc, đồng bộ tủ truyện 200; đăng một truyện từ trang dịch vẫn thành công.

## Đối chiếu quy tắc

| Quy tắc (rule Node.js) | Đáp ứng ở |
|---|---|
| 2.5 dùng core, không tự viết bộ kiểm JWT | Task 6 bỏ phần tự kiểm token |
| Giới hạn kích thước, `arch:check` | Task 3–6 |
| 9.5 env đọc ở tầng config, lỗi nêu tên biến | Task 1 |
| 12.1 fail-closed; role từ `realm_access`; test 401/2xx | Task 2, 3, 4, 6 |
| 12.1 `secureRoutes` cho route trong `api/` | Task 6 |

Lệch có chủ đích: rule 12.1 hiện ghi "`/v1/**` (người dùng)" chung một realm và header danh tính luôn được nhận từ service
account; sau thay đổi này hai điểm đó phụ thuộc cấu hình realm. Cập nhật câu này trong rule sau khi core phát hành.
