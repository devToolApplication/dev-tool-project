# Bộ test case — TTS Key Pool

Nguồn: `docs/superpowers/specs/2026-12-25-tts-key-pool-design.md`, `docs/superpowers/plans/2026-12-25-tts-key-pool.md`, `docs/superpowers/mockups/secret-screen.html`.

Quy ước: không đưa secret thật vào test; mọi kiểm thử provider dùng fake/stub cục bộ. Chỉ case `LIVE-01` được phép gọi Google thật, đúng một lần, sau khi người dùng duyệt triển khai. `TTS` endpoint dùng context path `/ai-agent-mcrs`.

## Mã hoá secret

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| SEC-ENC-01 | Mã hoá theo định dạng v1 và round-trip | Secret giả `test-key-1`; khoá test cục bộ hợp lệ | Mã hoá rồi giải mã; kiểm tra chuỗi đã mã hoá | Giải mã ra đúng `test-key-1`; chuỗi khớp `v1.<base64 IV>.<base64 ciphertext+tag>`; IV 12 byte, tag 16 byte; không có plaintext trong chuỗi lưu | unit | P1 | Task 1 |
| SEC-ENC-02 | Tương thích dữ liệu Node hiện có | Fixture tạo bằng `encryptV1Secret("test-key-1", "unit-test-key")`; fixture chỉ dùng dữ liệu giả | Java giải mã fixture | Giải mã ra `test-key-1` | unit | P1 | Task 1 |
| SEC-ENC-03 | Từ chối plaintext và dữ liệu bị sửa | Ciphertext không có prefix `v1.`; ciphertext v1 bị sửa | Thử giải mã từng dữ liệu | Cả hai ném `ExternalServiceException` với `AI_AGENT_SECRET_UNREADABLE` (500); không trả plaintext/ciphertext trong thông báo | unit | P1 | Task 1 |
| SEC-ENC-04 | Khoá mã hoá trống khi khởi động | `AI_AGENT_SECURITY_SECRET_KEY` rỗng hoặc chỉ khoảng trắng | Khởi tạo cấu hình/cipher | Khởi động thất bại với `IllegalStateException`; không khởi động service ở trạng thái thiếu khoá | unit | P1 | Task 1 |
| SEC-ENC-05 | Cập nhật không thay giá trị giữ nguyên metadata mã hoá | Secret tồn tại; request update có `secretValue` trống; có `rotation_version`, `scope_type`, `status` ban đầu | Cập nhật secret | Secret value mã hoá, `rotation_version`, `scope_type`, `status` không đổi | integration | P1 | Task 1 |
| SEC-ENC-06 | Cập nhật giá trị mới tăng phiên bản xoay vòng | Secret tồn tại với giá trị giả; request có giá trị mới giả | Cập nhật secret | Giá trị mới được mã hoá; `rotation_version` tăng; phát `SecretChangedEvent(valueChanged=true)`; response không có secret value | integration | P1 | Task 1 |
| SEC-ENC-07 | Sai khoá giải mã không làm hỏng toàn pool TTS | Một key có ciphertext không giải mã được, một key khác hợp lệ; provider giả | Gọi luồng synthesize | Key lỗi bị đánh dấu `INVALID`, key còn lại được thử; request không trả `500` chỉ vì key đầu không đọc được; không lộ giá trị key | integration | P1 | Task 4 |

