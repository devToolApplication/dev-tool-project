# Review lại T02 marketdata với spec và plan P0 (2026-12-05)

Phạm vi: `10-marketdata.md` (MD-001..MD-055, đọc hết), fixture trong `02-test-data.md`, đối chiếu `specs/tradebot/trade-bot-mcrs/marketdata.md` và `plans/2026-12-04-tradebot-p0-marketdata.md`.
Chưa sửa test và không sửa spec/plan trong lần review này, nên không thêm dòng vào "Nhật ký sửa tài liệu".

## 1. Lệch cần sửa

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| L1 | MD-010 bước 7 (dòng 197) | PATCH bằng ADMIN mong đợi "HTTP 201 và instrument được tạo". Spec §10.2: PATCH trả 200, không tạo mới | Đổi thành "ADMIN nhận HTTP 200, `data.active=true`" |

## 2. Lỏng hoặc nhầm lẫn (nên sửa, không sai spec)

| # | Vị trí | Vấn đề | Cách sửa |
|---|---|---|---|
| N1 | MD-035 "Tự động hoá" | Ghi "Playwright API role matrix" nhưng test là JUnit `MarketDataLiveControllerTest#liveReadRoleMatrix` | Bỏ chữ Playwright |
| N2 | MD-038 (loại `repo`) | Bước chạy `mvn` nhưng mong đợi viết "HTTP 200" | Viết "service trả kết quả coin `status=BACKFILLING`, `progress=1/3 tháng`" (bỏ HTTP) |
| N3 | MD-020 bước 3 | Assert mơ hồ (đã ghi ở lượt review trước) | Nêu giá trị cụ thể: 503 `TRADE_BOT_DEPENDENCY_UNAVAILABLE`, `lastError=EXTERNAL_RATE_LIMITED` |
| N4 | MD-012 | Phụ thuộc lần resync đầu hoàn tất trước lần hai, nếu không sẽ dính 409 (coin `BACKFILLING`) | Thêm bước chờ coin về `READY` giữa hai lần resync |
| N5 | MD-047 bước 4, 5 | 409 không nêu `errorCode`; spec chưa chốt mã | Giữ; ghi mã thực tế vào run log rồi chốt vào spec |
| N6 | "Câu hỏi mở" | Mục 1 và 4 trùng ý (B3 core `0.0.44`); mục 2 còn đúng; mục 3 còn đúng | Gộp mục 4 vào mục 1; xoá nhắc tới "câu 4 và 5" ở review cũ |

## 3. Đã khớp (kiểm lại trong file hiện tại)

- Mã thành công: tạo 201, PATCH 200 (trừ L1), resync 202, import 200, sync 200 (MD-034 bước 2 và 4 đúng).
- Quyền: `/live` và `/instruments/live` VIEWER/AI/OPERATOR/ADMIN, SERVICE 403 (MD-035); sync SERVICE/ADMIN (MD-036); resync OPERATOR (MD-042, 047).
- D1 (live `ids`), D2 (`INSTRUMENT_RESYNC`), D4 (`syncState.lastError`/`lastSyncAt`, thành công → `null`) đã nằm trong MD-019..022, MD-018, MD-030, MD-047.
- Resync: thiếu/sai/tương lai `from` → 400 field `from`; inactive và BACKFILLING → 409; READY/ERROR/NEW → 202; clamp về `historyStart` (MD-047).
- Import CSV: thiếu file 400 `COMMON_400` field `file`; rỗng và không phải CSV → `CSV_INVALID` (`file`, `row[1]`); không phụ thuộc Content-Type (MD-050); ISO/off-grid/trùng slot atomic với `row[3]` (MD-046).
- Fixture trong `02-test-data.md` có đủ: `MD-I-IMPORT-MIXED`, `MD-I-IDEMPOTENT-BTC` (có `lastError=EXTERNAL_SERVICE_FAILED`), `MD-I-RESYNC-*` (kể cả CLAMP), `MD-I-SOURCE-MISMATCH`, `MD-I-IMPORT-EDGES`, `MD-I-ONBOARD-MIDMONTH`, `MD-I-LONG-DOWNTIME`, `MD-I-ARCHIVE-INVALID-ROWS`, `MD-I-CONCURRENT-WRITE`, `MD-I-WS-REST-RACE`, `MD-I-SYNC-ALL-*`; `exchangeInfo` mặc định có đủ symbol các case.
- Bảng "Phủ loại bắt buộc" khớp các case hiện có (MD-051..055 đã có dòng).

## 4. Chưa kiểm được

- `99-traceability.md`: đã xác nhận ở lượt trước (có MD-051..055); chưa so lại từng dòng sau các sửa mới.
- Hành vi thật của code: marketdata chưa có `application/`, `api/`, `integrations/` nên mọi assert còn là lý thuyết.

## 5. Việc cho agent

1. Sửa L1 (một dòng). Làm N1–N4, N6.
2. N5: ghi vào run log khi chạy, không đổi test.
