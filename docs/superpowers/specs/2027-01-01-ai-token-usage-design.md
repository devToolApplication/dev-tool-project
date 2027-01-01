# Hiển thị token của từng bước AI

Người dùng duyệt mockup ngày 2027-01-01: `assets/2027-01-01-ai-token-usage-{desktop,mobile}.png`.

## Mục tiêu
Ở màn "Chi tiết lượt chạy" thấy được mỗi bước AI và cả lượt đã dùng bao nhiêu token.

## Ngoài phạm vi
Quy ra tiền; thống kê theo ngày/truyện; bù số cho lượt đã chạy trước khi triển khai; sửa `ai-agent-sdk-service` (đã trả `usage`).

## Dữ liệu
- Nguồn: `GET /v1/ai/tasks/runs/{id}` của SDK, `result.execution.usage = {inputTokens, outputTokens, cachedInputTokens}`.
- `ai-agent-mcrs` lưu `usage` vào agent task khi lượt COMPLETED hoặc FAILED (kể cả output sai schema). Thiếu hoặc không phải số thì coi là không có; không bao giờ thay bằng 0.
- `cachedInputTokens` là một phần của input. Tổng = input + output.

## API (chỉ thêm trường)
- `WorkflowTaskResponse.usage`: `{inputTokens, outputTokens, cachedInputTokens} | null`.
- Mỗi bước trong timeline thêm `aiCalls: [{taskId, attempt, model, status, usage}]`: mỗi `taskId` xuất hiện trong notes của bước đúng một lần, theo thứ tự notes. Bước không gọi AI: mảng rỗng. Task đã hết hạn lưu (retention): vẫn liệt kê `taskId`; `status` lấy từ outcome trong notes, `usage` là null.
- Quyền: giữ nguyên quyền của hai endpoint hiện có.

## Giao diện (`dev-tool-web`, dùng shared component, có i18n)
- Đầu lượt chạy: tổng token; dòng phụ vào · ra · cache; số lượt gọi AI.
- Mỗi bước: cột Token (tổng; vào · ra). Không gọi AI: "không dùng AI". Có gọi nhưng chưa/không có số: "—". Đang chạy: "đang chạy…".
- Mở bước: bảng từng lượt (lần, model, vào, cache, ra, tổng).
- Ngăn "Kết quả AI": bốn ô vào, cache, ra, tổng; không có số thì "—".
- Tổng cộng mọi lượt có số, gồm lượt lỗi và lượt thử lại. Số định dạng theo locale.
- Điện thoại (375px): không cuộn ngang; token hiện bên phải tên bước.

## Tiêu chí nghiệm thu
- AC-01 Lượt COMPLETED và FAILED có usage thì lưu và đọc lại đúng ba số.
- AC-02 SDK không trả usage (hoặc sai kiểu) thì `usage` null, lượt vẫn xử lý như cũ.
- AC-03 API task và timeline trả đúng hợp đồng trên; quyền không đổi.
- AC-04 Màn lượt chạy hiện tổng, từng bước, từng lượt đúng số, đúng các trạng thái rỗng.
- AC-05 Ngăn kết quả AI hiện bốn số.
- AC-06 375px không tràn ngang.
