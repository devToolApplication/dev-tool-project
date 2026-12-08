# Thiết kế và đặc tả Node.js Core Lib 1.0.0 — đồng bộ với core Java

> Trạng thái: Đặc tả triển khai, bản 2 (sửa theo `specs/reviews/2026-12-03-nodejs-core-docs-review.md`), 2026-12-03. Core đích: 1.0.0.
> Áp dụng: Node.js 24, TypeScript strict/NodeNext, Express 5, Zod 4, MongoDB, Keycloak.
> Tài liệu này là **nguồn duy nhất** cho core Node.js: phần chính (mục 1–14) là hợp đồng HTTP, tên file, public API và kế hoạch PR; **phụ lục B** là thiết kế từng package, build và publish (trước đây là file phụ lục B). Việc riêng của `ai-agent-sdk-service` ở `specs/ai-agent-sdk-service-migration.md`. Bản 3 (2026-12-03): đồng bộ với Spec Java bản 2 và bảng biến môi trường Rule Deploy 3.6.
> PHẢI = bắt buộc, review chặn. NÊN = mặc định, lệch phải ghi lý do trong PR.

## 1. Mục tiêu, phạm vi và nguồn chuẩn

Mục tiêu: developer Java chuyển sang Node.js tìm đúng vị trí code, hiểu ngay luồng xử lý HTTP, cách ném lỗi, phân quyền, trace, response và audit. Client không phải xử lý hai chuẩn API chỉ vì backend khác ngôn ngữ.

- PHẢI đồng bộ tên khái niệm, trách nhiệm, thứ tự xử lý, hợp đồng JSON, mã lỗi, tên biến môi trường, cổng và probe với core Java 1.x.
- PHẢI giữ Express 5; không chuyển NestJS, không tự xây annotation, DI container, AOP, classpath scan hoặc reflection để mô phỏng Spring.
- PHẢI dùng cơ chế native của Express/Node.js: middleware, Promise, AsyncLocalStorage, lifecycle explicit; không đổi ngữ nghĩa chỉ để tên giống Java.
- Giữ monorepo npm Workspaces, fixed-version release, public exports, các package tùy chọn theo thiết kế starter.
- Không đưa task runner nghiệp vụ, replay event, provider SDK, Mongo collection của service hoặc quyền nghiệp vụ vào core.

### 1.1. Nguồn chuẩn (đã có trong Project)

| Tài liệu | Dùng cho |
|---|---|
| `specs/2026-12-03-core-lib-starters-design.md` (**Spec Java**) | Envelope, `PageResponse`, mã lỗi, trace/user context, audit, core-client, logging Elasticsearch |
| `rules/be-code-structure-rules.md` (**Rule Java**) | Cấu trúc package, đặt tên, cây exception, mapping |
| `rules/be-keycloak-authorization-rules.md` (**Rule Keycloak**) | Role, quyền, audience, public route, service gọi service, test phân quyền |
| `rules/deployment-k8s-rules.md` (**Rule Deploy**) | Cổng, probe, tên biến môi trường, Secret, log Elasticsearch |
| `specs/decisions/ADR-001-ai-agent-integration.md` | Vai trò `ai-agent-mcrs` và agent AI |

Các điểm ở mục 9 và mục 8.1 **đã chốt bên Java**, không còn là đề xuất. Fixture Java ở mục 9.2 dùng để kiểm tra triển khai, không để quyết định lại hợp đồng. Điểm Java chưa chốt nằm ở mục 14.

## 2. Bảng đối chiếu Java ↔ Node.js

| Java/Spring Boot | Node.js core | Package | Vai trò |
|---|---|---|---|
| `TraceFilter` (MDC) | `RequestContextFilter` | core-web | Khởi tạo trace và context một lần/request |
| Log request ở `TraceFilter` | `RequestLoggingFilter` | core-web | Log thời lượng, status, actor, trace |
| `UserContextFilter` | Callback `onAuthenticated` trong `AuthenticationFilter` | core-security + starter | Ghi danh tính đã xác minh vào context |
| `RequestContext` | `RequestContext` | core-logging | Đọc traceId/userId/username/path/roles |
| CORS trong `SecurityFilterChain` | `CorsFilter` | core-web | CORS và preflight |
| `SecurityFilterChain` + `PUBLIC_ROUTES` | `AuthenticationFilter` + `PublicRouteMatcher` | core-security | Xác thực JWT, bỏ qua đúng public route theo cấu hình |
| `@PreAuthorize` (class + method) | `secureRoutes({ defaultPermission, routes })` | core-security | Quyền mặc định cho nhóm route, quyền riêng cho từng route |
| `Permissions` (SpEL) | `Permissions` (`CAN_*` → role) | service `common/security` | Ánh xạ quyền ↔ realm role |
| `@Valid` trên tham số controller | `XxxRequest.schema.parse(...)` trong controller | service + Zod | Validate request ở biên |
| `@RestControllerAdvice` | `GlobalExceptionHandler` | core-web | Dịch exception thành envelope |
| `ApiResponse.ok(data)` tự điền trace/path | `ApiResponse.ok(data)` + `sendResponse` | core-common + core-web | Envelope chuẩn |
| `PageResponse.from(Page)` | `PageResponse.from(items, pageRequest, totalElements)` | core-common | Envelope phân trang |
| `Pageable` + default `createdAt DESC`, size 10 | `PageRequest` + `parsePageRequest` | core-web | Chuẩn hóa page/size/sort |
| `@ConfigurationProperties` (`devtool.*`) | `CoreProperties` + Zod schema | core-starter | Validate cấu hình startup |
| Spring Boot auto-configuration | `createApplication()` | core-starter | Lắp chuỗi filter và lifecycle |
| Actuator trên cổng 8081 | `ManagementServer` | core-starter | Probe và metrics Prometheus |
| `AuditableEntity` | `AuditFields` + kiểu `Auditable` | core-mongo | Audit theo actor/clock đã xác thực |
| Feign interceptor trace/user + `ErrorDecoder` | `HttpClient` + `HttpErrorDecoder` | core-client | Gửi trace/danh tính, dịch lỗi remote |
| `TestSecurityConfig`, `jwtWithRoles` (test-jar) | `@devtoolapplication/core-security/testing` | core-security | Viết test phân quyền giống nhau |

Tên `Filter` trong Node.js là quy ước của hệ thống; implementation là Express middleware. Không tạo thêm một lớp FilterChain giả. Error handler là middleware 4 tham số.

## 3. Kiến trúc package và vị trí file chuẩn

```text
packages/
├── core-common/src/
│   ├── error/
│   │   ├── ErrorCode.ts
│   │   ├── CommonErrorCode.ts
│   │   ├── AppException.ts
│   │   ├── ValidationException.ts
│   │   ├── NotFoundException.ts
│   │   ├── ConflictException.ts
│   │   ├── UnauthorizedException.ts
│   │   ├── ForbiddenException.ts
│   │   └── ExternalServiceException.ts
│   ├── response/ApiResponse.ts
│   ├── response/PageResponse.ts
│   ├── security/Principal.ts
│   ├── type/Status.ts
│   ├── util/Ensure.ts
│   ├── util/TextUtils.ts
│   ├── util/TimeUtils.ts            # formatInstant: ISO-8601 giống Jackson
│   ├── util/JsonCodec.ts
│   └── index.ts
├── core-logging/src/
│   ├── context/RequestContext.ts
│   ├── context/TraceId.ts
│   ├── Logger.ts
│   ├── LoggerFactory.ts
│   ├── config/LoggingProperties.ts
│   ├── transport/ConsoleTransport.ts
│   ├── transport/ElasticsearchTransport.ts
│   ├── transport/LogRedactor.ts
│   └── index.ts
├── core-web/src/
│   ├── filter/RequestContextFilter.ts
│   ├── filter/RequestLoggingFilter.ts
│   ├── filter/CorsFilter.ts
│   ├── error/GlobalExceptionHandler.ts
│   ├── error/ExceptionResolver.ts
│   ├── error/NotFoundHandler.ts
│   ├── response/ResponseWriter.ts
│   ├── pagination/PageRequest.ts
│   ├── pagination/PageRequestSchema.ts
│   ├── config/WebProperties.ts
│   └── index.ts
├── core-security/src/
│   ├── filter/AuthenticationFilter.ts
│   ├── filter/PublicRouteMatcher.ts
│   ├── jwt/JwtValidator.ts
│   ├── jwt/KeycloakClaimsMapper.ts
│   ├── model/AuthContext.ts
│   ├── permission/PermissionGuard.ts     # requirePermission, secureRoutes
│   ├── config/SecurityProperties.ts
│   ├── testing/TestTokens.ts             # export qua subpath ./testing
│   └── index.ts
├── core-starter/src/
│   ├── bootstrap/Application.ts
│   ├── bootstrap/CreateApplication.ts
│   ├── config/CoreProperties.ts
│   ├── config/CorePropertiesSchema.ts
│   ├── lifecycle/ShutdownRegistry.ts
│   ├── lifecycle/Readiness.ts
│   ├── management/ManagementServer.ts    # cổng 8081: probe + /actuator/prometheus
│   └── index.ts
├── core-mongo/src/                       # theo starters design 4.6
├── core-client/src/                      # theo starters design 4.7
├── core-redis/                           # khi cần
└── core-kafka/                           # khi cần
```

Không có `InternalException`, `TooManyRequestsException`, `ServiceUnavailableException`, `GatewayTimeoutException` trong 1.0.0, vì cây exception Java chưa có (mục 8.1). Không có `RequestValidator` riêng: controller parse bằng Zod, `GlobalExceptionHandler` dịch `ZodError` (mục 7.3).

**Quyết định:** `RequestLoggingFilter` đặt tại core-web vì nhận Express Request/Response. Logic log, redaction và context ở core-logging, nên core-logging dùng được cho worker không HTTP.

```mermaid
flowchart TD
  Service --> Starter[core-starter]
  Service --> Mongo[core-mongo]
  Service --> Client[core-client]
  Starter --> Web[core-web]
  Starter --> Security[core-security]
  Starter --> Logging[core-logging]
  Starter --> Common[core-common]
  Web --> Logging
  Web --> Common
  Security --> Common
  Logging --> Common
  Mongo --> Common
  Client --> Common
```

PHẢI giữ DAG như trên. Starter nối security với RequestContext qua callback, không cho security import logging hoặc ngược lại. Mongo nhận actor/clock rõ ràng; client nhận token/trace/identity provider qua injection. Không package nào phụ thuộc starter.

### 3.1. Thống nhất tên với thiết kế cũ

| Tên trong thiết kế cũ | Tên chính thức |
|---|---|
| `RequestContextMiddleware.ts` / `createRequestContextMiddleware` | `filter/RequestContextFilter.ts` / `createRequestContextFilter` |
| `RequestLoggingMiddleware.ts` / `createRequestLoggingMiddleware` | `filter/RequestLoggingFilter.ts` / `createRequestLoggingFilter` |
| `CorsMiddleware.ts` | `filter/CorsFilter.ts` / `createCorsFilter` |
| `AuthMiddleware.ts` / `createAuthMiddleware` | `filter/AuthenticationFilter.ts` / `createAuthenticationFilter` |
| `RequirePermission.ts` | `permission/PermissionGuard.ts` / `requirePermission`, `secureRoutes` |
| `ErrorMiddleware.ts` / `createErrorMiddleware` | `error/GlobalExceptionHandler.ts` / `createGlobalExceptionHandler` |
| `NotFoundMiddleware.ts` | `error/NotFoundHandler.ts` / `createNotFoundHandler` |
| `SendResponse.ts` | `response/ResponseWriter.ts` / `sendResponse` |
| `registerPublicRoutes(router)` | `registerAnonymousRoutes(router)` + cấu hình `PUBLIC_ROUTES` (mục 7.2) |

