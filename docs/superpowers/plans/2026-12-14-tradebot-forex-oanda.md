# Trade Bot nguồn dữ liệu forex OANDA (đợt 2) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Thêm nguồn `OANDA` để kéo nến M15 forex về cùng cách với coin Binance (đồng bộ, chart, backtest), không cần tài khoản OANDA để viết và test code.

**Architecture:** `MarketSource.OANDA` + adapter `integrations/oanda` cài port `MarketDataProvider` sẵn có; một registry chọn provider theo nguồn thay cho một bean duy nhất; một `TradingCalendar` thuần (domain) cho biết ô M15 nào thị trường mở, dùng cho gap, chất lượng chuỗi và "dữ liệu cũ". Cách lưu 96 ô/ngày UTC và cơ chế `confirmedGaps` giữ nguyên.

**Tech Stack:** Java 21 + Spring Boot, Mongo, JUnit 5 + Mockito, WireMock, ArchUnit (BE); Angular 21 signals, Vitest, Playwright (FE).

**Spec:** `docs/superpowers/specs/2026-12-14-tradebot-forex-oanda-design.md`. Quy tắc đã đọc: `docs/standards/rules/be-code-structure-rules.md`, `services/trade-bot-mcrs/AGENTS.md`, `web/dev-tool-web/AGENTS.md`.

**Nhánh:** chưa chốt. `AGENTS.md` yêu cầu hỏi trước khi tạo nhánh; đợt 1 người dùng cho làm thẳng `master`, đợt 2 chưa nói. Hỏi lại trước Task 1.

## Global Constraints

- Chỉ khung M15 lưu trữ; H1/H4/D1 resample từ M15 canh theo UTC (spec: "Quyết định của tôi" 2).
- Chỉ giá mid, không lưu bid/ask hay spread từng nến (spec: "Quyết định của tôi" 1). `volume` = số tick OANDA, `quoteVolume = 0`.
- `OANDA_ENABLED=false` mặc định; khi tắt không tạo bean adapter, mọi yêu cầu tới nguồn OANDA trả lỗi rõ (`MARKET_SOURCE_DISABLED`, 409), nguồn Binance không bị ảnh hưởng.
- Token và account id lấy từ Secret K8s `trade-bot-mcrs-secret` (`OANDA_API_TOKEN`, `OANDA_ACCOUNT_ID`); không đặt trong repo, không log, không trả ra API.
- Không chèn nến phẳng/giả để lấp cuối tuần hay khi OANDA lỗi (No-Fallback).
- Không có live stream cho OANDA; bỏ qua instrument OANDA ở luồng live với log `LIVE_STREAM_SKIPPED source=OANDA`.
- Lịch forex: mở Chủ nhật 17:00 đến Thứ Sáu 17:00 giờ `America/New_York`. Ngày lễ không đưa vào lịch.
- Quy tắc BE: method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số, ≤ 7 dependency; comment tiếng Việt có dấu; log tiếng Anh `EVENT key=value`; UTF-8 không BOM; không `ObjectMapper` trong `modules/`; mapping viết tay; `mvn test` pass 100%. Quy tắc FE: `app-*`, signals, `@if`/`@for`, token `var(--app-*)`, i18n đủ `vi` và `en`, unit test + Playwright e2e.
- Trailer commit mọi commit theo quy ước của phiên làm việc.

## Review Focus

Các tình huống spec ngầm đòi hỏi nhưng dễ bị bỏ sót, theo mức dễ gây hại. Mỗi dòng có test trong task ghi ở cuối dòng.

1. Coin Binance không đổi hành vi: lịch 24/7 cho đúng 96 ô mở mỗi ngày, ngày thiếu/chưa đủ, stale và chất lượng chuỗi giống hệt cũ. → Task 1 (`AlwaysOpenCalendar`), Task 2 (hồi quy), Task 4.
2. Chuyển giờ mùa hè/đông: Chủ nhật 17:00 New York là 21:00 UTC (hè) hoặc 22:00 UTC (đông); tuần đổi giờ (8/3/2026 và 1/11/2026) không lệch một giờ. → Task 1.
3. Ngày lễ (25/12, 1/1): OANDA không trả nến trong giờ lịch báo mở thì ô đó thành `confirmedGaps` một lần rồi thôi, không bị gọi lại mỗi lần sync và không làm chuỗi bị chặn. → Task 2.
4. OANDA trả nến chưa đóng (`complete=false`), 401 (token sai/thiếu), 429, 5xx, JSON lạ: nến chưa đóng không bao giờ được lưu; lỗi dịch thành exception chuẩn, không retry vô hạn, token không xuất hiện trong log/exception. → Task 6.
5. Tắt OANDA sau khi đã có instrument OANDA trong DB: lượt đồng bộ định kỳ của Binance vẫn chạy bình thường, chỉ nguồn OANDA báo lỗi/được bỏ qua có log. → Task 4.

