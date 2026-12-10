# Mockup giao diện Trade Bot Admin

14 màn hình của module `trade-bot` trong `dev-tool-web` (Angular). Số liệu trong mockup là dữ liệu mẫu; chart là hình minh hoạ.

- `png/` – ảnh chụp từng màn hình. **Đọc cái này trước.**
- `html/` – mã nguồn mockup (`*.dc.html`). Dùng để đọc cấu trúc, nhãn và các link giữa màn hình. Các file này cần runtime của canvas (`support.js`) nên mở trực tiếp trong trình duyệt sẽ không chạy.
- Canvas gốc (xem tương tác): https://claude.ai/artifact/BqhzqknsQjwDSvjrgzcCAF — mã nguồn `html/*.dc.html` và `canvas.json` khớp từng byte với bản trên canvas (đối chiếu sha256 ngày 2026-12-04).
- Bản mô tả từng màn hình kèm ảnh: https://claude.ai/artifact/CDbFvUfoSbx2tj65KZLtJ4

Spec chính thức của từng màn hình nằm trong [../README.md](../README.md) (phần B). Khi mockup và spec khác nhau, **spec thắng**.

## Bảng màn hình

| Màn hình | Ảnh | Mã nguồn | Route | Spec | Phase |
|---|---|---|---|---|---|
| Danh sách setup | [png/Main.png](png/Main.png) | [html/Main.dc.html](html/Main.dc.html) | `/trade-bot/setups` | REQ-010, REQ-062 | 4 |
| Chi tiết setup | [png/SetupDetail.png](png/SetupDetail.png) | [html/SetupDetail.dc.html](html/SetupDetail.dc.html) | `/trade-bot/setups/:code` | REQ-011, REQ-024, REQ-030 | 4 |
| Báo cáo lần chạy | [png/RunReport.png](png/RunReport.png) | [html/RunReport.dc.html](html/RunReport.dc.html) | `/trade-bot/runs/:runId` | REQ-012, REQ-020–023, REQ-061–063 | 4 |
| Lệnh + ngăn chart lệnh | [png/TradeDrawer.png](png/TradeDrawer.png) | [html/TradeDrawer.dc.html](html/TradeDrawer.dc.html) | trong Báo cáo lần chạy | REQ-013 | 4 |
| Hộp thảo luận | [png/Discussions.png](png/Discussions.png) | [html/Discussions.dc.html](html/Discussions.dc.html) | `/trade-bot/discussions` | REQ-015, REQ-062 | 4 |
| Xem agent đã làm gì (AI job) | [png/AiJobLog.png](png/AiJobLog.png) | [html/AiJobLog.dc.html](html/AiJobLog.dc.html) | `/trade-bot/ai-jobs/:id` | REQ-063, REQ-064 | 4 |
| Coin và dữ liệu | [png/Instruments.png](png/Instruments.png) | [html/Instruments.dc.html](html/Instruments.dc.html) | `/trade-bot/instruments` | REQ-019 | 5 |
| Chart | [png/Chart.png](png/Chart.png) | [html/Chart.dc.html](html/Chart.dc.html) | `/trade-bot/chart` | REQ-025 | 5 |
| So sánh lần chạy | [png/Compare.png](png/Compare.png) | [html/Compare.dc.html](html/Compare.dc.html) | `/trade-bot/runs/compare?a=&b=` | REQ-014, REQ-065 | 5 |
| Tín hiệu | [png/Signals.png](png/Signals.png) | [html/Signals.dc.html](html/Signals.dc.html) | `/trade-bot/signals` | REQ-017 | 5 |
| Thư viện rule | [png/Rules.png](png/Rules.png) | [html/Rules.dc.html](html/Rules.dc.html) | `/trade-bot/rules` | REQ-018, REQ-040, REQ-065 | 5 |
| Xem rule trên chart | [png/RulePreview.png](png/RulePreview.png) | [html/RulePreview.dc.html](html/RulePreview.dc.html) | `/trade-bot/rules/:code/preview` | REQ-027, API-012 | 5 |
| Phiên thử nghiệm | [png/Experiments.png](png/Experiments.png) | [html/Experiments.dc.html](html/Experiments.dc.html) | `/trade-bot/experiments` | REQ-016, REQ-065 | 5 |
| Vận hành | [png/Operations.png](png/Operations.png) | [html/Operations.dc.html](html/Operations.dc.html) | `/trade-bot/operations` | REQ-026, REQ-064 | 5 |

## Luồng điều hướng chính

Báo cáo lần chạy là trung tâm:

- Danh sách setup → (bấm ô lần chạy) → Báo cáo lần chạy.
- Chi tiết setup → Báo cáo lần chạy, hoặc → Hộp thảo luận.
- Hộp thảo luận → (bấm setup) → Báo cáo lần chạy với luồng đang chọn.
- Báo cáo lần chạy → chip bằng chứng trong review → danh sách lệnh đã lọc kèm chart lệnh.
- Báo cáo lần chạy → Chart, So sánh lần chạy.
- Thư viện rule → Xem rule trên chart → Chart.
- Mọi chip trạng thái AI job và liên kết "Xem agent đã làm gì" → màn hình AI job; Vận hành có bảng AI job gần đây.
- Tín hiệu, Thư viện rule, Phiên thử nghiệm, Coin và dữ liệu, Vận hành mở từ menu trái.

## Thành phần lặp lại

| Thành phần | Xuất hiện ở |
|---|---|
| Chart nến có lớp phủ (vùng S/R, giá vào, SL, TP, MA, điểm thoát) | Lệnh + chart lệnh, Chart, Coin và dữ liệu, Xem rule trên chart |
| Tag kết luận Đạt / Không đạt và tag check trượt | Danh sách setup, Chi tiết setup, Báo cáo lần chạy, So sánh, Phiên thử nghiệm |
| Thẻ chỉ số (nhãn, giá trị, ngưỡng) | Chi tiết setup, Báo cáo lần chạy, Tín hiệu, Coin và dữ liệu |
| Chip bằng chứng bấm được | Báo cáo lần chạy (review và câu trả lời của AI) |
| Luồng thảo luận có trạng thái Chờ AI / AI đã trả lời / Đã chốt | Báo cáo lần chạy, Hộp thảo luận |
| Bộ lọc và bảng dữ liệu | Hầu hết các màn hình |
| Thanh tiến độ | Coin và dữ liệu, Phiên thử nghiệm, Vận hành, AI job |
| Nút AI (nền tím nhạt, dấu ✦) | Danh sách setup, Báo cáo lần chạy, Hộp thảo luận, So sánh, Thư viện rule, Phiên thử nghiệm |
| Chip "● AI đang …" kèm nút Dừng và liên kết "Xem agent đã làm gì" | Báo cáo lần chạy, Hộp thảo luận, Phiên thử nghiệm |

## Lưu ý

- Ảnh png và mã html cùng phiên bản (cập nhật 2026-12-03, gồm các nút gọi AI theo [ADR-001](../../decisions/ADR-001-ai-agent-integration.md)).
- Mỗi màn hình chỉ vẽ một trạng thái mẫu. Trạng thái khác của nút AI (chưa có review, job lỗi, quá giờ, người dùng VIEWER không thấy nút) mô tả trong REQ-060 đến REQ-065.
- Nút **Duyệt** chỉ người có `TRADE_BOT_CONFIG_WRITE` (role `TRADE_BOT_ADMIN`) bấm; AI không duyệt được (màn hình AI job có ví dụ lời gọi duyệt bị chặn).
