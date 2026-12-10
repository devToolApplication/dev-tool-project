# Thiết kế: tách `develop-tool-core-lib` thành core lib + các thành phần (core lib Java 1.0.0)

Ngày: 2026-12-03 · Trạng thái: đã duyệt (2026-12-04) · Bản 2: bổ sung mục 13 của Rule Keycloak và đồng bộ với core Node.js (mục 11)

Tài liệu đối chiếu:
- Bộ quy tắc backend Java / Spring Boot: `rules/be-code-structure-rules.md`, gọi tắt **Rule**, trích theo số mục ("Rule 8.4"). Bản sao trong repo core: `docs/backend-coding-rules.md`.
- `rules/be-keycloak-authorization-rules.md` (**Rule Keycloak**), `rules/deployment-k8s-rules.md` (**Rule Deploy**).
- Bản Node.js của core: `specs/nodejs-core-lib-java-parity-refactor.md` (**Parity**, gồm phụ lục B thiết kế package). Hợp đồng ở mục 5 của tài liệu này là nguồn chuẩn cho cả hai stack.
- Bản review core lib ngày 2026-12-03 (tóm tắt ở mục 9).
- Việc chuyển `trade-bot-mcrs` sang core mới: `specs/trade-bot-mcrs-migration.md`. Việc chuyển `ai-agent-sdk-service` (Node.js): `specs/ai-agent-sdk-service-migration.md`.

---

## 1. Mục đích và lý do

Core lib hiện là **một khối duy nhất**. Service nào import nó cũng phải nhận đủ:

- Mongo, Redis, Kafka, Jetty, OpenFeign, kể cả khi không dùng.
- Một `application.yaml` đóng gói trong jar. File này được nạp vào mọi service và mang theo các giá trị mặc định nguy hiểm: URL Keycloak và Elasticsearch có IP viết cứng, log `DEBUG`, cấu hình Kafka SASL.
- Các bean đè lên auto-configuration của Spring Boot (`ObjectMapper`, `RedisConnectionFactory`, `RestTemplate`). Vì vậy cấu hình chuẩn của Boot (`spring.jackson.*`, `spring.data.redis.username`, timeout) không có tác dụng.
- Nghiệp vụ riêng của từng service: Redis key của trade/AI/upload, mã lỗi của mọi service, Groq/OpenRouter client, Kafka topic.

Review cũng tìm ra các lỗi thật:
- `@Retryable` không chạy.
- `RestTemplate` không có timeout.
- `client_secret` có thể bị ghi vào log.
- `evictByPrefix` rò Redis connection.
- `FeignClientException` không bao giờ được ném ra.
- Local cache bỏ qua TTL.
- Tên key phân trang đọc sai.

**Mục tiêu:** tách lib thành một core lib cộng các thành phần, mỗi module tự cấu hình qua Spring Boot auto-configuration. Service chỉ khai báo phần nó cần. Toàn bộ API của lib theo đúng Rule. `trade-bot-mcrs` là service đầu tiên chuyển sang, các service còn lại chuyển sau.

**Quyết định của chủ dự án:**
- Version mới của lib **được phép phá vỡ tương thích**. Các service khác tiếp tục ghim bản `0.0.x` cũ cho tới khi tự chuyển.
- Chọn cách **C: tách thành nhiều module**. Không chọn cách sửa trong một khối (A) hay hai bước giữ tương thích (B).
- Service chỉ khai báo **parent + `core-starter` + thành phần cần dùng**, không ghi version (4.1).
- **Envelope response là chuẩn chung, định nghĩa trong core. Mọi service bắt buộc trả đúng envelope này.**

## 2. Mục tiêu, ngoài phạm vi, điều cấm

### Mục tiêu
1. Repo `develop-tool-core-lib` trở thành Maven multi-module, phát hành version `1.0.0` với các module ở mục 4.
2. Mọi lỗi trong bản review được sửa, hoặc biến mất vì phần code chứa nó bị bỏ.
3. Lib không còn đóng gói `application.yaml`, không còn URL hay IP hạ tầng viết cứng. Cấu hình bắt buộc mà thiếu thì service báo lỗi ngay khi khởi động.
4. `trade-bot-mcrs` dùng `1.0.0`, không còn import gì từ package cũ `vn.devTool.core`, và theo đúng Rule ở những phần đụng tới.
5. JSON response của mọi endpoint tradebot giữ nguyên dạng hiện tại (mục 5.1).

### Ngoài phạm vi
- Chuyển `ai-agent-mcrs`, `file-mcrs`, `develop-tool-consumer` sang `1.0.0`. Mỗi service sẽ có kế hoạch riêng sau.
  - Ngoại lệ phụ thuộc: khi `ai-agent-sdk-service` (Node.js) chuyển sang envelope chuẩn (`specs/ai-agent-sdk-service-migration.md`), adapter gọi nó trong `ai-agent-mcrs` phải sửa **cùng đợt**, kể cả khi `ai-agent-mcrs` vẫn ở core `0.0.x` (adapter tự đọc envelope, chưa có `ErrorDecoder` của `core-client`).
