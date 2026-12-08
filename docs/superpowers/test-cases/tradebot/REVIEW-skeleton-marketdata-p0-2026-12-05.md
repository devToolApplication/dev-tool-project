# Review skeleton marketdata P0 so với spec và plan (2026-12-05)

Phạm vi: `services/trade-bot-mcrs` (chưa commit): `modules/marketdata/{api,application,domain,infrastructure}`, `integrations/binance`, `common/{error,security,config}`, `pom.xml`, `application.yml`. Đối chiếu `specs/tradebot/trade-bot-mcrs/marketdata.md` và `plans/2026-12-04-tradebot-p0-marketdata.md`.
Chưa chạy `mvn test`: shell của phiên này không có `mvn` trong PATH. Review chỉ đọc mã.

## 1. Kết luận

Skeleton đủ khung tên lớp cho Task 2–10 nhưng toàn bộ tầng `api/`, `application/`, `integrations/` là interface hoặc abstract class, chưa có logic. Các assert của T02 chưa chạy được. Có **8 chỗ lệch spec/plan** cần sửa trước khi viết logic (mục 2), vì sửa sau sẽ đổi chữ ký ở nhiều nơi.

## 2. Lệch cần sửa

| # | Vị trí | Lệch | Spec / plan | Ảnh hưởng test |
|---|---|---|---|---|
| S1 | `domain/model/SyncState` + `SyncStateDocument` | Chỉ có `status, historyStart, lastClosedOpenTime, lastSyncAt, lastError`. Thiếu `backfill{monthsTotal, monthsDone, phase, lease{owner,until}, attempts}`, `resyncFrom`, `lastErrorDetail` | Spec §7.1; plan Task 8 (resync đặt `phase`, `resyncFrom`, `attempts=0`; `progress "1/3 tháng"`) | MD-012, 014, 015, 016, 022, 038, 047 không có chỗ lưu/đọc |
| S2 | `CandleCommandService.upsert(id, candles, origin)` | Thiếu tham số `WriteMode` và enum `WriteMode {NORMAL, OVERWRITE}`; thiếu `confirmGaps(id, day, slots)` | Plan Task 2 | Resync ghi đè archive (MD-012) và bảo vệ bucket archive (MD-039) không biểu diễn được |
| S3 | `InstrumentResponse` | Có `TradingCosts costs` lồng nhau, JSON ra `costs.feeBps` | Spec §7.1 và MD-001: `data.feeBps`, `data.slippageBps` ở cấp trên cùng | MD-001 assert `data.feeBps = 5` sẽ fail |
| S4 | `InstrumentSyncResponse.instrument` kiểu `InstrumentId` (record `source`, `symbol`, không có `@JsonValue`) | JSON ra object `{source,symbol}` | Spec §10.3: `"instrument": "BINANCE_UM:BTCUSDT"` (chuỗi) | MD-016, 017, 037… assert `results[].instrument` fail. Cùng lỗi với mọi response/request dùng `InstrumentId` làm kiểu JSON |
| S5 | `CandleLiveEntity` field `open/high/low/close/volume/quoteVolume` | Không có `@Field` | Spec §7.2b: tên trường lưu là `o,h,l,c,v,qv` | MD-030, 035 seed `candles_live` bằng script theo spec sẽ không đọc được |
| S6 | `common/error/ErrorCode` (enum nội bộ) | Thiếu `INSTRUMENT_NOT_FOUND`, `INSTRUMENT_ALREADY_EXISTS`, `INSTRUMENT_SOURCE_MISMATCH`, `CSV_INVALID`, `ARCHIVE_CHECKSUM_MISMATCH`, `CANDLE_WRITE_CONFLICT`. Có `DEPENDENCY_UNAVAILABLE`, `VALIDATION_FAILED`, `CONFLICT`, `NOT_FOUND` chung chung; spec dùng `TRADE_BOT_DEPENDENCY_UNAVAILABLE` | Plan Task 1: xoá `common/error/*`, dùng core-common + `TradeBotErrorCode`; CLAUDE.md: không tự viết exception | Các case assert `errorCode` cụ thể (MD-004, 025, 042, 046, 048, 049, 050) không đạt. Cả package `common/error` là mã sẽ bị xoá ở Task 1 |
| S7 | `common/security/Permissions` | Có `TRADE_BOT_ADMIN`, `JOB_OR_ADMIN`, `AI_OR_ADMIN`. Thiếu VIEWER/READ, OPERATE, SERVICE, SERVICE_OR_ADMIN. `JOB` là role cũ | Plan Task 1, 7, 8, 10: `READ` (VIEWER hoặc AI, kèm OPERATOR/ADMIN), `OPERATE`, `SERVICE`, `SERVICE_OR_ADMIN`, ADMIN | Ma trận quyền MD-010, 011, 012, 035, 036 |
| S8 | `application.yml` + `pom.xml` | `one-indexed-parameters: true` (dòng 29) còn nguyên; core vẫn `0.0.41`; chưa có key Binance mới (chỉ `binance.usdm.base-url`); chưa có `tradebot.sync.*`, `tradebot.tick.*`, URL archive/WS; pom chưa có WireMock, Testcontainers; đã gỡ SDK Binance (đúng hướng) | Plan Task 6 (`false`), migration (core 1.0.0), Task 3, 5, 10 (properties), tech stack | B2, B3, B4 chưa gỡ: MD-008 sai trang, thiếu property để ghi đè URL cho `local` |

