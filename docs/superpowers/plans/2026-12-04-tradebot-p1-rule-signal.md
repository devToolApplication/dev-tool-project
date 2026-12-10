# trade-bot-mcrs Phase 1: rule engine, setup, quét tín hiệu — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Định nghĩa rule và setup bằng JSON, compile thành cây đánh giá không nhìn trước, xem trước trên chart, và quét tín hiệu mỗi 15 phút qua `tick` kèm theo dõi kết quả giả lập.

**Architecture:** Module `rule` (indicator, evaluator, composite, compiler, catalog, preview), `setup` (setup, `ExitPlanResolver`), `signal` (scan, tracker, tick đầy đủ). Tính toán dùng `double[]` trên `Series` của `SeriesCache` (P0). `TradeSimulator` đặt sẵn ở `backtest/domain/simulation` vì tracker dùng chung với backtest (P2). Kiểm JSON Schema của params qua port `ParamSchemaValidator`, cài đặt networknt ở `integrations/jsonschema`.

**Tech Stack:** Java 21, Spring Boot 3.5, Spring Data MongoDB, core 1.0.0, `com.networknt:json-schema-validator` (chỉ trong `integrations`), JUnit 5, jqwik hoặc vòng lặp seed cố định cho test ngẫu nhiên, Testcontainers Mongo 7.

**Spec:** `docs/superpowers/specs/tradebot/trade-bot-mcrs/rule.md` (§7.3, §8, API-012), `setup.md` (§7.4, §9), `signal.md` (§7.5, §11), `aijob.md` §13.1–13.2, §13.7, `README.md` §15, §21 mục 1–2.

**Phụ thuộc:** `2026-12-04-tradebot-p0-marketdata.md` xong (`Series`, `SeriesCache`, `Resampler`, `CandleSyncCommandService`, `PipelineTickCommandService`, `Permissions`, `TradeBotErrorCode`, `audit_log`).

**Nhánh:** `feature/20261202_tradebot_service` trong `services/trade-bot-mcrs`.

## Global Constraints

- Không nhìn trước: node khung X tại `triggerIndex` chỉ đọc nến X cuối cùng có `closeTime <= T(trigger)`; pivot chỉ dùng ở chỉ số `>= p + pivotRight`. Test truncation bắt buộc cho mọi evaluator và cây mẫu.
- Tham số có thứ nguyên giá tính theo ATR(14) của khung node hoặc %.
- Alias duy nhất toàn cây; đường dẫn facts/params là alias nối bằng `.`.
- Compile kiểm đủ 7 điều ở §8.5; lỗi → `ValidationException(TradeBotErrorCode.RULE_VALIDATION_FAILED, msg, List<FieldError>)`, `FieldError.field` = đường dẫn alias, `code` ∈ {`PARAM_OUT_OF_RANGE`, `PARAM_INVALID`, `ALIAS_DUPLICATE`, `REF_CYCLE`, `REF_NOT_FOUND`, `TIMEFRAME_BELOW_TRIGGER`, `FACT_UNKNOWN`, `SHORT_NOT_ALLOWED`, `WARMUP_EXCEEDS_DATA`, `SEARCH_PARAMS_EXCEEDED`}, `allowed` = `[min,max]` hoặc danh sách.
- Rule/setup bất biến theo `code@version`; tạo mới tăng version.
- Scan: chỉ nến kích hoạt đã đóng mới nhất; stale khi `lastClosedOpenTime + 15m < floor15(now) − 3m`; unique `{setup.code, setup.version, instrumentId, barTime}`; timeout 30 s; executor quét riêng ưu tiên cao.
- Tick: sync (60 s) → scan (30 s) → tracker; 90 s cả request; 503 chỉ theo quy tắc sync.
- Domain dùng `double[]`; `BigDecimal` chỉ ở response/DB nếu cần.
- Quyền: đọc → `Permissions.READ`; tạo rule/setup nháp, kích hoạt rule → `ADMIN` hoặc `TRADE_BOT_AI` (hằng mới `Permissions.DRAFT_WRITE = "hasAnyRole('TRADE_BOT_ADMIN','TRADE_BOT_AI')"`); preview → `READ`; `/v1/internal/**` → `SERVICE` (scan thêm `ADMIN`).
- Mục tiêu hiệu năng: quét 20 setup × 100 mã < 5 s; preview 5000 nến < 10 s.

## Review Focus

1. Setup tham chiếu `REF` tới rule `DRAFT` hoặc `ARCHIVED` → compile cho phép khi tạo setup nháp nhưng scan chỉ chạy setup `APPROVED`; setup `APPROVED` tham chiếu rule bị `ARCHIVED` sau đó vẫn chạy được (bản rule bất biến). Task 6 test.
2. Nến kích hoạt rơi vào chỗ M15 thiếu (`incomplete`) → `DATA_GAP`, không tạo signal, không ghi `scan_cursors` (để lần sau thử lại khi dữ liệu đã bù). Task 11 test.
3. Hai tick chạy chồng (job-service retry khi request đầu chưa xong) → unique index chặn trùng, `scan_cursors` cập nhật có điều kiện `lastEvaluatedBar < bar`. Task 11 test.
4. Indicator với chuỗi có `NaN`/khoảng trống (coin mới, ít hơn warmup) → node trả `NO` với cờ `WARMUP`, không ném. Task 1, 3 test.
5. Preview spec chưa lưu có `REF` tới rule không tồn tại → 400 `REF_NOT_FOUND`, không 500. Task 9 test.

## Quyết định trong plan (README §21 mục 1–2, cần chủ dự án rà)

- **Filter evaluator** (Task 4):
  - `VOL_REGIME` (khái niệm `volatility`): `atrPeriod` 7–21 (14); `lookbackBars` 100–1000 (365 trên D1 ≈ 1 năm); `lowPct` 10–45 (33); `highPct` 55–90 (66); `regimes` tập con của `LOW/MID/HIGH` (ít nhất 1). Khớp khi phân vị của `ATR/close` hiện tại trong `lookbackBars` nến thuộc `regimes`. Facts `atrPct`, `percentile`, `regime`. Cùng định nghĩa với chiều `volRegime` của loss-analysis khi dùng mặc định trên D1.
  - `HTF_TREND` (khái niệm `trend`): `maType` SMA/EMA (EMA); `period` 20–300 (200); `direction` UP/DOWN; `minDistanceAtr` 0–2 (0). UP khi `close > ma + minDistanceAtr×ATR`. Facts `ma`, `distanceAtr`, `trend`. Mặc định dùng trên D1, cùng định nghĩa chiều `htfTrend`.
  - `SESSION_TIME` (khái niệm `session`): `hoursUtc` tập con 0–23 (ít nhất 1); `daysOfWeek` tập con `MON..SUN` (mặc định cả 7). Xét theo open time của nến kích hoạt. `warmupBars = 0`. Facts `hourUtc`, `dow`.