- Vá lỗi ngược cho dòng `0.0.x`. Các service còn ghim bản cũ sẽ **vẫn mang các lỗi bảo mật đã biết** (log secret, đổ log lên Elasticsearch thật, endpoint xoá cache public) cho tới khi chuyển. Chủ dự án đã chấp nhận điều này khi chọn cách C.
- Tính năng mới của tradebot (rule engine, đồng bộ nến, các API trong spec trade-bot-admin).
- Cache hai tầng (Caffeine + Redis). Chủ dự án đã chốt bỏ; khi nào có nhu cầu thật thì bổ sung bằng một `CacheManager` mới, không đổi code service (service vẫn dùng `@Cacheable`). Bản `1.0.0` chỉ có cache Redis qua Spring Cache, xem mục 4.5.

### Điều cấm (làm thì coi như thất bại dù chạy được)
- Đổi dạng JSON của envelope hay của `PageResponse` (tên field, cách lồng, field null bị bỏ đi).
- Lib tự đặt giá trị mặc định trỏ tới hạ tầng thật: URL Keycloak, Elasticsearch, Kafka, Mongo.
- Bean của lib đè lên auto-configuration của Boot khi không thật cần. Mọi bean của lib phải có `@ConditionalOnMissingBean` để service tự thay được.
- Lỗi bị nuốt: `catch` rồi trả `null` hoặc trả response rỗng (Rule 1.4, 8.4).
- Secret xuất hiện trong log ở bất kỳ mức log nào.

## 3. Ràng buộc

- Java 21, Spring Boot 3.5.x, Spring Cloud `2025.0.x` (khớp Boot 3.5), quản lý version qua BOM.
- Không ghim version thư viện mà Boot hoặc Spring Cloud đã quản lý. Chỉ ghim những gì không BOM nào quản lý: springdoc `2.8.x`.
- Phát hành lên GitHub Packages (`maven.pkg.github.com/devToolApplication/develop-tool-core-lib`) bằng workflow hiện có, push `master` thì deploy.
- Thời gian lưu dạng `Instant` (UTC). Container tradebot đang chạy `TIME_ZONE=UTC`.
- Không build được trong môi trường của Claude (không tải được dependency Maven). Mọi bước kiểm tra build và test phải chạy trên CI hoặc máy dev.

## 4. Cách làm đã chọn: các module

### Các phương án đã cân nhắc
| | Cách | Được | Mất |
|---|---|---|---|
| A | Một bản `0.1.0` lớn, vẫn một khối | Gọn, chỉ một lần chuyển | Vẫn kéo đủ Mongo/Redis/Kafka vào mọi service; vẫn dễ đè cấu hình Boot |
| B | `0.0.45` không phá vỡ (sửa lỗi + deprecate) rồi `0.1.0` | Service khác nhận ngay bản sửa bảo mật | Hai bộ API sống chung một thời gian; vẫn là một khối |
| **C** | **Tách thành core lib + các thành phần có auto-configuration** (**đã chọn**) | Giải quyết tận gốc cấu hình bị nạp vào mọi service và việc kéo dependency thừa; mỗi phần test riêng được | Khối lượng lớn nhất; service khác chỉ có bản sửa khi chuyển hẳn |

### 4.1. Cấu trúc repo

```
develop-tool-core-lib/                     (giữ tên repo)
├── pom.xml                                aggregator để build cả repo (không dành cho service)
├── core-parent/                           develop-tool-core-parent: PARENT POM CHO SERVICE
├── core-common/                           đi kèm core-starter; service không khai báo trực tiếp
├── core-starter/                          CORE LIB: web + security + logging + core-common
├── core-mongo/                            thành phần: MongoDB
├── core-redis/                            thành phần: cache Redis
├── core-client/                           thành phần: gọi service khác / API ngoài
└── core-kafka/                            thành phần: phát sự kiện Kafka
```

**Cách service dùng (chủ dự án đã chốt):** chỉ khai báo **parent + core lib + thành phần cần dùng**, không ghi version ở đâu cả.

```xml
<parent>
    <groupId>com.devToolApplication</groupId>
    <artifactId>develop-tool-core-parent</artifactId>
    <version>1.0.0</version>
</parent>

<dependencies>
    <dependency><groupId>com.devToolApplication</groupId><artifactId>core-starter</artifactId></dependency>
    <dependency><groupId>com.devToolApplication</groupId><artifactId>core-mongo</artifactId></dependency>
</dependencies>
```

