# Danh mục service cho job-service: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đăng ký service đích trong DB (CRUD + kiểm tra kết nối), cho job gọi qua `serviceCode`, làm lại phân quyền job-service theo rule Keycloak (`JOB_*`, fail-closed), và thêm màn Danh mục service lên dev-tool-web.

**Architecture:** Module mới `service-target` trong job-service (domain thuần + repository Mongoose + service + routes), job có `target.kind` `URL|SERVICE`, phân giải URL/auth lúc chạy bằng `ServiceTargetResolver`. Quyền gom vào một file `permissions.ts`. Web thêm feature `job-scheduler` lazy-load, chỉ dùng shared `app-*`. Cấu hình Keycloak dạng code ở `server-install`.

**Tech Stack:** Node 24 + TypeScript + Express 5 + Mongoose + zod + jose (job-service, test `node:test`); Angular (dev-tool-web, test `npm run test`); YAML/JSON Keycloak (`keycloak-config-cli`).

**Spec:** `docs/superpowers/specs/2026-12-14-job-service-catalog-design.md` (mockup: https://claude.ai/artifact/KA22MzEbdMa6TzErEvFq83). Đọc spec và `docs/standards/rules/be-keycloak-authorization-rules.md`, `backend-nodejs-coding-rules.md`, `fe-code-structure-rules.md` trước khi làm.

## Global Constraints

- Nhánh làm việc: `claude/bold-darwin-9768q0` ở cả `job-service`, `dev-tool-web`, `server-install`; commit nhỏ, không push nhánh khác. File UTF-8 không BOM.
- Collection `service_targets` (biến `SERVICE_TARGET_COLLECTION`). `code` duy nhất, 1–100 ký tự, `^[a-zA-Z0-9_-]+$`, không đổi sau khi tạo. `name` 1–255.
- `baseUrl`: `http`/`https`; không query, fragment, userinfo; bỏ `/` cuối khi lưu. Chặn `169.254.0.0/16`, `127.0.0.0/8`, `::1`, `localhost`. Địa chỉ riêng và DNS K8s được phép.
- `defaultTimeoutMs` 1000–300000 (mặc định 30000); `healthPath` bắt đầu `/` (mặc định `/actuator/health`); `auth` là `NONE` hoặc `SECRET_REF` (secret phải tồn tại lúc lưu); `enabled` mặc định `true`; `openApiPath` tùy chọn, chỉ lưu.
- Job `SERVICE`: `path` bắt đầu đúng một `/`, cấm `//` đầu, `://`, `\`, ký tự điều khiển, đoạn `..`; query cho phép. Không theo redirect (`maxRedirects: 0`). Job cũ không có `kind` hiểu là `URL`, chạy y như trước.
- Header gộp tăng dần ưu tiên: `defaultHeaders` service < `headers` job < header auth của service < header ngữ cảnh job. Timeout: `target.timeoutMs` job, nếu không có thì `defaultTimeoutMs`.
- Service `enabled=false` ⇒ lần chạy `SKIPPED` lý do `SERVICE_DISABLED`; service không tồn tại ⇒ `FAILED` mã `SERVICE_NOT_FOUND`.
- `POST /v1/admin/service-targets/:code/actions/check`: `GET baseUrl+healthPath`, timeout 5000 ms, không theo redirect, trả `{ ok, status, latencyMs, error? }`, không trả body.
- Role realm: `JOB_VIEWER`, `JOB_OPERATOR` (⊃ viewer), `JOB_ADMIN` (⊃ operator). Quyền: `CAN_READ`, `CAN_OPERATE`, `CAN_WRITE_CONFIG`. Chỉ `permissions.ts` được nhắc tên role. Role chỉ lấy từ `realm_access.roles`; audience `job-service`; thiếu cấu hình Keycloak thì không khởi động.
- Response không chứa giá trị secret, chỉ `secretCode`. Lỗi theo Problem Details hiện có (`HttpError`).
- Test job-service dùng `node:test` + `node:assert/strict`, tên mô tả hành vi, không `sleep`. Web: mỗi service/component có `.spec.ts`, i18n đủ key, `npm run test` pass.

## Review Focus

1. `baseUrl` dạng lách: `http://127.1`, `http://2130706433`, `http://[::1]:8080`, `http://LOCALHOST`, `http://user:pw@host`: phải bị chặn; `http://svc.ns.svc.cluster.local:8080/ctx/` lưu thành `.../ctx`. (Task 3)
2. `path` lách: `/%2e%2e/x`, `/a/../b`, `//evil.com`, `http://evil.com`, `/ok?x=1` (hợp lệ). (Task 3)
3. Job soft-deleted không được chặn xóa service; job `URL` cũ vẫn chạy khi service catalog rỗng. (Task 4, 7)
4. Secret bị xóa sau khi service đã trỏ tới: kiểm tra kết nối trả `ok:false` có lý do, không 500, không lộ chi tiết secret. (Task 5)
5. Token hết hạn, `alg=none`, token mang role của service khác (`TRADE_BOT_ADMIN`) hoặc chỉ role cũ `scheduler_job_admin`: 401/403, không bao giờ 2xx. (Task 2)

---

### Task 1: Keycloak as code (repo `server-install`)

**Files:**
- Create: `platform/110-keycloak/realm/roles/job.yaml`, `platform/110-keycloak/realm/groups/job.yaml`, `platform/110-keycloak/realm/clients/job-service.yaml`, `platform/110-keycloak/realm/verify-job-service.mjs`
- Modify: `platform/110-keycloak/realm/clients/README.md`, `k8s-deployment/manifests/secrets/job-service-secret.yaml` (chỉ thêm tên khóa `JOB_SERVICE_CLIENT_SECRET`, không giá trị)

**Interfaces:**
- Produces: realm role `JOB_VIEWER|JOB_OPERATOR|JOB_ADMIN`; client `job-service` có service account với role `TRADE_BOT_SERVICE`.

- [ ] **Step 1: Write `verify-job-service.mjs`** theo khuôn `verify-ai-agent-sdk.mjs` (đọc file đó trước). Assert: 3 role đúng tên, `JOB_OPERATOR` composite chứa `JOB_VIEWER`, `JOB_ADMIN` chứa `JOB_OPERATOR`; 3 group `job-viewers|job-operators|job-admins` mang đúng role; client `job-service` có `publicClient=false`, `serviceAccountsEnabled=true`, `standardFlowEnabled=false`, `directAccessGrantsEnabled=false`, `secret="${JOB_SERVICE_CLIENT_SECRET}"`; không file nào chứa giá trị secret thật; không file nào khai báo role `scheduler_job_*` (không để role song song).
- [ ] **Step 2: Run** `node platform/110-keycloak/realm/verify-job-service.mjs`. Expected: FAIL (thiếu file).
- [ ] **Step 3: Create the three YAML files** (dạng JSON, mẫu `roles/trade-bot.yaml`). Mỗi role có `description`; không khai báo role legacy. Service account của `job-service` gán `TRADE_BOT_SERVICE` kèm comment/mô tả lý do (job `tradebot-tick`). Thêm một dòng vào bảng trong `clients/README.md`: service account `job-service` → `TRADE_BOT_SERVICE`, lý do; và ghi rõ: client `dev-tool-web` chưa nằm trong repo, người quản trị phải thêm audience mapper `job-service` thủ công.
- [ ] **Step 4: Run** lại verify. Expected: PASS.
- [ ] **Step 5: Commit** `git add platform k8s-deployment && git commit -m "feat(keycloak): JOB_* roles, groups and job-service client"`

---

### Task 2: Phân quyền Permissions + fail-closed (repo `job-service`)

**Files:**
- Create: `src/common/security/permissions.ts`, `src/common/security/permissions.test.ts`, `src/shared/testing/jwtFixture.ts`, `src/authorization.http.test.ts`
- Modify: `src/shared/middleware/roleMiddleware.ts`, `src/shared/middleware/authMiddleware.ts`, `src/config/env.ts` (`AuthConfig.keycloak` thành bắt buộc), `src/shared/openapi/routeDefinition.ts` (`roles?: string[]` → `permission: Permission`), `src/modules/job-config/jobConfig.routes.ts`, `src/modules/secrets/secret.routes.ts`, `cicd/k8s/*` (đảm bảo ConfigMap có `OAUTH2_ISSUER_URI`/`KEYCLOAK_ISSUER_URI`)

**Interfaces:**
- Produces: `type Permission = (principal: { roles: string[] }) => boolean`; `CAN_READ`, `CAN_OPERATE`, `CAN_WRITE_CONFIG: Permission`; `requirePermission(permission: Permission): RequestHandler` thay `requireAnyRole`. `signToken(opts: { roles?: string[]; aud?: string; exp?: number; resourceRoles?: string[] }): Promise<string>` và `startJwksServer(): Promise<{ jwksUri: string; issuer: string; close(): Promise<void> }>` trong `jwtFixture.ts` (dùng `jose`).

- [ ] **Step 1: Write failing tests.** `permissions.test.ts`: `CAN_READ` đúng với `["JOB_VIEWER"]`, sai với `["scheduler_job_viewer"]` và `["TRADE_BOT_ADMIN"]`; `CAN_OPERATE` sai với chỉ `JOB_VIEWER`; `CAN_WRITE_CONFIG` chỉ đúng với `JOB_ADMIN`. `authorization.http.test.ts`: dựng `createApp` với service giả (Proxy trả `{}`/page rỗng) và JWKS cục bộ; duyệt **bảng route** của `jobConfigRouteGroup` và `secretRouteGroup` (và `serviceTargetRouteGroup` khi Task 6 xong, dùng `if` import động có sẵn) cho mỗi route: không token ⇒ 401; token `TRADE_BOT_ADMIN` ⇒ 403; role thấp nhất (`JOB_VIEWER`/`JOB_OPERATOR`/`JOB_ADMIN` theo quyền của route) ⇒ 2xx (kèm `Idempotency-Key` khi route cần). Thêm ca: chỉ `scheduler_job_admin` ⇒ 403; role chỉ nằm ở `resource_access` ⇒ 403; `aud` sai ⇒ 401; token hết hạn ⇒ 401; `loadConfig()` không có `KEYCLOAK_ISSUER_URI` ⇒ throw.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** `permissions.ts` (`anyRole` nội bộ, ba hằng quyền). Sửa `routeDefinition.ts` và hai file routes để mỗi route khai báo `permission` giữ nguyên mức bảo vệ cũ (viewer→`CAN_READ`, operator→`CAN_OPERATE`, admin→`CAN_WRITE_CONFIG`), xóa mảng `scheduler_job_*`. `roleMiddleware.ts`: `requirePermission` trả 401 khi không có `authContext`, 403 khi thiếu quyền, bỏ nhánh `none`/`static`. `authMiddleware.ts`: bỏ nhánh `authContext = none` khi thiếu verifier, role chỉ từ `realm_access.roles`. `loadConfig` throw khi thiếu issuer.
- [ ] **Step 4: Fix call sites** `grep -rn "requireAnyRole\|scheduler_job" src` phải trống; cập nhật `cicd/k8s` nếu thiếu biến issuer. Chạy `npm run typecheck && npm test`. Expected: PASS, không còn test cũ phụ thuộc `authContext none`.
- [ ] **Step 5: Add architecture test** trong `permissions.test.ts`: quét `src/**/*.ts` (trừ `permissions.ts` và test) không chứa `JOB_VIEWER|JOB_OPERATOR|JOB_ADMIN|scheduler_job`.
- [ ] **Step 6: Commit** `git commit -m "feat(auth): JOB_* permissions, realm roles only, fail-closed"`

---

### Task 3: Chính sách `baseUrl` và `path` (job-service, domain thuần)

**Files:**
- Create: `src/modules/service-target/baseUrlPolicy.ts`, `src/modules/service-target/pathPolicy.ts`, `src/modules/service-target/urlPolicies.test.ts`

**Interfaces:**
- Produces: `validateBaseUrl(input: string): { ok: true; value: string } | { ok: false; reason: string }` (value đã bỏ `/` cuối, hostname chữ thường); `validateServicePath(input: string): { ok: true; value: string } | { ok: false; reason: string }`; `joinServiceUrl(baseUrl: string, path: string): string`.

- [ ] **Step 1: Write failing tests** (tên mô tả hành vi) với các giá trị của Review Focus 1 và 2: chặn `http://127.1`, `http://2130706433`, `http://[::1]:8080`, `http://LOCALHOST`, `http://169.254.169.254`, `http://u:p@h`, `ftp://h`, `http://h?x=1`, `http://h#f`; chấp nhận `http://trade-bot-mcrs.dev.svc.cluster.local:8080/trade-bot-mcrs/` ⇒ `.../trade-bot-mcrs`; `validateServicePath` chặn `//evil.com`, `http://evil.com`, `/a/../b`, `/%2e%2e/x`, `/a\\b`, `a/b`, chuỗi có `\n`; chấp nhận `/v1/x?y=1`; `joinServiceUrl("http://h:8080/ctx", "/v1/x")` ⇒ `"http://h:8080/ctx/v1/x"`.
- [ ] **Step 2: Run** `node --import tsx --test src/modules/service-target/urlPolicies.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement** bằng `new URL()` (WHATWG chuẩn hóa `127.1`, số thập phân, IPv6), kiểm tra hostname sau chuẩn hóa; path: decode từng đoạn một lần để bắt `%2e%2e`.
- [ ] **Step 4: Run** lại. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(service-target): base URL and path policies"`

---

### Task 4: Domain, schema, repository, service CRUD (job-service)

**Files:**
- Create: `src/modules/service-target/serviceTarget.ts`, `serviceTarget.schemas.ts`, `serviceTargetRepository.ts`, `serviceTargetService.ts`, `serviceTargetService.test.ts`
- Modify: `src/config/env.ts` (`collectionNames.serviceTargets`), `src/modules/job-config/jobScheduler.ts` (thêm `SERVICE_CREATE|SERVICE_UPDATE|SERVICE_DELETE` vào `JOB_CONFIG_AUDIT_ACTIONS`), `src/modules/job-config/mongooseJobSchedulerRepository.ts` (audit enum + method dưới)

**Interfaces:**
- Produces: kiểu `ServiceTargetEntity`, `ServiceTargetPlain`, `ServiceTargetListFilter { page; size; keyword?; enabled? }`, `ServiceTargetOption { code; name; enabled }`, `ServiceCheckResult { ok: boolean; status?: number; latencyMs: number; error?: string }`. `upsertServiceTargetSchema`, `serviceTargetListQuerySchema` (zod, tái dùng cách phân trang của `jobScheduler.schemas.ts`). `ServiceTargetRepository(connection: Connection, collectionName: string)`: `findByCode(code)`, `list(filter): Promise<PageResponse<ServiceTargetPlain>>`, `options(): Promise<ServiceTargetOption[]>`, `create(entity)`, `update(code, patch)`, `remove(code)`. `JobSchedulerRepository.findJobCodesByServiceCode(serviceCode: string, limit: number): Promise<{ count: number; codes: string[] }>` (bỏ job `deletedAt != null`). `ServiceTargetService(repo, secretRepo: Pick<SecretRepository,"findByCode">, jobRepo: Pick<JobSchedulerRepository,"findJobCodesByServiceCode"|"createAuditLog">)`: `list`, `options`, `get`, `create(raw, actor)`, `update(code, raw, actor)`, `remove(code, actor)`.

- [ ] **Step 1: Write failing tests** (repository giả trong bộ nhớ): tạo trùng `code` ⇒ `HttpError 409`; `secretCode` không tồn tại ⇒ 400; `baseUrl` bị chặn ⇒ 400 (qua zod); `update` không đổi được `code`; `remove` khi còn job dùng ⇒ 409 kèm `count` và tối đa 5 mã job trong `details`; job soft-deleted không chặn xóa; response không chứa trường secret nào ngoài `secretCode`; mỗi create/update/remove ghi `createAuditLog` với action `SERVICE_*` và `jobCode = serviceCode`.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** theo mẫu `SecretRepository`/`SecretService` (Mongoose schema có `unique` `code`, `timestamps`); `validateBaseUrl` gọi trong `superRefine` của zod và lưu giá trị đã chuẩn hóa.
- [ ] **Step 4: Run** `npm run typecheck && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(service-target): entity, repository and CRUD service"`

---

### Task 5: Kiểm tra kết nối (job-service)

**Files:**
- Create: `src/modules/service-target/serviceCheck.ts`, `serviceCheck.test.ts`
- Modify: `src/modules/service-target/serviceTargetService.ts` (thêm `check`)

**Interfaces:**
- Consumes: `AuthHeaderResolverService.resolveHeaders(auth)` (đã có), `joinServiceUrl` (Task 3).
- Produces: `checkService(target: ServiceTargetPlain, deps: { resolveHeaders(auth): Promise<Record<string,string>>; request: typeof axios.request; now(): number }): Promise<ServiceCheckResult>`; `ServiceTargetService.check(code: string): Promise<ServiceCheckResult>` (404 nếu không có).

- [ ] **Step 1: Write failing tests** (`request` giả): 200 ⇒ `{ ok: true, status: 200, latencyMs }`; 503 ⇒ `ok:false, status:503`; 403 ⇒ `ok:false, status:403, error` có gợi ý thiếu role; gọi đúng `GET` tới `baseUrl+healthPath`, `timeout: 5000`, `maxRedirects: 0`, `validateStatus` không ném; 3xx ⇒ `ok:false` (không theo redirect); lỗi mạng/timeout ⇒ `ok:false, error` không có stack; `resolveHeaders` ném 503 (secret bị xóa) ⇒ `ok:false, error: "SECRET_UNAVAILABLE"`, không ném; kết quả **không có** trường `body`/`data`.
- [ ] **Step 2: Run** `node --import tsx --test src/modules/service-target/serviceCheck.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement** `checkService` thuần, bọc lỗi thành `ServiceCheckResult`; `check` trong service gọi với `axios.request` thật.
- [ ] **Step 4: Run** lại. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(service-target): connection check action"`

---

### Task 6: Routes, controller, swagger, wiring (job-service)

**Files:**
- Create: `src/modules/service-target/serviceTarget.controller.ts`, `serviceTarget.routes.ts` (xuất `serviceTargetRouteGroup`, `createServiceTargetRouter(service)`)
- Modify: `src/app.ts`, `server.ts` (dựng `ServiceTargetRepository` + service, truyền vào `createApp`), `src/shared/openapi/swagger.routes.ts` (schema `ServiceTargetUpsertRequest`, `ServiceTargetResponse`, `ServiceTargetPageResponse`, `ServiceTargetOptionsResponse`, `ServiceCheckResponse`)

**Interfaces:**
- Produces (đường dẫn gốc `/v1/admin/service-targets`, đăng ký **sau** `createAuthMiddleware`): `GET /` (`CAN_READ`, trả `PageResponse` như `listJobConfigs`), `GET /options` (`CAN_READ`, `{ options: ServiceTargetOption[] }`), `GET /:code` (`CAN_READ`, `{ serviceTarget }`), `POST /` (`CAN_WRITE_CONFIG`, 201), `PUT /:code` (`CAN_WRITE_CONFIG`), `DELETE /:code` (`CAN_WRITE_CONFIG`), `POST /:code/actions/check` (`CAN_OPERATE`, trả `ServiceCheckResult`). `/options` phải khai báo trước `/:code`.

- [ ] **Step 1: Write failing tests**: trong `authorization.http.test.ts` bật phần bảng route cho `serviceTargetRouteGroup` (Task 2); thêm `serviceTarget.routes.test.ts`: `GET /options` không bị bắt bởi `/:code`; `POST` hợp lệ ⇒ 201 và body có `serviceTarget`; `DELETE` khi service giả ném 409 ⇒ Problem Details 409; lỗi zod ⇒ 400.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** controller theo khuôn `JobConfigController` (`getActor`, `requireParam`), routes theo khuôn `jobConfig.routes.ts`, đăng ký trong `app.ts` cạnh `/v1/admin/secrets`, wiring trong `server.ts`.
- [ ] **Step 4: Run** `npm run typecheck && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(service-target): admin API and wiring"`

---

### Task 7: Job kiểu `SERVICE` (schema, lưu trữ, validate)

**Files:**
- Modify: `src/modules/job-config/jobScheduler.ts`, `jobScheduler.schemas.ts`, `mongooseJobSchedulerRepository.ts` (TargetSchema), `jobConfigService.ts`, `src/shared/utils/jobSchedulerMask.ts`, `src/shared/openapi/swagger.routes.ts` (`JobConfigUpsertRequest`)
- Test: `src/modules/job-config/jobScheduler.schemas.test.ts`, `jobConfigService.test.ts`

**Interfaces:**
- Produces: `type JobTarget = UrlJobTarget | ServiceJobTarget` (`UrlJobTarget.kind?: "URL"` giữ trường cũ; `ServiceJobTarget { kind: "SERVICE"; serviceCode: string; path: string; method: HttpMethod; headers: Record<string,string>; body?: unknown; timeoutMs?: number; injectJobContext?: boolean }`); `isServiceTarget(t: JobTarget): t is ServiceJobTarget`. `JobConfigService` nhận thêm tham số tùy chọn `serviceTargets?: { exists(code: string): Promise<boolean> }`.

- [ ] **Step 1: Write failing tests**: bản ghi không có `kind` parse thành `URL` và giữ nguyên `url`; `SERVICE` thiếu `serviceCode`/`path` ⇒ lỗi; `SERVICE` mang `url` ⇒ bị loại hoặc lỗi (chọn lỗi); `path` xấu ⇒ lỗi (dùng `validateServicePath`); `auth` của job `SERVICE` được lưu `{type:"NONE"}` dù client gửi gì; `createJobConfig` với `serviceCode` không tồn tại ⇒ 400; `updateJobConfig` tương tự; job `URL` không gọi `exists`; mask không làm hỏng job `SERVICE`.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement**: zod `discriminatedUnion` trên `kind` với `preprocess` gán `"URL"` khi thiếu; Mongoose `TargetSchema` thêm `kind` (default `URL`), `serviceCode`, `path` và bỏ `required` của `url` cho `SERVICE`.
- [ ] **Step 4: Fix compile errors** ở mọi chỗ dùng `config.target.url` bằng `isServiceTarget`; `npm run typecheck && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(job-config): SERVICE target kind"`

---

### Task 8: Phân giải và chạy job `SERVICE`

**Files:**
- Create: `src/modules/job-execution/serviceTargetResolver.ts`, `serviceTargetResolver.test.ts`
- Modify: `src/modules/job-execution/jobExecutionService.ts`, `jobExecutionService.test.ts`, `server.ts` (truyền resolver vào `JobExecutionService`)

**Interfaces:**
- Consumes: `ServiceTargetRepository.findByCode`, `joinServiceUrl`.
- Produces: `class ServiceTargetResolver { constructor(repo: Pick<ServiceTargetRepository,"findByCode">); resolve(target: JobTarget, jobAuth: JobAuthConfig): Promise<ResolvedTarget> }`, `ResolvedTarget { method: HttpMethod; url: string; headers: Record<string,string>; body?: unknown; timeoutMs: number; auth: JobAuthConfig }`, `class ServiceTargetUnavailableError extends Error { readonly reason: "SERVICE_NOT_FOUND" | "SERVICE_DISABLED" }`.

- [ ] **Step 1: Write failing tests.** Resolver: `URL` trả đúng target cũ và `jobAuth`; `SERVICE` ghép `baseUrl+path`, gộp header đúng thứ tự ưu tiên, timeout ưu tiên job rồi service, `auth` lấy từ service; thiếu ⇒ `SERVICE_NOT_FOUND`; tắt ⇒ `SERVICE_DISABLED`. `JobExecutionService` (mock `axios.request` như test hiện có): `SERVICE` ⇒ request tới URL ghép, `maxRedirects: 0`, header ngữ cảnh job vẫn được chèn khi `injectJobContext`; run lưu `request.url` đã ghép và không lưu giá trị secret; `SERVICE_DISABLED` ⇒ run `SKIPPED` với `error.code === "SERVICE_DISABLED"`, không gọi axios, không retry; `SERVICE_NOT_FOUND` ⇒ `FAILED` mã `SERVICE_NOT_FOUND`; đổi `baseUrl` giữa hai lần chạy ⇒ lần sau dùng URL mới; mọi test cũ của job `URL` vẫn pass.
- [ ] **Step 2: Run** `npm test`. Expected: FAIL.
- [ ] **Step 3: Implement** resolver; trong `JobExecutionService` gọi resolver trước nhánh claim/skip, thay chỗ dùng `config.target.*` và `config.auth` bằng `ResolvedTarget`; `SERVICE_DISABLED` đi theo đường `SKIPPED` hiện có. Không viết lại luồng retry (thuộc bước 2).
- [ ] **Step 4: Run** `npm run typecheck && npm test`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(job-execution): resolve SERVICE targets at run time"`

---

### Task 9: Web nền tảng: role, menu, route, API service (repo `dev-tool-web`)

**Files:**
- Create: `src/app/features/job-scheduler/{job-scheduler.module.ts,job-scheduler.routes.ts,job-scheduler.constants.ts,models/service-target.model.ts,models/service-target.mapper.ts,api/service-targets-api.service.ts}`, `src/app/core/i18n/features/job-scheduler.i18n.json`, spec đi kèm (`*.spec.ts`)
- Modify: `src/app/core/auth/permission.service.ts` (+ spec), `src/app/features/app-feature.module.ts`, `src/app/app-shell/navigation/config/app-modules.config.ts` (+ `menu.config.spec.ts`)

**Interfaces:**
- Produces: `AppRole` đổi `'JOB_SCHEDULER_VIEWER'|'JOB_SCHEDULER_OPERATOR'|'JOB_SCHEDULER_ADMIN'` thành `'JOB_VIEWER'|'JOB_OPERATOR'|'JOB_ADMIN'` (ánh xạ sang quyền `JOB_SCHEDULER_READ` / `+RUN` / `+WRITE`, giữ tên quyền); thay trong `APP_ROLE_PERMISSIONS` và `DEVELOPER_GROUP_ROLES`; không còn role `JOB_SCHEDULER_*`. Route lazy `job-scheduler` (`/job-scheduler/services`, quyền `JOB_SCHEDULER_READ`). Models `ServiceTargetRow { code; name; baseUrl; authType: 'NONE'|'SECRET_REF'; secretCode?: string; enabled: boolean; jobCount?: number }`, `ServiceTargetInput`, `ServiceCheckResult { ok; status?; latencyMs; error? }`. `ServiceTargetsApiService`: `search(c: { page; size; keyword?; enabled? }): Observable<Page<ServiceTargetRow>>`, `get(code)`, `create(input)`, `update(code, input)`, `remove(code)`, `check(code): Observable<ServiceCheckResult>`, `options(): Observable<{ code; name; enabled }[]>`; base URL `environment.apiUrl.jobSchedulerAdminUrl + '/service-targets'`.

- [ ] **Step 1: Write failing specs**: `permission.service.spec`: người có `JOB_VIEWER` có `JOB_SCHEDULER_READ` mà không có `JOB_SCHEDULER_WRITE`; `JOB_ADMIN` có cả ba; người chỉ có role cũ `JOB_SCHEDULER_ADMIN` không có quyền nào (đã gỡ). `service-targets-api.service.spec`: mỗi method gọi đúng URL/method/params (dùng `HttpTestingController`), response bọc `BaseResponse` được `unwrapData`; mapper xử lý thiếu trường. `menu.config.spec`: module `jobScheduler` có mục `Danh mục service` với `permissions: ['JOB_SCHEDULER_READ']`. i18n spec theo mẫu `trade-bot.i18n.spec.ts`.
- [ ] **Step 2: Run** `npx ng test --include='**/job-scheduler/**' --watch=false` (và spec permission/menu). Expected: FAIL.
- [ ] **Step 3: Implement** theo khuôn `trade-bot` (module, routes `guarded(...)` với `permissionGuard`, mapper viết tay, api service `providedIn: 'root'`); đăng ký `job-scheduler` trong `FEATURE_ROUTES` và `APP_MODULES`; i18n key tiền tố `jobScheduler.`.
- [ ] **Step 4: Run** các spec trên. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(job-scheduler): feature skeleton, roles and API service"`

---

### Task 10: Web trang Danh mục service

**Files:**
- Create: `src/app/features/job-scheduler/pages/service-targets/{service-targets.page.ts,.html,.css,.vm.ts,.page.spec.ts,.vm.spec.ts}`, `stores/service-targets.store.ts` (+ spec)
- Modify: `job-scheduler.module.ts`, `core/i18n/features/job-scheduler.i18n.json`

**Interfaces:**
- Consumes: `ServiceTargetsApiService` (Task 9); `TableConfig<T>`, `app-page-shell`, `app-filter-panel`, `app-table`, `app-confirm-dialog` (xem `shared/ui`).
- Produces: `ServiceTargetsStore` (signals `rows`, `page`, `loading`; `load(criteria)`, `check(code)`, `remove(code)`; giữ kết quả kiểm tra theo `code` trong phiên), `buildServiceTargetsTableConfig(): TableConfig<ServiceTargetRow>`, `criteriaFromQuery(q: ParamMap)`.

- [ ] **Step 1: Write failing specs**: `vm.spec`: `criteriaFromQuery` đọc `keyword/enabled/page/size`, mặc định `page=0,size=10`; cấu hình bảng có cột service, base URL, xác thực, trạng thái, kết nối, thao tác. `store.spec`: `check` lưu `ok/403` theo `code` và không đổi `rows`; `remove` lỗi 409 hiện thông báo kèm số job (không xóa khỏi `rows`). `page.spec`: render 3 thẻ KPI từ số liệu bảng; nút Thêm/Sửa/Xóa ẩn khi không có `JOB_SCHEDULER_WRITE`; nút Kiểm tra ẩn khi thiếu `JOB_SCHEDULER_RUN`; bấm Xóa mở confirm dialog.
- [ ] **Step 2: Run** `npx ng test --include='**/service-targets/**' --watch=false`. Expected: FAIL.
- [ ] **Step 3: Implement** theo mockup `Services.dc.html` (bố cục như `instruments.page` của trade-bot); chỉ dùng shared `app-*`, token `--app-*`, mọi chuỗi qua i18n, responsive mobile-first. Chạy skill UI/UX Pro Max và Taste trước khi viết giao diện.
- [ ] **Step 4: Run** các spec trên. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "feat(job-scheduler): service targets list page"`

---

### Task 11: Web drawer tạo/sửa service

**Files:**
- Create: `src/app/features/job-scheduler/pages/service-targets/dialogs/service-target-drawer.component.{ts,html,css}` + `.spec.ts`, `service-target.form.ts` (+ spec)
- Modify: `service-targets.page.{ts,html}`, `job-scheduler.module.ts`, i18n

**Interfaces:**
- Consumes: `app-drawer`, `app-button`, secrets options (`GET {jobSchedulerAdminUrl}/secrets/options` thêm `SecretsApiService.options()`).
- Produces: `buildServiceTargetForm(initial?: ServiceTargetRow): FormGroup` và `toServiceTargetInput(value): ServiceTargetInput`; component `ServiceTargetDrawerComponent` với `@Input() code: string | null`, `@Output() saved`, `@Output() closed`.

- [ ] **Step 1: Write failing specs**: form: `code` sai regex hoặc rỗng ⇒ invalid; `baseUrl` không phải http(s) ⇒ invalid; `timeout` ngoài 1000–300000 ⇒ invalid; `auth=SECRET_REF` mà thiếu secret ⇒ invalid; ở chế độ sửa, ô `code` bị khóa; `toServiceTargetInput` bỏ khoảng trắng và `/` cuối của `baseUrl`. Drawer: Lưu gọi `create` khi tạo, `update(code)` khi sửa; lỗi 400/409 từ server hiển thị trên form; nút "Kiểm tra kết nối" gọi `check` và hiện kết quả trong drawer.
- [ ] **Step 2: Run** `npx ng test --include='**/service-target*' --watch=false`. Expected: FAIL.
- [ ] **Step 3: Implement** theo mockup (các trường: code, tên, mô tả, base URL kèm gợi ý, xác thực + secret, timeout, health path, header mặc định, bật/tắt); ghi chú gợi ý chặn địa chỉ lấy từ i18n.
- [ ] **Step 4: Run** toàn bộ `npm run test` và `npm run lint && npm run build`. Expected: pass, không cảnh báo lint.
- [ ] **Step 5: Commit** `git commit -m "feat(job-scheduler): service target drawer"`

---

### Task 12: Tài liệu và kiểm tra cuối

**Files:**
- Modify: `job-service/README.md` và `CLAUDE.md` (mô tả danh mục service, biến `SERVICE_TARGET_COLLECTION`, `KEYCLOAK_ISSUER_URI` bắt buộc), `dev-tool-project/docs/api-contracts/v1-breaking-change-matrix.md` (role mới `JOB_*`, hàng `service-targets`)

- [ ] **Step 1: Update docs** như trên; ghi quy trình chuyển role cũ (5 bước, mục 7.4 của spec) vào README job-service.
- [ ] **Step 2: Verify** `job-service`: `npm run typecheck && npm test`; `dev-tool-web`: `npm run test && npm run lint && npm run build`; `server-install`: `node platform/110-keycloak/realm/verify-job-service.mjs`. Expected: tất cả pass.
- [ ] **Step 3: Đối chiếu checklist review** mục 12 của `be-code-structure-rules.md`, mục 14 của `be-keycloak-authorization-rules.md` và `fe-code-structure-rules.md`; ghi kết quả từng mục vào mô tả PR.
- [ ] **Step 4: Commit** từng repo `git commit -m "docs: service catalog and JOB_* roles"`

---

## Self-review

- Spec coverage: mục 4 (mô hình, Task 4/7), 5 (chạy, Task 8), 6 (API, Task 6), 7.1 (Task 1), 7.2–7.3 (Task 2), 7.4 (Task 12 + README), 7.5 (Task 3/5), 8 (Task 9–11), 10 (test trong từng task). Việc đưa người dùng vào group Keycloak và gỡ role cũ là thao tác vận hành, không phải code (ghi ở Task 12).
- Rủi ro đã biết: `dev-tool-web` client không nằm trong `server-install`, audience mapper làm thủ công (Task 1); web đã có tên role `JOB_SCHEDULER_*`; Task 9 thay hẳn bằng `JOB_*` (không để song song).