---

### Task 1: Lịch giờ giao dịch `TradingCalendar`

**Files (package `modules.marketdata.domain.calendar`, thuần Java, không Spring):**
- Create: `TradingCalendar.java`, `AlwaysOpenCalendar.java`, `ForexWeekCalendar.java`, `TradingCalendars.java`
- Modify: `modules/marketdata/domain/type/MarketSource.java` (thêm hằng `OANDA`, method `boolean supportsArchive()`, `boolean supportsLiveStream()`; Binance: cả hai true; OANDA: cả hai false)
- Test: `src/test/java/.../modules/marketdata/domain/calendar/{AlwaysOpenCalendarTest,ForexWeekCalendarTest,TradingCalendarsTest}.java`, `.../domain/type/MarketSourceTest.java`

**Interfaces:**
- Produces:
  - `interface TradingCalendar { boolean isOpen(Instant slotOpenTime); default int countOpenSlots(Instant firstInclusive, Instant lastInclusive); default Instant latestOpenSlotAtOrBefore(Instant time); }` — `slotOpenTime` luôn là mốc M15; `countOpenSlots` đếm ô mở trong đoạn (0 nếu `first > last`); `latestOpenSlotAtOrBefore` trả mở-ô M15 mở gần nhất, ném `IllegalStateException` nếu không có ô mở trong 8 ngày lùi lại.
  - `AlwaysOpenCalendar.INSTANCE`, `new ForexWeekCalendar()` (múi giờ `America/New_York`), `static TradingCalendar TradingCalendars.of(MarketSource)` (`BINANCE_UM` → `AlwaysOpenCalendar.INSTANCE`, `OANDA` → `ForexWeekCalendar`).

