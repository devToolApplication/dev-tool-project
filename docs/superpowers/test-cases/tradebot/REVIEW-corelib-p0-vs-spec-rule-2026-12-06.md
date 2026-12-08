# Báo cáo: core-lib 1.0.0 và code P0 marketdata so với spec và rule

Ngày: 2026-12-06 · Người review: Claude · Trạng thái: đã chốt phương án đủ 34 mục (mục 6). Tiền đề triển khai: sửa các spec liệt kê cuối mục 6

## 1. Phạm vi

| Phần | Đối chiếu với | Mức đọc |
|---|---|---|
| `libs/develop-tool-core-lib` (core-common, core-starter, core-mongo, core-redis, core-client, core-kafka, core-parent) | `docs/standards/specs/2026-12-03-core-lib-starters-design.md`, `docs/standards/specs/modules/java/*.md`, `rules/be-code-structure-rules.md`, `rules/be-keycloak-authorization-rules.md` | Đọc từng dòng toàn bộ `src/main` và `pom.xml`. Test chỉ đối chiếu tên file với danh sách test bắt buộc, chưa đọc nội dung |
| `services/trade-bot-mcrs`: marketdata, signal (tick), `integrations/binance`, `common/*` | `specs/tradebot/trade-bot-mcrs/marketdata.md`, plan P0, rule BE | Đọc từng dòng `src/main` (xem `REVIEW-code-marketdata-vs-spec-rule-2026-12-05.md` mục 10–11). Đã xác minh lại trên code hiện tại ngày 2026-12-06: các lỗi dưới đây vẫn còn |

**E2E tradebot:** artifact `target/surefire-reports/com.lamld.tradebotmcrs.e2e.MarketDataE2ETest.txt` (2026-12-06 03:20) ghi 1 test, 0 lỗi, 72,83 s, chạy với Mongo thật (Testcontainers hoặc `MD_E2E_MONGODB_URI`). Đây là **một** luồng E2E: `JwtDecoder` bị mock (`@MockitoBean`), Binance giả lập bằng WireMock. Kết quả không chứng minh mọi case trong T02 đã chạy, cũng không kiểm Keycloak hay Binance thật.

**Chưa làm:** chạy `mvn verify` cho core-lib; kiểm tra realm Keycloak có composite `VIEWER ⊂ OPERATOR ⊂ ADMIN`. URL websocket đã được đối chiếu với [Binance Connect](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect) và [Live Subscribe](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Live-Subscribing-Unsubscribing-to-streams): với JSON `SUBSCRIBE` và combined payload, dùng routed URL `/market/stream`.

Mức độ: **MUST** = sai spec/rule hoặc gây sai nghiệp vụ, lộ dữ liệu; **SHOULD** = lệch rule hoặc rủi ro vận hành; **NIT** = nhỏ, sửa khi tiện.

## 2. Tổng hợp

| Phần | MUST | SHOULD | NIT |
|---|---|---|---|
| core-lib | 2 (L1, L2) | 6 (L3–L8) | 6 (L9–L14) |
| P0 marketdata | 3 (A1–A3) | 17 (B1–B12, C11, W1, W10, Ar9, Ar13) | – |

Mỗi vấn đề có 2–3 phương án. Phương án đánh ★ là gợi ý của Claude.

---

## 3. Core-lib

### L1 · MUST · Chặn `/v1/internal/**` trong public routes có thể bị lách
- **Vị trí:** `core-starter/.../config/SecurityConfiguration.java`, `SecurityConfigurationValidator.validate`.
- **Lệch:** spec 4.3 (việc 6) và Rule Keycloak 13: public routes chứa `/v1/internal/**` hoặc `/actuator/**` thì không khởi động. Code chỉ thử khớp pattern với đường dẫn giả `/v1/internal/__core_public_route_guard__`. Pattern cụ thể như `/v1/internal/pipeline/tick` không khớp đường giả đó nên **lọt qua**, endpoint nội bộ thành public.
- **Phương án:**
  - ★ (a) Từ chối mọi pattern bắt đầu bằng `/v1/internal` hoặc `/actuator`, **và** mọi pattern khớp đường giả (giữ kiểm tra hiện tại để bắt `/**`, `/v1/**`). Thêm test cho `/v1/internal/x`, `/v1/*/tick`, `/**`.
  - (b) Bỏ cấu hình tự do, chỉ cho public route có tiền tố `/v1/public/`. Chặt nhất nhưng các service đang mở route khác phải đổi.

