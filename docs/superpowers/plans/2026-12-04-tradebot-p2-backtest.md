# trade-bot-mcrs Phase 2: backtest, walk-forward, phân tích, báo cáo, duyệt setup — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Chạy backtest QUICK và WALK_FORWARD tất định qua hàng đợi Mongo, chấm verdict theo ngưỡng ổn định, phân tích lệnh thua, xuất báo cáo, và cho người dùng duyệt/tắt setup dựa trên run đạt.

**Architecture:** Module `backtest` (simulation, metrics, search, runner, experiment/run API), `analysis` (loss-analysis, leaderboard, compare), `report` (port `ReportRenderer`, Thymeleaf ở `integrations/thymeleaf`), mở rộng `setup` (approve/disable, live-vs-backtest, summary). Tính toán hai pha theo §12.6: pha theo mã sinh danh sách lệnh gọn cho mọi ứng viên, pha tài khoản chung giả lập song song trên `ForkJoinPool` giới hạn.

**Tech Stack:** Java 21, Spring Boot 3.5, Spring Data MongoDB, core 1.0.0, Thymeleaf (chỉ `integrations/thymeleaf`), JUnit 5, Testcontainers Mongo 7.

**Spec:** `docs/superpowers/specs/tradebot/trade-bot-mcrs/backtest.md` (§7.6–7.8, §12), `aijob.md` §13.3–13.6, `setup.md` API-001, `README.md` §15, §19, §21 mục 3.

**Phụ thuộc:** P0 và `2026-12-04-tradebot-p1-rule-signal.md` xong (`SetupCompiler`, `CompiledSetup`, `ExitPlanResolver`, `TradeSimulator`, `CostModel`, `SimTrade`, `MarketContextCalculator`, `ParamPath`, `SearchRange`, `SignalScanCommandService`).

**Nhánh:** `feature/20261202_tradebot_service` trong `services/trade-bot-mcrs`.

## Global Constraints

- Simulator chung với quét (P1 `TradeSimulator`): `NEXT_OPEN`; phí `feeBps` hai chiều, trượt giá `slippageBps` bất lợi; SL trước TP trong cùng nến; gap khi đang giữ → khớp giá mở; một vị thế mỗi (setup, mã).
- Tài khoản chung: vốn 10 000, rủi ro 1% vốn hiện tại, tối đa 10 vị thế, ưu tiên tín hiệu sớm rồi thứ tự universe, mark-to-market theo close nến kích hoạt.
- Walk-forward mặc định 24/6/6 `ROLLING`; dò ngẫu nhiên tối đa 200 bộ, seed cố định, thử hết khi tổng tổ hợp ≤ 200; chọn Calmar tài khoản chung đoạn huấn luyện với `minTradesTrain` 30; tối đa 6 tham số dò.
- Ngưỡng mặc định (ngoài mẫu): `oosYears ≥ 3`, `totalTrades ≥ 100`, `profitableInstrumentsPct ≥ 70` (mẫu số: mã ≥ 5 lệnh ngoài mẫu và ≥ 2 cửa sổ kiểm tra), `maxDrawdownPct ≤ 20`, `cagrPct ≥ 15`, `worstYearPct ≥ −10`.
- Độ ổn định tham số = `clamp(1 − mean(CV), 0, 1)`, cảnh báo < 0.6, không chặn duyệt.
- Hàng đợi: claim `findOneAndUpdate` QUEUED→RUNNING, lease 2 phút, gia hạn 30 s, lease hết → QUEUED tối đa 2 lần rồi FAILED; `workerSlots` 2; `ForkJoinPool(max(1, cores − 2))` mỗi job; timeout 60 phút; huỷ được.
- Ngân sách experiment: 200 run, tối đa 4 QUEUED+RUNNING; vượt → `429 BUDGET_EXCEEDED`.
- Tất định: cùng `setup@version`, search space, seed, `engineVersion`, `dataFingerprint` → kết quả giống byte-for-byte (so JSON đã sắp khoá).
- Chỉ lưu lệnh ngoài mẫu của bộ được chọn (`backtest_trades`, nén zstd).
- Duyệt: chỉ `TRADE_BOT_ADMIN`; rào chắn §13.3; `force=true` bỏ rào chắn nhưng vẫn audit; tạo phiên bản mới `APPROVED` với `liveParams`, phiên bản `APPROVED` cũ → `DISABLED`.
- Quyền: đọc → `READ`; tạo experiment/run/note/report → `DRAFT_WRITE` (ADMIN, AI); huỷ run → `OPERATE` hoặc `AI`; ghi đè ngân sách → `ADMIN`; approve/disable → `ADMIN`.

## Review Focus

1. Run QUICK được gửi vào approve → 422 rõ lý do, không 500. Task 10 test.
2. Run bị huỷ giữa pha tài khoản chung → ForkJoin task dừng (kiểm cờ huỷ mỗi ứng viên), trạng thái `CANCELLED`, không ghi `backtest_trades` dở dang. Task 6 test.
3. Universe có mã không đủ dữ liệu cho bất kỳ cửa sổ nào → mã đó 0 cửa sổ, không làm hỏng run; nếu không mã nào đủ → `FAILED` với `NO_ELIGIBLE_WINDOW`. Task 4 test.
4. Hai worker (hai pod) cùng claim → chỉ một thắng; lease hết hạn do GC dài → job được trả QUEUED, `attempts` tăng. Task 6 test.
5. Search space có tham số kiểu enum (`touchMode`) dùng `values` → sampler sinh đúng giá trị chuỗi, đường dẫn áp vào `paramOverrides`. Task 4 test.

## Quyết định trong plan (README §21 mục 3, cần chủ dự án rà)

