# Review bộ test case E2E Tradebot (2026-12-04)

> **Đã chốt 2026-12-04 (theo đề xuất ở M1):**
> - Quyền `GET /instruments/{id}/live` và `/instruments/live?ids=`: VIEWER hoặc AI (OPERATOR, ADMIN đọc được). Đã sửa `marketdata.md` §10.14 và plan P0 Task 10.
> - Cột `time` của CSV import: epoch milliseconds UTC, chấp nhận thêm ISO-8601 có `Z`. Đã sửa `marketdata.md` §10.2 và plan P0 Task 8.
> - `00-common.md` đã thêm các quy tắc bổ sung (loại chạy local/repo, thời gian tương đối, `mvn` chỉ trỏ tới test có sẵn, phân ưu tiên, ít BLOCKED, một bảng đối chiếu).
> - Prompt `T02-marketdata.md` đã có mục "Sửa lại sau review".
> - Vòng 1: các file test case chưa được sửa. Vòng 2 (cuối file, mục "Review vòng 2"): đã sửa phần lớn, còn việc tồn đọng.

Phạm vi đã rà: `02-test-data.md`, `10-marketdata.md`, `99-traceability.md` (chỉ ba file này có trong `test-cases/tradebot/`).
Phương pháp: đọc toàn bộ ba file, đối chiếu giá trị với `marketdata.md`, `security.md`, plan P0, `core-common.md` và `application.yml`.

## Kết luận

Chưa thể giao cho agent chạy. Chất lượng từng case marketdata khá tốt (giá trị cụ thể, bước đánh số, có "Không được xảy ra"). Tuy vậy:
- bộ test mới có 1 trong 11 nhóm;
- không có tài liệu hạ tầng để chạy local;
- nhiều case không chạy được kiểu "black-box" trên service đang chạy.

## Đã đối chiếu và đúng

- Mã lỗi core: `COMMON_400/401/403/404` đúng với `core-common.md`.
- Mã lỗi riêng: `INSTRUMENT_NOT_FOUND` 404, `INSTRUMENT_ALREADY_EXISTS` 409, `SYMBOL_NOT_FOUND` 404, `INSTRUMENT_SOURCE_MISMATCH` 400, `CSV_INVALID` 400, `SYNC_TIMEOUT`, `BACKFILL_FAILED`, `EXTERNAL_RATE_LIMITED`, `EXTERNAL_IP_BANNED`, `TRADE_BOT_DEPENDENCY_UNAVAILABLE` đều có trong plan P0 Task 1 và `marketdata.md`.
- Quyền:
  - sync = SERVICE hoặc ADMIN;
  - tick = chỉ SERVICE;
  - resync = OPERATOR;
  - thêm/sửa coin và import CSV = ADMIN.
  - Khớp plan P0 và `security.md`.
- Số liệu:
  - lease backfill 2 phút, lease `binance-ws` 30 giây gia hạn 10 giây;
  - stale 15 giây;
  - phân trang bắt đầu từ 0, `max-page-size` 100 (đúng `application.yml`);
  - ngưỡng 20% (1/5 → 200, 2/5 → 503);
  - `_id` của bucket dạng `BINANCE_UM:BTCUSDT|2026-12-02`.

## Vấn đề, xếp theo mức độ

### Mức cao (phải sửa trước khi giao agent chạy)

**H1. Thiếu phần nền, bộ test không tự chạy được.**
- Chưa có `00-README.md`, `01-local-environment.md`, `RUN-LOG-TEMPLATE.md`.
- `02-test-data.md` và `99-traceability.md` chỉ có phần marketdata, chưa có user, lệnh seed hay khung đối chiếu chung.
- Các nhóm T1, T3–T10 chưa có file.
- File marketdata tự ghi nhận điều này ở "Câu hỏi mở" số 1.
- Hành động: chạy T0 trước, rồi hợp nhất, giữ nguyên mục 10 và các dòng marketdata.

**H2. Nhiều case không thể chạy black-box trên service local đang chạy.**
- Nhiều case dựa vào những thứ phải tiêm vào trong tiến trình hoặc phải có nhiều pod:
  - đồng hồ giả (MD-015, 020, 021, 023 bước 7, 028, 041);
  - hai pod / hai `BackfillRunner` (MD-015, MD-029);
  - server WebSocket giả mà service phải được cấu hình trỏ vào (MD-026, 027, 028, 029, 039 bước 2, 041, 043);
  - WireMock cho Binance và S3 (hầu hết case).
- Chưa có tài liệu nào nói cách cấu hình service local trỏ vào WireMock hay WS giả.
- Nhiều case nhãn "JUnit E2E" nhưng bước lại là `curl` tới `$base`. Một số case trộn `curl` và `mvn -Dtest=` trong cùng case.
- Hành động: mỗi case phải ghi rõ thuộc một trong hai loại:
  - (a) chạy được trên stack local (curl + Mongo);
  - (b) chỉ chạy bằng test trong repo (JUnit/Testcontainers).
  - Case loại (b) phải ghi lệnh `mvn` chính xác và kết quả mong đợi của test. `01-local-environment.md` phải có hồ sơ cấu hình `e2e` (profile hoặc biến môi trường) để trỏ Binance, S3, WS vào WireMock, và bean `Clock` có thể chỉnh.

**H3. Fixture gắn cứng ngày 2026-12-02/04 nhưng service local dùng đồng hồ thật.**
- `MD-I-LIVE-BTC` (`updatedAt=2026-12-02T15:00:00Z`, "test clock 15:00:05Z") và `MD-I-LIVE-ETH` giả định đồng hồ test.
- Chạy với đồng hồ hệ thống thì `stale` luôn là true.
- Hành động: dùng thời điểm tương đối (ghi bằng script seed: `now - 3s`, `now - 16s`) hoặc mô tả bean `MutableClock` ở H2.

