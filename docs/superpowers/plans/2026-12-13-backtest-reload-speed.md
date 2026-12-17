# Tăng tốc tải series của backtest — Kế hoạch triển khai

> **Dành cho agent thực thi:** bắt buộc dùng `superpowers:subagent-driven-development` hoặc `superpowers:executing-plans` để làm từng task. Mỗi bước dùng ô `- [ ]` để theo dõi.

**Mục tiêu:** giảm thời gian pha `window_portfolio_evaluation` (đang chiếm 66% một run walk-forward) và pha `instrument_series_load` (13%) bằng cách đọc Mongo một lần cho mỗi lần tải series, không đổi kết quả backtest.

**Kiến trúc:** hiện mỗi lần tải series gọi `CandleQueryService.loadSeries` riêng cho từng timeframe, mỗi lần đọc Mongo hai lần (nến M15 rồi `loadBuckets` để tìm khoảng trống) rồi gộp lại. Việc tải chi tiết lệnh của ứng viên được chọn (`InstrumentPass.reloadSeries`) lặp lại điều đó cho cả 4 timeframe, mỗi instrument, mỗi cửa sổ. Thay bằng một phương thức tải trọn bộ timeframe từ **một** lần đọc bucket, và chỉ tải timeframe mà rule cần.

**Công nghệ:** Java 21, Spring Boot 4.2, MongoDB, JUnit 5, Mockito, AssertJ. Không thêm thư viện mới.

**Spec:** `docs/superpowers/specs/tradebot/trade-bot-mcrs/README.md` (mục 0) và `docs/superpowers/specs/tradebot/trade-bot-mcrs/backtest.md` (dòng 129: tính tất định). Quy tắc: `docs/standards/rules/be-code-structure-rules.md`.

## Số đo nền (đã đo, Mongo local, e2e `BacktestE2ETest`, 5 instrument × 4 năm, 20 ứng viên, 4 cửa sổ)

| Pha | Thời gian | Tỉ trọng |
|---|---|---|
| `window_portfolio_evaluation` | 2.919 ms | 66% |
| `instrument_series_load` | 574 ms | 13% |
| `random_baseline` | 436 ms | 10% |
| `instrument_candidate_generation` | 193 ms | 4% |
| Tổng run | 4.397 ms | |

Trong `window_portfolio_evaluation`: 20 lần `reloadFull` (5 instrument × 4 cửa sổ), tải series tổng 2.910 ms (trung bình 145 ms), sinh lệnh lại tổng 14 ms. Dữ liệu mỗi lần reload nhỏ (276–440 nến trigger), nên chi phí là cố định (số lần truy vấn Mongo), không theo khối lượng dữ liệu.

**Mục tiêu sau khi xong T1–T3 (ước lượng, chưa kiểm chứng):** `window_portfolio_evaluation` < 600 ms, tổng run < 2.2 giây. Sẽ đo lại ở T4.

## Ràng buộc chung (Global Constraints)

- **Kết quả không đổi.** Cùng `setup@version`, search space, seed, `engineVersion` và `dataFingerprint` thì ra cùng kết quả (spec backtest, dòng 129). Không đổi `BacktestEngine.VERSION` (`1.0.0`).
- Method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số, ≤ 7 dependency (`be-code-structure-rules.md` mục 3).
- `domain` không import Spring/Mongo/HTTP. Mapping viết tay, trạng thái là `enum`, DTO là `record`.
- Comment tiếng Việt có dấu, nói "tại sao". Log tiếng Anh dạng `EVENT key=value`. File UTF-8 không BOM.
- Không dùng `ObjectMapper` trong `modules/`. Job nền qua executor có giới hạn; không `new Thread`.
- Test: có unit test cho domain và service mới/đã sửa; `mvn test` pass 100% trước khi báo xong.
- Hành vi cũ của `CandleQueryService.loadSeries` (dùng bởi pipeline signal) **giữ nguyên**; chỉ thêm phương thức mới.
- Không tạo nhánh khi chưa hỏi người dùng (`AGENTS.md`, mục "Quy tắc nhánh").

## Điểm cần review kỹ (Review Focus)