- `develop-tool-core-parent`: kế thừa `spring-boot-starter-parent` 3.5.x, import BOM Spring Cloud `2025.0.x`, quản lý version springdoc và mọi module core. Nâng core thì chỉ đổi version của parent. Service bắt buộc giữ parent riêng thì import `develop-tool-core-parent` dạng BOM (`<scope>import</scope>`) thay vì kế thừa.
- `core-starter` luôn có, gộp `core-common` + web/security (4.3) + logging (4.8). Các thành phần (4.4–4.7) chỉ thêm khi cần, mỗi thành phần tự kéo đúng thư viện Spring của nó.
- Không làm dạng "một artifact chứa tất cả rồi bật tắt bằng cấu hình": cách đó kéo Mongo/Redis/Kafka/Feign vào mọi service, đúng vấn đề đang cần bỏ.
- `groupId`: `com.devToolApplication`. Mọi module cùng version `1.0.0`.
- Package Java gốc: `vn.devtool.core.<module>`, chữ thường (Rule 2.2). Package cũ `vn.devTool.core` không còn.
- Mỗi module đăng ký cấu hình qua `META-INF/spring/org.springframework.boot.autoconfigure.AutoConfiguration.imports`. Service **không** cần `@ComponentScan("vn...core")`.
- Cấu hình của lib là `@ConfigurationProperties` dạng `record`, có `@Validated` (Rule 9). Giá trị mặc định nằm trong record. Không có `application.yaml` trong jar nào.
- Tên artifact cũ `develop-tool-core-lib` dừng ở `0.0.x`, không phát hành tiếp.
- Bỏ khỏi repo: các file backup `*~`, `Dockerfile`, `Jenkinsfile`, `src/main/resources/k8s/`, `DevelopToolCoreLibApplication`.
- Workflow CI: thêm job `mvn -B verify` cho pull request. Job deploy giữ nguyên (deploy mọi module khi push `master`).

### 4.2. `core-common`

Dùng được ở mọi tầng, chỉ phụ thuộc Jackson (`jackson-annotations`, và `jackson-databind` cho `JsonCodec`) cùng `spring-data-commons` (để có `Page`).

| Thành phần | Nội dung |
|---|---|
| `ApiResponse<T>` | Envelope chuẩn, xem 5.1. Có `ok(data)` và `error(...)` |
| `PageResponse<T>` | `{data, metadata{totalPages, totalElements, size, currentPage}}`, có `from(Page<T>)` |
| `ErrorCode` | interface: `code()`, `message()`, `status()` (`int`) |
| `CommonErrorCode` | enum chứa các mã `COMMON_*` hiện có, **giữ nguyên chuỗi mã** |
| `AppException` | abstract, mang `ErrorCode`, message, cause. **HTTP status lấy từ `errorCode.status()`** (5.2) |
| `NotFoundException` / `ValidationException` / `ConflictException` / `ExternalServiceException` / `UnauthorizedException` / `ForbiddenException` | Theo Rule 8.7. Mỗi loại có constructor nhận `ErrorCode` để service truyền mã riêng |
| `Status` | enum `ACTIVE, INACTIVE, DELETE`, giữ nguyên giá trị vì đã lưu trong Mongo |
| `Ensure` | `found(Optional, resource, id)`, `isTrue(condition, message)` (Rule 6.3) |
| `TextUtils` | `normalizeCode`, `normalizeCodeOrNull`, `isBlank`, `truncate` (Rule 6.3) |
| `JsonCodec` | Đổi JSON qua lại, bọc `ObjectMapper` **của Spring** (bean do `core-starter` tạo, `@ConditionalOnMissingBean`). `toJson(Object)`, `fromJson(String, Class)`, `fromJson(String, TypeReference)`, `convert(Object, Class)` (đổi `Map`/`List` đọc từ Mongo sang `record`), `tryParse(String) → Optional<JsonNode>`. Lỗi luôn **ném**: dữ liệu đầu vào sai ném `ValidationException`, lỗi nội bộ ném `IllegalStateException` (thành 500). Không trả `null` |

Mã lỗi riêng của từng service (`UPLOAD_*`, `AI_MODEL_*`, `TRADE_STRATEGY_*`, `USER_TASK_*`, `WORKFLOW_*`, `ACCOUNT_*`) **chuyển về enum `ErrorCode` của service sở hữu**, giữ nguyên chuỗi mã.

### 4.3. `core-starter`: web và security

Phụ thuộc: `core-common`, `spring-boot-starter-web` (Jetty như hiện tại), `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-validation`, `spring-boot-starter-actuator`, `micrometer-registry-prometheus`, springdoc.

