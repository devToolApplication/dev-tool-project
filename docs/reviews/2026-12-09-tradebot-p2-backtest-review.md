# Review P2 backtest (`trade-bot-mcrs`, module `backtest`)

- Ngày: 2026-12-09
- Phạm vi: `services/trade-bot-mcrs/src/main/java/.../modules/backtest` (120 file) và test (34 file). Module `analysis`, `report`, phần duyệt setup (Task 8–11) chưa review sâu trong lần này.
- Đối chiếu với:
  - Spec: `docs/superpowers/specs/tradebot/trade-bot-mcrs/backtest.md` §7.6–7.8, §12.
  - Plan: `docs/superpowers/plans/2026-12-04-tradebot-p2-backtest.md`, gồm các quyết định BT-Q1…Q17.
  - Test case: `docs/superpowers/test-cases/tradebot/30-backtest.md`.
  - Rule: `docs/standards/rules/be-code-structure-rules.md`.
- Trạng thái git: cả thư mục `modules/backtest/` đang **untracked**, chưa commit. Các bước "Commit" trong plan đều chưa tick.

## Kết quả chạy test

Lệnh chạy:

```
mvnw -B test -Dtest="com.lamld.tradebotmcrs.modules.backtest.**.*Test,ArchitectureRulesTest"
```

Kết quả: **115 test, 0 fail, BUILD SUCCESS**. `ArchitectureRulesTest` pass.

Ba lớp test cần Mongo thật chạy **0 test** vì máy không có Mongo nên bị bỏ qua:
- `BacktestRunRepositoryImplTest`
- `BacktestWorkerSlotRepositoryTest`
- `ExperimentRepositoryImplTest`

Vì vậy các ca BT-021 (claim độc quyền), BT-022/023 (requeue) và ràng buộc ngân sách trên Mongo không được kiểm chứng **trong lần chạy local này**.

Mục "Verification and remaining gates" của plan ghi các lượt chạy có chọn lọc trên Mongo K8s qua NodePort đều pass:
- `BacktestRunRepositoryImplTest` 2/2.
- `BacktestWorkerSlotRepositoryTest` 2/2.
- `ExperimentRepositoryImplTest` 3/3.
- `BacktestE2ETest` 2/2.
- `ScanBacktestParityTest` 1/1.

Review này không chạy lại các lượt đó. Nhận xét rằng E2E nghiệp vụ còn mỏng (mục 5) vẫn giữ nguyên.

## Tóm tắt

| Mức | Số lượng | Ghi chú |
|---|---|---|
| Cao (sai kết quả hoặc case P0 sẽ fail) | 5 | Mục 1.1–1.5 |
| Trung bình (lệch spec, test case hoặc quyết định BT-Q) | 7 | Mục 2.1, 2.3–2.8. Mục 2.2 đã hạ xuống thành thiếu test |
| Thấp (rule code, dọn dẹp) | 4 | Mục 3.2–3.5. Mục 3.1 chỉ là gợi ý |

Phần đã đúng (mục 4):
- Đã sửa lỗi P2 nêu trong review trước: `RunController` không còn import `infrastructure`.
- Hàng đợi, lease, huỷ và timeout làm kỹ.
- Ngân sách được giữ chỗ atomic.
- Có kiểm tất định.
- Walk-forward planner đúng bảng 6 cửa sổ.

---

## 1. Mức cao

### 1.1 CAGR lệch 1 ngày → mọi `cagrPct`/`calmar` sai so với số tính tay

Vị trí:
- `PortfolioSimulator.run` thêm điểm cuối đường vốn tại `config.to()`. Giá trị này là `toExclusive`: QUICK lấy `period.to + 1 ngày 00:00`, WF lấy đầu tháng sau đoạn test cuối.
- `PerformanceCalculator.cagr` tính `days = between(date(first), date(last) + 1)`, tức cộng thêm 1 lần nữa.

Hệ quả:
- QUICK 2020-01-01..2024-12-31 ra **1828** ngày, BT-Q4 yêu cầu 1827.
- OOS 2022-01..2024-12 ra **1097** ngày, yêu cầu 1096.
- Tính lại với dữ liệu của test case: `$R3` cho `cagrPct ≈ 114.94` (mong đợi 115.0240); `$R1` cho `≈ 114.28` (mong đợi 114.4240). Cả hai lệch xa hơn dung sai 1e-4.