1. **Khoảng trống dữ liệu đã xác nhận** (`confirmedGaps`): kết quả gộp timeframe cao từ một lần đọc phải bằng `loadSeries` từng timeframe, kể cả khi bucket có gap và có slot thiếu (`null`).
2. **Nến chưa đóng:** `toExclusive` lớn hơn thời điểm hiện tại → chỉ lấy tới M15 đã đóng (`clock`), nến cao cấp chưa chạy xong không được trả (như `loadSeriesDoesNotReturnStillRunningHigherTimeframeBar`).
3. **`from` khác nhau theo timeframe** (mỗi timeframe có warmup riêng) → mỗi timeframe làm tròn xuống theo khung của nó, không lấy chung mốc sớm nhất.
4. **Khoảng rỗng / chưa đủ dữ liệu:** trả `Series` rỗng cho timeframe đó, không ném lỗi, không làm hỏng timeframe khác.
5. **Tải lại chi tiết lệnh** (`reloadFull`) với ít timeframe hơn phải cho đúng lệnh như lần chạy đầu (`BacktestDeterminismTest` và test mới ở T3).

---

## Task 1: `CandleQueryService.loadSeriesSet` — một lần đọc, nhiều timeframe

**Package:**
- Sửa `modules/marketdata/application/CandleQueryService.java` (`application`: use case đọc).
- Tạo `modules/marketdata/domain/series/SeriesAssembler.java` (`domain.series`: logic thuần, không Spring/Mongo; chuyển `toSeries` từ `CandleQueryService` sang đây để dùng chung và để service không phình thêm).
- Test: `modules/marketdata/domain/series/SeriesAssemblerTest.java` (mới), `modules/marketdata/application/CandleQueryServiceTest.java` (thêm).

**Interface:**
- Tiêu thụ: `CandleDayRepository.findRange(InstrumentId, LocalDate, LocalDate): List<DayBucket>`, `Resampler.resample(List<Candle>, Timeframe, Set<Instant>): List<ResampledCandle>`, `CandleSlot`, `DayBucket.confirmedGaps()`.
- Sinh ra:
  - `CandleQueryService#loadSeriesSet(InstrumentId instrumentId, Map<Timeframe, Instant> fromByTimeframe, Instant toExclusive): Map<Timeframe, Series>` — khóa trả về đúng bằng khóa của `fromByTimeframe`; mỗi timeframe có `Series` đúng như `loadSeries(new SeriesKey(instrumentId, tf), fromByTimeframe.get(tf), toExclusive)`.
  - `SeriesAssembler.toSeries(Timeframe, List<ResampledCandle>): Series` và `SeriesAssembler.empty(Timeframe): Series` (static, thuần).

**Quyết định:** `loadSeriesSet` đọc bucket **một lần** cho khoảng ngày rộng nhất, dựng slot M15 và tập gap từ cùng dữ liệu đó, rồi gộp từng timeframe. Không đi qua `SeriesCache` (cache M15 chỉ giữ tối đa 20.000 nến/series nên không hợp với khoảng backtest nhiều năm; việc cache để dành cho T5).

