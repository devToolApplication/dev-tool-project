# Tradebot P1: test case E2E

> **Đã thay thế (2026-12-04).** Plan thay thế là `2026-12-04-tradebot-p0-marketdata.md` (phần marketdata, giữ code Task 1–10 đã làm), sau đó là `2026-12-04-tradebot-p1-rule-signal.md`. Plan này chỉ còn để tham khảo, không thực thi.

> **Lệch với spec hiện tại (ghi chú 2026-12-04).** Plan này viết theo thiết kế r4 (đã xoá; nay là `docs/superpowers/specs/tradebot/trade-bot-mcrs/`) và core-lib `0.0.41`: handler lỗi và `ApiResponse` riêng, lỗi RFC 7807, role chữ thường `trade_bot_*`, Redis trong test E2E, endpoint `/internal/v1/candles/sync` riêng thay vì `tick`. Phần đã code cần chuyển sang core Java 1.0.0 theo `docs/standards/specs/trade-bot-mcrs-migration.md` (plan `2026-12-04-trade-bot-mcrs-migration.md`). Không làm tiếp phần chưa code theo plan này; đọc spec mới trước.


- Thiết kế: `docs/superpowers/specs/2026-12-02-tradebot-design.md` (r4)
- Plan: `docs/superpowers/plans/2026-12-02-tradebot-p1-foundation-candle-sync.md`, Task 17 (code đầy đủ)
- Code test: `services/trade-bot-mcrs/src/test/java/com/lamld/tradebotmcrs/e2e/`. Mỗi test có `@DisplayName` hoặc tên tham số bắt đầu bằng mã TC.

## 1. Môi trường chung

| Thành phần | Cách dựng | Ghi chú |
|---|---|---|
| App | `@SpringBootTest(RANDOM_PORT)`, gọi HTTP thật qua `/trade-bot-mcrs` | Có đủ security, `RequestFilter`, `ObjectMapper`, `GlobalExceptionHandler` của core-lib |
| MongoDB 7, Redis 7 | Testcontainers, khởi động một lần cho mọi class | Mỗi test xoá `instruments` và `candles_m15` |
| Keycloak | WireMock: `/.well-known/openid-configuration` + JWKS | Test tự ký JWT RS256, role nằm ở `realm_access.roles` |
| Binance USDT-M | WireMock: `/fapi/v1/time`, `/exchangeInfo`, `/klines` | Mỗi test reset stub; `exchange-info-ttl=0s`; retry `10ms×3` |
| Giờ | Bean `MutableClock` `@Primary` = `2026-12-02T15:00:05Z` | `serverTime` của sàn mặc định cũng là giờ này |
| Timeout sync | `tradebot.sync.request-timeout=3s` | Để test coin chậm chạy nhanh |
| Giới hạn weight | 1 000 000/phút; riêng `BinanceRateLimitE2eTest` là 1200 | Lớp rate-limit dùng context mới cho từng test |
| Log | `LOG_ELASTIC_ENABLED=false` (surefire) | Không bắn log lên Elasticsearch thật |

Quy ước dữ liệu:
- **Coin READY** có `historyStart = 2026-12-02T00:00Z` (đầu hôm nay), trừ khi test ghi khác. Vì vậy bước dò chỗ trống không gọi thêm Binance.
- **Nến sinh tự động** (`BinanceStubs.candles`) có giá tăng dần theo vị trí và đều hợp lệ.
- **Role:** `ADMIN = trade_bot_admin`, `JOB = trade_bot_job`, `AI = trade_bot_ai`.

Chạy: `./mvnw -o test -Dtest='*E2eTest'`. Máy phải có Docker. Không có Docker thì cả nhóm bị **Skipped**, và Skipped không được coi là pass.

Mức ưu tiên:
- **P0:** chặn release.
- **P1:** quan trọng.
- **P2:** bổ sung.

Loại test:
- **Pos:** trường hợp đúng.
- **Neg:** trường hợp sai.
- **Bnd:** giá trị biên.
- **Sec:** bảo mật.
- **Int:** lỗi ở hệ thống tích hợp.
- **Reg:** hồi quy.

## 2. TC-SEC: xác thực và phân quyền (thiết kế mục 14)

Class `SecurityE2eTest`. Bốn endpoint được kiểm:
- `POST /v1/admin/instruments`
- `PATCH /v1/admin/instruments/{id}`
- `GET /v1/instruments`
- `POST /internal/v1/candles/sync`

