# Review: chỗ test marketdata chưa khớp spec (2026-12-05)

Phạm vi: `10-marketdata.md` và `02-test-data.md`, đối chiếu với `specs/tradebot/trade-bot-mcrs/marketdata.md` và `plans/2026-12-04-tradebot-p0-marketdata.md`.
Đây là file riêng cho agent sửa test. Lỗi trình bày và lỗi môi trường nằm ở `REVIEW-test-cases-2026-12-04.md`.

Quy ước cột "Cách sửa":
- **Sửa test**: đổi assert cho đúng tài liệu nguồn.
- **Sửa spec**: chủ dự án quyết định rồi ghi vào bảng "Nhật ký sửa tài liệu" của file review cũ.
- **Xác nhận khi chạy**: giữ assert nhẹ, ghi kết quả thực tế vào run log.

## A. Lệch thật

| # | Case | Test đang assert | Spec / plan nói gì | Cách sửa |
|---|---|---|---|---|
| A1 | MD-013 bước 4, MD-046 bước 2, `02-test-data.md` mục "Nguồn candle" | `src=IMPORT` | Spec §7.2 trước đây chỉ có `ARCHIVE \| API \| WS \| MIXED`. **Đã sửa spec 2026-12-04**: thêm `IMPORT` | **Đã xong ở spec.** Test giữ nguyên. Thêm vào MD-013 một bước: import CSV vào ngày đã có nến `API` thì `src=MIXED` |
| A2 | MD-004 bước 1 | Gửi `" btcusdt "`, mong `409` và "symbol được chuẩn hoá thành `BTCUSDT`" | Spec §10.2 và plan Task 6 không nói trim hay đổi chữ hoa. Không có căn cứ | Sửa test: gửi đúng `BTCUSDT` → 409 `INSTRUMENT_ALREADY_EXISTS`. Muốn kiểm chuẩn hoá thì chủ dự án thêm quy tắc vào spec trước, rồi mới viết case riêng |
| A3 | MD-005 bước 2, 3, 4 | Symbol toàn dấu cách → field `symbol`; thiếu `source` → field `source`; thiếu `active` → field `active` | Plan Task 6 chỉ pin `data.errors[0].field == "symbol"` khi thiếu `symbol` (bước 1). Spec không nói `active` bắt buộc | Xác nhận khi chạy cho bước 2–4. Hoặc thêm ba ca đó vào test controller của plan Task 6 rồi mới coi là chuẩn |
| A4 | MD-017 bước 1 | Klines gọi với `limit=3` | Spec §10.7 bước 1: `n = min(1000, số nến từ startTime tới serverTime + 1)`. Đọc ra được 3 hoặc 4 | Sửa test: assert `limit < 100` (weight 1) thay vì đúng 3. Hoặc chủ dự án làm rõ công thức trong spec |
| A5 | MD-024 và fixture `MD-I-GAPS` | Ngày `2026-11-30` được dùng cho cả "ngoài cửa sổ 3 ngày" lẫn "trước `historyStart`" | Spec §10.7 bước 4: "Không dò trước ngày `historyStart`" là điều kiện độc lập với cửa sổ 3 ngày. Plan có `gapDetectorSkipsConfirmedAndBeforeHistoryStart` | Sửa test: thêm ngày `2026-12-01` thiếu slot trong khi `historyStart=2026-12-02` (ngày này nằm trong cửa sổ 3 ngày nhưng trước `historyStart`). Assert nó không bị đưa vào repair |
| A6 | MD-031 | Không có bước cho H1 | Spec §10.11: H1 = 0 gap, tức H1 có một gap confirmed vẫn `incomplete`. Plan có `h1WithOneConfirmedGapIsIncomplete` | Sửa test: thêm bước `mvn -Dtest=ResamplerTest#h1WithOneConfirmedGapIsIncomplete test`, mong đợi `incomplete=true` |

## B. Khớp một phần (assert thiếu hoặc chưa có căn cứ đủ)