## API quản lý secret

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| SEC-API-01 | Tạo secret mới | Admin; `category=GOOGLE_TTS`, `code` mới, `secretValue` giả | POST `/v1/admin/ai-agent-secrets` | Tạo được secret; response không có `secretValue`; HTTP 200 | integration | P1 | Task 2 |
| SEC-API-02 | Tạo thiếu giá trị | Admin; `secretValue` rỗng | POST `/v1/admin/ai-agent-secrets` | HTTP 400, mã `AI_AGENT_SECRET_VALUE_REQUIRED`; không tạo document | integration | P1 | Task 2 |
| SEC-API-03 | Trùng category và code | Admin; đã có cặp category/code; tạo trùng cặp đó | POST `/v1/admin/ai-agent-secrets` | HTTP 409, mã `AI_AGENT_SECRET_DUPLICATE`; document cũ không đổi | integration | P1 | Task 2 |
| SEC-API-04 | Cập nhật id không tồn tại | Admin; id không tồn tại | PUT `/v1/admin/ai-agent-secrets/{id}` | HTTP 404, mã `AI_AGENT_SECRET_NOT_FOUND` | integration | P1 | Task 2 |
| SEC-API-05 | Xoá id không tồn tại | Admin; id không tồn tại | DELETE `/v1/admin/ai-agent-secrets/{id}` | HTTP 404, mã `AI_AGENT_SECRET_NOT_FOUND` | integration | P2 | Task 2 |
| SEC-API-06 | Tìm keyword có ký tự regex | Admin; keyword `a(b` | GET `/v1/admin/ai-agent-secrets?keyword=a(b` | Tìm theo chữ thường trên `code` và `name`, literal `a(b`; không lỗi regex/HTTP 500; response không có secret value | integration | P2 | Task 1, Task 2 |
| SEC-API-07 | Lọc và phân trang danh sách | Admin; nhiều secret khác category/code/name/enabled | GET `/v1/admin/ai-agent-secrets` với lọc category và pageable | Kết quả lọc/phân trang theo request; sort mặc định `category,code`; secret value vắng mặt; HTTP 200 | integration | P1 | Task 2 |
| SEC-API-08 | GET trạng thái key TTS | Admin; key TTS ở các trạng thái READY/EXHAUSTED/INVALID/DISABLED | GET `/v1/admin/tts-keys?type=GOOGLE_TTS` | Mỗi key có `id,code,name,used,limit,status,resetAt`; secret value không xuất hiện; HTTP 200 | integration | P1 | Task 4 |
| SEC-API-09 | API không rò secret qua response hay lỗi | Admin; secret giả có chuỗi sentinel không thật | Tạo, đọc danh sách, sửa, lỗi trùng, xoá; quét toàn bộ response/message | Không response hay thông báo lỗi nào chứa sentinel hoặc field `secretValue` có giá trị; mã lỗi theo từng trường hợp tương ứng | integration | P1 | Task 1, Task 2 |
| SEC-API-10 | Danh sách loại secret | Admin; secret thuộc 2 loại, mỗi loại nhiều dòng | GET `/v1/admin/ai-agent-secrets/categories` | HTTP 200; mỗi loại xuất hiện đúng một lần; role khác 403 | integration | P2 | Task 2 |
| SEC-API-11 | Sửa không đổi được loại và mã | Secret tồn tại | PUT kèm `category`, `code` khác | Loại và mã giữ nguyên; các field khác được sửa | integration | P1 | Task 1, Task 2 |
| SEC-API-12 | Log không chứa giá trị secret | Log request bật (mặc định); giá trị giả dễ nhận | Tạo và sửa secret; đọc log | Log có `[REDACTED]` ở `secretValue`; không có giá trị giả ở bất kỳ dòng nào | integration | P1 | Task 2 |

