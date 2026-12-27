# Tradebot – Dữ liệu nến và coin (marketdata)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Collection `instruments`, `candles_m15`, `candles_live`; đồng bộ nến từ Binance USDT-M; websocket; API admin coin và API job `candles/sync`.
- Phụ thuộc: Không phụ thuộc module khác. `signal` và `backtest` đọc nến qua cùng `SeriesCache`.
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

---

### 7.1 `instruments`: bảng cấu hình coin **[Đã chốt: coin `active` thì được tải]**
```json
{
  "_id": "BINANCE_UM:BTCUSDT",
  "source": "BINANCE_UM",
  "symbol": "BTCUSDT",
  "assetClass": "CRYPTO",
  "contract": "PERP_USDT",
  "active": true,
  "exchange": {
    "status": "TRADING | SETTLING | CLOSE | PENDING_TRADING | NOT_LISTED",
    "onboardDate": "2019-09-25T08:00:00Z",
    "deliveryDate": null,
    "tickSize": 0.1,
    "stepSize": 0.001,
    "refreshedAt": "..."
  },
  "feeBps": 5,
  "slippageBps": 2,
  "allowShort": true,
  "syncState": {
    "status": "NEW | BACKFILLING | READY | DELISTED | ERROR",
    "historyStart": "2019-09-25T08:00:00Z",
    "lastClosedOpenTime": "2026-12-02T14:45:00Z",
    "backfill": { "monthsTotal": 87, "monthsDone": 40, "phase": "ARCHIVE_MONTHLY | ARCHIVE_DAILY | API_TAIL",
                  "lease": { "owner": "node-1", "until": "..." }, "attempts": 0 },
    "lastSyncAt": "...", "lastError": null   // mã TradeBotErrorCode dạng chuỗi, ví dụ "EXTERNAL_SERVICE_FAILED"
  },
  "tags": ["top100"]
}
```
- `source = BINANCE_UM` (Binance USDT-M Futures). `_id` có dạng `<source>:<symbol>`. **[Đề xuất]**
- `InstrumentEntity` giữ `_id` BSON string dạng `<source>:<symbol>`, kế thừa `AuditFields` (không có ID) từ `core-mongo` và khai báo `_id` riêng. `AuditableEntity` giữ ID ObjectId cho các document dùng quy ước ID của core.
- Các trường `exchange.*` được lấy tự động từ `GET /fapi/v1/exchangeInfo`. Khi tạo coin mới, nếu symbol vắng khỏi phản hồi thì kiểm tra kho nén để quyết định `NOT_LISTED`/`SYMBOL_NOT_FOUND` như mục 10.2.
- Nếu symbol của coin hiện có vắng khỏi một phản hồi `exchangeInfo`, giữ nguyên `exchange` và `syncState.status`, đồng thời ghi cảnh báo. Chỉ chuyển `DELISTED` khi phản hồi có symbol với status `SETTLING`, `CLOSE` hoặc `OTHER`, hoặc `deliveryDate` đã đến; `NOT_LISTED` và `PENDING_TRADING` không tự làm coin thành `DELISTED`. Tránh hạ trạng thái vì một lần phản hồi thiếu dữ liệu.
- Chưa có trường `session`: mọi coin giao dịch 24x7. Thêm khi hỗ trợ cổ phiếu. **[r4]**
- `syncState.lastError` lưu chuỗi `TradeBotErrorCode.code()` ổn định, không phải enum hay chuỗi tự do. Khi cần ghi chi tiết (ví dụ tên file sai checksum) thì thêm `lastErrorDetail`. **[r4]**
- `instruments` kế thừa audit fields `createdAt`, `updatedAt`, `createdBy`, `updatedBy` từ `AuditFields` và có optimistic-lock `version`. Các collection nến là dữ liệu vận hành ghi dày, không dùng audit fields chung: `candles_m15` dùng `rev`/`version`, còn `candles_live` dùng `updatedAt` và bị ghi đè theo document.
- API `InstrumentResponse` nhóm hai trường phí trong `costs: { feeBps, slippageBps }`; lưu trữ Mongo vẫn giữ `feeBps` và `slippageBps` ở cấp document.
- `exchange.refreshedAt` là lúc sync ghi lại thông tin sàn; bản `exchangeInfo` dùng có thể đã được cache tới 6 giờ (10.5).
- Vòng đời của `syncState.status`:
  - `NEW` → `BACKFILLING` → `READY` là luồng bình thường.
  - `DELISTED` khi Binance gỡ coin khỏi sàn.
  - `ERROR` khi tải lịch sử lỗi liên tiếp.
- Tắt `active` thì dừng tải nhưng **giữ nguyên dữ liệu**.
- Index: `{ source: 1, active: 1 }`, `{ "syncState.status": 1 }`.