Các case fail: BT-040, BT-051, BT-053, BT-054, BT-042 (per-instrument không bị vì đường vốn từng mã kết thúc ở `exitTime`).

Vì sao test hiện có không bắt được: `PerformanceCalculatorTest` dựng đường vốn bằng tay với điểm cuối ở ngày cuối thật, không đi qua `PortfolioSimulator`.

Sửa: CAGR lấy số ngày từ khoảng được truyền vào (`from`, `toExclusive`), dùng `between(from, toExclusive)` và không `+1`. Hoặc đặt điểm cuối đường vốn ở `toExclusive − 1 ms`. Thêm test engine so `cagrPct` với bảng "Con số tính tay".

### 1.2 `perYear` có thêm năm ma (2025) và `worstYearPct` bị ảnh hưởng

Cùng nguyên nhân với 1.1: điểm cuối `2025-01-01T00:00Z` rơi vào năm 2025, nên `yearMetrics` sinh thêm phần tử `{year: 2025, returnPct: 0, maxDdPct: 0, trades: 0}`.

Hệ quả:
- BT-040 yêu cầu đúng 5 phần tử 2020..2024; BT-051 yêu cầu chỉ có 2022–2024.
- `worstYearPct` lấy min, nên năm ma 0% có thể thành năm "tệ nhất" (ví dụ `$R1` báo 0 thay vì 100.7708). Check vẫn đạt nhưng `actual` sai.
- Một chiến lược mọi năm đều lỗ sẽ bị năm ma kéo `worstYearPct` lên 0%, và check có thể đạt sai.

### 1.3 Ghi đè từng phần `criteria`/`search`/`walkForward`/`budget` làm các trường còn lại thành 0

Vị trí: `ExperimentCreateRequest` nhận thẳng record domain `Criteria`, `SearchConfig`, `WalkForwardConfig`, `BudgetConfig` (kiểu nguyên thuỷ, không có giá trị mặc định). `ExperimentCreateCommand` chỉ thay khi **cả object** là `null`.

Hệ quả:
- BT-003 gửi `criteria: {maxDrawdownPct: 25}`. Kết quả là `oosYears = 0`, `totalTrades = 0`, `cagrPct = 0`, `profitableInstrumentsPct = 0`… nên **verdict gần như luôn PASS**. Đây là lỗ hổng cho rào chắn duyệt setup.
- `search: {maxCandidates: 20, defaultSeed: 7}` làm `minTradesTrain = 0`.
- `walkForward` thiếu `holdoutMonths` thì có giá trị 0; cái này vô hại.

Sửa: dùng request record riêng ở `api/request` với trường `Integer`/`Double` nullable, rồi merge từng trường với `DEFAULT` trong `toCommand()`.

### 1.4 Body sai trả 500 thay vì 400 (BT-003, BT-011)

- `ExperimentCreateRequest`/`RunCreateRequest` không có ràng buộc: `@Min(1)` cho `trainMonths`/`testMonths`/`stepMonths`/`maxCandidates`/`maxRuns`/`maxConcurrent`, `@Min(0)` cho `holdoutMonths`.
- Các kiểm tra nằm trong constructor của `ExperimentCreateCommand`/`RunCreateCommand` và ném `IllegalArgumentException`. `GlobalExceptionHandler` của core không bắt `IllegalArgumentException`, nên trả **500**. Các ca bị ảnh hưởng:
  - `budget.maxRuns: -1` (BT-003).
  - `period.from > period.to` (BT-011 bước 5 yêu cầu 400 `field = period`).
  - Mã instrument sai định dạng (`InstrumentId.parse`).
- `walkForward.trainMonths: 0` hoặc `search.maxCandidates: 0` được **chấp nhận** khi tạo, đã trừ ngân sách. Đến lúc chạy, `WalkForwardPlanner`/`RandomSearchSampler` ném `IllegalArgumentException`, run thành `FAILED INTERNAL_ERROR`.