| Thành phần | Thay đổi so với hiện tại |
|---|---|
| `TraceFilter` | Tách từ `RequestFilter`, chạy đầu tiên: đặt `traceId`, `path`, `method`, `clientIp` vào MDC. `traceId` lấy từ header **`traceId`** nếu khớp `^[A-Za-z0-9._-]{1,64}$`, không thì sinh mới; trả lại header `traceId` trong response. Ghi **một** dòng access log khi request xong: `HTTP_REQUEST_COMPLETED method=… path=… status=… durationMs=… userId=…` ở INFO, ở WARN nếu chậm hơn `devtool.logging.high-duration-ms` (`LOG_HIGH_DURATION_MS`, mặc định 3000). Không log query param, body, header nhạy cảm |
| `UserContextFilter` | Chạy **sau** khi Spring Security xác thực xong. Lấy `userId`/`username` từ JWT **đã được xác minh** trong `SecurityContext`, với **thứ tự claim giữ như hiện tại**: `userId` lấy claim đầu tiên có giá trị trong `userId, user_id, sub, preferred_username, email, username`; `username` lấy trong `preferred_username, username, email, name`. Nhờ vậy `created_by` của bản ghi mới cùng loại giá trị với bản ghi cũ. Header `userId`/`username` chỉ được tin khi người gọi là service account (mục 5.4) |
| `RequestContext` | Class thay cho `RequestFilter.get(...)`: `traceId()`, `path()`, `userId()`, `username()` (rỗng ngoài HTTP hoặc chưa xác thực), `requireUserId()` (ném `UnauthorizedException`), `hasRole(String)`, `isServiceAccount()` (Rule Keycloak 13.3) |
| `GlobalExceptionHandler` | `@RestControllerAdvice` duy nhất. Đổi `AppException` thành envelope với status và mã của exception. Có handler cho validation, body hỏng, thiếu tham số, 404 route, access denied, và `Exception` chung (500, log kèm stacktrace). Body quá lớn (413) và media type sai (415) giữ HTTP status, dùng mã `COMMON_400`. Sort theo field không tồn tại trả 400 `COMMON_400`. Log dạng `EVENT key=value` (Rule 8.1), bỏ emoji |
| Security | `SecurityFilterChain` stateless, CORS và public routes đọc từ `devtool.web.security.*`. Dùng `JwtDecoder` của Boot qua `spring.security.oauth2.resourceserver.jwt.issuer-uri` (bỏ bean tự tạo). Làm đủ 6 việc ở Rule Keycloak mục 13:<br>1. Bộ chuyển role **chỉ** đọc `realm_access.roles`; cộng `resource_access.<audience của chính service>.roles` khi bật `devtool.web.security.client-roles-enabled` (`SECURITY_CLIENT_ROLES_ENABLED`, mặc định `false`). Không gộp role của mọi client.<br>2. Thiếu `issuer-uri` hoặc `audiences` thì không khởi động.<br>3. `RequestContext.hasRole`, `isServiceAccount` (dòng trên).<br>4. Entry point 401 và handler 403 trả envelope `COMMON_401` / `COMMON_403`.<br>5. Test-jar `core-starter` classifier `tests`: `TestSecurityConfig`, `jwtWithRoles(...)`.<br>6. `public-routes` mặc định `/v1/public/**`; **mọi pattern** phải bắt đầu bằng literal `/v1/public/`, không có segment `.`/`..`, dấu gạch chéo ngược, `%` hoặc `;`. Cấu hình pattern không bắt đầu bằng tiền tố này hoặc chứa các dạng traversal này làm ứng dụng không khởi động (bao gồm `/v1/internal/**`, `/v1/*/tick`, `/actuator/**`, `/**`). Route không khớp: chưa xác thực 401, đã xác thực 404 |
| Jackson | **Không** định nghĩa bean `ObjectMapper`. Chỉ dùng `Jackson2ObjectMapperBuilderCustomizer`: tắt `WRITE_DATES_AS_TIMESTAMPS`, tắt `FAIL_ON_UNKNOWN_PROPERTIES`. `spring.jackson.*` của service có tác dụng trở lại |
| OpenAPI | Bean `OpenAPI` có scheme Bearer. Thông tin lấy từ `devtool.openapi.*` (không dùng namespace `springdoc.*` nữa) |
| Phân trang | Bỏ `WebMvcConfig` (đang thêm resolver thứ hai và đọc sai key). Service cấu hình qua `spring.data.web.pageable.*` chuẩn của Boot. `page` đánh số từ **0** (không bật `one-indexed-parameters`). Sắp xếp mặc định khi client không truyền `sort` **giữ như hiện tại**: `createdAt DESC`, size 10 (`PAGE_SIZE`), tối đa 100 (`MAX_PAGE_SIZE`), luôn thêm `id` làm tie-breaker. Làm bằng `PageableHandlerMethodArgumentResolverCustomizer` (tuỳ biến resolver có sẵn của Boot, không thêm resolver mới), đọc từ `devtool.web.pageable.default-sort` / `default-size`. Controller vẫn ghi đè được bằng `@PageableDefault` |
| `StartupConfigLogger` | Giữ, đọc qua properties, che mật khẩu trong URI |
| Cổng và probe | `EnvironmentPostProcessor` đặt giá trị mặc định ở mức ưu tiên thấp nhất (service ghi đè được): `server.port=${SERVER_PORT:8080}`, `management.server.port=${MANAGEMENT_PORT:8081}`, expose `health,info,prometheus`, bật probe, `show-details=never`, `server.shutdown=graceful`. Đây là giá trị an toàn, không trỏ hạ tầng thật, nên không trái mục 4.1 (Rule Deploy 5.1, 5.2) |
| Bỏ hẳn | `BaseController`, `TokenCacheController`, `RequestFilter`, `AuthEntryPoint` cũ, `UserRole` (hằng quyền chuyển về từng service) |

### 4.4. `core-mongo`

- `AuditFields` chứa `createdAt`/`updatedAt` kiểu **`Instant`**, `createdBy`/`updatedBy`, không khai báo ID. Tên field trong Mongo giữ nguyên `created_at`, `updated_at`, `created_by`, `updated_by`.
- `AuditableEntity` (thay `BaseEntity`) kế thừa `AuditFields` và thêm `id` kiểu `String`, lưu BSON ObjectId như trước.
- Document cần `_id` nghiệp vụ không phải ObjectId (ví dụ ID ghép dạng chuỗi) kế thừa `AuditFields` và tự khai báo ID trong Entity. Các field audit được Spring Data auditing cập nhật như bình thường.
- Auditing bật bằng `@EnableMongoAuditing` trong auto-configuration. `AuditorAware` lấy user từ `RequestContext`, không đọc header thô.
- Không có người dùng (job nền, Kafka listener): `created_by`/`updated_by` ghi `service-account-<spring.application.name>`, cùng dạng `preferred_username` của service account Keycloak. Core Node.js ghi cùng giá trị (Parity 11.2).
- Bỏ `MongoTelemetryConfig` (code chết) và `MongoSchemaService` (chuyển về service đang dùng nó nếu có).

