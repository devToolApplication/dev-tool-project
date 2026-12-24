# Bước 6: Test — Ghi chú setup

- Agent: flow-tester (báo cáo do phiên chính ghi, agent không tự ghi)
- Công cụ / model: codex / gpt-6-luna (medium)
- Thay đổi: 20261225-setup-note-delete-envelope
- Vòng: 1
- Ngày: 2026-12-25
- **Kết quả: BLOCKED**
- Bước tiếp theo: chờ người dùng chọn cách chạy lại

## Tóm tắt

Agent đọc tài liệu rồi dừng: chưa viết code test, chưa chạy Maven. TC-NOTE-001..010 đều `planned`.

## Đã kiểm ở các bước trước

`mvnw compile` exit 0; review dev không có lỗi chặn. Chưa test nào được chạy.

## Còn chặn

- Chưa có code test cho case nào. `SetupNoteControllerTest` còn assert 204 nên sẽ fail.
- E2E: thiếu `web/dev-tool-web/.env`, service và web chưa bật.

## Phiên chính trước khi commit

Sửa test cũ trong `SetupNoteControllerTest` (TC-NOTE-002) và chạy `./mvnw -B -Dtest=SetupNoteControllerTest,SetupNoteCommandServiceTest test`: 6 test, 0 fail. Chỉ TC-NOTE-002 được đánh `pass`; chín case còn lại vẫn `planned`, bước 6 chưa hoàn tất.