## Chọn key và hạn mức

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| TTS-POOL-01 | Ngày hạn mức theo Pacific midnight | Thời điểm `2026-12-25T07:59Z`, `2026-12-25T08:00Z` | Tính `QuotaDay.of` và `nextReset` | Lần lượt ngày `2026-12-24`, `2026-12-25`; `nextReset(2026-12-25T07:59Z) = 2026-12-25T08:00Z` | unit | P1 | Task 3 |
| TTS-POOL-02 | Sang ngày mới reset lượt và exhausted, giữ invalid | Usage hôm trước gồm used>0, exhausted và một key invalid | Đọc/claim vào ngày mới | Lượt về 0 và exhausted được xoá; invalid vẫn giữ | integration | P1 | Task 3 |
| TTS-POOL-03 | Chọn key dùng lâu nhất trước | Hai key bật, hợp lệ, còn lượt; A có `lastUsedAt` cũ hơn B | Claim một key | Claim trả id key A; lượt A tăng 1 và `lastUsedAt` được cập nhật | integration | P1 | Task 3 |
| TTS-POOL-04 | Bỏ qua key disabled, invalid, exhausted và đủ hạn mức | Pool có một key cho mỗi tình trạng; thêm key READY | Claim | Chỉ key READY được claim; mỗi key không hợp lệ giữ nguyên trạng thái | integration | P1 | Task 3 |
| TTS-POOL-05 | Hai mươi claim tranh lượt cuối | MongoDB test; một key còn 1 lượt, limit=1; 20 luồng đồng thời | Gọi claim đồng thời | Đúng một kết quả `Optional` có giá trị; usage không vượt 1 | integration | P1 | Task 3 |
| TTS-POOL-06 | Claim nguyên tử qua nhiều pod | MongoDB dùng chung; hai client giả lập pod; một key còn một lượt | Hai pod claim đồng thời | Chỉ một pod nhận key; tổng used tăng đúng 1 | integration | P1 | Task 3 |
| TTS-POOL-07 | Lượt tính khi provider thất bại | Key READY; provider giả trả lỗi sau khi request đã gửi | Gọi synthesize | Lượt key đã claim vẫn tăng 1 dù Google giả thất bại | integration | P1 | Task 3, Task 4 |
| TTS-POOL-08 | Không có key dùng được do pool rỗng/disabled/invalid | Không có key phù hợp hoặc tất cả key disabled/invalid | Gọi synthesize | HTTP 503, mã `TTS_NO_USABLE_KEY` | integration | P1 | Task 4 |
| TTS-POOL-09 | Hết toàn bộ lượt trong ngày | Có key TTS nhưng tất cả hết hạn mức hôm nay | Gọi synthesize | HTTP 429, mã `TTS_QUOTA_EXHAUSTED`; message có thời điểm đặt lại ISO-8601 | integration | P1 | Task 4 |
| TTS-POOL-10 | Hạn mức cấu hình mặc định | Không cấu hình `tts.daily-limit` | Đọc cấu hình quota và trạng thái key | Limit là 10 | unit | P1 | Task 3 |
| TTS-POOL-11 | Status ưu tiên đúng thứ tự | Lần lượt cung cấp enabled=false, invalid=true, exhausted=true, trạng thái bình thường | Tính status cho từng dữ liệu | Kết quả lần lượt `DISABLED`, `INVALID`, `EXHAUSTED`, `READY` | unit | P1 | Task 3 |
| TTS-POOL-12 | Đổi giá trị hoặc xoá key thì xoá bản ghi lượt | Key `INVALID` có used>0 | Sửa giá trị; làm lại với xoá key | Đổi giá trị: key `READY`, used=0. Xoá: không còn bản ghi trong `tts_key_usage`. Sửa tên mà để trống giá trị: giữ nguyên trạng thái | integration | P1 | Task 4 |

