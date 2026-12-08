# trade-bot-mcrs Phase 0: dữ liệu nến, coin, sync, backfill, websocket — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Có đủ nến M15 sạch cho ~100 coin Binance USDT-M: quản lý coin, tải lịch sử từ kho file nén, sync REST mỗi 15 phút qua `tick`, websocket realtime, dựng khung lớn và cache chuỗi cho Phase 1.

**Architecture:** Module `modules/marketdata` theo `be-code-structure-rules.md` mục 2.2. Code domain và persistence đã có (từ plan P1 cũ, Task 1–10) được giữ và chuyển sang core 1.0.0. Gọi ra ngoài qua port `MarketDataProvider`, `CandleArchiveSource`, `LiveCandleStream`; cài đặt nằm ở `integrations/binance` (JDK `HttpClient` và `java.net.http.WebSocket`, không SDK). `tick` nằm ở module `signal` (`PipelineTickCommandService`); Phase 0 chỉ gọi sync, Phase 1 thêm quét.

**Tech Stack:** Java 21, Spring Boot 3.5, Spring Data MongoDB, core `develop-tool-core-parent:1.0.0` (`core-common`, `core-starter`, `core-mongo`), Micrometer, JUnit 5, AssertJ, WireMock, Testcontainers MongoDB 7, ArchUnit.

**Spec:** `docs/superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md` (§7.1–7.2b, §10), `README.md` §15–17, `security.md` §14. Rule: `docs/standards/rules/be-code-structure-rules.md`, `be-keycloak-authorization-rules.md`.

**Thay thế:** `2026-12-02-tradebot-p1-foundation-candle-sync.md` và `2026-12-02-tradebot-p1-e2e-test-cases.md` (Task 1–10 của plan cũ đã có code; Task 11–17 làm lại ở đây trên core 1.0.0).

**Phụ thuộc trước khi bắt đầu:**
- `2026-12-04-core-java-1-0-0.md` xong và `1.0.0` đã publish.
- `2026-12-04-trade-bot-mcrs-migration.md` Task 1–5 (pom lên core 1.0.0, YAML, `TradeBotErrorCode`, bỏ `Storage`, role `TRADE_BOT_*`). Plan đó **không** xoá `modules/marketdata`, không gỡ `archunit-junit5` (xem mục Sửa plan khác ở cuối).
- Realm áp xong (`2026-12-04-tradebot-server-install-realm.md`).

**Nhánh:** `feature/20261202_tradebot_service` trong `services/trade-bot-mcrs` (đang dùng).

## Global Constraints

- Package gốc `com.lamld.tradebotmcrs`; context-path `/trade-bot-mcrs`; cổng 8080 (app), 8081 (actuator).
- `domain` không import Spring, Mongo, `java.net.http`. Chỉ `integrations/` import `java.net.http..`; ArchUnit ép.
- Exception lấy từ core-common (`NotFoundException`, `ConflictException`, `ValidationException`, `ExternalServiceException`), mã từ `TradeBotErrorCode`. Envelope `ApiResponse`/`PageResponse` của core. Không try/catch trong controller.
- Thời gian là `Instant` UTC; `Clock` bean; không `LocalDateTime.now()`.
- `candles_m15`: ghi đọc–sửa–ghi có `version`, thử tối đa 3 lần; ghi lặp cùng nến không đổi `n`, `rev`, không ghi DB. Chỉ ghi nến đã đóng.
- Ngày đủ 96 nến từ `ARCHIVE` thì API/WS không ghi đè, trừ `resync`.
- Binance: weight 1200/phút, tạm dừng khi `X-MBX-USED-WEIGHT-1M` > 80%; hết weight → lỗi ngay `EXTERNAL_RATE_LIMITED`; 429 dừng theo `Retry-After` (mặc định 60 s); 418 dừng **mọi** lời gọi `fapi`; luôn `limit ≤ 1000`; lỗi mạng thử lại 3 lần (0.5/1/2 s).
- Sync: timeout cả request 60 s; `candleSyncExecutor` mặc định 16 thread, hàng đợi 500, chỉnh qua `trade-bot.sync.executor.{threads,queue}`; 503 khi 418/429, > 20% coin `READY` lỗi, hoặc lỗi Mongo.
- Kho file: tối đa 4 file, 2 coin song song; checksum SHA-256; lỗi 5 lần liên tiếp → `ERROR`.
- Websocket: lease `locks/_id:"binance-ws"` 30 s, gia hạn 10 s, nhả khi shutdown; flush `candles_live` mỗi 5 s; `stale` sau 15 s; nối lại 1→60 s; mở kết nối mới trước 23 giờ.
- Khung lớn: H1/H4/D1 từ M15 UTC, được thiếu tối đa H1=0, H4=1, D1=6 nến M15 nằm trong `gapsConfirmed`.
- Quyền (security.md §14): đọc coin/nến/live → `READ` (VIEWER hoặc AI; OPERATOR/ADMIN thừa kế VIEWER); resync → `OPERATE` (OPERATOR; ADMIN thừa kế OPERATOR); thêm/sửa coin, nạp CSV → `ADMIN`; `/v1/internal/**` → `SERVICE`; sync dùng `SERVICE_OR_ADMIN`.
- Mỗi controller có test 401/403/2xx. `mvn -B verify` pass.

## Review Focus

1. Hai luồng (WS ghi nến đóng, sync REST) cùng ghi một bucket ngày → xung đột `version`; phải thử lại và cả hai nến còn trong DB. Task 2 test `concurrent writers on same day keep both candles`.
2. Pod khởi động lại giữa backfill → lease cũ hết hạn, pod mới nhận tiếp từ tháng chưa đủ, không tải lại tháng đã đủ. Task 7 test.
3. Coin vừa thêm có `onboardDate` giữa tháng → tháng đầu file thiếu nửa đầu; không được coi là thiếu dữ liệu (không dò trước `historyStart`). Task 6, Task 9 test.
4. Đồng hồ máy chủ lệch so với Binance → luôn lọc nến bằng `serverTime` của sàn, không bằng `Clock` của app. Task 6 test `ignores candle closing after server time even if local clock is ahead`.
5. `exchangeInfo` không trả coin đang `READY` một lần (Binance lỗi cục bộ) → chỉ chuyển `DELISTED` khi symbol có trong phản hồi với status khác `TRADING` hoặc `deliveryDate` đã qua; thiếu hẳn symbol thì giữ nguyên và ghi cảnh báo. Task 6 test. Spec §7.1 phân biệt rõ quyết định này với việc tạo coin mới không có trong sàn.

---

### Task 1: Chuyển code marketdata sẵn có sang core 1.0.0

**Package:** `com.lamld.tradebotmcrs.common.error`, `common.security`, `modules.marketdata.domain.*`, `modules.marketdata.infrastructure.persistence`.

**Files:**
- Delete: `common/error/{AppException,ConflictException,DependencyUnavailableException,ErrorCode,ExternalServiceException,NotFoundException,ValidationException}.java`, `common/util/Ensure.java`, `common/util/TextUtils.java` và test tương ứng (core-common có `Ensure`, `TextUtils`).
- Modify: `common/error/TradeBotErrorCode.java` (do migration Task 3 tạo) — thêm mã marketdata.
- Modify: `common/security/Permissions.java`.
- Modify: mọi file marketdata đang import `common.error.*`, `common.util.Ensure` (`SyncState.withError(String errorCode, Instant)`, `SyncStateEntity.lastError` lưu trực tiếp chuỗi `TradeBotErrorCode.code()`).
- Modify: `src/test/java/com/lamld/tradebotmcrs/ArchitectureRulesTest.java`.
- Test: `src/test/java/com/lamld/tradebotmcrs/common/error/TradeBotErrorCodeTest.java`, `common/security/PermissionsTest.java`.

