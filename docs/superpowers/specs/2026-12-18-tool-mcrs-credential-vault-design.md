# tool-mcrs: kho lưu tài khoản (trang web, tài khoản, mật khẩu, 2FA) - Design Spec

Ngày: 2026-12-18 · Trạng thái: chờ duyệt · Liên quan: `2026-12-16-tool-mcrs-token-clients-api-design.md` (BE token, đã duyệt), `2026-12-16-tool-mcrs-web-connection-design.md` (FE token, đã duyệt)

## 1. Ý định

Chủ dự án muốn gom các tài khoản đăng nhập (trang web, tên tài khoản, mật khẩu, khóa 2FA) vào một chỗ, **chỉ để tra cứu** trên web dev-tool. Không có service nào khác lấy dữ liệu này để tự đăng nhập.

## 2. Mục tiêu, ngoài phạm vi, điều không được xảy ra

**Mục tiêu**
- Thêm, sửa, xóa, tìm kiếm tài khoản; xem mật khẩu; xem mã 2FA hiện tại (6 số, có đếm ngược).
- Mật khẩu, khóa 2FA và ghi chú được mã hóa khi lưu.

**Ngoài phạm vi**
- API cho service khác (`/v1/internal`), tự điền mật khẩu vào trang khác, trình duyệt mở rộng.
- Xuất toàn bộ ra file, nhập từ file, chia sẻ theo người dùng, lịch sử thay đổi mật khẩu.
- Xoay khóa mã hóa tự động (chỉ có hỗ trợ dữ liệu nhiều phiên bản khóa, xem 6.2).
- Sao lưu MongoDB (hạ tầng chịu).

**Điều không được xảy ra (kể cả khi chạy đúng)**
- Mật khẩu, khóa 2FA, ghi chú nằm ở danh sách, log, audit, URL, storage trình duyệt, hay thông báo lỗi.
- Khóa mã hóa nằm trong repo, ConfigMap, image hay log.
- Người không có `TOOL_ADMIN` thấy được dù chỉ tên tài khoản.

## 3. Ràng buộc

- Node.js/TypeScript, Express 5, zod 4; theo rule Node: `modules/<nghiệp vụ>/{api,application,domain,infrastructure}`, `integrations/` mới được import thư viện ngoài, lỗi theo `ToolErrorCode`, quyền theo `Permissions.ts`.
- `core-mongo`, `core-security` chưa phát hành: dùng driver `mongodb` trong `integrations/mongo` và `JwtVerifier` tạm (xem spec token-clients 6.1), sau này thay bằng core mà không đổi router.
- Rule deploy: Secret tách khỏi ConfigMap, không commit giá trị bí mật.
- Rule Keycloak: role có tiền tố `TOOL_`, không dùng tài khoản admin Keycloak.
- **Phụ thuộc:** dùng lại phần xác thực JWT, `Permissions`, rate limit, audit, xử lý lỗi của spec token-clients. Plan phải làm phần nền đó trước, rồi mới tới kho tài khoản.

## 4. Các cách đã cân nhắc

| Cách | Ưu | Nhược | Kết quả |
|---|---|---|---|
| **MongoDB + mã hóa từng trường** | Hợp với dự án (trade-bot-mcrs dùng Mongo), tìm kiếm được | Cần database và tài khoản Mongo riêng; mất khóa là mất dữ liệu | **Chủ dự án chọn** |
| PostgreSQL | Có ràng buộc quan hệ | Dự án không dùng Postgres cho service Node, thêm driver | Loại |
| File hoặc K8s Secret | Không cần DB | Không tìm kiếm, mỗi lần sửa phải deploy | Loại |

## 5. Dữ liệu (collection `credentials`, database `tool_mcrs`)

| Trường | Kiểu | Ghi chú |
|---|---|---|
| `_id` | ObjectId | |
| `title` | string ≤ 120, tùy chọn | Tên gợi nhớ |
| `site` | string ≤ 253 | Giá trị người dùng nhập, dùng để hiển thị |
| `siteKey` | string | Host chuẩn hóa chữ thường (bỏ `https://`, `www.`, đường dẫn), dùng để tìm kiếm và chống trùng |
| `username` | string ≤ 254 | Để chữ thường khi tìm (`usernameKey`), giữ nguyên khi hiển thị |
| `password` | `EncryptedField` | Bắt buộc |
| `totp` | `EncryptedField`, tùy chọn | Bản mã hóa của JSON `{secret, digits, period, algorithm}` |
| `note` | `EncryptedField`, tùy chọn | Không tìm kiếm trên ghi chú |
| `createdAt`, `updatedAt`, `createdBy`, `updatedBy` | | Người dùng lấy từ JWT, không nhận từ body |
| `version` | int | Khóa lạc quan khi sửa |

