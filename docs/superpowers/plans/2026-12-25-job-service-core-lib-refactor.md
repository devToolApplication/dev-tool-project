# job-service sang core-lib Node.js: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** job-service chạy trên `develop-tool-nodejs-core-lib` và đúng chuẩn team, bỏ quant-backtest, các bên gọi được sửa theo.

**Architecture:** Viết lại trong `src/` mới theo `modules/{secret,service-target,job-config,job-run}/{api,application,domain,infrastructure}` + `integrations/` + `common/`; code cũ chuyển vào `legacy/` để đối chiếu, xóa ở Task B7. Core-lib phát hành 1.5.0 trước. Dữ liệu được chuyển đổi bằng script trong một khung bảo trì.

**Tech Stack:** Node 24, TypeScript 5 strict NodeNext, Express 5, Zod 4, MongoDB driver 7, Agenda 6, Redis 5, core-* 1.5.0, `node:test` + `tsx`, `mongodb-memory-server` (test).

**Spec:** `docs/superpowers/specs/2026-12-25-job-service-core-lib-refactor-design.md` (đọc cùng plan). Chuẩn: `docs/standards/rules/{backend-nodejs-coding-rules,be-keycloak-authorization-rules,deployment-k8s-rules}.md`.

## Global Constraints

- Repo và đường dẫn: core-lib = `develop-tool-nodejs-core-lib`, job-service = `job-service`, web = `dev-tool-web`, infra = `server-install`. Đường dẫn trong task tính từ gốc repo đó.
- Nhánh: `feature/20261225_job_service_core_lib` ở từng repo, không commit lên `main`/`master`. Phiên cloud hiện chỉ được push `claude/kind-bohr-ndfk3o` của `dev-tool-project`; push repo khác phải được người dùng cho phép trước.
- `"engines": {"node": "24.x"}`; mọi package core cùng một version `1.5.0`; commit lockfile; token GitHub Packages không commit.
- Cổng `8080` (API), `8081` (management). `CONTEXT_PATH=/job-service`.
- Phân trang: `page=0`, `size=10`, tối đa `100`, `sort=createdAt,desc`; trả `PageResponse.from`.
- Thành công HTTP 200 (kể cả tạo mới); xóa secret và service trả 204.
- Role: `JOB_VIEWER ⊂ JOB_OPERATOR ⊂ JOB_ADMIN`; `OAUTH2_AUDIENCE=job-service`; `OAUTH2_FORWARDED_IDENTITY=false`; `CORS_ALLOWED_ORIGINS=https://devtool.169.58.153.62.nip.io`; `LOG_HTTP_BODY=false`; `LOG_LEVEL=info`.
- Audit Mongo: `created_at, updated_at, created_by, updated_by` (chuỗi userId) qua `AuditFields`; không có người dùng thì `service-account-job-service`.
- Giữ nguyên: tên collection `job_configs, job_runs, job_config_audit_logs, service_targets, secrets, agenda_jobs`; tên job Agenda `CALL_EXTERNAL_API_JOB` và `data {configId, triggerType, runId}`; định dạng secret `v1.<iv b64>.<cipher+tag b64>` AES-256-GCM; header `X-Job-Run-Id`, `X-Correlation-Id`, `Idempotency-Key: job-run:<runId>`.
- Secret trong response là `"***"`; request gửi `"***"` nghĩa là giữ giá trị cũ. Không log secret.
- Giới hạn rule: file ≤ 400 dòng, function ≤ 40, ≤ 4 tham số, ≤ 7 dependency, lồng ≤ 3; không `any`; không `JSON.parse` trong `modules/`; không `response.json(` trong controller.
- TDD: test đỏ trước. Mỗi endpoint có ca 401 `COMMON_401`, 403 `COMMON_403`, 2xx.
- Tên biến khóa mã hóa là `JOB_SECRET_ENCRYPTION_KEY` (chuẩn 9.5 bắt buộc tiền tố; khác tên trong spec mục 7).
- Đổi tên biến (cũ → mới): `APP_MODE→JOB_APP_MODE`, `SCHEDULER_ENABLED→JOB_SCHEDULER_ENABLED`, `REDIS_ENABLED→JOB_PROGRESS_ENABLED`, `REALTIME_PROGRESS_CHANNEL→JOB_PROGRESS_CHANNEL`, `MONGODB_DATABASE→MONGODB_DB`, `LOG_ELASTIC_BASE_URL→LOG_ELASTIC_URL`, `PORT→SERVER_PORT`, `BASE_PATH→CONTEXT_PATH`, `APPLICATION_NAME→APP_NAME`.
- Router nhận từ `application.createRouter()` (như `novel-reader-service`) để OpenAPI theo được mount: mọi `createXxxRouter(router, controller)`.
- `API_TOKEN` và secret/ingress quant trên cluster **chỉ xóa ở Task C5**, sau khi bản mới ổn định: pod cũ cần chúng khi rollback.

## Review Focus

1. Document do Mongoose ghi thiếu field (không có `headers`/`body`/`retry`/`timeout`/`target.kind`): đọc ra đủ default, job vẫn chạy. Test: Task B5.
2. Update job hoặc service gửi lại header đã che `"***"`: giữ giá trị đang lưu, không ghi `"***"` vào DB. Test: Task B4, B5.
3. Target trả body không phải JSON hoặc lớn hơn 16 MiB: body chữ thì run `SUCCESS` lưu chuỗi; quá cỡ thì run `FAILED` có message, không kẹt `RUNNING`. Test: Task B6.
4. Hai request cùng `Idempotency-Key` đến đồng thời: chỉ một run/job được tạo, request kia nhận `JOB_07`. Test: Task B5.
5. Script chuyển đổi chạy lần hai, hoặc gặp secret không khóa nào giải được: lần hai không đổi gì; secret lỗi được báo, giữ nguyên, exit code khác 0. Test: Task B8.

