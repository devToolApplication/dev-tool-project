# Test case — tradebot-explore-fixes

Ngày lập: 2027-01-02. Phạm vi: AC-01..AC-09 trong spec. Đây là tài liệu test, không phải test code.

Quy ước: `TB` = `trade-bot-mcrs`; `WEB` = `dev-tool-web`. ID instrument trong fixture luôn là `BINANCE_UM:<symbol>`. E2E dùng MongoDB riêng, Keycloak và dịch vụ thật; mọi dữ liệu do case tạo có tiền tố `e2e-explore-`, teardown chỉ xoá ID đã ghi nhận.

## UT-xx — Unit / Integration

### UT-01 — Universe rỗng và universe được chọn
- AC: AC-01, AC-02. Phase: 2 — `DraftFlowBlockTest`, `BacktestFlowBlockTest`.
- Điều kiện đầu: instrument query trả `BINANCE_UM:AAAUSDT`, `BINANCE_UM:BBBUSDT` ở `READY`; không trả instrument inactive hoặc trạng thái `SYNCING`.
- Dữ liệu: nhánh rỗng có `target.universe=[]`; nhánh chọn có `target.universe=[BINANCE_UM:BBBUSDT, BINANCE_UM:AAAUSDT]`. Draft AI trả universe `[]` ở nhánh 1 và `[BINANCE_UM:FAKE]` ở nhánh 2.
- Bước: gọi `prepare`, `apply`, rồi dựng yêu cầu backtest cho từng nhánh.
- Kết quả: nhánh rỗng, `prepare.data.universe` và universe setup/run bằng đúng hai ID READY theo thứ tự tăng dần; nhánh chọn, setup/run bằng đúng hai ID đã chọn theo thứ tự chọn. Không giá trị AI nào thay đổi universe hiệu lực. Ca đối chứng `DRAFT_RULE` kiểu `SETUP`: universe AI trả được giữ nguyên, không bị thay.

### UT-02 — Từ chối universe sai
- AC: AC-03. Phase: 1 — `AiJobTargetPolicyTest`, `AiJobCommandServiceTest` hoặc test API tương đương.
- Điều kiện đầu: lookup trả `BINANCE_UM:BTCUSDT` READY và `BINANCE_UM:OLDUSDT` không READY; repository job theo dõi số lần `save`.
- Dữ liệu: lần lượt gửi `BTCUSDT`, `BINANCE_UM:MISSING`, `BINANCE_UM:OLDUSDT`, `universe: 7`, `universe: [BINANCE_UM:BTCUSDT, 7]`; thêm ca lookup rỗng READY với `universe: []` và ca hợp lệ trùng `[BINANCE_UM:BTCUSDT,BINANCE_UM:BTCUSDT,BINANCE_UM:OLDUSDT]` nếu `OLDUSDT` được đặt READY cho riêng ca này.
- Bước: POST `/v1/ai-jobs` với `type=EXPLORE_IDEA`, `budget=1` và từng target trên.
- Kết quả: mỗi ca sai trả HTTP 400, error field là `target.universe`, không gọi `save` và không sinh job; mã lỗi là mã target-invalid đang dùng cho validation target. Ca trùng hợp lệ lưu `[BINANCE_UM:BTCUSDT,BINANCE_UM:OLDUSDT]` đúng một lần mỗi ID, giữ thứ tự lần xuất hiện đầu.

### UT-03 — Nhận timeframes mới, legacy và target job cũ
- AC: AC-05. Phase: 1 — `AiJobTargetPolicyTest`, `AiJobTargetTest`.
- Điều kiện đầu: target có `idea="test"`, `budget=1`.
- Dữ liệu: `timeframes=[M15,H1,H1]`; legacy `timeframe=H4`; cả hai với `timeframes=[D1]`, `timeframe=H4`; `timeframes=[]`; giá trị `W1`; sai kiểu `timeframes="H1"` và `[H1,7]`. Target lưu từ job cũ chỉ có `timeframe=H1`.
- Bước: validate/đọc từng target, rồi serialize target đã đọc.
- Kết quả: danh sách mới thành `[M15,H1]`; legacy thành `[H4]`; khi có cả hai dùng `[D1]`; danh sách rỗng là không ràng buộc; job cũ đọc thành `[H1]`. Giá trị/kiểu sai trả 400 với field `target.timeframes`, không âm thầm coi như rỗng.

