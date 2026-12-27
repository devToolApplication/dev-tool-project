# Tradebot – Quét tín hiệu (signal)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Collection `signals`, `scan_cursors`; quét tín hiệu; API `tick` và `signals/scan` cho job service.
- Phụ thuộc: `marketdata`, `setup`, `rule`; simulator chung của `backtest`.
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

### Lọc theo outcome trong API đọc signals

`GET /v1/signals` hỗ trợ query `outcome=WAITING|OPEN|WIN|LOSS|TIME_EXIT` cùng các bộ lọc hiện có (`setup`, `instrument`, `status`, `from`, `to`, `page`, `size`, `sort`). Bộ lọc outcome áp dụng lên `outcome.state`; giá trị không thuộc enum trả 400. Endpoint và `GET /v1/signals/{id}` yêu cầu quyền `TRADE_BOT_READ`.

---

### 7.5 `signals`
```json
{
  "_id": "sig_...",
  "setup": { "code": "SELL_RES_REJECT", "version": 4 },
  "instrumentId": "BINANCE_UM:BTCUSDT",
  "triggerTimeframe": "H1",
  "barTime": "2026-12-02T10:00:00Z",
  "side": "SELL",
  "facts": { "trend.ma": 95210.5, "rej.touch.level": 97300, "rej.touch.zoneTop": 97420, "rej.rev.pin.high": 97390 },
  "plan": { "entry": "NEXT_OPEN", "refPrice": 97010, "sl": 97700.2, "tp": 95630, "rr": 2.0, "maxBars": 48, "atr": 410.3 },
  "context": { "htfTrend": "DOWN", "volRegime": "MID", "hourUtc": 10, "dow": "WED" },
  "status": "PENDING_ENTRY | EXPIRED | INVALIDATED | ENTERED",
  "outcome": { "state": "WAITING | OPEN | WIN | LOSS | TIME_EXIT | DATA_GAP",
               "entryPrice": null, "entryTime": null, "exitPrice": null, "exitTime": null,
               "r": null, "mfeR": null, "maeR": null },
  "createdAt": "...", "updatedAt": "..."
}
```
- Thêm trường `createdByJobRun` (giá trị header `X-Job-Run-Id`, null khi gọi tay) và `correlationId`.
- **Ý nghĩa trạng thái [r2]:** lúc scan chạy thì nến kế tiếp sau nến tín hiệu đã mở, nên `outcome.entryPrice`/`entryTime` được điền ngay khi tạo signal (giá mở nến kế tiếp trên khung kích hoạt, lấy từ nến M15 đầu tiên của nó khi nến đó đã đóng; nếu chưa đóng thì điền ở lần tick sau). `PENDING_ENTRY` nghĩa là "đang chờ job đặt lệnh thật". Hết `signalExpiryBars` **nến M15** kể từ `barTime + 1 nến kích hoạt` mà chưa `ENTERED` thì chuyển `EXPIRED`. `INVALIDATED` khi giá mở của nến kế tiếp đã vượt SL/TP. Việc theo dõi `outcome` độc lập với `status`.
- Unique index `{ "setup.code": 1, "setup.version": 1, instrumentId: 1, barTime: 1 }`. Đây là cơ chế **chống trùng khi job service gọi lại**.
- Index phụ: `{ status: 1, "setup.code": 1 }` và `{ instrumentId: 1, barTime: -1 }`.

## 11. Quét tín hiệu

### 11.0 API cho job: `POST /trade-bot-mcrs/v1/internal/pipeline/tick` (role `TRADE_BOT_SERVICE`) **[Đã chốt r2]**
Request:
```json
{ "source": "BINANCE_UM", "setups": ["SELL_RES_REJECT", "BUY_SUP_BOUNCE"] }
```
Luồng: (1) chạy sync như 10.3 và 10.7; (2) chạy scan như 11.1 cho các setup trong request, hoặc mọi setup đang duyệt nếu request không gửi `setups`; (3) chạy `SignalTracker` (bước 6) cho **mọi** signal chưa kết thúc.

- `setups` là tuỳ chọn. Thiếu hoặc `[]` thì quét mọi setup `APPROVED` có ít nhất một mã thuộc `source`; không có setup nào thì `scan.results` rỗng và tracker vẫn chạy.

Response (200): `{ "asOf", "jobRunId", "sync": {...như 10.3...}, "scan": {...như 11.1...}, "tracker": { "updated": 3 } }`.
- Mã HTTP: **503** theo đúng quy tắc của sync ở 10.3. Lỗi riêng của scan (từng cặp setup × mã) không làm request trả 503.
- Timeout cả request 90 giây (`sync` 60 giây + `scan` 30 giây).
- Đọc header `X-Job-Run-Id` và `X-Correlation-Id` (job-service gửi khi `injectJobContext = true`), ghi vào log MDC và vào `signals.createdByJobRun`.
- Job-service giữ nguyên `Idempotency-Key` giữa các lần retry trong cùng một run. Tradebot không cần cache theo key này, vì mọi bước đều idempotent (upsert theo vị trí, unique index của signal).

### 11.1 API scan: `POST /trade-bot-mcrs/v1/internal/signals/scan` (role `TRADE_BOT_SERVICE` hoặc `TRADE_BOT_ADMIN`)
Dùng để gọi tay hoặc test; job service gọi `tick`.

Request:
```json
{ "setups": ["SELL_RES_REJECT", "BUY_SUP_BOUNCE"], "instruments": null }
```
- `setups` là danh sách code. Engine dùng phiên bản đang `APPROVED` của từng code. Code nào không có phiên bản được duyệt thì trả `NOT_APPROVED`.
- `instruments` (tuỳ chọn) dùng để thu hẹp universe, phục vụ khi job service muốn chia nhỏ việc quét.