### 4.5. `core-redis`

- Dùng auto-configuration Redis của Boot. **Bỏ** `RedisConfig` tự tạo `RedisConnectionFactory`. Username, timeout và ssl của service có tác dụng trở lại.
- Cache theo Rule 9 (`@Cacheable` / `@CacheEvict`): module cấu hình `RedisCacheManager` với:
  - value lưu JSON bằng `ObjectMapper` của Spring;
  - mọi key có prefix `devtool.cache.key-prefix` (service đặt, ví dụ `trade-bot-mcrs`);
  - TTL theo tên cache trong `devtool.cache.ttl.<cacheName>`, mặc định `devtool.cache.default-ttl` (mặc định 1 giờ);
  - Redis lỗi khi đọc hoặc ghi cache thì log `CACHE_ERROR cache=… key=…` kèm exception rồi coi như không có cache (dùng `CacheErrorHandler`), không làm hỏng request.
- Bỏ hẳn: `CacheUtil`, `RedisCacheService`, `LocalCacheService`, `MultiLevelCacheService`, `CacheMetricsService`, `CacheMonitorService`, `CachePolicy`, `RedisKey`. Chỉ số cache lấy qua Micrometer (`RedisCacheManager` bật statistics).
- **Quy tắc key / tên cache (chủ dự án đã chốt):** mỗi service tự quản lý key và tên cache của mình, đặt trong service (ví dụ `common/cache/CacheNames`). Chỉ key **được ít nhất hai service cùng đọc/ghi** mới được đưa vào core. Nơi đặt là một class hằng trong `core-redis` (ví dụ `SharedCacheNames`), mỗi hằng có comment ghi rõ những service nào dùng. Bản `1.0.0` chưa có key dùng chung nào. Khi chuyển từng service sau này, nếu phát hiện key trong `RedisKey` cũ đang được nhiều service dùng thì mới thêm vào đây.

### 4.6. `core-client`

Gọi service khác và lấy token.

- `TokenService`: lấy token client_credentials từ Keycloak (`devtool.client.token-uri`), cache trong Caffeine theo `clientId` và hết hạn trước `expires_in` 30 giây.
  - Retry có giới hạn bằng `RetryTemplate`: 3 lần, backoff 500 ms nhân đôi. Không dựa vào `@EnableRetry`.
  - Hết lượt retry thì ném `ExternalServiceException`.
  - **Bỏ toàn bộ Camunda** (`getCamundaCloudToken`, `client-oauth2.bpm-engine.token-uri`).
- Feign:
  - Interceptor trace: gắn `traceId`, `userId`, `username`.
  - Interceptor xác thực theo từng client: lấy từ branch `feat/feign-per-client-auth` (chưa merge), chuyển properties sang `record`. Cấu hình giữ prefix `service-client` như bạn đã duyệt:
    ```yaml
    service-client:
      client-id: ${SERVICE_CLIENT_ID:}
      client-secret: ${SERVICE_CLIENT_SECRET:}
      clients:
        <feign-name>:
          mode: SERVICE | FORWARD | NONE
          client-id: ...
          client-secret: ...
    ```
  - Khác với branch: lấy token lỗi thì **ném** `ExternalServiceException` (Rule 1.4), không gửi request đi khi thiếu token.
- `ErrorDecoder` (mới):
  - Service phía sau trả 4xx có envelope: ném lại `AppException` với cùng status và `errorCode`.
  - Trả 5xx, timeout hoặc body không đọc được: ném `ExternalServiceException` (502), giữ nguyên nhân gốc.
  - Bỏ `FeignClientException`.
- HTTP client cho API ngoài: bean `RestClient.Builder` có connect/read timeout từ `devtool.client.http.*` (mặc định 5 s / 30 s). Bỏ `RestTemplateConfig`, `RestTemplateUtil`, `ServiceCallClient`.
- Không log body request hay response ở bất kỳ mức nào. Chỉ log `method`, `url`, `status`, `durationMs`.

### 4.7. `core-kafka`

- `EventPublisher.publish(topic, key, payload)`: serialize JSON bằng `ObjectMapper` của Spring, gắn header trace, trả `CompletableFuture`. Gửi lỗi thì log `KAFKA_PUBLISH_FAILED topic=… key=…` kèm exception. Không log payload ở mức INFO.
- Cấu hình Kafka (kể cả SASL) do service khai báo qua `spring.kafka.*` chuẩn. Lib không đặt giá trị mặc định nào.
- `Topic` chuyển về từng service.

### 4.8. `core-starter`: logging