**H4. Một số lệnh `mvn -Dtest=` trỏ tới test chưa tồn tại trong plan.**
- Plan P0 không có: `CandleSyncCommandServiceTest#mongoFailureReturnsDependencyUnavailable` (MD-022 bước 4), `InstrumentAdminControllerTest#createValidationErrors` (MD-005 bước 5), `MarketDataE2ELiveTest#btcOneMonthBackfillMatchesDirectKlines` (MD-034 bước 5).
- Các tên đề xuất khác cũng không có trong plan: `rotatesConnectionBeforeBinance24Hours`, `restAndWebsocketPreserveCompleteArchiveDay`, `LiveRestCandleConcurrencyTest`.
- Case viết như thể chúng đã có. Agent chạy sẽ báo "no tests found".
- Hành động: tách hai loại:
  - test đã có trong plan → được phép là bước chạy;
  - test chưa có → ghi "agent phải viết test này trước", kèm mô tả assert.

**H5. Toàn bộ 43 case đều P0.** Không có P1/P2 nên ưu tiên không phân biệt được. Nên hạ: MD-040, 041, 031, 037, 038, 042, 008 (các biên) xuống P1; các case cấu hình chi tiết xuống P2.

### Mức trung bình

**M1. Case BLOCKED không thật sự bị chặn.**
- MD-006, 007, 012, 013, 029, 034 BLOCKED chỉ vì plan ghi "2xx" mà chưa nêu mã cụ thể. Có thể assert `2xx` và ghi mã thực tế vào run log.
- MD-005 BLOCKED chỉ vì chưa chốt `data.errors[].code`; có thể assert `field` trước.
- MD-030 BLOCKED vì định dạng `ids`; có thể dùng comma-separated, chuẩn của Spring.
- Bị chặn thật chỉ có:
  - MD-035 (spec §10.14 ghi AI/ADMIN, `security.md` §14 và plan ghi VIEWER/AI);
  - MD-013 (format cột `time` của CSV).
- Đề xuất quyết định:
  - MD-035: chốt `Permissions.READ` (VIEWER + AI) cho cả hai endpoint `/live`, sửa dòng §10.14 trong `marketdata.md`.
  - MD-013: dùng epoch milliseconds (cùng quy ước Binance klines, spec §10.6 đã đọc `open_time` ms), và nếu có thì chấp nhận ISO-8601. Dựng hai file CSV ngay theo quyết định này.

**M2. Ma trận quyền chưa đủ.**
- MD-010 chỉ thử POST với không token / VIEWER / AI / ADMIN. Thiếu:
  - OPERATOR bị 403 khi tạo/sửa coin (OPERATOR chỉ được resync, đây là ngoại lệ quan trọng của spec);
  - SERVICE bị 403;
  - PATCH và `import-csv` cho 401/403.
- Resync chưa kiểm không token, AI, ADMIN (ADMIN phải 2xx).
- `GET /v1/instruments/{id}` và `/live` chưa có ma trận role; SERVICE gọi `GET /instruments` phải 403 (không có VIEWER hoặc AI).

**M3. Thiếu case biên và lỗi theo spec.**
- `resync?from=` sai định dạng, thiếu tham số, ngày tương lai → 400.
- `sync` với `instruments: []`, ID không tồn tại, `source` không hợp lệ.
- Hai request `POST /admin/instruments` cùng symbol đồng thời (một 201, một 409, không có document trùng).
- `resync` khi coin đang `BACKFILLING` hoặc inactive.
- `ARCHIVE_CHECKSUM_MISMATCH` (502) và `CANDLE_WRITE_CONFLICT` (409) chưa có case assert mã.
- `import-csv`: coin không tồn tại → 404, file không phải multipart, file rỗng.
- Kích hoạt coin mới khi runner WebSocket đang chạy → có `SUBSCRIBE` mới (MD-029 chỉ kiểm tắt coin).
- Metric: `tradebot_ws_connections`, `tradebot_ws_streams`, `tradebot_ws_lag_seconds`, `tradebot_live_stale_instruments`, `tradebot_binance_weight_used` chưa được assert đủ (MD-033 chỉ kiểm `tradebot_instrument_sync_error`).

**M4. Ánh xạ Review Focus 3 sai.**
- Plan P0 Review Focus 3: coin có `onboardDate` giữa tháng, tháng đầu thiếu nửa đầu, không coi là thiếu.
- `99-traceability.md` ghi MD-014 và MD-031 cho mục này. MD-014 dùng `historyStart=2026-10-01` (đầu tháng) nên không kiểm được. MD-031 là resample, không liên quan.
- Hành động: thêm một case mới, ví dụ `historyStart=2026-10-16T08:00Z`, archive tháng 10 chỉ có nến từ ngày 16; sau backfill kỳ vọng:
  - `READY`;
  - không có `gapsConfirmed` ở các ngày trước `historyStart`;
  - `SeriesQualityChecker` không báo thiếu.

**M5. Review Focus 4 (đồng hồ máy chủ lệch Binance) chỉ được phủ ngầm.**
- MD-017 dùng `serverTime` giả 2026-12-02 trong khi đồng hồ thật khác, nên vô tình thoả.
- Nên có một assert tường minh: đặt `serverTime` lùi so với đồng hồ máy khoảng 10 phút; nến có `closeTime` giữa hai mốc không được ghi.

**M6. Hai bảng đối chiếu sẽ lệch nhau.**
- Bảng trong `10-marketdata.md` và `99-traceability.md` đã khác dòng (ví dụ §7.2 và "Review Focus 1" trong 99 có MD-039/043 còn bảng trong 10 thì không).
- Hành động: chỉ giữ một nguồn là `99-traceability.md`, bỏ bảng "Đối chiếu" trong file nhóm hoặc sinh tự động.