## Tạo giọng nói và lỗi Google

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| TTS-REQ-01 | Tạo giọng nói thành công với mặc định | Key và provider giả hợp lệ; chỉ gửi `text` 1 ký tự | POST `/ai-agent-mcrs/v1/tts/speech` | HTTP 200, `Content-Type: audio/mpeg`, body MP3; voice mặc định `Kore`, type mặc định `GOOGLE_TTS`; không bọc `ApiResponse` | integration | P1 | Task 4, Task 5 |
| TTS-REQ-02 | Biên độ dài text hợp lệ | Provider giả; text dài 1 ký tự rồi đúng 5000 ký tự | Gửi từng request | Cả hai input được chấp nhận; status thành công 200 nếu provider giả trả audio | integration | P1 | Task 4 |
| TTS-REQ-03 | Text rỗng hoặc vượt 5000 ký tự | Provider giả; text rỗng và text 5001 ký tự | POST speech | HTTP 400 do kiểm tra đầu vào của core (không phải `TTS_BAD_REQUEST`, mã đó dành cho Google trả 400); provider không được gọi | integration | P1 | Task 4 |
| TTS-REQ-04 | Style đúng biên và vượt biên | Provider giả; style 300 ký tự rồi 301 ký tự | Gửi request | 300 ký tự được chấp nhận; 301 ký tự HTTP 400 do kiểm tra đầu vào; provider không được gọi cho request sai | integration | P2 | Task 4 |
| TTS-REQ-05 | Truyền style tách khỏi text | Provider giả ghi nhận `SpeechInput`; text có nội dung, style `furious, shouting` | POST speech | `style` giữ đúng riêng biệt trong input; text không bị nối style | unit | P1 | Task 4, Task 5 |
| TTS-REQ-06 | Type không được hỗ trợ | Provider giả chỉ đăng ký `GOOGLE_TTS`; request type không đăng ký | POST speech | HTTP 400, mã `TTS_TYPE_UNSUPPORTED`; không gọi provider | integration | P1 | Task 4 |
| TTS-REQ-07 | Google 429 hết quota ngày | Provider giả trả DAILY_QUOTA; có key kế tiếp hợp lệ | Gọi synthesize | Key đầu thành EXHAUSTED; thử key kế tiếp; mỗi key tối đa một lần | unit | P1 | Task 4 |
| TTS-REQ-08 | Google 429 rate limit theo phút | Provider giả trả RATE_LIMITED cho mọi key có thể claim | Gọi synthesize | Không đánh dấu EXHAUSTED; HTTP 429, mã `TTS_RATE_LIMITED` | unit | P1 | Task 4 |
| TTS-REQ-09 | Google từ chối key | Provider giả lần lượt trả 401, 403 hoặc 400 báo key sai; có key tiếp theo | Gọi synthesize | Key bị đánh dấu INVALID; thử key khác; mỗi key thử tối đa một lần; mọi key đều bị từ chối thì HTTP 503 `TTS_NO_USABLE_KEY` | unit | P1 | Task 4 |
| TTS-REQ-10 | Google 400 do text hoặc voice sai | Provider giả trả BAD_REQUEST; có key tiếp theo | Gọi synthesize | Dừng ngay, không thử key khác; HTTP 400, mã `TTS_BAD_REQUEST` | unit | P1 | Task 4 |
| TTS-REQ-11 | Google 5xx hoặc timeout thử thêm đúng một key | Có ít nhất 3 key; provider giả gây UNAVAILABLE/timeout trên các key đầu | Gọi synthesize | Thử key đầu và đúng một key khác rồi dừng; không thử key thứ ba; khi vẫn lỗi HTTP 502, mã `TTS_PROVIDER_ERROR` | unit | P1 | Task 4 |
| TTS-REQ-12 | Không lặp key trong cùng request | Có các key đủ điều kiện; provider giả trả lỗi có retry | Gọi synthesize và ghi nhận id key đã thử | Mỗi id xuất hiện tối đa một lần trong request | unit | P1 | Task 4 |
| TTS-REQ-13 | Provider lỗi không lộ key | Provider giả ném lỗi có chứa chuỗi sentinel key đầu vào | Gọi speech; kiểm tra response/error | HTTP 502, mã `TTS_PROVIDER_ERROR`; response/message không chứa sentinel | integration | P1 | Task 4 |
| TTS-REQ-14 | Vừa giới hạn phút vừa hết lượt | Key A trả RATE_LIMITED, key B đã hết lượt | Gọi synthesize | HTTP 429 `TTS_RATE_LIMITED` | unit | P2 | Task 4 |
| TTS-REQ-15 | 5xx khi chỉ có một key, và key thứ hai lỗi khác | (a) 1 key trả UNAVAILABLE; (b) key 1 UNAVAILABLE, key 2 DAILY_QUOTA | Gọi synthesize | Cả hai: 502 `TTS_PROVIDER_ERROR`; (b) key 2 vẫn bị đánh dấu `EXHAUSTED` | unit | P2 | Task 4 |
| TTS-REQ-16 | Key bị xoá giữa lúc chọn và giải mã | `claim` trả id; `reveal` báo không tìm thấy; còn key khác | Gọi synthesize | Bỏ qua, dùng key khác; không 404/500 | unit | P2 | Task 4 |

