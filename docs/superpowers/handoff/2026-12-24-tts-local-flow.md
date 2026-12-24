# Bàn giao: chuyển chương đã dịch thành audio

Phiên trước: `session_01KdZZysyYpGe5XNJzgDA7hm` (cần chi tiết thì đọc bằng `list_events`).

## Đang ở đâu
- Thiết kế đã duyệt: `../specs/2026-12-24-chapter-audio-design.md`.
- Kế hoạch đã viết, **chờ người dùng duyệt** để code: `../plans/2026-12-24-audio-0-overview.md` và `-1` đến `-4`.
- Test case E2E: `../plans/2026-12-24-audio-e2e-test-cases.md`. Người dùng chưa trả lời ba điểm hở ghi ở cuối file
  (đề xuất thêm nút huỷ trên web).
- Chưa có code cho luồng mới.

## Đã có
- `tools/tts-worker` (nhánh `claude/peaceful-noether-b7rct4`): 14 unit test qua, đã chạy thật với VieNeu qua HTTPS
  trên localhost. Đã đọc thử trọn một chương trên CPU (515 giây cho 14 phút audio, giọng Quỳnh Anh).
- Environment `dev-tool-web`: biến `NINE_ROUTER_API_KEY`, `NINE_ROUTER_DOMAIN`; setup script cài Codex CLI 0.153.4
  qua 9router và khai MCP `codex` (chưa thử với khoá thật, chưa kiểm MCP tự nhận ở phiên mới). Không in giá trị khoá.

## Việc đầu tiên ở phiên mới
1. `codex exec --skip-git-repo-check "Trả lời một từ: ok"`; xem có tool MCP `codex` không.
2. Hỏi người dùng duyệt kế hoạch nếu chưa duyệt.

## Yêu cầu còn treo
- "Chạy full service trên máy này test thử 1 luồng dịch + convert" — chạy ổn trên máy phiên rồi mới lên máy thuê.
  Bước dịch cần 9router. MongoDB trong cụm (`db/mongodb-0`, database `novel_translate`) chỉ đọc; chạy thử bằng
  MongoDB tạm (Docker daemon không chạy).

## Lưu ý
- Vast: không còn máy nào đang thuê lúc kiểm gần nhất. Thuê, merge, deploy: hỏi trước.
- Chương thử `11400927.html` bị lặp hai lần cả bản gốc lẫn bản dịch; chưa sửa.

## Việc khác chưa xong
- Phần "Máy thuê" (`feature/20261224_vast_machines` ở `tool-mcrs`, `dev-tool-web`) chưa merge; trạng thái "Đang tắt" chưa quyết.
- Danh sách máy có thể thuê, lịch sử thuê, nút Thuê: để sau.
- `file-mcrs` bản Node chưa deploy (thiếu secret, Role Jenkins, `MONGODB_DB`, client Keycloak).
