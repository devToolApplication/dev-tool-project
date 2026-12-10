# Review core lib Java 1.0.0 so với spec (2026-12-05)

Phạm vi: `libs/develop-tool-core-lib` (chưa commit; git thấy file cũ bị xoá, module mới chưa theo dõi). Đối chiếu `docs/standards/specs/2026-12-03-core-lib-starters-design.md`, `specs/modules/java/core-{common,starter,mongo,redis,client,kafka}.md` và `rules/be-code-structure-rules.md` mục 2.5, 8.7, 9.
Phương pháp: đọc mã nguồn các module và `pom.xml`, đọc báo cáo surefire có sẵn trong `target/`. Không tự chạy `mvn` (shell không có Maven).
Kết quả test đã có (surefire, 2026-12-05 17:51): core-common 14, core-starter 18, core-mongo 7 (1 bị bỏ qua, nhiều khả năng test Testcontainers), core-redis 3, core-kafka 2, core-client 9; không test nào fail. Số test này chưa chạm các lỗi ở mục A.

## A. Lệch có thể làm lib chạy sai (nên sửa trước khi phát hành)

| # | Module | Vấn đề | Spec | Cách sửa |
|---|---|---|---|---|
| A1 | core-redis, core-kafka | `@ConditionalOnBean(RedisConnectionFactory)` và `@ConditionalOnBean(KafkaTemplate)` trên auto-configuration không có `after = ...`. Điều kiện chạy trước khi bean của Boot được đăng ký thì `RedisCacheManager` và `EventPublisher` âm thầm không được tạo | spec redis §2, kafka §2 | `@AutoConfiguration(after = RedisAutoConfiguration.class)` và `(after = KafkaAutoConfiguration.class)`; thêm test `ApplicationContextRunner` có `AutoConfigurations.of(RedisAutoConfiguration, CacheAutoConfiguration)` |
| A2 | core-redis | `CacheErrorHandler` chỉ đăng ký làm bean. `@EnableCaching` không nhận `CacheErrorHandler` rời, chỉ nhận qua `CachingConfigurer.errorHandler()`. Redis ngắt thì request vẫn lỗi | spec redis §2: "Redis lỗi... không làm hỏng request"; §5 test Redis ngắt | Cài `CachingConfigurer` trả `CacheErrorLogger`; thêm test Redis ngắt (hiện không có) |
| A3 | core-redis | `new GenericJackson2JsonRedisSerializer(mapper)` với mapper của Spring không bật default typing, nên giá trị đọc lại là `LinkedHashMap`, không phải kiểu gốc. Test hiện chỉ kiểm TTL và prefix, không round-trip | spec redis §2: value lưu JSON bằng `ObjectMapper` của Spring | Test round-trip một `record`; nếu hỏng, dùng bản copy của mapper có type info hoặc serializer theo kiểu. Cần chạy thật để kết luận |
| A4 | core-client | Bean `Clock coreClientClock` (không `@ConditionalOnMissingBean`). `trade-bot-mcrs` đã có `common/config/ClockConfig` cũng khai báo `Clock`; hai bean cùng kiểu gây lỗi `NoUniqueBeanDefinitionException` khi inject `Clock` | spec 2 "Điều cấm": mọi bean của lib phải có `@ConditionalOnMissingBean` | Bỏ bean `Clock` (inject `ObjectProvider<Clock>` rồi mặc định `Clock.systemUTC()`) hoặc thêm `@ConditionalOnMissingBean` |
| A5 | mọi module | Chỉ `JsonCodec` có `@ConditionalOnMissingBean`. `RequestContext`, `GlobalExceptionHandler`, `TraceFilter`, `RetryTemplate`, `TokenService`, `FeignErrorDecoder`, `CacheManager`, `ActorResolver`, `EventPublisher`… không có | spec 2 "Điều cấm" | Thêm `@ConditionalOnMissingBean` cho từng bean; riêng `GlobalExceptionHandler` vì "service không viết `@RestControllerAdvice` riêng" nên có thể để nguyên và ghi lý do |
| A6 | core-starter | `GlobalExceptionHandler` thiếu `HandlerMethodValidationException` (Spring 6.1+, ném khi `@RequestParam @NotBlank`…), `ServletRequestBindingException`/`MissingRequestHeaderException` và `HttpMediaTypeNotAcceptableException`. Các lỗi này rơi vào `Exception` chung → HTTP 500 | spec starter §3: "Validation, body hỏng, thiếu tham số..." | Thêm handler trả 400 `COMMON_400` kèm `FieldError`; thêm test. Quan trọng với marketdata (`from`, `ids`, `file` thiếu) |
| A7 | core-starter, core-client | Spec đặt tên biến môi trường (`PAGE_SIZE`, `MAX_PAGE_SIZE`, `LOG_HIGH_DURATION_MS`, `SECURITY_CLIENT_ROLES_ENABLED`). Mã chỉ đọc `devtool.web.pageable.*`, `devtool.logging.high-duration-ms`, `devtool.web.security.client-roles-enabled`, không ánh xạ các biến đó | spec 4.3 | Thêm vào `CoreEnvironmentPostProcessor` (mức ưu tiên thấp) dạng `${PAGE_SIZE:10}`, hoặc sửa spec bỏ tên biến |

