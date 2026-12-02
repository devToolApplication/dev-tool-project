# Thiết kế chi tiết Tradebot Service: dữ liệu Binance Futures, rule engine, quét tín hiệu, backtest cho AI

- Ngày: 2026-12-02
- Trạng thái: **chờ duyệt**
- Phạm vi: tradebot service (Java). Job service (đặt lịch) đã có sẵn, nằm ngoài tài liệu này.
- Tài liệu này gộp và thay thế hai bản: `specs/2026-12-02-tradebot-rule-engine-design.md` và `specs/2026-12-02-binance-um-candle-sync-design.md`.
- Service hiện thực: `services/trade-bot-mcrs` (Spring Boot, context-path `/trade-bot-mcrs`). `services/quant-backtest` đã bị gỡ; tradebot là nơi duy nhất sở hữu dữ liệu nến và backtest.
- Bản sửa 2026-12-02 (r2): chuẩn hoá theo quy chuẩn dự án (`docs/note/be-note.md`, `docs/api-contracts/v1-common-profile.yaml`) và theo khả năng thật của job-service. Tóm tắt thay đổi ở mục 20.

Quy ước trong tài liệu:
- **[Đã chốt]**: chủ dự án đã quyết.
- **[Đề xuất]**: người thiết kế tự quyết, chủ dự án có thể sửa khi đọc.

---

## 1. Mục đích

Chủ dự án muốn có một hệ thống:

1. **Có dữ liệu nến M15 đầy đủ, tin cậy của các coin USDT-M perpetual trên Binance** trong MongoDB. Coin nào được tải do chủ dự án bật trong bảng cấu hình. Dữ liệu gồm lịch sử từ ngày niêm yết và được cập nhật mỗi 15 phút.
2. **Tìm tín hiệu vào lệnh đúng theo các rule cấu hình trong MongoDB.** Rule gốc như "chạm kháng cự", "nến đảo chiều" được ghép thành rule tổng hợp. Rule tổng hợp kèm hướng lệnh và cách tính SL/TP tạo thành một **setup**. Khi setup khớp thì hệ thống sinh ra **tín hiệu**.
3. **Cho AI dò cấu hình ổn định qua API.** Chủ dự án mô tả ý tưởng bằng lời trong khung chat với AI (ví dụ "chạm kháng cự rồi đảo chiều thì bán"). AI tìm các rule gốc phù hợp, ghép thành nhiều phương án và giao cho server backtest. Sau đó AI đọc kết quả, lọc phương án tốt và chưa tốt, phân tích vì sao lệnh thua để tối ưu tiếp, rồi xuất báo cáo.

**Toàn bộ logic nằm trên server.** AI chỉ gọi REST API.

Lý do làm theo cách này: định nghĩa bằng tay từng biến thể của "kháng cự" hay "đảo chiều" rồi backtest thủ công thì quá chậm. Mặt khác, nếu để AI tự dò tham số mà không có rào chắn thì rất dễ ra những cấu hình "đẹp" nhờ may mắn. Hệ thống phải giúp tìm nhanh, và đồng thời phải chặn được kết quả ảo.

## 2. Mục tiêu, không làm và thất bại

### Mục tiêu
- Lưu rule và setup trong MongoDB dạng cây JSON có kiểm tra schema, có phiên bản.
- Hỗ trợ **đa khung thời gian** trong cùng một setup. **[Đã chốt]**
- Một API cho job service: **tick** = đồng bộ nến rồi quét setup trong cùng một request (mục 11.0). Hai API `sync` và `scan` riêng vẫn có để gọi tay. **[Đã chốt r2]**
- Đồng bộ nến từ **Binance USDT-M Futures**: lịch sử lấy từ kho file nén, phần gần đây lấy từ REST API, có cả coin đã bị gỡ khỏi sàn. Coin nào được tải do bảng cấu hình quyết định. **[Đã chốt]**
- **Luồng realtime qua websocket:** nến M15 đang chạy được ghi vào collection riêng mỗi 5 giây; nến vừa đóng được ghi ngay vào `candles_m15`. **[Đã chốt]**
- Tín hiệu hợp lệ được lưu vào DB với trạng thái `PENDING_ENTRY`. **[Đã chốt]**
- Backtest **walk-forward** trên nhiều mã. Server tự dò tham số, AI chỉ chọn cấu trúc và khoảng dò. **[Đã chốt]**
- Chấm "ổn định" theo bộ ngưỡng cấu hình được. **[Đã chốt]**
- API cho AI để xem lịch sử lệnh, phân tích lệnh thua, xếp hạng phương án, xuất báo cáo và duyệt setup có rào chắn.

### Không làm trong giai đoạn này
- Đặt lệnh thật và quản lý vị thế. Chỉ chừa chỗ (trạng thái `ENTERED` và endpoint cho job đặt lệnh sau này).
- Sàn khác, Binance spot, COIN-M; mark price, funding, open interest.
- Tín hiệu sớm từ nến đang chạy. Rule engine **không đọc** nến đang chạy. **[Đã chốt]**
- Cổ phiếu, forex. Thiết kế sẵn trường dữ liệu cho các thị trường này nhưng chưa xử lý phiên giao dịch và ngày lễ. **[Đã chốt: coin trước]**
- Giao diện, thông báo (Telegram/email), MCP. **[Đã chốt]**
- Chốt lời từng phần, trailing stop. **[Đã chốt: 1 SL + 1 TP + thoát theo thời gian]**

### Thất bại dù hệ thống vẫn "chạy được"
- Tín hiệu hoặc backtest dùng dữ liệu tương lai: nến chưa đóng, nến khung lớn chưa đóng, pivot chưa được xác nhận.
- Cùng một setup mà backtest và quét thật cho ra tín hiệu khác nhau.
- AI đưa được một setup quá khớp vào chạy thật mà không qua kiểm chứng ngoài mẫu.
- Backtest nặng làm trễ việc quét tín hiệu.
- Chạy lại cùng một lần backtest (cùng dữ liệu, cùng seed) mà ra kết quả khác.
- Ghi nhầm nến chưa đóng; có lỗ hổng dữ liệu mà không ai biết; IP bị Binance chặn vì vượt rate limit.

## 3. Ràng buộc

- Java 21, Spring Boot 3.5 (theo `trade-bot-mcrs`), Maven, MongoDB 7, core-lib `develop-tool-core-lib`. Triển khai bằng Jenkins + Kaniko + K8s, **`replicas: 1`** (websocket và các worker lease giả định một tiến trình; lease vẫn giữ để an toàn). **[Đã chốt r2]**
- Tuân thủ `docs/note/be-note.md`: Service `extends BaseService`, dùng `mapperUtil`; Service → Storage → Repository; lỗi bằng `BusinessException(BusinessErrorCode)`; file UTF-8 không BOM; unit test `*ServiceTest` bằng Mockito. **[Đã chốt r2]**
- Xác thực bằng **Keycloak JWT** (core-lib), không dùng API key. Xem mục 14. **[Đã chốt r2]**
- Quy mô khoảng 100 mã, khung nhỏ nhất M15. **[Đã chốt]**
- Chỉ lưu nến **M15**. Các khung H1, H4, D1 được dựng từ M15. **[Đã chốt]**
- Thời gian lưu theo UTC. Với coin, nến D1 tính từ 00:00 UTC và H4 bắt đầu lúc 00:00, 04:00…
- Coin được giả định là **hợp đồng vĩnh cửu USDT-M**, nên được phép bán khống. Phí taker mặc định 0.05% (mức cơ bản, chưa tính cấp VIP hay giảm phí BNB; chỉnh theo từng coin qua `feeBps`), bỏ qua funding. Đây là **giả định của backtest**, báo cáo phải in rõ. **[Đề xuất]**
- Lưu **toàn bộ** kết quả backtest vĩnh viễn. **[Đã chốt]**
- Server truy cập được `fapi.binance.com`, `fstream.binance.com` (websocket), `data.binance.vision`, `s3-ap-northeast-1.amazonaws.com`.

## 4. Các hướng đã cân nhắc

| Hướng | Mô tả | Đánh đổi |
|---|---|---|
| A. Một app, backtest chạy trong thread pool | Đơn giản nhất | Backtest chiếm CPU làm trễ quét tín hiệu; job mất khi restart |
| **B. Một service, hàng đợi backtest lưu trong MongoDB, executor tách riêng** | API cho job service và AI; quét tín hiệu chạy trên executor ưu tiên; backtest do worker lấy từ hàng đợi | Phải tự viết cơ chế khoá job và lease. Không thêm hạ tầng |
| C. Microservices + Kafka/RabbitMQ | Mở rộng tốt | Quá nặng cho giai đoạn này |

Cách tải dữ liệu nến được cân nhắc riêng ở mục 10.1 (đã chọn: kho file nén + API).

**Đã chọn B, điều chỉnh theo job service có sẵn.** Tradebot không tự đặt lịch. Job service gọi một API `tick` (đồng bộ nến rồi quét setup). Backtest do AI gọi theo nhu cầu nên đi qua hàng đợi nội bộ. Rule được lưu dạng **cây JSON**, không dùng chuỗi biểu thức tự do, để AI ít sai và server kiểm tra được.

## 5. Tổng quan kiến trúc

```
                 ┌────────────── Job service (có sẵn) ──────────────┐
                 │   POST /internal/v1/pipeline/tick (mỗi 15 phút)   │
                 └───────────────────────────┬──────────────────────┘
                                             │ (sync → scan)
AI (chat) ──REST──┐                          ▼
                  │   ┌────────────────────── Tradebot service ───────────────────────┐
                  └──►│ API layer (Keycloak JWT, role JOB / AI / ADMIN)                │
                      │                                                                │
                      │ CandleSync/Backfill/WS ──► Binance UM (REST + kho file + websocket) │
                      │      │                                                         │
                      │      ▼                                                         │
                      │ CandleStore (M15 bucket/ngày) ──► Resampler (H1/H4/D1) ──► SeriesCache
                      │                                                     │          │
                      │ RuleCompiler ──► Rule tree ──► Evaluator ◄──────────┘          │
                      │                                   │                            │
                      │ SignalScanner (executor ưu tiên)  │   BacktestWorker (pool riêng)
                      │      │                            │        │ WalkForward + RandomSearch
                      │      ▼                            ▼        ▼ Simulator + Metrics + Verdict
                      │  signals                     backtest_runs / backtest_trades           │
                      │                                                                │
                      │ Analysis (loss-analysis, leaderboard) ─ ReportRenderer (JSON/HTML)
                      └────────────────────────────────────────────────────────────────┘
                                             MongoDB 7
```