### 7.2 `candles_m15`: mỗi document là một ngày của một mã **[Đề xuất]**
```json
{
  "_id": "BINANCE_UM:BTCUSDT|2026-12-02",
  "i": "BINANCE_UM:BTCUSDT",
  "d": "2026-12-02",
  "o": [96 số hoặc null], "h": [...], "l": [...], "c": [...], "v": [...], "qv": [...],
  "n": 44,
  "rev": 3,
  "src": "ARCHIVE | API | WS | IMPORT | MIXED",
  "gapsConfirmed": [37],
  "version": 12
}
```
- `lastClosedOpenTime` (ở `instruments.syncState`) là **open time** của nến M15 đã đóng mới nhất. Ví dụ lúc 15:00:12 thì giá trị là `14:45`. **[r2: đổi tên từ `lastClosedM15` cho rõ nghĩa]**
- **`n` phải idempotent:** không dùng `$inc` mù. Ghi bằng update pipeline: `n` chỉ tăng khi vị trí `k` trước đó là `null`; hoặc sau mỗi lần ghi tính lại `n = số phần tử khác null của c`. Ghi lặp cùng một nến không làm đổi `n`. **[r2]**
- **`rev`** tăng 1 khi một lần ghi **đổi giá trị** của nến đã có (resync, nguồn khác ghi đè). Ghi lặp cùng giá trị thì không tăng. Dùng cho `dataFingerprint` (7.7). **[r2]**
- Vị trí `k` trong mảng là nến mở lúc `d 00:00 + k×15 phút` UTC. `null` nghĩa là chưa có hoặc bị thiếu.
- `n` là số nến đã có trong ngày.
- `qv` là quote volume (USDT), dùng để lọc thanh khoản về sau.
- `src` cho biết dữ liệu của ngày đến từ nguồn nào (`ARCHIVE`, `API`, `WS`, `IMPORT` hoặc `MIXED`). `IMPORT` là ngày chỉ có nến nạp bằng `import-csv` (10.2); ngày có nến từ từ hai nguồn trở lên thì là `MIXED`. **[Đã chốt 2026-12-04]**
- `gapsConfirmed` là các vị trí đã thử tải bù từ cả hai nguồn mà vẫn không có dữ liệu, thường do Binance bảo trì. Validator coi đây là thiếu đã biết và không tải bù lại nữa.
- Ghi theo kiểu **đọc – sửa – ghi cả document, có optimistic locking** (trường `version`): đọc bucket ngày, gộp nến mới theo vị trí, tính lại `n`, `rev`, `src`, `gapsConfirmed`, rồi ghi khi `version` còn khớp; xung đột thì đọc lại và thử tối đa 3 lần. Lý do không dùng `$set {"o.k":…}`: tính `rev` (chỉ tăng khi giá trị đổi) và chặn ghi đè ngày lấy từ kho file (10.8) đều cần biết dữ liệu cũ. Ghi lặp cùng nến thì không ghi DB. **[r4]**
- **Ghi lặp lại không tạo dữ liệu trùng.** Đây là lý do không dùng time-series collection: loại collection đó không có unique index.
- Index: `_id` (mặc định), `{ i: 1, d: 1 }`.
- Ước lượng: 100 mã × khoảng 2.600 ngày ≈ 260 nghìn document. Đọc 5 năm của một mã chỉ cần khoảng 1.800 document.
- **Chỉ ghi nến đã đóng.**

### 7.2b `candles_live`: nến M15 đang chạy
Mỗi coin một document, được luồng websocket ghi đè mỗi 5 giây. Chi tiết ở 10.14. **Không component nào của rule engine, quét hay backtest đọc collection này.**

## 10. Dữ liệu nến: đồng bộ từ Binance USDT-M Futures

### 10.1 Nguồn và cách tải **[Đã chốt: cách B]**
| Hướng | Đánh đổi |
|---|---|
| A. Chỉ dùng API `/fapi/v1/klines` | Ít code. Nhưng lần đầu tải mất 1–2 giờ, dễ chạm rate limit, gần như không tải được coin đã bị gỡ |
| **B. Kho file nén `data.binance.vision` cho lịch sử, API cho phần gần đây** | Nhanh, không tốn rate limit, có coin đã bị gỡ, có checksum. Đổi lại phải thêm code tải zip/CSV và xử lý chỗ nối giữa hai nguồn |

Giai đoạn này chỉ lấy nến theo **giá giao dịch cuối** (klines thường) của USDT-M perpetual. Không lấy mark price, index price, funding, open interest. **[Đề xuất]**

Có **ba luồng** ghi dữ liệu nến:
- **Backfill** (10.6): tải lịch sử từ kho file nén + API, chạy nền.
- **Realtime qua websocket** (10.14): nến đang chạy ghi vào `candles_live` mỗi 5 giây; nến vừa đóng ghi ngay vào `candles_m15`. **[Đã chốt]**
- **Sync REST do job gọi** (10.7): lưới an toàn mỗi 15 phút, tải bù phần websocket bỏ lỡ và dò chỗ trống.