| TC | Tình huống | Điều kiện / dữ liệu | Kết quả mong đợi | Loại | Ưu tiên | Method |
|---|---|---|---|---|---|---|
| SEC-01 | Không gửi token | 4 endpoint | 401 | Sec | P0 | `requestWithoutTokenIsUnauthorized` |
| SEC-02 | Token hết hạn | `exp` = 10 phút trước, role ADMIN | 401 | Sec | P0 | `expiredTokenIsUnauthorized` |
| SEC-03 | Chữ ký không khớp JWKS | Ký bằng khoá RSA khác, cùng `kid` | 401 | Sec | P0 | `tokenWithForeignSignatureIsUnauthorized` |
| SEC-04 | Issuer lạ | `iss` = realm khác | 401 | Sec | P0 | `tokenFromOtherIssuerIsUnauthorized` |
| SEC-05 | Token hợp lệ nhưng không có role tradebot | Role `offline_access` | 403, `application/problem+json`, `errorCode=FORBIDDEN` | Sec | P0 | `tokenWithoutTradeBotRoleIsForbidden` |
| SEC-06 | Ma trận role × endpoint | 12 tổ hợp | JOB: chỉ được sync. AI: chỉ được list. ADMIN: được cả 4. Bị cấm → 403; được phép → không phải 401/403 | Sec | P0 | `roleMatrixIsEnforced` |
| SEC-07 | API cũ không bị đổi định dạng lỗi | `GET /v1/admin/configs/page` với role JOB | Bị chặn (không 200, không 401), body **không** phải ProblemDetail | Reg | P1 | `legacyControllerKeepsCoreLibErrorFormat` |

401 do filter của core-lib trả về, với body `BaseResponse`. Test chỉ kiểm mã trạng thái, không kiểm body.

## 3. TC-API: hình dạng response (thiết kế mục 8.5)

Class `ApiContractE2eTest`.

| TC | Tình huống | Bước | Kết quả mong đợi | Loại | Ưu tiên | Method |
|---|---|---|---|---|---|---|
| API-01 | ProblemDetail đủ trường, nằm ở gốc | PATCH coin không tồn tại | 404. Content-Type `application/problem+json`. Có đủ các trường: <ul><li>`type` = `https://api.devtool.local/problems/not-found`</li><li>`title` = `Not Found`</li><li>`status`, `detail`</li><li>`instance` có `/trade-bot-mcrs`</li><li>`errorCode`, `correlationId`</li></ul>**Không** có khoá `properties`. | Pos | P0 | `errorIsProblemDetailWithTopLevelExtensions` |
| API-02 | Trả lại correlation id | Header `X-Correlation-Id: e2e-corr-1` | `correlationId = e2e-corr-1` | Pos | P1 | `correlationIdHeaderIsEchoed` |
| API-03 | Tự sinh correlation id | Không có header | `correlationId` là UUID | Pos | P2 | `correlationIdIsGeneratedWhenMissing` |
| API-04 | Vỏ response thành công | `GET /v1/instruments` | Gốc chỉ có khoá `data`. Thời gian dạng ISO-8601 UTC (`2026-12-02T14:45:00Z`). | Pos | P1 | `successUsesDataEnvelopeAndIsoInstants` |

API-01 chặn lỗi `ObjectMapper` của core-lib thiếu mixin `ProblemDetail` (Task 3, `ProblemDetailJacksonConfig`). Unit test MockMvc standalone không bắt được lỗi này.

## 4. TC-INS: quản lý coin (thiết kế mục 10.2)

Class `InstrumentAdminE2eTest`. Sàn có các hợp đồng:
- `BTCUSDT`, `ETHUSDT`: PERPETUAL, TRADING;
- `BTCUSDT_261225`: CURRENT_QUARTER.