**Nguyên tắc cốt lõi: quét thật và backtest dùng chung `Evaluator` và `Simulator`.** Chỉ khác nhau ở nguồn dữ liệu và ở việc lặp qua các cây nến.

## 6. Khái niệm

| Khái niệm | Ý nghĩa |
|---|---|
| **Instrument** | Một mã giao dịch trong bảng cấu hình: nguồn, loại tài sản, phí, bước giá, bán khống, phiên giao dịch, cờ `active`, trạng thái đồng bộ |
| **Candle** | Nến M15 đã đóng (OHLCV). Các khung lớn hơn là dữ liệu dựng ra, không lưu |
| **Rule** | Một điều kiện. Chỉ trả lời "tại nến này điều kiện đúng không" kèm **facts**. Rule không tự phát tín hiệu |
| **Setup** | Cây rule + hướng lệnh + khung kích hoạt + SL/TP/thoát theo thời gian + danh sách mã + trạng thái. **Là thứ duy nhất phát tín hiệu và được backtest** |
| **Signal** | Một lần setup khớp trên một mã tại một cây nến kích hoạt |
| **Experiment** | Một phiên thử nghiệm của AI cho một ý tưởng của chủ dự án, có ngân sách số lần chạy |
| **Backtest run** | Một lần backtest một setup nháp (QUICK hoặc WALK_FORWARD) |
| **Trade** | Một lệnh giả lập trong backtest |

## 7. Dữ liệu MongoDB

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
  "session": { "type": "24x7", "tz": "UTC" },
  "syncState": {
    "status": "NEW | BACKFILLING | READY | DELISTED | ERROR",
    "historyStart": "2019-09-25T08:00:00Z",
    "lastClosedOpenTime": "2026-12-02T14:45:00Z",
    "backfill": { "monthsTotal": 87, "monthsDone": 40, "phase": "ARCHIVE_MONTHLY | ARCHIVE_DAILY | API_TAIL",
                  "lease": { "owner": "node-1", "until": "..." }, "attempts": 0 },
    "lastSyncAt": "...", "lastError": null
  },
  "tags": ["top100"]
}
```
- `source = BINANCE_UM` (Binance USDT-M Futures). `_id` có dạng `<source>:<symbol>`. **[Đề xuất]**
- Các trường `exchange.*` được lấy tự động từ `GET /fapi/v1/exchangeInfo`. Coin không còn trong exchangeInfo thì `status = NOT_LISTED`.
- `session` để dành cho cổ phiếu sau này. Hiện tại chỉ hỗ trợ `24x7`.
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
  "src": "ARCHIVE | API | WS | MIXED",
  "gapsConfirmed": [37]
}
```
- `lastClosedOpenTime` (ở `instruments.syncState`) là **open time** của nến M15 đã đóng mới nhất. Ví dụ lúc 15:00:12 thì giá trị là `14:45`. **[r2: đổi tên từ `lastClosedM15` cho rõ nghĩa]**
- **`n` phải idempotent:** không dùng `$inc` mù. Ghi bằng update pipeline: `n` chỉ tăng khi vị trí `k` trước đó là `null`; hoặc sau mỗi lần ghi tính lại `n = số phần tử khác null của c`. Ghi lặp cùng một nến không làm đổi `n`. **[r2]**
- **`rev`** tăng 1 khi một lần ghi **đổi giá trị** của nến đã có (resync, nguồn khác ghi đè). Ghi lặp cùng giá trị thì không tăng. Dùng cho `dataFingerprint` (7.7). **[r2]**
- Vị trí `k` trong mảng là nến mở lúc `d 00:00 + k×15 phút` UTC. `null` nghĩa là chưa có hoặc bị thiếu.
- `n` là số nến đã có trong ngày.
- `qv` là quote volume (USDT), dùng để lọc thanh khoản về sau.
- `src` cho biết dữ liệu của ngày đến từ nguồn nào (`ARCHIVE`, `API`, `WS` hoặc `MIXED`).
- `gapsConfirmed` là các vị trí đã thử tải bù từ cả hai nguồn mà vẫn không có dữ liệu, thường do Binance bảo trì. Validator coi đây là thiếu đã biết và không tải bù lại nữa.
- Ghi bằng `updateOne(upsert)` với `$set {"o.k":…}`, hoặc `bulkWrite` với `$set` toàn bộ mảng của ngày. **Ghi lặp lại không tạo dữ liệu trùng.** Đây là lý do không dùng time-series collection: loại collection đó không có unique index.
- Index: `_id` (mặc định), `{ i: 1, d: 1 }`.
- Ước lượng: 100 mã × khoảng 2.600 ngày ≈ 260 nghìn document. Đọc 5 năm của một mã chỉ cần khoảng 1.800 document.
- **Chỉ ghi nến đã đóng.**

### 7.2b `candles_live`: nến M15 đang chạy
Mỗi coin một document, được luồng websocket ghi đè mỗi 5 giây. Chi tiết ở 10.14. **Không component nào của rule engine, quét hay backtest đọc collection này.**

### 7.3 `rules`
Mỗi document là một phiên bản. Không sửa đè phiên bản đã có.
```json
{
  "_id": "TOUCH_RES_PIVOT@1",
  "code": "TOUCH_RES_PIVOT",
  "version": 1,
  "name": "Chạm kháng cự (pivot)",
  "description": "Giá chạm vùng kháng cự hình thành từ pivot high đã xác nhận",
  "concepts": ["resistance", "level_touch"],
  "status": "DRAFT | ACTIVE | ARCHIVED",
  "origin": { "by": "AI | USER", "experimentId": "exp_..." },
  "spec": {
    "kind": "ATOMIC",
    "evaluator": "PIVOT_LEVEL_TOUCH",
    "params": { "levelType": "RESISTANCE", "pivotLeft": 3, "pivotRight": 3,
                "lookbackBars": 200, "minTouches": 2, "zoneWidthAtr": 0.3, "touchMode": "WICK" }
  },
  "createdAt": "...", "createdBy": "trade-bot-ai"
}
```
Các loại `spec.kind`:
- `ATOMIC`: `{ evaluator, params, timeframe? }`
- `GROUP`: `{ operator: AND|OR, children: [Node] }`
- `NOT`: `{ child: Node }`
- `SEQUENCE`: `{ steps: [{ alias, rule: Node, withinBars }] }`
- `REF`: `{ ref: code, version, paramOverrides?: {...}, timeframe? }`

`Node = { alias, rule: Spec }`. **Mọi node trong cây phải có `alias` duy nhất**, vì alias được dùng để đặt tên facts và đường dẫn tham số.

**Ba tầng, không nhân bản rule theo tham số:**
1. **Evaluator** (code Java, cố định): ví dụ `CANDLE_ENGULFING`. Mỗi loại logic chỉ có một evaluator.
2. **Rule** (document trong `rules`, không bắt buộc): một **bộ tham số mặc định có tên** để tái sử dụng, ví dụ `BEAR_ENGULFING` = `CANDLE_ENGULFING` + `{direction: BEAR, minBodyRatio: 1.2}`. Chỉ tạo rule khi muốn đặt tên và dùng lại ở nhiều setup.
3. **Node trong setup**: viết thẳng `ATOMIC` (inline), hoặc dùng `REF` tới một rule kèm `paramOverrides`.

Các biến thể tham số do walk-forward dò ra **không tạo rule mới**. Chúng chỉ nằm trong `searchSpace` của lần chạy, và khi duyệt thì nằm trong overrides của phiên bản setup.

Index: `{ code: 1, version: -1 }` unique, `{ concepts: 1, status: 1 }`.

