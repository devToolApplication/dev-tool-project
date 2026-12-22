# Chuyển `trade-bot-mcrs` sang core lib Java 1.0.0

Ngày: 2026-12-03 · Trạng thái: đã duyệt (2026-12-04) cùng `specs/2026-12-03-core-lib-starters-design.md`

Tài liệu này gom **mọi việc riêng của `trade-bot-mcrs`** khi chuyển sang core lib Java `1.0.0`. Trước đây các việc này nằm rải ở thiết kế core lib (mục 5.2, 5.3, 6), rule phân quyền (mục 12) và rule deploy (mục 10).

Tài liệu liên quan:
- `specs/2026-12-03-core-lib-starters-design.md` (**Spec core Java**): thiết kế core lib, hợp đồng API chung.
- `rules/be-code-structure-rules.md` (**Rule**), `rules/be-keycloak-authorization-rules.md` (**Rule Keycloak**), `rules/deployment-k8s-rules.md` (**Rule Deploy**).
- `docs/superpowers/specs/tradebot/decisions/ADR-001-ai-agent-integration.md` (đã sửa đổi 2026-12-04).
- Spec của service: `docs/superpowers/specs/tradebot/trade-bot-mcrs/README.md`; toàn hệ thống: `docs/superpowers/specs/tradebot/README.md`.

---

## 1. Phạm vi

- Repo `trade-bot-mcrs` (Java 21, Spring Boot 3.5). Service đầu tiên chuyển sang core `1.0.0`.
- Phải xong trước khi deploy bản mới: migrate `config.value` (3.4), tạo role và group Keycloak mới (4.3), tạo Secret riêng (5.2).
- Không gồm tính năng mới của tradebot (rule engine, đồng bộ nến, các API trong spec trade-bot-admin).

## 2. Thay đổi hợp đồng API (chủ dự án đã đồng ý)

Envelope và `PageResponse` giữ nguyên dạng (Spec core Java 5.1). Chỉ đổi status và endpoint như sau.

- **Thay đổi hợp đồng của tradebot** (chủ dự án đã đồng ý): không tìm thấy bản ghi đổi từ 400 + `COMMON_001` thành 404 + `COMMON_404`; trùng category/key đổi từ 400 + `COMMON_400` thành 409 + `COMMON_409`. `COMMON_001` (`DATA_NOT_FOUND`) vẫn giữ trong `CommonErrorCode` cho các service chưa chuyển, nhưng được đánh `@Deprecated`.

Theo Rule 4.4, mỗi tài nguyên chỉ có một endpoint danh sách, có phân trang:
- `GET /v1/admin/configs?category=&key=&page=&size=&sort=` trả `ApiResponse<PageResponse<ConfigResponse>>`.
- `GET /v1/admin/trade-bot-secrets?...` (và endpoint tương ứng trong `TradeBotSecretUserController`) theo cùng cách.
- **Bỏ** endpoint `/page` và các endpoint trả toàn bộ danh sách không phân trang. Frontend đang gọi chúng phải sửa.
- Các endpoint theo id (`GET/PUT/DELETE /{id}`, `POST`) giữ nguyên đường dẫn.

Frontend đang gọi `/page`, endpoint trả toàn bộ danh sách, hoặc dựa vào 400 + `COMMON_001` phải sửa cùng đợt.

## 3. Code, dependency và dữ liệu

### 3.1. Dependency và khởi động
- `pom.xml`:
  - parent đổi từ `spring-boot-starter-parent` sang `develop-tool-core-parent:1.0.0`;
  - dependency core chỉ còn `core-starter` và `core-mongo` (như ví dụ ở Spec core Java 4.1); bỏ `develop-tool-core-lib:0.0.41`. Khối `<repositories>` trỏ GitHub Packages của core **giữ lại** (cần cho cả parent lẫn dependency), chỉ sửa ghi chú sai "mos-core-lib". Settings/CI phải có token đọc GitHub Packages như hiện tại;
  - bỏ các version ghim mà parent đã quản lý (`jackson-datatype-jsr310`, lombok…). Thư viện riêng của tradebot (`binance-derivatives-trading-usds-futures`) vẫn giữ version.
  - Tradebot chưa có Feign client, chưa dùng Kafka và sau đợt này không còn dùng cache (3.2), nên chưa khai báo `core-client`, `core-kafka`, `core-redis`. Cấu hình `spring.data.redis.*` trong `application.yml` và biến môi trường `REDIS_*` được bỏ theo.