| TC | Tình huống | Điều kiện / dữ liệu | Kết quả mong đợi | Loại | Ưu tiên | Method |
|---|---|---|---|---|---|---|
| INS-01 | Thêm coin | `{"source":"BINANCE_UM","symbol":"BTCUSDT","active":true}` | 200, `id=BINANCE_UM:BTCUSDT`, `contract=PERP_USDT`, `syncStatus=NEW`, `feeBps=5`, `slippageBps=2`, `allowShort=true`, `historyStart` = `onboardDate`. DB có `exchange.status=TRADING`, `tickSize=0.1`, `stepSize=0.001`, `refreshedAt` = giờ hệ thống. | Pos | P0 | `createInstrumentFillsExchangeInfoAndStartsAsNew` |
| INS-02 | Chuẩn hoá symbol | `" ethusdt "` | `id=BINANCE_UM:ETHUSDT` | Pos | P1 | `createInstrumentNormalizesSymbol` |
| INS-03 | Thêm trùng | Thêm BTCUSDT, rồi thêm `btcusdt` | 409 `CONFLICT`, DB chỉ có 1 bản ghi | Neg | P0 | `duplicateInstrumentIsConflict` |
| INS-04 | Symbol không có trên sàn | `XYZUSDT` | 404 `SYMBOL_NOT_FOUND`, không lưu | Neg | P0 | `unknownSymbolIsNotFound` |
| INS-05 | Không phải hợp đồng vĩnh cửu | `BTCUSDT_261225` | 400 `VALIDATION_FAILED`, không lưu | Neg | P1 | `nonPerpetualContractIsRejected` |
| INS-06 | Thiếu trường bắt buộc | Thiếu symbol / symbol toàn khoảng trắng / thiếu source / thiếu active | 400 `VALIDATION_FAILED`, `fieldErrors[].field` đúng tên trường | Neg | P0 | `createRejectsMissingFields` |
| INS-07 | Body không đọc được | `source` không tồn tại, JSON hỏng, mảng thay cho object | 400 ProblemDetail `VALIDATION_FAILED` (không phải 500, không phải `BaseResponse`) | Neg | P0 | `unreadableBodyIsBadRequest` |
| INS-08 | `exchangeInfo` trả 500 | | 502 `EXTERNAL_SERVICE_FAILED`, không lưu | Int | P1 | `exchangeFailureIsBadGateway` |
| INS-09 | PATCH một phần | Coin READY; gửi `feeBps=4`, `tags` | Chỉ hai trường đó đổi; `slippageBps`, `active`, `syncState` giữ nguyên | Pos | P0 | `patchChangesOnlyProvidedFields` |
| INS-10 | Biên phí | `feeBps`/`slippageBps` ∈ {0, 1000} → 200; {−1, 1001} → 400 | 400 có `fieldErrors` đúng trường; DB không đổi | Bnd | P0 | `patchValidatesCostBoundaries` |
| INS-11 | Tắt coin | `active=false` | `active=false`, vẫn READY, `lastClosedOpenTime` và nến giữ nguyên | Pos | P1 | `deactivatingKeepsSyncStateAndCandles` |
| INS-12a | Bật lại coin chưa có lịch sử | Coin ERROR, chưa có nến, inactive | `active=true`, `syncStatus=NEW` | Pos | P1 | `reactivatingInstrumentWithoutHistoryResetsToNew` |
| INS-12b | Bật lại coin đã có lịch sử | Coin READY, inactive | Vẫn READY | Pos | P1 | `reactivatingInstrumentWithHistoryKeepsReady` |
| INS-13 | Id không tồn tại / sai dạng | `BINANCE_UM:NOPEUSDT` → 404; `BTCUSDT`, `NASDAQ:AAPL` → 400 | Đúng mã và `errorCode` | Neg | P1 | `patchRejectsUnknownOrMalformedId` |
| INS-14 | Lọc danh sách | Dữ liệu: <ul><li>BTC: READY, active, tag `top100`</li><li>ETH: NEW, active</li><li>SOL: READY, inactive, tag `top100`</li></ul>Lọc theo `source`, `active`, `status`, `tag`, kết hợp; tag không khớp | Đúng tập id, sắp theo `_id`; không khớp → `[]` | Pos | P0 | `listInstrumentsAppliesFilters` |
| INS-15 | Giá trị lọc sai | `status=FOO`, `active=maybe`, `source=NASDAQ` | 400 `VALIDATION_FAILED` | Neg | P1 | `listRejectsInvalidFilterValues` |

## 5. TC-SYNC: đồng bộ nến khi mọi thứ bình thường (thiết kế 7.2, 10.3, 10.5, 10.7)

Class `CandleSyncE2eTest`. Nếu không ghi khác, `serverTime = 15:00:05` và lời gọi là `POST /internal/v1/candles/sync {"source":"BINANCE_UM"}` với role JOB.

