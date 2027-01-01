# Thiết kế: proxy-service (web proxy chạy hoàn toàn trên trình duyệt)

- Ngày: 2027-01-01
- Trạng thái: **chờ duyệt**
- Repo chạm tới: `services/proxy-service` (submodule mới), `infra/server-install` (client, role, group Keycloak, manifest k8s), repo gốc (`.gitmodules`, `.gitignore`).

## 1. Ý định

Desktop của người dùng không SSH được, chỉ ra ngoài bằng HTTP/HTTPS tới domain, và một số trang, domain bị chặn. Người dùng muốn đi qua một proxy trên server của mình để vào web, tải file và chuyển tiếp API tới máy đích. **Desktop không cài thêm gì.**

Thế nào là xong, làm từ chính desktop đó:

1. Mở được một trang đang bị chặn và đọc, bấm liên kết bình thường.
2. Dán link file, tải về được file 1 GB; đứt giữa chừng thì tải tiếp được nếu máy đích hỗ trợ `Range`.
3. Gọi một API bên ngoài qua proxy bằng `curl`/Postman/code sẵn có, nhận đúng response như gọi thẳng.

## 2. Mục tiêu, không mục tiêu, điều không được xảy ra

**Mục tiêu:** duyệt web, tải file, chuyển tiếp API HTTP/HTTPS (kể cả SSE); đăng nhập bắt buộc; log truy cập.

**Không mục tiêu (bản đầu)**
- Không phải HTTP/SOCKS proxy để điền vào cài đặt mạng của trình duyệt.
- Không cài app, extension hay chứng chỉ trên desktop.
- Không cam kết mọi trang đều chạy: trang ngân hàng, đăng nhập Google, video có DRM có thể lỗi.
- Không chuyển tiếp WebSocket qua API forward, không có màn gửi request kiểu Postman, không ẩn danh.
- Không đặt giao diện trong `web/dev-tool-web` (lý do ở mục 5.1).

**Điều không được xảy ra**
- Người lạ dùng được proxy.
- Trang duyệt qua proxy lấy được phiên đăng nhập, key hoặc token của người dùng.
- Proxy bị dùng để gọi vào dịch vụ nội bộ của cụm hay chính server.
- Log chứa nội dung, header, query string hoặc mật khẩu.

## 3. Ràng buộc

- Desktop chỉ dùng được HTTPS cổng 443 tới domain.
- Chạy trên cụm k8s hiện có, sau ingress-nginx.
- Theo `backend-nodejs-coding-rules.md`, `be-keycloak-authorization-rules.md`, `deployment-k8s-rules.md`. Chỗ lệch ghi ở mục 9.
- Desktop vào được domain `nip.io` và dùng được WebSocket (người dùng xác nhận 2027-01-01).
- Server phải tự vào được các trang bị chặn (chưa kiểm tra).

## 4. Các cách đã cân nhắc

| Cách | Nội dung | Đánh đổi |
|---|---|---|
| A. Đường hầm qua HTTPS bằng `gost` | Chạy một file trên desktop, công cụ trỏ vào `127.0.0.1` | Không phải viết code, mọi trang chạy đúng; nhưng desktop phải chạy file lạ |
| B. Tự viết đường hầm | Như A, code riêng | Kiểm soát quyền, log; phải bảo trì cả hai đầu |
| **C. Trang web proxy** (**đã chọn**) | Mở domain, dùng ngay trên trình duyệt | Không cài gì; một số trang sẽ lỗi |

Người dùng chọn C (2027-01-01) vì không muốn cài thêm gì trên desktop.

**Bộ máy duyệt web bên trong C** (người thiết kế chọn, sửa được khi duyệt):

| Lựa chọn | Đánh đổi |
|---|---|
| **Scramjet** (proxy dùng service worker, mã nguồn mở) (**chọn**) | Nhẹ cho server, TLS đi thẳng từ trình duyệt tới trang đích; một số trang vẫn lỗi, dự án còn thay đổi nhiều |
| Tự viết lại HTML/link ở server | Chỉ chạy được trang đơn giản |
| Trình duyệt chạy trên server, truyền hình về (Neko, KasmVNC) | Trang gần như không lỗi; tốn nhiều CPU/RAM, thao tác trễ, tải file phải qua thêm một bước |