- [ ] **Step 1: Viết test thất bại.** `ForexWeekCalendarTest`: Thứ Sáu 16:45 NY mở, 17:00 NY đóng; Thứ Bảy đóng cả ngày; Chủ nhật 16:45 NY đóng, 17:00 NY mở; mùa hè Chủ nhật 21:00 UTC mở và 20:45 UTC đóng; mùa đông Chủ nhật 22:00 UTC mở và 21:45 UTC đóng; tuần có chuyển giờ (Chủ nhật 8/3/2026 và 1/11/2026) mở đúng 17:00 NY; `countOpenSlots(Sun 17:00 NY, Fri 16:45 NY) == 480`; `latestOpenSlotAtOrBefore(Thứ Bảy 12:00 NY)` = Thứ Sáu 16:45 NY. `AlwaysOpenCalendarTest`: mọi ô mở, `countOpenSlots` một ngày UTC = 96. `TradingCalendarsTest`: ánh xạ nguồn → lịch. `MarketSourceTest`: `parse("OANDA")`, `supportsArchive`, `supportsLiveStream`.
- [ ] **Step 2: Chạy `mvn -q test -Dtest='AlwaysOpenCalendarTest,ForexWeekCalendarTest,TradingCalendarsTest,MarketSourceTest'`.** Expected: FAIL biên dịch (class chưa có).
- [ ] **Step 3: Cài đặt** các class trên. `ForexWeekCalendar.isOpen`: đổi sang `ZonedDateTime` NY, đóng khi (Thứ Sáu và giờ ≥ 17:00) hoặc Thứ Bảy hoặc (Chủ nhật và giờ < 17:00). Comment tiếng Việt nói rõ ô mở trước 17:00 thứ Sáu là ô cuối của tuần.
- [ ] **Step 4: Chạy lại cùng lệnh.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(marketdata): thêm TradingCalendar và nguồn OANDA trong MarketSource`.

### Task 2: Gap, chất lượng chuỗi và backfill nhận biết lịch

**Files (package `modules.marketdata.domain.series`, `modules.marketdata.application`):**
- Modify: `domain/series/GapDetector.java`, `domain/series/SeriesQualityChecker.java`, `application/BackfillProcessor.java`, `application/CandleGapRepairService.java`, `application/CandleQueryService.java` (chỉ chỗ gọi `SeriesQualityChecker`)
- Create: `domain/series/RepairWindow.java` (record `RepairWindow(LocalDate today, int days, LocalDate historyStartDay)` để giữ ≤ 4 tham số)
- Test: cập nhật `GapDetectorTest`, `SeriesQualityCheckerTest`, `BackfillProcessorTest`, `CandleGapRepairServiceTest`; thêm ca forex

**Interfaces:**
- Consumes: `TradingCalendar`, `TradingCalendars.of(MarketSource)` (Task 1).
- Produces: `GapDetector.findRepairDays(Map<LocalDate, DayBucket> buckets, RepairWindow window, TradingCalendar calendar): List<LocalDate>` — một ngày cần sửa khi có ô **mở** chưa có nến và chưa trong `confirmedGaps`; ngày không có ô mở nào (Thứ Bảy) không bao giờ cần sửa. `SeriesQualityChecker.check(List<Candle>, Set<Instant>, Instant historyStart, TradingCalendar)`: ô đóng không tính vào `expectedSlots` và không tính là thiếu; bản 2-3 tham số cũ giữ lại và dùng `AlwaysOpenCalendar.INSTANCE` để các test và caller khác không đổi.

- [ ] **Step 1: Viết test thất bại.** `GapDetectorTest`: (a) lịch 24/7, ngày 95 ô + 0 gap → cần sửa, 96 ô → không (hồi quy Review Focus 1); (b) lịch forex, Thứ Bảy trống → không cần sửa; (c) Thứ Sáu có ô 16:45 NY trống → cần sửa; (d) ô mở trống nằm trong `confirmedGaps` → không cần sửa (ngày lễ, Review Focus 3). `SeriesQualityCheckerTest`: chuỗi forex qua cuối tuần không có nến Thứ Bảy → không bị chặn bởi `UNCONFIRMED_GAP_RATE`; cùng chuỗi với lịch 24/7 → bị chặn. `BackfillProcessorTest`: `expectedSlots` ngày Thứ Sáu forex nhỏ hơn 96, ngày Thứ Bảy bằng 0; `CandleGapRepairServiceTest`: ô mở không có nến sau lần sửa được xác nhận một lần và lần `repair` kế tiếp không gọi provider cho ngày đó (Review Focus 3).
- [ ] **Step 2: Chạy** `mvn -q test -Dtest='GapDetectorTest,SeriesQualityCheckerTest,BackfillProcessorTest,CandleGapRepairServiceTest'`. Expected: FAIL.
- [ ] **Step 3: Cài đặt** theo Interfaces. `BackfillProcessor.expectedSlots` thêm tham số lịch (đếm ô mở bằng `calendar.countOpenSlots`); lịch lấy bằng `TradingCalendars.of(instrument.id().source())`. `CandleGapRepairService.repair` truyền `RepairWindow` và lịch vào `GapDetector`.
- [ ] **Step 4: Chạy** lệnh Step 2 rồi `mvn -q test -Dtest='*Series*,*Gap*,*Backfill*,CandleQueryServiceTest'`. Expected: PASS, không test coin cũ nào phải sửa kỳ vọng.
- [ ] **Step 5: Commit** `feat(marketdata): gap và chất lượng chuỗi theo lịch giao dịch`.

### Task 3: Dữ liệu instrument cho forex

**Files (package `modules.marketdata.domain.type`, `domain.model`, `infrastructure.persistence`):**
- Modify: `domain/type/AssetClass.java` (thêm `FOREX`), `domain/type/ContractType.java` (thêm `SPOT_FX`), `domain/model/Instrument.java` (`Instrument.create(InstrumentId, ExchangeInfo, boolean, Instant)` chọn `assetClass`/`contract` theo `id.source()`: Binance → `CRYPTO`/`PERP_USDT`, OANDA → `FOREX`/`SPOT_FX`)
- Test: `InstrumentTest`, `InstrumentEntityTest` (khứ hồi lưu/đọc với OANDA)

**Interfaces:** Produces `Instrument.create` như trên (chữ ký không đổi, hành vi Binance không đổi).

- [ ] **Step 1: Viết test thất bại**: `Instrument.create` với `OANDA:EUR_USD` cho `FOREX`/`SPOT_FX`; Binance vẫn `CRYPTO`/`PERP_USDT`; entity khứ hồi giữ nguyên hai trường.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest='InstrumentTest,InstrumentEntityTest'`. Expected: FAIL.
- [ ] **Step 3: Cài đặt.** Kiểm tra `grep -rn "PERP_USDT\|CRYPTO"` trong `src/main` để chắc không còn chỗ nào giả định cứng.
- [ ] **Step 4: Chạy lại.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(marketdata): AssetClass FOREX và ContractType SPOT_FX`.

### Task 4: Registry provider theo nguồn (giữ nguyên hành vi Binance)

**Files:**
- Create: `modules/marketdata/application/MarketDataProviderRegistry.java` (`@Service`, inject `List<MarketDataProvider>`; `MarketDataProvider get(MarketSource)` ném `ConflictException(TradeBotErrorCode.MARKET_SOURCE_DISABLED, ...)` nếu chưa bật; `boolean isEnabled(MarketSource)`; `List<MarketSource> findEnabledSources()`)
- Modify: `modules/marketdata/domain/model/exchange/MarketDataProvider.java` (thêm `MarketSource source()`), `integrations/binance/BinanceKlineProvider.java` (`source()` trả `BINANCE_UM`), `common/error/TradeBotErrorCode.java` (`MARKET_SOURCE_DISABLED("MARKET_SOURCE_DISABLED", "Market source is not enabled", 409)`)
- Modify (đổi inject `MarketDataProvider` → registry, chọn theo `instrument.id().source()` hoặc `command.source()`): `CandleIncrementalSyncService`, `CandleGapRepairService`, `BackfillProcessor`, `InstrumentCommandService`, `CandleSyncCommandService`, `SymbolQueryService`, `ExchangeInfoRefresher`, `infrastructure/config/MarketDataMetrics` (gauge `tradebot_binance_*` lấy `registry.get(BINANCE_UM).metrics()`)
- Test: `MarketDataProviderRegistryTest`; cập nhật test của các service trên để dựng registry; `ControllerSecurityTest` thêm `@MockitoBean MarketDataProviderRegistry` nếu cần

**Interfaces:** Produces `MarketDataProviderRegistry.get(MarketSource): MarketDataProvider`, `isEnabled(MarketSource): boolean`, `findEnabledSources(): List<MarketSource>`.

- [ ] **Step 1: Viết test thất bại**: `get(BINANCE_UM)` trả provider Binance; `get(OANDA)` khi không có bean OANDA ném `ConflictException` mã `MARKET_SOURCE_DISABLED`; `findEnabledSources` chỉ gồm nguồn có bean; hai provider cùng một nguồn → lỗi khởi tạo rõ ràng. Hồi quy (Review Focus 5): lượt đồng bộ định kỳ chạy qua danh sách nguồn bật chỉ gồm Binance không gọi OANDA; instrument OANDA trong DB khi OANDA tắt bị bỏ qua có log `SYNC_SKIPPED source=OANDA reason=disabled` và không làm hỏng lượt Binance.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=MarketDataProviderRegistryTest`. Expected: FAIL.
- [ ] **Step 3: Cài đặt** registry và thêm `source()`. Bỏ kiểm tra cứng `command.source() != BINANCE_UM` trong `CandleSyncCommandService.validateCommand`, thay bằng `registry.get(command.source())`. Tìm nơi lên lịch/đồng bộ định kỳ (`grep -rn "CandleSyncCommandService\|ReadySync" src/main`) và cho lặp qua `findEnabledSources()` thay vì giả định một nguồn.
- [ ] **Step 4: Chạy toàn bộ** `mvn -q test` ở module trade-bot-mcrs. Expected: PASS, 0 lỗi (số test cũ không giảm).
- [ ] **Step 5: Commit** `refactor(marketdata): chọn provider theo nguồn qua registry`.