`EncryptedField = { keyId, iv, tag, ciphertext }` (base64). AES-256-GCM, IV ngẫu nhiên 12 byte mỗi lần ghi, **AAD = `<_id>:<tên trường>`** để không thể tráo bản mã giữa trường hoặc bản ghi.

Chỉ mục: duy nhất `(siteKey, usernameKey)`; chỉ mục tìm kiếm `siteKey`, `usernameKey`, `updatedAt`.

## 6. Bảo mật

### 6.1 Khóa
- Secret `tool-mcrs-secret` thêm: `VAULT_KEYS` (JSON `{ "<keyId>": "<base64 32 byte>" }`) và `MONGODB_URI` (có tài khoản Mongo chỉ có quyền `readWrite` trên `tool_mcrs`).
- ConfigMap thêm: `VAULT_ACTIVE_KEY_ID`, `MONGODB_DB=tool_mcrs`.
- Khởi động thất bại (fail-fast, chỉ nêu tên biến, không in giá trị) nếu: thiếu biến, khóa không giải mã thành đúng 32 byte, `VAULT_ACTIVE_KEY_ID` không có trong `VAULT_KEYS`, hoặc không kết nối được Mongo.
- Ghi mới dùng khóa active; đọc dùng `keyId` của bản ghi, nên thêm khóa mới mà vẫn đọc được dữ liệu cũ.

### 6.2 Xoay khóa
Hỗ trợ dữ liệu nhiều phiên bản khóa; script xoay (đọc bằng khóa cũ, ghi lại bằng khóa mới) là việc riêng, ngoài plan này.

### 6.3 Quyền và audit
- **Mọi endpoint kho tài khoản cần `TOOL_ADMIN`** (không dùng `TOOL_VIEWER`, vì tên tài khoản cũng nhạy cảm). Không tạo role mới.
- Audit một dòng log có cấu trúc cho: tạo, sửa, xóa, xem mật khẩu, xem mã 2FA. Gồm `event`, `actor` (sub + username), `credentialId`, `siteKey`, `result`, `requestId`, thời điểm. **Không** có username của tài khoản, mật khẩu, khóa, mã 2FA.
- Mọi response `Cache-Control: no-store`. Rate limit: xem mật khẩu và mã 2FA 20 lần/phút/người, còn lại 60 lần/phút.
- Body tối đa 16 KB. Mọi đầu vào qua zod; `id` phải là ObjectId hợp lệ, sai thì 404.

## 7. API (`/v1/admin/credentials`, qua ingress `/tool-mcrs/v1/admin/credentials`)

| Method | Path | Mô tả |
|---|---|---|
| GET | `/credentials?q=&page=0&size=20` | Danh sách phân trang, tìm theo `siteKey`/`usernameKey`/`title`. Trả: `id, title, site, username, hasTotp, updatedAt`. Không có trường bí mật. |
| POST | `/credentials` | Tạo. Body: `title?, site, username, password, totp?, note?`. `totp` nhận khóa base32 hoặc URI `otpauth://`. |
| GET | `/credentials/{id}` | Chi tiết không bí mật: thêm `hasNote`, `createdAt`, `createdBy`, `version`. |
| PUT | `/credentials/{id}` | Sửa theo `version`. Trường bí mật bỏ trống = giữ nguyên; gửi `null` cho `totp`/`note` = xóa. Lệch `version` → 409. |
| DELETE | `/credentials/{id}` | Xóa hẳn. |
| GET | `/credentials/{id}/password` | `{ "password": "..." }`, có audit. |
| GET | `/credentials/{id}/note` | `{ "note": "..." }`, có audit. |
| GET | `/credentials/{id}/totp` | `{ "code": "123456", "secondsRemaining": 17, "period": 30 }`, có audit. Không bao giờ trả khóa gốc. |

Lỗi mới (cùng định dạng `ErrorResponse`): `TOOL_04` không tìm thấy (404), `TOOL_05` trùng `(siteKey, username)` hoặc sai `version` (409), `TOOL_06` MongoDB không khả dụng (503), `TOOL_07` giải mã thất bại do khóa sai hoặc dữ liệu hỏng (500, thông điệp chung, không lộ chi tiết).