Nếu Scramjet lỗi quá nhiều trên các trang người dùng cần, phương án thay là trình duyệt trên server, chỉ cho phần duyệt web.

## 5. Thiết kế

### 5.1. Hai domain, một service

```
Desktop (chỉ trình duyệt / curl có sẵn)
   │ HTTPS 443
   ├── proxy.<domain>    đăng nhập, tải file, forward API, quản lý key, xem log
   └── browse.<domain>   chỉ chạy trang duyệt qua proxy (WebSocket về server)
                │
         proxy-service ──► internet
```

Trang lạ duyệt qua proxy chạy JavaScript trên `browse.<domain>`. Tách domain để nó không đọc được phiên, key và token nằm ở `proxy.<domain>`. Cũng vì vậy giao diện không đặt trong `dev-tool-web`.

Domain lấy từ cấu hình. Mặc định dùng domain `nip.io` của cụm (desktop vào được). Nếu có thêm domain riêng thì nên để `browse` ở một domain gốc khác hẳn.

### 5.2. Người dùng thấy gì

```
┌ proxy.<domain> ──────────────────────── lambro ▾ ┐
│ Mở web    [ https://...                ] [ Mở ]  │
│ Tải file  [ https://...                ] [ Tải ] │
│ API key   [+ Tạo key]                            │
│   postman   hết hạn 01/04      [ Thu hồi ]       │
│ Lịch sử   09:12  example.com:443   200   1,2 MB  │
└──────────────────────────────────────────────────┘
```

Giao diện dùng được trên điện thoại, có tiếng Việt và tiếng Anh.

### 5.3. Đăng nhập và quyền

- Đăng nhập Keycloak (client public mới `proxy-web`, PKCE, audience `proxy-service`). Trang đổi access token lấy cookie phiên `HttpOnly`, `Secure`, sống 8 giờ; token không lưu vào `localStorage`.
- Role: `PROXY_OPERATOR` (duyệt, tải, forward, quản lý key của mình), `PROXY_ADMIN` (thêm: xem log mọi người, thu hồi key bất kỳ), `PROXY_VIEWER` (chỉ xem lịch sử của mình). `ADMIN ⊃ OPERATOR ⊃ VIEWER`.
- Sang `browse`: `proxy` cấp vé dùng một lần, sống 60 giây; `browse` đổi vé lấy cookie riêng, chỉ dùng được cho việc duyệt web.
- Mọi request thay đổi dữ liệu dùng cookie phải có `Origin` đúng `proxy.<domain>`.

### 5.4. Duyệt web

- Trang `browse` cài service worker Scramjet; service worker viết lại request và đẩy qua WebSocket (giao thức Wisp) về server.
- Server chỉ nối TCP tới `host:port` sau khi qua kiểm tra ở 5.7. HTTPS được mã hoá từ trình duyệt tới trang đích, server không đọc được.
- Mọi trang duyệt qua proxy dùng chung một origin, nên **một trang xấu có thể đọc dữ liệu đăng nhập của trang khác** đã mở qua proxy. Trang `browse` ghi rõ: không đăng nhập ngân hàng, tài khoản chính.

### 5.5. Tải file

- `POST /v1/downloads` nhận URL, trả link tải có chữ ký, sống 1 giờ. `GET` link đó để tải, chỉ cần link, không cần cookie.
- Server truyền thẳng, không lưu đĩa; chuyển tiếp `Range`.
- Luôn trả `Content-Disposition: attachment`, `Content-Type: application/octet-stream`, `X-Content-Type-Options: nosniff`.

### 5.6. Chuyển tiếp API

```
ANY https://proxy.<domain>/v1/fwd/https/api.example.com/v1/x?q=1
    X-Proxy-Key: <key>
```