- **Ước lượng số tín hiệu** (Task 10): `POST /v1/setups/estimate-signals` body như preview `SETUP` nhưng không có `instrumentId`, thêm `instruments?` (mặc định universe của setup, tối đa 100) và `from/to` (tối đa 365 ngày). Trả `{ total, perInstrument: [{instrumentId, count}], perMonth: [{month, count}], rejectedByGuard, dataGaps, elapsedMs }`. Chạy song song trên executor quét với độ ưu tiên thấp, timeout 60 s, quyền `READ`.
- **Phân trang:** theo core 1.0.0 (`PageResponse`); `aijob.md` §13 ghi "bắt đầu từ trang 1" khác migration plan (trang 0) → plan theo core, sửa câu trong `aijob.md`.
- **Lỗi validate setup** (Task 8) **[Đã chốt 2026-12-06]**: `POST /v1/setups` và `POST /v1/setups/validate` ném `ValidationException(TradeBotErrorCode.SETUP_VALIDATION_FAILED, …)` (chuỗi `TRADE_BOT_SETUP_VALIDATION_FAILED`, 400) cho **mọi** lỗi, kể cả lỗi của cây rule bên trong setup. `data.errors[]` giữ nguyên dạng `{field, code, message, allowed?}`; `field` của tham số thoát dùng đường dẫn §8.6 (`sl.lookbackBars`, `sl.bufferAtr`, `sl.atrMult`, `sl.fact`, `tp.ratio`, `tp.lookbackBars`, `tp.atrMult`, `exit.maxBars`). `TRADE_BOT_RULE_VALIDATION_FAILED` chỉ dùng cho `/rules`, `/rules/validate` và preview `kind=RULE`; preview `kind=SETUP` dùng mã của setup.
- **Quét quá giờ** (Task 11) **[Đã chốt 2026-12-06]**: hết deadline thì request vẫn trả **200**. Cặp đã xong giữ kết quả thật; cặp chưa xong trả `{setup, instrument, status:"ERROR", errorCode:"SCAN_TIMEOUT"}` và không ghi cursor, không ghi signal sau khi đã trả response. Cặp `ERROR` vì lỗi khác dùng `errorCode` của exception. `SCAN_TIMEOUT` chỉ là giá trị `errorCode` trong phần tử kết quả, không trả HTTP 504.
- **Lọc signal theo kết quả** (Task 13) **[Đã chốt 2026-12-06]**: `GET /v1/signals` thêm `outcome=` (một trong `WAITING`, `OPEN`, `WIN`, `LOSS`, `TIME_EXIT`, lọc theo `outcome.state`). `setup=` nhận `CODE` (mọi phiên bản) hoặc `CODE@v`. Sắp xếp mặc định `barTime` giảm dần rồi `_id` tăng dần để phân trang ổn định.
- **Kết quả giả lập** (Task 12) **[Đã chốt 2026-12-06]**:
  - **R sau phí:** `rủi ro = |giá vào − sl|` (giá vào thực tế). SELL: `R = (giá vào × (1 − s) − giá ra × (1 + s) − (giá vào + giá ra) × f) / rủi ro`; BUY: `R = (giá ra × (1 − s) − giá vào × (1 + s) − (giá vào + giá ra) × f) / rủi ro`; `s = slippageBps / 10000`, `f = feeBps / 10000` của instrument. Ví dụ SELL vào 99.8, ra 96, SL 102, phí 5 bps, trượt 2 bps → R = 1.664973 (chưa phí 1.727273).
  - **MFE/MAE:** tính trên giá gộp, không trừ phí, theo `high`/`low` từ nến vào lệnh tới nến hiện tại (hoặc nến thoát). `mfeR = max(0, mức có lợi nhất) / rủi ro` ≥ 0; `maeR = −max(0, mức bất lợi nhất) / rủi ro` ≤ 0.
  - **`maxBars`:** nến vào lệnh là nến 1; chưa chạm SL/TP thì đóng ở `close` của nến thứ `maxBars` kể từ nến vào lệnh (khung kích hoạt).
- **Chốt bổ sung 2026-12-06** (Task 6–13):
  - **Preview `kind=RULE`:** `rule` là `Node {alias, rule}`; facts mang tiền tố alias (`x.open`). Node không ghi `timeframe` dùng khung kích hoạt (M15 khi preview `RULE`); node ghi khung nhỏ hơn khung kích hoạt → lỗi `TIMEFRAME_BELOW_TRIGGER`. `ref` tới phiên bản không có → 400 `REF_NOT_FOUND` (trong `data.errors`).
  - **Tiền tố facts:** preview `kind=RULE` gửi `Node` thì facts bắt đầu từ alias của node gốc (`x.open`, `root.trend.ma`); preview theo `ref`, `kind=SETUP` và signal bỏ alias gốc (`bodyAtr`, `eng.open`, `rej.touch.level`).
  - **`from`/`to`:** so theo open time của nến khung kích hoạt, `from <= openTime <= to`; áp cho preview và estimate.
  - **Estimate:** vượt 100 mã hoặc 365 ngày → 400 `ESTIMATE_RANGE_TOO_LARGE`; quá 60 s → 504 `ESTIMATE_TIMEOUT`; mã không có trong `instruments` → 404 `INSTRUMENT_NOT_FOUND` (từ chối cả request).
  - **`INVALIDATED`:** `status=INVALIDATED`, `outcome.state` giữ `WAITING`, `entryPrice`/`exitPrice`/`r` null, tracker không mô phỏng tiếp; vừa quá hạn vừa bị vô hiệu thì `INVALIDATED` thắng `EXPIRED`.
  - **`context`:** thiếu dữ liệu D1 → `htfTrend="UNKNOWN"`, `volRegime="UNKNOWN"` (khoá luôn có mặt).
  - **Dữ liệu cũ:** đúng công thức §11.1, grace 3 phút không làm tròn.
  - **Kích hoạt rule `ARCHIVED`:** 409 `RULE_STATE_INVALID` (mã mới); chỉ `DRAFT` → `ACTIVE`, `ACTIVE` trả nguyên.
  - **`nodes[].count` trong `GROUP AND`:** đếm theo phễu (con sau chỉ đếm trên nến con trước đã khớp).
  - **Phạm vi:** `criteria-defaults` và `live-vs-backtest` thuộc P2 (nhóm 30); `GET /instruments` thuộc nhóm 10.
  - **Tick:** thiếu `X-Job-Run-Id` → `jobRunId = null`, `createdByJobRun = null`.
  - **`POST /rules/validate`:** body giống `POST /rules` (`code,name,description,concepts,spec`); `data.facts` là danh sách đường dẫn đầy đủ (`eng.high`); evaluator không tồn tại → 400 `PARAM_INVALID`, `field = "<alias>.evaluator"`, `allowed` = tên 10 evaluator.
  - **Preview `kind=SETUP` và rào chắn:** match bị rào chắn loại không nằm trong `matches`; response thêm `rejectedByGuard` (số nến bị loại).
  - **`NOT_APPROVED`:** một phần tử mỗi code, `{setup:"CODE", status:"NOT_APPROVED"}`, không có `@version` và không có `instrument`.
  - **Chuỗi `errorCode`:** mã mới dùng tên enum nguyên (như mã P0, ví dụ `INSTRUMENT_NOT_FOUND`); chỉ `TRADE_BOT_RULE_VALIDATION_FAILED` và `TRADE_BOT_SETUP_VALIDATION_FAILED` có tiền tố (theo ví dụ §8.5).
