# Tradebot E2E — Dữ liệu test

## Dữ liệu và danh tính dùng chung

### Coin và nến nền

Ba instrument chuẩn là `BINANCE_UM:BTCUSDT`, `BINANCE_UM:ETHUSDT` và `BINANCE_UM:SOLUSDT`. Bộ seed nền có một ngày M15 UTC đầy đủ (96 slot) vào `2026-12-02`; fixture nghiệp vụ của từng nhóm có thể thay trạng thái/nến trong database E2E riêng. Không dùng dữ liệu nền này để khẳng định giá thật Binance.

| Tên fixture | Instrument | Trạng thái nền | Khoảng nến |
|---|---|---|---|
| `BASE-BTC` | `BINANCE_UM:BTCUSDT` | `READY`, active | `2026-12-02T00:00Z`–`23:45Z`, 96 nến M15 |
| `BASE-ETH` | `BINANCE_UM:ETHUSDT` | `READY`, active | `2026-12-02T00:00Z`–`23:45Z`, 96 nến M15 |
| `BASE-SOL` | `BINANCE_UM:SOLUSDT` | `READY`, active | `2026-12-02T00:00Z`–`23:45Z`, 96 nến M15 |

Seed trong database tradebot E2E riêng. Script tạo giá giả tăng đều để mọi OHLC hợp lệ; các case cần gap, nến đang chạy, archive hoặc khung thời gian dài phải dùng fixture riêng bên dưới.

```powershell
$dbName = if ($env:MD_MONGODB_DB) { $env:MD_MONGODB_DB } elseif ($env:TRADEBOT_E2E_DB) { $env:TRADEBOT_E2E_DB } else { 'trade-bot-mcrs-e2e' }
$mongoUri = if ($env:MD_MONGODB_URI) { $env:MD_MONGODB_URI } else { 'mongodb://127.0.0.1:27017' }
if ($dbName -notlike 'trade-bot-mcrs-e2e*') { throw "Refusing seed for non-E2E database: $dbName" }
$seedJs = @'
const d = db.getSiblingDB("__DB__");
const day = "2026-12-02";
const dayStart = Date.parse(`${day}T00:00:00Z`);
const instruments = ["BTCUSDT", "ETHUSDT", "SOLUSDT"];
for (const symbol of instruments) {
  const id = `BINANCE_UM:${symbol}`;
  const exchange = {
    status: "TRADING", onboardDate: new Date("2020-01-01T00:00:00Z"),
    deliveryDate: null, tickSize: 0.01, stepSize: 0.001, refreshedAt: new Date()
  };
  d.instruments.replaceOne({ _id: id }, {
    _id: id, source: "BINANCE_UM", symbol, assetClass: "CRYPTO", contract: "PERP_USDT",
    active: true, exchange, feeBps: 5, slippageBps: 2, allowShort: true,
    syncState: {
      status: "READY", historyStart: new Date(dayStart),
      lastClosedOpenTime: new Date(dayStart + 95 * 900000),
      backfill: { monthsTotal: 1, monthsDone: 1, phase: "API_TAIL", lease: null, attempts: 0 },
      lastSyncAt: new Date(), lastError: null
    }, tags: ["e2e"]
  }, { upsert: true });
  const arrays = { o: [], h: [], l: [], c: [], v: [], qv: [] };
  for (let k = 0; k < 96; k++) {
    const open = 100 + k;
    arrays.o.push(open); arrays.h.push(open + 2); arrays.l.push(open - 1);
    arrays.c.push(open + 1); arrays.v.push(10); arrays.qv.push(1000);
  }
  d.candles_m15.replaceOne({ _id: `${id}|${day}` }, {
    _id: `${id}|${day}`, i: id, d: day,
    ...arrays, n: 96, rev: 0, src: "IMPORT", gapsConfirmed: [], version: 1
  }, { upsert: true });
}
'@.Replace('__DB__', $dbName)
mongosh $mongoUri --eval $seedJs
```

### User test và token

Chỉ lưu username/password trong môi trường cục bộ của runner. Gán user test vào Keycloak groups trước khi chạy. Hướng dẫn token và claim nằm ở [01-local-environment.md](01-local-environment.md).

| Biến username | Vai trò test | Group Keycloak |
|---|---|---|
| `TRADEBOT_E2E_VIEWER_USERNAME` | `TRADE_BOT_VIEWER` | `trade-bot-viewers` |
| `TRADEBOT_E2E_OPERATOR_USERNAME` | `TRADE_BOT_OPERATOR` (gồm VIEWER) | `trade-bot-operators` |
| `TRADEBOT_E2E_ADMIN_USERNAME` | `TRADE_BOT_ADMIN` (gồm OPERATOR, VIEWER) | `trade-bot-admins` |
| service account client | AI: `TRADE_BOT_AI` | `trade-bot-ai` |
| service account client | SERVICE: `TRADE_BOT_SERVICE` | `ai-agent-mcrs` |
| service account client | JOB: `TRADE_BOT_SERVICE` | client đang cấu hình cho `job-service` |

### Seed và dọn database nền

Chạy seed ở trên trước suite. Dọn sau khi các service đã dừng; lệnh chỉ tác động tới database có prefix `trade-bot-mcrs-e2e`:

```powershell
$dbName = if ($env:MD_MONGODB_DB) { $env:MD_MONGODB_DB } elseif ($env:TRADEBOT_E2E_DB) { $env:TRADEBOT_E2E_DB } else { 'trade-bot-mcrs-e2e' }
$mongoUri = if ($env:MD_MONGODB_URI) { $env:MD_MONGODB_URI } else { 'mongodb://127.0.0.1:27017' }
if ($dbName -notlike 'trade-bot-mcrs-e2e*') { throw "Refusing cleanup for non-E2E database: $dbName" }
$cleanupJs = @'
const d = db.getSiblingDB("__DB__");
for (const name of d.getCollectionNames()) d.getCollection(name).deleteMany({});
'@.Replace('__DB__', $dbName)
mongosh $mongoUri --eval $cleanupJs
```

## 10. Marketdata (`MD-*`)

### Token và vai trò

- `MD_TOKEN_VIEWER`: JWT của role `TRADE_BOT_VIEWER`.
- `MD_TOKEN_OPERATOR`: JWT của role `TRADE_BOT_OPERATOR`.
- `MD_TOKEN_ADMIN`: JWT của role `TRADE_BOT_ADMIN`.
- `MD_TOKEN_AI`: JWT của role `TRADE_BOT_AI`.
- `MD_TOKEN_SERVICE`: JWT service account có role `TRADE_BOT_SERVICE`.
- `TRADEBOT_BASE_URL`: mặc định `http://localhost:8080/trade-bot-mcrs`.
- `MD_MONGODB_URI`: URI MongoDB dùng cho test; không ghi giá trị secret vào repo.
- `MD_MONGODB_DB`: database test riêng `trade-bot-mcrs-e2e-marketdata`; đặt `MONGODB_DB` của service cùng tên.
- `MD_REAL_START`, `MD_REAL_END`: epoch milliseconds của cửa sổ 30 ngày, căn theo mốc 15 phút UTC khi chạy MD-034. Ghi lại hai giá trị vào run log trước khi bắt đầu.

### Instrument fixtures

Các hàng có cùng ID instrument là các trạng thái seed thay thế nhau; mỗi case nạp trạng thái riêng trong database E2E, không seed đồng thời.

| Tên dữ liệu | ID | Trạng thái / mục đích |
|---|---|---|
| `MD-I-BTC-LISTED` | `BINANCE_UM:BTCUSDT` | symbol trong exchangeInfo, `TRADING`, onboard `2019-09-25T08:00:00Z`, tick `0.1`, step `0.001` |
| `MD-I-ARCHIVE-ONLY` | `BINANCE_UM:OLDUSDT` | không có trong exchangeInfo; archive có tháng đầu `2021-03` |
| `MD-I-BTC-READY` | `BINANCE_UM:BTCUSDT` | `READY`, active, `feeBps=5`, `slippageBps=2`, `tags=["top100"]`, `lastClosedOpenTime=2026-12-02T14:15:00Z`, có bucket ngày `2026-12-02` với nến đóng |
| `MD-I-BTC-SYNC` | `BINANCE_UM:BTCUSDT` | `READY`, active, `lastClosedOpenTime=2026-12-02T14:15:00Z`, chưa có bucket `2026-12-02`; dùng riêng cho MD-017 để sau sync `n=2` |
| `MD-I-SYNC-ALL-ACTIVE` | `BINANCE_UM:ALLACTIVEUSDT` | `READY`, active, `lastClosedOpenTime=2026-12-02T14:15:00Z`; symbol duy nhất được sync trong MD-037 |
| `MD-I-SYNC-ALL-INACTIVE` | `BINANCE_UM:ALLINACTIVEUSDT` | `READY`, inactive; không được xuất hiện trong kết quả MD-037 |
| `MD-I-NEW-INACTIVE` | `BINANCE_UM:REACTUSDT` | inactive, `NEW`, chưa có lịch sử để kiểm tra bật lại |
| `MD-I-ARCHIVE-FULL` | `BINANCE_UM:BTCUSDT` | bucket `2024-01-01` archive đủ 96 slot, slot 0 close `100`, dùng cho resync overwrite |
| `MD-I-ARCHIVE-PROTECT` | `BINANCE_UM:ARCHIVEPROTECTUSDT` | `READY`, `lastClosedOpenTime=2026-12-02T14:15:00Z`; bucket `2026-12-02` có đủ 96 slot `src=ARCHIVE` (slot `k`: `(100+k,102+k,99+k,101+k,10,qv=1000)`), slot 58 `(158,160,157,159,10,qv=1000)`, slot 59 `(159,161,158,160,11,qv=1100)`; cursor lùi có chủ đích để tạo overlap MD-039 |
| `MD-I-IMPORT-BTC` | `BINANCE_UM:BTCUSDT` | instrument nhận CSV import; chưa có bucket ngày `2026-12-02` |
| `MD-I-IMPORT-MIXED` | `BINANCE_UM:IMPORTMIXEDUSDT` | bucket ngày `2026-12-02` có slot 56 từ API (`n=1`, `src=API`); dùng MD-013 để import thêm slot 58 |
| `MD-I-LIST-BTC` | `BINANCE_UM:BTCUSDT` | READY, active, tag `top100` |
| `MD-I-LIST-ETH` | `BINANCE_UM:ETHUSDT` | NEW, active |
| `MD-I-LIST-SOL` | `BINANCE_UM:SOLUSDT` | READY, inactive, tag `top100` |
| `MD-I-BACKFILL-2MONTH` | `BINANCE_UM:BTCUSDT` | `NEW`, `historyStart=2026-10-01`; monthly archive đủ tháng 2026-10 và 2026-11; daily archive có 2026-12-01..2026-12-03; còn API tail từ ngày 2026-12-04 |
| `MD-I-BACKFILL-LEASE` | `BINANCE_UM:ETHUSDT` | active, `BACKFILLING`, `monthsDone=1`, `monthsTotal=3`, lease nằm tại `syncState.backfill.lease`, ban đầu null |
| `MD-I-BAD-CHECKSUM` | `BINANCE_UM:OLDUSDT` | `BACKFILLING`, attempts `4`, checksum luôn sai |
| `MD-I-IDEMPOTENT-BTC` | `BINANCE_UM:BTCUSDT` | READY, `lastClosedOpenTime=2026-12-02T14:15:00Z`, `syncState.lastError=EXTERNAL_SERVICE_FAILED`; bucket ngày có slot 58 từ API (`n=1`, `rev=0`); cursor lùi có chủ đích để tạo overlap; server time cố định `14:45:05Z`, provider trả lại slot 58 y hệt và slot 59 đang chạy |
| `MD-I-SLOW` | `BINANCE_UM:SLOWUSDT` | READY, WireMock trả chậm hơn timeout sync 60 giây; chiếm 1/5 coin sync trong MD-019 |
| `MD-I-RETRY` | `BINANCE_UM:RETRYUSDT` | READY, request đầu reset kết nối, request thứ hai thành công |
| `MD-I-OK-A` | `BINANCE_UM:OKAUSDT` | READY, WireMock trả klines thành công ngay trong MD-019 |
| `MD-I-OK-B` | `BINANCE_UM:OKBUSDT` | READY, WireMock trả klines thành công ngay trong MD-019 |
| `MD-I-CONCURRENT-WRITE` | `BINANCE_UM:CONCURRENTUSDT` | `CandleCommandServiceTest`; ngày `2026-12-02`; slot 3 lúc `00:45Z` `(100,102,99,101,10,qv=1000)` và slot 4 lúc `01:00Z` `(101,103,100,102,11,qv=1100)`, ghi bởi hai thread |
| `MD-I-WS-REST-RACE` | `BINANCE_UM:WSRESTUSDT` | `READY`, active; ngày `2026-12-02` có slot 57 từ API `(100,102,99,101,10,qv=1000)`, `n=1`, `lastClosedOpenTime=14:15Z`; slot 58 và 59 trống để REST/WebSocket cùng ghi MD-043 |
| `MD-I-RATE-LIMIT` | `BINANCE_UM:RATEUSDT` | READY, dùng cho 429/418 và limiter |
| `MD-I-RATIO-A` … `MD-I-RATIO-E` | `BINANCE_UM:RATIOAUSDT` … `BINANCE_UM:RATIOEUSDT` | Năm instrument READY dùng cho biên tỷ lệ lỗi 1/5 và 2/5 trong MD-022 |
| `MD-I-BACKFILL-ERROR` | `BINANCE_UM:BACKFILLERRUSDT` | ERROR với `lastError=BACKFILL_FAILED`, dùng xác nhận lỗi backfill không vào tỷ lệ sync |
| `MD-I-GAPS` | `BINANCE_UM:GAPUSDT` | READY; repo fixture dùng `MutableClock` và Binance serverTime `2026-12-03T15:00:05Z`, `historyStart=2026-12-02`; ngày `2026-12-02` thiếu slot 5 và 37; slot 5 API trả nến, slot 37 API rỗng; ngày `2026-12-01` thiếu slot 5 nhưng trước `historyStart` dù nằm trong cửa sổ 3 ngày; `2026-11-30` ở ngoài cửa sổ |
| `MD-I-ARCHIVE-INVALID-ROWS` | `BINANCE_UM:INVALIDROWSUSDT` | NEW, active, `historyStart=2026-12-03`; daily ZIP ngày `2026-12-03` có 93 dòng hợp lệ và 3 dòng lỗi; Binance API trả nến hợp lệ cho slot 1, 2, 3 để kiểm tra tải lại ngày trong MD-051 |
| `MD-I-LONG-DOWNTIME` | `BINANCE_UM:LONGDOWNTIMEUSDT` | READY, `lastClosedOpenTime=2026-06-01T00:00:00Z`; server time giả `2026-12-04T15:00:05Z`; `max-pages-per-instrument=10`, provider giả có hơn 10 trang, mỗi trang chính đủ 1000 nến; dùng MD-053 |
| `MD-I-WS-BTC` | `BINANCE_UM:BTCUSDT` | active READY, stream `btcusdt@kline_15m` |
| `MD-I-LIVE-BTC` | `BINANCE_UM:BTCUSDT` | `candles_live.updatedAt=now-3s`, `stale=false`; MD-030 xoá document live để kiểm tra instrument tồn tại nhưng chưa có giá live (`stale=true`) |
| `MD-I-LIVE-ETH` | `BINANCE_UM:ETHUSDT` | `candles_live.updatedAt=now-16s`, `stale=true` theo ngưỡng 15 giây |
| `MD-I-TICK-BTC` | `BINANCE_UM:BTCUSDT` | READY cho pipeline tick |
| `MD-I-ONBOARD-MIDMONTH` | `BINANCE_UM:MIDMONTHUSDT` | `exchange.onboardDate=2026-10-16T08:00:00Z`, `historyStart` cùng mốc; archive tháng 10 chỉ có dữ liệu từ ngày 16; dùng MD-044 |
| `MD-I-CONCURRENT-CREATE` | `BINANCE_UM:CONCURRENTCREATEUSDT` | symbol có trong `exchangeInfo`, instrument chưa tồn tại; hai POST đồng thời dùng MD-045 |
| `MD-I-IMPORT-EDGES` | `BINANCE_UM:CSVEDGEUSDT` | instrument nhận CSV; bucket ngày `2026-12-02` ban đầu rỗng; dùng MD-046 |
| `MD-I-SOURCE-MISMATCH` | `OKX:BTCUSDT` | document test-only có `source=OKX`; dùng để phân biệt instrument tồn tại nhưng khác source với ID không tồn tại trong MD-025 |
| `MD-I-RESYNC-READY` | `BINANCE_UM:RESYNCREADYUSDT` | active, `READY`, `historyStart=2026-12-02`; resync hợp lệ trong MD-047 |
| `MD-I-RESYNC-ERROR` | `BINANCE_UM:RESYNCERRORUSDT` | active, `ERROR`, `historyStart=2026-12-02`; resync hợp lệ trong MD-047 |
| `MD-I-RESYNC-NEW` | `BINANCE_UM:RESYNCNEWUSDT` | active, `NEW`, `historyStart=2026-12-02`; resync hợp lệ trong MD-047 |
| `MD-I-RESYNC-INACTIVE` | `BINANCE_UM:RESYNCINACTIVEUSDT` | inactive, `READY`, `historyStart=2026-12-02`; resync phải conflict trong MD-047 |
| `MD-I-RESYNC-BACKFILLING` | `BINANCE_UM:RESYNCBACKFILLUSDT` | active, `BACKFILLING`, có lease còn hạn và tiến độ `1/3`; resync phải conflict trong MD-047 |
| `MD-I-RESYNC-CLAMP` | `BINANCE_UM:RESYNCCLAMPUSDT` | active, `READY`, `historyStart=2026-12-02`; request từ `2026-11-30` phải cắt về `historyStart` trong MD-047 |

### Archive và CSV fixtures