### L2 · MUST · Body phản hồi lỗi của service khác bị ghi vào log
- **Vị trí:** `core-client/.../FeignErrorDecoder.decode` (nhánh 5xx) kết hợp `GlobalExceptionHandler.appError`.
- **Lệch:** spec 4.6 và core-client §6: không log body request/response ở bất kỳ mức nào. Nhánh 5xx gắn `FeignException.errorStatus(...)` làm `cause`. Message của `FeignException` chứa một phần body. `GlobalExceptionHandler` log mọi `AppException` ≥ 500 **kèm stacktrace**, nên body (có thể chứa dữ liệu nhạy cảm) đi vào log.
- **Phương án:**
  - ★ (a) Không dùng `FeignException` làm cause. Tạo cause riêng chỉ chứa `method`, `url` đã che, `status`.
  - (b) Giữ cause nhưng cấu hình Feign không đọc body vào message. Phụ thuộc phiên bản Feign, khó đảm bảo lâu dài.

### L3 · SHOULD · Cache Redis bật default typing `LaissezFaire` cho mọi kiểu
- **Vị trí:** `core-redis/.../CacheAutoConfiguration.cacheConfiguration`.
- **Lệch:** `activateDefaultTyping(LaissezFaireSubTypeValidator, EVERYTHING)` cho phép đọc lại **bất kỳ class nào** ghi trong JSON. Ai ghi được vào Redis có thể chèn gadget class và chạy mã khi service đọc cache. `EVERYTHING` cũng đã deprecated từ Jackson 2.16. Spec 4.5 chỉ yêu cầu "value lưu JSON bằng `ObjectMapper` của Spring".
- **Phương án:**
  - ★ (a) Dùng `BasicPolymorphicTypeValidator` chỉ cho phép package của service (property mới `devtool.cache.allowed-packages`, bắt buộc khi có cache) cùng `java.util`, `java.time`. Đổi `EVERYTHING` thành `NON_FINAL`.
  - (b) Không default typing. Service đăng ký serializer có kiểu cho từng cache (`devtool.cache.types.<cacheName>=<class>`). An toàn nhất nhưng cấu hình nhiều hơn.

### L4 · SHOULD · `code` của lỗi validate tham số không phải tên constraint
- **Vị trí:** `GlobalExceptionHandler.methodFieldError` (lấy `codes[0]`) và `handleConstraintViolation` (luôn `"invalid"`).
- **Lệch:** spec 5.2: `code` là tên constraint (ví dụ `NotBlank`), dùng chung fixture với core Node.js. `codes[0]` là mã cụ thể nhất (dạng `NotBlank.<object>.<field>`), còn ConstraintViolation trả `invalid`. Cần một test xác nhận định dạng thực tế.
- **Phương án:**
  - ★ (a) Lấy tên annotation của constraint (`violation.getConstraintDescriptor().getAnnotation().annotationType().getSimpleName()`, hoặc phần tử cuối của `codes`) cho cả ba handler. Thêm ca vào fixture parity.
  - (b) Sửa spec: chỉ `MethodArgumentNotValidException` bắt buộc tên constraint. Không nên vì FE sẽ phải xử lý hai dạng.

### L5 · SHOULD · Timeout `RestClient` đè cấu hình HTTP client của Boot
- **Vị trí:** `core-client/.../HttpClientAutoConfiguration`.
- **Lệch:** spec mục 2: bean của lib không đè auto-config của Boot khi không thật cần. Customizer ép mọi `RestClient.Builder` dùng `SimpleClientHttpRequestFactory`. Lựa chọn client của Boot (JDK/Jetty/HttpComponents) và `spring.http.client.*` của service mất tác dụng.
- **Phương án:**
  - ★ (a) Bỏ customizer. Đặt mặc định `spring.http.client.connect-timeout=5s`, `read-timeout=30s` bằng `EnvironmentPostProcessor` mức thấp nhất (giống cổng và probe). Service vẫn ghi đè được.
  - (b) Giữ customizer nhưng dựng factory bằng `ClientHttpRequestFactoryBuilder.detect()` của Boot với timeout từ `devtool.client.http.*`.

### L6 · SHOULD · `RetryTemplate` của token dùng chung bean với service
- **Vị trí:** `FeignClientAutoConfiguration.coreTokenRetryTemplate` (`@ConditionalOnMissingBean(RetryTemplate.class)`).
- **Lệch:** spec 4.6: retry token 3 lần, 500 ms nhân đôi. Nếu service có `RetryTemplate` riêng cho việc khác, `TokenService` sẽ dùng nó với chính sách khác. Ngược lại, service inject `RetryTemplate` sẽ nhận nhầm bean của core.
- **Phương án:**
  - ★ (a) `TokenService` tự tạo `RetryTemplate` bên trong (không là bean). Muốn tuỳ biến thì thay cả bean `TokenService`.
  - (b) Giữ bean nhưng đặt tên `coreTokenRetryTemplate`, inject bằng `@Qualifier`, và `@ConditionalOnMissingBean(name = ...)`.