## Adapter và MP3

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| TTS-ADP-01 | Google adapter gửi đúng endpoint và header | HTTP server giả; cấu hình mặc định; api key giả | Gọi adapter với text/voice/style | POST `https://generativelanguage.googleapis.com/v1beta/interactions`; header `x-goog-api-key`; không gọi host thật | integration | P1 | Task 5 |
| TTS-ADP-02 | Model mặc định và model cấu hình | HTTP server giả; lần lượt bỏ cấu hình model và cấu hình model riêng | Gọi adapter | Mặc định `gemini-3.8-flash-tts`; khi cấu hình thì dùng model được cấu hình | integration | P2 | Task 5 |
| TTS-ADP-03 | Chuyển WAV sang MP3 mono 128 kbps | WAV fixture do test tạo; encoder LAME | Encode WAV; đọc metadata MP3 | Kết quả là MP3 mono, 128 kbps | unit | P1 | Task 5 |
| TTS-ADP-04 | WAV không hợp lệ | Byte array không phải WAV | Gọi encoder | `ExternalServiceException` mã `TTS_PROVIDER_ERROR` (502); không trả MP3 | unit | P2 | Task 5 |
| TTS-ADP-05 | Ranh giới thư viện ngoài | Build/kiểm tra cấu trúc package | Kiểm tra dependency và import jump3r | `jump3r` chỉ nằm trong `integrations/audio`; ArchUnit pass | integration | P2 | Task 5 |
| TTS-ADP-06 | Phân loại lỗi Google ở adapter | Server giả trả lần lượt: 429 có `PerDay`; 429 khác; 401; 403; 400 `API_KEY_INVALID`; 400 khác; 500; 503; timeout; 200 không có audio | Gọi adapter | Lần lượt `DAILY_QUOTA`, `RATE_LIMITED`, `INVALID_KEY` (401, 403, 400 key), `BAD_REQUEST`, `UNAVAILABLE` (4 case cuối); thông báo không chứa key | integration | P1 | Task 5 |
| TTS-ADP-07 | Không có style thì không gửi annotations | Server giả | Gọi adapter không style | Body không có `annotations`; `text` giữ nguyên, kể cả thẻ `<laugh>` | integration | P2 | Task 5 |

## Phân quyền

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| AUTH-01 | Speech không token | Service chạy local; request không Authorization | POST speech hợp lệ | HTTP 401 | integration | P1 | Task 5 |
| AUTH-02 | Speech với AI_AGENT_SERVICE | Token test có role `AI_AGENT_SERVICE` | POST speech với provider giả | Được phép; HTTP 200/audio-mpeg nếu provider thành công | integration | P1 | Task 4 |
| AUTH-03 | Speech với AI_AGENT_ADMIN | Token test có role `AI_AGENT_ADMIN` | POST speech với provider giả | Được phép; HTTP 200/audio-mpeg nếu provider thành công | integration | P1 | Task 4 |
| AUTH-04 | Speech role không đủ | Token test hợp lệ nhưng không có `AI_AGENT_SERVICE`/`AI_AGENT_ADMIN` | POST speech | HTTP 403 | integration | P1 | Task 4 |
| AUTH-05 | Admin API không token | Không Authorization | Gọi GET/POST/PUT/DELETE secret admin và GET tts-keys | HTTP 401 cho từng API | integration | P1 | Task 2, Task 4 |
| AUTH-06 | Admin API role sai | Token test có `AI_AGENT_SERVICE` nhưng không có `AI_AGENT_ADMIN` | Gọi API quản lý secret và tts-keys | HTTP 403 cho từng API | integration | P1 | Task 2, Task 4 |
| AUTH-07 | Route web yêu cầu quyền secret write | Người dùng web không có `AI_AGENT_SECRET_WRITE` | Mở `/ai-agent/secrets` | Route bị guard theo `AI_AGENT_SECRET_WRITE`; hành vi điều hướng khi bị từ chối chưa nêu cụ thể | e2e | P1 | Task 8 |