### UT-04 — Chặn setup ngoài khung cho phép
- AC: AC-06. Phase: 2 — `DraftFlowBlockTest`.
- Điều kiện đầu: job khám phá có `timeframes=[H1,H4]`; spy trên `rules.create` và `setups.createDraft`.
- Dữ liệu: AI output lần 1 có `setupJson.triggerTimeframe=M15`; output hợp lệ lần sau có `triggerTimeframe=H4`. Lặp thêm với `timeframes=[]`, `triggerTimeframe=D1`.
- Bước: apply output lần 1, đưa validation error vào lần draft tiếp theo, rồi apply output hợp lệ; cuối cùng thử ca không giới hạn khung.
- Kết quả: lần 1 báo field `setupJson.triggerTimeframe`, thông báo nêu `H1, H4`, và cả hai spy có 0 lần gọi; lỗi được chuyển thành `previousErrors` cho lần soạn kế tiếp. `H4` được lưu; khi không giới hạn, `D1` được chấp nhận.

### UT-05 — UI hiển thị mã ngắn, gửi ID đầy đủ
- AC: AC-04. Phase: 3 — test component `explore-idea.component` và dialog.
- Điều kiện đầu: `listChoices()` trả `{value: "BINANCE_UM:BTCUSDT", label: "BTCUSDT"}`.
- Dữ liệu: chọn `BTCUSDT` và `H1`, `H4`; ca biên không chọn coin/khung.
- Bước: mở dialog, xác nhận lựa chọn hiển thị mã ngắn, chọn giá trị và submit; kiểm tra request tới `AiJobsStore`.
- Kết quả: UI hiện `BTCUSDT`; request chứa `universe=[BINANCE_UM:BTCUSDT]`, `timeframes=[H1,H4]`, không gửi `BTCUSDT` làm value. Ca để trống gửi hai mảng `[]`.

### UT-06 — previousRounds chứa setup, metrics và failed checks
- AC: AC-07. Phase: 2 — `ExploreRoundQueryServiceTest`, `DraftFlowBlockTest`.
- Điều kiện đầu: vòng trước có setup link `e2e-explore-setup-01@1`, backtest run `e2e-explore-run-01`; repository trả đúng version 1.
- Dữ liệu: vòng FAIL với `failReason=VERDICT_FAILED`; metrics `{expectancyR:0.25,trades:40,winRatePct:55,profitFactor:+Infinity,maxDrawdownPct:12.5,cagrPct:7.25}`; failed check `{name:MIN_TRADES,threshold:50,actual:40}`. Setup fixture (đọc qua `SetupQueryService` giả, là một `Setup` thật) có `side=BUY`, `triggerTimeframe=H1`, rule có `alias=e2e-explore-rule`; các phần `stopLoss`, `takeProfit`, `timeExit`, `guards`, `trailingStop`, `partialTakeProfit` đều có fixture value.
- Bước: ghi step backtest hoàn tất, rồi gọi `rounds()` và `tradebot-draft.prepare()`.
- Kết quả: vòng 1 có đủ `round`, `setupCode`, `setupVersion`, `backtestRunId`, `pass=false`, `failReason`, `metrics`, `failedChecks`, `setup`. `profitFactor` được serialize thành `null`; 5 metric khác giữ nguyên số; `rule.alias` và 6 phần cấu hình giữ đúng fixture value.

- Kèm theo: `ExploreFlowIntegrationTest` (assertion cũ chỉ mong `expectancyR`) so đúng cả map 6 chỉ số `expectancyR, trades, winRatePct, profitFactor, maxDrawdownPct, cagrPct` của bước backtest.

### UT-07 — Job/round cũ thiếu trường và vòng check lỗi
- AC: AC-07. Phase: 1–2 — `AiJobTargetTest`, `ExploreRoundQueryServiceTest`.
- Điều kiện đầu: có job đã lưu theo schema cũ và step cũ chỉ có `expectancyR`.
- Dữ liệu: target cũ `{idea:"test",budget:1,timeframe:"H1"}`; backtest result cũ `{metrics:{expectancyR:0.25}}`; thêm một `tradebot-check` FAIL có link setup `e2e-explore-setup-02@1`.
- Bước: load job, dựng `previousRounds`; lookup setup cho vòng check.
- Kết quả: job load không exception, timeframe cũ thành `[H1]`; vòng backtest vẫn có `expectancyR=0.25`, trường metrics mới thiếu để trống/null và `setup=null` nếu không có link. Vòng check có `pass=false`, lý do lỗi, `setupCode`, `setupVersion=1` và setup fixture khi tìm thấy.

