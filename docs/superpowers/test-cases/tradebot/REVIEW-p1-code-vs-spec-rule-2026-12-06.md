# Review code P1 (rule, setup, signal) theo spec và rule — 2026-12-06

- **Phạm vi:** `services/trade-bot-mcrs`, nhánh `feature/20261202_tradebot_service`, code chưa commit:
  - `modules/rule` (90 file), `modules/setup` (38), `modules/signal` (40);
  - `backtest/domain/simulation` (5).
- **Đối chiếu với:**
  - plan `docs/superpowers/plans/2026-12-04-tradebot-p1-rule-signal.md`, gồm cả các quyết định chốt ngày 2026-12-06;
  - spec `trade-bot-mcrs/{rule,setup,signal}.md`;
  - `docs/standards/rules/be-code-structure-rules.md`.
- **Test:** `mvnw test` cho 376 test chạy, 0 fail, 0 error, 1 skip.
- **Đường dẫn:** tính từ `src/main/java/com/lamld/tradebotmcrs/`.

## Tóm tắt

| Mức | Số | Ý chính |
|---|---|---|
| Cao | 3 | Khoá ghi toàn cục làm chậm quét; `strongestFilter` luôn chọn con cuối; SEQUENCE thiếu warmup nên bỏ sót tín hiệu |
| Trung bình | 6 | Insert signal và cursor không nguyên tử; tracker kẹt khi thiếu nến; I/O từng phần tử; compile lại setup mỗi tick; mã lỗi không có trong enum; thiếu test hiệu năng |
| Lệch rule | 7 | Method > 40 dòng, > 4 tham số, package > 10 class, phụ thuộc ngược trong domain, entity nhúng domain record… |
| Nhỏ | 6 | Lỗi `sl.bufferAtr` báo trùng, `exitPrice` lệch quy ước, trace thiếu bước SEQUENCE… |

**Làm đúng (đã kiểm):**
- Công thức R sau phí, MFE/MAE và cách đếm `maxBars` khớp quyết định 2026-12-06.
- `INVALIDATED` thắng `EXPIRED`.
- `StaleDataPolicy` đúng công thức §11.1.
- Cursor cập nhật có điều kiện `lastEvaluatedBar < bar`.
- Unique index của signal đúng §7.5.
- Preview giới hạn 5000 nến và timeout 10 s.
- Mã lỗi validate của setup/rule tách đúng.
- `NOT_APPROVED` không có instrument.
- Tiền tố facts: bỏ alias gốc với setup/ref, giữ alias gốc với `Node`.
- Quyền controller đúng bảng (`READ`, `DRAFT_WRITE`, `SERVICE`, `SERVICE_OR_ADMIN`).
- Không có import Spring/Mongo trong `domain`; networknt nằm trong `integrations/jsonschema` và có ArchUnit chặn.
- Controller không try/catch; file không BOM.

## Cao

### H1. Mọi lần ghi Mongo trong một request quét chạy tuần tự qua `ScanWriteGate`
- **Vị trí:** `modules/signal/application/ScanWriteGate.java:12`.
  - Mỗi request tạo một gate, không phải khoá toàn service.
  - Nhưng 8 luồng quét của cùng request dùng chung gate đó.
  - `commit` là `synchronized` và giữ khoá trong suốt lúc gọi `signalRepository.insert` hoặc `cursorRepository.advance`.
- **Hậu quả:**
  - Mỗi tick, mỗi cặp ghi ít nhất một cursor.
  - Với 20 setup × 100 mã là 2000 lần ghi xếp hàng một. Nếu mỗi lần mất 2–5 ms thì tổng là 4–10 s, vượt mục tiêu < 5 s của signal.md (mục Hiệu năng). Con số này là ước lượng, **chưa đo trên Mongo thật**.
  - Các cặp cuối dễ thành `SCAN_TIMEOUT`.
  - Test perf hiện có dùng repository giả (mock) nên không bắt được lỗi này (xem M6).