**Interfaces:**
- Produces: `enum TradeBotErrorCode implements ErrorCode` (core), thêm (mã, HTTP status; `code()` giữ đúng chuỗi enum):
  `INSTRUMENT_NOT_FOUND` 404, `INSTRUMENT_ALREADY_EXISTS` 409, `SYMBOL_NOT_FOUND` 404, `INSTRUMENT_SOURCE_MISMATCH` 400, `CSV_INVALID` 400, `ARCHIVE_CHECKSUM_MISMATCH` 502, `EXTERNAL_RATE_LIMITED` 503, `EXTERNAL_IP_BANNED` 503, `EXTERNAL_SERVICE_FAILED` 502, `SYNC_TIMEOUT` 504, `BACKFILL_FAILED` 500, `CANDLE_WRITE_CONFLICT` 409, `TRADE_BOT_DEPENDENCY_UNAVAILABLE` 503 (comment: 503 thay mặc định 502 để job-service retry, §10.3), `INTERNAL_ERROR` 500.
- Produces: `Permissions` hằng chuỗi SpEL:
  `READ = "hasAnyRole('TRADE_BOT_VIEWER','TRADE_BOT_AI')"`, `OPERATE = "hasRole('TRADE_BOT_OPERATOR')"`, `ADMIN = "hasRole('TRADE_BOT_ADMIN')"`, `SERVICE = "hasRole('TRADE_BOT_SERVICE')"`, `SERVICE_OR_ADMIN = "hasAnyRole('TRADE_BOT_SERVICE','TRADE_BOT_ADMIN')"`. Giữ hằng do migration Task 5 tạo nếu trùng nghĩa (đổi tên về bộ này). Role composite khiến ADMIN thừa kế OPERATOR và VIEWER, OPERATOR thừa kế VIEWER. `trade_bot_admin` cũ là con của `TRADE_BOT_ADMIN`, không kiểm tra trực tiếp trong code.

- [ ] **Step 1: Test** — `TradeBotErrorCodeTest`: mọi mã có `code()` duy nhất, `status()` đúng bảng trên (`@EnumSource` + map kỳ vọng). `PermissionsTest`: chuỗi đúng như trên (chặn sửa nhầm).
- [ ] **Step 2: ArchUnit** — thêm/giữ các luật:

```java
@ArchTest static final ArchRule domainIsPure = noClasses().that().resideInAPackage("..domain..")
    .should().dependOnClassesThat().resideInAnyPackage("org.springframework..", "org.springframework.data..", "com.mongodb..", "java.net.http..");
@ArchTest static final ArchRule httpOnlyInIntegrations = noClasses().that().resideOutsideOfPackage("..integrations..")
    .should().dependOnClassesThat().resideInAPackage("java.net.http..");
@ArchTest static final ArchRule noLocalErrorCopies = noClasses().should().dependOnClassesThat()
    .haveFullyQualifiedName("com.lamld.tradebotmcrs.common.error.AppException");
@ArchTest static final ArchRule modulesDoNotImportIntegrations = noClasses().that().resideInAPackage("..modules..")
    .should().dependOnClassesThat().resideInAPackage("..integrations..");
@ArchTest static final ArchRule marketDataApplicationDoesNotImportApiOrInfrastructure = noClasses()
    .that().resideInAPackage("..modules.marketdata.application..")
    .should().dependOnClassesThat().resideInAnyPackage("..modules..api..", "..modules..infrastructure..");
@ArchTest static final ArchRule integrationsDoNotImportModuleLayers = noClasses()
    .that().resideInAPackage("..integrations..")
    .should().dependOnClassesThat().resideInAnyPackage("..modules..application..", "..modules..api..", "..modules..infrastructure..");
@ArchTest static final ArchRule controllersAreRestControllers = classes()
    .that().haveSimpleNameEndingWith("Controller").should().beAnnotatedWith(RestController.class);
```

- [ ] **Step 3:** Xoá file, sửa import sang `vn.devtool.core.common.*` (tên package theo core 1.0.0 đã publish). `Ensure.found(...)` của core ném `NotFoundException` với `CommonErrorCode`; chỗ cần mã riêng dùng `new NotFoundException(TradeBotErrorCode.INSTRUMENT_NOT_FOUND, …)`.
- [ ] **Step 4:** `mvn -B test` → toàn bộ test marketdata cũ (domain, persistence, ArchUnit) PASS.
- [ ] **Step 5: Commit** — `git commit -m "refactor(marketdata): move to core 1.0.0 errors and permissions"`

### Task 2: Ghi và đọc nến: `CandleDayRepositoryImpl`, `CandleCommandService`, `CandleQueryService`

**Package:** `modules.marketdata.infrastructure.persistence`, `modules.marketdata.application`.

**Files:**
- Create: `infrastructure/persistence/CandleDayRepositoryCustom.java`, `CandleDayRepositoryImpl.java`
- Create: `application/CandleCommandService.java`, `application/CandleQueryService.java`
- Test: `infrastructure/persistence/CandleDayRepositoryImplTest.java` (Testcontainers), `application/CandleCommandServiceTest.java`

**Interfaces:**
- Consumes: `DayBucket.merge(List<Candle>, CandleOrigin, WriteMode): MergeResult`, `DayBucket.confirmGaps(Collection<Integer>)`, `CandleDayEntity` (đã có).
- Produces:
  - `CandleDayRepositoryCustom`: `Optional<DayBucket> findBucket(InstrumentId id, LocalDate day)`; `List<DayBucket> findRange(InstrumentId id, LocalDate fromInclusive, LocalDate toInclusive)`; `boolean saveIfVersion(DayBucket bucket, long expectedVersion)` (insert khi `expectedVersion == -1`, bắt `DuplicateKeyException` → `false`); `Map<LocalDate,Integer> countByDay(InstrumentId id, LocalDate from, LocalDate to)` (projection `n`).
  - `CandleCommandService.upsert(InstrumentId id, List<Candle> candles, CandleOrigin origin, WriteMode mode): UpsertSummary` — nhóm theo ngày UTC, mỗi ngày: đọc → `merge` → nếu `!modified` bỏ qua → `saveIfVersion`; xung đột thử lại tối đa 3 lần rồi ném `ConflictException(CANDLE_WRITE_CONFLICT)`. `enum WriteMode { NORMAL, OVERWRITE }` (đặt ở `domain/type`): `NORMAL` bỏ qua ngày đã đủ 96 nến có `src == ARCHIVE` khi origin là `API`/`WS` (§10.8); `OVERWRITE` dùng cho resync.
  - `CandleCommandService.confirmGaps(InstrumentId id, LocalDate day, Collection<Integer> slots): void`.
  - `CandleQueryService.findM15(InstrumentId id, Instant fromInclusive, Instant toExclusive): List<Candle>`; danh sách giữ đúng vị trí và dùng `null` cho slot thiếu (dùng cho Resampler và validator). `CandleSlot` chỉ biểu diễn ngày/chỉ số nên không thể thay cho dữ liệu giá.

- [ ] **Step 1: Test repository**

```java
@Test void saveIfVersionRejectsStaleVersion() { /* save v0 → true; save lại với expected 0 sau khi đã lên 1 → false */ }
@Test void insertTwiceSameIdSecondReturnsFalse() { }
@Test void countByDayReturnsN() { }
```

- [ ] **Step 2: Test service**

