# Plan 3/5: trung tâm notification (`tool-mcrs`, Keycloak, web)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gửi một sự kiện vào `tool-mcrs` thì web hiện chuông, toast và phát tín hiệu làm mới.

**Architecture:** Module `notification` trong `tool-mcrs` nhận HTTP, lưu MongoDB, đẩy qua `core-websocket`. Web có một kết nối duy nhất, một store, một dịch vụ "làm mới theo resource" để plan 4, 5 dùng.

**Tech Stack:** như plan 2; Angular (signals, RxJS), WebSocket của trình duyệt.

**Spec:** `docs/superpowers/specs/2026-12-22-notification-center-design.md` (mục 5, 6, 8). **Cần plan 1, 2.**

**Repo:** `tool-mcrs`, `dev-tool-web`, `server-install`. Nhánh đề xuất `feature/20261222_notification`; hỏi trước khi tạo.

## Global Constraints

- `severity`: `info` | `success` | `error`. `titleKey` bắt đầu `notification.`. `link` là đường dẫn nội bộ bắt đầu bằng một `/`.
- Sự kiện không có `notify` thì không lưu. Bản ghi tự xoá sau 30 ngày. Trùng `(source, eventId)` thì trả thành công, không tạo mới, không đẩy lại.
- `source` lấy từ token (`authContext.clientId`), không nhận từ body.
- Web: chỉ dùng `app-*`, i18n `vi` + `en`, mobile-first (không cuộn ngang ở 375px), mọi file có `.spec.ts`.

## Review Focus

1. Người dùng không có `TOOL_VIEWER`: server đóng 4403; web ẩn chuông, **ngừng** nối lại, không spam (Task 4).
2. Token Keycloak hết hạn giữa phiên: nối lại bằng token mới, không kẹt vòng 4401 (Task 4).
3. Sự kiện đến dồn dập (hàng chục mỗi giây): màn chỉ tải lại tối đa 2 lần mỗi giây, và không bị hoãn vô hạn (Task 5).
4. `link` độc hại (`//evil.com`, `https://…`, `javascript:`) bị từ chối ở server (Task 1).
5. Đánh dấu đã đọc của người này không đổi số chưa đọc của người khác (Task 2).

## Hợp đồng dùng chung (plan 4, 5 gửi đúng dạng này)

```ts
type ToolEvent = {
  eventId: string;                       // 1..128
  type: string;                          // ^[a-z0-9.-]{1,100}$
  resource: { kind: string; id: string }; // ≤100, ≤200
  notify?: { severity: 'info'|'success'|'error'; titleKey: string; params?: Record<string,string>; link?: string }; // params ≤10, link ≤500
};
```

`POST /tool-mcrs/v1/internal/events` → `200 {data:{duplicate:boolean}}`, role `TOOL_SERVICE`.
WS `/tool-mcrs/v1/ws` đẩy `{type:"event", source, notificationId?, event: ToolEvent}`.

---

### Task 1: nhận và kiểm sự kiện (`tool-mcrs`)

**Files (package):**
- `src/modules/notification/domain/model/ToolEvent.ts`, `domain/port/{NotificationRepository,EventPushPort}.ts`
- `src/modules/notification/application/EventIngestService.ts`
- `src/modules/notification/api/{EventRoutes.ts,EventController.ts,request/EventRequest.ts}`
- Modify: `src/common/security/Permissions.ts` (`eventPublish: anyRole('TOOL_SERVICE')`), `src/app.ts`
- Test: `EventIngestService.test.ts`, `EventRoutes.test.ts`, `src/testing/InMemoryNotificationRepository.ts`

**Interfaces (Produces):**

```ts
interface NotificationRepository {
  insert(n: NewNotification): Promise<{ id: string; duplicate: boolean }>;
  list(userId: string, page: number, size: number): Promise<{ items: NotificationView[]; totalElements: number }>;
  unreadCount(userId: string): Promise<number>;
  markRead(userId: string, id: string): Promise<boolean>;   // false: không tồn tại
  markAllRead(userId: string): Promise<void>;
}
interface EventPushPort { push(message: { type: 'event'; source: string; notificationId?: string; event: ToolEvent }): void; }
class EventIngestService { accept(source: string, event: ToolEvent): Promise<{ duplicate: boolean }>; }
```

- [ ] **Step 1: Test fail:** `pushes a refresh-only event without storing it`; `stores then pushes an event with notify, including notificationId`; `does not push a duplicate eventId again`; route: 401 không token, 403 với `TOOL_ADMIN`, 200 với `TOOL_SERVICE`; `takes source from the token even if the body has source`; `rejects link "//evil.com", "https://evil.com", "javascript:x" with 400`; `rejects titleKey "other.key" and 11 params with 400`.
- [ ] **Step 2:** `npm run test` → FAIL. **Step 3:** Cài đặt. **Step 4:** PASS. **Step 5:** commit `feat(notification): ingest tool events`.