- `TradeBotMcrsApplication`: bỏ `@ComponentScan({"com.lamld", "vn.devTool.core"})`.
- `application.yml`:
  - Khai báo đủ cấu hình trước đây được nạp ngầm từ `application.yaml` của lib: `spring.security.oauth2.resourceserver.jwt.issuer-uri`, `devtool.web.security.*` (thay `spring.security.public-routes`/`cors-allow-url`), `devtool.openapi.*` (thay `springdoc.title`…), logging.
  - Bỏ `spring.data.web.pageable.sort-parameter: id,asc`. Key này đặt **tên** của query param sort, không phải sort mặc định. Giá trị hiện tại khiến `?sort=` của client bị bỏ qua. Sort mặc định lấy theo Spec core Java 4.3.
  - Cập nhật `.env.example` và `cicd/k8s/.env.example` theo key mới.

### 3.2. Code

| Hiện tại | Sau khi chuyển |
|---|---|
| `extends BaseService`, `redisKey`, `cacheUtil` | Bỏ kế thừa và **bỏ hẳn cache của module config** (chủ dự án đã chốt). Lý do: `ConfigQueryService` chỉ phục vụ màn hình admin, không có code nghiệp vụ nào đọc config; cache theo id gần như không có tác dụng, còn các key `configByKey`/`configFindAll` thì chỉ bị xoá chứ không ai ghi vào. Khi bot thật sự đọc config lúc chạy thì thêm `findValue(category, key)` có `@Cacheable`, tên cache đặt trong `common/cache/CacheNames` của tradebot |
| `ConfigStorage`, `TradeBotSecretStorage` (`extends BaseService` để lấy `mongoTemplate`, phần lớn method chỉ gọi thẳng sang repository) | Bỏ lớp `Storage` (Rule 3, "không tạo lớp chỉ chuyển tiếp"). Query lọc và phân trang chuyển vào `ConfigRepositoryImpl` / `TradeBotSecretRepositoryImpl` (`…RepositoryCustom` + `MongoTemplate`, Rule 9). Service gọi thẳng repository. Phần chuẩn hoá `category`/`key` (`trim`) chuyển vào request/command hoặc `TextUtils` |
| `BusinessException(BusinessErrorCode.X)` | `NotFoundException` / `ConflictException` / `ValidationException` từ `core-common`. Mã riêng nếu cần đặt trong `common/error/TradeBotErrorCode` |
| `common/util/Ensure` riêng | Dùng `Ensure` của `core-common`, xoá bản riêng |
| `BaseResponse` / `BasePageResponse` | `ApiResponse` / `PageResponse` |
| `BaseEntity` (`LocalDateTime`) | `AuditableEntity` (`Instant`) |
| `UserRole.HAS_TRADE_BOT_ADMIN` | `common/security/Permissions.CAN_WRITE_CONFIG` và các quyền `CAN_*` khác theo Rule Keycloak 4.2 và mục 4.1–4.2 (role `TRADE_BOT_*`); role cũ `trade_bot_admin` chuyển dần theo mục 4.3 |
| `JsonUtils` (1 chỗ, `ConfigResponse`) | Bỏ, xem 3.4 (config có kiểu) |
| `vn.devTool.core.base.type.Status` | `vn.devtool.core.common.Status` (cùng giá trị) |
| Tên method `create/update/delete/getById/findAll/findPage` | `createConfig/updateConfig/deleteConfig/getConfig/findConfigs/searchConfigs` (Rule 5.1); tương tự cho module `secret` |

- Test hiện có (`ConfigCommandServiceTest`, `TradeBotSecretCommandServiceTest`, `EnsureTest`, `MongoFilterUtilsTest`) được cập nhật theo API mới. `EnsureTest` chuyển sang `core-common`.
- Smoke test ở mục 6 bỏ phần kiểm tra cache của tradebot.

### 3.3. Dữ liệu
- Đổi `LocalDateTime` sang `Instant` cho `created_at`/`updated_at` **không cần migrate dữ liệu**. Lý do:
  - Auditing tạo `LocalDateTime` theo múi giờ JVM, và Spring Data Mongo đổi nó sang `Date` cũng theo đúng múi giờ JVM đó. Vì vậy giá trị `Date` đã lưu luôn là thời điểm thật.
  - Đọc lại thành `Instant` cho đúng thời điểm, dù trước đây JVM chạy múi giờ nào.
