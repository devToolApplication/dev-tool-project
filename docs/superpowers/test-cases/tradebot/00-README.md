# Tradebot E2E — Hướng dẫn chạy bộ test

## Tài liệu

| Nhóm | File | Mã TC | Nội dung |
|---|---|---|---|
| 10 | [10-marketdata.md](10-marketdata.md) | `MD` | Coin, đồng bộ và dữ liệu nến |
| 20 | [20-rule-signal.md](20-rule-signal.md) | `RS` | Rule engine, setup và quét tín hiệu |
| 30 | [30-backtest.md](30-backtest.md) | `BT` | Backtest và phiên thử nghiệm |
| 40 | [40-ai-job-backend.md](40-ai-job-backend.md) | `AGT` | AI job, review, thảo luận, chart backend |
| 50 | [50-ai-agent-services.md](50-ai-agent-services.md) | `AI` | `ai-agent-mcrs`, SDK và `tradebot-mcp` |
| 60 | [60-job-service.md](60-job-service.md) | `JOB` | Job `tradebot-tick` và lịch chạy |
| 70 | [70-security.md](70-security.md) | `SEC` | Keycloak, role và quyền |
| 80 | [80-web-p4.md](80-web-p4.md) | `WEB4` | Giao diện Phase 4 |
| 90 | [90-web-p5.md](90-web-p5.md) | `WEB5` | Giao diện Phase 5 |
| 95 | [95-cross-service-flows.md](95-cross-service-flows.md) | `FLOW` | Luồng xuyên service |
| — | [02-test-data.md](02-test-data.md) | — | Token, fixture và lệnh seed/dọn |
| — | [RUN-LOG-TEMPLATE.md](RUN-LOG-TEMPLATE.md) | — | Ghi bằng chứng và kết quả |
| — | [99-traceability.md](99-traceability.md) | — | Đối chiếu spec với TC |

## Thứ tự chạy

1. Đọc [01-local-environment.md](01-local-environment.md), khởi động dependency và kiểm tra token.
2. Chạy `70-security.md`, `10-marketdata.md` và `60-job-service.md` sau khi T0 sẵn sàng.
3. Chạy `20-rule-signal.md` sau nhóm 10; tiếp đó `30-backtest.md` sau nhóm 20.
4. Chạy `50-ai-agent-services.md` sau nhóm 70; chạy `40-ai-job-backend.md` sau nhóm 30 và 50.
5. Chạy `80-web-p4.md`, rồi `90-web-p5.md`.
6. Chạy `95-cross-service-flows.md` cuối cùng; cập nhật các cột TC còn trống trong `99-traceability.md`.

Prompt T0 chưa thể bật toàn bộ stack: thư mục source `services/mcp-platform/tradebotmcp` chưa có trong checkout. Các luồng cần `tradebot-mcp` phải ghi `BLOCKED` cho tới khi service được triển khai. Xem chi tiết trong runbook.

## Trạng thái kết quả

- `PASS`: bước và mọi kết quả mong đợi đã được quan sát; có bằng chứng trong run log.
- `FAIL`: kết quả quan sát khác mong đợi; ghi request/response hoặc ảnh/log và mã lỗi.
- `BLOCKED`: không thể chạy hoặc kết luận do dependency, dữ liệu, quyền hay contract chưa sẵn sàng; nêu điều kiện chặn.
- `SKIPPED`: chủ động không chạy case. `SKIPPED` không bao giờ tính là `PASS` và không được dùng thay `BLOCKED`.

## Ưu tiên

- `P0`: luồng chính, quyền truy cập, hoặc nguy cơ mất/sai dữ liệu khiến chức năng cốt lõi không dùng được.
- `P1`: lỗi biên, tích hợp, hồi quy hoặc độ bền có tác động đáng kể nhưng không làm hỏng mọi luồng chính.
- `P2`: khả năng ít gặp, tối ưu, hoặc mục được spec đánh dấu đề xuất.

## Loại test

`Pos` luồng đúng; `Neg` dữ liệu/lỗi không hợp lệ; `Bnd` biên; `Sec` quyền và bảo mật; `Int` tích hợp; `Reg` hồi quy; `UI` giao diện; `A11y` accessibility; `Perf` hiệu năng.

Mỗi case phải ghi `Loại chạy: local` hoặc `Loại chạy: repo` theo `00-common.md`. Khi chạy, lưu kết quả và bằng chứng vào bản sao `RUN-LOG-TEMPLATE.md`; không sửa template gốc.
