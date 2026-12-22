# Thiết kế: Trung tâm notification qua `tool-mcrs`

Ngày: 2026-12-22. Trạng thái: **chờ duyệt**.

## 1. Mục đích

Web `dev-tool-web` đang gọi API lặp lại để biết có gì mới, gây tải nặng. Thay bằng chiều ngược lại: service có chuyện mới thì gọi API sang `tool-mcrs`, `tool-mcrs` đẩy xuống web qua WebSocket. Người dùng có chuông để biết việc đã xong mà không phải ngồi canh màn hình.

## 2. Mục tiêu, ngoài phạm vi, điều không được xảy ra

**Mục tiêu**
- `tool-mcrs` là nơi duy nhất nhận notification từ các service, qua HTTP API.
- `tool-mcrs` mở một WebSocket cho web.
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

- Module mới `modules/notification/{api,application,domain,infrastructure}`; thư viện WebSocket (`ws`) chỉ nằm trong `integrations/websocket`, module gọi qua port.
- Collection `notifications` trong DB `tool_mcrs`, unique theo `(source, eventId)`, tự xoá sau 30 ngày. Mọi người có quyền xem tool nhận chung; trạng thái đã đọc tính riêng từng người.
- API cho web (`TOOL_VIEWER`, `TOOL_ADMIN`): danh sách phân trang, số chưa đọc, đánh dấu đã đọc một cái, đánh dấu đã đọc tất cả.
- API nhận sự kiện: role mới `TOOL_SERVICE`, audience `tool-mcrs`.
- WebSocket `/tool-mcrs/v1/ws`:
  - Kiểm `Origin` theo `CORS_ALLOWED_ORIGINS`.
  - Trình duyệt không đặt được header, nên tin nhắn đầu tiên là `{"type":"auth","token":"..."}`; quá 5 giây chưa xác thực thì đóng. Không đưa token lên URL.
  - Server trả `{"type":"ready"}`, sau đó đẩy `{"type":"event", ...}`. Client không được gửi sự kiện.
  - Ping 25 giây (ingress đang cắt ở 60 giây). Token hết hạn thì server đóng, client nối lại bằng token mới.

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

1. `tool-mcrs` (nhận, lưu, đẩy), Keycloak, chuông trên web.
2. `novel-translate-service` gửi sự kiện; web bỏ polling 2 giây.
3. `trade-bot-mcrs` gửi sự kiện; web bỏ polling 5 giây và 10 giây.

Chỉ bỏ polling của một màn sau khi service tương ứng đã gửi sự kiện.

## 10. Ràng buộc và kiểm thử

- Theo `CLAUDE.md` và `docs/standards/` (Node, Java, FE, Keycloak, K8s).
- Unit và integration test cho domain, service, API, component; test 401/403/2xx cho mỗi nhóm route; test WebSocket cho xác thực, quá hạn xác thực, sai origin.
- Test phía service gửi: `tool-mcrs` không trả lời thì nghiệp vụ vẫn thành công.

## 11. Để người làm tự quyết

Cách lưu trạng thái đã đọc, thời gian giãn cách nối lại, bố cục drawer, chỗ móc sự kiện cụ thể trong từng service.