---

## Phần A: core-lib (phát hành trước)

### Task A1: core-client cho phép caller đặt Authorization và nhận response lỗi

**Package:** `packages/core-client/src`

**Files:**
- Modify: `config/ClientProperties.ts`, `http/HttpClient.ts`, `ApiClient.ts`, `README` của package nếu có
- Test: `packages/core-client/test/HttpClient.test.ts`, `ApiClient.test.ts`, `ClientProperties.test.ts`

**Interfaces:**
- Produces: `ApiClientOptions` thêm `allowCallerAuthorization?: boolean`, `returnErrorResponses?: boolean`; `ClientProperties` thêm hai field cùng tên. `allowCallerAuthorization` chỉ hợp lệ khi `mode: "NONE"` (ngược lại `TypeError`). `connectTimeoutMs` tối đa `300000`.

- [ ] **Step 1: Viết test đỏ**

```ts
test("keeps the caller's Authorization only when allowed and mode is NONE", ...)
  // fetcher ghi headers; allowCallerAuthorization:true, headers {Authorization:"Bearer x", userid:"u"} 
  // -> assert.equal(sent.get("authorization"), "Bearer x"); assert.equal(sent.get("userid"), null)
test("still strips Authorization by default", ...)   // assert.equal(sent.get("authorization"), null)
test("rejects allowCallerAuthorization with client credentials", ...)  // assert.throws(..., /allowCallerAuthorization/)
test("returnErrorResponses resolves 302, 404 and 500 with status and body", ...)
  // for status of [302,404,500]: assert.equal(result.status, status); assert.equal(result.body, "boom")
test("accepts a 300000 ms timeout", ...)             // assert.doesNotThrow(() => createApiClient({baseUrl, auth:"NONE", timeoutMs: 300_000}))
```

- [ ] **Step 2:** `npm test --workspace @devtoolapplication/core-client` → FAIL ở 5 test mới.
- [ ] **Step 3:** `baseHeaders(request, keepAuthorization: boolean)`; `request()` bỏ `assertAccepted` khi `returnErrorResponses`; lỗi mạng/timeout vẫn ném `ExternalServiceException` với `cause`.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** Commit `feat(core-client): caller authorization and error responses for NONE mode`.

### Task A2: CORS cho `Idempotency-Key` và version 1.5.0

**Package:** `packages/core-web/src/filter`, mọi `packages/*/package.json`

**Files:** Modify `packages/core-web/src/filter/CorsFilter.ts`, `package-lock.json`; Test `packages/core-web/test/CorsFilter.test.ts`

- [ ] **Step 1:** Test `preflight allows idempotency-key by default`: OPTIONS với `access-control-request-headers: authorization,idempotency-key` → `assert.match(allowHeaders, /idempotency-key/)`. Chạy → FAIL.
- [ ] **Step 2:** Thêm `"idempotency-key"` vào `DEFAULT_HEADERS`; nâng mọi package và dependency nội bộ lên `1.5.0`.
- [ ] **Step 3:** `npm run ci` → PASS. Commit `feat: release core 1.5.0`.
- [ ] **Step 4 (cần người dùng):** merge vào nhánh chính và chạy workflow `Publish core packages` (`workflow_dispatch`). Xác nhận `npm view @devtoolapplication/core-client@1.5.0 version` in `1.5.0`. Phần B bắt đầu cài package sau bước này.

---

## Phần B: job-service

### Task B1: Khung dự án và fixture dữ liệu cũ

**Package:** gốc repo, `test/fixtures`

**Files:**
- Move: `src/` → `legacy/src/`, `server.ts` → `legacy/server.ts` (`git mv`)
- Create: `.npmrc` (`@devtoolapplication:registry=https://npm.pkg.github.com`), `tsconfig.build.json`, `eslint.config.js`, `.dependency-cruiser.cjs` (copy từ `novel-reader-service`, thêm rule §14.2), `test/support/mongo.ts`, `test/fixtures/legacy-documents.json` (script sinh chỉ dùng một lần, không commit)
- Modify: `package.json` (scripts `dev,start,build,typecheck,test,lint,arch:check` như `novel-reader-service`; bỏ `axios, mongoose, jose, cors, swagger-ui-express, dotenv`; thêm core 1.5.0, `mongodb-memory-server`; giữ `helmet`), `tsconfig.json`

**Interfaces:**
- Produces: `startTestMongo(): Promise<{ db: Db; stop(): Promise<void> }>` trong `test/support/mongo.ts`; fixture có key `jobConfigs, jobRuns, auditLogs, serviceTargets, secrets`, mỗi document đúng như Mongoose ghi.

- [ ] **Step 1:** `npm install` thêm `mongodb-memory-server` (giữ nguyên mongoose ở bước này). Viết `generate-legacy.ts` dùng repository Mongoose hiện tại ghi: một job `URL` tối giản (chỉ field bắt buộc, `headers: {}`), một job `SERVICE` có `injectJobContext`, một job `quant-backtest-run-x`, một job đã soft delete (có `deletedBy`), một run `SUCCESS`, một audit log (`actor` dạng object), một service target, hai secret `PLAINTEXT` và `KEYCLOAK_CLIENT_CREDENTIALS` (`scope: ""`) mã hóa bằng khóa `Buffer.alloc(32,7)`. Job `auth.type=KEYCLOAK_CLIENT_CREDENTIALS` chèn bằng driver thô vì enum Mongoose chỉ nhận `NONE|SECRET_REF`.
- [ ] **Step 2:** Chạy generator **một lần**, lưu EJSON đủ 5 key và key `indexes` (từ `getIndexes()`). Rồi xóa `generate-legacy.ts`: chỉ commit file JSON.
- [ ] **Step 3:** `git mv` code sang `legacy/`, loại `legacy` khỏi tsconfig/test/lint; đổi dependency theo danh sách trên. Tạo `src/app.ts` rỗng (`export {};`) để `tsc` không báo "no inputs". `npm run typecheck` → PASS.
- [ ] **Step 4:** Commit `chore: scaffold core-lib layout and capture legacy fixtures`.

