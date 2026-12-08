# T2 — Marketdata, P0 (file `10-marketdata.md`, tiền tố MD)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/marketdata.md` (toàn bộ)
- `docs/superpowers/specs/tradebot/trade-bot-mcrs/README.md` mục 8.5 (envelope lỗi)
- `docs/superpowers/plans/2026-12-04-tradebot-p0-marketdata.md`
- `docs/superpowers/plans/2026-12-04-trade-bot-mcrs-migration.md`
- code hiện có trong `services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/marketdata`

**Phạm vi:**
- Quản lý coin §10.2:
  - thêm symbol (có trong exchangeInfo / chỉ có trong kho nén → `NOT_LISTED` / không có → `SYMBOL_NOT_FOUND`);
  - PATCH `active`, phí, trượt giá, tag;
  - resync (OPERATOR được, VIEWER bị cấm);
  - import CSV (`CandleOrigin.IMPORT`).
- Backfill:
  - kho nén theo tháng rồi theo ngày, sau đó API, có tiến độ `monthsDone/monthsTotal`;
  - `LeaseLock` khi hai pod;
  - lỗi 5 lần liên tiếp → `ERROR` kèm `lastError`;
  - resync ghi đè, `rev` tăng đúng quy tắc.
- Sync REST `POST /v1/internal/candles/sync`:
  - bình thường;
  - coin chậm hoặc timeout;
  - 429/418 từ Binance và `BinanceWeightLimiter`;
  - chính sách lỗi 503;
  - dò chỗ trống và `gapsConfirmed`;
  - `ExchangeInfoRefresher`.
- Websocket:
  - nến đang chạy ghi vào `candles_live` mỗi 5 giây;
  - nến đóng ghi vào `candles_m15`;
  - mất kết nối, nối lại;
  - chỉ một pod giữ lease `binance-ws`;
  - health `DEGRADED` sau 60 giây (HTTP 200).
- Truy vấn:
  - `GET /v1/instruments` (lọc, phân trang từ 0), `/instruments/{id}`, `/instruments/{id}/live`, `/instruments/live?ids=`;
  - resample sang H1/H4/D1 khớp từng nến với tính tay;
  - `SeriesQualityChecker`.
- Pipeline tick `POST /v1/internal/pipeline/tick` (P0 chỉ có sync).
- Metric và health: `tradebot_instrument_sync_error`, probe trên cổng 8081.
- Case chạy THẬT với Binance (đánh dấu rõ): thêm `BTCUSDT`, backfill 1 tháng, sync, websocket 2 phút. Kết quả phải khớp nến trả về trực tiếp từ `fapi.binance.com/fapi/v1/klines`.

**Output:**
- `docs/superpowers/test-cases/tradebot/10-marketdata.md`;
- dữ liệu thêm vào mục "10" của `02-test-data.md`;
- điền cột TC trong `99-traceability.md`.

**Sửa lại sau review (2026-12-04):** đọc `docs/superpowers/test-cases/tradebot/REVIEW-test-cases-2026-12-04.md` rồi sửa `10-marketdata.md` theo H2–H5, M1–M6 và phần "mức thấp".
- Đã chốt: `GET /instruments/{id}/live` và `/instruments/live?ids=` cho VIEWER và AI (OPERATOR, ADMIN đọc được); `ids` phân cách bằng dấu phẩy.
- Đã chốt: cột `time` của CSV là epoch milliseconds UTC, chấp nhận thêm ISO-8601 có `Z`. Dựng hai file CSV fixture ngay; MD-013 và MD-035 bỏ nhãn BLOCKED.
- Thêm case cho Review Focus 3 (coin có `onboardDate` giữa tháng) và Review Focus 4 (`serverTime` lệch đồng hồ máy), các ma trận quyền còn thiếu, và các biên ở mục M3 của review.
- Áp dụng các quy tắc bổ sung ở cuối `00-common.md`. Điều kiện: T0 đã xong, vì H2 và H3 cần `01-local-environment.md`.
