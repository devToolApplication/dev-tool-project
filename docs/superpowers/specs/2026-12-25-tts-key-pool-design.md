# API chuyển chữ thành giọng nói trong `ai-agent-mcrs`, dùng pool API key

Ngày: 2026-12-25 · Trạng thái: chờ duyệt

## 1. Mục đích

Gửi một đoạn chữ, nhận ngay file MP3 có ngữ điệu (Gemini TTS). Gọi qua nhiều API key theo vòng tròn để dùng hết lượt trong ngày của từng key.

"Để dùng giọng Gemini cho truyện ở gói miễn phí" là suy đoán của tôi, không phải lời yêu cầu.

## 2. Phạm vi

Làm:
- API tạo giọng nói, trả MP3 trong cùng request.
- Pool key lấy từ bảng secret sẵn có `ai_agent_secret`; loại key là `category`.
- Xoay vòng, đếm lượt theo ngày, tự chuyển key khi hết lượt.
- Một loại: `GOOGLE_TTS` (Gemini API).
- Màn web quản lý secret, gồm cả key TTS (mục 11).

Không làm:
- Chạy audio cho cả truyện, xếp hàng, lưu Pinata, sửa `novel-translate-service`.
- Nhiều người nói trong một request, stream, nhân bản giọng.

Không được xảy ra: key xuất hiện trong log, response, thông báo lỗi hoặc repo.

## 3. Phương án đã cân nhắc

| Phương án | Được | Mất |
|---|---|---|
| A. Key trong Secret K8s | Ít code | Đổi key phải khởi động lại, khó quản loại và hạn mức |
| **B. Key mã hoá trong MongoDB, có API quản lý** (đã chọn, dùng bảng `ai_agent_secret` sẵn có) | Đổi ngay, xem được lượt còn lại, làm màn quản lý sau được | Nhiều code hơn |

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
| `type` | không | Loại key = `category` trong bảng secret, mặc định `GOOGLE_TTS` |

Thành công: `200`, `Content-Type: audio/mpeg`, thân là MP3 (mono, 128 kbps). Không bọc `ApiResponse`.
Lỗi: `ApiResponse` chuẩn như các API khác.

Quyền: `AI_AGENT_SERVICE` hoặc `AI_AGENT_ADMIN`.

### 5.2. Quản lý key

Key là một dòng trong `ai_agent_secret` (MongoDB của `ai-agent-mcrs`):

| Cột | Giá trị |
|---|---|
| `category` | `GOOGLE_TTS` |
| `code` | Tên key, duy nhất trong loại |
| `secret_value` | API key, mã hoá định dạng `v1.` (AES-256-GCM) như dữ liệu đang có |
| `enabled` | Bật/tắt |

Bảng còn nhưng API quản lý đã bị gỡ khỏi `master` khi service chuyển sang cổng giao việc agent. Khôi phục một bản gọn theo chuẩn hiện tại (`modules/secret`), quyền `AI_AGENT_ADMIN`:

| Method | Đường dẫn | Việc |
|---|---|---|
| GET | `/v1/admin/ai-agent-secrets` | Danh sách (lọc `category`) |
| POST | `/v1/admin/ai-agent-secrets` | Thêm |
| PUT | `/v1/admin/ai-agent-secrets/{id}` | Sửa, bật/tắt, thay giá trị |
| DELETE | `/v1/admin/ai-agent-secrets/{id}` | Xoá |
| GET | `/v1/admin/tts-keys` | Lượt đã dùng hôm nay và trạng thái từng key TTS |

Giá trị key chỉ ghi vào, không API nào trả ra (khác bản cũ có trả `value` cho admin).
Không đổi cấu trúc bảng: `ai-agent-sdk-service` cũng đọc bảng này theo `code`.

Trạng thái một key TTS: `READY`, `EXHAUSTED` (hết lượt hôm nay), `INVALID` (Google từ chối key; thay giá trị thì xoá trạng thái này), `DISABLED`.

## 6. Xoay vòng và hạn mức

- Key hợp lệ để chọn: đúng `type`, đang bật, không `INVALID`, chưa hết lượt hôm nay.
- Chọn key **lâu nhất chưa dùng**. Việc chọn và cộng lượt là một thao tác nguyên tử trên MongoDB, đúng cả khi chạy nhiều pod.
- "Ngày" tính theo `America/Los_Angeles` (Google đặt lại lượt lúc 0 giờ giờ Thái Bình Dương, khoảng 15:00 giờ Việt Nam vào mùa đông). Không cần job đặt lại: bộ đếm lưu trong collection riêng `tts_key_usage` kèm ngày, sang ngày mới thì coi như 0.
- Lượt được tính khi đã gửi request sang Google, kể cả khi thất bại.
- Hạn mức mỗi key mỗi ngày là một cấu hình chung theo loại (`tts.daily-limit`, mặc định 10).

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
- MongoDB: đọc `ai_agent_secret`, thêm collection `tts_key_usage` (lượt, ngày, lần dùng cuối, trạng thái).
- Giải mã bằng đúng khoá đã mã hoá dữ liệu `v1.` hiện có, lấy từ Secret của service. Plan phải xác nhận tên biến và lớp mã hoá của core `1.0.0`. Thiếu khoá thì service không khởi động.

