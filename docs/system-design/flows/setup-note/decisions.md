# Quyết định: Ghi chú setup

Chỉ thêm vào cuối. Quyết định bị thay thì đổi trạng thái thành `thay bởi D-NOTE-nnn`, không xóa.

## D-NOTE-001: API xóa ghi chú trả envelope thay cho 204

- Ngày: 2026-12-25
- Trạng thái: hiệu lực
- Bối cảnh: `SetupNoteController.delete` trả `204` không body, trái rule BE mục 9 (controller trả `ApiResponse<T>` của core). Rà soát 2026-12-11 mục 2.3 đã ghi nhận.
- Quyết định: trả `ApiResponse<Void>` với HTTP 200.
- Lý do (và phương án đã loại): đúng rule và cùng kiểu với `RunController.cancel`. Giữ 204 bị loại.
- Người chốt: người dùng

## D-NOTE-002: Phạm vi và cách làm của thay đổi 20261225-setup-note-delete-envelope

- Ngày: 2026-12-25
- Trạng thái: hiệu lực
- Bối cảnh: câu hỏi Q1–Q4 của báo cáo bước 1.
- Quyết định: code trên nhánh `feature/20261225_setup_note_delete_envelope` của `trade-bot-mcrs`, tách từ `origin/master`; sửa test case AGT-091/092, giữ nguyên plan P3; sửa tay đúng một mục trong bản chụp OpenAPI của web; E2E API thật chạy local, chấp nhận dữ liệu thảo luận `e2e-` còn lại.
- Lý do (và phương án đã loại): theo đề xuất của bước 1; không chọn bỏ E2E.
- Người chốt: AI đề xuất, người dùng đồng ý