## 3. Lệch nhỏ hoặc cần quyết định

| # | Vị trí | Vấn đề | Đề xuất |
|---|---|---|---|
| M1 | `InstrumentAdminController.resync` trả `void` | Spec: 202 Accepted | Khi gắn Spring, `@ResponseStatus(ACCEPTED)`; ghi vào Task 8 |
| M2 | `importCsv(String instrumentId, InputStream file)` | Spec: multipart part tên `instrumentId`, `file`; thiếu part `file` phải trả 400 `COMMON_400` field `file` (MD-050) | Dùng `@RequestParam` và `MultipartFile`; để Spring chuyển lỗi thiếu part qua core |
| M3 | `InstrumentListQuery(... int page, int size)` | Spec: trang bắt đầu từ 0; tham số sai định dạng → 400 field là tên tham số (phụ thuộc B3 và S8) | Giữ; bổ sung test sau khi nâng core |
| M4 | `InstrumentResponse` chứa kiểu domain (`ExchangeInfo`, `SyncState`, `TradingCosts`) | Lộ domain ra API; sẽ lộ `backfill`/`lease` khi S1 sửa | Dùng DTO riêng cho `exchange` và `syncState` |
| M5 | `CandleSyncCommand` không dùng | `CandleSyncCommandService.sync(MarketSource, List<InstrumentId>)` đã đủ; `null` = tất cả | Xoá `CandleSyncCommand` hoặc dùng nó cho nhất quán; phân biệt `null` và `[]` ở controller (`[]` → 400 field `instruments`) |
| M6 | `SyncFailurePolicy.shouldFail(results, rateLimited, maxFailRatio)` | Spec: mẫu số là số coin `READY` đã thử; `BACKFILL_FAILED` không tính. `results` không có trạng thái `READY` | Thêm tham số hoặc truyền sẵn tập kết quả của coin `READY` |
| M7 | `CandleQueryService.find(id, Timeframe, from, to): List<Candle>` | Plan Task 2: `findM15(id, from, to): List<CandleSlot>` (giữ vị trí slot null cho Resampler/validator); resample ở Task 9 | Đổi theo plan hoặc sửa plan; chọn một |
| M8 | `MarketDataProperties`, `BinanceProperties` | Chỉ là record, chưa `@ConfigurationProperties`; thiếu ngưỡng weight 80%, retry (3 lần, 0,5/1/2 s), `staleAfter` có, `reconnectBeforeHours` có | Bổ sung khi làm Task 3, 4 (test MD-054, 019) |
| M9 | `Instrument.create(..., exchange.onboardDate())` | `historyStart` coin `NOT_LISTED` phải là tháng đầu có file archive (spec §10.2, MD-002) | Service đặt `historyStart` sau khi hỏi archive; giữ nhưng ghi chú ở Task 6 |
| M10 | Không có controller `tick` | Task 11, sau | Không phải lỗi |

## 4. Đã khớp spec