| TC | Tình huống | Điều kiện / dữ liệu | Kết quả mong đợi | Loại | Ưu tiên | Method |
|---|---|---|---|---|---|---|
| SYNC-01 | Coin READY nhận nến mới | `lastClosed=14:15`; Binance trả 14:30, 14:45, 15:00 (đang chạy) | 200, `asOf=15:00:05`, `OK`, `inserted=2`, `lastClosedOpenTime=14:45`, không có `error`. Slot 58 và 59 có nến, slot 60 trống, `rev=0`, `src=API`. `/time` gọi 1 lần; klines gọi 1 lần với `limit=3` (weight 1). | Pos | P0 | `readyInstrumentWritesOnlyClosedCandles` |
| SYNC-02 | Idempotent khi job retry | Sync xong, đặt lại tiến độ về 14:15, sync lần nữa | `inserted=0`; `version`, `n`, `rev` không đổi; vẫn 1 document ngày | Pos | P0 | `repeatedSyncOfSameCandlesIsIdempotent` |
| SYNC-03 | Chưa có nến mới đóng | `lastClosed=14:45`; sàn chỉ có nến 15:00 đang chạy | `OK`, `inserted=0`, tiến độ giữ nguyên, không tạo document | Pos | P1 | `syncWithoutNewClosedCandleKeepsProgress` |
| SYNC-04 | Biên nến đóng | `serverTime` = 15:00:00.000 hoặc 14:59:59.999; nến 14:45 | Lúc 15:00:00.000 nến đã đóng (ghi 1); lúc 14:59:59.999 chưa đóng (ghi 0) | Bnd | P0 | `candleIsClosedExactlyAtItsCloseBoundary` |
| SYNC-05 | Nến sai bị bỏ | Nến 14:30 có `high < close` | Chỉ ghi nến 14:45, slot 58 trống, `OK` | Neg | P1 | `invalidCandleIsDropped` |
| SYNC-06 | Qua nửa đêm UTC | `lastClosed = 01/12 23:30` | Ngày 01/12 có slot 95; ngày 02/12 có 60 nến; tổng 61 | Bnd | P1 | `candlesAcrossMidnightGoToTwoDays` |
| SYNC-07 | Dừng lâu: nhiều trang | `lastClosed = 21/11 14:45` (1056 nến đã đóng) | 2 lời gọi klines (1000 + 57); ghi đủ 1056; 12 document ngày; ngày đầu có 36 nến, ngày giữa có 96 | Pos | P0 | `longDowntimeIsCaughtUpWithSeveralPages` |
| SYNC-08 | Lấp chỗ trống | 29/11 và 30/11 đủ; 01/12 thiếu slot 5 | `gapsFilled=1`; 01/12 đủ 96, `rev=0`; không gọi lại 29/11 và 30/11 | Pos | P0 | `missingSlotIsRepaired` |
| SYNC-09 | Sàn cũng không có nến | 01/12 thiếu slot 5 và 37; sàn không có slot 37 | 95 nến, `gapsConfirmed=[37]`; lần sync sau không tải lại ngày 01/12 | Pos | P0 | `confirmedGapIsNotRequestedAgain` |
| SYNC-10 | Sàn sửa giá nến cũ | DB có slot 0 với close lệch và thiếu slot 5 | Slot 0 = giá của sàn, `rev=1`, đủ 96 | Pos | P1 | `correctedCandleBumpsRevision` |
| SYNC-11 | Giới hạn cửa sổ dò | BTC: 28/11 trống nhưng nằm ngoài 3 ngày. ETH: `historyStart = 01/12`, nên 29/11 và 30/11 trống không được dò. | Mỗi coin chỉ 1 lời gọi klines (phần đuôi) | Bnd | P1 | `gapRepairWindowIsLimited` |
| SYNC-12 | SETTLING → DELISTED | `exchangeInfo` báo `SETTLING` | Tải nốt nến đã đóng, `DELISTED`, `exchange.status=SETTLING`; lần sau không gọi klines | Pos | P0 | `settlingInstrumentBecomesDelisted` |
| SYNC-13 | Mất khỏi `exchangeInfo` | BTC không còn trong danh sách | `exchange.status=NOT_LISTED`, `DELISTED` | Pos | P1 | `instrumentMissingFromExchangeInfoBecomesDelisted` |
| SYNC-14 | Đã qua `deliveryDate` | TRADING nhưng `deliveryDate` = 01/12 | `DELISTED` | Bnd | P1 | `pastDeliveryDateMeansDelisted` |
| SYNC-15 | Coin chưa READY | Có 5 coin: READY, NEW, BACKFILLING, ERROR, DELISTED | Kết quả: <ul><li>NEW và BACKFILLING → `BACKFILLING`</li><li>ERROR → `ERROR` với `BACKFILL_FAILED`</li><li>DELISTED → giữ `lastClosedOpenTime`</li></ul>Không gọi klines cho 4 coin này. ERROR không bị tính vào ngưỡng 503, nên response là 200. | Pos | P0 | `nonReadyInstrumentsAreReportedWithoutSync` |
| SYNC-16 | Coin đã tắt | BTC inactive, ETH active | Chỉ có kết quả cho ETH; không gọi klines cho BTC | Pos | P0 | `inactiveInstrumentIsSkipped` |
| SYNC-17 | Chỉ định `instruments` | Danh sách gồm ETH, `NOPEUSDT` (không tồn tại) và SOL (inactive) | Chỉ ETH được sync; id lạ bị bỏ qua, không lỗi | Pos | P1 | `explicitInstrumentListIsRespected` |
| SYNC-18 | Hai request song song | 2 request cùng lúc | Cả hai trả 200; 2 nến, `rev=0`, 1 document; tiến độ = 14:45 | Pos | P0 | `concurrentSyncRequestsDoNotCorruptData` |

