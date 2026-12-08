# T9 — Web đợt 2 (file `90-web-p5.md`, tiền tố WEB5)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T8 đã xong (dùng lại quy ước và dữ liệu của T8).

**Đọc:**
- `docs/superpowers/specs/tradebot/dev-tool-web/README.md`
- ảnh `Chart`, `RulePreview`, `Compare`, `Signals`, `Rules`, `Experiments`, `Instruments`, `Operations` trong `mockups/png/`
- `docs/superpowers/plans/2026-12-04-tradebot-web-p5.md`

**Phạm vi:** áp dụng đủ các khía cạnh chung đã nêu ở T8 cho mỗi màn hình. Riêng từng màn hình:
- REQ-025 và PERF-004 Chart:
  - state đồng bộ query string;
  - tải theo đoạn khi kéo sang trái (không trùng, không hở, không bắn trùng request);
  - cache theo `(instrumentId, tf)`;
  - gợi ý lên khung lớn hơn khi vượt 5000 nến;
  - lớp phủ và bộ lọc lệnh;
  - vạch cửa sổ walk-forward;
  - bấm marker mở drawer;
  - chỉ báo lấy từ API, không tự tính.
- REQ-051 Nến realtime:
  - cập nhật;
  - tin cũ hơn bị bỏ qua;
  - cờ "dữ liệu chậm" sau 15 giây;
  - huỷ đăng ký khi đóng.
- REQ-027 Xem rule trên chart:
  - spec chưa lưu;
  - marker theo alias, bật/tắt từng nhánh;
  - số lần khớp và % theo nhánh;
  - `strongestFilter`;
  - đoạn thiếu dữ liệu;
  - vượt 5000 nến;
  - Mở trên Chart;
  - Chạy backtest nhanh.
- REQ-014 và `COMPARE_RUNS`:
  - chênh lệch tô theo hướng tốt/xấu;
  - tham số thiếu hiện "—";
  - `a == b`;
  - AI so sánh.
- REQ-017 Tín hiệu: bộ lọc; tín hiệu mới qua STOMP ở trang 0 và ở trang khác; cập nhật tại chỗ; dự phòng 30 giây.
- REQ-018, 040 và `DRAFT_RULE`:
  - danh sách, chi tiết, kích hoạt;
  - catalog theo vị trí con trỏ;
  - AI soạn từ mô tả mở thẳng bản nháp.
- REQ-016 và `EXPLORE_IDEA`:
  - danh sách, chi tiết, leaderboard sort, heatmap;
  - ngân sách 1–200;
  - 422.
- REQ-019 Coin:
  - bật/tắt có xác nhận và chống bấm đúp;
  - lỗi thì quay lại giá trị cũ;
  - `SYMBOL_NOT_FOUND` hiện dưới ô nhập;
  - sửa phí; resync (OPERATOR);
  - ngăn chi tiết.
- REQ-026 Vận hành: 5 khối, làm mới mỗi 10 giây khi trang hiển thị, huỷ run.

**Output:**
- `docs/superpowers/test-cases/tradebot/90-web-p5.md`;
- điền cột TC trong `99-traceability.md`.