- **Định nghĩa evaluator còn thiếu trong spec** (Task 1, 3, 4) **[Đã chốt 2026-12-06]**, chọn cách đơn giản nhất:
  - **ATR (Wilder):** `TR[0] = high−low`; `TR[i] = max(high−low, |high−close[i−1]|, |low−close[i−1]|)`; `ATR[n−1]` = trung bình `TR[0..n−1]`; sau đó `ATR[i] = (ATR[i−1]×(n−1) + TR[i]) / n`. Trước `n−1` là `NaN`.
  - **Pivot:** pivot high tại `p` khi `high[p]` **lớn hơn hẳn** `high` của `pivotLeft` nến trái và `pivotRight` nến phải (bằng nhau không tính). Pivot low đối xứng với `low`. Chỉ dùng pivot có `p` trong `[i − lookbackBars, i − pivotRight]`.
  - **Vùng S/R:** xếp pivot theo giá tăng dần; gom liên tiếp vào một vùng khi giá cách pivot **đầu tiên** của vùng không quá `zoneWidthAtr × ATR[i]`. `zoneBottom` = giá pivot thấp nhất, `zoneTop` = cao nhất, `level` = trung bình, `touches` = số pivot. Chỉ xét vùng có `touches >= minTouches` và nến `i` chạm vùng (quy tắc chạm §8.4). Nhiều vùng cùng chạm: lấy vùng nhiều `touches` nhất, hoà thì lấy `level` gần `close[i]` nhất. `distanceAtr = (level − close[i]) / ATR[i]` với RESISTANCE, `(close[i] − level) / ATR[i]` với SUPPORT.
  - **`CANDLE_ENGULFING`:** BEAR khi nến trước tăng (`close > open`), `open[i] >= close[i−1]`, `close[i] <= open[i−1]`, `thân[i] / thân[i−1] >= minBodyRatio`, `thân[i] / ATR[i] >= minBodyAtr`. Nến trước thân 0 → không khớp. BULL đối xứng. Fact `bodyAtr = thân[i] / ATR[i]`.
  - **`CANDLE_PIN_BAR`:** `thân = |close−open|`, `biên độ = high−low`, bóng trên `= high − max(open,close)`, bóng dưới `= min(open,close) − low`. BEAR khi bóng trên > bóng dưới, `bóng trên >= minWickBodyRatio × max(thân, tickSize)`, `thân <= maxBodyRangeRatio × biên độ`, `biên độ >= minRangeAtr × ATR[i]`. Fact `wickRatio = bóng trên / max(thân, tickSize)`. BULL đối xứng với bóng dưới.
  - **`MA_SLOPE`:** `slopeAtr = (ma[i] − ma[i − slopeBars]) / ATR[i]`. UP khi `slopeAtr > 0` và `slopeAtr >= minSlopeAtr`; DOWN khi `slopeAtr < 0` và `−slopeAtr >= minSlopeAtr`.
  - **`HTF_TREND`:** `trend = UP` khi `close > ma + minDistanceAtr×ATR`, `DOWN` khi `close < ma − minDistanceAtr×ATR`, còn lại `FLAT`; khớp khi `trend = direction`. `distanceAtr = (close − ma) / ATR` (có dấu).
  - **`VOL_REGIME`:** `atrPct = ATR(atrPeriod)[i] / close[i] × 100`. `percentile = 100 × (số j trong lookbackBars nến gần nhất, tính cả i, có atrPct[j] <= atrPct[i]) / lookbackBars`. `regime = LOW` khi `percentile <= lowPct`, `HIGH` khi `>= highPct`, còn lại `MID`.
  - **So sánh ngưỡng:** mọi so sánh với MA (`ABOVE`, `BELOW`, `FAST_ABOVE`, `FAST_BELOW`) là nghiêm ngặt (bằng nhau không khớp); so sánh với tham số ngưỡng (`min…`) là `>=`.
  - **`warmupBars`:** `MA_MA` = `slowPeriod×3` (EMA) hoặc `slowPeriod` (SMA); `HTF_TREND` = `max(period×3 với EMA hoặc period với SMA, 15)`; `VOL_REGIME` = `atrPeriod + lookbackBars`; `CANDLE_PIN_BAR` = 15; `SESSION_TIME` = 0.
- **Chốt sau review code P1** (2026-12-06, `REVIEW-p1-code-vs-spec-rule-2026-12-06.md`):
  - **Mã lỗi trong kết quả scan (M5):**
    - Thêm `SETUP_UNIVERSE_EMPTY` và `INSTRUMENT_NOT_IN_UNIVERSE` vào `TradeBotErrorCode`.
    - Setup có universe rỗng trả một phần tử `{setup:"CODE@v", status:"ERROR", errorCode:"SETUP_UNIVERSE_EMPTY"}`, không có `instrument`.
    - Mã trong `instruments` nằm ngoài universe trả `{setup, instrument, status:"ERROR", errorCode:"INSTRUMENT_NOT_IN_UNIVERSE"}` cho từng cặp. Các cặp còn lại vẫn quét bình thường.
    - Mọi chuỗi `errorCode` lấy từ enum (`TradeBotErrorCode.X.code()`), không viết chuỗi tay.
  - **Nến thiếu khi theo dõi signal (M2):**
    - Gặp nến kích hoạt (hoặc M15 bên trong) `incomplete` sau khi đã vào lệnh: giữ `outcome.state=OPEN`, `mfeR`/`maeR` tính tới trước nến thiếu, chờ sync bù dữ liệu.
    - Nếu từ lúc vào lệnh đã qua quá `maxBars` nến kích hoạt (tính theo thời gian) mà vẫn còn nến thiếu chặn đường: kết thúc với `outcome.state=DATA_GAP` (giá trị mới của `OutcomeState`), `exitPrice`/`exitTime`/`r` null. Signal có trạng thái này không còn được tracker lấy ra.
  - **Giá lưu trong `outcome` (N2):** `entryPrice` và `exitPrice` đều là giá thị trường gốc (chưa tính trượt giá và phí). Chi phí chỉ phản ánh trong `r`.
  - **`context.htfTrend` (N4):** có thể là `UP`, `DOWN`, `FLAT` hoặc `UNKNOWN`. `FLAT` khi giá nằm trong khoảng `±minDistanceAtr×ATR` quanh MA (mặc định là đúng bằng MA). `UNKNOWN` chỉ dùng khi thiếu dữ liệu D1.
  - **`from == to` (N6):** preview và estimate nhận `from == to` để xem đúng một nến. Chỉ từ chối khi `from > to`.

---

### Task 1: Indicator

**Package:** `modules.rule.domain.indicator`.

**Files:**
- Create: `modules/rule/domain/indicator/{AtrCalculator,RsiCalculator,MaCalculator,PivotDetector,LevelZoneDetector,LevelZone,IndicatorCache,IndicatorKey}.java`
- Test: tương ứng `…Test.java` dưới `src/test/java/.../modules/rule/domain/indicator/`

**Interfaces:**
- Produces (mọi hàm thuần, đầu vào là mảng của `Series`, đầu ra mảng cùng độ dài, `NaN` khi chưa đủ warmup):
  - `AtrCalculator.wilder(double[] high, double[] low, double[] close, int period): double[]`
  - `RsiCalculator.wilder(double[] close, int period): double[]`
  - `MaCalculator.sma(double[] v, int period)`, `MaCalculator.ema(double[] v, int period)` (seed = SMA đầu tiên), `MaCalculator.of(MaType, double[], int)`
  - `PivotDetector.highs(double[] high, int left, int right): int[]` và `lows(...)` — chỉ số pivot; người gọi tự lọc `p + right <= i`.
  - `LevelZoneDetector.zones(double[] pivotPrices, int[] pivotIdx, double atr, double zoneWidthAtr, int minTouches): List<LevelZone>`; `record LevelZone(double top, double bottom, double level, int touches, int lastPivotIndex)`. Gom: sắp pivot theo giá, nối liên tiếp khi cách nhau ≤ `zoneWidthAtr×atr`; `level` = trung bình.
  - `IndicatorCache` (theo `Series` + `IndicatorKey(kind, params…)`, `ConcurrentHashMap`, thuần Java): `double[] get(IndicatorKey key, Supplier<double[]> compute)`.