- [ ] **Bước 1: Viết test thất bại — tương đương `loadSeries`.** Trong `CandleQueryServiceTest`, thêm `loadSeriesSetMatchesLoadSeriesForEveryTimeframe`: dựng bucket có slot thiếu và một `confirmedGap`, gọi `loadSeriesSet` với `{M15, H1, H4}` và `from` khác nhau từng timeframe, khẳng định mỗi `Series` bằng kết quả `loadSeries` tương ứng (so từng mảng `openTimes/open/high/low/close/volume/incomplete`).
- [ ] **Bước 2: Viết test thất bại — số lần đọc Mongo.** `loadSeriesSetReadsBucketsOnce`: `verify(candleDayRepository, times(1)).findRange(any(), any(), any())` với 3 timeframe.
- [ ] **Bước 3: Viết test thất bại — nến chưa đóng và khoảng rỗng.** `loadSeriesSetDoesNotReturnRunningBar` (đặt `clock` giữa một nến H1) và `loadSeriesSetReturnsEmptySeriesWhenRangeHasNoClosedData`.
- [ ] **Bước 4: Chạy để thấy fail.** `mvn -o test -Dtest=CandleQueryServiceTest` → FAIL do chưa có `loadSeriesSet` (lỗi biên dịch).
- [ ] **Bước 5: Tạo `SeriesAssembler`** (chuyển `toSeries`, `emptySeries` ra, `CandleQueryService` gọi lại) và test `SeriesAssemblerTest` cho hai hàm static (mảng rỗng, `incomplete` được giữ).
- [ ] **Bước 6: Cài `loadSeriesSet` trong `CandleQueryService`.** Gợi ý: tách thành các method ≤ 40 dòng (tính khoảng ngày rộng nhất; dựng M15 slot một lần; với mỗi timeframe: cắt `sublist` theo `floor(from)`, gộp bằng `Resampler.resample(..., gaps)`, lọc `openTime` trong `[from, toExclusive)`). Giữ nguyên `loadSeries` hiện có.
- [ ] **Bước 7: Chạy test.** `mvn -o test -Dtest='CandleQueryServiceTest,SeriesAssemblerTest'` → PASS.
- [ ] **Bước 8: Commit** (sau khi người dùng đã chốt nhánh): `perf(marketdata): tải nhiều timeframe từ một lần đọc bucket`.

## Task 2: `BacktestSeriesLoader` dùng `loadSeriesSet`

**Package:** sửa `modules/backtest/application/BacktestSeriesLoader.java` (`application`); tạo test `modules/backtest/application/BacktestSeriesLoaderTest.java` (chưa có).

**Interface:**
- Tiêu thụ: `CandleQueryService#loadSeriesSet` (Task 1).
- Sinh ra: `BacktestSeriesLoader#load(InstrumentId, Setup, Rule, Instant, Instant): MultiSeries` — chữ ký giữ nguyên; kết quả giống trước.

- [ ] **Bước 1: Viết test thất bại.** `loadsAllRequiredTimeframesWithOneSeriesSetCall`: mock `CandleQueryService`, setup có rule dùng H4 và trigger H1; khẳng định gọi `loadSeriesSet` đúng 1 lần với khóa `{H1, H4, M15}` và `from` = `from − duration×(warmup+2)` của từng timeframe, và không gọi `loadSeries`.
- [ ] **Bước 2: Chạy để thấy fail.** `mvn -o test -Dtest=BacktestSeriesLoaderTest` → FAIL.
- [ ] **Bước 3: Sửa `load`** để dựng `Map<Timeframe, Instant>` từ `warmups` rồi gọi `loadSeriesSet` một lần. Giữ nguyên cách tính warmup.
- [ ] **Bước 4: Chạy test.** `mvn -o test -Dtest='BacktestSeriesLoaderTest,BacktestRunPreparerTest,BacktestDeterminismTest'` → PASS.
- [ ] **Bước 5: Commit:** `perf(backtest): tải series ban đầu bằng một lần đọc mỗi instrument`.

## Task 3: `InstrumentPass.reloadSeries` — chỉ tải timeframe cần, một lần đọc

**Package:**
- Tạo `modules/backtest/application/SeriesRequirement.java` (`application`; `record` mô tả timeframe cần và warmup, có `static from(Rule root, Setup setup)`); chuyển `collectWarmups`, `collectSequence` và `convertBars` từ `BacktestSeriesLoader` sang đây để `BacktestSeriesLoader` (≤ 400 dòng) và `InstrumentPass` dùng chung, không lặp lần thứ hai.
- Sửa `modules/backtest/application/InstrumentPass.java` (`reloadSeries`).
- Test: `modules/backtest/application/SeriesRequirementTest.java` (mới), `modules/backtest/application/InstrumentPassTest.java` (thêm).

**Interface:**
- Tiêu thụ: `CandleQueryService#loadSeriesSet`; `CompiledSetup#rule().root()`.
- Sinh ra: `SeriesRequirement#warmups(): Map<Timeframe, Integer>` (đã gồm trigger và M15 như `BacktestSeriesLoader` hiện làm).

