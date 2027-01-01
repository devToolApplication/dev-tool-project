# Thiết kế: proxy-service (web proxy chạy hoàn toàn trên trình duyệt)

- Ngày: 2027-01-01
- Trạng thái: **đã duyệt** (2027-01-01); sau đó sửa mục 5.5 và ghi license ở mục 8
- Repo chạm tới: `services/proxy-service` (submodule mới), `infra/server-install` (manifest k8s), repo gốc (`.gitmodules`, `.gitignore`).

## 1. Ý định

Desktop của người dùng không SSH được, chỉ ra ngoài bằng HTTP/HTTPS tới domain, và một số trang, domain bị chặn. Người dùng muốn đi qua một proxy trên server của mình để vào web, tải file và chuyển tiếp API tới máy đích. **Desktop không cài thêm gì. Proxy chỉ làm trung gian, không lưu thông tin.**

Thế nào là xong, làm từ chính desktop đó:

1. Mở được một trang đang bị chặn và đọc, bấm liên kết bình thường.
2. Dán link file, tải về được file 1 GB; đứt giữa chừng thì tải tiếp được nếu máy đích hỗ trợ `Range`.
3. Gọi một API bên ngoài qua proxy bằng `curl`/Postman/code sẵn có, chỉ đổi base URL, nhận đúng response như gọi thẳng.

## 2. Mục tiêu, không mục tiêu, điều không được xảy ra

**Mục tiêu:** duyệt web, tải file, chuyển tiếp API HTTP/HTTPS (kể cả SSE).

**Không mục tiêu**
- Không đăng nhập, không tài khoản, không giới hạn IP.
- Không database, không lịch sử, không log truy cập.
- Không phải HTTP/SOCKS proxy để điền vào cài đặt mạng; không cài gì trên desktop.
- Không cam kết mọi trang đều chạy: trang ngân hàng, đăng nhập Google, video có DRM có thể lỗi.
- Không chuyển tiếp WebSocket qua API forward, không có màn gửi request kiểu Postman, không ẩn danh.

**Điều không được xảy ra**
- Người không có link bí mật dùng được proxy.
- Proxy bị dùng để gọi vào dịch vụ nội bộ của cụm hay chính server.
- URL đích, header hoặc nội dung bị ghi lại trên server.

## 3. Ràng buộc

- Desktop chỉ dùng được HTTPS cổng 443 tới domain.
- Desktop vào được domain `nip.io` và dùng được WebSocket (người dùng xác nhận 2027-01-01).
- Chạy trên cụm k8s hiện có (3 node), sau ingress-nginx.
- Server phải tự vào được các trang bị chặn (chưa kiểm tra).
- Service worker cần HTTPS với chứng chỉ được trình duyệt tin (chưa kiểm tra).

## 4. Các cách đã cân nhắc

| Cách | Nội dung | Đánh đổi |
|---|---|---|
| A. Đường hầm qua HTTPS bằng `gost` | Chạy một file trên desktop, công cụ trỏ vào `127.0.0.1` | Không phải viết code, mọi trang chạy đúng; nhưng desktop phải chạy file lạ |
| B. Tự viết đường hầm | Như A, code riêng | Phải bảo trì cả hai đầu |
| **C. Trang web proxy** (**đã chọn**) | Mở domain, dùng ngay trên trình duyệt | Không cài gì; một số trang sẽ lỗi |

Người dùng chọn C (2027-01-01) vì không muốn cài thêm gì trên desktop.

**Bộ máy duyệt web bên trong C** (người thiết kế chọn):

| Lựa chọn | Đánh đổi |
|---|---|
| **Scramjet** (proxy dùng service worker, mã nguồn mở) (**chọn**) | Nhẹ cho server, TLS đi thẳng từ trình duyệt tới trang đích; một số trang vẫn lỗi, dự án còn thay đổi nhiều |
| Tự viết lại HTML/link ở server | Chỉ chạy được trang đơn giản |
| Trình duyệt chạy trên server, truyền hình về (Neko, KasmVNC) | Trang gần như không lỗi; tốn nhiều CPU/RAM, thao tác trễ, tải file phải qua thêm một bước |

Nếu Scramjet lỗi quá nhiều trên các trang cần dùng, phương án thay là trình duyệt trên server, chỉ cho phần duyệt web.

**Cách chặn người lạ**

| Lựa chọn | Quyết định |
|---|---|
| Đăng nhập Keycloak + key cá nhân | Người dùng bỏ: proxy không cần tài khoản hay lưu dữ liệu |
| Chỉ cho IP của người dùng | Người dùng bỏ: không muốn giới hạn IP |
| Mở hoàn toàn | Không làm: người lạ sẽ dùng server để tấn công, lừa người khác |
| **Link bí mật** (**đã chọn**) | Không phải đăng nhập; ai có link thì dùng được |

## 5. Thiết kế

### 5.1. Link bí mật

- Một chuỗi ngẫu nhiên dài (≥ 32 ký tự) nằm trong Secret k8s. Đổi Secret là link cũ hết dùng.
- Trình duyệt: mở `https://proxy.<domain>/<bí-mật>/` một lần (nên bookmark). Server đặt cookie `HttpOnly`, `Secure`, `SameSite=Lax` sống 30 ngày, rồi chuyển về `/`. Cookie mang chữ ký sinh từ bí mật, không chứa bí mật.
- `curl`, code, Postman: bí mật nằm ngay trong base URL (mục 5.4), không cần header.
- Không có link hoặc cookie hợp lệ thì mọi đường dẫn trả **404**.
- Bí mật nằm ở path, không nằm ở tên miền, để không lộ qua DNS.
- Giao diện không hiển thị lại bí mật, để trang lạ duyệt qua proxy không đọc được.