- [ ] **Step 1: Test** — giá trị chuẩn tính tay/đối chiếu bảng tính cho chuỗi 30 nến: ATR(14) Wilder, RSI(14), SMA/EMA(5); pivot left/right 2 trên chuỗi dựng tay; zone gom 3 pivot trong 0.3 ATR thành 1 zone `touches=3`; chuỗi ngắn hơn period → toàn `NaN`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): indicators atr rsi ma pivot zones"`

### Task 2: Mô hình rule và chuỗi đa khung

**Package:** `modules.rule.domain.model`, `modules.rule.domain.type`.

**Files:**
- Create: `domain/model/{Rule,RuleResult,Facts,EvalContext,MultiSeries,InstrumentInfo,RuleSpec,RuleNode}.java`
- Create: `domain/type/{RuleKind,GroupOperator,RuleStatus,MaType,EvalFlag}.java`
- Test: `domain/model/MultiSeriesTest.java`, `FactsTest.java`

**Interfaces:**
- Produces:
  - `interface Rule { String alias(); Timeframe timeframe(); int warmupBars(); RuleResult evaluate(EvalContext ctx, int triggerIndex); }`
  - `record RuleResult(boolean matched, Facts facts, Set<EvalFlag> flags)`; `enum EvalFlag { DATA_GAP, WARMUP }`; `RuleResult.no(EvalFlag...)`.
  - `final class Facts` bất biến: `Facts with(String path, double v)`, `with(String path, String v)`, `Facts prefixed(String alias)`, `Facts merge(Facts)`, `OptionalDouble number(String path)`, `Map<String,Object> asMap()`.
  - `record EvalContext(InstrumentInfo instrument, MultiSeries series, IndicatorCache indicators)`; `record InstrumentInfo(InstrumentId id, boolean allowShort, double tickSize)`.
  - `MultiSeries(Timeframe trigger, Map<Timeframe, Series> byTf)`: `Series get(Timeframe)`, `int mapIndex(Timeframe tf, int triggerIndex)` → chỉ số nến khung `tf` cuối cùng có `closeTime <= closeTime(trigger[triggerIndex])`, `-1` nếu không có; `boolean incomplete(Timeframe tf, int idx)`; `Instant closeTime(Timeframe, int)`.
  - `sealed interface RuleSpec permits AtomicSpec, GroupSpec, NotSpec, SequenceSpec, RefSpec` với `record AtomicSpec(String evaluator, Map<String,Object> params, Timeframe timeframe)`, `GroupSpec(GroupOperator op, List<RuleNode> children)`, `NotSpec(RuleNode child)`, `SequenceSpec(List<SequenceStep> steps)`, `SequenceStep(String alias, RuleNode rule, int withinBars)`, `RefSpec(String ref, int version, Map<String,Object> paramOverrides, Timeframe timeframe)`; `record RuleNode(String alias, RuleSpec rule)`.

- [ ] **Step 1: Test** — `mapIndex`: trigger H1 lúc 10:00 close 11:00 → H4 nến 04:00–08:00 (không phải 08:00–12:00 chưa đóng); D1 → nến hôm qua; khung bằng trigger → chính nó. `Facts.prefixed("rej")` đổi `touch.level` → `rej.touch.level`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): rule contract, facts and multi-timeframe mapping"`

### Task 3: Bảy evaluator gốc và registry

**Package:** `modules.rule.domain.evaluator`.

**Files:**
- Create: `domain/evaluator/{Evaluator,EvaluatorDescriptor,ParamSpec,EvaluatorRegistry,AtomicRule}.java`
- Create: `domain/evaluator/{PivotLevelTouchEvaluator,CandleEngulfingEvaluator,CandlePinBarEvaluator,RsiThresholdEvaluator,PriceMaEvaluator,MaMaEvaluator,MaSlopeEvaluator}.java` (nếu vượt 10 lớp/package: tách `evaluator/price/`, `evaluator/pattern/`)
- Test: một `…EvaluatorTest` mỗi evaluator, `EvaluatorRegistryTest`

**Interfaces:**
- Produces:
  - `interface Evaluator { EvaluatorDescriptor descriptor(); int warmupBars(Map<String,Object> params); RuleResult evaluate(Series s, int idx, Map<String,Object> params, IndicatorCache cache); }` — `idx` đã ánh xạ sang khung node.
  - `record EvaluatorDescriptor(String name, List<String> concepts, Map<String,ParamSpec> params, List<String> facts, String paramJsonSchema)`; `record ParamSpec(String type, Double min, Double max, Double step, List<String> values, Object defaultValue, boolean required)`. JSON Schema sinh từ `ParamSpec` (kể cả `if/then` cho `crossMode` khi `mode` là CROSS_*; `slowPeriod > fastPeriod` kiểm ở evaluator, lỗi `PARAM_INVALID`).
  - `EvaluatorRegistry(List<Evaluator>)`: `Evaluator get(String name)` (ném `ValidationException` `PARAM_INVALID` khi không có), `List<EvaluatorDescriptor> all()`.
  - `AtomicRule(String alias, Timeframe tf, Evaluator ev, Map<String,Object> params) implements Rule` — map index, `incomplete` → `no(DATA_GAP)`, thiếu warmup → `no(WARMUP)`, facts prefix alias.
  - Khoảng tham số và facts đúng bảng §8.4. Định nghĩa cắt `PRICE_MA` theo §8.4 (CLOSE/CANDLE, `minDistanceAtr`). Vùng S/R theo §8.4 (WICK: `high >= zoneBottom && close <= zoneTop`; CLOSE: close trong vùng; SUPPORT đối xứng).
  - `warmupBars`: PIVOT = `lookbackBars + pivotRight + 14`; ENGULFING/PIN = 15; RSI = `period×3`; PRICE_MA/MA_SLOPE = `period×3` (EMA) hoặc `period` (SMA) + `slopeBars`; MA_MA = `slowPeriod×3` (EMA) hoặc `slowPeriod` (SMA). Định nghĩa pivot, vùng, engulfing, pin bar, slope theo mục "Quyết định trong plan" (2026-12-06).

- [ ] **Step 1: Test** mỗi evaluator với chuỗi dựng tay: khớp, không khớp, biên (bằng ngưỡng), thiếu warmup → `WARMUP`. `PriceMaEvaluatorTest`: CLOSE cross vs CANDLE cross khác nhau trên cùng chuỗi; `minDistanceAtr` loại cắt hời hợt. `PivotLevelTouchEvaluatorTest`: pivot ở `i-2` với `pivotRight=3` **không** được dùng. `EvaluatorRegistryTest`: đủ 7 tên (thêm 3 filter ở Task 4 → 10).
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): seven base evaluators with descriptors"`

### Task 4: Filter evaluator `VOL_REGIME`, `HTF_TREND`, `SESSION_TIME`

**Package:** `modules.rule.domain.evaluator` (hoặc `evaluator/filter/`).

