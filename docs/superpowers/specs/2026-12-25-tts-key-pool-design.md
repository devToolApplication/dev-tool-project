# API chuyển chữ thành giọng nói trong `ai-agent-mcrs`, dùng pool API key

Ngày: 2026-12-25 · Trạng thái: chờ duyệt

## 1. Mục đích

Gửi một đoạn chữ, nhận ngay file MP3 có ngữ điệu (Gemini TTS). Gọi qua nhiều API key theo vòng tròn để dùng hết lượt trong ngày của từng key.

"Để dùng giọng Gemini cho truyện ở gói miễn phí" là suy đoán của tôi, không phải lời yêu cầu.

## 2. Phạm vi

Làm:
- API tạo giọng nói, trả MP3 trong cùng request.
- Pool key lưu database, có loại (`type`), thêm/sửa/tắt/xoá qua API.
- Xoay vòng, đếm lượt theo ngày, tự chuyển key khi hết lượt.
- Một loại: `GOOGLE_TTS` (Gemini API).

Không làm:
- Chạy audio cho cả truyện, xếp hàng, lưu Pinata, sửa `novel-translate-service`.
- Màn hình web quản lý key.
- Nhiều người nói trong một request, stream, nhân bản giọng.

Không được xảy ra: key xuất hiện trong log, response, thông báo lỗi hoặc repo.

## 3. Phương án đã cân nhắc

| Phương án | Được | Mất |
|---|---|---|
| A. Key trong Secret K8s | Ít code | Đổi key phải khởi động lại, khó quản loại và hạn mức |
| **B. Key mã hoá trong MongoDB, có API quản lý** (đã chọn) | Đổi ngay, xem được lượt còn lại, làm màn quản lý sau được | Nhiều code hơn, thêm một khoá mã hoá |

## 4. Ràng buộc từ Google

- Gói miễn phí của `gemini-3.8-flash-tts`: **10 yêu cầu mỗi ngày** (thông báo lỗi 429 của API, ngày 2026-12-25).
- Hạn mức tính theo **dự án Google, không theo key** (theo tài liệu tra được). Nhiều key cùng dự án không tăng lượt.
- Dùng nhiều tài khoản để cộng hạn mức miễn phí có thể trái điều khoản Google; người dùng tự chịu rủi ro bị khoá.
- Giới hạn model: 8.192 token vào, 16.384 token ra (khoảng 10 phút audio).

## 5. API

Mọi đường dẫn nằm dưới context path `/ai-agent-mcrs`.

### 5.1. Tạo giọng nói

`POST /v1/tts/speech`

| Trường | Bắt buộc | Ghi chú |
|---|---|---|
| `text` | có | 1–5.000 ký tự. Đọc nguyên văn, cho phép thẻ như `<laugh>`, `<sigh>` |
| `voice` | không | Tên giọng Gemini, mặc định `Kore` |
| `style` | không | Chỉ dẫn ngữ điệu, tối đa 300 ký tự, ví dụ `furious, shouting` |
| `type` | không | Loại key, mặc định `GOOGLE_TTS` |

Thành công: `200`, `Content-Type: audio/mpeg`, thân là MP3 (mono, 128 kbps). Không bọc `ApiResponse`.
Lỗi: `ApiResponse` chuẩn như các API khác.

Quyền: `AI_AGENT_SERVICE` hoặc `AI_AGENT_ADMIN`.

### 5.2. Quản lý key

`/v1/admin/tts-keys`, quyền `AI_AGENT_ADMIN`.

| Method | Đường dẫn | Việc |
|---|---|---|
| GET | `/v1/admin/tts-keys` | Danh sách, kèm lượt đã dùng hôm nay và trạng thái |
| POST | `/v1/admin/tts-keys` | Thêm: `name`, `type`, `apiKey`, `dailyLimit` (mặc định 10), `note` |
| PUT | `/v1/admin/tts-keys/{id}` | Sửa `name`, `dailyLimit`, `note`, `enabled`, hoặc thay `apiKey` |
| DELETE | `/v1/admin/tts-keys/{id}` | Xoá |

`apiKey` chỉ ghi vào, không bao giờ trả ra; response chỉ có 4 ký tự cuối.

