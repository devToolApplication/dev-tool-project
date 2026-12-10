# Báo cáo Review P0 & P1 — `trade-bot-mcrs`

- **Ngày review:** 2026-12-07
- **Phạm vi:** P0 (`marketdata`, `tradingconfig`, `secret`, `integrations/binance`, `common`) và P1 (`rule`, `setup`, `signal`, `integrations/jsonschema`, `pipeline/tick`) trong `services/trade-bot-mcrs` (nhánh `feature/20261202_tradebot_service`).
- **Tài liệu đối chiếu:**
  - Spec: [README.md](../superpowers/specs/tradebot/trade-bot-mcrs/README.md), [marketdata.md](../superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md), [rule.md](../superpowers/specs/tradebot/trade-bot-mcrs/rule.md), [setup.md](../superpowers/specs/tradebot/trade-bot-mcrs/setup.md), [signal.md](../superpowers/specs/tradebot/trade-bot-mcrs/signal.md), [security.md](../superpowers/specs/tradebot/trade-bot-mcrs/security.md)
  - Migration & Rules: [trade-bot-mcrs-migration.md](../standards/specs/trade-bot-mcrs-migration.md), [be-code-structure-rules.md](../standards/rules/be-code-structure-rules.md), [be-keycloak-authorization-rules.md](../standards/rules/be-keycloak-authorization-rules.md), [CLAUDE.md](../../services/trade-bot-mcrs/CLAUDE.md)
  - Test cases: [10-marketdata.md](../superpowers/test-cases/tradebot/10-marketdata.md), [20-rule-signal.md](../superpowers/test-cases/tradebot/20-rule-signal.md), [02-test-data.md](../superpowers/test-cases/tradebot/02-test-data.md)

> **Lưu ý môi trường:** Trong phiên làm việc này `run_command` bị lỗi runner (`\\D:\Code\: no such directory.`) nên chưa chạy được `mvn test` / `mvn verify`. Toàn bộ phát hiện dưới đây được đối chiếu tĩnh trực tiếp trên mã nguồn, file test, spec và test case.

---

## Tóm tắt mức độ nghiêm trọng

| Nhóm | Blocker / Gãy E2E | Lệch Spec / Rule quan trọng | Thiếu Test Coverage |
|---|---|---|---|
| **P0 — Marketdata & Binance** | 4 | 6 | `CandleInternalControllerTest` + nhiều case `MD-*` |
| **P1 — Rule Engine & Preview** | 6 | 6 | `Catalog`, `RuleCompiler`, `RulePreview`, `Lookahead` H1→M15 |
| **P1 — Setup, Signal & Tick** | 5 | 4 | Tracker qua `/scan`, camelCase fixture, `RS-118`, `RS-205`/`207` |
| **Bảo mật, Core 1.0.0 & Cấu trúc** | 2 (ArchUnit + `/v1/internal`) | 9 | `ControllerSecurityTest` + 401/403 từng controller |

---

## 1. P0 — Marketdata & Binance (`marketdata.md`, `10-marketdata.md`)

