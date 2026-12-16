# tool-mcrs: API quản trị "token clients" (BE) - Design Spec

Ngày: 2026-12-16 · Trạng thái: chờ duyệt · Liên quan: `2026-12-16-tool-mcrs-web-connection-design.md` (FE, đã duyệt)

## 1. Mục tiêu

Cung cấp cho màn hình "Kết nối và token" trong dev-tool-web các endpoint quản trị của `services/tool-mcrs`:
xem trạng thái hai client (`tool-mcrs`, `trade-bot-ai`), xem cấu hình (chỉ đọc), xem lỗi gần đây, **lấy token mới nhất** và **ép lấy token mới**.

Không thay đổi: `KeycloakTokenService` (cache, single-flight, retry), `TokenProviders`.

## 2. Phạm vi

Trong phạm vi: 5 endpoint dưới `/v1/admin/token-clients`, xác thực JWT + phân quyền, audit bằng log, ring buffer lỗi, rate limit, test 401/403/2xx.
Ngoài phạm vi: lưu DB (không có Mongo), UI, tạo/sửa client trong Keycloak, endpoint `/v1/internal`.

## 3. Cấu trúc (theo rule Node mục 2.2)

```
src/
  common/security/Permissions.ts        # Roles + Permissions (nơi duy nhất gọi anyRole)
  common/security/JwtVerifier.ts        # tạm thời, xem 6.1
  common/config/SecurityProperties.ts   # OAUTH2_ISSUER_URI, OAUTH2_AUDIENCE
  modules/token-client/
    api/TokenClientAdminRouter.ts       # secureRoutes, zod params
    api/TokenClientDtos.ts              # DTO + mapper viết tay
    application/TokenClientService.ts   # use-case, audit, kiểm allowlist
    domain/TokenClient.ts               # { clientId, label, tokenProvider } + allowlist
    domain/TokenInfo.ts                 # { token, expiresAt, issuedAt, fromCache }
    domain/RecentErrorLog.ts            # ring buffer <= 50
  integrations/keycloak/                # giữ nguyên
```

`domain` không import express/zod/fetch. `application` gọi `TokenProvider` qua port; cần thêm vào port: `getTokenInfo()` (trả token + `expiresAt`) và `refresh()` (bỏ cache, lấy mới, vẫn single-flight).

## 4. Hợp đồng API

Gốc: `${CONTEXT_PATH}/v1/admin` (ingress: `/tool-mcrs/v1/admin`). Mọi response `Cache-Control: no-store`. Lỗi theo `ErrorResponse` chuẩn của core (tạm dùng bản cục bộ, cùng trường).

| Method | Path | Quyền | Mô tả |
|---|---|---|---|
| GET | `/token-clients` | `TOOL_VIEWER` | Danh sách client + trạng thái |
| GET | `/token-clients/config` | `TOOL_VIEWER` | Cấu hình chỉ đọc (không có secret) |
| GET | `/token-clients/errors?hours=24` | `TOOL_VIEWER` | Lỗi gần đây, tối đa 50 |
| GET | `/token-clients/{clientId}/token` | `TOOL_ADMIN` | Token mới nhất (cache nếu còn hạn) |
| POST | `/token-clients/{clientId}/token/refresh` | `TOOL_ADMIN` | Bỏ cache, lấy token mới |

`clientId` chỉ nhận `tool-mcrs` hoặc `trade-bot-ai` (allowlist trong domain); giá trị khác → 404 `TOOL_03`. Không bao giờ chuyển `clientId` thành URL hay tên biến env.

### 4.1 Response

`GET /token-clients` → `200`:
```json
[{ "clientId": "tool-mcrs", "label": "Service chung", "status": "OK|ERROR|UNKNOWN",
   "expiresAt": "2026-12-16T10:05:00Z", "lastSuccessAt": "...", "lastErrorAt": null }]
```
`status`: `UNKNOWN` khi chưa từng lấy token; không tự gọi Keycloak khi chỉ liệt kê.

`GET /token-clients/config` → `200`: `{ "tokenUri": "...", "timeoutMs": 5000, "retryAttempts": 3, "refreshSkewSeconds": 30, "clients": [{ "clientId": "...", "secretConfigured": true }] }` (không trả secret, kể cả dạng che).

`GET /token-clients/errors` → `200`: `[{ "at": "...", "clientId": "...", "code": "TOOL_01|TOOL_02", "message": "...", "attempts": 3 }]`, `message` là thông điệp đã làm sạch, không chứa token/secret/response body thô.

`GET .../{clientId}/token` và `POST .../refresh` → `200`:
```json
{ "clientId": "trade-bot-ai", "accessToken": "<jwt>", "tokenType": "Bearer",
  "issuedAt": "...", "expiresAt": "...", "expiresInSeconds": 245, "fromCache": true }
```
Lỗi Keycloak: `502` `TOOL_01` (không tới được/ lỗi tạm) hoặc `TOOL_02` (client bị từ chối, secret sai). `TOOL_03` 404 client không có. `429` khi vượt rate limit. `401`/`403` theo core.

## 5. Phân quyền