### Task 2: lưu trữ và API cho web

**Files:**
- `src/modules/notification/infrastructure/persistence/{NotificationEntity,MongoNotificationRepository}.ts`
- `src/modules/notification/application/{NotificationQueryService,NotificationCommandService}.ts`
- `src/modules/notification/api/{NotificationRoutes,NotificationController}.ts`, `response/NotificationResponse.ts`
- Modify: `src/common/error/ToolErrorCode.ts` (`NOTIFICATION_NOT_FOUND: TOOL_12, 404`), `Permissions.ts` (`notificationsRead: anyRole('TOOL_VIEWER','TOOL_ADMIN')`), `main.ts`
- Test: `MongoNotificationRepository.integration.test.ts`, `NotificationRoutes.test.ts`

**Interfaces (Produces, web dùng):** dưới `/v1/admin`:
- `GET /notifications?page=&size=` → trang như API kho tài khoản, mỗi mục `{id, source, type, resource, severity, titleKey, params, link, createdAt, read}`, mới nhất trước.
- `GET /notifications/unread-count` → `{count}`
- `POST /notifications/{id}/read`, `POST /notifications/read-all` → 200.

- [ ] **Step 1: Test fail:** integration: unique index `(source, eventId)` trả `duplicate: true`; TTL index `createdAt` `expireAfterSeconds: 2592000`; `markRead` của user A không đổi `unreadCount` của user B; `markRead` hai lần không lỗi. Route: 401/403/200 cho từng endpoint; id lạ hoặc sai định dạng → 404 `TOOL_12`; `size` 101 → 400.
- [ ] **Step 2:** `npm run test && npm run test:integration` → FAIL. **Step 3:** Cài đặt (`readBy: string[]`). **Step 4:** PASS. **Step 5:** commit `feat(notification): store and admin API`.

### Task 3: WebSocket và Keycloak

**Files:**
- Create: `tool-mcrs/src/modules/notification/infrastructure/push/WebSocketEventPush.ts` (implements `EventPushPort`)
- Modify: `tool-mcrs/src/main.ts`, `package.json` (`core-websocket@1.2.0`), `README.md`
- Modify (`server-install`, `platform/110-keycloak/realm/`): file khai báo role `TOOL_*`, client `trade-bot-mcrs`, `novel-translate-service`, `tool-mcrs` (tìm bằng `grep -rn "TOOL_VIEWER\|trade-bot-mcrs" platform/110-keycloak/realm`)
- Test: `WebSocketEventPush.test.ts`

**Interfaces (Consumes):** `createWebSocketHub(application, { path: '/v1/ws', permission: Permissions.notificationsRead, security: core.security, allowedOrigins: core.web.corsAllowedOrigins })`.

- [ ] **Step 1: Test fail:** client có `TOOL_VIEWER` nối `/tool-mcrs/v1/ws`, `POST /v1/internal/events` → client nhận đúng message; client không role → đóng 4403.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt. Keycloak: realm role `TOOL_SERVICE`; gán cho service account `trade-bot-mcrs`, `novel-translate-service` (mỗi dòng có comment lý do); audience mapper `tool-mcrs` ở hai client đó; kiểm nhóm người dùng web có `TOOL_VIEWER`.
- [ ] **Step 4:** PASS. **Step 5:** commit ở hai repo. Áp Keycloak (`./install.sh <cụm> keycloak`) là việc của người dùng.

### Task 4: client WebSocket trên web

**Files (`dev-tool-web/src/`):**
- Create: `app/core/integrations/notification-socket/{notification-socket.ts,browser-notification-socket.ts,notification-socket.providers.ts}` + spec
- Create: `app/core/notifications/tool-event.model.ts`
- Modify: `enviroment/environment.ts`, `environment.prod.ts` (`ws.toolMcrsWs: 'wss://api.169.58.153.62.nip.io/tool-mcrs/v1/ws'`), `app/app.module.ts`

**Interfaces (Produces):**

```ts
export type SocketStatus = 'connected' | 'connecting' | 'disconnected' | 'forbidden';
export interface NotificationSocket {
  readonly status: Signal<SocketStatus>;
  readonly events$: Observable<{ source: string; notificationId?: string; event: ToolEvent }>;
  readonly reconnected$: Observable<void>;   // mỗi lần 'ready' sau lần đầu
  start(): void; stop(): void;
}
export const NOTIFICATION_SOCKET: InjectionToken<NotificationSocket>;
export const WEB_SOCKET_FACTORY: InjectionToken<(url: string) => WebSocket>;
```