- Enum: `CandleOrigin` có `IMPORT` và `MIXED` (`combine`); `BackfillPhase` ba pha; `SyncStatus`, `InstrumentSyncStatus`, `ExchangeStatus` đủ giá trị spec; `Timeframe` M15/H1/H4/D1.
- `CandleDayEntity`: `_id` `<id>|<yyyy-MM-dd>`, trường `o,h,l,c,v,qv,n,rev,src,gapsConfirmed`, `@Version`, 96 slot; index `{i,d}`.
- `InstrumentEntity`: `_id`, index `{source,active}` và `{syncState.status}` khớp §7.1.
- `MarketDataProvider` đúng ba hàm theo §10.4; `CandleQuery` kiểm `limit 1..1000`.
- `ArchiveContent` có `rejectedRows` và `daysWithRejectedRows` (đủ cho MD-051); `ArchiveFile`, `ArchivePeriod` MONTHLY/DAILY.
- `SyncState.withSynced` đặt `lastError=null` (D4); `withError` ghi `lastSyncAt` và `lastError`.
- `Instrument.withActive` chuyển về `NEW` khi bật lại coin chưa có nến.
- Có `ArchitectureRulesTest`; domain test cho `CandleSlot`, `InstrumentId`, `DayBucket`, `CandleValidator`, `Timeframe`, `CandleOrigin`, mapping entity.

## 5. Việc cho agent (theo thứ tự)

1. S6, S7, S8 (Task 1 và migration): chuyển sang core-common/`TradeBotErrorCode`, `Permissions` mới, pom core, `one-indexed-parameters: false`, properties.
2. S1, S2, S4, S5 (đổi chữ ký trước khi viết logic): thêm `backfill`/`lease`/`resyncFrom`/`lastErrorDetail` vào `SyncState` và document; `WriteMode`; `@JsonValue` cho `InstrumentId` hoặc dùng chuỗi trong response; `@Field` cho `candles_live`.
3. S3, M4: sửa `InstrumentResponse` thành DTO phẳng.
4. M1–M3, M5–M9 khi làm task tương ứng.
5. Chạy `mvn test` bằng PowerShell hoặc IDE có Maven rồi báo kết quả; review này chưa có số liệu test.

---

# Phần 2: rà soát skeleton với `docs/standards/rules/be-code-structure-rules.md` (2026-12-05)

Phạm vi: chỉ `modules/marketdata`, `integrations/binance`, `common/{error,config,security,util}`, `application.yml`, `pom.xml`, `ArchitectureRulesTest`. Các module cũ `secret`, `tradingconfig` còn dùng `BaseService`, `BaseResponse`… của core cũ; không thuộc đợt này.
Mục "Rule" dẫn tới số mục trong file rule. **PHẢI** là mức chặn review.

## A. Vi phạm PHẢI