## Web — danh sách, form, menu, responsive

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| WEB-01 | Tải danh sách có phân trang và bộ lọc | API giả trả trang có loại, mã, bật/tắt | Nhập tìm kiếm và lọc category/enabled; điều hướng trang | Request gửi page, size và bộ lọc khác rỗng; dữ liệu hiển thị đúng response | unit | P1 | Task 6, Task 7 |
| WEB-02 | Ghép trạng thái TTS một lần mỗi trang | Trang có ít nhất một `GOOGLE_TTS`; API giả trả secret list và tts-keys | Tải trang | API `tts-keys` được gọi đúng một lần; ghép trạng thái theo id | unit | P1 | Task 6 |
| WEB-03 | Không gọi tts-keys khi trang không có TTS | Trang chỉ có secret loại khác | Tải trang | Không gọi endpoint `tts-keys`; dòng không phải TTS hiện `—` ở lượt và trạng thái | unit | P1 | Task 6, Task 7 |
| WEB-04 | Tts-keys lỗi nhưng không giả dữ liệu | Secret list thành công; API tts-keys lỗi | Tải trang | Danh sách secret vẫn hiện; không dựng lượt/trạng thái giả; hai cột TTS hiện `—`; có toast lỗi | unit | P1 | Task 6 |
| WEB-05 | Lọc keyword literal | API giả; keyword `a(b` | Tìm kiếm | Request gửi keyword đúng; UI không phát sinh lỗi regex | unit | P2 | Task 6 |
| WEB-06 | Form tạo bắt buộc giá trị, form sửa không bắt buộc | Tạo mới và sửa secret có sẵn | Submit form mới bỏ giá trị; submit form sửa bỏ giá trị | Tạo mới không submit; sửa cho phép submit và `toSecretRequest` bỏ `secretValue` khi trống | unit | P1 | Task 7 |
| WEB-07 | Loại và mã bị khoá khi sửa | Đang sửa secret | Mở drawer và thử sửa category/code | Hai trường không cho sửa; drawer giữ giá trị hiện tại | unit | P1 | Task 7 |
| WEB-08 | Loại khác và cảnh báo TTS | Form tạo; categories có loại sẵn | Chọn `Loại khác`, rồi chọn `GOOGLE_TTS` | Loại khác mở ô nhập category; `app-alert` hạn mức theo dự án chỉ hiển thị với `GOOGLE_TTS` | unit | P2 | Task 7 |
| WEB-09 | Hiện/ẩn ô giá trị | Drawer tạo/sửa | Bấm nút hiện/ẩn giá trị | Kiểu hiển thị đổi; giá trị không được gọi từ API hoặc tự điền khi sửa | e2e | P2 | Task 7 |
| WEB-10 | Đóng drawer hoặc đổi secret xoá giá trị đang gõ | Đang tạo hoặc sửa; đã nhập secret giả | Đóng drawer hoặc chuyển sang secret khác | Form được dựng lại; giá trị vừa gõ không còn trong form | unit | P1 | Task 7 |
| WEB-11 | Trùng mã hiển thị dưới ô Mã | API giả trả HTTP 409 với `AI_AGENT_SECRET_DUPLICATE` | Submit form có category/code trùng | Lỗi 409 hiện dưới ô Mã; không mất nguyên văn thông báo lỗi BE | unit | P1 | Task 7 |
| WEB-12 | Tắt/xoá cần xác nhận | Danh sách có secret | Bấm Tắt hoặc Xoá, chọn từ chối xác nhận | Hộp xác nhận xuất hiện; từ chối thì không gọi API | unit | P1 | Task 7 |
| WEB-13 | Xoá secret loại khác cảnh báo service | Dòng secret category khác `GOOGLE_TTS` | Bấm Xoá | Hộp xác nhận có cảnh báo service khác có thể đang dùng secret; chưa xác nhận thì không gọi API | unit | P2 | Task 7 |
| WEB-14 | Hiển thị exhausted theo resetAt | Response TTS status `EXHAUSTED`, có `resetAt` | Hiển thị trên trình duyệt có múi giờ đã biết | Hiển thị “Hết lượt đến HH:mm” theo giờ trình duyệt, HH:mm khớp `resetAt` | unit | P2 | Task 7 |
| WEB-15 | Menu Secret và i18n đủ hai ngôn ngữ | App cấu hình menu và file i18n feature | Kiểm tra menu, chuyển vi/en | Có mục `AI Agent → Secret`, route `/ai-agent/secrets`; mọi key i18n có `vi` và `en` | unit | P1 | Task 8 |
| WEB-16 | Responsive 1440 và 390 không cuộn ngang | API giả; Chromium; viewport 1440px và 390px | Mở danh sách ở hai viewport | 1440px hiển thị bảng; 390px hiển thị cards; không cuộn ngang ở 390px | e2e | P1 | Task 7, Task 8 |
| WEB-17 | Trạng thái tải, rỗng và lỗi | API giả lần lượt loading, trả danh sách rỗng, lỗi | Mở trang với từng trạng thái | Loading hiển thị skeleton; rỗng hiển thị “Chưa có secret nào”; lỗi hiển thị “Không tải được danh sách” và nút thử lại; không giả dữ liệu | e2e | P2 | Task 7 |
| WEB-18 | Hành động bật/tắt không gửi secret value | Dòng secret đã tải; API giả | Bấm Tắt, xác nhận | Request thay đổi enabled không chứa `secretValue` | unit | P1 | Task 6, Task 7 |
| WEB-19 | Phản hồi cũ không đè trang mới | API giả trả trang 1 chậm hơn trang 2 | Chuyển trang 1 rồi trang 2 ngay | Màn hiện dữ liệu trang 2 | unit | P2 | Task 6 |