```java
@Test void sameCandleTwiceDoesNotWriteAgain() { /* lần 2 summary (0,0), repository.saveIfVersion gọi 1 lần */ }
@Test void changedValueIncrementsRevOnce() { }
@Test void apiDoesNotOverwriteFullArchiveDay() { /* ngày 96 nến ARCHIVE, upsert API giá khác, NORMAL → không đổi */ }
@Test void overwriteModeReplacesArchiveDay() { }
@Test void retriesOnVersionConflictThenSucceeds() { /* saveIfVersion false lần 1, true lần 2 */ }
@Test void throwsConflictAfterThreeFailedAttempts() { }
@Test void splitsCandlesAcrossUtcMidnight() { /* nến 23:45 và 00:00 → 2 bucket */ }
@Test void concurrentWritersOnSameDayKeepBothCandles() { /* Testcontainers, 2 thread ghi slot 3 và slot 4 cùng ngày → đủ 2 */ }
```

- [ ] **Step 3:** Chạy `mvn -B -Dtest='CandleDayRepositoryImplTest,CandleCommandServiceTest' test` → FAIL; cài đặt; chạy lại → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(marketdata): versioned candle day writes and queries"`

### Task 3: `BinanceProperties` và `BinanceWeightLimiter`

**Package:** `integrations.binance`.

**Files:**
- Create: `integrations/binance/BinanceProperties.java` (`@ConfigurationProperties("trade-bot.binance")`, record lồng `Ws`, `Archive`)
- Create: `integrations/binance/BinanceWeightLimiter.java`
- Create: `modules/marketdata/infrastructure/config/MarketDataProperties.java` (`trade-bot.sync`, `trade-bot.tick`)
- Modify: `src/main/resources/application.yml` (khối `trade-bot:` đúng README §16 và rule cấu hình)
- Test: `integrations/binance/BinanceWeightLimiterTest.java`, `BinancePropertiesTest.java`

**Interfaces:**
- Produces:
  - `BinanceProperties(String restBaseUrl, String archiveBaseUrl, String archiveListUrl, int weightPerMinute, int weightPauseThresholdPercent, Retry retry, Ws ws, Duration exchangeInfoTtl, Archive archive)`; `Retry(int maxRetries, Duration firstDelay, Duration secondDelay, Duration thirdDelay)`; `Ws(boolean enabled, String url, int maxStreamsPerConnection, Duration flushInterval, Duration staleAfter, int reconnectBeforeHours)`; `Archive(int maxConcurrentDownloads, int maxConcurrentInstruments)`. URL hạ tầng phải cấu hình từ môi trường; ngưỡng pause 80%, retry 3 lần với backoff 0.5/1/2 giây.
  - `MarketDataProperties(Sync sync, Tick tick)`; `Sync(Duration requestTimeout, int gapRepairDays, double maxFailRatio, int maxPagesPerInstrument, Executor executor)`; `Executor(int threads, int queue)`; `Tick(Duration requestTimeout)`. Default đặt ở `application.yml`: `gapRepairDays=3`, `maxPagesPerInstrument=10`, executor `16/500`; configuration record không tự tạo default cho cấu hình thiếu.
  - `BinanceWeightLimiter(int weightPerMinute, Clock clock)`: `void acquire(int weight)` ném `ExternalServiceException(EXTERNAL_RATE_LIMITED)` hoặc `(EXTERNAL_IP_BANNED)` ngay khi không đủ hoặc đang dừng; `void recordUsedWeight(int usedWeight1m)` (> 80% → dừng tới đầu phút sau); `void pauseRateLimited(Duration retryAfter)`; `void pauseBanned(Duration retryAfter)`; `boolean isBanned()`; `static int klinesWeight(int limit)` (1 nếu < 100, 2 nếu < 500, 5 nếu ≤ 1000, ném `IllegalArgumentException` nếu > 1000).

- [ ] **Step 1: Test** (clock giả):

```java
@Test void acquireFailsFastWhenMinuteBudgetUsed() { /* 1200 weight → acquire(1) ném EXTERNAL_RATE_LIMITED */ }
@Test void budgetResetsAtNextMinute() { }
@Test void usedWeightAbove80PercentPausesUntilNextMinute() { /* record(961) ở 12:00:10 → acquire ném tới 12:01:00 */ }
@Test void pauseRateLimitedHonoursRetryAfter() { }
@Test void bannedBlocksAllCallsWithIpBannedCode() { }
@Test void klinesWeightTable() { /* 99→1, 100→2, 499→2, 500→5, 1000→5, 1001→IAE */ }
```

`BinancePropertiesTest`: nạp `application.yml` bằng `ApplicationContextRunner`, giá trị mặc định đúng §16.

- [ ] **Step 2:** FAIL → cài đặt (đồng bộ bằng `synchronized` hoặc `ReentrantLock`; không chờ) → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(binance): weight limiter and properties"`

### Task 4: `BinanceKlineProvider` (REST)

**Package:** `integrations.binance`.

**Files:**
- Create: `integrations/binance/BinanceKlineProvider.java` (implements `MarketDataProvider`)
- Create: `integrations/binance/BinanceHttpConfig.java` (bean `HttpClient` connect timeout 5 s)
- Test: `integrations/binance/BinanceKlineProviderTest.java` (WireMock), `BinanceKlineProviderLiveTest.java` (`@EnabledIfEnvironmentVariable(named="BINANCE_LIVE_TEST", matches="true")`)

**Interfaces:**
- Consumes: `MarketDataProvider` (đã có ở `domain/model/exchange`), `CandleQuery`, `ExchangeSymbol`, `BinanceWeightLimiter`, `JsonCodec` (core).
- Produces: cài đặt `Instant getServerTime()` (`/fapi/v1/time`, weight 1), `List<Candle> findM15Candles(CandleQuery)` (`/fapi/v1/klines?symbol&interval=15m&startTime&limit`, weight theo `klinesWeight`), `List<ExchangeSymbol> findExchangeSymbols()` (`/fapi/v1/exchangeInfo`, weight 1, cache trong adapter theo `exchangeInfoTtl`; chỉ lấy `contractType == PERPETUAL`, `quoteAsset == USDT`).
  Sau mỗi phản hồi gọi `limiter.recordUsedWeight(header X-MBX-USED-WEIGHT-1M)`. 429 → `pauseRateLimited` + ném `EXTERNAL_RATE_LIMITED`; 418 → `pauseBanned` + ném `EXTERNAL_IP_BANNED`; 5xx/IOException → thử lại 3 lần (0.5/1/2 s, `Sleeper` tiêm vào để test không ngủ thật) rồi ném `EXTERNAL_SERVICE_FAILED`.

- [ ] **Step 1: Test WireMock**

```java
@Test void parsesKlinesIntoCandles() { /* mảng [openTime, "o","h","l","c","v", closeTime, "qv", count, ...] */ }
@Test void sendsLimitAndStartTime() { }
@Test void recordsUsedWeightHeader() { }
@Test void status429PausesAndThrowsRateLimited() { /* Retry-After: 30 */ }
@Test void status418PausesAllCallsAndThrowsIpBanned() { /* gọi getServerTime sau đó ném ngay, WireMock nhận 1 request */ }
@Test void retries5xxThreeTimesThenThrows() { /* 4 request */ }
@Test void exchangeInfoCachedForTtl() { /* 2 lần gọi trong TTL → 1 request */ }
@Test void exchangeInfoMapsStatusAndDeliveryDate() { }
```

- [ ] **Step 2:** FAIL → cài đặt → PASS. Live test chạy tay: `BINANCE_LIVE_TEST=true mvn -Dtest=BinanceKlineProviderLiveTest test` (1 coin, 1 ngày).
- [ ] **Step 3: Commit** — `git commit -m "feat(binance): rest kline provider over jdk http client"`