- Realm role mới (khai báo trong `server-install/platform/110-keycloak/realm/roles/`): `TOOL_VIEWER`, `TOOL_ADMIN`. Không gộp với role của service khác.
- `Permissions.ts`: `CAN_READ = anyRole(TOOL_VIEWER, TOOL_ADMIN)`, `CAN_READ_TOKEN = anyRole(TOOL_ADMIN)`.
- Router tạo bằng `secureRoutes({ defaultPermission: CAN_READ, routes })`; hai route token ghi `permission: CAN_READ_TOKEN`. Cấm `Router()` trần.
- Token của người gọi phải có audience `tool-mcrs` (thêm audience mapper `tool-mcrs` cho client `develop_tool_web` trong server-install).
- Danh tính lấy từ context JWT (`preferred_username`/`sub`), không nhận từ body/header.
- Fail-closed: thiếu `OAUTH2_ISSUER_URI` hoặc `OAUTH2_AUDIENCE` → không khởi động (trừ dev/test qua cờ tường minh, bị từ chối khi `NODE_ENV=production`).

## 6. Quyết định kỹ thuật

### 6.1 Xác thực JWT (cần chủ dự án chốt)
`core-security` chưa phát hành. Đề xuất: viết **adapter tạm** `JwtVerifier` bằng `jose` (JWKS từ issuer, kiểm `RS256`, issuer, audience, exp; role chỉ từ `realm_access.roles`), đặt sau interface `Authenticator` đúng hình dạng của core để thay bằng `core-security` mà không đổi router. Phương án khác: chờ core-security (chặn toàn bộ BE admin và màn hình).

### 6.2 Audit
Không có DB. Mỗi lần gọi `GET token` / `POST refresh` ghi **một dòng log có cấu trúc**: `event=TOKEN_VIEWED|TOKEN_REFRESHED`, `actor` (sub + username), `clientId`, `result`, `requestId`, thời điểm. **Không** log token, secret, `Authorization`. Log retention do hạ tầng log của cụm (Elasticsearch) quản lý; audit lưu bền ở đó, không ở tool-mcrs.

### 6.3 Lỗi gần đây
Ring buffer trong bộ nhớ (≤ 50, mất khi restart, mỗi replica một bộ). Ghi từ bọc quanh provider, không sửa `KeycloakTokenService`. Chấp nhận vì đây là công cụ chẩn đoán; ghi rõ trên UI nếu cần.

### 6.4 Rate limit
Giới hạn theo người gọi: token endpoints 10 req/phút, các endpoint còn lại 60 req/phút; quá giới hạn → 429 + `Retry-After`. Bộ nhớ trong (1 replica hiện tại); nâng lên kho dùng chung khi tăng replica.

### 6.5 Refresh an toàn
`refresh` dùng cùng single-flight: nhiều POST đồng thời chỉ tạo 1 request Keycloak. Token cũ không bị thu hồi (Keycloak không thu hồi access token theo client_credentials), chỉ bỏ khỏi cache.

## 7. Cấu hình mới

`config.env`: `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE=tool-mcrs`, `TOOL_ADMIN_RATE_LIMIT_PER_MIN` (tùy chọn). Không có secret mới. `secret.keys` không đổi.

## 8. Test (vitest + supertest)

- Domain: allowlist clientId, ring buffer (giới hạn 50, thứ tự, làm sạch message).
- Service: audit được gọi đúng sự kiện, không chứa token; refresh gọi `refresh()`; lỗi map đúng `TOOL_01/02`.
- Router: mỗi route có test **401** (không token), **403** (VIEWER vào route token), **2xx**; `clientId` lạ → 404; header `Cache-Control: no-store`; 429.
- Cấu hình: thiếu OAUTH2_* → fail-fast; production không cho tắt auth.
- Smoke: log audit không chứa chuỗi token mẫu.

## 9. Rủi ro và giảm thiểu

| Rủi ro | Giảm thiểu |
|---|---|
| Lộ access token của service account qua UI | Chỉ `TOOL_ADMIN`, audit, no-store, rate limit, token sống ngắn |
| Role bị gán rộng | Ghi rõ trong server-install, không gán mặc định cho user thường |
| Adapter JWT tạm lệch core | Interface `Authenticator` giống core, test hợp đồng, TODO thay thế |
| Mất lỗi khi restart | Chấp nhận, ghi chú; log vẫn còn ở Elasticsearch |

## 10. Điều kiện tiên quyết (phía người quản trị)

Tạo client Keycloak `tool-mcrs` + secret; tạo K8s Secret `tool-mcrs-secret`; thêm role `TOOL_VIEWER`/`TOOL_ADMIN` và audience mapper cho `develop_tool_web`; sau đó build lại Jenkins (#4).

## 11. Đối chiếu checklist

Rule Node 12.1 (auth, `/v1/admin`, fail-closed, role có tiền tố, `Permissions.ts`, rate limit), 12.4 (health giữ nguyên), 4.4 (REST danh từ số nhiều + action sau ID), Keycloak 7.1 (token service account, audit), deploy-k8s (không secret mới). Mục 12 của rule cấu trúc sẽ được đối chiếu lại ở plan.
