# T02 — Marketdata

## Quy ước chạy

- Base URL mặc định: `http://localhost:8080/trade-bot-mcrs`; ghi đè bằng biến `TRADEBOT_BASE_URL`.
- Token chỉ lấy từ biến môi trường: `MD_TOKEN_VIEWER`, `MD_TOKEN_OPERATOR`, `MD_TOKEN_ADMIN`, `MD_TOKEN_AI`, `MD_TOKEN_SERVICE`.
- Binance và kho nén dùng WireMock cho mọi ca giả; MongoDB dùng instance local/Testcontainers thật. Không ghi token, mật khẩu hoặc secret vào file.
- Mỗi case ghi `Loại chạy`: `local` là black-box trên service local bằng curl và Mongo; `repo` là test JUnit/Testcontainers điều khiển WireMock, WebSocket giả, clock hoặc nhiều runner. Trong case `repo`, request HTTP là contract để test JUnit gửi, không chạy curl riêng. Chỉ chạy lệnh Maven đã có trong plan; test tích hợp chưa có phải ghi `Agent phải viết trước` cùng assert.
- Tên `MDxxx_...` trong mục Tự động hoá là mã scenario đề xuất, không khẳng định test đã có; chỉ chạy test repo theo lệnh được ghi rõ hoặc sau khi mục `Agent phải viết trước` đã hoàn thành.
- T02 chưa chạy được vì module marketdata của trade-bot-mcrs hiện mới có `domain/` và `infrastructure/persistence/`, chưa có `application/`, `api/` hoặc `integrations/binance`. Các blocker còn lại và cách gỡ ghi ở Câu hỏi mở 1. Chỉ chạy case khi dependency tương ứng đã có; ghi `BLOCKED` nếu thiếu, không đánh dấu pass. `tradebot-mcp`, frontend `environment.tradeBotMock` và README Secret không chặn T02.
- Response thành công dùng envelope `{traceId,path,status,data}`. Response lỗi dùng `{traceId,path,status,errorCode,errorMessage}`; lỗi validate có `data.errors[]`.
- Đường dẫn tham chiếu rút gọn trong từng case: `marketdata.md` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md`; `security.md` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/security.md`; `P0 marketdata` = `docs/superpowers/plans/2026-12-04-tradebot-p0-marketdata.md`; `README.md §1` = `docs/superpowers/specs/tradebot/README.md`; `README.md §15–16` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/README.md`.
- Khởi tạo biến PowerShell một lần cho mỗi phiên test. Mọi URL `$base/...` bên dưới là URL đầy đủ sau khi ghép base URL:

```powershell
$base = if ($env:TRADEBOT_BASE_URL) { $env:TRADEBOT_BASE_URL.TrimEnd('/') } else { 'http://localhost:8080/trade-bot-mcrs' }
$dbName = if ($env:MD_MONGODB_DB) { $env:MD_MONGODB_DB } else { 'trade-bot-mcrs-e2e-marketdata' }
```

- Cleanup tổng chỉ chạy trước/sau toàn bộ T02 trên database riêng; không chạy khi các case đang chạy song song:

```powershell
mongosh $env:MD_MONGODB_URI --eval "const d=db.getSiblingDB('$dbName'); d.instruments.deleteMany({}); d.candles_m15.deleteMany({}); d.candles_live.deleteMany({}); d.locks.deleteMany({}); d.audit_log.deleteMany({});"
```

Đặt `MONGODB_DB` của service thành cùng database `$dbName` trước khi khởi động service; database E2E riêng giúp lệnh cleanup không đụng dữ liệu nền.

### MD-001 Thêm coin đang niêm yết
- Ưu tiên: P0 · Loại: Pos · Chạy với: giả (WireMock `exchangeInfo`, Mongo thật)
- Loại chạy: local
- Spec: `docs/superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md` §10.2 / `POST /v1/admin/instruments` · Plan: `docs/superpowers/plans/2026-12-04-tradebot-p0-marketdata.md` Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-BTC-LISTED` chưa tồn tại; WireMock trả `BTCUSDT`, `TRADING`, `PERPETUAL`, `onboardDate=2019-09-25T08:00:00Z`, `tickSize=0.1`, `stepSize=0.001`; `BackfillRunner` tạm dừng để chỉ kiểm tra request tạo.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"BTCUSDT","active":true}'`.
     → Mong đợi: HTTP 201; `data.id = "BINANCE_UM:BTCUSDT"`; `data.active = true`; `data.exchange.status = "TRADING"`; `data.exchange.tickSize = 0.1`; `data.exchange.stepSize = 0.001`; `data.costs.feeBps = 5`; `data.costs.slippageBps = 2`; `data.syncState.status = "NEW"`; `data.syncState.historyStart = "2019-09-25T08:00:00Z"`.
  2. Đọc Mongo `instruments` với filter `{_id:"BINANCE_UM:BTCUSDT"}`.
     → Mong đợi: đúng một document; `source=BINANCE_UM`, `symbol=BTCUSDT`, `allowShort=true`; có audit `audit_log.action="INSTRUMENT_CREATE"`, `target="BINANCE_UM:BTCUSDT"`.
- Không được xảy ra: không tạo document thứ hai; request tạo không gọi archive khi symbol có trong `exchangeInfo`.
- Dọn dẹp: lệnh cleanup chung với filter `_id:"BINANCE_UM:BTCUSDT"`.
- Tự động hoá: JUnit E2E — `MD001_createListedInstrument`

### MD-002 Thêm coin chỉ có trong kho nén
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (WireMock `exchangeInfo` và S3 listing, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2, §10.6 / `SYMBOL_NOT_FOUND` · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-ARCHIVE-ONLY` chưa tồn tại; `exchangeInfo` không có `OLDUSDT`; S3 listing có `data/futures/um/monthly/klines/OLDUSDT/15m/OLDUSDT-15m-2021-03.zip`; `BackfillRunner` tạm dừng.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"OLDUSDT","active":true}'`.
     → Mong đợi: HTTP 201; `data.id = "BINANCE_UM:OLDUSDT"`; `data.exchange.status = "NOT_LISTED"`; `data.syncState.historyStart` là đầu tháng `2021-03-01T00:00:00Z`; trạng thái đồng bộ là `NEW`.
  2. Đọc `instruments` theo `_id`.
     → Mong đợi: `exchange.status=NOT_LISTED`, không có request `/fapi/v1/klines` trong log WireMock lúc tạo.
- Không được xảy ra: không trả `SYMBOL_NOT_FOUND`; không đặt `historyStart` trước tháng đầu tiên có file.
- Dọn dẹp: xoá `_id="BINANCE_UM:OLDUSDT"` và reset WireMock.
- Tự động hoá: JUnit E2E — `MD002_createArchiveOnlyInstrument`

### MD-003 Symbol không tồn tại
- Ưu tiên: P1 · Loại: Neg · Chạy với: giả (WireMock trả listing rỗng, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2 / `SYMBOL_NOT_FOUND` · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: WireMock không trả `XYZUSDT` trong `exchangeInfo` và không trả file archive.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"XYZUSDT","active":true}'`.
     → Mong đợi: HTTP 404; `errorCode="SYMBOL_NOT_FOUND"`; không có `data` thành công.
  2. Tìm `instruments` theo `_id="BINANCE_UM:XYZUSDT"`.
     → Mong đợi: không có document.
- Không được xảy ra: không trả HTTP 400 hoặc 500; không ghi audit create thành công.
- Dọn dẹp: reset WireMock.
- Tự động hoá: test repo **Agent phải viết trước** `InstrumentAdminControllerTest#unknownSymbolIsNotFound`; assert 404 `SYMBOL_NOT_FOUND` và không ghi instrument/audit create.

### MD-004 Thêm coin trùng
- Ưu tiên: P0 · Loại: Neg · Chạy với: giả (WireMock `exchangeInfo`, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2; core envelope lỗi · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: đã có `instruments._id="BINANCE_UM:BTCUSDT"`; WireMock trả symbol `BTCUSDT`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"BTCUSDT","active":true}'`.
     → Mong đợi: HTTP 409; `errorCode="INSTRUMENT_ALREADY_EXISTS"`.
  2. Đếm document `instruments` theo `source=BINANCE_UM,symbol=BTCUSDT`.
     → Mong đợi: đúng 1 document; không đổi `syncState`, phí hoặc tag.
- Không được xảy ra: không tạo document thứ hai; không ghi thêm `audit_log.INSTRUMENT_CREATE`.
- Dọn dẹp: giữ fixture cho ca sau hoặc chạy cleanup chung.
- Tự động hoá: JUnit E2E — `MD004_duplicateInstrumentIsConflict`

### MD-005 Validate request thêm coin
- Ưu tiên: P1 · Loại: Neg · Chạy với: giả (không gọi Binance)
- Loại chạy: local
- Spec: `marketdata.md` §10.2; `README.md` §15 Envelope · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: không có request đang chạy; WireMock được cấu hình fail nếu nhận request sàn.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","active":true}'`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[0].field="symbol"`.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"   ","active":true}'`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; có `data.errors[]` với `field="symbol"` vì symbol chỉ có dấu cách được coi là thiếu.
  3. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"symbol":"BTCUSDT","active":true}'`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; có `data.errors[]` với `field="source"`; không ghi Mongo/audit.
  4. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"BTCUSDT"}'`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; có `data.errors[]` với `field="active"`; không ghi Mongo/audit.
- Không được xảy ra: request lỗi không tạo document dở dang, audit record hoặc gọi `exchangeInfo`/archive.
- Dọn dẹp: reset WireMock.
- Tự động hoá: local curl; **Agent phải viết trước** `InstrumentAdminControllerTest#createValidationErrors`; assert HTTP 400, `COMMON_400` và lần lượt field `symbol` (thiếu/blank), `source`, `active`.

### MD-006 PATCH phí, trượt giá và tag một phần
- Ưu tiên: P1 · Loại: Pos · Chạy với: giả (Binance không được gọi lại, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2 / `PATCH /v1/admin/instruments/{id}` · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-BTC-READY` có `active=true`, `feeBps=5`, `slippageBps=2`, `tags=["top100"]`, `syncState.status=READY`.
- Bước:
  1. Chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3ABTCUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"feeBps":4,"slippageBps":3,"tags":["top100","manual"]}'`.
     → Mong đợi: HTTP 200; response body có `data.costs.feeBps=4`, `data.costs.slippageBps=3`, `data.tags=["top100","manual"]`, giữ nguyên `data.active=true`, `data.syncState.status="READY"`.
  2. Đọc `instruments` theo `_id`.
     → Mong đợi: chỉ hai trường được gửi thay đổi; có `audit_log.action="INSTRUMENT_UPDATE"` và actor từ claim `preferred_username` hoặc `azp`.
- Không được xảy ra: không reset trạng thái READY; không xoá nến; không gọi `exchangeInfo`.
- Dọn dẹp: PATCH lại giá trị fixture hoặc cleanup chung.
- Tự động hoá: JUnit E2E — `MD006_patchInstrumentFields`

### MD-007 Tắt và bật lại coin
- Ưu tiên: P1 · Loại: Reg · Chạy với: giả (Binance không gọi, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2 · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-BTC-READY` có một document `candles_m15`, `lastClosedOpenTime` và trạng thái `READY`; `MD-I-NEW-INACTIVE` đã được seed ở trạng thái inactive/NEW, không có lịch sử; `BackfillRunner` tạm dừng để quan sát trạng thái `NEW` sau reactivation.
- Bước:
  1. Chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3ABTCUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"active":false}'`.
     → Mong đợi: HTTP 200; response body có `data.active=false`; `data.syncState.status="READY"`; document `candles_m15` và `lastClosedOpenTime` còn nguyên.
  2. Chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3ABTCUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"active":true}'`.
     → Mong đợi: HTTP 200; response body có `data.active=true`; coin đã có lịch sử vẫn `READY`; không tạo backfill mới.
  3. Chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3AREACTUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"active":true}'`.
     → Mong đợi: HTTP 200; response body có `data.active=true`; `data.syncState.status="NEW"` theo `Instrument.withActive` hiện có.
- Không được xảy ra: không xoá dữ liệu M15; không tạo duplicate websocket stream trước khi runner nhận thay đổi.
- Dọn dẹp: khôi phục `active` theo trạng thái ban đầu.
- Tự động hoá: JUnit E2E — `MD007_deactivateReactivateInstrument`