### L7 · SHOULD · `userId`/`username` gửi kèm cả khi gọi API bên ngoài
- **Vị trí:** `TraceFeignInterceptor`.
- **Lệch:** interceptor gắn `userId`, `username` vào **mọi** Feign client, kể cả client `mode=NONE` gọi bên thứ ba. Danh tính người dùng lộ ra ngoài hệ thống. Spec 5.4 chỉ cần lan truyền user giữa các service nội bộ.
- **Phương án:**
  - ★ (a) Chỉ gắn `userId`/`username` khi mode là `SERVICE`. `traceId` vẫn gắn cho mọi mode.
  - (b) Thêm cờ `propagate-user` theo từng client, mặc định `true` cho `SERVICE`, `false` cho `NONE`.

### L8 · SHOULD (thiết kế, không lệch chữ của spec) · 401/403 của service phía sau trả nguyên cho người dùng
- **Vị trí:** `FeignErrorDecoder.appException`.
- **Vấn đề:** đúng spec 4.6 ("4xx giữ status"). Nhưng service phía sau trả 401/403 thường do **token service account** sai hoặc thiếu quyền, không phải do người dùng. FE nhận 401 sẽ đăng xuất người dùng.
- **Phương án:**
  - ★ (a) Sửa spec và code: 401/403 từ phía sau đổi thành 502 `COMMON_502`, giữ mã gốc trong message. Các 4xx khác giữ nguyên.
  - (b) Giữ nguyên spec. Service tự bắt khi cần.

### L9–L14 · NIT

| # | Vị trí | Vấn đề | Phương án gợi ý |
|---|---|---|---|
| L9 | `CoreWebConfiguration.globalExceptionHandler` | Bean không có `@ConditionalOnMissingBean`, trái spec mục 2 (comment ghi cố ý) | ★ Ghi ngoại lệ này vào spec 4.3 ("handler duy nhất, không thay được"); hoặc thêm điều kiện |
| L10 | `MongoAuditAutoConfiguration` | `@EnableMongoAuditing` vô điều kiện. Service tự khai báo thêm thì trùng bean `mongoAuditingHandler` lúc khởi động | ★ Ghi vào README core-mongo "không tự bật auditing"; hoặc tách sang config con có điều kiện |
| L11 | `core-parent/pom.xml` | Ghim `testcontainers.version` 1.20.6 dù BOM của Boot 3.5 đã quản lý (spec 3) | ★ Bỏ property, dùng version của Boot |
| L12 | `CoreWebConfiguration.pageableCustomizer` | Tie-breaker `id` chỉ thêm vào sort mặc định. Client truyền `sort=name` thì không có `id` | ★ Sửa spec: "tie-breaker chỉ áp cho sort mặc định"; hoặc service tự thêm ở repository |
| L13 | `CacheProperties`, `PageableProperties`, `LoggingProperties`, `HttpClientProperties` | Giá trị sai (âm, 0) bị thay ngầm bằng mặc định thay vì báo lỗi khi khởi động (spec 4.1, Rule 9: `@Validated`) | ★ Dùng `@Positive`/`@NotNull` để khởi động lỗi; giữ mặc định chỉ khi giá trị **không khai báo** |
| L14 | `RequestContext`, `ActorResolver` | Danh tính đọc từ MDC, nơi bất kỳ code nào cũng ghi được; `hasRole` lại đọc từ `SecurityContext` | ★ Đọc `userId`/`serviceAccount` từ request attribute hoặc `SecurityContext`, MDC chỉ để log |

### Core-lib đã khớp

- Cấu trúc multi-module, `groupId`, package `vn.devtool.core.*`, auto-configuration qua `AutoConfiguration.imports`, không có `application.yaml` trong jar.
- Envelope `ApiResponse` (`NON_NULL`), `PageResponse`, `ErrorCode`/`CommonErrorCode` (gồm `COMMON_502`, `COMMON_001` deprecated), cây exception, `FieldError` trong `data.errors`, `JsonCodec` luôn ném lỗi.
- `TraceFilter` (regex, header trả về, một dòng access log, WARN khi chậm); `UserContextFilter` đúng thứ tự claim, chỉ tin header từ service account.
- Security: chỉ `realm_access.roles`, client roles theo audience khi bật cờ, bắt buộc `issuer-uri` và `audiences`, 401/403 trả envelope, test-jar có `TestSecurityConfig.jwtWithRoles`.
- Jackson chỉ customizer; phân trang dùng customizer của Boot; cổng 8080/8081 và probe qua `EnvironmentPostProcessor`.
- Log4j2: Console luôn bật, Elasticsearch mặc định tắt, không URL mặc định, `_bulk` ≤ 500 dòng / 2 s, data stream `logs-<service>-default`, retry có giới hạn, không trust-all SSL.
- `core-mongo` (actor `service-account-<app>`), `core-redis` (prefix, TTL theo tên, `CACHE_ERROR`), `core-kafka` (header `traceId`, không log payload), `TokenService` (cache, trừ 30 s, ném `ExternalServiceException`), interceptor `NONE/FORWARD/SERVICE`.

