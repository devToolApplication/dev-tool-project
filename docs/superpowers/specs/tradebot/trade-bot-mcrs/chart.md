# Tradebot – Dữ liệu chart và realtime (chart)

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**
- Phạm vi: API đọc nến, indicator, lớp phủ lệnh/tín hiệu cho chart; STOMP realtime cho nến đang chạy, tín hiệu và AI job.
- Phụ thuộc: `marketdata` (nến, `candles_live`), `rule` (indicator dùng chung mã nguồn), `backtest` (lệnh của run), `signal`.
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.

---

## Hợp đồng API

Hợp đồng dưới đây chuyển từ spec giao diện (mã API giữ nguyên để giao diện tham chiếu). Đường dẫn tương đối với `/trade-bot-mcrs`. Response theo envelope của core 1.0.0. Quyền ghi theo role Keycloak (bảng role ↔ permission FE ở [security.md](security.md) §14).

### API-010 Dữ liệu chart
- `GET /v1/charts/candles?instrumentId=&tf=&from=&to=&limit=`: nến dựng từ M15, tối đa 5000 nến mỗi lần.
- `GET /v1/charts/indicators?instrumentId=&tf=&from=&to=&specs=ema:50,sma:20,rsi:14,atr:14,sr:pivot(3,3,200,2,0.3)`: giá trị do engine tính, cùng mã nguồn indicator với rule engine.
- `GET /v1/charts/overlays?runId=&instrumentId=&from=&to=`: lệnh của run (kèm facts), ranh giới các cửa sổ walk-forward.
- `GET /v1/charts/signals?setupCode=&instrumentId=&from=&to=`: tín hiệu thật.

### API-011 Realtime
STOMP topic `/topic/candles.live.{instrumentId}`, payload giống `candles_live` (§10.14). Server gửi cập nhật cho các topic có người đăng ký, cùng chu kỳ 5 giây với lần ghi `candles_live`.

STOMP topic `/topic/signals`: phát khi có tín hiệu mới hoặc tín hiệu đổi trạng thái.