- **Bản đồ độ nhạy** (`result.sensitivity`): lấy từ chỉ số các ứng viên của **cửa sổ huấn luyện mới nhất** (không chạy thêm). Mỗi tham số dò: chia giá trị thành tối đa 10 nhóm, mỗi nhóm `{from, to, count, meanCalmar, maxCalmar}`. Hai tham số đầu của search space thêm lưới 2 chiều `{x, y, cells[[meanCalmar|null]]}`. Web P5 vẽ heatmap từ đây.
- **Mốc ngẫu nhiên** (`result.randomBaseline`): với mỗi mã, sinh lại đúng số lệnh ngoài mẫu tại thời điểm vào ngẫu nhiên (seed = run seed), cùng hướng, SL theo `slAtr` của lệnh thật tương ứng, TP cùng `rr`, cùng `maxBars`; lặp 20 lần; báo `expectancyMean`, `expectancyP95`, và `beatsBaseline = expectancyOOS > expectancyP95`. Chỉ cảnh báo, không vào verdict.
- **Đoạn giữ lại** (`walkForward.holdoutMonths`, mặc định 0 = tắt): khi > 0, cắt `holdoutMonths` cuối khỏi walk-forward; `liveParams` lấy từ cửa sổ huấn luyện mới nhất kết thúc trước holdout; chạy một lần trên holdout, báo `result.holdout` (metrics). Không vào verdict. Bật mặc định thì `liveParams` không còn "kết thúc ở cuối dữ liệu" như §12.4, nên để tắt.
- **Đếm phương án đã thử**: `experiments.variantsTried` = tổng `candidatesTried` của mọi cửa sổ mọi run (WF) + số run QUICK; `distinctSetupVersions`. Hiện ở leaderboard, báo cáo experiment và cảnh báo trong verdict (`warnings: ["MANY_VARIANTS_TRIED"]` khi > 1000).


### Chốt khi viết test case P2 (2026-12-07, mã BT-Q trong `test-cases/tradebot/30-backtest.md`)

| Mã | Quyết định | Task |
|---|---|---|
| BT-Q1 | `exitReason` thoát theo thời gian là `TIME_EXIT` ở mọi nơi (enum chung với quét); `backtest.md` §7.8 đã sửa. | 3, 5, 8 |
| BT-Q2 | Tín hiệu `INVALIDATED` không lưu lệnh, không tính chỉ số; đếm `result.skipped.invalidated` theo mã. | 3, 5 |
| BT-Q3 | Lỗ hổng dữ liệu khi đang giữ lệnh: bỏ lệnh, đếm `result.skipped.dataGap` theo mã; run không `FAILED`. | 3, 5 |
| BT-Q4 | CAGR theo số ngày của khoảng (OOS: từ đầu đoạn test đầu tới hết đoạn test cuối, gồm hai đầu; QUICK: `period`); `oosYears` = tổng tháng test / 12; vốn OOS lãi kép nối tiếp qua các cửa sổ. | 1, 5 |
| BT-Q5 | Lệnh thua = `r < 0`; `longestLosingStreak` theo thứ tự `exitTime` rồi thứ tự universe, lệnh `r = 0` cắt chuỗi. | 1, 8 |
| BT-Q6 | `context.hourUtc`, `dow` theo `signalTime`; `exitTime` = thời điểm đóng nến cuối; `maeR` không cắt ở SL; giá = EMA200 → `htfTrend UP`; ATR/giá không đổi → `volRegime MID`; thiếu dữ liệu → `UNKNOWN`. | 3 |
| BT-Q7 | `liveParams`: chạy thêm một lần chọn tham số trên `trainMonths` cuối dữ liệu (hoặc kết thúc trước holdout), không có đoạn test, ghi `liveParamsWindow`; không ứng viên nào đủ `minTradesTrain` → `liveParams = null`, duyệt trả `APPROVAL_VERDICT_FAILED`. Lệnh holdout không lưu, chỉ metrics. | 5, 10 |
| BT-Q8 | Experiment `CLOSED` → 409 `EXPERIMENT_CLOSED`; hạ `maxRuns` dưới `used` → 400; huỷ/`FAILED` không hoàn ngân sách; `variantsTried` chỉ tính run `DONE`; QUICK kèm `searchSpace` → 400 `SEARCH_SPACE_INVALID`; `NO_ELIGIBLE_WINDOW` kiểm khi chạy; đếm đồng thời atomic. | 6, 7 |
| BT-Q9 | Hoà Calmar: chọn ứng viên chỉ số nhỏ nhất; leaderboard hoà: `createdAt` tăng rồi `runId`. | 5, 8 |
| BT-Q10 | `live30d` chỉ signal của bản từng `APPROVED`; `latestRun` là run mới nhất bất kể trạng thái; leaderboard `PASS` gồm QUICK (kèm warning); live-vs-backtest so với run của bản `APPROVED` hiện tại (hoặc gần nhất), chưa từng duyệt → 200 `live` rỗng, `backtestOos = null`. | 8, 10, 11 |
| BT-Q11 | Báo cáo HTML: mỗi mục có `id` cố định `summary`, `equity`, `drawdown`, `per-instrument`, `per-year`, `per-window`, `param-stability`, `sensitivity`, `random-baseline`, `holdout`, `loss-analysis`; experiment thêm `intent`, `variants`, `leaderboard`, `notes`. | 9 |
| BT-Q12 | Experiment sắp `createdAt` giảm; trades sắp `entryTime` rồi thứ tự universe; `minR`/`maxR` gồm biên, `minR > maxR` → 400; trades/compare/loss-analysis của run chưa `DONE` → 422 `RUN_NOT_DONE`; `dims` thiếu → đủ 10 chiều, chỉ nhận camelCase; chỉ trả bucket có lệnh; `REPORT_NOT_FOUND` 404; universe có mã lạ → 404 `INSTRUMENT_NOT_FOUND`; `minTradesTrain` ở `search`; audit `EXPERIMENT_BUDGET_OVERRIDE`; CV dùng độ lệch chuẩn tổng thể; Calmar vô cực trả `null` kèm cờ; mẫu số `profitableInstrumentsPct` = 0 → check trượt; `q` của summary không phân biệt hoa thường, sắp `code` tăng; QUICK `liveParams = null`. | 1, 5, 7, 8, 9, 11 |
| BT-Q13 | Run thiếu `period`: từ ngày dữ liệu chung sớm nhất của universe tới ngày đóng cửa gần nhất; ghi `period` thực tế vào run. | 6 |
| BT-Q14 | Gap khi đang giữ lệnh khớp giá mở (§12.1); giá vào đã vượt SL/TP → `INVALIDATED`; README §19 mục 2 đã sửa. | 3 |
| BT-Q15 | Seed P3 (`02-test-data.md` §40) cập nhật theo entity P2 sau khi code P2 xong; giữ số liệu tính tay nhóm 40. | 12 |
| BT-Q16 | Mã đủ dữ liệu cho cửa sổ: chỉ warmup của cây rule và chỉ báo thoát trên khung kích hoạt; chiều bối cảnh thiếu dữ liệu trả `UNKNOWN`, không chặn. | 4 |
| BT-Q17 | Run chưa `DONE` bỏ check verdict; run không tồn tại → 404 `RUN_NOT_FOUND`; đúng 30 ngày là đạt, so `finishedAt`; `reason` bắt buộc cả khi `force`; run không có `liveParams` → giữ tham số gốc; cho duyệt lại cùng bản nguồn; tắt khi không có bản `APPROVED` → 404 `SETUP_NOT_FOUND`; `reason` tắt bắt buộc (400). | 10 |