---

## 4. P0 marketdata

Chi tiết vị trí xem `REVIEW-code-marketdata-vs-spec-rule-2026-12-05.md` mục 10–11. Dưới đây là phương án.

### A1 · MUST · Ngưỡng thiếu 0,5% tính theo từng ngày
Một nến thiếu trong ngày là 1/96 ≈ 1,04% nên khoá backtest, trái spec §10.10 (tỷ lệ trên cả khoảng).
- ★ (a) Tính tỷ lệ trên toàn khoảng truy vấn, đúng spec.
- (b) Toàn khoảng ≤ 0,5% **và** không có đoạn thiếu liên tiếp quá N nến (N vào config). Chặt hơn, cần sửa spec.

### A2 · MUST · Ghi đè cả `syncState` từ ảnh chụp cũ
Mất `resyncFrom`, `lastClosedOpenTime` bị lùi, `DELISTED` quay về `READY`.
- ★ (a) Cập nhật từng field: `$max` cho `lastClosedOpenTime`, `$set` riêng cho `backfill.*`; `ExchangeInfoRefresher` chỉ ghi `exchange` và đổi status bằng update có điều kiện.
- (b) Khoá lạc quan theo `version`: đọc–sửa–ghi, sai version thì đọc lại và thử lại (tối đa 3 lần).

### A3 · MUST · Coin `NEW`/`BACKFILLING` bị đổi `DELISTED` nên không tải lịch sử
- ★ (a) Refresher chỉ đổi `DELISTED` khi status là `READY`. Coin đang backfill vẫn tải tới `deliveryDate`, xong thì chuyển `DELISTED`.
- (b) `BackfillRunner` nhận cả `DELISTED` có backfill chưa xong.
- (c) Chặn tạo instrument khi exchangeInfo không phải `TRADING`. Bổ sung cho (a), không thay thế.

### B1 · Import CSV
Không kiểm instrument tồn tại, không ghi audit (chỉ kiểm có actor), luôn `OVERWRITE` nên đè cả ngày `ARCHIVE` đủ 96 nến.
- ★ (a) Kiểm tồn tại (404), ghi `audit_log`, mặc định chỉ lấp chỗ trống; `OVERWRITE` khi có `force=true`.
- (b) Kiểm tồn tại và ghi audit, giữ `OVERWRITE`.

### B2 · Executor từ chối việc ném `ValidationException` với mã 503
- ★ (a) Ném `ExternalServiceException(TRADE_BOT_DEPENDENCY_UNAVAILABLE)`. Status 503 lấy từ mã, đúng ngữ nghĩa "phụ thuộc không sẵn sàng".
- (b) Đề xuất core thêm `ServiceUnavailableException`. Spec core-common §5 đang cấm trong 1.0.0.

### B3 · Sửa từng ngày bằng `limit=1000` (weight 5)
- ★ (a) Dùng `limit=96` (weight 1) mỗi ngày.
- (b) Gom các ngày liền nhau thành cửa sổ ≤ 1000 nến (khoảng 10 ngày, weight 5). Rẻ hơn khi sửa nhiều ngày, code phức tạp hơn.

### B4 · REST Binance không có timeout mỗi request
`BinanceKlineProvider` chưa có timeout cho từng request (chỉ có connect timeout 5 s của `HttpClient`). `BinanceArchiveProvider.sendOnce` đã có timeout 30 s cho **mọi** request archive (cả list lẫn tải file), nhưng viết cứng trong hằng `LIST_REQUEST_TIMEOUT` (tên gây hiểu nhầm) thay vì đọc từ cấu hình.
- ★ (a) Kline thêm `.timeout()` 10 s; archive đổi hằng 30 s thành cấu hình 120 s. Cả hai đọc từ `BinanceProperties`.
- (b) Một timeout chung cho mọi request.

### B5 · Default nằm trong code (`@Scheduled(... :5s)`, URL websocket)
- ★ (a) Bỏ default trong annotation; đưa vào properties `record` có validate. URL websocket chốt theo W1.

### B6 · `CandleCsvParser` nằm ở `application`, tự tính `quoteVolume = close × volume`
- ★ (a) Chuyển parser sang `domain.series` (logic thuần). `quoteVolume` bắt buộc có trong CSV, thiếu thì báo lỗi dòng.
- (b) Chuyển parser nhưng giữ cách tính, ghi rõ trong spec là ước lượng.