### 7.4 `setups`
```json
{
  "_id": "SELL_RES_REJECT@4",
  "code": "SELL_RES_REJECT",
  "version": 4,
  "status": "DRAFT | APPROVED | DISABLED",
  "origin": { "by": "AI", "experimentId": "exp_...", "fromRunId": "run_..." },
  "side": "SELL",
  "triggerTimeframe": "H1",
  "universe": { "instruments": ["BINANCE_UM:BTCUSDT", "..."] },
  "rule": {
    "alias": "root", "kind": "GROUP", "operator": "AND",
    "children": [
      { "alias": "trend", "rule": { "kind": "ATOMIC", "evaluator": "PRICE_MA", "timeframe": "D1",
                                    "params": { "maType": "EMA", "mode": "BELOW", "period": 50 } } },
      { "alias": "rej", "rule": { "kind": "SEQUENCE", "steps": [
          { "alias": "touch", "rule": { "kind": "REF", "ref": "TOUCH_RES_PIVOT", "version": 1,
                                        "timeframe": "H4", "paramOverrides": { "lookbackBars": 150 } } },
          { "alias": "rev", "withinBars": 3,
            "rule": { "kind": "GROUP", "operator": "OR", "children": [
              { "alias": "eng", "rule": { "kind": "REF", "ref": "BEAR_ENGULFING", "version": 1 } },
              { "alias": "pin", "rule": { "kind": "REF", "ref": "BEAR_PIN_BAR", "version": 1 } } ] } } ] } }
    ]
  },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss":  { "type": "FACT", "fact": "rej.touch.zoneTop", "bufferAtr": 0.3 },
  "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 48 },
  "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 },
  "signalExpiryBars": 1,
  "approval": null,
  "createdAt": "..."
}
```
- `approval` (khi đã duyệt): `{ runId, reason, approvedBy, approvedAt, liveParamsWindow }`.
- Một `code` chỉ có **tối đa một phiên bản `APPROVED`** tại một thời điểm. Duyệt phiên bản mới thì phiên bản cũ tự chuyển sang `DISABLED`.
- Index: `{ code: 1, version: -1 }` unique, `{ status: 1 }`.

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
  "outcome": { "state": "WAITING | OPEN | WIN | LOSS | TIME_EXIT",
               "entryPrice": null, "entryTime": null, "exitPrice": null, "exitTime": null,
               "r": null, "mfeR": null, "maeR": null },
  "createdAt": "...", "updatedAt": "..."
}
```
- Thêm trường `createdByJobRun` (giá trị header `X-Job-Run-Id`, null khi gọi tay) và `correlationId`.
- **Ý nghĩa trạng thái [r2]:** lúc scan chạy thì nến kế tiếp sau nến tín hiệu đã mở, nên `outcome.entryPrice`/`entryTime` được điền ngay khi tạo signal (giá mở nến kế tiếp trên khung kích hoạt, lấy từ nến M15 đầu tiên của nó khi nến đó đã đóng; nếu chưa đóng thì điền ở lần tick sau). `PENDING_ENTRY` nghĩa là "đang chờ job đặt lệnh thật". Hết `signalExpiryBars` **nến M15** kể từ `barTime + 1 nến kích hoạt` mà chưa `ENTERED` thì chuyển `EXPIRED`. `INVALIDATED` khi giá mở của nến kế tiếp đã vượt SL/TP. Việc theo dõi `outcome` độc lập với `status`.
- Unique index `{ "setup.code": 1, "setup.version": 1, instrumentId: 1, barTime: 1 }`. Đây là cơ chế **chống trùng khi job service gọi lại**.
- Index phụ: `{ status: 1, "setup.code": 1 }` và `{ instrumentId: 1, barTime: -1 }`.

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
      "exitTime": "...", "exit": 97700, "exitReason": "SL | TP | TIME", "r": -1.0, "pnlPct": -1.02,
      "mfeR": 0.8, "maeR": -1.0, "barsHeld": 7,
      "facts": { ... }, "context": { "htfTrend": "DOWN", "volRegime": "HIGH", "slAtr": 0.9, "hourUtc": 14, "dow": "TUE" },
      "portfolioTaken": true }
  ]
}
```
- **Chỉ lưu lệnh ngoài mẫu** (các đoạn kiểm tra) của bộ tham số được chọn ở mỗi cửa sổ. Hàng trăm bộ ứng viên trong đoạn huấn luyện chỉ được lưu chỉ số tổng hợp, nằm trong `perWindow`. Nếu lưu hết mọi bộ ứng viên thì dung lượng sẽ tăng hàng trăm lần.
- Ước lượng: một phiên thử nghiệm dùng đủ 200 lần chạy × 100 mã × khoảng 100 lệnh ≈ 2 triệu lệnh ≈ 400–600 MB. Lưu vĩnh viễn theo quyết định đã chốt. Collection bật nén zstd.
- `portfolioTaken = false` nghĩa là lệnh có tín hiệu nhưng tài khoản chung đã đầy vị thế. Lệnh này vẫn được tính trong chỉ số của từng mã.

### 7.9 `audit_log`
Ghi lại mọi lần duyệt, tắt setup, thay đổi instrument và ghi đè ngân sách: `{ at, actor, action, target, reason, payload }`.

### 7.10 ~~`api_keys`~~ (bỏ ở r2)
Không lưu API key. Danh tính lấy từ JWT Keycloak: `actor` = claim `azp` (client) hoặc `preferred_username`/`sub` (người dùng). Xem mục 14.

### 7.11 Collection đã có, giữ nguyên
`config` (module `tradingconfig`) và `trade_bot_secret` (module `secret`) của `trade-bot-mcrs` giữ nguyên, không đổi schema.

## 8. Rule engine

### 8.1 Hợp đồng
```java
public interface Rule {
    String alias();
    Timeframe timeframe();                       // khung của node; mặc định là triggerTimeframe
    int warmupBars();                            // số nến cần có trước khi đánh giá được
    RuleResult evaluate(EvalContext ctx, int triggerIndex);
}
public record RuleResult(boolean matched, Facts facts) {}
public record EvalContext(InstrumentInfo instrument, MultiSeries series, IndicatorCache indicators) {}
```
- `triggerIndex` là chỉ số của nến trên khung kích hoạt. Thời điểm đánh giá `T = closeTime(trigger bar)`.
- **Ánh xạ sang khung khác:** với node có khung X, engine dùng nến X **cuối cùng có `closeTime <= T`**. Nếu nến X đó thiếu dữ liệu M15 bên trong (chưa đủ) thì node trả `NO` và ghi nhận `DATA_GAP`.
- **Rule chỉ được đọc dữ liệu tới chỉ số đã ánh xạ.** Ràng buộc này được kiểm chứng bằng test truncation, xem mục 15.

### 8.2 Facts
- Mỗi node đặt facts dưới alias của chính nó, ghép theo đường dẫn: `rej.touch.level`, `rej.rev.pin.high`.
- Mọi fact đều là số (double) hoặc enum dạng chuỗi.
- `SEQUENCE` thêm `<alias>.index` và `<alias>.time` cho từng bước.

### 8.3 Rule ghép
- `GROUP AND`: tất cả con khớp. Dừng ngay khi gặp con không khớp. Facts được gộp lại.
- `GROUP OR`: lấy con **đầu tiên** khớp theo thứ tự khai báo, kèm facts của con đó.
- `NOT`: khớp khi con không khớp. Không sinh facts.
- `SEQUENCE`: bước cuối phải khớp tại `triggerIndex`. Mỗi bước `k > 0` có `withinBars = W`, nghĩa là bước `k-1` phải khớp tại một chỉ số `j` thuộc `[idx_k − W, idx_k]` (cho phép trùng nến khi `W = 0`). Engine dò từ gần nhất về xa. `withinBars` luôn **tính theo nến của khung kích hoạt**. **[Đề xuất]**
- Đệ quy kiểm tra vòng tham chiếu (`REF` lặp vòng) ngay lúc compile.

### 8.4 Bộ rule gốc tối thiểu **[Đã chốt: bộ tối thiểu]**
Mọi tham số có thứ nguyên giá đều tính theo **ATR hoặc %**, không dùng số điểm cố định. ATR mặc định là ATR(14) trên khung của node.

| Evaluator | Khái niệm | Tham số (khoảng hợp lệ) | Facts |
|---|---|---|---|
| `PIVOT_LEVEL_TOUCH` | `resistance` / `support`, `level_touch` | `levelType` RESISTANCE/SUPPORT; `pivotLeft` 2–10; `pivotRight` 2–10; `lookbackBars` 50–500; `minTouches` 1–4; `zoneWidthAtr` 0.1–1.0; `touchMode` WICK/CLOSE | `level`, `zoneTop`, `zoneBottom`, `touches`, `distanceAtr` |
| `CANDLE_ENGULFING` | `reversal_bearish` / `reversal_bullish` | `direction` BEAR/BULL; `minBodyRatio` 1.0–2.0 (thân nến này / thân nến trước); `minBodyAtr` 0.2–1.5 | `open`, `high`, `low`, `close`, `bodyAtr` |
| `CANDLE_PIN_BAR` | `reversal_bearish` / `reversal_bullish` | `direction`; `minWickBodyRatio` 1.5–5; `maxBodyRangeRatio` 0.1–0.4; `minRangeAtr` 0.5–3 | `open`, `high`, `low`, `close`, `wickRatio` |
| `RSI_THRESHOLD` | `momentum`, `overbought` / `oversold` | `period` 7–21; `op` GT/LT/CROSS_ABOVE/CROSS_BELOW; `value` 10–90 | `rsi` |
| `PRICE_MA` | `trend`, `ma_cross` | `maType` SMA/EMA; `period` 5–200; `mode` ABOVE/BELOW/CROSS_ABOVE/CROSS_BELOW; `crossMode` CLOSE/CANDLE (chỉ bắt buộc khi CROSS_*); `minDistanceAtr` 0–1 | `ma`, `distanceAtr` |
| `MA_MA` | `trend`, `ma_cross` | `maType`; `fastPeriod` 5–100; `slowPeriod` 20–300 (phải > `fastPeriod`); `mode` FAST_ABOVE/FAST_BELOW/FAST_CROSS_ABOVE/FAST_CROSS_BELOW | `maFast`, `maSlow`, `gapAtr` |
| `MA_SLOPE` | `trend` | `maType`; `period` 5–200; `slopeBars` 3–20; `direction` UP/DOWN; `minSlopeAtr` 0–1 | `ma`, `slopeAtr` |

**[r2]** `MA_RELATION` cũ được tách thành ba evaluator để mỗi evaluator chỉ có tham số có nghĩa. Tham số chỉ dùng cho một vài `mode` (như `crossMode`) được khai báo bằng `if/then` trong JSON Schema.

**Định nghĩa "cắt" của `PRICE_MA`** (với CROSS_ABOVE; CROSS_BELOW làm đối xứng):
- `crossMode = CLOSE`: `close[i−1] <= ma[i−1]` và `close[i] > ma[i]`. Giá đóng cửa vượt từ dưới lên trên MA giữa hai nến liên tiếp.
- `crossMode = CANDLE`: `open[i] < ma[i]` và `close[i] > ma[i]`. Bản thân cây nến cắt xuyên qua MA, mở dưới và đóng trên.
- `minDistanceAtr`: nếu lớn hơn 0 thì `close[i]` phải nằm cách MA ít nhất `minDistanceAtr × ATR`, để loại các lần cắt hời hợt chỉ vượt MA một chút.

Ví dụ node "nến H1 cắt lên trên MA20":
```json
{ "alias": "x20", "rule": { "kind": "ATOMIC", "evaluator": "PRICE_MA", "timeframe": "H1",
  "params": { "maType": "SMA", "period": 20, "mode": "CROSS_ABOVE", "crossMode": "CANDLE", "minDistanceAtr": 0.1 } } }
```

**Quy tắc chống nhìn trước của pivot:** một pivot high tại nến `p` chỉ được tính là đã xác nhận khi đã có thêm `pivotRight` nến đóng sau nó, tức là chỉ dùng được ở các nến có chỉ số `>= p + pivotRight`.