Server tradebot phải truy cập được `fapi.binance.com`, `fstream.binance.com`, `data.binance.vision` và `s3-ap-northeast-1.amazonaws.com`.

### 10.2 Quản lý coin (role `TRADE_BOT_ADMIN`)
- `POST /v1/admin/instruments` với body `{ "source": "BINANCE_UM", "symbol": "BTCUSDT", "active": true }`
  - Tradebot tra `exchangeInfo` để điền `exchange.*`.
  - Nếu symbol không có trong exchangeInfo (coin đã bị gỡ), tradebot tìm trong danh sách file của kho nén. Có file thì nhận với `status = NOT_LISTED`, `historyStart` là tháng đầu tiên có file. Không có file thì trả lỗi `SYMBOL_NOT_FOUND`.
  - Phí mặc định: `feeBps = 5`, `slippageBps = 2`.
  - Response có `data.costs.feeBps` và `data.costs.slippageBps`.
  - **[Đã chốt 2026-12-05]** `source`, `symbol` và `active` đều bắt buộc, `active` không có giá trị mặc định. `symbol` chỉ có dấu cách coi như thiếu. Thiếu hoặc sai trả 400 `COMMON_400`, `data.errors[].field` là tên trường. Thành công trả 201.
- Sau khi chuẩn hoá chữ hoa và bỏ khoảng trắng ở hai đầu, `symbol` phải khớp `[A-Z0-9_]{1,20}` để không phá `_id` hoặc ID bucket nến.
- `PATCH /v1/admin/instruments/{id}` với body `{ "active": true|false, "feeBps"?, "slippageBps"?, "tags"? }`
  - Body phải có ít nhất một trường được hỗ trợ. `feeBps` và `slippageBps` nằm trong `0..1000`; mỗi tag không rỗng và dài tối đa 64 ký tự. Giá trị sai trả 400 `COMMON_400` với `data.errors[].field` là tên trường.
  - Chuyển `false` sang `true`: đặt `syncState.status = NEW` nếu status hiện tại không phải `READY` hoặc `BACKFILLING`; giữ nguyên trạng thái và tiến độ của hai trạng thái này.
  - Chuyển `true` sang `false`: dừng tải, giữ dữ liệu.
  - **[Đã chốt 2026-12-05]** Thành công trả 200 kèm coin đã cập nhật.
- `POST /v1/admin/instruments/{id}/resync?from=2024-01-01`: tải lại từ ngày chỉ định, ghi đè mà không tạo dữ liệu trùng. Ngoại lệ của mục này: chỉ cần role `TRADE_BOT_OPERATOR`, theo bảng quyền ở security.md. Ghi audit với action `INSTRUMENT_RESYNC` **[Đã chốt 2026-12-05]**.
  - **[Đã chốt 2026-12-05]** `from` bắt buộc, dạng `yyyy-MM-dd`. Thiếu, sai định dạng hoặc ngày ở tương lai trả 400 `COMMON_400`, `field = "from"`.
  - Coin `active = false` hoặc đang `BACKFILLING` trả 409 và không enqueue (tránh treo vì runner chỉ quét coin active, và tránh đặt lại tiến độ đang chạy). Coin `READY`, `ERROR`, `NEW` được nhận, trả 202 và chạy nền. `from` sớm hơn `historyStart` thì cắt về `historyStart`.
- `POST /v1/admin/candles/import-csv`: nạp file CSV `time,open,high,low,close,volume` cho môi trường phát triển (xem 10.4). Query `force` tùy chọn, mặc định `false`.
  - Cột `time` là **epoch milliseconds UTC** (cùng quy ước `open_time` của Binance klines) **[Đã chốt 2026-12-04]**. Cũng chấp nhận ISO-8601 UTC có hậu tố `Z`. Giá trị phải là mốc 15 phút; sai mốc, trùng slot trong cùng file hoặc `high < max(open, close)` thì dòng đó lỗi.
  - Dòng lỗi trả 400 `CSV_INVALID`, `data.errors[].field = "row[N]"` với N đánh số từ 1 tính cả dòng tiêu đề nếu có; không ghi dòng nào của file.
  - **[Đã chốt 2026-12-05]** Thiếu part `file` trả 400 `COMMON_400`, `field = "file"`. File rỗng trả 400 `CSV_INVALID`, `field = "file"`. Nội dung không phải CSV trả 400 `CSV_INVALID`, `field = "row[1]"`. Kết quả không phụ thuộc `Content-Type` client khai. Không trường hợp nào ghi dữ liệu. Thành công trả 200.
  - **[Đã chốt 2026-12-06]** Instrument phải tồn tại; nếu không trả 404 `INSTRUMENT_NOT_FOUND` trước khi parse hoặc ghi CSV. Mặc định (`force` thiếu hoặc `false`) chỉ lấp các slot đang trống, giữ nguyên mọi nến đã có, kể cả dữ liệu `ARCHIVE`. Chỉ `force=true` mới ghi đè slot đã có. Import thành công ghi audit `CANDLE_IMPORT_CSV` với actor, instrument, `force`, số nến parse được và số bản ghi insert/change; không ghi nội dung CSV vào audit.