## B. Lệch với spec, ít rủi ro chạy sai

| # | Vị trí | Vấn đề | Spec | Cách sửa |
|---|---|---|---|---|
| B1 | Tất cả `@ConfigurationProperties` | Không có `@Validated` | spec 4.1 | Thêm `@Validated`; chuyển kiểm tra trong compact constructor sang constraint hoặc giữ cả hai |
| B2 | CI | Chỉ có workflow deploy khi push `master`; chưa có job `mvn -B verify` cho pull request. Hai workflow (`maven-deploy.yml`, `publish-packages.yml`) cùng deploy khi push `master`; GitHub Packages không cho ghi đè version 1.0.0 nên lần chạy thứ hai sẽ lỗi | spec 4.1: thêm job verify cho PR; deploy giữ nguyên | Thêm workflow `pull_request` chạy `./mvnw -B verify`; chọn một workflow deploy, xoá workflow còn lại |
| B3 | `pom.xml` gốc | Aggregator có artifact `develop-tool-core-lib:1.0.0` và bị `deploy` cùng reactor | spec 4.1: tên cũ dừng ở `0.0.x`, không phát hành tiếp | Đổi artifactId aggregator (ví dụ `develop-tool-core-reactor`) và `maven.deploy.skip=true` |
| B4 | `core-parent/pom.xml` | `springdoc.version=2.7.0` | spec 3: ghim springdoc `2.8.x` (Boot 3.5 cần 2.8) | Đổi sang `2.8.x`, chạy lại test OpenAPI |
| B5 | Tài liệu | Không có README từng module liệt kê property; `CLAUDE.md` của lib còn nói `requestFilter`, "base configurations"; không có `docs/backend-coding-rules.md` (spec nói có bản sao trong repo) | spec 8: "README của từng module liệt kê đủ property"; mục tài liệu đối chiếu | Viết README module (bảng property, giá trị mặc định, biến môi trường); cập nhật `CLAUDE.md`; chép rule vào `docs/` hoặc bỏ nhắc tới |
| B6 | Fixture | Thư mục `contracts/java-parity/fixtures` không có fixture "trace có sẵn" và "trace sai dạng" (README nói `trace-invalid` được kiểm trong test, không là file) | spec 5.1: trace có sẵn/thiếu/sai dạng | Thêm `trace-provided-success-200.json`; ghi rõ trong README vì sao `trace-invalid` không có file |
| B7 | Test thiếu so với mục "Kiểm thử bắt buộc" | (1) core-redis: Redis ngắt; (2) core-starter: 401/403/2xx từng nhóm route, test cổng/probe mặc định (`CoreEnvironmentPostProcessor`), bộ chuyển role (realm và client roles); (3) `ApplicationContextRunner` cho từng module (spec 7 bước 2); (4) core-mongo: test integration đang bị bỏ qua khi không có Docker | specs module §5, spec 7 | Bổ sung; đánh dấu rõ test cần Docker để CI chạy |
| B8 | core-common | `CommonErrorCode` có thêm `COMMON_405`, `COMMON_415`, `COMMON_503`, `COMMON_1000`. `COMMON_415` và `COMMON_503` không được dùng (handler 415 dùng `COMMON_400`). Spec 5.2 và rule 8.7 không liệt kê; rule 8.7 nói muốn thêm 503 phải thêm cả core Node.js cùng release | spec 5.2; rule 8.7 | Xoá mã không dùng, hoặc ghi vào spec và thêm vào core Node.js. Chưa kiểm core Node.js |
| B9 | core-client | `FeignErrorDecoder` bỏ `data.errors` của envelope 400 từ service đích; `TokenService` retry cả khi Keycloak trả 4xx (sai secret) 3 lần; spec §6 yêu cầu log `method,url,status,durationMs` nhưng không có log nào | spec client §3–§6 | Chuyển `data.errors` sang `ValidationException(…, errors)`; không retry 4xx; thêm log gọn |
| B10 | core-starter logging | `LogEventEncoder` đọc MDC `statusCode`, `durationMs` nhưng không đâu đặt các key này | spec 4.8 | Đặt trong `TraceFilter` hoặc bỏ khỏi encoder |