Sửa: thêm Bean Validation trên request record (core trả 400 `VALIDATION_FAILED` kèm `field`); kiểm `period` bằng `@AssertTrue` hoặc ném `ValidationException` có `FieldError("period")` ở service.

### 1.5 `GET /v1/runs/{id}` thiếu phần lớn `result` và trạng thái hàng đợi

`RunResponse.Summary` chỉ có `portfolio, perInstrument, perYear, verdict, liveParams`. Thiếu:

| Thiếu | Case cần |
|---|---|
| `perWindow`, `paramStability`, `liveParamsWindow` | BT-050, BT-054, BT-057, BT-062 |
| `sensitivity`, `randomBaseline`, `holdout` | BT-060, BT-061, BT-062 |
| `skipped` (`invalidated`, `dataGap` theo mã) | BT-047 |
| `lease`, `attempts`, `engineVersion`, `dataFingerprint`, `aiJobId` | BT-020, BT-022 |

Plan Task 7 chỉ loại `oosTrades`. E2E hiện đọc `perWindow` trực tiếp từ Mongo (`persistedRun.getResult()`), nên không phát hiện được thiếu này.

---

## 2. Mức trung bình

### 2.1 Cảnh báo `MANY_VARIANTS_TRIED` chưa có
Không có chuỗi nào trong `src/main`. Plan ("Quyết định trong plan") và BT-063 yêu cầu verdict có warning này khi `variantsTried > 1000`.

### 2.2 Quyền huỷ run: hạ xuống, không phải lỗi code (sửa lại sau phản hồi)
- **Kết luận ban đầu sai.** `security.md` §14 quy định `VIEWER ⊂ OPERATOR ⊂ ADMIN` là composite trong Keycloak. Vì vậy token ADMIN thật luôn có `TRADE_BOT_OPERATOR`, và quyền theo plan (`OPERATOR` hoặc `AI`) vốn đã cho ADMIN huỷ.
- Plan, BT-150 (ADMIN, OPERATOR, AI đều được 200) và code (`OPERATE or DRAFT_WRITE`) cho cùng một kết quả. Khác biệt duy nhất: token test chỉ mang role ADMIN, không có composite, vẫn được nhận.
- **Còn hai việc:**
  - Test `cancelRunAllowsOperatorAndAiOnly` chỉ kiểm OPERATOR. Cần thêm ADMIN, AI, SERVICE (403) theo BT-150 và đổi tên test.
  - Plan Task 7 nhắc hằng `Permissions.OPERATE_OR_AI` nhưng hằng này không tồn tại. Nên tạo hằng đó và dùng trong code, hoặc sửa câu chữ trong plan.

### 2.3 Điều kiện mã đủ dữ liệu chỉ xét điểm bắt đầu
`BacktestEngine.eligible` chỉ kiểm `historyStart + warmup ≤ trainStart`. §12.4 yêu cầu đủ dữ liệu cho **cả đoạn train lẫn test**. Mã bị huỷ niêm yết hoặc dừng đồng bộ giữa chừng (`lastClosedOpenTime` trước `testTo`) vẫn được tính tham gia cửa sổ, nên `testWindows` và mẫu số `profitableInstrumentsPct` bị đếm thừa.

### 2.4 `dataFingerprint` chỉ có khi run chạy, không có lúc tạo
Fingerprint được tính trong `BacktestRunner` và ghi cùng lúc `markDone`. Hệ quả:
- BT-010 bước 2 mong đợi 64 ký tự hex ngay khi run vừa `QUEUED`.
- BT-016 so fingerprint giữa các run.
- Run `FAILED`/`CANCELLED` không bao giờ có fingerprint.

Cách hiện tại phản ánh đúng dữ liệu thực dùng, nhưng lệch test case. Cần chốt một trong hai rồi sửa phía còn lại.

### 2.5 Lỗi lưu ở trường `errorCode`, test case đọc `error.code`
Spec §7.7 dùng `error`; BT-023 và BT-056 đọc `error.code`. Code lưu và trả `errorCode` dạng chuỗi phẳng. Cần thống nhất.

