# Provider agy (Antigravity) trong kho tài khoản

Trạng thái: đã duyệt. Ngày: 2026-12-27.

## Mục đích

Cho agent chạy bằng model Gemini qua tài khoản Google (Antigravity) của chủ dự án, dùng chung kho tài khoản với Codex và Claude. Agent chọn bằng `provider = agy`.

## Mục tiêu

- Thêm tài khoản agy trên portal bằng link đăng nhập và mã.
- Service chạy task bằng agy, nối tiếp được hội thoại, đổi tài khoản khi hết hạn mức.
- Cột quota hiện số ngay sau khi đăng nhập và cập nhật định kỳ.

## Không làm

- Không tự chuyển từ Codex hay Claude sang agy.
- Không đổi agent nào sang agy mặc định.
- Không dùng Gemini API key.

## Coi là hỏng nếu

- Token hoặc mã đăng nhập xuất hiện trong log, response hoặc argv.
- Đổi tài khoản làm lại việc đã làm.
- Codex hoặc Claude đổi hành vi.

## Cách làm đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| **A. agy CLI + tài khoản Google (chọn)** | Dùng được quota gói Pro | Rủi ro khoá tài khoản; thêm CLI, có thể phải đổi image |
| B. Gemini API key | Đường chính thức | Không dùng được gói Pro |
| C. Không làm | Không rủi ro | Không có Gemini |

## Đã thử (agy 1.6.4, tài khoản gói Starter)

- `agy login --no-browser` in link, nhận mã qua stdin, không cần terminal.
- `HOME` riêng cho mỗi lượt chạy được. Token là file JSON `.gemini/antigravity-cli/antigravity-oauth-token-unified`: `token.{access_token,refresh_token,expiry}`, `id_token_email`, `tier_display_name`.
- `agy -p … --output-format json` trả `conversation_id`, `status`, `response`, `usage`, `denied_actions`; `--json-schema` trả `structured_output`.
- `AGENTS.md` trong thư mục làm việc được đọc.
- MCP khai ở `.gemini/config/mcp_config.json`; chạy không terminal thì tool bị từ chối trừ khi có luật `permissions.allow` `mcp(<server>/*)`.
- `--conversation <id>` nối tiếp được, kể cả từ `HOME` khác chỉ symlink `conversations/` và `brain/` (cùng một tài khoản).
- `agy usage --output-format json` trả nhóm model, `remaining_fraction`, `reset_time`, `window`.

## Chưa kiểm, task đầu của plan phải làm

1. Agent có đọc được file token trong `HOME` của lượt không, và luật `deny` nào chặn được. **Không chặn được thì dừng, bàn lại.**
2. Shell và ghi file có bị từ chối mặc định không.
3. Gửi prompt qua stdin (`--input-format stream-json`) thay vì argv.
4. Binary chạy trên Alpine không; không thì đổi sang `node:24-slim`.
5. Tải đúng một phiên bản, có checksum, tắt tự cập nhật.
6. Nối tiếp giữa hai tài khoản khác nhau; không được thì hết quota giữa chừng trả lỗi, không chạy lại từ đầu.
7. Câu lỗi khi hết quota và khi token bị thu hồi; cửa sổ quota của gói Pro.
8. agy tự làm mới access token và ghi lại file không.

## Thiết kế

**Đăng nhập.** `POST /logins` thêm `provider = AGY`, `method = CODE`, nộp mã qua `/logins/:loginId/code` như Claude. Chạy CLI trong thư mục tạm, đọc file token, mã hoá, lưu (`kind = AGY_LOGIN`, giữ nguyên nội dung file), xoá thư mục. Khoá trùng là `id_token_email`. Bước lưu kho dùng site `google.com`.

**Thư mục mỗi lượt.** `HOME` = `_runs/<id>`: ghi file token, `mcp_config.json` sinh từ MCP của agent, `conversations/` và `brain/` symlink tới `_providers/agy/<agent>/` trên PVC. Xoá sau lượt.

**Hướng dẫn agent.** Dùng `AGENTS.md` sẵn có của agent đặt vào thư mục làm việc của lượt; skill đi theo sau nếu cần.

**Chạy.** Runtime mới `integrations/agy`, cùng giao diện `AgentRuntime`; huỷ và timeout giết cả cây tiến trình. `PooledAgentRuntime` dùng lại cho chọn, khoá hội thoại và đổi tài khoản. Không có tài khoản thì trả `ACCOUNT_UNAVAILABLE` (không có đường 9router).

**Token.** Sau mỗi lượt, file token đổi thì mã hoá và lưu lại, có khoá theo tài khoản. agy báo lỗi đăng nhập thì `NEEDS_LOGIN`.

**Quota.** Chạy `agy usage` khi đăng nhập xong, sau mỗi lượt và mỗi 10 phút như Codex. `usedPercent = (1 - remaining_fraction) * 100`.

**Portal.** Thêm lựa chọn `agy` ở hộp đăng nhập; ô tổng agy hiện `sẵn sàng/tổng` thay "Chưa hỗ trợ". Không có API key cho agy.

**Model.** Danh sách model agy đưa vào catalog cấu hình được; mặc định một model Gemini Hydrogen mức thấp.

## Kiểm thử

Unit và adapter với CLI giả (đăng nhập, chạy, quota, huỷ, timeout, token đổi); API 401/403/2xx; test không lộ token; test cũ qua. Bản thật: đăng nhập, chạy một task có MCP, nối tiếp, xem quota và log.

## Quyền của agent

Người dùng quyết ngày 2026-12-27: agy chạy full quyền, không chặn gì (ngang Codex `danger-full-access`). Hệ quả: nội dung độc trong dữ liệu task có thể khiến agent chạy lệnh và đọc token, biến môi trường trong pod. Mục "Chưa kiểm" 1–2 không còn là cổng.

## Rủi ro

- Google đã khoá một tài khoản Antigravity của chủ dự án, không rõ nguyên nhân. Chạy tự động trên server và xoay tài khoản có thể bị khoá tiếp, có thể không lấy lại được. Chưa đọc điều khoản.
- Gói Starter chỉ có quota tuần, nhỏ.
- CLI cập nhật nhanh, tên trường và cờ có thể đổi.
- Lùi phiên bản service phải xoá tài khoản agy trước.

## Để người làm tự quyết

Tên lớp, cách tách phần riêng theo provider, cách đọc đầu ra stream.