## 6. TC-FAIL: lỗi khi sync (thiết kế 10.3, 10.9)

Class `CandleSyncFailureE2eTest`. Có 5 coin READY:
- 4 coin khoẻ: `AAAUSDT`, `BBBUSDT`, `CCCUSDT`, `DDDUSDT`;
- coin thứ 5 thay đổi theo từng test.

| TC | Tình huống | Điều kiện / dữ liệu | Kết quả mong đợi | Loại | Ưu tiên | Method |
|---|---|---|---|---|---|---|
| FAIL-01 | 1/5 lỗi (đúng 20%) | klines của EEE trả 500 | 200. EEE: `ERROR`, `EXTERNAL_SERVICE_FAILED`. DB: `lastError` được ghi, tiến độ giữ nguyên. Coin khoẻ vẫn được ghi. | Bnd | P0 | `oneFailureOutOfFiveIsTolerated` |
| FAIL-02 | 2/5 lỗi (40%) | klines của DDD và EEE trả 500 | 503 `DEPENDENCY_UNAVAILABLE`, `type` đúng, `result.results` đủ 5 coin; coin khoẻ đã lưu nến | Neg | P0 | `tooManyFailuresReturn503WithPartialResult` |
| FAIL-03 | Không lấy được thông tin sàn | `/time` hoặc `/exchangeInfo` trả 500 | 503; không gọi klines; không coin nào bị đổi (`lastSyncAt` vẫn null) | Int | P0 | `exchangeSnapshotFailureReturns503` |
| FAIL-04 | Lỗi mạng một lần | Lần 1 reset kết nối, lần 2 thành công | `OK`, `inserted=1`, tổng 2 lời gọi | Int | P1 | `transientNetworkErrorIsRetried` |
| FAIL-05 | Lỗi mạng liên tục | EEE luôn reset kết nối | Đúng 4 lời gọi (1 + 3 lần thử lại); `EXTERNAL_SERVICE_FAILED`; response 200 | Int | P1 | `persistentNetworkErrorGivesUpAfterThreeRetries` |
| FAIL-06 | Coin chậm quá timeout | SLOW trả sau 4 giây; timeout là 3 giây | 200; SLOW: `SYNC_TIMEOUT`; 4 coin còn lại `OK`; request xong trong dưới 8 giây. Test chờ tác vụ nền của SLOW ghi xong trước khi kết thúc. | Int | P0 | `slowInstrumentTimesOutWithoutBlockingOthers` |
| FAIL-07 | Sàn trả JSON hỏng | klines của EEE = `not json` | EEE: `EXTERNAL_SERVICE_FAILED` | Int | P2 | `invalidJsonFromExchangeIsReported` |
| FAIL-08 | Request sync sai | Một trong các body: <ul><li>`{}`</li><li>`source` lạ</li><li>id thiếu source</li><li>id có source khác</li><li>body không phải JSON</li></ul> | 400 ProblemDetail `VALIDATION_FAILED`; không gọi sàn | Neg | P0 | `invalidSyncRequestIsRejected` |

## 7. TC-RL: giới hạn của Binance (thiết kế 10.9)

Class `BinanceRateLimitE2eTest`:
- `weight-per-minute=1200`;
- mỗi test dùng context mới, vì bộ giới hạn là singleton giữ trạng thái tạm dừng;
- dữ liệu: 1 coin READY `AAAUSDT`.

