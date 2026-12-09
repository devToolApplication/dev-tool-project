# Tradebot – Backtest và thử nghiệm (backtest)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Collection `experiments`, `backtest_runs`, `backtest_trades`; simulator; walk-forward; chỉ số; hàng đợi.
- Phụ thuộc: `marketdata`, `rule`, `setup`; ngân sách experiment là đầu vào của `aijob`.
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

---

### 7.6 `experiments`
```json
{
  "_id": "exp_...",
  "title": "Bán tại kháng cự có đảo chiều",
  "intent": "nguyên văn yêu cầu của chủ dự án",
  "criteria": { ...ngưỡng mặc định hoặc ghi đè... },
  "walkForward": { "trainMonths": 24, "testMonths": 6, "stepMonths": 6, "mode": "ROLLING" },
  "search": { "maxCandidates": 200, "defaultSeed": 42 },
  "budget": { "maxRuns": 200, "used": 37, "maxConcurrent": 4 },
  "status": "OPEN | CLOSED",
  "notes": [ { "at": "...", "text": "Giả thuyết: SL quá sát…" } ],
  "createdAt": "...", "createdBy": "trade-bot-ai"
}
```

### 7.7 `backtest_runs` (đồng thời là hàng đợi job) **[Đề xuất]**
```json
{
  "_id": "run_...",
  "experimentId": "exp_...",
  "setup": { "code": "SELL_RES_REJECT", "version": 4 },
  "mode": "QUICK | WALK_FORWARD",
  "universe": ["BINANCE_UM:BTCUSDT", "..."],
  "period": { "from": "2020-01-01", "to": "2026-12-01" },
  "searchSpace": { "rej.touch.lookbackBars": { "min": 50, "max": 300, "step": 10 },
                   "tp.ratio": { "values": [1.5, 2, 2.5, 3] } },
  "seed": 42,
  "status": "QUEUED | RUNNING | DONE | FAILED | CANCELLED",
  "lease": { "owner": "node-1", "until": "..." },
  "progress": { "phase": "WINDOW 3/9", "pct": 41 },
  "engineVersion": "1.0.0",
  "dataFingerprint": "sha256 của (instrument, ngày, n, rev) trong khoảng",
  "result": {
    "portfolio": { ...metrics... },
    "perInstrument": [ { "instrumentId": "...", ...metrics... } ],
    "perYear": [ { "year": 2023, "returnPct": 18.2, "maxDdPct": 9.1, "trades": 41 } ],
    "perWindow": [ { "train": ["2020-01","2021-12"], "test": ["2022-01","2022-06"],
                     "bestParams": {...}, "trainObjective": 2.1, "candidatesTried": 200, "test": {...metrics...} } ],
    "paramStability": { "byParam": { "rej.touch.lookbackBars": { "cv": 0.18, "values": [150,160,140] } }, "score": 0.81 },
    "liveParams": { ...bestParams của cửa sổ huấn luyện mới nhất... },
    "verdict": { "pass": false, "checks": [ { "name": "maxDrawdownPct", "threshold": 20, "actual": 24.3, "pass": false } ] }
  },
  "error": null,
  "createdAt": "...", "startedAt": "...", "finishedAt": "..."
}
```
Index: `{ status: 1, createdAt: 1 }` (worker lấy job), `{ experimentId: 1, createdAt: -1 }`.