- **Sửa:**
  - Chỉ cần chặn "ghi sau khi đã trả response". Dùng `ReentrantReadWriteLock`: `commit` lấy read lock (cho phép nhiều luồng cùng lúc) và kiểm tra cờ `closed`; `close()` lấy write lock để chờ các lần ghi đang chạy rồi đóng cổng.
  - Hoặc dùng `AtomicBoolean` kết hợp đếm số lần ghi đang chạy.

### H2. `strongestFilter` luôn trả con cuối của `GROUP AND`
- **Vị trí:** `modules/rule/application/RulePreviewQueryService.java:256`.
- **Nguyên nhân:**
  - Code chọn con có `matched.size()` nhỏ nhất.
  - Theo phễu đã chốt, con k chỉ được đánh giá trên những nến mà con k−1 đã khớp, nên `matched` giảm dần qua các con.
  - Vì vậy min luôn rơi vào con cuối được gọi, không phụ thuộc bộ lọc nào thật sự mạnh.
- **Plan Task 9:** "con giữ ít nến nhất **so với con trước đó**", tức tỉ lệ `kept/of` nhỏ nhất.
- **Sửa:** so sánh `matched.size() / evaluated.size()` (bỏ qua con có `evaluated` = 0). Thêm test với chuỗi mà con giữa có tỉ lệ loại cao nhất.

### H3. SEQUENCE thiếu warmup nên trả `WARMUP` và bỏ sót tín hiệu
- **Vị trí:**
  - `modules/signal/application/SignalSeriesLoader.java:29-32`;
  - `modules/rule/application/RuleSeriesLoader.java:20-22`.
- **Nguyên nhân:**
  - Hai loader cộng warmup theo `AtomicRule.warmupBars()` của từng khung và bỏ qua `withinBars` của SEQUENCE.
  - Mỗi khung chỉ được nạp thêm `warmup + 2` nến.
  - Bước trước của sequence đánh giá tại `idx − W`. Lúc đó evaluator chỉ còn `warmup + 2 − W` nến, nên trả `WARMUP` và sequence không khớp.
  - `SequenceRule.warmupBars()` (dòng 28–30) có cộng `withinBars`, nhưng loader không dùng giá trị này.
- **Bị ảnh hưởng:** node khung kích hoạt có warmup > khoảng 298 − W, ví dụ EMA 200 (warmup 600) hay PIVOT lookback lớn; và mọi node khung lớn nằm trong sequence.
- **Hậu quả:** chạy thật thì bỏ sót tín hiệu mà không có cảnh báo gì; preview cũng bỏ sót.
- **Sửa:**
  - Trong `collect`, khi gặp `SequenceRule` thì cộng tổng `withinBars` (đổi sang số nến của khung node) vào warmup của node con.
  - Hoặc nạp theo `CompiledRule.warmupBars()` cộng hệ số đổi khung.
  - Thêm ca vào `LookaheadTruncationTest` hoặc test loader: sequence `W=10` có con EMA 200 trên khung kích hoạt.

## Trung bình

### M1. Insert signal và cập nhật cursor là hai lần ghi tách rời
- **Vị trí:** `modules/signal/application/SignalPairScanService.java:157-166`.
- **Diễn biến:** insert xong thì hết deadline, `advanceCursor` ném `CancellationException`, và cặp bị báo `ERROR SCAN_TIMEOUT`.
- **Hậu quả:**
  - Signal đã nằm trong DB nhưng response báo lỗi, và `updatedSignals` đếm thiếu.
  - Lần quét sau thì đúng (`DuplicateKey` → `ALREADY_SIGNALED`), nhưng kết quả trả cho job-service sai trạng thái.
- **Sửa:** gộp insert và cursor vào cùng một `writeGate.commit`. Đã insert thành công thì luôn trả `NEW_SIGNAL`, kể cả khi bước cursor bị huỷ.

### M2. Tracker kẹt vĩnh viễn khi giữa chừng thiếu nến
- **Vị trí:**
  - `modules/backtest/domain/simulation/TradeSimulator.java:62` (và dòng 72–79): gặp nến kích hoạt `incomplete` không phải nến cuối thì trả `Simulation.empty()`;
  - `SignalTrackCommandService.trackOutcome` (dòng 120–142) khi đó trả `entered`.
