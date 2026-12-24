# Chuyển file-mcrs sang Node.js (bản gọn): Design

Trạng thái: **đã duyệt** (role chỉnh theo quy chuẩn)

## 1. Mục đích

Viết lại `file-mcrs` bằng Node.js trên bộ core lib `@devtoolapplication/core-*` để service nhẹ hơn
(bản Java xin 500Mi RAM, tối đa 1Gi). Làm xong trước phần chuyển chương thành audio, vì audio lưu vào đây.

## 2. Mục tiêu, ngoài phạm vi, không được xảy ra

**Mục tiêu**
- Upload, tải, xem file; quản lý file, kho lưu trữ và secret của kho.
- Dùng tiếp dữ liệu MongoDB hiện có.
- Request RAM 128Mi như `tool-mcrs`, đo lại khi chạy thật.

**Ngoài đợt này:** thêm kho mới ngoài Pinata (kể cả kho riêng tư); màn hình web.

**Không được xảy ra**
- Mất hoặc không đọc được file, cấu hình kho, secret đã có.
- Người chưa đăng nhập upload được file.
- Secret (kể cả bản mã) trả về trong API, hoặc xuất hiện trong log.

## 3. Ràng buộc

- Tuân theo `docs/standards/rules/backend-nodejs-coding-rules.md`, rule Keycloak và rule K8s.
- Cùng repo `file-mcrs`, cùng tên service, cùng context path `/file-mcrs`, cùng database.
- Core lib chưa có phần nhận multipart: service tự làm, dạng stream, không nạp cả file vào bộ nhớ.

## 4. Các cách đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| **Bản gọn (người dùng chọn)** | Ít code, ít thứ phải vận hành | Phần đã bỏ muốn dùng lại phải viết lại |
| Chuyển nguyên trạng | Không mất tính năng | Mang theo phần chưa ai dùng |
| Gộp vào `tool-mcrs` | Bớt một pod | Đường phục vụ file chung chỗ với kho mật khẩu |

## 5. API

| Đường dẫn | Ai gọi được |
|---|---|
| `POST /v1/upload` | `FILE_ADMIN`, `FILE_SERVICE` |
| `GET /v1/download/{fileId}` | `FILE_ADMIN`, `FILE_SERVICE` |
| `GET /v1/public/files/view/{fileId}`, `GET /v1/public/files/download/{fileId}` | công khai |
| `/v1/admin/upload-files` (xem, phân trang, xoá) | `FILE_ADMIN`; xem thêm `FILE_VIEWER` |
| `/v1/admin/upload-storages` (thêm, xem, sửa, xoá) | `FILE_ADMIN`; xem thêm `FILE_VIEWER` |
| `/v1/admin/storage-secrets` (thêm, xem, sửa, xoá) | `FILE_ADMIN` |

Đường dẫn giữ như cũ. Khung phản hồi, mã lỗi và phân trang theo chuẩn Node.js, khác bản Java; chưa thấy
code nào trong các repo đang gọi nên không làm lớp tương thích.

**Bỏ:** `POST /v1/public/files/upload`, Redis, dashboard, storage-config, `GET /v1/storage-secrets`
(danh sách cho user). Collection `storage_config` để nguyên, không xoá.

## 6. Bên trong

- Module: `file` (upload, tải, quản lý file), `storage` (kho, secret). Pinata nằm ở `integrations/`, sau một
  interface để thêm kho khác không sửa nghiệp vụ.
- Collection `upload_file`, `upload_storage`, `storage_secret`, giữ tên trường hiện có.
- Metadata của kho giữ đủ các kiểu đang có: `CONFIG`, `RAW_TEXT`, `SECRET`, `BASIC_AUTH`, `KEYCLOAK_AUTH`.
- Giới hạn dung lượng một file đặt bằng biến cấu hình, mặc định 50 MB.
- Test cho service, repository và từng route (401, 403, 2xx); Pinata giả lập.

## 7. Chuyển đổi

1. **Secret cũ.** Bản Java mã hoá bằng core `0.0.44`, mã nguồn phần đó không còn trong repo core.
   `ai-agent-sdk-service` có hàm giải mã nhiều định dạng cũ, khả năng cao đọc được, nhưng chưa kiểm chứng.
   Kiểm trên một bản sao dữ liệu thật trước khi thay. Không đọc được thì nhập lại secret.
2. Sao lưu ba collection trước khi deploy.
3. Deploy đè lên service cũ. Secret tạo hoặc sửa bằng bản mới thì bản Java không đọc được, nên khi quay
   về bản Java phải khôi phục từ bản sao lưu.

## 8. Đề xuất của người viết, cần người duyệt xem lại

1. Bỏ hẳn upload công khai; upload và `/v1/download` bắt buộc đăng nhập.
2. Role theo quy chuẩn: `FILE_VIEWER` (xem file và kho, không xem secret), `FILE_ADMIN`, `FILE_SERVICE`; bỏ
   `FILE_STORAGE_*` trên Keycloak và web.
3. API admin không trả `secretValue` nữa (hiện trả bản mã).

## 9. Để người làm quyết

Thư viện multipart, tên biến cấu hình, mã lỗi, cách chia file code.

## 10. Việc nên làm ngay, không chờ bản mới

`cicd/k8s/.env.example` đặt `/v1/public/**` là công khai, gồm cả đường upload. Kiểm tra bản đang chạy;
nếu đúng vậy thì chặn đường `/v1/public/files/upload`.

## Bổ sung khi triển khai

Theo yêu cầu, phần nhận multipart nằm trong core lib (`withMultipart`, `core-web` 1.4.0). Upload ghi qua file tạm theo
stream và đẩy lên Pinata theo stream; 5 file 50 MB đồng thời dùng đỉnh khoảng 107 MB RAM.

## Hỗ trợ màn "Kho file" của dev-tool-web

| Web cần | file-mcrs |
|---|---|
| Cột dung lượng | lưu `file_size` khi upload, admin API trả `size`; file cũ không có |
| Người xem tải được file | `GET /v1/download/{id}` cho `FILE_VIEWER` |
| Thêm khoá cấu hình mới gửi `config: null` | nhận, coi là rỗng |
| Chỉ một kho mang nhãn "Mặc định" | đặt mặc định một kho đang bật thì bỏ cờ các kho cùng loại |

### Đã khớp sau đợt rà ngày 2026-12-24

file-mcrs (`e0ea2a5`):
- Secret không ở trạng thái `ACTIVE` thì không dùng được (`FILE_14`). Khác bản Java.
- Đổi kiểu dòng key mà để trống thì giữ giá trị cũ; đổi tên mà để trống thì từ chối (`FILE_12`).
- Không lưu dòng SECRET chưa chọn secret (`FILE_11`), BASIC_AUTH hay KEYCLOAK_AUTH thiếu cấu hình (`FILE_13`).
- `mimeType` khi tìm file nhận nhiều tiền tố cách nhau bằng dấu phẩy.

dev-tool-web: dịch mã lỗi `FILE_xx`; ô nhập cấu hình BASIC_AUTH, KEYCLOAK_AUTH; gợi ý để trống giữ key;
bắt chọn kho khi không có kho mặc định; không xem trước SVG; lùi trang khi trang cuối rỗng; chip "Tài liệu"
gồm `text/*`; người xem không thấy id secret; sửa câu xác nhận xoá kho.