### 2.6 `_id` của `backtest_trades` khác spec
Code dùng `"<runId>|<batchId>|<instrumentId>"`, trong đó `batchId` là lease owner (UUID). Spec §7.8 và BT-020 dùng `"<runId>|<instrumentId>"`. Việc thêm `batchId` có lý do (chống ghi đôi khi lease bị cướp), nhưng cần cập nhật spec và test case, hoặc đổi `_id` về dạng spec và giữ `batchId` thành trường riêng.

### 2.7 Run `FAILED LEASE_EXPIRED` không dọn `backtest_trades` dở dang
Trong `requeueExpired`, nhánh FAILED chỉ nhả chỗ ngân sách (`releaseExpiredFailures`) mà không gọi `deleteRunTrades`. Nếu worker chết sau `storeRunTrades` nhưng trước `markDone`, document vẫn còn. BT-023 yêu cầu "không có `backtest_trades`". Phía đọc đã lọc theo `tradeBatchId`, nên chỉ thừa dữ liệu, không trả sai.

### 2.8 `lease.owner` là UUID ngẫu nhiên cho mỗi lần claim, không phải định danh node
BT-022 mong đợi `lease.owner` là node hiện tại. Spec ví dụ `"node-1"`. Nên dùng tên pod (`HOSTNAME`) cộng hậu tố, để log và sự cố truy được về node.

---

## 3. Mức thấp (rule `be-code-structure-rules.md`)

| # | Vi phạm | Vị trí |
|---|---|---|
| 3.1 | **Gợi ý, không phải vi phạm.** Rule §5.3 cấm đúng các từ `process`, `handle`, `doWork`, `execute`, `run`, không có wildcard. Mục `check…` trong cùng bảng có dấu `…` để chỉ tiền tố, còn các từ này thì không. Các tên `processCandidate`, `processEventsAt`, `executeClaimed`, `runTask` không bị cấm. Có thể cân nhắc đổi sang động từ cụ thể theo §5.1 | `InstrumentPass.processCandidates/processCandidate`, `CandidateTradeGenerator.processIndex/processSimulation`, `PortfolioSimulator.processEventsAt`, `BacktestRunner.executeClaimed`, `common/task/TaskRunner.runTask` |
| 3.2 | Class > 400 dòng (**PHẢI tách**) | `BacktestRunner` 449 dòng. `BacktestEngine` 398 dòng thì **không vi phạm**, chỉ vượt mức NÊN 250, giống nhiều class khác |
| 3.3 | Method > 40 dòng (**PHẢI tách**) | `BacktestRunner.executeClaimed` (~70 dòng), `RunCommandService.create` (~50 dòng) |
| 3.4 | Tên đầy đủ package viết inline thay vì import | `RunCommandService`, `ExperimentRepositoryImpl`, `TradeQueryService`… (`com.lamld...RunMode.QUICK`, `java.util.LinkedHashSet`) |
| 3.5 | `TradeQueryService` nạp toàn bộ lệnh của run vào bộ nhớ rồi mới lọc và phân trang | Chấp nhận được với ~10k lệnh/run. Nên lọc ở Mongo (`$unwind` + `$match`) nếu run lớn |

Ngoài ra, `InstrumentPass` đặt ở `application`, còn plan Task 3 ghi `domain.simulation`. Lớp này gọi service setup/marketdata nên để ở `application` là hợp lý, nhưng cần sửa plan cho khớp.

---

## 4. Phần đã đúng

- **Kiến trúc:** `RunController` chỉ gọi `TradeQueryService`, `ArchitectureRulesTest` pass. `domain` không import Spring/Mongo. Lỗi dùng exception của core kèm `TradeBotErrorCode`, mã và HTTP status đúng plan (429, 409, 422, 504).
- **Ngân sách (BT-013/014/015):** `reserveRun` là một `findAndModify`, điều kiện `used < maxRuns` và `active < maxConcurrent`. Có bù trừ khi insert run lỗi. Huỷ hoặc `FAILED` không hoàn `used` (đúng BT-Q8). Có `reconcileActiveReservations` để tự chữa.
- **Hàng đợi:**
  - Claim là `findAndModify` sắp `createdAt`.
  - Requeue có điều kiện `attempts` để tránh tăng hai lần; `attempts < 2` thì về QUEUED, ngược lại FAILED `LEASE_EXPIRED`.
  - Gia hạn lease 30 s.
  - Timeout báo `RUN_TIMEOUT`.
  - Huỷ khi đang RUNNING thì `cancelRequested`, sau đó CANCELLED và xoá trades.
  - `markDone` bị chặn khi có `cancelRequested`.
  - `ForkJoinPool(max(1, cores−2))` riêng cho mỗi job và `shutdownNow` trong `finally`.