### Task 5: Hành vi theo nguồn: thêm instrument, danh sách mã, refresher, nguồn không có archive

**Files (package `modules.marketdata.application`, `api`):**
- Modify: `InstrumentCommandService.create` (thông báo lỗi trung lập "exchange metadata", bỏ nhánh archive Binance khi `!source.supportsArchive()` → `NotFoundException(SYMBOL_NOT_FOUND)`), `SymbolQueryService.findAvailable` (đã nhận `source`, dùng `registry.get(source)`), `ExchangeInfoRefresher.refresh` (lặp qua `findEnabledSources()`), `BackfillProcessor.process` (bỏ qua hai pha archive khi `!source.supportsArchive()`, `monthsTotal = 0`, vào thẳng `API_TAIL`)
- Test: `InstrumentCommandServiceTest`, `SymbolQueryServiceTest`, `ExchangeInfoRefresherTest`, `BackfillProcessorTest`, `InstrumentAdminControllerTest`

**Interfaces:** Consumes `MarketDataProviderRegistry`, `MarketSource.supportsArchive()`.

- [ ] **Step 1: Viết test thất bại**: tạo `OANDA:EUR_USD` khi provider OANDA trả mã đó → instrument `FOREX`, `historyStart = onboardDate`; mã không có trong danh sách OANDA → `SYMBOL_NOT_FOUND`, không đụng archive Binance; `symbols?source=OANDA` trả mã OANDA và loại mã đã thêm; khi OANDA tắt → 409 `MARKET_SOURCE_DISABLED` (kèm 401/403/200 ở controller); backfill instrument OANDA không gọi `CandleArchiveSource`; `ExchangeInfoRefresher` cập nhật cả instrument OANDA.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest='InstrumentCommandServiceTest,SymbolQueryServiceTest,ExchangeInfoRefresherTest,BackfillProcessorTest,InstrumentAdminControllerTest'`. Expected: FAIL.
- [ ] **Step 3: Cài đặt** theo danh sách trên.
- [ ] **Step 4: Chạy lại cùng lệnh.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(marketdata): thêm instrument và danh sách mã theo nguồn`.