---

### Task 1: Chỉ số, ngưỡng và verdict

**Package:** `modules.backtest.domain.metrics`, `modules.backtest.domain.model`.

**Files:**
- Create: `domain/metrics/{PerformanceCalculator,PerformanceMetrics,YearMetrics,EquityPoint,VerdictPolicy,Verdict,VerdictCheck,ParamStabilityCalculator}.java`
- Create: `domain/model/{Criteria,WalkForwardConfig,SearchConfig,BudgetConfig}.java` với `static DEFAULT`
- Create: `modules/backtest/api/CriteriaCatalogController.java` (`GET /v1/catalog/criteria-defaults`, READ)
- Test: `PerformanceCalculatorTest`, `VerdictPolicyTest`, `ParamStabilityCalculatorTest`, `CriteriaCatalogControllerTest`

**Interfaces:**
- Produces:
  - `record PerformanceMetrics(int trades, double winRatePct, double expectancyR, double totalR, double profitFactor, double cagrPct, double maxDrawdownPct, double calmar, int longestLosingStreak, double avgBarsHeld, Map<ExitReason,Integer> exitReasons, List<YearMetrics> perYear)`; `record YearMetrics(int year, double returnPct, double maxDdPct, int trades)`.
  - `PerformanceCalculator.fromEquity(List<EquityPoint> curve, List<SimTrade> trades): PerformanceMetrics` — CAGR theo số ngày thực của đường vốn; maxDD trên đường mark-to-market; Calmar = CAGR / maxDD (maxDD = 0 → `Double.POSITIVE_INFINITY` khi CAGR > 0, 0 khi CAGR ≤ 0; ghi lý do trong comment).
  - `PerformanceCalculator.perInstrument(List<SimTrade> trades, double riskPct): PerformanceMetrics` — tài khoản ảo riêng mỗi mã.
  - `record Criteria(double oosYears, int totalTrades, double profitableInstrumentsPct, int minInstrumentTrades, int minInstrumentWindows, double maxDrawdownPct, double cagrPct, double worstYearPct)`; `DEFAULT` đúng bảng §12.5 (5 lệnh, 2 cửa sổ).
  - `VerdictPolicy.evaluate(OosSummary oos, Criteria c): Verdict`; `record VerdictCheck(String name, double threshold, double actual, boolean pass)`; `record Verdict(boolean pass, List<VerdictCheck> checks, List<String> warnings)`; `record OosSummary(PerformanceMetrics portfolio, List<InstrumentOos> perInstrument, double oosYears)`; `record InstrumentOos(InstrumentId id, int trades, int testWindows, PerformanceMetrics metrics)`.
  - `ParamStabilityCalculator.score(Map<String, List<Double>> chosenByParam): ParamStability` — CV từng tham số (tham số chuỗi: CV = 1 − tần suất giá trị phổ biến nhất); `record ParamStability(Map<String, ParamCv> byParam, double score)`.
  - `GET /v1/catalog/criteria-defaults` → `{criteria, walkForward, search, budget}` mặc định.

- [x] **Step 1: Test** — đường vốn tính tay (3 lệnh, 2 năm) → CAGR, maxDD, Calmar, PF, chuỗi thua; mỗi check của verdict một ca đạt/không đạt sát ngưỡng (bằng ngưỡng = đạt); mẫu số `profitableInstrumentsPct` loại mã 4 lệnh hoặc 1 cửa sổ; stability với giá trị [150,160,140] cho CV đúng; điểm < 0.6 sinh warning `LOW_PARAM_STABILITY`.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(backtest): performance metrics, verdict and criteria defaults"`

### Task 2: Tài khoản chung

**Package:** `modules.backtest.domain.simulation`.

**Files:**
- Create: `domain/simulation/{PortfolioSimulator,CompactTrade,PortfolioResult}.java`
- Test: `PortfolioSimulatorTest`

**Interfaces:**
- Produces:
  - `record CompactTrade(int instrumentOrder, long signalTime, long entryTime, long exitTime, double entry, double sl, double exit, double r, long[] markTimes, double[] markCloses)` — đủ để mark-to-market.
  - `PortfolioSimulator.run(List<CompactTrade> trades, double initialEquity, double riskPct, int maxConcurrent, long from, long to): PortfolioResult` — sắp theo `(entryTime, instrumentOrder)`; quá `maxConcurrent` → `taken=false`; khối lượng = `riskPct × equity_tại_entry / |entry − sl|`; equity cập nhật theo mark close; `record PortfolioResult(List<EquityPoint> curve, boolean[] taken, PerformanceMetrics metrics)`.

- [x] **Step 1: Test** — 11 lệnh cùng giờ → lệnh thứ 11 `taken=false`; cùng `entryTime` ưu tiên `instrumentOrder` nhỏ; lãi kép: sau lệnh +2R vốn tăng 2%, lệnh kế rủi ro 1% của vốn mới; MTM làm maxDD tính cả lỗ chưa chốt.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(backtest): shared-account portfolio simulator"`

### Task 3: Pha theo mã — sinh lệnh cho mọi ứng viên

**Package:** `modules.backtest.domain.simulation`.

**Files:**
- Create: `domain/simulation/{InstrumentPass,CandidateTrades,Candidate}.java`
- Test: `InstrumentPassTest`