## 8. Phần liên quan ngoài service

- `server-install`: thêm realm role `AI_AGENT_ADMIN`, gán cho quản trị viên; audience `ai-agent-mcrs` cho token người dùng nếu chưa có.
- Secret `ai-agent-mcrs-secret`: bảo đảm có khoá mã hoá secret.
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

## 11. Màn quản lý secret trên web (`dev-tool-web`)

Web từng có màn này và bị bỏ khi dựng lại theo cấu trúc feature (commit `59164a29`, 2026-08-21). Dựng lại theo chuẩn hiện tại, không chép code cũ.

### 11.1. Vị trí và quyền

- Menu mới **AI Agent → Secret**, route `/ai-agent/secrets`, feature `features/ai-agent`.
- Quyền `AI_AGENT_SECRET_WRITE` (web đã gán cho vai `AI_AGENT_ADMIN`).

### 11.2. Danh sách

```
AI Agent › Secret                                             [+ Thêm secret]
[Loại: Tất cả ▾]  [Tìm theo mã hoặc tên]
Loại        Mã        Tên          Bật   Hôm nay   Trạng thái     Thao tác
GOOGLE_TTS  key-01    Dự án A      ●     3/10      Sẵn sàng       Sửa · Tắt · Xoá
GOOGLE_TTS  key-02    Dự án B      ●     10/10     Hết lượt       Sửa · Tắt · Xoá
KEYCLOAK    m2m       Service m2m  ●     —         —              Sửa · Tắt · Xoá
```

- Phân trang phía server.
- Cột **Hôm nay** và **Trạng thái** chỉ có với loại TTS, lấy từ `GET /v1/admin/tts-keys` một lần cho cả trang (không gọi từng dòng).
- Trên điện thoại mỗi dòng thành một thẻ.

### 11.3. Ngăn thêm và sửa

| Ô | Ghi chú |
|---|---|
| Loại (`category`) | Chọn `GOOGLE_TTS` hoặc nhập loại khác; khoá khi sửa |
| Mã (`code`) | Duy nhất trong loại; khoá khi sửa |
| Tên | Ví dụ tên dự án Google, để khỏi thêm hai key cùng dự án |
| Giá trị | Ô mật khẩu. Khi sửa để trống nghĩa là giữ giá trị cũ. Không bao giờ hiện lại |
| Bật | Công tắc |
| Mô tả | Tuỳ chọn |

- Xoá và tắt có hộp xác nhận. Xoá secret loại khác `GOOGLE_TTS` cảnh báo thêm: service khác có thể đang dùng.
- Không có nút thử key, vì mỗi lần thử tốn một lượt trong ngày.

### 11.4. Quy chuẩn và phần ngoài web

- Chỉ dùng shared component `app-*`, `TableConfig<T>`, đủ i18n vi và en, mobile-first, có `.spec.ts` cho API, store và component.
- Thêm địa chỉ admin của `ai-agent-mcrs` vào cấu hình `apiUrl` của web.
- `ai-agent-mcrs` cho phép CORS từ origin của web; client `dev-tool-web` trên Keycloak có audience `ai-agent-mcrs`; gateway có đường tới service. Plan phải kiểm ba điều này.
- API danh sách cần phân trang (`page`, `size`, `category`, `keyword`).


### 11.5. Thiết kế (mockup `docs/superpowers/mockups/secret-screen.html`)

Ảnh `secret-screen-{desktop,mobile}-*.png` cùng thư mục. Mockup là chuẩn khi khác mô tả ở trên.

| Vùng | Shared component |
|---|---|
| Khung trang, breadcrumb, nút thêm | `app-page-shell`, `app-page-header`, `app-button` |
| Ô tìm, Loại, Bật/tắt (hiện ngay trên trang) | `app-filter-panel` chế độ inline |
| Bảng và thẻ trên điện thoại | `app-table` với `TableConfig<SecretRow>`, ô riêng cho tên + mã (`app-copyable-text`) và lượt hôm nay |
| Trạng thái | `app-badge` |
| Thêm, sửa | `app-drawer`, `app-form-input`, `app-alert` |
| Xác nhận tắt, xoá | `app-confirm-dialog` |
| Đang tải, trống, lỗi | `app-skeleton-table`, `app-empty-state`, `app-error-state` |

- Bật/tắt là nút trên dòng như màn Cấu hình job, không dùng công tắc trong bảng.
- Lỗi nhập hiện ngay dưới ô. Ô giá trị có nút hiện/ẩn khi đang gõ.
- Trạng thái key luôn có chữ, không chỉ dựa vào màu.
- Vùng bấm trên điện thoại tối thiểu 44px.
- Cột "Tên" bắt buộc.