### Task 6: Adapter OANDA

**Files (package `integrations.oanda`, theo mẫu `integrations/binance`):**
- Create: `OandaProperties.java` (`@ConfigurationProperties("oanda")`: `enabled`, `restBaseUrl`, `accountId`, `apiToken`, `historyStart`, retry), `OandaConfiguration.java` (`@ConditionalOnProperty(name="oanda.enabled", havingValue="true")`, bean HTTP client), `OandaMarketDataProvider.java` (implements `MarketDataProvider`, `source()` = `OANDA`), `OandaCandleMapper.java` (JSON → `Candle`, viết tay)
- Create: `src/test/resources/oanda/{candles-ok.json,candles-incomplete.json,instruments.json}` (ghi sẵn theo tài liệu OANDA v20)
- Test: `src/test/java/.../integrations/oanda/{OandaMarketDataProviderTest,OandaCandleMapperTest,OandaPropertiesTest}.java`; `ArchitectureRulesTest` phải vẫn pass

**Interfaces:** Consumes `MarketDataProvider` (`getServerTime`, `findM15Candles(CandleQuery)`, `findExchangeSymbols`). Gọi `GET {restBaseUrl}/v3/instruments/{symbol}/candles?granularity=M15&price=M&from=<RFC3339>&count=<limit>` (header `Authorization: Bearer <token>`) và `GET {restBaseUrl}/v3/accounts/{accountId}/instruments`. `CandleQuery.limit` tối đa 1000 nên không cần phân trang. `getServerTime()` trả giờ hệ thống từ `Clock` (OANDA không có endpoint giờ cần dùng).