- Từ nay giá trị không còn phụ thuộc múi giờ JVM. Không cần đặt `-Duser.timezone`.
- `config.value` đổi từ chuỗi chứa JSON sang giá trị có cấu trúc (BSON) và kiểm tra theo kiểu khai báo, xem 3.4. Cần migrate một lần.

### 3.4. Config có kiểu (chủ dự án đã chốt, cách A)

Mỗi config được **khai báo sẵn kiểu giá trị trong code**. Không còn đoán kiểu lúc đọc.

```java
// modules/tradingconfig/domain/type/ConfigKey.java
public enum ConfigKey {
    RISK_LIMITS("risk", "limits", RiskLimits.class, "Giới hạn rủi ro"),
    TRADING_ENABLED("bot", "trading-enabled", Boolean.class, "Bật/tắt đặt lệnh");
    // category(), key(), valueType(), description(), static ConfigKey parse(category, key)
}

// modules/tradingconfig/domain/model/RiskLimits.java
public record RiskLimits(int maxLeverage, List<String> symbols) {}
```

- **Lưu:** `ConfigEntity.value` kiểu `Object`, Mongo lưu thẳng cấu trúc (object, mảng, số, boolean, chuỗi). Unique `(category, key)` giữ nguyên.
- **Ghi** (`createConfig` / `updateConfig`):
  - `category`/`key` phải khớp một `ConfigKey`; nếu không thì ném `ValidationException` với mã `TradeBotErrorCode.CONFIG_KEY_UNSUPPORTED`.
  - `value` trong body là JSON thật (`"value": {...}`), được đổi sang `valueType` bằng `JsonCodec.convert` và qua Bean Validation của record nếu có. Sai dạng thì trả 400, message nói rõ field nào sai.
  - Lưu bản đã chuẩn hoá, tức là chuyển lại thành dạng cấu trúc từ record.
- **Đọc cho bot:** `ConfigQueryService.getValue(ConfigKey key)` trả đúng kiểu (`<T> T getValue(ConfigKey)` hoặc một method riêng cho mỗi key, builder tự chọn). Chưa có bản ghi thì ném `NotFoundException`; cần giá trị mặc định thì khai báo mặc định trong `ConfigKey`, không gán ngầm ở chỗ gọi. Cache cho luồng này chỉ thêm khi bot thật sự đọc config lúc chạy (3.2).
- **Đọc cho admin:** `ConfigResponse` trả `value` như đã lưu (JSON object/mảng/số/chuỗi), kèm `valueType` (tên kiểu) để UI hiển thị.
- **API cho admin (mới, quyết định của Claude):** `GET /v1/admin/config-keys` trả danh sách key đã khai báo `{category, key, valueType, description}`, để UI biết được phép tạo config nào. Các endpoint CRUD giữ như mục 2, chỉ thêm kiểm tra.
- **Migrate dữ liệu cũ (một lần, trước khi deploy bản mới):**
  1. Liệt kê mọi `(category, key)` đang có trong collection `config` ở từng môi trường.
  2. Với mỗi cặp, khai báo một `ConfigKey` cùng kiểu phù hợp. Cặp nào không còn dùng thì chủ dự án quyết định xoá.
  3. Chạy script migrate: parse chuỗi `value` thành giá trị có cấu trúc, kiểm tra theo kiểu, ghi lại. Bản ghi nào không hợp lệ thì dừng script và in danh sách, **không tự sửa hay bỏ qua**.
  4. Script và kết quả chạy được đính kèm PR.

## 4. Phân quyền Keycloak

### 4.1. Role, quyền và permission frontend

| Role Keycloak | Permission frontend | Quyền backend | Ai có |
|---|---|---|---|
| `TRADE_BOT_VIEWER` | `TRADE_BOT_READ` | `CAN_READ` | group `trade-bot-viewers` |
| `TRADE_BOT_OPERATOR` (⊃ VIEWER) | `TRADE_BOT_RUNTIME_OPERATE` | `CAN_READ`, `CAN_OPERATE_RUNTIME` | group `trade-bot-operators` |
| `TRADE_BOT_ADMIN` (⊃ OPERATOR) | `TRADE_BOT_CONFIG_WRITE` | tất cả, gồm `CAN_WRITE_CONFIG` | group `trade-bot-admins` |
| `TRADE_BOT_AI` | — | `CAN_READ`, `CAN_WRITE_DRAFT`, các quyền AI theo ADR-001; **không** có `CAN_WRITE_CONFIG` | service account client `trade-bot-ai` (MCP server `tradebot-mcp` dùng thay agent `tradebot-analyst`) |
| `TRADE_BOT_SERVICE` | — | `/v1/internal/**` (theo Rule Keycloak mục 5) | client của job-service (`tick`); client `ai-agent-mcrs` (callback AI job) |