### B7 · Thread của tick mất `traceId`/`userId`
- ★ (a) Thêm `TaskDecorator` copy MDC và `SecurityContext` cho các executor (`candleSyncExecutor`, `pipelineTickExecutor`).
- (b) Chỉ copy `traceId`.

### B8 · `Resampler` bỏ bar khung lớn không có M15
- ★ (a) Trả bar rỗng đánh `incomplete=true` để rule engine thấy `DATA_GAP`.
- (b) Giữ việc bỏ bar, thêm danh sách khoảng trống vào kết quả.

### B9 · `GapDetector` dò lại ngày chứa `historyStart` ở mọi lần sync
- ★ (a) Ngày đầu chỉ tính slot từ `historyStart` trở đi.
- (b) Ghi các slot trước `historyStart` vào `gapsConfirmed`.

### B10 · Một nến lỗi làm hỏng cả phản hồi kline
- ★ (a) Bỏ nến lỗi, log và tăng metric; phần còn lại vẫn ghi; chỗ thiếu để gap repair xử lý.
- (b) Giữ như cũ (fail cả coin).

### B11 · Metric tĩnh `Metrics.*` song song với bean `MarketDataMetrics`
- ★ (a) Inject `MeterRegistry`, gom metric về `MarketDataMetrics`, sửa tag `tradebot_instrument_sync_error`.

### B12 + Ar13 · Hợp đồng giao hạn (`BTCUSDT_250328`)
Nhánh kiểm `perpetual` là code chết. Symbol có `_` qua được `InstrumentId` nhưng gây 500 ở archive.
- ★ (a) Chỉ hỗ trợ `PERPETUAL`: regex symbol bỏ `_`, xoá nhánh chết, trả 400 rõ ràng.
- (b) Hỗ trợ đầy đủ hợp đồng giao hạn (đường dẫn archive khác, `deliveryDate`). Thuộc phạm vi P sau.

### C11 · SHOULD · `InstrumentEntity` không kế thừa `AuditableEntity`
Rule BE mục Entity: document có audit kế thừa `AuditableEntity` của `core-mongo`. `InstrumentEntity` dùng `@MongoId(FieldType.STRING)` với `_id` ghép (`BINANCE_UM:BTCUSDT`) và tự khai báo 4 field audit. Comment trên `updateFrom(...)` vẫn ghi "inherited audit values" (đã sai). Review 2026-12-05 mục 7 ghi C11 "đã xử lý" là **không còn đúng**.
Nguyên nhân: `AuditableEntity.id` khai báo `@Field(targetType = OBJECT_ID)`, nên `_id` dạng chuỗi ghép không lưu được. Không nên khôi phục kế thừa một cách máy móc.
- ★ (a) Core-mongo tách lớp: `AuditFields` (4 field audit, không có `id`) và `AuditableEntity extends AuditFields` (giữ `id` ObjectId như cũ). Entity có `_id` chuỗi kế thừa `AuditFields`. Rule sửa thành "kế thừa `AuditableEntity` hoặc `AuditFields` khi `_id` không phải ObjectId". Cần sửa spec core-mongo và core Node.js nếu có lớp tương ứng.
- (b) Ghi ngoại lệ được duyệt vào rule và spec marketdata: `instruments` dùng `_id` chuỗi, tự khai báo field audit đúng tên `created_at`… Giữ code, chỉ sửa comment.
- (c) Đổi `_id` sang ObjectId, khoá ghép thành field riêng có unique index. Đổi lớn: ảnh hưởng mọi tham chiếu `instrumentId`, không khuyến nghị.

### W1 · URL websocket bị viết lại ngầm thành `/market/ws`, lệch mode `stream` trong spec
- Đã đối chiếu tài liệu Binance hiện hành: routed endpoint cho market data là `/market`; mode `stream` dùng combined payload. Client hiện gửi JSON `SUBSCRIBE`, vì vậy URL cần là `wss://fstream.binance.com/market/stream`; `/market/ws` là mode `ws` với stream name đặt trong path. Bỏ rewrite đường dẫn trong code và dùng URL config nguyên trạng.
- ★ (a) Cập nhật spec và cấu hình theo endpoint trên; bỏ việc viết lại đường dẫn trong code.
- (b) Giữ việc viết lại, cập nhật spec theo code.

### W10 · Không phát hiện websocket half-open
- ★ (a) Watchdog: không nhận message nào trong 30 s (cấu hình được) thì đóng kết nối và reconnect.
- (b) Chỉ dựa vào ping/pong của client websocket.

### Ar9 · `open_time` trùng trong CSV archive làm hỏng cả phase
- ★ (a) Dòng trùng giống hệt thì bỏ qua; khác nhau thì báo lỗi phase như hiện tại.
- (b) Luôn giữ dòng sau cùng.

---

## 5. Thứ tự đề xuất