- [ ] **Step 1: Viết test thất bại** bằng WireMock: nến `complete=true` ánh xạ đúng OHLC mid + `volume`, `quoteVolume=0`; nến `complete=false` bị bỏ (Review Focus 4); 401 → `ExternalServiceException` mã dành cho lỗi xác thực, không retry; 429 → `EXTERNAL_RATE_LIMITED`; 5xx → `EXTERNAL_SERVICE_FAILED` sau số retry cấu hình; JSON thiếu trường → lỗi chuẩn, không trả `null`; `findExchangeSymbols` ánh xạ `pipLocation`/`minimumTradeSize` sang `tickSize`/`stepSize`, `perpetual = true`, `status` trading, `onboardDate = properties.historyStart()`; token không xuất hiện trong thông điệp exception hay log (kiểm bằng appender test); `oanda.enabled=false` → không có bean.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest='Oanda*'`. Expected: FAIL.
- [ ] **Step 3: Cài đặt** theo mẫu Binance (cùng cách dựng HTTP client, dùng `JsonCodec`, dịch lỗi sang exception của mình, giữ `cause`).
- [ ] **Step 4: Chạy** `mvn -q test -Dtest='Oanda*,ArchitectureRulesTest'`. Expected: PASS.
- [ ] **Step 5: Commit** `feat(oanda): adapter nến M15 và danh sách mã OANDA`.

### Task 7: "Dữ liệu cũ" theo lịch và bỏ qua live stream

**Files:**
- Modify: `modules/signal/domain/scan/StaleDataPolicy.java` (`isStale(Instant lastClosedOpenTime, Instant now, Duration grace, TradingCalendar calendar)`; bản 3 tham số cũ giữ lại và dùng `AlwaysOpenCalendar.INSTANCE`), `modules/signal/application/SignalPairScanService.java` (truyền `TradingCalendars.of(instrumentId.source())`), `modules/marketdata/application/live/LiveStreamRunner.java` (lọc `source.supportsLiveStream()`, log `LIVE_STREAM_SKIPPED source=OANDA instrument=<id>`)
- Test: `StaleDataPolicyTest`, `SignalPairScanServiceTest`, `LiveStreamRunnerTest`

**Interfaces:** Consumes `TradingCalendar.latestOpenSlotAtOrBefore`. Khi ô của `now` đang đóng, mốc "bây giờ" dùng để so là cuối ô mở gần nhất (`latestOpenSlotAtOrBefore(now) + M15`).

- [ ] **Step 1: Viết test thất bại**: lịch 24/7 → kết quả y hệt bản cũ (hồi quy); forex, Thứ Bảy 12:00 NY, nến cuối là ô 16:45 thứ Sáu → không cũ; forex giữa tuần, nến cuối trễ 2 giờ → cũ; `LiveStreamRunner` không đăng ký instrument OANDA và ghi log bỏ qua.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest='StaleDataPolicyTest,SignalPairScanServiceTest,LiveStreamRunnerTest'`. Expected: FAIL.
- [ ] **Step 3: Cài đặt.**
- [ ] **Step 4: Chạy lại.** Expected: PASS.
- [ ] **Step 5: Commit** `feat(signal): dữ liệu cũ theo lịch giao dịch; bỏ qua live cho OANDA`.

### Task 8: Cấu hình và triển khai

**Files:**
- Modify: `services/trade-bot-mcrs/src/main/resources/application.yml` (khối `oanda:` với `enabled: ${OANDA_ENABLED:false}`, `rest-base-url: ${OANDA_REST_BASE_URL:https://api-fxpractice.oanda.com}`, `account-id: ${OANDA_ACCOUNT_ID:}`, `api-token: ${OANDA_API_TOKEN:}`, `history-start: ${OANDA_HISTORY_START:2022-01-01T00:00:00Z}`), `cicd/k8s/config.env` (`OANDA_ENABLED=false`, `OANDA_REST_BASE_URL`, `OANDA_HISTORY_START`), `cicd/k8s/secret.keys` và `cicd/k8s/secret.example.env` (`OANDA_ACCOUNT_ID`, `OANDA_API_TOKEN`, chỉ tên khoá, giá trị rỗng)
- Test: `OandaPropertiesTest` (mặc định tắt, đọc đúng khoá), kiểm `grep` không có giá trị bí mật trong repo