## 8. Giao diện (dev-tool-web, feature `tool-mcrs`)

- Trang mới `/tool-mcrs/credentials`, mục menu "Tài khoản" cạnh "Kết nối và token". Quyền `TOOL_VAULT_READ` ánh xạ từ role `TOOL_ADMIN`.
- Bố cục theo rule FE: `app-page-shell`, `app-filter-panel` (ô tìm), `app-table` (Trang web, Tài khoản, 2FA, Cập nhật; thẻ trên mobile), `app-drawer` để thêm/sửa, `app-dialog` xác nhận xóa. Không import `primeng/*` trực tiếp.
- Hành động từng dòng: Sao chép tài khoản, Hiện/Ẩn mật khẩu, Sao chép mật khẩu, Hiện mã 2FA (đếm ngược, tự đổi khi hết 30 giây), Sửa, Xóa.
- Giá trị bí mật chỉ nằm trong bộ nhớ của store: tự ẩn sau 30 giây, xóa khi rời trang hoặc khi tab bị ẩn từ 30 giây trở lên, không vào localStorage/sessionStorage/URL/log. Mật khẩu hiện trong ô `type=password` có nút hiện, không hiển thị trong danh sách.
- i18n vi/en trong file `core/i18n/features/tool-mcrs.i18n.json`; responsive 375 và 1440.

## 9. Kiểm thử

- **Domain/mã hóa:** chuẩn hóa `siteKey`; mã hóa và giải mã khứ hồi; bản mã bị tráo sang trường hoặc bản ghi khác thì giải mã thất bại (AAD); khóa cũ vẫn đọc được; khóa sai độ dài bị từ chối lúc khởi động; mã TOTP đúng với vector kiểm thử chuẩn RFC 6238 và với URI `otpauth://` có `digits/period`.
- **Service:** audit đúng sự kiện và không chứa giá trị bí mật; sửa bỏ trống giữ nguyên bí mật; lệch `version` → 409; trùng → 409.
- **Router:** mỗi route có test 401, 403 (`TOOL_VIEWER` bị chặn), 2xx; `id` sai → 404; `Cache-Control: no-store`; 429; danh sách không chứa trường bí mật; chuỗi mật khẩu mẫu không xuất hiện trong log.
- **Tích hợp Mongo:** dùng MongoDB thật hoặc `mongodb-memory-server` cho chỉ mục duy nhất và phân trang.
- **FE:** unit cho mapper, API, store (tự ẩn 30 giây, tab ẩn, không ghi storage); component; E2E ở 375 và 1440 với API giả.

## 10. Việc cần làm phía quản trị (tôi không làm được)

1. Tạo database `tool_mcrs` và tài khoản MongoDB chỉ có `readWrite` trên đó.
2. Sinh khóa 32 byte ngẫu nhiên, thêm `VAULT_KEYS` và `MONGODB_URI` vào `tool-mcrs-secret`; **giữ một bản sao khóa ở nơi an toàn khác**, mất khóa là mất toàn bộ mật khẩu đã lưu.
3. Role `TOOL_ADMIN` và audience `tool-mcrs` cho client `develop_tool_web` (đã nêu ở spec token-clients).
4. Có sao lưu định kỳ cho MongoDB.

## 11. Các lựa chọn tôi tự quyết (chủ dự án có thể sửa)

- Mọi endpoint kho cần `TOOL_ADMIN`, không có mức chỉ-xem.
- Ghi chú cũng được mã hóa, nên không tìm theo ghi chú.
- Mã 2FA tính ở server; khóa gốc 2FA không bao giờ trả về.
- Readiness của service tính cả kết nối MongoDB (thiếu Mongo thì service not-ready, kể cả phần token).
- Xóa là xóa hẳn, không có thùng rác.
- Audit chỉ ở dạng log có cấu trúc, như spec token-clients.

## 12. Đối chiếu checklist

Rule Node 2.2 (cấu trúc module), 12.1 (auth, `/v1/admin`, rate limit, fail-closed), 12.4 (readiness), 4.4 (REST); Keycloak (role có tiền tố, không admin Keycloak); Deploy K8s (Secret tách ConfigMap, không commit bí mật); FE (shared UI, i18n, responsive, test). Mục 12 của rule cấu trúc sẽ được đối chiếu lại ở plan.