### Mức thấp

- `10-marketdata.md` lỗi trình bày:
  - tiêu đề "T2 - Marketdata" và "Quy uoc chay" thiếu dấu;
  - khối khởi tạo `$base` lặp hai lần, bản thứ hai không `TrimEnd('/')`;
  - dòng dư `→ Mong đợi` bắt đầu bằng `-     →` ở MD-019 (dòng 324).
- `02-test-data.md`:
  - hai dòng "Riêng MD-039, API trả slot 58..." bị lặp nguyên văn (dòng 81 và 82);
  - dòng 93 viết tiếng Anh ("reuses", "first flushes");
  - hai file CSV chưa được tạo vì chờ quyết định;
  - fixture archive (zip, checksum, XML listing) chỉ mô tả bằng lời, chưa có file hoặc script sinh.
- MD-019: bước kiểm đúng "5 coin" nhưng điều kiện trước không định nghĩa `BTCUSDT` là fixture nào.
- MD-022 bước 1: "với một coin lỗi" không nói coin nào trả 502 (đề xuất `RATIOCUSDT`).
- MD-032: "log MDC có idempotency key và job run ID" không nói xem ở đâu; cần ghi đường dẫn log hoặc cách lấy.
- MD-033: "không dùng token nếu actuator được public theo cấu hình core" mơ hồ; phải chốt đúng một trường hợp.
- MD-008 bước 4–6: kỳ vọng `400` cho enum/boolean sai cần đối chiếu với handler của core (Spring ném `MethodArgumentTypeMismatch`); nên đánh dấu "xác nhận khi chạy".

## Việc cần làm tiếp (theo thứ tự)

1. Giao T0 (môi trường, dữ liệu, mẫu log) và yêu cầu rõ H2, H3 (hồ sơ `e2e`, đồng hồ, WireMock, WS giả).
2. Quyết định hai điểm chặn thật (M1): quyền `/live` và format cột `time` của CSV.
3. Giao lại T2 để sửa theo H2, H4, H5, M1–M6 và phần "mức thấp".
4. Sau đó mới giao T1, T3 trở đi. Thêm vào `00-common.md` ba quy tắc rút ra ở đây:
   - mỗi case ghi rõ loại (a) hay (b);
   - fixture thời gian dùng giá trị tương đối;
   - lệnh `mvn -Dtest` chỉ trỏ tới test đã tồn tại trong plan.

## Review vòng 2 (2026-12-04, sau khi sửa `10-marketdata.md`, `02-test-data.md`, `99-traceability.md`)

### Kết luận vòng 2

Chất lượng tăng rõ: 50 case (MD-001..MD-050), P0/P1/P2 đã phân tầng, mọi case có `Loại chạy`. Tuy nhiên chưa giao agent chạy được vì còn 2 lỗi chặn và T0 chưa làm.

### Đã xử lý đúng so với vòng 1

- H2: mọi case có `Loại chạy: local | repo`.
- H3: fixture live dùng `now-3s` và `now-16s`.
- H4: 17 lệnh `mvn -Dtest` đều trỏ tới test có trong plan P0. Test chưa có đều ghi `Agent phải viết trước`.
- H5: có P0, P1 và P2.
- M1: MD-035, MD-030, MD-013, MD-006, MD-007, MD-012 đã bỏ BLOCKED. Còn một case BLOCKED là MD-050, hợp lý vì spec chưa chốt contract.
- M2: ma trận quyền đủ trong MD-010, 011, 012, 013, 035, 036.
- M3: có thêm MD-045 (tạo đồng thời), MD-046 (CSV ISO/lệch mốc/trùng), MD-047 (`from` sai), MD-048 (`CANDLE_WRITE_CONFLICT`), MD-049 (`ARCHIVE_CHECKSUM_MISMATCH`), MD-050; metric WS và live nằm trong MD-033.
- M4: MD-044 phủ Review Focus 3 (coin onboard giữa tháng).
- M5: MD-017 dùng `MutableClock` lệch Binance 10 phút.
- M6: `99-traceability.md` là nguồn đối chiếu duy nhất (mục "Phủ loại bắt buộc" cuối `10-marketdata.md` là bảng phủ theo loại, không phải đối chiếu spec).
- Đối chiếu với nhật ký sửa tài liệu: dòng 1, 3, 4, 5 đã áp dụng (MD-035, MD-013, `MD-CSV-*`). Giá trị epoch `1796220000000`, `1796220900000` đúng.
- Số liệu kiểm lại: `serverTime 1796223605000` = 2026-12-02T15:00:05Z; slot 59 = `1796222700000`; fixture giá của `MD-I-ARCHIVE-PROTECT` khớp công thức `100+k`.
- Tên tham số multipart `instrumentId`, `file` khớp plan P0 Task 8.

### Mức cao (chặn chạy)

**R1. [ĐÃ SỬA 2026-12-04: thêm `'@` ở dòng 190, đã thử Replace chạy đúng] `02-test-data.md` dòng 179: here-string `@'` không có `'@` đóng.** Script seed `candles_live` (dòng 179–191) sai cú pháp: PowerShell nuốt toàn bộ phần còn lại của khối lệnh vào chuỗi, `mongosh` không chạy. MD-030 và MD-035 không seed được. Sửa: thêm dòng `'@` (đứng ở cột 0) ngay sau dấu `}` đóng vòng `for` (dòng 189).