**Files:**
- Create: `domain/evaluator/filter/{VolRegimeEvaluator,HtfTrendEvaluator,SessionTimeEvaluator}.java`
- Create: `modules/rule/domain/indicator/MarketContextCalculator.java`
- Test: `…EvaluatorTest` cho 3 filter, `MarketContextCalculatorTest`

**Interfaces:**
- Produces: 3 evaluator theo mục "Quyết định trong plan". `MarketContextCalculator.htfTrend(Series d1, int idx): String` (`UP`/`DOWN`/`NA`, EMA200 D1), `volRegime(Series d1, int idx): String` (`LOW`/`MID`/`HIGH`/`NA`, ATR(14)/close, 365 nến D1, 33/66). Hai filter gọi cùng hàm này khi tham số mặc định; signal (Task 11) và loss-analysis (P2) dùng `MarketContextCalculator` cho `context`.

- [ ] **Step 1: Test** — phân vị đúng trên chuỗi tăng dần; `regimes=[HIGH]` khớp khi phân vị 0.8; `HTF_TREND UP` khi close > EMA; `SESSION_TIME hoursUtc=[8,9]` khớp nến mở 08:00, không khớp 10:00; `daysOfWeek=[SAT,SUN]`. `MarketContextCalculator` và `VolRegimeEvaluator` mặc định cho cùng kết quả trên cùng chuỗi.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): regime trend and session filter evaluators"`

### Task 5: Rule ghép và test chống nhìn trước

**Package:** `modules.rule.domain.composite`.

**Files:**
- Create: `domain/composite/{GroupRule,NotRule,SequenceRule}.java`
- Create (test): `src/test/java/.../modules/rule/LookaheadTruncationTest.java`, `src/test/java/.../testsupport/SeriesFixtures.java` (chuỗi ngẫu nhiên seed cố định + tải fixture thật `src/test/resources/series/btc-m15-2024q1.csv.gz`)
- Test: `GroupRuleTest`, `NotRuleTest`, `SequenceRuleTest`

**Interfaces:**
- Produces:
  - `GroupRule(String alias, GroupOperator op, List<Rule> children)`: AND dừng ở con đầu tiên không khớp, gộp facts; OR lấy con đầu tiên khớp theo thứ tự.
  - `NotRule(String alias, Rule child)`: không sinh facts; con `DATA_GAP` → `NotRule` cũng `no(DATA_GAP)` (không coi thiếu dữ liệu là "không khớp").
  - `SequenceRule(String alias, List<Step> steps)`; `record Step(String alias, Rule rule, int withinBars)`: bước cuối khớp tại `triggerIndex`; bước `k-1` dò `j` từ `idx_k` lùi về `idx_k − W` (khung kích hoạt); facts thêm `<alias>.index`, `<alias>.time` (epoch ms) mỗi bước.
  - `warmupBars` của ghép = max con (+ tổng `withinBars` cho sequence).

- [ ] **Step 1: Test ghép** — AND ngắt sớm (con thứ 2 không được gọi: dùng rule giả đếm lần gọi); OR chọn con đầu khớp; SEQUENCE `W=0` cho phép cùng nến; `W=3` không tìm thấy ở `idx−4`.
- [ ] **Step 2: Test truncation** (README §15): với mỗi evaluator (10) và cây mẫu `SELL_RES_REJECT` (§7.4 setup.md, ref thay bằng atomic), cho mọi `i` trên chuỗi thật và 5 chuỗi ngẫu nhiên: `evaluate(full, i)` == `evaluate(truncate(full, T(i)), lastIndex)` (so `matched`, `facts`, `flags`). `truncate` cắt mọi khung theo `closeTime <= T(i)` và dựng lại khung lớn từ M15 đã cắt.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(rule): composite rules and lookahead truncation tests"`

### Task 6: Compile và kiểm tra

**Package:** `modules.rule.domain.compile`, `modules.rule.domain.model` (port), `integrations.jsonschema`.

**Files:**
- Create: `domain/model/ParamSchemaValidator.java` (port), `domain/compile/{RuleCompiler,RuleValidator,ParamPath,CompiledRule,RuleSource,CompileOptions}.java`
- Create: `integrations/jsonschema/NetworkntParamSchemaValidator.java`
- Modify: `pom.xml` (`com.networknt:json-schema-validator`), `ArchitectureRulesTest` (cấm `com.networknt..` ngoài `integrations`)
- Test: `RuleCompilerTest`, `RuleValidatorTest`, `ParamPathTest`, `NetworkntParamSchemaValidatorTest`

**Interfaces:**
- Produces:
  - `interface ParamSchemaValidator { List<FieldError> validate(String schemaJson, Map<String,Object> params, String fieldPrefix); }`
  - `interface RuleSource { Optional<RuleSpecVersion> find(String code, int version); }` — persistence cài ở Task 7; `record RuleSpecVersion(String code, int version, RuleStatus status, RuleSpec spec)`.
  - `record CompileOptions(Timeframe triggerTimeframe, Set<String> exitFacts, Side side, List<InstrumentInfo> universe, int availableBars)`; phần nào không áp (rule đơn lẻ) để `null` và bỏ check tương ứng.
  - `RuleCompiler.compile(RuleNode root, CompileOptions opts): CompiledRule` — chạy `RuleValidator` (thu đủ mọi lỗi rồi mới ném một `ValidationException`), cache theo `code@version + hash(overrides)`; `record CompiledRule(Rule root, int warmupBars, Set<String> possibleFacts, Map<String, ParamSpec> paramIndex)`.
  - `RuleValidator`: 7 check §8.5; `REF` giải bằng `RuleSource`, áp `paramOverrides` trên params của rule; vòng tham chiếu phát hiện bằng stack `code@version`.
  - `ParamPath.parse(String path)`, `ParamPath.apply(RuleNode root, Map<String,Object> values): RuleNode` (đặt giá trị; `REF` → `paramOverrides`); `ParamPath.EXIT_PATHS = {sl.bufferAtr, sl.lookbackBars, sl.atrMult, tp.ratio, tp.lookbackBars, tp.atrMult, exit.maxBars}`; `validateSearchSpace(Map<String, SearchRange>, CompiledRule, ExitParamSpecs)`: tối đa 6 → `SEARCH_PARAMS_EXCEEDED`; khoảng ngoài khoảng hợp lệ → `PARAM_OUT_OF_RANGE`. `record SearchRange(Double min, Double max, Double step, List<Object> values)` (đặt ở `domain/model`, P2 dùng).

- [ ] **Step 1: Test** — mỗi check một ca lỗi, `field` đúng đường dẫn (`rej.touch.lookbackBars`), `allowed` đúng `[50,500]`; nhiều lỗi trả cùng lúc; `REF` vòng A→B→A → `REF_CYCLE`; node H1 trong setup trigger H4 → `TIMEFRAME_BELOW_TRIGGER`; SL `FACT rej.touch.zoneTop` khi cây không sinh fact đó → `FACT_UNKNOWN`; `SELL` với coin `allowShort=false` → `SHORT_NOT_ALLOWED`; 7 tham số dò → `SEARCH_PARAMS_EXCEEDED`; setup tham chiếu rule `ARCHIVED` vẫn compile.
- [ ] **Step 2:** FAIL → cài đặt → PASS (`mvn -Dtest=ArchitectureRulesTest test` vẫn xanh).
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): compiler, validator and param paths"`

### Task 7: Lưu rule, API rule và catalog

**Package:** `modules.rule.infrastructure.persistence`, `modules.rule.application`, `modules.rule.api`.

