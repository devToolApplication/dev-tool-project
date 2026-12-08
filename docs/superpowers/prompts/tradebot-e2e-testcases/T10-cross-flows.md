# T10 — Luồng đầu-cuối nhiều service và chốt bộ test (file `95-cross-service-flows.md`, tiền tố FLOW)

Đọc và tuân thủ `docs/superpowers/prompts/tradebot-e2e-testcases/00-common.md`. Điều kiện: T0–T9 đã xong.

**Đọc:**
- `docs/superpowers/specs/tradebot/README.md` mục 2–3
- `docs/superpowers/specs/tradebot/dev-tool-web/README.md` mục "Tiêu chí nghiệm thu"
- mọi file `docs/superpowers/test-cases/tradebot/*.md` đã có

**Phạm vi (chạy thật, không dùng mock cho các service của tradebot):**
1. Thêm coin → backfill → websocket → job-service tick → sync và scan chạy đúng lịch.
2. Từ giao diện:
   1. tạo rule và setup nháp;
   2. xem trước trên chart;
   3. tạo experiment và chạy walk-forward;
   4. xem báo cáo;
   5. bấm AI review: agent thật đi qua tradebot-mcp; nhật ký có từng lời gọi;
   6. bấm vào bằng chứng để mở lệnh trên chart;
   7. comment, rồi Gửi cho AI; câu trả lời có phần ủng hộ / không ủng hộ;
   8. chốt luồng thành ghi chú;
   9. duyệt setup;
   10. tín hiệu thật xuất hiện realtime.
3. Dừng AI job giữa chừng:
   - task bên sdk-service thành `CANCELLED`;
   - process con bị giết;
   - job thành `STOPPED`;
   - run QUEUED của job bị huỷ;
   - callback đến muộn chỉ lưu `lateResult`.
4. Agent cố duyệt setup → 403 `AI_JOB_FORBIDDEN_ENDPOINT`, thể hiện trên nhật ký AI job ở giao diện.
5. Hỏng dịch vụ phụ thuộc:
   - tắt ai-agent-mcrs khi tạo job;
   - tắt tradebot-mcp khi agent đang chạy;
   - tắt Mongo 30 giây;
   - Binance trả 429.
   Hệ thống báo lỗi đúng và tự hồi phục sau khi dịch vụ chạy lại.
6. Khởi động lại trade-bot-mcrs khi đang có run RUNNING và AI job RUNNING: trạng thái sau khi khởi động lại phải theo đúng spec.

Mỗi case FLOW ghi rõ:
- thứ tự bật service;
- dữ liệu cần có;
- điểm kiểm ở từng service: API, Mongo, log, giao diện.

**Chốt bộ test:**
- Rà `99-traceability.md`: mọi dòng phải có TC, nếu không thì ghi "cố ý không test E2E: <lý do + nơi đã kiểm>".
- Gom mọi "Câu hỏi mở" của các file vào cuối `00-README.md`.
- Kiểm không trùng mã TC giữa các file.

**Output:**
- `docs/superpowers/test-cases/tradebot/95-cross-service-flows.md`;
- `99-traceability.md` hoàn chỉnh;
- `00-README.md` đã cập nhật.