**Interfaces:**
- Consumes: `SetupCompiler`, `ParamPath.apply`, `ExitPlanResolver`, `TradeSimulator`, `MarketContextCalculator`, `CandleQueryService.loadSeries`.
- Produces:
  - `record Candidate(int index, Map<String,Object> params)`.
  - `InstrumentPass.run(Setup setup, List<Candidate> candidates, InstrumentId id, MultiSeries series, CostModel cost, long from, long to, BooleanSupplier cancelled): CandidateTrades` — mỗi ứng viên: compile cây đã áp tham số (cache theo hash params), duyệt nến kích hoạt `[from,to)`, một vị thế tại một thời điểm, tạo `CompactTrade` + `SimTrade` + facts + context (`htfTrend`, `volRegime`, `slAtr`, `hourUtc`, `dow`); kiểm `cancelled` mỗi ứng viên. `CandidateTrades` giữ `Map<Integer, List<CompactTrade>>` theo ứng viên và (cho bộ cuối) bản đầy đủ khi được yêu cầu `keepFull(candidateIndex, windowRange)`.
  - Mã chỉ được tính trong khoảng nó có đủ dữ liệu + warmup (trả `eligibleFrom`).

- [x] **Step 1: Test** — tín hiệu khi đang giữ lệnh bị bỏ qua; hai ứng viên khác `tp.ratio` cho exit khác nhau trên cùng chuỗi; huỷ giữa chừng dừng sau ứng viên hiện tại; kết quả không phụ thuộc thứ tự xử lý mã.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(backtest): per-instrument candidate trade generation"`

### Task 4: Kế hoạch walk-forward và dò ngẫu nhiên

**Package:** `modules.backtest.domain.search`.

**Files:**
- Create: `domain/search/{WalkForwardPlanner,WalkForwardWindow,RandomSearchSampler}.java`
- Test: `WalkForwardPlannerTest`, `RandomSearchSamplerTest`

**Interfaces:**
- Produces:
  - `record WalkForwardWindow(int index, YearMonth trainFrom, YearMonth trainTo, YearMonth testFrom, YearMonth testTo)`.
  - `WalkForwardPlanner.plan(LocalDate from, LocalDate to, WalkForwardConfig cfg): List<WalkForwardWindow>` — ROLLING 24/6/6; bỏ cửa sổ có đoạn kiểm tra vượt `to`; `holdoutMonths > 0` cắt trước.
  - `WalkForwardPlanner.eligible(WalkForwardWindow w, Instant instrumentDataStart, int warmupBars, Timeframe tf): boolean`.
  - `RandomSearchSampler.sample(Map<String, SearchRange> space, Map<String,ParamSpec> specs, int maxCandidates, long seed): List<Candidate>` — `SplittableRandom(seed)`; tổng tổ hợp ≤ max → liệt kê hết theo thứ tự từ điển; ngược lại lấy mẫu không lặp; số nguyên làm tròn theo `step`; `values` giữ kiểu (chuỗi/số). Thứ tự ổn định.

- [x] **Step 1: Test** — 2020-01..2026-12 với 24/6/6 → số cửa sổ đúng và cửa sổ cuối kết thúc ≤ `to`; mã niêm yết 2023 chỉ đủ cửa sổ từ 2025; cùng seed hai lần → danh sách giống hệt; 3×4 = 12 tổ hợp ≤ 200 → đủ 12; `touchMode: {values:["WICK","CLOSE"]}` sinh chuỗi; không trùng ứng viên.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(backtest): walk-forward planner and seeded random search"`

### Task 5: Động cơ backtest QUICK và WALK_FORWARD

**Package:** `modules.backtest.domain`, `modules.backtest.application`.

**Files:**
- Create: `domain/model/{BacktestRun,RunMode,RunStatus,RunResult,WindowResult,RunProgress}.java` (`RunMode`, `RunStatus` ở `domain/type`)
- Create: `application/BacktestEngine.java`, `application/DataFingerprintCalculator.java`
- Create: `domain/metrics/{SensitivityCalculator,RandomBaselineCalculator}.java`
- Test: `BacktestEngineTest`, `BacktestDeterminismTest`, `SensitivityCalculatorTest`, `RandomBaselineCalculatorTest`

**Interfaces:**
- Produces:
  - `BacktestEngine.run(BacktestRun run, ProgressSink sink, BooleanSupplier cancelled): RunResult` với `interface ProgressSink { void report(String phase, int pct); }`.
    - QUICK: một ứng viên (params mặc định), cả khoảng, portfolio + per-instrument + per-year; verdict vẫn tính nhưng gắn warning `QUICK_NOT_APPROVABLE`.
    - WALK_FORWARD: plan → sample (mỗi cửa sổ cùng danh sách ứng viên) → pha theo mã (Task 3) cho toàn khoảng → mỗi cửa sổ: pha tài khoản chung song song mọi ứng viên trên đoạn train (ForkJoinPool truyền vào), chọn Calmar cao nhất với `trades ≥ minTradesTrain` (không ứng viên nào đủ → cửa sổ ghi `bestParams=null`, test bỏ trống) → chạy bộ chọn trên đoạn test → ghép OOS → verdict, `paramStability`, `liveParams` (cửa sổ train mới nhất kết thúc ở cuối dữ liệu hoặc trước holdout), `sensitivity`, `randomBaseline`, `holdout`.
    - `RunResult(PerformanceMetrics portfolio, List<InstrumentResult> perInstrument, List<YearMetrics> perYear, List<WindowResult> perWindow, ParamStability paramStability, Map<String,Object> liveParams, Verdict verdict, Sensitivity sensitivity, RandomBaseline randomBaseline, PerformanceMetrics holdout, List<TradeRecord> oosTrades)`.
  - `DataFingerprintCalculator.compute(List<InstrumentId> universe, LocalDate from, LocalDate to): String` — SHA-256 của chuỗi `(instrument|ngày|n|rev)` sắp theo khoá.
  - `engineVersion` = hằng `BacktestEngine.VERSION = "1.0.0"` (tăng khi đổi logic).

- [x] **Step 1: Test engine** (fixture 3 mã × 3 năm H1) — QUICK cho cùng lệnh như `SignalScan` phát lại từng nến (Task 13 dùng lại); WF chọn đúng ứng viên Calmar cao nhất (dựng chuỗi để biết trước); `minTradesTrain` loại ứng viên ít lệnh; mã ngắn chỉ có lệnh từ cửa sổ đủ dữ liệu.
- [x] **Step 2: Test tất định** — chạy WF hai lần → `codec.toJson(result)` giống hệt (JSON sắp khoá, double in bằng `Double.toString`); ForkJoinPool 1 luồng và 6 luồng cho cùng kết quả.
- [x] **Step 3: Test độ nhạy và mốc ngẫu nhiên** — nhóm giá trị đúng biên; cùng seed → baseline giống nhau; chuỗi có cạnh thật → `beatsBaseline = true`.
- [x] **Step 4:** FAIL → cài đặt → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(backtest): quick and walk-forward engine with deterministic results"`