### 7.8 `backtest_trades`: mỗi document chứa các lệnh của một (run, mã) **[Đề xuất]**
```json
{
  "_id": "run_...|BINANCE_UM:BTCUSDT",
  "runId": "run_...", "instrumentId": "BINANCE_UM:BTCUSDT",
  "trades": [
    { "n": 1, "window": 3, "signalTime": "...", "entryTime": "...", "entry": 97010, "sl": 97700, "tp": 95630,
      "exitTime": "...", "exit": 97700, "exitReason": "SL | TP | TIME_EXIT", "r": -1.0, "pnlPct": -1.02,
      "mfeR": 0.8, "maeR": -1.0, "barsHeld": 7,
      "facts": { ... }, "context": { "htfTrend": "DOWN", "volRegime": "HIGH", "slAtr": 0.9, "hourUtc": 14, "dow": "TUE" },
      "portfolioTaken": true }
  ]
}
```
- **Chỉ lưu lệnh ngoài mẫu** (các đoạn kiểm tra) của bộ tham số được chọn ở mỗi cửa sổ. Hàng trăm bộ ứng viên trong đoạn huấn luyện chỉ được lưu chỉ số tổng hợp, nằm trong `perWindow`. Nếu lưu hết mọi bộ ứng viên thì dung lượng sẽ tăng hàng trăm lần.
- Ước lượng: một phiên thử nghiệm dùng đủ 200 lần chạy × 100 mã × khoảng 100 lệnh ≈ 2 triệu lệnh ≈ 400–600 MB. Lưu vĩnh viễn theo quyết định đã chốt. Collection bật nén zstd.
- `portfolioTaken = false` nghĩa là lệnh có tín hiệu nhưng tài khoản chung đã đầy vị thế. Lệnh này vẫn được tính trong chỉ số của từng mã.

## 12. Backtest

### 12.1 Giả lập lệnh (dùng chung cho quét và backtest)
- Vào lệnh ở `NEXT_OPEN`. Phí tính theo `feeBps` ở cả chiều vào và ra. Trượt giá tính theo `slippageBps` và luôn bất lợi cho lệnh.
- Trong mỗi nến kích hoạt sau khi vào lệnh, kiểm tra theo thứ tự: chạm SL → chạm TP → hết `maxBars`. **Nến chạm cả SL lẫn TP thì tính là SL.** Nến mở cửa vượt qua SL hoặc TP (gap) thì khớp ở giá mở. **[Đề xuất]**
- Mỗi cặp (setup, mã) chỉ có một vị thế tại một thời điểm. Tín hiệu xuất hiện khi đang có vị thế thì bị bỏ qua.
- Ghi lại MFE và MAE theo đơn vị R, số nến giữ lệnh và lý do thoát.

### 12.2 Vốn và hai cách tính **[Đã chốt: xét cả hai]**
- **Theo từng mã:** mỗi mã có một tài khoản ảo riêng. Dùng để đếm "% số mã có lãi" và xem setup hợp với mã nào.
- **Tài khoản chung:** vốn ban đầu 10.000, mỗi lệnh rủi ro **1% vốn hiện tại** (vốn lãi kép). Tối đa `maxConcurrentPositions` lệnh mở cùng lúc, mặc định 10 **[Đề xuất]**. Khi vượt giới hạn, ưu tiên tín hiệu đến trước; nếu cùng thời điểm thì theo thứ tự trong universe. Đường vốn được đánh giá theo giá đóng của mỗi nến kích hoạt (mark-to-market).

### 12.3 Chỉ số
Tính cho cả tài khoản chung và từng mã: số lệnh, tỷ lệ thắng, trung bình R mỗi lệnh (expectancy), tổng R, profit factor, CAGR %, thụt vốn tối đa %, Calmar (CAGR / thụt vốn tối đa), lợi nhuận và thụt vốn từng năm dương lịch, chuỗi thua dài nhất, số nến giữ lệnh trung bình, phân bố lý do thoát.