**R2. `curl.exe` với `--data-raw '{"..."}'` làm mất dấu nháy kép trong Windows PowerShell 5.1.** Máy này chạy PowerShell 5.1, còn nhiều case dùng body JSON nháy đơn (MD-001..007, 010, 012, 018..025, 032, 036..038). Kết quả: server nhận `{source:BINANCE_UM,...}` và trả 400 sai. Sửa trong `01-local-environment.md` (T0): hoặc bắt buộc `pwsh` 7.3 trở lên (kiểm bằng `$PSVersionTable.PSVersion`), hoặc đổi quy ước gửi body bằng file: `curl.exe ... --data-binary "@$bodyPath"`. Thêm một case kiểm tra nhanh trong T0: gửi `{"a":1}` tới WireMock và xem body nhận được.

**R3. T0 chưa làm** (không đổi so với vòng 1). Không có `01-local-environment.md`, profile `e2e`, danh sách user Keycloak, `RUN-LOG-TEMPLATE.md`. Câu hỏi mở 1 trong file marketdata đã ghi nhận.

### Mức trung bình (giao T2 sửa)

- **R4. MD-030 thiếu hai case theo nhật ký dòng 2:** `ids` chứa ID không tồn tại và `ids` rỗng. Chỉ có đúng một bước. Thêm hai bước; spec chưa nêu kết quả thì assert `2xx` hoặc `400` đúng một giá trị rồi ghi mã thực tế vào run log, không để trống.
- **R5. MD-026 còn lý do cũ:** dòng "Vai trò" ghi "Dùng ADMIN vì role này được nêu rõ trong API §10.14". Sau quyết định mới, §10.14 nêu VIEWER hoặc AI. Đổi sang `TRADE_BOT_VIEWER`.
- **R6. MD-015 (repo) trộn bước mô tả và lệnh chạy.** Bước 1–3 là hành động "khởi động hai runner, dừng pod, tiến clock" không chạy được bằng tay; chỉ bước 4 là lệnh. Vi phạm quy tắc 1 của `00-common.md`. Gộp thành một bước `mvn -Dtest=BackfillRunnerTest#resumesAfterLeaseExpiryWithoutRedownloadingCompleteMonths test`, ghi các assert của test ở "Mong đợi".
- **R7. MD-014 (local) phụ thuộc đồng hồ thật của service.** Fixture cố định tháng `2026-10`, `2026-11`, daily `2026-12-01..03`, API tail từ `2026-12-04`. Service quyết định "tháng hiện tại" theo đồng hồ của nó, nên case chỉ đúng trong tháng 12/2026. Vi phạm quy tắc 2. Sửa: tính các mốc từ `đầu tháng hiện tại UTC` trong script seed, hoặc chuyển sang `repo` với `MutableClock`.
- **R8. MD-033 trộn local và repo.** Bước 1–2 chạy được trên stack local; bước 3 (WS ngắt hơn 60 giây) và bước 4 cần server WS giả. Tách: MD-033 (local) giữ bước 1–2; thêm case repo cho `DEGRADED` và metric WS/live.
- **R9. Hai case không có lệnh chạy cho bước kiểm cốt lõi:**
  - MD-044 bước 2 "Chạy kiểm tra quality" không nêu lệnh hoặc tên test. Ghi `mvn -Dtest=SeriesQualityCheckerTest#...` đã có trong plan, hoặc `Agent phải viết trước`.
  - MD-034 bước 5 "khớp OHLCV với `/fapi/v1/klines` trực tiếp" không nói so bằng cách nào. Thêm lệnh: gọi `fapi/v1/klines` theo cửa sổ `MD_REAL_START..MD_REAL_END`, xuất ra file, rồi so với `candles_m15` bằng một script cụ thể (đường dẫn script, kết quả mong đợi).
- **R10. MD-034 thiếu dòng `Tự động hoá:`**, là trường bắt buộc của định dạng.
- **R11. MD-022 có fixture không dùng:** `MD-I-BACKFILL-ERROR` có trong điều kiện trước nhưng không nằm trong body request và không có assert nào. Hoặc thêm vào request và assert (coin ERROR không tính vào 20%), hoặc bỏ khỏi điều kiện. Câu "bốn request tổng cộng mỗi coin theo retry adapter" khó hiểu; ghi rõ số request WireMock mong đợi.
- **R12. MD-020 (local) dọn dẹp "reset limiter context"** không làm được trên service đang chạy. Ghi rõ: khởi động lại service hoặc đợi hết `Retry-After`.

### Mức thấp

- MD-021: hai bước bắt đầu bằng `-  1.` và `-  2.` (thừa dấu gạch đầu dòng, hỏng đánh số).
- MD-012 bước 5: "audit action là resync/update" mơ hồ; ghi đúng một mã hành động theo plan Task 8.
- MD-016: dòng "Vai trò" ghi ADMIN resync nhưng bước 2 dùng `MD_TOKEN_OPERATOR`. Đổi dòng Vai trò thành OPERATOR.
- `02-test-data.md` dòng 41 (`MD-I-IDEMPOTENT-BTC`): `lastClosedOpenTime=14:15` nhưng bucket đã có slot 58 (14:30). Hợp lý nếu cố ý lùi cursor; ghi chú "cursor lùi có chủ đích" như `MD-I-ARCHIVE-PROTECT`.
- MD-038 (local): chưa ghi `BackfillRunner` phải tạm dừng, nếu không runner thật có thể đổi tiến độ `1/3` giữa chừng.
- Bảng "Phủ loại bắt buộc", dòng 409: thêm MD-045.
- `99-traceability.md`: dòng "Marketdata §10.14" chưa có MD-035 (liệt kê quyền `/live`).
- `10-marketdata.md`: khối khởi tạo `$dbName` lặp hai lần (dòng 17 và 23); dùng một lần ở đầu.

### Việc cần làm tiếp (vòng 2)

