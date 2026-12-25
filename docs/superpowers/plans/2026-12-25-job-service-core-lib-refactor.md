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
- Create: `.npmrc` (`@devtoolapplication:registry=https://npm.pkg.github.com`), `tsconfig.build.json`, `eslint.config.js`, `.dependency-cruiser.cjs` (copy từ `novel-reader-service`, thêm rule §14.2), `test/support/mongo.ts`, `test/fixtures/legacy-documents.json`, `test/fixtures/generate-legacy.ts`
- Modify: `package.json` (scripts `dev,start,build,typecheck,test,lint,arch:check` như `novel-reader-service`; bỏ `axios, mongoose, jose, cors, swagger-ui-express, dotenv`; thêm core 1.5.0, `mongodb-memory-server`), `tsconfig.json`

**Interfaces:**
- Produces: `startTestMongo(): Promise<{ db: Db; stop(): Promise<void> }>` trong `test/support/mongo.ts`; fixture có key `jobConfigs, jobRuns, auditLogs, serviceTargets, secrets`, mỗi document đúng như Mongoose ghi.

- [ ] **Step 1:** Trước khi move, viết `generate-legacy.ts` dùng các repository Mongoose hiện tại ghi: một job `URL` tối giản (chỉ field bắt buộc, `headers: {}`), một job `SERVICE` có `injectJobContext`, một job `auth.type=KEYCLOAK_CLIENT_CREDENTIALS`, một job `quant-backtest-run-x`, một run `SUCCESS`, một audit log, một service target, một secret `PLAINTEXT` và một `KEYCLOAK_CLIENT_CREDENTIALS` mã hóa bằng khóa `Buffer.alloc(32,7)`. Dump ra JSON (EJSON).
- [ ] **Step 2:** Chạy `npx tsx test/fixtures/generate-legacy.ts` → file fixture có đủ 5 key; đọc lại `getIndexes()` của từng collection và lưu vào key `indexes`.
- [ ] **Step 3:** Move code sang `legacy/`, loại `legacy` khỏi tsconfig/test/lint. `npm install` rồi `npm run typecheck` → PASS (chưa có `src`).
- [ ] **Step 4:** Commit `chore: scaffold core-lib layout and capture legacy fixtures`.

### Task B2: common và integrations

**Package:** `src/common/{error,security,config,port,util}`, `src/integrations/{target-http,crypto,keycloak,redis}`

**Files (Create):** `common/error/JobServiceErrorCode.ts`, `common/security/Permissions.ts`, `common/config/{JobProperties.ts,Collections.ts}`, `common/port/{TargetHttpClient,AuthHeaderProvider,OutboundAuth,ServiceCatalog,JobScheduler,AuditRecorder,JobUsageQuery,IdempotencyStore}.ts`, `common/util/SensitiveHeaders.ts`, `integrations/target-http/CoreTargetHttpClient.ts`, `integrations/crypto/AesGcmSecretCipher.ts`, `integrations/keycloak/KeycloakClientTokenProvider.ts`, `integrations/redis/RedisJobProgressPublisher.ts`, `modules/job-run/domain/model/JobProgressPublisher.ts` (port mà adapter Redis implements: `publish(event): Promise<void>`, không ném); mỗi file có `.test.ts` cạnh nếu có logic.

**Interfaces (Produces):**

```ts
// JobServiceErrorCode: {code, status}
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
```

- [ ] **Step 2:** `npm test` → FAIL.
- [ ] **Step 3:** `CoreTargetHttpClient.send`: `createApiClient({ baseUrl: url.origin, auth: "NONE", allowCallerAuthorization: true, returnErrorResponses: true, followRedirects, timeoutMs, maxResponseBytes: 16 * 1024 * 1024, retry: { maxAttempts: 1, baseDelayMs: 0, maxDelayMs: 0 } })`, `path = url.pathname + url.search`; body parse bằng `JsonCodec.tryParse`, thất bại thì giữ chuỗi. Constructor nhận `fetcher?` cho test.
- [ ] **Step 4:** `npm test`, `npm run typecheck` → PASS. Commit `feat: common ports and integration adapters`.

### Task B3: module `secret`

**Package:** `src/modules/secret/{api,api/request,api/response,application,application/command,domain/model,domain/type,infrastructure/persistence}`

**Files (Create):** `domain/type/SecretType.ts`, `domain/model/{Secret,SecretCipher}.ts`, `infrastructure/persistence/{SecretEntity,SecretRepository,SecretRepositoryImpl}.ts`, `application/{SecretQueryService,SecretCommandService,SecretAuthHeaderService}.ts`, `api/{SecretController,SecretRoutes}.ts`, `api/request/{CreateSecretRequest,UpdateSecretRequest,SearchSecretRequest}.ts`, `api/response/{SecretResponse,SecretOptionResponse}.ts`, test cạnh từng service và `api/SecretRoutes.test.ts`