| # | Rule | Skeleton | Cách sửa |
|---|---|---|---|
| V1 | 2.5, 6.1, 8.7: không tự viết exception, mã lỗi chung, `Ensure`, `TextUtils` | Có `common/error/{AppException,ConflictException,DependencyUnavailableException,ErrorCode,ExternalServiceException,NotFoundException,ValidationException}`, `common/util/{Ensure,TextUtils}`; domain đang import chúng | Xoá, dùng `core-common`; mã riêng vào `TradeBotErrorCode implements ErrorCode`. Trùng S6, plan Task 1 |
| V2 | 2.5: pom chỉ có parent + `core-starter` + thành phần, không ghi version | pom vẫn dùng `spring-boot-starter-parent 3.5.0` và `develop-tool-core-lib 0.0.41` | Chuyển sang `develop-tool-core-parent 1.0.0` + `core-starter` + `core-mongo`. Trùng S8, B3 |
| V3 | 9 (Phân trang): không đặt `sort-parameter`, không bật `one-indexed-parameters` | `application.yml` dòng 29–30 còn cả hai (`one-indexed-parameters: true`, `sort-parameter: ${SORT_PARAMETER:id,asc}`) | Xoá cả hai dòng; sort mặc định do core. Rule nói rõ hơn S8 |
| V4 | 9 (Cấu hình): mặc định không trỏ hạ tầng thật; thiếu cấu hình bắt buộc phải lỗi lúc khởi động | Diff `application.yml` đặt mặc định `REDIS_HOST=169.58.153.62`, `REDIS_PORT=32002`, CORS `https://devtool.103.77.243.66.nip.io`, `MONGODB_URI` mặc định `localhost` | Bỏ mặc định hạ tầng thật; `MONGODB_URI` và Redis để bắt buộc; CORS mặc định chỉ localhost |
| V5 | 9 (Response): trả `ApiResponse<T>`, danh sách trả `ApiResponse<PageResponse<T>>`, không tự dựng wrapper | `InstrumentPageResponse(items,page,size,totalElements)` tự viết; `application/query/InstrumentPage` cũng tự viết | Xoá hai lớp; `InstrumentQueryService.search(criteria, Pageable): Page<Instrument>`, controller trả `PageResponse.from(page.map(InstrumentResponse::from))` |
| V6 | 9 (Phân trang): một endpoint danh sách có phân trang | `InstrumentRepositoryCustom.search(InstrumentFilter)` trả `List` toàn bộ, không `Pageable` | Thêm `Pageable`, trả `Page`; dùng `MongoTemplate` đếm và cắt trang |
| V7 | 2.2, 5.2: Response có `from(...)`, Request có `toCommand()`, validate bằng `@Valid` trên Request | Mọi `Request`/`Response` là record trơn: không `from`, không `toCommand`, không annotation validate (`InstrumentCreateRequest` cần `@NotNull source`, `@NotBlank symbol`, `@NotNull active` theo spec §10.2) | Thêm `XxxResponse.from(...)`, `XxxRequest.toCommand()` và Bean Validation khi gắn API (Task 6, 7, 8, 10) |
| V8 | 2.2, 3: bảng `api` chỉ chứa `@RestController`; Controller gọi một method service | Ba controller là `abstract class` với method `abstract`, không `@RestController`, không `@PreAuthorize`; `resync` trả `void` | Thay bằng controller thật theo từng task; không để lớp abstract trong `api` |
| V9 | 3, 4.1: `CommandService`/`QueryService` là `@Service` | Tám lớp trong `application/` (`CandleCommandService`, `InstrumentQueryService`…) và `live/*` là `interface`, không có `@Service` | Viết thành class; interface một cài đặt chỉ thêm một tầng. Plan đã test trực tiếp class (vd `CandleCommandServiceTest`) |
| V10 | 10.8: ArchUnit phải chặn `jackson.databind` ngoài `integrations` và các thư viện bên thứ ba | `ArchitectureRulesTest` chỉ chặn `java.net.http`, `com.binance`; thiếu `com.fasterxml.jackson.databind..`, `org.ta4j..`, `software.amazon.awssdk..` | Thêm rule Jackson và các package thư viện sẽ dùng |

## B. NÊN / lệch tên

| # | Rule | Skeleton | Đề xuất |
|---|---|---|---|
| N1 | 9 (Cấu hình): prefix `trade-bot.*`, `@ConfigurationProperties` dạng record | `MarketDataProperties`, `BinanceProperties` chưa có annotation; spec và plan dùng prefix `tradebot.sync.*`, `tradebot.tick.*` (spec §10.3, plan Task 11) | Chọn một prefix. Đề xuất theo rule: `trade-bot.sync.*`, `trade-bot.tick.*`, `trade-bot.binance.*`; sửa spec §10.3 và plan Task 11 (ghi vào nhật ký sửa tài liệu) |
| N2 | 5.1: động từ ở bảng | `list`, `listLive` (→ `search`/`find…s`), `requestStart` (→ `start`), `remove` (→ `delete`), `refresh` | Đổi tên khi viết class |
| N3 | 4.1, 8.5: Entity là class + Lombok; hậu tố `Entity` | `CandleLiveEntity` là `record`; `ExchangeDocument`, `SyncStateDocument` dùng hậu tố `Document` | Đổi `CandleLiveEntity` sang class `@Getter @Setter`; đổi hai lớp nhúng sang `…Entity` hoặc ghi ngoại lệ nhúng vào rule |
| N4 | 9 (Entity): có audit thì kế thừa `AuditableEntity` | `InstrumentEntity` bị admin sửa nhưng không có `createdAt/updatedAt/By` | Cân nhắc kế thừa `AuditableEntity` khi lên core 1.0.0 |
| N5 | 2.2: tên package chỉ gồm `api, application, domain, infrastructure` và con trong bảng | `application/query/` (chứa `InstrumentPage`) không có trong bảng | Mất theo V5; `application/live/` (3 lớp) hợp lệ theo 2.4 |
| N6 | 3 (lớp chuyển tiếp), 8.6 | `SyncFailurePolicy`, `ArchiveCsvParser`, `BinanceWeightLimiter` là interface duy nhất một cài đặt; `shouldFail(..., boolean rateLimitedOrBanned, ...)` dùng boolean đổi hành vi; `CandleSyncCommand` không được dùng | Viết thành class thuần có test; thay boolean bằng enum hoặc hai method; xoá `CandleSyncCommand` |
| N7 | 4.1: adapter `<Thư viện><Port>` | `BinanceKlineStreamClient` (hậu tố `Client`), `BinanceKlineProvider` (port là `MarketDataProvider`) | Giữ `BinanceKlineProvider`/`BinanceArchiveProvider` vì spec và test dùng tên này; đổi `BinanceKlineStreamClient` → `BinanceLiveCandleStream` |
| N8 | 8.1: comment tiếng Việt có dấu | Khoảng 9 file có Javadoc tiếng Anh `Contract scaffold…` | Viết lại bằng tiếng Việt khi thay scaffold |