## C. Rule và lib lệch nhau (cần chọn sửa bên nào)

| # | Rule viết | Lib hiện có | Ảnh hưởng |
|---|---|---|---|
| C1 | Rule 8.7: `new NotFoundException(TradeBotErrorCode.STRATEGY_NOT_FOUND, strategyId)` (đối số 2 là id); rule 8.5/6.3: `Ensure.found(..., "Backtest run", id)` ✓ | Constructor là `(ErrorCode, String message)`; truyền id thì id trở thành thông điệp | `trade-bot-mcrs` sẽ trả `errorMessage="BINANCE_UM:XYZ"` thay vì thông điệp đủ nghĩa. Nên thêm `(ErrorCode, String resource, Object id)` hoặc sửa ví dụ trong rule |
| C2 | Rule 10.5: `new ExternalServiceException("Upload file failed: ...", ex)`, `new NotFoundException("File", objectKey)` | Không có constructor `(String, Throwable)` hay `(String, Object)`; luôn phải có `ErrorCode` | Ví dụ trong rule không biên dịch được; sửa rule hoặc lib |
| C3 | Rule 6.3 ví dụ: `normalizeCode(null)` → `NullPointerException` | `TextUtils.normalizeCode(null)` ném `IllegalArgumentException` | Chỉ lệch ví dụ; test của service không nên dựa vào loại exception |
| C4 | Spec core-common: `JsonCodec` "không trả `null`" | `convert(null, X)` trả `null` | Nhỏ; ném `ValidationException` hoặc ghi rõ |

## D. Đã khớp spec (đã đọc mã)