**Interfaces:**
- Consumes: `AuthHeaderProvider`, `AuditFields`, `AesGcmSecretCipher`, `KeycloakClientTokenProvider`, `Permissions`.
- Produces: `class SecretAuthHeaderService implements AuthHeaderProvider`; `SecretQueryService.existsByCode(code): Promise<boolean>`; `createSecretRouter(controller: SecretController): Router`.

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
- Produces: `ServiceTargetQueryService implements ServiceCatalog`; `createServiceTargetRouter(controller)`.

- [ ] **Step 1: Test đỏ**

```ts
test("unknown secretCode -> JOB_03; duplicate code -> COMMON_409; unknown code -> COMMON_404")
test("delete of a used service -> JOB_02 with job codes in errorMessage and no data")
test("update ignores code in body and keeps masked defaultHeaders")
test("check returns SECRET_UNAVAILABLE, 401 hint, REDIRECT and network code without a response body")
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
// HTTP: GET /auth-types, /, /:code -> CAN_READ; POST /, PUT, DELETE -> CAN_WRITE_CONFIG; enable/disable -> CAN_OPERATE
test("POST create returns 200; GET /auth-types returns data array; list returns PageResponse")
```

- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** `MongoIdempotencyStore`: collection `job_idempotency`, unique `{key:1}`, TTL `{created_at:1}` 86400 giây; `reserve` = `insertOne`, trùng (11000) thì đọc lại. `scope` = `METHOD:path`. Idempotency áp cho create, enable, disable, run. Sort cho phép `createdAt, updatedAt, code, name`. Index giữ đúng key như spec mục 9, field thời gian đổi sang `created_at`/`updated_at`.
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
test("retry only on retryOnStatusCodes or network error")
test("a text response body is stored as a string")
test("an oversized response marks the run FAILED, not RUNNING")   // fake send ném RangeError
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
- Produces: `class AgendaJobScheduler implements JobScheduler { start(handler: (configId, triggerType, runId?) => Promise<void>): Promise<void>; stop(): Promise<void> }`; `buildApp(config, deps): Application` (không listen).

- [ ] **Step 1: Test đỏ**

```ts
test("start creates agenda_manual_run_id_unique before processing")
test("sync replaces the repeating job; enqueue is idempotent per runId")
test("an agenda job document written by the legacy scheduler is picked up")   // data {configId, triggerType:"SCHEDULED"}
test("JOB_APP_MODE=api answers runs with JOB_06; worker registers no routes")
test("no route exists for /v1/quant-backtest or /internal/v1")                // 401 hoặc 404, không 2xx
test("readiness is DOWN when mongo ping fails")
```

- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** `main.ts`: `createCoreProperties` + `createMongoProperties` + `JobProperties` → `connectMongo` → `ensureIndexes()` mọi repository → lắp → `onShutdown` (mongo, redis, agenda; đóng theo thứ tự ngược) → `app.start()` → nếu worker: `scheduler.start()` rồi resync job enabled. Scheduler không chạy thì `JobScheduler` là bản ném `JOB_06` cho `enqueue`, no-op cho `sync/cancel`.
- [ ] **Step 4:** Xóa `legacy/`; `npm run lint && npm run typecheck && npm test && npm run build && npm run arch:check` → PASS hết.
- [ ] **Step 5:** Commit `feat!: run job-service on core-starter and drop quant-backtest`.

### Task B8: script chuyển đổi dữ liệu

**Package:** `scripts/`

**Files:** Create `scripts/migrate-to-standard.ts`, `scripts/migration/{secrets,auditFields,legacyJobs}.ts`, `scripts/migrate-to-standard.test.ts`; Modify `package.json` (`"migrate:standard": "tsx scripts/migrate-to-standard.ts"`)

**Interfaces:**
- Produces: `migrate(db: Db, options: {apply: boolean; key: string; legacyKey?: string}): Promise<{reencrypted: number; audited: number; disabledJobs: string[]; droppedIndexes: string[]; problems: string[]}>`; CLI đọc `MONGODB_URI`, `MONGODB_DB`, `JOB_SECRET_ENCRYPTION_KEY`, `JOB_LEGACY_ENCRYPTION_KEY`; không có `--apply` thì chỉ báo cáo; `problems` khác rỗng → exit 1.

- [ ] **Step 1: Test đỏ** (nạp fixture B1 kèm index cũ)