### Task 5: Kho file nén: `BinanceArchiveProvider`, `ArchiveCsvParser`

**Package:** `integrations.binance`; port ở `modules.marketdata.domain.model.exchange`.

**Files:**
- Create: `modules/marketdata/domain/model/exchange/CandleArchiveSource.java` (port), `ArchiveFile.java` (record)
- Create: `integrations/binance/BinanceArchiveProvider.java`, `integrations/binance/ArchiveCsvParser.java`
- Create: `src/test/resources/binance/BTCUSDT-15m-2024-01.zip` (+ `.CHECKSUM`), `list-monthly.xml`, `list-page2.xml`
- Test: `integrations/binance/ArchiveCsvParserTest.java`, `BinanceArchiveProviderTest.java` (WireMock)

**Interfaces:**
- Produces:
  - `record ArchiveFile(String key, ArchivePeriod period, YearMonth month, LocalDate day)`; `enum ArchivePeriod { MONTHLY, DAILY }` (ở `domain/type`).
  - `interface CandleArchiveSource { List<ArchiveFile> listFiles(String symbol, ArchivePeriod period); ArchiveContent download(ArchiveFile file); }`; `record ArchiveContent(List<Candle> candles, int rejectedRows, Set<LocalDate> daysWithRejectedRows)`.
  - `BinanceArchiveProvider`: liệt kê qua `archiveListUrl?prefix=data/futures/um/{monthly|daily}/klines/<SYMBOL>/15m/&delimiter=/`, phân trang `marker` khi `IsTruncated=true`; tải `archiveBaseUrl/<key>` và `<key>.CHECKSUM`, so SHA-256, sai → thử lại 3 lần rồi ném `ExternalServiceException(ARCHIVE_CHECKSUM_MISMATCH, "file=<key>")`; semaphore `maxConcurrentDownloads` toàn hệ thống; không qua `BinanceWeightLimiter`. Parse XML bằng `javax.xml` của JDK.
  - `ArchiveCsvParser.parse(InputStream csv): ArchiveContent` — có/không có tiêu đề; cột theo §10.6; `open_time > 10^15` → chia 1000; bỏ dòng sai (`open_time % 900000 != 0`, high < max(o,c), low > min(o,c), giá ≤ 0), đếm và ghi ngày.

- [ ] **Step 1: Test parser**

```java
@Test void parsesWithHeader() { }
@Test void parsesWithoutHeader() { }
@Test void microsecondTimestampsDividedBy1000() { }
@Test void rejectsMisalignedAndInvalidRowsAndRecordsDay() { }
```

- [ ] **Step 2: Test provider**

```java
@Test void listsAcrossPagesUsingMarker() { }
@Test void downloadVerifiesChecksumAndParses() { }
@Test void checksumMismatchRetriedThreeTimesThenThrowsWithFileName() { }
@Test void neverCallsWeightLimiter() { }
```

- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(binance): archive listing, checksum download and csv parser"`

### Task 6: Quản lý coin: service và API

**Package:** `modules.marketdata.application`, `modules.marketdata.api`.

**Files:**
- Create: `application/InstrumentCommandService.java`, `application/InstrumentQueryService.java`
- Create: `api/InstrumentAdminController.java`, `api/InstrumentController.java`
- Create: `api/request/{InstrumentCreateRequest,InstrumentUpdateRequest,InstrumentListQuery}.java`, `api/response/InstrumentResponse.java`
- Modify: `infrastructure/persistence/InstrumentEntity.java` (extends core `AuditableEntity`, maps inherited id with `@MongoId(FieldType.STRING)` to keep `<source>:<symbol>`, adds `@Version`)
- Test: `application/InstrumentCommandServiceTest.java`, `api/InstrumentAdminControllerTest.java`, `api/InstrumentControllerTest.java`
- Create: `infrastructure/persistence/AuditLogEntity.java`, `AuditLogRepository.java` nếu chưa có (collection `audit_log`, `{at, actor, action, target, reason, payload}`, security.md §7.9). *(Spec đặt ở module `setup`; đặt ở `common/audit` vì marketdata và setup đều ghi: `common/audit/{AuditLogEntity,AuditLogRepository,AuditLogWriter}`.)*

**Interfaces:**
- Consumes: `MarketDataProvider.findExchangeSymbols`, `CandleArchiveSource.listFiles`, `InstrumentRepository` (đã có).
- Produces:
  - `InstrumentCommandService.create(InstrumentCreateCommand cmd, String actor): Instrument` — đã có → `ConflictException(INSTRUMENT_ALREADY_EXISTS)`; có trong exchangeInfo → gọi `Instrument.create(..., historyStart)` với `historyStart = onboardDate`; không có → `listFiles(MONTHLY)`: có file → `NOT_LISTED`, `historyStart` = đầu tháng file đầu tiên; không file → `NotFoundException(SYMBOL_NOT_FOUND)`. Phí mặc định 5/2 bps. Ghi audit `INSTRUMENT_CREATE`.
  - `update(InstrumentId id, InstrumentUpdateCommand cmd, String actor): Instrument` — false→true khi `historyStart` chưa tải xong (`status ∉ {READY, BACKFILLING}`) → `NEW`; true→false giữ dữ liệu, xoá `candles_live` của coin (Task 10 cung cấp `LiveCandleCommandService.remove`; trước Task 10 bỏ qua bước này) và gửi `UNSUBSCRIBE`. Audit `INSTRUMENT_UPDATE`.
  - `InstrumentQueryService.search(InstrumentQueryCriteria, Pageable): Page<Instrument>`; criteria chỉ giữ filter, không tự mang `page/size`. API dùng `Pageable`, envelope dùng `ApiResponse<PageResponse<InstrumentResponse>>` của core; không tạo wrapper phân trang riêng. `get(InstrumentId): Instrument` (ném 404 `INSTRUMENT_NOT_FOUND`). Trang bắt đầu từ 0, size mặc định 10 và tối đa 100 theo core; không cấu hình `one-indexed-parameters`. Tham số `status`/`active`/`source` sai định dạng → 400 `COMMON_400`, `field` = tên tham số (core 1.0.0 đã ánh xạ lỗi conversion về 400). Quyết định 2026-12-05, spec §10.2.
  - Endpoint:
    - `POST /v1/admin/instruments` (`Permissions.ADMIN`) body `{source, symbol, active}` → 201 `ApiResponse<InstrumentResponse>`
    - `PATCH /v1/admin/instruments/{id}` (`ADMIN`) body `{active?, feeBps?, slippageBps?, tags?}`
    - `GET /v1/instruments?source=&active=&status=&tag=&page=&size=` (`READ`) → `ApiResponse<PageResponse<InstrumentResponse>>`
    - `GET /v1/instruments/{id}` (`READ`)
  - Mọi `*Controller` có `@RestController`, route và `@PreAuthorize`. Controller trả `ApiResponse`, list trả `PageResponse`; resync trả `ApiResponse<InstrumentResponse>` với HTTP 202 `ACCEPTED`.
  - `InstrumentResponse` trả `costs: { feeBps, slippageBps }`; document Mongo giữ hai giá trị ở cấp cao nhất. Khi bật lại coin, reset về `NEW` nếu trạng thái không phải `READY` hoặc `BACKFILLING`.
  - Import CSV nhận `MultipartFile` ở API boundary (`file` là multipart part bắt buộc); chỉ application command nhận bytes/stream sau validate.
  - `CandleDayEntity`/`CandleLiveEntity` không kế thừa audit fields vì là document vận hành ghi dày; giữ revision/version/timestamp chuyên dụng theo §7.2/§7.2b.
  - `actor` lấy từ `RequestContext` của core (claim `azp` cho client, `preferred_username` cho người).