1. L1, L2, A1, A2, A3 (bảo mật và sai nghiệp vụ).
2. L3, L7, B1, B2, B4, W1, W10.
3. Các mục SHOULD còn lại.
4. NIT L9–L14, chủ yếu là sửa spec.

## 6. Lựa chọn của chủ dự án

| # | Phương án chọn | Ghi chú |
|---|---|---|
| L1 | (b) Chỉ cho public route có tiền tố `/v1/public/` | Service đang mở route ngoài `/v1/public/**` phải đổi đường dẫn |
| L2 | (b) Giữ cause, cấu hình Feign không đưa body vào message | Cần test chặn regress khi nâng Feign |
| A1 | (a) Tỷ lệ thiếu trên toàn khoảng | |
| A2 | (a) Cập nhật từng field (`$max`, `$set` riêng) | |
| A3 | (a) Chỉ đổi `DELISTED` khi `READY` | |
| L3 | (a) Whitelist package, `NON_FINAL` | Thêm property `devtool.cache.allowed-packages` |
| L7 | (a) `userId`/`username` chỉ gửi khi mode `SERVICE` | Cập nhật Parity với core Node.js |
| L8 | (a) 401/403 từ phía sau thành 502 | Phải sửa spec 4.6, core-client §4 và core Node.js cùng release |
| B1 | (a) Kiểm tồn tại, ghi audit, mặc định lấp trống, `force=true` mới `OVERWRITE` | |
| B2 | (b) Thêm `ServiceUnavailableException` (503) vào core-common | Phải sửa core-common §5, spec tổng 5.2 và core Node.js cùng release; tradebot đổi sau khi core phát hành |
| B4 | (a) Kline 10 s, tải archive 120 s, đọc từ `BinanceProperties` | |
| W1 | (a) Dùng `wss://fstream.binance.com/market/stream` cho JSON `SUBSCRIBE`; bỏ rewrite URL | Đã đối chiếu tài liệu Binance; marketdata spec đã cập nhật |
| W10 | (a) Watchdog 30 s (cấu hình được), đóng và reconnect | |
| B3 | (b) Gộp các ngày liền nhau thành cửa sổ ≤ 1000 nến | |
| B6 | (a) Parser sang `domain.series`, CSV bắt buộc có `quoteVolume` | |
| B7 | (a) `TaskDecorator` copy MDC và `SecurityContext` | |
| B8 | (a) Bar rỗng `incomplete=true` | |
| B9 | (a) Ngày đầu tính từ slot `historyStart` | |
| B10 | (a) Bỏ nến lỗi, log và metric, ghi phần còn lại | |
| B12 + Ar13 | (a) Chỉ hỗ trợ `PERPETUAL`, regex bỏ `_`, trả 400 | |
| Ar9 | (a) Bỏ dòng trùng giống hệt, khác giá trị thì báo lỗi phase | |
| L4 | (a) Tên constraint ở cả ba handler, thêm ca vào fixture parity | Core Node.js đổi cùng release |
| L5 | (a) Bỏ customizer, đặt mặc định `spring.http.client.*` qua `EnvironmentPostProcessor` | `devtool.client.http.*` bỏ, cập nhật README core-client |
| L6 | (b) Bean tên `coreTokenRetryTemplate`, inject bằng `@Qualifier`, điều kiện theo tên | |
| L9, L10 | Ghi vào spec 4.3 và README core-mongo | Không đổi code |
| L11 | Bỏ ghim `testcontainers.version` | |
| L12 | Sửa spec: tie-breaker `id` chỉ áp cho sort mặc định | Không đổi code |
| L13 | Properties sai giá trị thì khởi động lỗi; chỉ dùng mặc định khi không khai báo | |
| L14 | Danh tính đọc từ request attribute / `SecurityContext`, MDC chỉ để log | |
| B5 | Bỏ default trong code, đưa vào properties `record` có validate | URL WS theo kết quả W1 |
| B11 | Gom metric về `MarketDataMetrics` (inject `MeterRegistry`), sửa tag | |
| C11 | (a) Core-mongo tách `AuditFields`; `InstrumentEntity` kế thừa `AuditFields` | Rule và spec core-mongo Java/Node.js, spec marketdata đã cập nhật; sửa comment sai trong `InstrumentEntity` khi triển khai code |

**Đã chốt đủ 34 mục.** Rule/spec cho C11 và W1 đã cập nhật ngày 2026-12-06. Các thay đổi spec còn cần làm trước khi sửa code: L1, L8, B2 (spec tổng core + core-common + Parity Node.js), L5 (core-client), L12 (spec 4.3). Code cho C11 và W1 vẫn cần triển khai theo các quyết định đã chốt.

---

## 7. Review diff sau sửa (2026-12-06, 15:20)

### Phạm vi diff

Lấy mọi file sửa sau 02:00 ngày 2026-12-06 (core-lib chưa commit module nào nên không dùng được `git diff`):