1. Sửa R1 ngay (một dòng), chạy thử khối seed bằng `mongosh` trên database E2E.
2. Giao T0, yêu cầu rõ R2 (PowerShell 7 hoặc body qua file) và R3.
3. Giao lại T2 sửa R4–R12 và mục thấp; sau mỗi lần sửa spec hoặc plan, thêm dòng vào nhật ký bên dưới.

## Đối chiếu spec vòng 3 (2026-12-04): chỗ test chưa khớp spec hoặc plan

Cách làm: đọc `marketdata.md` §7, §10.2–10.14 và plan P0 Task 6–8, 10, rồi so từng giá trị assert trong `10-marketdata.md`. Các chỗ dưới đây không phải lỗi trình bày mà là assert không có căn cứ hoặc lệch tài liệu nguồn.

### Lệch thật (phải sửa test hoặc spec)

- **S1. [ĐÃ CHỐT 2026-12-04: thêm `IMPORT` vào spec §7.2, giữ nguyên assert trong MD-013 và MD-046] `src=IMPORT` (MD-013 bước 4, MD-046 bước 2; `02-test-data.md` dòng 204).** Spec §7.2 chỉ liệt kê `src` là `ARCHIVE | API | WS | MIXED`. `IMPORT` chỉ có trong plan P0 Task 8 và mục "Quyết định trong plan (cần chủ dự án rà)". Hai cách sửa: thêm `IMPORT` vào spec §7.2 rồi ghi một dòng vào nhật ký (khuyến nghị), hoặc bỏ assert `src=IMPORT` khỏi hai case.
- **S2. MD-004 assert "symbol được chuẩn hoá thành `BTCUSDT`" khi gửi `" btcusdt "`.** Spec và plan Task 6 đều không nói có trim hoặc đổi chữ hoa. Không có căn cứ để assert 409. Đổi thành gửi đúng `BTCUSDT` (409), còn chuẩn hoá thì ghi vào "Câu hỏi mở" hoặc bổ sung spec rồi mới viết case.
- **S3. MD-005 bước 2–4.** Plan Task 6 chỉ pin `data.errors[0].field == "symbol"` khi thiếu `symbol`. Các assert "symbol toàn dấu cách → field `symbol`", "thiếu `source` → field `source`", "thiếu `active` → field `active`" chưa có trong spec hay plan. Spec cũng không nói `active` bắt buộc. Gắn nhãn "xác nhận khi chạy" cho ba bước này, hoặc thêm vào plan Task 6 rồi mới coi là đúng.
- **S4. MD-017 assert `limit=3`.** Spec §10.7 viết `n = min(1000, số nến từ startTime tới serverTime + 1)`, cách đọc là 3 hoặc 4. Case chọn 3 mà không có căn cứ. Assert thành `limit < 100` (weight 1) hoặc làm rõ công thức trong spec.
- **S5. MD-024: fixture không phân biệt hai điều kiện.** Ngày `2026-11-30` vừa "ngoài cửa sổ 3 ngày" vừa "trước `historyStart`", nên điều kiện "không dò trước `historyStart`" (spec §10.7 bước 4) chưa được kiểm riêng. Thêm ngày `2026-12-01` thiếu slot trong khi `historyStart=2026-12-02`.
- **S6. MD-031 bỏ sót H1.** Spec §10.11: H1 cho phép 0 gap, tức H1 có một gap confirmed vẫn `incomplete`. Plan có test `h1WithOneConfirmedGapIsIncomplete`, case không chạy nó. Thêm một bước.

### Còn nhẹ hơn

- **S7. MD-022.** Không assert `error="EXTERNAL_SERVICE_FAILED"` cho coin trả 502 (spec §10.3). Fixture `MD-I-BACKFILL-ERROR` chưa dùng để kiểm "`BACKFILL_FAILED` không tính vào ngưỡng 20%" (trùng R11).
- **S8. MD-020, MD-021, MD-019 assert `syncState.lastError`.** Spec §7.1 cho `lastError` là enum, nhưng chỉ nói rõ ghi khi backfill lỗi 5 lần. Sync lỗi lẻ có ghi `lastError` hay không chưa được spec chốt; plan chỉ nêu `SyncState.withError`. Giữ assert `results[].error` (có trong spec), còn `lastError` để "xác nhận khi chạy".
- **S9. MD-047.** Spec không nói `from` bắt buộc hay trả 400 khi sai định dạng. Case giả định Spring ném 400 và core ánh xạ `COMMON_400`. Ghi rõ "xác nhận khi chạy".

### Spec có nhưng chưa có case (khoảng trống phủ)

- §10.6: dòng CSV trong archive bị sai (bỏ dòng, đưa ngày vào danh sách tải lại qua API); `open_time > 10^15` coi là micro giây; file có và không có tiêu đề. `02-test-data.md` mô tả "CSV có và không có header" nhưng không case nào dùng.
- §10.7 bước 1: tải nhiều trang sau thời gian dừng dài, `max-pages-per-instrument`.
- §10.9: header `X-MBX-USED-WEIGHT-1M` vượt 80% thì tạm dừng tới đầu phút kế.
- §10.10: nến nhảy quá 50% chỉ cảnh báo.
- §10.14: vượt giới hạn stream mỗi kết nối thì tách thêm kết nối; trả lời ping.
- §10.6: tối đa 4 file tải song song và 2 coin backfill cùng lúc (mục này spec đánh dấu "Đề xuất", mức P2).

### Không lệch (đã kiểm)