- Đóng gói `log4j2-spring.xml`: Console luôn bật, Elasticsearch **mặc định tắt** (`LOG_ELASTIC_ENABLED` mặc định `false`), **không có URL mặc định**. Bật mà thiếu URL thì appender báo lỗi qua StatusLogger và tự tắt.
- Đăng ký plugin bằng annotation processor của log4j2 (file `Log4j2Plugins.dat`), bỏ thuộc tính `packages=` đã deprecated.
- Viết lại `ElasticsearchLogAppender` thành nhiều class, mỗi class ≤ 400 dòng (Rule 3):
  - gom log thành lô gửi qua `_bulk` (tối đa 500 dòng hoặc 2 giây mỗi lô);
  - data stream tên `logs-<service>-default`, không đổi tên theo ngày;
  - retry có giới hạn mà không chặn hàng đợi;
  - bỏ tuỳ chọn trust-all SSL (dùng truststore của JVM).
- `spring-boot-starter-log4j2` lấy version theo BOM của Boot, không ghim `log4j-core`/`log4j-api`.

### 4.9. Bỏ khỏi lib, không thay thế

| Bỏ | Lý do / nơi chuyển về |
|---|---|
| `BaseService` | Field injection, ép 6 dependency (Rule 9). Service inject trực tiếp thứ nó cần |
| `ModelMapper`, `MapperUtil` | Rule 5.2 cấm copy bằng reflection. Dùng `from`/`to` viết tay |
| `JsonUtils` | Nuốt lỗi trả `null`, dùng `ObjectMapper` riêng lệch cấu hình Spring. Thay bằng `JsonCodec` (4.2). **Chủ dự án đã chốt:** service không inject `ObjectMapper` trực tiếp. Chỉ core (`JsonCodec`, cấu hình) và adapter trong `integrations/` được dùng `com.fasterxml.jackson.databind..`; annotation Jackson trên DTO vẫn được dùng. Ép bằng ArchUnit |
| `CommonUtil`, `StringUtils`, `ListUtil`, `DateUtil` | Trùng tên với Spring/Apache, dùng giờ hệ thống ngầm (Rule 6.2). Thay bằng `TextUtils`/`Ensure` hoặc `Clock` |
| `AiProviderClientService` + model | Nghiệp vụ của `ai-agent-mcrs` |
| `RedisKey`, `Topic`, `UserRole`, mã lỗi riêng | Về service sở hữu |

### 4.10. Thành phần sau này: `core-jpa` (ngoài phạm vi `1.0.0`)

Sẽ làm khi có service đầu tiên cần PostgreSQL hoặc MySQL, và dùng service đó để thử. Ghi lại để `1.0.0` không chặn đường:
- Gồm `spring-boot-starter-data-jpa` và Flyway. **Không** kèm driver: service tự khai báo `postgresql` / `mysql-connector-j` cùng module Flyway tương ứng.
- Kết nối dùng `spring.datasource.*` của Boot, không có URL hay user mặc định.
- `AuditableJpaEntity` (`@MappedSuperclass`): `Instant` và cùng `AuditorAware` với Mongo.
- Bắt buộc dùng Flyway, `ddl-auto=validate`, `open-in-view=false`, `hibernate.jdbc.time_zone=UTC`.
- Service dùng cả Mongo lẫn SQL phải tách package repository (`@EnableMongoRepositories` / `@EnableJpaRepositories`).
- Rule cần bổ sung quy tắc `@Transactional` cho SQL khi làm.

## 5. Hợp đồng API (dạng envelope giữ nguyên)

### 5.1. Envelope

```json
{ "traceId": "…", "path": "/trade-bot-mcrs/v1/...", "status": 200, "data": { } }
{ "traceId": "…", "path": "…", "status": 404, "errorCode": "COMMON_404", "errorMessage": "…" }
```

- Field: `traceId`, `path`, `status` (int), `errorCode`, `errorMessage`, `data`. Field null **bị bỏ đi** (`NON_NULL`) như hiện tại.
- `ApiResponse.ok(data)` tự điền `traceId` và `path` từ `RequestContext`, giống `BaseResponse.success(data)` hiện tại.
- `PageResponse`: `{"data": [...], "metadata": {"totalPages", "totalElements", "size", "currentPage"}}`, nằm trong `data` của envelope. `currentPage` giữ đúng giá trị `Page.getNumber()` như hiện tại.
- Thời điểm serialize theo `ISO_INSTANT` của Jackson: UTC, hậu tố `Z`, bỏ phần lẻ giây khi bằng 0.
- Có test JSON (snapshot) cho cả hai dạng để chặn việc vô tình đổi hợp đồng. Các snapshot này được xuất thành fixture cho core Node.js (`contracts/java-parity/`, Parity 9.4): success 200, các lỗi 400/401/403/404/409/502/500, mã riêng có status 424, page rỗng/đầu/cuối, body hỏng/413/415, trace có sẵn/thiếu/sai dạng, thời gian có/không phần lẻ giây, audit create/update.

