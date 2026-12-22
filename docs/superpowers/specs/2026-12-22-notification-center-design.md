# Thiết kế: Trung tâm notification qua `tool-mcrs`

Ngày: 2026-12-22. Trạng thái: **chờ duyệt**.

## 1. Mục đích

Web `dev-tool-web` đang gọi API lặp lại để biết có gì mới, gây tải nặng. Thay bằng chiều ngược lại: service có chuyện mới thì gọi API sang `tool-mcrs`, `tool-mcrs` đẩy xuống web qua WebSocket. Người dùng có chuông để biết việc đã xong mà không phải ngồi canh màn hình.

## 2. Mục tiêu, ngoài phạm vi, điều không được xảy ra

**Mục tiêu**
- `tool-mcrs` là nơi duy nhất nhận notification từ các service, qua HTTP API.
- `tool-mcrs` mở một WebSocket cho web.
- `tool-mcrs` chuyển hẳn sang core Node.js. Phần WebSocket nằm trong một package core mới; service chỉ dùng.
- Màn đang mở tự tải lại khi dữ liệu của nó đổi.
- Chuông trên header: số chưa đọc, danh sách lịch sử, toast cho việc quan trọng.
- Bỏ ba chỗ polling định kỳ: tiến trình dịch chương (2 giây), báo cáo run đang chạy (5 giây), trang Operations của trade-bot (10 giây).

**Ngoài phạm vi**
- Kênh STOMP sẵn có của trade-bot (nến live, tín hiệu, AI job) giữ nguyên, kể cả polling dự phòng khi nó mất kết nối.
- Đồng hồ đếm 1 giây trên web (không gọi API).
- Email, Telegram, push điện thoại; tùy chọn tắt từng loại; gửi riêng cho từng người.
- Chạy nhiều replica `tool-mcrs` (hiện `REPLICAS=1`).

**Không được xảy ra**
- `tool-mcrs` chết hay chậm làm hỏng hoặc chậm nghiệp vụ của service gửi.
- Web lại âm thầm polling khi mất WebSocket.

## 3. Các hướng đã cân nhắc

| Hướng | Được | Mất |
|---|---|---|
| **WebSocket thường, JSON (chọn)** | Server Node gọn, dễ test; một kết nối đẩy mọi sự kiện | Web phải viết thêm client nhỏ: nối lại, heartbeat, gửi token |
| STOMP như trade-bot | Web dùng lại client có sẵn | Node không có STOMP server tốt, phải tự viết một phần giao thức |

Người dùng chọn STOMP rồi đổi sang WebSocket thường. SSE và Kafka bị loại vì yêu cầu là service gọi API và `tool-mcrs` expose WebSocket.

Phần server WebSocket đặt ở core (quyết định của người dùng), không đặt trong `tool-mcrs`, để service Node khác dùng lại được.

## 4. Luồng

```
trade-bot-mcrs ──────────┐
novel-translate-service ─┼─ POST /v1/internal/events ─> tool-mcrs ── WS /v1/ws ──> dev-tool-web
(service khác sau này) ──┘                              └─ MongoDB (chỉ sự kiện có chuông)
```

## 5. Hợp đồng sự kiện

`POST /tool-mcrs/v1/internal/events`

```json
{
  "eventId": "chuỗi duy nhất do service gửi sinh",
  "type": "translation.pipeline.finished",
  "resource": { "kind": "translation.pipeline", "id": "..." },
  "notify": {
    "severity": "success",
    "titleKey": "notification.translation.finished",
    "params": { "chapter": "12" },
    "link": "/đường/dẫn/nội/bộ"
  }
}
```

- `resource` cho web biết màn nào phải tải lại. Không chở dữ liệu nghiệp vụ; web tự gọi lại API của service chủ.
- `notify` không có thì sự kiện chỉ dùng để làm mới: không lưu, không lên chuông.
- `severity`: `info` | `success` | `error`. Chữ hiển thị đi qua i18n (`titleKey` + `params`), service không gửi câu chữ. `link` chỉ nhận đường dẫn nội bộ bắt đầu bằng `/`.
- Tên service gửi lấy từ token đã xác minh, không nhận từ body.
- Gửi trùng `eventId` thì trả thành công và không tạo bản ghi mới.

## 6. `tool-mcrs`

- Module mới `modules/notification/{api,application,domain,infrastructure}`; gọi WebSocket qua port, phần cài đặt dùng `core-websocket`. Service không import thư viện `ws`.
- Collection `notifications` trong DB `tool_mcrs`, unique theo `(source, eventId)`, tự xoá sau 30 ngày. Mọi người có quyền xem tool nhận chung; trạng thái đã đọc tính riêng từng người.
- API cho web (`TOOL_VIEWER`, `TOOL_ADMIN`): danh sách phân trang, số chưa đọc, đánh dấu đã đọc một cái, đánh dấu đã đọc tất cả.
- API nhận sự kiện: role mới `TOOL_SERVICE`, audience `tool-mcrs`.
- WebSocket `/tool-mcrs/v1/ws`: khai báo đường dẫn và quyền (`TOOL_VIEWER`, `TOOL_ADMIN`), rồi gọi phát sự kiện. Mọi hành vi kết nối do core lo (mục 6b).

## 6a. Chuyển `tool-mcrs` sang core