Quyền từng endpoint, mã lỗi và HTTP status, ngưỡng 20% (hơn 20% mới 503), 60 giây timeout và retry 0,5/1/2 giây, lease backfill 2 phút, lease `binance-ws` 30/10 giây, backoff 1→60 giây, `stale` 15 giây, flush 5 giây, `UNSUBSCRIBE` và xoá `candles_live` khi tắt coin, ba pha backfill, `historyStart` của coin NOT_LISTED, H1/H4/D1 = 0/1/6, `rev` chỉ tăng khi đổi giá, định dạng `progress`, `row[N]`.

## Blocker T02 (kiểm ngày 2026-12-05)

Kiểm trực tiếp checkout. T0 đã có (`00-README.md`, `01-local-environment.md`, `RUN-LOG-TEMPLATE.md`, `scripts/`). Phần còn chặn T02:

| # | Blocker | Bằng chứng | Chặn | Cách gỡ |
|---|---|---|---|---|
| B1 | **Module marketdata chưa có code ngoài domain và persistence** | `services/trade-bot-mcrs/src/main/.../modules/marketdata` chỉ có `domain/` và `infrastructure/persistence/`. Không có `application/`, `api/` hay `integrations/binance`. Plan P0 Task 4–13 chưa làm | Mọi case `local`; mọi case `repo` có endpoint | Thực hiện plan P0 Task 1 → 13 (Task 1 mã lỗi, Task 4 Binance provider, 5 archive, 6 admin API, 7 sync, 8 backfill, 10 websocket, 11 tick) |
| B2 | `application.yml` còn `one-indexed-parameters: true` | `src/main/resources/application.yml` | MD-008 (trang bắt đầu từ 0), mọi case phân trang | Đổi thành `false` trong plan P0 Task 6 hoặc Task 1; đây chưa có trong plan, cần thêm |
| B3 | Core pin `0.0.41` | `pom.xml` dòng 50. Core `0.0.44` đã có trong `~/.m2` | MD-005/008/047/050 (400 `COMMON_400`) | Plan P0 yêu cầu core `1.0.0` (Task 1–5 của plan migration); dùng `0.0.44` chỉ là tạm. Bump rồi chạy `mvn test` |
| B4 | Chưa có profile E2E: URL archive/S3 và WebSocket không ghi đè được | `application.yml` chỉ có `trade-bot.binance.usdm.base-url` | Case `local` dùng archive hoặc WS: MD-002, 012, 014, 016, 026 đến 029, 033 | Tạo property `archive.list-url`, `archive.base-url`, `websocket.url` trong plan Task 5/10, rồi `application-e2e.yml` |
| B5 | Keycloak dev chưa có client `develop_tool_web`, group và test user | `01-local-environment.md` mục "Chưa sẵn sàng" số 2 | Mọi case `local` có token | Provision theo plan realm (`2026-12-04-tradebot-server-install-realm.md`) |
| B6 | **Test đã chốt quyết định 1–7 nhưng spec và plan chưa có** | Test dùng 202 cho resync, `from` bắt buộc, `instruments: []` → 400... Trong `marketdata.md` và plan P0 Task 6–8 không có các quyết định đó | Test chạy sẽ FAIL dù code đúng spec | Ghi 7 quyết định vào spec §10.2, §10.3 và plan Task 6–8, rồi thêm dòng vào nhật ký sửa tài liệu |

Không chặn T02: `tradebot-mcp`, `environment.tradeBotMock` (frontend), README Secret.

**Chạy được trước:** 25 case `repo` (trên tổng 55 case, 30 case còn lại là `local`) chỉ cần B1, B3 (test controller dùng `jwt()` của Spring, không cần Keycloak). Case `local` cần thêm B2, B4, B5.

## Nhật ký sửa tài liệu (agent sửa test case phải đọc mục này trước)

Mỗi dòng là một thay đổi ở spec hoặc plan sau thời điểm viết test case. Test case nào nêu ở cột "Test case phải sửa" thì phải cập nhật theo giá trị mới. Khi sửa tài liệu nguồn lần nữa, thêm dòng mới ở cuối bảng, không sửa dòng cũ.