| TC | Tình huống | Điều kiện / dữ liệu | Kết quả mong đợi | Loại | Ưu tiên | Method |
|---|---|---|---|---|---|---|
| RL-01 | 429 với `Retry-After: 30` | | Lần 1: 503, coin bị `EXTERNAL_RATE_LIMITED`. Gọi ngay lần 2: 503 và **không** gọi sàn. Sau 31 giây: 200, ghi nến. | Int | P0 | `rateLimitPausesAllCallsUntilRetryAfter` |
| RL-02 | 418 với `Retry-After: 120` | | Lỗi `EXTERNAL_IP_BANNED`. Ở giây 119 vẫn bị chặn; ở giây 121 chạy lại được. | Bnd | P0 | `ipBanBlocksUntilRetryAfter` |
| RL-03 | 429 ngay ở `/time` | | 503; không gọi `exchangeInfo` hay klines | Int | P1 | `rateLimitOnServerTimeStopsBeforeAnyOtherCall` |
| RL-04 | Weight đã dùng vượt 80% | `/time` trả header `X-MBX-USED-WEIGHT-1M: 1000` (> 960) | 503, không gọi `exchangeInfo`; sang phút sau (15:01:00) chạy lại được | Bnd | P0 | `usedWeightHeaderAboveThresholdPausesUntilNextMinute` |
| RL-05 | 429 không có `Retry-After` | | Mặc định dừng 60 giây: giây 59 vẫn bị chặn, giây 61 chạy lại được | Bnd | P1 | `rateLimitWithoutRetryAfterUsesDefault` |

## 8. Ngoài phạm vi E2E (và nơi đã kiểm)

| Tình huống | Lý do không có trong E2E | Nơi kiểm |
|---|---|---|
| Mongo chết giữa request → 503 | Tắt container giữa chừng làm hỏng context dùng chung cho các test sau | `ApiExceptionHandlerTest.databaseFailureIs503` (Task 3) |
| Xung đột ghi khi optimistic locking hết lượt thử | Không tạo được xung đột ổn định qua HTTP | `CandleCommandServiceTest` (Task 11) |
| Định dạng body của 404 đường dẫn, 405, 415 | Lỗi xảy ra trước khi chọn controller nên không đi qua `ApiExceptionHandler`; body do core-lib trả | Ghi nhận ở Task 17 |
| Gọi Binance thật | Phụ thuộc mạng, chạy không ổn định | `BinanceKlineProviderLiveTest` (bật bằng `BINANCE_LIVE_TEST=true`) |
| `BACKFILL_STARTED`, tải lịch sử, WS, resync, import CSV | Thuộc P2 | Plan P2 |

## 9. Đối chiếu yêu cầu thiết kế → test case

| Yêu cầu (spec r4) | Test case |
|---|---|
| 7.1 Instrument, `lastError` là `ErrorCode` | INS-01, INS-09, FAIL-01 |
| 7.2 Mỗi document là một ngày; ghi lặp không đổi `n`/`rev`; sửa giá thì tăng `rev`; có `gapsConfirmed`; chỉ ghi nến đã đóng | SYNC-01, 02, 04, 06, 09, 10, 18 |
| 8.5 ProblemDetail, `fieldErrors`, `correlationId` | API-01..03, INS-06, INS-07, INS-10 |
| 10.2 Thêm, sửa, liệt kê coin; bật lại coin | INS-01..15 |
| 10.3 Sync: kết quả từng coin, 503 khi lỗi > 20% hoặc sàn bị chặn, có `result` | SYNC-01, 15, 16, 17; FAIL-01..03, 08 |
| 10.5 Chuyển DELISTED (SETTLING, mất khỏi danh sách, quá `deliveryDate`) | SYNC-12..14 |
| 10.7 Nến đóng theo `serverTime`; `limit` tính theo số nến cần lấy; nhiều trang; dò chỗ trống 3 ngày, không trước `historyStart` | SYNC-01, 03, 04, 07, 08, 11 |
| 10.9 429 và 418 với `Retry-After`, header weight 80%, thử lại khi lỗi mạng, timeout | RL-01..05, FAIL-04..07 |
| 14 Role JOB/AI/ADMIN, token Keycloak | SEC-01..06 |
| Không làm hỏng API cũ | SEC-07 |

## 10. Tiêu chí hoàn thành

- `./mvnw -o test`: `Failures: 0, Errors: 0`. Các class `*E2eTest` không bị **Skipped**; báo cáo ghi rõ số test đã chạy.
- Không nới assertion để test qua. Khi test fail, xác định lỗi nằm ở code hay ở test trước khi sửa (xem Task 17 Step 5).