- **Walk-forward:** bảng 6 cửa sổ đúng. `liveParams` chạy thêm lần chọn trên `trainMonths` cuối dữ liệu hoặc trước holdout, ghi `liveParamsWindow` (BT-Q7). Hoà Calmar thì chọn chỉ số nhỏ nhất (BT-Q9). `minTradesTrain` được áp dụng. Vốn OOS lãi kép nối tiếp qua các cửa sổ. `oosYears` tính bằng tổng tháng test / 12 (BT-Q4). Không mã nào đủ dữ liệu thì `NO_ELIGIBLE_WINDOW`.
- **Chỉ số và verdict:** ngưỡng so `≥`/`≤`. Mẫu số `profitableInstrumentsPct` loại mã < 5 lệnh hoặc < 2 cửa sổ; mẫu số 0 thì check trượt. Calmar vô cực trả `null` kèm cờ. Chuỗi thua dùng `r < 0`, `r = 0` cắt chuỗi. CV dùng độ lệch chuẩn tổng thể; tham số chuỗi dùng `1 − tần suất`.
- **QUICK:** có `QUICK_NOT_APPROVABLE`; `liveParams = null`; kèm `searchSpace` thì 400 `SEARCH_SPACE_INVALID`.
- **Tài khoản chung:** ưu tiên `entryTime` rồi thứ tự universe; tối đa 10 vị thế; rủi ro 1% vốn hiện tại; mark-to-market tính cả lỗ chưa chốt.
- **Trades API:** `size ≤ 500`; `minR > maxR` thì 400; run chưa `DONE` thì 422 `RUN_NOT_DONE`; sắp `entryTime` rồi thứ tự universe.
- **Collection:** `backtest_trades` bật zstd; có hai index §7.7.

## 5. Độ phủ test case BT so với test hiện có

- **Có test đơn vị hoặc service tương ứng:**
  - BT-001, 013, 014, 015 (bước 1), 021–028.
  - BT-044 (simulator), 045 (một phần), 046, 057, 059 (repo), 060, 061, 064, 065 (thiếu bước 3 và 7).
  - BT-070, 071.
- **E2E:** chỉ có `BacktestE2ETest`, gồm 2 test. Luồng WF → leaderboard → báo cáo → duyệt → tick chỉ assert dạng `trades ≥ 100`, `pass = true`, không so số tính tay.
- **Chưa có test nào, dù test case đánh dấu "Agent phải viết trước":**
  - BT-003, 004, 005, 006, 011, 012, 016, 020.
  - BT-040, 041, 042, 043, 047.
  - BT-050 → 056, 058 (bước 2), 062, 063.
  - Đây là các ca sẽ bắt được lỗi 1.1–1.5 và 2.1.

## 6. Việc cần làm (ưu tiên)

1. Sửa 1.1 và 1.2 (CAGR, năm ma), thêm test engine đối chiếu bảng "Con số tính tay" của `$R1` và `$R3`.
2. Sửa 1.3 và 1.4: request DTO riêng, merge từng trường, Bean Validation, không để `IllegalArgumentException` lọt ra controller.
3. Sửa 1.5: mở rộng `RunResponse` với đủ `result` (trừ `oosTrades`), `lease`, `attempts`, `engineVersion`, `dataFingerprint`, `aiJobId`, `skipped`.
4. Làm 2.1 (`MANY_VARIANTS_TRIED`). Bổ sung test quyền huỷ run theo BT-150 (2.2). Chốt 2.4, 2.5, 2.6 với chủ dự án rồi sửa code hoặc tài liệu.
5. Viết các E2E BT-040/041/050/051/053/054/055/056 dùng fixture 02 §30.
6. Dọn mục 3, rồi commit theo từng Task của plan.