### Task B2: common và integrations

**Package:** `src/common/{error,security,config,port,util}`, `src/integrations/{target-http,crypto,keycloak,redis}`

**Files (Create):** `common/error/JobServiceErrorCode.ts`, `common/security/Permissions.ts`, `common/config/{JobProperties.ts,Collections.ts}`, `common/port/{TargetHttpClient,AuthHeaderProvider,OutboundAuth,ServiceCatalog,JobScheduler,AuditRecorder,JobUsageQuery,IdempotencyStore}.ts`, `common/util/SensitiveHeaders.ts`, `integrations/target-http/CoreTargetHttpClient.ts`, `integrations/crypto/AesGcmSecretCipher.ts`, `integrations/keycloak/KeycloakClientTokenProvider.ts`, `integrations/redis/RedisJobProgressPublisher.ts`, `modules/job-run/domain/model/JobProgressPublisher.ts` (port mà adapter Redis implements: `publish(event): Promise<void>`, không ném); mỗi file có `.test.ts` cạnh nếu có logic.

**Interfaces (Produces):**

```ts
// JobServiceErrorCode: {code, message, status} (ErrorCode của core bắt buộc message)
SERVICE_NOT_FOUND JOB_01 400 · SERVICE_IN_USE JOB_02 409 · SECRET_NOT_FOUND JOB_03 400
IDEMPOTENCY_KEY_REQUIRED JOB_04 400 · IDEMPOTENCY_KEY_REUSED JOB_05 409
SCHEDULER_UNAVAILABLE JOB_06 503 · IDEMPOTENCY_IN_PROGRESS JOB_07 409
// Permissions
CAN_READ = anyRole(VIEWER, OPERATOR, ADMIN); CAN_OPERATE = anyRole(OPERATOR, ADMIN); CAN_WRITE_CONFIG = anyRole(ADMIN)
type OutboundAuth = { type: "NONE" } | { type: "SECRET_REF"; secretCode: string };
interface AuthHeaderProvider { resolveHeaders(auth: OutboundAuth): Promise<Record<string,string>> }
type TargetRequest = { method: HttpMethod; url: string; headers: Record<string,string>; body?: unknown; timeoutMs: number; followRedirects: boolean };
type TargetResponse = { status: number; body: unknown };
interface TargetHttpClient { send(request: TargetRequest): Promise<TargetResponse> }   // mọi status đều resolve
class TargetRequestError extends Error { kind: "NETWORK" | "TIMEOUT" | "TOO_LARGE"; code?: string }   // send chỉ ném loại này
type CatalogService = { code; name; baseUrl; defaultTimeoutMs; defaultHeaders; auth: OutboundAuth; enabled };
interface ServiceCatalog { findByCode(code: string): Promise<CatalogService | undefined> }
interface JobScheduler { sync(job: {id, cron, timezone, enabled, deleted: boolean}): Promise<void>; cancel(configId: string): Promise<void>; enqueue(configId: string, runId: string): Promise<void> }
interface AuditRecorder { record(entry: {jobCode, action, actor: string, before?: unknown, after?: unknown}): Promise<void> }
interface JobUsageQuery { findJobCodesByServiceCode(serviceCode: string, limit: number): Promise<{count: number; codes: string[]}> }
type Reservation = { state: "NEW" } | { state: "IN_PROGRESS" } | { state: "DONE"; body: unknown } | { state: "MISMATCH" };
interface IdempotencyStore { reserve(key: string, fingerprint: string): Promise<Reservation>; complete(key: string, body: unknown): Promise<void>; release(key: string): Promise<void> }
isSensitiveHeaderName(name): boolean; maskSensitiveHeaders(headers, extraNames?): Record<string,string>; restoreMaskedHeaders(next, previous): Record<string,string>
class AesGcmSecretCipher { constructor(keyBase64: string); encrypt(plain): string; decrypt(cipher): string }
class KeycloakClientTokenProvider { getToken(input: {baseUrl, realm, clientId, clientSecret, scope?}): Promise<string> }
```

`JobProperties` (Zod, fail-fast): `JOB_APP_MODE` (`api|worker|all`, mặc định `all`), `JOB_SCHEDULER_ENABLED` (mặc định `false`), `JOB_SCHEDULER_PROCESS_EVERY` (`30 seconds`), `JOB_SCHEDULER_MAX_CONCURRENCY` (10), `JOB_SCHEDULER_DEFAULT_CONCURRENCY` (5), `JOB_SCHEDULER_LOCK_LIFETIME_MS` (300000), `JOB_DEFAULT_TIMEZONE` (`Asia/Ho_Chi_Minh`), `JOB_PROGRESS_ENABLED` (`true`), `JOB_PROGRESS_CHANNEL` (`trade-bot:realtime:progress`), `REDIS_URL`, `JOB_SECRET_ENCRYPTION_KEY` (bắt buộc, base64 32 byte).

- [ ] **Step 1: Test đỏ** (đại diện)