- Cấu trúc: reactor có `core-parent`, `core-common`, `core-starter`, `core-mongo`, `core-redis`, `core-client`, `core-kafka`; groupId `com.devToolApplication`; package `vn.devtool.core.<module>`; mỗi module có file `AutoConfiguration.imports`; không còn `application.yaml` trong jar; `Dockerfile`, `Jenkinsfile`, file `*~`, `DevelopToolCoreLibApplication`, `BaseService`, `ModelMapper`, `JsonUtils`, `RedisKey`, `UserRole`, `TokenCacheController`, Camunda đã bỏ.
- core-common: `ApiResponse` (NON_NULL), `PageResponse` (`currentPage = getNumber()`), `ErrorCode`/`CommonErrorCode` (giữ chuỗi `COMMON_*`, `COMMON_001` `@Deprecated`, `COMMON_502`), cây exception với constructor nhận `ErrorCode`, `ValidationException.errors()` bất biến, `FieldError`, `Ensure`, `TextUtils`, `JsonCodec` (lỗi đầu vào → `ValidationException`, lỗi nội bộ → `IllegalStateException`).
- core-starter: `TraceFilter` (chạy đầu, `traceId` kiểm `^[A-Za-z0-9._-]{1,64}$`, trả lại header, một dòng `HTTP_REQUEST_COMPLETED`, WARN khi chậm), `UserContextFilter` (thứ tự claim, chỉ tin header khi `service-account-`), `RequestContext`, `GlobalExceptionHandler` (400 kèm `data.errors`, 413/415 dùng `COMMON_400`, sort sai → 400, 500 có stacktrace), security (stateless, chỉ `realm_access` mặc định, client roles theo audience khi bật, thiếu `issuer-uri`/`audiences` không khởi động, public route chứa `/v1/internal/**` hoặc `/actuator/**` bị chặn, entry point 401 và handler 403 trả envelope), Jackson chỉ dùng customizer, phân trang 0-based, sort mặc định `createdAt DESC` + tie-breaker `id`, mặc định cổng 8080/8081, probe, graceful shutdown, `TestSecurityConfig.jwtWithRoles` trong test-jar.
- Logging: Console luôn bật; Elasticsearch mặc định tắt, không URL mặc định, bật mà thiếu URL thì tự tắt và báo qua StatusLogger; `_bulk` ≤ 500 dòng hoặc 2 giây; data stream `logs-<service>-default`; retry có giới hạn; không còn tuỳ chọn trust-all SSL; các class ≤ 124 dòng.
- core-mongo: `AuditableEntity` (`Instant`, tên field `created_at`…), `@EnableMongoAuditing`, `AuditorAware` dùng `RequestContext`, ngoài HTTP ghi `service-account-<spring.application.name>`.
- core-redis: dùng `RedisConnectionFactory` của Boot, prefix `devtool.cache.key-prefix`, TTL theo tên cache và mặc định 1 giờ, `SharedCacheNames` rỗng.
- core-kafka: `EventPublisher.publish(topic, key, payload)` gắn header `traceId`, trả `CompletableFuture`, log lỗi không kèm payload, không đặt mặc định Kafka.
- core-client: `TokenService` (Caffeine, hết hạn trước 30 giây, `RetryTemplate` 3 lần backoff 500 ms nhân đôi, ném `ExternalServiceException`), `ServiceAuthInterceptor` (SERVICE/FORWARD/NONE, lỗi token thì không gửi), `TraceFeignInterceptor`, `FeignErrorDecoder` (4xx giữ status/mã, 5xx → 502), timeout `RestClient` 5 s/30 s.

## E. Việc cho agent (theo thứ tự)

1. A1, A2, A3 (core-redis, core-kafka) kèm test round-trip và test Redis ngắt.
2. A4, A5 (`@ConditionalOnMissingBean`, bỏ `Clock` trùng).
3. A6 (handler thiếu) và A7 (biến môi trường).
4. B2, B3, B4 trước khi bấm phát hành; B1, B5–B10 trong cùng đợt.
5. C1, C2 cần chủ dự án chọn: sửa lib (thêm constructor) hay sửa rule. Đề xuất: thêm `(ErrorCode, String resource, Object id)` cho `NotFoundException`, sửa ví dụ ở rule 10.5.

## F. Ảnh hưởng tới `trade-bot-mcrs` và marketdata

- A4 chạm trực tiếp `ClockConfig` hiện có của service.
- A6 chạm các case `COMMON_400` của MD-005, 008, 025, 047, 050 (thiếu `from`, `file`, `ids` có thể ra 500 nếu dùng `@RequestParam` kèm constraint).
- B3 chặn plan migration Task 1 nếu service vẫn kéo `develop-tool-core-lib` (tên cũ).