**Cách xác định vùng kháng cự:** gom các pivot nằm cách nhau không quá `zoneWidthAtr`. Vùng có số pivot `>= minTouches` thì hợp lệ. Nến được coi là "chạm" khi `high >= zoneBottom` và `close <= zoneTop` (chế độ WICK), hoặc khi `close` nằm trong vùng (chế độ CLOSE). Với SUPPORT thì làm đối xứng.

Mỗi evaluator khai báo trong code: tên, các khái niệm, **JSON Schema của params** (có min, max, step gợi ý), danh sách facts và hàm tính `warmupBars`. Catalog API được sinh tự động từ phần khai báo này.

### 8.5 Compile và kiểm tra
`RuleCompiler`: chuyển document thành cây `Rule`, có cache theo `code@version` cộng hash của overrides. Các bước kiểm tra:
1. Params đúng schema của evaluator và nằm trong khoảng hợp lệ.
2. Alias duy nhất trong toàn cây.
3. Không có vòng tham chiếu.
4. Khung của node phải lớn hơn hoặc bằng `triggerTimeframe`.
5. Mọi `fact` mà SL/TP tham chiếu phải tồn tại trong danh sách facts có thể sinh ra.
6. `side = SELL` thì mọi mã trong universe phải có `allowShort`.
7. `warmupBars` của cả cây nằm trong lượng dữ liệu hiện có.

Lỗi trả về theo profile chung `docs/api-contracts/v1-common-profile.yaml` (RFC 7807): `{ type, title, status, detail, instance, errorCode, correlationId, fieldErrors[] }`. Lỗi kiểm tra cây rule nằm trong `fieldErrors`, mỗi phần tử `{ field: <đường dẫn alias>, code, message, allowed? }`. Ví dụ: `{ "errorCode": "RULE_VALIDATION_FAILED", "fieldErrors": [ { "field": "rej.touch.lookbackBars", "code": "PARAM_OUT_OF_RANGE", "allowed": [50, 500] } ] }`. Mã lỗi mới được khai báo vào `BusinessErrorCode`. **[r2]**

### 8.6 Đường dẫn tham số (dùng cho search space)
- Tham số của rule: `<đường dẫn alias>.<param>`, ví dụ `rej.touch.lookbackBars`. Với node `REF`, giá trị dò được ghi vào `paramOverrides`, không tạo phiên bản rule mới.
- Tham số thoát lệnh: `sl.bufferAtr`, `sl.lookbackBars`, `sl.atrMult`, `tp.ratio`, `tp.lookbackBars`, `tp.atrMult`, `exit.maxBars`.
- Khoảng dò có hai dạng: `{min, max, step}` hoặc `{values: [...]}`. Khoảng dò phải nằm trong khoảng hợp lệ của tham số.
- **Tối đa 6 tham số dò trong một lần chạy** để giới hạn nguy cơ quá khớp. **[Đề xuất]**

## 9. Setup: vào lệnh và thoát lệnh

- **Vào lệnh:** `NEXT_OPEN`, tức giá mở cửa của nến kế tiếp trên khung kích hoạt. **[Đề xuất]**
- **SL** (một trong ba loại):
  - `SWING`: đỉnh cao nhất (với SELL) hoặc đáy thấp nhất (với BUY) của `lookbackBars` (2–50) nến gần nhất, tính cả nến tín hiệu, cộng thêm `bufferAtr` (0–1).
  - `FACT`: giá trị của một fact, cộng thêm `bufferAtr`.
  - `ATR`: giá vào ± `atrMult` (0.5–5) × ATR.
- **TP** (một trong ba loại):
  - `RR`: `ratio` (1–5) × khoảng cách tới SL.
  - `SWING`: đáy thấp nhất (với SELL) hoặc đỉnh cao nhất (với BUY) của `lookbackBars` (10–300) nến gần nhất.
  - `ATR`: `atrMult` × ATR.
- **Thoát theo thời gian:** `maxBars` (4–500) nến của khung kích hoạt. Quá số nến này thì đóng lệnh ở giá đóng cửa.
- **Rào chắn:** khoảng cách SL tính theo ATR phải nằm trong `[minSlAtr, maxSlAtr]`; TP phải nằm đúng phía. Không đạt thì tín hiệu bị loại, ghi lý do `REJECTED_GUARD` vào log và chỉ số (không lưu thành signal).
- Mức SL và TP tính tại thời điểm tín hiệu, dựa trên `refPrice` là giá đóng của nến tín hiệu. Khi vào lệnh ở `NEXT_OPEN`, **giữ nguyên mức giá SL và TP đã tính**, R được tính lại theo giá vào thực tế. Nếu nến kế tiếp mở cửa đã vượt qua SL hoặc TP thì bỏ lệnh và ghi `INVALIDATED`. **[Đề xuất]**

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
- `PATCH /v1/admin/instruments/{id}` với body `{ "active": true|false, "feeBps"?, "slippageBps"?, "tags"? }`
  - Chuyển `false` sang `true`: nếu chưa tải lịch sử thì `syncState.status = NEW`.
  - Chuyển `true` sang `false`: dừng tải, giữ dữ liệu.
- `POST /v1/admin/instruments/{id}/resync?from=2024-01-01`: tải lại từ ngày chỉ định, ghi đè mà không tạo dữ liệu trùng.
- `POST /v1/admin/candles/import-csv`: nạp file CSV `time,open,high,low,close,volume` cho môi trường phát triển (`CsvCandleSource`).
- `GET /v1/instruments?source=&active=&status=&tag=`: danh sách coin kèm `syncState`, để xem tiến độ tải lịch sử. Role `TRADE_BOT_AI` đọc được.

### 10.3 API sync: `POST /trade-bot-mcrs/internal/v1/candles/sync` (role `TRADE_BOT_JOB` hoặc `TRADE_BOT_ADMIN`)
Job service **không gọi trực tiếp** API này mà gọi `tick` (mục 11.0). API này giữ lại để gọi tay và để test.

Request:
```json
{ "source": "BINANCE_UM", "instruments": null }
```
- `instruments` (tuỳ chọn): chỉ định một vài symbol. Bỏ trống thì lấy **tất cả coin `active` của nguồn đó**.
- ~~`shard`~~: bỏ ở r2. 100 coin chạy một request là đủ. Khi cần chia nhỏ thì tạo nhiều job config với `instruments` khác nhau.

Response (200):
```json
{ "asOf": "2026-12-02T15:00:12Z", "results": [
  { "instrument": "BINANCE_UM:BTCUSDT", "status": "OK", "inserted": 1, "gapsFilled": 0, "lastClosedOpenTime": "2026-12-02T14:45:00Z" },
  { "instrument": "BINANCE_UM:NEWUSDT", "status": "BACKFILLING", "progress": "40/87 tháng" },
  { "instrument": "BINANCE_UM:OLDUSDT", "status": "DELISTED" },
  { "instrument": "BINANCE_UM:XYZUSDT", "status": "ERROR", "error": "RATE_LIMITED" } ] }
```
Các trạng thái có thể trả về: `OK`, `BACKFILL_STARTED`, `BACKFILLING`, `DELISTED`, `ERROR`. Mọi thao tác ghi đều idempotent, nên job service retry thoải mái.

**Mã HTTP [r2]** (job-service coi mọi 2xx là thành công và không đọc body, nên lỗi nghiêm trọng phải lộ ra ở mã HTTP):
- **503 `DEPENDENCY_UNAVAILABLE`** (ProblemDetail, kèm body kết quả từng coin trong `detail`/extension) khi: Binance trả 418 hoặc 429; **hơn 20%** số coin `READY` sync lỗi (ngưỡng cấu hình `tradebot.sync.failRatioFor503 = 0.2`); hoặc không ghi được Mongo.
- **200** trong mọi trường hợp còn lại, kể cả có vài coin lỗi lẻ. Lỗi lẻ nằm trong `results` và được đếm vào metric `tradebot_instrument_sync_error{instrument}`.

### 10.4 Interface nguồn dữ liệu
```java
public interface CandleSource {
    String id();                                         // "BINANCE_UM", "CSV"
    List<RawCandle> fetchM15(String symbol, Instant fromInclusive, Instant toExclusive);  // chỉ nến đã đóng
}
```
Có hai cài đặt: `BinanceUmCandleSource` (dùng API và kho file) và `CsvCandleSource` (dùng khi phát triển). Muốn thêm sàn khác hoặc cổ phiếu thì thêm một cài đặt mới.

### 10.5 Làm mới exchangeInfo
- Mỗi lần gọi sync, nếu `exchangeInfo` đã cũ hơn 6 giờ thì tải lại (weight 1) và cache trong bộ nhớ. **[Đề xuất]**
- Coin có `status` khác `TRADING`, hoặc có `deliveryDate` đã qua, thì `syncState.status = DELISTED`. Tải nốt phần còn thiếu đến thời điểm gỡ rồi dừng hẳn.

### 10.6 Tải lịch sử (BackfillWorker, chạy nền)
Worker quét các coin `active` có `syncState.status ∈ {NEW, BACKFILLING}`, nhận việc bằng lease (giống hàng đợi backtest: `findOneAndUpdate`, lease 2 phút, gia hạn mỗi 30 giây). Mỗi coin đi qua ba pha:

1. **ARCHIVE_MONTHLY**
   - Liệt kê file bằng API liệt kê của S3: `GET https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?prefix=data/futures/um/monthly/klines/<SYMBOL>/15m/&delimiter=/`. Kết quả là XML, phân trang qua `marker`. Trang `data.binance.vision` chỉ là giao diện HTML gọi lại API này, nên không đọc trực tiếp từ đó.
   - Với từng tháng mà DB chưa đủ (đếm `n` của các bucket ngày): tải `https://data.binance.vision/<key>` gồm `<SYMBOL>-15m-YYYY-MM.zip` và `.zip.CHECKSUM`, kiểm SHA-256, giải nén, đọc CSV, rồi ghi bằng `bulkWrite` theo bucket ngày.
   - Checksum sai thì thử lại tối đa 3 lần, vẫn sai thì `ERROR` kèm tên file.