## Triển khai

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| DEP-01 | Tên secret khoá mã hoá được khai báo | Repo `server-install`; realm/manifests local | Kiểm tra manifest `ai-agent-mcrs-secret.yaml` | Có key tên `AI_AGENT_SECURITY_SECRET_KEY`; không đưa giá trị thật vào repo | integration | P1 | Task 9 |
| DEP-02 | Audience web có mapper | Realm source local | Chạy merge realm và lọc client `develop_tool_web` | Có mapper `ai-agent-mcrs-audience` với audience `ai-agent-mcrs` | integration | P1 | Task 9 |
| DEP-03 | Role quản trị đã tồn tại | Realm source local | Kiểm tra roles `ai-agent-web.yaml` | Có `AI_AGENT_ADMIN`; không thêm role trùng | integration | P2 | Task 9 |
| DEP-04 | Preflight web tới API | Service deploy; origin web hợp lệ | Gửi OPTIONS request từ origin web đến admin API | Response có `Access-Control-Allow-Origin` phù hợp origin; status cụ thể chưa nêu | thủ công | P1 | Task 9 / triển khai thật |
| DEP-05 | Service thiếu khoá không khởi động | Môi trường kiểm thử riêng; biến `AI_AGENT_SECURITY_SECRET_KEY` bị thiếu | Khởi động service | Service không khởi động; không nhận request; log không in giá trị secret | integration | P1 | Task 1, Task 9 |
| DEP-06 | Service khởi động với khoá tương thích | Môi trường local; biến khoá test an toàn, giống cấu hình dùng chung cần thiết | Khởi động service và đọc fixture v1 | Service khởi động; fixture giải mã thành công; không in khoá ra log | integration | P1 | Task 1, Task 9 |
| DEP-07 | Kiểm tra egress trước TTS live | Môi trường deploy; không gọi Google trong bước này | Kiểm tra cấu hình/kết nối theo quy trình vận hành mà không gửi synthesis request | Không thay network policy tự ý; nếu pod không ra được host Google thì ghi nhận lỗi và dừng trước live call | thủ công | P1 | Task 5 / triển khai thật |

## E2E local rồi môi trường thật