- `GET /v1/instruments?source=&active=&status=&tag=`: danh sách coin kèm `syncState`, để xem tiến độ tải lịch sử. Role `TRADE_BOT_AI` đọc được. **[Đã chốt 2026-12-05]** Trang bắt đầu từ 0. Tham số sai định dạng (`status`, `active`, `source`) trả 400 `COMMON_400`, `field` là tên tham số.

### 10.3 API sync: `POST /trade-bot-mcrs/v1/internal/candles/sync` (role `TRADE_BOT_SERVICE` hoặc `TRADE_BOT_ADMIN`)
Job service **không gọi trực tiếp** API này mà gọi `tick` (mục 11.0). API này giữ lại để gọi tay và để test.

Request:
```json
{ "source": "BINANCE_UM", "instruments": null }
```
- `instruments` (tuỳ chọn): danh sách id đầy đủ, ví dụ `["BINANCE_UM:BTCUSDT"]` (cùng dạng với `results[].instrument`), mọi id phải cùng `source`. Bỏ trống thì lấy **tất cả coin `active` của nguồn đó**. **[r4]**
  - **[Đã chốt 2026-12-05]** Bỏ trống hoặc `null` mới là "tất cả"; danh sách rỗng `[]` trả 400 `COMMON_400`, `field = "instruments"` (tránh sync nhầm cả hệ thống). Có ID không tồn tại thì từ chối cả request với 404 `INSTRUMENT_NOT_FOUND`, không trả kết quả một phần. `source` không hỗ trợ trả 400, `field = "source"`. ID khác `source` của request vẫn là 400 `INSTRUMENT_SOURCE_MISMATCH`.
- ~~`shard`~~: bỏ ở r2. 100 coin chạy một request là đủ. Khi cần chia nhỏ thì tạo nhiều job config với `instruments` khác nhau.

Response (200):
```json
{ "asOf": "2026-12-02T15:00:12Z", "results": [
  { "instrument": "BINANCE_UM:BTCUSDT", "status": "OK", "inserted": 1, "gapsFilled": 0, "lastClosedOpenTime": "2026-12-02T14:45:00Z" },
  { "instrument": "BINANCE_UM:NEWUSDT", "status": "BACKFILLING", "progress": "40/87 tháng" },
  { "instrument": "BINANCE_UM:OLDUSDT", "status": "DELISTED" },
  { "instrument": "BINANCE_UM:XYZUSDT", "status": "ERROR", "error": "EXTERNAL_SERVICE_FAILED" } ] }
```
Các trạng thái có thể trả về: `OK`, `BACKFILL_STARTED`, `BACKFILLING`, `DELISTED`, `ERROR`. Mọi thao tác ghi đều idempotent, nên job service retry thoải mái.

`error` của từng coin là tên mã trong `TradeBotErrorCode`: `EXTERNAL_RATE_LIMITED` (429 hoặc tự giới hạn weight), `EXTERNAL_IP_BANNED` (418), `EXTERNAL_SERVICE_FAILED` (lỗi mạng/5xx sau khi thử lại), `SYNC_TIMEOUT` (hết 60 giây), `BACKFILL_FAILED` (coin đang `ERROR` vì tải lịch sử lỗi, không tính vào ngưỡng 20%), `INTERNAL_ERROR`.

**[Đã chốt 2026-12-05]** Lỗi của từng coin trong lúc sync (429, 418, `EXTERNAL_SERVICE_FAILED`, `SYNC_TIMEOUT`) được ghi vào `syncState.lastError` (cùng giá trị `error` trong `results[]`) và `lastSyncAt`; lần sync thành công kế tiếp đặt `lastError = null`. Coin `ERROR` do backfill vẫn giữ `BACKFILL_FAILED`.

**Mã HTTP [r2]** (job-service coi mọi 2xx là thành công và không đọc body, nên lỗi nghiêm trọng phải lộ ra ở mã HTTP):
- Lỗi từng coin lưu ở `syncState.lastError` và `results[].error` bằng mã tương ứng, ví dụ `EXTERNAL_RATE_LIMITED`. Riêng request sync trả **503 `TRADE_BOT_DEPENDENCY_UNAVAILABLE`** (envelope lỗi của core; ném `ExternalServiceException` với mã riêng có `status() = 503`, khác mặc định 502) khi: Binance trả 418 hoặc 429; **hơn 20%** số coin `READY` sync lỗi (ngưỡng cấu hình `trade-bot.sync.max-fail-ratio = 0.2`; mẫu số là số coin `READY` đã thử sync); hoặc không ghi được Mongo. Kết quả từng coin không nằm trong body lỗi mà ghi log và metric, vì job-service không đọc body.
- **200** trong mọi trường hợp còn lại, kể cả có vài coin lỗi lẻ. Lỗi lẻ nằm trong `results` và được đếm vào metric `tradebot_instrument_sync_error{instrument}`.