**Files:**
- Create: `infrastructure/persistence/{RuleEntity,RuleRepository,RuleSpecDocumentMapper,MongoRuleSource}.java`
- Create: `application/{RuleCommandService,RuleQueryService,CatalogQueryService}.java`, `application/command/{RuleCreateCommand}.java`
- Create: `api/{RuleController,CatalogController}.java`, `api/request/{RuleCreateRequest,RuleValidateRequest,RuleListQuery}.java`, `api/response/{RuleResponse,RuleTypeResponse,ConceptResponse,ExitTypeResponse}.java`
- Test: `RuleCommandServiceTest`, `RuleControllerTest`, `CatalogControllerTest`, `RuleRepositoryTest` (Testcontainers)

**Interfaces:**
- Produces:
  - Collection `rules`, `_id = "<code>@<version>"`, index `{code:1, version:-1}` unique, `{concepts:1, status:1}`. Spec lưu dạng document lồng (mapper tay `RuleSpec` ↔ `Document`).
  - `RuleCommandService.create(RuleCreateCommand cmd, Actor actor): RuleSpecVersion` — version = max+1 (thử lại khi trùng khoá, tối đa 3); compile kiểm tra; `status=DRAFT`; `origin.by` = `AI` nếu role `TRADE_BOT_AI` (kèm `aiJobId` từ header `X-AI-Job-Id` khi có) ngược lại `USER`.
  - `activate(String code, int version, Actor)`: DRAFT → ACTIVE (đã ACTIVE → trả nguyên); không tồn tại → 404 `RULE_NOT_FOUND`.
  - `validate(RuleNode)`: compile, không lưu; trả `{ valid: true, warmupBars, facts }` hoặc ném 400.
  - `CatalogQueryService.ruleTypes()`, `concepts()` (khái niệm → evaluator + rule `ACTIVE`), `exitTypes()` (SL `SWING/FACT/ATR`, TP `RR/SWING/ATR`, `timeExit`, `guards` với khoảng §9).
  - Endpoint (`/v1`): `GET /rules?concept=&status=&q=&page=&size=` (READ), `GET /rules/{code}/versions/{v}` (READ), `POST /rules` (DRAFT_WRITE, 201), `POST /rules/validate` (DRAFT_WRITE), `POST /rules/{code}/versions/{v}/activate` (DRAFT_WRITE), `GET /catalog/rule-types`, `/catalog/concepts`, `/catalog/exit-types` (READ). `GET /catalog/criteria-defaults` thuộc P2.
  - `TradeBotErrorCode` thêm: `RULE_VALIDATION_FAILED` 400 (code chuỗi `TRADE_BOT_RULE_VALIDATION_FAILED` theo ví dụ §8.5), `RULE_NOT_FOUND` 404, `SETUP_NOT_FOUND` 404, `SETUP_VALIDATION_FAILED` 400, `RULE_STATE_INVALID` 409, `ESTIMATE_RANGE_TOO_LARGE` 400, `ESTIMATE_TIMEOUT` 504, `SIGNAL_NOT_FOUND` 404.

- [ ] **Step 1: Test** — tạo hai lần cùng `code` → version 1, 2; rule sai → 400 với `data.errors`; controller 401/403 (VIEWER gọi POST)/2xx (ADMIN, AI); catalog trả 10 evaluator kèm JSON Schema hợp lệ (parse được bằng validator).
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): rule persistence, rule api and catalog"`

### Task 8: Setup và kế hoạch thoát lệnh

**Package:** `modules.setup.domain.*`, `modules.setup.infrastructure.persistence`, `modules.setup.application`, `modules.setup.api`.

**Files:**
- Create: `modules/setup/domain/model/{Setup,ExitPlan,StopLossSpec,TakeProfitSpec,TimeExit,Guards,SetupOrigin,Approval}.java`
- Create: `modules/setup/domain/type/{SetupStatus,Side,StopLossType,TakeProfitType,EntryType}.java`
- Create: `modules/setup/domain/exit/{ExitPlanResolver,ExitParamSpecs}.java`
- Create: `modules/setup/infrastructure/persistence/{SetupEntity,SetupRepository}.java`
- Create: `modules/setup/application/{SetupCommandService,SetupQueryService,SetupCompiler}.java`
- Create: `modules/setup/api/SetupController.java`, `api/request/{SetupCreateRequest,SetupValidateRequest}.java`, `api/response/SetupResponse.java`
- Test: `ExitPlanResolverTest`, `SetupCommandServiceTest`, `SetupControllerTest`

**Interfaces:**
- Produces:
  - `record Setup(String code, int version, SetupStatus status, SetupOrigin origin, Side side, Timeframe triggerTimeframe, List<InstrumentId> universe, RuleNode rule, EntryType entry, StopLossSpec stopLoss, TakeProfitSpec takeProfit, TimeExit timeExit, Guards guards, int signalExpiryBars, Approval approval, Map<String,Object> liveParams, Instant createdAt)`.
  - `record ExitPlan(double refPrice, double sl, double tp, double rr, int maxBars, double atr)`.
  - `ExitPlanResolver.resolve(Setup s, Series trigger, int idx, Facts facts, double atr): Optional<ExitPlan>` — SL `SWING` (max high/min low `lookbackBars` 2–50 gồm nến tín hiệu + `bufferAtr`), `FACT` (+ buffer), `ATR` (`refPrice ± atrMult×ATR`); TP `RR` (`ratio × |ref−sl|`), `SWING` (10–300), `ATR`; guard `slAtr ∈ [minSlAtr, maxSlAtr]` và TP đúng phía, không đạt → `Optional.empty()` (người gọi ghi `REJECTED_GUARD`).
  - `ExitParamSpecs`: khoảng tham số thoát (§9) cho validator search space và catalog exit-types.
  - `SetupCompiler.compile(Setup s): CompiledSetup` — gọi `RuleCompiler` với `CompileOptions(trigger, exitFacts(s), side, universeInfos, availableBars)`; `record CompiledSetup(Setup setup, CompiledRule rule)`.
  - `SetupCommandService.createDraft(SetupCreateCommand, Actor)`, `validate(SetupCreateCommand)`; `SetupQueryService.get(code, version)`, `list(status, page)`, `findApproved(code): Optional<Setup>`.
  - Endpoint: `GET /v1/setups?status=` (READ), `GET /v1/setups/{code}/versions/{v}` (READ), `POST /v1/setups` (DRAFT_WRITE, 201), `POST /v1/setups/validate` (DRAFT_WRITE). Approve/disable, live-vs-backtest, summary: P2.
  - Collection `setups`, `_id = "<code>@<version>"`, index `{code:1, version:-1}` unique, `{status:1}`.

- [ ] **Step 1: Test resolver** — SELL `FACT zoneTop + 0.3 ATR`, `RR 2` → tp đúng; SWING lấy cả nến tín hiệu; guard `slAtr < minSlAtr` → empty; TP sai phía (BUY với tp < ref) → empty.
- [ ] **Step 2: Test service/controller** — setup ví dụ §7.4 (với rule REF đã tạo) tạo được `@1`; universe có coin không `allowShort` + SELL → 400 `SHORT_NOT_ALLOWED`; 401/403/2xx.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(setup): setup model, exit plan resolver and draft api"`

### Task 9: Xem trước rule (API-012)

**Package:** `modules.rule.application`, `modules.rule.api`.