2. **ARCHIVE_DAILY**: làm tương tự với `data/futures/um/daily/klines/<SYMBOL>/15m/` cho các ngày thuộc tháng hiện tại mà file tháng chưa có. File của một ngày thường xuất hiện vào ngày hôm sau.
3. **API_TAIL**: dùng `/fapi/v1/klines` cho phần còn lại, từ nến cuối trong DB tới nến đã đóng gần nhất (thường 1–2 ngày). Mỗi lần gọi lấy 1000 nến.

Xong ba pha thì `status = READY` và cập nhật `lastClosedOpenTime`.

- **Đọc CSV:** chấp nhận file có dòng tiêu đề lẫn không có. Thứ tự cột: `open_time, open, high, low, close, volume, close_time, quote_volume, count, taker_buy_volume, taker_buy_quote_volume, ignore`. Nếu `open_time > 10^15` thì coi là micro giây và chia 1000. **[Đề xuất]**
- **Kiểm tra từng dòng:** `open_time` chia hết cho 15 phút; high ≥ max(open, close); low ≤ min(open, close); giá > 0. Dòng sai thì bỏ, ghi log, và đánh dấu ngày đó để tải lại qua API.
- **Số tải song song:** tối đa 4 file cùng lúc trên toàn hệ thống, tối đa 2 coin tải lịch sử cùng lúc. **[Đề xuất]**
- **Lỗi:** pha tải lịch sử lỗi liên tiếp 5 lần thì `status = ERROR` kèm `lastError`. Admin gọi `resync` để thử lại.

### 10.7 Tải tiếp khi job gọi (coin `READY`)
Chạy song song theo từng coin bằng virtual threads, dùng chung bộ giới hạn weight ở 10.9:
1. Gọi `/fapi/v1/klines?symbol=…&interval=15m&startTime=<lastClosedOpenTime + 15m>&limit=1000`. Bình thường chỉ có 1–2 nến, tốn weight 1.
2. **Chỉ nhận nến đã đóng:** bỏ mọi nến có `closeTime >= serverTime`. `serverTime` lấy từ `/fapi/v1/time` một lần cho mỗi request sync.
3. Ghi bằng upsert theo vị trí, cập nhật `n` và `rev` theo quy tắc idempotent ở 7.2, đặt `src`.
4. **Dò chỗ trống trong 3 ngày gần nhất:** ngày nào đã qua mà `n < 96` (trừ các vị trí trong `gapsConfirmed`) thì gọi API lấy lại ngày đó. Vẫn thiếu thì thêm vị trí vào `gapsConfirmed`.
5. Cập nhật `lastClosedOpenTime` và `SeriesCache`.

Coin đang `BACKFILLING` thì không tải tiếp, chỉ trả về tiến độ.

### 10.8 Chỗ nối giữa kho file và API **[Đề xuất]**
Mỗi bucket ngày được ghi theo vị trí, nên hai nguồn có ghi chồng lên nhau cũng không tạo trùng.
- Ngày đã có đủ 96 nến từ kho file thì API không ghi đè.
- Ngày đã tải từ API thì không tải lại từ kho file khi kho có, trừ khi admin gọi `resync`.

### 10.9 Giới hạn tốc độ gọi API
- Gọi Binance bằng **JDK `HttpClient`** tự viết (`BinanceUmRestClient`), không dùng SDK. Gỡ dependency `binance-derivatives-trading-usds-futures` khỏi pom của `trade-bot-mcrs`. Lý do: chỉ cần 3 endpoint công khai và cần đọc `X-MBX-USED-WEIGHT-1M` sau mỗi lời gọi. **[Đã chốt r2]**
- Mọi lời gọi `fapi` đi qua một **bộ giới hạn weight dùng chung** (token bucket), mặc định **1200 weight/phút**, khoảng một nửa giới hạn của Binance. **[Đề xuất]**
- Sau mỗi phản hồi, đọc header `X-MBX-USED-WEIGHT-1M`. Nếu vượt 80% giới hạn cấu hình thì tạm dừng tới đầu phút kế tiếp.
- **429**: dừng theo `Retry-After`. Coin đang tải trả `ERROR: RATE_LIMITED`.
- **418** (IP bị chặn): **dừng mọi lời gọi `fapi`** theo `Retry-After`, ghi log mức ERROR và tăng metric cảnh báo.
- Weight của `klines`: 1 nếu `limit < 100`, 2 nếu `< 500`, 5 nếu `≤ 1000`, 10 nếu `> 1000`. Vì vậy **luôn dùng `limit ≤ 1000`**.
- Lời gọi tới kho file nén không tính vào bộ giới hạn này.
- Lỗi mạng: thử lại 3 lần, chờ tăng dần (0.5 s, 1 s, 2 s). Toàn bộ request sync có timeout 60 giây. Coin nào chưa xong khi hết giờ thì trả `ERROR: TIMEOUT`, lần gọi sau tiếp tục.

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
| `tradebot-tick` | Cron `*/15 * * * *`, timezone `UTC` | `POST http://trade-bot-mcrs.<ns>.svc.cluster.local:31002/trade-bot-mcrs/internal/v1/pipeline/tick` body `{ "source": "BINANCE_UM", "setups": [...] }` |

Cấu hình job config:
- `auth: { type: "SECRET_REF", secretCode: "<secret Keycloak client-credentials của job-service>" }`.
- `target.timeoutMs: 90000`, `injectJobContext: true`.
- `retry: { maxAttempts: 3, backoff: EXPONENTIAL, initialDelayMs: 5000, retryOnStatus: [503] }`.

Lý do gộp: job-service quét lịch mỗi `JOB_SCHEDULER_PROCESS_EVERY` (30 giây), nên không đảm bảo được hai job lệch nhau 5 và 15 giây chạy đúng thứ tự. Gộp vào một request thì sync luôn xong trước scan. Job có thể chạy trễ tới ~30 giây sau mốc; điều này chấp nhận được vì vẫn nằm trong cùng nến M15.

Websocket thường đã ghi nến đóng trong khoảng 1 giây sau mốc, nên sync chủ yếu để tải bù. Nếu cả websocket lẫn sync đều chưa có nến mới khi tới bước quét, coin đó nhận `STALE_DATA` (xem 11).

### 10.13 Ước lượng
- Tải lịch sử 100 coin × trung bình khoảng 5 năm ≈ 6.000 file tháng, mỗi file khoảng 0.5–1 MB. Với 4 luồng, thường **dưới 30 phút**, gần như không tốn weight API.
- Tải tiếp mỗi 15 phút: khoảng 100 lời gọi weight 1, cộng một lần `time`, cộng `exchangeInfo` mỗi 6 giờ.
- Websocket không tốn weight REST. Ghi `candles_live` mỗi 5 giây: một `bulkWrite` khoảng 100 document.

### 10.14 Luồng realtime qua websocket **[Đã chốt]**
**Mục đích:** có nến M15 đang chạy để xem, và để dành cho job đặt lệnh sau này; đồng thời có nến đã đóng trong DB gần như ngay khi đóng. **Rule engine, quét tín hiệu, theo dõi kết quả tín hiệu và backtest không đọc nến đang chạy**, chỉ đọc `candles_m15`.

**Kết nối**
- Tradebot giữ kết nối tới `wss://fstream.binance.com/stream` và đăng ký stream `<symbol lowercase>@kline_15m` cho mọi coin `active` có `syncState.status ∈ {READY, BACKFILLING}`. Nhiều coin dùng chung một kết nối; vượt giới hạn stream mỗi kết nối của Binance thì tách thành nhiều kết nối. Giới hạn này đặt trong cấu hình, kiểm lại theo tài liệu Binance khi code.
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
- `GET /v1/instruments/{id}/live` (role `TRADE_BOT_AI`, `TRADE_BOT_ADMIN`): trả nến đang chạy kèm `stale: true` nếu `updatedAt` cũ hơn `staleAfter` (mặc định 15 giây).
- `GET /v1/instruments/live?ids=…`: lấy nhiều coin cùng lúc.

**Theo dõi**
- Metrics: số kết nối đang mở, số stream, số lần nối lại, độ trễ `now − eventTime`, số coin `stale`.
- Health: `/actuator/health` báo `DEGRADED` nếu websocket mất kết nối quá 60 giây.

## 11. Quét tín hiệu

### 11.0 API cho job: `POST /trade-bot-mcrs/internal/v1/pipeline/tick` (role `TRADE_BOT_JOB`) **[Đã chốt r2]**
Request:
```json
{ "source": "BINANCE_UM", "setups": ["SELL_RES_REJECT", "BUY_SUP_BOUNCE"] }
```
Luồng: (1) chạy sync như 10.3 và 10.7; (2) chạy scan như 11.1 cho các setup trong request; (3) chạy `SignalTracker` (bước 6) cho **mọi** signal chưa kết thúc.

Response (200): `{ "asOf", "jobRunId", "sync": {...như 10.3...}, "scan": {...như 11.1...}, "tracker": { "updated": 3 } }`.
- Mã HTTP: **503** theo đúng quy tắc của sync ở 10.3. Lỗi riêng của scan (từng cặp setup × mã) không làm request trả 503.
- Timeout cả request 90 giây (`sync` 60 giây + `scan` 30 giây).
- Đọc header `X-Job-Run-Id` và `X-Correlation-Id` (job-service gửi khi `injectJobContext = true`), ghi vào log MDC và vào `signals.createdByJobRun`.
- Job-service giữ nguyên `Idempotency-Key` giữa các lần retry trong cùng một run. Tradebot không cần cache theo key này, vì mọi bước đều idempotent (upsert theo vị trí, unique index của signal).

### 11.1 API scan: `POST /trade-bot-mcrs/internal/v1/signals/scan` (role `TRADE_BOT_JOB` hoặc `TRADE_BOT_ADMIN`)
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
7. Timeout cho cả request mặc định 30 giây.

