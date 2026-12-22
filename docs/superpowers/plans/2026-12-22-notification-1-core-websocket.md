# Plan 1/5: `core-websocket` và điểm móc trong `core-starter`

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Service Node.js dùng core mở được WebSocket có xác thực Keycloak chỉ bằng vài dòng khai báo.

**Architecture:** `core-starter` cho đăng ký upgrade handler theo đường dẫn dưới `CONTEXT_PATH`. Package mới `core-websocket` dùng điểm móc đó, là chỗ duy nhất import `ws`.

**Tech Stack:** Node 24, TypeScript strict/NodeNext, `ws`, `jose`, `node:test`.

**Spec:** `docs/superpowers/specs/2026-12-22-notification-center-design.md` (mục 6b)

**Repo:** `develop-tool-nodejs-core-lib`. Nhánh đề xuất `feature/20261222_notification`; hỏi người dùng trước khi tạo.

## Global Constraints

- Mọi package core dùng chung một phiên bản: `1.2.0`, phụ thuộc nội bộ ghim đúng `1.2.0`.
- Chỉ `core-websocket` import `ws`.
- Mặc định: chờ xác thực 5000 ms, ping 25000 ms. Origin theo `CORS_ALLOWED_ORIGINS`.
- Xác thực dùng `JwtValidator`, `KeycloakClaimsMapper`, `Permission` của `core-security`. Không đưa token lên URL.
- File UTF-8 không BOM. `npm run ci` phải pass.

## Review Focus

1. Service tắt khi còn client đang nối: `stop()` phải xong ngay, không chờ hết hạn 30 giây (Task 1, 2).
2. Client gửi rác trước khi xác thực (không phải JSON, nhị phân, quá lớn): đóng kết nối, service không chết (Task 2).
3. Client chưa xác thực không bao giờ nhận được tin broadcast (Task 2).
4. Client nhận chậm (tab bị treo): bị cắt khi hàng đợi gửi vượt 1 MB, không làm phình bộ nhớ (Task 2).
5. Keycloak không lấy được khóa (JWKS lỗi): đóng bằng 1013 để client thử lại, không phải 4401 (Task 2).

---

### Task 1: `core-starter` đăng ký upgrade handler

**Files:**
- Modify: `packages/core-starter/src/bootstrap/Application.ts`, `ApplicationContext.ts`, `ApplicationLifecycle.ts`, `src/index.ts`
- Test: `packages/core-starter/test/UpgradeHandler.test.ts`

**Interfaces (Produces):**

```ts
export interface UpgradeHandler {
  handleUpgrade(request: IncomingMessage, socket: Duplex, head: Buffer): void;
  close(): Promise<void>;
}
// trong Application
registerUpgradeHandler(path: string, handler: UpgradeHandler): void;
```

`path` bắt đầu bằng `/`, tính từ sau `CONTEXT_PATH`, so khớp chính xác với pathname (bỏ query).

- [ ] **Step 1: Viết test fail**, dùng `baseEnv` như `CreateApplication.test.ts`:
  - `routes an upgrade on contextPath + path to the handler`: đăng ký `/v1/ws`, gửi upgrade tới `/svc/v1/ws?x=1` → `handleUpgrade` được gọi 1 lần.
  - `destroys an upgrade for an unknown path`: `/svc/other` → socket đóng, handler không được gọi.
  - `rejects a duplicate path, a path without leading slash, and registration after start`: `assert.throws` cả ba.
  - `stop closes upgrade handlers before the http server`: handler giữ socket đã upgrade và chỉ huỷ nó trong `close()`; `await app.stop()` hoàn tất, thời gian < 2000 ms.
- [ ] **Step 2:** `npm test --workspace @devtoolapplication/core-starter` → FAIL (`registerUpgradeHandler` không tồn tại).
- [ ] **Step 3:** Cài đặt. Trong `startListeners`, gắn `server.on("upgrade")`; đăng ký `shutdown.register(() => handler.close())` **sau** callback đóng server để nó chạy **trước** (registry chạy ngược thứ tự). `registerForceClose` huỷ mọi socket đã upgrade.
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** `git commit -m "feat(core-starter): register upgrade handlers"`

### Task 2: package `@devtoolapplication/core-websocket`

**Files:**
- Create: `packages/core-websocket/{package.json,tsconfig.json,tsconfig.test.json}`
- Create: `packages/core-websocket/src/{index.ts,config/WebSocketProperties.ts,hub/WebSocketHub.ts,hub/Connection.ts}`
- Test: `packages/core-websocket/test/{WebSocketProperties.test.ts,WebSocketHub.test.ts}`

**Interfaces:**
- Consumes: `Application.registerUpgradeHandler`, `UpgradeHandler` (Task 1).
- Produces:

