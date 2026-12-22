# Spec module: `core-starter` (Java) — web, security, logging

Trạng thái: đã duyệt (quyết định 2026-12-04) · Phiên bản đích: `1.0.0` · Nguồn: spec tổng mục 4.3, 4.8, 4.9, 5

## 1. Trách nhiệm

Lắp ghép HTTP service: trace, context người dùng, xác thực Keycloak JWT, `GlobalExceptionHandler`, phân trang mặc định, OpenAPI, cổng và probe, logging Log4j2. Service chỉ khai báo `core-starter`, không cần `@ComponentScan`.

## 2. Phụ thuộc

`core-common`, `spring-boot-starter-web` (Jetty), `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-validation`, `spring-boot-starter-actuator`, `micrometer-registry-prometheus`, springdoc, `spring-boot-starter-log4j2`.

## 3. Thành phần

| Thành phần | Hành vi |
|---|---|
| `TraceFilter` | Chạy đầu tiên. `traceId` lấy từ header `traceId` nếu khớp `^[A-Za-z0-9._-]{1,64}$`, không thì sinh mới; trả lại trong response. Đặt `traceId`, `path`, `method`, `clientIp` vào MDC. Ghi **một** dòng `HTTP_REQUEST_COMPLETED method=… path=… status=… durationMs=… userId=…`; WARN nếu chậm hơn `devtool.logging.high-duration-ms` (mặc định 3000). Từ `1.3.0` log thêm `query`, `input`, `output` (**mặc định bật**, che secret, có giới hạn, bỏ qua actuator/OpenAPI; `LOG_HTTP_BODY=false` để tắt). Không log header |
| `UserContextFilter` | Chạy sau xác thực. `userId` lấy claim đầu tiên có giá trị trong `userId, user_id, sub, preferred_username, email, username`; `username` trong `preferred_username, username, email, name`. Header `userId`/`username` chỉ được tin khi người gọi là service account |
| `RequestContext` | `traceId()`, `path()`, `userId()`, `username()`, `requireUserId()` (ném `UnauthorizedException`), `hasRole(String)`, `isServiceAccount()` |
| `GlobalExceptionHandler` | `@RestControllerAdvice` duy nhất. `AppException` → envelope với status và mã của exception. `ValidationException` có `errors()` không rỗng → thêm `data: {errors: [...]}` vào envelope 400; `MethodArgumentNotValidException` cũng đổi thành `FieldError` cùng dạng. Validation, body hỏng, thiếu tham số, 404 route, access denied, `Exception` chung (500, log stacktrace). 413/415 giữ HTTP status, mã `COMMON_400`. Sort field không tồn tại → 400 `COMMON_400`. Log `EVENT key=value`, bỏ emoji |
| Security | `SecurityFilterChain` stateless. CORS và public routes đọc `devtool.web.security.*`. `public-routes` mặc định `/v1/public/**`; mọi pattern phải bắt đầu bằng literal `/v1/public/`, không chứa segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`, nếu không ứng dụng không khởi động. Dùng `JwtDecoder` của Boot qua `spring.security.oauth2.resourceserver.jwt.issuer-uri`. Bộ chuyển role chỉ đọc `realm_access.roles`, cộng `resource_access.<audience của service>.roles` khi bật `devtool.web.security.client-roles-enabled` (mặc định `false`). Thiếu `issuer-uri` hoặc `audiences` thì không khởi động. Entry point 401 `COMMON_401`, handler 403 `COMMON_403`. Route không khớp: chưa xác thực 401, đã xác thực 404 |
| Jackson | Không định nghĩa bean `ObjectMapper`. Chỉ `Jackson2ObjectMapperBuilderCustomizer`: tắt `WRITE_DATES_AS_TIMESTAMPS`, `FAIL_ON_UNKNOWN_PROPERTIES` |
| OpenAPI | Bean `OpenAPI` có Bearer. Thông tin từ `devtool.openapi.*` |
| Phân trang | `page` đánh số từ 0. Mặc định khi không có `sort`: `createdAt DESC`, size 10, tối đa 100, luôn thêm `id` làm tie-breaker. Làm bằng `PageableHandlerMethodArgumentResolverCustomizer`, đọc `devtool.web.pageable.default-sort`/`default-size`. Controller ghi đè bằng `@PageableDefault` |
| `StartupConfigLogger` | Giữ, che mật khẩu trong URI |
| Cổng và probe | `EnvironmentPostProcessor` đặt mặc định mức thấp nhất: `server.port=${SERVER_PORT:8080}`, `management.server.port=${MANAGEMENT_PORT:8081}`, expose `health,info,prometheus`, bật probe, `show-details=never`, `server.shutdown=graceful` |
| Logging | `log4j2-spring.xml` đóng gói trong module. Console luôn bật. Elasticsearch mặc định tắt (`LOG_ELASTIC_ENABLED=false`), không có URL mặc định; bật mà thiếu URL thì appender tự tắt và báo qua StatusLogger. Plugin đăng ký bằng annotation processor (`Log4j2Plugins.dat`). Appender viết lại thành nhiều class ≤ 400 dòng: gửi `_bulk` (≤ 500 dòng hoặc 2 giây), data stream `logs-<service>-default`, retry có giới hạn, bỏ tuỳ chọn trust-all SSL |

## 4. Bỏ hẳn

`BaseController`, `TokenCacheController`, `RequestFilter`, `AuthEntryPoint` cũ, `UserRole` (quyền chuyển về từng service), `WebMvcConfig` (resolver thứ hai, đọc sai key), `spring.data.web.pageable.sort-parameter`, `one-indexed-parameters`.

## 5. Kiểm thử bắt buộc

- Test-jar classifier `tests`: `TestSecurityConfig`, `jwtWithRoles(...)`.
- Test 401/403/2xx cho mỗi nhóm route. Test header `traceId` không hợp lệ bị thay mới. Test header `userId` từ người dùng thường bị bỏ qua.
- Test cổng và probe mặc định; test khởi động thất bại khi thiếu `issuer-uri`.
