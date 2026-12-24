# Core Node.js: chọn realm theo đường dẫn

## Mục đích

Một service nhận token của nhiều realm, mỗi nhóm đường dẫn một realm, khai bằng env.
Ví dụ novel-reader-service: `/v1/internal/**` dùng realm quản trị (`develop_tool_realm`) để service admin gọi,
các đường còn lại dùng realm người đọc (`novel-reader`). API của người đọc không phải nằm dưới `/v1/public`
rồi tự kiểm token nữa.

Không làm: core Java; một đường dẫn nhận nhiều realm; đổi Keycloak.

## Các cách đã cân nhắc

| Cách | Được | Mất |
|---|---|---|
| **A. Khai bằng env (đã chọn)** | Đọc cấu hình là biết đường nào dùng realm nào; đổi không cần sửa code | Gõ sai đường dẫn thì rơi về realm mặc định |
| B. Khai trong code từng router | Không gõ sai đường dẫn | Đổi realm phải sửa code; core đổi nhiều hơn |
| Nhận token của mọi realm | Ít việc | Token người đọc qua được lớp xác thực của đường admin. Loại |

## Cấu hình

Biến hiện có giữ nguyên nghĩa và là **realm mặc định**. Thêm:

```
OAUTH2_ISSUER_URI=https://keycloak…/realms/novel-reader
OAUTH2_AUDIENCE=novel-reader-service
OAUTH2_FORWARDED_IDENTITY=false

SECURITY_REALMS=admin
SECURITY_REALM_ADMIN_ROUTES=/v1/internal/**
SECURITY_REALM_ADMIN_ISSUER_URI=https://keycloak…/realms/develop_tool_realm
SECURITY_REALM_ADMIN_AUDIENCE=novel-reader-service
SECURITY_REALM_ADMIN_FORWARDED_IDENTITY=true
```

`SECURITY_REALM_<TÊN>_ROUTES` nhận nhiều mẫu, cách nhau bằng dấu phẩy như `PUBLIC_ROUTES`:
`/v1/internal/**,/v1/admin/**`.

`SECURITY_REALMS` là danh sách tên realm phụ, cách nhau bằng dấu phẩy: core dựa vào đó để biết đọc bộ biến nào,
xét theo thứ tự nào, và báo lỗi khi một realm khai thiếu biến.

Không khai `SECURITY_REALMS` thì service chạy y như trước.

## Quy tắc

1. Thứ tự xét: `PUBLIC_ROUTES` (không cần token) → realm có `ROUTES` khớp, theo thứ tự khai trong `SECURITY_REALMS` → realm mặc định.
2. Token sai realm của đường dẫn đó thì 401.
3. **So đường dẫn realm không phân biệt hoa thường.** Express nhận `/V1/Internal/…` vào cùng router; nếu so phân biệt
   hoa thường thì đường admin viết hoa sẽ rơi về realm người đọc.
4. **`FORWARDED_IDENTITY`**: chỉ khi bật thì service account mới được gửi header `userId`/`username` thay cho danh tính
   trong token. Core nhận diện service account bằng tên bắt đầu `service-account-`; ở realm cho người dùng tự đăng ký,
   ai đó đặt tên như vậy sẽ giả được người khác. Vì thế realm người đọc phải tắt. Mặc định `true` để service cũ không đổi.
   Realm tắt cờ này cũng không có service account nào: `isServiceAccount` luôn `false` (thêm sau khi soát code).
5. Khai sai thì service không lên: tên realm trong `SECURITY_REALMS` thiếu `ROUTES`, `ISSUER_URI` hoặc `AUDIENCE`;
   `ROUTES` sai mẫu (cùng cú pháp `PUBLIC_ROUTES`, bắt đầu `/v1/`).
   Biến `SECURITY_REALM…` mà không realm đã khai nào đọc tới (gõ sai) cũng làm service không lên.
6. `request.authContext.realm` ghi tên realm đã xác thực (`default` hoặc tên đã khai).

## Cổng vào nằm trong core, sau này chuyển lên gateway

Ba việc "đường này có cần token không, dùng realm nào, token đúng không" nằm trong **một khối riêng**, là package mới
`core-gateway`:

- Vào: phương thức, đường dẫn, header `Authorization`, cấu hình ở trên. Ra: danh tính (`authContext`, có `realm`) hoặc 401.
- Không phụ thuộc `core-starter` hay code của service; `core-starter` chỉ gắn nó vào trước router.
- Service chỉ đọc `request.authContext`, không biết ai đã kiểm token.

Khi có gateway thật:

1. Chép bảng đường dẫn → realm sang cấu hình gateway (hoặc dựng gateway Node dùng luôn `core-gateway`).
2. Gateway chuyển nguyên header `Authorization` xuống service. Service vẫn kiểm token như cũ, không phải sửa gì.

Làm bây giờ: chỉ phần kiểm token. **Không** làm chuyển tiếp request (ingress đang làm), và không làm chế độ service tin
header danh tính do gateway gửi: muốn bỏ kiểm token ở service thì phải chặn được mọi đường vào ngoài gateway, sẽ thiết kế
khi có gateway.

## Thay đổi ở từng nơi

- **develop-tool-nodejs-core-lib** (`core-gateway` mới, `core-security`, `core-starter`): cấu hình, chọn validator theo đường dẫn, test 401/200
  cho từng cặp realm–đường dẫn, kể cả viết hoa. Bản 1.3.0.
- **novel-reader-service**: lên core 1.3.0 (đang 1.1.0, nên nhận cả thay đổi của 1.2.0); `me/state` thành
  `PUT /v1/me/state`, bỏ phần tự kiểm token và biến `READER_ISSUER_URI`/`READER_AUDIENCE`; cập nhật `config.env`;
  ingress thêm `/v1/me`. `/v1/internal` không mở ra ingress.
- **novel-convert-web**: gọi `/v1/me/state` (sync service và proxy của máy chủ web).

## Thứ tự triển khai

Publish core → service → web, mỗi bước merge vào `master`/`main` khi được duyệt. Giữa lúc service đã lên mà web chưa,
đồng bộ tủ truyện của người đăng nhập trả lỗi; đọc truyện không bị ảnh hưởng.

## Người làm tự quyết

Tên lớp và cách tổ chức trong core.