### 10.4 Port tới sàn **[r4]**
Port `MarketDataProvider` đặt ở `modules/marketdata/domain/model/exchange/`, cùng kiểu vào/ra là `CandleQuery` và `ExchangeSymbol` (record của mình, không lộ kiểu Binance):
```java
public interface MarketDataProvider {
    Instant getServerTime();                       // giờ máy chủ của sàn, lấy một lần mỗi request sync
    List<Candle> findM15Candles(CandleQuery query); // CandleQuery(symbol, fromInclusive, limit 1..1000); có thể gồm nến đang chạy ở cuối
    List<ExchangeSymbol> findExchangeSymbols();     // exchangeInfo, cache 6 giờ (10.5)
}
```
- Port trả cả nến đang chạy; service lọc theo `serverTime` (10.7 bước 2). Như vậy chỉ gọi `/fapi/v1/time` một lần cho cả request, không phải mỗi coin một lần.
- Lỗi của sàn được dịch thành `ExternalServiceException` với `EXTERNAL_RATE_LIMITED`, `EXTERNAL_IP_BANNED` hoặc `EXTERNAL_SERVICE_FAILED`.
- Cài đặt REST: `integrations/binance/BinanceKlineProvider` (P1). Kho file nén: `BinanceArchiveProvider` (P2). Nạp CSV cho môi trường phát triển (`POST /v1/admin/candles/import-csv`) đọc file rồi ghi qua `CandleCommandService` với chế độ chỉ lấp slot trống mặc định hoặc ghi đè khi `force=true`, không cần cài đặt port (P2). Muốn thêm sàn khác hoặc cổ phiếu thì thêm một adapter mới cho port này.

### 10.5 Làm mới exchangeInfo
- Mỗi lần gọi sync, nếu `exchangeInfo` đã cũ hơn 6 giờ thì tải lại (weight 1) và cache trong bộ nhớ. **[Đề xuất]**
- Coin có `status` khác `TRADING`, hoặc có `deliveryDate` đã qua, thì `syncState.status = DELISTED`. Tải nốt phần còn thiếu đến thời điểm gỡ rồi dừng hẳn.

### 10.6 Tải lịch sử (`BackfillRunner`, chạy nền)
`BackfillRunner` quét các coin `active` có `syncState.status ∈ {NEW, BACKFILLING}`, nhận việc bằng lease (giống hàng đợi backtest: `findOneAndUpdate`, lease 2 phút, gia hạn mỗi 30 giây). Mỗi coin đi qua ba pha:

1. **ARCHIVE_MONTHLY**
   - Liệt kê file bằng API liệt kê của S3: `GET https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=data/futures/um/monthly/klines/<SYMBOL>/15m/&delimiter=/`. Kết quả là XML, phân trang qua `marker`. Trang `data.binance.vision` chỉ là giao diện HTML gọi lại API này, nên không đọc trực tiếp từ đó.
   - Với từng tháng mà DB chưa đủ (đếm `n` của các bucket ngày): tải `https://data.binance.vision/<key>` gồm `<SYMBOL>-15m-YYYY-MM.zip` và `.zip.CHECKSUM`, kiểm SHA-256, giải nén, đọc CSV, rồi ghi bằng `bulkWrite` theo bucket ngày.
   - Checksum sai thì thử lại tối đa 3 lần, vẫn sai thì `ERROR` kèm tên file.
2. **ARCHIVE_DAILY**: làm tương tự với `data/futures/um/daily/klines/<SYMBOL>/15m/` cho các ngày thuộc tháng hiện tại mà file tháng chưa có. File của một ngày thường xuất hiện vào ngày hôm sau.
3. **API_TAIL**: dùng `/fapi/v1/klines` cho phần còn lại, từ nến cuối trong DB tới nến đã đóng gần nhất (thường 1–2 ngày). Mỗi lần gọi lấy 1000 nến.

Xong ba pha thì `status = READY` và cập nhật `lastClosedOpenTime`.