- **Hậu quả:**
  - Outcome không bao giờ kết thúc, signal bị theo dõi mãi.
  - `loadM15` nạp từ `entryOpen` tới hiện tại nên mỗi tick nạp nhiều hơn.
- **Sửa:**
  - Coi nến thiếu là chỗ dừng tạm: trả `OpenState` tới trước nến thiếu và chờ dữ liệu được bù.
  - Hoặc đặt mức tối đa, ví dụ quá `maxBars + signalExpiryBars` nến thì kết thúc với trạng thái lỗi dữ liệu.
  - Cần chủ dự án chọn một trong hai cách.

### M3. Tracker gọi DB lần lượt cho từng signal
- **Vị trí:** `modules/signal/application/SignalTrackCommandService.java:88-118`.
- **Hiện trạng:** mỗi signal tốn khoảng 5 lần đọc: `setupQueryService.find`, `instrumentQueryService.get`, `loadM15`, `loadTrigger`, rồi một lần ghi. Các signal xử lý tuần tự trong một luồng.
- **Rule vi phạm:** "không I/O từng phần tử trong vòng lặp lớn" (mục 8.8 và checklist 12).
- **Hậu quả:** vài trăm signal đang mở có thể ăn hết phần ngân sách còn lại của tick 90 s.
- **Sửa:** cache setup và instrument theo lô 100; nạp chuỗi theo mã một lần cho mọi signal cùng mã; tách bớt việc lên `signalScanExecutor`.
- **Phụ:** `trackOutcome` gọi simulator hai lần (`simulate` rồi `simulateOpen`, dòng 129–135). Nên trả một kết quả chung.

### M4. Mỗi lần quét đều compile lại setup và đọc instrument từng mã
- **Vị trí:**
  - `SignalScanCommandService.prepareSetup` → `SetupCompiler.compile` (`modules/setup/application/SetupCompiler.java:40-43`) gọi `instrumentQueryService.get` cho từng mã trong universe;
  - `SignalPairScanService.scan` (dòng 91) lại đọc instrument lần nữa.
- **Hậu quả:**
  - 20 setup × 100 mã thành khoảng 4000 lần đọc instrument mỗi tick, và preflight chạy tuần tự trên một luồng.
  - `RuleCompiler` **đã có** cache (`RuleCompiler.java:32-41`, khoá là `RuleNode` + `CompileOptions`). Nhưng `SetupCompiler` phải đọc instrument để dựng `CompileOptions` trước khi tới được cache, nên vẫn còn N+1.
- **Sửa:**
  - Đọc instrument của cả request theo lô, một lần, rồi truyền cho cả preflight lẫn `SignalPairScanService` (thôi đọc lại theo từng cặp).
  - Giữ cache của `RuleCompiler`, vì khoá của nó đã gồm `InstrumentInfo` của universe.
  - Không cache `CompiledSetup` chỉ theo `code@version`: khi `allowShort`/`tickSize` của instrument đổi, hoặc rule được `REF` tới thay đổi trạng thái, cache sẽ cho kết quả sai.

### M5. Hai mã lỗi chưa có trong `TradeBotErrorCode`; `SCAN_TIMEOUT` viết chuỗi tay
- **Vị trí:**
  - `modules/signal/application/SignalScanCommandService.java:144` (`"SETUP_UNIVERSE_EMPTY"`);
  - `SignalScanCommandService.java:154` (`"INSTRUMENT_NOT_IN_UNIVERSE"`);
  - `SCAN_TIMEOUT` đã có trong enum, nhưng code viết chuỗi tay ở 8 chỗ (dòng 82, 240, 247, 262, 269, 273, 302 và `PipelineTickCommandService.java:133`).
- **Rule vi phạm:** mục 8.7, "chuỗi mã đã công bố là hợp đồng với client".
- **Sửa:**
  - Thêm hai mã đầu vào enum (hoặc thôi trả chúng).
  - Dùng `TradeBotErrorCode.SCAN_TIMEOUT.code()` thay chuỗi viết tay.
  - Ghi hai mã mới vào plan/spec §11.1.
  - Đã chốt 2026-12-06: trả lỗi theo từng cặp (xem mục Quyết định).