**Chỗ chừa sẵn cho giai đoạn sau:** `POST /trade-bot-mcrs/internal/v1/orders/process-pending` để đặt lệnh và chuyển trạng thái sang `ENTERED`. Giai đoạn này chưa làm.

### Hiệu năng
`SeriesCache` giữ trong bộ nhớ, cho mỗi mã, đủ số nến M15 để phủ `max warmup` của mọi setup đã duyệt, kèm các khung đã dựng. Cache được cập nhật ngay khi đồng bộ xong. Nếu cache chưa có (ví dụ sau khi khởi động lại) thì đọc từ Mongo. Mục tiêu: quét 20 setup × 100 mã dưới 5 giây.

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
- `backtest_runs` đóng vai trò hàng đợi. Worker lấy job bằng `findOneAndUpdate({status: QUEUED} → RUNNING, lease.until = now + 2 phút)`, chạy được thì gia hạn lease 30 giây một lần. Lease hết hạn thì job được trả về `QUEUED`, tối đa 2 lần, sau đó chuyển `FAILED`.
- Số job chạy cùng lúc: `tradebot.backtest.workerSlots`, mặc định 2. Mỗi job dùng một ForkJoinPool giới hạn ở `cores − 2`, chừa CPU cho phần quét.
- Ngân sách mỗi experiment: tối đa 200 lần chạy (QUICK và WALK_FORWARD đều tính 1), tối đa 4 job đang chờ hoặc đang chạy. Vượt ngân sách thì trả `429 BUDGET_EXCEEDED`. Admin có thể nâng ngân sách. **[Đề xuất]**
- Hỗ trợ huỷ job. Timeout mặc định 60 phút.
- **Cách tổ chức tính toán [r2]:**
  1. **Pha theo mã:** xử lý từng mã. Nạp M15 vào mảng `double[]` (cột o/h/l/c/v), dựng khung lớn, tính và cache indicator theo khoá `(chỉ báo, tham số)`. Đánh giá **mọi bộ ứng viên** trên mọi cửa sổ, giữ lại **danh sách lệnh gọn** cho từng `(ứng viên, mã)`: thời điểm vào/ra, giá vào/ra, SL, R, cùng chuỗi giá đóng cửa của nến kích hoạt trong lúc giữ lệnh (để mark-to-market). Xử lý xong mã nào thì giải phóng dữ liệu nến của mã đó.
  2. **Pha tài khoản chung:** với **từng ứng viên** trong từng cửa sổ huấn luyện, ghép danh sách lệnh của mọi mã theo thời gian, áp giới hạn `maxConcurrentPositions` và rủi ro 1% vốn, tính Calmar. Các ứng viên độc lập nên chạy song song trên ForkJoinPool. Chọn ứng viên có Calmar tài khoản chung cao nhất (12.4).
  3. Ước lượng pha 2 (**giả định, cần đo khi code**): 200 ứng viên × khoảng 6 cửa sổ = 1.200 lần giả lập; mỗi lần vài nghìn lệnh và vài chục nghìn mốc nến H1, khoảng 10–50 ms, tổng **dưới 1 phút trên 8 nhân**. Bộ nhớ cho danh sách lệnh gọn: 200 × 100 mã × ~100 lệnh ≈ 2 triệu bản ghi, khoảng vài trăm MB, nên mỗi run cần `-Xmx` ≥ 2 GB. Nếu đo thấy vượt thì giảm `maxCandidates` hoặc ghi danh sách lệnh tạm ra đĩa.
- Ước lượng với khung kích hoạt H1, 5 năm, 100 mã, 200 bộ ứng viên, 6 cửa sổ: khoảng 2 tỷ lượt đánh giá nến, tức vài phút trên máy 8 nhân. Với khung kích hoạt M15 thì lâu hơn khoảng 4 lần. Vì vậy **AI nên dò trên một nhóm khoảng 20 mã, rồi chạy kiểm chứng cuối trên toàn bộ universe**. Điều kiện duyệt bắt buộc lần chạy phải phủ đủ universe của setup (xem 13.3).
- **Tính tất định:** cùng `setup@version`, search space, seed, `engineVersion` và `dataFingerprint` thì phải ra cùng kết quả.

## 13. API cho AI (role `TRADE_BOT_AI`)

Tất cả nằm dưới `/trade-bot-mcrs/v1`, xác thực bằng `Authorization: Bearer <JWT Keycloak>` (mục 14). Tài liệu OpenAPI tại `/trade-bot-mcrs/v3/api-docs` và Swagger UI. Lỗi theo profile ProblemDetail ở 8.5. Phân trang theo quy ước core-lib (bắt đầu từ trang 1).

### 13.1 Catalog (để AI biết hệ thống có những gì)
- `GET /catalog/rule-types`: danh sách evaluator, khái niệm, JSON Schema params (có khoảng hợp lệ và bước gợi ý), facts.
- `GET /catalog/concepts`: các khái niệm và evaluator, rule đang `ACTIVE` thuộc mỗi khái niệm. AI dùng endpoint này để ánh xạ "kháng cự" sang `resistance`.
- `GET /catalog/exit-types`: các loại SL/TP/thoát lệnh kèm tham số.
- `GET /catalog/criteria-defaults`: ngưỡng ổn định mặc định và cấu hình walk-forward mặc định.
- `GET /instruments?assetClass=&active=&tag=`

### 13.2 Rule và setup
- `GET /rules?concept=&status=&q=` và `GET /rules/{code}/versions/{v}`
- `POST /rules`: tạo rule nháp. Phiên bản tăng tự động. `status = DRAFT`.
- `POST /rules/validate`: chỉ kiểm tra, không lưu.
- `POST /rules/{code}/versions/{v}/activate`: đưa rule vào thư viện dùng chung. Chỉ cần role `TRADE_BOT_AI`, vì rule không tự phát tín hiệu.
- `GET /setups?status=` và `GET /setups/{code}/versions/{v}`
- `POST /setups`: tạo setup nháp. `POST /setups/validate`: chỉ kiểm tra.
- `GET /setups/{code}/live-vs-backtest`: so sánh kết quả của các tín hiệu thật (outcome) với kết quả ngoài mẫu của lần chạy đã dùng để duyệt.

### 13.3 Duyệt và tắt setup **[Đã chốt: AI duyệt khi chủ dự án bảo, có rào chắn]**
`POST /setups/{code}/versions/{v}/approve` với body `{ "runId": "run_...", "reason": "Chủ dự án yêu cầu duyệt sau khi xem báo cáo" }`

Server từ chối nếu vi phạm bất kỳ điều kiện nào sau:
- `reason` trống.
- Run không phải `WALK_FORWARD` hoặc chưa `DONE`.
- Run không thuộc đúng `code@version` này.
- `verdict.pass = false`.
- Run không phủ toàn bộ `universe` của setup.
- Run cũ hơn 30 ngày. **[Đề xuất]**

Khi duyệt thành công, server **tạo phiên bản setup mới** với `liveParams` đã điền vào (overrides), đặt `status = APPROVED`, chuyển phiên bản `APPROVED` cũ (nếu có) sang `DISABLED`, và ghi `audit_log`.

**Vòng đời phiên bản [r2]:**
- Ví dụ duyệt `SELL_RES_REJECT@4` bằng `run_X` thì sinh ra `@5` (APPROVED) với `origin.fromVersion = 4` và `approval.runId = run_X`. Run `run_X` vẫn thuộc `@4`.
- `GET /setups/{code}/live-vs-backtest` lấy các signal của phiên bản đang/đã APPROVED và so với kết quả ngoài mẫu của `approval.runId`.
- Phiên bản đã tạo là **bất biến**. Muốn thử tiếp thì tạo phiên bản nháp mới (`@6`); việc này không ảnh hưởng `@5` đang chạy thật cho tới khi `@6` được duyệt.

`POST /setups/{code}/disable` với body `{ reason }`.

Admin có `POST .../approve?force=true` để bỏ qua rào chắn. Lần duyệt kiểu này vẫn ghi `audit_log`.

### 13.4 Experiment và backtest
- `POST /experiments` với body `{ title, intent, criteria?, walkForward?, search?, budget? }`
- `GET /experiments/{id}` và `POST /experiments/{id}/notes`
- `POST /experiments/{id}/runs` với body `{ setup: {code, version}, mode, searchSpace?, universe?, period?, seed? }`, trả `202 { runId }`
- `GET /runs/{id}`: trạng thái, tiến độ, kết quả tóm tắt.
- `DELETE /runs/{id}`: huỷ job.
- `GET /experiments/{id}/leaderboard?verdict=PASS|FAIL&sort=calmar|cagr|maxDd|profitablePct&limit=`: bảng xếp hạng các lần chạy. Mỗi dòng kèm danh sách check không đạt, để AI biết **vì sao chưa tốt**.
- `GET /runs/{a}/compare/{b}`: so sánh chỉ số và tham số của hai lần chạy, cạnh nhau.

### 13.5 Lịch sử lệnh và phân tích lệnh thua
- `GET /runs/{id}/trades?instrument=&exitReason=&window=&year=&minR=&maxR=&page=&size=` (size tối đa 500)
- `GET /runs/{id}/loss-analysis?dims=exitReason,htfTrend,volRegime,slAtrBucket,hourUtc,dow,instrument,year,mfeBeforeLoss,barsHeldBucket`

  Với mỗi giá trị của mỗi chiều, trả về: số lệnh, tỷ lệ thắng, trung bình R, tổng R, phần trăm trong tổng số lệnh thua. Kèm danh sách **"phát hiện nổi bật"** do server tính: những nhóm có trung bình R thấp hơn trung bình chung từ 0.3R trở lên và có ít nhất 20 lệnh.

  Các chiều bối cảnh luôn được tính, **kể cả khi setup không dùng chúng**: `htfTrend` (giá so với EMA200 trên D1), `volRegime` (phân vị ATR(14)/giá trong 1 năm: LOW < 33%, MID, HIGH > 66%), `slAtr`, `mfeBeforeLoss` (lệnh thua mà trước đó từng đạt ≥ 0.5R hoặc ≥ 1R).

