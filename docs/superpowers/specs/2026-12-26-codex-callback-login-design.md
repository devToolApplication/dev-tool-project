# Đăng nhập Codex bằng link callback và lưu vào Kho tài khoản

Ngày: 2026-12-26. Bổ sung cho `2026-12-26-provider-account-pool-design.md`.

## Mục đích

1. Đăng nhập được tài khoản Codex khi ChatGPT chưa bật đăng nhập bằng mã thiết bị.
2. Mỗi tài khoản Codex trỏ tới một mục trong **Kho tài khoản** (`tool-mcrs`), để lúc đăng nhập lại biết dùng email, mật khẩu và mã 2FA nào.

Ngoài phạm vi: tự viết OAuth; service tự đọc hay dùng mật khẩu trong kho; tự điền mật khẩu vào trang OpenAI; sửa `tool-mcrs`.

Không được xảy ra: mật khẩu hoặc khoá 2FA đi qua `ai-agent-sdk-service`; service gọi tới địa chỉ do người dùng dán vào; đăng nhập thành công bị mất chỉ vì ghi kho lỗi.

## Cách đã cân nhắc

| Việc | Cách | Đánh đổi | Chọn |
|---|---|---|---|
| Callback | Đăng nhập `chatgpt` có sẵn của Codex app-server | Người dùng phải dán link | **Chọn** |
| Callback | Tự viết OAuth PKCE như 9router | Tự giữ client id và tự đổi token | |
| Callback | Trình duyệt trả thẳng về server | Không được: redirect cố định `127.0.0.1:1455` | |
| Ghi kho | Portal gọi `tool-mcrs` bằng quyền của người dùng | Người dùng cần `TOOL_ADMIN` | **Chọn** |
| Ghi kho | Service AI gọi `tool-mcrs` | Phải mở API giữa service cho kho, mật khẩu đi qua service AI | |
| Mật khẩu | Nhập trong hộp đăng nhập | Gõ một lần | **Người dùng chọn** |
| Mật khẩu | Cho mục không mật khẩu | Phải sửa `tool-mcrs` | |

## Luồng trên portal

Hộp **Đăng nhập** (dùng cả cho đăng nhập lại):

1. Nhập tên, số việc song song, chọn cách đăng nhập: **Dán link callback** (mặc định) hoặc **Mã thiết bị**.
2. Callback: bấm mở link, đăng nhập ChatGPT. Trình duyệt nhảy sang `http://127.0.0.1:1455/auth/callback?...` và báo không mở được trang; hộp thoại nói trước rằng đây là bình thường. Copy cả thanh địa chỉ, dán vào ô, bấm **Hoàn tất**.
3. Đăng nhập xong, portal tìm trong kho mục có trang `chatgpt.com` và tên đăng nhập bằng email của tài khoản (không phân biệt hoa thường).
   - Có: liên kết luôn, báo "Đã liên kết mục có sẵn".
   - Chưa có: cùng hộp thoại hiện email (chỉ đọc), ô mật khẩu, ô khoá 2FA (không bắt buộc), nút **Lưu vào kho** và **Bỏ qua**.
4. Mục mới: `site = chatgpt.com`, `username = email`, `title = tên tài khoản`, kèm mật khẩu và khoá 2FA.

Hỏi mật khẩu **sau** khi đăng nhập (quyết định của người viết): lúc đó mới biết email, tài khoản đã có trong kho thì không phải gõ, và mật khẩu không nằm trên màn hình trong lúc chờ.

Danh sách tài khoản: tài khoản đã liên kết có nút **Mở trong kho** (mở chi tiết mục đó ở mục Tool).

### Khi ghi kho lỗi

Đăng nhập vẫn giữ nguyên. Hộp thoại báo lý do và cho thử lại.

| Lỗi | Xử lý |
|---|---|
| Thiếu `TOOL_ADMIN` (403) | Báo cần quyền; cho đóng |
| Trùng (409) | Tìm lại rồi liên kết |
| Khoá 2FA sai (400 `TOOL_11`) | Báo ở ô 2FA |
| Kho không chạy | Báo và cho thử lại |

## Service

- `POST /v1/admin/provider-accounts/logins` nhận thêm `method`: `CALLBACK` hoặc `DEVICE`; không gửi thì `DEVICE` như cũ.
- Trạng thái lượt đăng nhập thêm `method`, `authUrl` (callback), và `accountEmail` khi xong (lấy từ claim `email` của id token).
- `POST .../logins/:loginId/callback` `{ callbackSecretUrl }` (tên có `secret` để log che): chỉ lấy `code`, `state`, `error`, `error_description` rồi gọi `http://127.0.0.1:<cổng lấy từ redirect_uri của authUrl>/auth/callback`. Không bao giờ gọi địa chỉ được dán. Không ghi link được dán vào log.
- Mỗi lúc một lượt callback đang chờ: Codex tự huỷ lượt cũ khi mở lượt mới (đã chạy thử với 0.180.0). Lượt cũ chuyển `FAILED` với thông báo "đã bị thay bằng lượt mới".
- Link sai hoặc khác lượt: báo lỗi, lượt vẫn chờ để dán lại.
- Hết hạn 15 phút như hiện nay.
- Tài khoản thêm `credentialId` (tuỳ chọn, không cần migration); `PATCH /:id` nhận `credentialId` (UUID hoặc `null`); response trả về.

## Giới hạn đã biết

- Hai tài khoản đã chép từ 9router chỉ được liên kết khi đăng nhập lại.
- Đăng nhập ChatGPT bằng Google thì không có mật khẩu riêng: bấm **Bỏ qua**.
- Xoá mục trong kho không tự gỡ liên kết; **Mở trong kho** sẽ báo không tìm thấy.

## Kiểm thử

- Service: tách `code/state` từ link (kể cả link lạ, thiếu tham số), không gọi ra ngoài loopback, thay lượt cũ, email từ id token, `credentialId` qua PATCH.
- Portal: chọn cách đăng nhập, dán link, tìm thấy mục có sẵn, tạo mục mới, từng lỗi ghi kho.
- **Chưa kiểm được trước khi triển khai:** đổi mã lấy token bằng tài khoản thật, và Codex còn chờ tiếp sau một link sai hay không. Cần thử khi cài.

## Để người cài quyết định

Tên class, cách `Mở trong kho` mở đúng mục, chữ i18n cụ thể.