- **Đọc CSV:** chấp nhận file có dòng tiêu đề lẫn không có. Thứ tự cột: `open_time, open, high, low, close, volume, close_time, quote_volume, count, taker_buy_volume, taker_buy_quote_volume, ignore`. Nếu `open_time > 10^15` thì coi là micro giây và chia 1000. **[Đề xuất]**
- **Kiểm tra từng dòng:** `open_time` chia hết cho 15 phút; high ≥ max(open, close); low ≤ min(open, close); giá > 0. Dòng sai thì bỏ, ghi log, và đánh dấu ngày đó để tải lại qua API.
- **Kỹ thuật thử nghiệm [Đã chốt 2026-12-05]:** bộ test E2E được phép đặt `syncState.historyStart` trực tiếp trong database E2E riêng để giới hạn backfill (MD-034, khoảng 30 ngày). Đây là bước dựng fixture, không phải API và không đổi hành vi production.
- **Số tải song song:** tối đa 4 file cùng lúc trên toàn hệ thống, tối đa 2 coin tải lịch sử cùng lúc. **[Đề xuất]**
- **Lỗi:** pha tải lịch sử lỗi liên tiếp 5 lần thì `status = ERROR` kèm `lastError`. Admin gọi `resync` để thử lại.

### 10.7 Tải tiếp khi job gọi (coin `READY`)
Chạy song song theo từng coin trên executor có giới hạn `candleSyncExecutor` (mặc định 16 thread, hàng đợi 500; cấu hình qua `trade-bot.sync.executor.threads` và `trade-bot.sync.executor.queue`; quy tắc 8.8 cấm chạy không giới hạn), dùng chung bộ giới hạn weight ở 10.9: **[r4]**
1. Gọi `/fapi/v1/klines?symbol=…&interval=15m&startTime=<lastClosedOpenTime + 15m>&limit=<n>`, với `n = min(1000, số nến từ startTime tới serverTime + 1)`. Bình thường `n` là 1–3, nên `limit < 100` và tốn **weight 1**; nếu luôn dùng `limit=1000` thì tốn weight 5 (10.9). Sau thời gian dừng lâu thì lấy nhiều trang 1000 nến, tối đa `max-pages-per-instrument` trang (mặc định 10 ≈ 10 ngày); trang không đầy hoặc có nến đang chạy là trang cuối. **[r4]**
2. **Chỉ nhận nến đã đóng:** bỏ mọi nến có `closeTime >= serverTime`. `serverTime` lấy từ `/fapi/v1/time` một lần cho mỗi request sync.
3. Ghi bằng upsert theo vị trí, cập nhật `n` và `rev` theo quy tắc idempotent ở 7.2, đặt `src`.
4. **Dò chỗ trống trong 3 ngày gần nhất:** ngày nào đã qua mà `n < 96` (trừ các vị trí trong `gapsConfirmed`) thì gọi API lấy lại ngày đó (`limit=96`, weight 1). Vẫn thiếu thì thêm vị trí vào `gapsConfirmed`. Không dò trước ngày `historyStart`.
5. Cập nhật `lastClosedOpenTime` và `SeriesCache`.

Coin đang `BACKFILLING` thì không tải tiếp, chỉ trả về tiến độ.

### 10.8 Chỗ nối giữa kho file và API **[Đề xuất]**
Mỗi bucket ngày được ghi theo vị trí, nên hai nguồn có ghi chồng lên nhau cũng không tạo trùng.
- Ngày đã có đủ 96 nến từ kho file thì API không ghi đè.
- Ngày đã tải từ API thì không tải lại từ kho file khi kho có, trừ khi admin gọi `resync`.

### 10.9 Giới hạn tốc độ gọi API
- Gọi Binance bằng **JDK `HttpClient`** trong adapter `integrations/binance/BinanceKlineProvider` (cài đặt port `MarketDataProvider`, 10.4), không dùng SDK. **[r4: trước đây gọi là `BinanceUmRestClient`]** Gỡ dependency `binance-derivatives-trading-usds-futures` khỏi pom của `trade-bot-mcrs`. Lý do: chỉ cần 3 endpoint công khai và cần đọc `X-MBX-USED-WEIGHT-1M` sau mỗi lời gọi. **[Đã chốt r2]**
- Mọi lời gọi `fapi` đi qua một **bộ giới hạn weight dùng chung** (`BinanceWeightLimiter`, cửa sổ theo phút), mặc định **1200 weight/phút**, khoảng một nửa giới hạn của Binance. **[Đề xuất]**
- Hết weight hoặc đang tạm dừng thì bộ giới hạn **báo lỗi ngay** (`EXTERNAL_RATE_LIMITED`) thay vì chờ: request sync chỉ có 60 giây, chờ tới đầu phút sau thì các coin còn lại cũng hết giờ. Lỗi này làm request trả 503 và job-service retry. **[r4]**
- Sau mỗi phản hồi, đọc header `X-MBX-USED-WEIGHT-1M`. Nếu vượt 80% giới hạn cấu hình thì tạm dừng tới đầu phút kế tiếp.
- **429**: dừng theo `Retry-After` (không có header thì 60 giây). Coin đang tải trả `ERROR` với `error = EXTERNAL_RATE_LIMITED`. **[r4]**
- **418** (IP bị chặn): **dừng mọi lời gọi `fapi`** theo `Retry-After`, ghi log mức ERROR và tăng metric cảnh báo.
- Weight của `klines`: 1 nếu `limit < 100`, 2 nếu `< 500`, 5 nếu `≤ 1000`, 10 nếu `> 1000`. Vì vậy **luôn dùng `limit ≤ 1000`**.
- Lời gọi tới kho file nén không tính vào bộ giới hạn này.
- Lỗi mạng: thử lại 3 lần, chờ tăng dần (0.5 s, 1 s, 2 s). Toàn bộ request sync có timeout 60 giây. Coin nào chưa xong khi hết giờ thì trả `ERROR` với `error = SYNC_TIMEOUT`, lần gọi sau tiếp tục. **[r4]**