**Files:**
- Create: `application/RulePreviewQueryService.java`, `domain/model/{PreviewResult,NodeTrace}.java`, `domain/compile/TracingRule.java` (bọc `Rule` ghi kết quả từng node)
- Create: `api/RulePreviewController.java`, `api/request/RulePreviewRequest.java`, `api/response/RulePreviewResponse.java`
- Test: `RulePreviewQueryServiceTest`, `RulePreviewControllerTest`

**Interfaces:**
- Consumes: `RuleCompiler`, `SetupCompiler`, `ExitPlanResolver`, `CandleQueryService.loadSeries`.
- Produces: `POST /v1/rules/preview` (READ) body `{ spec: { kind: RULE|SETUP, rule?|setup? } | ref: {code, version}, instrumentId, from, to }` → response đúng §API-012: `triggerTimeframe`, `barsScanned`, `elapsedMs`, `matches[{barTime, facts, plan?}]`, `nodes[{alias, timeframe, kind: EVENT|STATE, count | truePct+ranges, barTimes}]`, `overlays{levels, pivots}`, `strongestFilter{alias, kept, of}`, `dataGaps[]`.
  - Node `STATE` khi khớp liên tiếp ≥ 50% số nến nó khớp (filter như `HTF_TREND`, `PRICE_MA ABOVE`); còn lại `EVENT`. *(Quyết định trong plan.)*
  - `strongestFilter`: con của `GROUP AND` gốc giữ ít nến nhất so với con trước đó.
  - Giới hạn 5000 nến khung kích hoạt (vượt → 400 `PREVIEW_RANGE_TOO_LARGE`), timeout 10 s (`PREVIEW_TIMEOUT` 504); không ghi DB.

- [ ] **Step 1: Test** — preview `PRICE_MA` trên chuỗi fixture trả đúng số match bằng vòng lặp `evaluate` trực tiếp; `SETUP` trả `plan`; spec có `REF` không tồn tại → 400 `REF_NOT_FOUND`; 6000 nến → 400; 401/2xx (VIEWER, AI).
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(rule): rule and setup preview api"`

### Task 10: Ước lượng số tín hiệu

**Package:** `modules.setup.application`, `modules.setup.api`.

**Files:**
- Create: `modules/setup/application/SignalEstimateQueryService.java`, `api/SetupEstimateController.java`, `api/request/SignalEstimateRequest.java`, `api/response/SignalEstimateResponse.java`
- Test: `SignalEstimateQueryServiceTest`, `SetupEstimateControllerTest`

**Interfaces:**
- Produces: `POST /v1/setups/estimate-signals` theo mục "Quyết định trong plan"; dùng lại vòng đánh giá của preview (`RulePreviewQueryService.matchBars(CompiledSetup, Series…)` tách thành phương thức chung, không trace node).

- [ ] **Step 1: Test** — tổng = tổng `perInstrument` = tổng `perMonth`; guard loại → đếm vào `rejectedByGuard`; > 100 coin hoặc > 365 ngày → 400.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(setup): signal count estimate across universe"`

### Task 11: Quét tín hiệu

**Package:** `modules.signal.*`.

**Files:**
- Create: `modules/signal/domain/model/{Signal,SignalPlan,SignalOutcome,SignalContext,ScanCursor}.java`, `domain/type/{SignalStatus,OutcomeState,ScanResultStatus}.java`, `domain/scan/StaleDataPolicy.java`
- Create: `modules/signal/infrastructure/persistence/{SignalEntity,SignalRepository,SignalRepositoryCustom,SignalRepositoryImpl,ScanCursorEntity,ScanCursorRepository}.java`
- Create: `modules/signal/application/SignalScanCommandService.java`, `application/command/ScanCommand.java`
- Create: `modules/signal/api/SignalInternalController.java` (`POST /v1/internal/signals/scan`)
- Modify: `common/config/ExecutorConfig.java` (`signalScanExecutor`: 8 thread, hàng đợi 2000, thread priority `MAX_PRIORITY-1`)
- Test: `StaleDataPolicyTest`, `SignalScanCommandServiceTest` (Testcontainers), `SignalInternalControllerTest`

**Interfaces:**
- Produces:
  - `StaleDataPolicy.isStale(Instant lastClosedOpenTime, Instant now, Duration grace): boolean` — đúng công thức §11.1 bước 2: `lastClosedOpenTime + 15m < floor15(now) − grace`.
  - `SignalScanCommandService.scan(ScanCommand cmd): ScanResult` với `record ScanCommand(List<String> setupCodes, List<InstrumentId> instruments, String jobRunId, String correlationId, Instant deadline)`; mỗi cặp (setup APPROVED, mã) trên `signalScanExecutor`:
    1. Không có APPROVED → `NOT_APPROVED`.
    2. Stale → `STALE_DATA` (+ `lastClosedOpenTime`).
    3. Nến kích hoạt đã đóng mới nhất `b`; `scan_cursors.lastEvaluatedBar >= b` → `NO_NEW_BAR`.
    4. `incomplete` hoặc `DATA_GAP` → `DATA_GAP` (không cập nhật cursor).
    5. Có `PENDING_ENTRY` cùng setup+mã → `ALREADY_SIGNALED` (spec chỉ nói "không tạo tín hiệu mới"; plan chọn mã này).
    6. Đánh giá; không khớp → `NO_SIGNAL`; guard → `REJECTED_GUARD` (log + metric, không lưu).
    7. Insert signal (`status=PENDING_ENTRY`, `outcome.state=WAITING`, `context` từ `MarketContextCalculator` + `hourUtc`, `dow`, `createdByJobRun`, `correlationId`; điền `entryPrice/entryTime` nếu nến M15 đầu của nến kế tiếp đã đóng); `DuplicateKeyException` → `ALREADY_SIGNALED`.
    8. Cập nhật cursor có điều kiện `lastEvaluatedBar < b`.
    Hết deadline → request vẫn 200; các cặp còn lại `status=ERROR`, `errorCode="SCAN_TIMEOUT"` (mã mới `SCAN_TIMEOUT` trong `TradeBotErrorCode`, chỉ dùng trong phần tử kết quả, không trả HTTP 504).
  - Collection `signals` (index unique §7.5 + 2 index phụ), `scan_cursors` (`_id = "<code>@<version>|<instrumentId>"`).
  - `POST /v1/internal/signals/scan` (`SERVICE_OR_ADMIN`) body `{setups, instruments?}` → `{asOf, results[], updatedSignals}`.

- [ ] **Step 1: Test** — `isStale` (ví dụ của spec): 15:00:20 với 14:45 → false, với 14:30 → true; 15:14:59 với 14:45 → false; quét H1 lần 2 trong cùng giờ → `NO_NEW_BAR`; DATA_GAP không ghi cursor; quét trùng song song (2 thread) → 1 signal + 1 `ALREADY_SIGNALED`; PENDING cũ chặn signal mới; context điền đủ; `createdByJobRun` từ command.
- [ ] **Step 2: Test hiệu năng** (`@Tag("perf")`, chạy trong `mvn verify`): 20 setup × 100 mã với cache nóng < 5 s.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(signal): signal scan with cursors and dedupe"`

### Task 12: `TradeSimulator` và `SignalTracker`

**Package:** `modules.backtest.domain.simulation`, `modules.signal.application`.

**Files:**
- Create: `modules/backtest/domain/simulation/{TradeSimulator,SimTrade,ExitReason,CostModel}.java`
- Create: `modules/signal/application/SignalTrackCommandService.java`
- Test: `TradeSimulatorTest`, `SignalTrackCommandServiceTest`