### 12.4 Chế độ chạy
- **QUICK:** tham số cố định, chạy hết khoảng thời gian, không walk-forward. Dùng để AI xem nhanh một ý tưởng. **Kết quả QUICK không đủ điều kiện để duyệt setup.**
- **WALK_FORWARD [Đã chốt]:**
  - Cửa sổ lăn: huấn luyện 24 tháng, kiểm tra 6 tháng, trượt mỗi lần 6 tháng (`ROLLING`). Giá trị mặc định, mỗi experiment hoặc mỗi lần chạy có thể đổi.
  - Ở mỗi cửa sổ: **dò ngẫu nhiên** tối đa `maxCandidates` bộ tham số (mặc định 200) trong search space, dùng seed cố định. Nếu tổng số tổ hợp ≤ `maxCandidates` thì thử tất cả. **[Đã chốt: ngẫu nhiên có giới hạn]**
  - Chọn bộ tham số có **Calmar cao nhất trên tài khoản chung của đoạn huấn luyện**, trong số các bộ có ít nhất `minTradesTrain` lệnh (mặc định 30). **[Đã chốt: Calmar]**
  - Chạy bộ được chọn trên đoạn kiểm tra kế tiếp. Ghép các đoạn kiểm tra lại thành **kết quả ngoài mẫu**. Ngưỡng ổn định được chấm trên kết quả ngoài mẫu này.
  - **Mã có lịch sử ngắn:** một mã chỉ tham gia một cửa sổ khi có đủ dữ liệu cho cả đoạn huấn luyện lẫn đoạn kiểm tra, cộng thêm warmup. Coin mới niêm yết sẽ tự động tham gia từ cửa sổ mà nó đủ dữ liệu. Báo cáo ghi rõ mỗi mã tham gia bao nhiêu cửa sổ. **[Đề xuất]**
  - `liveParams` là bộ tham số tốt nhất của cửa sổ huấn luyện mới nhất (kết thúc ở cuối dữ liệu). Khi duyệt setup thì dùng bộ này.
  - **Độ ổn định tham số:** với mỗi tham số, tính hệ số biến thiên (CV) của giá trị được chọn qua các cửa sổ. Điểm tổng = 1 − trung bình CV, cắt về khoảng [0, 1]. Chỉ số này **chỉ để báo cáo và cảnh báo**, không dùng để chặn duyệt (cảnh báo khi điểm < 0.6). **[Đề xuất]**

### 12.5 Ngưỡng "ổn định" mặc định **[Đã chốt: mức vừa phải]**
Tất cả được chấm trên **kết quả ngoài mẫu**:

| Check | Ngưỡng |
|---|---|
| `oosYears` | ≥ 3 năm |
| `totalTrades` (tài khoản chung) | ≥ 100 |
| `profitableInstrumentsPct` (mẫu số chỉ gồm mã có ≥ 5 lệnh ngoài mẫu **và** tham gia ≥ 2 cửa sổ kiểm tra **[r2]**) | ≥ 70% |
| `maxDrawdownPct` (tài khoản chung) | ≤ 20% |
| `cagrPct` (tài khoản chung) | ≥ 15% |
| `worstYearPct` | ≥ −10% |

`verdict.pass = true` khi tất cả các check đều đạt. Mỗi check trả về ngưỡng, giá trị thực tế và kết quả đạt hay không. Experiment có thể ghi đè ngưỡng. Hiện chỉ có coin, nên tiêu chí "nhiều loại tài sản" tạm hiểu là nhiều coin. Khi có cổ phiếu, thêm check theo từng `assetClass`.