- [ ] **Step 1: Test service**

```java
@Test void createListedSymbolFillsExchangeInfoAndDefaults() { }
@Test void createDelistedSymbolFoundInArchiveIsNotListed() { /* historyStart = 2021-03-01 */ }
@Test void createUnknownSymbolThrowsSymbolNotFound() { }
@Test void createDuplicateThrowsConflict() { }
@Test void reactivateNeverBackfilledSetsNew() { }
@Test void deactivateKeepsCandles() { }
@Test void writesAuditLogWithActor() { }
```

- [ ] **Step 2: Test controller** (`@WebMvcTest` + `@Import` security của core-starter + `jwt()`): mỗi endpoint 401 không token; 403 sai role (VIEWER gọi POST admin; AI gọi PATCH); 2xx đúng role; 404 envelope `INSTRUMENT_NOT_FOUND`; 409 `INSTRUMENT_ALREADY_EXISTS`; body thiếu `symbol` → 400 có `data.errors[0].field == "symbol"`; `symbol` toàn dấu cách → field `symbol`; thiếu `source` → field `source`; thiếu `active` → field `active` (cả ba bắt buộc, không mặc định; quyết định 2026-12-05). Tạo → 201, PATCH → 200.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(marketdata): instrument admin and query api"`

### Task 7: Sync REST: `CandleSyncCommandService`, chính sách 503, API sync

**Package:** `modules.marketdata.domain.sync`, `modules.marketdata.application`, `modules.marketdata.api`.

**Files:**
- Create: `domain/sync/{SyncFailurePolicy,InstrumentSyncResult,CandleSyncResult}.java`, `domain/type/InstrumentSyncStatus.java`
- Create: `domain/series/GapDetector.java`
- Create: `application/CandleSyncCommandService.java`, `application/ExchangeInfoRefresher.java`
- Create: `api/CandleInternalController.java`, `api/request/CandleSyncRequest.java`, `api/response/CandleSyncResponse.java`
- Test: `domain/sync/SyncFailurePolicyTest.java`, `domain/series/GapDetectorTest.java`, `application/CandleSyncCommandServiceTest.java`, `application/ExchangeInfoRefresherTest.java`, `api/CandleInternalControllerTest.java`

**Interfaces:**
- Produces:
  - `enum InstrumentSyncStatus { OK, BACKFILL_STARTED, BACKFILLING, DELISTED, ERROR }`.
  - `record InstrumentSyncResult(InstrumentId instrument, InstrumentSyncStatus status, int inserted, int gapsFilled, Instant lastClosedOpenTime, String progress, String error)`; lỗi lưu ở `results[].error` và `syncState.lastError` bằng chuỗi `TradeBotErrorCode.code()`.
  - `record CandleSyncResult(Instant asOf, List<InstrumentSyncResult> results)`.
  - `SyncFailurePolicy.shouldFail(List<InstrumentSyncResult> results, boolean rateLimitedOrBanned, double maxFailRatio): boolean` — `true` khi bị 418/429, hoặc số coin `READY` đã thử có `ERROR` (trừ `BACKFILL_FAILED`) / số coin `READY` đã thử > `maxFailRatio`.
  - `GapDetector.findRepairDays(Map<LocalDate,DayBucket> buckets, LocalDate today, int days, LocalDate historyStartDay): List<LocalDate>` — ngày đã qua, `n + |gapsConfirmed| < 96`, không trước `historyStartDay`.
  - `ExchangeInfoRefresher.refresh(Instant now): void` — áp exchangeInfo cho coin `active`: status khác `TRADING` hoặc `deliveryDate < now` → `DELISTED` (sau khi tải nốt tới `deliveryDate`); thiếu symbol → giữ nguyên, log WARN.
  - `CandleSyncCommandService.sync(MarketSource source, List<InstrumentId> ids): CandleSyncResult` — các bước §10.7 trên `candleSyncExecutor`, deadline 60 s; coin `NEW` → khởi động backfill (`BackfillRunner.requestStart`, Task 8; trước Task 8 chỉ trả `BACKFILL_STARTED`); `BACKFILLING` → trả tiến độ `"<done>/<total> tháng"`; `ids` khác `source` → `ValidationException(INSTRUMENT_SOURCE_MISMATCH)`. Controller: `instruments: []` → 400 `COMMON_400` field `instruments`; ID không tồn tại → `NotFoundException(INSTRUMENT_NOT_FOUND)` cho cả request (không trả một phần); `source` không hỗ trợ → 400 field `source` (quyết định 2026-12-05, spec §10.3). Cuối cùng `SyncFailurePolicy` → `ExternalServiceException(TRADE_BOT_DEPENDENCY_UNAVAILABLE)`; lỗi Mongo (`DataAccessException`) cũng thành mã này. Mã 503 mô tả lỗi của cả request; lỗi từng coin ghi mã cụ thể như `EXTERNAL_RATE_LIMITED`, `EXTERNAL_IP_BANNED`, `EXTERNAL_SERVICE_FAILED` hoặc `SYNC_TIMEOUT` vào `lastError`/`results[].error`. Ghi metric `tradebot_instrument_sync_error{instrument}`; sync thành công đặt `lastError = null`.
  - `POST /v1/internal/candles/sync` (`Permissions.SERVICE_OR_ADMIN`) body `{source, instruments?}` → 200 `ApiResponse<CandleSyncResponse>`.

- [ ] **Step 1: Test chính sách và dò trống**

```java
@Test void failsOnRateLimit() { }
@Test void failsWhenMoreThan20PercentReadyFailed() { /* 10 READY, 3 ERROR → true; 2 ERROR → false */ }
@Test void backfillFailedNotCounted() { }
@Test void gapDetectorSkipsConfirmedAndBeforeHistoryStart() { }
@Test void gapDetectorIgnoresToday() { }
```

- [ ] **Step 2: Test service** (provider giả, Clock cố định, repository Testcontainers)

```java
@Test void fetchesFromLastClosedPlus15mWithSmallLimit() { /* lastClosed 14:30, server 15:00:12 → startTime 14:45, limit 2 */ }
@Test void ignoresCandleClosingAfterServerTimeEvenIfLocalClockIsAhead() { }
@Test void pagesUpToMaxPagesAfterLongDowntime() { }
@Test void repairsGapDayThenConfirmsGapWhenApiAlsoMissing() { /* lần 2 không gọi lại */ }
@Test void runningTwiceProducesIdenticalDb() { }
@Test void timeoutMarksUnfinishedInstrumentsSyncTimeout() { }
@Test void readyFailureRatioAboveThresholdThrows503() { }
@Test void bannedThrows503() { }
@Test void backfillingInstrumentReturnsProgressWithoutFetching() { }
@Test void lastClosedOpenTimeNeverMovesBackwards() { }
```

- [ ] **Step 3: Test refresher** — `SETTLING` → `DELISTED`; `deliveryDate` đã qua → `DELISTED`; symbol vắng mặt → giữ `READY`.
- [ ] **Step 4: Test controller** — 401; 403 với `TRADE_BOT_AI`, `TRADE_BOT_VIEWER`; 200 với `SERVICE` và `ADMIN`; 503 envelope `TRADE_BOT_DEPENDENCY_UNAVAILABLE` khi service ném; `instruments: ["OKX:BTCUSDT"]` với `source: BINANCE_UM` → 400.
- [ ] **Step 5:** FAIL → cài đặt → PASS.
- [ ] **Step 6: Commit** — `git commit -m "feat(marketdata): rest candle sync with 503 policy and internal api"`