### 13.6 Báo cáo
- `POST /runs/{id}/report` và `POST /experiments/{id}/report`: tạo báo cáo, trả `{ reportId }`.
- `GET /reports/{id}.json` và `GET /reports/{id}.html`

  Bản HTML là một file tự chứa, biểu đồ vẽ bằng SVG ngay trên server, gồm: tóm tắt và kết luận đạt hay không, đường vốn và thụt vốn, bảng theo từng mã, bảng theo từng năm, bảng theo từng cửa sổ (tham số được chọn và kết quả đoạn kiểm tra), độ ổn định tham số, phân tích lệnh thua. Báo cáo của experiment liệt kê ý tưởng gốc, các phương án đã thử, bảng xếp hạng và ghi chú của AI.
- Báo cáo được lưu trong collection `reports` và giữ vĩnh viễn.

### 13.7 Tín hiệu
- `GET /signals?setup=&instrument=&status=&from=&to=`
- `GET /signals/{id}`

## 14. Xác thực và quyền **[Đã chốt r2: Keycloak]**

Dùng Keycloak JWT qua cơ chế có sẵn của core-lib, kiểm tra quyền bằng `@PreAuthorize`. Không có API key.

| Role | Ai giữ | Được phép |
|---|---|---|
| `TRADE_BOT_JOB` | Client Keycloak của job-service (client-credentials) | `/internal/v1/pipeline/tick`, `/internal/v1/candles/sync`, `/internal/v1/signals/scan` |
| `TRADE_BOT_AI` | **Client Keycloak riêng cho AI** (ví dụ `trade-bot-ai`, client-credentials) | Catalog; đọc mọi thứ (kể cả danh sách instrument và tiến độ đồng bộ); tạo rule và setup nháp; kích hoạt rule; experiment, run, báo cáo; duyệt setup có rào chắn; tắt setup |
| `TRADE_BOT_ADMIN` | Người dùng quản trị (đã có `UserRole.HAS_TRADE_BOT_ADMIN`) | Toàn bộ quyền: thêm/bật/tắt/resync instrument, nạp CSV, ghi đè ngân sách, duyệt `force`, gọi tay các API `/internal` |

- Phía job-service: tạo một secret loại `KEYCLOAK_CLIENT_CREDENTIALS` trong module `secrets` (được mã hoá AES-GCM), job config trỏ tới bằng `auth: { type: "SECRET_REF", secretCode }`.
- Phía AI: client secret của `trade-bot-ai` do môi trường chạy AI giữ, AI tự lấy token và làm mới khi hết hạn.
- Mọi request ghi lại `actor` (claim `azp` cho client, `preferred_username` cho người dùng) vào log và `audit_log`.
- Phải tạo trên Keycloak trước khi triển khai: hai client (`job-service` nếu chưa có, `trade-bot-ai`) và ba role.

## 15. Kiểm thử

- **Test chống nhìn trước (bắt buộc):** với mỗi evaluator và một cây setup mẫu, đánh giá tại nến `i` trên toàn bộ chuỗi phải cho kết quả giống hệt khi đánh giá trên chuỗi bị cắt tại `T(i)`. Chạy với mọi `i` trên dữ liệu thật và dữ liệu ngẫu nhiên.
- **Test dựng khung:** H1/H4/D1 dựng từ M15 khớp với dữ liệu chuẩn đã tính tay; nến thiếu M15 phải bị đánh dấu `incomplete`.
- Unit test cho từng evaluator với chuỗi nến dựng tay, kiểm tra cả các trường hợp biên.
- **Simulator:** nến chạm cả SL lẫn TP thì ra SL; nến mở gap; thoát theo thời gian; phí và trượt giá.
- **Tính tất định:** chạy cùng một walk-forward hai lần phải ra kết quả giống nhau byte-for-byte.
- **Quét và backtest đồng nhất:** phát lại dữ liệu lịch sử từng nến một qua luồng quét, tín hiệu thu được phải trùng với tín hiệu backtest QUICK.
- **Idempotency:** gọi sync, scan và tick hai lần liên tiếp thì không sinh dữ liệu trùng; ghi lặp cùng một nến không đổi `n` và `rev`.
- **Mã HTTP của tick:** 418/429 từ Binance, hoặc hơn 20% coin lỗi, thì trả 503; vài coin lỗi lẻ thì trả 200. **[r2]**
- **SignalTracker:** signal của setup đã `DISABLED` vẫn được cập nhật `outcome` tới khi kết thúc. **[r2]**
- **Quyền:** mỗi endpoint từ chối token thiếu role tương ứng. **[r2]**
- **Unit test Service** (`*ServiceTest`, Mockito) theo `be-note.md`, chạy `mvn test` phải pass 100%.
- **Đồng bộ Binance** (giả lập API và kho file bằng WireMock, có sẵn zip mẫu):
  - CSV có và không có dòng tiêu đề; checksum sai; thời gian tính bằng micro giây.
  - API trả nến cuối có `closeTime` ở tương lai thì nến đó không được ghi.
  - Chạy backfill và sync hai lần liên tiếp thì DB giống hệt nhau.
  - Thiếu nến thì tải bù qua API. API cũng không có thì ghi `gapsConfirmed`, lần sau không gọi lại.
  - 429 và 418 thì toàn bộ lời gọi dừng đúng `Retry-After`.
  - Coin không có trong exchangeInfo nhưng có trong kho thì vẫn nhận được. Coin chuyển `SETTLING` thì thành `DELISTED`.
  - Một test gọi Binance thật cho 1 coin trong 1 ngày, tắt mặc định.
- **Websocket** (giả lập server websocket trong test):
  - Message nến đang chạy chỉ ghi vào `candles_live`, không bao giờ vào `candles_m15`.
  - Message `x = true` ghi đúng vị trí trong `candles_m15`; nhận lặp lại không tạo trùng.
  - Message đến sai thứ tự (`E` cũ hơn) thì bị bỏ qua.
  - Rớt kết nối thì tự nối lại; nối lại trước mốc 24 giờ không làm mất message.
  - Bật hoặc tắt `active` thì stream tương ứng được đăng ký hoặc huỷ.
- Integration test bằng Testcontainers MongoDB 7.

## 16. Vận hành

- Log JSON có `requestId`, `runId`, `setup`, `instrument`.
- Metrics websocket: xem 10.14.
- Metrics qua Micrometer/Prometheus: thời gian sync và scan, weight Binance đã dùng, số lần 429/418, số coin theo từng `syncState.status`, tiến độ backfill, số tín hiệu, `STALE_DATA`, độ dài hàng đợi backtest, thời gian mỗi lần chạy, số lần duyệt.
- `/actuator/health` có kiểm tra Mongo và trạng thái worker.
- Cấu hình qua `application.yml` và biến môi trường. Triển khai qua `Jenkinsfile` + `cicd/k8s/*` có sẵn của `trade-bot-mcrs` (port 31002, context-path `/trade-bot-mcrs`, **`replicas: 1`**, cấu hình graceful shutdown để nhả lease websocket). Không dùng Docker Compose. **[r2]**
- Mongo database: `${MONGODB_DB:trade-bot-mcrs}` như hiện có.

```yaml
tradebot:
  binance:
    restBaseUrl: https://fapi.binance.com
    archiveBaseUrl: https://data.binance.vision
    archiveListUrl: https://s3-ap-northeast-1.amazonaws.com/data.binance.vision
    weightPerMinute: 1200
    ws:
      enabled: true
      url: wss://fstream.binance.com/stream
      maxStreamsPerConnection: 200
      flushInterval: 5s
      staleAfter: 15s
      reconnectBeforeHours: 23
    exchangeInfoTtl: 6h
    archive: { maxConcurrentDownloads: 4, maxConcurrentInstruments: 2 }
  sync:
    requestTimeout: 60s
    gapRepairDays: 3
    failRatioFor503: 0.2
  tick:
    requestTimeout: 90s
  scan:
    staleGrace: 3m
    requestTimeout: 30s
  backtest:
    workerSlots: 2
    runTimeout: 60m
```

## 17. Gợi ý cấu trúc code

**[r2]** Theo layout hiện có của `trade-bot-mcrs`: mỗi module có `api/(request, response)`, `application/` (tách `XxxCommandService`, `XxxQueryService`, đều `extends BaseService`), `infrastructure/persistence/` (Storage `@Component extends BaseService` + Repository + Document). Request/response là Java record. Logic thuần (rule engine, simulator, indicator) đặt trong `domain/` của module, không phụ thuộc Spring để dễ test.

