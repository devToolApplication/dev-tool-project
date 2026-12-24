# Bàn giao: chạy thử luồng dịch → audio trên máy phiên (chưa lên Vast)

## Yêu cầu của người dùng
"chạy full service trên máy này test thử 1 luồng dịch + convert" — chạy ổn trên máy này rồi mới đẩy lên máy thuê.

## Đã có
- `tools/tts-worker` (nhánh `claude/peaceful-noether-b7rct4`): 14 unit test qua. **Chưa chạy trọn vẹn với VieNeu**:
  lần thử bị hết giờ chờ vì máy đang tranh CPU. Cần chạy `start.sh`, gửi một job ngắn, tải MP3.
- VieNeu 3.9.1 chạy CPU được (4 giây audio ≈ 2,6 giây trên 4 nhân, lúc máy rảnh). Giọng đã dùng: Quỳnh Anh.
- Environment `dev-tool-web` đã có `NINE_ROUTER_API_KEY`, `NINE_ROUTER_DOMAIN` (chỉ phiên mở sau mới thấy). Không in giá trị.
- MongoDB trong cụm: pod `db/mongodb-0`, database `novel_translate` (`chapters`, `translations`, `chapterApprovals`).
  Chỉ đọc.
- Vast: không còn máy nào đang thuê (đã kiểm).

## Việc còn lại
1. Chạy `novel-translate-service` (`SECURITY_DEV_BYPASS=true`, MongoDB cục bộ, ví dụ mongodb-memory-server) và
   `ai-agent-sdk-service` (codex, `translate-model` qua 9router) trên máy này; Docker daemon không chạy.
2. Nạp một chương, chạy job dịch, lấy bản dịch, gửi `tts-worker`, lấy MP3.
3. Báo kết quả; chỉ thuê máy Vast khi người dùng bảo.

## Lưu ý dữ liệu
Chương đã duyệt đang dùng thử bị **lặp hai lần** cả bản gốc lẫn bản dịch (246 đoạn, đoạn 124 chép lại từ đầu).
Lỗi từ khâu nhập truyện; chưa sửa.

## Chưa quyết
- Merge/build phần "Máy thuê" (`feature/20261224_vast_machines` ở `tool-mcrs`, `dev-tool-web`), trạng thái "Đang tắt".
- Nút Thuê và lịch sử thuê: đang brainstorm, chưa chọn template Vast hay danh sách cài sẵn.
- `file-mcrs` chưa deploy (thiếu secret, Role Jenkins, `MONGODB_DB`, client Keycloak).
