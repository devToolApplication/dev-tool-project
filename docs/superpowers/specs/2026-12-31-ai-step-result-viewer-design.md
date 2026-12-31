# Xem kết quả AI của từng bước trong luồng

Ngày: 31/12/2026 · Trạng thái: chờ duyệt

## Mục đích

Người vận hành mở một bước AI trên dòng thời gian và thấy AI đã nhận gì, trả gì, để soát khi kết quả lạ.
Bước AI thêm sau này xem được mà không phải viết thêm code.

**Không làm:** xem các lần gọi SDK không qua luồng; sửa hay chạy lại từ ngăn xem; giữ kết quả quá hạn lưu task
hiện tại (khoảng 30 ngày).

## Cách làm đã cân nhắc

| Cách | Được | Mất | |
|---|---|---|---|
| 1. Lấy từ task AI của `ai-agent-mcrs` | dữ liệu và quyền có sẵn, mọi luồng dùng được | chỉ thấy lượt chạy qua luồng | **đã chọn** |
| 2. Lấy từ `ai-agent-sdk-service` | thấy mọi lần gọi AI | phải làm quyền xem mới cho dữ liệu của mọi service | bỏ |

## Màn hình

Mockup: `mockups/ai-result-button.png`, `ai-result-drawer.png`, `ai-result-cases.png` (dữ liệu giả).

- Khối chi tiết của một bước có nút **Xem kết quả** khi bước đó có `taskId`.
- Ngăn bên phải (`app-drawer`): tên bước, lần chạy, trạng thái, lý do lỗi, nhà cung cấp, model, giờ, thời lượng.
- Tab **AI trả về**, **Đã gửi** (prompt nguyên văn, có nút sao chép), **JSON gốc**.
- Đang chạy: hiện "AI đang chạy, chưa có kết quả". Task hết hạn lưu: hiện "Kết quả đã quá hạn lưu".
- Chiếm toàn màn hình trên điện thoại. Chữ qua i18n (vi, en).

## Hiển thị kết quả

- **Chung (mặc định):** giá trị đơn thành bảng Trường / Giá trị; mảng object thành bảng, cột là tên trường;
  lồng sâu hơn thì hiện JSON. Không biết gì về loại bước.
- **Riêng theo khối (tuỳ chọn):** `translate`, `fix` ghép câu gốc với câu AI trả; `meaning`, `style`, `qa` hiện
  đạt/chưa đạt và lỗi theo mức độ, kèm câu dịch. Câu gốc và câu dịch đọc từ prompt đã gửi; không tách được
  thì bỏ phần ghép, không báo lỗi.

## API

`GET /v1/admin/workflow-runs/{runId}/tasks/{taskId}` ở `ai-agent-mcrs`, quyền đọc như API dòng thời gian.

Trả: `taskId, status, errorCode, errorMessage, provider, model, createdAt, startedAt, finishedAt, prompt,
outputSchema, result, rawText`.

- Chỉ trả task do luồng tạo và thuộc đúng `runId`; còn lại trả 404. Tránh đọc prompt của service khác.
- Có test 401, 403, 200, 404.

## Giữ câu trả lời sai định dạng

Hiện task hỏng không lưu câu trả lời. Thêm trường `rawText` cho task: khi lượt hỏng hoặc kết quả không khớp mẫu,
lưu câu trả lời cuối của AI mà SDK trả về, cắt ở 200.000 ký tự. Lượt cũ không có thì tab hiện "Không lưu được
câu trả lời". Việc SDK có trả câu trả lời cuối qua API xem lượt chạy hay không phải kiểm tra khi lập kế hoạch;
nếu không thì thêm ở SDK.

## Phạm vi sửa

- `ai-agent-mcrs`: API mới, `rawText`, test.
- `dev-tool-web`: nút, ngăn xem, hai kiểu hiển thị riêng, i18n, test.
- `ai-agent-sdk-service`: chỉ khi thiếu câu trả lời cuối trong API.