### 10.10 Kiểm tra dữ liệu
Trước mỗi lần backtest và khi đồng bộ, kiểm tra:
- `high < max(open, close)` hoặc `low > min(open, close)`;
- giá ≤ 0;
- nến nhảy quá 50% so với nến trước (chỉ cảnh báo);
- tỷ lệ nến thiếu, **không tính `gapsConfirmed`**, vượt 0.5% trong khoảng thời gian.

Backtest **từ chối chạy** nếu dữ liệu có lỗi nghiêm trọng, và báo rõ mã nào, ngày nào.

### 10.11 Dựng khung lớn từ M15 **[Đã chốt]**
- H1, H4, D1 được dựng từ M15, căn mốc theo UTC.
- Nến khung lớn chỉ "đã đóng" khi đủ toàn bộ M15 bên trong. Nếu thiếu thì nến đó bị đánh dấu `incomplete`, và rule đánh giá trên nến đó trả `NO` kèm cờ `DATA_GAP`.
- **Một quy tắc chung cho mọi khung [r2]:** chỉ nến M15 nằm trong `gapsConfirmed` mới được bỏ qua, và mỗi nến khung lớn được thiếu tối đa `floor(số M15 trong khung / 16)` nến như vậy: **H1 = 0, H4 = 1, D1 = 6**. Đủ điều kiện thì dựng bằng phần còn lại (open = M15 đầu tiên có dữ liệu, close = M15 cuối cùng có dữ liệu). Vượt mức thì `incomplete`.
- Khi khung kích hoạt là M15 và nến kích hoạt rơi đúng vào chỗ thiếu thì không đánh giá, trả `DATA_GAP`.

### 10.12 Lịch chạy bên job service **[Đã chốt r2]**
| Job | Lịch | Gọi |
|---|---|---|
| `tradebot-tick` | Cron `*/15 * * * *`, timezone `UTC` | `POST http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs/v1/internal/pipeline/tick` body `{ "source": "BINANCE_UM" }` (không gửi `setups` để quét mọi setup đang duyệt) |

Cấu hình job config:
- `auth: { type: "SECRET_REF", secretCode: "<secret Keycloak client-credentials của job-service>" }`.
- `target.timeoutMs: 90000`, `injectJobContext: true`.
- `retry: { maxAttempts: 3, backoff: EXPONENTIAL, initialDelayMs: 5000, retryOnStatusCodes: [503] }`.

Lý do gộp: job-service quét lịch mỗi `JOB_SCHEDULER_PROCESS_EVERY` (30 giây), nên không đảm bảo được hai job lệch nhau 5 và 15 giây chạy đúng thứ tự. Gộp vào một request thì sync luôn xong trước scan. Job có thể chạy trễ tới ~30 giây sau mốc; điều này chấp nhận được vì vẫn nằm trong cùng nến M15.

Websocket thường đã ghi nến đóng trong khoảng 1 giây sau mốc, nên sync chủ yếu để tải bù. Nếu cả websocket lẫn sync đều chưa có nến mới khi tới bước quét, coin đó nhận `STALE_DATA` (xem 11).

### 10.13 Ước lượng
- Tải lịch sử 100 coin × trung bình khoảng 5 năm ≈ 6.000 file tháng, mỗi file khoảng 0.5–1 MB. Với 4 luồng, thường **dưới 30 phút**, gần như không tốn weight API.
- Tải tiếp mỗi 15 phút: khoảng 100 lời gọi weight 1, cộng một lần `time`, cộng `exchangeInfo` mỗi 6 giờ.
- Websocket không tốn weight REST. Ghi `candles_live` mỗi 5 giây: một `bulkWrite` khoảng 100 document.

### 10.14 Luồng realtime qua websocket **[Đã chốt]**
**Mục đích:** có nến M15 đang chạy để xem, và để dành cho job đặt lệnh sau này; đồng thời có nến đã đóng trong DB gần như ngay khi đóng. **Rule engine, quét tín hiệu, theo dõi kết quả tín hiệu và backtest không đọc nến đang chạy**, chỉ đọc `candles_m15`.