### M6. Test perf không đo chi phí DB; thiếu `RuleRepositoryTest`
- **Đã có test perf:** `SignalScanCommandServiceTest.java:307` gắn `@Tag("perf")`, quét 20 setup × 100 mã dưới 5 s. (Bản review đầu ghi "chưa có" là **sai**.)
- **Nhưng test đó chưa đủ:**
  - Repository và `setupCompiler` đều là mock, nên test không đo được chi phí ghi Mongo (H1) và đọc instrument (M4).
  - Nên thêm một biến thể chạy trên Mongo thật (Testcontainers / `TestMongoDatabase`).
- **Còn thiếu:** Task 7 `RuleRepositoryTest` để kiểm index unique `{code, version}` trên Mongo thật.

## Lệch rule `be-code-structure-rules.md`

| # | Rule | Vị trí | Ghi chú |
|---|---|---|---|
| R1 | Method ≤ 40 dòng | `TradeSimulator.simulateInternal` 106 dòng (`backtest/domain/simulation/TradeSimulator.java:25`); `SignalPairScanService.scan` 60 dòng (`:83`); `ParamPath.applyNode` 59 dòng (`rule/domain/compile/ParamPath.java:131`); `RulePreviewQueryService.evaluate` 50 dòng (`:174`); `SetupCompiler.validateFields` 41 dòng | `simulateInternal` nên tách: kiểm vào lệnh, duyệt M15 trong một nến, đóng theo thời gian |
| R2 | ≤ 4 tham số, nhiều hơn thì gom `record` | `SignalPairScanService.createSignal` 12 tham số (`:144`); `TradeSimulator.trade` 12 (`:165`); `SignalScanCommandService.submit` 7; `RulePreviewQueryService.evaluate` 7; `PivotLevelTouchEvaluator.selectTouch` 7; `SignalTrackCommandService.updateTracking` 7; `RuleSeriesLoader.load` 7; `SignalSeriesLoader.load` 7; `SetupSignalEvaluation.evaluate` 7; khoảng 25 method khác có 5–6 tham số | Gom thành `ScanPairContext(compiled, instrument, command, asOf, gate, cache)`, `TradeExit(...)`… |
| R3 | Controller nhiều query param thì gom record | `SignalController.search` có 7 tham số: 6 `@RequestParam` và `Pageable` (`signal/api/SignalController.java:33`) | Đã có mẫu `RuleListQuery`; nên tạo `SignalListQuery` |
| R4 | ≤ 10 class cùng cấp (mục 2.4) | `rule/domain/model` 16 class; `rule/application` 11 class | Tách `domain/model/spec/` (`RuleSpec*`, `RuleNode`, `RuleDefinition`, `RuleOrigin`) và `application/preview/` |
| R5 | Hướng phụ thuộc | `rule/domain/indicator/MarketContextCalculator.java:12-18` gọi `evaluator.filter.HtfTrendEvaluator`/`VolRegimeEvaluator`, tức indicator phụ thuộc evaluator | **Nên sửa** (không phải vi phạm mục 2.3, vì mục đó nói về hướng giữa các tầng). Hai package `indicator` và `evaluator` phụ thuộc vòng nhau. Đảo chiều: đặt logic tính trend/regime ở indicator, evaluator gọi indicator |
| R6 | Mapping tay, entity không lộ domain | `SignalEntity` nhúng thẳng `Signal.SetupVersion`, `SignalPlan`, `SignalContext`, `SignalOutcome` (`signal/infrastructure/persistence/SignalEntity.java:36-45`); `SignalRepositoryImpl.updateTracking` ghi `signal.outcome()` (record domain) vào Mongo (`:54`) | **Nên sửa** (rủi ro schema, không phải vi phạm bắt buộc: entity vẫn có `from`/`toDomain` viết tay ở cấp ngoài). Đổi tên field trong domain record sẽ đổi luôn schema DB mà không ai biết. Nên có record lồng riêng cho persistence |
| R7 | Dùng mã lỗi đúng nghĩa | `RuleCommandService.create` hết 3 lần thử version thì ném `RULE_STATE_INVALID` (`rule/application/RuleCommandService.java:64`) | Status 409 đúng, chỉ sai nghĩa mã: `RULE_STATE_INVALID` đã chốt cho chuyển trạng thái. Nên dùng mã mặc định `COMMON_409` hoặc thêm mã riêng |