### Task 8: Lease dùng chung, `BackfillRunner`, resync, nạp CSV

**Package:** `common.task`, `modules.marketdata.application`, `modules.marketdata.api`.

**Files:**
- Create: `common/task/LeaseLock.java` (interface ở `common/task`; Mongo ở `common/task/MongoLeaseLock.java` — `common` được phép dùng Spring Data), `common/task/TaskRunner.java`
- Create: `modules/marketdata/domain/type/BackfillPhase.java` (`ARCHIVE_MONTHLY, ARCHIVE_DAILY, API_TAIL`)
- Create: `application/BackfillRunner.java`, `application/CandleImportCommandService.java`
- Modify: `api/InstrumentAdminController.java` (resync, import-csv)
- Modify: `infrastructure/persistence/InstrumentRepositoryImpl.java` (claim backfill bằng `findOneAndUpdate`)
- Modify: `common/config/ExecutorConfig.java` (`backfillExecutor`: 2 thread, hàng đợi 100)
- Test: `common/task/MongoLeaseLockTest.java`, `application/BackfillRunnerTest.java`, `application/CandleImportCommandServiceTest.java`, `api/InstrumentAdminControllerTest.java` (thêm ca)

**Interfaces:**
- Produces:
  - `interface LeaseLock { boolean tryAcquire(String key, String owner, Duration ttl); boolean renew(String key, String owner, Duration ttl); void release(String key, String owner); }` — collection `locks` `{_id, owner, until}`.
  - `InstrumentRepositoryCustom.claimBackfill(String owner, Instant now, Duration lease): Optional<InstrumentEntity>` — `active && status ∈ {NEW, BACKFILLING} && (lease null || lease.until < now)` → đặt `status=BACKFILLING`, `lease`.
  - `BackfillRunner`: `@Scheduled(fixedDelay = 30s)` claim tối đa `maxConcurrentInstruments` coin; mỗi coin chạy pha theo `backfill.phase`, gia hạn lease mỗi 30 s, lease 2 phút. Pha MONTHLY bỏ tháng mà `countByDay` cộng lại đủ (`n + gaps == 96 × số ngày từ max(historyStart, đầu tháng)`). Ngày có dòng CSV bị bỏ → đưa vào danh sách tải lại qua API ở pha API_TAIL. Lỗi pha tăng `attempts`; 5 lần → `ERROR` + `lastError` (+ `lastErrorDetail` tên file). Xong → `READY`, `lastClosedOpenTime`. `requestStart(InstrumentId)` để sync đánh thức sớm.
  - `CandleSyncCommandService.resync(InstrumentId id, LocalDate from, String actor)` — `POST /v1/admin/instruments/{id}/resync?from=YYYY-MM-DD` (`Permissions.OPERATE`): đặt `status=BACKFILLING`, `phase=ARCHIVE_MONTHLY`, `resyncFrom=from`, `attempts=0`, ghi đè bằng `WriteMode.OVERWRITE`; audit. Quyết định 2026-12-05 (spec §10.2): `from` bắt buộc `yyyy-MM-dd`, thiếu/sai/tương lai → 400 field `from`; coin inactive hoặc `BACKFILLING` → `ConflictException` 409, không enqueue; `READY`/`ERROR`/`NEW` → 202 `ACCEPTED`, response `ApiResponse<InstrumentResponse>`; `from` < `historyStart` thì cắt về `historyStart`. Audit action `INSTRUMENT_RESYNC` (quyết định 2026-12-05). Test: `InstrumentAdminControllerTest#validatesResyncFromAndInstrumentState`.
  - `CandleImportCommandService.importCsv(InstrumentId id, InputStream csv, String actor): UpsertSummary` — `POST /v1/admin/candles/import-csv` (`ADMIN`, multipart `file`, `instrumentId`), controller nhận `MultipartFile`, kiểm tra file thiếu trước khi đọc và chỉ chuyển nội dung vào command; CSV `time,open,high,low,close,volume` (cột `time` là epoch milliseconds UTC, chấp nhận thêm ISO-8601 có `Z`; mốc phải chia hết 15 phút; quyết định 2026-12-04, spec §10.2), ghi với `CandleOrigin.IMPORT` (giá trị mới thêm vào enum; ngày trộn nguồn có `src = MIXED`) và `WriteMode.OVERWRITE`; dòng sai → 400 `CSV_INVALID` kèm `data.errors[].field = "row[N]"` (N từ 1, tính cả dòng tiêu đề nếu có) và không ghi dòng nào. Quyết định 2026-12-05: thiếu part `file` → 400 `COMMON_400` field `file`; file rỗng → 400 `CSV_INVALID` field `file`; không phải CSV → 400 `CSV_INVALID` field `row[1]`, không dựa vào `Content-Type`; thành công 200. Test: `CandleImportControllerTest#rejectsMissingEmptyAndNonCsvFile`.

- [ ] **Step 1: Test lease** (Testcontainers): owner khác không lấy được khi còn hạn; hết hạn thì lấy được; `renew` sai owner → `false`; `release` chỉ xoá của mình.
- [ ] **Step 2: Test backfill** (WireMock cho kho + REST, Clock giả)

```java
@Test void fullBackfillGoesMonthlyDailyApiTailThenReady() { }
@Test void skipsMonthsAlreadyComplete() { }
@Test void resumesAfterLeaseExpiryWithoutRedownloadingCompleteMonths() { }
@Test void checksumFailureFiveTimesMarksErrorWithFileName() { }
@Test void rejectedCsvRowsDayRefetchedViaApi() { }
@Test void atMostTwoInstrumentsInParallel() { }
@Test void backfillTwiceGivesIdenticalDb() { }
@Test void monthStartingBeforeOnboardDateNotTreatedAsMissing() { }
```

- [ ] **Step 3: Test resync và import** — resync 403 với VIEWER, 2xx với OPERATOR; resync ghi đè ngày `ARCHIVE`; import CSV dòng 3 sai → 400 có `data.errors[0].field == "row[3]"`.
- [ ] **Step 4:** FAIL → cài đặt → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(marketdata): lease-based backfill runner, resync and csv import"`

### Task 9: `Resampler`, `SeriesCache`, kiểm tra dữ liệu

**Package:** `modules.marketdata.domain.series`, `modules.marketdata.application`.

**Files:**
- Create: `domain/model/SeriesKey.java`, `domain/series/{Resampler,ResampledCandle,SeriesCache,SeriesQualityChecker,SeriesQualityReport}.java`
- Modify: `application/CandleQueryService.java` (`loadSeries`)
- Test: `domain/series/ResamplerTest.java`, `SeriesCacheTest.java`, `SeriesQualityCheckerTest.java`