- [ ] **Step 1: Spec fail** (socket giả, `vi.useFakeTimers`): gửi `auth` với token hiện tại khi mở; `connected` chỉ sau `ready`; nối lại sau 1, 2, 5, 10, 30 giây rồi giữ 30; `ready` thành công đặt lại giãn cách; 4401 → gọi `keycloak.updateToken` rồi nối lại; 4403 → `forbidden`, không nối lại; `reconnected$` không phát ở lần đầu; bỏ qua message không phải JSON; `stop()` không nối lại; auth tắt (`keycloak.enabled=false`) thì không nối.
- [ ] **Step 2:** `npm run test` → FAIL. **Step 3:** Cài đặt; thêm `updateToken()` vào `KeycloakService` nếu chưa có. **Step 4:** PASS. **Step 5:** commit.

### Task 5: làm mới theo resource và store

**Files:**
- Create: `app/core/notifications/{resource-refresh.service.ts,notification-api.service.ts,notification.store.ts}` + spec
- Modify: `app/features/trade-bot/stores/ai-jobs.store.ts` (bỏ toast khi AI job xong nếu `NOTIFICATION_SOCKET.status() === 'connected'`) + spec

**Interfaces (Produces, plan 4 và 5 dùng):**

```ts
class ResourceRefreshService {
  /** Gom sự kiện khớp trong 500 ms (auditTime, không phải debounce). Khi nối lại phát []. */
  watch(kind: string, id?: () => string | null): Observable<readonly ToolEvent[]>;
}
class NotificationStore {
  readonly unreadCount: Signal<number>; readonly items: Signal<readonly NotificationItem[]>;
  readonly isLoading: Signal<boolean>; readonly error: Signal<string | null>; readonly hasMore: Signal<boolean>;
  start(): void; loadFirstPage(): void; loadMore(): void;
  markRead(id: string): void; markAllRead(): void;
}
```

- [ ] **Step 1: Spec fail:** `watch` lọc đúng `kind`/`id`; 50 sự kiện trong 500 ms → một lần phát chứa 50; dòng sự kiện liên tục 5 giây → phát khoảng 10 lần; `reconnected$` → phát `[]`. API service: URL, params, bóc envelope. Store: sự kiện có `notify` tăng `unreadCount`, chèn đầu danh sách, toast cho `success`/`error` (chữ đã thay `{tên}` bằng `params`), không toast cho `info`; sự kiện không `notify` bỏ qua; `reconnected$` tải lại số chưa đọc; `markRead` hai lần chỉ giảm 1; lỗi API → `error`, không dữ liệu giả.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt. **Step 4:** PASS. **Step 5:** commit.

### Task 6: chuông trên header

**Files:**
- Create: `app/app-shell/navigation/notification-bell/notification-bell.component.{ts,html,css,spec.ts,stories.ts}`
- Create: `app/core/i18n/features/notification.i18n.json` + spec so key; đăng ký như `tool-mcrs.i18n.json` trong `i18n.service.ts`
- Modify: `app-shell/navigation/header/header.component.html` (đặt cạnh `app-theme-switch`), `app-shell.module.ts`
- Create: `e2e/notification.spec.ts`

- [ ] **Step 1: Spec fail:** nút có `ariaLabel`; badge hiện `unreadCount`, ẩn khi 0, hiện `99+` khi >99; bấm mở `app-drawer`; đủ loading/empty/error; bấm một mục gọi `markRead` và điều hướng `link`; "đọc tất cả"; `status` `forbidden` → không render chuông; `disconnected`/`connecting` → có chỉ báo trong drawer.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt bằng `app-button`, `app-badge`, `app-drawer`, `app-empty-state`, `app-error-state`. Thêm key `notification.translation.finished|failed|blocked`, `notification.tradebot.run.finished|failed`, `notification.tradebot.aiJob.finished|failed`, `notification.tradebot.signal.new` (vi + en).
- [ ] **Step 4:** `npm run test && npm run lint && npm run typecheck` → PASS; E2E ở 375px và 1440px; tắt dev server. **Step 5:** commit.

## Đối chiếu checklist review

- [ ] BE (Node 14): module chia 4 lớp; `domain` không import Express/Mongo; `ws` không xuất hiện trong service; `anyRole` chỉ trong `Permissions.ts`.
- [ ] Keycloak: role có tiền tố, audience đúng, mỗi role của service account có lý do.
- [ ] FE (checklist `fe-code-structure-rules.md`): chỉ `app-*`, store giữ state private, mọi `subscribe` có `takeUntilDestroyed`, i18n, spec, story.