- Đổi base URL thành `https://proxy.<domain>/v1/fwd/https/api.example.com` là dùng được.
- Giữ nguyên method, body, `Authorization` và các header khác; bỏ `X-Proxy-Key`, cookie của proxy, header hop-by-hop. Response được truyền thẳng, bỏ `Set-Cookie`.
- **Chỉ nhận key, không nhận cookie**, để trang lạ không gọi được `/v1/fwd` bằng phiên đăng nhập.
- Key tạo trên giao diện, hiện một lần, lưu dạng hash, mặc định hết hạn sau 90 ngày, thu hồi được, chỉ dùng cho `/v1/fwd`. Người bị gỡ role trong Keycloak vẫn dùng được key cho tới khi hết hạn hoặc `PROXY_ADMIN` thu hồi.
- Body gửi lên tối đa 50 MB.

### 5.7. Chặn đích nội bộ

Áp dụng giống nhau cho duyệt web, tải file và `/v1/fwd`:

- Phân giải DNS rồi chặn loopback, private, link-local, CGNAT, dải pod/service của cụm và IP public của chính server (các NodePort mở trên đó).
- Nối đúng IP đã kiểm tra; kiểm tra lại ở mỗi lần redirect.
- Muốn tới một máy nội bộ thì khai báo trong `ALLOWED_INTERNAL_TARGETS` (`host:port`). Mặc định rỗng.
- NetworkPolicy chặn egress tới dải nội bộ làm lớp thứ hai (vẫn cho MongoDB và Keycloak).

### 5.8. Log và giới hạn

- Mỗi lượt: người dùng, thời điểm, loại (`browse`/`download`/`forward`), `host:port`, mã trạng thái nếu biết, số byte, thời gian. Giữ 30 ngày (TTL index MongoDB). Duyệt web chỉ biết `host:port`.
- Giới hạn số kết nối đồng thời mỗi người dùng và tần suất mỗi key.

### 5.9. Kỹ thuật

- Node.js 24, TypeScript, Express 5, MongoDB; cấu trúc `modules/{access, browse, download, forward, audit}`, thư viện ngoài chỉ nằm trong `integrations/`.
- Một Deployment, một replica. Ingress hai host, path `/`, bật WebSocket, tắt buffering, timeout đọc dài, `proxy-body-size` 50m.

## 6. Thứ tự làm

1. **Kiểm tra trước khi viết tiếp:** từ server vào được trang bị chặn. Không được thì dừng và xem lại thiết kế.
2. Đăng nhập, quyền, chặn đích nội bộ, log.
3. Tải file và `/v1/fwd`.
4. Duyệt web.

## 7. Test

- Unit cho domain và service; mỗi endpoint có test 401 / 403 / 2xx.
- Chặn đích nội bộ: IP private, IPv6, DNS trỏ về nội bộ, redirect về nội bộ, IP public của server.
- `/v1/fwd` từ chối cookie; trang ở `browse` không gọi được API của `proxy`.
- E2E Playwright: mở trang thử, tải file có `Range`, forward một API thử.

## 8. Để người làm quyết

Phiên bản Scramjet và thư viện Wisp (ghim bản ổn định, kiểm tra license), bố cục trang, con số giới hạn kết nối và tần suất, kích thước pod.

## 9. Chỗ lệch chuẩn của dự án

| Chuẩn | Lệch | Lý do |
|---|---|---|
| "Không dùng static API token" (rule Node 12.1) | `/v1/fwd` dùng key cá nhân | Token Keycloak sống 5 phút và chiếm header `Authorization` mà API đích cần; `curl`, code khó dùng. **Cần người dùng đồng ý** |
| Dùng core lib Node 1.x | Nếu lúc làm chưa phát hành thì tự viết phần xác thực, giữ đúng cấu trúc để chuyển sau | Ghi chú 2026-12-09: core 1.x chưa publish |
| Ingress dùng path `/<service>` trên host chung | Hai host riêng, path `/` | Tách origin; service worker cần toàn quyền domain |

## 10. Việc kèm theo

- Tạo repo `devToolApplication/proxy-service`, thêm submodule.
- Xoá dòng `proxy-service/` trong `.gitignore` (đang chặn cả `services/proxy-service/`).
