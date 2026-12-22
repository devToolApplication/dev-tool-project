# Plan 2/5: chuyển `tool-mcrs` sang core Node.js

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `tool-mcrs` chạy trên core 1.2.0, hai màn hiện có trên web chạy như cũ, không thêm tính năng.

**Architecture:** `createApplication` thay phần lắp Express tự viết. Module giữ nguyên; chỉ `common/`, `integrations/keycloak`, `integrations/mongo`, `app.ts`, `main.ts` đổi. Mẫu tham chiếu: `novel-translate-service/src/{app,main}.ts`.

**Tech Stack:** Node 24, TypeScript, Express 5, `@devtoolapplication/core-*@1.2.0`, Vitest, supertest.

**Spec:** `docs/superpowers/specs/2026-12-22-notification-center-design.md` (mục 6a). **Cần plan 1 đã phát hành.**

**Repo:** `tool-mcrs`. Nhánh đề xuất `feature/20261222_notification`; hỏi trước khi tạo.

## Global Constraints

- Đường dẫn, role (`TOOL_VIEWER`, `TOOL_ADMIN`), hình dạng response, giới hạn lượt gọi: không đổi.
- Mã nghiệp vụ `TOOL_01`–`TOOL_08`: không đổi.
- Lỗi do core sinh ra (401, 403, request sai) dùng `COMMON_401`, `COMMON_403`, `COMMON_400`, thay cho `TOOL_09`, `TOOL_10`, `TOOL_11`. **Lệch so với spec, cần người dùng đồng ý.** Web chỉ đọc `TOOL_01`/`TOOL_02`.
- Node `24.x`. Test giữ Vitest, `npm run test` 100% pass.
- Không log bí mật. File UTF-8 không BOM.

## Review Focus

1. Token sai audience hoặc không có role: vẫn 401/403, không phải 500 (Task 2).
2. Keycloak sai secret: màn "Kết nối và token" vẫn hiện `TOOL_02` và không retry (Task 1).
3. MongoDB chết: readiness 503, API kho tài khoản trả `TOOL_06` (Task 2).
4. Biến môi trường mới thiếu trong ConfigMap: phải phát hiện ở test cấu hình, không phải lúc pod khởi động (Task 3).
5. Bí mật trong body/response (mật khẩu, TOTP, token) lọt vào log request của core (Task 2).

---

### Task 1: token provider trên `core-client`

**Files:**
- Modify: `package.json` (deps core `1.2.0`: `core-common`, `core-logging`, `core-web`, `core-security`, `core-mongo`, `core-client`, `core-starter`; `engines.node` `24.x`)
- Modify: `src/common/port/TokenProvider.ts` (giữ nguyên interface, sửa comment)
- Create: `src/integrations/keycloak/InspectableKeycloakTokenProvider.ts`
- Delete: `src/integrations/keycloak/KeycloakTokenService.ts`
- Modify: `src/common/security/TokenProviders.ts`
- Test: đổi `KeycloakTokenService*.test.ts` thành `InspectableKeycloakTokenProvider*.test.ts`

**Interfaces:**
- Consumes: `KeycloakTokenService({ tokenUri, clientId, clientSecret, timeoutMs, fetcher, retryDependencies })` với `getToken()`, `invalidate()`.
- Produces: `class InspectableKeycloakTokenProvider implements InspectableTokenProvider`, constructor `(properties: KeycloakProperties, dependencies?: { fetchFn?: typeof fetch; nowMs?: () => number; sleep?: (ms: number) => Promise<void>; listener?: TokenEventListener })`. `createTokenProviders` giữ chữ ký.

- [ ] **Step 1:** Đổi tên hai file test sang class mới, giữ mọi assertion về hành vi (cache, `fromCache`, dùng chung một request, 3 lần thử, 400/401 → `TOOL_02` không retry, lỗi khác → `TOOL_01`, listener `attempts`). Sửa hai assertion theo core: khoảng chờ retry lấy từ `RetryPolicy` (500, 1000 ms) và token được coi là hết hạn theo `TokenCache` của core.
- [ ] **Step 2:** `npm run test` → FAIL (chưa có class).
- [ ] **Step 3:** Cài đặt bằng cách bọc core: `fetcher` đếm số lần gọi và ghi status cuối (400/401 → `TOOL_02`, còn lại `TOOL_01`); `issuedAt`/`expiresAt` đọc từ claim `iat`/`exp` của token; `refresh()` = `invalidate()` rồi `getToken()`; `fromCache` = `fetcher` không được gọi trong lần lấy đó. Token test phải là JWT giả có `iat`, `exp`.
- [ ] **Step 4:** `npm run test` → PASS. **Step 5:** `git commit -m "refactor: token providers on core-client"`