- `MD-ARCHIVE-2MONTH`: S3 XML listing có monthly files `2026-10`, `2026-11`, daily files `2026-12-01` đến `2026-12-03`, `.zip` và `.CHECKSUM` đúng; CSV có và không có header.
- `MD-ARCHIVE-PAGED`: listing S3 chỉ trả key ZIP tháng `2026-10` ở trang đầu và `2026-11` ở trang hai; trang đầu có `IsTruncated=true`, `NextMarker=data/futures/um/monthly/klines/BTCUSDT/15m/BTCUSDT-15m-2026-10.zip`; trang hai được gọi kèm marker đó và có `IsTruncated=false`. Provider tải sidecar `.CHECKSUM` theo key ZIP tương ứng, mỗi ZIP và checksum được tải đúng một lần.
- `MD-ARCHIVE-BAD-CHECKSUM`: `OLDUSDT-15m-2021-03.zip` tải được nhưng SHA-256 không khớp; provider thử tối đa 3 lần mỗi lượt tải file.
- `MD-CSV-VALID.csv`: header `time,open,high,low,close,volume`; epoch ms `1796220000000` (slot 56, `14:00Z`) và `1796220900000` (slot 57, `14:15Z`), lần lượt `(100,101,99.5,100.5,10)` và `(100.5,102,100,101.5,10)`.
- `MD-CSV-INVALID.csv`: cùng header; dòng 2 như slot 56 hợp lệ; dòng 3 có slot 57 `(open=100,high=99,low=98,close=101,volume=10)`, nên `high < max(open,close)`; mong đợi `data.errors[0].field="row[3]"`.
- `MD-CSV-ISO.csv`: một dòng hợp lệ với `time=2026-12-02T14:30:00Z` để kiểm định dạng ISO-8601 UTC.
- `MD-CSV-OFFGRID.csv`: dòng 2 hợp lệ; dòng 3 có timestamp `2026-12-02T14:31:00Z`, không chia hết 15 phút.
- `MD-CSV-DUPLICATE.csv`: hai dòng dùng cùng epoch `1796220000000` để kiểm tra trùng slot trong cùng file.
- `MD-CSV-EMPTY.csv`: file 0 byte để kiểm tra multipart file rỗng.
- `MD-CSV-PLAINTEXT.txt`: text thường, gửi với `Content-Type: text/plain` cho MD-050.
- `MD-ARCHIVE-CSV-HEADER.csv`: một dòng tiêu đề 12 cột Binance và một dòng nến hợp lệ, dùng MD-052.
- `MD-ARCHIVE-CSV-NO-HEADER.csv`: cùng dòng nến nhưng bỏ tiêu đề, dùng MD-052.
- `MD-ARCHIVE-CSV-MICROSECONDS.csv`: dòng hợp lệ có `open_time=1796220000000000`; sau khi chia 1000 thành epoch ms `1796220000000` (slot 56), dùng MD-052.
- `MD-ARCHIVE-INVALIDROWS.zip` và `.CHECKSUM`: ZIP daily key `data/futures/um/daily/klines/INVALIDROWSUSDT/15m/INVALIDROWSUSDT-15m-2026-12-03.zip`; có 96 dòng, trong đó slot 1 có `high < max(open,close)`, slot 2 có giá `open=0`, slot 3 có `open_time` lệch mốc 15 phút; còn lại 93 dòng hợp lệ. WireMock trả ZIP/checksum khớp và listing daily chứa key này cho MD-051.
- `MD-I-LONG-DOWNTIME`: provider giả trả 10 trang chính đầy đủ, `limit=1000`, nối tiếp nhau; có thể trả riêng các request sửa gap với `limit=96`, dùng MD-053.
- `MD-BINANCE-WEIGHT-961`: phản hồi provider có header `X-MBX-USED-WEIGHT-1M: 961` với ngân sách limiter 1200, clock bắt đầu `12:00:10Z`, dùng MD-054.

Tạo các file CSV cục bộ bằng PowerShell; file được ghi UTF-8 không BOM vào thư mục tạm:

```powershell
$mdFixtureDir = Join-Path $env:TEMP 'tradebot-marketdata-e2e'
New-Item -ItemType Directory -Path $mdFixtureDir -Force | Out-Null
$csvValidPath = Join-Path $mdFixtureDir 'MD-CSV-VALID.csv'
$csvInvalidPath = Join-Path $mdFixtureDir 'MD-CSV-INVALID.csv'
$csvIsoPath = Join-Path $mdFixtureDir 'MD-CSV-ISO.csv'
$csvOffGridPath = Join-Path $mdFixtureDir 'MD-CSV-OFFGRID.csv'
$csvDuplicatePath = Join-Path $mdFixtureDir 'MD-CSV-DUPLICATE.csv'
$csvEmptyPath = Join-Path $mdFixtureDir 'MD-CSV-EMPTY.csv'
$csvPlainTextPath = Join-Path $mdFixtureDir 'MD-CSV-PLAINTEXT.txt'
$archiveCsvHeaderPath = Join-Path $mdFixtureDir 'MD-ARCHIVE-CSV-HEADER.csv'
$archiveCsvNoHeaderPath = Join-Path $mdFixtureDir 'MD-ARCHIVE-CSV-NO-HEADER.csv'
$archiveCsvMicrosecondsPath = Join-Path $mdFixtureDir 'MD-ARCHIVE-CSV-MICROSECONDS.csv'
$csvFixtures = @(
  [pscustomobject]@{ Path = $csvValidPath; Content = "time,open,high,low,close,volume`n1796220000000,100,101,99.5,100.5,10`n1796220900000,100.5,102,100,101.5,10`n" }
  [pscustomobject]@{ Path = $csvInvalidPath; Content = "time,open,high,low,close,volume`n1796220000000,100,101,99.5,100.5,10`n1796220900000,100,99,98,101,10`n" }
  [pscustomobject]@{ Path = $csvIsoPath; Content = "time,open,high,low,close,volume`n2026-12-02T14:30:00Z,100,101,99.5,100.5,10`n" }
  [pscustomobject]@{ Path = $csvOffGridPath; Content = "time,open,high,low,close,volume`n1796220000000,100,101,99.5,100.5,10`n2026-12-02T14:31:00Z,100.5,102,100,101.5,10`n" }
  [pscustomobject]@{ Path = $csvDuplicatePath; Content = "time,open,high,low,close,volume`n1796220000000,100,101,99.5,100.5,10`n1796220000000,100.5,102,100,101.5,10`n" }
  [pscustomobject]@{ Path = $csvEmptyPath; Content = "" }
  [pscustomobject]@{ Path = $csvPlainTextPath; Content = "This is not a CSV candle file.`n" }
  [pscustomobject]@{ Path = $archiveCsvHeaderPath; Content = "open_time,open,high,low,close,volume,close_time,quote_volume,count,taker_buy_volume,taker_buy_quote_volume,ignore`n1796220000000,100,102,99,101,10,1796220899999,1000,42,6,600,0`n" }
  [pscustomobject]@{ Path = $archiveCsvNoHeaderPath; Content = "1796220000000,100,102,99,101,10,1796220899999,1000,42,6,600,0`n" }
  [pscustomobject]@{ Path = $archiveCsvMicrosecondsPath; Content = "1796220000000000,100,102,99,101,10,1796220899999000,1000,42,6,600,0`n" }
)
foreach ($fixture in $csvFixtures) {
  [IO.File]::WriteAllText($fixture.Path, $fixture.Content, [Text.UTF8Encoding]::new($false))
}
```

Sinh ZIP/checksum và XML body dùng cho MD-014/016/040/044. Các file tạo trong thư mục tạm; T0 cấu hình WireMock S3 để trả XML body và ZIP tương ứng. CSV trong ZIP theo 12 cột Binance kline, không có header.

```powershell
$mdArchiveDir = Join-Path $env:TEMP 'tradebot-marketdata-archive'
New-Item -ItemType Directory -Path $mdArchiveDir -Force | Out-Null
function New-MdArchiveFixture([string]$symbol, [string]$month, [string]$firstOpenUtc, [long]$basePrice) {
  $openMs = [DateTimeOffset]::Parse($firstOpenUtc).ToUnixTimeMilliseconds()
  $csvPath = Join-Path $mdArchiveDir "$symbol-15m-$month.csv"
  $zipPath = Join-Path $mdArchiveDir "$symbol-15m-$month.zip"
  $monthEndMs = [DateTimeOffset]::Parse("$month-01T00:00:00Z").AddMonths(1).ToUnixTimeMilliseconds()
  $rows = for ($t = $openMs; $t -lt $monthEndMs; $t += 900000) {
    $i = [long](($t - $openMs) / 900000)
    $o = $basePrice + $i
    "$t,$o,$($o + 2),$($o - 1),$($o + 1),10,$($t + 899999),1000,42,6,600,0"
  }
  [IO.File]::WriteAllText($csvPath, (($rows -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
  Compress-Archive -LiteralPath $csvPath -DestinationPath $zipPath -Force
  $sha256 = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
  [IO.File]::WriteAllText("$zipPath.CHECKSUM", "$sha256  $(Split-Path -Leaf $zipPath)`n", [Text.UTF8Encoding]::new($false))
  return $zipPath
}
$btcOct = New-MdArchiveFixture 'BTCUSDT' '2026-10' '2026-10-01T00:00:00Z' 100
$btcNov = New-MdArchiveFixture 'BTCUSDT' '2026-11' '2026-11-01T00:00:00Z' 200
$midMonthOct = New-MdArchiveFixture 'MIDMONTHUSDT' '2026-10' '2026-10-16T08:00:00Z' 300
$oldMarch = New-MdArchiveFixture 'OLDUSDT' '2021-03' '2021-03-01T00:00:00Z' 400
function New-MdDailyArchiveFixture([string]$symbol, [string]$date, [long]$basePrice) {
  $openMs = [DateTimeOffset]::Parse("${date}T00:00:00Z").ToUnixTimeMilliseconds()
  $csvPath = Join-Path $mdArchiveDir "$symbol-15m-$date.csv"
  $zipPath = Join-Path $mdArchiveDir "$symbol-15m-$date.zip"
  $rows = for ($i = 0; $i -lt 96; $i++) {
    $t = $openMs + ($i * 900000)
    $o = $basePrice + $i
    "$t,$o,$($o + 2),$($o - 1),$($o + 1),10,$($t + 899999),1000,42,6,600,0"
  }
  [IO.File]::WriteAllText($csvPath, (($rows -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
  Compress-Archive -LiteralPath $csvPath -DestinationPath $zipPath -Force
  $sha256 = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
  [IO.File]::WriteAllText("$zipPath.CHECKSUM", "$sha256  $(Split-Path -Leaf $zipPath)`n", [Text.UTF8Encoding]::new($false))
  return $zipPath
}
$btcDec01 = New-MdDailyArchiveFixture 'BTCUSDT' '2026-12-01' 500
$btcDec02 = New-MdDailyArchiveFixture 'BTCUSDT' '2026-12-02' 600
$btcDec03 = New-MdDailyArchiveFixture 'BTCUSDT' '2026-12-03' 700
function New-MdDailyArchiveWithInvalidRowsFixture([string]$symbol, [string]$date, [long]$basePrice) {
  $openMs = [DateTimeOffset]::Parse("${date}T00:00:00Z").ToUnixTimeMilliseconds()
  $csvPath = Join-Path $mdArchiveDir "$symbol-15m-$date.csv"
  $zipPath = Join-Path $mdArchiveDir "$symbol-15m-$date.zip"
  $rows = for ($i = 0; $i -lt 96; $i++) {
    $t = $openMs + ($i * 900000)
    $o = $basePrice + $i
    if ($i -eq 1) { "$t,$o,$($o - 1),$($o - 2),$($o + 1),10,$($t + 899999),1000,42,6,600,0" }
    elseif ($i -eq 2) { "$t,0,2,-1,1,10,$($t + 899999),1000,42,6,600,0" }
    elseif ($i -eq 3) { "$($t + 60000),$o,$($o + 2),$($o - 1),$($o + 1),10,$($t + 959999),1000,42,6,600,0" }
    else { "$t,$o,$($o + 2),$($o - 1),$($o + 1),10,$($t + 899999),1000,42,6,600,0" }
  }
  [IO.File]::WriteAllText($csvPath, (($rows -join "`n") + "`n"), [Text.UTF8Encoding]::new($false))
  Compress-Archive -LiteralPath $csvPath -DestinationPath $zipPath -Force
  $sha256 = (Get-FileHash -LiteralPath $zipPath -Algorithm SHA256).Hash.ToLowerInvariant()
  [IO.File]::WriteAllText("$zipPath.CHECKSUM", "$sha256  $(Split-Path -Leaf $zipPath)`n", [Text.UTF8Encoding]::new($false))
  return $zipPath
}
$invalidRowsArchive = New-MdDailyArchiveWithInvalidRowsFixture 'INVALIDROWSUSDT' '2026-12-03' 800
$badHash = (Get-FileHash -LiteralPath $oldMarch -Algorithm SHA256).Hash.ToLowerInvariant()
$wrongHash = if ($badHash.StartsWith('0')) { '1' + $badHash.Substring(1) } else { '0' + $badHash.Substring(1) }
[IO.File]::WriteAllText("$oldMarch.CHECKSUM", "$wrongHash  $(Split-Path -Leaf $oldMarch)`n", [Text.UTF8Encoding]::new($false))

$xmlPage1 = @(
  '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
  '<Name>mock-marketdata</Name><Prefix>data/futures/um/monthly/klines/BTCUSDT/15m/</Prefix>'
  '<IsTruncated>true</IsTruncated>'
  '<NextMarker>data/futures/um/monthly/klines/BTCUSDT/15m/BTCUSDT-15m-2026-10.zip</NextMarker>'
  '<Contents><Key>data/futures/um/monthly/klines/BTCUSDT/15m/BTCUSDT-15m-2026-10.zip</Key><LastModified>2026-12-04T00:00:00.000Z</LastModified><ETag>"fixture-oct"</ETag><Size>1</Size><StorageClass>STANDARD</StorageClass></Contents>'
  '</ListBucketResult>'
) -join "`n"
$xmlPage2 = @(
  '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
  '<Name>mock-marketdata</Name><Prefix>data/futures/um/monthly/klines/BTCUSDT/15m/</Prefix>'
  '<IsTruncated>false</IsTruncated>'
  '<Contents><Key>data/futures/um/monthly/klines/BTCUSDT/15m/BTCUSDT-15m-2026-11.zip</Key><LastModified>2026-12-04T00:00:00.000Z</LastModified><ETag>"fixture-nov"</ETag><Size>1</Size><StorageClass>STANDARD</StorageClass></Contents>'
  '</ListBucketResult>'
) -join "`n"
[IO.File]::WriteAllText((Join-Path $mdArchiveDir 'listing-page-1.xml'), $xmlPage1, [Text.UTF8Encoding]::new($false))
[IO.File]::WriteAllText((Join-Path $mdArchiveDir 'listing-page-2.xml'), $xmlPage2, [Text.UTF8Encoding]::new($false))
$xmlDaily = @(
  '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
  '<Name>mock-marketdata</Name><Prefix>data/futures/um/daily/klines/BTCUSDT/15m/</Prefix>'
  '<IsTruncated>false</IsTruncated>'
  '<Contents><Key>data/futures/um/daily/klines/BTCUSDT/15m/BTCUSDT-15m-2026-12-01.zip</Key><LastModified>2026-12-04T00:00:00.000Z</LastModified><ETag>"fixture-dec-01"</ETag><Size>1</Size><StorageClass>STANDARD</StorageClass></Contents>'
  '<Contents><Key>data/futures/um/daily/klines/BTCUSDT/15m/BTCUSDT-15m-2026-12-02.zip</Key><LastModified>2026-12-04T00:00:00.000Z</LastModified><ETag>"fixture-dec-02"</ETag><Size>1</Size><StorageClass>STANDARD</StorageClass></Contents>'
  '<Contents><Key>data/futures/um/daily/klines/BTCUSDT/15m/BTCUSDT-15m-2026-12-03.zip</Key><LastModified>2026-12-04T00:00:00.000Z</LastModified><ETag>"fixture-dec-03"</ETag><Size>1</Size><StorageClass>STANDARD</StorageClass></Contents>'
  '</ListBucketResult>'
) -join "`n"
[IO.File]::WriteAllText((Join-Path $mdArchiveDir 'listing-daily.xml'), $xmlDaily, [Text.UTF8Encoding]::new($false))
```

Seed dữ liệu live theo đồng hồ hiện tại trước MD-030/035. Dùng database riêng `$dbName`; `updatedAt` lần lượt là `now-3s` và `now-16s`:

```powershell
$dbName = if ($env:MD_MONGODB_DB) { $env:MD_MONGODB_DB } else { 'trade-bot-mcrs-e2e-marketdata' }
$mongoLiveJsTemplate = @'
const d = db.getSiblingDB("__DB_NAME__");
const now = new Date();
for (const [id, ageMs, price] of [["BINANCE_UM:BTCUSDT", 3000, 100], ["BINANCE_UM:ETHUSDT", 16000, 200]]) {
  const updatedAt = new Date(now.getTime() - ageMs);
  d.candles_live.updateOne({ _id: id }, { $set: {
    openTime: new Date(Math.floor(updatedAt.getTime() / 900000) * 900000),
    o: price, h: price + 2, l: price - 1, c: price + 1, v: 10, qv: 1000,
    eventTime: updatedAt, updatedAt
  } }, { upsert: true });
}
'@
$mongoLiveJs = $mongoLiveJsTemplate.Replace('__DB_NAME__', $dbName)
mongosh $env:MD_MONGODB_URI --eval $mongoLiveJs
```

- `MD-SERIES-H1-H4-D1`: nến M15 UTC dựng theo giá `open=100+k`, `high=102+k`, `low=99+k`, `close=101+k`, `volume=10`, `quoteVolume=1000`; bỏ các slot được đánh dấu gap trong case. H4 có 1 gap confirmed và 1 gap chưa xác nhận trong fixture riêng; D1 có fixture 6 confirmed gaps và fixture 7 confirmed gaps; thêm một ngày có 1 nến giá sai và một khoảng kiểm tra có số thiếu không confirmed lớn hơn `0.5%`.
- `MD-SETUP-PLACEHOLDER`: chuỗi giả không rỗng cho Phase 0; tick nhận nhưng không scan.

### Nến và trạng thái chuẩn

- Ngày mẫu: `2026-12-02`, 96 slot, slot `k` mở lúc `00:00 + k*15 phút` UTC.
- Sync mẫu: `lastClosedOpenTime=2026-12-02T14:15:00Z`, server time `2026-12-02T15:00:05Z`; nến 14:30/14:45 đã đóng, nến 15:00 đang chạy.
- `candles_m15` expected fields: `_id`, `i`, `d`, `o`, `h`, `l`, `c`, `v`, `qv`, `n`, `rev`, `src`, `gapsConfirmed`, `version`.
- `candles_live` expected fields: `_id`, `openTime`, `o`, `h`, `l`, `c`, `v`, `qv`, `eventTime`, `updatedAt`.
- Lease backfill: `instruments.syncState.backfill.lease` có owner/until; websocket key `_id="binance-ws"` trong collection `locks`, TTL 30 giây, renew 10 giây.
- Nguồn candle dùng trong case: `ARCHIVE`, `API`, `WS`, `IMPORT`, `MIXED`.

### WireMock contracts

- `/fapi/v1/time`: WireMock trả dạng Binance nguyên bản `{ "serverTime": 1796223605000 }`; adapter chuyển millisecond epoch thành `Instant`. Xem [Binance USDⓈ-M Check Server Time](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Check-Server-Time).
- `/fapi/v1/exchangeInfo`: mặc định trả các symbol được case dùng (`BTCUSDT`, `ETHUSDT`, `SOLUSDT`, `REACTUSDT`, `MIDMONTHUSDT`, `CONCURRENTCREATEUSDT`, `CSVEDGEUSDT`, `SLOWUSDT`, `RETRYUSDT`, `OKAUSDT`, `OKBUSDT`, `RATEUSDT`, `GAPUSDT`, `INVALIDROWSUSDT`, `LONGDOWNTIMEUSDT`, `IMPORTMIXEDUSDT`, `ALLACTIVEUSDT`, `ALLINACTIVEUSDT`, `ARCHIVEPROTECTUSDT`, `WSRESTUSDT`, `RATIOAUSDT`–`RATIOEUSDT`) là USDT-M perpetual; từng case có thể đổi status thành `SETTLING` hoặc bỏ symbol.
- `/fapi/v1/klines`: mảng Binance có `openTime`, OHLCV, `closeTime`, quote volume; phải có case 429, 418, 5xx, reset và timeout.
- Riêng MD-039, API trả slot 58 `(158,162,157,161,12,qv=1200)` và slot 59 `(161,165,160,164,13,qv=1300)`, khác archive.
- Riêng MD-043, server time cố định `2026-12-02T15:00:05Z`; request `WSRESTUSDT` chỉ trả slot 58 `(101,103,100,102,11,qv=1100)`; WS ghi slot 59 `(102,104,101,103,12,qv=1200)`.
- S3 listing monthly/daily: XML có `IsTruncated`, `NextMarker`/marker và key file archive.
- WebSocket: stream `<symbol lowercase>@kline_15m`, message có `k.t`, `k.o/h/l/c/v/q`, `k.x`, `E`.

Payload mẫu cho MD-026/027 (combined stream; timestamps millisecond epoch):

```json
{"stream":"btcusdt@kline_15m","data":{"e":"kline","E":1796224800000,"s":"BTCUSDT","k":{"t":1796224500000,"T":1796225399999,"s":"BTCUSDT","i":"15m","o":"100.0","c":"101.0","h":"102.0","l":"99.0","v":"10","q":"1000","x":false}}}
```

MD-027 dùng lại object này với `E=1796225400000` và `k.x=true`. MD-028 flush object live trên trước, rồi gửi cùng `k.t` với `E=1796224740000` cũ hơn và `E=1796224860000` mới hơn.

Payload đóng slot 59 ngày `2026-12-02` cho MD-039/043 (millisecond epoch):

```json
{"stream":"archiveprotectusdt@kline_15m","data":{"e":"kline","E":1796223600000,"s":"ARCHIVEPROTECTUSDT","k":{"t":1796222700000,"T":1796223599999,"s":"ARCHIVEPROTECTUSDT","i":"15m","o":"101.0","c":"105.0","h":"106.0","l":"100.0","v":"12","q":"1200","x":true}}}
```

Với MD-043, dùng payload đóng slot 59 dưới đây:

```json
{"stream":"wsrestusdt@kline_15m","data":{"e":"kline","E":1796223600000,"s":"WSRESTUSDT","k":{"t":1796222700000,"T":1796223599999,"s":"WSRESTUSDT","i":"15m","o":"102.0","c":"103.0","h":"104.0","l":"101.0","v":"12","q":"1200","x":true}}}
```

### Dọn dữ liệu

```powershell
$dbName = if ($env:MD_MONGODB_DB) { $env:MD_MONGODB_DB } else { 'trade-bot-mcrs-e2e-marketdata' }
mongosh $env:MD_MONGODB_URI --eval "const d=db.getSiblingDB('$dbName'); d.instruments.deleteMany({}); d.candles_m15.deleteMany({}); d.candles_live.deleteMany({}); d.locks.deleteMany({}); d.audit_log.deleteMany({});"
```

## 20. Rule và signal (`RS-*`)

Nhóm 20 dùng database riêng `trade-bot-mcrs-e2e-rulesignal` và **không** chạy seed nền BTC/ETH/SOL ở trên trong database này. Mọi giá trị mong đợi trong `20-rule-signal.md` được tính tay từ đúng các chuỗi nến dưới đây; sửa chuỗi thì phải tính lại case tương ứng.

### Token, biến môi trường và hàm dùng chung

- `RS_TOKEN_VIEWER`, `RS_TOKEN_OPERATOR`, `RS_TOKEN_ADMIN`, `RS_TOKEN_AI`, `RS_TOKEN_SERVICE`: JWT của các vai trò trong bảng "User test và token". Có thể gán bằng đúng giá trị của `MD_TOKEN_*` cùng vai trò.
- `RS_MONGODB_URI` (mặc định `mongodb://127.0.0.1:27017`), `RS_MONGODB_DB` (mặc định `trade-bot-mcrs-e2e-rulesignal`). Service phải chạy với `MONGODB_DB` bằng đúng database này.
- `RS_WIREMOCK_URL` (mặc định `http://localhost:8089`): WireMock Binance dùng cho case `tick`.

Chạy khối sau một lần mỗi phiên PowerShell. Các hàm ghi body và script ra file rồi mới gọi `curl.exe`/`mongosh`, nên không vướng lỗi truyền dấu nháy kép của Windows PowerShell 5.1:

```powershell
$base = if ($env:TRADEBOT_BASE_URL) { $env:TRADEBOT_BASE_URL.TrimEnd('/') } else { 'http://localhost:8080/trade-bot-mcrs' }
$dbName = if ($env:RS_MONGODB_DB) { $env:RS_MONGODB_DB } else { 'trade-bot-mcrs-e2e-rulesignal' }
$mongoUri = if ($env:RS_MONGODB_URI) { $env:RS_MONGODB_URI } else { 'mongodb://127.0.0.1:27017' }
if ($dbName -notlike 'trade-bot-mcrs-e2e*') { throw "Refusing to use non-E2E database: $dbName" }
$fx = Join-Path $env:TEMP 'rs-fx'; New-Item -ItemType Directory -Force $fx | Out-Null

function Send-Rs([string]$Method, [string]$Path, [string]$Token, [string]$Json, [hashtable]$Headers) {
  $a = @('-s', '-i', '-X', $Method, "$base$Path")
  if ($Token) { $a += @('-H', "Authorization: Bearer $Token") }
  if ($Headers) { foreach ($k in $Headers.Keys) { $a += @('-H', "${k}: $($Headers[$k])") } }
  if ($Json) {
    $f = Join-Path $fx ('body-' + [guid]::NewGuid() + '.json'); [IO.File]::WriteAllText($f, $Json)
    $a += @('-H', 'Content-Type: application/json', '--data-binary', "@$f")
  }
  & curl.exe @a
}
function Get-RsFx([string]$Name) { [IO.File]::ReadAllText((Join-Path $fx $Name)) }
function New-RsPreview([string]$Instrument, [string]$Node, [string]$From = '2026-11-02T00:00:00Z', [string]$To = '2026-11-02T23:59:59Z') {
  '{"spec":{"kind":"RULE","rule":{"alias":"x","rule":' + $Node + '}},"instrumentId":"' + $Instrument + '","from":"' + $From + '","to":"' + $To + '"}'
}
function Invoke-RsMongo([string]$Js) {
  $f = Join-Path $fx ('q-' + [guid]::NewGuid() + '.js')
  [IO.File]::WriteAllText($f, "const d = db.getSiblingDB('$dbName');`n" + $Js)
  mongosh $mongoUri --quiet --file $f
}
```

### Hàm seed nến (dùng chung cho hai script seed)

Nến "phẳng" mặc định: `o=100, h=101, l=99, c=100`. Với chuỗi phẳng, mọi `TR = 2` nên `ATR(14) = 2` đúng tuyệt đối; nhờ vậy các giá trị mong đợi tính tay được.

```powershell
$rsLib = @'
const M = 900000, H = 3600000;
function blank() { const z = () => Array(96).fill(null); return { o: z(), h: z(), l: z(), c: z(), v: z(), qv: z(), n: 0 }; }
function putBars(id, bars) {
  const byDay = {};
  for (const b of bars) {
    const day = new Date(b.t).toISOString().slice(0, 10);
    if (!byDay[day]) byDay[day] = blank();
    const a = byDay[day], s = Math.round((b.t - Date.parse(day + "T00:00:00Z")) / M);
    a.o[s] = b.o; a.h[s] = b.h; a.l[s] = b.l; a.c[s] = b.c; a.v[s] = 10; a.qv[s] = 1000; a.n++;
  }
  for (const day of Object.keys(byDay)) {
    const a = byDay[day];
    d.candles_m15.replaceOne({ _id: id + "|" + day }, { _id: id + "|" + day, i: id, d: day,
      o: a.o, h: a.h, l: a.l, c: a.c, v: a.v, qv: a.qv, n: a.n, rev: 0, src: "IMPORT", gapsConfirmed: [], version: 1 }, { upsert: true });
  }
}
function putInstrument(id, firstMs, lastMs, opts) {
  d.instruments.replaceOne({ _id: id }, { _id: id, source: "BINANCE_UM", symbol: id.split(":")[1], assetClass: "CRYPTO",
    contract: "PERP_USDT", active: true,
    exchange: { status: "TRADING", onboardDate: new Date("2020-01-01T00:00:00Z"), deliveryDate: null, tickSize: 0.01, stepSize: 0.001, refreshedAt: new Date() },
    feeBps: 5, slippageBps: 2, allowShort: !opts.noShort,
    syncState: { status: "READY", historyStart: new Date(firstMs), lastClosedOpenTime: new Date(lastMs),
      backfill: { monthsTotal: 1, monthsDone: 1, phase: "API_TAIL", lease: null, attempts: 0 }, lastSyncAt: new Date(), lastError: null },
    tags: ["e2e", opts.tag] }, { upsert: true });
}
function series(id, startMs, count, patch, opts) {
  d.candles_m15.deleteMany({ i: id });
  const bars = [];
  for (let g = 0; g < count; g++) {
    const p = patch ? patch(g) : null;
    if (p && p.skip) continue;
    const b = Object.assign({ o: 100, h: 101, l: 99, c: 100 }, p || {});
    bars.push({ t: startMs + g * M, o: b.o, h: b.h, l: b.l, c: b.c });
  }
  putBars(id, bars);
  putInstrument(id, startMs, startMs + (count - 1) * M, opts || { tag: "rs-abs" });
}
'@
```

### Fixture nến cố định (`RS-I-*`, thời gian tuyệt đối)

Mọi fixture bắt đầu `2026-11-01T00:00Z` (Chủ nhật), 192 nến M15 tới `2026-11-02T23:45Z` (Thứ hai). Chỉ số `g` đếm từ nến đầu; nến `2026-11-02 HH:MM` có `g = 96 + (HH×60+MM)/15`. Ô "Mẫu" ghi các nến khác nến phẳng.

| Fixture | Instrument | Mẫu (giờ UTC ngày 2026-11-02) | Dùng cho |
|---|---|---|---|
| `RS-I-FLAT` | `BINANCE_UM:RSFLATUSDT` | toàn nến phẳng | Không khớp, `SESSION_TIME`, `NOT`, universe |
| `RS-I-ENG` | `BINANCE_UM:RSENGUSDT` | 15:00 `100/101/99.5/100.8`; 15:15 `101/101.5/99/99.5` | `CANDLE_ENGULFING` BEAR, `OR`, ExitPlan |
| `RS-I-PIN` | `BINANCE_UM:RSPINUSDT` | 10:00 `100/104/99.2/99.5` | `CANDLE_PIN_BAR` BEAR |
| `RS-I-RSI` | `BINANCE_UM:RSRSIUSDT` | close xen kẽ 100/101 tới `g=148`; tăng +1 mỗi nến `g=149..158` (13:15→15:30, close 101→110); sau đó phẳng ở 110 | `RSI_THRESHOLD` |
| `RS-I-PMA` | `BINANCE_UM:RSPMAUSDT` | 10:00 `100/103/99.5/102.5` | `PRICE_MA` cắt CLOSE và CANDLE |
| `RS-I-PMG` | `BINANCE_UM:RSPMGUSDT` | 15:00 `101/103/100.8/102.5` (mở trên MA) | `PRICE_MA` chỉ cắt kiểu CLOSE |
| `RS-I-MAMA` | `BINANCE_UM:RSMAMAUSDT` | 10:00 `100/101.5/99.5/101` | `MA_MA`, `SEQUENCE` |
| `RS-I-RAMP` | `BINANCE_UM:RSRAMPUSDT` | `k=1..10` từ 10:00 tới 12:15: `o=99+k, h=100.5+k, l=98.5+k, c=100+k`; từ 12:30 phẳng ở 110 (`110/111/109/110`) | `MA_SLOPE`, `HTF_TREND`, `GROUP AND` |
| `RS-I-PIVOT` | `BINANCE_UM:RSPIVUSDT` | nền `o=c=100, l=99, h=101.2−0.001g` (đỉnh giảm dần, không tạo pivot); 05:00 `100/105/99/100`; 10:00 `100/105.4/99/100`; 10:15 `101/105.1/100.5/104.9`; 15:00 `104/105.2/103.8/104.2` | `PIVOT_LEVEL_TOUCH` |
| `RS-I-PIVCUT` | `BINANCE_UM:RSPIVCUSDT` | giống `RS-I-PIVOT` nhưng dừng ở nến 10:15 (`g=137`) | Truncation |
| `RS-I-VOL` | `BINANCE_UM:RSVOLUSDT` | `o=c=100`, biên độ `r=1+0.01g`, `h=100+r/2`, `l=100−r/2` (ATR tăng đều) | `VOL_REGIME` |
| `RS-I-H1ENG` | `BINANCE_UM:RSH1EUSDT` | 09:00–09:45 tạo H1 `100/101/99.6/100.8`; 10:00–10:45 tạo H1 `101/101.5/99/99.5` | Ánh xạ đa khung |
| `RS-I-GAP` | `BINANCE_UM:RSGAPUSDT` | thiếu nến 10:00 (không có trong `gapsConfirmed`) | `dataGaps` |
| `RS-I-NOSHORT` | `BINANCE_UM:RSNSHUSDT` | phẳng, `allowShort=false` | `SHORT_NOT_ALLOWED` |
| `RS-I-SHORTHIST` | `BINANCE_UM:RSSHHUSDT` | chỉ 96 nến phẳng ngày 2026-11-02 | Warmup |
| `RS-I-LONG` | `BINANCE_UM:RSLONGUSDT` | 6048 nến từ `2026-09-01T00:00Z` tới `2026-11-02T23:45Z`, `c=100+5·sin(g/20)` làm tròn 2 số | Giới hạn 5000 nến, hiệu năng |

```powershell
$seedAbs = $rsLib + @'
const S0 = Date.parse("2026-11-01T00:00:00Z"), N = 192;
const at = (g, k, v) => (g === k ? v : null);
series("BINANCE_UM:RSFLATUSDT", S0, N, null);
series("BINANCE_UM:RSENGUSDT", S0, N, g => at(g, 156, { o: 100, h: 101, l: 99.5, c: 100.8 }) || at(g, 157, { o: 101, h: 101.5, l: 99, c: 99.5 }));
series("BINANCE_UM:RSPINUSDT", S0, N, g => at(g, 136, { o: 100, h: 104, l: 99.2, c: 99.5 }));
const rsiC = []; for (let g = 0; g < N; g++) rsiC.push(g <= 148 ? (g % 2 === 1 ? 101 : 100) : (g <= 158 ? 100 + (g - 148) : 110));
series("BINANCE_UM:RSRSIUSDT", S0, N, g => { const c = rsiC[g], o = g === 0 ? 100 : rsiC[g - 1]; return { o, c, h: Math.max(o, c) + 0.5, l: Math.min(o, c) - 0.5 }; });
series("BINANCE_UM:RSPMAUSDT", S0, N, g => at(g, 136, { o: 100, h: 103, l: 99.5, c: 102.5 }));
series("BINANCE_UM:RSPMGUSDT", S0, N, g => at(g, 156, { o: 101, h: 103, l: 100.8, c: 102.5 }));
series("BINANCE_UM:RSMAMAUSDT", S0, N, g => at(g, 136, { o: 100, h: 101.5, l: 99.5, c: 101 }));
series("BINANCE_UM:RSRAMPUSDT", S0, N, g => {
  if (g >= 136 && g <= 145) { const k = g - 135; return { o: 99 + k, h: 100.5 + k, l: 98.5 + k, c: 100 + k }; }
  return g >= 146 ? { o: 110, h: 111, l: 109, c: 110 } : null; });
const piv = g => at(g, 116, { o: 100, h: 105, l: 99, c: 100 }) || at(g, 136, { o: 100, h: 105.4, l: 99, c: 100 })
  || at(g, 137, { o: 101, h: 105.1, l: 100.5, c: 104.9 }) || at(g, 156, { o: 104, h: 105.2, l: 103.8, c: 104.2 })
  || { o: 100, h: Math.round((101.2 - 0.001 * g) * 1000) / 1000, l: 99, c: 100 };
series("BINANCE_UM:RSPIVUSDT", S0, N, piv);
series("BINANCE_UM:RSPIVCUSDT", S0, 138, piv);
series("BINANCE_UM:RSVOLUSDT", S0, N, g => { const r = 1 + 0.01 * g; return { o: 100, c: 100, h: 100 + r / 2, l: 100 - r / 2 }; });
const h1 = { 132: [100, 100.5, 99.6, 100.2], 133: [100.2, 100.6, 99.8, 100.4], 134: [100.4, 100.8, 100.0, 100.6], 135: [100.6, 101.0, 100.2, 100.8],
             136: [101, 101.5, 100.6, 100.8], 137: [100.8, 101.0, 100.2, 100.4], 138: [100.4, 100.6, 99.8, 100.0], 139: [100.0, 100.2, 99.0, 99.5] };
series("BINANCE_UM:RSH1EUSDT", S0, N, g => h1[g] ? { o: h1[g][0], h: h1[g][1], l: h1[g][2], c: h1[g][3] } : null);
series("BINANCE_UM:RSGAPUSDT", S0, N, g => (g === 136 ? { skip: true } : null));
series("BINANCE_UM:RSNSHUSDT", S0, N, null, { tag: "rs-abs", noShort: true });
series("BINANCE_UM:RSSHHUSDT", S0 + 96 * M, 96, null);
const LS = Date.parse("2026-09-01T00:00:00Z"), round2 = x => Math.round(x * 100) / 100;
series("BINANCE_UM:RSLONGUSDT", LS, 6048, g => { const c = round2(100 + 5 * Math.sin(g / 20)), o = g === 0 ? 100 : round2(100 + 5 * Math.sin((g - 1) / 20));
  return { o, c, h: round2(Math.max(o, c) + 0.5), l: round2(Math.min(o, c) - 0.5) }; });
print("seeded absolute RS fixtures");
'@
Invoke-RsMongo $seedAbs
```

Kiểm tra seed: `Invoke-RsMongo "print(d.instruments.countDocuments({tags:'rs-abs'}))"` → `16`.

### Fixture nến theo giờ hiện tại (`RS-I-SCAN-*`, `RS-I-TRK-*`)

Script tính `F = floor15(now)`, `L = F − 15 phút` (nến M15 đã đóng mới nhất), `HC = floorHour(now) − 1 giờ` (nến H1 đã đóng mới nhất), rồi dựng 192 nến M15 kết thúc ở `L`. Script in ra `L`, `HC`, `S` để người chạy ghi vào run log. **Chạy script này ngay trước nhóm case scan/tracker, và chạy lại nếu đồng hồ đã sang mốc 15 phút mới trước khi gọi scan** (khuyến nghị bắt đầu khi phút hiện tại chia 15 dư ≤ 8).

| Fixture | Instrument | Mẫu | Dùng cho |
|---|---|---|---|
| `RS-I-SCAN-ENG` | `BINANCE_UM:RSSCNUSDT` | nến `L−15m` = `100/101/99.5/100.8`, nến `L` = `101/101.5/99/99.5` (BEAR engulfing ở nến cuối) | `NEW_SIGNAL` |
| `RS-I-SCAN-FLAT` | `BINANCE_UM:RSSCFUSDT` | phẳng tới `L` | `NO_SIGNAL`, setup H1 |
| `RS-I-SCAN-STALE` | `BINANCE_UM:RSSCSUSDT` | như `RS-I-SCAN-ENG` nhưng kết thúc ở `L−15m`; `lastClosedOpenTime = L−15m` | `STALE_DATA` |
| `RS-I-SCAN-GAP` | `BINANCE_UM:RSSCGUSDT` | phẳng tới `L`, thiếu nến `HC+15m` | `DATA_GAP` |
| `RS-I-TRK-*` | `BINANCE_UM:RST*USDT` | nến sau nến tín hiệu `S = L − 12×15m` theo bảng signal bên dưới | Tracker |

Signal tracker được seed thẳng vào `signals` với `side=SELL`, `plan = {entry:NEXT_OPEN, refPrice:100, sl:102, tp:96, rr:2, maxBars:8, atr:2}`, `status=PENDING_ENTRY`, `outcome.state=WAITING` (trừ khi ghi khác). `j` là số nến sau nến tín hiệu (khung kích hoạt).

| Signal `_id` | Instrument | Setup | Nến tín hiệu | Nến sau tín hiệu (`o/h/l/c`) |
|---|---|---|---|---|
| `sig_rs_trk_win` | `RSTWINUSDT` | `RS_TRK_SELL@1` (M15) | `S` | j1 `99.8/100.5/99.0/99.2`; j2 `99.2/99.4/95.5/96.2` |
| `sig_rs_trk_los` | `RSTLOSUSDT` | `RS_TRK_SELL@1` | `S` | j1 `100.2/100.8/99.6/100.4`; j2 `100.4/102.5/100.1/102.2` |
| `sig_rs_trk_bot` | `RSTBOTUSDT` | `RS_TRK_SELL@1` | `S` | j1 `100/100.5/99.5/100`; j2 `100/102.5/95.5/99` |
| `sig_rs_trk_gap` | `RSTGAPUSDT` | `RS_TRK_SELL@1` | `S` | j1 `100/100.6/99.5/100.3`; j2 `100.3/101/100/100.8`; j3 `103/103.5/102.6/103.2` |
| `sig_rs_trk_inv` | `RSTINVUSDT` | `RS_TRK_SELL@1` | `S` | j1 `102.3/102.8/101.9/102.5` |
| `sig_rs_trk_tim` | `RSTTIMUSDT` | `RS_TRK_SELL@1` | `S` | phẳng; riêng j8 `100/101/99/100.1`, j9 `100.1/101/99/100.2` |
| `sig_rs_trk_opn` | `RSTOPNUSDT` | `RS_TRK_SELL@1` | `L−30m` | j1 `99.9/100.4/99.6/100.1`; j2 (= `L`) `100.1/100.6/99.7/100.0` |
| `sig_rs_trk_wai` | `RSTWAIUSDT` | `RS_TRK_SELL@1` | `L` | chưa có nến sau |
| `sig_rs_trk_dis` | `RSTDISUSDT` | `RS_TRK_DIS@1` (setup `DISABLED`) | `S` | như `sig_rs_trk_win` |
| `sig_rs_trk_ent` | `RSTENTUSDT` | `RS_TRK_SELL@1` | `S` | như `sig_rs_trk_win`; seed `status=ENTERED`, `outcome={state:OPEN, entryPrice:99.8, entryTime:S+15m}` |
| `sig_rs_trk_h1a` | `RSTH1AUSDT` | `RS_TRK_H1@1` (H1) | `Sh = HC − 3h` | H1 `Sh+1h` (4 nến M15) `99.8/100/99.4/99.6`, `99.6/99.9/99.4/99.7`, `99.7/99.9/99.5/99.6`, `99.6/99.8/99.4/99.6`; H1 `Sh+2h`: M15 #1 `99.6/99.9/95.5/96.5` (chạm TP), #2 `96.5/102.5/96.4/101` (chạm SL), #3 `101/101.2/100.5/100.8`, #4 `100.8/101/100.4/100.6` |
| `sig_rs_trk_h1b` | `RSTH1BUSDT` | `RS_TRK_H1@1` | `Sh` | như `h1a` nhưng H1 `Sh+2h`: #1 `99.6/102.5/99.5/101.8` (chạm SL), #2 `101.8/101.9/95.5/96.5` (chạm TP) |

```powershell
$seedRel = $rsLib + @'
const now = Date.now(), F = Math.floor(now / M) * M, L = F - M, HC = Math.floor(now / H) * H - H, N = 192, start = L - (N - 1) * M;
const rel = { tag: "rs-rel" };
const scanIds = ["BINANCE_UM:RSSCNUSDT", "BINANCE_UM:RSSCFUSDT", "BINANCE_UM:RSSCSUSDT", "BINANCE_UM:RSSCGUSDT"];
d.signals.deleteMany({ instrumentId: { $in: scanIds } });
d.scan_cursors.deleteMany({ _id: { $regex: "\\|BINANCE_UM:RSSC" } });
const eng = g => (g === N - 2 ? { o: 100, h: 101, l: 99.5, c: 100.8 } : g === N - 1 ? { o: 101, h: 101.5, l: 99, c: 99.5 } : null);
series("BINANCE_UM:RSSCNUSDT", start, N, eng, rel);
series("BINANCE_UM:RSSCFUSDT", start, N, null, rel);
series("BINANCE_UM:RSSCSUSDT", start - M, N, eng, rel);
series("BINANCE_UM:RSSCGUSDT", start, N, g => (start + g * M === HC + M ? { skip: true } : null), rel);
const S = L - 12 * M, gS = (S - start) / M, S2 = L - 2 * M, gS2 = (S2 - start) / M, Sh = HC - 3 * H;
const B = a => ({ o: a[0], h: a[1], l: a[2], c: a[3] });
const after = (gs, rows) => g => (rows[g - gs] ? B(rows[g - gs]) : null);
const win = { 1: [99.8, 100.5, 99.0, 99.2], 2: [99.2, 99.4, 95.5, 96.2] };
series("BINANCE_UM:RSTWINUSDT", start, N, after(gS, win), rel);
series("BINANCE_UM:RSTLOSUSDT", start, N, after(gS, { 1: [100.2, 100.8, 99.6, 100.4], 2: [100.4, 102.5, 100.1, 102.2] }), rel);
series("BINANCE_UM:RSTBOTUSDT", start, N, after(gS, { 1: [100, 100.5, 99.5, 100], 2: [100, 102.5, 95.5, 99] }), rel);
series("BINANCE_UM:RSTGAPUSDT", start, N, after(gS, { 1: [100, 100.6, 99.5, 100.3], 2: [100.3, 101, 100, 100.8], 3: [103, 103.5, 102.6, 103.2] }), rel);
series("BINANCE_UM:RSTINVUSDT", start, N, after(gS, { 1: [102.3, 102.8, 101.9, 102.5] }), rel);
series("BINANCE_UM:RSTTIMUSDT", start, N, after(gS, { 8: [100, 101, 99, 100.1], 9: [100.1, 101, 99, 100.2] }), rel);
series("BINANCE_UM:RSTOPNUSDT", start, N, after(gS2, { 1: [99.9, 100.4, 99.6, 100.1], 2: [100.1, 100.6, 99.7, 100.0] }), rel);
series("BINANCE_UM:RSTWAIUSDT", start, N, null, rel);
series("BINANCE_UM:RSTDISUSDT", start, N, after(gS, win), rel);
series("BINANCE_UM:RSTENTUSDT", start, N, after(gS, win), rel);
const gh = (Sh + H - start) / M;
const h1Entry = { 0: [99.8, 100, 99.4, 99.6], 1: [99.6, 99.9, 99.4, 99.7], 2: [99.7, 99.9, 99.5, 99.6], 3: [99.6, 99.8, 99.4, 99.6] };
const h1a = Object.assign({}, h1Entry, { 4: [99.6, 99.9, 95.5, 96.5], 5: [96.5, 102.5, 96.4, 101], 6: [101, 101.2, 100.5, 100.8], 7: [100.8, 101, 100.4, 100.6] });
const h1b = Object.assign({}, h1Entry, { 4: [99.6, 102.5, 99.5, 101.8], 5: [101.8, 101.9, 95.5, 96.5], 6: [96.5, 97, 96.2, 96.6], 7: [96.6, 97, 96.3, 96.5] });
series("BINANCE_UM:RSTH1AUSDT", start, N, g => (h1a[g - gh] ? B(h1a[g - gh]) : null), rel);
series("BINANCE_UM:RSTH1BUSDT", start, N, g => (h1b[g - gh] ? B(h1b[g - gh]) : null), rel);
const DOW = ["SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT"];
function sig(id, inst, code, tf, barMs, extra) {
  const bt = new Date(barMs);
  d.signals.replaceOne({ _id: id }, Object.assign({ _id: id, setup: { code, version: 1 }, instrumentId: inst, triggerTimeframe: tf,
    barTime: bt, side: "SELL", facts: {}, plan: { entry: "NEXT_OPEN", refPrice: 100, sl: 102, tp: 96, rr: 2, maxBars: 8, atr: 2 },
    context: { htfTrend: null, volRegime: null, hourUtc: bt.getUTCHours(), dow: DOW[bt.getUTCDay()] }, status: "PENDING_ENTRY",
    outcome: { state: "WAITING", entryPrice: null, entryTime: null, exitPrice: null, exitTime: null, r: null, mfeR: null, maeR: null },
    createdByJobRun: null, correlationId: null, createdAt: new Date(barMs + 60000), updatedAt: new Date(barMs + 60000) }, extra || {}), { upsert: true });
}
for (const [s, inst] of [["win", "RSTWINUSDT"], ["los", "RSTLOSUSDT"], ["bot", "RSTBOTUSDT"], ["gap", "RSTGAPUSDT"], ["inv", "RSTINVUSDT"], ["tim", "RSTTIMUSDT"]])
  sig("sig_rs_trk_" + s, "BINANCE_UM:" + inst, "RS_TRK_SELL", "M15", S);
sig("sig_rs_trk_opn", "BINANCE_UM:RSTOPNUSDT", "RS_TRK_SELL", "M15", S2);
sig("sig_rs_trk_wai", "BINANCE_UM:RSTWAIUSDT", "RS_TRK_SELL", "M15", L);
sig("sig_rs_trk_dis", "BINANCE_UM:RSTDISUSDT", "RS_TRK_DIS", "M15", S);
sig("sig_rs_trk_ent", "BINANCE_UM:RSTENTUSDT", "RS_TRK_SELL", "M15", S, { status: "ENTERED",
  outcome: { state: "OPEN", entryPrice: 99.8, entryTime: new Date(S + M), exitPrice: null, exitTime: null, r: null, mfeR: null, maeR: null } });
sig("sig_rs_trk_h1a", "BINANCE_UM:RSTH1AUSDT", "RS_TRK_H1", "H1", Sh);
sig("sig_rs_trk_h1b", "BINANCE_UM:RSTH1BUSDT", "RS_TRK_H1", "H1", Sh);
print(JSON.stringify({ L: new Date(L).toISOString(), HC: new Date(HC).toISOString(), S: new Date(S).toISOString(), Sh: new Date(Sh).toISOString() }));
'@
Invoke-RsMongo $seedRel
```

### Signal cho API đọc (`RS-SIG-LIST`)

Các signal đã kết thúc nên tracker không chạm tới. Setup `RS_LIST_A`, `RS_LIST_B` không cần tồn tại.

| `_id` | Setup | Instrument | `barTime` | `status` | `outcome.state` / `r` |
|---|---|---|---|---|---|
| `sig_rs_list_1` | `RS_LIST_A@1` | `BINANCE_UM:BTCUSDT` | `2026-11-02T10:00:00Z` | `EXPIRED` | `WIN` / 2.0 |
| `sig_rs_list_2` | `RS_LIST_A@1` | `BINANCE_UM:ETHUSDT` | `2026-11-02T11:00:00Z` | `EXPIRED` | `LOSS` / −1.0 |
| `sig_rs_list_3` | `RS_LIST_A@1` | `BINANCE_UM:BTCUSDT` | `2026-11-03T10:00:00Z` | `EXPIRED` | `TIME_EXIT` / 0.3 |
| `sig_rs_list_4` | `RS_LIST_B@2` | `BINANCE_UM:SOLUSDT` | `2026-11-04T09:00:00Z` | `EXPIRED` | `WIN` / 1.5 |
| `sig_rs_list_5` | `RS_LIST_B@2` | `BINANCE_UM:BTCUSDT` | `2026-11-05T09:00:00Z` | `ENTERED` | `LOSS` / −1.0 |

```powershell
Invoke-RsMongo @'
const rows = [["sig_rs_list_1", "RS_LIST_A", 1, "BTCUSDT", "2026-11-02T10:00:00Z", "EXPIRED", "WIN", 2.0],
  ["sig_rs_list_2", "RS_LIST_A", 1, "ETHUSDT", "2026-11-02T11:00:00Z", "EXPIRED", "LOSS", -1.0],
  ["sig_rs_list_3", "RS_LIST_A", 1, "BTCUSDT", "2026-11-03T10:00:00Z", "EXPIRED", "TIME_EXIT", 0.3],
  ["sig_rs_list_4", "RS_LIST_B", 2, "SOLUSDT", "2026-11-04T09:00:00Z", "EXPIRED", "WIN", 1.5],
  ["sig_rs_list_5", "RS_LIST_B", 2, "BTCUSDT", "2026-11-05T09:00:00Z", "ENTERED", "LOSS", -1.0]];
for (const [id, code, v, sym, t, status, state, r] of rows) {
  const bt = new Date(t);
  d.signals.replaceOne({ _id: id }, { _id: id, setup: { code, version: v }, instrumentId: "BINANCE_UM:" + sym, triggerTimeframe: "H1",
    barTime: bt, side: "SELL", facts: {}, plan: { entry: "NEXT_OPEN", refPrice: 100, sl: 102, tp: 96, rr: 2, maxBars: 8, atr: 2 },
    context: { htfTrend: "DOWN", volRegime: "MID", hourUtc: bt.getUTCHours(), dow: ["SUN","MON","TUE","WED","THU","FRI","SAT"][bt.getUTCDay()] },
    status, outcome: { state, entryPrice: 100, entryTime: new Date(bt.getTime() + 3600000), exitPrice: 100 - 2 * r,
      exitTime: new Date(bt.getTime() + 4 * 3600000), r, mfeR: Math.max(r, 0.1), maeR: -0.2 },
    createdByJobRun: "rs-list-run", correlationId: "rs-list-corr", createdAt: new Date(bt.getTime() + 3600000), updatedAt: new Date(bt.getTime() + 4 * 3600000) }, { upsert: true });
}
print(d.signals.countDocuments({ _id: /^sig_rs_list_/ }));
'@
```

### Rule và setup mẫu (`RS-R-*`, `RS-S-*`)

Khối sau ghi các body JSON đầy đủ vào `$fx`. Case dùng `Get-RsFx '<tên file>'` để gửi. Body `POST /v1/rules` và `POST /v1/rules/validate` cùng dạng `{code,name,description,concepts,spec}` (chốt 2026-12-06: body giống `POST /rules`). Body `POST /v1/setups` và `POST /v1/setups/validate` cùng dạng §7.4 bỏ các trường server tự sinh.

```powershell
$rsJson = [ordered]@{
'rule-bear-eng.json' = @'
{ "code": "RS_BEAR_ENGULFING", "name": "RS nến nhấn chìm giảm", "description": "E2E RS", "concepts": ["reversal_bearish"],
  "spec": { "kind": "ATOMIC", "evaluator": "CANDLE_ENGULFING", "params": { "direction": "BEAR", "minBodyRatio": 1.2, "minBodyAtr": 0.5 } } }
'@
'rule-bear-pin.json' = @'
{ "code": "RS_BEAR_PIN_BAR", "name": "RS pin bar giảm", "description": "E2E RS", "concepts": ["reversal_bearish"],
  "spec": { "kind": "ATOMIC", "evaluator": "CANDLE_PIN_BAR", "params": { "direction": "BEAR", "minWickBodyRatio": 2.0, "maxBodyRangeRatio": 0.3, "minRangeAtr": 2.0 } } }
'@
'rule-touch-res.json' = @'
{ "code": "RS_TOUCH_RES_PIVOT", "name": "RS chạm kháng cự pivot", "description": "E2E RS", "concepts": ["resistance", "level_touch"],
  "spec": { "kind": "ATOMIC", "evaluator": "PIVOT_LEVEL_TOUCH", "params": { "levelType": "RESISTANCE", "pivotLeft": 2, "pivotRight": 2,
            "lookbackBars": 50, "minTouches": 2, "zoneWidthAtr": 0.5, "touchMode": "WICK" } } }
'@
'rule-sess-all.json' = @'
{ "code": "RS_ARCH_SESS", "name": "RS mọi giờ", "description": "E2E RS, luôn khớp", "concepts": ["session"],
  "spec": { "kind": "ATOMIC", "evaluator": "SESSION_TIME", "params": { "hoursUtc": [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23],
            "daysOfWeek": ["MON","TUE","WED","THU","FRI","SAT","SUN"] } } }
'@
'rule-bad-range.json' = @'
{ "code": "RS_BAD_RANGE", "name": "RS sai khoảng", "description": "E2E RS", "concepts": ["resistance"],
  "spec": { "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "rej", "rule": { "kind": "SEQUENCE", "steps": [
      { "alias": "touch", "rule": { "kind": "ATOMIC", "evaluator": "PIVOT_LEVEL_TOUCH", "params": { "levelType": "RESISTANCE",
        "pivotLeft": 2, "pivotRight": 2, "lookbackBars": 40, "minTouches": 2, "zoneWidthAtr": 0.5, "touchMode": "WICK" } } } ] } } ] } }
'@
'rule-bad-multi.json' = @'
{ "code": "RS_BAD_MULTI", "name": "RS nhiều lỗi", "description": "E2E RS", "concepts": ["trend"],
  "spec": { "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "rej", "rule": { "kind": "SEQUENCE", "steps": [
      { "alias": "touch", "rule": { "kind": "ATOMIC", "evaluator": "PIVOT_LEVEL_TOUCH", "params": { "levelType": "RESISTANCE",
        "pivotLeft": 2, "pivotRight": 2, "lookbackBars": 40, "minTouches": 2, "zoneWidthAtr": 0.5, "touchMode": "WICK" } } } ] } },
    { "alias": "x", "rule": { "kind": "ATOMIC", "evaluator": "MA_MA", "params": { "maType": "SMA", "fastPeriod": 30, "slowPeriod": 25, "mode": "FAST_ABOVE" } } },
    { "alias": "x", "rule": { "kind": "ATOMIC", "evaluator": "SESSION_TIME", "params": { "hoursUtc": [8] } } } ] } }