- Dùng `core-starter`, `core-web`, `core-security`, `core-common`, `core-logging`, `core-mongo`, `core-client`, `core-websocket`, theo cách `novel-translate-service` đang làm (kể cả cách Jenkins cài package riêng bằng `NODE_AUTH_TOKEN`).
- Bỏ các bản tạm: `JwtVerifier`, filter xác thực, CORS, envelope và `errorHandler`, `ApiException`, `KeycloakTokenService`, phần khởi động server và cổng quản trị.
- Giữ trong service vì core chưa có: rate limit, audit log, nhật ký lỗi lấy token của màn "Kết nối và token" (bọc ngoài `TokenProvider` của core).
- Web không phải đổi gì ở hai màn hiện có: giữ nguyên đường dẫn, mã lỗi `TOOL_xx`, role và hình dạng response. Test hiện có là mốc so sánh.
- Nâng lên Node 24 theo yêu cầu của core.

## 6b. Core: package mới `@devtoolapplication/core-websocket`

- Là chỗ duy nhất import thư viện `ws`. Package tùy chọn, service không cần WebSocket thì không cài.
- Service chỉ cần khai báo đường dẫn, quyền, rồi gọi hàm phát sự kiện cho mọi kết nối.
- Core tự đọc cấu hình từ biến môi trường, có giá trị mặc định: thời gian chờ xác thực (5 giây), nhịp ping (25 giây). Origin lấy theo `CORS_ALLOWED_ORIGINS` sẵn có.
- Core lo toàn bộ kết nối:
  - Kiểm `Origin`.
  - Trình duyệt không đặt được header, nên tin nhắn đầu tiên là `{"type":"auth","token":"..."}`; quá thời gian chờ thì đóng. Không đưa token lên URL.
  - Xác thực bằng `JwtValidator` và role của `core-security`, giống hệt route HTTP.
  - Server trả `{"type":"ready"}`, sau đó đẩy tin. Client chỉ được gửi tin xác thực.
  - Ping (ingress đang cắt ở 60 giây). Token hết hạn thì đóng, client nối lại bằng token mới.
  - Đóng mọi kết nối khi service tắt.
- `core-starter` cần thêm một điểm móc để package này nhận yêu cầu upgrade từ HTTP server. Upgrade không đi qua middleware Express nên xác thực phải làm ngay trong package.
- Phát hành cả bộ core lên 1.2.0 (core dùng chung một số phiên bản).

## 7. Service gửi

- Gọi bằng service account của chính service (client_credentials). Tích hợp nằm trong `integrations/`, module gọi qua port.
- Gửi bất đồng bộ sau khi đã lưu trạng thái; thử tối đa 3 lần rồi bỏ và ghi log. Không bao giờ làm lỗi nghiệp vụ.
- `server-install`: role `TOOL_SERVICE`, gán cho service account `trade-bot-mcrs` và `novel-translate-service`, kèm audience mapper `tool-mcrs`.

| Service | Sự kiện làm mới | Lên chuông |
|---|---|---|
| `novel-translate-service` | mỗi lần một job trong pipeline đổi trạng thái | chương dịch xong, lỗi hoặc bị chặn |
| `trade-bot-mcrs` | run đổi trạng thái hoặc tiến độ (tối đa 1 lần / 2 giây mỗi run); đồng bộ, backfill, hàng đợi đổi (cùng giới hạn) | run backtest xong hoặc lỗi; AI job xong hoặc lỗi; tín hiệu mới |

## 8. Web

- Client WebSocket trong `core/integrations/`, một kết nối cho cả app, tự nối lại có giãn cách.
- Store notification dùng chung; màn hình đăng ký theo `resource.kind` (và `id`), gộp các sự kiện đến dồn dập thành một lần tải.
- Mỗi lần nối lại: tải lại số chưa đọc và màn đang mở **một lần** để bù phần lỡ.
- Mất kết nối: báo trạng thái trên chuông, các màn vẫn có nút làm mới bằng tay.
- Chuông mở drawer danh sách; bấm một mục thì đánh dấu đã đọc và đi tới `link`. Toast cho `success` và `error`. Dùng Shared UI Components, i18n, mobile-first theo `fe-code-structure-rules.md`.
- AI job đã có toast riêng từ kênh trade-bot: chỉ giữ một toast cho mỗi job.

Đánh đổi cần biết: trang Operations có số đo liên tục (độ trễ websocket sàn) không sinh ra sự kiện. Các số đó chỉ mới khi có sự kiện khác hoặc bấm làm mới.

## 9. Thứ tự làm

1. Core: `core-websocket` và điểm móc trong `core-starter`, phát hành 1.2.0.
2. `tool-mcrs` chuyển sang core, chưa thêm tính năng; hai màn hiện có chạy như cũ.
3. `tool-mcrs` nhận, lưu, đẩy sự kiện; Keycloak; chuông trên web.
4. `novel-translate-service` gửi sự kiện; web bỏ polling 2 giây.
5. `trade-bot-mcrs` gửi sự kiện; web bỏ polling 5 giây và 10 giây.

Chỉ bỏ polling của một màn sau khi service tương ứng đã gửi sự kiện.

## 10. Ràng buộc và kiểm thử

- Theo `CLAUDE.md` và `docs/standards/` (Node, Java, FE, Keycloak, K8s).
- Unit và integration test cho domain, service, API, component; test 401/403/2xx cho mỗi nhóm route; test WebSocket (trong `core-websocket`) cho xác thực, thiếu quyền, quá hạn xác thực, sai origin, token hết hạn.
- Test phía service gửi: `tool-mcrs` không trả lời thì nghiệp vụ vẫn thành công.

## 11. Để người làm tự quyết

Cách lưu trạng thái đã đọc, thời gian giãn cách nối lại, bố cục drawer, chỗ móc sự kiện cụ thể trong từng service.