### Task 2: khởi động, bảo mật, lỗi bằng `core-starter`

**Files:**
- Modify: `src/app.ts`, `src/main.ts`, `src/testing/testApp.ts`, `src/common/security/Permissions.ts`, `src/common/security/RateLimiter.ts`, `AuditLogger.ts`, các `*Controller.ts`, `*Routes.ts`, service dùng `Principal` và exception
- Modify: `src/integrations/mongo/MongoConnection.ts` → xoá, dùng `connectMongo` của `core-mongo`
- Delete: `src/common/security/{JwtVerifier,authentication,Principal}.ts`, `src/common/web/{ApiResponse,cors,errorHandler,requestContext}.ts`, `src/common/error/{ApiException,ExternalServiceException}.ts`, `src/common/config/{SecurityProperties,ServerProperties,MongoProperties}.ts` và test của chúng
- Test: `src/app.test.ts`, `TokenClientRoutes.test.ts`, `CredentialRoutes.test.ts`

**Interfaces (Produces, plan 3 dùng):**

```ts
export function createApp(deps: AppDependencies): { application: Application };
// AppDependencies: core: CoreProperties; page; tokenClientQueries; tokenClientCommands; credentialQueries; credentialCommands; now?
export const Permissions = { tokenClientsRead, tokenRead, vaultAccess }; // kiểu Permission của core-security
```

- [ ] **Step 1:** Sửa test sang app thật trên cổng ngẫu nhiên với `createTestJwks()` (thay `fakeAuthenticator`; audience `core-security-test-service`). Assertion giữ nguyên, trừ mã 401/403/400 theo Global Constraints. Thêm: `rejects a token with a foreign audience with 401`; `returns TOOL_06 when the repository throws store unavailable`; `never writes the password, totp code or access token to the logs` (bắt `console`).
- [ ] **Step 2:** `npm run test` → FAIL.
- [ ] **Step 3:** Cài đặt. Route khai báo bằng `secureRoutes({ defaultPermission, routes })`, rate limit là middleware trong `handler`, khoá theo `request.authContext.userId`. Exception: `NotFoundException`, `ConflictException`, `AppException`, `ExternalServiceException` của `core-common` với `ToolErrorCode`. Response: `sendResponse(res, ApiResponse.ok(...))`; phân trang giữ `sendPage` hiện tại (chuyển vào module nếu `PageResponse.from` cho ra JSON khác — test quyết định). `Cache-Control: no-store` giữ bằng middleware của service. `main.ts` theo mẫu novel: `createCoreProperties()`, `registerReadinessCheck("mongo", ping)`, `onShutdown(close)`.
- [ ] **Step 4:** `npm run typecheck && npm run test` → PASS. **Step 5:** `git commit -m "refactor: run on core-starter"`

### Task 3: cấu hình, Docker, Jenkins

**Files:**
- Modify: `cicd/k8s/config.env`, `configmap.yaml` (thêm `OPENAPI_TITLE=tool-mcrs`, `OPENAPI_DESCRIPTION`, `OPENAPI_VERSION=0.2.0`; `APP_NAME` đã có), `.env.example`, `Dockerfile`, `Jenkinsfile`, `README.md`
- Create: `.npmrc.example`, `src/common/config/deployConfig.test.ts`

- [ ] **Step 1:** Test `config.env plus secret example boots core properties`: đọc hai file, gọi `createCoreProperties` và các `load*Properties` còn lại → không ném; `configmap.yaml` có mọi key của `config.env`. Chạy → FAIL.
- [ ] **Step 2:** Bổ sung biến. Jenkins thêm stage `Install & Validate` chép từ `novel-translate-service/Jenkinsfile` (credential `github-jenkins` → `NODE_AUTH_TOKEN`, `npm view ...core-common@1.2.0`); `Dockerfile` chỉ copy `node_modules`, `dist`, `package*.json` đã dựng sẵn, giữ `USER 1000:1000`.
- [ ] **Step 3:** `npm run test && npm run build` → PASS.
- [ ] **Step 4:** `git commit -m "build: install core packages in Jenkins"`
- [ ] **Step 5 (cần người dùng):** deploy, mở hai màn "Kết nối và token" và "Kho tài khoản" trên web, xác nhận chạy như cũ. Hỏng thì `kubectl rollout undo`.

## Đối chiếu checklist review (Node mục 14)

- [ ] `modules/*/{api,application,domain,infrastructure}` giữ nguyên; thư viện ngoài chỉ trong `integrations/` và persistence.
- [ ] Route qua `secureRoutes`; `anyRole` chỉ trong `Permissions.ts`.
- [ ] Test 401/403/2xx cho mỗi nhóm route.
- [ ] ConfigMap và Secret tách riêng; image non-root; tag theo commit.