```ts
export interface WebSocketProperties { readonly authTimeoutMs: number; readonly pingIntervalMs: number; readonly maxPayloadBytes: number; }
export function createWebSocketProperties(env?: NodeJS.ProcessEnv): WebSocketProperties;
// WS_AUTH_TIMEOUT_MS=5000, WS_PING_INTERVAL_MS=25000, WS_MAX_PAYLOAD_BYTES=16384

export interface WebSocketHubOptions {
  readonly path: string;
  readonly permission: Permission;
  readonly security: SecurityConfiguration;
  readonly allowedOrigins: readonly string[];
  readonly properties?: WebSocketProperties;
}
export interface WebSocketHub { broadcast(message: object): void; connectionCount(): number; }
export function createWebSocketHub(application: Application, options: WebSocketHubOptions): WebSocketHub;
export const WS_CLOSE = { UNAUTHORIZED: 4401, FORBIDDEN: 4403, TRY_LATER: 1013 } as const;
```

Giao thức: client gửi `{"type":"auth","token":"<jwt>"}`; server trả `{"type":"ready"}`; `broadcast(m)` gửi `JSON.stringify(m)` cho mọi kết nối đã `ready`.

- [ ] **Step 1: Viết test fail** (server thật qua `createApplication`, token từ `createTestJwks`/`jwtWithRoles`, client `ws`):
  - `reads defaults and rejects non-positive values`.
  - `rejects a missing or unlisted Origin with HTTP 403`.
  - `sends ready after a valid token with the required role, then delivers broadcasts`.
  - `closes 4401 on an invalid token, on auth timeout, on a non-auth first message, on non-JSON, on a binary frame`; sau đó server vẫn nhận kết nối mới.
  - `closes a payload above maxPayloadBytes` (mã 1009).
  - `closes 4403 when the principal lacks the permission`.
  - `closes 4401 when the token expires` (token `exp` = now + 1s).
  - `closes 1013 when signing keys are unavailable` (issuer trỏ tới cổng đóng).
  - `does not deliver a broadcast to an unauthenticated connection`.
  - `closes 4401 when the client sends a second message after ready`.
  - `terminates a connection whose bufferedAmount exceeds 1048576` (gọi qua `Connection` với socket giả).
  - `terminates a connection that does not answer a ping` (`pingIntervalMs: 50`, client `autoPong: false`).
  - `application.stop closes every connection and resolves within 2s`.
- [ ] **Step 2:** `npm test --workspace @devtoolapplication/core-websocket` → FAIL.
- [ ] **Step 3:** Cài đặt. `new WebSocketServer({ noServer: true, maxPayload })`; kiểm Origin trước `handleUpgrade`, sai thì ghi `HTTP/1.1 403` vào socket. `ForbiddenException`/quyền sai → 4403, `UnauthorizedException` → 4401, `ExternalServiceException` → 1013. Token hết hạn: hẹn giờ theo claim `exp`. `dependencies`: `ws`, `core-common`, `core-security`, `core-starter` (đều `1.2.0`).
- [ ] **Step 4:** Chạy lại → PASS.
- [ ] **Step 5:** `git commit -m "feat(core-websocket): authenticated broadcast hub"`

### Task 3: phát hành 1.2.0

**Files:**
- Modify: `package.json` (version, `workspaces`), mọi `packages/*/package.json`, `package-lock.json`, `scripts/verify-publish.mjs` (`PACKAGE_ORDER` thêm `core-websocket` sau `core-starter`; chuỗi `1.1.0` → `1.2.0`), `.github/workflows/release.yml` (danh sách workspace), `tsconfig.lint.json` nếu liệt kê package
- Modify: `scripts/architecture-check.mjs` + `scripts/architecture-check.test.mjs`
- Create (repo cha): `docs/standards/specs/modules/node/core-websocket.md` (trách nhiệm, API, hành vi, test bắt buộc — theo mẫu `core-starter.md`)

- [ ] **Step 1:** Thêm test vào `architecture-check.test.mjs`: `rejects an import of ws outside core-websocket` → `npm run test:architecture` FAIL.
- [ ] **Step 2:** Thêm luật vào `architecture-check.mjs`, nâng version, cập nhật danh sách.
- [ ] **Step 3:** `npm install && npm run ci` → PASS, dòng cuối của `verify:publish`: `All core packages pack and install in a clean consumer.`
- [ ] **Step 4:** `git commit -m "chore: release 1.2.0 with core-websocket"`; commit spec ở repo cha.
- [ ] **Step 5 (cần người dùng):** merge, rồi chạy workflow **Publish core packages** (`workflow_dispatch`). Xác nhận `npm view @devtoolapplication/core-websocket@1.2.0 version` trả `1.2.0`. Plan 2 và 3 cần bước này.

## Đối chiếu checklist review (Node mục 14)

- [ ] Package: hạ tầng chung nằm ở `core-*`, không có nghiệp vụ trong core.
- [ ] `ws` chỉ trong `core-websocket`, có luật kiểm tra tự động.
- [ ] Test cho config, xác thực, quyền, lỗi, shutdown; `npm run ci` pass.
- [ ] Không log token.