## Nhỏ

- **N1.** Lỗi `sl.bufferAtr` báo hai lần khi SL `FACT` và giá trị ngoài khoảng (`setup/application/SetupCompiler.java`, trong `validateStopLoss`: nhánh `FACT` và khối `if (type != ATR && bufferAtr != null)`).
- **N2.** `outcome.entryPrice` là giá gộp, nhưng `exitPrice` đã cộng trượt giá (`TradeSimulator.trade`, `exitFill`). Nên thống nhất: lưu cả hai là giá gộp, vì R đã trừ phí riêng.
- **N3.** `TracingRule` không trace con của `SEQUENCE` (`rule/domain/compile/TracingRule.java:45-47`), nên `nodes[]` trong preview thiếu các bước của sequence. `nodes` cũng sắp theo alias thay vì theo thứ tự trong cây.
- **N4.** Context `htfTrend` biến `FLAT` thành `UNKNOWN` (`HtfTrendEvaluator.defaultTrend`). Với `minDistanceAtr = 0` thì hiếm gặp, nhưng về nghĩa thì sai: dữ liệu có đủ, chỉ là trend phẳng.
- **N5.** Swing SL/TP gặp nến `NaN` trong lookback thì ra `REJECTED_GUARD` thay vì `DATA_GAP` (`setup/domain/exit/ExitPlanResolver.java`, `swingStop`/`swingTarget`).
- **N6.** Preview yêu cầu `from < to` nghiêm ngặt (`RulePreviewQueryService.validateRange`), trong khi đã chốt `from <= openTime <= to`. `from == to` (xem đúng một nến) đang bị từ chối.

## Nhật ký sửa review

- **2026-12-06, sau phản hồi đối chiếu:**
  - H1: nói rõ gate là theo từng request; con số 4–10 s là ước lượng.
  - M4: `RuleCompiler` đã có cache; không nên cache `CompiledSetup` chỉ theo `code@version`.
  - M5: `SCAN_TIMEOUT` đã có trong enum, chỉ bị viết chuỗi tay.
  - M6: sửa nhận định sai — test perf đã có nhưng dùng mock.
  - R3: số tham số là 6 `@RequestParam` + `Pageable`.
  - R7: chỉ sai nghĩa mã, status đúng.
  - R5, R6: hạ xuống mức "nên sửa", không phải vi phạm bắt buộc.

## Quyết định của chủ dự án (2026-12-06)

Đã ghi vào plan, mục "Chốt sau review code P1".

| Mục | Quyết định |
|---|---|
| M5 | Thêm `SETUP_UNIVERSE_EMPTY` và `INSTRUMENT_NOT_IN_UNIVERSE` vào enum; mọi `errorCode` lấy từ enum |
| M2 | Giữ `OPEN` chờ bù dữ liệu. Quá `maxBars` nến kích hoạt mà vẫn thiếu thì kết thúc với `outcome.state=DATA_GAP`, `r=null` |
| N2 | `entryPrice` và `exitPrice` đều lưu giá gốc; chi phí chỉ nằm trong `r` |
| N4 | `htfTrend` có thêm giá trị `FLAT`; `UNKNOWN` chỉ khi thiếu dữ liệu D1 |
| N6 | Cho phép `from == to` |

## Đề xuất thứ tự sửa

1. **H1, M1:** cùng file, sửa cổng ghi.
2. **H3:** sửa loader.
3. **H2:** sửa `strongestFilter`.
4. **M4, M3:** cache, kèm thêm test hiệu năng M6.
5. **M5:** cần chủ dự án chốt hai mã lỗi.
6. **M2:** cần chủ dự án chọn cách xử lý.
7. **R1–R7, N1–N6.**