| Repo | File (giờ sửa) |
|---|---|
| core-lib | `core-starter/.../SecurityConfiguration.java` (14:54), `SecurityConfigurationMvcTest.java` (14:54) |
| trade-bot | `CandleImportCommandService` (14:54), `CandleSyncRequest` (15:08), `PipelineInternalController`, `PipelineTickResponse` (14:56), `InstrumentEntity` (03:00), `application.yml` (03:18); test: `CandleImportCommandServiceTest`, `CandleSyncRequestTest`, `PipelineInternalControllerTest`, `MarketDataE2ETest`, `InstrumentEntityMappingTest`, `TestMongoDatabase`, `CandleDayRepositoryImplTest`, `MongoLeaseLockMongoTest` |
| docs | rule BE, spec tổng core, spec core-mongo (Java, Node), Parity, spec marketdata và README tradebot (03:49–03:52); `10-marketdata.md`, `RUN-LOG-2026-12-06-marketdata-local.md` |

**Nhận xét chung:** đợt sửa này xử lý các lỗi trong `RUN-LOG-2026-12-06-marketdata-local.md` (MD-010/011/035/036 401 envelope, MD-013, MD-025, MD-032, MD-033). Phần lớn **34 mục đã chốt ở mục 6 chưa được sửa trong code** (bảng trạng thái bên dưới).

### Lỗi mới trong diff

| # | Mức | Vị trí | Vấn đề | Phương án gợi ý |
|---|---|---|---|---|
| D1 | SHOULD | `SecurityConfiguration.isManagementActuatorRequest` | `permitAll` cho **mọi** đường dẫn dưới `/actuator` trên cổng quản trị. Service nào expose thêm `env`, `heapdump`, `loggers` thì các endpoint đó mở không token trên 8081. Spec core-starter chưa mô tả hành vi này | ★ (a) Chỉ `permitAll` `health`, `health/**`, `info`, `prometheus`; còn lại vẫn yêu cầu token; ghi vào spec core-starter mục Security. (b) Giữ như hiện tại, ghi vào spec rằng cổng quản trị không có xác thực và service chịu trách nhiệm exposure |
| D2 | SHOULD | `PipelineInternalController`, `PipelineTickCommandService` | `X-Job-Run-Id` và `Idempotency-Key` đưa thẳng vào MDC và trả lại trong response, không kiểm độ dài hay ký tự (có thể chèn xuống dòng vào log, giá trị dài tuỳ ý). `X-Correlation-Id` mà spec `signal.md` dòng 48 yêu cầu đọc vào MDC thì chưa đọc | ★ Kiểm cùng regex với `traceId` (`^[A-Za-z0-9._-]{1,64}$`), sai thì trả 400 `COMMON_400` với `FieldError` theo header; đọc thêm `X-Correlation-Id` |
| D3 | NIT | `CandleSyncRequest.toCommand` | Nhánh `instruments` rỗng không bao giờ chạy qua HTTP vì `@Size(min = 1)` đã chặn trước. `FieldError.code` dùng mã lỗi (`COMMON_400`, `INSTRUMENT_SOURCE_MISMATCH`) thay vì tên lỗi theo field, khác cách core đặt (`Size`, `typeMismatch`) | Bỏ nhánh chết; thống nhất `code` theo quyết định L4 |
| D4 | NIT | `RUN-LOG...` mục "Xác minh sau sửa" | Không ghi nguyên nhân 401 body rỗng. Code chain 401 không đổi; khả năng cao lần chạy đầu dùng jar `core-starter` cũ trong `~/.m2` (jar mới cài lúc 14:57) | Ghi nguyên nhân vào run-log để không lặp lại (cài lại core trước khi chạy E2E) |

Phần sửa đúng:
- **Source mismatch** trả `INSTRUMENT_SOURCE_MISMATCH` (400), field `instruments[i]`.
- **Import** kiểm instrument tồn tại trước khi parse và ghi.
- **Response tick** có `jobRunId`, đúng `signal.md` dòng 45.
- **Actuator** chỉ mở trên cổng quản trị khác cổng API, đúng Rule Keycloak bảng route và Rule Deploy 5.1. Có test cho cả 8081 và 8080.

### Trạng thái 34 mục của mục 6