### Task 6: Experiment, run, hàng đợi và runner

**Package:** `modules.backtest.infrastructure.persistence`, `modules.backtest.application`.

**Files:**
- Create: `infrastructure/persistence/{ExperimentEntity,ExperimentRepository,BacktestRunEntity,BacktestRunRepository,BacktestRunRepositoryCustom,BacktestRunRepositoryImpl,BacktestTradeEntity,BacktestTradeRepository}.java`
- Create: `infrastructure/config/BacktestCollectionsInitializer.java` (tạo `backtest_trades` với `storageEngine.wiredTiger.configString = block_compressor=zstd` nếu chưa có; index §7.7)
- Create: `application/{ExperimentCommandService,ExperimentQueryService,RunCommandService,RunQueryService,BacktestRunner}.java`, `application/command/{ExperimentCreateCommand,RunCreateCommand}.java`
- Modify: `common/config/ExecutorConfig.java` (`backtestExecutor` = `workerSlots` thread), `infrastructure/config/BacktestProperties.java` (`tradebot.backtest.workerSlots`, `runTimeout`)
- Test: `BacktestRunRepositoryImplTest`, `RunCommandServiceTest`, `BacktestRunnerTest`

**Interfaces:**
- Produces:
  - Experiment `{_id "exp_<ulid>", title, intent, criteria, walkForward, search, budget{maxRuns, used, maxConcurrent}, status OPEN|CLOSED, notes[], variantsTried, distinctSetupVersions, aiJobId?, createdAt, createdBy}`.
  - `ExperimentCommandService.create(cmd, actor)`, `addNote(id, text, actor)`, `overrideBudget(id, maxRuns, actor)` (ADMIN, audit).
  - `RunCommandService.create(String experimentId, RunCreateCommand cmd, Actor actor): String runId` — setup phải tồn tại; universe mặc định = universe setup; validate search space (`ParamPath.validateSearchSpace`); ngân sách: `findOneAndUpdate` experiment điều kiện `budget.used < maxRuns` tăng `used` (atomic), đếm QUEUED+RUNNING < `maxConcurrent`, vượt → `TradeBotErrorCode.BUDGET_EXCEEDED` (429); lưu `aiJobId` từ header khi role AI; `status=QUEUED`.
  - `RunCommandService.cancel(runId, actor)`: QUEUED → CANCELLED ngay; RUNNING → đặt `cancelRequested=true` (runner thấy và dừng); kết thúc rồi → 409 `RUN_ALREADY_FINISHED`.
  - `BacktestRunRepositoryCustom.claim(String owner, Instant now, Duration lease): Optional<BacktestRunEntity>` — QUEUED cũ nhất (`createdAt`); `renew(runId, owner, until)`; `requeueExpired(Instant now, int maxAttempts)` — RUNNING có `lease.until < now`: `attempts < 2` → QUEUED (`attempts+1`), ngược lại FAILED `LEASE_EXPIRED`.
  - `BacktestRunner`: `@Scheduled(fixedDelay=5s)` claim tới khi đầy `workerSlots`; mỗi job: `ForkJoinPool(max(1, cores−2))`, gia hạn lease 30 s, cập nhật `progress`, timeout `runTimeout` (60 m) → FAILED `RUN_TIMEOUT`, huỷ → CANCELLED; xong → ghi `result`, `backtest_trades` (mỗi mã một document, `_id = "<runId>|<instrumentId>"`), `DONE`; cập nhật `experiments.variantsTried`.
  - `TradeBotErrorCode` thêm: `EXPERIMENT_NOT_FOUND` 404, `RUN_NOT_FOUND` 404, `BUDGET_EXCEEDED` 429, `RUN_ALREADY_FINISHED` 409, `RUN_TIMEOUT` 504, `NO_ELIGIBLE_WINDOW` 422, `SEARCH_SPACE_INVALID` 400.

- [x] **Step 1: Test repository** — hai `claim` song song chỉ một thắng; `requeueExpired` tăng attempts, lần 3 FAILED. Mongo-backed repositories đã chạy trên DB K8s riêng; targeted rerun sau verify pass.
- [x] **Step 2: Test service** — run thứ 201 → 429; run thứ 5 khi 4 đang chờ → 429; 50 request tạo song song với `maxRuns` 10 → đúng 10 run; huỷ QUEUED/RUNNING/DONE.
- [x] **Step 3: Test runner** — job xong ghi result + trades; huỷ giữa pha tài khoản chung → CANCELLED, không có `backtest_trades`; timeout (đặt `runTimeout` 1 s với engine giả chậm) → FAILED `RUN_TIMEOUT`.
- [x] **Step 4:** FAIL → cài đặt → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(backtest): experiments, run queue with lease and runner"`

### Task 7: API experiment và run

**Package:** `modules.backtest.api`.

**Files:**
- Create: `api/{ExperimentController,RunController}.java`, `api/request/{ExperimentCreateRequest,ExperimentNoteRequest,RunCreateRequest,BudgetOverrideRequest,TradeListQuery}.java`, `api/response/{ExperimentResponse,RunResponse,RunCreatedResponse,TradeResponse}.java`
- Test: `ExperimentControllerTest`, `RunControllerTest`

**Interfaces:**
- Produces (`/v1`):
  - `POST /experiments` (DRAFT_WRITE, 201) `{title, intent, criteria?, walkForward?, search?, budget?}`; `GET /experiments/{id}` (READ); `GET /experiments?status=&page=&size=` (READ); `POST /experiments/{id}/notes` (DRAFT_WRITE); `PATCH /experiments/{id}/budget` (ADMIN).
  - `POST /experiments/{id}/runs` (DRAFT_WRITE) → **202** `{runId}`; `GET /runs/{id}` (READ: status, progress, result tóm tắt — không kèm `oosTrades`); `DELETE /runs/{id}` (`hasAnyRole('TRADE_BOT_OPERATOR','TRADE_BOT_AI')`, hằng `Permissions.OPERATE_OR_AI`).
  - `GET /runs/{id}/trades?instrument=&exitReason=&window=&year=&minR=&maxR=&page=&size=` (READ; `size ≤ 500` → vượt 400).