**Interfaces:**
- Produces:
  - `record SeriesKey(InstrumentId instrument, Timeframe timeframe)`.
  - `record ResampledCandle(Instant openTime, double open, double high, double low, double close, double volume, double quoteVolume, boolean incomplete)`.
  - `Resampler.resample(List<Candle> m15, Set<Instant> confirmedGaps, Timeframe tf): List<ResampledCandle>` — căn mốc UTC; danh sách M15 giữ `null` ở slot thiếu; số M15 thiếu được phép = `floor(slotsPerBar/16)` (H1 0, H4 1, D1 6) và chỉ khi nến thiếu nằm trong `confirmedGaps`; open = M15 đầu có dữ liệu, close = M15 cuối có dữ liệu; vượt → `incomplete = true`; bar chưa đủ thời gian (đang chạy) không trả về.
  - `SeriesCache` (thuần Java, không Caffeine trong domain): `Series get(SeriesKey key)`; `void appendClosed(InstrumentId id, List<Candle> m15)`; `void invalidate(InstrumentId id)`; giữ tối đa `N` nến mỗi khung (mặc định M15 20 000, khung lớn dựng lại từ M15). `record Series(Timeframe tf, long[] openTimes, double[] open, double[] high, double[] low, double[] close, double[] volume, boolean[] incomplete)`.
  - `CandleQueryService.loadSeries(SeriesKey key, Instant from, Instant to): Series` — đọc qua cache, thiếu thì nạp Mongo.
  - `SeriesQualityChecker.check(List<Candle> m15, Set<Instant> confirmedGaps): SeriesQualityReport` — lỗi nghiêm trọng: high/low sai, giá ≤ 0, tỷ lệ thiếu (trừ `confirmedGaps`) > 0.5%; cảnh báo: nhảy > 50%. `SeriesQualityReport(boolean blocking, List<SeriesIssue> issues)` với `SeriesIssue(LocalDate day, String code, String detail)`.
  - `CandleSyncCommandService` và luồng WS gọi `SeriesCache.appendClosed` sau khi ghi (§10.7 bước 5).

- [ ] **Step 1: Test resample** (dữ liệu tính tay)

```java
@Test void h1FromFourM15() { }
@Test void h1WithOneConfirmedGapIsIncomplete() { }
@Test void h4WithOneConfirmedGapIsBuilt() { }
@Test void h4WithOneUnconfirmedGapIsIncomplete() { }
@Test void d1AllowsSixConfirmedGaps_sevenIsIncomplete() { }
@Test void openAndCloseTakenFromFirstAndLastPresentM15() { }
@Test void runningBarNotReturned() { }
```

- [ ] **Step 2: Test cache và checker** — append nối đúng thứ tự, không trùng; vượt `N` bỏ phần cũ; invalidate nạp lại; checker báo ngày và mã.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(marketdata): resampler, series cache and quality checker"`

### Task 10: Websocket realtime và `candles_live`

**Package:** `modules.marketdata.domain.model` (port), `integrations.binance`, `modules.marketdata.application`, `modules.marketdata.api`.

**Files:**
- Create: `domain/model/{LiveCandleStream,LiveCandle,LiveCandleListener}.java`
- Create: `integrations/binance/BinanceKlineStreamClient.java` (implements `LiveCandleStream`, `java.net.http.WebSocket`)
- Create: `application/LiveCandleCommandService.java` (implements `LiveCandleListener`), `application/LiveStreamRunner.java` (giữ lease `binance-ws`, `SmartLifecycle` để nhả khi shutdown)
- Create: `infrastructure/persistence/{CandleLiveEntity,CandleLiveRepository}.java`
- Create: `application/LiveCandleQueryService.java`; Modify: `api/InstrumentController.java`
- Create: `infrastructure/config/LiveStreamHealthIndicator.java`
- Test: `integrations/binance/BinanceKlineStreamClientTest.java` (server WS giả: `jdk.httpserver` không hỗ trợ WS → dùng `org.java-websocket:Java-WebSocket` scope test), `application/LiveCandleCommandServiceTest.java`, `application/LiveStreamRunnerTest.java`, `api/InstrumentControllerTest.java` (thêm ca)

**Interfaces:**
- Produces:
  - `record LiveCandle(InstrumentId instrument, Instant openTime, double open, double high, double low, double close, double volume, double quoteVolume, boolean closed, Instant eventTime)`.
  - `interface LiveCandleListener { void onCandle(LiveCandle candle); void onDisconnected(Instant at); void onConnected(Instant at); }`.
  - `interface LiveCandleStream { void start(Set<String> symbols, LiveCandleListener listener); void subscribe(Set<String> symbols); void unsubscribe(Set<String> symbols); void stop(); }`.
  - `BinanceKlineStreamClient`: URL `ws.url`, stream `<symbol lowercase>@kline_15m`; tách kết nối theo `maxStreamsPerConnection`; gộp SUBSCRIBE/UNSUBSCRIBE, tối đa 5 message/giây mỗi kết nối *(kiểm lại giới hạn trong tài liệu Binance khi code)*; trả lời ping; nối lại chờ 1,2,4…60 s; mở kết nối mới sau `reconnectBeforeHours` rồi mới đóng kết nối cũ.
  - `LiveCandleCommandService.onCandle`: `closed=false` → giữ bản mới nhất trong `ConcurrentHashMap`, bỏ nếu `eventTime` cũ hơn; `closed=true` → `CandleCommandService.upsert(…, CandleOrigin.WS, NORMAL)`, nâng `lastClosedOpenTime` (chỉ tăng), `SeriesCache.appendClosed`. `@Scheduled(fixedDelayString = "${trade-bot.binance.ws.flush-interval}")` → `bulkWrite` upsert các bản đã đổi vào `candles_live`. `remove(InstrumentId)` xoá document.
  - `LiveStreamRunner`: mỗi 10 s thử `LeaseLock.tryAcquire("binance-ws", podName, 30s)`; có lease → `start` với coin `active` và `status ∈ {READY, BACKFILLING}`, gia hạn mỗi 10 s; mất lease → `stop`. `stop()` của lifecycle → `release`.
  - `LiveCandleQueryService.get(InstrumentId): LiveCandleView` (`stale = updatedAt < now − staleAfter`); `list(List<InstrumentId>)`.
  - `GET /v1/instruments/{id}/live`, `GET /v1/instruments/live?ids=…` (`Permissions.READ` = VIEWER hoặc AI; đã chốt 2026-12-04 và đã sửa spec §10.14; `ids` phân cách bằng dấu phẩy; `ids` rỗng hoặc thiếu → 400 `COMMON_400` field `ids`; có ID không tồn tại → 404 `INSTRUMENT_NOT_FOUND` cho cả request; coin chưa có `candles_live` vẫn trả với `stale=true`, không giá; quyết định 2026-12-05).
  - `LiveStreamHealthIndicator`: mất kết nối > 60 s → `Status("DEGRADED")` (khai báo `management.endpoint.health.status.order` thêm `DEGRADED`, map HTTP 200 để không làm pod bị kill).
  - Metrics: `tradebot_ws_connections`, `tradebot_ws_streams`, `tradebot_ws_reconnects_total`, `tradebot_ws_lag_seconds` (`now − eventTime`), `tradebot_live_stale_instruments`.

- [ ] **Step 1: Test client** (server WS giả)

```java
@Test void subscribesKlineStreamsForSymbols() { }
@Test void splitsConnectionsAboveMaxStreams() { }
@Test void reconnectsWithBackoffAfterDrop() { }
@Test void rotatesConnectionBefore24hWithoutGap() { /* Clock giả: mở kết nối 2, nhận message trên kết nối 2 trước khi đóng kết nối 1 */ }
@Test void answersPing() { }
```

- [ ] **Step 2: Test service**

```java
@Test void runningCandleOnlyGoesToLive_neverToM15() { }
@Test void closedCandleWritesM15SlotOnce_evenIfReceivedTwice() { }
@Test void olderEventTimeIgnored() { }
@Test void flushWritesOnlyChangedInstruments() { }
@Test void closedCandleDoesNotOverwriteFullArchiveDay() { }
@Test void deactivatingInstrumentUnsubscribesAndDeletesLiveDoc() { }
```