Response (200):
```json
{ "asOf": "2026-12-02T11:00:05Z", "results": [
  { "setup": "SELL_RES_REJECT@4", "instrument": "BINANCE_UM:BTCUSDT", "barTime": "2026-12-02T10:00:00Z", "status": "NEW_SIGNAL", "signalId": "sig_..." },
  { "setup": "SELL_RES_REJECT@4", "instrument": "BINANCE_UM:ETHUSDT", "status": "NO_SIGNAL" },
  { "setup": "SELL_RES_REJECT@4", "instrument": "BINANCE_UM:SOLUSDT", "status": "STALE_DATA", "lastClosedOpenTime": "2026-12-02T08:30:00Z" } ],
  "updatedSignals": 3 }
```
Các trạng thái có thể trả về: `NEW_SIGNAL`, `NO_SIGNAL`, `NO_NEW_BAR`, `ALREADY_SIGNALED`, `STALE_DATA`, `DATA_GAP`, `NOT_APPROVED`, `REJECTED_GUARD`, `ERROR`.

Khi `status=ERROR`, `errorCode` phải lấy từ `TradeBotErrorCode`. Nếu setup được duyệt nhưng universe rỗng, trả một phần tử cho setup với `errorCode=SETUP_UNIVERSE_EMPTY` và không có `instrument`. Mã được yêu cầu nhưng không thuộc universe của setup trả lỗi riêng cho cặp đó với `errorCode=INSTRUMENT_NOT_IN_UNIVERSE`; các cặp hợp lệ vẫn tiếp tục quét. Cặp chưa xử lý do hết hạn trả `errorCode=SCAN_TIMEOUT`.

Luồng xử lý:
1. Chạy song song theo từng cặp (setup, mã) trên **executor riêng dành cho quét**, có ưu tiên cao hơn backtest.
2. **Dữ liệu cũ:** nến M15 đã đóng mới nhất phải có open time là `floor15(now) − 15 phút`. Nếu `lastClosedOpenTime + 15 phút < floor15(now) − grace` (grace mặc định 3 phút, làm tròn theo nến) thì trả `STALE_DATA` và không quét. Ví dụ lúc 15:00:20 cần `lastClosedOpenTime = 14:45`; nếu chỉ có `14:30` thì là stale. **[r2: ghi rõ mốc open time]**
3. Chỉ đánh giá **nến kích hoạt đã đóng mới nhất**. Không quét bù các nến cũ đã bỏ lỡ, vì tín hiệu cũ không còn vào lệnh được. **[Đề xuất]**
   - **[r2]** Lưu `lastEvaluatedBar` cho mỗi cặp (setup, mã) (collection `scan_cursors`, `_id = "<code>@<version>|<instrumentId>"`). Nếu nến kích hoạt mới nhất đã được đánh giá (ví dụ setup H1 ở 3 trên 4 lần tick mỗi giờ) thì trả `NO_NEW_BAR` và bỏ qua.
4. Nếu setup và mã này đang có tín hiệu `PENDING_ENTRY` thì không tạo tín hiệu mới.
5. Ghi signal bằng insert và bắt lỗi trùng khoá. Gặp trùng thì trả `ALREADY_SIGNALED`. Nhờ vậy job service retry thoải mái.
6. **Cập nhật các signal cũ (`SignalTracker`) [r2]:** chạy cho **mọi** signal chưa kết thúc (`status = PENDING_ENTRY` hoặc `outcome.state ∈ {WAITING, OPEN}`), **không phụ thuộc** danh sách setup trong request. Như vậy setup bị `DISABLED` hay bị bỏ khỏi body job vẫn được theo dõi tới khi kết thúc. Ý nghĩa trạng thái xem 7.5.
   - `PENDING_ENTRY` quá `signalExpiryBars` thì chuyển sang `EXPIRED`.
   - Nếu nến kế tiếp mở cửa đã vượt SL hoặc TP thì chuyển sang `INVALIDATED`.
   - **Theo dõi kết quả giả lập:** điền `outcome.entryPrice` bằng giá mở nến kế tiếp, rồi mỗi lần quét chạy tiếp `Simulator` trên các nến mới cho đến khi WIN, LOSS hoặc TIME_EXIT. Bước này chạy kể cả khi signal đã `EXPIRED`, vì mục đích là so sánh kết quả thực tế với backtest.
   - Nếu nến thiếu xuất hiện sau khi đã vào lệnh, giữ `outcome.state=OPEN` và tính `mfeR`/`maeR` đến trước chỗ thiếu để chờ dữ liệu được đồng bộ bù. Nếu đã qua `maxBars` nến kích hoạt tính theo thời gian mà dữ liệu vẫn chặn mô phỏng, kết thúc bằng `outcome.state=DATA_GAP`; `exitPrice`, `exitTime`, `r` là null và tracker không lấy signal này lại.
7. Timeout cho cả request mặc định 30 giây.

**Chỗ chừa sẵn cho giai đoạn sau:** `POST /trade-bot-mcrs/v1/internal/orders/process-pending` để đặt lệnh và chuyển trạng thái sang `ENTERED`. Giai đoạn này chưa làm.

### Hiệu năng
`SeriesCache` giữ trong bộ nhớ, cho mỗi mã, đủ số nến M15 để phủ `max warmup` của mọi setup đã duyệt, kèm các khung đã dựng. Cache được cập nhật ngay khi đồng bộ xong. Nếu cache chưa có (ví dụ sau khi khởi động lại) thì đọc từ Mongo. Mục tiêu: quét 20 setup × 100 mã dưới 5 giây.