- [ ] **Step 1: Viết test thất bại** cho mặc định cấu hình (tắt, host demo, `historyStart` hợp lệ); `enabled=true` mà thiếu token/account → khởi động báo lỗi cấu hình rõ, không chạy với giá trị rỗng.
- [ ] **Step 2: Chạy** `mvn -q test -Dtest=OandaPropertiesTest`. Expected: FAIL.
- [ ] **Step 3: Cài đặt** cấu hình và cập nhật các file k8s.
- [ ] **Step 4: Chạy** `mvn -q test -Dtest='OandaPropertiesTest'` rồi `git grep -n "OANDA_API_TOKEN=" -- cicd`. Expected: PASS; chỉ dòng khoá trống trong `secret.example.env`.
- [ ] **Step 5: Commit** `chore(oanda): cấu hình và secret K8s cho nguồn OANDA`.

### Task 9: Giao diện — chọn nguồn khi thêm instrument

**Files (`web/dev-tool-web/src/app/features/trade-bot`, feature `trade-bot`):**
- Modify: `api/instruments-api.service.ts` (hằng `MARKET_SOURCE` → tham số `source` của `searchSymbols(prefix, limit, source)`), `stores/instruments.store.ts` (nhận `source`), `pages/instruments/dialogs/add-instrument.dialog.ts` (thêm `app-select` nguồn: Binance UM, OANDA; đổi nguồn thì xoá mã đã gõ và tải lại danh sách), `pages/instruments/instruments.page.html|ts` (nối đầu vào/đầu ra), `core/i18n/features/trade-bot.i18n.json` (khoá `vi` và `en`), `testing/mock-p5.ts` (hỗ trợ `source=OANDA` trong `/instruments/symbols`, trả vài mã `EUR_USD`, `GBP_USD`, `USD_JPY`; trường `source`/`assetClass` đúng theo nguồn)
- Kiểm: `models/rule/preview.mapper.ts` và `components/ai-job/explore-idea.component.ts` đang giả định mã ngắn là Binance; ghi lại vào "Deferred" nếu instrument forex không dùng được ở đó, không sửa ngoài phạm vi
- Test: `instruments-api.service.spec.ts`, `instruments.store.spec.ts`, `add-instrument.dialog.spec.ts`, `instruments.page.spec.ts`, `e2e/trade-bot-pick-inputs.spec.ts` (thêm ca OANDA); chart instrument OANDA không hiện cờ "nến đang chạy" (`live-candle-flag.component.ts`)

**Interfaces:** Consumes `GET /v1/admin/instruments/symbols?source=OANDA|BINANCE_UM&q&limit` (Task 5). Danh sách nguồn lấy từ hằng FE (`MARKET_SOURCES = ['BINANCE_UM', 'OANDA']`); nguồn BE đang tắt thì dialog hiện lỗi qua `app-error-state` có nút thử lại (No-Fallback).

- [ ] **Step 1: Viết test thất bại**: API gửi tham số `source`; đổi nguồn xoá mã và gọi lại `searchSymbols` với nguồn mới; lỗi 409 từ BE hiện trạng thái lỗi, không tự về ô gõ tay; e2e chọn OANDA → gõ `EUR` → chọn `EUR_USD` → Thêm.
- [ ] **Step 2: Chạy** `npx ng test --watch=false --include='**/instruments*/**/*.spec.ts' --include='**/add-instrument*.spec.ts'` (trong `web/dev-tool-web`). Expected: FAIL.
- [ ] **Step 3: Cài đặt** theo danh sách file; chỉ dùng `app-*`, token `var(--app-*)`, giao diện mobile-first.
- [ ] **Step 4: Chạy** `npx ng test --watch=false`, `npx tsc --noEmit -p tsconfig.app.json`, rồi Playwright `trade-bot-pick-inputs.spec.ts` (đọc `web/dev-tool-web/README.md` cho lệnh e2e). Expected: PASS.
- [ ] **Step 5: Commit** (trong submodule `web/dev-tool-web`) `feat(trade-bot): chọn nguồn dữ liệu khi thêm instrument`.

### Task 10: Hồi quy toàn bộ