| # | Ngày | File và mục đã sửa | Trước | Sau | Test case phải sửa |
|---|---|---|---|---|---|
| 1 | 2026-12-04 | `specs/tradebot/trade-bot-mcrs/marketdata.md` §10.14, dòng `GET /v1/instruments/{id}/live` | role `TRADE_BOT_AI`, `TRADE_BOT_ADMIN` | role `TRADE_BOT_VIEWER` hoặc `TRADE_BOT_AI` (OPERATOR, ADMIN đọc được vì gồm VIEWER) | MD-035: bỏ BLOCKED, VIEWER → 200. MD-026, MD-030: có thể dùng VIEWER hoặc AI thay cho ADMIN. Thêm ma trận quyền cho `/live` và `/instruments/live` (không token 401, SERVICE 403, VIEWER/AI/OPERATOR/ADMIN 200) |
| 2 | 2026-12-04 | `marketdata.md` §10.14, dòng `GET /v1/instruments/live?ids=…` | không nêu quyền và định dạng `ids` | cùng quyền với `/{id}/live`; `ids` là danh sách ID phân cách bằng dấu phẩy, có thể URL-encode dấu `:` | MD-030: bỏ BLOCKED. Thêm case `ids` chứa ID không tồn tại và `ids` rỗng, ghi kết quả thực tế vào run log nếu spec chưa nêu |
| 3 | 2026-12-04 | `marketdata.md` §10.2, dòng `POST /v1/admin/candles/import-csv` | chỉ nêu header `time,open,high,low,close,volume` | cột `time` là epoch milliseconds UTC, chấp nhận thêm ISO-8601 có `Z`; phải là mốc 15 phút; dòng lỗi → 400 `CSV_INVALID`, `data.errors[].field = "row[N]"` (N từ 1, tính cả dòng tiêu đề nếu có); không ghi dòng nào của file | MD-013: bỏ BLOCKED. Dựng `MD-CSV-VALID.csv` và `MD-CSV-INVALID.csv` ở `02-test-data.md` dùng epoch ms (slot 56 = `1796220000000`, slot 57 = `1796220900000`). Thêm case ISO-8601, mốc không chia hết 15 phút, slot trùng trong file, và kiểm tra không ghi dòng nào khi có dòng lỗi |
| 4 | 2026-12-04 | `plans/2026-12-04-tradebot-p0-marketdata.md` Task 8, mô tả `CandleImportCommandService.importCsv` | `data.errors` số dòng | định dạng `time` như dòng 3; `data.errors[].field = "row[N]"` | MD-013 (như dòng 3) |
| 5 | 2026-12-04 | `plans/2026-12-04-tradebot-p0-marketdata.md` Task 10, dòng `GET /v1/instruments/{id}/live` | `Permissions.READ` | `Permissions.READ` (VIEWER hoặc AI), ghi chú đã chốt và `ids` phân cách bằng dấu phẩy | MD-035 (như dòng 1) |
| 6 | 2026-12-04 | `prompts/tradebot-e2e-testcases/00-common.md` | không có | thêm mục "Quy tắc bổ sung" (6 quy tắc) | Mọi file test case: thêm dòng `Loại chạy: local | repo`, đổi fixture thời gian sang giá trị tương đối, bỏ bảng "Đối chiếu" trong file nhóm, phân lại ưu tiên P0/P1/P2 |
| 7 | 2026-12-04 | `specs/tradebot/trade-bot-mcrs/marketdata.md` §7.2, ví dụ JSON và dòng mô tả `src` | `src` là `ARCHIVE \| API \| WS \| MIXED` | thêm `IMPORT`: ngày chỉ có nến nạp bằng `import-csv` là `IMPORT`; trộn từ hai nguồn trở lên là `MIXED` | MD-013 bước 4 và MD-046 bước 2 giữ `src=IMPORT`. Thêm một bước vào MD-013: import CSV vào ngày đã có nến `API` thì `src=MIXED` |
| 8 | 2026-12-05 | `marketdata.md` §10.2 (tạo coin, PATCH, resync, import-csv, danh sách), §10.3 (`instruments`), §10.6 (kỹ thuật thử nghiệm); plan P0 Task 6, 7, 8 | các điểm này chưa có trong spec và plan | tạo coin: `source`, `symbol`, `active` bắt buộc, 201; PATCH 200; resync: `from` bắt buộc, 400 khi sai hoặc tương lai, 409 khi inactive hoặc `BACKFILLING`, 202 khi `READY`/`ERROR`/`NEW`, cắt về `historyStart`; import-csv: thiếu file 400 `COMMON_400`, rỗng 400 `CSV_INVALID` field `file`, không phải CSV 400 `CSV_INVALID` `row[1]`, thành công 200; danh sách: tham số sai 400 `COMMON_400`; sync: `[]` 400, ID lạ 404 `INSTRUMENT_NOT_FOUND`, `source` không hỗ trợ 400; test được sửa `historyStart` trong database E2E riêng | MD-005, MD-008, MD-025, MD-047, MD-050 đã khớp, giữ nguyên. MD-006/007/029: đổi "2xx" thành 200 (PATCH). MD-001/002/010: 201. MD-012/MD-047: resync 202. MD-034 giữ bước sửa `historyStart`. Đóng blocker B6 và câu hỏi mở 2 (một phần) |
| 9 | 2026-12-05 | `application.yml` của trade-bot-mcrs (ghi trong plan P0 Task 6) | `one-indexed-parameters: true` | plan yêu cầu `false` để trang bắt đầu từ 0 | MD-008. Đóng blocker B2 sau khi code sửa |
| 10 | 2026-12-05 | `marketdata.md` §10.14 (`/instruments/live?ids=`); plan P0 Task 10 | `ids` rỗng và ID lạ chưa pin | `ids` rỗng hoặc thiếu → 400 `COMMON_400` field `ids`; ID lạ → 404 `INSTRUMENT_NOT_FOUND`; coin chưa có live → có mặt với `stale=true` | MD-030 bước 2 → 404 `INSTRUMENT_NOT_FOUND`, bước 3 → 400 field `ids`; thêm bước coin tồn tại nhưng chưa có live (`stale=true`); MD-035 bước `ids` giữ nguyên |
| 11 | 2026-12-05 | `marketdata.md` §10.2 (resync); plan P0 Task 8 | mã audit action chưa đặt | action `INSTRUMENT_RESYNC` | MD-012 bước 5: assert `audit_log.action="INSTRUMENT_RESYNC"`, actor OPERATOR; MD-047 bước 6: kiểm cùng action |
| 12 | 2026-12-05 | `marketdata.md` §10.3; plan P0 Task 7 | `syncState.lastError` khi sync lẻ lỗi chưa chốt | lỗi từng coin ghi `lastError` (giá trị bằng `error` trong `results[]`) và `lastSyncAt`; sync thành công đặt `lastError=null` | MD-019 (`SYNC_TIMEOUT`), MD-020 (`EXTERNAL_RATE_LIMITED`), MD-021 (`EXTERNAL_IP_BANNED`), MD-022 (`EXTERNAL_SERVICE_FAILED`): đổi "ghi thực tế vào run log" thành assert cứng; MD-018 hoặc MD-036: thêm assert `lastError=null` sau lần sync thành công |
| 13 | 2026-12-05 | `marketdata.md` §10.3; plan P0 Task 3, 10, 11 (tiền tố cấu hình) | spec/plan dùng `tradebot.*`, rule BE mục 9 yêu cầu `trade-bot.*` | đổi `tradebot.sync.max-fail-ratio`, `tradebot.binance.*`, `tradebot.tick.*` thành `trade-bot.*` | MD-022 (`10-marketdata.md` dòng 396): đã đổi |
| 14 | 2026-12-06 | `plans/2026-12-04-tradebot-p1-rule-signal.md` "Quyết định trong plan" (Lỗi validate setup) | chưa nêu mã lỗi của `/setups` | mọi lỗi `/setups`, `/setups/validate`, preview `SETUP` dùng `TRADE_BOT_SETUP_VALIDATION_FAILED`; `field` tham số thoát theo §8.6 (`sl.*`, `tp.*`, `exit.maxBars`) | RS-040–RS-043, RS-113 (đã sửa) |
| 15 | 2026-12-06 | plan P1 "Quyết định trong plan" (Quét quá giờ) và Task 11 | `ERROR` với mã `SCAN_TIMEOUT` (504) | HTTP 200; cặp chưa xong `status=ERROR`, `errorCode=TRADE_BOT_SCAN_TIMEOUT`; không trả 504 | RS-145, RS-205 (đã sửa) |
| 16 | 2026-12-06 | plan P1 "Quyết định trong plan" (Lọc signal) và Task 13 | `GET /v1/signals?setup=&instrument=&status=&from=&to=` | thêm `outcome=`; `setup` nhận `CODE` hoặc `CODE@v`; sắp xếp `barTime` giảm dần, `_id` tăng dần | RS-190, RS-191, RS-192 (đã sửa, RS-192 bỏ BLOCKED, lên P1) |
| 17 | 2026-12-06 | plan P1 "Quyết định trong plan" (Định nghĩa evaluator) và Task 3 dòng `warmupBars` | không định nghĩa ATR khởi tạo, pivot bằng nhau, vùng S/R, `wickRatio`, `slopeAtr`, `HTF_TREND.trend`, `atrPct`/`percentile`, warmup `MA_MA`/`HTF_TREND`/`VOL_REGIME` | định nghĩa đơn giản cho từng mục (xem plan) | RS-021, RS-052, RS-056, RS-062, RS-064 (đã sửa, giá trị chính xác) |
| 18 | 2026-12-06 | plan P1 "Quyết định trong plan" (Kết quả giả lập) và Task 12 | "R tính theo giá vào thực tế, trừ phí 2 chiều + trượt giá", không nêu công thức, dấu MFE/MAE, cách đếm `maxBars` | công thức R sau phí (SELL/BUY), `mfeR` ≥ 0 và `maeR` ≤ 0 không trừ phí, nến vào lệnh là nến 1 | RS-160–RS-171 (đã sửa, R chính xác) |
| 19 | 2026-12-06 | plan P1 "Quyết định trong plan" (Chốt bổ sung 2026-12-06) | preview `RULE` không nêu dạng `rule`, tiền tố facts; estimate không nêu mã lỗi; `INVALIDATED`, `context`, kích hoạt `ARCHIVED`, `nodes[].count`, `jobRunId`, validate, `rejectedByGuard`, `NOT_APPROVED` chưa định nghĩa; chuỗi `errorCode` mới | định nghĩa từng mục (xem plan); mã mới `RULE_STATE_INVALID` 409, `ESTIMATE_RANGE_TOO_LARGE` 400, `ESTIMATE_TIMEOUT` 504; chuỗi `errorCode` không tiền tố trừ hai mã `*_VALIDATION_FAILED` | RS-018 và RS-098 (mới), RS-020, RS-045, RS-080, RS-090, RS-118, RS-119, RS-130, RS-136, RS-139, RS-165, RS-202 và toàn bộ `errorCode` trong file (đã sửa) |
| 20 | 2026-12-06 | spec `aijob.md` §13.3 (`AiJobGuardFilter`); plan P3 "Chốt khi viết test case P3" | "Mọi lời gọi, kể cả bị từ chối, ghi một dòng `ai_job_logs` và tăng `usage`"; 12 câu AGT-Q chưa chốt | thứ tự job → endpoint/target → quota, lời gọi bị từ chối không tăng `usage`, vẫn ghi log; thiếu header/job lạ chỉ log ứng dụng; thêm `AI_JOB_NOT_FOUND`, `windowIndex` từ 0, các giới hạn độ dài và số spec chart (xem plan) | AGT-020, 030, 035, 039, 054, 056, 058, 071, 073, 080, 088, 103 (đã sửa); AGT-008 bước 4 (`budget` thiếu → 400 `PARAM_INVALID`, AGT-Q13) |
| 21 | 2026-12-07 | spec `backtest.md` §7.8; README §19 mục 2; plan P2 "Chốt khi viết test case P2" | `exitReason` ghi `TIME` (code dùng `TIME_EXIT`); §19 "gap giữ SL/TP và hủy lệnh" mâu thuẫn §12.1; 17 câu BT-Q chưa chốt | `TIME_EXIT` mọi nơi; gap khi giữ lệnh khớp giá mở, giá vào vượt SL/TP → `INVALIDATED`; ghi 17 quyết định BT-Q vào plan P2 | BT-040–BT-142 (đã ghi giá trị theo quyết định); AGT seed `TIME` → `TIME_EXIT` |

Ghi chú cho dòng 3: giá trị epoch ms của slot 56 và 57 tính cho ngày `2026-12-02` (`00:00Z` = `1796169600000`, mỗi slot 900000 ms: slot 56 = `1796169600000 + 56*900000 = 1796220000000`, slot 57 = `1796220900000`). Kiểm lại bằng lệnh `[DateTimeOffset]::FromUnixTimeMilliseconds(1796220000000).UtcDateTime` trước khi dùng; kết quả phải là `2026-12-02 14:00:00`.