'@
'setup-sell-eng.json' = @'
{ "code": "RS_SELL_ENG", "side": "SELL", "triggerTimeframe": "M15",
  "universe": { "instruments": ["BINANCE_UM:RSENGUSDT", "BINANCE_UM:RSFLATUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "eng", "rule": { "kind": "REF", "ref": "RS_BEAR_ENGULFING", "version": 1 } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "FACT", "fact": "eng.high", "bufferAtr": 0.25 },
  "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 1 }
'@
'setup-scan-eng.json' = @'
{ "code": "RS_SCAN_ENG", "side": "SELL", "triggerTimeframe": "M15",
  "universe": { "instruments": ["BINANCE_UM:RSSCNUSDT", "BINANCE_UM:RSSCFUSDT", "BINANCE_UM:RSSCSUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "eng", "rule": { "kind": "ATOMIC", "evaluator": "CANDLE_ENGULFING", "params": { "direction": "BEAR", "minBodyRatio": 1.2, "minBodyAtr": 0.5 } } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "FACT", "fact": "eng.high", "bufferAtr": 0.25 },
  "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 8 }
'@
'setup-scan-guard.json' = @'
{ "code": "RS_SCAN_GUARD", "side": "SELL", "triggerTimeframe": "M15",
  "universe": { "instruments": ["BINANCE_UM:RSSCNUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "eng", "rule": { "kind": "ATOMIC", "evaluator": "CANDLE_ENGULFING", "params": { "direction": "BEAR", "minBodyRatio": 1.2, "minBodyAtr": 0.5 } } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "FACT", "fact": "eng.high", "bufferAtr": 0.25 },
  "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 1.5, "maxSlAtr": 5.0 }, "signalExpiryBars": 8 }
'@
'setup-scan-h1.json' = @'
{ "code": "RS_SCAN_H1", "side": "SELL", "triggerTimeframe": "H1",
  "universe": { "instruments": ["BINANCE_UM:RSSCFUSDT", "BINANCE_UM:RSSCGUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "sess", "rule": { "kind": "ATOMIC", "evaluator": "SESSION_TIME", "params": { "hoursUtc": [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23] } } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "ATR", "atrMult": 1.0 }, "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 4 }
'@
'setup-scan-arch.json' = @'
{ "code": "RS_SCAN_ARCH", "side": "SELL", "triggerTimeframe": "M15",
  "universe": { "instruments": ["BINANCE_UM:RSSCFUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "sess", "rule": { "kind": "REF", "ref": "RS_ARCH_SESS", "version": 1 } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "ATR", "atrMult": 1.0 }, "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 4 }
'@
'setup-trk-sell.json' = @'
{ "code": "RS_TRK_SELL", "side": "SELL", "triggerTimeframe": "M15",
  "universe": { "instruments": ["BINANCE_UM:RSTWINUSDT", "BINANCE_UM:RSTLOSUSDT", "BINANCE_UM:RSTBOTUSDT", "BINANCE_UM:RSTGAPUSDT",
    "BINANCE_UM:RSTINVUSDT", "BINANCE_UM:RSTTIMUSDT", "BINANCE_UM:RSTOPNUSDT", "BINANCE_UM:RSTWAIUSDT", "BINANCE_UM:RSTENTUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "sess", "rule": { "kind": "ATOMIC", "evaluator": "SESSION_TIME", "params": { "hoursUtc": [0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23] } } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "ATR", "atrMult": 1.0 }, "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 1 }
'@
'setup-noshort.json' = @'
{ "code": "RS_NOSHORT", "side": "SELL", "triggerTimeframe": "M15",
  "universe": { "instruments": ["BINANCE_UM:RSNSHUSDT"] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "eng", "rule": { "kind": "ATOMIC", "evaluator": "CANDLE_ENGULFING", "params": { "direction": "BEAR", "minBodyRatio": 1.2, "minBodyAtr": 0.5 } } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "ATR", "atrMult": 1.0 }, "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 1 }
'@
'preview-and-ramp.json' = @'
{ "spec": { "kind": "RULE", "rule": { "alias": "root", "rule": { "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "trend", "rule": { "kind": "ATOMIC", "evaluator": "HTF_TREND", "timeframe": "M15",
      "params": { "maType": "SMA", "period": 20, "direction": "UP", "minDistanceAtr": 2.0 } } },
    { "alias": "slope", "rule": { "kind": "ATOMIC", "evaluator": "MA_SLOPE", "timeframe": "M15",
      "params": { "maType": "SMA", "period": 5, "slopeBars": 3, "direction": "UP", "minSlopeAtr": 0.5 } } } ] } } },
  "instrumentId": "BINANCE_UM:RSRAMPUSDT", "from": "2026-11-02T00:00:00Z", "to": "2026-11-02T23:59:59Z" }
'@
'preview-setup-h1eng.json' = @'
{ "spec": { "kind": "SETUP", "setup": { "code": "RS_PV_H1ENG", "side": "SELL", "triggerTimeframe": "M15",
    "universe": { "instruments": ["BINANCE_UM:RSH1EUSDT"] },
    "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
      { "alias": "eng", "rule": { "kind": "ATOMIC", "evaluator": "CANDLE_ENGULFING", "timeframe": "H1",
        "params": { "direction": "BEAR", "minBodyRatio": 1.2, "minBodyAtr": 0.5 } } } ] },
    "entry": { "type": "NEXT_OPEN" }, "stopLoss": { "type": "ATR", "atrMult": 1.0 }, "takeProfit": { "type": "RR", "ratio": 2.0 },
    "timeExit": { "maxBars": 8 }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 1 } },
  "instrumentId": "BINANCE_UM:RSH1EUSDT", "from": "2026-11-02T00:00:00Z", "to": "2026-11-02T23:59:59Z" }
'@
}
foreach ($k in $rsJson.Keys) { [IO.File]::WriteAllText((Join-Path $fx $k), $rsJson[$k]) }
```

Biến thể được tạo bằng cách sửa JSON trong PowerShell, ví dụ setup `RS_TRK_H1` (khung H1, universe `RSTH1AUSDT`, `RSTH1BUSDT`, `signalExpiryBars` 4) và `RS_TRK_DIS` (universe `RSTDISUSDT`):

```powershell
$trk = Get-RsFx 'setup-trk-sell.json' | ConvertFrom-Json
$trk.code = 'RS_TRK_H1'; $trk.triggerTimeframe = 'H1'; $trk.signalExpiryBars = 4
$trk.universe.instruments = @('BINANCE_UM:RSTH1AUSDT', 'BINANCE_UM:RSTH1BUSDT')
[IO.File]::WriteAllText((Join-Path $fx 'setup-trk-h1.json'), ($trk | ConvertTo-Json -Depth 20))
$trk.code = 'RS_TRK_DIS'; $trk.triggerTimeframe = 'M15'; $trk.signalExpiryBars = 1; $trk.universe.instruments = @('BINANCE_UM:RSTDISUSDT')
[IO.File]::WriteAllText((Join-Path $fx 'setup-trk-dis.json'), ($trk | ConvertTo-Json -Depth 20))
```

### Chuyển trạng thái setup và rule trực tiếp trong DB

Duyệt setup thuộc P2 nên P1 đưa setup về `APPROVED`/`DISABLED` bằng lệnh DB sau khi tạo nháp qua API:

```powershell
Invoke-RsMongo "d.setups.updateMany({_id:{`$in:['RS_SCAN_ENG@1','RS_SCAN_GUARD@1','RS_SCAN_H1@1','RS_SCAN_ARCH@1','RS_TRK_SELL@1','RS_TRK_H1@1']}},{`$set:{status:'APPROVED'}}); d.setups.updateOne({_id:'RS_TRK_DIS@1'},{`$set:{status:'DISABLED'}}); printjson(d.setups.find({},{status:1}).toArray())"
```

Vòng tham chiếu `REF` không tạo được qua API vì phiên bản bất biến; seed thẳng hai rule trỏ nhau (`RS-R-CYCLE`):

```powershell
Invoke-RsMongo @'
for (const [a, b] of [["RS_CYC_A", "RS_CYC_B"], ["RS_CYC_B", "RS_CYC_A"]])
  d.rules.replaceOne({ _id: a + "@1" }, { _id: a + "@1", code: a, version: 1, name: a, description: "E2E RS cycle", concepts: ["trend"],
    status: "ACTIVE", origin: { by: "USER" }, spec: { kind: "REF", ref: b, version: 1 }, createdAt: new Date(), createdBy: "rs-e2e" }, { upsert: true });
'@
```

Signal `PENDING_ENTRY` có sẵn cho case `ALREADY_SIGNALED` (`RS-SIG-PENDING`), chạy sau `$seedRel` trong cùng mốc 15 phút:

```powershell
Invoke-RsMongo @'
const M = 900000, L = Math.floor(Date.now() / M) * M - M, bt = new Date(L - 2 * M);
d.signals.replaceOne({ _id: "sig_rs_scan_pending" }, { _id: "sig_rs_scan_pending", setup: { code: "RS_SCAN_ENG", version: 1 },
  instrumentId: "BINANCE_UM:RSSCNUSDT", triggerTimeframe: "M15", barTime: bt, side: "SELL", facts: {},
  plan: { entry: "NEXT_OPEN", refPrice: 100, sl: 102, tp: 96, rr: 2, maxBars: 8, atr: 2 },
  context: { htfTrend: null, volRegime: null, hourUtc: bt.getUTCHours(), dow: ["SUN","MON","TUE","WED","THU","FRI","SAT"][bt.getUTCDay()] },
  status: "PENDING_ENTRY", outcome: { state: "WAITING", entryPrice: null, entryTime: null, exitPrice: null, exitTime: null, r: null, mfeR: null, maeR: null },
  createdByJobRun: null, correlationId: null, createdAt: new Date(), updatedAt: new Date() }, { upsert: true });
print(bt.toISOString());
'@
```

### WireMock cho `tick` (`RS-WM-*`)

- `RS-WM-KLINES-EMPTY`: `GET /fapi/v1/klines` (mọi `symbol`) trả `200` với body `[]`; `GET /fapi/v1/exchangeInfo` trả các symbol `RSSC*`, `RST*` ở trạng thái `TRADING`, `contractType=PERPETUAL`. Dùng khi các instrument `rs-rel` đã có nến tới `L`, nên sync không có gì mới.
- `RS-WM-KLINES-500`: `GET /fapi/v1/klines` trả `500` cho mọi symbol (để sync rơi vào quy tắc 503 của marketdata §10.3).

```powershell
$wm = if ($env:RS_WIREMOCK_URL) { $env:RS_WIREMOCK_URL.TrimEnd('/') } else { 'http://localhost:8089' }
$stub = '{"request":{"method":"GET","urlPath":"/fapi/v1/klines"},"response":{"status":200,"headers":{"Content-Type":"application/json"},"body":"[]"}}'
$f = Join-Path $fx 'wm-klines-empty.json'; [IO.File]::WriteAllText($f, $stub)
curl.exe -s -X POST "$wm/__admin/mappings" -H "Content-Type: application/json" --data-binary "@$f"
```

Trước mọi case `tick`, tắt các fixture tuyệt đối để sync không cố bù dữ liệu tháng 11: `Invoke-RsMongo "d.instruments.updateMany({tags:'rs-abs'},{`$set:{active:false}})"`. Bật lại bằng `active:true` trước khi chạy lại case preview.

### Dọn dữ liệu

```powershell
Invoke-RsMongo "for (const n of ['rules','setups','signals','scan_cursors','instruments','candles_m15','candles_live','locks','audit_log']) d.getCollection(n).deleteMany({}); print('cleaned')"
Remove-Item -Recurse -Force $fx
```

## 30. Backtest (`BT-*`)

Nhóm 30 dùng database riêng `trade-bot-mcrs-e2e-backtest` và **không** chạy seed nền BTC/ETH/SOL. Mọi giá trị mong đợi trong `30-backtest.md` tính tay từ chuỗi nến dưới đây bằng `Measure-BtOracle`; sửa chuỗi thì phải tính lại.

### Token, biến môi trường

- `BT_TOKEN_VIEWER`, `BT_TOKEN_OPERATOR`, `BT_TOKEN_ADMIN`, `BT_TOKEN_AI`, `BT_TOKEN_SERVICE`: JWT các vai trò trong bảng "User test và token"; có thể gán bằng giá trị `RS_TOKEN_*` cùng vai trò. Lấy bằng `Get-TradebotUserToken` / `Get-TradebotClientToken` ([01-local-environment.md](01-local-environment.md)); secret client chỉ ở biến môi trường của runner.
- `BT_MONGODB_URI` (mặc định `mongodb://127.0.0.1:27017`), `BT_MONGODB_DB` (mặc định `trade-bot-mcrs-e2e-backtest`). Service chạy với `MONGODB_DB` bằng database này.
- `BT_AI_JOB_ID` (mặc định `aij_bt_explore`): chỉ dùng khi P3 guard đã có.

### Hàm dùng chung

Chạy một lần mỗi phiên PowerShell:

```powershell
$base = if ($env:TRADEBOT_BASE_URL) { $env:TRADEBOT_BASE_URL.TrimEnd('/') } else { 'http://localhost:8080/trade-bot-mcrs' }
$dbName = if ($env:BT_MONGODB_DB) { $env:BT_MONGODB_DB } else { 'trade-bot-mcrs-e2e-backtest' }
$mongoUri = if ($env:BT_MONGODB_URI) { $env:BT_MONGODB_URI } else { 'mongodb://127.0.0.1:27017' }
$btAiJob = if ($env:BT_AI_JOB_ID) { $env:BT_AI_JOB_ID } else { 'aij_bt_explore' }
if ($dbName -notlike 'trade-bot-mcrs-e2e*') { throw "Refusing to use non-E2E database: $dbName" }
$fx = Join-Path $env:TEMP 'bt-fx'; New-Item -ItemType Directory -Force $fx | Out-Null

function Write-BtFile([string]$Name, [string]$Text) { $f = Join-Path $fx $Name; [IO.File]::WriteAllText($f, $Text); $f }
function Get-BtFx([string]$Name) { [IO.File]::ReadAllText((Join-Path $fx $Name)) }
# Trả nguyên response (kèm header) như Send-Rs.
function Send-Bt([string]$Method, [string]$Path, [string]$Token, [string]$Json, [hashtable]$Headers) {
  $a = @('-s', '-i', '-X', $Method, "$base$Path")
  if ($Token) { $a += @('-H', "Authorization: Bearer $Token") }
  if ($Headers) { foreach ($k in $Headers.Keys) { $a += @('-H', "${k}: $($Headers[$k])") } }
  if ($Json) { $f = Write-BtFile ('body-' + [guid]::NewGuid() + '.json') $Json; $a += @('-H', 'Content-Type: application/json', '--data-binary', "@$f") }
  & curl.exe @a
}
# Trả {Status, Body} với Body đã parse JSON (nếu được).
function Invoke-BtApi([string]$Method, [string]$Path, [string]$Token, [string]$Json, [hashtable]$Headers) {
  $a = @('-s', '-w', "`n%{http_code}", '-X', $Method, "$base$Path")
  if ($Token) { $a += @('-H', "Authorization: Bearer $Token") }
  if ($Headers) { foreach ($k in $Headers.Keys) { $a += @('-H', "${k}: $($Headers[$k])") } }
  if ($Json) { $f = Write-BtFile ('body-' + [guid]::NewGuid() + '.json') $Json; $a += @('-H', 'Content-Type: application/json', '--data-binary', "@$f") }
  $out = @(& curl.exe @a)
  $code = [int]$out[-1]
  $text = if ($out.Count -gt 1) { $out[0..($out.Count - 2)] -join "`n" } else { '' }
  $body = $null; if ($text) { try { $body = $text | ConvertFrom-Json } catch { $body = $text } }
  [pscustomobject]@{ Status = $code; Body = $body }
}
# Lời gọi bằng token AI; thêm X-AI-Job-Id (bắt buộc khi P3 guard đã có).
function Send-BtAi([string]$Method, [string]$Path, [string]$Json) {
  Invoke-BtApi $Method $Path $env:BT_TOKEN_AI $Json @{ 'X-AI-Job-Id' = $btAiJob }
}
function Invoke-BtMongo([string]$Js) {
  $f = Write-BtFile ('q-' + [guid]::NewGuid() + '.js') ("const d = db.getSiblingDB('$dbName');`n" + $Js)
  mongosh $mongoUri --quiet --file $f
}
function New-BtExperiment([string]$Json, [string]$Token = $env:BT_TOKEN_ADMIN) {
  $r = Invoke-BtApi POST /v1/experiments $Token $Json
  if ($r.Status -ne 201) { throw "create experiment: HTTP $($r.Status) $($r.Body | ConvertTo-Json -Depth 6)" }
  $r.Body.data.id
}
function New-BtRun([string]$ExperimentId, [string]$Json, [string]$Token = $env:BT_TOKEN_ADMIN) {
  $r = Invoke-BtApi POST "/v1/experiments/$ExperimentId/runs" $Token $Json
  if ($r.Status -ne 202) { throw "create run: HTTP $($r.Status) $($r.Body | ConvertTo-Json -Depth 6)" }
  $r.Body.data.runId
}
# Chờ run tới trạng thái mong muốn; trả data của GET /runs/{id}.
function Wait-BtRun([string]$RunId, [string]$Status = 'DONE', [int]$Seconds = 300) {
  $until = (Get-Date).AddSeconds($Seconds)
  do {
    $r = Invoke-BtApi GET "/v1/runs/$RunId" $env:BT_TOKEN_VIEWER
    $s = $r.Body.data.status
    if ($s -eq $Status) { return $r.Body.data }
    if ($s -in @('DONE', 'FAILED', 'CANCELLED') -and $s -ne $Status) { throw "Run $RunId ended $s (expected $Status): $($r.Body.data.error | ConvertTo-Json -Compress)" }
    Start-Sleep -Seconds 2
  } while ((Get-Date) -lt $until)
  throw "Run $RunId not $Status after ${Seconds}s (last: $s, progress: $($r.Body.data.progress | ConvertTo-Json -Compress))"
}
function Set-BtRunStatus([string]$RunId, [string]$Status) {
  $fin = if ($Status -in @('QUEUED', 'RUNNING')) { 'null' } else { 'new Date()' }
  Invoke-BtMongo "d.backtest_runs.updateOne({_id:'$RunId'},{`$set:{status:'$Status', finishedAt:$fin}})"
}
# Run "ma": RUNNING, lease còn 1 giờ, owner không tồn tại → runner không claim; dùng cho giới hạn đồng thời và run chưa xong.
function New-BtGhostRun([string]$ExperimentId, [string]$RunId, [string]$Mode = 'QUICK') {
  Invoke-BtMongo @"
const now = new Date();
d.backtest_runs.replaceOne({ _id: '$RunId' }, { _id: '$RunId', experimentId: '$ExperimentId', setup: { code: 'BT_SELL_MON', version: 1 },
  mode: '$Mode', universe: ['BINANCE_UM:BTPAUSDT','BINANCE_UM:BTPBUSDT','BINANCE_UM:BTPCUSDT','BINANCE_UM:BTPDUSDT','BINANCE_UM:BTPEUSDT'],
  period: { from: '2024-01-01', to: '2024-03-31' }, searchSpace: {}, seed: 42, status: 'RUNNING',
  lease: { owner: 'ghost-node', until: new Date(now.getTime() + 3600000) }, attempts: 0, cancelRequested: false,
  progress: { phase: 'GHOST', pct: 1 }, engineVersion: '1.0.0', dataFingerprint: 'ghost', result: null, error: null,
  aiJobId: null, createdAt: now, createdBy: 'bt-e2e', startedAt: now, finishedAt: null }, { upsert: true });
"@
}
# Run có lease đã hết hạn, owner chết; $Attempts = số lần đã requeue.
function New-BtStaleRun([string]$ExperimentId, [string]$RunId, [int]$Attempts) {
  New-BtGhostRun $ExperimentId $RunId 'QUICK' | Out-Null
  Invoke-BtMongo "d.backtest_runs.updateOne({_id:'$RunId'},{`$set:{'lease.owner':'dead-node','lease.until':new Date(Date.now()-60000), attempts:$Attempts}})"
}
# Run DONE không có lệnh (BT-083). Trường result phải sửa theo entity P2 thật khi code xong.
function New-BtEmptyRun([string]$RunId) {
  Invoke-BtMongo @"
const now = new Date();
const empty = { trades: 0, winRatePct: 0, expectancyR: 0, totalR: 0, profitFactor: 0, cagrPct: 0, maxDrawdownPct: 0, calmar: 0,
  longestLosingStreak: 0, avgBarsHeld: 0, exitReasons: {}, perYear: [] };
d.backtest_runs.replaceOne({ _id: '$RunId' }, { _id: '$RunId', experimentId: 'exp_bt_none', setup: { code: 'BT_EMPTY', version: 1 },
  mode: 'QUICK', universe: [], period: { from: '2024-01-01', to: '2024-01-02' }, searchSpace: {}, seed: 42, status: 'DONE',
  lease: null, attempts: 0, progress: { phase: 'DONE', pct: 100 }, engineVersion: '1.0.0', dataFingerprint: 'empty',
  result: { portfolio: empty, perInstrument: [], perYear: [], perWindow: [], verdict: { pass: false, checks: [], warnings: [] } },
  error: null, createdAt: now, createdBy: 'bt-e2e', startedAt: now, finishedAt: now }, { upsert: true });
"@
}
# So result của hai run theo JSON sắp khoá (BT-059). In 'EQUAL' hoặc đường dẫn khác đầu tiên.
function Compare-BtResult([string]$RunA, [string]$RunB) {
  Invoke-BtMongo @"
function canon(x) { if (Array.isArray(x)) return x.map(canon); if (x && typeof x === 'object' && !(x instanceof Date)) {
  const o = {}; for (const k of Object.keys(x).sort()) if (k !== 'runId') o[k] = canon(x[k]); return o; } return x; }
function diff(a, b, p) { const ja = JSON.stringify(a), jb = JSON.stringify(b); if (ja === jb) return null;
  if (a && b && typeof a === 'object' && typeof b === 'object') { for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const r = diff(a[k], b[k], p + '.' + k); if (r) return r; } }
  return p + ': ' + ja + ' != ' + jb; }
const a = canon(d.backtest_runs.findOne({ _id: '$RunA' }).result), b = canon(d.backtest_runs.findOne({ _id: '$RunB' }).result);
print(diff(a, b, 'result') || 'EQUAL');
"@
}
# Job AI RUNNING cho guard P3 (chỉ khi P3 đã có). Giới hạn rộng để không vướng quota.
function New-BtAiJob([string]$ExperimentId, [int]$Backtests = 200) {
  Invoke-BtMongo @"
const now = new Date();
d.ai_jobs.replaceOne({ _id: '$btAiJob' }, { _id: '$btAiJob', type: 'EXPLORE_IDEA', target: { experimentId: '$ExperimentId' },
  targetKey: 'SEED:$btAiJob', note: null, status: 'RUNNING', playbook: { code: 'EXPLORE_IDEA', version: 1 },
  limits: { apiCalls: 2000, backtests: $Backtests, timeoutMinutes: 240 }, usage: { apiCalls: 0, backtests: 0 },
  agentTaskId: 'task_seed_bt', lastStep: null, result: null, resultLinks: [], errorCode: null, errorMessage: null,
  createdBy: { id: 'bt-e2e', name: 'bt-e2e', type: 'USER' }, createdAt: now, startedAt: now, finishedAt: null,
  deadlineAt: new Date(now.getTime() + 240 * 60000), logSeq: 0 }, { upsert: true });
"@
}
```

### Seed nến (`$btSeedCandles`)

Ghi thẳng document ngày (96 slot, slot = `HH×4 + MM/15`). Mất khoảng 1–3 phút (≈ 22 000 document).

```powershell
$btSeedCandles = @'
const DAY = 86400000, BASE = Date.parse("2020-01-06T00:00:00Z");
function kindOf(pattern, w) {
  if (pattern === "Q") return (w % 10) < 5 ? "L" : "W";
  return ["W", "L", "T"][w % 3];
}
function btInstrument(id, fromDay, toDay, feeBps, slippageBps) {
  d.instruments.replaceOne({ _id: id }, { _id: id, source: "BINANCE_UM", symbol: id.split(":")[1], assetClass: "CRYPTO",
    contract: "PERP_USDT", active: true,
    exchange: { status: "TRADING", onboardDate: new Date(fromDay + "T00:00:00Z"), deliveryDate: null, tickSize: 0.01, stepSize: 0.001, refreshedAt: new Date() },
    feeBps, slippageBps, allowShort: true,
    syncState: { status: "READY", historyStart: new Date(fromDay + "T00:00:00Z"), lastClosedOpenTime: new Date(toDay + "T23:45:00Z"),
      backfill: { monthsTotal: 1, monthsDone: 1, phase: "API_TAIL", lease: null, attempts: 0 }, lastSyncAt: new Date(), lastError: null },
    tags: ["e2e", "bt"] }, { upsert: true });
}
// pattern: "P" | "Q"; special(dayStr, a) sửa thêm mảng của một ngày (BTGAPUSDT).
function btSeries(id, fromDay, toDay, pattern, feeBps, slippageBps, special) {
  d.candles_m15.deleteMany({ i: id });
  let batch = [];
  for (let t = Date.parse(fromDay + "T00:00:00Z"); t <= Date.parse(toDay + "T00:00:00Z"); t += DAY) {
    const day = new Date(t).toISOString().slice(0, 10);
    const a = { o: Array(96).fill(100), h: Array(96).fill(100.4), l: Array(96).fill(99.6), c: Array(96).fill(100),
      v: Array(96).fill(10), qv: Array(96).fill(1000) };
    if (new Date(t).getUTCDay() === 1 && t >= BASE) {
      const w = Math.round((t - BASE) / (7 * DAY)), k = kindOf(pattern, w);
      a.h[41] = 101;                        // 10:15 → high H1 10:00 = 101 → SL SWING = 101
      if (k === "W") a.l[45] = 97.9;        // 11:15 chạm TP 98
      if (k === "L") a.h[45] = 101.1;       // 11:15 chạm SL 101
    }
    if (special) special(day, a);
    const n = a.o.filter(x => x !== null).length;
    batch.push({ _id: id + "|" + day, i: id, d: day, o: a.o, h: a.h, l: a.l, c: a.c, v: a.v, qv: a.qv, n,
      rev: 0, src: "IMPORT", gapsConfirmed: [], version: 1 });
    if (batch.length === 500) { d.candles_m15.insertMany(batch); batch = []; }
  }
  if (batch.length) d.candles_m15.insertMany(batch);
  btInstrument(id, fromDay, toDay, feeBps, slippageBps);
}
const U = s => "BINANCE_UM:" + s, FROM = "2019-12-01", TO = "2024-12-31";
for (const s of ["BTPAUSDT", "BTPBUSDT", "BTPCUSDT", "BTPDUSDT", "BTPEUSDT"]) btSeries(U(s), FROM, TO, "P", 0, 0);
for (const s of ["BTQAUSDT", "BTQBUSDT", "BTQCUSDT", "BTQDUSDT", "BTQEUSDT"]) btSeries(U(s), FROM, TO, "Q", 0, 0);
btSeries(U("BTFEEUSDT"), FROM, TO, "P", 5, 2);
btSeries(U("BTSHRTUSDT"), "2022-06-01", TO, "P", 0, 0);
btSeries(U("BTNEWUSDT"), "2023-01-01", TO, "P", 0, 0);
btSeries(U("BTGAPUSDT"), FROM, "2020-03-31", "P", 0, 0, (day, a) => {
  if (day === "2020-01-06") { a.o[45] = 101.5; a.h[45] = 101.6; a.l[45] = 101.4; a.c[45] = 101.5; }   // gap qua SL khi đang giữ lệnh
  if (day === "2020-01-13") { a.o[44] = 101.2; a.h[44] = 101.3; a.l[44] = 100.9; a.c[44] = 101.0; }   // giá vào vượt SL → INVALIDATED
  if (day === "2020-01-20") { for (const s of [48, 49, 50, 51]) { a.o[s] = a.h[s] = a.l[s] = a.c[s] = a.v[s] = a.qv[s] = null; } } // thiếu 12:00–12:45
});
print("bt candles: " + d.candles_m15.countDocuments({ i: /^BINANCE_UM:BT/ }));
'@
Invoke-BtMongo $btSeedCandles
```

Kiểm tra sau seed:

```powershell
Invoke-BtMongo @'
const g = id => d.candles_m15.findOne({ _id: id });
printjson({
  docs: d.candles_m15.countDocuments({ i: /^BINANCE_UM:BT/ }),          // 11×1858 + 945 + 731 + 122 = 22 236
  w0_spike: g("BINANCE_UM:BTPAUSDT|2020-01-06").h[41],                // 101
  w0_W: g("BINANCE_UM:BTPAUSDT|2020-01-06").l[45],                    // 97.9
  w1_L: g("BINANCE_UM:BTPAUSDT|2020-01-13").h[45],                    // 101.1
  q_w0_L: g("BINANCE_UM:BTQAUSDT|2020-01-06").h[45],                  // 101.1
  q_w5_W: g("BINANCE_UM:BTQAUSDT|2020-02-10").l[45],                  // 97.9
  gap_n: g("BINANCE_UM:BTGAPUSDT|2020-01-20").n,                      // 92
  fee: d.instruments.findOne({ _id: "BINANCE_UM:BTFEEUSDT" }).feeBps  // 5
});
'@
```

### Setup và body run (`$btSetups`, `$btRuns`, khối `$btSetupApi`)

```powershell
function New-BtSetupJson([string]$Code, [string[]]$Symbols, [int]$MaxBars = 4, [double]$BufferAtr = 0) {
  $ins = ($Symbols | ForEach-Object { '"BINANCE_UM:' + $_ + '"' }) -join ','
  '{ "code": "' + $Code + '", "side": "SELL", "triggerTimeframe": "H1", "universe": { "instruments": [' + $ins + '] },
  "rule": { "alias": "root", "kind": "GROUP", "operator": "AND", "children": [
    { "alias": "sess", "rule": { "kind": "ATOMIC", "evaluator": "SESSION_TIME", "params": { "hoursUtc": [10], "daysOfWeek": ["MON"] } } } ] },
  "entry": { "type": "NEXT_OPEN" },
  "stopLoss": { "type": "SWING", "lookbackBars": 2, "bufferAtr": ' + $BufferAtr + ' },
  "takeProfit": { "type": "RR", "ratio": 2.0 },
  "timeExit": { "maxBars": ' + $MaxBars + ' }, "guards": { "minSlAtr": 0.3, "maxSlAtr": 5.0 }, "signalExpiryBars": 1 }'
}
$P5 = 'BTPAUSDT','BTPBUSDT','BTPCUSDT','BTPDUSDT','BTPEUSDT'; $Q5 = 'BTQAUSDT','BTQBUSDT','BTQCUSDT','BTQDUSDT','BTQEUSDT'
$btSetups = [ordered]@{
  'setup-mon.json'   = New-BtSetupJson BT_SELL_MON $P5
  'setup-q.json'     = New-BtSetupJson BT_SELL_Q $Q5
  'setup-all11.json' = New-BtSetupJson BT_SELL_ALL11 ($P5 + $Q5 + 'BTFEEUSDT')
  'setup-fee.json'   = New-BtSetupJson BT_SELL_FEE @('BTFEEUSDT')
  'setup-short.json' = New-BtSetupJson BT_SELL_SHORT ($P5 + 'BTSHRTUSDT')
  'setup-new.json'   = New-BtSetupJson BT_SELL_NEW @('BTNEWUSDT')
  'setup-gap.json'   = New-BtSetupJson BT_SELL_GAP @('BTGAPUSDT')
  'setup-hold.json'  = New-BtSetupJson BT_SELL_HOLD @('BTPAUSDT') 200 1
}
foreach ($k in $btSetups.Keys) { Write-BtFile $k $btSetups[$k] | Out-Null }

function New-BtRunJson([string]$Code, [int]$Version, [string]$Mode, [string]$From, [string]$To, [string]$Extra = '') {
  '{"setup":{"code":"' + $Code + '","version":' + $Version + '},"mode":"' + $Mode + '","period":{"from":"' + $From + '","to":"' + $To + '"}' + $Extra + '}'
}
$ss2 = ',"searchSpace":{"tp.ratio":{"values":[2,3]}},"seed":42'
$btRuns = [ordered]@{
  'run-p-wf.json'        = New-BtRunJson BT_SELL_MON 1 WALK_FORWARD 2020-01-01 2024-12-31 $ss2
  'run-q-wf.json'        = New-BtRunJson BT_SELL_Q 1 WALK_FORWARD 2020-01-01 2024-12-31 $ss2
  'run-p-quick.json'     = New-BtRunJson BT_SELL_MON 1 QUICK 2020-01-01 2024-12-31
  'run-p-quick-q1.json'  = New-BtRunJson BT_SELL_MON 1 QUICK 2024-01-01 2024-03-31
  'run-p-wf-oos25.json'  = New-BtRunJson BT_SELL_MON 1 WALK_FORWARD 2020-07-01 2024-12-31 $ss2
  'run-p-wf-4inst.json'  = New-BtRunJson BT_SELL_MON 1 WALK_FORWARD 2020-01-01 2024-12-31 ($ss2 + ',"universe":["BINANCE_UM:BTPAUSDT","BINANCE_UM:BTPBUSDT","BINANCE_UM:BTPCUSDT","BINANCE_UM:BTPDUSDT"]')
  'run-short-wf.json'    = New-BtRunJson BT_SELL_SHORT 1 WALK_FORWARD 2020-01-01 2024-12-31 $ss2
  'run-new-wf.json'      = New-BtRunJson BT_SELL_NEW 1 WALK_FORWARD 2020-01-01 2024-12-31 $ss2
  'run-new-quick.json'   = New-BtRunJson BT_SELL_NEW 1 QUICK 2023-01-01 2024-12-31
  'run-fee-quick.json'   = New-BtRunJson BT_SELL_FEE 1 QUICK 2020-01-01 2020-12-31
  'run-all11-quick.json' = New-BtRunJson BT_SELL_ALL11 1 QUICK 2020-01-01 2020-12-31
  'run-hold-quick.json'  = New-BtRunJson BT_SELL_HOLD 1 QUICK 2020-01-01 2020-12-31
  'run-gap-quick.json'   = New-BtRunJson BT_SELL_GAP 1 QUICK 2020-01-01 2020-03-31
  'run-search394.json'   = New-BtRunJson BT_SELL_MON 1 WALK_FORWARD 2020-01-01 2024-12-31 ',"searchSpace":{"tp.ratio":{"values":[2,3]},"exit.maxBars":{"min":4,"max":200,"step":1}},"seed":42'
  'run-mon3-wf.json'     = New-BtRunJson BT_SELL_MON 3 WALK_FORWARD 2020-01-01 2024-12-31 $ss2
}
foreach ($k in $btRuns.Keys) { Write-BtFile $k $btRuns[$k] | Out-Null }

# Khối $btSetupApi: tạo 8 setup @1 DRAFT qua API (P1).
foreach ($k in $btSetups.Keys) {
  $r = Invoke-BtApi POST /v1/setups $env:BT_TOKEN_ADMIN (Get-BtFx $k)
  "{0} → HTTP {1}" -f $k, $r.Status
}
```

Mong đợi: 8 dòng `HTTP 201`. Chạy lại khi setup đã có sẽ tạo phiên bản mới, nên chỉ chạy một lần sau khi dọn.

Experiment dùng chung tạo ở BT-002 (`$ExpMain`, `$ExpAux`) và BT-003 (`$ExpSmall`); case khác tạo bằng `New-BtExperiment '{"title":"...","intent":"..."}'`. Giữ id trong biến phiên PowerShell; mở phiên mới thì đọc lại: `Invoke-BtMongo "printjson(d.experiments.find({},{title:1}).toArray())"`.

### Signal cho live-vs-backtest và summary (`$btLvbSignals`, BT-125, BT-130)

Chạy sau BT-120. `barTime` trong 30 ngày gần nhất.

```powershell
$btLvbSignals = @'
const H = 3600000, now = Date.now();
const rows = [["sig_bt_lvb_1", 2, "EXPIRED", "WIN", 2.0], ["sig_bt_lvb_2", 2, "EXPIRED", "LOSS", -1.0],
  ["sig_bt_lvb_3", 2, "EXPIRED", "TIME_EXIT", 0], ["sig_bt_lvb_4", 4, "EXPIRED", "WIN", 2.0],
  ["sig_bt_lvb_5", 4, "ENTERED", "WAITING", null], ["sig_bt_lvb_6", 1, "EXPIRED", "WIN", 2.0], ["sig_bt_lvb_7", 3, "EXPIRED", "LOSS", -1.0]];
rows.forEach(([id, v, status, state, r], k) => {
  const bt = new Date(Math.floor((now - (2 + k) * 86400000) / H) * H);
  const done = r !== null;
  d.signals.replaceOne({ _id: id }, { _id: id, setup: { code: "BT_SELL_MON", version: v }, instrumentId: "BINANCE_UM:BTPAUSDT",
    triggerTimeframe: "H1", barTime: bt, side: "SELL", facts: {},
    plan: { entry: "NEXT_OPEN", refPrice: 100, sl: 101, tp: 98, rr: 2, maxBars: 4, atr: 0.84 },
    context: { htfTrend: "UNKNOWN", volRegime: "UNKNOWN", hourUtc: bt.getUTCHours(), dow: ["SUN","MON","TUE","WED","THU","FRI","SAT"][bt.getUTCDay()] },
    status, outcome: { state, entryPrice: 100, entryTime: new Date(bt.getTime() + H), exitPrice: done ? 100 - r : null,
      exitTime: done ? new Date(bt.getTime() + 2 * H) : null, r, mfeR: done ? Math.max(r, 0.4) : null, maeR: done ? -0.4 : null },
    createdByJobRun: "bt-lvb", correlationId: "bt-lvb", createdAt: new Date(bt.getTime() + H), updatedAt: new Date(bt.getTime() + 2 * H) }, { upsert: true });
});
print(d.signals.countDocuments({ _id: /^sig_bt_lvb_/ }));
'@
Invoke-BtMongo $btLvbSignals
```

Mong đợi: `7`. Nếu BT-120 bước 5 đã tạo `@5`, đổi các dòng phiên bản `4` thành `5`.

### Script đối chiếu số liệu (`Measure-BtOracle`)

Tính lại bảng "Con số tính tay" của file 30. Mô hình: mỗi thứ Hai một lệnh mỗi mã, cùng giờ; W `+2R`, L `−1R`, T `0`; rủi ro 1% vốn hiện tại; `N` mã giống nhau nên vốn nhân `1 + 0.01·N·r` mỗi tuần; MTM không đổi vì close các nến H1 đều 100.

```powershell
function Measure-BtOracle([string]$Pattern = 'P', [string]$From = '2022-01-01', [string]$To = '2024-12-31', [int]$N = 5) {
  $base = [datetime]'2020-01-06'
  $getR = { param($w) if ($Pattern -eq 'P') { @(2, -1, 0)[$w % 3] } elseif (($w % 10) -lt 5) { -1 } else { 2 } }
  $d = [datetime]$From; while ($d.DayOfWeek -ne 'Monday') { $d = $d.AddDays(1) }
  $e = 10000.0; $peak = $e; $dd = 0.0; $ei = 10000.0; $peaki = $ei; $ddi = 0.0
  $cnt = @{ W = 0; L = 0; T = 0 }; $years = [ordered]@{}; $yStart = @{}
  while ($d -le [datetime]$To) {
    $w = [int](($d - $base).Days / 7); $r = & $getR $w; $y = "$($d.Year)"
    if (-not $yStart.ContainsKey($y)) { $yStart[$y] = $e; $years[$y] = 0 }
    $years[$y] += $N
    if ($r -eq 2) { $cnt.W++ } elseif ($r -eq -1) { $cnt.L++ } else { $cnt.T++ }
    $e *= (1 + 0.01 * $N * $r); if ($e -gt $peak) { $peak = $e }; $dd = [math]::Max($dd, 1 - $e / $peak)
    $ei *= (1 + 0.01 * $r); if ($ei -gt $peaki) { $peaki = $ei }; $ddi = [math]::Max($ddi, 1 - $ei / $peaki)
    $d = $d.AddDays(7)
  }
  $days = (([datetime]$To).AddDays(1) - [datetime]$From).Days
  "W={0} L={1} T={2} trades={3} totalR={4}" -f $cnt.W, $cnt.L, $cnt.T, (($cnt.W + $cnt.L + $cnt.T) * $N), ((2 * $cnt.W - $cnt.L) * $N)
  "equity={0:N4} maxDD%={1:N4} days={2} CAGR%={3:N4}" -f $e, (100 * $dd), $days, (100 * ([math]::Pow($e / 10000, 365.25 / $days) - 1))
  "per-instrument equity={0:N4} maxDD%={1:N4} CAGR%={2:N4}" -f $ei, (100 * $ddi), (100 * ([math]::Pow($ei / 10000, 365.25 / $days) - 1))
  foreach ($y in $years.Keys) {
    $next = if ($yStart.ContainsKey("$([int]$y + 1)")) { $yStart["$([int]$y + 1)"] } else { $e }
    "year {0}: trades={1} return%={2:N4}" -f $y, $years[$y], (100 * ($next / $yStart[$y] - 1))
  }
}
```

Ví dụ: `Measure-BtOracle P 2022-01-01 2024-12-31 5` → `trades=785 totalR=260`, `equity=98,638.6463 maxDD%=5.0000 days=1096 CAGR%=114.4240`. Phí của `BTFEEUSDT` (`feeBps 5`, `slippageBps 2`, SELL, rủi ro 1): `R = (100(1−s) − exit(1+s) − (100+exit)f) / 1` với `s = 0.0002`, `f = 0.0005` → exit 98: `1.8614`; 101: `−1.1407`; 100: `−0.14`.

### Dọn dữ liệu

```powershell
Invoke-BtMongo "for (const n of ['experiments','backtest_runs','backtest_trades','reports','audit_log','ai_jobs','ai_job_logs']) d.getCollection(n).deleteMany({}); d.setups.deleteMany({code:/^BT_/}); d.signals.deleteMany({_id:/^sig_bt_/}); print('cleaned')"
Remove-Item -Recurse -Force $fx
```

Giữ `instruments`, `candles_m15` giữa các lần chạy (seed nến lâu). Xoá cả database khi đổi fixture: `Invoke-BtMongo "d.dropDatabase()"`.

## 40. AI job backend (`AGT-*`)

Nhóm 40 dùng database riêng `trade-bot-mcrs-e2e-aijob`, không chạy seed nền BTC/ETH/SOL. Mọi số mong đợi trong `40-ai-job-backend.md` tính tay từ đúng bộ dữ liệu dưới đây. Sửa dữ liệu thì phải tính lại case tương ứng. Khi P2/P3 có code: đối chiếu tên trường của `backtest_runs`, `backtest_trades`, `ai_jobs`, `candles_live` trong script với entity thật trước khi chạy, rồi sửa script (không sửa case).

### Token, biến môi trường và user bổ sung

- `AGT_TOKEN_VIEWER`, `AGT_TOKEN_OPERATOR`, `AGT_TOKEN_ADMIN`, `AGT_TOKEN_AI`: JWT như bảng "User test và token"; có thể dùng lại giá trị `RS_TOKEN_*` cùng vai trò.
- `AGT_TOKEN_OPERATOR2`: JWT của user operator thứ hai. **Cần tạo thêm** user có username lưu ở `TRADEBOT_E2E_OPERATOR2_USERNAME` (mật khẩu chỉ ở môi trường cục bộ của runner), gán group `trade-bot-operators`. Dùng cho AGT-058, AGT-091, AGT-092.
- `AGT_TOKEN_CALLBACK`: token client credentials của client `ai-agent-mcrs` (role `TRADE_BOT_SERVICE`, `azp=ai-agent-mcrs`).
- `AGT_TOKEN_JOB`: token client credentials của client job-service (role `TRADE_BOT_SERVICE`, `azp` khác `ai-agent-mcrs`).
- Lấy token bằng `Get-TradebotUserToken` / `Get-TradebotClientToken` trong [01-local-environment.md](01-local-environment.md). Secret client chỉ đọc từ biến môi trường của runner, không ghi ra file.
- `AGT_MONGODB_URI` (mặc định `mongodb://127.0.0.1:27017`), `AGT_MONGODB_DB` (mặc định `trade-bot-mcrs-e2e-aijob`).
- `AGT_WIREMOCK_URL` (mặc định `http://localhost:8089`): WireMock giả `ai-agent-mcrs`. Khởi động service với base URL ai-agent (`aiAgent.baseUrl` trong `AiAgentProperties`) = `<AGT_WIREMOCK_URL>/ai-agent-mcrs` và `callbackBaseUrl` = base URL của service local. Token service mà trade-bot-mcrs dùng để gọi ai-agent lấy theo cấu hình core-client; WireMock chỉ kiểm header `Authorization` có mặt.

### Hàm dùng chung

Chạy một lần mỗi phiên PowerShell:

```powershell
$base = if ($env:TRADEBOT_BASE_URL) { $env:TRADEBOT_BASE_URL.TrimEnd('/') } else { 'http://localhost:8080/trade-bot-mcrs' }
$dbName = if ($env:AGT_MONGODB_DB) { $env:AGT_MONGODB_DB } else { 'trade-bot-mcrs-e2e-aijob' }
$mongoUri = if ($env:AGT_MONGODB_URI) { $env:AGT_MONGODB_URI } else { 'mongodb://127.0.0.1:27017' }
$wm = if ($env:AGT_WIREMOCK_URL) { $env:AGT_WIREMOCK_URL.TrimEnd('/') } else { 'http://localhost:8089' }
if ($dbName -notlike 'trade-bot-mcrs-e2e*') { throw "Refusing to use non-E2E database: $dbName" }
$fx = Join-Path $env:TEMP 'agt-fx'; New-Item -ItemType Directory -Force $fx | Out-Null

function Write-AgtFile([string]$Name, [string]$Text) { $f = Join-Path $fx $Name; [IO.File]::WriteAllText($f, $Text); $f }
function Send-Agt([string]$Method, [string]$Path, [string]$Token, [string]$Json, [hashtable]$Headers) {
  $a = @('-s', '-i', '-X', $Method, "$base$Path")
  if ($Token) { $a += @('-H', "Authorization: Bearer $Token") }
  if ($Headers) { foreach ($k in $Headers.Keys) { $a += @('-H', "${k}: $($Headers[$k])") } }
  if ($Json) { $f = Write-AgtFile ('body-' + [guid]::NewGuid() + '.json') $Json; $a += @('-H', 'Content-Type: application/json', '--data-binary', "@$f") }
  & curl.exe @a
}
# Lời gọi của "agent": token AI kèm X-AI-Job-Id.
function Send-AgtAi([string]$Method, [string]$Path, [string]$JobId, [string]$Json) {
  Send-Agt $Method $Path $env:AGT_TOKEN_AI $Json @{ 'X-AI-Job-Id' = $JobId }
}
function Get-AgtFx([string]$Name) { [IO.File]::ReadAllText((Join-Path $fx $Name)) }
function Invoke-AgtMongo([string]$Js) {
  $f = Write-AgtFile ('q-' + [guid]::NewGuid() + '.js') ("const d = db.getSiblingDB('$dbName');`n" + $Js)
  mongosh $mongoUri --quiet --file $f
}
function Get-AgtSha1([string]$Text) {
  $h = [Security.Cryptography.SHA1]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($Text))
  -join ($h | ForEach-Object { $_.ToString('x2') })
}
# Chờ job tới trạng thái mong muốn; trả object job hoặc ném lỗi khi hết giờ.
function Wait-AgtJob([string]$JobId, [string]$Status, [int]$Seconds = 6) {
  $until = (Get-Date).AddSeconds($Seconds)
  do {
    $r = curl.exe -s "$base/v1/ai-jobs/$JobId" -H "Authorization: Bearer $env:AGT_TOKEN_VIEWER" | ConvertFrom-Json
    if ($r.data.status -eq $Status) { return $r.data }
    Start-Sleep -Milliseconds 500
  } while ((Get-Date) -lt $until)
  throw "Job $JobId not $Status after ${Seconds}s (last: $($r.data.status))"
}
# Xoá job, log và nhật ký request của WireMock; giữ playbook.
function Reset-AgtJobs {
  Invoke-AgtMongo "d.ai_jobs.deleteMany({}); d.ai_job_logs.deleteMany({}); print('jobs reset')"
  curl.exe -s -X DELETE "$wm/__admin/requests" | Out-Null
}
# Seed job RUNNING trực tiếp (bỏ qua runner). targetKey dạng SEED:<id> để nhiều job cùng run không vướng index.
function New-AgtRunningJob([string]$Id, [string]$Type, [hashtable]$Target, [int]$ApiCalls, [int]$Backtests = 0, [int]$Minutes = 15) {
  $t = $Target | ConvertTo-Json -Compress -Depth 5
  Invoke-AgtMongo @"
const now = new Date();
d.ai_jobs.replaceOne({ _id: '$Id' }, { _id: '$Id', type: '$Type', target: $t, targetKey: 'SEED:$Id', note: null,
  status: 'RUNNING', playbook: { code: '$Type', version: 1 },
  limits: { apiCalls: $ApiCalls, backtests: $Backtests, timeoutMinutes: $Minutes }, usage: { apiCalls: 0, backtests: 0 },
  agentTaskId: 'task_seed_$Id', lastStep: null, result: null, resultLinks: [], errorCode: null, errorMessage: null,
  createdBy: { id: 'agt-e2e', name: 'agt-e2e', type: 'USER' }, createdAt: now, startedAt: now, finishedAt: null,
  deadlineAt: new Date(now.getTime() + $Minutes * 60000), logSeq: 0 }, { upsert: true });
"@
}
# Đặt trạng thái kết thúc cho job seed (SUCCEEDED, FAILED, STOPPED, TIMED_OUT) hoặc QUEUED.
function Set-AgtJobStatus([string]$Id, [string]$Status) {
  $fin = if ($Status -eq 'QUEUED' -or $Status -eq 'RUNNING') { 'null' } else { "new Date('2026-12-01T00:00:00Z')" }
  Invoke-AgtMongo "d.ai_jobs.updateOne({_id:'$Id'},{`$set:{status:'$Status', finishedAt:$fin}})"
}
function Get-AgtWmRequests([string]$Method, [string]$Url) {
  $f = Write-AgtFile 'wm-find.json' ('{"method":"' + $Method + '","url":"' + $Url + '"}')
  curl.exe -s -X POST "$wm/__admin/requests/find" -H 'Content-Type: application/json' --data-binary "@$f" | ConvertFrom-Json
}
```

Job seed cho nhóm 3–4 (trạng thái khác `RUNNING`): gọi `New-AgtRunningJob` rồi `Set-AgtJobStatus`. Ví dụ AGT-030: `New-AgtRunningJob aij_agt_done REVIEW_RUN @{runId='run_agt_wf'} 60; Set-AgtJobStatus aij_agt_done SUCCEEDED`.

### Bộ dữ liệu nền (`$agtSeed`)

Cần `$rsLib` của §20 (hàm `series`, `putBars`, `putInstrument` dùng biến `d`). Chạy khối định nghĩa `$rsLib` ở §20, sau đó:

```powershell
$agtSeed = $rsLib + @'
const T0 = Date.parse("2026-11-01T00:00:00Z"), A = "BINANCE_UM:AGTAUSDT", B = "BINANCE_UM:AGTBUSDT";
series(A, T0, 192, null, { tag: "agt" });
series(B, T0, 192, null, { tag: "agt" });

const setupBase = { code: "AGT_SELL", side: "SELL", triggerTimeframe: "M15", universe: { instruments: [A, B] },
  rule: { alias: "x", rule: { kind: "EVAL", type: "CANDLE_ENGULFING", params: { direction: "BEAR" } } },
  entry: { type: "NEXT_OPEN" }, sl: { type: "ATR", atrMult: 1 }, tp: { type: "RR", ratio: 2 },
  exit: { maxBars: 8 }, guards: { minSlAtr: 0.2, maxSlAtr: 5 }, signalExpiryBars: 2, origin: { by: "USER" },
  createdAt: new Date(), createdBy: "agt-e2e" };
d.setups.replaceOne({ _id: "AGT_SELL@1" }, Object.assign({ _id: "AGT_SELL@1", version: 1, status: "APPROVED" }, setupBase), { upsert: true });
d.setups.replaceOne({ _id: "AGT_SELL@2" }, Object.assign({ _id: "AGT_SELL@2", version: 2, status: "DRAFT" }, setupBase), { upsert: true });
d.setups.replaceOne({ _id: "AGT_OTHER@1" }, Object.assign({}, setupBase, { _id: "AGT_OTHER@1", code: "AGT_OTHER", version: 1, status: "APPROVED" }), { upsert: true });
for (const v of [1, 2])
  d.rules.replaceOne({ _id: "AGT_RULE@" + v }, { _id: "AGT_RULE@" + v, code: "AGT_RULE", version: v, name: "AGT rule v" + v,
    description: "E2E AGT", concepts: ["reversal_bearish"], status: v === 1 ? "ACTIVE" : "DRAFT", origin: { by: "USER" },
    spec: { kind: "EVAL", type: "CANDLE_ENGULFING", params: { direction: "BEAR" } }, createdAt: new Date(), createdBy: "agt-e2e" }, { upsert: true });

d.experiments.replaceOne({ _id: "exp_agt_1" }, { _id: "exp_agt_1", title: "AGT experiment", intent: "E2E AGT",
  budget: { maxRuns: 50, used: 0 }, status: "OPEN", notes: [], createdAt: new Date(), createdBy: "agt-e2e" }, { upsert: true });

// 3 cửa sổ walk-forward, chỉ số 0..2.
const windows = [0, 1, 2].map(k => ({ index: k,
  oosFrom: new Date(Date.UTC(2025, 0, 1) + k * 200 * 86400000), oosTo: new Date(Date.UTC(2025, 0, 1) + (k + 1) * 200 * 86400000 - 1) }));
const trades = { [A]: [], [B]: [] };
for (let i = 1; i <= 40; i++) {
  const inst = i <= 24 ? A : B, n = i <= 24 ? i : i - 24, m = i % 4;
  const exitReason = m === 0 ? "TP" : (m === 3 ? "TIME_EXIT" : "SL"), r = m === 0 ? 2 : (m === 3 ? 0.3 : -1);
  const year = i <= 20 ? 2025 : 2026, hour = i % 24, entry = new Date(Date.UTC(year, 0, 1 + i, hour));
  trades[inst].push({ n, window: (i - 1) % 3, side: "SELL", entryTime: entry, exitTime: new Date(entry.getTime() + 4 * 900000),
    entryPrice: 100, exitPrice: 100 - r * 2, sl: 102, tp: 96, exitReason, r, mfeR: Math.max(r, 0.5), maeR: -0.5, barsHeld: 4,
    context: { htfTrend: i % 2 === 1 ? "DOWN" : "UP", volRegime: i <= 16 ? "HIGH" : (i <= 30 ? "MID" : "LOW"),
      slAtr: 1, hourUtc: hour, dow: ["SUN","MON","TUE","WED","THU","FRI","SAT"][entry.getUTCDay()] }, facts: {} });
}
d.backtest_trades.deleteMany({ _id: /^run_agt_/ });
for (const inst of [A, B]) d.backtest_trades.insertOne({ _id: "run_agt_wf|" + inst, runId: "run_agt_wf", instrumentId: inst, trades: trades[inst] });
d.backtest_trades.insertOne({ _id: "run_agt_q|" + A, runId: "run_agt_q", instrumentId: A, trades: trades[A].slice(0, 6) });

const run = (id, mode, status, universe, result) => d.backtest_runs.replaceOne({ _id: id }, { _id: id,
  setup: { code: "AGT_SELL", version: 1 }, mode, status, universe, experimentId: "exp_agt_1", aiJobId: null, hypothesis: null,
  windows: mode === "WALK_FORWARD" ? windows : [], result, createdAt: new Date(), createdBy: "agt-e2e" }, { upsert: true });
run("run_agt_wf", "WALK_FORWARD", "DONE", [A, B], { trades: 40, wins: 20, losses: 20, totalR: 3,
  perWindow: [0, 1, 2].map(k => ({ index: k, trades: [...trades[A], ...trades[B]].filter(t => t.window === k).length })) });
run("run_agt_q", "QUICK", "DONE", [A], { trades: 6, totalR: trades[A].slice(0, 6).reduce((s, t) => s + t.r, 0), perWindow: [] });
run("run_agt_running", "QUICK", "RUNNING", [A], null);
run("run_agt_queued", "QUICK", "QUEUED", [A], null);
print("agt seed ok");
'@
Invoke-AgtMongo $agtSeed
```

Kiểm tra sau seed (phải khớp bảng "Con số tính tay" ở file 40):

```powershell
Invoke-AgtMongo @'
const all = d.backtest_trades.find({ runId: "run_agt_wf" }).toArray().flatMap(x => x.trades.map(t => Object.assign({ inst: x.instrumentId }, t)));
const c = f => all.filter(f).length;
printjson({ total: all.length, losses: c(t => t.exitReason === "SL"), highAll: c(t => t.context.volRegime === "HIGH"),
  highLoss: c(t => t.context.volRegime === "HIGH" && t.exitReason === "SL"), midLoss: c(t => t.context.volRegime === "MID" && t.exitReason === "SL"),
  lowLoss: c(t => t.context.volRegime === "LOW" && t.exitReason === "SL"), aSl: c(t => t.inst.endsWith("AGTAUSDT") && t.exitReason === "SL"),
  totalR: Math.round(all.reduce((s, t) => s + t.r, 0) * 1000) / 1000 });
'@
```

Mong đợi: `{total: 40, losses: 20, highAll: 16, highLoss: 8, midLoss: 8, lowLoss: 4, aSl: 12, totalR: 3}`.

Fixture `RS-I-RSI`, `RS-I-PIVOT` cho AGT-102: chạy khối định nghĩa `$seedAbs` ở §20, rồi `Invoke-AgtMongo $seedAbs`. Sau đó tắt các instrument `rs-abs` nếu không cần: `Invoke-AgtMongo "d.instruments.updateMany({tags:'rs-abs'},{`$set:{active:false}})"`.

### Luồng, ghi chú, signal, nến live (`$agtThreads`, `$agtNotes`, `$agtSignals`, `$agtLive`, `$agtChartPatch`)

```powershell
$agtThreads = @'
const now = new Date(), u = { type: "USER", id: "agt-e2e", name: "agt-e2e" }, ai = { type: "AI", id: "trade-bot-ai", name: "AI" };
const thr = (id, status, msgs) => d.discussion_threads.replaceOne({ _id: id }, { _id: id, runId: "run_agt_wf", setupCode: "AGT_SELL",
  anchor: { type: "RUN", ref: "run_agt_wf" }, status, aiJobIds: [], messages: msgs, conclusion: status === "RESOLVED" ? "Đã chốt" : null,
  createdAt: now, updatedAt: now }, { upsert: true });
const m = (id, author, body) => ({ id, author, body, assessment: null, createdAt: now });
thr("thr_agt_a", "AWAITING_AI", [m("m1", u, "Vì sao lỗ nhiều khi biến động cao?")]);
thr("thr_agt_b", "AWAITING_AI", [m("m1", u, "Năm 2026 có khác 2025 không?")]);
thr("thr_agt_replied", "AI_REPLIED", [m("m1", u, "Câu hỏi"), m("m2", ai, "Trả lời")]);
thr("thr_agt_resolved", "RESOLVED", [m("m1", u, "Câu hỏi")]);
print("threads ok");
'@
Invoke-AgtMongo $agtThreads
```

AGT-038 cần `thr_agt_a` ở `AI_REPLIED`: `Invoke-AgtMongo "d.discussion_threads.updateOne({_id:'thr_agt_a'},{`$set:{status:'AI_REPLIED'}})"`. Chạy lại `$agtThreads` để trả về trạng thái ban đầu.

```powershell
# 12 note cho AGT_SELL (AGT-083 kiểm chỉ trả 10 note mới nhất).
$agtNotes = @'
for (let k = 1; k <= 12; k++)
  d.setup_notes.replaceOne({ _id: "note_agt_" + k }, { _id: "note_agt_" + k, setupCode: "AGT_SELL", runId: "run_agt_wf", threadId: null,
    conclusion: "Ghi chú AGT " + k, createdBy: { id: "agt-e2e", name: "agt-e2e", type: "USER" },
    createdAt: new Date(Date.UTC(2026, 10, k)), updatedAt: null, updatedBy: null }, { upsert: true });
print("notes ok");
'@
Invoke-AgtMongo $agtNotes

# Signal cho AGT-105.
$agtSignals = @'
const A = "BINANCE_UM:AGTAUSDT", B = "BINANCE_UM:AGTBUSDT";
const sig = (id, setup, inst, iso) => { const bt = new Date(iso); d.signals.replaceOne({ _id: id }, { _id: id,
  setup: { code: setup, version: 1 }, instrumentId: inst, triggerTimeframe: "M15", barTime: bt, side: "SELL", facts: {},
  plan: { entry: "NEXT_OPEN", refPrice: 100, sl: 102, tp: 96, rr: 2, maxBars: 8, atr: 2 },
  context: { htfTrend: null, volRegime: null, hourUtc: bt.getUTCHours(), dow: "MON" }, status: "EXPIRED",
  outcome: { state: "EXPIRED", entryPrice: null, entryTime: null, exitPrice: null, exitTime: null, r: null, mfeR: null, maeR: null },
  createdByJobRun: null, correlationId: null, createdAt: bt, updatedAt: bt }, { upsert: true }); };
sig("sig_agt_1", "AGT_SELL", A, "2026-11-02T10:00:00Z");
sig("sig_agt_2", "AGT_SELL", A, "2026-11-02T15:00:00Z");
sig("sig_agt_3", "AGT_OTHER", A, "2026-11-02T12:00:00Z");
sig("sig_agt_4", "AGT_SELL", B, "2026-11-02T10:00:00Z");
print("signals ok");
'@
Invoke-AgtMongo $agtSignals

# Sửa nến M15 2026-11-01 10:00 của A thành 100/105/98/103 (AGT-100). Ô 10:00 là slot 40 trong document ngày.
$agtChartPatch = @'
d.candles_m15.updateOne({ _id: "BINANCE_UM:AGTAUSDT|2026-11-01" }, { $set: { "o.40": 100, "h.40": 105, "l.40": 98, "c.40": 103 } });
print("patched");
'@

# Nến đang chạy cho AGT-101. Đối chiếu tên trường với CandleLiveEntity của P0 trước khi chạy.
$agtLive = @'
const M = 900000, t = Math.floor(Date.now() / M) * M;
d.candles_live.replaceOne({ _id: "BINANCE_UM:AGTAUSDT" }, { _id: "BINANCE_UM:AGTAUSDT", openTime: new Date(t),
  o: 100, h: 101, l: 99, c: 100.5, v: 3, qv: 300, n: 5, updatedAt: new Date() }, { upsert: true });
print(new Date(t).toISOString());
'@
```

Lưu ý AGT-100/101 đòi nến tới thời điểm hiện tại cho cờ `incomplete`: khi chạy AGT-101 bước 3, seed thêm nến M15 phẳng cho A từ `now − 2 ngày` tới nến đóng gần nhất bằng `series` với `startMs` tương đối (giống `$seedRel` ở §20).

### Playbook thử cho danh sách đen (`$agtBadPlaybook`, AGT-032)

```powershell
$agtBadPlaybook = @'
const p = d.ai_playbooks.findOne({ code: "EXPLORE_IDEA", version: 1 });
delete p._id;
p.version = 99;
p.allowedEndpoints = p.allowedEndpoints.concat(["POST /v1/setups/*/versions/*/approve", "POST /v1/setups/*/disable", "GET /v1/admin/**"]);
d.ai_playbooks.deleteOne({ code: "EXPLORE_IDEA", version: 99 });
d.ai_playbooks.insertOne(p);
d.ai_jobs.updateOne({ _id: "aij_agt_ex" }, { $set: { "playbook.version": 99 } });
print("bad playbook ok");
'@
```

Dọn: `Invoke-AgtMongo "d.ai_playbooks.deleteOne({code:'EXPLORE_IDEA', version:99})"`. Playbook v99 phải bị xoá ngay sau case: nếu còn, job `EXPLORE_IDEA` mới sẽ lấy bản ACTIVE mới nhất là v99.

### File JSON mẫu

```powershell
$A = 'BINANCE_UM:AGTAUSDT'; $B = 'BINANCE_UM:AGTBUSDT'
$ev = @{
  lossHigh = @{ type = 'LOSS_GROUP'; label = 'volRegime = HIGH'; count = 8; params = @{ dimension = 'volRegime'; bucket = 'HIGH' } }
  aSl      = @{ type = 'TRADES_FILTER'; label = 'A thua SL'; count = 12; params = @{ instrumentId = $A; exitReason = 'SL' } }
  trade5   = @{ type = 'TRADE'; label = 'Lệnh A #5'; params = @{ instrumentId = $A; tradeNo = 5 } }
  win2     = @{ type = 'WINDOW'; label = 'Cửa sổ 3'; params = @{ windowIndex = 2 } }
  instB    = @{ type = 'INSTRUMENT'; label = 'AGTB'; params = @{ instrumentId = $B } }
  chart    = @{ type = 'CHART_RANGE'; label = 'A H1 ngày 01'; params = @{ instrumentId = $A; tf = 'H1'; from = '2026-11-01T00:00:00Z'; to = '2026-11-02T00:00:00Z' } }
}
$review = @{
  summary = 'Setup thua dồn vào giai đoạn biến động cao.'
  sections = @{
    strengths   = @(@{ id = 's1'; text = 'Lệnh A thua đều bị cắt đúng SL'; evidence = @($ev.aSl) })
    weaknesses  = @(@{ id = 'w1'; text = '8/16 lệnh lúc biến động cao thua'; evidence = @($ev.lossHigh) })
    lossCauses  = @(@{ id = 'c1'; text = 'Vào lệnh ngược xu hướng H1'; evidence = @($ev.trade5) })
    suggestions = @(@{ id = 'g1'; text = 'Thêm bộ lọc VOL_REGIME'; evidence = @($ev.win2, $ev.instB, $ev.chart) })
  }
}
[void](Write-AgtFile 'review-ok.json' ($review | ConvertTo-Json -Depth 20))
[void](Write-AgtFile 'cb-review-ok.json' '{"taskId":"task_agt_1","status":"COMPLETED","result":{"structuredOutput":{"reviewId":"rev_x","verdictOpinion":"DISAGREE","headline":"Lỗ dồn vào biến động cao"}}}')
[void](Write-AgtFile 'cb-review-bad.json' '{"taskId":"task_agt_1","status":"COMPLETED","result":{"structuredOutput":{"reviewId":"rev_x","verdictOpinion":"MAYBE"}}}')
[void](Write-AgtFile 'rule-draft.json' '{"code":"AGT_AI_RULE","name":"AGT AI rule","description":"Rule nháp do AI tạo","concepts":["reversal_bearish"],"spec":{"kind":"EVAL","type":"CANDLE_ENGULFING","params":{"direction":"BEAR"}}}')
[void](Write-AgtFile 'run-quick.json' ('{"setup":{"code":"AGT_SELL","version":1},"mode":"QUICK","universe":["' + $A + '"],"from":"2026-11-01T00:00:00Z","to":"2026-11-02T23:45:00Z"}'))
```

Body `run-quick.json` và `rule-draft.json` phải đối chiếu với request của P2 (`RunCreateRequest`) và P1 (`RuleCreateRequest`) khi code có; case thêm `hypothesis` bằng cách sửa JSON trước khi gửi.

### WireMock giả `ai-agent-mcrs` (`AGT-WM-*`)

| Mã | Request | Response |
|---|---|---|
| `AGT-WM-START-OK` | `POST /ai-agent-mcrs/v1/internal/sdk/tasks/runs` | 200 `{"data":{"taskId":"task_agt_1"}}` |
| `AGT-WM-START-503` | như trên | 503 `{"errorCode":"SERVICE_UNAVAILABLE"}` |
| `AGT-WM-CANCEL-OK` | `POST /ai-agent-mcrs/v1/internal/sdk/tasks/runs/{taskId}/cancel` (`urlPathPattern`) | 200 `{"data":{}}` |
| `AGT-WM-CANCEL-DELAY` | như trên | 200, `fixedDelayMilliseconds: 3000` |
| `AGT-WM-CANCEL-404` | như trên | 404 |
| `AGT-WM-CANCEL-503` | như trên | 503 |

```powershell
function Set-AgtWmStub([string]$Code) {
  curl.exe -s -X DELETE "$wm/__admin/mappings" | Out-Null
  $start = '{"method":"POST","urlPath":"/ai-agent-mcrs/v1/internal/sdk/tasks/runs"}'
  $cancel = '{"method":"POST","urlPathPattern":"/ai-agent-mcrs/v1/internal/sdk/tasks/runs/[^/]+/cancel"}'
  $resp = @{
    'START-OK'     = $start  + '|{"status":200,"headers":{"Content-Type":"application/json"},"jsonBody":{"data":{"taskId":"task_agt_1"}}}'
    'START-503'    = $start  + '|{"status":503}'
    'CANCEL-OK'    = $cancel + '|{"status":200,"headers":{"Content-Type":"application/json"},"jsonBody":{"data":{}}}'
    'CANCEL-DELAY' = $cancel + '|{"status":200,"fixedDelayMilliseconds":3000}'
    'CANCEL-404'   = $cancel + '|{"status":404}'
    'CANCEL-503'   = $cancel + '|{"status":503}'
  }
  $req, $res = $resp[$Code].Split('|', 2)
  $f = Write-AgtFile ('wm-' + [guid]::NewGuid() + '.json') ('{"request":' + $req + ',"response":' + $res + '}')
  curl.exe -s -X POST "$wm/__admin/mappings" -H 'Content-Type: application/json' --data-binary "@$f" | Out-Null
}
function Reset-AgtWm { curl.exe -s -X DELETE "$wm/__admin/mappings" | Out-Null }
# Mặc định cho phần lớn case: start OK + cancel OK.
Reset-AgtWm; Set-AgtWmStub 'START-OK'; Set-AgtWmStub 'CANCEL-OK'
```

Đổi stub: `Reset-AgtWm`, rồi `Set-AgtWmStub` cho từng stub cần (ví dụ AGT-009: `Reset-AgtWm; Set-AgtWmStub 'START-503'`). Trong case "dừng WireMock" (AGT-009 bước 4), bật lại WireMock rồi nạp lại stub.

### Dọn dữ liệu

```powershell
Invoke-AgtMongo "for (const n of ['ai_jobs','ai_job_logs','run_reviews','discussion_threads','setup_notes','signals','candles_live','backtest_runs','backtest_trades','experiments','rules','setups','audit_log']) d.getCollection(n).deleteMany({}); d.ai_playbooks.deleteMany({version:{`$gt:1}}); print('cleaned')"
Remove-Item -Recurse -Force $fx
```

Giữ `ai_playbooks` v1, `instruments`, `candles_m15` giữa các lần chạy; xoá cả database bằng `Invoke-AgtMongo "d.dropDatabase()"` khi muốn kiểm lại AGT-001 từ đầu.

## 50. AI agent services (`AI-*`)

_T0 placeholder — prompt T05 bổ sung agent, SDK và MCP fixture._

## 60. Job service (`JOB-*`)

_T0 placeholder — prompt T07 bổ sung job config, credential reference và run fixture._

## 70. Security (`SEC-*`)

_T0 placeholder — prompt T01 bổ sung ma trận user/client/role và dữ liệu phân quyền._

## 80. Web Phase 4 (`WEB4-*`)

_T0 placeholder — prompt T08 bổ sung fixture giao diện Phase 4._

## 90. Web Phase 5 (`WEB5-*`)

_T0 placeholder — prompt T09 bổ sung fixture giao diện Phase 5._

## 95. Luồng xuyên service (`FLOW-*`)

_T0 placeholder — prompt T10 bổ sung dữ liệu cho luồng đầu-cuối và chốt test data._