### MD-008 Lọc danh sách và phân trang từ 0
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.2; `README.md` §1 và core `PageResponse` · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_VIEWER` (`MD_TOKEN_VIEWER`)
- Điều kiện trước: có `MD-I-LIST-BTC` READY/active/tag `top100`, `MD-I-LIST-ETH` NEW/active, `MD-I-LIST-SOL` READY/inactive/tag `top100`.
- Bước:
  1. Chạy `curl.exe -i -X GET "$base/v1/instruments?source=BINANCE_UM&active=true&status=READY&tag=top100&page=0&size=1" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; `data.data` chứa BTC; `data.metadata.currentPage=0`, `size=1`, `totalElements=1`, `totalPages=1`.
  2. Chạy `curl.exe -i -X GET "$base/v1/instruments?source=BINANCE_UM&active=true&status=READY&tag=top100&page=1&size=1" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; `data.data=[]`; `currentPage=1`; không coi `page=1` là trang đầu.
  3. Chạy `curl.exe -i -X GET "$base/v1/instruments?source=BINANCE_UM&active=true&status=READY&tag=top100&page=0&size=101" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; `data.metadata.size=100` (giới hạn `spring.data.web.pageable.max-page-size=100` trong `application.yml`).
  4. Gửi `GET /v1/instruments?status=FOO` với token VIEWER.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="status"`.
  5. Gửi `GET /v1/instruments?active=maybe` với token VIEWER.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="active"`.
  6. Gửi `GET /v1/instruments?source=NASDAQ` với token VIEWER.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="source"`.
- Không được xảy ra: không dùng one-indexed page; không có endpoint `/v1/instruments/page` thay thế.
- Dọn dẹp: xoá ba fixture list.
- Tự động hoá: Playwright API — `MD008_listFiltersAreZeroBased`

### MD-009 Đọc chi tiết coin và 404
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.2 / `GET /v1/instruments/{id}` · Plan: P0 marketdata Task 6
- Vai trò: `TRADE_BOT_VIEWER` (`MD_TOKEN_VIEWER`)
- Điều kiện trước: `MD-I-BTC-READY` có trạng thái `READY`, tiến độ và costs đã biết.
- Bước:
  1. Chạy `curl.exe -i -X GET "$base/v1/instruments/BINANCE_UM%3ABTCUSDT" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; `data.id`, `data.syncState.status`, `data.syncState.lastClosedOpenTime`, `data.costs.feeBps` khớp Mongo.
  2. Chạy `curl.exe -i -X GET "$base/v1/instruments/BINANCE_UM%3ANOPEUSDT" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 404; `errorCode="INSTRUMENT_NOT_FOUND"`; envelope không có `data` thành công.
- Không được xảy ra: không trả `COMMON_001` hoặc HTTP 400 cho ID hợp lệ nhưng không tồn tại.
- Dọn dẹp: không cần.
- Tự động hoá: Playwright API — `MD009_getInstrumentAndNotFound`

### MD-010 Ma trận quyền ghi coin
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.2; `security.md` §14 · Plan: P0 marketdata Task 6, Task 8
- Vai trò: không token, `TRADE_BOT_VIEWER`, `TRADE_BOT_AI`, `TRADE_BOT_OPERATOR`, `TRADE_BOT_SERVICE`, `TRADE_BOT_ADMIN`
- Điều kiện trước: chưa có instrument `BINANCE_UM:ETHUSDT`; WireMock `exchangeInfo` có `ETHUSDT`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"ETHUSDT","active":false}'`.
     → Mong đợi: HTTP 401; `errorCode="COMMON_401"`.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"ETHUSDT","active":false}'`.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`; không ghi Mongo.
  3. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_AI" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"ETHUSDT","active":false}'`.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`; không ghi Mongo.
  4. Gửi POST tạo `ETHUSDT` với token OPERATOR.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`; không ghi Mongo.
  5. Gửi POST tạo `ETHUSDT` với token SERVICE.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`; không ghi Mongo.
  6. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"ETHUSDT","active":false}'`.
     → Mong đợi: HTTP 201; ID `BINANCE_UM:ETHUSDT`; `active=false`.
  7. Dùng ADMIN PATCH `BINANCE_UM:ETHUSDT` với `{"active":true}`; lặp PATCH không token, rồi với VIEWER, AI, OPERATOR và SERVICE.
     → Mong đợi: ADMIN nhận HTTP 200, `data.active=true`; không token nhận 401 `COMMON_401`; VIEWER, AI, OPERATOR và SERVICE nhận 403 `COMMON_403`; instrument không đổi khi bị từ chối.
- Không được xảy ra: token AI/OPERATOR/SERVICE không được tạo hoặc sửa instrument; lỗi 401 không bị biến thành 500.
- Dọn dẹp: xoá `BINANCE_UM:ETHUSDT`.
- Tự động hoá: JUnit E2E — `MD010_instrumentWriteRoleMatrix`

### MD-011 Ma trận quyền đọc coin
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.2, §10.14; `security.md` §14 · Plan: P0 marketdata Task 6, Task 10
- Vai trò: không token, `TRADE_BOT_VIEWER`, `TRADE_BOT_AI`, `TRADE_BOT_OPERATOR`, `TRADE_BOT_ADMIN`, `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-BTC-READY` tồn tại.
- Bước:
  1. Chạy `curl.exe -i -X GET "$base/v1/instruments"`.
     → Mong đợi: HTTP 401, `COMMON_401`.
  2. Chạy `curl.exe -i -X GET "$base/v1/instruments" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; envelope có `data.data` và `data.metadata`.
  3. Chạy `curl.exe -i -X GET "$base/v1/instruments" -H "Authorization: Bearer $env:MD_TOKEN_AI"`.
     → Mong đợi: HTTP 200; envelope có `data.data` và `data.metadata`.
  4. Chạy `curl.exe -i -X GET "$base/v1/instruments" -H "Authorization: Bearer $env:MD_TOKEN_OPERATOR"`.
     → Mong đợi: HTTP 200 do `TRADE_BOT_OPERATOR` bao gồm `TRADE_BOT_VIEWER`.
  5. Chạy `curl.exe -i -X GET "$base/v1/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN"`.
     → Mong đợi: HTTP 200 do `TRADE_BOT_ADMIN` bao gồm `TRADE_BOT_VIEWER`.
  6. Gửi GET `/v1/instruments/BINANCE_UM%3ABTCUSDT` lần lượt với VIEWER, AI, OPERATOR và ADMIN.
     → Mong đợi: cả bốn role nhận HTTP 200 và cùng `data.id="BINANCE_UM:BTCUSDT"`.
  7. Gửi GET `/v1/instruments` và GET `/v1/instruments/BINANCE_UM%3ABTCUSDT` với SERVICE.
     → Mong đợi: cả hai request nhận HTTP 403 `COMMON_403`.
  8. Gửi GET `/v1/instruments/BINANCE_UM%3ABTCUSDT` không có token.
     → Mong đợi: HTTP 401 `COMMON_401`.
- Không được xảy ra: endpoint đọc không yêu cầu riêng ADMIN; SERVICE không được coi là VIEWER.
- Dọn dẹp: không cần.
- Tự động hoá: Playwright API — `MD011_instrumentReadRoleMatrix`

### MD-012 Resync cho OPERATOR/ADMIN và ghi đè archive
- Ưu tiên: P0 · Loại: Sec · Chạy với: giả (archive/WireMock, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2, §10.8; `security.md` §14 · Plan: P0 marketdata Task 8
- Vai trò: không token, `TRADE_BOT_VIEWER`, `TRADE_BOT_AI`, `TRADE_BOT_SERVICE`, `TRADE_BOT_OPERATOR`, `TRADE_BOT_ADMIN`
- Điều kiện trước: `MD-I-ARCHIVE-FULL` có ngày archive đủ 96 slot, slot 0 close `100`; archive resync trả slot 0 close `101` từ `2024-01-01`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments/BINANCE_UM%3ABTCUSDT/resync?from=2024-01-01" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`; `candles_m15` không đổi.
  2. Gửi cùng request không có token, rồi với AI và SERVICE.
     → Mong đợi: không token nhận 401 `COMMON_401`; AI và SERVICE nhận 403 `COMMON_403`; dữ liệu không đổi.
  3. Gửi cùng request với ADMIN.
     → Mong đợi: HTTP 202 vì `TRADE_BOT_ADMIN` là composite gồm OPERATOR; yêu cầu được enqueue để chạy nền.
  4. Chờ job của bước 3 hoàn tất (instrument về `READY`, không còn `BACKFILLING`) và phục hồi fixture, rồi gửi cùng request với OPERATOR; nếu gửi khi còn `BACKFILLING` sẽ nhận 409.
     → Mong đợi: HTTP 202; instrument chuyển `BACKFILLING`, `phase=ARCHIVE_MONTHLY`, `resyncFrom=2024-01-01`, `attempts=0`.
  5. Sau khi backfill xong, chạy `mongosh $env:MD_MONGODB_URI --eval "const d=db.getSiblingDB('$dbName'); d.candles_m15.findOne({_id:'BINANCE_UM:BTCUSDT|2024-01-01'}); d.audit_log.find({target:'BINANCE_UM:BTCUSDT',action:'INSTRUMENT_RESYNC'}).toArray();"`.
     → Mong đợi: slot 0 close `101`; không có document trùng; `rev` tăng đúng 1 cho lần ghi đổi giá; trong các audit cùng target có record của lần gọi OPERATOR với `action="INSTRUMENT_RESYNC"` và actor khớp claim `preferred_username` của `MD_TOKEN_OPERATOR`. Không đếm record từ lần gọi ADMIN ở bước 3.
- Không được xảy ra: VIEWER không kích hoạt job; resync không tạo nến trùng; backfill thường không ghi đè ngày archive đủ.
- Dọn dẹp: xoá instrument/candle fixture và reset archive stub.
- Tự động hoá: JUnit E2E — `MD012_operatorResyncOverwritesArchive`