| Trạng thái | Mục |
|---|---|
| Đã sửa trong code | Chưa có |
| Sửa một phần | B1: đã kiểm tồn tại; chưa ghi audit, vẫn `OVERWRITE` mặc định, chưa có `force` |
| Chỉ mới sửa spec/rule | C11: rule BE và spec core-mongo đã có `AuditFields`, nhưng core-mongo **chưa có class `AuditFields`**, `InstrumentEntity` chưa kế thừa, comment "inherited audit values" vẫn sai. W1: spec marketdata đã chốt `wss://fstream.binance.com/market/stream` + `SUBSCRIBE`, nhưng code vẫn viết lại thành `/market/ws`, nên **code lệch spec** |
| Chưa làm | A1, A2, A3, B2–B12, W10, Ar9, Ar13, L1–L14 (file liên quan không đổi). L1 nói riêng: bộ kiểm public route vẫn như cũ, `/v1/internal/pipeline/tick` vẫn lọt |
| Spec chưa sửa | L1, L8, B2 (core-common §5 vẫn cấm `ServiceUnavailableException`), L5, L12 |

### Test đã chạy lại (15:17)

- `core-starter` (`mvnw -o -pl core-starter -am test`): 35 test, 0 lỗi.
- `trade-bot-mcrs` (`mvnw -o test`): 254 test chạy, 0 failure, 0 error, 1 skip (`BinanceKlineProviderLiveTest`).
  - `MarketDataE2ETest`, `MongoLeaseLockMongoTest`, `CandleDayRepositoryImplTest` chạy **0 test** trên máy này vì không có Mongo (không Docker, không đặt URI).
  - Run-log ghi 261 test khi có Mongo K8s; tao chưa xác minh lại con số đó.

## 8. Xác minh các mục vừa sửa (2026-12-06, 15:52)

| Mục | Cập nhật | Kiểm tra |
|---|---|---|
| D3 | Đã bỏ nhánh `instruments` rỗng không thể chạy qua HTTP; `FieldError.code` dùng `Size`/`typeMismatch` theo L4. | `CandleSyncRequestTest` + `ControllerSecurityTest`: 16 pass; full service suite sau sửa: 264 pass, 0 lỗi, 1 skip. |
| D4 | Run-log ghi khả năng cao nguyên nhân 401 body rỗng là service từng dùng artifact `core-starter:1.0.0` cũ trong `~/.m2`; ghi rõ đây là giả thuyết vì lần đầu không lưu dependency tree/class origin. | Đã xác nhận source 401 không đổi; test mới trả envelope `COMMON_401`. |
| L1 | Spec Java, Node parity và Rule Keycloak chốt rằng mọi public route phải bắt đầu bằng literal `/v1/public/`. Core Java bỏ kiểm tra bằng đường dẫn giả; validator từ chối pattern ngoài prefix, traversal dạng thường/mã hóa, matrix path và dấu gạch chéo ngược. | `core-common` + `core-starter`: 53 test pass; service `ControllerSecurityTest` + `PipelineInternalControllerTest`: 12 test pass. |
| A1 | `SeriesQualityChecker` tính tỷ lệ gap chưa xác nhận trên toàn khoảng yêu cầu, không tách từng ngày. Test 3 ngày/1 gap từng đỏ với cách tính cũ, nay không chặn backtest. | `SeriesQualityCheckerTest`: 6 pass. |
| A2 | Progress không ghi đè toàn bộ `syncState`; `lastClosedOpenTime` dùng `$max`, backfill cập nhật field riêng, ExchangeInfo chỉ cập nhật riêng. | `InstrumentRepositoryImplTest`, `CandleSyncCommandServiceTest`, `ExchangeInfoRefresherTest`: pass trong nhóm targeted 32 test. |
| A3 | Delist chỉ áp dụng bằng update có điều kiện khi status đang `READY`; backfill hoàn tất tới `deliveryDate` rồi mới lưu `DELISTED`. | Test backfill từng đỏ vì trạng thái cuối `READY`, nay `BackfillProcessorTest` pass; toàn nhóm targeted A1–A3: 32 pass. |

Các mục còn lại trong danh sách review chưa được xử lý trong lượt này: B1 (mới kiểm tồn tại), B2–B12, C11, W1, W10, Ar9, Ar13, L2–L14; các spec chưa cập nhật gồm L8, B2, L5 và L12.

## 9. Xác minh B1 sau triển khai (2026-12-06, 16:02)

| Mục | Cập nhật | Kiểm tra |
|---|---|---|
| B1 | Import yêu cầu instrument tồn tại; mặc định chỉ lấp slot còn trống, `force=true` mới ghi đè. Ghi audit `CANDLE_IMPORT_CSV` sau import thành công, chỉ gồm actor, instrument và số liệu tổng hợp; không lưu CSV. Chế độ mới invalidate series cache để không đưa giá trị bị bỏ qua vào cache. Spec marketdata đã cập nhật. | 36 targeted test PASS; full `mvnw test`: 266 test, 0 failure, 0 error, 1 skip. |

Sau B1, các mục code còn lại: B2–B12, C11, W1, W10, Ar9, Ar13, L2–L14. Spec còn cần cập nhật: L8, B2, L5 và L12. E2E chưa chạy lại sau B1.