- [x] **Step 1: Test** — mỗi endpoint 401/403/2xx; 202 cho tạo run; 429 envelope `BUDGET_EXCEEDED`; `size=501` → 400 có `data.errors[0].field == "size"`; lọc trades theo `exitReason=SL&year=2024`.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(backtest): experiment and run api"`

### Task 8: Phân tích: loss-analysis, leaderboard, compare

**Package:** `modules.analysis.*`.

**Files:**
- Create: `modules/analysis/domain/{LossAnalysisCalculator,LossAnalysis,DimensionBucket,Finding,Dimension}.java`
- Create: `modules/analysis/application/{LossAnalysisQueryService,LeaderboardQueryService,RunComparisonQueryService}.java`
- Create: `modules/analysis/api/AnalysisController.java`, `api/response/{LossAnalysisResponse,LeaderboardRowResponse,RunComparisonResponse}.java`
- Test: `LossAnalysisCalculatorTest`, `LeaderboardQueryServiceTest`, `AnalysisControllerTest`

**Interfaces:**
- Produces:
  - `enum Dimension { EXIT_REASON, HTF_TREND, VOL_REGIME, SL_ATR_BUCKET, HOUR_UTC, DOW, INSTRUMENT, YEAR, MFE_BEFORE_LOSS, BARS_HELD_BUCKET }` (tham số query viết camelCase như spec: `exitReason,htfTrend,…`).
  - `LossAnalysisCalculator.analyze(List<TradeRecord> trades, Set<Dimension> dims): LossAnalysis` — mỗi giá trị: `trades, winRatePct, avgR, totalR, pctOfLosses`; `findings`: nhóm có `avgR ≤ overallAvgR − 0.3` và `trades ≥ 20`. Bucket: `slAtr` [0–0.5, 0.5–1, 1–2, 2–3, >3]; `barsHeld` [1–3, 4–8, 9–24, 25–48, >48]; `mfeBeforeLoss` [`NONE`, `GE_0_5R`, `GE_1R`] chỉ trên lệnh thua.
  - `LeaderboardQueryService.leaderboard(experimentId, Boolean pass, SortKey sort, int limit)` — `SortKey { CALMAR, CAGR, MAX_DD, PROFITABLE_PCT }`; mỗi dòng: run, setup@version, mode, chỉ số chính, `failedChecks`, `variantsTried` của experiment ở đầu response.
  - `RunComparisonQueryService.compare(runA, runB)` — chỉ số cạnh nhau + khác biệt tham số (`liveParams`, search space) + delta.
  - Endpoint (READ): `GET /v1/runs/{id}/loss-analysis?dims=…`, `GET /v1/experiments/{id}/leaderboard?verdict=PASS|FAIL&sort=calmar|cagr|maxDd|profitablePct&limit=`, `GET /v1/runs/{a}/compare/{b}`.

- [x] **Step 1: Test** — tập lệnh dựng tay: nhóm `volRegime=HIGH` 25 lệnh avgR thấp hơn 0.4R → finding; nhóm 19 lệnh → không; `dims` lạ → 400; leaderboard sắp đúng, lọc `verdict=PASS`; compare chỉ ra tham số khác.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(analysis): loss analysis, leaderboard and run comparison"`

### Task 9: Báo cáo

**Package:** `modules.report.*`, `integrations.thymeleaf`.

**Files:**
- Create: `modules/report/domain/model/{ReportRenderer,ReportModel,ReportKind}.java`, `modules/report/domain/svg/{EquityChartSvg,DrawdownChartSvg}.java` (SVG thuần chuỗi)
- Create: `modules/report/application/{ReportCommandService,ReportQueryService}.java`, `modules/report/infrastructure/persistence/{ReportEntity,ReportRepository}.java`
- Create: `modules/report/api/ReportController.java`
- Create: `integrations/thymeleaf/ThymeleafReportRenderer.java`, `src/main/resources/templates/report/{run.html,experiment.html}`
- Modify: `pom.xml` (`spring-boot-starter-thymeleaf`), `ArchitectureRulesTest` (`org.thymeleaf..` chỉ trong `integrations`)
- Test: `ReportCommandServiceTest`, `ThymeleafReportRendererTest`, `ReportControllerTest`

**Interfaces:**
- Produces:
  - `interface ReportRenderer { String renderHtml(ReportModel model); }`.
  - `ReportCommandService.createForRun(runId, actor): String reportId`, `createForExperiment(expId, actor)` — dựng `ReportModel` (JSON) và HTML, lưu `reports` `{_id "rep_<ulid>", kind, ref, json, html, createdAt, createdBy, aiJobId?}` vĩnh viễn.
  - HTML tự chứa (CSS inline, không script ngoài), gồm: tóm tắt + verdict, đường vốn và thụt vốn (SVG), bảng theo mã (kèm số cửa sổ tham gia), theo năm, theo cửa sổ (tham số chọn + kết quả test), độ ổn định tham số, độ nhạy, mốc ngẫu nhiên, holdout (nếu có), phân tích lệnh thua. Báo cáo experiment: ý tưởng gốc, các phương án đã thử (`variantsTried`), leaderboard, ghi chú.
  - Endpoint: `POST /v1/runs/{id}/report`, `POST /v1/experiments/{id}/report` (DRAFT_WRITE) → `{reportId}`; `GET /v1/reports/{id}.json` (READ, `ApiResponse`), `GET /v1/reports/{id}.html` (READ, `text/html`, không envelope).

- [x] **Step 1: Test** — HTML chứa các tiêu đề bắt buộc, không có `<script src=`; SVG có `<path`; JSON có `verdict`; run chưa `DONE` → 422 `RUN_NOT_DONE`; 401/403/2xx.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(report): run and experiment reports in json and self-contained html"`

### Task 10: Duyệt và tắt setup, live-vs-backtest

**Package:** `modules.setup.application`, `modules.setup.api`.