```ts
test("missing JOB_SECRET_ENCRYPTION_KEY fails with the variable name")
test("decrypts a ciphertext written by the legacy crypto module")        // lấy từ fixture, khóa Buffer.alloc(32,7)
test("GET and HEAD never send a body")                                   // fetcher giả: init.body === undefined
test("a string body is sent as-is, an object body as application/json")
test("redirects are not followed when any sensitive header is present")  // init.redirect === "manual"
test("non-JSON response body is returned as text")
test("a new token provider is used after the client secret changes")      // khóa cache gồm sha256(secret)
test("restoreMaskedHeaders keeps the stored value for ***")
// các test adapter dùng CoreTargetHttpClient thật với fetcher giả
test("an oversized response throws TargetRequestError TOO_LARGE")
test("connection refused is NETWORK with the node error code; slow response is TIMEOUT within timeoutMs in total")
test("a caller Content-Type is kept; x-www-form-urlencoded object is form encoded")
test("an empty object body is not sent")
test("keycloak scope \"\" is not sent")
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** `CoreTargetHttpClient.send`: `createApiClient({ baseUrl: url.origin, auth: "NONE", allowCallerAuthorization: true, returnErrorResponses: true, followRedirects, timeoutMs, maxResponseBytes: 16 * 1024 * 1024, retry: { maxAttempts: 1, baseDelayMs: 0, maxDelayMs: 0 } })`, `path = url.pathname + url.search`; body parse bằng `JsonCodec.tryParse`, thất bại thì giữ chuỗi. Constructor nhận `fetcher?` cho test.
  - Body: `GET/HEAD`, `undefined` hoặc `{}` → không gửi (Mongoose `minimize` đang bỏ `{}`). Không có Content-Type → object dùng `json`; `application/x-www-form-urlencoded` → `form`; loại khác → `body` là chuỗi đã serialize. Không dùng `json` khi job đã đặt Content-Type vì core ghi đè header.
  - Lỗi: core bọc mọi lỗi (cả `RangeError` quá cỡ) thành `ExternalServiceException`; mở `cause` để phân loại `TargetRequestError`.
  - Truyền `signal: AbortSignal.timeout(timeoutMs)` vì core tính timeout kết nối và đọc riêng (tổng có thể gấp đôi).
  - `KeycloakClientTokenProvider`: scope rỗng → `undefined`. Khác bản cũ: `expires_in` bắt buộc, client secret gửi trong form thay cho Basic auth (ghi trong PR).
- [ ] **Step 4:** `npm test`, `npm run typecheck` → PASS. Commit `feat: common ports and integration adapters`.

### Task B3: module `secret`

**Package:** `src/modules/secret/{api,api/request,api/response,application,application/command,domain/model,domain/type,infrastructure/persistence}`

**Files (Create):** `domain/type/SecretType.ts`, `domain/model/{Secret,SecretCipher}.ts`, `infrastructure/persistence/{SecretEntity,SecretRepository,SecretRepositoryImpl}.ts`, `application/{SecretQueryService,SecretCommandService,SecretAuthHeaderService}.ts`, `api/{SecretController,SecretRoutes}.ts`, `api/request/{CreateSecretRequest,UpdateSecretRequest,SearchSecretRequest}.ts`, `api/response/{SecretResponse,SecretOptionResponse}.ts`, test cạnh từng service và `api/SecretRoutes.test.ts`

**Interfaces:**
- Consumes: `AuthHeaderProvider`, `AuditFields`, `AesGcmSecretCipher`, `KeycloakClientTokenProvider`, `Permissions`.
- Produces: `class SecretAuthHeaderService implements AuthHeaderProvider`; `SecretQueryService.existsByCode(code): Promise<boolean>`; `createSecretRouter(router: Router, controller: SecretController): Router`.

- [ ] **Step 1: Test đỏ**

```ts
// service
test("create encrypts the value and never returns ciphertext")          // response.data.value === "***"; DB bắt đầu bằng "v1."
test("update with *** keeps the stored ciphertext")
test("create with *** is rejected with COMMON_400")
test("missing secret is NotFoundException, duplicate is ConflictException")
test("PLAINTEXT resolves Authorization Bearer and x-service-token")
test("KEYCLOAK_CLIENT_CREDENTIALS resolves headerName with headerPrefix")
test("reads the Mongoose-written fixture secrets")
// HTTP (jwtWithRoles): GET /, GET /options, GET /:code -> CAN_READ; POST /, PUT /:code, DELETE /:code -> CAN_WRITE_CONFIG
test("POST returns 200 and DELETE returns 204 with no body")
test("GET / returns PageResponse with size 10 and rejects sort=data,asc")   // sort cho phép: createdAt, code, name, type
test("GET /options returns data as an array")
```

- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt theo interface; index `{code:1}` unique tạo trong `SecretRepositoryImpl.ensureIndexes()`; `tokenField` chỉ chấp nhận `access_token` (Zod literal, mặc định).
- [ ] **Step 4:** `npm test` PASS. Commit `feat(secret): move secrets to the standard module layout`.

### Task B4: module `service-target`

**Package:** `src/modules/service-target/{api,application,domain/model,domain/policy,infrastructure/persistence}`

**Files (Create):** `domain/model/ServiceTarget.ts`, `domain/model/SecretExists.ts` (`type SecretExists = (code: string) => Promise<boolean>`), `domain/policy/{BaseUrlPolicy,ServicePathPolicy}.ts` (chuyển nguyên logic và test từ `legacy/src/modules/service-target/urlPolicies.test.ts`), `infrastructure/persistence/{ServiceTargetEntity,ServiceTargetRepository,ServiceTargetRepositoryImpl}.ts`, `application/{ServiceTargetQueryService,ServiceTargetCommandService,ServiceCheckService}.ts`, `api/{ServiceTargetController,ServiceTargetRoutes}.ts`, `api/request/*`, `api/response/*`, test cạnh

**Interfaces:**
- Consumes: `TargetHttpClient`, `AuthHeaderProvider`, `AuditRecorder`, `JobUsageQuery`, `SecretExists` (lắp `SecretQueryService.existsByCode` vào ở `main.ts`).
- Produces: `ServiceTargetQueryService implements ServiceCatalog`; `createServiceTargetRouter(router, controller)`.

- [ ] **Step 1: Test đỏ**

```ts
test("unknown secretCode -> JOB_03; duplicate code -> COMMON_409; unknown code -> COMMON_404")
test("delete of a used service -> JOB_02 with job codes in errorMessage and no data")
test("update ignores code in body and keeps masked defaultHeaders")
test("check returns SECRET_UNAVAILABLE, 401 hint, REDIRECT and TargetRequestError code without a response body")
test("response data is the service itself, not {serviceTarget}")
// HTTP: GET /, /options, /:code -> CAN_READ; POST /, PUT, DELETE -> CAN_WRITE_CONFIG; POST /:code/actions/check -> CAN_OPERATE
```

- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt; `defaultHeaders` che trong `ServiceTargetResponse.from`; sort cho phép `createdAt, code, name`; check dùng timeout `5000`, `followRedirects:false`; index `code` unique, `enabled`.
- [ ] **Step 4:** PASS. Commit `feat(service-target): standard module layout`.

### Task B5: module `job-config` và idempotency

**Package:** `src/modules/job-config/{api,application,domain/model,domain/type,infrastructure/persistence}`, `src/integrations/mongo-idempotency`

**Files (Create):** `domain/type/JobTypes.ts`, `domain/model/JobConfig.ts`, `infrastructure/persistence/{JobConfigEntity,JobConfigRepository,JobConfigRepositoryImpl,AuditLogRepository,AuditLogRepositoryImpl}.ts`, `application/{JobConfigQueryService,JobConfigCommandService}.ts`, `api/{JobConfigController,JobConfigRoutes}.ts`, `api/request/{UpsertJobConfigRequest,SearchJobConfigRequest}.ts`, `api/response/{JobConfigResponse,AuthTypeResponse}.ts`, `common/util/runIdempotent.ts`, `integrations/mongo-idempotency/MongoIdempotencyStore.ts`, test cạnh

**Interfaces:**
- Consumes: `JobScheduler`, `ServiceCatalog`, `IdempotencyStore`, `JobServiceErrorCode`.
- Produces: `JobConfigQueryService.findById(id, {includeDeleted?}): Promise<JobConfig|undefined>`, `.getByCode(code): Promise<JobConfig>`, `.listEnabled()`; `JobConfigCommandService.recordLastRun(id, at: Date, status: "SUCCESS"|"FAILED"|"SKIPPED")`; `AuditLogRepositoryImpl implements AuditRecorder`; `JobConfigRepositoryImpl implements JobUsageQuery`; `runIdempotent<T>(store, request: {key: string|undefined; scope: string; body: unknown}, action: () => Promise<T>): Promise<T>`.

- [ ] **Step 1: Test đỏ**

```ts
// mapping dữ liệu cũ (fixture)
test("a minimal Mongoose document gets target.kind URL, headers {}, retry and timeout defaults")
// request schema: chuyển các ca của legacy jobScheduler.schemas.test.ts + serviceTarget.schemas.test.ts
test("invalid cron -> COMMON_400 with data.errors on field cron")
test("SERVICE target forces auth NONE and rejects url")
// service
test("update keeps stored header value when client sends ***")
test("duplicate code (including soft deleted) -> COMMON_409")
test("unknown serviceCode -> JOB_01")
test("enable/disable/delete sync or cancel the scheduler and write audit with actor userId")
test("delete sets deletedAt, deletedBy and returns the config with 200")
// idempotency
test("missing key -> JOB_04; same key other body -> JOB_05; replay returns first body without calling action")
test("failed action releases the key")
test("two concurrent calls with one key run the action once, the other gets JOB_07")
test("an IN_PROGRESS key older than 10 minutes can be reserved again")
test("a failure in complete after a successful action does not release the key")
// HTTP: GET /auth-types, /, /:code -> CAN_READ; POST /, PUT, DELETE -> CAN_WRITE_CONFIG; enable/disable -> CAN_OPERATE
test("POST create returns 200; GET /auth-types returns data array; list returns PageResponse")
```

- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** `MongoIdempotencyStore`: collection `job_idempotency`, unique `{key:1}`, TTL `{expires_at:1}` (`expireAfterSeconds: 0`); IN_PROGRESS hết hạn sau 10 phút, DONE sau 24 giờ; `reserve` = `insertOne`, trùng (11000) thì đọc lại và thay document đã quá `expires_at` (TTL của Mongo xóa trễ). `scope` = `METHOD:path`. Idempotency áp cho create, enable, disable, run. Sort cho phép `createdAt, updatedAt, code, name`. Index giữ đúng key như spec mục 9, field thời gian đổi sang `created_at`/`updated_at`.
- [ ] **Step 4:** PASS. Commit `feat(job-config): standard module with persistent idempotency`.

### Task B6: module `job-run` (chạy job)

**Package:** `src/modules/job-run/{api,application,domain/model,domain/policy,infrastructure/persistence}`

**Files (Create):** `domain/model/JobRun.ts`, `domain/policy/{RetryPolicy,TimeoutPolicy,SkippedRunPolicy,TruncationPolicy,JobHeadersPolicy}.ts`, `infrastructure/persistence/{JobRunEntity,JobRunRepository,JobRunRepositoryImpl}.ts`, `application/{JobRunQueryService,JobRunCommandService,JobExecutionService,ResolveTarget}.ts`, `api/{JobRunController,JobRunRoutes}.ts`, `api/request/SearchJobRunRequest.ts`, `api/response/{JobRunResponse,RunNowResponse}.ts`, test cạnh

**Interfaces:**
- Consumes: `JobConfigQueryService`, `JobConfigCommandService.recordLastRun`, `TargetHttpClient`, `AuthHeaderProvider`, `ServiceCatalog`, `JobScheduler`, `IdempotencyStore`, `AuditRecorder`.
- Produces: `JobExecutionService.executeRun(configId: string, triggerType: "SCHEDULED"|"MANUAL", runId?: string): Promise<void>` (ném khi run FAILED để Agenda ghi nhận); `JobRunCommandService.startRun(code: string, actor: string): Promise<{queued: true; code; jobRunId; status: "STARTED"; progressTopic}>`; dùng port `JobProgressPublisher` đã tạo ở B2.

- [ ] **Step 1: Test đỏ.** Chuyển mọi ca của `legacy/.../jobExecutionService.test.ts` (dòng 13-535 và 627-780), `serviceTargetResolver.test.ts`, `timeoutPolicy.test.ts`, `jobSchedulerMask.test.ts` sang fake port (không mock axios). Bỏ ca quant và hai ca đọc manifest/Jenkinsfile (B9 thay). Thêm:

```ts
test("2xx is SUCCESS; 3xx/4xx/5xx is FAILED and stores status and body")
test("retry only on retryOnStatusCodes, NETWORK or TIMEOUT")
test("TOO_LARGE is never retried")
test("a text response body is stored as a string")
test("an oversized response marks the run FAILED, not RUNNING")   // fake send ném TargetRequestError kind "TOO_LARGE"
test("a progress publish failure does not fail the run")
test("startRun without a scheduler -> JOB_06")
// HTTP: POST /v1/admin/job-configs/:code/actions/run -> CAN_OPERATE; GET /:code/runs -> CAN_READ; sort createdAt,startedAt,status
```

- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Giữ thứ tự nghiệp vụ của `legacy/.../jobExecutionService.ts` (claim PENDING→RUNNING bằng `findOneAndUpdate` theo `status`, header: service default < job < auth < job-context); tách file theo danh sách trên để mỗi function ≤ 40 dòng. `followRedirects` = target kiểu `URL` và auth `NONE`. Không port nhánh `quant-backtest-run-`.
- [ ] **Step 4:** PASS. Commit `feat(job-run): execution and history on the standard layout`.

### Task B7: Agenda, composition root, xóa code cũ

**Package:** `src/integrations/agenda`, `src/main.ts`, `src/app.ts`

**Files:** Create `integrations/agenda/AgendaJobScheduler.ts` (+ test chuyển từ `jobSchedulerAgenda.test.ts`), `app.ts`, `main.ts`, `app.test.ts`; Delete `legacy/`, `scripts/seed_agent_jobs.mjs`, `scripts/migrateFromAiAgentSdk.ts`

**Interfaces:**
- Produces: `class AgendaJobScheduler implements JobScheduler { prepare(handler: (configId, triggerType, runId?) => Promise<void>): Promise<void>; start(): Promise<void>; stop(): Promise<void> }` (`prepare`: define job, chờ `ready`, tạo index; chưa xử lý job nào); `buildApp(config, deps): Application` (không listen).

- [ ] **Step 1: Test đỏ**

```ts
test("prepare creates agenda_manual_run_id_unique without processing jobs")
test("an overdue scheduled job is not executed after resync then start")        // không chạy bù (spec mục 8)
test("stop waits for a running job up to 25s before unlocking")
test("startup logs whether the scheduler is enabled")
test("responses carry x-content-type-options: nosniff")
test("sync replaces the repeating job; enqueue is idempotent per runId")
test("an agenda job document written by the legacy scheduler is picked up")   // data {configId, triggerType:"SCHEDULED"}
test("JOB_APP_MODE=api answers runs with JOB_06; worker registers no routes")
test("no route exists for /v1/quant-backtest or /internal/v1")                // 401 hoặc 404, không 2xx
test("readiness is DOWN when mongo ping fails")
```

- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** `main.ts`: `createCoreProperties` + `createMongoProperties` + `JobProperties` → `connectMongo` → `ensureIndexes()` mọi repository → lắp → `onShutdown` (mongo, redis, agenda; đóng theo thứ tự ngược) → `app.start()` → nếu worker: `scheduler.prepare()` → resync job enabled → **rồi mới** `scheduler.start()` (Agenda khóa job quá hạn ngay khi start). Log `event=JOB_SCHEDULER enabled=true|false`. Scheduler không chạy thì `JobScheduler` là bản ném `JOB_06` cho `enqueue`, no-op cho `sync/cancel`.
  - `stop()`: `drain` có timeout 25 giây rồi `stop` (core cho shutdown 30 giây; `agenda.stop()` một mình mở khóa job đang chạy). Job bị cắt giữa chừng vẫn là `RUNNING` như hiện nay (ngoài phạm vi spec), log `warn` kèm runId.
  - Security header: core không cung cấp thì `router.use(helmet())`.
- [ ] **Step 4:** Xóa `legacy/`; `npm run lint && npm run typecheck && npm test && npm run build && npm run arch:check` → PASS hết.
- [ ] **Step 5:** Commit `feat!: run job-service on core-starter and drop quant-backtest`.

### Task B8: script chuyển đổi dữ liệu

**Package:** `scripts/`

**Files:** Create `scripts/migrate-to-standard.ts`, `scripts/migration/{secrets,auditFields,legacyJobs}.ts`, `scripts/migrate-to-standard.test.ts`; Modify `package.json` (`"migrate:standard": "tsx scripts/migrate-to-standard.ts"`)

**Interfaces:**
- Produces: `migrate(db: Db, options: {apply: boolean; key: string; legacyKey?: string}): Promise<{reencrypted: number; audited: number; disabledJobs: string[]; droppedIndexes: string[]; strippedHeaders: string[]; problems: string[]; blockers: string[]}>`; CLI đọc `MONGODB_URI`, `MONGODB_DB`, `JOB_SECRET_ENCRYPTION_KEY`, `JOB_LEGACY_ENCRYPTION_KEY`; không có `--apply` thì chỉ báo cáo; `problems` khác rỗng → exit 1. `blockers` (secret không giải được mà job/service đang bật dùng) khác rỗng thì `--apply` không ghi gì. Script chạy từ bản checkout repo trên máy vào được Mongo (port-forward), không chạy trong image (image không có `scripts/` và `tsx`).

- [ ] **Step 1: Test đỏ** (nạp fixture B1 kèm index cũ)

```ts
test("report mode changes nothing")
test("re-encrypts secrets from the 32x0x07 key; they decrypt with the new key")
test("renames audit fields: createdBy.userId -> created_by, missing actor -> service-account-job-service")
test("disables quant-* and legacy-auth jobs, removes their agenda_jobs documents and lists their codes")
test("converts deletedBy and audit log actor objects to userId strings")
test("lists jobs and services whose headers traceId, userId or username core will strip")
test("reads secrets encrypted with JOB_LEGACY_ENCRYPTION_KEY, as base64 or 32-char utf8, mixed with the 0x07 key")
test("--apply writes nothing while blockers is not empty")
test("drops indexes on createdAt/updatedAt")
test("second run reports zero changes")
test("an unreadable secret is listed, left untouched, and others still migrate")
test("reports a secret whose tokenField is not access_token")
```

- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt; giải mã thử lần lượt khóa mới → `legacyKey` (base64 32 byte, hoặc utf8 đúng 32 ký tự như `crypto.ts` cũ) → `Buffer.alloc(32,7)`. **Step 4:** PASS. Commit `feat: data migration to the standard schema`.

### Task B9: deploy và tài liệu

**Package:** `cicd/k8s`, gốc repo

**Files:** Modify `cicd/k8s/{config.env,deployment.yaml}`, `Dockerfile`, `CLAUDE.md`, `README.md`; Create `.env.example`, `cicd/k8s/{secret.keys,secret.example.env}`, `.gitignore` (ngoại lệ theo rule Deploy §2), `src/deploy.test.ts`

- [ ] **Step 1:** Test `deploy.test.ts`: `config.env` có `APP_NAME=job-service`, `CONTEXT_PATH=/job-service`, `MONGODB_DB=job-service`, `LOG_HTTP_BODY=false`, `LOG_LEVEL=info`, `OAUTH2_AUDIENCE=job-service`; không có `PORT=`, `BASE_PATH`, `API_TOKEN`; `deployment.yaml` có `MONGODB_URI, REDIS_URL, LOG_ELASTIC_USERNAME, LOG_ELASTIC_PASSWORD, JOB_SECRET_ENCRYPTION_KEY` lấy từ `secretKeyRef`, port 8080/8081, `terminationGracePeriodSeconds: 45`; Jenkinsfile gọi `beServicePipeline`. Test còn **nạp chính `config.env`** (kèm giá trị giả cho secret) qua `createCoreProperties`, `createMongoProperties`, `JobProperties` và assert: scheduler bật (`JOB_SCHEDULER_ENABLED=true`, mặc định là tắt), `LOG_ELASTIC_ENABLED=true` (core mặc định tắt) + `LOG_ELASTIC_URL`, `OAUTH2_ISSUER_URI`, `OAUTH2_FORWARDED_IDENTITY=false`, `CORS_ALLOWED_ORIGINS`, ba biến `OPENAPI_*`, `HTTP_BODY_LIMIT=10mb` (giữ như hiện tại, core mặc định 1mb). `secret.keys` đúng một dòng `JOB_SECRET_ENCRYPTION_KEY`; `resources.requests.memory = limits.memory = 1Gi`; `NODE_OPTIONS=--max-old-space-size=768`; không mount `keycloak-secret` (rule Deploy §4.2). FAIL.
- [ ] **Step 2:** Viết theo khuôn `novel-reader-service` (probe, `preStop`, securityContext, `elastic-ca`, ServiceMonitor), Service `80→http`, Ingress chỉ path `/job-service/v1`. **Giữ selector `app: ${SERVICE_NAME}`** (selector của Deployment đang chạy không đổi được). Biến để một chỗ trong `config.env`, bỏ env inline trùng; `OPENAPI_TITLE/DESCRIPTION/VERSION`, `OAUTH2_ISSUER_URI` giữ realm hiện tại, `LOG_ELASTIC_URL=https://elasticsearch-es-http.system-infra.svc:9200`. Dockerfile: `dist/main.js`, `EXPOSE 8080 8081`, `USER 1000:1000`. CORS chỉ cho origin devtool là chủ ý (spec): web chạy ở localhost trỏ API production sẽ bị chặn, ghi trong PR.
- [ ] **Step 3:** PASS; `docker build .` thành công nếu máy có Docker (không có thì ghi "chưa kiểm" trong PR). Commit `chore: deploy job-service the standard way`.

---

## Phần C: bên gọi và chuyển đổi

### Task C1: dev-tool-web

**Package:** `src/app/features/job-scheduler/api`

**Files:** Modify `service-targets-api.service.ts`, `secrets-api.service.ts` và hai file `.spec.ts`

- [ ] **Step 1:** Sửa spec: flush `{status:200, data: {code:'a', ...}}` cho get/create/update và `{status:200, data:[...]}` cho hai `options()`; assert row/option map đúng. `npm run test` → FAIL.
- [ ] **Step 2:** `get/create/update` dùng `unwrapData(r)` trực tiếp; `options()` nhận `BaseResponse<unknown[]>`; xóa `ServiceTargetEnvelope`.
- [ ] **Step 3:** `npm run test && npm run build` → PASS. Commit `fix(job-scheduler): read unwrapped responses from job-service`.

### Task C2: server-install

**Package:** `k8s-deployment/{manifests/secrets,charts/4.jenkins-agent}`, tài liệu

**Files:** Modify `k8s-deployment/manifests/secrets/job-service-secret.yaml` (thêm `JOB_SECRET_ENCRYPTION_KEY: ""`, **giữ** `API_TOKEN` tới C5), `k8s-deployment/charts/4.jenkins-agent/values.yaml` (`{name: job-service, secret: true, serviceMonitor: true}`), `k8s-deployment/README.md`

- [ ] **Step 1:** Sửa file. README ghi cách sinh khóa (`openssl rand -base64 32`) và cảnh báo: file mẫu để giá trị rỗng, **không apply nguyên file** lên secret đang chạy (sẽ xóa trắng `JOB_SERVICE_CLIENT_SECRET`), chỉ `kubectl patch` thêm key.
- [ ] **Step 2:** `helm template` chart jenkins-agent → Role có `get job-service-secret` và quyền ServiceMonitor. `node platform/110-keycloak/realm/verify-job-service.mjs` → PASS. Commit `chore(job-service): encryption key and jenkins permissions`.
- [ ] **Step 3 (cần người dùng):** áp chart jenkins-agent **trước** lần deploy đầu.

### Task C3: runbook và diễn tập

**Package:** `dev-tool-project` (`docs/`)

**Files:** Create `docs/superpowers/test-cases/2026-12-25-job-service-cutover.md`

- [ ] **Step 1:** Viết runbook gồm đúng các phần:
  - **Chuẩn bị:** liệt kê **tên key** của `keycloak-secret`, `job-service-secret` (không in giá trị): có `SECRET_ENCRYPTION_KEY` cũ thì dùng làm `JOB_LEGACY_ENCRYPTION_KEY`; có `KEYCLOAK_ISSUER_URI` thì so với `OAUTH2_ISSUER_URI` trong `config.env` (bản cũ ưu tiên biến này). Xác nhận secret `elastic-ca` có trong namespace (bản mới kiểm TLS, bản cũ bỏ qua). Ghi image tag đang chạy của job-service và web.
  - **Diễn tập (spec mục 11), trước cửa sổ:** restore dump sang DB riêng → dry-run → `--apply` → `--apply` lần hai (không đổi gì) → chạy image mới trỏ DB đó với `JOB_SCHEDULER_ENABLED=false` → thử `mongorestore --drop` ngược lại.
  - **Cutover:** `kubectl patch secret job-service-secret` thêm khóa mới → kiểm không còn run `RUNNING` → `scale --replicas=0`, xác nhận hết pod → `mongodump` → dry-run, xem `problems`, `blockers`, `strippedHeaders`, `disabledJobs` → `--apply` → deploy job-service, web → `rollout status`.
  - **Kiểm:** probe UP; log có `JOB_SCHEDULER enabled=true`; web mở màn service; chạy tay một job bằng `curl -X POST .../job-service/v1/admin/job-configs/<code>/actions/run -H "Authorization: Bearer $TOKEN" -H "Idempotency-Key: cutover-1"`; `tradebot-tick` chạy đúng một lần mỗi lịch; log vào `logs-job-service-default`.
  - **Rollout hỏng:** pipeline tự `rollout undo` về code cũ **trên dữ liệu đã chuyển** (không giải được secret mới). Phải `scale --replicas=0` ngay, xác nhận hết pod, rồi hoặc sửa và deploy lại, hoặc rollback đầy đủ.
  - **Rollback đầy đủ:** scale 0 → `mongorestore --drop` → áp lại manifest, ConfigMap, Service, Ingress của commit cũ (rollout undo không trả Service/Ingress/Secret) → deploy image tag cũ của job-service và web. Run phát sinh sau khi mở lại sẽ mất.
- [ ] **Step 2 (cần người dùng):** chạy phần Diễn tập, ghi kết quả vào runbook. Chưa đạt thì không mở cửa sổ. Commit `docs: job-service cutover runbook`.

### Task C4: cutover và đồng bộ

**Package:** `dev-tool-project` (`docs/`, submodule)

- [ ] **Step 1 (người dùng chạy, có hỗ trợ):** phần Cutover và Kiểm của runbook.
- [ ] **Step 2:** Cập nhật con trỏ submodule, ghi một note trạng thái vào `docs/memory/services/job-service/` (nếu basic-memory không chạy thì viết file trực tiếp). Đối chiếu checklist dưới đây, ghi kết quả vào PR. Commit `docs: job-service cutover result`.

### Task C5: dọn dẹp (sau ít nhất 7 ngày ổn định)

**Package:** `server-install`

- [ ] **Step 1:** Xóa `API_TOKEN` khỏi file mẫu và secret trên cluster; xóa `quant-backtest-secret`, `quant-backtest-ingress-tls` nếu còn. Commit `chore(job-service): drop unused secrets`.

## Đối chiếu checklist review (rule Node mục 14.3)

| Nhóm | Task đáp ứng |
|---|---|
| Core lib và dependency | A1, A2, B1, B2 |
| Cấu trúc và trách nhiệm | B2-B7; `arch:check` ở B7 |
| Đặt tên và kích thước | ESLint ở B1, chạy ở B7 |
| Dễ đọc, type và lỗi | B2 (mã lỗi), B3-B6 |
| Express, Mongo và config | B2, B3-B6, B9 |
| Async, job | B6, B7 (không floating promise, drain khi shutdown) |
| Bảo mật và vận hành | B2 (quyền, HTTP), B3-B6 (401/403/2xx), B7, B9 |
| Test và CI | mọi task; B7 bước 4; pipeline không chạy test nên ghi kết quả vào PR |

Ngoại lệ NÊN ghi trong PR: target URL của job do admin nhập (chỉ `JOB_ADMIN`), không thêm chặn SSRF ngoài policy `baseUrl` hiện có.