| ID | Tên | Tiền điều kiện/dữ liệu | Bước | Kết quả mong đợi (giá trị cụ thể: HTTP status, mã lỗi) | Loại (unit/integration/e2e/thủ công) | Ưu tiên (P1–P3) | Task trong plan |
|---|---|---|---|---|---|---|---|
| E2E-LOCAL-01 | Local API không token bị từ chối | Service local, MongoDB local, không token | GET `/ai-agent-mcrs/v1/admin/ai-agent-secrets` | HTTP 401; không gọi Google | e2e | P1 | Task 5 |
| E2E-LOCAL-02 | Local admin CRUD và kiểm tra không rò key | MongoDB local; token test admin; key giả | Tạo secret, list, update không đổi giá trị, delete; quét response/log fixture | API admin chỉ cho role admin; secret value không xuất hiện trong response; không có Google call | e2e | P1 | Task 1, Task 2 |
| E2E-LOCAL-03 | Local speech với Google giả | Service local, MongoDB local, `tts.base-url` trỏ tới server giả trả WAV; token service/admin | POST speech với text hợp lệ; mở file nhận được | HTTP 200, `audio/mpeg`, MP3 nghe được; lượt tăng đúng 1; server giả nhận đúng 1 request | e2e | P1 | Task 3, Task 4, Task 5 |
| E2E-LOCAL-04 | Web local nối backend local thật | Web, service, MongoDB chạy local; Google giả; token admin; Chromium 1440 và 390 | Mở menu, lọc, tạo key, gọi speech, tải lại trang, sửa, tắt, xoá | Dữ liệu lấy từ backend local, không API giả; lượt và trạng thái đổi theo lần gọi speech; 390px là thẻ, không cuộn ngang; không lỗi CORS | e2e | P1 | Task 6, Task 7, Task 8 |
| E2E-LOCAL-05 | Local Keycloak role mapping | Realm test cục bộ với token giả lập role phù hợp | Thử user thiếu quyền và admin trên route | Route áp dụng `AI_AGENT_SECRET_WRITE`; admin vào được theo quyền; không gửi secret thật/Google call | e2e | P1 | Task 8, Task 9 |
| E2E-LOCAL-06 | E2E local không gọi Google | Toàn bộ test local; HTTP transport giả hoặc chặn host outbound | Chạy suite và quan sát request outbound | Không có request nào tới `generativelanguage.googleapis.com` | e2e | P1 | Task 4, Task 5, Task 8 |
| LIVE-01 | Tạo một MP3 trên môi trường thật | Chỉ sau khi người dùng duyệt từng bước triển khai; Keycloak/audience/role, secret mã hoá và egress đã kiểm; một key được cấp hợp lệ; chấp nhận tốn đúng một lượt | Gọi POST `/ai-agent-mcrs/v1/tts/speech` đúng một lần với text ngắn không nhạy cảm; lưu response MP3 cho người dùng; không retry | HTTP 200, `Content-Type: audio/mpeg`, body là MP3; lượt key tăng đúng 1; không lộ key trong response/log/lỗi; nếu lỗi thì dừng, không gọi lại | thủ công | P1 | Task 9 / bước triển khai thật |

## Đã chốt (quyết định khi duyệt, sửa được)

- API quản lý và `tts-keys` thành công trả HTTP 200, kể cả tạo mới.
- Lỗi chuyển MP3: 502 `TTS_PROVIDER_ERROR`.
- Không còn key để thử: request này đã gặp giới hạn phút thì `TTS_RATE_LIMITED`; không thì còn key đang bật bị `EXHAUSTED` là `TTS_QUOTA_EXHAUSTED`; còn lại `TTS_NO_USABLE_KEY`.
- Sau một lỗi 5xx/timeout chỉ thử thêm một key; key đó lỗi gì cũng dừng với `TTS_PROVIDER_ERROR` (vẫn đánh dấu key nếu hết lượt hoặc sai), riêng Google 400 trả `TTS_BAD_REQUEST`.
- Key bị xoá giữa chừng thì bỏ qua, không đánh dấu.
- `tts-keys` lỗi: vẫn hiện danh sách, hai cột TTS là `—`, có toast.