**Files:**
- Create: `modules/setup/application/{SetupApprovalCommandService,LiveVsBacktestQueryService}.java`
- Create: `modules/setup/domain/approval/ApprovalGuard.java`
- Create: `modules/setup/api/SetupApprovalController.java`, `api/request/{ApproveRequest,DisableRequest}.java`, `api/response/LiveVsBacktestResponse.java`
- Test: `ApprovalGuardTest`, `SetupApprovalCommandServiceTest`, `SetupApprovalControllerTest`, `LiveVsBacktestQueryServiceTest`

**Interfaces:**
- Produces:
  - `ApprovalGuard.check(Setup s, BacktestRunView run, String reason, Instant now): List<FieldError>` — `reason` trống; mode ≠ WALK_FORWARD hoặc status ≠ DONE; run khác `code@version`; `verdict.pass=false`; universe run không phủ universe setup; `finishedAt < now − 30 ngày`. Mã lỗi: `APPROVAL_REASON_REQUIRED`, `APPROVAL_RUN_NOT_WALK_FORWARD`, `APPROVAL_RUN_NOT_DONE`, `APPROVAL_RUN_MISMATCH`, `APPROVAL_VERDICT_FAILED`, `APPROVAL_UNIVERSE_NOT_COVERED`, `APPROVAL_RUN_TOO_OLD`; ném `ValidationException(SETUP_APPROVAL_REJECTED 422, errors)`.
  - `SetupApprovalCommandService.approve(code, version, runId, reason, boolean force, Actor)`: guard (bỏ khi `force`); tạo `@N+1` (`origin.fromVersion = version`, `liveParams = run.liveParams` áp vào cây bằng `ParamPath.apply`, `approval{runId, reason, approvedBy, approvedAt, liveParamsWindow, forced}`, `status=APPROVED`); `APPROVED` cũ → `DISABLED`; audit `SETUP_APPROVE` (kèm `forced`). Ghi theo thứ tự: insert mới → disable cũ; unique partial index `{code:1}` với `status: APPROVED` ngăn hai bản APPROVED (insert thất bại → 409 `SETUP_ALREADY_APPROVING`).
  - `disable(code, reason, Actor)`: bản APPROVED → DISABLED, audit; không có → 404.
  - `LiveVsBacktestQueryService.compare(code)`: mọi bản đang/đã APPROVED; signal outcome đã kết thúc của các bản đó vs OOS của `approval.runId`: `{ live: {trades, winRatePct, expectancyR, totalR}, backtestOos: {...}, deltaExpectancyR, sinceApprovedAt }`.
  - Endpoint: `POST /v1/setups/{code}/versions/{v}/approve?force=` (ADMIN; `force=true` cũng ADMIN), `POST /v1/setups/{code}/disable` (ADMIN), `GET /v1/setups/{code}/live-vs-backtest` (READ). Token AI gọi approve/disable → 403 (guard của P3 cũng chặn, ở đây chặn bằng role).

- [x] **Step 1: Test** — mỗi rào chắn một ca 422 với `data.errors[0].code` đúng; `force=true` bỏ qua và audit `forced=true`; duyệt `@4` → `@5` APPROVED, `@3` APPROVED cũ → DISABLED; hai approve đồng thời → một 409; AI → 403; VIEWER → 403; live-vs-backtest đúng số.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(setup): approval guard, approve and disable, live vs backtest"`

### Task 11: Tổng hợp setup (API-001)

**Package:** `modules.setup.application`, `modules.setup.api`.

**Files:**
- Create: `modules/setup/application/SetupSummaryQueryService.java`, `modules/setup/domain/model/ThreadCountPort.java` (port; P3 cài đặt, P2 dùng bản trả 0)
- Create: `modules/setup/api/SetupSummaryController.java`, `api/response/SetupSummaryResponse.java`
- Test: `SetupSummaryQueryServiceTest`, `SetupSummaryControllerTest`

**Interfaces:**
- Produces: `GET /v1/setups/summary?status=&verdict=&side=&awaitingAi=&q=&page=&size=` (READ) — mỗi `code` một dòng đúng §API-001: `code, side, status` (status của bản APPROVED nếu có, ngược lại bản mới nhất), `approvedVersion, latestVersion, latestRun{runId, version, mode, status, pass, failedChecks, cagrPct, maxDrawdownPct, profitableInstrumentsPct, totalTrades}, live30d{signals, totalR}, threadsAwaitingAi`. Aggregation Mongo trên `setups` + `backtest_runs` (run mới nhất theo `createdAt` của mọi version cùng code) + `signals` 30 ngày. `interface ThreadCountPort { Map<String,Integer> awaitingAiBySetup(Collection<String> codes); }`.

- [x] **Step 1: Test** — 3 code với dữ liệu dựng sẵn → dòng đúng; lọc `verdict=FAIL`, `side=SELL`, `q` theo tiền tố code; `awaitingAi=true` dùng port giả.
- [x] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(setup): setup summary api"`

### Task 12: Đồng nhất quét và backtest, E2E

**Files:**
- Create: `src/test/java/.../e2e/ScanBacktestParityTest.java`, `src/test/java/.../e2e/BacktestE2ETest.java`

- [x] **Step 1: Parity** (README §15): phát lại fixture từng nến qua `SignalScanCommandService` (Clock dời mỗi 15 phút, `SeriesCache` nạp dần) → tập (barTime, mã) của signal == tập tín hiệu vào lệnh của backtest QUICK cùng setup (trước khi áp "một vị thế mỗi mã" — so cả danh sách tín hiệu thô). Pass trên Mongo K8s, 1 test.
- [x] **Step 2: E2E** — `BacktestE2ETest` pass 2/2 trên Mongo K8s replica set riêng: WALK_FORWARD DONE/pass; leaderboard, loss-analysis, report HTML 200; approve 200; đọc version `@N+1`; tick sinh signal `PENDING_ENTRY`.
- [ ] **Step 3:** `mvn -B verify` → PASS. Chưa chạy `verify` không lọc; suite `test` có exclusions pass 600 tests, xem kết quả bên dưới.
- [ ] **Step 4: Commit** — `git commit -m "test(backtest): scan-backtest parity and end-to-end flow"`

### Task 13: Đo trên dev