### UT-08 — Exhausted ở ngân sách cuối, pass vẫn thắng
- AC: AC-08. Phase: 2 — `BacktestFlowBlockTest` và test điều phối flow.
- Điều kiện đầu: lần đọc job sau khi tạo run trả `usage.backtests=1`, `limits.backtests=1`; run đã DONE và có verdict fail.
- Dữ liệu: run `e2e-explore-run-01`, setup `e2e-explore-setup-01@1`, `failReason=VERDICT_FAILED`, metrics expectancy `-0.1`; ca đối chứng cùng budget nhưng verdict pass.
- Bước: xử lý verdict cho hai run; theo dõi số lần draft hợp lệ, backtest và report.
- Kết quả: fail cuối trả `EXHAUSTED`, giữ `backtestRunId`, metrics và `failReason`; flow gọi report ngay, có đúng 1 backtest và không tạo draft hợp lệ thứ hai. Ca pass cuối trả `PASS`, không bị đổi thành `EXHAUSTED`.
- Ca còn ngân sách (`usage.backtests=1`, `limits.backtests=2`) với verdict fail: trả `FAIL`, không phải `EXHAUSTED`.
- Ca run `FAILED` hoặc `CANCELLED` ở ngân sách cuối: trả `EXHAUSTED`, giữ `failReason` là mã lỗi của run.

## E2E-xx

Chạy trên local stack theo `e2e/tradebot-ai-flows/`: MongoDB riêng, Trade-Bot, AI Agent, SDK, Keycloak thật. Case dùng mã test riêng, không dùng dữ liệu production; mọi artifact được track và cleanup theo ID.

### E2E-01 — Universe rỗng đi tới backtest
- AC: AC-01, AC-09. Phase: B6–B7.
- Điều kiện đầu: Mongo E2E có ít nhất 2 instrument fixture READY có candle, `I1` và `I2`; ghi lại tập `R` gồm mọi mã đang bật và READY ngay trước khi tạo job; AI Agent/SDK sẵn sàng.
- Dữ liệu: POST payload cùng shape web: `{type:EXPLORE_IDEA,target:{idea:"e2e-explore-blank",budget:1,universe:[],timeframes:[]}}`.
- Bước: tạo job bằng Keycloak admin; đợi job kết thúc; đọc setup, run và timeline.
- Kết quả: timeline có `tradebot-backtest` kết thúc (note `FINISHED`; block service không ghi `STARTED`) ít nhất 1 lần; setup và run dùng đúng tập `R`; job có summary cuối, không yêu cầu backtest phải pass.

### E2E-02 — Universe chọn dùng mã canonical
- AC: AC-02, AC-09. Phase: B6–B7.
- Điều kiện đầu: `I1=BINANCE_UM:E2EEXPL<suffix>A` và `I2=BINANCE_UM:E2EEXPL<suffix>B` READY, mỗi mã có candle fixture; suffix duy nhất của lượt chạy.
- Dữ liệu: payload `{type:EXPLORE_IDEA,target:{idea:"e2e-explore-selected",budget:1,universe:[I2,I1],timeframes:[H1]}}`.
- Bước: tạo job bằng API thật; đợi block backtest; lấy setup/run từ result links và DB E2E.
- Kết quả: request được nhận; setup universe chính xác `[I2,I1]`; run chỉ dùng tập `{I1,I2}`; timeline có ít nhất 1 `tradebot-backtest`. Mã ngắn không xuất hiện trong target.