```
com.lamld.tradebotmcrs
 ├─ common/                     (đã có) util, + BinanceErrorCode trong BusinessErrorCode
 ├─ modules/
 │   ├─ tradingconfig/          (đã có, giữ nguyên)
 │   ├─ secret/                 (đã có, giữ nguyên)
 │   ├─ marketdata/
 │   │   ├─ api/                InstrumentAdminController, InstrumentController, CandleInternalController
 │   │   ├─ application/        InstrumentCommandService, InstrumentQueryService, CandleSyncService,
 │   │   │                      BackfillWorker, GapRepairService, LiveCandleService
 │   │   ├─ domain/             Timeframe, Resampler, SeriesCache, DataValidator, CandleSource
 │   │   └─ infrastructure/
 │   │       ├─ persistence/    InstrumentStorage, CandleM15Storage, CandleLiveStorage, LockStorage
 │   │       └─ binance/        BinanceUmRestClient (JDK HttpClient), BinanceWeightLimiter, BinanceArchiveClient,
 │   │                          ArchiveCsvParser, ExchangeInfoCache, BinanceUmCandleSource, CsvCandleSource,
 │   │                          BinanceKlineStream (websocket), LiveCandleBuffer, LiveCandleFlusher
 │   ├─ rule/
 │   │   ├─ api/                RuleController, CatalogController
 │   │   ├─ application/        RuleCommandService, RuleQueryService, CatalogQueryService
 │   │   ├─ domain/             core (Rule, RuleResult, Facts, EvalContext, MultiSeries),
 │   │   │                      atomic (PivotLevelTouch, CandleEngulfing, CandlePinBar, RsiThreshold, PriceMa, MaMa, MaSlope),
 │   │   │                      composite (GroupRule, NotRule, SequenceRule),
 │   │   │                      compile (RuleCompiler, RuleValidator, ParamPath, EvaluatorRegistry),
 │   │   │                      indicator (Atr, Rsi, Sma, Ema, PivotDetector, LevelZoneBuilder, IndicatorCache)
 │   │   └─ infrastructure/persistence/  RuleStorage
 │   ├─ setup/                  SetupController; SetupCommandService, SetupQueryService, ApprovalService;
 │   │                          domain/ExitPlanner; SetupStorage, AuditLogStorage
 │   ├─ signal/                 PipelineInternalController (tick), SignalInternalController (scan), SignalController;
 │   │                          SignalScanService, SignalTrackerService, PipelineTickService;
 │   │                          SignalStorage, ScanCursorStorage
 │   ├─ backtest/               ExperimentController, RunController; ExperimentCommandService, RunCommandService,
 │   │                          RunQueryService, BacktestWorker; domain (Simulator, PortfolioSimulator, Metrics,
 │   │                          WalkForwardRunner, RandomSearch, Verdict); ExperimentStorage, RunStorage, TradeStorage
 │   ├─ analysis/               AnalysisController; LossAnalysisQueryService, LeaderboardQueryService, ComparatorQueryService
 │   └─ report/                 ReportController; ReportCommandService, ReportQueryService; HtmlRenderer (Thymeleaf + SVG); ReportStorage
```
Thư viện gợi ý: Spring Web, Spring Data MongoDB, springdoc-openapi (đều đã có qua core-lib), networknt json-schema-validator, Thymeleaf, Micrometer, Testcontainers, WireMock. **Tự viết indicator**, không dùng ta4j, để kiểm soát hiệu năng và quy tắc chống nhìn trước. **Gọi Binance bằng JDK `HttpClient`** (10.9).

## 18. Để người code tự quyết
- Chi tiết thuật toán gom pivot thành vùng, miễn đúng định nghĩa ở 8.4 và qua được test chống nhìn trước.
- Cấu trúc nội bộ của cache và kiểu mảng dữ liệu.
- Giao diện và bố cục của báo cáo HTML, miễn có đủ các phần ở 13.6.
- Tên DTO, cách chia controller.

## 19. Tóm tắt quyết định

**Chủ dự án đã chốt:** dữ liệu từ Binance USDT-M Futures; thêm luồng realtime qua websocket, rule engine không đọc nến đang chạy; bảng cấu hình coin với cờ `active`; lịch sử lấy từ kho file nén, phần gần đây lấy từ API; đa khung; bộ rule gốc tối thiểu; AI duyệt khi được bảo, có rào chắn; ngưỡng ổn định mức vừa phải; walk-forward; khoảng 100 mã, M15; coin trước; dựng khung lớn từ M15; tính cả theo từng mã lẫn tài khoản chung; Calmar làm thước đo; cửa sổ 24/6/6 lăn; dò ngẫu nhiên tối đa 200 bộ; 1 SL + 1 TP + thoát theo thời gian; Java 21 + Spring Boot 3.5 + Maven, triển khai Jenkins + K8s; lưu kết quả vĩnh viễn; một API `tick` cho job (r2); Keycloak, role JOB/AI/ADMIN, AI dùng client riêng (r2); đường dẫn `/v1` và `/internal/v1`, lỗi ProblemDetail, layout module của `trade-bot-mcrs` (r2); gọi Binance bằng JDK HttpClient (r2); tick trả 503 khi Binance chặn hoặc > 20% coin lỗi (r2); chọn tham số theo Calmar tài khoản chung cho mọi ứng viên (r2); chỉ REST, không MCP; lưu tín hiệu với trạng thái `PENDING_ENTRY`, chưa đặt lệnh.

**Người thiết kế tự quyết (cần chủ dự án rà lại):**
1. Coin là hợp đồng vĩnh cửu USDT-M, được bán khống, phí 0.05%, bỏ qua funding.
2. Nến M15 lưu theo bucket mỗi ngày, thay vì time-series collection.
3. Vào lệnh ở `NEXT_OPEN`; nến chạm cả SL lẫn TP thì tính SL; giữ nguyên mức SL/TP và hủy lệnh nếu nến mở gap qua SL hoặc TP.
4. `withinBars` của `SEQUENCE` tính theo nến của khung kích hoạt.
5. Tối đa 6 tham số dò mỗi lần chạy.
6. Tài khoản chung tối đa 10 lệnh mở cùng lúc, rủi ro 1% vốn hiện tại.
7. Độ ổn định tham số chỉ để cảnh báo, không chặn duyệt.
8. Lần chạy dùng để duyệt không được cũ quá 30 ngày và phải phủ đủ universe của setup.
9. Lấy lịch sử dài thì chạy nền (`BACKFILL_STARTED`). Chỉ quét nến kích hoạt mới nhất, không quét bù.
10. Ngân sách mỗi experiment: 200 lần chạy, tối đa 4 job đồng thời; toàn hệ thống mặc định 2 worker.
11. Chỉ lưu lệnh ngoài mẫu của bộ tham số được chọn; bộ ứng viên chỉ lưu chỉ số tổng hợp.
12. Mã có lịch sử ngắn chỉ tham gia các cửa sổ walk-forward mà nó có đủ dữ liệu.
13. `source = BINANCE_UM`, `_id = BINANCE_UM:<symbol>`; thông tin coin tự lấy từ exchangeInfo, làm mới mỗi 6 giờ.
14. Body API sync chỉ cần `source`; `instruments` tuỳ chọn; bỏ `shard` (r2).
15. Tải lịch sử từ ngày niêm yết; tắt `active` thì giữ dữ liệu; coin bị gỡ chuyển sang `DELISTED`.
16. Lưu thêm `qv` (quote volume), `src`, `gapsConfirmed`.
17. Giới hạn 1200 weight/phút, luôn dùng `limit ≤ 1000`; gặp 418 thì dừng toàn bộ lời gọi Binance.
18. Kho file: 4 file và 2 coin song song. Dữ liệu từ kho không bị API ghi đè, trừ khi gọi `resync`.
19. Đọc được thời gian dạng micro giây; dùng giá giao dịch cuối, không dùng mark price.
20. Nến khung lớn được dựng dù thiếu tối đa `floor(số M15/16)` nến nằm trong `gapsConfirmed`: H1 = 0, H4 = 1, D1 = 6 (r2).
21. ~~Lịch job lệch 5/15 giây~~ → một job `tick` mỗi 15 phút (r2).
22. Websocket: ghi `candles_live` mỗi 5 giây, gắn cờ `stale` sau 15 giây không cập nhật; ghi nến vừa đóng ngay vào `candles_m15`; chủ động nối lại trước mốc 24 giờ; một tiến trình giữ kết nối bằng khoá lease.
23. Sync REST mỗi 15 phút vẫn giữ làm lưới an toàn bên cạnh websocket.

## 20. Thay đổi ở bản r2 (2026-12-02)

| # | Thay đổi | Mục |
|---|---|---|
| 1 | Bỏ `services/quant-backtest`; tradebot hiện thực trong `trade-bot-mcrs` | đầu tài liệu |
| 2 | Bỏ API key; dùng Keycloak JWT, role `TRADE_BOT_JOB/AI/ADMIN`; AI có client Keycloak riêng | 3, 7.10, 14 |
| 3 | Đường dẫn `/trade-bot-mcrs/v1/...` và `/trade-bot-mcrs/internal/v1/...`, không dùng `/api/v1` | 10, 11, 13 |
| 4 | Lỗi theo `v1-common-profile.yaml`, lỗi kiểm tra cây rule nằm trong `fieldErrors` | 8.5 |
| 5 | Layout code theo `modules/*` của `trade-bot-mcrs` và `be-note.md`; triển khai K8s `replicas: 1` | 3, 16, 17 |
| 6 | Gọi Binance bằng JDK `HttpClient`, gỡ SDK khỏi pom | 10.9 |
| 7 | Gộp sync + scan thành `POST /internal/v1/pipeline/tick`; cấu hình job config, retry chỉ với 503 | 10.12, 11.0 |
| 8 | Quy ước 503 khi Binance chặn, Mongo lỗi hoặc > 20% coin lỗi | 10.3 |
| 9 | Đọc `X-Job-Run-Id`/`X-Correlation-Id`; bỏ `shard` | 10.3, 11.0 |
| 10 | `n` idempotent; thêm `rev`; `dataFingerprint` gồm `rev`; đổi `lastClosedM15` → `lastClosedOpenTime` | 7.2, 7.7, 10.7 |
| 11 | Một quy tắc nến thiếu cho mọi khung; trigger M15 rơi vào chỗ thiếu thì `DATA_GAP` | 10.11 |
| 12 | `SignalTracker` chạy cho mọi signal chưa kết thúc; `scan_cursors` + `NO_NEW_BAR`; ghi rõ ý nghĩa `PENDING_ENTRY` | 7.5, 11.1 |
| 13 | Vòng đời phiên bản khi duyệt setup | 13.3 |
| 14 | Pha tài khoản chung chạy cho mọi ứng viên, kèm ước lượng (giả định) | 12.6 |
| 15 | Giá lưu dạng `double[]` | 12.6 |
| 16 | Mẫu số `profitableInstrumentsPct` | 12.5 |
| 17 | Tách `MA_RELATION` thành `PRICE_MA`, `MA_MA`, `MA_SLOPE` | 8.4 |
| 18 | Chuyển giao lease websocket | 10.14 |
| 19 | Ghi rõ phí là giả định của backtest | 3 |

**Việc phải làm ngoài tradebot trước khi triển khai:**
- Keycloak: tạo client `trade-bot-ai` và ba role; gán `TRADE_BOT_JOB` cho client của job-service.
- Job-service: tạo secret `KEYCLOAK_CLIENT_CREDENTIALS` và job config `tradebot-tick` theo 10.12.
- Core-lib: nếu chưa trả ProblemDetail theo `v1-common-profile.yaml` thì phải nâng cấp trước (phụ thuộc chặn).