### 4.2. Endpoint hiện có

| Endpoint | Hiện tại | Sau khi sửa |
|---|---|---|
| `/v1/admin/configs/**` | `hasRole('trade_bot_admin')` | `CAN_WRITE_CONFIG` |
| `/v1/admin/configs` (GET, đọc cho admin) | như trên | `CAN_WRITE_CONFIG`, vì màn hình cấu hình chỉ dành cho ADMIN |
| `/v1/admin/config-keys` (mới) | — | `CAN_WRITE_CONFIG` |
| `/v1/admin/trade-bot-secrets/**` | `hasRole('trade_bot_admin')` | `CAN_WRITE_CONFIG` |
| `/v1/trade-bot-secrets` (`TradeBotSecretUserController`) | **Không có `@PreAuthorize`**: ai có token hợp lệ của realm cũng gọi được | `CAN_READ` ở mức class. Response **không** chứa giá trị secret (Rule Keycloak 8). Kiểm tra lại xem có cần endpoint này không |

### 4.3. Chuyển từ role cũ `trade_bot_admin`

> Đã xong: realm không còn role `trade_bot_admin`, file role trong `server-install` không khai nữa. Các bước dưới đây giữ lại làm lịch sử.

1. Tạo các role và group mới theo Rule Keycloak 10.3 (chạy `./install.sh <cụm> keycloak`).
2. Đưa người dùng đang có `trade_bot_admin` vào group `trade-bot-admins`.
3. Thêm `trade_bot_admin` làm composite **con** của `TRADE_BOT_ADMIN` trong thời gian chuyển. Như vậy người có role mới vẫn qua được code cũ.
4. Deploy tradebot dùng `Permissions` mới.
5. Kiểm tra không còn service hay frontend nào kiểm tra `trade_bot_admin`, rồi gỡ role cũ khỏi người dùng và xoá role.

Làm tương tự cho các role cũ không có tiền tố của service khác (`admin`, `user`, `ai_agent_admin`…) khi service đó chuyển sang core `1.0.0`.

### 4.4. Cấu hình tradebot

```yaml
# application.yml
spring.security.oauth2.resourceserver.jwt:
  issuer-uri: ${OAUTH2_ISSUER_URI}
  audiences: ${OAUTH2_AUDIENCE}           # trade-bot-mcrs
devtool.web.security:
  public-routes: ${PUBLIC_ROUTES:/v1/public/**}
  cors-allowed-origins: ${CORS_ALLOWED_ORIGINS}
```

- Bỏ khỏi cấu hình các biến đang không dùng: `ALLOWED_CLIENT`, `SCOPE_READ`, `SCOPE_WRITE`, `SCOPE_DELETE`, `SCOPE_UPDATE`.
- `PUBLIC_ROUTES` bỏ `/actuator/**`. Swagger chỉ public ở dev.

## 5. Deploy trên K8s

### 5.1. Việc cần làm ngay (bảo mật)

| # | Vấn đề hiện tại | Việc làm |
|---|---|---|
| 1 | `keycloak-secret` (gồm tài khoản admin Keycloak) nằm trong namespace ứng dụng, service nào cũng mount được | Chuyển tài khoản admin sang namespace `authentication`, theo cấu trúc mới của `server-install` (`specs/2026-12-03-server-install-restructure-design.md`, mục 7.2) |
| 2 | Deployment tradebot mount `keycloak-secret` (tài khoản admin Keycloak) và `zeebe-secret`, dù tradebot không dùng | Bỏ hai `secretRef` này |
| 3 | `PUBLIC_ROUTES` chứa `/actuator/**`, và ingress route cả `/trade-bot-mcrs/actuator/...`: metrics Prometheus đang mở ra internet | Chuyển actuator sang cổng 8081 (Rule Deploy 5.1), bỏ khỏi `PUBLIC_ROUTES` |
| 4 | `LOG_ELASTIC_SSL_SKIP_VERIFY=true` | Core `1.0.0` bỏ tuỳ chọn này. Mount CA của Elastic vào truststore JVM (5.3) |

### 5.2. Hiện tại → sau khi sửa