### 5.2. Mã lỗi (chủ dự án đã chốt)
- **Core chỉ giữ các mã lỗi chung**: enum `CommonErrorCode` trong `core-common`, giữ nguyên chuỗi `COMMON_*`.
- **Mã lỗi riêng do từng service tự khai báo**: enum riêng của service implement interface `ErrorCode` của core, ví dụ `TradeBotErrorCode`. Service truyền mã đó vào các exception chuẩn (`new NotFoundException(TradeBotErrorCode.STRATEGY_NOT_FOUND, "Strategy", id)`). `GlobalExceptionHandler` của core đổi thành envelope mà không cần biết mã riêng.
- **HTTP status lấy từ `errorCode.status()`.** Mã mặc định của mỗi exception có status như bảng dưới. Mã riêng của service nên có status khớp loại exception; khác (ví dụ `424` cho phụ thuộc cấu hình bị chặn) thì ghi lý do trong enum. Nhờ vậy không cần thêm exception vào core cho từng status.
- Bảng loại exception (Rule 8.7):

  | Exception | Status | Mã mặc định |
  |---|---|---|
  | `NotFoundException` | 404 | `COMMON_404` |
  | `ValidationException` | 400 | `COMMON_400` |
  | `ConflictException` | 409 | `COMMON_409` |
  | `UnauthorizedException` | 401 | `COMMON_401` |
  | `ForbiddenException` | 403 | `COMMON_403` |
  | `ExternalServiceException` | 502 | `COMMON_502` (mã chung mới) |
  | Lỗi không lường trước | 500 | `COMMON_500` |

- **Chi tiết lỗi validate (chủ dự án chốt 2026-12-04):** `ValidationException` có thể mang danh sách lỗi `List<FieldError>` với `FieldError(String field, String code, String message, Object allowed)` (`allowed` có thể `null`). Khi danh sách không rỗng, handler đặt nó vào `data` của envelope lỗi: `{traceId, path, status: 400, errorCode, errorMessage, data: {errors: [...]}}`. Lỗi validate Bean Validation (`MethodArgumentNotValidException`) cũng trả cùng dạng, `code` là tên constraint. Không có danh sách thì không có `data`, giữ hợp đồng cũ. Snapshot test và fixture parity thêm ca này; core Node.js trả cùng dạng (Parity 9.4). Người dùng đầu tiên: rule/setup validate của tradebot (`docs/superpowers/specs/tradebot/trade-bot-mcrs/rule.md` §8.5).
- `COMMON_001` (`DATA_NOT_FOUND`) vẫn giữ trong `CommonErrorCode` cho các service chưa chuyển, nhưng được đánh `@Deprecated`. Thay đổi status của tradebot (404/409) ở `specs/trade-bot-mcrs-migration.md` mục 2.

### 5.3. Endpoint của tradebot

Đã chuyển sang `specs/trade-bot-mcrs-migration.md` (mục 2).

### 5.4. Lan truyền user giữa các service
- Service A gọi service B bằng token service account (mode `SERVICE`). B **chỉ** tin header `userId`/`username` khi principal là service account Keycloak (`preferred_username` bắt đầu bằng `service-account-`).
- Với mode `FORWARD`, B lấy user từ chính token được chuyển tiếp.
- Đây là quyết định của Claude, để vá lỗi giả mạo `createdBy` qua header.

## 6. Chuyển `trade-bot-mcrs`

Đã chuyển sang `specs/trade-bot-mcrs-migration.md` (mục 3). Mục này giữ số để các tài liệu khác không phải đổi dẫn chiếu.

## 7. Thứ tự làm

1. Dựng khung multi-module, `core-parent`, CI `verify`. Viết `core-common` cùng test.
2. `core-starter` (web, security, logging) cùng test auto-configuration (`ApplicationContextRunner`) và snapshot JSON của envelope.
3. `core-mongo`, `core-redis`.
4. `core-client` (lấy code từ branch Feign), `core-kafka`.
5. Phát hành `1.0.0`.
6. Chuyển tradebot theo `specs/trade-bot-mcrs-migration.md`: kiểm kê key config ở từng môi trường và chạy migrate `config.value` (6.4) trước khi deploy, chạy lại toàn bộ test, smoke test trên môi trường dev: gọi API configs và secrets, kiểm tra envelope, auditing, log.

Các bước 1–5 có thể phát hành `1.0.0-RC1` trước để chuyển tradebot thử, sau đó mới chốt `1.0.0`. Đây là quyết định của builder.

## 8. Để builder tự quyết
- Tên class và package chi tiết trong từng module, miễn đúng Rule.
- Cách viết lại appender Elasticsearch, miễn đạt các yêu cầu ở 4.8.
- Tên property cụ thể dưới `devtool.*`, miễn có tài liệu (README của từng module liệt kê đủ property).
- Có phát hành RC trước hay không.

## 9. Đối chiếu với bản review