## C. Đã đạt

- Hướng phụ thuộc: `domain` không import Spring/Mongo/`application`/`infrastructure`; `api` và `application` không import `infrastructure` hay `integrations` (đã grep import).
- Không có `ObjectMapper`, `@Value`, `@Autowired`, `catch` trong `modules/marketdata`.
- Kích thước: file lớn nhất 104 dòng; không package nào quá 10 lớp cùng cấp.
- Trạng thái là `enum` (`SyncStatus`, `BackfillPhase`, `CandleOrigin`, …); DTO và command là `record`; entity có `from`/`toDomain` viết tay.
- `InstrumentId`, `CandleSlot`, `DayBucket` là value object tự chuẩn hoá và kiểm đầu vào (6.1); `MarketSource.parse` ném lỗi, không trả `null`.
- Port đặt ở `domain/model/...`, kiểu vào/ra là record của mình; adapter nằm trong `integrations/binance` (đúng 10.2).
- Thời điểm dùng `Instant`; có `ClockConfig`, `ExecutorConfig`.

## D. Việc cho agent (bổ sung vào danh sách phần 1)

1. V1, V2, V3, V4 cùng lượt với S6, S7, S8.
2. V5, V6, V7, V8, V9 khi viết từng task (Task 6, 7, 8, 10): không viết tiếp theo dạng interface/abstract.
3. V10 thêm rule Jackson vào `ArchitectureRulesTest`.
4. N1 cần quyết định của chủ dự án (prefix `trade-bot.*` hay `tradebot.*`); nếu chọn theo rule thì sửa spec §10.3 và plan Task 11.
5. N2–N8 làm khi chạm file.

**Cập nhật 2026-12-05:** chủ dự án chọn N1 theo rule: prefix là `trade-bot.*`. Spec §10.3, plan P0 (Task 3, 10, 11), MD-022, `application.yml` và `@ConfigurationProperties` đã được đổi theo prefix này; xem kết quả ở mục 6.

## 6. Kết quả xử lý skeleton (2026-12-05)

- **Đã sửa trong khung:** S1, S2, S3, S4, S5, S7; V3, V4, V7, V10; M4, M5, M7, M9; N1, N2, N3, N7, N8. Properties đã được bind theo `trade-bot.*`; khai báo ngưỡng weight 80% và backoff 0.5/1/2 giây. Redis vẫn được giữ vì module `tradingconfig` còn dùng cache qua `BaseService`; host và port nay bắt buộc cấu hình, không còn giá trị hạ tầng mặc định. Plan Task 2 đã đổi sang `List<Candle>` với `null` ở slot trống, phù hợp kiểu mà `Resampler` đang nhận.
- **Chặn bởi core 1.0.0 chưa được publish/cài:** S6 và V1/V2. Không thể bỏ exception/error code cục bộ hoặc đổi parent/dependencies mà không có API core 1.0.0. Core trong submodule/local cache hiện là `develop-tool-core-lib:0.0.44`; artifact `develop-tool-core-parent:1.0.0` không có trong Maven cache/repository ở thời điểm xử lý.
- **Để đúng phạm vi skeleton:** V5/V6/V8/V9, M1–M3, phần triển khai thực tế của M6/M8, và việc chuyển các interface adapter/policy thành implementation được giữ cho task use case tương ứng. WireMock/Testcontainers cũng để khi có adapter và repository implementation cần test tích hợp. N4 chờ migration core để dùng `AuditableEntity`.
- **Kiểm tra:** `mvn -B test` chạy 51 test, tất cả đạt; `git diff --check` không báo lỗi.