Trạng thái một key: `READY`, `EXHAUSTED` (hết lượt hôm nay), `INVALID` (Google từ chối key), `DISABLED` (người dùng tắt).

## 6. Xoay vòng và hạn mức

- Key hợp lệ để chọn: đúng `type`, đang bật, không `INVALID`, chưa hết lượt hôm nay.
- Chọn key **lâu nhất chưa dùng**. Việc chọn và cộng lượt là một thao tác nguyên tử trên MongoDB, đúng cả khi chạy nhiều pod.
- "Ngày" tính theo `America/Los_Angeles` (Google đặt lại lượt lúc 0 giờ giờ Thái Bình Dương, khoảng 15:00 giờ Việt Nam vào mùa đông). Không cần job đặt lại: mỗi key lưu ngày của bộ đếm, sang ngày mới thì coi như 0.
- Lượt được tính khi đã gửi request sang Google, kể cả khi thất bại.

| Google trả về | Xử lý |
|---|---|
| 429 hết lượt ngày | Đánh dấu `EXHAUSTED`, thử key kế tiếp |
| 429 quá nhanh (theo phút) | Thử key kế tiếp, không đánh dấu |
| 401, 403, hoặc 400 báo key sai | Đánh dấu `INVALID`, thử key kế tiếp |
| 400 khác (chữ, giọng sai) | Trả lỗi ngay, không thử key khác |
| 5xx, timeout | Thử thêm đúng một key khác, rồi trả lỗi |

Mỗi key được thử tối đa một lần trong một request.

Lỗi trả cho người gọi:
- Hết sạch lượt: `429`, mã `TTS_QUOTA_EXHAUSTED`, kèm thời điểm đặt lại.
- Chưa có key nào dùng được: `503`, mã `TTS_NO_USABLE_KEY`.
- Google lỗi: `502`, mã `TTS_PROVIDER_ERROR`.
- Mọi key đều đang bị giới hạn theo phút: `429`, mã `TTS_RATE_LIMITED`.

## 7. Cấu trúc

- `modules/tts/{api, application, domain, infrastructure}`. `domain` chứa quy tắc chọn key, ngày hạn mức, và port `SpeechProvider` (mỗi `type` một bản).
- `integrations/googletts`: gọi `POST https://generativelanguage.googleapis.com/v1beta/interactions`, header `x-goog-api-key`. `style` gửi trong `annotations[].speech_metadata.style`, không ghép vào `text`. Model cấu hình được, mặc định `gemini-3.8-flash-tts`.
- `integrations/audio`: đổi WAV sang MP3.
- MongoDB collection `tts_api_keys`.
- Key mã hoá AES-256-GCM bằng `TTS_KEY_ENCRYPTION_KEY` (32 byte, base64) trong Secret của service. Thiếu biến này thì service không khởi động.

## 8. Phần liên quan ngoài service

- `server-install`: thêm realm role `AI_AGENT_ADMIN`, gán cho quản trị viên; audience `ai-agent-mcrs` cho token người dùng nếu chưa có.
- Secret `ai-agent-mcrs-secret`: thêm `TTS_KEY_ENCRYPTION_KEY`.
- Cluster phải ra được `generativelanguage.googleapis.com`.

## 9. Kiểm thử

- Unit: chọn key, sang ngày mới, từng loại lỗi của Google, mã hoá, đổi MP3.
- Controller: 401, 403, 2xx cho mỗi controller; response không chứa key.
- Không test nào gọi Google thật. Thử thật một lần sau khi deploy, vì mỗi lần tốn một lượt.

## 10. Quyết định của tôi (sửa được)

| Quyết định | Lý do |
|---|---|
| Đổi MP3 bằng thư viện Java LAME (`de.sciss:jump3r`, LGPL) | Không phải cài ffmpeg vào image |
| Giới hạn `text` 5.000 ký tự | Giữ audio dưới giới hạn đầu ra của model. Chưa thử ở độ dài này |
| Không lưu file audio và không lưu chữ đã gửi | API chỉ để tạo và trả ngay |
| Không chống gọi trùng (idempotency) | Không có trạng thái để trả lại; gọi lại là tạo mới và tốn lượt |
