# T8 — Web đợt 1 (file `80-web-p4.md`, tiền tố WEB4)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0 và T6 đã xong (dữ liệu backend dùng chung).

**Đọc:**
- `docs/superpowers/specs/tradebot/dev-tool-web/README.md` (toàn bộ Phần B)
- `docs/superpowers/specs/tradebot/dev-tool-web/mockups/README.md` và ảnh `Main`, `SetupDetail`, `RunReport`, `TradeDrawer`, `Discussions`, `AiJobLog` trong `mockups/png/`
- `docs/superpowers/plans/2026-12-04-tradebot-web-p4.md`
- `web/dev-tool-web/playwright.config.ts`, `e2e/fixtures/*` (để biết cách giả role và mock)

**Phạm vi:** mỗi màn hình có case cho:
- trạng thái đầy đủ dữ liệu, rỗng, đang tải, lỗi (toast hiện `errorMessage` của backend);
- deep link qua query string;
- quyền 3 vai;
- desktop 1440 / 1280 / 1024 và mobile 375×812;
- bàn phím (Tab, Enter, Esc, ← →);
- so với mockup png (bố cục, nhãn i18n vi; khi mockup khác spec thì spec thắng).

Các màn hình và luồng cần phủ:
- NFR-001: không còn route, menu, i18n, file nào của `quant-backtest`.
- REQ-001: menu đủ 9 mục, ẩn theo quyền; vào `/trade-bot/operations` bằng VIEWER → `/403`.
- REQ-010 Danh sách setup:
  - bộ lọc, phân trang server;
  - bấm dòng hoặc bấm ô lần chạy;
  - nút "AI trả lời các luồng chờ (N)";
  - trạng thái rỗng.
- REQ-011, 024, 030, 040 Chi tiết setup:
  - đủ 5 tab;
  - trình sửa JSON (lỗi cú pháp, lỗi nghiệp vụ gạch chân và hiện trong summary, debounce 800 ms, lưu tạo phiên bản mới, hỏi khi rời trang lúc chưa lưu);
  - dialog duyệt (lọc run, lý do bắt buộc, lỗi rào chắn theo từng điều kiện);
  - tắt setup;
  - quyền sửa ghi chú.
- REQ-012 Báo cáo lần chạy:
  - header, polling 5 giây khi run đang chạy (dừng khi tab trình duyệt bị ẩn);
  - FAILED;
  - tab tải lười;
  - hai cột / drawer;
  - các tab Chỉ số, Theo coin, Phân tích lệnh thua.
- REQ-013 Lệnh và ngăn chart:
  - bộ lọc trên URL;
  - khoảng 100/30 nến;
  - đổi khung giữ tâm;
  - Trước/Sau bằng phím, sang trang khi tới biên.
- REQ-021, 022: review và mỗi loại bằng chứng điều hướng đúng; bằng chứng hỏng bị vô hiệu.
- REQ-020, 023, 015, 062: thảo luận đủ hành động, Hộp thảo luận, Gửi cho AI, `ALL_AWAITING`.
- REQ-060, 061, 063:
  - nút AI, chip 6 trạng thái, Dừng;
  - 409 hiện chip của job có sẵn;
  - STOMP mất kết nối → polling dự phòng.
- REQ-064: danh sách và chi tiết AI job, timeline realtime, lời gọi bị từ chối tô đỏ.
- PERF-005: danh sách 100 setup hiển thị dưới 1 giây; mở drawer dưới 500 ms khi nến đã cache.
- Đánh dấu rõ case nào chạy với mock (`tradeBotMock` + fixture), case nào chạy với backend thật.

**Output:**
- `docs/superpowers/test-cases/tradebot/80-web-p4.md`;
- điền cột TC trong `99-traceability.md`.