### E2E-03 — Form gửi mã đầy đủ và khung đã chọn
- AC: AC-04, AC-06. Phase: B6–B7.
- Điều kiện đầu: Chromium mở WEB ở 375px và 1440px, đăng nhập Keycloak; instrument choice có value `I1` và label `E2EEXPL<suffix>A`.
- Dữ liệu: form chọn label `E2EEXPL<suffix>A`, khung `[H1,H4]`, ngân sách `1`.
- Bước: submit form; ghi nhận POST tạo job và chờ setup được tạo.
- Kết quả: cả hai viewport hiển thị label ngắn; POST có `target.universe=[I1]`, `target.timeframes=[H1,H4]`; setup cuối có `triggerTimeframe` là `H1` hoặc `H4`; block backtest được gọi ít nhất 1 lần.

### E2E-04 — Hết ngân sách đi thẳng tới report
- AC: AC-08. Phase: B6–B7.
- Điều kiện đầu: có instrument fixture và candle history 31 tháng; cấu hình verdict yêu cầu 3 năm OOS; AI Agent/SDK thật sẵn sàng.
- Dữ liệu: universe `[I1]`, `timeframes=[H1]`, `budget=1`, idea có tiền tố `e2e-explore-`.
- Bước: chạy job tới terminal; đọc timeline và report result.
- Kết quả: job `SUCCEEDED`, `passCount=0`, summary không rỗng; có đúng 1 `tradebot-backtest` outcome `EXHAUSTED`, tiếp theo có `tradebot-explore-report`; không có backtest thứ hai.

### E2E-05 — Vòng hai nhận dữ liệu vòng một
- AC: AC-07. Phase: B6–B7.
- Điều kiện đầu: instrument fixture có candle M15 từ 2020-01-01 để run chạy tới `DONE` và có verdict; Mongo E2E riêng và AI Agent/SDK thật sẵn sàng.
- Dữ liệu: job có universe `[I1]`, `timeframes=[H1]`, `budget=2`; idea yêu cầu setup hợp lệ, có tiền tố `e2e-explore-`.
- Bước: chạy job tới terminal; đọc `ai_flow_steps` theo `runId` của job, chọn lần `tradebot-draft` thứ hai và `data.previousRounds[0]`.
- Kết quả: có ít nhất 2 draft; `previousRounds` của draft thứ hai có đúng 1 vòng backtest trước đó với `setupCode`, `setupVersion`, `backtestRunId`, `pass=false`, `failReason`, `metrics`, `failedChecks`, `setup`. Các trường setup gồm `side`, `triggerTimeframe`, `rule`, `stopLoss`, `takeProfit`, `timeExit`, `guards`, `trailingStop`, `partialTakeProfit`; metric số không hữu hạn là `null`. `metrics` có đủ `expectancyR, trades, winRatePct, profitFactor, maxDrawdownPct, cagrPct`; `failedChecks` không rỗng, mỗi phần tử có `name, threshold, actual`.

### E2E-06 — API từ chối đích sai và nhận dạng timeframe cũ
- AC: AC-03, AC-05. Phase: B6–B7.
- Điều kiện đầu: một instrument fixture READY `I1` và một instrument fixture chưa READY `I3` (`syncState.status=NEW`).
- Bước: gọi `POST /v1/ai-jobs` thật bằng admin với từng payload `EXPLORE_IDEA` (budget 1): universe mã ngắn của `I1`; universe mã không tồn tại; universe `[I3]`; `timeframes=["W1"]`; `timeframes=[1]`. Sau đó gửi payload dùng khoá cũ `timeframe:"H1"` với universe `[I1]`, rồi dừng job ngay.
- Kết quả: 5 request sai trả 422 (mã sẵn có của `AI_JOB_TARGET_INVALID`) với `errorCode` của đích job và lỗi ở đúng field `target.universe` hoặc `target.timeframes`; không có job nào được tạo cho các `idea` đó (đếm trong DB bằng 0). Request khoá cũ trả 202, job trả về có `target.timeframes=["H1"]`; dừng job trả 2xx và job ở trạng thái kết thúc.

## Hồi quy: bộ `tradebot-ai-flows` bị AC-08 đổi kỳ vọng
- `E2E-10` nhánh ngân sách 1: backtest không đạt trả thẳng `EXHAUSTED`, nên danh sách outcome của `tradebot-backtest` đúng bằng `['EXHAUSTED']` (trước đây mong cả `FAIL` và `EXHAUSTED`).
- `E2E-11` kiểm pending, huỷ và quá hạn, không kiểm ngân sách: job seed dùng `budget: 2` để outcome vẫn là `pass`/`fail` như assertion cũ.