- [ ] **Bước 1: Viết test thất bại — yêu cầu timeframe.** `SeriesRequirementTest`: rule đơn khung, rule đa khung (H1 + H4), rule `SequenceRule` (warmup cộng thêm `withinBars`) → map đúng như `BacktestSeriesLoader` cũ.
- [ ] **Bước 2: Viết test thất bại — reload không tải thừa.** Trong `InstrumentPassTest`: `reloadLoadsOnlyRequiredTimeframesInOneCall` (mock `CandleQueryService`, gọi `keepFull`, khẳng định `loadSeriesSet` được gọi đúng 1 lần với tập timeframe bằng yêu cầu của rule, không có `D1` nếu rule không dùng).
- [ ] **Bước 3: Viết test thất bại — kết quả lệnh không đổi.** `reloadedDetailsEqualInitialPassTrades`: lệnh chi tiết từ `keepFull` khớp (`signalTime`, `entryTime`, `exitTime`, `r`) với lệnh gọn của lần `run` đầu cho cùng ứng viên.
- [ ] **Bước 4: Chạy để thấy fail.** `mvn -o test -Dtest='SeriesRequirementTest,InstrumentPassTest'` → FAIL.
- [ ] **Bước 5: Tạo `SeriesRequirement`, sửa `BacktestSeriesLoader` dùng nó, sửa `reloadSeries`** gọi `loadSeriesSet` với đúng timeframe cần (warmup lấy từ `SeriesRequirement`, mốc `from`/`through` giữ cách tính hiện có).
- [ ] **Bước 6: Chạy test.** `mvn -o test -Dtest='SeriesRequirementTest,InstrumentPassTest,BacktestSeriesLoaderTest,BacktestDeterminismTest,BacktestEngineTest'` → PASS.
- [ ] **Bước 7: Commit:** `perf(backtest): tải lại chi tiết lệnh chỉ với timeframe rule cần`.

## Task 4: Chạy suite đầy đủ và đo lại

**Package:** không đổi code.

- [ ] **Bước 1: Chạy toàn bộ.** `mvn -o test` → toàn bộ pass (trước đó 990 test, 0 lỗi, 1 bị bỏ qua; số mới = 990 + test thêm).
- [ ] **Bước 2: Chạy e2e có timing.** Bật mongod local, đặt `MD_E2E_MONGODB_URI` và `MD_E2E_MONGODB_DB`, chạy `mvn -o test -Dtest='BacktestE2ETest#createsRunsInOneBatch*'`, lấy các dòng `BACKTEST_PHASE_COMPLETED` / `BACKTEST_EXECUTION_FINISHED` từ log.
- [ ] **Bước 3: So với số đo nền** ở đầu tài liệu và ghi bảng trước/sau vào cuối plan này. Nếu `window_portfolio_evaluation` còn > 25% tổng run hoặc `instrument_series_load` còn > 20% thì làm T5 hoặc T6; nếu không thì dừng, các task điều kiện không cần làm.
- [ ] **Bước 4: Dừng mongod** đã bật để đo.

## Task 5 (có điều kiện): song song hóa tải chi tiết theo instrument trong cùng cửa sổ

**Chỉ làm khi bước 3 của Task 4 nói còn nặng.** Package: sửa `modules/backtest/application/BacktestPortfolioEvaluator.java` (`application`), tạo `modules/backtest/application/command/EvaluationRange.java` (`record`: `from`, `to`, `initialEquity`, `windowIndex`) để `evaluate` (hiện 8 tham số, vượt giới hạn 4) còn ≤ 4 tham số khi cần thêm `ForkJoinPool`.

- [ ] **Bước 1: Viết test thất bại** `tradeRecordsAreIdenticalAndOrderedWhenInstrumentsReloadInParallel` (kết quả và thứ tự `TradeRecord` không đổi dù chạy song song; thứ tự theo `universe`).
- [ ] **Bước 2: Cài đặt** reload song song bằng `ForkJoinPool` của run (đã có trong `BacktestExecutionService`), ghép kết quả theo thứ tự `universe`.
- [ ] **Bước 3: Chạy** `BacktestEvaluator*Test`, `BacktestDeterminismTest`, e2e → PASS. Đo lại.

## Task 6 (có điều kiện): cache Caffeine cho series đã gộp