- [ ] **Step 3: Test runner** — hai runner giả lập hai pod: chỉ một `start`; runner 1 dừng (release) → runner 2 nhận trong ≤ 10 s.
- [ ] **Step 4: Test API** — 401/403 (token không role)/200; `stale` đúng theo `updatedAt`.
- [ ] **Step 5:** FAIL → cài đặt → PASS.
- [ ] **Step 6: Commit** — `git commit -m "feat(marketdata): binance websocket stream, live candles and api"`

### Task 11: `tick` (Phase 0: chỉ sync)

**Package:** `modules.signal.application`, `modules.signal.api`.

**Files:**
- Create: `modules/signal/application/PipelineTickCommandService.java`
- Create: `modules/signal/api/PipelineInternalController.java`, `api/request/PipelineTickRequest.java`, `api/response/PipelineTickResponse.java`
- Test: `modules/signal/application/PipelineTickCommandServiceTest.java`, `modules/signal/api/PipelineInternalControllerTest.java`

**Interfaces:**
- Consumes: `CandleSyncCommandService.sync`.
- Produces: `POST /v1/internal/pipeline/tick` (`Permissions.SERVICE`) body `{ source, setups: [String] }` → 200 `{ asOf, sync: CandleSyncResponse, scan: null }`. Deadline 90 s (`trade-bot.tick.requestTimeout`). Lỗi 503 của sync đi thẳng ra (job-service retry theo `retryOnStatusCodes: [503]`). `setups` nhận nhưng Phase 0 bỏ qua (Phase 1 dùng). Header `Idempotency-Key`, `X-Job-Run-Id` ghi vào log MDC.

- [ ] **Step 1: Test** — service gọi sync đúng source; 503 lan ra; controller 401, 403 với `ADMIN` và `AI` (tick chỉ cho SERVICE), 200 với SERVICE; chạy tick hai lần liên tiếp DB không đổi lần hai.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(signal): pipeline tick endpoint running candle sync"`

### Task 12: Metrics, health, E2E

**Files:**
- Create: `modules/marketdata/infrastructure/config/MarketDataMetrics.java` (gauge số coin theo `syncState.status`, tiến độ backfill; counter weight dùng, 429, 418; timer sync)
- Modify: `application.yml` (`management.server.port: 8081`, probes startup/readiness/liveness tách riêng, health group `readiness` gồm `mongo`)
- Create: `src/test/java/com/lamld/tradebotmcrs/e2e/MarketDataE2ETest.java` (`@SpringBootTest(webEnvironment=RANDOM_PORT)`, Testcontainers Mongo 7, WireMock cho REST + kho, server WS giả, JWT giả bằng `JwtDecoder` mock của test)

- [ ] **Step 1: E2E kịch bản**
  1. ADMIN `POST /v1/admin/instruments` BTCUSDT (exchangeInfo giả) → 201, `NEW`.
  2. SERVICE `POST /v1/internal/pipeline/tick` → 200, BTCUSDT `BACKFILL_STARTED`.
  3. Chờ `BackfillRunner` (kho giả 2 tháng + API tail) → `GET /v1/instruments/BINANCE_UM:BTCUSDT` `READY`.
  4. Tick lần nữa → `OK`, `inserted ≥ 1`; tick lặp → `inserted 0`, `rev` không đổi.
  5. WireMock trả 418 → tick 503 `TRADE_BOT_DEPENDENCY_UNAVAILABLE`.
  6. Server WS gửi nến đang chạy → `GET …/live` có giá; gửi nến đóng → slot có trong `candles_m15`.
  7. `/actuator/health` cổng 8081 `UP`; `/actuator/prometheus` có `tradebot_instrument_sync_error`.
- [ ] **Step 2:** `mvn -B verify` → PASS toàn bộ.
- [ ] **Step 3: Commit** — `git commit -m "test(marketdata): end-to-end phase 0 flow"`

### Task 13: Triển khai dev và chạy thật

- [ ] Seed job `tradebot-tick` (`2026-12-04-tradebot-job-service.md` Task 1) với `TRADEBOT_SETUPS` tạm là một mã giả (Phase 0 bỏ qua `setups`; seed bắt buộc danh sách khác rỗng).
- [ ] Thêm 3 coin qua API admin; theo dõi backfill tới `READY`; kiểm `tradebot_binance_weight_used` < 1200/phút.
- [ ] Sau 1 giờ: mỗi coin có 4 nến mới, không trùng; `candles_live` cập nhật mỗi 5 s; xoá pod → pod mới giữ websocket trong ≤ 40 s, tick tải bù nến lỡ.

## Checklist review (mục 12 `be-code-structure-rules.md`)

| Mục | Kết quả trong plan |
|---|---|
| Core lib | pom chỉ parent + core (migration Task 1); `ApiResponse`/`PageResponse`, exception core; `TradeBotErrorCode` (Task 1) |
| Cấu trúc | Lớp đúng bảng 2.2 (từng Task ghi package); domain không import Spring/Mongo/HTTP; `integrations` chỉ được module gọi qua port; mỗi package ≤ 10 lớp (`domain/model` của marketdata đã 9 lớp + 3 lớp live → tách `domain/model/live/` nếu vượt); không lớp chỉ chuyển tiếp |
| Đặt tên | `…CommandService`/`…QueryService`/`…Runner`/`…Provider`/`…Detector`/`…Policy`; `get` ném 404, `find` trả `Optional` |
| Kích thước | Phương thức ≤ 40 dòng (tách bước sync thành phương thức riêng); lớp ≤ 400 dòng; ≤ 4 tham số (dùng record command); ≤ 7 dependency (`CandleSyncCommandService` có provider, command, query, instrument repo, refresher, backfill, cache → 7, không thêm) |
| Dễ đọc | enum cho trạng thái, record cho DTO/kết quả; không ternary lồng; không catch→null; comment ghi lý do (503, archive protect); mapping viết tay entity↔domain↔response |
| Thư viện thứ ba | `java.net.http` chỉ ở `integrations` (ArchUnit Task 1); `Java-WebSocket` chỉ scope test |
| Spring | Constructor injection; `@ConfigurationProperties` (Task 3); `Instant` + `Clock`; `JsonCodec` của core thay `ObjectMapper`; không try/catch ở controller; unit + integration test |

## Self-Review

- §7.1 → Task 1, 6. §7.2 → Task 2 (version, `n`, `rev`). §7.2b, §10.14 → Task 10. §10.1, 10.6, 10.8 → Task 5, 8, 2. §10.2 → Task 6, 8. §10.3 → Task 7, 11. §10.4, 10.9 → Task 3, 4. §10.5 → Task 7. §10.7 → Task 7. §10.10 → Task 9. §10.11 → Task 9. §10.12 → Task 11 + plan job-service. §16 → Task 3, 12.
- Quyết định trong plan: `audit_log` đặt ở `common/audit`; thêm `CandleOrigin.IMPORT`; không hạ cấp coin đang chạy chỉ vì exchangeInfo thiếu symbol (đã ghi vào spec §7.1); resync yêu cầu `OPERATE` (role OPERATOR; role ADMIN được thừa kế qua composite); `DEGRADED` trả HTTP 200.

## Sửa plan khác (làm cùng plan này)

- `2026-12-04-trade-bot-mcrs-migration.md`: bỏ quyết định "bỏ hẳn `modules/marketdata`"; giữ `archunit-junit5` (spec §17 bắt buộc ArchUnit); `spring-boot-starter-websocket` giữ cho STOMP (Phase 3/5), websocket Binance dùng JDK.
- `2026-12-02-tradebot-p1-foundation-candle-sync.md`, `2026-12-02-tradebot-p1-e2e-test-cases.md`: thêm dòng đầu "Đã thay bằng `2026-12-04-tradebot-p0-marketdata.md`".