### 5.2. Người dùng thấy gì

```
┌ proxy.<domain> ─────────────────────────────────┐
│ Mở web    [ https://...                ] [ Mở ]  │
│ Tải file  [ https://...                ] [ Tải ] │
└──────────────────────────────────────────────────┘
```

Một trang, dùng được trên điện thoại, có tiếng Việt và tiếng Anh. Đặt trong chính proxy-service, không nằm trong `dev-tool-web`.

### 5.3. Duyệt web và tải file

- Duyệt web: service worker Scramjet viết lại request và đẩy qua WebSocket (giao thức Wisp) về server; server nối TCP tới đích sau khi qua kiểm tra ở 5.5. HTTPS mã hoá từ trình duyệt tới trang đích.
- Mọi trang duyệt qua proxy dùng chung một origin, nên **một trang xấu có thể đọc dữ liệu đăng nhập của trang khác** đã mở qua proxy. Trang chủ ghi rõ: không đăng nhập ngân hàng, tài khoản chính.
- Tải file: `GET /download?url=...` (cần cookie), server truyền thẳng, không ghi đĩa, chuyển tiếp `Range`, luôn trả `Content-Disposition: attachment` và `X-Content-Type-Options: nosniff`.

### 5.4. Chuyển tiếp API

```
ANY https://proxy.<domain>/<bí-mật>/fwd/https/api.example.com/v1/x?q=1
```

- Đổi base URL thành `https://proxy.<domain>/<bí-mật>/fwd/https/api.example.com` là dùng được.
- Giữ nguyên method, body, `Authorization` và các header khác; bỏ cookie của proxy, `Referer` trỏ về proxy, header hop-by-hop.
- Response truyền thẳng, bỏ `Set-Cookie`, thêm `Content-Security-Policy: sandbox` để HTML trả về không chạy script trên domain proxy.
- Body gửi lên tối đa 50 MB.

### 5.5. Chặn đích nội bộ

Áp dụng giống nhau cho duyệt web, tải file và forward:

- Phân giải DNS rồi chặn loopback, private, link-local, CGNAT, dải pod/service của cụm và IP của các node.
- Nối đúng IP đã kiểm tra; kiểm tra lại ở mỗi lần redirect.
- Muốn tới một máy nội bộ thì khai báo trong `ALLOWED_INTERNAL_TARGETS` (`host:port`). Mặc định rỗng.
- Duyệt web không bao giờ tới đích nội bộ, kể cả có trong allowlist, và không mở được URL gõ thẳng bằng IP.
- Không có lớp NetworkPolicy: cụm chạy Flannel, không thi hành NetworkPolicy, nên đây là lớp chặn duy nhất.

### 5.6. Không lưu gì

- Không database, không ghi file.
- Tắt access log của ingress cho domain này (`enable-access-log: "false"`), vì URL chứa bí mật và địa chỉ đích.
- Service chỉ log lỗi khởi động và lỗi nội bộ, không kèm URL, header, body.
- Giới hạn số kết nối đồng thời đếm trong bộ nhớ.

### 5.7. Kỹ thuật

- Node.js 24, TypeScript, Express 5; cấu trúc `modules/{gate, browse, download, forward}`, thư viện ngoài chỉ nằm trong `integrations/`.
- Một Deployment, một replica, ghim vào node vào được trang bị chặn. Probe ở cổng riêng, không ra ingress.
- Ingress một host, path `/`, bật WebSocket, tắt buffering, timeout đọc dài, `proxy-body-size` 50m.

## 6. Thứ tự làm

1. **Kiểm tra trước khi viết:** từ các node của cụm, vào được trang bị chặn; domain có chứng chỉ được tin. Không được thì dừng và xem lại thiết kế.
2. Cổng link bí mật và chặn đích nội bộ.
3. Tải file và forward.
4. Duyệt web.

## 7. Test

- Không link/cookie → 404; link đúng → 2xx; cookie giả → 404.
- Chặn đích nội bộ: IP private, IPv6, DNS trỏ về nội bộ, redirect về nội bộ, IP node.
- Không có URL đích hay bí mật trong log.
- E2E Playwright: mở trang thử, tải file có `Range`, forward một API thử.

## 8. Để người làm quyết

Bố cục trang, giới hạn kết nối, kích thước pod. Phiên bản thư viện đã ghim trong plan; license: Scramjet và libcurl-transport là AGPL-3.0, wisp-js là LGPL-3.0.

## 9. Chỗ lệch chuẩn của dự án

| Chuẩn | Lệch | Lý do |
|---|---|---|
| Phân quyền Keycloak, test 401/403/2xx (`be-keycloak-authorization-rules.md`) | Không dùng Keycloak; chặn bằng link bí mật, test 404/2xx | Người dùng không muốn đăng nhập hay lưu thông tin |
| "Không dùng static API token" (rule Node 12.1) | Link bí mật là token tĩnh | Như trên |
| Dùng core lib Node 1.x, log tập trung | Không dùng core-security; không log request | Không có đăng nhập; yêu cầu không lưu gì |
| Ingress dùng path `/<service>` trên host chung | Host riêng, path `/` | Service worker cần toàn quyền domain |

## 10. Việc kèm theo

- Tạo repo `devToolApplication/proxy-service`, thêm submodule.
- Xoá dòng `proxy-service/` trong `.gitignore` (đang chặn cả `services/proxy-service/`).