**Chỉ làm khi bước 3 của Task 4 nói tải series còn là điểm nghẽn** (quy tắc cache mục 9: chỉ thêm khi có luồng đọc nóng, có số đo). Package: port `modules/marketdata/domain/series/ResampledSeriesCache.java` (interface, `domain.series`), adapter `modules/marketdata/infrastructure/cache/CaffeineResampledSeriesCache.java` (`infrastructure.cache`, cạnh `CaffeineSeriesCache`), cấu hình giới hạn trong `modules/marketdata/infrastructure/config`. Khóa (instrument, timeframe, from, to); trọng số theo số nến; hủy khi `appendClosed`, `invalidate(instrument)` và khi backfill ghi bucket (revision `rev` đổi).

- [ ] Viết test: kết quả có cache bằng không cache; hủy cache khi bucket đổi; vượt giới hạn thì đẩy ra. Quyết định thiết kế chi tiết chốt sau khi có số đo của Task 4.

---

## Đối chiếu checklist review (mục 12 `be-code-structure-rules.md`)

**Core lib**
- [x] Không đổi `pom.xml`, không thêm thư viện; không `extends` base class.
- [x] Không thêm endpoint hay response mới; không đổi `ApiResponse`.
- [x] Mã lỗi: dùng nguyên `ValidationException`/`CommonErrorCode` hiện có trong `CandleQueryService`; không thêm mã mới.
- [~] Cache: **chỉ Task 6 và chỉ khi đo cho thấy cần** (đúng quy tắc "chỉ khi có luồng đọc nóng"); tên cache sẽ là hằng trong service.

**Cấu trúc**
- [x] Class đặt đúng bảng 2.2: logic thuần `SeriesAssembler` ở `domain.series`; use case ở `application`; `EvaluationRange` (T5) ở `application.command`; adapter cache (T6) ở `infrastructure.cache`.
- [x] Không import ngược chiều; không trả `Entity` ra API; module `backtest` vẫn lấy dữ liệu qua `CandleQueryService` của `marketdata`, không dùng repository của module khác.
- [x] Không quá 10 class cùng cấp mới; không lớp chỉ chuyển tiếp (`SeriesRequirement` gom logic dùng chung của hai nơi).
- [x] Không thêm endpoint danh sách.

**Đặt tên**
- [x] Hậu tố đúng bảng 4.1 (`…Assembler`, `…Requirement`, `…Range`); method dùng động từ chuẩn (`load…`, `to…`).
- [x] Hằng có đơn vị; không dùng tên bị cấm (`process`, `handle`, `execute`, `Helper`, `Manager`).

**Kích thước & tách method**
- [~] `CandleQueryService.loadSeriesSet` phải tách thành method ≤ 40 dòng ngay từ đầu; `evaluate` hiện 8 tham số là nợ có sẵn, chỉ sửa ở T5 nếu T5 được làm.
- [x] Không lặp đoạn code lần thứ 3: warmup chuyển về `SeriesRequirement`, `toSeries` về `SeriesAssembler`.

**Dễ đọc & an toàn**
- [x] Không thêm `Map<String, Object>` cho dữ liệu có hình dạng; dùng `Map<Timeframe, …>`, `record`.
- [x] Mapping viết tay; không `ObjectMapper` trong `modules/`.
- [x] Comment tiếng Việt, nói "tại sao" (ví dụ vì sao không đi qua `SeriesCache`).
- [~] Task 5 là job song song: phải qua `ForkJoinPool` có giới hạn của run, không `new Thread`.

**Thư viện bên thứ ba**
- [x] Không import thư viện ngoài ngoài `integrations/`; Caffeine (nếu T6) nằm ở `infrastructure.cache` như `CaffeineSeriesCache` đang có.

**Spring**
- [x] Constructor injection; không thêm `@Transactional`; thời điểm là `Instant`; không log secret.
- [x] Có unit test cho domain và service mới/đã sửa (mỗi task có test viết trước).

**Điểm lệch:** không có lệch cố ý. Hai ô `[~]` ghi rõ điều kiện áp dụng.

---

## Kết quả thực thi (2026-12-13)

Đo bằng `BacktestE2ETest#createsRunsInOneBatch*` (5 instrument × 4 năm, 20 candidate, 4 cửa sổ), cùng máy, mongod cục bộ.

