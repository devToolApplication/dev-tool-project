# Job chờ model: chuyển lịch quét sang job-service

Trạng thái: đã duyệt ngày 2026-12-30.

## Mục đích
Lịch quét luồng đang chờ model nằm ở `job-service` để bật tắt và xem lịch sử chạy được, thay cho đồng hồ ẩn trong SDK.

## Thiết kế
1. `job-service` (không sửa code): một job chạy mỗi phút gọi `POST /ai-agent-mcrs/v1/internal/workflow-runs/wake-available`.
2. `ai-agent-mcrs`: API đó lấy danh sách model đang được chờ, hỏi SDK model nào dùng được, rồi gửi event cho các luồng tương ứng.
3. `ai-agent-sdk-service`: thêm `POST /v1/ai/tasks/models/availability` (làm mới quota đang nghỉ rồi trả lời), bỏ đồng hồ quét.
4. Keycloak: tài khoản dịch vụ của `job-service` được gọi mcrs bằng role riêng `AI_AGENT_WAKE`, chỉ mở đúng API này.

## Giữ nguyên
- Chống lặp: luồng vừa đánh thức mà treo lại trong 10 phút thì nghỉ 30 phút.
- SDK lỗi: lượt đó không đánh thức gì, phút sau thử lại.
- Kiểm tra theo nhà cung cấp (codex, claude, agy), chưa theo từng model.

## Cách đã cân nhắc
Quota chỉ có ở SDK, nên mcrs phải hỏi SDK. Phương án để mcrs tự giữ quota bị loại vì tạo hai nguồn sự thật.