### 12.6 Hàng đợi và tài nguyên
- `backtest_runs` đóng vai trò hàng đợi. `BacktestRunner` lấy job bằng `findOneAndUpdate({status: QUEUED} → RUNNING, lease.until = now + 2 phút)`, chạy được thì gia hạn lease 30 giây một lần. Lease hết hạn thì job được trả về `QUEUED`, tối đa 2 lần, sau đó chuyển `FAILED`.
- Số job chạy cùng lúc: `tradebot.backtest.workerSlots`, mặc định 2. Mỗi job dùng một ForkJoinPool giới hạn ở `cores − 2`, chừa CPU cho phần quét.
- Ngân sách mỗi experiment: tối đa 200 lần chạy (QUICK và WALK_FORWARD đều tính 1), tối đa 4 job đang chờ hoặc đang chạy. Vượt ngân sách thì trả `429 BUDGET_EXCEEDED`. Admin có thể nâng ngân sách. **[Đề xuất]**
- Hỗ trợ huỷ job. Timeout mặc định 60 phút.
- **Cách tổ chức tính toán [r2]:**
  1. **Pha theo mã:** xử lý từng mã. Nạp M15 vào mảng `double[]` (cột o/h/l/c/v), dựng khung lớn, tính và cache indicator theo khoá `(chỉ báo, tham số)`. Đánh giá **mọi bộ ứng viên** trên mọi cửa sổ, giữ lại **danh sách lệnh gọn** cho từng `(ứng viên, mã)`: thời điểm vào/ra, giá vào/ra, SL, R, cùng chuỗi giá đóng cửa của nến kích hoạt trong lúc giữ lệnh (để mark-to-market). Xử lý xong mã nào thì giải phóng dữ liệu nến của mã đó.
  2. **Pha tài khoản chung:** với **từng ứng viên** trong từng cửa sổ huấn luyện, ghép danh sách lệnh của mọi mã theo thời gian, áp giới hạn `maxConcurrentPositions` và rủi ro 1% vốn, tính Calmar. Các ứng viên độc lập nên chạy song song trên ForkJoinPool. Chọn ứng viên có Calmar tài khoản chung cao nhất (12.4).
  3. Ước lượng pha 2 (**giả định, cần đo khi code**): 200 ứng viên × khoảng 6 cửa sổ = 1.200 lần giả lập; mỗi lần vài nghìn lệnh và vài chục nghìn mốc nến H1, khoảng 10–50 ms, tổng **dưới 1 phút trên 8 nhân**. Bộ nhớ cho danh sách lệnh gọn: 200 × 100 mã × ~100 lệnh ≈ 2 triệu bản ghi, khoảng vài trăm MB. Đo peak heap và thời gian thực tế; nếu peak vượt 2 GB thì giảm `maxCandidates` hoặc ghi danh sách lệnh tạm ra đĩa. Khi triển khai, sizing `requests.memory = limits.memory` theo peak đã đo và giữ `-XX:MaxRAMPercentage=75` theo chuẩn K8s; không đặt `-Xmx` cứng.
- Ước lượng với khung kích hoạt H1, 5 năm, 100 mã, 200 bộ ứng viên, 6 cửa sổ: khoảng 2 tỷ lượt đánh giá nến, tức vài phút trên máy 8 nhân. Với khung kích hoạt M15 thì lâu hơn khoảng 4 lần. Vì vậy **AI nên dò trên một nhóm khoảng 20 mã, rồi chạy kiểm chứng cuối trên toàn bộ universe**. Điều kiện duyệt bắt buộc lần chạy phải phủ đủ universe của setup (xem 13.3).
- **Tính tất định:** cùng `setup@version`, search space, seed, `engineVersion` và `dataFingerprint` thì phải ra cùng kết quả.

## 13. API đọc runs

### 13.4 Danh sách và chi tiết run

`GET /v1/runs?setupCode=&version=&mode=&status=&pass=&experimentId=&page=&size=` (role có `TRADE_BOT_READ`) trả danh sách run mới nhất trước, theo `createdAt DESC` rồi `_id ASC`. Bộ lọc đều tùy chọn; `pass` lọc theo `result.verdict.pass`. `page` mặc định 0, `size` mặc định 20 và tối đa 500; giá trị ngoài giới hạn trả 400. Response dùng page envelope chuẩn và mỗi dòng có `runId`, `setupCode`, `version`, `mode`, `status`, `pass`, `failedChecks`, `cagrPct`, `maxDrawdownPct`, `profitableInstrumentsPct`, `stability`, `threadCount`, `createdAt`, `finishedAt`. Với run chưa có kết quả, các chỉ số và `pass` là `null`, còn `failedChecks` rỗng.

`GET /v1/runs/{id}` (cùng quyền) trả thông tin run và khối `result` dùng cho báo cáo. Ngoài các trường kết quả đang có, khối này cung cấp `checks[{code,label,op,threshold,actual,pass}]`, `metrics`, `yearly[]`, `windows[{index,trainFrom,trainTo,testFrom,testTo,params,trainMetrics,testMetrics}]`, `stability[{param,values[],cv}]`, `exitReasons{SL,TP,TIME}`, và `instruments[{instrumentId,trades,winRate,totalR,avgR,windows}]`. Run không tồn tại trả 404 `RUN_NOT_FOUND`.

`trainMetrics` là bộ chỉ số của ứng viên tốt nhất trên tập huấn luyện; `testMetrics` là bộ chỉ số ngoài mẫu sau khi chọn ứng viên. `perWindow` cũng giữ `trainObjective` và `candidatesTried` để giải thích kết quả tìm kiếm.