| Mục | Hiện tại | Sau khi sửa |
|---|---|---|
| File cấu hình | `.env.example` vừa là mẫu vừa là cấu hình thật, đoán secret bằng tên | `config.env` + `secret.keys` + `secret.example.env` (Rule Deploy 2, 3, 4) |
| Secret | `mongodb-secret`, `redis-secret`, `elastic-log-secret`, `keycloak-secret`, `zeebe-secret` dùng chung | `trade-bot-mcrs-secret` riêng (file `server-install/clusters/devtool-vps/secrets/dev-tool-application/trade-bot-mcrs-secret.env`): `MONGODB_URI` (user Mongo riêng), `LOG_ELASTIC_USERNAME`, `LOG_ELASTIC_PASSWORD` |
| Redis | `redis-secret` + `REDIS_*` | Bỏ, vì tradebot không còn dùng cache (mục 3.1) |
| Image tag | `${BUILD_NUMBER}` + `latest` | `${GIT_SHORT}-${BUILD_NUMBER}`, không `latest` |
| Deploy | `kubectl apply` rồi `rollout restart`, không chờ | `apply --server-side` rồi `rollout status`, hỏng thì `rollout undo` (Rule Deploy 8.3) |
| Cổng | Container dùng `31002` (lấy từ `NODE_PORT`) | `8080` cho API, `8081` cho actuator |
| Probe | Liveness và readiness cùng gọi `/actuator/health` | startup/readiness/liveness tách theo Rule Deploy 5.2 |
| Pod | Chạy root, có thể ghi root FS, không có securityContext | Theo Rule Deploy 5.5 |
| Test | `-DskipTests` | `./mvnw -B verify` |
| Biến thừa | `ALLOWED_CLIENT`, `SCOPE_*`, `CAMUNDA_ENABLE`, `SORT_PARAMETER`, `REDIS_*`, `NODE_PORT`, `LOG_ELASTIC_BASE_URL` + `LOG_ELASTIC_URL` cùng lúc, `LOG_ELASTIC_SSL_SKIP_VERIFY`, `LOG_ELASTIC_TIME_ZONE` | Xoá |
| Ingress | Host IP viết cứng, annotation `kubernetes.io/ingress.class` cũ | `INGRESS_HOST` từ pipeline, `ingressClassName` |

### 5.3. CA của Elasticsearch

ECK tạo sẵn Secret `elasticsearch-es-http-certs-public` (namespace `system-infra`) chứa `ca.crt`. Các bước:
1. `server-install` (thành phần `060-elastic`) sao chép CA sang namespace `dev-tool-application` thành Secret `elastic-ca`. Nội dung là chứng chỉ công khai, không phải bí mật.
2. Deployment mount `elastic-ca` vào `/etc/elastic-ca/ca.crt`.
3. Một `initContainer` dùng cùng image JRE, chạy `keytool -importcert` vào truststore ghi trong `emptyDir`. Container chính dùng `JAVA_TOOL_OPTIONS` có thêm `-Djavax.net.ssl.trustStore=/truststore/cacerts`.

Service Node.js không cần initContainer: mount `elastic-ca` rồi đặt `NODE_EXTRA_CA_CERTS=/etc/elastic-ca/ca.crt`.

Nếu thấy rườm rà, có thể cấu hình Elastic cho phép HTTP nội bộ trong cụm (chỉ trong namespace hệ thống, có NetworkPolicy). Quyết định nằm ở `server-install`.

## 6. Thứ tự làm

1. Chờ core Java phát hành `1.0.0` (hoặc `1.0.0-RC1`), Spec core Java mục 7 bước 1–5.
2. `server-install`: tạo role, group, client `trade-bot-mcrs` (4.3 bước 1), tạo `trade-bot-mcrs-secret.env` với user Mongo riêng (5.2), chạy `./install.sh <cụm> keycloak` và `--secrets-only`.
3. Kiểm kê key config ở từng môi trường, khai báo `ConfigKey`, chạy script migrate `config.value` (3.4).
4. Sửa code theo mục 3, phân quyền theo mục 4, manifest và pipeline theo mục 5. Chạy lại toàn bộ test, gồm test 401/403/2xx (Rule Keycloak 11).
5. Deploy lên dev. Smoke test: gọi API configs và secrets, kiểm tra envelope, status 404/409, auditing (`created_at` kiểu `Instant`), log, probe trên cổng 8081.
6. Sau khi frontend và người dùng đã chuyển: gỡ role cũ `trade_bot_admin` (4.3 bước 5), xoá các Secret dùng chung không còn ai mount.