| # | Case | Vấn đề | Cách sửa |
|---|---|---|---|
| B1 | MD-022 bước 1 | Không assert `error="EXTERNAL_SERVICE_FAILED"` cho coin trả 502 sau retry (spec §10.3) | Sửa test: thêm assert `results[]` của `RATIOCUSDT` có `status="ERROR"`, `error="EXTERNAL_SERVICE_FAILED"` |
| B2 | MD-022, fixture `MD-I-BACKFILL-ERROR` | Fixture có trong điều kiện nhưng không dùng. Spec §10.3: `BACKFILL_FAILED` "không tính vào ngưỡng 20%" chưa được kiểm | Sửa test: thêm `BACKFILLERRUSDT` vào body request; với 1 coin lỗi sync và 1 coin `BACKFILL_FAILED` trong 5 coin READY + 1, assert vẫn 200 |
| B3 | MD-019, MD-020, MD-021 | Assert `syncState.lastError=…` khi sync lỗi. Spec §7.1 chỉ nói rõ `lastError` được ghi khi backfill lỗi 5 lần; plan chỉ nêu `SyncState.withError` | Giữ assert `results[].error` (có trong spec). `syncState.lastError` chuyển thành "xác nhận khi chạy" |
| B4 | MD-047 | Assert HTTP 400 khi thiếu hoặc sai `from`. Spec §10.2 chỉ viết `?from=2024-01-01`, không nói bắt buộc hay mã lỗi | Xác nhận khi chạy. Câu hỏi mở 4 đã nêu một phần; thêm ý này |
| B5 | MD-008 bước 4–6 | Kỳ vọng 400 `COMMON_400` cho `status=FOO`, `active=maybe`, `source=NASDAQ` | Spec không nói. Đã ghi "cần xác nhận"; giữ nhãn đó |
| B6 | MD-006, MD-007, MD-029 | Assert "2xx" và ghi mã thực tế | Đúng với spec (không nêu mã). Không cần sửa; nhắc agent chạy ghi lại mã để chốt vào spec |

## C. Spec có nhưng chưa có case

| # | Mục spec | Nội dung chưa có case | Ưu tiên đề xuất |
|---|---|---|---|
| C1 | §10.6 "Kiểm tra từng dòng" | Dòng CSV trong archive sai (`high < max(open,close)`, giá ≤ 0, lệch mốc): bỏ dòng, ghi log, ngày đó được tải lại qua API | P1 |
| C2 | §10.6 "Đọc CSV" | `open_time > 10^15` coi là micro giây; file archive có và không có dòng tiêu đề (`02-test-data.md` đã mô tả nhưng không case nào dùng) | P1 |
| C3 | §10.7 bước 1 | Sau thời gian dừng dài: lấy nhiều trang 1000 nến, dừng ở `max-pages-per-instrument` (mặc định 10) | P1 |
| C4 | §10.9 | Header `X-MBX-USED-WEIGHT-1M` vượt 80% giới hạn cấu hình thì tạm dừng tới đầu phút kế | P1 |
| C5 | §10.10 | Nến nhảy quá 50% so với nến trước chỉ cảnh báo, không blocking | P2 |
| C6 | §10.14 "Kết nối" | Vượt giới hạn stream mỗi kết nối thì tách thêm kết nối; trả lời ping đúng hạn | P2 |
| C7 | §10.6 | Tối đa 4 file tải song song, 2 coin backfill cùng lúc (spec ghi "Đề xuất") | P2 |

## D. Đã đối chiếu và khớp

Quyền từng endpoint (sync = SERVICE hoặc ADMIN, tick = SERVICE, resync = OPERATOR, tạo/sửa/import = ADMIN, đọc = VIEWER hoặc AI, `/live` = VIEWER hoặc AI). Mã lỗi và HTTP status. Ngưỡng "hơn 20%" mới 503. Timeout 60 giây và retry 0,5/1/2 giây. Lease backfill 2 phút. Lease `binance-ws` 30 giây gia hạn 10 giây. Backoff 1→60 giây. `stale` 15 giây, flush 5 giây. `UNSUBSCRIBE` và xoá `candles_live` khi tắt coin. Ba pha backfill. `historyStart` của coin `NOT_LISTED`. H4 = 1, D1 = 6. `rev` chỉ tăng khi đổi giá. Định dạng `progress`. `row[N]` và CSV epoch ms. Tên tham số multipart `instrumentId`, `file`.

## E. Việc cho agent sửa test

1. Làm A2, A3, A4, A5, A6 và A1 (bước `MIXED` thêm vào MD-013).
2. Làm B1, B2; đổi B3, B4 thành "xác nhận khi chạy".
3. Thêm case cho C1–C4 (mã tiếp theo là MD-051 trở đi); C5–C7 để sau.
4. Sau mỗi lần spec hoặc plan đổi, thêm dòng vào "Nhật ký sửa tài liệu" ở `REVIEW-test-cases-2026-12-04.md`.