- [ ] Chạy WF thật: H1, 20 mã, 5 năm, 200 ứng viên; ghi thời gian từng pha và heap tối đa vào `services/trade-bot-mcrs/docs/backtest-benchmark.md`. Nếu heap > 2 GB: giảm `maxCandidates` mặc định hoặc ghi danh sách lệnh gọn ra đĩa (ghi quyết định vào file đó).
- [ ] Đặt `requests.memory = limits.memory` trong Deployment theo peak đã đo, giữ `-XX:MaxRAMPercentage=75` và chừa bộ nhớ native theo `deployment-k8s-rules.md` §5.3; không đặt `-Xmx` cứng.

## Checklist review (mục 12 `be-code-structure-rules.md`)

| Mục | Kết quả trong plan |
|---|---|
| Core lib | Exception/mã core + `TradeBotErrorCode`; `ApiResponse`/`PageResponse`; `JsonCodec` cho so sánh tất định |
| Cấu trúc | Package ghi từng Task; domain tính toán thuần (`double[]`, không Spring); Thymeleaf chỉ ở `integrations/thymeleaf` (ArchUnit); port `ReportRenderer`, `ThreadCountPort` |
| Đặt tên | `…Calculator`, `…Simulator`, `…Planner`, `…Sampler`, `…Policy`, `…Guard`, `…Runner`; `get` ném 404 |
| Kích thước | `BacktestEngine` tách QUICK/WF/từng pha thành phương thức; record cho tham số > 4 (`CompactTrade`, `RunCreateCommand`) |
| Dễ đọc | enum `RunMode`, `RunStatus`, `Dimension`, `SortKey`; comment lý do (Calmar vô cực, holdout tắt mặc định, thứ tự insert/disable khi duyệt) |
| Thư viện thứ ba | Thymeleaf trong `integrations`; không thư viện thống kê ngoài |
| Spring | Executor/ForkJoinPool có giới hạn; `@ConfigurationProperties` `BacktestProperties`; test tất định, parity, 401/403/2xx |

## Self-Review

- backtest.md §7.6 → Task 6; §7.7 → Task 5, 6; §7.8 → Task 6; §12.1 → P1 Task 12 + Task 3; §12.2 → Task 2, 1; §12.3 → Task 1; §12.4 → Task 4, 5; §12.5 → Task 1; §12.6 → Task 3, 5, 6, 13; tất định → Task 5.
- aijob §13.3 → Task 10; §13.4 → Task 6, 7, 8; §13.5 → Task 7, 8; §13.6 → Task 9; criteria-defaults → Task 1.
- setup API-001 → Task 11. README §15 parity → Task 12. §21 mục 3 → Task 5 (sensitivity, baseline, holdout), Task 6 (variants).

## Verification and remaining gates (updated 2026-12-09)

- Historical baseline `mvn -B verify`: **BUILD SUCCESS**, 577 tests, 0 failures/errors, 1 skipped (`BinanceKlineProviderLiveTest`). It ran before the current K8s-backed E2E/repository verification.
- Task 10 targeted verification: `-Dtest=ApprovalGuardTest,SetupApprovalCommandServiceTest,SetupApprovalControllerTest,LiveVsBacktestQueryServiceTest` — 29 tests passed, 0 failures/errors/skips.
- Task 6 local verification: 19 unit/service tests passed. The external-Mongo test helper now derives a deterministic isolated DB per repository test class under the configured `trade-bot-mcrs-e2e-*` prefix, preventing one class from dropping another class's database. Mongo test credentials remain scoped to the listed E2E databases.
- Task 6 Mongo-backed tests on NodePort: `BacktestRunRepositoryImplTest` (2/2), `BacktestWorkerSlotRepositoryTest` (2/2), `ExperimentRepositoryImplTest` (3/3), and `SetupApprovalClaimRepositoryMongoTest` (2/2) passed. The external-Mongo WorkerSlot deadlock guard is 60 seconds (10 seconds for local Mongo); slot-count assertions are unchanged. `SignalScanMongoPerformanceTest` executed but measured 17,031 ms against its 5,000 ms target on NodePort, so its local-Mongo performance threshold remains unverified in this network environment.
- Task 12 parity: `ScanBacktestParityTest` passed on K8s Mongo (1 test; 557.2 seconds). Map-key regressions also passed: ArchUnit + `RunResultJsonRoundTripTest` (2 tests), and Spring ObjectMapper/Mongo regression `BacktestE2ETest#persistsSearchSpaceKeysContainingDotsAndReadsTheirOriginalNames` (1 test).
- Full Backtest E2E passed 2/2 on a dedicated NodePort database after Mongo was confirmed as single-member replica set `rs0`: WALK_FORWARD reached DONE with four windows and a passing verdict; leaderboard, loss analysis, HTML report, approval, `@N+1` read, and pipeline tick all succeeded. The generated signal was `PENDING_ENTRY` at the expected bar time.
- Signal pipeline E2E passed 4/4 over NodePort using a dedicated `trade-bot-mcrs-e2e-*` database. The test now requires that DB name for external Mongo and validates loopback or explicitly enabled NodePort endpoints.
- Broad `mvn test` verification excluding `BacktestE2ETest`, `MarketDataE2ETest`, `ScanBacktestParityTest`, `SignalScanMongoPerformanceTest`, and `SignalPipelineE2ETest` executed 600 tests: 0 failures, 0 errors, 1 skipped (`BinanceKlineProviderLiveTest`); BUILD SUCCESS. Separately run: Backtest E2E, parity, and SignalPipeline E2E passed; MarketData E2E is limited by actuator 401, and the scan performance test missed its NodePort budget as noted above.
- `MarketDataE2ETest` was separately rerun: backfill and subsequent sync checks progressed, then actuator health returned 401 where the test expects 200 (the known actuator authorization issue). This remains outside the P2 plan and prevents a clean unfiltered suite.
- Read-only inventory through the K8s URI confirmed `trade-bot-mcrs.instruments` has 0 documents and `candles_m15` has 0 documents. A real five-year × 20-instrument benchmark cannot run on this data. No experiment/run was written to the shared `trade-bot-mcrs` database.
- Task 13 remains incomplete. Keep JVM sizing at `-XX:MaxRAMPercentage=75`; do not change manifest memory requests/limits without a measured workload. Evidence: `services/trade-bot-mcrs/docs/backtest-benchmark.md`.