```ts
test("report mode changes nothing")
test("re-encrypts secrets from the 32x0x07 key; they decrypt with the new key")
test("renames audit fields: createdBy.userId -> created_by, missing actor -> service-account-job-service")
test("disables quant* and legacy-auth jobs and removes their agenda_jobs documents")
test("drops indexes on createdAt/updatedAt")
test("second run reports zero changes")
test("an unreadable secret is listed, left untouched, and others still migrate")
test("reports a secret whose tokenField is not access_token")
```

- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt; `legacyKey` mặc định `Buffer.alloc(32,7)` và chỉ dùng khi khóa mới không giải được. **Step 4:** PASS. Commit `feat: data migration to the standard schema`.

### Task B9: deploy và tài liệu

**Package:** `cicd/k8s`, gốc repo

**Files:** Modify `cicd/k8s/{config.env,deployment.yaml}`, `Dockerfile`, `CLAUDE.md`, `README.md`; Create `.env.example`, `src/deploy.test.ts`

- [ ] **Step 1:** Test `deploy.test.ts`: `config.env` có `APP_NAME=job-service`, `CONTEXT_PATH=/job-service`, `MONGODB_DB=job-service`, `LOG_HTTP_BODY=false`, `LOG_LEVEL=info`, `OAUTH2_AUDIENCE=job-service`; không có `PORT=`, `BASE_PATH`, `API_TOKEN`; `deployment.yaml` có `MONGODB_URI, REDIS_URL, LOG_ELASTIC_USERNAME, LOG_ELASTIC_PASSWORD, JOB_SECRET_ENCRYPTION_KEY` lấy từ `secretKeyRef`, port 8080/8081, `terminationGracePeriodSeconds: 45`; Jenkinsfile gọi `beServicePipeline`. FAIL.
- [ ] **Step 2:** Viết theo khuôn `novel-reader-service` (probe, `preStop`, securityContext, `elastic-ca`, ServiceMonitor), Service `80→http`, Ingress chỉ path `/job-service/v1`. **Giữ selector `app: ${SERVICE_NAME}`** (selector của Deployment đang chạy không đổi được). Biến để một chỗ trong `config.env`, bỏ env inline trùng; `OPENAPI_TITLE/DESCRIPTION/VERSION`, `OAUTH2_ISSUER_URI` giữ realm hiện tại, `LOG_ELASTIC_URL=https://elasticsearch-es-http.system-infra.svc:9200`. Dockerfile: `dist/main.js`, `EXPOSE 8080 8081`, `USER 1000:1000`.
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

**Package:** `k8s-deployment/manifests/secrets`, tài liệu

**Files:** Modify `k8s-deployment/manifests/secrets/job-service-secret.yaml` (bỏ `API_TOKEN`, thêm `JOB_SECRET_ENCRYPTION_KEY: ""`), `k8s-deployment/README.md`

- [ ] **Step 1:** Sửa file mẫu, ghi trong README cách sinh khóa: `openssl rand -base64 32`. Không commit giá trị.
- [ ] **Step 2:** `node platform/110-keycloak/realm/verify-job-service.mjs` (chạy từ `realm/`) → vẫn PASS, vì không đổi role. Commit `chore(job-service): encryption key secret`.

### Task C3: khung bảo trì và đồng bộ

**Package:** `dev-tool-project` (`docs/`, submodule)

- [ ] **Step 1:** Viết `docs/superpowers/test-cases/2026-12-25-job-service-cutover.md` gồm đúng các bước:
  1. `kubectl get secret keycloak-secret job-service-secret -o json` chỉ liệt kê **tên key**; ghi nhận có `SECRET_ENCRYPTION_KEY` cũ không (có thì dùng làm `JOB_LEGACY_ENCRYPTION_KEY`, và nếu deployment mới cần biến nào khác trong `keycloak-secret` thì bổ sung trước khi tiếp).
  2. Apply `job-service-secret` có khóa mới.
  3. `scale deploy/job-service --replicas=0`; `mongodump` DB `job-service`.
  4. `npm run migrate:standard` (báo cáo), xem `problems`, rồi `-- --apply`.
  5. Deploy job-service và dev-tool-web; `rollout status`.
  6. Kiểm: probe UP; web mở màn service; chạy tay một job; `tradebot-tick` chạy đúng một lần; log vào `logs-job-service-default`; secret `quant-backtest-secret`, `quant-backtest-ingress-tls` xóa nếu còn.
  7. Rollback: scale 0, `mongorestore --drop`, deploy commit cũ của job-service và web.
- [ ] **Step 2:** Cập nhật con trỏ submodule, ghi một note trạng thái vào `docs/memory/services/job-service/` (nếu basic-memory không chạy thì viết file trực tiếp). Đối chiếu checklist dưới đây, ghi kết quả vào PR. Commit `docs: job-service cutover runbook`.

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