- [ ] **Step 1:** `mvn test` toàn bộ trade-bot-mcrs. Expected: BUILD SUCCESS, 0 lỗi, `ArchitectureRulesTest` pass.
- [ ] **Step 2:** `npx ng test --watch=false` và `npx tsc --noEmit -p tsconfig.app.json` ở `web/dev-tool-web`. Expected: tất cả pass.
- [ ] **Step 3:** Playwright cho `trade-bot-pick-inputs`, `trade-bot-p4`, `trade-bot-p5`. Expected: không thêm ca fail ngoài các ca đã biết từ trước (`trade-bot-p4.spec.ts:35`, `trade-bot-p5.spec.ts:107`).
- [ ] **Step 4:** Ghi vào ledger/báo cáo: những gì chưa kiểm chứng với OANDA thật (định dạng phản hồi, `pipLocation`, hành vi ngày lễ) để chạy thử sau khi có token demo.
- [ ] **Step 5:** Không push khi chưa được người dùng cho phép.

---

## Đối chiếu checklist review (mục 12, `be-code-structure-rules.md`)

**Core lib**
- [x] Không đổi pom ngoài thư viện sẵn có (WireMock, ArchUnit đã có); không `@ComponentScan` core.
- [x] Lỗi dùng exception chuẩn core (`ConflictException`, `ExternalServiceException`, `NotFoundException`); mã mới `MARKET_SOURCE_DISABLED` nằm trong `TradeBotErrorCode` của service.
- [x] Không thêm cache mới.

**Cấu trúc**
- [x] `domain.calendar` (nhóm chức năng, logic thuần), `application` (registry), `integrations.oanda` (adapter), `common.error` (mã lỗi): đúng bảng 2.2.
- [x] Không import ngược chiều; entity không ra API.
- [ ] Lưu ý: `modules/marketdata/application` đã có nhiều class (trên 10 cùng cấp từ trước); plan chỉ thêm `MarketDataProviderRegistry`. Không tách ở đợt này, ghi vào Deferred.
- [x] Không lớp chỉ chuyển tiếp (registry có logic chọn và kiểm tra bật).

**Đặt tên**
- [x] `…Registry`, `…Calendar`, `…Properties`, `…Mapper` hợp bảng 4.1 hoặc là danh từ năng lực; adapter `OandaMarketDataProvider` theo mẫu `BinanceMarketDataProvider`.
- [x] `get` ném lỗi (`registry.get`), `find…` trả `Optional`/danh sách; boolean `is/supports`.

**Kích thước & tách method**
- [ ] `BackfillProcessor` đang 359 dòng; thêm điều kiện bỏ qua archive có thể vượt 400 dòng. Nếu vượt, tách pha archive thành class riêng trong cùng Task 5, kèm test. Kiểm bằng `wc -l` sau Task 5.
- [x] ≤ 4 tham số (`RepairWindow`, `isStale` 4 tham số).

**Dễ đọc & an toàn**
- [x] Trạng thái/loại là `enum` (`AssetClass`, `ContractType`, `MarketSource`); dữ liệu có hình dạng là `record`.
- [x] Không `catch → null`; không nến mặc định; log lỗi kèm exception.
- [x] Comment nói "tại sao", tiếng Việt có dấu; mapping viết tay (`OandaCandleMapper`).

**Thư viện bên thứ ba**
- [x] Chỉ `integrations/oanda` import HTTP/JSON client; port `MarketDataProvider` đặt tên theo năng lực; `ArchitectureRulesTest` chạy ở Task 6 và Task 10.
- [x] Adapter dịch lỗi sang exception của mình và có test riêng (WireMock).

**Spring**
- [x] Constructor injection; `@ConfigurationProperties` thay `@Value`; thời điểm là `Instant`; token không vào log.
- [x] Không `ObjectMapper` trong `modules/`; controller không try/catch; có test 401/403/2xx cho endpoint symbols.
- [x] Có unit test cho domain và service mới/đã sửa (Task 1–8).

**Frontend (`fe-code-structure-rules.md`)**
- [x] Chỉ `app-*`, không `primeng/*`, không `::ng-deep`; signals + `@if/@for`; token `var(--app-*)`; i18n `vi` + `en`; unit test + Playwright e2e (Task 9, 10).

## Deferred / chưa quyết (ghi cho người duyệt)

- H4/D1 theo 17:00 New York; bid/ask từng nến; live stream; đặt lệnh (đúng như spec).
- Màn "Khám phá ý tưởng" và xem trước rule dùng mã ngắn mặc định Binance: forex có thể chưa dùng được ở đó; xử lý khi có nhu cầu.
- Số class cùng cấp trong `marketdata/application` vượt 10 từ trước đợt này.