Tên file PascalCase, tên factory/function camelCase. Core cũ 0.1.0 coi như chưa có consumer (mục 12.1), nên **không** giữ alias tương thích.

## 4. Request lifecycle — một thứ tự chung

```mermaid
flowchart TD
  R[HTTP Request] --> C[RequestContextFilter]
  C --> L[RequestLoggingFilter]
  L --> CO[CorsFilter]
  CO --> P[Body parser: giới hạn size]
  P --> A[AuthenticationFilter]
  A -->|Khớp PUBLIC_ROUTES| AR[Anonymous routes]
  A -->|Token hợp lệ| G[Permission theo secureRoutes]
  G --> CT[Controller: parse Zod]
  CT --> S[Application Service]
  S --> W[ResponseWriter]
  AR --> W
  W --> F[finish / close: log một lần]
  A -. Exception .-> E[GlobalExceptionHandler]
  CT -. Exception .-> E
  S -. Exception .-> E
  P -. Exception .-> E
  E --> F
```

Thứ tự đăng ký PHẢI do starter quản lý. Trace/log chạy trước body parser, nên JSON sai vẫn có trace. CORS preflight hợp lệ kết thúc sớm.

- **Public route chỉ đến từ cấu hình** `PUBLIC_ROUTES` (mặc định `/v1/public/**`), giống Java. `AuthenticationFilter` dùng `PublicRouteMatcher` để quyết định bỏ qua xác thực; code service không tự mở route.
- Mọi pattern trong `PUBLIC_ROUTES` phải bắt đầu bằng literal `/v1/public/`, không có segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`. Starter từ chối khởi động với mọi pattern ngoài tiền tố này, gồm `/v1/internal/**`, `/v1/*/tick`, `/actuator/**` và `/**`.
- Route không khớp: chưa xác thực trả 401 trước, đã xác thực trả 404 (giống Spring Security `anyRequest().authenticated()`).

`GlobalExceptionHandler` đăng ký cuối, sau `NotFoundHandler`. Không đăng ký route sau `start()`. Không có error middleware thứ hai trong service.

## 5. RequestContextFilter và RequestContext

### 5.1. Trách nhiệm

- **Trace:** đọc header `traceId` (tên header Java đang dùng). Chỉ nhận giá trị khớp `^[A-Za-z0-9._-]{1,64}$`; không hợp lệ thì sinh mới. Trả lại header `traceId` trong response. Context hiện hữu cho lỗi auth, validation, 404, 500.
- **Path:** `path` = `originalUrl` bỏ query string, **gồm context path** (ví dụ `/ai-agent-sdk-service/v1/ai/tasks/runs`), giống Java. Context path lấy từ biến `CONTEXT_PATH`. Starter mount router dưới context path; không sửa `request.url` để cắt tiền tố.
- Một AsyncLocalStorage store cho mỗi request. Store gồm `traceId`, `method`, `path`, `principal` sau xác thực. Không giữ request/response, token, cookie.
- Job nền chạy context riêng (`RequestContext.runJob(...)`), không kế thừa actor HTTP.

```ts
// core-logging/context/RequestContext.ts — chữ ký đích.
export interface RequestContextValue {
  readonly traceId: string;
  readonly method: string;
  readonly path: string;
  readonly principal?: Principal;
}

export interface RequestContext {
  current(): RequestContextValue | undefined;
  traceId(): string | undefined;
  userId(): string | undefined;          // undefined ngoài HTTP hoặc chưa xác thực
  username(): string | undefined;
  requireUserId(): string;               // ném UnauthorizedException nếu không có
  hasRole(role: string): boolean;        // Rule Keycloak 13.3
  isServiceAccount(): boolean;           // Rule Keycloak 13.3
}
```

Quyền ghi principal chỉ cấp cho starter (callback `onAuthenticated`), không công khai setter cho service.

### 5.2. Lấy danh tính (giống `UserContextFilter` của Java)

- Chỉ đọc từ JWT **đã verify**. Không decode token chưa verify.
- `userId`: claim đầu tiên có giá trị trong `userId, user_id, sub, preferred_username, email, username`.
- `username`: claim đầu tiên trong `preferred_username, username, email, name`.
- Thứ tự claim PHẢI giữ đúng như trên để `created_by` cùng loại giá trị với bản ghi do service Java ghi.
- Header `userId`/`username` chỉ được tin khi principal là service account (`preferred_username` bắt đầu bằng `service-account-`). Với người dùng thường, header bị bỏ qua (Spec Java 5.4, Rule Keycloak 7.4).

Test: request đồng thời, await nhiều cấp, auth cập nhật actor, lỗi trước controller, stream disconnect, job nền không kế thừa actor, header `userId` từ người dùng thường bị bỏ qua, từ service account được nhận.

## 6. RequestLoggingFilter

- Ghi đúng một access log khi response `finish` hoặc `close` (guard chống ghi hai lần), phân biệt hoàn thành với client abort.
- Monotonic clock đo duration, wall clock UTC cho timestamp. Log gồm traceId, method, path, status, durationMs, userId nếu có. Không log query string, body, header nhạy cảm.
- Request chậm hơn `LOG_HIGH_DURATION_MS` ghi `warn`.
- Event: `HTTP_REQUEST_COMPLETED`, `HTTP_REQUEST_ABORTED`, `HTTP_REQUEST_FAILED`.
- `GlobalExceptionHandler` ghi stacktrace lỗi bất ngờ đúng một lần.
- **Elasticsearch giống Java (Spec 4.8):** mặc định tắt; chỉ một biến `LOG_ELASTIC_URL`, không có URL mặc định; gửi `_bulk` theo lô tối đa 500 dòng hoặc 2 giây; ghi vào data stream `logs-<service>-default`, không đổi tên theo ngày; retry có giới hạn, không chặn hàng đợi; không có tùy chọn bỏ kiểm tra TLS. CA của Elastic nạp qua `NODE_EXTRA_CA_CERTS`.

Request audit nghiệp vụ (module request-log của service) không thay bằng access log và không chuyển vào core.

## 7. AuthenticationFilter, quyền và validate

### 7.1. AuthenticationFilter

- Verify chữ ký qua JWKS, `issuer`, **`audience` bắt buộc**, expiry, thuật toán `RS256`. Thiếu `OAUTH2_ISSUER_URI` hoặc `OAUTH2_AUDIENCE` → không khởi động (Rule Keycloak 9.1, 13.2).
- Role chỉ đọc `realm_access.roles`. Chỉ khi bật `SECURITY_CLIENT_ROLES_ENABLED=true` mới cộng thêm `resource_access.<OAUTH2_AUDIENCE>.roles`. **Không** gộp role của mọi client (Rule Keycloak 13.1).
- Chưa xác thực hoặc token sai → 401 `COMMON_401`. Thiếu quyền → 403 `COMMON_403`.
- Production fail-closed. Dev bypass phải bật bằng cờ riêng, bị từ chối khi `NODE_ENV=production`.
- Static API token **không** có trong 1.0.0. Service gọi service dùng client credentials của Keycloak (mục 11.3).
- Không log token, không trả nguyên lỗi `jose` ra client.

### 7.2. Public route và anonymous route

```ts
// main.ts
app.registerAnonymousRoutes(createHealthInfoRouter()); // chỉ khi thật sự cần route công khai
```

- Route công khai đặt dưới `/v1/public/**`, code nằm ở `api/anonymous/` của module.
- `registerAnonymousRoutes` chỉ mount; việc bỏ qua xác thực vẫn do `PUBLIC_ROUTES` quyết định. Khi `start()`, starter kiểm tra mọi route trong router anonymous đều khớp `PUBLIC_ROUTES`, không khớp thì từ chối khởi động.

### 7.3. Quyền: `Permissions` và `secureRoutes`

```ts
// service: common/security/Permissions.ts — nơi duy nhất ánh xạ quyền ↔ role.
export const Roles = {
  VIEWER: 'AI_SDK_VIEWER',
  OPERATOR: 'AI_SDK_OPERATOR',
  ADMIN: 'AI_SDK_ADMIN',
  SERVICE: 'AI_SDK_SERVICE',
} as const;

export const Permissions = {
  CAN_READ: anyRole(Roles.VIEWER),
  CAN_RUN_TASK: anyRole(Roles.OPERATOR, Roles.SERVICE),
  CAN_MANAGE_AGENT: anyRole(Roles.ADMIN),
} as const satisfies Record<string, Permission>;
```

```ts
// service: modules/ai-task/api/AiTaskRoutes.ts
export function createAiTaskRouter(controller: AiTaskController): Router {
  return secureRoutes({
    defaultPermission: Permissions.CAN_READ,         // tương đương @PreAuthorize mức class
    routes: [
      { method: 'get', path: '/runs', handler: controller.searchTaskRuns },
      { method: 'get', path: '/runs/:taskId', handler: controller.getTaskRun },
      { method: 'post', path: '/runs', permission: Permissions.CAN_RUN_TASK, handler: controller.startTask },
    ],
  });
}
```

- `anyRole`, `secureRoutes`, `requirePermission` thuộc core-security. Composite role do Keycloak bung ra trong token, nên quyền chỉ cần liệt kê role thấp nhất.
- `defaultPermission` là tham số bắt buộc. Quyền riêng của route **thay thế** quyền mặc định, giống `@PreAuthorize` ở method.
- Các chuỗi role trên là minh họa theo mẫu `<PREFIX>_<MỨC>` của Rule Keycloak 3. Danh sách role thật khai báo trong `server-install/platform/110-keycloak/realm/roles/`.
- Không viết `anyRole(...)` ngoài `Permissions.ts`. Quyền theo dữ liệu (chủ bản ghi, tenant) kiểm tra trong application service; bản ghi không được xem trả **404**, không trả 403 (Rule Keycloak 8).
- Test kiến trúc: router của module chỉ được tạo bằng `secureRoutes`; cấm `Router()` trần trong `api/` trừ `api/anonymous/`.

### 7.4. Validate request

Controller parse bằng schema đặt ở `api/request`, tương đương `@Valid` trên tham số controller Java:

```ts
const request = StartAiTaskRequest.schema.parse(httpRequest.body);
```

Không có middleware validate riêng. `GlobalExceptionHandler` dịch `ZodError` thành 400 `COMMON_400`, `errorMessage` liệt kê field sai (không kèm giá trị). Cross-field nghiệp vụ dùng `Ensure.isTrue` trong application service.

## 8. GlobalExceptionHandler

### 8.1. Exception contract (giống Java, đã chốt)

| Lỗi | HTTP | ErrorCode mặc định |
|---|---:|---|
| ValidationException / ZodError / JSON body sai / thiếu tham số | 400 | COMMON_400 |
| UnauthorizedException / chưa xác thực | 401 | COMMON_401 |
| ForbiddenException / thiếu quyền | 403 | COMMON_403 |
| NotFoundException / route không tồn tại | 404 | COMMON_404 |
| ConflictException | 409 | COMMON_409 |
| ExternalServiceException | 502 | COMMON_502 |
| Lỗi không dự kiến | 500 | COMMON_500 |

- `COMMON_001` (`DATA_NOT_FOUND`) có trong `CommonErrorCode` để đủ bộ với Java, đánh `@deprecated`, không dùng cho code mới.
- Mỗi exception có constructor nhận `ErrorCode` của service. HTTP status lấy từ `ErrorCode.status`. Nhờ vậy service khai báo được mã riêng với status khác bảng trên (ví dụ `424`) **mà không cần thêm exception vào core**.
- Body quá lớn (413) và media type sai (415): giữ HTTP status, dùng `COMMON_400` cho tới khi Java bổ sung mã riêng. Không tự đặt mã `COMMON_*` mới ở Node.
- 429/503/504: chưa có trong core 1.0.0. Cần thì đề xuất thêm vào `CommonErrorCode` của **cả hai** core trong cùng một release (mục 14).

`AppException` chứa `ErrorCode`, message công khai, optional cause. `ExceptionResolver` thuần chịu trách nhiệm normalize; `GlobalExceptionHandler` điều phối log và ghi response. `cause` chỉ vào log đã redact.

### 8.2. Error handler Express 5

```ts
// core-web/error/GlobalExceptionHandler.ts — minh họa.
export function createGlobalExceptionHandler(deps: ErrorHandlerDependencies): ErrorRequestHandler {
  return (error: unknown, request, response, next) => {
    if (response.headersSent) {
      next(error);
      return;
    }
    const resolved = deps.exceptionResolver.resolve(error);
    deps.logFailure(resolved, error);
    deps.responseWriter.sendError(response, resolved);
  };
}
```

- Đủ bốn tham số, đăng ký sau routes. Không trả 200 cho lỗi.
- Express 5 chuyển rejection của handler sang error middleware; không dùng `asyncHandler`. Timer, listener, job tách rời phải bắt lỗi tại biên riêng.
- Controller JSON không `try/catch`. Không log rồi rethrow qua nhiều tầng.
- Lỗi parser nhận diện theo loại đã biết; unknown error trả message an toàn 500, không dùng `error.message`.
- Handler đồng bộ, không `await` I/O (ghi request-log, gọi remote) trước khi trả response. Service cần ghi audit lỗi thì đăng ký hook `onRequestFailed` không chặn response.

## 9. ApiResponse / PageResponse / ResponseWriter (đã chốt theo Spec Java 5.1)

### 9.1. Envelope

```json
{ "traceId": "trace-001", "path": "/ai-agent-sdk-service/v1/ai/tasks/runs/task-001", "status": 200, "data": { "taskId": "task-001", "status": "RUNNING" } }
{ "traceId": "trace-001", "path": "/ai-agent-sdk-service/v1/ai/tasks/runs/task-001", "status": 404, "errorCode": "COMMON_404", "errorMessage": "AI task run not found: task-001" }
```

- Field: `traceId`, `path`, `status` (số nguyên, bằng HTTP status), `errorCode`, `errorMessage`, `data`. Field `null`/`undefined` **bị bỏ**. Không thêm `success`, `message`, `timestamp`.
- `ApiResponse.ok(data)` giống Java: không nhận status, HTTP 200. `ResponseWriter` điền `traceId`, `path` từ context và serialize đúng một lần.
- 201/202 chưa có trong Java. Không dùng cho hợp đồng mới tới khi chốt mục 14. Endpoint cũ đang trả 202 giữ nguyên cho tới khi chuyển version (mục 12.2).
- Thời điểm (`Date`) serialize bằng `formatInstant`, giống `ISO_INSTANT` của Jackson: luôn UTC `Z`, bỏ phần lẻ giây nếu bằng 0 (`2026-12-03T10:00:00Z`, `2026-12-03T10:00:00.120Z`).

```ts
// Controller — API đích.
getTaskRun = async (request: Request, response: Response) => {
  const taskId = TaskIdParam.schema.parse(request.params).taskId;
  const run = await this.queryService.getTaskRun(taskId);
  sendResponse(response, ApiResponse.ok(AiTaskRunResponse.from(run)));
};
```

`ApiResponse` ở core-common: kiểu/factory thuần, không import Express. `ResponseWriter` ở core-web, binding theo từng application qua `response.locals` (kiểu nội bộ). Không dùng singleton mutable.

### 9.2. PageResponse

```json
{
  "traceId": "trace-001",
  "path": "/ai-agent-sdk-service/v1/ai/tasks/runs",
  "status": 200,
  "data": {
    "data": [ { "taskId": "task-001", "status": "COMPLETED" } ],
    "metadata": { "totalPages": 3, "totalElements": 25, "size": 10, "currentPage": 0 }
  }
}
```

- Dạng `PageResponse` **phải giữ đúng** như trên (Spec Java: đổi tên field hoặc cách lồng là điều cấm).
- Query: `page` (0-based), `size`, `sort=<field>,<asc|desc>` (cú pháp Spring). Mặc định `page=0`, `size=10` (`PAGE_SIZE`), tối đa 100 (`MAX_PAGE_SIZE`), sort `createdAt,desc` cộng tie-breaker `_id`.
- Sort field allowlist theo tài nguyên. Không truyền raw query/sort tới Mongo.

### 9.3. Không bọc envelope

204/HEAD, file/binary, probe ở cổng management, OpenAPI document, NDJSON/SSE. Lỗi trước khi gửi header stream dùng envelope; sau khi gửi header dùng event lỗi của protocol stream.

### 9.4. Contract fixtures bắt buộc trước release

| Fixture | Đối chiếu Java ↔ Node.js |
|---|---|
| Success 200 | status, data, traceId, path có context path |
| 400 / 401 / 403 / 404 / 409 / 502 / 500 | errorCode, errorMessage, field bỏ null |
| Mã riêng của service có status ngoài bảng (424) | status, errorCode |
| Page rỗng, page đầu, page cuối | `data`, `metadata.*`, `currentPage` 0-based |
| Body hỏng / body quá lớn / media type sai | HTTP status, `COMMON_400` |
| Trace có sẵn / thiếu / không hợp lệ | Header `traceId`, generation |
| Thời gian có và không có phần lẻ giây | Chuỗi ISO giống Jackson |
| Audit create/update | `created_at`/`updated_at` BSON Date, `created_by`/`updated_by` |
| 204 / stream / file | Không bọc envelope |

Lưu fixture tại `contracts/java-parity/`, expected sinh từ core Java 1.0.0 thật. Không coi fixture viết từ Node.js là bằng chứng tương thích.

## 10. CoreStarter

### 10.1. Public API

```ts
export interface Application {
  readonly router: Router;                       // route đã qua AuthenticationFilter
  registerAnonymousRoutes(router: Router): void;  // chỉ đường dẫn khớp PUBLIC_ROUTES
  registerReadinessCheck(name: string, check: () => Promise<boolean>): void;
  onShutdown(close: () => void | Promise<void>): void;
  start(): Promise<void>;
  stop(): Promise<void>;
}

export function createApplication(config: CoreProperties): Application;
```

`createApplication` không listen, không mở kết nối. `start()` kiểm tra anonymous routes, readiness bắt buộc, rồi listen hai cổng. `stop()` idempotent, có deadline.

### 10.2. Cổng, probe, metrics (Rule Deploy 5.1, 5.2)

| Cổng | Biến | Mặc định | Nội dung | Ra ngoài cụm |
|---|---|---|---|---|
| http | `SERVER_PORT` | 8080 | API dưới `CONTEXT_PATH` | Có, qua Ingress |
| management | `MANAGEMENT_PORT` | 8081 | `/actuator/health/liveness`, `/actuator/health/readiness`, `/actuator/prometheus` | Không |

- Liveness chỉ phản ánh process sống. Readiness gồm readiness check đã đăng ký và trạng thái shutdown.
- Response probe chỉ có `{"status":"UP"}` hoặc `{"status":"DOWN"}`, không lộ cấu hình (giống `show-details: never`).
- Metrics Prometheus qua `prom-client`: request count/latency theo method, route template, status; event loop lag; heap. Không dùng taskId/userId làm label.
- OpenAPI: `/v3/api-docs` và `/swagger-ui` trên cổng http, chỉ bật khi `SWAGGER_ENABLED=true` (chỉ dev).

### 10.3. Wiring nội bộ

```ts
// CreateApplication.ts — pseudocode.
app.use(createRequestContextFilter(context, config.web));
app.use(bindResponseWriter(responseWriter));
app.use(createRequestLoggingFilter({ context, logger }));
app.use(createCorsFilter(config.web.cors));
app.use(express.json({ limit: config.web.bodyLimit }));
app.use(createAuthenticationFilter({
  config: config.security,
  publicRoutes: config.security.publicRoutes,
  onAuthenticated: principal => context.setPrincipal(principal),
}));
app.use(config.web.contextPath, anonymousRouter, protectedRouter);
app.use(createNotFoundHandler());
app.use(createGlobalExceptionHandler(errorDependencies));
```

Thứ tự này là bắt buộc. Đổi vị trí body parser (ví dụ sau auth để chống tải) phải cập nhật tài liệu này và test trong cùng PR, không đổi riêng từng service.

### 10.4. Service sử dụng

```ts
// main.ts — composition root.
const config = loadConfig(process.env);
const app = createApplication(config.core);
try {
  const mongo = await connectMongo(config.mongo);
  app.onShutdown(() => mongo.close());
  app.registerReadinessCheck('mongo', () => mongo.ping());
  await registerModules(app, mongo, config);
  await app.start();
} catch (error) {
  await app.stop().catch(cleanupError => reportStartupCleanupFailure(cleanupError));
  throw error;
}
```

Shutdown giống Rule Deploy 5.4: nhận SIGTERM → readiness DOWN → ngừng nhận request mới → drain có deadline 30 giây → đóng dependency → flush log. Deployment đặt `terminationGracePeriodSeconds: 45` và `preStop` ngủ 5 giây.

## 11. Cấu hình, audit và gọi service khác

### 11.1. Tên biến môi trường (dùng chung với Java)

| Nhóm | Biến | Ghi chú |
|---|---|---|
| Ứng dụng | `APP_NAME`, `CONTEXT_PATH`, `SERVER_PORT`, `MANAGEMENT_PORT`, `TIME_ZONE=UTC`, `LOG_LEVEL` | `APP_NAME` dùng cho log, data stream, metrics |
| Bảo mật | `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE`, `PUBLIC_ROUTES`, `CORS_ALLOWED_ORIGINS`, `SECURITY_CLIENT_ROLES_ENABLED` | Issuer, audience không có mặc định. CORS liệt kê domain cụ thể, cấm `*` |
| Phân trang | `PAGE_SIZE=10`, `MAX_PAGE_SIZE=100` | |
| OpenAPI | `SWAGGER_ENABLED`, `OPENAPI_TITLE`, `OPENAPI_DESCRIPTION`, `OPENAPI_VERSION` | |
| Log | `LOG_HIGH_DURATION_MS` (mặc định 3000), `LOG_ELASTIC_ENABLED`, `LOG_ELASTIC_URL`, `LOG_ELASTIC_USERNAME`, `LOG_ELASTIC_PASSWORD` | Bỏ `LOG_ELASTIC_BASE_URL`, `LOG_ELASTIC_SSL_SKIP_VERIFY`, `LOG_ELASTIC_TIME_ZONE` |
| Mongo | `MONGODB_URI` (Secret), `MONGODB_DB` | Mỗi service một user DB |
| Service client | `SERVICE_CLIENT_ID`, `SERVICE_CLIENT_SECRET`, `SERVICE_CLIENT_TOKEN_URI` | Client Keycloak của chính service |

Bảng đầy đủ (mặc định, ConfigMap hay Secret, property Java tương ứng) ở Rule Deploy 3.6; bảng trên chỉ là tóm tắt. Mapping env → typed config ở composition root, validate bằng Zod lúc startup. Boolean/number parse nghiêm ngặt. Không ghi giá trị secret vào thông báo lỗi.

### 11.2. Mongo audit (giống `AuditableEntity` Java)

- Tên field trong Mongo: `created_at`, `updated_at`, `created_by`, `updated_by` (giống Java). Model trong code dùng camelCase; mapping tại persistence.
- `AuditFields` không bao gồm ID. Document có `_id` nghiệp vụ không phải ObjectId dùng các field audit này và tự khai báo `_id`; `AuditableEntity` chỉ dùng khi document theo quy ước ID của core. Cách này tương ứng với `AuditFields` và `AuditableEntity extends AuditFields` ở Java.
- Thời điểm lưu BSON Date (UTC). `created_*` không đổi khi update. Job nền không có người dùng ghi `service-account-<APP_NAME>`, giống `AuditorAware` của Java (Spec Java 4.4).
- Field nghiệp vụ khác dùng camelCase (giống Spring Data mặc định). Collection đã do service Java tạo thì theo đúng tên field đang có.

### 11.3. Core-client (giống `core-client` Java)

- Chế độ theo từng client: `SERVICE`, `FORWARD`, `NONE` (Rule Keycloak 7.1). Thiếu cấu hình thì ném lỗi, không fallback sang `NONE`.
- `SERVICE`: token client_credentials của chính service, cache tới trước expiry 30 giây, retry 3 lần (500 ms, nhân đôi), hết lượt ném `ExternalServiceException`. Gửi kèm header `traceId`, `userId`, `username` của người khởi xướng nếu có.
- `FORWARD`: chuyển token người dùng, chỉ trong request HTTP; job nền không dùng.
- `HttpErrorDecoder`: remote trả 4xx có envelope → ném lại `AppException` cùng status và `errorCode`; 5xx/timeout/body hỏng → `ExternalServiceException` (502), giữ cause.
- Timeout mặc định: connect 5 s, read 30 s. Không log body request/response; chỉ log method, url (không query), status, durationMs.
- Callback URL do client nhập: allowlist đích, ràng buộc credential với đích, kiểm soát redirect và SSRF tại adapter của service.

## 12. Kế hoạch refactor và migration

### 12.1. Core lib hiện tại (0.1.0 → 1.0.0)

Repo `devToolApplication/develop-tool-nodejs-core-lib`, `main`, commit `2812c236`. Kiểm tra lại HEAD trước khi sửa.

Thực trạng cần biết:
- Tên package `@devToolApplication/...` có chữ hoa, npm không nhận cho package mới. Workflow publish mỗi lần push, không bump version, không chạy test. Coi như **chưa có bản phát hành dùng được**.
- `ai-agent-sdk-service` không import core lib. Không cần facade tương thích. Trước khi xóa package cũ trên registry (nếu có), kiểm tra không còn consumer khác.

| Source cũ | Đích | Việc phải làm |
|---|---|---|
| `src/errors/index.ts` (`HttpError`, `BusinessError`) | core-common/error | Thay bằng `AppException` + exception chuẩn + `CommonErrorCode` |
| `src/auth/jwtValidator.ts` | core-security/jwt | Issuer/audience bắt buộc, RS256, role từ `realm_access` |
| `src/auth/keycloakTokenService.ts` | core-client | Timeout, cache, retry có giới hạn |
| `src/database/mongoClient.ts` | core-mongo | Không trả `undefined`; ping; audit helper |
| `src/logging/logger.ts` | core-logging | Bỏ `setLogLevel` toàn cục; factory; redact; transport bounded |
| `src/logging/requestContext.ts` | core-logging/context | Bỏ index signature `[key: string]: unknown`; thêm `hasRole`, `isServiceAccount` |
| `src/utils/index.ts` | core-common/util, core-logging | `isBlank` → `TextUtils`; `generateTraceId` → `TraceId`; **bỏ `md5`**; `sha256` chỉ giữ nếu có ≥ 2 service dùng |
| `package.json` dependency `express` | — | Bỏ khỏi gói cũ (không dùng) |
| README hỏng mã hoá | README từng package | Viết lại UTF-8, liệt kê đủ biến môi trường |
| Workflow publish | CI + release | Node 24, PR chạy lint/test/build, publish theo tag `vX.Y.Z` theo DAG |

### 12.2. AI Agent SDK Service

Đã chuyển sang `specs/ai-agent-sdk-service-migration.md`. Mục này giữ số để các dẫn chiếu không đổi.

### 12.3. Thứ tự PR (dùng chung cho cả ba tài liệu)

| PR | Nội dung | Điều kiện hoàn thành |
|---|---|---|
| 0 | Lấy fixture từ snapshot test của core Java (Spec Java 5.1; dùng `1.0.0-RC1` nếu chưa có `1.0.0`), chốt các mục còn mở ở mục 14 | Fixture có trong `contracts/java-parity/` |
| 1 | Workspace, CI, core-common, core-logging | Build/test pass, không side effect khi import |
| 2 | Core-web | Integration test + fixture Java pass |
| 3 | Core-security (+ `/testing`) | 401/403, audience, realm role, public route, service account header |
| 4 | Core-starter | Thứ tự middleware, cổng management, probe, shutdown |
| 5 | Core-mongo, core-client, publish pipeline | Audit field, auth modes, tarball consumer |
| 6 | Migrate `ai-agent-sdk-service` cùng `ai-agent-mcrs` | Contract test giữa hai service pass |
| 7 | Xóa đường dẫn và code cũ | Không còn consumer đường dẫn cũ |

Bản vá bảo mật cho service cũ (auth fail-open, callback, workspace, tài khoản admin Keycloak) phát hành độc lập, không chờ core.

## 13. Test và checklist nghiệm thu

### 13.1. Test matrix

| Nhóm | Case bắt buộc |
|---|---|
| Architecture | Không vòng dependency; common không import Express/Mongo; router module chỉ tạo bằng `secureRoutes` |
| RequestContext | ≥ 2 request đồng thời không lẫn actor/trace; header `userId` chỉ nhận từ service account |
| Access log | Đúng một log; abort phân biệt; không body/secret; transport lỗi không treo HTTP |
| Authentication | Thiếu/invalid/expired token; sai issuer/audience/thuật toán; thiếu audience không khởi động; client role không được tính |
| Permission | Mỗi endpoint: không token 401, thiếu role 403, đúng role 2xx (`jwtWithRoles`) |
| Public route | Route anonymous không khớp `PUBLIC_ROUTES` → không khởi động; `PUBLIC_ROUTES` chứa `/actuator/**` → không khởi động |
| Global handler | AppException, ZodError, JSON hỏng, 404, unknown error, cause không lộ, mã riêng status 424 |
| ResponseWriter | Envelope 200, lỗi, bỏ null, `path` có context path, thời gian ISO giống Jackson |
| Pagination | `PageResponse` giống fixture Java; mặc định 10; max 100; sort allowlist |
| Management | Probe trên 8081; readiness DOWN khi shutdown; probe không lộ chi tiết |
| Audit | `created_at`/`created_by` không đổi khi update |
| HTTP client | Timeout, retry, auth mode, gửi `traceId`/`userId`, decode envelope remote |
| Publish | Tarball cài được ở consumer sạch; tên package chữ thường |

### 13.2. Checklist chặn review

- [ ] File/tên theo bảng 3.1; một implementation cho mỗi cross-cutting concern.
- [ ] Envelope, `PageResponse`, mã lỗi, header `traceId`, `path` khớp fixture Java.
- [ ] Public route chỉ từ `PUBLIC_ROUTES`; mọi route khác có quyền qua `secureRoutes`.
- [ ] Audience bắt buộc; role chỉ từ `realm_access`; danh tính chỉ từ token đã verify (ngoại lệ service account).
- [ ] Cổng 8080/8081, probe, metrics, Swagger theo cấu hình.
- [ ] Biến môi trường đúng tên mục 11.1; không URL hạ tầng mặc định.
- [ ] Không side effect khi import; không singleton mutable.
- [ ] Migration có kế hoạch đồng bộ với `ai-agent-mcrs`.

## 14. Quyết định còn mở trước khi phát hành

| Quyết định | Đề xuất | Cần ai chốt |
|---|---|---|
| 201/202 cho JSON thành công | Thêm `ApiResponse.created/accepted` vào **cả hai** core, hoặc giữ 200 cho mọi thành công như Java hiện tại | Chủ dự án + core Java |
| Mã `COMMON_*` cho 413/415/429/503/504 | Chỉ thêm khi Java thêm cùng release; trước đó 413/415 dùng `COMMON_400` | Chủ dự án + core Java |
| Đường dẫn API của `ai-agent-sdk-service` | `/v1/internal/ai/tasks/**`, role `AI_SDK_SERVICE` cho service account `ai-agent-mcrs` | Chủ dự án |
| Truy cập DB `ai-agent-mcrs` | User Mongo đọc riêng hoặc API internal của `ai-agent-mcrs` | Chủ dự án |
| Giải mã secret | Bỏ ECB cùng đợt với `ai-agent-mcrs` | Chủ dự án + `ai-agent-mcrs` |
| Version/scope npm và quyền GitHub Packages | `@devtoolapplication/*`, kiểm tra quyền đọc từ CI service | Chủ dự án |
| Tiền tố role của `ai-agent-sdk-service` | `AI_SDK` (Rule Keycloak 3.1 bản mới) | Chủ dự án |
| Thời điểm core Java phát hành RC để lấy fixture | Theo Spec Java mục 7, bước 5 | Chủ dự án |

Đồng bộ logic và hợp đồng ở biên; implementation bên trong được phép tự nhiên theo Node.js.


---

# Phụ lục B. Thiết kế từng package, build và publish

> Repository: `devToolApplication/develop-tool-nodejs-core-lib`  
> Phiên bản đích: **1.0.0** · 03/12/2026  
> Stack: Node.js 24 LTS, TypeScript 5.x strict, ESM/NodeNext, Express 5, Zod 4, MongoDB driver, npm Workspaces, GitHub Packages.

Phụ lục này giữ nguyên nội dung thiết kế package. Khi phụ lục và phần chính khác nhau về tên file, public API, hợp đồng HTTP hoặc thứ tự PR, **phần chính thắng**.

## B.1. Mục tiêu và phạm vi

### B.1.1. Mục tiêu

- Một HTTP service mới chỉ cần `core-starter` và các package công nghệ thực sự sử dụng.
- Java và Node.js thống nhất tên module, khái niệm, response, mã lỗi, phân trang, audit và cách tổ chức code để chuyển stack không phải học lại kiến trúc.
- Core chịu trách nhiệm hạ tầng dùng chung; service chỉ chịu trách nhiệm nghiệp vụ, repository, adapter và cấu hình riêng.
- Không kéo MongoDB/Redis/Kafka vào service không dùng; không kết nối mạng khi import package.
- Dùng explicit bootstrap và dependency injection qua constructor/factory; không tạo DI container, decorator hay cơ chế auto-discovery để mô phỏng Spring.

### B.1.2. Đối chiếu Java và Node.js

| Java | Node.js |
|---|---|
| `develop-tool-core-parent` | Workspace root quản lý build nội bộ, fixed-version release quản lý phiên bản core |
| `core-common` | `core-common` |
| `core-starter` | `core-starter` |
| `core-mongo` | `core-mongo` |
| `core-client` | `core-client` |
| `core-redis` | `core-redis` |
| `core-kafka` | `core-kafka` |
| `core-jpa` | Không áp dụng; chỉ thêm package SQL khi có nhu cầu thật |
| Spring auto-configuration | `createApplication()` và composition root |
| `@RestControllerAdvice` | `GlobalExceptionHandler` (core-web) |
| `@PreAuthorize` + `Permissions` | `secureRoutes` + `Permissions` (core-security + service) |
| Actuator trên cổng 8081 | `ManagementServer` (core-starter) |
| `RequestContext`, auditing | AsyncLocalStorage, audit helper tường minh |
| Maven BOM | Không có tương đương trực tiếp; fixed version + lockfile + CI |

Bảng đối chiếu chi tiết từng thành phần nằm ở mục 2.

`core-web`, `core-security`, `core-logging` là các package cấu thành starter bên Node.js. Chúng có thể được dùng độc lập khi cần; HTTP service thông thường chỉ import các public re-export của starter.

### B.1.3. Phạm vi phát hành đầu tiên

| Package | 1.0.0 | Vai trò |
|---|---|---|
| `core-common` | Có | Nền tảng thuần |
| `core-logging` | Có | Log, trace, context |
| `core-web` | Có | Express và HTTP contract |
| `core-security` | Có | JWT và permission |
| `core-starter` | Có | Lắp ghép các package trên |
| `core-mongo` | Có | MongoDB connection và auditing |
| `core-client` | Có | HTTP client và Keycloak token |
| `core-redis` | Chưa | Cache; chỉ làm khi có service cần |
| `core-kafka` | Chưa | Messaging; chỉ làm khi có service cần |

Không tạo package rỗng để đủ sơ đồ. Không đưa queue nghiệp vụ, AI runtime, agent SDK, callback delivery nghiệp vụ, collection hay quyền riêng vào core.

## B.2. Cấu trúc monorepo

```text
develop-tool-nodejs-core-lib/
├── README.md
├── package.json                    # private: true, npm workspaces
├── package-lock.json               # Một lockfile duy nhất
├── tsconfig.base.json              # Compiler options chung
├── tsconfig.json                   # TypeScript project references
├── eslint.config.js
├── .dependency-cruiser.cjs
├── .npmrc                         # Chỉ registry config, không token thật
├── .github/workflows/
│   ├── ci.yml
│   └── npm-publish.yml
├── scripts/
│   ├── CheckCoreVersions.mjs
│   └── ReleaseCore.mjs
├── specs/
│   └── nodejs-core-lib-java-parity-refactor.md
├── contracts/
│   └── java-parity/               # Fixture sinh từ core Java 1.0.0 (mục 9.4)
│       ├── api-response.schema.json
│       ├── page-response.schema.json
│       └── fixtures/
└── packages/
    ├── core-common/
    ├── core-logging/
    ├── core-web/
    ├── core-security/
    ├── core-starter/
    ├── core-mongo/
    └── core-client/
    # core-redis, core-kafka: thêm sau khi có nhu cầu
```

Mỗi package có cấu trúc thống nhất:

```text
packages/core-mongo/
├── package.json
├── tsconfig.json
├── README.md
├── src/
│   ├── index.ts                   # Public API duy nhất
│   ├── config/
│   │   └── MongoProperties.ts
│   ├── connection/
│   │   ├── MongoConnection.ts
│   │   └── MongoConnectionFactory.ts
│   └── audit/
│       ├── AuditableEntity.ts
│       └── AuditFields.ts
└── test/
    ├── AuditFields.test.ts
    └── MongoConnectionFactory.test.ts
```

Tên file PascalCase theo rule Java, tên thư mục chữ thường, số ít theo nhóm chức năng. `index.ts`, `package.json`, config file chuẩn là ngoại lệ. Core là thư viện kỹ thuật, không phải service nghiệp vụ nên không ép mọi package có `api/application/domain/infrastructure` rỗng. Nếu một service sử dụng core, cấu trúc nghiệp vụ của service vẫn tuân thủ `backend-nodejs-coding-rules.md`.

## B.3. Hướng phụ thuộc và quy tắc public API

### B.3.1. Dependency graph (PHẢI)

Mũi tên A → B nghĩa là A phụ thuộc B.

```mermaid
flowchart TD
  S[HTTP service] --> ST[core-starter]
  S --> M[core-mongo]
  S --> CL[core-client]
  ST --> W[core-web]
  ST --> SEC[core-security]
  ST --> L[core-logging]
  ST --> C[core-common]
  W --> L
  W --> C
  SEC --> C
  L --> C
  M --> C
  CL --> C
```

| Package | Core dependency được phép | Dependency kỹ thuật chính |
|---|---|---|
| common | Không | Không cần thư viện runtime ngoài JDK tương đương của Node/JS |
| logging | common | Node.js AsyncLocalStorage, console, transport được chọn |
| web | common, logging | Express 5, Zod 4 |
| security | common | jose; Express ở middleware adapter |
| starter | common, logging, web, security | Express 5, Zod, `prom-client` (metrics ở cổng management) |
| mongo | common | mongodb |
| client | common | native fetch, URL, AbortSignal |
| redis (sau) | common | Redis client |
| kafka (sau) | common | Kafka client |

Logging không phụ thuộc web/security. Security nhận principal/actor qua hợp đồng thuần; không phụ thuộc logger hoặc ghi context trực tiếp. Starter nối auth với logging context. Mongo audit nhận actor/time tường minh, không import security/logging. Client nhận trace/token provider qua tham số nếu cần, không import starter hay security middleware. Nếu cần thêm cạnh dependency, cập nhật sơ đồ và architecture test trong cùng PR.

### B.3.2. Public API

- PHẢI export có chủ đích tại `src/index.ts` và khai báo `package.json#exports`; không deep import `dist/internal` hay `src` của package khác.
- `core-starter` re-export những API thường dùng từ common/web/security/logging, không tạo bản sao type hoặc exception. Package tùy chọn không được re-export qua starter.
- Package import trực tiếp thì phải khai báo dependency trực tiếp. Trong domain thuần có thể dùng `core-common` trực tiếp, không import starter để lấy util/exception vì starter là biên HTTP.
- Không phụ thuộc npm hoisting, không dùng `instanceof` với nhiều bản core-common. CI phải kiểm tra cây dependency và đồng bộ release.
- Không import gây side effect: không đọc env, listen, kết nối DB, set global logger hay tạo timer khi module được import.
- Không dùng `BaseService`, global service locator, monkey patch, reflection mapping. Utility thuần ưu tiên function hoặc nhóm function được export rõ.

## B.4. Thiết kế chi tiết từng package

Các chữ ký ở mục này là API đề xuất. Implementation phải có test và có thể chỉnh tên nhỏ trong quá trình thiết kế chi tiết, nhưng phải giữ đúng ranh giới.

### B.4.1. `core-common` — nền tảng thuần

```text
src/
├── error/
│   ├── ErrorCode.ts
│   ├── CommonErrorCode.ts
│   ├── AppException.ts
│   ├── ValidationException.ts
│   ├── NotFoundException.ts
│   ├── ConflictException.ts
│   ├── UnauthorizedException.ts
│   ├── ForbiddenException.ts
│   └── ExternalServiceException.ts
├── response/
│   ├── ApiResponse.ts
│   └── PageResponse.ts
├── security/
│   └── Principal.ts
├── type/
│   └── Status.ts
├── util/
│   ├── Ensure.ts
│   ├── TextUtils.ts
│   ├── TimeUtils.ts
│   └── JsonCodec.ts
└── index.ts
```

| API | Trách nhiệm |
|---|---|
| `ErrorCode` | Hợp đồng `code`, `message`, `status` (HTTP status số) |
| `CommonErrorCode` | `COMMON_400/401/403/404/409/502/500`, cùng chuỗi mã với Java; `COMMON_001` giữ để đủ bộ, đánh `@deprecated` |
| `AppException` | Error có errorCode, public message và cause riêng để debug; HTTP status lấy từ `ErrorCode.status` |
| Các exception chuẩn | Validation, not found, conflict, unauthorized, forbidden, external service; mỗi loại có constructor nhận `ErrorCode` riêng của service |
| `ApiResponse<T>` | Envelope HTTP thuần, không import Express; `ok(data)` giống Java |
| `PageResponse<T>` | `{ data, metadata: { totalPages, totalElements, size, currentPage } }` giống Java (mục B.6.3) |
| `Principal` | userId, username, roles, clientId, `isServiceAccount` |
| `Status` | `ACTIVE`, `INACTIVE`, `DELETE`, cùng giá trị với Java (đã lưu trong Mongo) |
| `Ensure.found`, `Ensure.isTrue` | Guard nghiệp vụ, ném exception chuẩn |
| `TextUtils` | `normalizeCode`, `normalizeCodeOrNull`, `isBlank`, `truncate` (giống Java) |
| `TimeUtils.formatInstant` | `Date` → ISO-8601 UTC giống `ISO_INSTANT` của Jackson (bỏ phần lẻ giây bằng 0) |
| `JsonCodec` | Cùng tên method với Java: `toJson(value)`, `fromJson(json, schema)` (sai thì ném `ValidationException`), `tryParse(json)` (kết quả thất bại rõ ràng), `convert(value, schema)` (đổi document/`unknown` sang kiểu có cấu trúc). `schema` có kiểu `Schema<T> = { parse(input: unknown): T }` khai báo trong core-common, nên schema Zod dùng được mà core-common **không** import Zod |

Không có `InternalException`, `TooManyRequestsException`, `ServiceUnavailableException`, `GatewayTimeoutException` trong 1.0.0 vì cây exception Java chưa có (mục 8.1).

```ts
export interface ErrorCode {
  readonly code: string;
  readonly message: string;
  readonly status: number;
}

export function found<T>(value: T | null | undefined, resource: string, id: string): T {
  if (value == null) throw new NotFoundException(resource, id);
  return value;
}
```

`JsonCodec.tryParse` nếu cần phải trả discriminated union (`{ ok: true, value } | { ok: false, error }`), không trả undefined mơ hồ. Không tự parse JSON rồi ép `as T` để giả vờ validate. Không import Express, Zod, MongoDB, jose hay đọc context ngầm trong common.

### B.4.2. `core-logging` — logging, trace, request context

```text
src/
├── config/LoggingProperties.ts
├── context/RequestContext.ts
├── context/TraceId.ts
├── Logger.ts
├── LoggerFactory.ts
├── transport/ConsoleTransport.ts
├── transport/ElasticsearchTransport.ts
├── transport/LogRedactor.ts
└── index.ts
```

- `createLoggerFactory(config)` tạo factory có lifecycle; `createLogger(name)` lấy logger theo tên thông qua factory, không thay global state tùy ý.
- `RequestContext` dựa trên một AsyncLocalStorage instance của runtime: `current()`, `traceId()`, `userId()`, `username()`, `requireUserId()`, `hasRole(role)`, `isServiceAccount()` (mục 5.1). Tách actor context giữa các request đồng thời.
- Context chứa traceId, method, path (gồm context path), principal đáng tin. Không giữ Request/Response object hoặc token. Job nền chạy context riêng qua `RequestContext.runJob(...)`.
- Console mặc định bật; Elasticsearch mặc định tắt, chỉ một biến `LOG_ELASTIC_URL`, không URL mặc định. Giống Java: gửi `_bulk` (tối đa 500 dòng hoặc 2 giây), data stream `logs-<APP_NAME>-default`, retry có giới hạn, không có tùy chọn bỏ kiểm tra TLS (CA nạp qua `NODE_EXTRA_CA_CERTS`). Queue có giới hạn, báo dropped logs, flush khi shutdown.
- Tên logger: `<module>.<ClassName>` (ví dụ `ai-task.AiTaskRunner`); tên service là field riêng `service`, không ghép vào tên logger.
- Redact authorization, cookie, token, password, client secret, API key; không log raw prompt/body/stdout mặc định. Không log stacktrace hoặc nội dung nhạy cảm ra client.
- Log message tiếng Anh: `TASK_STARTED taskId=...`; fields structured và traceId tự gắn qua context. Core không chứa event nghiệp vụ.

### B.4.3. `core-web` — Express và HTTP

```text
src/
├── config/WebProperties.ts
├── filter/RequestContextFilter.ts
├── filter/RequestLoggingFilter.ts
├── filter/CorsFilter.ts
├── error/ExceptionResolver.ts
├── error/GlobalExceptionHandler.ts
├── error/NotFoundHandler.ts
├── response/ResponseWriter.ts
├── pagination/PageRequest.ts
├── pagination/PageRequestSchema.ts
└── index.ts
```

| API | Trách nhiệm |
|---|---|
| `createRequestContextFilter(...)` | Đọc/sinh trace từ header `traceId`, trả header `traceId`, chạy request trong AsyncLocalStorage |
| `createRequestLoggingFilter(...)` | Log thời lượng/status một lần; không lưu body |
| `createCorsFilter(...)` | Allowlist từ `CORS_ALLOWED_ORIGINS`, cấm `*` khi có credentials |
| `createGlobalExceptionHandler(...)` | Dịch AppException, ZodError, lỗi parse JSON và lỗi bất ngờ thành envelope |
| `createNotFoundHandler()` | 404 `COMMON_404` cho route không có |
| `sendResponse(response, apiResponse)` | Gửi envelope; bổ sung trace/path từ context; HTTP status = `status` trong envelope |
| `PageRequestSchema`, `parsePageRequest` | `page` 0-based, `size` mặc định `PAGE_SIZE` (10), tối đa `MAX_PAGE_SIZE` (100), `sort=field,dir` cú pháp Spring; nhận allowlist sort từ service |

Không có middleware validate riêng: controller parse bằng Zod (mục 7.4).

Express 5 nhận Promise rejection từ async handler; không tạo `asyncHandler` chỉ để bọc Promise. Middleware lỗi phải có đủ bốn tham số `(error, request, response, next)`; nếu `headersSent` thì chuyển lỗi cho handler thích hợp, không ghi JSON lần hai. Streaming xử lý protocol riêng; chỉ đưa writer/heartbeat dùng chung vào web khi có đủ nhu cầu, không đưa replay task nghiệp vụ vào đây.

### B.4.4. `core-security` — JWT, xác thực, phân quyền

```text
src/
├── config/SecurityProperties.ts
├── model/AuthContext.ts
├── jwt/JwtValidator.ts
├── jwt/KeycloakClaimsMapper.ts
├── filter/AuthenticationFilter.ts
├── filter/PublicRouteMatcher.ts
├── permission/PermissionGuard.ts
├── testing/TestTokens.ts          # export qua subpath "./testing", chỉ dùng trong test
└── index.ts
```

- `JwtValidator.verify(token)` verify signature/JWKS, issuer, **audience bắt buộc**, expiry, thuật toán `RS256`. Không chỉ decode JWT. Timeout/cache JWKS có giới hạn. Thiếu `OAUTH2_ISSUER_URI` hoặc `OAUTH2_AUDIENCE` → không khởi động.
- `KeycloakClaimsMapper`: role chỉ từ `realm_access.roles`; cộng `resource_access.<OAUTH2_AUDIENCE>.roles` khi bật `SECURITY_CLIENT_ROLES_ENABLED`. Không gộp role của mọi client (Rule Keycloak 13.1). userId/username theo thứ tự claim của Java (mục 5.2).
- `createAuthenticationFilter(config, { onAuthenticated })`: bỏ qua xác thực chỉ khi request khớp `PUBLIC_ROUTES`; header `userId`/`username` chỉ được nhận khi principal là service account.
- `anyRole(...roles)`, `secureRoutes({ defaultPermission, routes })`, `requirePermission(permission)`: quyền mặc định cho nhóm route (như `@PreAuthorize` mức class), route có quyền riêng thì thay thế (mục 7.3). Thiếu auth 401, thiếu quyền 403. Ownership/tenant do service kiểm tra; bản ghi không được xem trả 404.
- Production fail-closed. Dev bypass chỉ với cờ riêng, bị từ chối khi `NODE_ENV=production`.
- **Không có static API token** trong 1.0.0. Service gọi service dùng client credentials Keycloak.
- `testing`: `createTestJwks()`, `jwtWithRoles(...roles)`, `createTestSecurityConfig()` để mọi service viết test 401/403/2xx giống nhau (Rule Keycloak 11).
- `Permissions.ts` thuộc `common/security` của service, là nơi duy nhất gọi `anyRole`.

### B.4.5. `core-starter` — lắp ghép HTTP service

```text
src/
├── config/CoreProperties.ts
├── config/CorePropertiesSchema.ts
├── bootstrap/Application.ts
├── bootstrap/CreateApplication.ts
├── lifecycle/ShutdownRegistry.ts
├── lifecycle/Readiness.ts
├── management/ManagementServer.ts
└── index.ts
```

Starter validate core config, khởi tạo logging/context và Express, lắp middleware, cho service đăng ký route/dependency lifecycle, start/stop server. Không tự kết nối MongoDB/Redis, scan module hay chạy job nghiệp vụ.

```ts
export interface Application {
  readonly router: Router;                       // route đã qua AuthenticationFilter
  registerAnonymousRoutes(router: Router): void;  // chỉ đường dẫn khớp PUBLIC_ROUTES
  onShutdown(close: () => void | Promise<void>): void;
  registerReadinessCheck(name: string, check: () => Promise<boolean>): void;
  start(): Promise<void>;
  stop(): Promise<void>;
}

export function createApplication(config: CoreProperties): Application;
```

- `router` mount dưới `CONTEXT_PATH`, đã qua xác thực. Route anonymous chỉ được bỏ qua xác thực khi khớp `PUBLIC_ROUTES`; mọi pattern trong `PUBLIC_ROUTES` phải bắt đầu bằng literal `/v1/public/`, không có segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`. `start()` từ chối khởi động nếu có route anonymous không khớp hoặc có pattern ngoài tiền tố này.
- `createApplication` không listen, không mở kết nối ngoài. `start()` finalize middleware, chạy readiness bắt buộc, listen cổng http (`SERVER_PORT`, mặc định 8080) và management (`MANAGEMENT_PORT`, mặc định 8081).
- `ManagementServer` (cổng 8081, không ra Ingress): `/actuator/health/liveness`, `/actuator/health/readiness` (chỉ trả `{"status":"UP"|"DOWN"}`), `/actuator/prometheus` (`prom-client`). Đường dẫn giống Java để dùng chung mẫu Deployment của Rule Deploy 5.6.
- OpenAPI `/v3/api-docs`, `/swagger-ui` trên cổng http, chỉ khi `SWAGGER_ENABLED=true`.
- Không register route sau start; `stop()` idempotent, đóng resource theo thứ tự ngược đăng ký với deadline 30 giây.

### B.4.6. `core-mongo` — connection và auditing

```text
src/
├── config/MongoProperties.ts
├── connection/MongoConnection.ts
├── connection/MongoConnectionFactory.ts
├── audit/AuditableEntity.ts
├── audit/AuditFields.ts
└── index.ts
```

```ts
export interface MongoConnection {
  readonly client: MongoClient;
  readonly db: Db;
  close(): Promise<void>;
}

// Kiểu dùng trong code (camelCase).
export interface Auditable {
  createdAt: Date;
  updatedAt: Date;
  createdBy: string;
  updatedBy: string;
}

// Tên field trong Mongo, giống AuditableEntity của Java.
export const AUDIT_FIELD_NAMES = {
  createdAt: 'created_at',
  updatedAt: 'updated_at',
  createdBy: 'created_by',
  updatedBy: 'updated_by',
} as const;
```

- `connectMongo(config)` mở một pool theo config, ping nếu cần readiness, lỗi thì đóng resource đã mở và ném lại. Không trả undefined nếu DB bắt buộc.
- Validate URI/db name/timeout/pool size; không log URI có credential; không fallback in-memory. Test/dev muốn in-memory thì inject repository fake ở service.
- `AuditFields.forCreate(actor, now)` và `AuditFields.forUpdate(actor, now)` trả document field cần ghi (`created_at`, `updated_at`, `created_by`, `updated_by`); update không đụng `created_*`. Job nền không có người dùng dùng actor `service-account-<APP_NAME>`, giống `AuditorAware` của Java (Spec Java 4.4); không tự giả user.
- Date lưu BSON Date UTC, serialize API bằng `TimeUtils.formatInstant`. Không dùng chuỗi ngày cho index mới.
- Field nghiệp vụ khác dùng camelCase như Spring Data mặc định. Collection đã do service Java tạo thì giữ đúng tên field đang có.
- Repository, collection/index, entity nghiệp vụ, filter, schema migration nằm ở service. Không làm generic CRUD repository chỉ để bọc driver.
- Transaction: service quyết định boundary, truyền session rõ vào repository; chỉ thêm helper transaction khi có nhu cầu dùng chung, kiểm tra topology hỗ trợ, không gọi HTTP trong transaction.

### B.4.7. `core-client` — gọi HTTP và lấy token

```text
src/
├── config/ClientProperties.ts
├── http/HttpClient.ts
├── http/HttpRequest.ts
├── http/HttpErrorDecoder.ts
├── http/RetryPolicy.ts
├── security/KeycloakTokenService.ts
├── security/TokenProvider.ts
├── security/TokenCache.ts
└── index.ts
```

```ts
export interface TokenProvider {
  getToken(): Promise<string>;
}

export interface HttpClient {
  request(request: HttpRequest): Promise<HttpResult>;
}
```

`HttpResult` chứa status, headers và body đã giới hạn/đọc theo chế độ yêu cầu; JSON trả `unknown` rồi adapter service validate. Timeout bao gồm đọc response, kết hợp AbortSignal từ caller. Không trả raw SDK response làm hợp đồng nghiệp vụ.

- Mỗi client có base URL, timeout (mặc định connect 5 s, read 30 s như Java), max response size, auth mode `SERVICE | FORWARD | NONE` và retry policy riêng. Thiếu cấu hình auth thì ném lỗi, không fallback sang `NONE`.
- `SERVICE`: client credentials của chính service (`SERVICE_CLIENT_ID`, `SERVICE_CLIENT_SECRET`); cache tới trước expiry 30 giây, chống refresh stampede; lấy token retry 3 lần (500 ms, nhân đôi), hết lượt ném `ExternalServiceException`. `FORWARD`: chuyển token người dùng, chỉ trong request HTTP. `NONE`: không gắn auth.
- Gửi kèm header `traceId`, và `userId`/`username` của người khởi xướng nếu có, giống Feign interceptor của Java. Phía nhận chỉ tin header danh tính khi người gọi là service account.
- `HttpErrorDecoder` giống `ErrorDecoder` Java: remote trả 4xx có envelope → ném lại `AppException` cùng status và `errorCode`; 5xx, timeout, body hỏng → `ExternalServiceException` (502), giữ cause. Adapter quyết định khi cần hiểu 404 khác đi.
- Không log body request/response; chỉ log method, url (không query), status, durationMs.
- Retry request nghiệp vụ chỉ cho thao tác idempotent, lỗi tạm thời, có giới hạn và jitter; không retry POST side effect nếu không có idempotency contract.
- TLS verify mặc định. Redirect mặc định không tự theo khi có credential; nếu cho phép phải kiểm tra đích từng hop. Không gửi token đến URL tùy ý của user.
- Core cung cấp cơ chế giới hạn đích; service cấu hình allowlist, secret ownership và callback destination policy; với URL động cần kiểm soát DNS/IP/redirect/egress và chống SSRF. Không đưa URL callback nghiệp vụ vào core.

### B.4.8. `core-redis` và `core-kafka` — giai đoạn sau

| Package | API dự kiến | Điều không làm |
|---|---|---|
| `core-redis` | `Cache`, `RedisCache`, `RedisProperties`, TTL theo namespace, connect/close | Không cache hai tầng tự động, không đưa Redis key riêng service vào core |
| `core-kafka` | `EventPublisher`, producer/consumer lifecycle, config và delivery error | Không chứa topic riêng, payload nghiệp vụ, tự chạy consumer ngay khi import |

Chỉ đưa tên cache thực sự dùng chung giữa ≥2 service vào hợp đồng chung được review. Kafka topic/schema nghiệp vụ do service sở hữu; retry/DLQ/idempotency phải có hợp đồng rõ khi triển khai. Không hứa exactly-once mặc định.

## B.5. Bootstrap và vòng đời service

### B.5.1. Luồng chuẩn

```mermaid
flowchart TD
  A[Validate config] --> B[Create application + logger]
  B --> C[Connect required dependencies]
  C --> D[Inject repositories / adapters / services]
  D --> E[Register public and authenticated routes]
  E --> F[Finalize middleware + verify readiness]
  F --> G[Listen and mark ready]
  G --> H[Shutdown signal]
  H --> I[Mark not ready / stop accepting work]
  I --> J[Drain HTTP and registered jobs with deadline]
  J --> K[Close dependencies then flush logging]
```

Middleware thứ tự (chi tiết ở mục 4 và 10.3): `RequestContextFilter` → `RequestLoggingFilter` → `CorsFilter` → body parser có limit → `AuthenticationFilter` (bỏ qua đúng `PUBLIC_ROUTES`) → route dưới `CONTEXT_PATH` với quyền theo `secureRoutes` → `NotFoundHandler` → `GlobalExceptionHandler`. Parse body lỗi vẫn có trace. Probe nằm ở cổng management, không đi qua chuỗi này. OpenAPI chỉ bật khi `SWAGGER_ENABLED=true`.

### B.5.2. Ví dụ service sử dụng

```ts
// src/main.ts — minh họa API đích
import { createApplication } from '@devtoolapplication/core-starter';
import { connectMongo } from '@devtoolapplication/core-mongo';
import { loadConfig } from './common/config/ServiceProperties.js';
import { registerModules } from './app.js';

const config = loadConfig(process.env);
const app = createApplication(config.core);

try {
  const mongo = await connectMongo(config.mongo);
  app.onShutdown(() => mongo.close());
  app.registerReadinessCheck('mongo', () => mongo.ping());
  // Repository bắt buộc phải chuẩn bị index hoặc xác nhận migration trước start.
  await registerModules(app, mongo, config);
  await app.start();
} catch (error) {
  // Giữ nguyên lỗi gốc nếu cleanup cũng thất bại.
  await app.stop().catch(cleanupError => reportStartupCleanupFailure(cleanupError));
  throw error;
}
```

Deployment theo Rule Deploy 5.4–5.6: cổng `http` 8080 và `management` 8081, startup/liveness probe `/actuator/health/liveness`, readiness probe `/actuator/health/readiness`, `terminationGracePeriodSeconds: 45`, `preStop` ngủ 5 giây.

`app.ts` là composition của routes, không listen. Service đăng ký runner/queue shutdown riêng. Shutdown PHẢI ngừng nhận job mới, mark not ready, drain có deadline, đóng HTTP connections, Mongo/client rồi flush log. Xử lý SIGTERM/SIGINT một lần tại bootstrap; không gọi `process.exit(0)` khi task/persistence chưa drain. Lỗi process không hồi phục phải log đã redact và thoát non-zero để supervisor restart.

Readiness chỉ báo ready khi dependency bắt buộc sẵn sàng; liveness không thực hiện truy vấn đắt tiền. `start()`/`stop()` cần test rollback khi bootstrap một phần thất bại, signal lặp và timeout.

## B.6. Hợp đồng HTTP và exception dùng chung Java/Node.js

### B.6.1. Response envelope (đã chốt theo Spec Java 5.1)

```json
{
  "traceId": "req-123",
  "path": "/trade-bot-mcrs/v1/backtests/run-1",
  "status": 200,
  "data": { "id": "run-1", "status": "QUEUED" }
}
```

```json
{
  "traceId": "req-123",
  "path": "/trade-bot-mcrs/v1/backtests/run-2",
  "status": 404,
  "errorCode": "COMMON_404",
  "errorMessage": "Backtest run not found"
}
```

- Field: `traceId`, `path`, `status` (số nguyên, bằng HTTP status), `errorCode`, `errorMessage`, `data`. Field null/undefined bị bỏ.
- `ApiResponse.ok(data)` giống Java: không nhận status, HTTP 200. `sendResponse` bổ sung traceId/path và serialize. Controller không tự ghép trace/path, không gọi `response.json` trực tiếp cho JSON nghiệp vụ.
- 201/202 chưa có trong hợp đồng Java; chỉ dùng khi cả hai core cùng thêm factory (mục 14). `204` không body.
- `path` = `originalUrl` bỏ query, **gồm context path** như Java.
- Thời điểm serialize bằng `TimeUtils.formatInstant`.
- Streaming, file/binary, probe và OpenAPI dùng contract/media type riêng.
- Không expose stack/cause/raw provider error; 500 dùng message chung, log internal error kèm traceId.

### B.6.2. Exception và mã lỗi (giống Rule Java 8.7)

| Exception | HTTP | Mã chung |
|---|---:|---|
| ValidationException / ZodError / body hỏng | 400 | COMMON_400 |
| UnauthorizedException | 401 | COMMON_401 |
| ForbiddenException | 403 | COMMON_403 |
| NotFoundException | 404 | COMMON_404 |
| ConflictException | 409 | COMMON_409 |
| ExternalServiceException | 502 | COMMON_502 |
| Lỗi không dự kiến | 500 | COMMON_500 |

`AppException` mang `ErrorCode` và cause; handler chỉ gửi message an toàn. HTTP status lấy từ `ErrorCode.status`, nên mã riêng của service có thể mang status khác bảng (ví dụ 424) mà không cần thêm exception vào core. 413/415 giữ HTTP status, dùng `COMMON_400` cho tới khi Java bổ sung mã. 429/503/504 chỉ thêm vào `CommonErrorCode` khi core Java thêm cùng release.

Mã riêng thuộc `common/error/<Service>ErrorCode.ts`:

```ts
export const TradeBotErrorCode = {
  STRATEGY_NOT_FOUND: {
    code: 'TRADE_STRATEGY_01',
    message: 'Trade strategy not found',
    status: 404
  }
} as const satisfies Record<string, ErrorCode>;
```

Exception chuẩn nhận mã riêng phù hợp loại lỗi. Không ghi mã riêng vào core. Mã đã phát hành không đổi nghĩa. Không log rồi throw cùng lỗi ở nhiều tầng; adapter giữ cause, biên chịu trách nhiệm log.

### B.6.3. PageResponse (đã chốt theo Spec Java 4.2, 5.1)

```json
{
  "data": [ { "id": "run-1" } ],
  "metadata": { "totalPages": 3, "totalElements": 25, "size": 10, "currentPage": 0 }
}
```

- Nằm trong `data` của envelope. Đổi tên field hoặc cách lồng là **điều cấm** (Spec Java mục 2).
- `PageResponse.from(items, pageRequest, totalElements)` tính `totalPages`; `currentPage` 0-based.
- Query: `page=0`, `size=10` (`PAGE_SIZE`), tối đa 100 (`MAX_PAGE_SIZE`), `sort=createdAt,desc` mặc định, thêm tie-breaker `_id`. Service whitelist sort field và validate filter nghiệp vụ. Không nhét raw Mongo filter vào API.
- `ai-agent-sdk-service` hiện dùng 1-based + alias `limit` + `{items, page, size, total}`: giữ ở đường dẫn cũ cho tới khi `ai-agent-mcrs` chuyển sang đường dẫn mới (`specs/ai-agent-sdk-service-migration.md`).

### B.6.4. Contract fixtures

Danh sách fixture ở mục 9.4. Expected sinh từ core Java 1.0.0 thật, lưu ở `contracts/java-parity/`. Contract change phải review cả hai stack; không sửa riêng một bên. Fixture chưa pass là release blocker.

## B.7. Cấu hình, bảo mật và vận hành

Core nhận typed config tường minh. `loadConfig(env)` thuộc composition root của service; core cung cấp schema/factory cho từng module. Không đọc `process.env` rải rác. Secret lấy từ secret manager/env được inject ở bootstrap, không nằm trong default config.

| Nhóm | Biến môi trường (giống Java, bảng đầy đủ ở Rule Deploy 3.6) | Quy tắc |
|---|---|---|
| HTTP | `APP_NAME`, `CONTEXT_PATH`, `SERVER_PORT` (8080), `MANAGEMENT_PORT` (8081), `HTTP_BODY_LIMIT`, `TIME_ZONE=UTC` | Port strict; context path chuẩn hóa |
| Security | `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE`, `PUBLIC_ROUTES` (mặc định `/v1/public/**`), `SECURITY_CLIENT_ROLES_ENABLED` | Issuer/audience không mặc định; production fail-closed |
| CORS | `CORS_ALLOWED_ORIGINS` | Liệt kê domain cụ thể, cấm `*` |
| Phân trang | `PAGE_SIZE` (10), `MAX_PAGE_SIZE` (100) | |
| OpenAPI | `SWAGGER_ENABLED`, `OPENAPI_TITLE`, `OPENAPI_DESCRIPTION`, `OPENAPI_VERSION` | Chỉ bật ở dev |
| Logging | `LOG_LEVEL`, `LOG_HIGH_DURATION_MS`, `LOG_ELASTIC_ENABLED`, `LOG_ELASTIC_URL`, `LOG_ELASTIC_USERNAME`, `LOG_ELASTIC_PASSWORD` | Console mặc định, ES tắt, không URL mặc định, redact |
| Mongo | `MONGODB_URI` (Secret), `MONGODB_DB`, timeout, pool | Mỗi service một user DB; thiếu thì fail-fast |
| Client | `SERVICE_CLIENT_ID`, `SERVICE_CLIENT_SECRET`, `SERVICE_CLIENT_TOKEN_URI`; per-client baseUrl, authMode, timeout, retry | Destination policy, token scope |

Dùng đúng tên biến như Java để `server-install` và mẫu ConfigMap/Secret dùng chung. Alias cũ chỉ giữ tại config migration, có deprecation rõ. Parse boolean/số nghiêm ngặt (`treu`, `123abc` phải lỗi), validate điều kiện liên quan nhiều field. Không in toàn bộ config khi startup fail.

Giới hạn bộ nhớ, timeout, queue và retry ở mọi component nền. Log transport không được làm treo HTTP vô hạn; lỗi audit/task persistence bắt buộc không được coi như lỗi log best-effort. Core cung cấp lifecycle và tracing, không quyết định semantics retry của task nghiệp vụ.

## B.8. Build, version, publish và sử dụng trong service

### B.8.1. Workspace root

```json
{
  "name": "develop-tool-nodejs-core-lib",
  "private": true,
  "type": "module",
  "engines": { "node": "24.x" },
  "workspaces": ["packages/*"],
  "scripts": {
    "build": "tsc -b",
    "typecheck": "tsc -b --pretty false",
    "test": "npm run test --workspaces --if-present",
    "lint": "eslint .",
    "arch:check": "depcruise --validate .dependency-cruiser.cjs packages",
    "versions:check": "node scripts/CheckCoreVersions.mjs"
  }
}
```

`typecheck` ở ví dụ dùng build graph nên có thể emit; nếu cần no-emit riêng thì cấu hình tsconfig/check phù hợp. Root tsconfig khai báo references đến tất cả workspace; mỗi workspace khai báo references đúng dependency, `composite`, `declaration`, `rootDir: src`, `outDir: dist`; test config riêng. `tsconfig.base.json` thống nhất strict, ES2022 hoặc target đã chốt, NodeNext module/resolution, declaration maps nếu cần. Import ESM tương đối dùng hậu tố `.js` trong source TS. Pin toolchain qua lockfile, kiểm tra Node 24 tại CI và Docker.

### B.8.2. Ví dụ package manifest

```json
{
  "name": "@devtoolapplication/core-starter",
  "version": "1.0.0",
  "type": "module",
  "engines": { "node": "24.x" },
  "main": "./dist/index.js",
  "types": "./dist/index.d.ts",
  "exports": {
    ".": {
      "types": "./dist/index.d.ts",
      "import": "./dist/index.js"
    }
  },
  "files": ["dist", "README.md"],
  "repository": {
    "type": "git",
    "url": "https://github.com/devToolApplication/develop-tool-nodejs-core-lib.git",
    "directory": "packages/core-starter"
  },
  "publishConfig": { "registry": "https://npm.pkg.github.com" },
  "dependencies": {
    "@devtoolapplication/core-common": "1.0.0",
    "@devtoolapplication/core-web": "1.0.0",
    "@devtoolapplication/core-security": "1.0.0",
    "@devtoolapplication/core-logging": "1.0.0"
  },
  "peerDependencies": { "express": "^5.2.1" }
}
```

Ví dụ starter chỉ khai báo Express peer vì dùng chung instance/framework; nếu starter trực tiếp import Zod thì khai báo thêm dependency/peer phù hợp. DevDependencies phục vụ build/test có thể quản lý ở workspace root hoặc package theo nhu cầu; published package phải có đủ runtime dependencies và type declarations. Public type import Express/Mongo phải được consumer resolve; kiểm tra bằng consumer fixture cài tarball, không chỉ test trong workspace.

### B.8.3. Fixed-version release — tương đương mục tiêu BOM

Tất cả package trong phạm vi đã release cùng version: `1.0.0`, rồi `1.0.1`, `1.1.0`... Internal dependency pin chính xác phiên bản release. Không dùng `workspace:*` trong manifest publish; dùng semver khớp workspace local của npm. Không có cơ chế npm buộc mọi service tự đổi version như Maven Parent.

Release script/Changesets fixed group cập nhật package version và internal dependencies cùng lúc, regenerate lockfile, kiểm tra version drift, tag `vX.Y.Z` và changelog. Package root private không publish. Kiểm tra không có vòng phụ thuộc hoặc nhiều bản `core-common` trong consumer. Breaking public API hoặc wire contract → major version theo SemVer và migration note; không dựa chỉ vào compiler để phát hiện breaking behavior.

### B.8.4. GitHub Packages

Scope đích viết thường `@devtoolapplication`. Kiểm tra package ownership/registry quyền đọc/ghi thực tế trước release. Package cũ đang khai báo scope `@devToolApplication`; không giả định package cũ đã publish thành công hay đổi tên tự động.

```ini
# .npmrc — consumer/repository, không commit token thật
@devtoolapplication:registry=https://npm.pkg.github.com
//npm.pkg.github.com/:_authToken=${NODE_AUTH_TOKEN}
```

Token inject trong CI, quyền tối thiểu. GitHub Actions publisher dùng `GITHUB_TOKEN` với `contents: read`, `packages: write` khi package/repository access cho phép; consumer repo cần quyền đọc package, dùng token phù hợp nếu cross-repo. Jenkins cài dependency qua secret credential, không bake token vào Docker image hoặc log. Không bật public visibility cho package private ngoài chủ đích.

### B.8.5. Release pipeline

1. Checkout release commit, Node 24, npm ci.
2. Kiểm tra version nội bộ, lint, architecture, build graph, unit/integration/contract test.
3. `npm pack` từng package; test install tarballs trong consumer fixture sạch (đủ dependencies, ESM/types, không side effect import).
4. Publish theo topo: common → logging/security/mongo/client → web → starter. Có thể publish song song package cùng tầng nếu không phụ thuộc nhau.
5. Publish staging dist-tag nếu dùng; smoke test service cài đúng version đã publish, sau đó promote tag release chính thức.
6. Kiểm tra registry đủ toàn bộ package, lưu manifest/changelog/release commit. Consumer chỉ nâng sau khi release set hoàn chỉnh.

Registry không có transaction publish nhiều package. Nếu publish dở, release script phải phát hiện version đã tồn tại, xác minh artifact tương ứng, tiếp tục package còn thiếu hoặc tạo release mới; không overwrite artifact đã publish. Không publish tự động mỗi lần push mà không bump version/release gate. Không xóa version đang được consumer dùng để rollback.

### B.8.6. Service cài core

```json
{
  "name": "ai-agent-sdk-service",
  "private": true,
  "type": "module",
  "engines": { "node": "24.x" },
  "dependencies": {
    "@devtoolapplication/core-starter": "1.0.0",
    "@devtoolapplication/core-mongo": "1.0.0",
    "@devtoolapplication/core-client": "1.0.0",
    "express": "^5.2.1",
    "zod": "^4.2.1",
    "mongodb": "^7.2.0"
  }
}
```

Đây chỉ là nhóm dependency core và công nghệ liên quan; giữ SDK Codex/Claude/MCP hiện có. Nếu domain import common trực tiếp, thêm `@devtoolapplication/core-common` cùng version; non-HTTP worker chỉ cài package cần thiết. Lockfile service phải commit; build/deploy dùng npm ci. Không cài redis/kafka khi chưa dùng.

## B.9. Migration từ 0.1.0

### B.9.1. Core lib hiện tại

Nguồn: [develop-tool-nodejs-core-lib, main](https://github.com/devToolApplication/develop-tool-nodejs-core-lib/tree/main), commit `2812c236015b90f40ae91a6dc5e0942975e45fa7` (HEAD ngày 03/12/2026). Manifest ghi 0.1.0, một package; workflow publish dùng Node 20, chạy ở mọi lần push mà không bump version và không chạy test. Tên `@devToolApplication/...` có chữ hoa, npm không nhận cho package mới: coi như **chưa có bản phát hành dùng được**. `ai-agent-sdk-service` không import core cũ, nên không cần facade tương thích.

| Source hiện tại | Đích | Công việc |
|---|---|---|
| `src/errors/index.ts` | common/error | Thay HttpError/BusinessError bằng AppException + ErrorCode; không giữ compat |
| `src/utils/index.ts` | common/util, logging/context | `isBlank` → `TextUtils`; trace ID → `TraceId`; bỏ `md5`; `sha256` chỉ giữ khi có ≥ 2 service dùng |
| `src/auth/jwtValidator.ts` | security/jwt | Verify config và fail-closed contract |
| `src/auth/keycloakTokenService.ts` | client/security | Timeout, token cache và error mapping |
| `src/database/mongoClient.ts` | mongo/connection | Lifecycle, required config, audit helpers |
| `src/logging/logger.ts`, `requestContext.ts` | logging | Factory thay `setLogLevel` toàn cục; bỏ index signature của context; thêm `hasRole`, `isServiceAccount`; redaction; bounded transport |
| `src/index.ts` | Public exports từng package | Không bê nguyên barrel sang mọi package |
| `src/core.test.ts` | Test từng package + contract | Giữ regression còn áp dụng |
| `package.json` | manifest từng package | Bỏ dependency `express` không dùng; tên chữ thường |
| `README.md` (hỏng mã hoá) | README từng package | Viết lại UTF-8, liệt kê đủ biến môi trường |
| `.github/workflows/npm-publish.yml` | CI + release | Node 24, PR chạy lint/test/build, publish theo tag, theo DAG |
| Chưa có web/starter | core-web, core-starter | Xây mới, test tích hợp Express |

Trước khi xóa package cũ trên registry (nếu có), kiểm tra không còn consumer nào khác ngoài `ai-agent-sdk-service`.

### B.9.2. AI Agent SDK Service

Đã chuyển sang `specs/ai-agent-sdk-service-migration.md`.

### B.9.3. Thứ tự PR triển khai

Dùng bảng PR 0–7 ở mục 12.3.

## B.10. Kiểm thử, checklist nghiệm thu và quyết định còn mở

### B.10.1. Test bắt buộc

| Package | Case tối thiểu |
|---|---|
| common | ErrorCode, cause/public message, null guards, JSON invalid, envelope và `PageResponse` giống fixture Java, `formatInstant` |
| logging | Concurrent request context isolation, secret redaction, bounded transport, flush timeout, `_bulk` vào data stream |
| web | Success/error status, invalid JSON, Zod, 404, 500 sanitized, headersSent, body limit, pagination mặc định 10, `path` có context path, header `traceId` |
| security | JWT invalid/expired/wrong issuer/audience, thiếu audience không khởi động, chỉ realm role, `PUBLIC_ROUTES`, header `userId` chỉ nhận từ service account, `secureRoutes` 401/403/2xx bằng `jwtWithRoles` |
| starter | Register route đúng thứ tự, route anonymous ngoài `PUBLIC_ROUTES` bị từ chối, probe/metrics ở 8081, startup rollback, readiness, repeated stop, deadline drain |
| mongo | Invalid config, connect/close, audit fields, no fallback; integration với Mongo thật/test container |
| client | Timeout kể cả body, AbortSignal, response limit, token refresh, retry bounded, redirect/secret handling |
| release | Cài tarball/registry ngoài monorepo, ESM/types, duplicate common, starter không kéo mongodb/redis/kafka |

Dùng `node:test`, `node:assert/strict`, `tsx`, fixture hoặc fake port. Test HTTP với server local ephemeral; test không gọi production. Test dependency isolation bằng dependency-cruiser/ESLint, không chỉ grep import. Java/Node contract fixture phải pass trước major release.

### B.10.2. Checklist review/release

- [ ] Đúng 7 package v1; không thêm Redis/Kafka khi chưa có nhu cầu.
- [ ] Core-common thuần, không dependency framework/driver.
- [ ] DAG hợp lệ, không circular dependency, không import nội bộ package khác.
- [ ] Starter không kéo DB/cache/broker/client; không import side effect.
- [ ] Không nghiệp vụ, permission, collection/topic, key riêng service hoặc hạ tầng thật trong core.
- [ ] Config strict, tên biến môi trường giống Java, auth fail-closed, audience bắt buộc, timeout/queue/retry có giới hạn, TLS an toàn.
- [ ] Error code, envelope và `PageResponse` khớp fixture Java; không leak secret/stack.
- [ ] Public route chỉ từ `PUBLIC_ROUTES`; mọi route khác qua `secureRoutes`.
- [ ] Cổng 8080/8081, probe và metrics đúng Rule Deploy.
- [ ] Context không lẫn request; lifecycle cleanup khi start lỗi hoặc SIGTERM.
- [ ] Public exports/types đầy đủ, không duplicate common, version nội bộ đồng bộ.
- [ ] Node 24, npm ci, lint/build/test/arch pass; consumer fixture cài và chạy độc lập.
- [ ] Package registry permission/visibility đúng; token không commit; release set đủ package trước consumer upgrade.
- [ ] Migration có regression test, rollback và compatibility note.

### B.10.3. Quyết định cần chốt trước release

| Vấn đề | Trạng thái |
|---|---|
| Envelope, `PageResponse`, mã lỗi chung, NON_NULL, thứ tự claim | **Đã chốt** theo Spec Java; chỉ cần fixture để kiểm tra |
| 201/202; mã 413/415/429/503/504; đường dẫn `/v1/internal/ai/tasks/**`; truy cập DB `ai-agent-mcrs`; bỏ ECB | Đã chốt theo README và spec service: API mới trả 200, legacy giữ 202; 413/415 dùng `COMMON_400` với HTTP status gốc; 429/503/504 dùng mã riêng service; DB qua API internal; bỏ ECB cùng đợt Java. Endpoint Java đọc secret còn cần bổ sung trước tích hợp end-to-end |
| Package names/scope, package access | Scope `@devtoolapplication`; cần kiểm tra quyền GitHub Packages |
| API bootstrap/logger/client chính xác | Chữ ký minh họa; cần implement và test trước publish |
| Elasticsearch transport, timeout/pool/default cụ thể | Chọn theo deployment và load test; không hardcode hạ tầng |
| Task durability, multi-replica event stream, callback ownership | SDK giữ một replica với Mongo persistence/recovery và bounded in-process queue; scale-out cần task lease và event replay liên replica. Callback policy cụ thể ở SDK migration spec: HTTP-only/no registry theo quyết định người dùng |

**Kết luận:** Core Node.js là monorepo nhiều package, chung tên module và hợp đồng với Java, nhưng runtime dùng cách tự nhiên của Node.js. Mọi HTTP service dùng starter, công nghệ bổ sung cài theo nhu cầu. Chỉ coi kiến trúc 1.0.0 sẵn sàng khi contract Java/Node đã chốt, CI và consumer test pass, các package đã publish đủ và migration không phá client hiện hữu.

### Tài liệu kỹ thuật tham chiếu

- Express 5, error handling: https://expressjs.com/en/5x/guide/error-handling/
- Express 5, using middleware: https://expressjs.com/en/5x/guide/using-middleware/
- Node.js 24, AsyncLocalStorage: https://nodejs.org/docs/latest-v24.x/api/async_context.html
- Core Java repo: https://github.com/devToolApplication/develop-tool-core-lib
- Core Node.js repo: https://github.com/devToolApplication/develop-tool-nodejs-core-lib
- Consumer repo: https://github.com/devToolApplication/ai-agent-sdk-service
