# Spec package: `core-websocket` (Node.js)

Trạng thái: theo thiết kế notification 2026-12-22 mục 6b · Phiên bản đích: `1.2.0`

## 1. Trách nhiệm

WebSocket server đẩy tin xuống client đã xác thực Keycloak. Là package duy nhất được import `ws`. Service chỉ khai báo đường dẫn, quyền và gọi `broadcast`.

## 2. API

```ts
export function createWebSocketProperties(env?: NodeJS.ProcessEnv): WebSocketProperties;
export function createWebSocketHub(application: Application, options: {
  path: string;                       // tính từ sau CONTEXT_PATH
  permission: Permission;             // của core-security
  security: SecurityConfiguration;
  allowedOrigins: readonly string[];  // thường là web.corsAllowedOrigins
  properties?: WebSocketProperties;
}): { broadcast(message: object): void; connectionCount(): number };
export const WS_CLOSE: { UNAUTHORIZED: 4401; FORBIDDEN: 4403; TRY_LATER: 1013 };
```

| Biến | Mặc định |
|---|---|
| `WS_AUTH_TIMEOUT_MS` | 5000 |
| `WS_PING_INTERVAL_MS` | 25000 |
| `WS_MAX_PAYLOAD_BYTES` | 16384 |

## 3. Hành vi

- Upgrade thiếu `Origin` hoặc `Origin` ngoài danh sách: HTTP 403.
- Client gửi `{"type":"auth","token":"<jwt>"}` (không đưa token lên URL); server trả `{"type":"ready"}`. Sau đó client không gửi gì thêm.
- 4401: token sai hoặc hết hạn, quá hạn xác thực, tin không đúng giao thức. 4403: thiếu quyền. 1013: không lấy được khóa của Keycloak, client thử lại. 1001: service tắt.
- `SECURITY_DEV_BYPASS` không áp dụng: luôn kiểm token.
- Kết nối không trả lời ping hoặc còn hơn 1 MB chưa gửi được thì bị cắt.
- Không lưu tin: client vừa nối lại phải tự tải lại dữ liệu.

## 4. Kiểm thử bắt buộc

- Origin, xác thực, quyền, hết hạn, tin sai định dạng, quá kích thước.
- Kết nối chưa xác thực không nhận broadcast.
- `stop()` đóng mọi kết nối và kết thúc ngay.