| Giai đoạn | Trước (ms) | Sau T1–T3 | Sau T5 |
|---|---|---|---|
| `window_portfolio_evaluation` | 2.919 | 1.815 | 1.353 |
| `instrument_series_load` | 574 | 507 | 425 |
| `random_baseline` | 436 | 242 | 231 |
| **Tổng `BACKTEST_EXECUTION_FINISHED`** | **4.397** | **3.285** | **2.586** (−41%) |

Sau T6 (3 lần đo e2e: 2.594 / 2.360 / 2.560 ms, dao động ±10%): trong một run, lợi ích không tách khỏi nhiễu; lợi ích chính nằm ở các run lặp lại cùng khoảng thời gian (được chứng minh bằng test đọc Mongo đúng một lần, chưa đo thời gian tường).

Kiểm thử: `mvn test` = 1050 test, 0 lỗi, 41 skipped (các e2e cần Mongo ngoài), BUILD SUCCESS.

### Rulings
- **T3 (lệch plan):** không tách `SeriesRequirement` và vẫn nạp đủ 4 khung khi reload. Lý do: `CandidateTradeGenerator` đọc D1 để tính `htfTrend`/`volRegime`; bỏ D1 sẽ đổi `context` của chi tiết lệnh, vi phạm yêu cầu tất định (spec backtest.md §129). Phần lợi chính (một lần đọc bucket thay vì 4) vẫn lấy được qua `loadSeriesSet`. Chi phí nếu sai: bỏ lỡ phần resample thừa nhỏ.
- **T5:** song song hoá bằng `parallelStream` trong `ForkJoinPool` của run (engine bọc `evaluate(..., loadDetails=true)` trong `pool.submit`), không đổi chữ ký `evaluate` để mock trong test cũ vẫn dùng được. `EvaluationRange` không cần nữa.
- **T6 (làm lại theo hướng khác):** không cache series đã resample (khoá (instrument, tf, from, to) không trùng trong một run). Thay vào đó cache **bucket ngày** (`DayBucketCache` ở `marketdata/domain/series`, adapter `CaffeineDayBucketCache` ở `infrastructure/cache`, tối đa 8.000 ngày ≈ 64 MB) dùng trong `CandleQueryService.loadBuckets`. Bucket dùng lại được cho mọi khung, mọi `from`, nên các run/setup khác nhau trên cùng khoảng thời gian chỉ đọc Mongo một lần. Chỉ lưu ngày đã qua (ngày hiện tại còn nhận nến live); ngày không có dữ liệu lưu bucket rỗng. `CandleCommandService` xoá bucket của ngày vừa ghi (upsert, confirmGaps). Giới hạn là hằng số trong adapter (như `CaffeineSeriesCache`), chưa đưa vào `MarketDataProperties` (YAGNI). Rủi ro còn lại: cửa sổ rất hẹp giữa lúc đọc cũ và lúc ghi xoá cache cho ngày đã qua (chỉ backfill/sửa gap, hiếm); chi phí nếu sai: một bucket cũ tới khi bị xoá hoặc đẩy khỏi cache.
- **Môi trường đo:** `McpServerAutoConfiguration` hiện lỗi `Schema.validate` (xung đột networknt sau khi nâng Spring Boot 4.2) làm e2e không khởi động được context; khi đo tôi loại nó bằng `SPRING_AUTOCONFIGURE_EXCLUDE`. Đây là lỗi có sẵn từ commit upstream, chưa sửa.

### Đo chạy lặp (3 run liên tiếp, cùng context, cùng khoảng thời gian; mỗi cấu hình 1 mẫu)

| Run | Có cache bucket ngày (ms) | Tắt cache (ms) |
|---|---|---|
| 1 (nguội) | 2.353 | 3.192 |
| 2 | 1.141 | 1.705 |
| 3 | 1.002 | 1.563 |

Run 2–3 nhanh hơn run 1 ở cả hai cột một phần do JIT/làm nóng; chênh giữa hai cột (khoảng 30–35% mỗi run) là phần do cache. Mỗi ô chỉ một mẫu nên chỉ nên đọc như xu hướng.