### MD-013 Import CSV với `CandleOrigin.IMPORT`
- Ưu tiên: P0 · Loại: Pos · Chạy với: giả (file CSV cục bộ, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.2; `CandleOrigin.IMPORT` · Plan: P0 marketdata Task 8
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-IMPORT-BTC` và `MD-I-IMPORT-MIXED` tồn tại; `MD-CSV-VALID.csv`, `MD-CSV-INVALID.csv` và `MD-CSV-ISO.csv` được sinh bằng script mục 10 của `02-test-data.md`; `time` là epoch milliseconds UTC (ISO-8601 có `Z` cũng được chấp nhận); mỗi mốc chia hết 15 phút.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -F "instrumentId=BINANCE_UM:BTCUSDT" -F "file=@$csvValidPath"` không có token.
     → Mong đợi: HTTP 401 `COMMON_401`; Mongo vẫn chưa có bucket ngày `2026-12-02`.
  2. Chạy cùng request với các token VIEWER, AI, OPERATOR và SERVICE.
     → Mong đợi: cả bốn nhận HTTP 403 `COMMON_403`; Mongo vẫn chưa có bucket ngày `2026-12-02`.
  3. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:BTCUSDT" -F "file=@$csvValidPath"`.
     → Mong đợi: HTTP 200; `data.inserted=2`, `data.changed=0`; không gọi Binance.
  4. Chạy `mongosh $env:MD_MONGODB_URI --eval "const d=db.getSiblingDB('$dbName'); d.candles_m15.findOne({_id:'BINANCE_UM:BTCUSDT|2026-12-02'});"`.
     → Mong đợi: hai slot có giá CSV; vì fixture bắt đầu từ bucket rỗng nên `src=IMPORT`, `n=2`; `rev=0`.
  5. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:IMPORTMIXEDUSDT" -F "file=@$csvIsoPath"`.
     → Mong đợi: HTTP 200; `data.inserted=1`, `data.changed=0`.
  6. Đọc bucket ngày `2026-12-02` của `BINANCE_UM:IMPORTMIXEDUSDT`.
     → Mong đợi: giữ slot 56 từ API, thêm slot 58 từ CSV; `n=2`, `src=MIXED`.
  7. Chụp snapshot bucket, rồi chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:BTCUSDT" -F "file=@$csvInvalidPath"`.
     → Mong đợi: HTTP 400; `errorCode="CSV_INVALID"`; `data.errors[0].field="row[3]"`; toàn bucket không đổi so với snapshot, không ghi bất kỳ dòng nào của file lỗi.
  8. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:NOPEUSDT" -F "file=@$csvValidPath"`.
     → Mong đợi: HTTP 404; `errorCode="INSTRUMENT_NOT_FOUND"`; không ghi candle.
- Không được xảy ra: không ghi `src=API`; không nuốt dòng lỗi; không tạo document ngoài ngày của file.
- Dọn dẹp: xoá instrument/candles import và file tạm.
- Tự động hoá: JUnit E2E — `MD013_importCsvUsesImportOrigin`

### MD-014 Backfill archive theo tháng, ngày rồi API
- Ưu tiên: P1 · Loại: Pos · Chạy với: giả (S3 listing, zip/checksum, Binance REST, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.6 / `ARCHIVE_MONTHLY`, `ARCHIVE_DAILY`, `API_TAIL` · Plan: P0 marketdata Task 8
- Vai trò: runner `TRADE_BOT_SERVICE`; test điều khiển `MutableClock` và provider giả
- Điều kiện trước: test đặt `MutableClock=2026-12-04T15:00:05Z`; `MD-I-BACKFILL-2MONTH` mới tạo, `active=true`, `syncState.status=NEW`; archive có tháng 2026-10, 2026-11 và daily 2026-12-01..03; API fixture có phần tail ngày 2026-12-04.
- Bước:
  1. **Agent phải viết trước** `BackfillRunnerTest#backfillsMonthlyDailyThenApiTail`, rồi chạy `mvn -Dtest=BackfillRunnerTest#backfillsMonthlyDailyThenApiTail test`.
     → Mong đợi: test xác nhận lần lượt `ARCHIVE_MONTHLY` → `ARCHIVE_DAILY` → `API_TAIL`, `monthsTotal/monthsDone`, rồi `READY`; bucket có `n` đúng và `src` phân biệt ARCHIVE/API/MIXED; không dùng API tail trước khi xử lý kho.
- Không được xảy ra: không tải lại tháng đã đủ; không ghi nến chưa đóng; không báo READY khi API tail chưa xong.
- Dọn dẹp: xoá instrument, buckets và reset WireMock.
- Tự động hoá: JUnit/Testcontainers — `BackfillRunnerTest#backfillsMonthlyDailyThenApiTail` (dùng `MutableClock`, không phụ thuộc ngày chạy thật)

### MD-015 Backfill có tiến độ và LeaseLock hai pod
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (2 runner/pod, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.6; collection `locks` · Plan: P0 marketdata Review Focus 2, Task 8
- Vai trò: `TRADE_BOT_SERVICE` runner pod 1 và pod 2
- Điều kiện trước: `MD-I-BACKFILL-LEASE` đang `BACKFILLING`, `monthsDone=1`, `monthsTotal=3`, lease ban đầu null; WireMock giữ request tháng thứ 2 để kiểm đồng thời.
- Bước:
  1. Chạy `mvn -Dtest=BackfillRunnerTest#resumesAfterLeaseExpiryWithoutRedownloadingCompleteMonths test`.
     → Mong đợi: hai runner không cùng claim instrument; sau lease 2 phút hết hạn runner thứ hai tiếp tục từ tháng chưa đủ; tháng hoàn tất không tải lại; `monthsDone` tăng đúng và tiến độ không reset. Lease `locks._id="binance-ws"` thuộc MD-029.
- Không được xảy ra: không có hai pod cùng ghi một phase; không reset tiến độ về 0 khi lease hết hạn.
- Dọn dẹp: xoá instrument fixture (lease backfill nằm trong `instruments.syncState.backfill.lease`); không xoá các lock khác trong database.
- Tự động hoá: JUnit/Testcontainers — `BackfillRunnerTest#resumesAfterLeaseExpiryWithoutRedownloadingCompleteMonths` (Plan Task 8)

### MD-016 Backfill lỗi 5 lần thành ERROR
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (checksum sai, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.6 / checksum SHA-256 · Plan: P0 marketdata Task 8
- Vai trò: `TRADE_BOT_SERVICE` worker; `TRADE_BOT_OPERATOR` resync (`MD_TOKEN_OPERATOR`)
- Điều kiện trước: archive `MD-ARCHIVE-BAD-CHECKSUM` luôn trả checksum sai; instrument `MD-I-BAD-CHECKSUM` ở `BACKFILLING`, attempts=4.
- Bước:
  1. Cho `BackfillRunner` chạy phase monthly kế tiếp.
     → Mong đợi: sau tổng cộng 5 lần phase lỗi liên tiếp (mỗi lần tải checksum thử tối đa 3 lần), `syncState.status=ERROR`; `syncState.lastError=BACKFILL_FAILED`; `syncState.lastErrorDetail` chứa tên file.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments/BINANCE_UM%3AOLDUSDT/resync?from=2021-03-01" -H "Authorization: Bearer $env:MD_TOKEN_OPERATOR"`.
     → Mong đợi: trạng thái về `BACKFILLING`, phase `ARCHIVE_MONTHLY`, attempts=0.
- Không được xảy ra: không báo READY; không ghi dữ liệu từ zip checksum sai; không retry vô hạn.
- Dọn dẹp: xoá instrument và reset WireMock.
- Tự động hoá: JUnit E2E — `MD016_fiveBackfillFailuresBecomeError`

### MD-017 Sync coin READY chỉ ghi nến đã đóng
- Ưu tiên: P0 · Loại: Pos · Chạy với: giả (Binance REST, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.3, §10.7 · Plan: P0 marketdata Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-BTC-SYNC` có `lastClosedOpenTime=2026-12-02T14:15:00Z` nhưng chưa có bucket ngày `2026-12-02`; WireMock `/fapi/v1/time` trả Binance server time `2026-12-02T15:00:05Z`; `MutableClock` của ứng dụng đặt trước `2026-12-02T15:10:05Z`, lệch nhanh hơn Binance 10 phút; klines trả open 14:30, 14:45 và 15:00.
- Bước:
  1. **Agent phải viết trước** `CandleInternalControllerTest#serverTimeExcludesOpenCandleWhenApplicationClockAhead`; dùng `MutableClock=2026-12-02T15:10:05Z` và WireMock Binance `serverTime=2026-12-02T15:00:05Z`.
     → Mong đợi: HTTP 200; `status="OK"`, `inserted=2`, `lastClosedOpenTime="2026-12-02T14:45:00Z"`; chỉ ghi nến 14:30/14:45; query `/fapi/v1/time` một lần, klines `startTime=14:30`, `limit<100`.
  2. Đọc `candles_m15` ngày `2026-12-02`.
     → Mong đợi: slot 58 và 59 có nến; slot 60 không có; `src=API`; `n=2`; `rev=0`.
- Không được xảy ra: không ghi nến đang chạy vào `candles_m15`; không dùng clock local thay cho `serverTime` Binance.
- Dọn dẹp: xoá bucket/ngày và reset WireMock.
- Tự động hoá: JUnit E2E — `MD017_syncWritesClosedCandlesOnly`

### MD-018 Sync lặp idempotent và sửa giá tăng rev
- Ưu tiên: P0 · Loại: Reg · Chạy với: giả (Binance REST, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §7.2, §10.7; `README.md` §15 Idempotency · Plan: P0 marketdata Task 2, Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-IDEMPOTENT-BTC` có nến API đã ghi và `syncState.lastError=EXTERNAL_SERVICE_FAILED`; lưu snapshot `n`, `rev`, `version`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 200; `inserted=0`; `n`, `rev`, `version` và số document `candles_m15` không đổi; `syncState.lastError=null`; không ghi lại bucket nến khi merge không modified.
  2. Chạy lại đúng lệnh curl ở bước 1 với cùng WireMock response và serverTime.
     → Mong đợi: HTTP 200; lần lặp không đổi `n`, `rev`, `version`; `syncState.lastError` vẫn là `null`; không ghi lại bucket nến lần nữa.
- Không được xảy ra: không dùng `$inc` mù cho `n`; không tạo document trùng.
- Dọn dẹp: xoá bucket và reset stub.
- Tự động hoá: JUnit E2E — `MD018_syncIsIdempotentAndRevisioned`

### MD-019 Sync timeout và retry lỗi mạng
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (WireMock chậm/reset, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.9 / 60 giây, retry 0.5/1/2 giây · Plan: P0 marketdata Task 4, Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: giữ timeout sync mặc định 60 giây; `MD-I-BTC-SYNC`, `MD-I-SLOW`, `MD-I-RETRY`, `MD-I-OK-A` và `MD-I-OK-B` đều `READY`; lưu snapshot `lastSyncAt` của `MD-I-SLOW`; BTC trả nến nhanh, `MD-I-SLOW` trễ hơn 60 giây, `MD-I-RETRY` reset request đầu rồi trả nến ở request thứ hai, `MD-I-OK-A/B` trả nến ngay. Một lỗi trên năm coin là đúng 20%, không vượt ngưỡng 503.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT","BINANCE_UM:RETRYUSDT","BINANCE_UM:SLOWUSDT","BINANCE_UM:OKAUSDT","BINANCE_UM:OKBUSDT"]}'`.
     → Mong đợi: HTTP 200 vì chỉ 1/5 coin lỗi; `RETRYUSDT` có `status="OK"` sau đúng 2 request; `SLOWUSDT` có `status="ERROR"`, `error="SYNC_TIMEOUT"`; Mongo ghi `syncState.lastError="SYNC_TIMEOUT"` và cập nhật `lastSyncAt` so với snapshot trước request. BTC, `OKAUSDT` và `OKBUSDT` có `status="OK"` và có nến. Request kết thúc trong giới hạn 60 giây; WireMock không ghi dữ liệu trễ sau khi sync timeout.
- Không được xảy ra: không quá 3 lần retry ngoài request đầu; không để tác vụ chậm ghi dữ liệu sau khi test đã đóng context mà không có lifecycle cleanup.
- Dọn dẹp: reset WireMock, chờ executor hoàn tất, xoá fixture.
- Tự động hoá: JUnit E2E — `MD019_syncRetryAndTimeout`

### MD-020 Binance 429 và `BinanceWeightLimiter`
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (WireMock 429, Mongo thật; chờ Retry-After thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.9 · Plan: P0 marketdata Task 3, Task 4, Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-RATE-LIMIT` READY; lưu snapshot `syncState.lastSyncAt`; làm nóng cache exchangeInfo; request klines đầu nhận 429 `Retry-After: 30`; sau 30 giây WireMock trả thành công; limiter tối đa 1200 weight/phút.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:RATEUSDT"]}'`.
     → Mong đợi: HTTP 503; `errorCode="TRADE_BOT_DEPENDENCY_UNAVAILABLE"`; limiter pause 30 giây. Lỗi từng coin không nằm trong body 503; Mongo ghi `syncState.lastError="EXTERNAL_RATE_LIMITED"` và cập nhật `lastSyncAt` so với snapshot trước request.
  2. Chạy lại đúng lệnh curl ngay lập tức.
     → Mong đợi: HTTP 503; limiter từ chối trước mạng; WireMock không nhận request `fapi` mới.
  3. Chờ 30 giây theo `Retry-After`, cấu hình WireMock trả thành công rồi gọi sync lại.
     → Mong đợi: HTTP 200; `RATEUSDT` có `status="OK"`; WireMock nhận request klines mới; Mongo `syncState.lastError=null` và `lastSyncAt` cập nhật.
- Không được xảy ra: không gọi `limit>1000`; không chờ block trong request 60 giây.
- Dọn dẹp: khởi động lại service để xoá trạng thái limiter trong bộ nhớ, hoặc chờ hết `Retry-After`; sau đó reset WireMock.
- Tự động hoá: JUnit E2E — `MD020_rateLimit429AndWeightLimiter`

### MD-021 Binance 418 chặn toàn bộ fapi
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (WireMock 418, clock giả, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.3, §10.9 · Plan: P0 marketdata Task 3, Task 4, Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-RATE-LIMIT` READY, lưu snapshot `syncState.lastSyncAt`; WireMock trả 418 `Retry-After: 120` cho request klines đầu; cùng `BinanceWeightLimiter` được dùng cho mọi endpoint fapi; test tiêm `MutableClock`.
- Bước:
  1. Chạy `mvn -Dtest=BinanceKlineProviderTest#status418PausesAllCallsAndThrowsIpBanned test`.
     → Mong đợi: lỗi có mã `EXTERNAL_IP_BANNED`; gọi `getServerTime()` trong thời gian pause bị từ chối mà không gửi request mới; sau khi tiến `MutableClock` tới giây 121, request fapi được phép lại.
  2. **Agent phải viết trước** `CandleInternalControllerTest#ipBanReturnsDependencyUnavailable`; cấu hình provider trả 418 rồi gọi API sync bằng test client.
     → Mong đợi: HTTP 503, envelope `TRADE_BOT_DEPENDENCY_UNAVAILABLE`; không ghi candle từ response lỗi; Mongo ghi `syncState.lastError="EXTERNAL_IP_BANNED"` và cập nhật `lastSyncAt` so với snapshot trước request.
- Không được xảy ra: không chỉ chặn một coin; không tiếp tục gọi fapi khi IP đang bị ban.
- Dọn dẹp: reset limiter/WireMock.
- Tự động hoá: JUnit repo; bước 1 có trong plan; bước 2 cần viết trước.

### MD-022 Chính sách 503 theo tỷ lệ lỗi
- Ưu tiên: P0 · Loại: Bnd · Chạy với: giả (WireMock lỗi chọn lọc, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.3 / `trade-bot.sync.max-fail-ratio=0.2` · Plan: P0 marketdata Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-RATIO-A` đến `MD-I-RATIO-E` là năm instrument READY; đặt `RATIOAUSDT.syncState.lastError=EXTERNAL_RATE_LIMITED` và lưu snapshot `lastSyncAt` của `RATIOAUSDT`, `RATIOBUSDT`, `RATIOCUSDT`; `MD-I-BACKFILL-ERROR` ở trạng thái ERROR với `lastError=BACKFILL_FAILED`; WireMock trả HTTP 502 cho klines của một rồi hai coin READY; adapter có tối đa 3 lần retry sau request đầu.
- Bước:
  1. Cấu hình riêng `RATIOCUSDT` trả HTTP 502; các coin khác trả thành công. Gọi `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:RATIOAUSDT","BINANCE_UM:RATIOBUSDT","BINANCE_UM:RATIOCUSDT","BINANCE_UM:RATIODUSDT","BINANCE_UM:RATIOEUSDT","BINANCE_UM:BACKFILLERRUSDT"]}'`.
     → Mong đợi: HTTP 200 vì có 1 lỗi trong 5 coin READY; `RATIOCUSDT` có `status="ERROR"`, `error="EXTERNAL_SERVICE_FAILED"`; Mongo ghi `syncState.lastError="EXTERNAL_SERVICE_FAILED"` và cập nhật `lastSyncAt` so với snapshot. `RATIOAUSDT` sync thành công và xoá `syncState.lastError` về `null`. `BACKFILLERRUSDT` có `status="ERROR"`, `error="BACKFILL_FAILED"` và không bị tính vào ngưỡng; ba coin READY còn lại thành công; metric lỗi tăng. Request journal có 4 request klines cho `RATIOCUSDT` (request đầu + 3 retry), một request cho mỗi coin READY thành công và 0 cho `BACKFILLERRUSDT`.
  2. Cấu hình thêm `RATIOBUSDT` trả HTTP 502, rồi gọi lại cùng body sáu ID với hai coin lỗi READY.
     → Mong đợi: HTTP 503; `errorCode="TRADE_BOT_DEPENDENCY_UNAVAILABLE"`; body không có `results`; Mongo ghi `RATIOBUSDT` và `RATIOCUSDT` với `syncState.lastError="EXTERNAL_SERVICE_FAILED"`, `lastSyncAt` cập nhật so với snapshot; log/metric ghi lỗi từng coin. Request journal có 4 request klines cho từng coin lỗi `RATIOBUSDT`/`RATIOCUSDT` và một request cho mỗi coin READY thành công.
- Không được xảy ra: 1/5 không bị coi là vượt 20%; lỗi lẻ không làm mất kết quả coin khoẻ.
- Dọn dẹp: reset các coin và WireMock.
- Tự động hoá: local API cho biên 1/5 và 2/5. **Agent phải viết trước** `CandleSyncCommandServiceTest#mongoFailureReturnsDependencyUnavailable`; assert `DataAccessException` cho ra `TRADE_BOT_DEPENDENCY_UNAVAILABLE`/503 qua envelope core.

### MD-023 ExchangeInfoRefresher
- Ưu tiên: P2 · Loại: Reg · Chạy với: giả (exchangeInfo, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.5, §10.7 · Plan: P0 marketdata Review Focus 5, Task 7
- Vai trò: `ExchangeInfoRefresher` và Binance provider; test repo điều khiển Mongo, WireMock và `MutableClock`.
- Điều kiện trước: BTC READY; `MutableClock=2026-12-04T15:00:05Z`; WireMock có thể trả lần lượt `SETTLING`, `TRADING` với deliveryDate đã qua thời điểm này, và snapshot thiếu BTC; provider dùng `exchangeInfoTtl=6h`.
- Bước:
  1. Chạy `mvn -Dtest=ExchangeInfoRefresherTest test` với fixture `SETTLING`, `TRADING` có deliveryDate đã qua, và snapshot thiếu BTC.
     → Mong đợi: với `SETTLING` tải nốt candle đã đóng rồi đặt `DELISTED`; deliveryDate đã qua cũng đặt `DELISTED`; khi thiếu symbol thì giữ `READY`, giữ exchange hiện có và log WARN.
  2. Chạy `mvn -Dtest=BinanceKlineProviderTest#exchangeInfoCachedForTtl test`.
     → Mong đợi: hai lần lấy exchangeInfo trong TTL chỉ gửi một request WireMock.
  3. **Agent phải viết trước** `BinanceKlineProviderTest#exchangeInfoCacheExpiresAfterTtl`; dùng `MutableClock` tiến quá 6 giờ rồi gọi lại provider.
     → Mong đợi: cache hết hạn và provider gửi đúng một request refresh mới.
- Không được xảy ra: không đánh dấu DELISTED chỉ vì response thiếu symbol một lần; không gọi klines sau khi đã DELISTED.
- Dọn dẹp: khôi phục fixture READY.
- Tự động hoá: JUnit repo; bước 1 và 2 có trong plan; bước 3 cần viết trước.

### MD-024 Dò chỗ trống và `gapsConfirmed`
- Ưu tiên: P1 · Loại: Bnd · Chạy với: giả (Binance REST, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.7 · Plan: P0 marketdata Task 7
- Vai trò: `CandleSyncCommandService`; test API qua controller test client với `TRADE_BOT_SERVICE`.
- Điều kiện trước: `MutableClock` và Binance `serverTime` cùng ở `2026-12-03T15:00:05Z`; `MD-I-GAPS` có ngày `2026-12-02` thiếu slot 5 và 37, slot 5 Binance trả lại được còn slot 37 trả rỗng; ngày `2026-12-01` thiếu slot 5 dù nằm trong cửa sổ 3 ngày nhưng trước `historyStart=2026-12-02`; ngày `2026-11-30` nằm ngoài cửa sổ.
- Bước:
  1. Chạy `mvn -Dtest=GapDetectorTest test` với fixture `MD-I-GAPS`; `MutableClock` và Binance `serverTime` cùng ở `2026-12-03T15:00:05Z`.
     → Mong đợi: slot 37 được nhận diện là gap; không đưa ngày `2026-12-01` (trong cửa sổ nhưng trước `historyStart`) hoặc `2026-11-30` (ngoài cửa sổ) vào repair.
  2. **Agent phải viết trước** `CandleSyncCommandServiceTest#repairsRecentGapsAndConfirmsMissingSlots`; gọi sync qua controller test client với `MutableClock` và WireMock.
     → Mong đợi: slot 5 được lấp; slot 37 được thêm vào `gapsConfirmed`; `gapsFilled=1`; không gọi repair ngày hôm nay, ngày `2026-12-01` trước `historyStart`, hoặc ngày `2026-11-30` ngoài cửa sổ.
- Không được xảy ra: không đánh dấu gap trước khi đã thử API; không sửa `gapsConfirmed` thành nến giả.
- Dọn dẹp: xoá buckets và reset stub.
- Tự động hoá: JUnit repo; bước 1 có trong plan; bước 2 cần viết trước.

### MD-025 Sync từ chối danh sách rỗng, ID lạ và source sai
- Ưu tiên: P1 · Loại: Neg · Chạy với: giả (Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.3; `CandleDayEntity` version · Plan: P0 marketdata Task 2, Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-BTC-READY` active/READY; `MD-I-SOURCE-MISMATCH` tồn tại với ID `OKX:BTCUSDT`; `BINANCE_UM:NOPEUSDT` không tồn tại. Ghi snapshot bucket BTC và reset provider journal.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":[]}'`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="instruments"`; không gọi provider.
  2. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT","BINANCE_UM:NOPEUSDT"]}'`.
     → Mong đợi: HTTP 404; `errorCode="INSTRUMENT_NOT_FOUND"`; từ chối toàn request; bucket BTC không đổi và không gọi provider.
  3. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"NASDAQ","instruments":["NASDAQ:MSFT"]}'`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="source"`; không gọi provider.
  4. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["OKX:BTCUSDT"]}'`.
     → Mong đợi: HTTP 400; `errorCode="INSTRUMENT_SOURCE_MISMATCH"`; không gọi provider.
  5. Đối chiếu MD-037: bỏ trường `instruments` hoặc gửi `null` thì cùng nghĩa là lấy tất cả coin active của source.
- Không được xảy ra: `[]` không sync toàn hệ thống; ID lạ không tạo kết quả một phần; không mất slot, tạo document trùng hoặc ghi candle từ source khác.
- Dọn dẹp: xoá bucket và reset stub.
- Tự động hoá: local API; **Agent phải viết trước** `CandleInternalControllerTest#rejectsEmptyUnknownAndUnsupportedSyncInputs`; assert status, `errorCode`, `data.errors[].field` và không gọi provider/không ghi một phần.

### MD-026 Websocket nến đang chạy ghi `candles_live`
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (server WebSocket Binance, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §7.2b, §10.14 · Plan: P0 marketdata Task 10
- Vai trò: `TRADE_BOT_VIEWER` (`MD_TOKEN_VIEWER`) đọc; runner `TRADE_BOT_SERVICE`.
- Điều kiện trước: `MD-I-WS-BTC` active và READY; server giả gửi kline `BTCUSDT`, `x=false`, openTime `2026-12-02T15:15:00Z`.
- Bước:
  1. Gửi message kline đang chạy qua WebSocket.
     → Mong đợi: sau tối đa 5 giây, `candles_live._id="BINANCE_UM:BTCUSDT"` có `openTime`, OHLCV, `eventTime`, `updatedAt`; `candles_m15` chưa có slot tương ứng.
  2. Gửi message `x=false` mới hơn với cùng openTime.
     → Mong đợi: lần flush tiếp theo ghi giá mới; chỉ một document live.
  3. Gọi GET `/v1/instruments/BINANCE_UM%3ABTCUSDT/live` bằng test client với token ADMIN.
     → Mong đợi: HTTP 200; giá khớp event live mới nhất; `stale=false` khi `updatedAt` chưa quá 15 giây.
- Không được xảy ra: không ghi nến đang chạy vào `candles_m15`; không tạo nhiều document live cho một coin.
- Dọn dẹp: đóng server WebSocket giả, xoá live document.
- Tự động hoá: **Agent phải viết trước** `LiveStreamRunnerTest#runningKlineUpdatesLiveEndpoint`; assert flush trong 5 giây, không ghi M15 và GET live trả giá mới.

### MD-027 Websocket nến đóng ghi M15 một lần
- Ưu tiên: P1 · Loại: Pos · Chạy với: giả (server WebSocket Binance, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.14 · Plan: P0 marketdata Task 10
- Vai trò: runner `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-WS-BTC` active; bucket ngày chưa đầy; server giả sẵn sàng gửi cùng message `x=true` hai lần.
- Bước:
  1. Gửi message kline `x=true`.
     → Mong đợi: `candles_m15` có đúng slot theo UTC; `src=WS`; `n` tăng 1; `lastClosedOpenTime` tăng; SeriesCache được append.
  2. Gửi lại y hệt message.
     → Mong đợi: `n`, `rev`, `version` không đổi; không có document thứ hai; không ghi DB lần hai nếu merge không modified.
- Không được xảy ra: không lưu kline chưa đóng; không giảm `lastClosedOpenTime`.
- Dọn dẹp: xoá bucket/live và invalidate cache.
- Tự động hoá: **Agent phải viết trước** `LiveStreamRunnerTest#closedKlinePersistsOnce`; assert duplicate `x=true` không tăng `n`, `rev`, `version` và không ghi DB lần hai.

### MD-028 Websocket reconnect và bỏ message cũ
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (server WebSocket Binance, clock giả, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.14 / backoff 1, 2, 4 và tăng dần tới tối đa 60 giây · Plan: P0 marketdata Task 10
- Vai trò: runner `TRADE_BOT_SERVICE`
- Điều kiện trước: stream BTC đang kết nối; có message `eventTime=2026-12-02T15:20:00Z` rồi server đóng socket.
- Bước:
  1. Đóng kết nối server giả.
     → Mong đợi: client ghi nhận disconnected, metric `tradebot_ws_reconnects_total` tăng và thử reconnect theo backoff tối đa 60 giây.
  2. Cho kết nối mới nhận message có `eventTime` cũ hơn bản đang giữ.
     → Mong đợi: bỏ message; giá trong `candles_live` không lùi; không ghi M15.
  3. Cho kết nối mới nhận message mới hơn.
     → Mong đợi: cập nhật live và flush trong 5 giây.
- Không được xảy ra: không mở reconnect vô hạn không backoff; không mất message mới sau khi socket nối lại.
- Dọn dẹp: stop stream và reset metric test.
- Tự động hoá: **Agent phải viết trước** `LiveStreamRunnerTest#websocketReconnectUsesBackoffAndDropsOldEvents`; dùng clock giả, assert backoff, message cũ bị bỏ và M15 không bị ghi.

### MD-029 Lease `binance-ws` và deactivate unsubscribe
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (hai pod runner, server WebSocket, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.14 / `locks._id="binance-ws"` · Plan: P0 marketdata Task 10
- Vai trò: hai runner `TRADE_BOT_SERVICE`
- Điều kiện trước: hai pod giả cùng thấy BTC active READY; lease TTL 30 giây, renew mỗi 10 giây.
- Bước:
  1. Khởi động runner pod 1 và pod 2.
     → Mong đợi: chỉ một pod gửi `SUBSCRIBE`/start; `locks` có owner duy nhất; pod còn lại không mở stream.
  2. Graceful stop pod 1.
     → Mong đợi: pod 1 release lease; pod 2 nhận lease trong tối đa 10 giây và start stream.
  3. Trong test client, PATCH `/v1/admin/instruments/BINANCE_UM%3ABTCUSDT` với `{"active":false}` bằng ADMIN khi pod 2 giữ lease.
     → Mong đợi: HTTP 200; response body có `data.active=false`; runner gửi `UNSUBSCRIBE`; xoá `candles_live._id="BINANCE_UM:BTCUSDT"`; `candles_m15` vẫn giữ.
  4. Trong test client, PATCH cùng URI với `{"active":true}` bằng ADMIN khi runner pod 2 giữ lease.
     → Mong đợi: HTTP 200; response body có `data.active=true`; runner gửi `SUBSCRIBE` cho `btcusdt@kline_15m`; live document được tạo lại sau event mới.
- Không được xảy ra: không có hai pod cùng giữ lease; không xoá candles_m15 khi deactivate; không bỏ đăng ký stream khi bật lại coin.
- Dọn dẹp: stop hai runner, xoá lock/live.
- Tự động hoá: **Agent phải viết trước** `LiveStreamRunnerTest#leaseAndInstrumentActivationManageSubscriptions`; assert lease transfer, `UNSUBSCRIBE` lúc deactivate và `SUBSCRIBE` khi reactivate.

### MD-030 Live API nhiều coin và trạng thái stale
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.14 / `GET /v1/instruments/live?ids=` · Plan: P0 marketdata Task 10
- Vai trò: `TRADE_BOT_VIEWER` (`MD_TOKEN_VIEWER`); ma trận role `/live` ở MD-035
- Điều kiện trước: seed bằng thời điểm tương đối: BTC `updatedAt=now-3s`, ETH `updatedAt=now-16s`; dùng dấu phẩy giữa hai ID như plan P0 Task 10.
- Bước:
  1. Chạy `curl.exe -i -X GET "$base/v1/instruments/live?ids=BINANCE_UM%3ABTCUSDT,BINANCE_UM%3AETHUSDT" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; trả đúng hai coin; BTC `stale=false`, ETH `stale=true` theo ngưỡng 15 giây.
  2. Gọi endpoint với `ids=BINANCE_UM%3ABTCUSDT,BINANCE_UM%3ANOPEUSDT`.
     → Mong đợi: HTTP 404; `errorCode="INSTRUMENT_NOT_FOUND"`; request bị từ chối toàn bộ, không trả dữ liệu BTC một phần.
  3. Gọi endpoint với `ids=`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="ids"`; không trả tất cả coin.
  4. Gọi endpoint không có query parameter `ids`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="ids"`; không trả tất cả coin.
  5. Xoá document `BINANCE_UM:BTCUSDT` khỏi `candles_live`, rồi gọi endpoint với `ids=BINANCE_UM%3ABTCUSDT`.
     → Mong đợi: HTTP 200; instrument BTC vẫn có trong kết quả với `stale=true` và không có giá OHLCV.
- Không được xảy ra: không trả live của coin ngoài danh sách; không đánh dấu stale bằng mốc thời gian cố định đã cũ.
- Dọn dẹp: xoá live fixtures.
- Tự động hoá: Playwright API — `MD030_liveBatchRejectsInvalidIdsAndMarksMissingLiveStale`

### MD-031 Resample H1/H4/D1 và SeriesQualityChecker
- Ưu tiên: P1 · Loại: Reg · Chạy với: giả (dataset tính tay, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.10, §10.11 · Plan: P0 marketdata Task 9
- Vai trò: JUnit domain test, không cần HTTP token
- Điều kiện trước: dataset `MD-SERIES-H1-H4-D1` có M15 UTC và `gapsConfirmed`; dataset có 1 gap H1 được xác nhận, 1 gap H4 được xác nhận, 7 gap D1 được xác nhận, 1 gap chưa xác nhận, một nến giá sai và tỷ lệ thiếu vượt 0.5%.
-- Bước:
  1. Chạy `mvn -Dtest=ResamplerTest#h1FromFourM15 test`.
     → Mong đợi: open lấy M15 đầu có dữ liệu, close lấy M15 cuối; bar đang chạy không được trả.
  2. Chạy `mvn -Dtest=ResamplerTest#h1WithOneConfirmedGapIsIncomplete test`.
     → Mong đợi: H1 có một gap confirmed trả `incomplete=true`, vì H1 không cho phép gap.
  3. Chạy `mvn -Dtest=ResamplerTest#h4WithOneConfirmedGapIsBuilt test`.
     → Mong đợi: H4 có một gap confirmed vẫn dựng được và `incomplete=false`.
  4. Chạy `mvn -Dtest=ResamplerTest#h4WithOneUnconfirmedGapIsIncomplete test`.
     → Mong đợi: H4 có một gap chưa xác nhận trả `incomplete=true`.
  5. Chạy `mvn -Dtest=ResamplerTest#d1AllowsSixConfirmedGaps_sevenIsIncomplete test`.
     → Mong đợi: 6 gap dựng được; 7 gap `incomplete=true`.
  6. Chạy `mvn -Dtest=SeriesQualityCheckerTest test` với fixture `MD-SERIES-H1-H4-D1`.
     → Mong đợi: giá sai và thiếu vượt 0.5% là issue blocking, issue có `day` và `code`; thiếu trong `gapsConfirmed` không bị tính lại.
- Không được xảy ra: không dùng nến chưa đóng; không bỏ qua gap chưa xác nhận; không đánh dấu blocking cho gap đã xác nhận trong ngưỡng.
- Dọn dẹp: xoá dataset test/cache.
- Tự động hoá: JUnit — `ResamplerTest`, `SeriesQualityCheckerTest`

### MD-032 Pipeline tick Phase 0 chỉ sync
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (Binance REST, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.12; pipeline tick · Plan: P0 marketdata Task 11
- Vai trò: không token, `TRADE_BOT_VIEWER`, `TRADE_BOT_AI`, `TRADE_BOT_OPERATOR`, `TRADE_BOT_ADMIN`, `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-TICK-BTC` READY; service có thể gọi sync; `setups` là danh sách không rỗng chứa `MD-SETUP-PLACEHOLDER`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/pipeline/tick" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" -H "Idempotency-Key: md-tick-001" -H "X-Job-Run-Id: md-run-001" --data-raw '{"source":"BINANCE_UM","setups":["MD-SETUP-PLACEHOLDER"]}'`.
     → Mong đợi: HTTP 200; `data.sync` có kết quả sync; `data.scan=null`; stdout JSON có `jobRunId="md-run-001"`; `Idempotency-Key` chỉ phục vụ log/MDC, không nằm trong response; `setups` không tạo scan Phase 0.
  2. Chạy lại `curl.exe -i -X POST "$base/v1/internal/pipeline/tick" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" -H "Idempotency-Key: md-tick-001" -H "X-Job-Run-Id: md-run-001" --data-raw '{"source":"BINANCE_UM","setups":["MD-SETUP-PLACEHOLDER"]}'`.
     → Mong đợi: HTTP 200; sync idempotent; `inserted=0`, `n`/`rev` không đổi. Header chỉ được ghi vào log MDC theo plan, không khẳng định server khử trùng request bằng key.
  3. Chạy `curl.exe -i -X POST "$base/v1/internal/pipeline/tick" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" -H "Idempotency-Key: md-tick-admin" -H "X-Job-Run-Id: md-run-admin" --data-raw '{"source":"BINANCE_UM","setups":["MD-SETUP-PLACEHOLDER"]}'`.
     → Mong đợi: HTTP 403, `COMMON_403`; endpoint chỉ cho SERVICE.
  4. Chạy `curl.exe -i -X POST "$base/v1/internal/pipeline/tick" -H "Authorization: Bearer $env:MD_TOKEN_AI" -H "Content-Type: application/json" -H "Idempotency-Key: md-tick-ai" -H "X-Job-Run-Id: md-run-ai" --data-raw '{"source":"BINANCE_UM","setups":["MD-SETUP-PLACEHOLDER"]}'`.
     → Mong đợi: HTTP 403, `COMMON_403`; chỉ service được gọi endpoint nội bộ này.
  5. Gửi cùng POST lần lượt không token, với VIEWER và với OPERATOR.
     → Mong đợi: không token nhận 401 `COMMON_401`; VIEWER/OPERATOR nhận 403 `COMMON_403`; không gọi sync.
- Không được xảy ra: không gọi scan; không ghi nến trùng; không retry ngoài policy của job-service khi response 200.
- Dọn dẹp: xoá dữ liệu BTC và log test.
- Tự động hoá: JUnit E2E — `MD032_pipelineTickRunsSyncOnly`

### MD-033 Health và metric marketdata
- Ưu tiên: P2 · Loại: Reg · Chạy với: Mongo thật, WireMock Binance
- Loại chạy: local
- Spec: `marketdata.md` §10.14; `README.md` §16 · Plan: P0 marketdata Task 12
- Vai trò: probe nội bộ trên management port 8081; gọi actuator không kèm token
- Điều kiện trước: service chạy API port 8080 và actuator port 8081; `MD-I-RATE-LIMIT` ở READY; WireMock trả HTTP 502 cho klines của `RATEUSDT` sau 3 lần retry để sync tạo metric lỗi.
- Bước:
  1. Chạy `curl.exe -i -X GET "http://localhost:8081/actuator/health"`.
     → Mong đợi: HTTP 200; body có status `UP` khi Mongo và worker bình thường.
  2. Chạy `curl.exe -i -X GET "http://localhost:8081/actuator/prometheus"` sau một sync lỗi.
     → Mong đợi: HTTP 200; text có series `tradebot_instrument_sync_error` với label `instrument` xác định `BINANCE_UM:RATEUSDT` và counter lớn hơn 0; có family `tradebot_binance_weight_used`.
- Không được xảy ra: actuator không chạy trên cổng API 8080 nếu plan đã tách cổng; `DEGRADED` không trả HTTP 503.
- Dọn dẹp: reset metric test và stop service.
- Tự động hoá: local API; kiểm tra health UP và metric sync-error/weight. WebSocket health/metrics được kiểm tra riêng ở MD-055.

### MD-055 Health DEGRADED và metric WebSocket/live
- Ưu tiên: P2 · Loại: Reg · Chạy với: server WebSocket giả và Mongo Testcontainers
- Loại chạy: repo
- Spec: `marketdata.md` §10.14; `README.md` §16 · Plan: P0 marketdata Task 12
- Vai trò: probe nội bộ trên management port 8081; gọi actuator không kèm token
- Điều kiện trước: profile test khởi tạo WebSocket runner với server giả và management port; Mongo Testcontainers sẵn sàng; metric registry được reset giữa test.
- Bước:
  1. **Agent phải viết trước** `MarketDataHealthMetricsTest#websocketDisconnectReportsDegradedAndLiveMetrics`; ngắt server WebSocket giả quá 60 giây, rồi gọi health và Prometheus endpoint bằng test client.
     → Mong đợi: health HTTP 200 với status `DEGRADED`; có metric family `tradebot_ws_connections`, `tradebot_ws_streams`, `tradebot_ws_lag_seconds`, `tradebot_live_stale_instruments`, mỗi family có sample; trạng thái DEGRADED không trả 503.
- Không được xảy ra: actuator không chạy trên cổng API 8080 khi management port tách riêng; liveness không kill pod chỉ vì DEGRADED.
- Dọn dẹp: đóng WebSocket server giả và reset metric registry.
- Tự động hoá: **Agent phải viết trước** `MarketDataHealthMetricsTest#websocketDisconnectReportsDegradedAndLiveMetrics`; Maven command: `mvn -Dtest=MarketDataHealthMetricsTest#websocketDisconnectReportsDegradedAndLiveMetrics test`.

### MD-034 Chạy thật với Binance: BTCUSDT một tháng
- Ưu tiên: P2 · Loại: Perf · Chạy với: THẬT (Binance `fapi.binance.com`, `data.binance.vision`, `fstream.binance.com`; Mongo local thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.1, §10.6, §10.7, §10.14 · Plan: P0 marketdata Task 4, Task 8, Task 10, Task 13
- Vai trò: `TRADE_BOT_ADMIN`, `TRADE_BOT_SERVICE`; token lấy từ biến `MD_TOKEN_ADMIN`, `MD_TOKEN_SERVICE`
- Điều kiện trước: chỉ chạy trong database riêng `trade-bot-mcrs-e2e-marketdata`; chưa có instrument `BINANCE_UM:BTCUSDT` hoặc candle của nó; PowerShell phải dừng nếu `$env:MD_RUN_REAL_BINANCE -ne 'true'`; outbound tới `fapi.binance.com`, `data.binance.vision`, `s3-ap-northeast-1.amazonaws.com`, `fstream.binance.com`; không dùng WireMock; Binance weight dưới 1200/phút. Cửa sổ 30 ngày UTC căn theo M15 được tính một lần và lưu vào `MD_REAL_START`, `MD_REAL_END`.
- Bước:
  1. Chạy PowerShell:
     ```powershell
     if ($dbName -ne 'trade-bot-mcrs-e2e-marketdata') { throw 'MD-034 only allows the dedicated trade-bot-mcrs-e2e-marketdata database.' }
     if ($env:MD_RUN_REAL_BINANCE -ne 'true') { throw 'Set MD_RUN_REAL_BINANCE=true to run this case.' }
     $endSeconds = [long][math]::Floor([DateTimeOffset]::UtcNow.ToUnixTimeSeconds() / 900) * 900
     $end = [DateTimeOffset]::FromUnixTimeSeconds($endSeconds)
     $start = $end.AddDays(-30)
     $env:MD_REAL_START = [string]$start.ToUnixTimeMilliseconds()
     $env:MD_REAL_END = [string]$end.ToUnixTimeMilliseconds()
     ```
     → Mong đợi: khoảng kiểm thử dài đúng 30 ngày, hai đầu căn mốc 15 phút UTC; giữ nguyên giá trị này suốt case.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","symbol":"BTCUSDT","active":false}'`.
     → Mong đợi: HTTP 201; `data.id="BINANCE_UM:BTCUSDT"`; `data.exchange.status="TRADING"`; `data.active=false`; chưa bắt đầu backfill tự động.
  3. Giới hạn fixture database test vào khoảng 30 ngày bằng lệnh:
     ```powershell
     if ($env:MD_RUN_REAL_BINANCE -ne 'true') { throw 'Set MD_RUN_REAL_BINANCE=true to run this case.' }
     if ($dbName -ne 'trade-bot-mcrs-e2e-marketdata') { throw 'MD-034 only allows the dedicated trade-bot-mcrs-e2e-marketdata database.' }
     $startDate = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$env:MD_REAL_START).UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ssZ')
     $mongoJs = 'const d=db.getSiblingDB("' + $dbName + '"); d.instruments.updateOne({_id:"BINANCE_UM:BTCUSDT"},{$set:{"syncState.historyStart":new Date("' + $startDate + '")}})'
     mongosh $env:MD_MONGODB_URI --eval $mongoJs
     ```
     → Mong đợi: thao tác kỹ thuật riêng của fixture MD-034 đặt `syncState.historyStart` bằng đầu cửa sổ trong database E2E được chỉ định; đây không phải API contract và không được chạy ở database khác.
  4. Chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3ABTCUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"active":true}'`.
     → Mong đợi: HTTP 200; response body có `data.active=true`; instrument ở `NEW` rồi runner bắt đầu backfill.
  5. Chờ runner hoàn tất backfill cho cửa sổ 30 ngày.
     → Mong đợi: backfill chuyển `NEW` → `BACKFILLING` → `READY`; chỉ ghi nến đã đóng.
  6. Từ repository root, chạy `pwsh -NoProfile -File .\docs\superpowers\test-cases\tradebot\scripts\Compare-MarketdataKlines.ps1`.
     → Mong đợi: script lấy tuần tự các trang `/fapi/v1/klines` theo `MD_REAL_START..MD_REAL_END`, so mọi slot OHLCV với `candles_m15` trong database E2E với sai số tuyệt đối tối đa `1e-8`, và in `PASS` cùng tổng số nến/trang; bất kỳ slot thiếu/thừa hoặc giá trị khác đều làm script thoát lỗi. Lưu dòng `PASS` vào RUN-LOG.
  7. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 200; nến đóng mới được ghi; không lưu nến có `closeTime >= serverTime`; không bị 429/418.
  8. Duy trì WebSocket thật hai phút và lấy live mỗi 5 giây bằng lệnh:
     ```powershell
     1..24 | ForEach-Object {
       curl.exe -sS -i -X GET "$base/v1/instruments/BINANCE_UM%3ABTCUSDT/live" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN"
       Start-Sleep -Seconds 5
     }
     ```
     → Mong đợi: `updatedAt` tiến triển, live không stale trong kết nối ổn định, nến vừa đóng xuất hiện trong `candles_m15`.
- Không được xảy ra: không chạy thật nếu thiếu cờ `MD_RUN_REAL_BINANCE`; không ghi secret; không vượt weight; không so sánh theo giờ local.
- Dọn dẹp: chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3ABTCUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"active":false}'`, rồi xoá instrument/candles của case trong database E2E riêng; lưu response trực tiếp, log weight và bằng chứng trong RUN-LOG.
- Tự động hoá: thao tác Binance thật opt-in theo `MD_RUN_REAL_BINANCE`; không chạy tự động trong CI.

### MD-035 Ma trận quyền đọc nến live
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.14; `security.md` §14 · Plan: P0 marketdata Task 10
- Vai trò: không token, `TRADE_BOT_VIEWER`, `TRADE_BOT_AI`, `TRADE_BOT_OPERATOR`, `TRADE_BOT_ADMIN`, `TRADE_BOT_SERVICE`
- Điều kiện trước: seed `MD-I-LIVE-BTC` với `updatedAt=now-3s` theo script mục 10 của `02-test-data.md`.
- Bước:
  1. Chạy `curl.exe -i -X GET "$base/v1/instruments/BINANCE_UM%3ABTCUSDT/live"`.
     → Mong đợi: HTTP 401; `errorCode="COMMON_401"`.
  2. Chạy cùng GET với `-H "Authorization: Bearer $env:MD_TOKEN_VIEWER"`.
     → Mong đợi: HTTP 200; `data.stale=false`.
  3. Chạy cùng GET lần lượt với `MD_TOKEN_AI`, `MD_TOKEN_OPERATOR` và `MD_TOKEN_ADMIN` trong header Bearer.
     → Mong đợi: HTTP 200 cho cả ba role; OPERATOR/ADMIN bao gồm quyền VIEWER.
  4. Chạy cùng GET với `-H "Authorization: Bearer $env:MD_TOKEN_SERVICE"`.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`.
  5. Gọi `GET /v1/instruments/live?ids=BINANCE_UM%3ABTCUSDT` lần lượt với VIEWER, AI, OPERATOR và ADMIN; sau đó gọi không token và với SERVICE.
     → Mong đợi: VIEWER/AI/OPERATOR/ADMIN nhận HTTP 200; không token nhận 401 `COMMON_401`; SERVICE nhận 403 `COMMON_403`.
- Không được xảy ra: SERVICE không đọc được live; VIEWER, OPERATOR hoặc ADMIN bị từ chối.
- Dọn dẹp: không cần.
- Tự động hoá: local curl; JUnit controller test **Agent phải viết trước** `MarketDataLiveControllerTest#liveReadRoleMatrix`, assert cả hai endpoint live.

### MD-036 Ma trận quyền API sync
- Ưu tiên: P0 · Loại: Sec · Chạy với: giả (Binance REST, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.3; `security.md` §14 · Plan: P0 marketdata Task 7
- Vai trò: không token, VIEWER, AI, OPERATOR, SERVICE, ADMIN
- Điều kiện trước: `MD-I-BTC-READY`; WireMock trả time/exchangeInfo/klines thành công; cache exchangeInfo đã được làm mới.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 401; `errorCode="COMMON_401"`.
  2. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_VIEWER" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`.
  3. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_AI" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`.
  4. Gửi cùng POST với token OPERATOR.
     → Mong đợi: HTTP 403; `errorCode="COMMON_403"`.
  5. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 200; response có kết quả coin.
  6. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":["BINANCE_UM:BTCUSDT"]}'`.
     → Mong đợi: HTTP 200; sync dùng quyền ADMIN được nêu trong §10.3.
- Không được xảy ra: VIEWER/AI/OPERATOR không được gọi endpoint nội bộ; ADMIN/SERVICE được phép; không gọi Binance trước khi xác thực.
- Dọn dẹp: reset WireMock và fixture BTC.
- Tự động hoá: **Agent phải viết trước** `CandleInternalControllerTest#roleMatrix`; assert không token 401, VIEWER/AI/OPERATOR 403, SERVICE/ADMIN 200.

### MD-037 Sync không truyền `instruments` chọn coin active của source
- Ưu tiên: P1 · Loại: Pos · Chạy với: giả (Binance REST, Mongo thật)
- Loại chạy: local
- Spec: `marketdata.md` §10.3 · Plan: P0 marketdata Task 7
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: database chỉ có `MD-I-SYNC-ALL-ACTIVE` READY/active và `MD-I-SYNC-ALL-INACTIVE` READY/inactive; WireMock trả `/time`, `/exchangeInfo` và klines thành công cho coin active.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM"}'`.
     → Mong đợi: HTTP 200; `data.results` có đúng coin active `BINANCE_UM:ALLACTIVEUSDT`; không có `BINANCE_UM:ALLINACTIVEUSDT`; provider chỉ nhận klines cho coin active.
  2. Chạy `curl.exe -i -X POST "$base/v1/internal/candles/sync" -H "Authorization: Bearer $env:MD_TOKEN_SERVICE" -H "Content-Type: application/json" --data-raw '{"source":"BINANCE_UM","instruments":null}'`.
     → Mong đợi: HTTP 200; `instruments=null` có cùng ngữ nghĩa với bỏ trường; danh sách kết quả vẫn chỉ có coin active.
- Không được xảy ra: không sync coin inactive; không lấy coin từ source khác.
- Dọn dẹp: xoá hai fixture và reset WireMock.
- Tự động hoá: **Agent phải viết trước** `CandleInternalControllerTest#omittedInstrumentIdsSelectActiveSourceInstruments`; assert omitted/null cùng chọn coin active của source.

### MD-038 Sync coin đang BACKFILLING chỉ trả tiến độ
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật, Binance provider giả
- Loại chạy: repo
- Spec: `marketdata.md` §10.3, §10.7 · Plan: P0 marketdata Task 7, Task 8
- Vai trò: `TRADE_BOT_SERVICE` (`MD_TOKEN_SERVICE`)
- Điều kiện trước: `MD-I-BACKFILL-LEASE` đang active/`BACKFILLING`, `monthsDone=1`, `monthsTotal=3`; test không khởi động `BackfillRunner` scheduled task; WireMock request journal được reset trước bước chạy.
- Bước:
  1. Chạy `mvn -Dtest=CandleSyncCommandServiceTest#backfillingInstrumentReturnsProgressWithoutFetching test`.
     → Mong đợi: service trả kết quả coin có `status="BACKFILLING"`, `progress="1/3 tháng"`; không gọi `/fapi/v1/klines` và không thay đổi tiến độ.
- Không được xảy ra: không chạy REST sync song song với backfill; không trả lỗi hoặc đánh dấu coin READY.
- Dọn dẹp: dừng runner test, xoá fixture và reset WireMock.
- Tự động hoá: `CandleSyncCommandServiceTest#backfillingInstrumentReturnsProgressWithoutFetching` (đã có trong Plan Task 7).

### MD-039 REST và WebSocket không ghi đè bucket archive đầy
- Ưu tiên: P0 · Loại: Reg · Chạy với: giả (Binance REST/WebSocket, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §7.2, §10.8, §10.14 · Plan: P0 marketdata Task 2, Task 7, Task 10
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-ARCHIVE-PROTECT` có bucket ngày archive đủ 96 slot; cursor `lastClosedOpenTime` được lùi có chủ đích để API trả lại slot 58/59 với giá trị khác archive; WireMock `/fapi/v1/time` trả `{ "serverTime": 1796223605000 }`, `/fapi/v1/klines` trả hai slot khác giá archive; giữ snapshot document trước khi chạy.
- Bước:
  1. Trong test repo, gọi sync qua controller test client khi WireMock REST trả slot 58/59 khác archive.
     → Mong đợi: HTTP 200; 96 slot archive giữ nguyên; `src=ARCHIVE`, `n=96`; giá slot 58/59, `rev` và version khớp snapshot.
  2. Gửi WebSocket kline đóng `x=true` cho slot 59 với OHLCV khác archive.
     → Mong đợi: bucket vẫn giữ giá archive, `n=96`, `src=ARCHIVE`, `rev` và version không đổi; `lastClosedOpenTime` không giảm.
- Không được xảy ra: sync thường hoặc WebSocket không được ghi đè ngày archive đủ 96 nến; không tạo document ngày thứ hai.
- Dọn dẹp: xoá instrument, bucket và live document; reset WireMock/WebSocket.
- Tự động hoá: **Agent phải viết trước** `CandleArchiveProtectionTest#restAndWebsocketPreserveCompleteArchiveDay`; assert REST và WS không đổi 96 slot archive, `src`, `n`, `rev`, `version`.

### MD-040 S3 listing theo marker không bỏ sót file archive
- Ưu tiên: P1 · Loại: Int · Chạy với: giả (S3 XML và file archive)
- Loại chạy: repo
- Spec: `marketdata.md` §10.6 · Plan: P0 marketdata Task 5, Task 8
- Vai trò: adapter `BinanceArchiveProvider`, không cần HTTP token
- Điều kiện trước: trang đầu trả `IsTruncated=true`, `NextMarker` có giá trị; trang kế trả `IsTruncated=false`; hai trang chứa các key tháng khác nhau và checksum hợp lệ.
- Bước:
  1. Chạy `mvn -Dtest=BinanceArchiveProviderTest#listsAcrossPagesUsingMarker test`.
     → Mong đợi: request thứ hai gửi đúng marker từ trang đầu; danh sách kết quả có đủ key của cả hai trang, không trùng key; mỗi ZIP và `.CHECKSUM` chỉ tải một lần.
- Không được xảy ra: không kết thúc listing sau trang đầu; không lặp vô hạn khi marker không tiến.
- Dọn dẹp: reset WireMock S3 và thư mục tạm.
- Tự động hoá: JUnit — `BinanceArchiveProviderTest#listsAcrossPagesUsingMarker`

### MD-041 WebSocket xoay kết nối trước giới hạn 24 giờ
- Ưu tiên: P1 · Loại: Reg · Chạy với: giả (WebSocket, clock giả)
- Loại chạy: repo
- Spec: `marketdata.md` §10.14 · Plan: P0 marketdata Task 10
- Vai trò: runner `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-WS-BTC` active/READY; clock giả được tiêm; kết nối hiện tại được mở tại `T0`, `reconnectBeforeHours=23`.
- Bước:
  1. Tiến clock tới ngưỡng xoay 23 giờ và giữ WebSocket server cũ hoạt động.
     → Mong đợi: client mở kết nối mới trước khi kết nối cũ đủ 24 giờ; đăng ký lại stream BTC trên kết nối mới.
  2. Chờ kết nối mới sẵn sàng rồi quan sát hai socket.
     → Mong đợi: kết nối cũ chỉ đóng sau khi kết nối mới đã nhận stream; cuối cùng chỉ còn một kết nối hoạt động và không có khoảng trống stream.
  3. Chạy `mvn -Dtest=LiveStreamRunnerTest#rotatesConnectionBefore24hWithoutGap test`.
     → Mong đợi: clock giả chứng minh socket mới nhận stream trước khi socket cũ đóng.
- Không được xảy ra: không đợi Binance đóng socket sau 24 giờ; không để cả hai socket tiếp tục chạy sau chuyển giao.
- Dọn dẹp: dừng runner, đóng server giả và reset clock.
- Tự động hoá: JUnit — `LiveStreamRunnerTest#rotatesConnectionBefore24hWithoutGap` (đã có trong Plan Task 10)

### MD-042 PATCH và resync coin không tồn tại trả 404
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật; provider giả
- Loại chạy: local
- Spec: `marketdata.md` §10.2; `INSTRUMENT_NOT_FOUND` · Plan: P0 marketdata Task 6, Task 8
- Vai trò: `TRADE_BOT_ADMIN` PATCH; `TRADE_BOT_OPERATOR` resync
- Điều kiện trước: không có `instruments._id="BINANCE_UM:NOPEUSDT"`; WireMock request journal rỗng.
- Bước:
  1. Chạy `curl.exe -i -X PATCH "$base/v1/admin/instruments/BINANCE_UM%3ANOPEUSDT" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -H "Content-Type: application/json" --data-raw '{"active":false}'`.
     → Mong đợi: HTTP 404; `errorCode="INSTRUMENT_NOT_FOUND"`; không tạo instrument hoặc audit update.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments/BINANCE_UM%3ANOPEUSDT/resync?from=2024-01-01" -H "Authorization: Bearer $env:MD_TOKEN_OPERATOR"`.
     → Mong đợi: HTTP 404; `errorCode="INSTRUMENT_NOT_FOUND"`; không gọi archive và không tạo instrument.
- Không được xảy ra: không trả 400/500; không gọi Binance hoặc archive cho ID không tồn tại.
- Dọn dẹp: reset WireMock.
- Tự động hoá: JUnit controller test **Agent phải viết trước** `InstrumentAdminControllerTest#mutationsReturnNotFoundForUnknownInstrument`; assert PATCH/resync trả 404 `INSTRUMENT_NOT_FOUND`, không gọi provider.

### MD-043 REST và WebSocket ghi đồng thời cùng bucket ngày
- Ưu tiên: P0 · Loại: Int · Chạy với: giả (Binance REST/WebSocket, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §7.2, §10.7, §10.14 · Plan Review Focus 1, Task 2, Task 7, Task 10
- Vai trò: `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-WS-REST-RACE` có bucket ngày `2026-12-02`, slot 57 lúc `14:15Z` từ API, `n=1`, `lastClosedOpenTime=14:15Z`; WireMock `/fapi/v1/time` trả `{ "serverTime": 1796223605000 }`, REST chỉ trả slot 58 `(101,103,100,102,11,qv=1100)`; harness WebSocket chờ đến khi REST đang ghi rồi gửi payload slot 59 của fixture cùng lúc.
- Bước:
  1. **Agent phải viết trước** `LiveRestCandleConcurrencyTest#restAndWebsocketWritesKeepBothSlots`; gọi sync qua controller test client và phát WS slot 59 lúc REST ghi slot 58.
     → Mong đợi: HTTP 200; bucket cuối có slot 57/58/59, `n=3`, `src=MIXED`; optimistic-lock retry không làm mất lần ghi nào.
  2. Đọc lại bucket và `lastClosedOpenTime` sau khi cả hai writer hoàn tất.
     → Mong đợi: slot 57/58/59 vẫn đúng giá nguồn; `lastClosedOpenTime` không lùi; không có document trùng.
- Không được xảy ra: không mất một slot do hai writer cùng sửa cả document; không tăng `rev` cho slot mới.
- Dọn dẹp: dừng runner/WebSocket giả, xoá instrument/bucket/live và reset WireMock.
- Tự động hoá: JUnit E2E **Agent phải viết trước** `LiveRestCandleConcurrencyTest#restAndWebsocketWritesKeepBothSlots`; assert cả ba slot còn trong bucket sau optimistic-lock retry, `n=3`, `src=MIXED`, cursor không lùi.

### MD-044 Backfill coin onboard giữa tháng
- Ưu tiên: P1 · Loại: Bnd · Chạy với: giả (archive, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.6, §10.10 · Plan: P0 marketdata Review Focus 3, Task 8
- Vai trò: runner `TRADE_BOT_SERVICE`
- Điều kiện trước: `MD-I-ONBOARD-MIDMONTH` có `historyStart=2026-10-16T08:00:00Z`; archive tháng 10 chỉ có dữ liệu từ `2026-10-16`; clock giả cố định sau kỳ backfill.
- Bước:
  1. Chạy `mvn -Dtest=BackfillRunnerTest#monthStartingBeforeOnboardDateNotTreatedAsMissing test`.
     → Mong đợi: tháng 10 được xử lý và instrument chuyển `READY`; ngày trước `historyStart` không được thêm vào `gapsConfirmed`.
  2. **Agent phải viết trước** `SeriesQualityCheckerTest#historyBeforeOnboardDateIsIgnored`; chạy `mvn -Dtest=SeriesQualityCheckerTest#historyBeforeOnboardDateIsIgnored test` trên cùng chuỗi M15.
     → Mong đợi: `SeriesQualityChecker` không báo thiếu dữ liệu trước `2026-10-16T08:00:00Z`; các gap sau mốc onboard vẫn được phân loại bình thường.
- Không được xảy ra: không đòi archive cho phần tháng trước onboard; không đánh dấu coin `ERROR` vì nửa đầu tháng không có nến.
- Dọn dẹp: xoá instrument/buckets fixture, reset archive stub và clock.
- Tự động hoá: JUnit — `BackfillRunnerTest#monthStartingBeforeOnboardDateNotTreatedAsMissing`

### MD-045 Hai request tạo cùng symbol đồng thời
- Ưu tiên: P0 · Loại: Int · Chạy với: giả (exchangeInfo, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §7.1, §10.2 · Plan: P0 marketdata Task 6
- Vai trò: hai request `TRADE_BOT_ADMIN`
- Điều kiện trước: `BINANCE_UM:CONCURRENTCREATEUSDT` chưa tồn tại; WireMock `exchangeInfo` có symbol; hai request dùng cùng body.
- Bước:
  1. **Agent phải viết trước** `InstrumentAdminControllerTest#concurrentDuplicateCreatesHaveOneWinner`; gửi đồng thời hai POST tạo `CONCURRENTCREATEUSDT`.
     → Mong đợi: một response 201 và một response 409 `INSTRUMENT_ALREADY_EXISTS`.
  2. Đọc `instruments` và `audit_log` theo symbol.
     → Mong đợi: đúng một instrument và đúng một audit create thành công; không tạo hai backfill job.
- Không được xảy ra: hai request đều báo thành công hoặc sinh document trùng.
- Dọn dẹp: xoá instrument/candles/audit fixture và reset WireMock.
- Tự động hoá: `InstrumentAdminControllerTest#concurrentDuplicateCreatesHaveOneWinner` cần được viết trước; Maven command sau khi thêm test: `mvn -Dtest=InstrumentAdminControllerTest#concurrentDuplicateCreatesHaveOneWinner test`.

### MD-046 CSV nhận ISO-8601 và từ chối slot sai/trùng theo kiểu atomic
- Ưu tiên: P1 · Loại: Neg · Chạy với: CSV local, Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.2, §7.2 · Plan: P0 marketdata Task 8
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-IMPORT-EDGES` tồn tại, bucket ngày chưa có; sinh `$csvIsoPath`, `$csvOffGridPath`, `$csvDuplicatePath` bằng script trong `02-test-data.md`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:CSVEDGEUSDT" -F "file=@$csvIsoPath"`.
     → Mong đợi: HTTP 200; `data.inserted=1`; dòng ISO-8601 UTC được nhận.
  2. Đọc bucket ngày `2026-12-02` trong `candles_m15`.
     → Mong đợi: slot 58 có giá CSV, `n=1`, `src=IMPORT`.
  3. Lưu snapshot bucket, rồi chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:CSVEDGEUSDT" -F "file=@$csvOffGridPath"`.
     → Mong đợi: HTTP 400 `CSV_INVALID`; lỗi trỏ tới `row[3]`; bucket không đổi, không ghi dòng hợp lệ đứng trước dòng sai.
  4. Lưu snapshot hiện tại, rồi chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:CSVEDGEUSDT" -F "file=@$csvDuplicatePath"`.
     → Mong đợi: HTTP 400 `CSV_INVALID`; lỗi trỏ tới `row[3]`; bucket không đổi.
- Không được xảy ra: không ghi một phần file có dòng lỗi; không chấp nhận hai dòng cùng slot trong một file.
- Dọn dẹp: xoá instrument/bucket fixture và các file CSV tạm.
- Tự động hoá: local curl; test import CSV với ISO/off-grid/duplicate cần viết khi profile E2E sẵn sàng.

### MD-047 Resync validate `from`, trạng thái coin và historyStart
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật, provider giả
- Loại chạy: local
- Spec: `marketdata.md` §10.2 · Plan: P0 marketdata Task 8
- Vai trò: `TRADE_BOT_OPERATOR` (`MD_TOKEN_OPERATOR`)
- Điều kiện trước: dùng các fixture độc lập `MD-I-RESYNC-READY`, `MD-I-RESYNC-ERROR`, `MD-I-RESYNC-NEW`, `MD-I-RESYNC-INACTIVE`, `MD-I-RESYNC-BACKFILLING`; `historyStart=2026-12-02` cho fixture có lịch sử; ghi snapshot `syncState`, reset archive request journal và xoá audit record cũ cho ba instrument READY/ERROR/NEW.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments/BINANCE_UM%3ARESYNCREADYUSDT/resync" -H "Authorization: Bearer $env:MD_TOKEN_OPERATOR"` không có query `from`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="from"`; trạng thái instrument không đổi và không gọi archive.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/instruments/BINANCE_UM%3ARESYNCREADYUSDT/resync?from=not-a-date" -H "Authorization: Bearer $env:MD_TOKEN_OPERATOR"`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="from"`; trạng thái instrument không đổi và không gọi archive.
  3. Tạo `$futureDate = [DateTime]::UtcNow.Date.AddDays(1).ToString('yyyy-MM-dd')`, rồi gọi resync `BINANCE_UM:RESYNCREADYUSDT` với `?from=$futureDate`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="from"`; không enqueue.
  4. Gọi resync cho `MD-I-RESYNC-INACTIVE` với `from=2026-12-02`.
     → Mong đợi: HTTP 409; trạng thái và snapshot không đổi; không enqueue, không gọi archive.
  5. Gọi resync cho `MD-I-RESYNC-BACKFILLING` với `from=2026-12-02`.
     → Mong đợi: HTTP 409; lease/tiến độ đang chạy không đổi; không enqueue lần thứ hai.
  6. Gọi resync riêng cho `MD-I-RESYNC-READY`, `MD-I-RESYNC-ERROR` và `MD-I-RESYNC-NEW` với `from=2026-12-02`.
     → Mong đợi: mỗi request trả HTTP 202; mỗi coin được enqueue chạy nền và có `resyncFrom=2026-12-02` khi backfill bắt đầu; có ba audit record `action="INSTRUMENT_RESYNC"`, mỗi record gắn với actor từ claim `preferred_username` của `MD_TOKEN_OPERATOR` và instrument tương ứng.
  7. Gọi resync `MD-I-RESYNC-READY` với `from=2026-11-30`, sớm hơn `historyStart=2026-12-02`.
     → Mong đợi: HTTP 202; `resyncFrom` được cắt về `2026-12-02`; archive/provider không nhận yêu cầu trước `historyStart`.
- Không được xảy ra: ngày sai/future, coin inactive hoặc BACKFILLING không được enqueue; trạng thái READY/ERROR/NEW hợp lệ đều được enqueue; không đọc dữ liệu trước `historyStart`.
- Dọn dẹp: dừng runner, reset request journal và khôi phục fixture.
- Tự động hoá: **Agent phải viết trước** `InstrumentAdminControllerTest#validatesResyncFromAndInstrumentState`; assert lỗi 400 + field `from`, conflict 409, accepted 202, enqueue đúng ba trạng thái và clamp ngày về `historyStart`.

### MD-048 Hai writer cùng bucket và lỗi `CANDLE_WRITE_CONFLICT`
- Ưu tiên: P0 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: repo
- Spec: `marketdata.md` §7.2; `CandleDayEntity` version; `CANDLE_WRITE_CONFLICT` · Plan: P0 marketdata Task 2
- Vai trò: JUnit integration test; không cần HTTP token
- Điều kiện trước: fixture `MD-I-CONCURRENT-WRITE`; Testcontainers MongoDB; có thể ép ba lần optimistic-lock conflict liên tiếp.
- Bước:
  1. Chạy `mvn -Dtest=CandleCommandServiceTest#concurrentWritersOnSameDayKeepBothCandles test`.
     → Mong đợi: hai writer ghi slot 3/4 vào cùng bucket; bucket có đủ hai slot, `n=2`, `rev=0`; không mất update.
  2. Chạy `mvn -Dtest=CandleCommandServiceTest#throwsConflictAfterThreeFailedAttempts test`.
     → Mong đợi: lần ghi thứ ba thất bại ném `ConflictException` có mã `CANDLE_WRITE_CONFLICT`; không nuốt lỗi hoặc ghi một phần.
  3. **Agent phải viết trước** test controller `CandleInternalControllerTest#candleWriteConflictReturns409`.
     → Mong đợi: HTTP 409; envelope có `errorCode="CANDLE_WRITE_CONFLICT"`; bucket giữ snapshot trước request.
- Không được xảy ra: không mất slot do optimistic locking; không tạo document trùng; không biến conflict thành HTTP 500.
- Dọn dẹp: xoá bucket fixture và dừng Testcontainers.
- Tự động hoá: JUnit/Testcontainers — các test ở bước 1–3; bước 3 cần viết trước.

### MD-049 Archive checksum sai trả `ARCHIVE_CHECKSUM_MISMATCH` 502
- Ưu tiên: P1 · Loại: Neg · Chạy với: archive giả
- Loại chạy: repo
- Spec: `marketdata.md` §10.6; `ARCHIVE_CHECKSUM_MISMATCH` · Plan: P0 marketdata Task 8
- Vai trò: `BinanceArchiveProvider`; không cần HTTP token
- Điều kiện trước: fixture `MD-ARCHIVE-BAD-CHECKSUM`; file ZIP tải được nhưng SHA-256 khác checksum; provider được phép thử lại tối đa ba lần.
- Bước:
  1. Chạy `mvn -Dtest=BinanceArchiveProviderTest#checksumMismatchRetriedThreeTimesThenThrowsWithFileName test`.
     → Mong đợi: provider thử đúng ba lần rồi ném `ExternalServiceException`; mã `ARCHIVE_CHECKSUM_MISMATCH`, status 502; message chứa tên file ZIP.
- Không được xảy ra: không parse/ghi candle từ file checksum sai; không retry quá ba lần.
- Dọn dẹp: xoá thư mục tạm và reset WireMock S3.
- Tự động hoá: JUnit — `BinanceArchiveProviderTest#checksumMismatchRetriedThreeTimesThenThrowsWithFileName`.

### MD-050 Import CSV thiếu file, file rỗng và nội dung không phải CSV
- Ưu tiên: P1 · Loại: Neg · Chạy với: CSV local, Mongo thật
- Loại chạy: local
- Spec: `marketdata.md` §10.2 · Plan: P0 marketdata Task 8
- Vai trò: `TRADE_BOT_ADMIN` (`MD_TOKEN_ADMIN`)
- Điều kiện trước: `MD-I-IMPORT-EDGES` tồn tại; bucket ngày `2026-12-02` đang rỗng; `$csvEmptyPath` và `$csvPlainTextPath` được tạo theo mục 10 của `02-test-data.md`.
- Bước:
  1. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:CSVEDGEUSDT"` không có part `file`.
     → Mong đợi: HTTP 400; `errorCode="COMMON_400"`; `data.errors[]` có `field="file"`; bucket vẫn rỗng.
  2. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:CSVEDGEUSDT" -F "file=@$csvEmptyPath"`.
     → Mong đợi: HTTP 400; `errorCode="CSV_INVALID"`; `data.errors[]` có `field="file"`; bucket vẫn rỗng.
  3. Chạy `curl.exe -i -X POST "$base/v1/admin/candles/import-csv" -H "Authorization: Bearer $env:MD_TOKEN_ADMIN" -F "instrumentId=BINANCE_UM:CSVEDGEUSDT" -F "file=@$csvPlainTextPath;type=text/plain"`.
     → Mong đợi: HTTP 400; `errorCode="CSV_INVALID"`; `data.errors[]` có `field="row[1]"`; bucket vẫn rỗng.
  4. Gửi lại cùng bytes text thường nhưng khai `type=application/octet-stream`.
     → Mong đợi: cùng HTTP 400, `CSV_INVALID`, `field="row[1]"`; kết quả không phụ thuộc `Content-Type`; bucket vẫn rỗng.
- Không được xảy ra: không import dữ liệu khi thiếu file, file rỗng hoặc nội dung không phải CSV; không dựa vào `Content-Type` để chấp nhận/từ chối nội dung.
- Dọn dẹp: xoá instrument/bucket fixture và file tạm.
- Tự động hoá: local curl; **Agent phải viết trước** `CandleImportControllerTest#rejectsMissingEmptyAndNonCsvFile`; assert đúng status, `errorCode`, field và bucket không đổi.

### MD-051 Archive có dòng sai được tải lại qua API
- Ưu tiên: P1 · Loại: Reg · Chạy với: giả (archive ZIP, Binance API, Mongo thật)
- Loại chạy: repo
- Spec: `marketdata.md` §10.6 · Plan: P0 marketdata Task 5, Task 7
- Vai trò: `BackfillRunner` và `ArchiveCsvParser`; test repo với WireMock, `MutableClock` và Mongo Testcontainers.
- Điều kiện trước: `MD-I-ARCHIVE-INVALID-ROWS` NEW, active, `historyStart=2026-12-03`; ZIP archive ngày `2026-12-03` có 93 dòng hợp lệ và ba dòng lỗi tại slot 1 (`high < max(open,close)`), slot 2 (giá không dương), slot 3 (timestamp lệch mốc); API trả nến hợp lệ cho các slot bị bỏ.
- Bước:
  1. Chạy `mvn -Dtest=ArchiveCsvParserTest#rejectsMisalignedAndInvalidRowsAndRecordsDay test`.
     → Mong đợi: parser loại ba dòng lỗi, báo `rejectedRows=3`, ghi nhận ngày `2026-12-03`; chỉ còn 93 nến hợp lệ.
  2. **Agent phải viết trước** `BackfillRunnerTest#reloadsArchiveDayWithRejectedRowsFromApi`; chạy backfill với archive và API fixture ở trên.
     → Mong đợi: ngày `2026-12-03` được yêu cầu tải qua API; ba slot bị loại được điền bằng nến API; bucket có 96 slot hợp lệ và không lưu các giá trị sai từ archive; run log ghi ngày và số dòng bị loại.
- Không được xảy ra: không giữ dòng archive sai; không bỏ qua việc tải lại ngày có dòng bị loại.
- Dọn dẹp: xoá instrument/bucket, ZIP tạm và reset WireMock.
- Tự động hoá: bước 1 đã có trong plan; bước 2 cần viết trước vì kiểm tra phối hợp parser và backfill.

### MD-052 Archive CSV có/không header và timestamp microsecond
- Ưu tiên: P1 · Loại: Reg · Chạy với: CSV fixture
- Loại chạy: repo
- Spec: `marketdata.md` §10.6 · Plan: P0 marketdata Task 5
- Vai trò: `ArchiveCsvParser`; không cần HTTP token hoặc Mongo.
- Điều kiện trước: có `MD-ARCHIVE-CSV-HEADER.csv`, `MD-ARCHIVE-CSV-NO-HEADER.csv` và `MD-ARCHIVE-CSV-MICROSECONDS.csv` theo mục 10 của `02-test-data.md`.
- Bước:
  1. Chạy `mvn -Dtest=ArchiveCsvParserTest#parsesWithHeader test` với CSV có header.
     → Mong đợi: parser bỏ header và parse đúng nến.
  2. Chạy `mvn -Dtest=ArchiveCsvParserTest#parsesWithoutHeader test` với CSV không có header.
     → Mong đợi: parser parse đúng nến đầu tiên, không bỏ nhầm dòng dữ liệu.
  3. Chạy `mvn -Dtest=ArchiveCsvParserTest#microsecondTimestampsDividedBy1000 test` với `open_time=1796220000000000`.
     → Mong đợi: timestamp được đổi thành `1796220000000` milliseconds, tức slot 56 mở lúc `2026-12-02T14:00:00Z`.
- Không được xảy ra: không coi header là nến; không đổi sai timestamp microsecond.
- Dọn dẹp: xoá các fixture tạm.
- Tự động hoá: JUnit `ArchiveCsvParserTest`; ba phương thức đều có trong plan Task 5.

### MD-053 Sync sau downtime dừng ở max pages
- Ưu tiên: P1 · Loại: Bnd · Chạy với: provider giả, Mongo Testcontainers
- Loại chạy: repo
- Spec: `marketdata.md` §10.7 · Plan: P0 marketdata Task 7
- Vai trò: `CandleSyncCommandService`; test repo với `MutableClock` và provider giả.
- Điều kiện trước: `MD-I-LONG-DOWNTIME` READY, `lastClosedOpenTime=2026-06-01T00:00:00Z`; server time giả `2026-12-04T15:00:05Z`; cấu hình `max-pages-per-instrument=10`; provider có đủ nến đã đóng để mỗi trang chính có 1000 nến.
- Bước:
  1. Chạy `mvn -Dtest=CandleSyncCommandServiceTest#pagesUpToMaxPagesAfterLongDowntime test`.
     → Mong đợi: sync gửi đúng 10 trang liên tiếp, mỗi trang `limit=1000`, startTime trang sau nối tiếp trang trước; dừng sau trang thứ 10, không gửi trang chính thứ 11. Các request sửa gap riêng có `limit=96` không tính là trang chính.
- Không được xảy ra: không tải vô hạn sau downtime; không vượt quá `max-pages-per-instrument`.
- Dọn dẹp: xoá bucket fixture và dừng Testcontainers.
- Tự động hoá: JUnit `CandleSyncCommandServiceTest#pagesUpToMaxPagesAfterLongDowntime` có trong plan Task 7.

### MD-054 Binance weight header vượt 80% tạm dừng tới đầu phút
- Ưu tiên: P1 · Loại: Int · Chạy với: WireMock Binance và clock giả
- Loại chạy: repo
- Spec: `marketdata.md` §10.9 · Plan: P0 marketdata Task 3, Task 4
- Vai trò: `BinanceKlineProvider` và `BinanceWeightLimiter`; không cần token hoặc Mongo.
- Điều kiện trước: limiter có ngân sách `1200` weight/phút; clock giả ở `12:00:10Z`; phản hồi Binance có `X-MBX-USED-WEIGHT-1M: 961`.
- Bước:
  1. Chạy `mvn -Dtest=BinanceKlineProviderTest#recordsUsedWeightHeader test`.
     → Mong đợi: provider đọc header và chuyển giá trị `961` cho limiter.
  2. Chạy `mvn -Dtest=BinanceWeightLimiterTest#usedWeightAbove80PercentPausesUntilNextMinute test`.
     → Mong đợi: vì `961 > 80% × 1200`, limiter chặn lời gọi tiếp theo tới `12:01:00Z`; sau khi clock tới đầu phút kế tiếp, cho phép lời gọi lại.
  3. **Agent phải viết trước** `BinanceKlineProviderTest#usedWeightHeaderPausesLimiterUntilNextMinute`; WireMock trả header nói trên rồi gọi provider và thử gọi tiếp endpoint `fapi`.
     → Mong đợi: header thực tế kích hoạt limiter dùng chung; lời gọi tiếp theo bị chặn trước khi gửi HTTP; sau khi clock tới `12:01:00Z`, request được gửi lại.
- Không được xảy ra: không cho lời gọi fapi mới đi qua khi header báo mức weight vượt ngưỡng.
- Dọn dẹp: reset limiter, clock và WireMock.
- Tự động hoá: hai test đơn vị đã có trong plan; bước 3 cần viết trước để xác nhận luồng header tới limiter.

## Phủ loại bắt buộc

| Hạng mục | Case |
|---|---|
| Luồng đúng của mọi endpoint marketdata | MD-001, MD-006, MD-008, MD-009, MD-012, MD-013, MD-017, MD-030, MD-032, MD-033, MD-037, MD-038 |
| Validate 400, `COMMON_400` và `data.errors[].field` | MD-005, MD-008, MD-025, MD-047, MD-050 |
| 404 | MD-003, MD-009, MD-042 |
| 409 | MD-004, MD-045, MD-047, MD-048 |
| 422 | Không áp dụng: spec/plan chỉ công bố 400, 401, 403, 404, 409, 503 và lỗi theo từng coin; không tự tạo mã 422 |
| 429 từ Binance | MD-020; upstream 429 được API sync ánh xạ thành HTTP 503 theo §10.3 |
| 5xx/timeout dependency | MD-019, MD-020, MD-022, MD-049 |
| HTTP 401/403; thành công 200/201/202 theo endpoint | MD-001, MD-006, MD-007, MD-010, MD-011, MD-012, MD-013, MD-017, MD-029, MD-032, MD-034, MD-035, MD-036, MD-046 |
| Đồng thời / hai pod / retry | MD-015, MD-018, MD-029, MD-043, MD-045, MD-048 |
| Hồi quy idempotency, `n`, `rev`, archive protect | MD-007, MD-012, MD-018, MD-027, MD-039 |
| Sync all active và progress BACKFILLING | MD-037, MD-038 |
| Archive parser, dòng lỗi và nạp lại ngày qua API | MD-051, MD-052 |
| API sync sau downtime và giới hạn số trang | MD-053 |
| Binance weight header và tạm dừng theo phút | MD-054 |
| Health WebSocket DEGRADED và metric live | MD-055 |
| Archive pagination / bảo vệ bucket | MD-039, MD-040 |
| WebSocket xoay kết nối trước 24 giờ | MD-041 |
| UI/i18n | Không áp dụng: T02 chỉ bao phủ API, worker và dữ liệu; không có màn hình marketdata trong spec hiện tại |
| Quyền VIEWER/AI/OPERATOR/ADMIN đọc hai endpoint live; SERVICE bị 403 | MD-035 |

## Câu hỏi mở

1. **Blocker thực thi T02:** (B1) khung `domain/`, `application/`, `api/`, `infrastructure/`, `integrations/binance` đã có, nhưng controller, service và provider vẫn là skeleton nên chưa chạy được case cần endpoint; hoàn thành các task triển khai P0 trước khi chạy đầy đủ T02. (B2) đã gỡ: `application.yml` không đặt `one-indexed-parameters`; core giữ phân trang từ trang 0. (B3) đã gỡ: `trade-bot-mcrs` dùng core `1.0.0`. (B4) URL Binance REST, archive và WebSocket đã nhận từ biến môi trường; chưa có `application-e2e.yml`, nên test cần cấu hình các biến này trỏ vào WireMock/fixture riêng. (B5) Keycloak dev thiếu client `develop_tool_web`, group và test user, chặn case `local` cần token. Các case `repo` cần phần triển khai B1 nhưng không cần Keycloak; case `local` cần B1, B4 và B5 tương ứng. `tradebot-mcp`, frontend `environment.tradeBotMock` và README Secret không chặn T02.
2. Mã con `data.errors[].code` cho validation tạo coin chưa được chốt. Các case assert HTTP 400, `COMMON_400` và `field` đã được pin theo quyết định; không assert mã con.
3. MD-034 chỉ được đổi `syncState.historyStart` trong fixture database `trade-bot-mcrs-e2e-marketdata`, sau khi `MD_RUN_REAL_BINANCE=true`; đây là bước dựng fixture, không phải hành vi/API production.