**Kết nối**
- Tradebot giữ kết nối tới `wss://fstream.binance.com/market/stream` và gửi lệnh JSON `SUBSCRIBE` cho stream `<symbol lowercase>@kline_15m` của mọi coin `active` có `syncState.status ∈ {READY, BACKFILLING}`. Dùng routed Market endpoint và combined payload; URL lấy nguyên từ cấu hình, không rewrite đường dẫn trong code. Nhiều coin dùng chung một kết nối; vượt giới hạn stream mỗi kết nối của Binance thì tách thành nhiều kết nối. Giới hạn này đặt trong cấu hình. [Binance Connect](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Connect), [Live Subscribe](https://developers.binance.com/en/docs/products/derivatives-trading-usds-futures/websocket-market-streams/Live-Subscribing-Unsubscribing-to-streams).
- Bật `active` thì gửi `SUBSCRIBE`, tắt `active` hoặc coin chuyển `DELISTED` thì gửi `UNSUBSCRIBE`, không cần khởi động lại. Các lệnh subscribe được gộp và giãn ra để không vượt giới hạn số message gửi lên.
- **Tự nối lại** khi rớt kết nối, chờ tăng dần (1 s, 2 s, 4 s… tối đa 60 s). Binance ngắt mọi kết nối sau 24 giờ, nên tradebot **chủ động mở kết nối mới trước mốc 24 giờ** rồi mới đóng kết nối cũ, để không bị hụt. Trả lời ping của server đúng hạn.
- Chỉ **một tiến trình** giữ websocket, dùng khoá lease trong Mongo (collection `locks`, `_id: "binance-ws"`). Hiện chỉ có một instance; khoá này để an toàn khi sau này chạy nhiều instance.
- **Chuyển giao lease [r2]:** lease 30 giây, gia hạn mỗi 10 giây. Khi tắt pod (graceful shutdown) thì nhả lease ngay. Pod mới gặp lease còn hạn thì thử lại mỗi 10 giây. Nến đóng bị lỡ trong lúc chuyển giao do bước sync của `tick` tải bù.

**Xử lý message kline**
- Mỗi message có `k.t` (open time), `k.o/h/l/c/v/q`, `k.x` (nến đã đóng hay chưa), `E` (event time).
- **Nến đang chạy (`x = false`):** chỉ cập nhật bản mới nhất của coin đó trong bộ nhớ. Bỏ qua message có `E` cũ hơn bản đang giữ.
- **Nến vừa đóng (`x = true`):** ghi ngay vào `candles_m15` theo vị trí (`src` thêm giá trị `WS`), cập nhật `lastClosedOpenTime` (chỉ tăng, không giảm) và `SeriesCache`. Quy tắc ở 10.8 vẫn áp dụng: ngày đã đủ 96 nến từ kho file thì không ghi đè.
- Nến đóng bị lỡ vì rớt kết nối thì sync REST ở 10.7 sẽ tải bù.

**Ghi nến đang chạy**
- Cứ **5 giây** (`flushInterval`), ghi các bản mới nhất có thay đổi vào `candles_live` bằng một `bulkWrite` upsert.
- Collection `candles_live`, mỗi coin một document được ghi đè:
```json
{ "_id": "BINANCE_UM:BTCUSDT", "openTime": "2026-12-02T15:15:00Z",
  "o": 97010.1, "h": 97120.0, "l": 96980.5, "c": 97055.3, "v": 812.4, "qv": 78843210.2,
  "eventTime": "2026-12-02T15:21:37.412Z", "updatedAt": "2026-12-02T15:21:40Z" }
```
- Coin bị tắt `active` thì xoá document của nó khỏi `candles_live`.

**API**
- `GET /v1/instruments/{id}/live` (role `TRADE_BOT_VIEWER` hoặc `TRADE_BOT_AI`; OPERATOR và ADMIN đọc được vì gồm VIEWER) **[Đã chốt 2026-12-04]**: trả nến đang chạy kèm `stale: true` nếu `updatedAt` cũ hơn `staleAfter` (mặc định 15 giây).
- `GET /v1/instruments/live?ids=…` (cùng quyền với endpoint trên): lấy nhiều coin cùng lúc. `ids` là danh sách ID phân cách bằng dấu phẩy, mỗi ID có thể URL-encode dấu `:`. **[Đề xuất]**
  - **[Đã chốt 2026-12-05]** `ids` rỗng hoặc thiếu trả 400 `COMMON_400`, `field = "ids"`. Có ID không tồn tại thì từ chối cả request với 404 `INSTRUMENT_NOT_FOUND`, giống API sync. Coin tồn tại nhưng chưa có `candles_live` thì vẫn có mặt trong kết quả với `stale = true` và không có giá.

**Theo dõi**
- Metrics: số kết nối đang mở, số stream, số lần nối lại, độ trễ `now − eventTime`, số coin `stale`.
- Health: `/actuator/health` báo `DEGRADED` nếu websocket mất kết nối quá 60 giây.