**Interfaces:**
- Produces:
  - `enum ExitReason { SL, TP, TIME_EXIT, INVALIDATED }`; `record CostModel(double feeBps, double slippageBps)`.
  - `record SimTrade(Instant entryTime, double entryPrice, Instant exitTime, double exitPrice, ExitReason reason, double r, double mfeR, double maeR, int barsHeld)`.
  - `TradeSimulator.simulate(Side side, ExitPlan plan, Series trigger, int signalIdx, Series m15, CostModel cost): Optional<SimTrade>` — vào `NEXT_OPEN` (open nến `signalIdx+1`); open vượt SL/TP → `INVALIDATED` (trả trade có reason này, `r=0`); duyệt theo **M15** bên trong từng nến kích hoạt; nến chạm cả SL và TP → SL; đang giữ lệnh mà nến mở gap qua SL/TP → khớp ở **giá mở** (theo backtest.md §12.1; README §19 mục 2 viết "giữ mức SL/TP và hủy lệnh" là cho lúc vào lệnh, tức `INVALIDATED`); quá `maxBars` → đóng giá close; R tính theo giá vào thực tế, trừ phí 2 chiều + trượt giá (công thức, MFE/MAE và cách đếm `maxBars` ở "Quyết định trong plan", chốt 2026-12-06); chưa kết thúc → `Optional.empty()` + trạng thái mở (`simulateOpen` trả `OpenState(mfeR, maeR, barsHeld)`).
  - `SignalTrackCommandService.track(Instant now): int` — mọi signal `status=PENDING_ENTRY` hoặc `outcome.state ∈ {WAITING, OPEN}` (không phụ thuộc setup trong request; kể cả setup `DISABLED`): hết `signalExpiryBars` nến M15 kể từ `barTime + 1 nến kích hoạt` → `EXPIRED`; open nến kế tiếp vượt SL/TP → `INVALIDATED`; chạy `TradeSimulator` tới WIN/LOSS/TIME_EXIT (tiếp tục kể cả `EXPIRED`); ghi bằng điều kiện `updatedAt` (optimistic) để hai tick chồng không ghi lùi. Trả số signal đã cập nhật.

- [ ] **Step 1: Test simulator** (README §15): chạm cả SL và TP trong một nến → SL; nến vào lệnh mở gap qua SL → `INVALIDATED`; đang giữ lệnh, nến mở gap qua SL → thoát ở giá mở (R < −1); thoát theo thời gian; phí và trượt giá làm giảm R đúng công thức; dùng M15 bên trong để biết SL chạm trước TP.
- [ ] **Step 2: Test tracker** — signal của setup đã `DISABLED` vẫn được cập nhật tới khi xong; `EXPIRED` vẫn có outcome cuối; chạy hai lần không đổi kết quả.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(signal): trade simulator and signal outcome tracker"`

### Task 13: `tick` đầy đủ và API đọc tín hiệu

**Package:** `modules.signal.application`, `modules.signal.api`.

**Files:**
- Modify: `modules/signal/application/PipelineTickCommandService.java` (từ P0)
- Create: `modules/signal/application/SignalQueryService.java`, `modules/signal/api/SignalController.java`, `api/response/SignalResponse.java`
- Test: `PipelineTickCommandServiceTest` (thêm ca), `SignalControllerTest`, `e2e/SignalPipelineE2ETest.java`

**Interfaces:**
- Produces:
  - Tick: sync (deadline 60 s) → scan (`setups` từ body, deadline 30 s) → `track(now)`; response `{asOf, jobRunId, sync, scan, tracker:{updated}}`. Lỗi scan từng cặp không làm 503. Header `X-Job-Run-Id`, `X-Correlation-Id` vào MDC và `ScanCommand`.
  - `GET /v1/signals?setup=&instrument=&status=&outcome=&from=&to=&page=&size=` (READ; `setup` là `CODE` hoặc `CODE@v`; `outcome` lọc `outcome.state`; sắp xếp `barTime` giảm dần, `_id` tăng dần), `GET /v1/signals/{id}` (READ, 404 `SIGNAL_NOT_FOUND`).

- [ ] **Step 1: Test** — tick hai lần liên tiếp: lần 2 không sinh signal mới, `tracker.updated` không âm; 503 từ sync vẫn lan ra; signal có `createdByJobRun`.
- [ ] **Step 2: E2E** (Testcontainers + WireMock): coin READY + setup APPROVED (tạo thẳng trong DB với `status=APPROVED`, vì duyệt thuộc P2) + dữ liệu fixture có mẫu khớp ở nến cuối → tick → `GET /v1/signals` có 1 signal `PENDING_ENTRY`; tick tiếp sau 4 nến (đẩy Clock và WireMock) → outcome cập nhật.
- [ ] **Step 3:** FAIL → cài đặt → PASS; `mvn -B verify` xanh.
- [ ] **Step 4: Commit** — `git commit -m "feat(signal): full tick pipeline and signal read api"`

## Checklist review (mục 12 `be-code-structure-rules.md`)

| Mục | Kết quả trong plan |
|---|---|
| Core lib | `ValidationException` + `FieldError` của core cho lỗi rule; `ApiResponse`/`PageResponse`; mã ở `TradeBotErrorCode` |
| Cấu trúc | Từng Task ghi package; port `ParamSchemaValidator`, `RuleSource` ở `domain/model`/`domain/compile`; networknt chỉ ở `integrations/jsonschema` (ArchUnit Task 6); `domain/evaluator` tách gói con khi > 10 lớp |
| Đặt tên | `…Evaluator`, `…Calculator`, `…Detector`, `…Resolver`, `…Simulator`, `…Policy`; `get` ném 404, `find` trả `Optional` |
| Kích thước | Evaluator mỗi lớp < 200 dòng; `SignalScanCommandService` tách 8 bước thành phương thức ≤ 40 dòng; tham số > 4 gom vào record (`ScanCommand`, `CompileOptions`) |
| Dễ đọc | enum cho kind/operator/status/flag; record cho spec, kết quả; `sealed` cho `RuleSpec`; comment ghi lý do (DATA_GAP không ghi cursor, SL trước TP) |
| Thư viện thứ ba | networknt trong `integrations`; không ta4j |
| Spring | Constructor injection; executor có giới hạn; `Clock`; test truncation, simulator, idempotency, 401/403/2xx |

## Self-Review

- rule.md §7.3 → Task 7; §8.1–8.2 → Task 2; §8.3 → Task 5; §8.4 → Task 3; §8.5 → Task 6; §8.6 → Task 6; API-012 → Task 9.
- setup.md §7.4 → Task 8; §9 → Task 8, 12; API-001 → P2 (cần run).
- signal.md §7.5 → Task 11; §11.0 → Task 13; §11.1 → Task 11, 12; hiệu năng → Task 11 Step 2.
- aijob §13.1 (trừ criteria-defaults) → Task 7; §13.2 (trừ live-vs-backtest) → Task 7, 8; §13.7 → Task 13.
- README §15 truncation → Task 5; simulator → Task 12; idempotency → Task 11, 13. §21 mục 1 → Task 4; mục 2 → Task 10.
- Ca chưa rõ trong spec đã chốt trong plan: `PENDING_ENTRY` đang có → `ALREADY_SIGNALED`; scan quá giờ → `SCAN_TIMEOUT`; node `STATE` ≥ 50%.