| Lỗi trong review | Xử lý |
|---|---|
| `@Retryable` không chạy | `RetryTemplate` tường minh (4.6) |
| `RestTemplate` không timeout | `RestClient` có timeout (4.6) |
| `ObjectMapper` đè Boot | Chỉ dùng customizer (4.3) |
| `RedisConfig` đè Boot, serializer sai | Dùng auto-config của Boot + `RedisCacheManager` JSON (4.5) |
| Key phân trang sai | Dùng `spring.data.web.pageable` của Boot (4.3) |
| Local cache bỏ qua TTL, rò connection | Bỏ các class đó (4.5) |
| `FeignClientException` không được ném | `ErrorDecoder` (4.6) |
| Kafka nuốt lỗi bất đồng bộ, log payload | `EventPublisher` (4.7) |
| `application.yaml` của lib nạp vào mọi service | Bỏ, dùng properties `record` (4.1) |
| Có thể log `client_secret` | Không log body (4.6) |
| Log đổ lên Elasticsearch thật | Mặc định tắt, không URL mặc định (4.8) |
| Endpoint xoá cache token public | Bỏ endpoint (4.3) |
| Tin header `userId` | 5.4 |
| `pom.xml` ghim version, property thừa, `commons-lang3` ngầm | BOM, bỏ ghim, bỏ `CommonUtil` (3, 4.9) |
| File rác, code chết | 4.1, 4.4 |
| Nghiệp vụ riêng trong lib | 4.9 |

## 10. Quyết định của Claude (chủ dự án kiểm tra lại)

1. Chia module như mục 4.1; package gốc đổi sang chữ thường `vn.devtool.core`. Mô hình parent + `core-starter` + thành phần do chủ dự án chốt; tên module cụ thể là quyết định của Claude.
2. Giá trị mặc định nằm trong properties `record`, đặt dưới namespace `devtool.*`. Riêng `service-client.*` giữ tên cũ.
3. Cache dùng Spring Cache + Redis (`@Cacheable`), bỏ API `CacheUtil`. Việc bỏ cache hai tầng, bỏ cache config của tradebot và quy tắc key dùng chung đã được chủ dự án chốt (4.5, 6.2).
4. Bỏ `RestTemplate`, dùng `RestClient`. Bỏ `ServiceCallClient`, dùng Feign cho gọi nội bộ.
5. Lấy token lỗi thì ném lỗi, không gửi request thiếu token.
6. Chỉ tin header `userId` khi người gọi là service account (5.4). Claim lấy `userId` giữ thứ tự hiện tại.
7. Sort mặc định `createdAt DESC`, size 10 như hiện tại. Bỏ `sort-parameter: id,asc` đang cấu hình sai trong tradebot.
8. Đổi `LocalDateTime` sang `Instant` không cần migrate dữ liệu (6.3).
9. Config tradebot có kiểu khai báo trong `ConfigKey`, `value` lưu dạng cấu trúc (chủ dự án đã chốt, 6.4). Phần Claude tự quyết: thêm endpoint `GET /v1/admin/config-keys`, không lưu `valueType` vào DB (lấy từ `ConfigKey` khi đọc), migrate dừng lại khi gặp bản ghi lỗi.
10. Appender Elasticsearch mặc định tắt, gửi theo `_bulk`, bỏ tuỳ chọn trust-all SSL.
11. Bỏ `TokenCacheController`, `MongoSchemaService`, `AiProviderClientService` khỏi lib.
12. Thêm mã chung `COMMON_502` cho `ExternalServiceException`.
13. `JsonCodec` thay `JsonUtils`; không dùng `ObjectMapper` trong service (chủ dự án đã chốt, 4.2, 4.9).
14. HTTP status đi theo `ErrorCode.status()` (5.2), để mã riêng như `424` không cần exception mới.
15. Header trace tên `traceId`, có kiểm tra định dạng, trả lại trong response; access log một dòng mỗi request (4.3).
16. `page` đánh số từ 0, thêm tie-breaker `id`; 413/415 và sort sai dùng `COMMON_400` (4.3).
17. Actor hệ thống `service-account-<tên service>` cho auditing khi không có người dùng (4.4).
18. Giá trị mặc định cổng 8080/8081 và probe nằm trong core (4.3).

## 11. Đồng bộ với core Node.js

Core Node.js (`develop-tool-nodejs-core-lib`) dùng **cùng hợp đồng** ở mục 5 và cùng tên module ở mục 4.1. Đối chiếu chi tiết ở Parity mục 2. Những điểm phải giữ giống nhau giữa hai core:

| Chủ đề | Nguồn chuẩn |
|---|---|
| Envelope, `PageResponse`, NON_NULL, `ISO_INSTANT` | 5.1 |
| Cây exception, `COMMON_*`, status theo `ErrorCode` | 5.2 |
| Header `traceId`, thứ tự claim, tin header `userId` chỉ từ service account | 4.3, 5.4 |
| Role mapping, audience bắt buộc, `PUBLIC_ROUTES` | 4.3, Rule Keycloak 13 |
| Phân trang 0-based, size 10/100, sort `createdAt DESC` + tie-breaker | 4.3 |
| Audit field `created_at`/`updated_at`/`created_by`/`updated_by`, actor hệ thống | 4.4 |
| Log Elasticsearch `_bulk`, data stream `logs-<service>-default` | 4.8 |
| Tên biến môi trường, cổng 8080/8081, probe | Rule Deploy 3.6, 5.1, 5.2 |
| `core-client`: mode, retry token, header gửi kèm, `ErrorDecoder` | 4.6 |

Đổi một trong các điểm trên phải sửa **cả hai core trong cùng release**. Fixture ở 5.1 là bằng chứng tương thích; core Node.js chỉ phát hành khi fixture pass. Thêm `ApiResponse.created/accepted` (201/202) hoặc mã `COMMON_*` cho 429/503/504 đang là quyết định còn mở (Parity 14).