### 1.1 WebSocket URL mặc định & tự rewrite path trái spec (Blocker)
- **Spec ([marketdata.md](../superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md#L258), [README.md](../superpowers/specs/tradebot/trade-bot-mcrs/README.md#L191-L192)):** Kết nối `wss://fstream.binance.com/market/stream`, `ws.enabled = true`, URL lấy nguyên từ cấu hình và không rewrite path trong code.
- **Hiện trạng:**
  - [application.yml](../../services/trade-bot-mcrs/src/main/resources/application.yml#L118-L119) đặt `ws.enabled` mặc định `false` và `ws.url` là `wss://fstream.binance.com/market/ws`.
  - [BinanceLiveCandleSupport.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/integrations/binance/BinanceLiveCandleSupport.java#L49-L69) trong `webSocketUri` ép rewrite `/market/stream`, `/stream`, `/ws`, `/market`, `/` trên host `*.binance.com` về `/market/ws`.

### 1.2 `SETTLING` / non-`TRADING` có `deliveryDate == null` bỏ qua tải nốt đuôi
- **Spec ([marketdata.md](../superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md#L174), `MD-023`):** Coin rời trạng thái `TRADING` phải tải nốt nến đóng cuối tới cutoff rồi mới dừng.
- **Hiện trạng:** [CandleSyncCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleSyncCommandService.java#L227-L236) trong `needsDelistedTail` trả `false` ngay khi `deliveryDate == null` (khác với `syncCutoff` ở dòng 291–294 có fallback sang `serverTime`). Khi `ExchangeInfoRefresher` chuyển coin sang `DELISTED` mà `deliveryDate == null`, đuôi nến cuối không được tải.

### 1.3 Nuốt `CANDLE_WRITE_CONFLICT` (409)
- **Spec & Test case (`MD-048` bước 3):** Khi 3 lần retry optimistic lock ghi `candles_m15` đều đụng conflict, `MD-048` kỳ vọng HTTP `409 CANDLE_WRITE_CONFLICT` ("không biến conflict thành HTTP 500"). Hiện tại [CandleSyncCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleSyncCommandService.java#L194-L218) không bắt `ConflictException` nên rơi vào `catch (RuntimeException)` và ghi lỗi thành `INTERNAL_ERROR`.
- **Ghi chú (đã kiểm lại):** [marketdata.md](../superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md#L156) chỉ yêu cầu `503 TRADE_BOT_DEPENDENCY_UNAVAILABLE` khi Binance trả 418/429, hơn 20% coin `READY` sync lỗi, hoặc không ghi được Mongo; code đã xử lý 418/429 và lỗi Mongo. Lỗi 5xx của `/time` hoặc `/exchangeInfo` không nằm trong danh sách này nên không coi là lệch spec.

### 1.4 Tắt `active` không xóa ngay `candles_live`
- **Spec ([marketdata.md](../superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md#L278), `MD-029`):** Tắt `active` của coin phải xóa document trong `candles_live` và gửi `UNSUBSCRIBE`.
- **Hiện trạng:** [InstrumentCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/InstrumentCommandService.java#L115-L164) chỉ cập nhật DB + audit log, không gọi `LiveCandleCommandService.delete(...)`. Việc xóa `candles_live` bị trễ tới 10 giây theo chu kỳ của `LiveStreamRunner` (và không chạy nếu `ws.enabled=false`).

### 1.5 `GapDetector` lặp lại request sửa gap cho ngày `historyStart` giữa ngày
- **Spec ([marketdata.md](../superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md#L199), `MD-024`):** Không coi các slot trước `historyStart` là gap.
- **Hiện trạng:** [GapDetector.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/GapDetector.java#L38-L41) kiểm tra `bucket.count() + bucket.confirmedGaps().size() < 96` mà không trừ số slot trước `historyStart`. Trong khi đó `CandleGapRepairService` không ghi các slot trước `historyStart` vào `gapsConfirmed`, dẫn tới ngày `historyStart` giữa ngày bị gọi API sửa gap lại ở mỗi lần sync.

### 1.6 Lỗi `BackfillProcessor`: clock local, mất tiến độ khi resume, và sót ngày khi `resync`
- **File:** [BackfillProcessor.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/BackfillProcessor.java#L64-L152)
  1. Dòng 66 dùng `clock.instant()` thay vì `marketDataProvider.getServerTime()` cho `cutoff`. Nếu clock ứng dụng nhanh hơn Binance qua mốc 15 phút, `confirmStillMissing` có thể đóng dấu `gapsConfirmed` vào slot đang chạy.
  2. Dòng 75–112 luôn chạy lại `processMonthlyArchives` với `int completed = 0` bất kể `state.backfill().phase()`, ghi đè `monthsDone` về `1` khi resume (`MD-015`).
  3. Dòng 143 (`resyncCurrentDay = overwrite && day.equals(lastDay)`) chỉ ép gọi lại API ở `lastDay` khi `resync`; các ngày trước đó trong tháng hiện tại đã có đủ 96 slot từ API/WS/IMPORT bị bỏ qua.
  4. Dòng 162–168 gọi `limit = 1000` (weight 5) cho từng ngày đơn lẻ rồi lọc bỏ nến ngoài ngày đó.

### 1.7 Edge cases ở WebSocket, Archive, CSV, Cache & QualityChecker
- **Delayed `x=false` sau `x=true`:** [LiveCandleCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/live/LiveCandleCommandService.java#L87-L93) xóa key khỏi `runningCandles` khi nhận `x=true`. Nếu nhận gói `x=false` đến trễ của chính cây nến vừa đóng (`eventTime` cũ), `current == null` nên nến đó vẫn bị ghi lại vào `candles_live`.
- **Symbol có dấu `_`:** `InstrumentId` cho phép `[A-Z0-9_]{1,20}`, nhưng [BinanceArchiveProvider.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/integrations/binance/BinanceArchiveProvider.java#L50) giới hạn `SYMBOL_PATTERN = "[A-Z0-9]{1,30}"` (từ chối `_`).
- **CSV chỉ có dòng tiêu đề:** [CandleCsvParser.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleCsvParser.java#L50-L53,L64-L69) đặt `foundRecord = true` ngay khi gặp header, nên file chỉ có header không có dữ liệu vẫn trả 200 (`0` nến).
- **`CaffeineSeriesCache.append`:** [CaffeineSeriesCache.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/infrastructure/cache/CaffeineSeriesCache.java#L84-L102) bỏ qua âm thầm khi `candle.openTime().isAfter(cached.toExclusive())` thay vì vô hiệu hóa cache bị hụt đuôi.
- **`SeriesQualityChecker`:** [SeriesQualityChecker.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/SeriesQualityChecker.java#L34-L37) trả `blocking = false` nếu toàn bộ slot là `null`, và hiện chưa được tích hợp vào `CandleSyncCommandService` hay các service đọc chuỗi.

---

## 2. P1 — Rule Engine & Preview (`rule.md`, `20-rule-signal.md`)

### 2.1 `NetworkntParamSchemaValidator` gán cứng `PARAM_INVALID` và `allowed = null` (Blocker)
- **File:** [NetworkntParamSchemaValidator.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/integrations/jsonschema/NetworkntParamSchemaValidator.java#L34-L38)
- **Lỗi:** Mọi vi phạm JSON Schema (`minimum`, `maximum`, `enum`) đều bị map thành `code = "PARAM_INVALID"`, `allowed = null`.
- **Lệch spec / test case:** [rule.md](../superpowers/specs/tradebot/trade-bot-mcrs/rule.md) §8.5 và các test case `RS-030`, `RS-031`, `RS-032`, `RS-038`, `RS-039`, `RS-063`, `RS-065` yêu cầu `PARAM_OUT_OF_RANGE` kèm `allowed = [min, max]` khi vượt khoảng, và `allowed = [...]` khi sai enum.

### 2.2 `EvaluatorDescriptor` biến `step` gợi ý thành `multipleOf` bắt buộc
- **File:** [EvaluatorDescriptor.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/domain/evaluator/EvaluatorDescriptor.java#L73-L75,L122-L130)
- **Lỗi:** `schema()` ghi `"multipleOf": spec.step()` vào JSON Schema (trong khi spec `rule.md` §8.4 chỉ định `step` là bước gợi ý). Điều này làm giá trị hợp lệ như `lookbackBars = 75` hoặc `minBodyAtr = 0.25` bị reject. Ngoài ra `schema()` (dòng 122–130) thiếu điều kiện `!integerArray` như `paramSchema()` cho `SESSION_TIME.hoursUtc`.

### 2.3 `HtfTrendEvaluator` mặc định `maType` là `"SMA"` thay vì `"EMA"`
- **File:** [HtfTrendEvaluator.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/domain/evaluator/filter/HtfTrendEvaluator.java#L25)
- **Lỗi:** `ParamSpec.choice("SMA", "EMA")` lấy phần tử đầu `"SMA"` làm default, trái với chốt `maType SMA/EMA (EMA)` ở Plan P1 (`RS-001`) và `MarketContextCalculator` (`MaType.EMA`).

### 2.4 Sai sót trong compile & validate (`RuleValidator`, `RuleCompiler`, `SetupCompiler`)
- **`MA_MA` thiếu check `slowPeriod > fastPeriod`:** [RuleValidator.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/domain/compile/RuleValidator.java#L76-L85) không có bước kiểm tra chéo tham số ở thời điểm validate (`RS-033`, `RS-038`).
- **`FACT_UNKNOWN` sai `field`:** `RuleValidator.java` dòng 116 đặt `field = fact` (ví dụ `"rej.touch.zoneTop"`) thay vì `"sl.fact"` (`RS-041`).
- **`SHORT_NOT_ALLOWED` thiếu tên mã:** `RuleValidator.java` dòng 122 không ghi tên instrument có `allowShort=false` trong thông báo lỗi (`RS-042`).
- **`REF_NOT_FOUND` sai `field`:** [RuleCompiler.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/domain/compile/RuleCompiler.java#L92) đặt `field = alias + ".ref"` (`"r.ref"`) thay vì `"r"` (`RS-036`).
- **`WARMUP_EXCEEDS_DATA` không bao giờ chạy:** Cả [SetupCompiler.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/setup/application/SetupCompiler.java#L57) và [RulePreviewQueryService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/application/preview/RulePreviewQueryService.java#L166) đều truyền `availableBars = 0` (`RS-043`).

### 2.5 `RuleEntity` làm phẳng `origin` và dùng snake_case (Blocker khi đọc fixture)
- **File:** [RuleEntity.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/infrastructure/persistence/RuleEntity.java#L39-L46,L66-L69)
- **Lỗi:** Spec [rule.md](../superpowers/specs/tradebot/trade-bot-mcrs/rule.md#L23-L30) và fixture [02-test-data.md](../superpowers/test-cases/tradebot/02-test-data.md#L780-L781) lưu `origin: { by: "USER" }`, `createdAt`, `createdBy`. Code hiện lưu phẳng `originBy`/`aiJobId`/`experimentId` và `@Field("created_at")`/`@Field("created_by")`. Khi đọc rule `RS_CYC_A@1` seed theo fixture, `originBy` bị `null` làm `new RuleOrigin(null, ...)` ném `IllegalArgumentException` (HTTP 500 thay vì `400 REF_CYCLE` ở `RS-037`).

### 2.6 `CandleQueryService.loadSeries` cắt mất nến cuối & `Resampler` nuốt nến thiếu (Blocker)
- **Cắt mất nến biên `to`:** [CandleQueryService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/application/CandleQueryService.java#L76-L82) tính `sourceTo = key.timeframe().floor(effectiveTo)`. Khi `RuleSeriesLoader`/`SetupSeriesLoader` truyền `to.plusNanos(1)` (ví dụ `2026-11-02T23:59:59Z`), `M15.floor(...) = 23:45:00Z`, và query exclusive nên **rơi mất cây `23:45:00Z`** (`barsScanned` còn 95 thay vì 96 ở `RS-050`, 4999 thay vì 5000 ở `RS-092`, và ra 0 nến khi `from == to`).
- **Nuốt slot M15 thiếu:** [Resampler.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/domain/series/Resampler.java#L82-L84) bỏ qua slot thiếu (`if (present.isEmpty()) continue;`), nên `RulePreviewQueryService.scanBars` không duyệt qua mốc thiếu và không ghi vào `data.dataGaps` (`RS-093`).

### 2.7 Lỗi khác trong Preview (`API-012`)
- **`strongestFilter`:** [RulePreviewQueryService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/application/preview/RulePreviewQueryService.java#L278-L288) chọn nhánh có `matched / evaluated` nhỏ nhất thay vì nhánh có số nến giữ lại (`kept`) nhỏ nhất (`RS-080`, ví dụ API-012).
- **`PreviewPlan` thiếu field:** [RulePreviewResult.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/application/preview/RulePreviewResult.java#L18) và [RulePreviewResponse.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/api/response/RulePreviewResponse.java#L34) chỉ trả `sl`, `tp`; thiếu `entry`, `refPrice`, `rr`, `maxBars`, `atr` (`RS-091`).
- **`overlays.pivots` hardcode `(3, 3)`:** Dòng 264–265 hardcode `PivotDetector.highs/lows(..., 3, 3)` trên trigger series; ngoài ra `spec.rule == null` hoặc `GROUP.children` / `SEQUENCE.steps` rỗng ném 500 (`NullPointerException`/`IllegalArgumentException`) thay vì 400.

---

## 3. P1 — Setup, Signal & Pipeline Tick (`setup.md`, `signal.md`, `20-rule-signal.md`)

### 3.1 `POST /v1/internal/signals/scan` không chạy `SignalTrackCommandService` (Blocker)
- **Spec ([signal.md](../superpowers/specs/tradebot/trade-bot-mcrs/signal.md#L67,L80), `RS-160`–`RS-172`):** Scan phải chạy `SignalTracker` cho mọi signal chưa kết thúc (không phụ thuộc `setups` trong body) và trả `updatedSignals`.
- **Hiện trạng:** [SignalInternalController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/api/SignalInternalController.java#L24-L27) chỉ gọi `SignalScanCommandService.scan(...)`, và [SignalScanCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/application/SignalScanCommandService.java#L101-L102) không gọi `SignalTrackCommandService` mà đếm số `NEW_SIGNAL` gán vào `updatedSignals`.

### 3.2 `SignalEntity` / `ScanCursorEntity` dùng `created_at`/`updated_at` lệch camelCase (Blocker khi đọc fixture)
- **File:** [SignalEntity.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/infrastructure/persistence/SignalEntity.java#L48-L51), [SignalRepositoryImpl.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/infrastructure/persistence/SignalRepositoryImpl.java#L67-L70)
- **Lỗi:** Spec [signal.md](../superpowers/specs/tradebot/trade-bot-mcrs/signal.md#L28) và fixture [02-test-data.md](../superpowers/test-cases/tradebot/02-test-data.md#L579,L621,L795) dùng camelCase `createdAt`/`updatedAt` (giống `SetupEntity`). Mapping `@Field("created_at")`/`@Field("updated_at")` khiến document seed theo fixture đọc lên bị `null`, ném `NullPointerException` trong `new Signal(...)`.

### 3.3 Lỗi logic trong `SignalTrackCommandService`
- **File:** [SignalTrackCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/application/SignalTrackCommandService.java#L220-L240)
  1. Nếu nến vào lệnh `j1` bị thiếu/incomplete, `entered.entryTime()` là `null`, nên điều kiện `if (entered.entryTime() != null && elapsedBars >= ...)` ở dòng 232 không bao giờ đúng — signal bị kẹt `WAITING` mãi thay vì chuyển `DATA_GAP`.
  2. Với trigger `H1`/`H4`/`D1` khi nến trigger hiện tại chưa đóng hết, `loadSeries(..., M15.floor(now))` làm tròn xuống đầu khung lớn nên không nạp nến đang chạy -> `signalIndex + 1 >= trigger.size()` ở dòng 221 thoát sớm, bỏ lỡ việc mô phỏng các nến M15 đã đóng bên trong (`RS-163`).
  3. Trong [SignalRepositoryImpl.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/infrastructure/persistence/SignalRepositoryImpl.java#L53-L54), nếu `maxBars < signalExpiryBars` và `outcome.state` chuyển `DATA_GAP` khi `status` vẫn là `PENDING_ENTRY`, `pendingEntry` loại trừ `DATA_GAP` nên `status` không thể chuyển sang `EXPIRED`.

### 3.4 `PipelineTickCommandService` sai ngân sách thời gian & từ chối `setups: []`
- **`setups: []` bị trả 400 (`RS-207`):** [PipelineTickRequest.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/api/request/PipelineTickRequest.java#L12) gắn `@NotEmpty` lên `setups` và `SignalScanCommandService.validate` cũng chặn danh sách rỗng.
- **Sync timeout cắt luôn scan & tracker (`RS-205`):** [PipelineTickCommandService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/application/PipelineTickCommandService.java#L80-L164) đặt `MAX_SYNC_TIMEOUT = 60s` trùng với timeout của `CandleSyncCommandService`, nên khi sync vừa chạm 60s sẽ ném 504 `SYNC_TIMEOUT` thay vì cắt sync và vẫn chạy tiếp `scan`/`tracker` trong phần ngân sách còn lại. Tương tự, `scan()` và `SignalScanCommandService` dùng chung `remaining` nên dễ race thành toàn bộ `SCAN_TIMEOUT`, và `track()` thấy `remaining <= 0` sẽ bỏ qua tracker.
- **Log & Metric (`RS-140`, `README.md` §16):** [SignalPairScanService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/application/SignalPairScanService.java#L186-L188) log không có từ khóa `"REJECTED_GUARD"` như `RS-140` bước 2 mong đợi. Module signal chỉ có counter `tradebot_signal_scan_rejected_guard`; chưa thấy các metric còn lại mà [README.md](../superpowers/specs/tradebot/trade-bot-mcrs/README.md#L178) liệt kê cho scan (thời gian scan, số tín hiệu mới, `STALE_DATA`).

### 3.5 `SignalEstimateQueryService` & `SetupCompiler` (`RS-118`)
- [SignalEstimateQueryService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/setup/application/SignalEstimateQueryService.java#L78-L80,L104-L109) kiểm tra `setup.universe().containsAll(selected)` (400 `INSTRUMENT_NOT_IN_UNIVERSE`) trước khi gọi `instrumentQueryService::get`, làm `RS-118` bước 2 (kỳ vọng 404 `INSTRUMENT_NOT_FOUND`) và bước 5 (mã ngoài universe vẫn hợp lệ khi truyền `instruments`) bị sai.
- [SetupCompiler.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/setup/application/SetupCompiler.java#L135-L138) ghi `allowed = [1, 500]` cho `signalExpiryBars` nhưng chỉ chặn `< 1`, chưa chặn `> 500`.

---

## 4. Bảo mật, Core 1.0.0 & Quy tắc cấu trúc (`be-keycloak-authorization-rules.md`, `be-code-structure-rules.md`)

### 4.1 Phân quyền & Keycloak
- **Đặt tên `Permissions`:** [Permissions.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/common/security/Permissions.java#L3-L14) đang đặt `READ`, `DRAFT_WRITE`, `OPERATE`, `ADMIN`, `SERVICE`, `SERVICE_OR_ADMIN` thay vì hằng role (`VIEWER`, `OPERATOR`, `ADMIN`, `AI`) và hằng quyền tiền tố `CAN_` (`CAN_READ`, `CAN_WRITE_DRAFT`, `CAN_OPERATE_RUNTIME`, `CAN_WRITE_CONFIG`) theo [be-keycloak-authorization-rules.md](../standards/rules/be-keycloak-authorization-rules.md#L135-L151).
- **5 controller P0/P1 thiếu `@PreAuthorize` ở cấp class** (bắt buộc theo §5.1 & §5.4 rule Keycloak):
  1. [InstrumentAdminController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/InstrumentAdminController.java#L43-L47) (đồng thời trộn `ADMIN` và `OPERATE` trong cùng một controller).
  2. [RuleController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/api/RuleController.java#L31-L34)
  3. [RulePreviewController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/api/RulePreviewController.java#L14-L16)
  4. [SetupController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/setup/api/SetupController.java#L32-L34)
  5. [SetupEstimateController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/setup/api/SetupEstimateController.java#L14-L16)
- **`/v1/internal/**` mở cho `ADMIN`:** [CandleInternalController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata/api/CandleInternalController.java#L18-L19) và [SignalInternalController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/api/SignalInternalController.java#L17-L18) dùng `Permissions.SERVICE_OR_ADMIN`. Điều này vi phạm [be-keycloak-authorization-rules.md](../standards/rules/be-keycloak-authorization-rules.md#L233) và [security.md](../superpowers/specs/tradebot/trade-bot-mcrs/security.md#L30) (chỉ `TRADE_BOT_SERVICE`); riêng `signal.md` §11.1 đang mâu thuẫn với `security.md` §14 cần chốt lại.
- **`SecurityContextHolder` trực tiếp & thiếu `AiJobGuardFilter`:** [ActorResolver.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/common/security/ActorResolver.java#L24-L34) và `AuditActorResolver` đọc `SecurityContextHolder` thay vì `RequestContext` của core, và `ActorResolver.current(aiJobId)` chưa chặn khi role `TRADE_BOT_AI` thiếu `X-AI-Job-Id` (do P3 `AiJobGuardFilter` chưa làm).

### 4.2 Core 1.0.0, Config & Repository
- **`SecretCryptoService`:** [SecretCryptoService.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/secret/infrastructure/crypto/SecretCryptoService.java#L28,L45-L47) dùng `@Value("${secret.encryption.key}")` (không qua `@ConfigurationProperties("trade-bot...")`) và ném `IllegalStateException` thay vì exception gắn `TradeBotErrorCode.SECRET_ENCRYPTION_FAILED`.
- **`TradeBotSecretEntity`:** [TradeBotSecretEntity.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/secret/infrastructure/persistence/TradeBotSecretEntity.java#L10-L32) thiếu `@CompoundIndex` unique trên `(category, code)`.
- **`ExecutorConfig`:** [ExecutorConfig.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/common/config/ExecutorConfig.java#L3-L12,L45) bị trùng import `TradeBotErrorCode` và ném `ValidationException(TRADE_BOT_DEPENDENCY_UNAVAILABLE)` (class 400 cho mã 503) thay vì `ExternalServiceException`.
- **Sort validation & tie-breaker `id` (§9 rule cấu trúc):** [ConfigRepositoryImpl.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/tradingconfig/infrastructure/persistence/ConfigRepositoryImpl.java#L20-L28), [TradeBotSecretRepositoryImpl.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/secret/infrastructure/persistence/TradeBotSecretRepositoryImpl.java#L29-L38) không kiểm tra whitelist sort field và không có tie-breaker `id`; [RuleRepositoryImpl.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/rule/infrastructure/persistence/RuleRepositoryImpl.java#L53-L59) ném `IllegalArgumentException` (500) thay vì `400 COMMON_400` khi sort field lạ.
- **YAML & Prefix:** Code dùng `trade-bot.*` kebab-case (khớp `be-code-structure-rules.md` §9), còn [README.md](../superpowers/specs/tradebot/trade-bot-mcrs/README.md#L184) §16 ghi `tradebot:`; [application.yml](../../services/trade-bot-mcrs/src/main/resources/application.yml#L88-L126) thiếu cấu hình `trade-bot.scan` (`staleGrace`, `requestTimeout` đang hardcode trong code).

### 4.3 `be-code-structure-rules.md` & `ArchitectureRulesTest`
- **Vi phạm trực tiếp `ArchitectureRulesTest` (phần P2 trên disk):** [RunController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/backtest/api/RunController.java#L12-L15,L46) import `BacktestTradeEntity`, `BacktestTradeRepository`, `org.bson.Document` và viết logic lọc/phân trang trong controller — vi phạm quy tắc `API_DOES_NOT_USE_INFRASTRUCTURE` trong [ArchitectureRulesTest.java](../../services/trade-bot-mcrs/src/test/java/com/lamld/tradebotmcrs/ArchitectureRulesTest.java#L34-L36). (Ngoài ra, [ExperimentController.java](../../services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/backtest/api/ExperimentController.java#L80-L81) đặt endpoint `ADMIN` `PATCH /v1/experiments/{id}/budget` ngoài `/v1/admin/**`, và `RunController.cancel` dùng SpEL nối chuỗi `OPERATE or DRAFT_WRITE`, tức `TRADE_BOT_AI` cũng hủy được run; cần đối chiếu với bảng quyền backtest vì chưa tìm thấy dòng cancel trong `security.md`).
- **Kích thước & tên cấm (P0/P1):**
  - Class > 400 dòng: `RulePreviewQueryService` (447), `BinanceLiveCandleStream` (430), `SignalTrackCommandService` (406).
  - Method > 40 dòng: `SeriesQualityChecker.check` (63 dòng).
  - Tên cấm: `BackfillProcessor` (hậu tố `Processor`); các method `process*` (`BackfillProcessor`, `CandleSyncCommandService`), `handle*` (`BinanceLiveCandleStream`, `SignalPairScanService`), `runScan`/`runTask` (`PipelineTickCommandService`, `TaskRunner`).
- **Controller & Auditing:** `InstrumentAdminController` inject thừa `candleSyncCommandService` và bắt `IOException`/`DateTimeParseException` ngay trong controller; `InstrumentController.findLive` bắt `ValidationException` trong controller; `InstrumentEntity`, `RuleEntity`, `SetupEntity`, `SignalEntity` chưa dùng `AuditableEntity`/`AuditFields` của `core-mongo`.

---

## 5. Khoảng trống Test Coverage

### 5.1 P0 (`10-marketdata.md`)
- **Thiếu hoàn toàn `CandleInternalControllerTest`:** chưa có test cho `MD-017`, `MD-021` bước 2, `MD-025`, `MD-036`, `MD-037`, `MD-048`.
- **Thiếu test `MD-*` ở controller/service/WS:** `MD-003`, `MD-006`, `MD-010`–`MD-013`, `MD-035`, `MD-042`, `MD-045`, `MD-047`, `MD-051` bước 2, `MD-053`, `MD-054` bước 3, `MD-055`; các ca WebSocket `MD-026`–`MD-029`, `MD-039`, `MD-041`, `MD-043` chưa được phủ đủ bằng integration test thực tế.
- **Persistence & ErrorCode:** `InstrumentRepositoryImplTest` và `CandleLiveRepositoryImplTest` chỉ mock `MongoTemplate` (chưa dùng Testcontainers Mongo); [TradeBotErrorCodeTest.java](../../services/trade-bot-mcrs/src/test/java/com/lamld/tradebotmcrs/common/error/TradeBotErrorCodeTest.java#L14-L29) mới kiểm 15/46 mã lỗi.

### 5.2 P1 (`20-rule-signal.md`)
- **`CatalogControllerTest`:** chỉ mock 1 evaluator (`SESSION_TIME`), chưa test đủ 10 evaluator (`RS-001`), lọc rule `ACTIVE` (`RS-002`), hay `/v1/catalog/exit-types` (`RS-003`).
- **`RuleCompilerTest` / `RuleValidatorTest`:** đều stub `ParamSchemaValidator` nên chưa phát hiện lỗi `NetworkntParamSchemaValidator`.
- **`RulePreviewQueryServiceTest` / `SignalEstimateQueryServiceTest`:** mock loader/compiler nên chưa test tích hợp `CandleQueryService.loadSeries`, `dataGaps`, `strongestFilter`, `PreviewPlan`, hay `RS-118`.
- **`LookaheadTruncationTest`:** mới test chính trên trigger `H1`, chưa có case `H1` map lên trigger `M15` (`RS-066`).
- **`SignalPipelineE2ETest`:** chưa phủ việc gọi `/v1/internal/signals/scan` kích hoạt `SignalTracker` (`RS-160`–`RS-172`), đọc document camelCase `createdAt`/`updatedAt`, `setups: []` (`RS-207`), và cắt budget timeout (`RS-205`).

### 5.3 Bảo mật (`be-keycloak-authorization-rules.md` §11)
- [ControllerSecurityTest.java](../../services/trade-bot-mcrs/src/test/java/com/lamld/tradebotmcrs/common/security/ControllerSecurityTest.java#L42-L49) mới kiểm 6 controller và thiếu test CRUD (`POST`/`PUT`/`DELETE`/`GET /{id}`) của `ConfigController`, `TradeBotSecretController`; thiếu hẳn test cho `ConfigKeyController`.
- Một số `*ControllerTest` riêng lẻ còn thiếu đủ bộ 401/403/2xx cho mọi endpoint (`RuleController` `/{code}/versions/{version}`, `SetupController` `/{code}/versions/{version}` và `validate` 401, `SignalController` `GET /v1/signals` 401/403, `InstrumentController` `/{id}` 403).

---

## Đề xuất thứ tự sửa ưu tiên

1. **Chặn gãy E2E & Sai dữ liệu ngay lập tức:**
   - Sửa `CandleQueryService.loadSeries` (lấy hết nến trong khoảng `[from, to]`) + `Resampler` (giữ mốc M15 thiếu cho `dataGaps` và HTF gap).
   - Sửa `SignalInternalController` / `SignalScanCommandService` để `/v1/internal/signals/scan` chạy `SignalTrackCommandService` và trả đúng `updatedSignals`.
   - Thống nhất `createdAt`/`updatedAt` camelCase trên `SignalEntity`, `ScanCursorEntity`, `RuleEntity` và nested `origin` trên `RuleEntity`.
   - Sửa `NetworkntParamSchemaValidator` (`PARAM_OUT_OF_RANGE` + `allowed`), `EvaluatorDescriptor` (bỏ `multipleOf` cứng), `HtfTrendEvaluator` default `EMA`, `RulePreviewQueryService` (`strongestFilter` theo `kept`, `PreviewPlan` đủ field), và `SignalEstimateQueryService` (`RS-118`).
2. **Sửa P0 Marketdata & Tick:**
   - `application.yml` + `BinanceLiveCandleSupport` (đúng `/market/stream`, bỏ rewrite), `InstrumentCommandService.update` (xóa ngay `candles_live`), `GapDetector` (trừ slot trước `historyStart`), `BackfillProcessor` (dùng `serverTime`, giữ tiến độ khi resume, `resync`), `CandleSyncCommandService` (`409 CANDLE_WRITE_CONFLICT`, `SETTLING` không có `deliveryDate`), `PipelineTickCommandService` (cho `setups: []`, tách timeout budget).
3. **Chốt Security, ArchUnit & Dọn Test:**
   - Sửa `RunController` (P2) để hết vi phạm `ArchitectureRulesTest`; bổ sung `@PreAuthorize` cấp class cho 5 controller; chuẩn hóa `Permissions` (`CAN_*`) và chốt quyền `/v1/internal/**` (`SERVICE` vs `SERVICE_OR_ADMIN`).
   - Bổ sung các test còn thiếu (`CandleInternalControllerTest`, `ControllerSecurityTest`, integration test cho Preview/Estimate/Tracker/WS) và chạy `mvn test`.
