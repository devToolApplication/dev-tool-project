# SDK — Test case migrate `ai-agent-sdk-service` sang core lib Node.js 1.0.0

## Quy ước chạy

- Đối tượng: `services/ai-agent-sdk-service` (Express 5 + TypeScript, package `ai-agent-sdk-api` `0.1.0`, 72 file trong `src/`).
- Tài liệu chuẩn:
  - **Spec** = `docs/standards/specs/ai-agent-sdk-service-migration.md`.
  - **Plan** = `docs/superpowers/plans/2026-12-04-ai-agent-sdk-service-migration.md` (Task 1–7).
  - **Parity** = `docs/standards/specs/nodejs-core-lib-java-parity-refactor.md`.
  - **Rule Keycloak** = `be-keycloak-authorization-rules.md`, **Rule Deploy** = `deployment-k8s-rules.md`, **Rule Node** = `backend-nodejs-coding-rules.md` (đều ở `docs/standards/rules/`).
  - Test core lib: `10-core-lib-1-0-0.md` (mã `NC`). File này chỉ test phần riêng của service, không lặp lại hành vi của core.
- Lệnh chạy: `npm test` (`openapi:generate` rồi `node --test --import tsx "src/**/*.test.ts"`), `npm run build`.
- `Loại chạy`:
  - `unit`: test hàm/service, repository giả.
  - `http`: dựng app Express thật, gọi bằng `fetch` hoặc `supertest`, Mongo giả hoặc Testcontainers.
  - `mongo`: cần MongoDB thật.
  - `repo`: kiểm tra file, `package.json`, Dockerfile, manifest, import.
  - `contract`: so với response mà `ai-agent-mcrs` (Java) đang nhận. Cần chạy hai service.
  - `ops`: kiểm tra manifest realm Keycloak và Secret (repo `server-install`).
- Bốn nhóm theo thứ tự phát hành trong Plan:
  1. **Nhóm A** (Task 1–3, phát hành độc lập, **không chờ core**): SDK-001–SDK-017.
  2. **Nhóm B** (Task 4–5, cần core 1.0.0): SDK-020–SDK-053.
  3. **Nhóm C** (Task 6–7): SDK-060–SDK-073.
  4. **Nhóm D** (tuân thủ Rule Node 11, 12, 14; chạy xuyên các PR): SDK-080–SDK-093.
- **Chuẩn test theo Rule Node 14.1** (áp dụng cho mọi case trong file này):
  - Dùng `node:test` và `node:assert/strict`. Tên test mô tả hành vi (ví dụ `rejectsCallbackToMetadataAddress`), không chỉ tên method.
  - Inject clock và ID generator; **không** `sleep` tuỳ ý để chờ event (chờ theo sự kiện hoặc clock giả).
  - Không phụ thuộc credential production, API thật hay dữ liệu thật; mỗi test độc lập, không phụ thuộc thứ tự chạy; không mock private method.
  - Mỗi bug sửa có regression test; không sửa test để hợp thức hoá bug.
  - Phân quyền: mỗi endpoint đủ ba case (401 `COMMON_401`, 403 `COMMON_403`, 2xx với role thấp nhất) bằng `jwtWithRoles` của `core-security/testing`.
  - Tên file test mới dùng PascalCase theo Rule Node 4.1 (`LegacyContract.test.ts`). Test hiện có (`aiTask.routes.test.ts`…) giữ tên cũ cho tới khi module được chuyển sang cấu trúc `api/application/domain/infrastructure` (SDK-062).
- Token test: dùng JWKS và token giả của test; không dùng token Keycloak thật. Biến dùng chung:

  | Biến | Giá trị |
  |---|---|
  | `CONTEXT_PATH` | `/ai-agent-sdk-service` |
  | `OAUTH2_ISSUER_URI` / `OAUTH2_AUDIENCE` | `https://kc.test/realms/nc` / `ai-agent-sdk-service` |
  | `TOKEN_SERVICE` | role `AI_SDK_SERVICE`, `preferred_username = service-account-ai-agent-mcrs` |
  | `TOKEN_NO_ROLE` | token hợp lệ, không có role `AI_SDK_*` |
  | `TOKEN_WRONG_AUD` | chữ ký đúng, `aud = ai-agent-mcrs` |
  | Workspace A / B | `ws-a`, `ws-b` |

- **Hợp đồng cũ (legacy)** đang chạy, dùng làm baseline cho Nhóm A và B (đã xác nhận trong code):
  - Route dưới `/v1/ai/tasks`: `POST /execute`, `POST /execute/stream`, `POST /runs`, `GET /runs`, `GET /runs/:taskId`, `GET /runs/:taskId/live`; `/v1/admin/ai-agents`: `GET /`, `GET /:agentCode/health`.
  - `POST /runs` trả `202`. Danh sách: `page` bắt đầu từ 1 (mặc định 1), `size` mặc định 20, alias `limit` (1–100), body `{items, page, size, total}`. Stream là NDJSON.
  - Lỗi theo Problem Details (`PROBLEM_BASE = https://api.devtool.local/problems`).
- **Hợp đồng mới** (`/v1/internal/ai/tasks/**`, role `AI_SDK_SERVICE`): envelope chuẩn; `PageResponse` 0-based, `size` mặc định 10; thành công tạo mới trả **200** (quyết định #5, giữ như Java; 201/202 `chờ chốt` cùng core).
- **Trạng thái hiện tại (2026-12-07):**
  - Service chưa dùng core lib (không có import nào), `package.json` còn `ai-agent-sdk-api`, auth còn nhánh fail-open (`type: "none"`) và `apiToken` (`type: "static"`), ECB còn (`decryptEcb`, `aiTaskCallbackService.ts:287`), `cors()` wildcard ở `app.ts`, `process.exit(0)` ở `main.ts:78`, `/health` công khai, URL Elasticsearch mặc định `elasticsearch.103.77.243.66.nip.io` ở `env.ts:218`, nhiều fallback `process.cwd()`, `...process.env` vào CLI.
  - Nhóm A chạy được ngay (không cần core), mong đợi lúc này **FAIL** tới khi Task 1–3 xong. Nhóm B, C `BLOCKED` tới khi core 1.0.0 phát hành.
  - Có thay đổi chưa commit ở `aiTaskCallbackService.ts` (nhánh giải mã GCM `v1.<iv>.<data>`, xoá `lastOutputText`); SDK-040–SDK-043 cần chạy lại sau khi thay đổi này được commit hoặc loại bỏ.

---

## Nhóm A — Vá bảo mật và mất dữ liệu (không chờ core)

### SDK-001 Thiếu cấu hình Keycloak → service không khởi động
- Ưu tiên: P0 · Loại: Sec/Neg · Loại chạy: unit
- Spec: Spec §5 (P0 `authMiddleware.ts`), §8 · Plan: Task 1 Step 1
- Bước:
  1. Tạo cấu hình không có `keycloak` và không có `apiToken`; khởi tạo `createAuthMiddleware(config)` hoặc `createApp`.
     → Mong đợi: ném lỗi cấu hình, service **không khởi động**.
  2. Nếu vẫn dựng được app (giai đoạn chuyển tiếp trước khi có `AuthenticationFilter`): gọi `GET /v1/ai/tasks/runs` không token.
     → Mong đợi: 401; không bao giờ 200.
  3. Kiểm tra `request.authContext`.
     → Mong đợi: không tồn tại giá trị `{type: "none"}`.
- Không được xảy ra: request đi qua khi thiếu cấu hình (fail-open xác nhận ở `authMiddleware.ts`).
- Tự động hoá: `src/shared/auth/authMiddleware.test.ts` (mở rộng).

### SDK-002 Bỏ hẳn static API token
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit/repo
- Spec: Spec §5; Plan "Quyết định đã chốt" · Plan: Task 1
- Bước:
  1. Đặt `API_TOKEN_AUTH_ENABLED=true` và `API_TOKEN=abc` (mọi tên trong `API_TOKEN_ENV_NAMES`); gọi `GET /v1/ai/tasks/runs` với `Authorization: Bearer abc`.
     → Mong đợi: 401; biến bị bỏ qua.
  2. Tìm trong `src/` các chuỗi `apiToken`, `type: "static"`, `API_TOKEN_ENV_NAMES`, `staticToken`.
     → Mong đợi: không còn trong mã chạy (`env.ts`, `requestLog.ts`, `health.routes.ts`).
  3. `RequestLog.auth.type`.
     → Mong đợi: chỉ còn `keycloak` (và không còn `none`/`static`).
- Tự động hoá: `src/config/env.test.ts`, `src/shared/auth/authMiddleware.test.ts`.

### SDK-003 Audience bắt buộc, role chỉ từ `realm_access`
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit/http
- Spec: Spec §5; Rule Keycloak 2.3 · Plan: Task 1 Step 2
- Bước:
  1. `TOKEN_WRONG_AUD` gọi route bảo vệ.
     → Mong đợi: 401.
  2. Token không có `aud`.
     → Mong đợi: 401.
  3. Token `aud = ai-agent-sdk-service`, role chỉ nằm ở `resource_access.<client khác>.roles`.
     → Mong đợi: không được tính; 403 ở route cần role.
  4. Token đúng, role trong `realm_access.roles`.
     → Mong đợi: qua.
- Tự động hoá: `src/shared/auth/authMiddleware.test.ts`.

### SDK-004 Danh tính chỉ từ JWT đã verify
- Ưu tiên: P0 · Loại: Sec · Loại chạy: http
- Spec: Spec §4 (`requestContextMiddleware.ts`); Parity 5.2 · Plan: Task 1
- Bước:
  1. Request không token, kèm header `userId: attacker`.
     → Mong đợi: 401; log/`request-log` không ghi `attacker`.
  2. Request có JWT sai chữ ký nhưng payload chứa `sub: admin`.
     → Mong đợi: 401; `sub` không xuất hiện trong context hay log.
  3. User thường (token hợp lệ) gửi header `userId: attacker`.
     → Mong đợi: header bị bỏ qua.
  4. Service account `ai-agent-mcrs` gửi header `userId: u-123`.
     → Mong đợi: `userId` của request-log là `u-123`.
- Không được xảy ra: decode JWT chưa verify; fallback header `userId`.
- Tự động hoá: `src/shared/logging/requestContextMiddleware.test.ts`.

### SDK-005 `/health` không lộ cấu hình nội bộ
- Ưu tiên: P0 · Loại: Sec · Loại chạy: http
- Spec: Spec §4 (`health.routes.ts`), §5 · Plan: Task 1 (hoặc Task 5 khi chuyển readiness)
- Bước:
  1. `GET /health` không token.
     → Mong đợi: 404 trên cổng ứng dụng; hoặc nếu còn giai đoạn chuyển tiếp thì body không chứa `codexHome`, `homeRoot`, model, `staticToken`, `keycloak`, đường dẫn đĩa.
  2. Probe `GET :8081/actuator/health/readiness`.
     → Mong đợi: chỉ `{"status":"UP"|"DOWN"}` (Module core-starter §4).
  3. Thông tin chi tiết runtime.
     → Mong đợi: chỉ qua endpoint admin có quyền, 401/403 khi thiếu.
- Tự động hoá: `src/modules/runtime/health.routes.test.ts`.

### SDK-006 Không còn `KEYCLOAK_ADMIN*` và URL hạ tầng mặc định
- Ưu tiên: P0 · Loại: Sec · Loại chạy: repo
- Spec: Spec §2, §4 (`env.ts`), §5 · Plan: Task 1 / Task 6
- Bước:
  1. Tìm `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD` trong `src/`, `.env.example`, `k8s-configmap.yaml`, `cicd/k8s/*`.
     → Mong đợi: không còn.
  2. Tìm `elasticsearch.103.77.243.66.nip.io` và mọi IP/host mặc định trong `src/config/env.ts`.
     → Mong đợi: không còn; thiếu `LOG_ELASTIC_URL` thì Elasticsearch tắt.
  3. Khởi động service với `env` trống các biến log.
     → Mong đợi: không có kết nối ra IP ngoài.
- Tự động hoá: `scripts/scan-forbidden.mjs`, `src/config/env.test.ts`.

### SDK-007 Callback: HTTP-only destination và caller authorization
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Spec §5 (user decision 2026-12-08); Plan: Task 2 Step 1
- Bước:
  1. Service account có quyền gửi task, URL callback là `http://tradebot-mcrs.dev.svc.cluster.local:8080/v1/internal/ai-jobs/job-1/callback`, secret code hợp lệ.
     → Mong đợi: nhận callback theo URL của run; không cần host registry/config tĩnh.
  2. URL HTTPS, malformed, chứa userinfo hoặc fragment; chỉ có callback URL hoặc chỉ có secret code.
     → Mong đợi: từ chối trước khi gọi Keycloak token endpoint hoặc callback URL.
  3. Caller không có Keycloak service-account context/role gọi `/execute`, `/execute/stream` hoặc `/runs`.
     → Mong đợi: 401/403; không chạy agent, không mở NDJSON stream, không gửi callback.
  4. Caller dùng secret có credential `clientId` khác verified `authContext.clientId`.
     → Mong đợi: từ chối trước khi lấy/gửi access token.
- Không được xảy ra: log URL kèm query secret hoặc log/response chứa token/credential. Ngoại lệ đã duyệt: không kiểm tra host/IP/path ngoài scheme HTTP; xem ghi chú ngoại lệ trong Spec §8.
- Tự động hoá: `src/modules/ai-task/aiTaskCallbackService.test.ts`.

### SDK-008 Callback: redirect, timeout, binding secret to caller
- Ưu tiên: P0 · Loại: Sec/Bnd · Loại chạy: unit
- Spec: Spec §5; Module core-client §4 · Plan: Task 2
- Bước:
  1. Đích callback trả `302` sang URL khác.
     → Mong đợi: fetch dùng `redirect: "error"`; không gửi token theo redirect.
  2. Đích trả lời sau timeout.
     → Mong đợi: hủy sau timeout cấu hình; trạng thái callback `FAILED` ghi rõ; không treo task.
  3. Caller `clientId` X dùng secret có Keycloak credential `clientId` Y.
     → Mong đợi: từ chối trước khi lấy/gửi token (secret gắn với caller, không gắn với host callback).
  4. Header chứa secret/token khi gửi tới đích.
     → Mong đợi: chỉ gửi trong Authorization header tới URL callback của run; không log/echo token; redirect không được follow.
- Tự động hoá: `src/modules/ai-task/aiTaskCallbackService.test.ts`.

### SDK-009 Cô lập task theo Keycloak service account
- Ưu tiên: P0 · Loại: Sec · Loại chạy: http/unit
- Spec: Spec §5 (verified clientId owner); Plan Review Focus #3 · Plan: Task 2 Step 2
- Bước:
  1. Tạo run `task-a1` với verified service-account `clientId=ai-agent-mcrs`.
  2. `GET /runs/task-a1` với verified service-account `clientId=job-service`.
     → Mong đợi: 404 (không 403, không lộ tồn tại).
  3. `GET /runs` với verified service-account `clientId=job-service`.
     → Mong đợi: không chứa `task-a1`; `total` đếm theo caller.
  4. `GET /runs/task-a1/live` với verified service-account `clientId=job-service`.
     → Mong đợi: 404; stream không mở.
  5. Gửi `userId` giả bằng header/body khi tạo run.
     → Mong đợi: bỏ qua; owner vẫn là verified `clientId`.
  6. Run lịch sử không có `ownerId`.
     → Mong đợi: không xuất hiện trong list và detail trả 404.
  7. `ai-agent-mcrs` đọc lại.
     → Mong đợi: 200, đúng dữ liệu.
- Tự động hoá: `src/modules/ai-task/aiTaskRunRepository.test.ts`, `aiTask.routes.test.ts`.

### SDK-010 `workingDirectory` không fallback `process.cwd()`
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Spec §4 (`aiTask.routes.ts`), §5 · Plan: Task 2
- Bước:
  1. Task không truyền `workingDirectory`.
     → Mong đợi: chạy trong thư mục workspace đã cấp phát, hoặc 400; không chạy ở `process.cwd()`.
  2. `workingDirectory = ../../etc`, `C:\Windows`, đường dẫn tuyệt đối ngoài workspace root, symlink thoát ra ngoài.
     → Mong đợi: 400, không tạo process.
  3. `workingDirectory` hợp lệ bên trong workspace root.
     → Mong đợi: chạy.
- Tự động hoá: `src/modules/ai-task/aiTaskService.test.ts`.

### SDK-011 Biến môi trường truyền cho CLI qua whitelist
- Ưu tiên: P0 · Loại: Sec · Loại chạy: unit
- Spec: Spec §4 (`agent-runtime/*`), §5 · Plan: Task 2
- Bước:
  1. Đặt `MONGODB_URI`, `SERVICE_CLIENT_SECRET`, `AWS_SECRET_ACCESS_KEY` trong tiến trình service; chạy một task với CLI giả in `env`.
     → Mong đợi: CLI không thấy các biến này; chỉ thấy biến trong whitelist cấu hình.
  2. Cấu hình whitelist thêm một biến.
     → Mong đợi: biến đó được truyền.
- Không được xảy ra: `...process.env` truyền nguyên.
- Tự động hoá: `src/modules/agent-runtime/agentCliRuntime.test.ts`.

### SDK-012 Lỗi lưu task không nuốt, không trả trạng thái giả
- Ưu tiên: P0 · Loại: Neg · Loại chạy: unit/http
- Spec: Spec §5 (P1 `aiTaskService.ts`); Plan Review Focus #5 · Plan: Task 3
- Bước:
  1. Repository giả ném lỗi khi `saveRun` (Mongo ngắt).
     → Mong đợi: `startTask` ném lỗi; HTTP 5xx (đường cũ) hoặc `502/503` envelope (đường mới); **không** trả 202/200 với `status: ACCEPTED`.
  2. Kiểm tra queue/process.
     → Mong đợi: không có task nào được đưa vào hàng đợi hoặc chạy khi chưa lưu được.
  3. Cập nhật trạng thái cuối (`COMPLETED`) lỗi khi ghi.
     → Mong đợi: có log lỗi, run không bị báo hoàn thành giả; có đường phục hồi (SDK-013).
- Tự động hoá: `src/modules/ai-task/mongoAiTaskRunRepository.test.ts`, `aiTaskService.test.ts`.

### SDK-013 Hàng đợi có giới hạn và phục hồi sau khởi động lại
- Ưu tiên: P1 · Loại: Bnd/Neg · Loại chạy: unit
- Spec: Spec §5 (P1 "bounded queue, event lifecycle, recovery"); Rule Node 11.1, 11.2 · Plan: Task 3
- Bước:
  1. Cấu hình `AI_SDK_TASK_MAX_ACTIVE=2`, `AI_SDK_TASK_MAX_PENDING=20`. Gửi 30 task cùng lúc với runner chậm.
     → Mong đợi: tối đa 2 task `RUNNING`, tối đa 20 `QUEUED`; task thứ 23 bị từ chối có kiểm soát bằng mã riêng `AI_TASK_03` status 503 (Rule Node 11.1: core 1.0.0 chưa có mã chung cho 429/503, service khai báo mã riêng); bộ nhớ không tăng vô hạn. Semaphore một mình không được coi là hàng đợi có giới hạn.
  2. Khởi động lại service khi có run `RUNNING` trong DB.
     → Mong đợi: run được đánh dấu `FAILED/INTERRUPTED` hoặc tiếp tục theo cơ chế đã chốt; không kẹt `RUNNING` mãi.
- Ghi chú: deployment hiện có `replicas: 1`; test này khoá bounded queue/recovery cho một replica. Chưa scale-out cho tới khi có cơ chế claim task và event replay liên replica đã kiểm chứng.
- Tự động hoá: `src/modules/ai-task/AiTaskRunner.recovery.test.ts`.

### SDK-014 Không còn `cors()` wildcard
- Ưu tiên: P1 · Loại: Sec · Loại chạy: http
- Spec: Spec §4 (`app.ts`) · Plan: Task 1 hoặc Task 5
- Bước:
  1. Request có `Origin: https://evil.test` tới route bảo vệ.
     → Mong đợi: không có `Access-Control-Allow-Origin: *`.
  2. Origin trong `CORS_ALLOWED_ORIGINS`.
     → Mong đợi: được cho phép.
  3. `package.json` có phụ thuộc `cors`, `dotenv`.
     → Mong đợi: đã gỡ (SDK-061).
- Tự động hoá: `src/app.test.ts`.

### SDK-015 `request-log` không lưu body mặc định
- Ưu tiên: P1 · Loại: Sec · Loại chạy: unit
- Spec: Spec §4 (`request-log/*`) · Plan: Task 1
- Bước:
  1. Gửi `POST /v1/ai/tasks/runs` có prompt dài và token trong body.
     → Mong đợi: document `request-log` không chứa prompt/body; không chứa header `Authorization`.
  2. Bật cờ lưu body (nếu có).
     → Mong đợi: vẫn redact `token`, `password`, `secret`.
- Tự động hoá: `src/modules/request-log/requestLogService.test.ts`.

### SDK-016 Baseline hợp đồng cũ chụp **trước** khi đổi (snapshot)
- Ưu tiên: P0 · Loại: Reg · Loại chạy: http
- Spec: Spec §3 ("Giữ test hành vi cũ và thêm test mới trước khi chuyển") · Plan: Task 4 Step 1
- Bước:
  1. Chạy mỗi route legacy với dữ liệu cố định: `POST /execute`, `POST /execute/stream`, `POST /runs`, `GET /runs`, `GET /runs/:taskId`, `GET /runs/:taskId/live`, `GET /v1/admin/ai-agents`, `GET /v1/admin/ai-agents/:agentCode/health`.
     → Mong đợi: lưu snapshot (status, header, body đã chuẩn hoá `traceId`/thời gian) vào `src/modules/ai-task/__snapshots__/legacy-contract.json`.
  2. Snapshot bao gồm: `POST /runs` trả `202`; `GET /runs` `{items,page,size,total}`, `page` mặc định 1, `size` mặc định 20, alias `limit`; NDJSON từng dòng; lỗi dạng Problem Details; callback body.
     → Mong đợi: snapshot được commit **trước** mọi thay đổi ở Nhóm B; sau đó mọi PR chạy lại và không được lệch.
- Tự động hoá: `src/modules/ai-task/LegacyContract.test.ts`.

### SDK-017 Task còn chạy được sau khi thay đổi auth (hồi quy tính năng)
- Ưu tiên: P1 · Loại: Reg · Loại chạy: http
- Spec: Spec §5 cuối ("sync execution, async task, NDJSON, callback, agent-home, MCP preflight phải giữ semantics") · Plan: Task 1–3
- Bước:
  1. Với token hợp lệ: chạy một task đồng bộ (`/execute`), một task bất đồng bộ (`/runs`), một task stream.
     → Mong đợi: cùng kết quả như snapshot SDK-016.
  2. Preflight MCP `BLOCKED_MCP` vẫn cho chạy agent.
     → Mong đợi: hành vi không đổi (commit `f9f9d49`).
  3. `agent-home` đồng bộ (`sync-agent-home.mjs`) vẫn chạy.
     → Mong đợi: không đổi.
- Tự động hoá: `aiTaskService.test.ts`, `scripts/` smoke.

---

## Nhóm B — Đường dẫn mới, envelope, ECB, audit (cần core 1.0.0)

### SDK-020 Đường dẫn mới trả envelope chuẩn
- Ưu tiên: P0 · Loại: Pos · Loại chạy: http
- Spec: Spec §3, §8 #1; Parity 9.1 · Plan: Task 4 Step 2
- Bước (token `TOKEN_SERVICE`):
  1. `POST /ai-agent-sdk-service/v1/internal/ai/tasks/runs` body hợp lệ.
     → Mong đợi: HTTP **200** (không 201/202; `chờ chốt` cùng core); body `{traceId, path, status:200, data:{taskId, status}}`; `path` có context path.
  2. `GET /v1/internal/ai/tasks/runs/{taskId}`.
     → Mong đợi: envelope với `data` là run; thời gian dạng ISO UTC `Z`.
  3. `GET /v1/internal/ai/tasks/runs/khong-co`.
     → Mong đợi: 404 `COMMON_404`, envelope lỗi; không phải Problem Details.
  4. Body sai schema.
     → Mong đợi: 400 `COMMON_400` kèm `data.errors[]` `{field, code, message}`.
- Không được xảy ra: field `items`, `total` (hình dạng cũ) trên đường mới.
- Tự động hoá: `src/modules/ai-task/internalAiTask.routes.test.ts`.

### SDK-021 Ma trận quyền 401/403/2xx cho đường dẫn mới
- Ưu tiên: P0 · Loại: Sec · Loại chạy: http
- Spec: Spec §2, §8 #1–#2; Rule Keycloak 5, 11; Rule Node 12.1 · Plan: Task 4 Step 2
- Bước: với mỗi route `/v1/internal/ai/tasks/**` (run, list, detail, live, execute, execute/stream) và `/v1/admin/ai-agents/**`:
  1. Không token.
     → Mong đợi: 401 `COMMON_401`.
  2. `TOKEN_NO_ROLE`.
     → Mong đợi: 403 `COMMON_403`.
  3. `TOKEN_SERVICE` (`AI_SDK_SERVICE`).
     → Mong đợi: 2xx.
  4. Token user thường có role `AI_SDK_SERVICE`.
     → Mong đợi: theo quyết định đã chốt (đường nội bộ chỉ cho service account `ai-agent-mcrs`); ghi lại hành vi.
  5. Token có role `TRADE_BOT_AI` hoặc role tiền tố khác.
     → Mong đợi: 403.
  6. `/v1/admin/ai-agents/**` cần quyền `CAN_MANAGE_AGENT` = role `AI_SDK_ADMIN` (Rule Node 12.1), không dùng `AI_SDK_SERVICE`.
     → Mong đợi: service account `AI_SDK_SERVICE` nhận 403; token `AI_SDK_ADMIN` nhận 2xx.
  7. Quyền đọc `CAN_READ` = `AI_SDK_VIEWER`; `CAN_RUN_TASK` = `AI_SDK_OPERATOR` hoặc `AI_SDK_SERVICE`.
     → Mong đợi: `AI_SDK_VIEWER` đọc được danh sách/chi tiết nhưng `POST /runs` trả 403; `AI_SDK_OPERATOR` chạy được task.
  8. Run của user A, user B có cùng role gọi `GET /runs/{id}`.
     → Mong đợi: 404 (không 403) nếu run thuộc chủ khác theo quyết định ownership (Rule Node 12.1); kiểm tra ở application service, không ở filter.
- Không được xảy ra: route nào đó không có `@Permissions` (kiểm bằng test kiến trúc: router tạo bằng `secureRoutes`).
- Tự động hoá: `src/common/security/ControllerSecurity.test.ts`.

### SDK-022 `PageResponse` 0-based, `size` mặc định 10, sort allowlist
- Ưu tiên: P0 · Loại: Pos/Bnd/Neg · Loại chạy: http/contract
- Spec: Spec §4 (`aiTask.schemas.ts`); Parity 9.2 · Plan: Task 4
- Điều kiện trước: 25 run trong workspace.
- Bước:
  1. `GET /v1/internal/ai/tasks/runs` không tham số.
     → Mong đợi: `data.metadata = {totalPages:3, totalElements:25, size:10, currentPage:0}`, 10 phần tử.
  2. `page=2`.
     → Mong đợi: 5 phần tử, `currentPage = 2`.
  3. `page=3`.
     → Mong đợi: `data.data = []`, `currentPage = 3`.
  4. `size=100`; `size=101`; `page=-1`; `limit=10` (alias cũ).
     → Mong đợi: 100 hợp lệ; `size=101` và `page=-1` 400; `limit` bị bỏ qua (không có alias ở đường mới).
  5. `sort=createdAt,asc`; `sort=prompt,asc` (ngoài allowlist).
     → Mong đợi: hợp lệ / 400 `COMMON_400`.
  6. Cùng truy vấn trên đường cũ `GET /v1/ai/tasks/runs?page=1`.
     → Mong đợi: vẫn `{items,page,size,total}`, `page` 1-based (SDK-016).
- Tự động hoá: `internalAiTask.routes.test.ts`.

### SDK-023 `BLOCKED_CONFIG` → `AGENT_CONFIG_BLOCKED` `AI_TASK_02` status 424
- Ưu tiên: P0 · Loại: Neg · Loại chạy: http/contract
- Spec: Spec §2 (mã `AI_TASK_NN`), §4 (`aiTaskService.ts`); Parity 8.1 · Plan: Task 5
- Bước:
  1. Chạy task khi cấu hình agent bị chặn (`BLOCKED_CONFIG`).
     → Mong đợi (đường mới): HTTP 424; `errorCode = "AI_TASK_02"`; `status = 424`.
  2. Cùng tình huống trên đường cũ.
     → Mong đợi: hành vi cũ không đổi (SDK-016).
  3. Mã nằm ở `common/error/AiAgentSdkErrorCode.ts`, định dạng `AI_TASK_NN`; mã đã phát hành không đổi nghĩa.
     → Mong đợi: test bảo vệ danh sách mã (snapshot).
- Tự động hoá: `src/common/error/AiAgentSdkErrorCode.test.ts`, `aiTaskService.test.ts`.

### SDK-024 `/runs/:taskId/live` chỉ nhận `taskId`
- Ưu tiên: P1 · Loại: Neg · Loại chạy: http
- Spec: Spec §4 (`aiTask.routes.ts`); Plan: Task 4
- Bước:
  1. Đường mới: `GET /v1/internal/ai/tasks/runs/{threadId}/live` (id là threadId chứ không phải taskId).
     → Mong đợi: 404; không tìm theo `threadId`.
  2. `.../runs/{taskId}/live` hợp lệ, workspace đúng.
     → Mong đợi: stream mở.
  3. Đường cũ.
     → Mong đợi: giữ hành vi cũ cho đến khi cắt (SDK-016).
- Tự động hoá: `internalAiTask.routes.test.ts`.

### SDK-025 Stream: lỗi trước và sau khi gửi header
- Ưu tiên: P1 · Loại: Neg · Loại chạy: http
- Spec: Parity 9.3; Spec §4 (`errors.ts`: `toErrorResponse` trong stream) · Plan: Task 5
- Bước:
  1. Lỗi xác thực/validate trước khi gửi header stream.
     → Mong đợi: envelope lỗi, `Content-Type: application/json`.
  2. Lỗi trong lúc đang stream NDJSON (sau header).
     → Mong đợi: một dòng event lỗi chuẩn của protocol stream rồi đóng; không ghi JSON envelope thứ hai; không crash (`headersSent`).
  3. Client ngắt kết nối giữa chừng.
     → Mong đợi: run vẫn hoàn tất hoặc dừng theo thiết kế; không rò listener (kiểm số listener sau 100 lần ngắt).
  4. Backpressure: client đọc chậm.
     → Mong đợi: bộ nhớ không tăng vô hạn.
- Tự động hoá: `src/modules/ai-task/AiTaskStream.test.ts`.

### SDK-026 Hai đường dẫn chạy song song, dữ liệu dùng chung
- Ưu tiên: P0 · Loại: Reg · Loại chạy: http/mongo
- Spec: Spec §3, §7 · Plan: Task 4
- Bước:
  1. Tạo run bằng đường cũ `POST /v1/ai/tasks/runs`.
  2. Đọc run bằng đường mới `GET /v1/internal/ai/tasks/runs/{taskId}`.
     → Mong đợi: cùng dữ liệu (khác hình dạng response); cùng workspace.
  3. Tạo run bằng đường mới, đọc bằng đường cũ.
     → Mong đợi: tương tự.
  4. Đường cũ vẫn dùng `page` 1-based; đường mới 0-based trong cùng một phiên chạy.
     → Mong đợi: không ảnh hưởng nhau.
- Tự động hoá: `src/modules/ai-task/DualContract.test.ts`.

### SDK-030 ECB bị từ chối, GCM đọc được
- Ưu tiên: P0 · Loại: Sec/Neg · Loại chạy: unit
- Spec: Spec §4, §8 #4; Plan Review · Plan: Task 5 Step 1
- Bước:
  1. `decryptSecret` với bản ghi ECB (`aes-128-ecb`, dạng cũ).
     → Mong đợi: ném lỗi có chủ đích (mã lỗi rõ ràng, message không chứa plaintext hay key); không trả plaintext.
  2. Bản ghi GCM (`v1.<iv>.<data+tag>`, iv 12 byte, tag 16 byte, khoá 32 byte hoặc băm SHA-256 của chuỗi).
     → Mong đợi: giải mã đúng.
  3. GCM bị sửa 1 byte (authTag sai).
     → Mong đợi: ném lỗi, không trả plaintext sai.
  4. `iv` sai độ dài; `parts.length != 3`; `combined < 16 byte`.
     → Mong đợi: lỗi định dạng rõ ràng, không rơi sang ECB.
  5. Tìm `decryptEcb`, `legacyAesKey`, `aes-128-ecb` trong `src/`.
     → Mong đợi: không còn.
- Không được xảy ra: fallback ngầm sang ECB khi GCM thất bại.
- Tự động hoá: `src/modules/ai-task/aiTaskCallbackService.test.ts`.

### SDK-031 Script migrate secret ECB → GCM
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: mongo
- Spec: Spec §4, §7 (PR 6); Plan: Task 5 Step 2 (`scripts/migrate-callback-secrets.ts`)
- Điều kiện trước: collection secret có 3 bản ghi ECB hợp lệ, 1 GCM sẵn, 1 bản ghi hỏng.
- Bước:
  1. Chạy script ở chế độ dry-run.
     → Mong đợi: báo số bản ghi sẽ đổi, không ghi gì.
  2. Chạy script thật khi **có bản ghi hỏng**.
     → Mong đợi: script **dừng** ở bản ghi lỗi, báo rõ `_id` và lý do; các bản ghi đã chuyển là nhất quán (hoặc không chuyển bản nào theo thiết kế transaction); mã thoát khác 0.
  3. Xoá/sửa bản ghi hỏng, chạy lại.
     → Mong đợi: ba bản ECB thành GCM; plaintext sau giải mã không đổi; bản GCM sẵn không bị đụng.
  4. Chạy lần hai.
     → Mong đợi: không đổi gì (idempotent).
  5. Kết quả đính kèm PR.
     → Mong đợi: có log số đếm.
- Không được xảy ra: ghi đè bản ghi bằng plaintext; log secret.
- Tự động hoá: `scripts/migrate-callback-secrets.test.ts` (Testcontainers).

### SDK-032 Hợp đồng giải mã chung với `ai-agent-mcrs`
- Ưu tiên: P0 · Loại: Reg · Loại chạy: contract
- Spec: Spec §4, §8 #4 · Plan: Task 6 (PR 6)
- Bước:
  1. `ai-agent-mcrs` mã hoá secret bằng GCM, lưu vào `ai_agent_secret`; `ai-agent-sdk-service` giải mã.
     → Mong đợi: plaintext khớp.
  2. Ngược lại nếu có chiều ghi.
     → Mong đợi: khớp.
  3. Triển khai `ai-agent-sdk-service` bỏ ECB **trước** khi `ai-agent-mcrs` bỏ ECB.
     → Mong đợi: ghi nhận là sai thứ tự; kế hoạch deploy phải cùng một đợt (kiểm checklist PR 6).
- Tự động hoá: contract test ở PR 6 giữa hai service.

### SDK-040 Audit field đường mới `created_at`…, đường cũ `createdAt`
- Ưu tiên: P0 · Loại: Reg · Loại chạy: mongo
- Spec: Spec §4 (Mongo collection `ai_task_runs`); Parity 11.2 · Plan: Task 5/PR 6
- Bước:
  1. Tạo run bằng đường mới.
     → Mong đợi: document có `created_at`, `updated_at`, `created_by`, `updated_by` (BSON Date UTC).
  2. Cập nhật trạng thái.
     → Mong đợi: `created_*` không đổi, `updated_*` đổi.
  3. Job nền (recovery) cập nhật.
     → Mong đợi: `updated_by = service-account-ai-agent-sdk-service`.
  4. Đọc bản ghi cũ chỉ có `createdAt`.
     → Mong đợi: đường mới đọc được sau migration (SDK-041); trước migration không crash.
- Tự động hoá: `mongoAiTaskRunRepository.test.ts`.

### SDK-041 Script migrate field audit
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: mongo
- Spec: Spec §4 (hàng Mongo collection riêng), §7 PR 6 · Plan: Task 5/PR 6
- Điều kiện trước: `ai_task_runs` có 100 bản ghi với `createdAt`, 1 bản ghi thiếu `createdAt`.
- Bước:
  1. Dry-run.
     → Mong đợi: báo số bản ghi cần đổi và bản ghi thiếu.
  2. Chạy thật.
     → Mong đợi: **dừng khi gặp bản ghi lỗi**, báo `_id`; không đổi âm thầm.
  3. Sửa bản ghi lỗi, chạy lại.
     → Mong đợi: 100 bản ghi có `created_at` bằng đúng giá trị `createdAt` cũ (cùng instant); `createdAt` cũ được giữ hoặc loại theo kế hoạch rollback đã chốt.
  4. Đọc bằng đường cũ sau migration.
     → Mong đợi: vẫn trả `createdAt` đúng (không đổi hợp đồng cũ).
  5. Chạy lần hai.
     → Mong đợi: idempotent.
- Tự động hoá: `scripts/migrate-audit-fields.test.ts`.

### SDK-042 Truy cập dữ liệu `ai-agent-mcrs` theo quyết định #3 `(chờ chốt)`
- Ưu tiên: P0 · Loại: Sec · Loại chạy: ops/mongo
- Spec: Spec §6, §8 #3; Rule Deploy 4.1 · Plan: Task 6
- Bước (phương án A: user Mongo riêng):
  1. Dùng user của service để đọc `ai_agents`, `ai_agent_secret`.
     → Mong đợi: đọc được.
  2. Cùng user đọc/ghi collection khác của `ai-agent-mcrs`.
     → Mong đợi: bị từ chối (`not authorized`).
  3. Ghi vào `ai_agents`.
     → Mong đợi: bị từ chối.
- Bước (phương án B: API `/v1/internal/**` của `ai-agent-mcrs`):
  1. Service gọi API qua `core-client` mode `SERVICE`.
     → Mong đợi: token client credentials; 401/403 nếu thiếu role bên Java.
  2. Mongo URI của service không còn trỏ DB `ai-agent-mcrs`.
     → Mong đợi: kiểm bằng cấu hình.
- Không được xảy ra: một user DB dùng chung hai service (vi phạm Rule Deploy 4.1) mà không có ghi chú ngoại lệ.

### SDK-043 Gọi `ai-agent-mcrs` qua `core-client`
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: unit/contract
- Spec: Spec §4 (callback), Module core-client · Plan: Task 5
- Bước:
  1. Callback/HTTP tới `ai-agent-mcrs` dùng `HttpClient` mode `SERVICE`.
     → Mong đợi: có `Authorization: Bearer <token client ai-agent-sdk-service>`, `traceId`.
  2. Remote trả 4xx envelope.
     → Mong đợi: ném lại `AppException` cùng mã; 5xx → 502 `COMMON_502`.
  3. Đọc lỗi từ `ai-agent-mcrs` đã đổi sang envelope.
     → Mong đợi: `HttpErrorDecoder` hiểu; nếu `ai-agent-mcrs` còn core `0.0.x` thì adapter tự đọc envelope mới (Spec §3).
- Tự động hoá: `src/modules/ai-task/aiTaskCallbackService.test.ts`, contract test PR 6.

### SDK-050 Lỗi sang envelope trên đường mới, đường cũ giữ format cũ
- Ưu tiên: P0 · Loại: Reg · Loại chạy: http
- Spec: Spec §4 (`errors.ts`) · Plan: Task 5
- Bước:
  1. Đường mới lỗi 400, 401, 403, 404, 500.
     → Mong đợi: `COMMON_400/401/403/404/500` envelope.
  2. Đường cũ cùng lỗi.
     → Mong đợi: vẫn Problem Details theo snapshot (SDK-016).
  3. Lỗi 500 bất ngờ.
     → Mong đợi: message chung, không lộ stack, không lộ `cause`.
- Tự động hoá: `src/shared/problem.test.ts` (đổi thành test envelope cho đường mới).

### SDK-051 `process.exit(0)` bị gỡ; shutdown mượt
- Ưu tiên: P0 · Loại: Pos · Loại chạy: unit/http
- Spec: Spec §4 (`main.ts`) · Plan: Task 5
- Bước:
  1. Gửi `SIGTERM` khi có run đang chạy.
     → Mong đợi: readiness `DOWN`, ngừng nhận request mới, đóng Mongo, không `process.exit(0)` trong handler; tiến trình thoát tự nhiên sau khi dọn dẹp.
  2. Gửi `SIGTERM` hai lần.
     → Mong đợi: không lỗi, không đóng đôi.
  3. Run đang chạy khi tắt.
     → Mong đợi: được đánh dấu theo SDK-013, không mất trạng thái; drain có deadline 30 giây rồi ghi lại task chưa xong theo contract.
  4. Gây `unhandledRejection` và `uncaughtException`.
     → Mong đợi: log an toàn (đã redact), shutdown có kiểm soát, thoát với mã khác 0 để orchestrator restart; không tiếp tục chạy với state không đáng tin.
- Tự động hoá: `src/main.test.ts`.

### SDK-052 Mongo bắt buộc, không fallback
- Ưu tiên: P0 · Loại: Neg · Loại chạy: unit
- Spec: Spec §4 (`mongoClient.ts`) · Plan: Task 5
- Bước:
  1. Thiếu `MONGODB_URI`.
     → Mong đợi: không khởi động; message không lộ secret.
  2. Mongo không truy cập được lúc khởi động.
     → Mong đợi: readiness `DOWN`/không khởi động; không dùng bộ nhớ trong.
  3. Mongo ngắt giữa chừng.
     → Mong đợi: readiness `DOWN`; request ghi trả lỗi (SDK-012).
- Tự động hoá: `src/config/env.test.ts`, `src/shared/database/mongoClient.test.ts`.

### SDK-053 Env typed, đúng tên theo Rule Deploy 3.6
- Ưu tiên: P1 · Loại: Reg · Loại chạy: unit
- Spec: Spec §4 (`env.ts` 777 dòng); Parity 11.1 · Plan: Task 5
- Bước:
  1. Cấu hình bằng tên chuẩn: `APP_NAME`, `CONTEXT_PATH`, `SERVER_PORT=8080`, `MANAGEMENT_PORT=8081`, `OAUTH2_ISSUER_URI`, `OAUTH2_AUDIENCE`, `PUBLIC_ROUTES`, `CORS_ALLOWED_ORIGINS`, `MONGODB_URI`, `MONGODB_DB`, `SERVICE_CLIENT_ID/SECRET/TOKEN_URI`, `LOG_ELASTIC_URL`.
     → Mong đợi: parse đúng, validate bằng Zod lúc khởi động.
  2. Tên cũ (`KEYCLOAK_ALLOWED_CLIENTS`, `CODEX_API_ALLOWED_CLIENTS`, `LOG_ELASTIC_BASE_URL`).
     → Mong đợi: theo kế hoạch đổi tên đã chốt (ghi nhận, không đọc âm thầm).
  3. Boolean/number sai kiểu.
     → Mong đợi: khởi động thất bại, nêu tên biến.
  4. Cấu hình tách theo nhóm `*Properties.ts`, không còn file 777 dòng.
     → Mong đợi: kiểm kích thước file ≤ 400 dòng (Rule Node).
- Tự động hoá: `src/config/env.test.ts`.

---

## Nhóm C — Hạ tầng, triển khai, cắt đường cũ

### SDK-060 Cổng và probe theo Rule Deploy
- Ưu tiên: P0 · Loại: Pos · Loại chạy: http
- Spec: Spec §4 (`Dockerfile`, `cicd/k8s/*`); Rule Deploy 5.6; Module core-starter §4 · Plan: Task 6
- Bước:
  1. Khởi động service.
     → Mong đợi: HTTP ở 8080, management ở 8081.
  2. `GET :8081/actuator/health/liveness` và `/readiness`.
     → Mong đợi: `{"status":"UP"}`; readiness gồm Mongo.
  3. `Deployment` có `livenessProbe`, `readinessProbe` trỏ vào 8081; `Service` không expose 8081 ra Ingress.
     → Mong đợi: kiểm manifest.
  4. `GET :8080/actuator/**` và `/health`.
     → Mong đợi: 404.
- Tự động hoá: `src/main.test.ts`, `scripts/verify-k8s.mjs`.

### SDK-061 Tên package và dependency
- Ưu tiên: P1 · Loại: Reg · Loại chạy: repo
- Spec: Spec §1, §4 (`package.json`) · Plan: Task 5
- Bước:
  1. `package.json.name`.
     → Mong đợi: `ai-agent-sdk-service` (không còn `ai-agent-sdk-api`); cập nhật Deployment, image, client Keycloak cùng tên.
  2. `dependencies`.
     → Mong đợi: không còn `cors`, `dotenv`; có `@devtoolapplication/core-*` đúng `1.0.0`, tên chữ thường.
  3. File đã gỡ: `src/shared/errors.ts`, `asyncHandler.ts`, `sse.ts`, `http/basePath.ts`.
     → Mong đợi: không còn, không còn import tới chúng.
  4. `npm ci && npm run build && npm test` trong môi trường sạch.
     → Mong đợi: pass 100%.
- Tự động hoá: CI.

### SDK-062 Cấu trúc thư mục theo Rule Node
- Ưu tiên: P2 · Loại: Reg · Loại chạy: repo
- Spec: Spec §5 cuối (cấu trúc đích); Rule Node 2.2 · Plan: Task 5
- Bước:
  1. Quét `src/modules/ai-task`.
     → Mong đợi: `api/AiTaskController.ts`, `application/AiTaskCommandService.ts`, `AiTaskQueryService.ts`, `domain/model`, `domain/type`, `infrastructure/persistence/AiTaskRunRepository(.Impl).ts`; adapter Codex/Claude ở `integrations/<provider>`.
  2. Import hướng `api → application → domain ← infrastructure`.
     → Mong đợi: không vòng, `domain` không import Express/Mongo.
  3. Import ESM có đuôi `.js`; `tsoa.json` trỏ đúng controller mới.
     → Mong đợi: `npm run build` pass.
  4. `aiTaskService.ts` (414 dòng) đã tách.
     → Mong đợi: không class > 400 dòng.
- Tự động hoá: `ArchitectureRules.test.ts` (dependency-cruiser).

### SDK-063 Keycloak, role, Secret (repo `server-install`)
- Ưu tiên: P0 · Loại: Sec · Loại chạy: ops
- Spec: Spec §2; Rule Keycloak 2.3, 3.1, 7.2; Rule Deploy 4.1 · Plan: Task 6
- Bước:
  1. Script verify đọc realm.
     → Mong đợi: có client `ai-agent-sdk-service` (confidential, service account), audience `ai-agent-sdk-service`.
  2. Client `ai-agent-mcrs` có Audience mapper `ai-agent-sdk-service`.
     → Mong đợi: có; thiếu thì script báo lỗi.
  3. Role.
     → Mong đợi: tên có tiền tố `AI_SDK` (`AI_SDK_SERVICE`); role không tiền tố → script báo lỗi.
  4. Service account `ai-agent-mcrs` được gán `AI_SDK_SERVICE` kèm comment lý do trong file realm.
     → Mong đợi: có comment.
  5. Secret `ai-agent-sdk-service-secret` (đổi từ `ai-agent-sdk-secret`).
     → Mong đợi: file `.../secrets/dev-tool-application/ai-agent-sdk-service-secret.env`; **không** chứa `KEYCLOAK_ADMIN`, `KEYCLOAK_ADMIN_PASSWORD`; có `secret.keys` và `secret.example.env` ở `cicd/k8s/`.
  6. Repo service không chứa giá trị secret thật.
     → Mong đợi: quét không thấy.
- Tự động hoá: `server-install/scripts/verify-keycloak-realm.mjs`.

### SDK-064 Image và CI không lộ token
- Ưu tiên: P0 · Loại: Sec · Loại chạy: repo
- Spec: Spec §4 (`Dockerfile`, `Jenkinsfile`); Rule Deploy · Plan: Task 6
- Bước:
  1. Xem `Dockerfile`.
     → Mong đợi: token GitHub Packages không đi qua `ARG`/`ENV` build arg của Kaniko; cài package private bằng token của bước CI.
  2. `docker history` của image build.
     → Mong đợi: không có token.
  3. Kiểm layer: `.npmrc` chứa token.
     → Mong đợi: không có trong image cuối.
  4. Image chạy non-root, tag theo commit.
     → Mong đợi: đúng Rule Deploy.
- Tự động hoá: `scripts/verify-image.mjs`.

### SDK-065 ConfigMap/Secret tách riêng, rollout an toàn
- Ưu tiên: P1 · Loại: Reg · Loại chạy: ops
- Spec: Rule Deploy (ConfigMap `config.env`, Secret `<service>-secret`, `rollout status`, `rollout undo`) · Plan: Task 6
- Bước:
  1. `k8s-configmap.yaml` ở gốc service.
     → Mong đợi: chuyển vào `cicd/k8s/`; chỉ cấu hình không bí mật.
  2. Triển khai bản mới.
     → Mong đợi: `kubectl rollout status` thành công; nếu readiness lỗi thì `rollout undo` được ghi trong Jenkinsfile.
  3. Biến cấu hình mới có trong ConfigMap, bí mật nằm trong Secret.
     → Mong đợi: đối chiếu `secret.keys`.
- Tự động hoá: `scripts/verify-k8s.mjs`.

### SDK-066 Swagger theo cờ
- Ưu tiên: P2 · Loại: Sec · Loại chạy: http
- Spec: Spec §4 (`openapi/*`) · Plan: Task 5
- Bước:
  1. `SWAGGER_ENABLED=false`.
     → Mong đợi: `/v3/api-docs`, `/swagger-ui` 404.
  2. `SWAGGER_ENABLED=true`.
     → Mong đợi: có; mô tả model theo envelope.
  3. Build `npm run build`.
     → Mong đợi: `openapi:generate` không lỗi; spec tsoa khớp route.
- Tự động hoá: `src/modules/openapi/OpenApi.test.ts`.

### SDK-070 Contract test với `ai-agent-mcrs`
- Ưu tiên: P0 · Loại: Reg · Loại chạy: contract
- Spec: Spec §3, §7 (PR 6 điều kiện hoàn thành); Plan: Task 6 · Parity 13.2 (migration đồng bộ `ai-agent-mcrs`)
- Điều kiện trước: `ai-agent-mcrs` đã đổi adapter sang đường dẫn mới và envelope.
- Bước:
  1. `ai-agent-mcrs` gọi `POST /v1/internal/ai/tasks/runs` bằng token client credentials của chính nó (role `AI_SDK_SERVICE`).
     → Mong đợi: 200 envelope; Java `ErrorDecoder` đọc thành công.
  2. `GET .../runs?page=0&size=10`.
     → Mong đợi: Java đọc `PageResponse` đúng.
  3. Các lỗi 400/404/424.
     → Mong đợi: Java `ErrorDecoder` ném lại đúng mã và status.
  4. Stream NDJSON và callback body.
     → Mong đợi: không đổi so với trước migration.
  5. Token thiếu audience `ai-agent-sdk-service`.
     → Mong đợi: 401 (kiểm Audience mapper ở SDK-063).
  6. Thứ tự deploy: SDK trước, Java sau và ngược lại.
     → Mong đợi: ghi nhận cả hai không gãy (đường cũ còn song song).
- Không được xảy ra: đổi envelope mà `ai-agent-mcrs` chưa đọc được (breaking change).
- Tự động hoá: contract test PR 6 (hai service).

### SDK-071 Điều kiện cắt đường cũ
- Ưu tiên: P0 · Loại: Reg · Loại chạy: ops
- Spec: Spec §7 (PR 7 "Không còn consumer đường dẫn cũ") · Plan: Task 7
- Bước:
  1. Đo log truy cập đường cũ `/v1/ai/tasks/**` trong 7 ngày.
     → Mong đợi: 0 request (từ mọi client, kể cả `ai-agent-mcrs`).
  2. Kiểm `KEYCLOAK_ALLOWED_CLIENTS` và các client khác từng gọi đường cũ.
     → Mong đợi: không còn client nào.
- Không được xảy ra: cắt khi vẫn còn consumer.

### SDK-072 Sau khi cắt: đường cũ 404, đường mới không đổi
- Ưu tiên: P0 · Loại: Reg · Loại chạy: http
- Spec: Plan Task 7 · Plan: Task 7 Step 1–4
- Bước:
  1. `GET /v1/ai/tasks/runs`, `POST /v1/ai/tasks/execute`, `GET /v1/ai/tasks/runs/x/live`.
     → Mong đợi: 404 `COMMON_404` (sau xác thực: 401 nếu không token).
  2. Toàn bộ test đường mới (SDK-020–SDK-026) chạy lại.
     → Mong đợi: pass.
  3. Snapshot legacy (SDK-016) đã gỡ và thay bằng test đường cũ trả 404.
     → Mong đợi: không còn code `aiTask.routes.ts` cũ.
  4. `npm test` toàn bộ.
     → Mong đợi: pass 100%.
- Tự động hoá: `src/modules/ai-task/aiTask.routes.test.ts` (đổi).

### SDK-073 Rollback
- Ưu tiên: P1 · Loại: Reg · Loại chạy: ops
- Spec: Spec §5 cuối ("mỗi PR có mục tiêu, regression test, rollback/migration rõ") · Plan: Task 5–7
- Bước:
  1. Sau migration audit, `rollout undo` về image cũ.
     → Mong đợi: image cũ đọc được dữ liệu: bản ghi có cả `createdAt` (cũ) và `created_at` (mới) hoặc có script đảo.
  2. Sau khi bỏ ECB, secret đã chuyển GCM.
     → Mong đợi: image cũ (còn ECB) vẫn đọc được GCM `v1.` hoặc có kế hoạch giữ secret cũ; ghi rõ điều kiện không thể rollback.
  3. Khi rollback image, đường cũ vẫn phục vụ.
     → Mong đợi: có.
- Tự động hoá: checklist PR 6 và PR 7.

---

## Nhóm D — Tuân thủ Rule Node (§11, §12, §14)

### SDK-080 Cổng CI: lint, typecheck, test, build, arch:check
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo
- Spec: Rule Node 14.2 · Plan: Task 5 (PR 6)
- Điều kiện trước: lockfile commit, Node 24.
- Bước:
  1. `npm ci`.
     → Mong đợi: cài theo lockfile, không thay đổi `package-lock.json`; token registry không xuất hiện trong log.
  2. `npm run lint`, `npm run typecheck`, `npm run test`, `npm run build`, `npm run arch:check`.
     → Mong đợi: năm script **tồn tại** trong `package.json` và pass. Script thiếu thì thêm trong migration; không coi là đã pass khi chưa chạy.
  3. ESLint bật `no-explicit-any`, `no-floating-promises`, `no-misused-promises`, `no-non-null-assertion` (hoặc exception có lý do), `consistent-type-imports`, `max-lines`, `max-lines-per-function`, `max-params`, `max-depth`.
     → Mong đợi: thêm một file thử vi phạm từng rule thì CI đỏ.
  4. Thêm `// @ts-ignore` hoặc `eslint-disable` không lý do.
     → Mong đợi: CI từ chối; `@ts-expect-error` chỉ cho test kiểu hoặc có giải thích.
  5. Sinh lại OpenAPI rồi so với bản commit.
     → Mong đợi: không drift (SDK-093).
- Hiện trạng: `package.json` chỉ có `build` và `test`; chưa có `lint`, `typecheck`, `arch:check`.
- Tự động hoá: pipeline `Jenkinsfile`.

### SDK-081 Kiểm tra kiến trúc tự động (tương đương ArchUnit của Java)
- Ưu tiên: P0 · Loại: Reg · Loại chạy: repo
- Spec: Rule Node 2.3, 10.3, 14.2 · Plan: Task 5
- Bước (dependency-cruiser + quy tắc quét mã trên dependency graph thật; mỗi quy tắc có test cho cấu hình bằng file vi phạm giả):
  1. Vòng phụ thuộc giữa các file/module.
     → Mong đợi: CI đỏ (`no-circular`).
  2. `domain` import `api`/`application`/`infrastructure`/`integrations`.
     → Mong đợi: CI đỏ (`domain-no-outer-layers`).
  3. `common/` import `modules/`; module A import file nội bộ của module B; `application` import adapter cụ thể.
     → Mong đợi: CI đỏ.
  4. Import SDK provider (Codex/Claude/MCP) ngoài `integrations/<provider>`; import `mongodb` ngoài persistence/connection; import `express` ngoài api/bootstrap.
     → Mong đợi: CI đỏ.
  5. `Router()` của Express trong `modules/*/api/` (trừ `api/anonymous/`); router không tạo bằng `secureRoutes`.
     → Mong đợi: CI đỏ.
  6. Gọi `anyRole` ngoài `common/security/Permissions.ts`; chuỗi `hasRole(` rải rác.
     → Mong đợi: CI đỏ.
  7. `JSON.parse` trong `modules/` (phải dùng `JsonCodec`); `response.json(` trong controller (phải dùng `sendResponse`); `process.env` ngoài config layer.
     → Mong đợi: CI đỏ.
  8. Import alias, relative path, type-only import và dynamic import.
     → Mong đợi: vẫn bị phát hiện (không chỉ so chuỗi tên thư mục).
- Tự động hoá: `.dependency-cruiser.cjs` và `ArchitectureRules.test.ts`.

### SDK-082 Giới hạn kích thước và độ phức tạp
- Ưu tiên: P1 · Loại: Reg · Loại chạy: repo
- Spec: Rule Node 3 (bảng "Giới hạn kích thước"), 14.3 · Plan: Task 5
- Bước:
  1. Đo file/class production (trừ generated, fixture, lockfile).
     → Mong đợi: không file/class > 400 dòng; cảnh báo khi > 250. Hiện trạng cần tách: `env.ts` (777 dòng), `aiTaskService.ts` (414 dòng).
  2. Function/method.
     → Mong đợi: ≤ 40 dòng (NÊN ≤ 25); tham số ≤ 4 (> 4 thì gom object có kiểu); lồng if/for/try ≤ 3.
  3. Dependency của một class/use case.
     → Mong đợi: ≤ 7 (NÊN ≤ 5), tính thực tế, không gói 15 trường vào một object `dependencies`.
  4. Endpoint trong controller.
     → Mong đợi: ≤ 12 (NÊN ≤ 8).
  5. Số file production cùng cấp một thư mục.
     → Mong đợi: ≤ 10.
  6. Tên cấm: `Helper`, `Manager`, `Processor`, `Common`, `V2`, `New`, `Old` cho class; `process`, `handle`, `doWork`, `execute`, `run` làm tên method chung chung.
     → Mong đợi: không còn.
- Tự động hoá: ESLint (`max-lines`…) và `scripts/check-size.mjs`.

### SDK-083 State machine task và cạnh tranh cancel/complete
- Ưu tiên: P0 · Loại: Neg/Race · Loại chạy: unit/mongo
- Spec: Rule Node 11.2 · Plan: Task 3
- Bước:
  1. Đi qua các chuyển trạng thái hợp lệ: `QUEUED → RUNNING → COMPLETED | FAILED | CANCELLED | TIMEOUT`.
     → Mong đợi: thành công; mỗi lần ghi bằng conditional write (filter theo `_id` và trạng thái hiện tại) và kiểm tra `matchedCount`.
  2. Chuyển không hợp lệ (`COMPLETED → RUNNING`, `CANCELLED → COMPLETED`).
     → Mong đợi: bị từ chối, trạng thái cuối giữ nguyên.
  3. `cancel` và `complete` đến cùng lúc (chạy 100 lần với thứ tự ngẫu nhiên, clock/`Promise` điều khiển).
     → Mong đợi: đúng một trạng thái cuối; terminal state không bị ghi đè; event terminal nhất quán với trạng thái.
  4. Task `BLOCKED_*` (preflight).
     → Mong đợi: là trạng thái định nghĩa rõ trong state machine, không tự thêm rải rác.
  5. Server sinh `taskId`; client retry create với cùng idempotency key (nếu hợp đồng yêu cầu).
     → Mong đợi: nhận lại cùng run, không tạo bản thứ hai. `threadId` không được dùng làm `taskId`.
  6. Một runner dùng chung cho sync/async/stream.
     → Mong đợi: không lặp `create/append/complete/fail` ở từng endpoint.
- Tự động hoá: `AiTaskRunner.test.ts`, `AiTaskRunRepositoryImpl.test.ts`.

### SDK-084 Event: sequence, trạng thái callback tách riêng, bộ đệm ghi có giới hạn
- Ưu tiên: P0 · Loại: Pos/Neg · Loại chạy: unit/mongo
- Spec: Rule Node 11.2; Spec §5 (P1 event lifecycle) · Plan: Task 3
- Bước:
  1. Ghi 1000 event của một task.
     → Mong đợi: `sequence` tăng dần từ 1 theo từng task, unique `(taskId, sequence)`; retry ghi lại cùng event không tạo bản trùng (idempotent).
  2. Tìm giá trị đặc biệt `Number.MAX_SAFE_INTEGER` làm sequence.
     → Mong đợi: không có.
  3. Callback tới đích thất bại.
     → Mong đợi: `callbackState = FAILED` (hoặc tương đương); `status` của task vẫn `COMPLETED`. Execution state và callback delivery state là hai trường riêng.
  4. Callback chỉ gửi **sau** khi kết quả đã bền vững; retry có giới hạn.
     → Mong đợi: thứ tự ghi DB rồi gửi; hết lượt retry thì ghi trạng thái, không bỏ qua lỗi terminal update.
  5. CLI in 100 000 dòng stdout trong 1 giây.
     → Mong đợi: ghi theo batch và flush; `pendingWrites` có giới hạn; khi quá tải/ghi lỗi có policy rõ (bỏ event ít quan trọng, đếm số bị bỏ), không ghi DB mỗi chunk, không tăng bộ nhớ vô hạn.
  6. Truy vấn event của task có 1 triệu event.
     → Mong đợi: có phân trang/cursor và retention; không tải toàn bộ vào RAM.
- Tự động hoá: `AiTaskEventWriter.test.ts`.

### SDK-085 Recovery và 202 chỉ sau khi tiếp nhận bền vững
- Ưu tiên: P0 · Loại: Neg · Loại chạy: mongo
- Spec: Rule Node 11.2; Plan Review Focus #5 · Plan: Task 3
- Bước:
  1. Đường cũ `POST /v1/ai/tasks/runs` (trả 202). Làm `saveRun` thất bại.
     → Mong đợi: không trả 202; trả lỗi (SDK-012).
  2. Lưu DB thành công rồi tiến trình chết trước khi chạy (task `QUEUED` còn trong DB, RAM trống).
     → Mong đợi: sau khởi động lại, recovery đưa task `QUEUED` quay lại hàng đợi, hoặc đánh dấu lỗi theo cơ chế đã chọn.
  3. Task `RUNNING` có `heartbeat`/lease quá hạn.
     → Mong đợi: đánh dấu `FAILED/TIMEOUT` hoặc nhận lại; không kẹt vĩnh viễn.
  4. Hai replica cùng khởi động.
     → Mong đợi: bỏ qua trong migration này vì deployment giữ một replica; đây là gate bắt buộc trước khi tăng replica: lease/điều kiện ghi không chạy trùng task và event replay không dựa vào `EventEmitter` đơn process.
  5. Hệ thống chỉ cam kết at-least-once.
     → Mong đợi: tài liệu/log không tuyên bố exactly-once.
- Tự động hoá: `AiTaskRunner.recovery.test.ts`.

### SDK-086 Chạy CLI an toàn (Codex/Claude)
- Ưu tiên: P0 · Loại: Sec/Neg · Loại chạy: unit (fake `ProcessRunner`)
- Spec: Rule Node 11.3; Spec §4 (`agent-runtime/*`) · Plan: Task 2
- Bước:
  1. Gọi qua port `ProcessRunner`, kiểm tra tham số `spawn`.
     → Mong đợi: `shell: false`; `command` và `args` là mảng riêng; input người dùng không được ghép vào chuỗi shell. Thử prompt chứa `; rm -rf /`, `$(whoami)`, `` `id` ``, ký tự xuống dòng.
     → Mong đợi: nằm nguyên trong một phần tử `args` hoặc stdin, không được diễn giải.
  2. Executable, model/provider, mode (sandbox/approval).
     → Mong đợi: chỉ chọn trong danh sách cho phép của policy; yêu cầu `full access` mà policy không bật thì bị từ chối. Mặc định quyền tối thiểu.
  3. `workingDirectory` là symlink trỏ ra ngoài workspace root.
     → Mong đợi: bị từ chối bằng `realpath` (không chỉ so tiền tố chuỗi); `..` và đường dẫn tuyệt đối ngoài root cũng bị từ chối.
  4. Process không thoát khi hết deadline.
     → Mong đợi: terminate rồi escalate (kill mạnh) sau grace; thu dọn cây process, file tạm, timer, handle; không coi `kill()` là đã dừng.
  5. stdout/stderr 100 MB.
     → Mong đợi: bị cắt theo giới hạn byte, không nối chuỗi vô hạn; raw stderr, command, env **không** trả cho client và không log ở mức info.
  6. Golden fixture của từng provider: output hợp lệ; output malformed; exit code khác 0; lỗi `spawn` (ENOENT); cancel giữa chừng; timeout.
     → Mong đợi: mỗi tình huống ra trạng thái và mã lỗi đúng; parser Codex và Claude tách riêng, config provider không lan vào application.
  7. Output có schema bắt buộc.
     → Mong đợi: kiểm tra schema; sai thì lỗi rõ ràng, không trả `undefined`.
  8. Một smoke test tích hợp có kiểm soát với CLI thật hoặc CLI giả cùng giao thức.
     → Mong đợi: chạy được ở môi trường dev, không chạy ở CI công cộng.
- Tự động hoá: `CodexCliRuntime.test.ts`, `ClaudeCliRuntime.test.ts`, `ProcessRunner.test.ts`.

### SDK-087 Stream NDJSON: replay/live, backpressure, vòng đời
- Ưu tiên: P0 · Loại: Race/Neg · Loại chạy: http
- Spec: Rule Node 11.4, 14.1 (Streaming) · Plan: Task 4
- Bước:
  1. Mở stream cho task đang chạy.
     → Mong đợi: event có `type` rõ (`accepted`, `preflight`, `stdout`, `result`, `error`, `heartbeat`), `taskId` và `sequence` khi cần replay; heartbeat không được lưu như event bền.
  2. Phát event trong lúc replay (race giữa snapshot và subscribe), lặp 200 lần với thứ tự ngẫu nhiên.
     → Mong đợi: không mất event; không trùng (dedup theo `sequence`); hàng đợi live trong lúc replay có giới hạn.
  3. Event terminal đến trong lúc replay.
     → Mong đợi: stream đóng đúng; không treo kết nối.
  4. Client đọc chậm (`write()` trả `false`).
     → Mong đợi: chờ `drain` với timeout rồi ngắt client chậm; bộ nhớ không tăng.
  5. Client ngắt kết nối.
     → Mong đợi: cleanup idempotent (listener, timer); task nền **không** bị huỷ trừ khi hợp đồng quy định.
  6. `close`, `error`, terminal và shutdown xảy ra cùng lúc.
     → Mong đợi: cleanup chỉ một lần; số listener về 0.
  7. Kiểm tra kiểu của hàng đợi event.
     → Mong đợi: không dùng `any[]`.
  8. Xác thực/quyền task, validate và kiểm tra resource **trước khi gửi header**.
     → Mong đợi: lỗi thì trả envelope; sau khi gửi header chỉ gửi frame lỗi terminal an toàn rồi đóng (SDK-025).
  9. Hai replica: client kết nối replica B cho task chạy ở A.
     → Mong đợi: bỏ qua trong migration này khi deployment giữ một replica; phải có durable event source trước khi scale-out, không coi `EventEmitter` đơn process là đủ.
- Tự động hoá: `NdjsonStreamWriter.test.ts`, `AiTaskStreamService.test.ts`.

### SDK-088 Validate request nghiêm ngặt ở controller
- Ưu tiên: P0 · Loại: Neg · Loại chạy: http
- Spec: Rule Node 9.2 · Plan: Task 4
- Bước:
  1. Body có field thừa (`{"prompt":"x","isAdmin":true}`) với body có hợp đồng đóng.
     → Mong đợi: 400 `COMMON_400` (`.strict()`); field thừa không tới use case.
  2. Query: `size=10abc`, `page=1.5`, `enabled=treu`, `enabled=false` (chuỗi).
     → Mong đợi: `10abc`, `1.5`, `treu` bị 400; `false` được hiểu là boolean `false` (không dùng `Boolean('false')`).
  3. ISO datetime không có múi giờ, hoặc `from > to`.
     → Mong đợi: 400 với `errors[].field` đúng.
  4. Body quá lớn; media type sai.
     → Mong đợi: 413 và 415 với `COMMON_400` (NC-024).
  5. Mọi controller parse bằng `XxxRequest.schema.parse(...)`; không `request.body as Dto`.
     → Mong đợi: quét mã không thấy `as ` ép kiểu body (SDK-081).
  6. Response không chứa field bí mật (`secret`, `token`, `callbackSecret`, raw document Mongo).
     → Mong đợi: mapping tường minh `XxxResponse.from`, không spread document.
- Tự động hoá: `StartAiTaskRequest.test.ts`, `AiTaskController.test.ts`.

### SDK-089 MongoDB: index, ghi nguyên tử, lô, chuẩn hoá null
- Ưu tiên: P1 · Loại: Pos/Neg · Loại chạy: mongo
- Spec: Rule Node 9.4 · Plan: Task 3, 5
- Bước:
  1. Khởi động với DB trống.
     → Mong đợi: index cần cho query và unique (`(taskId, sequence)`, `taskId`) có trước khi readiness `UP`, hoặc có migration CI xác nhận.
  2. `create` hai lần cùng `taskId`.
     → Mong đợi: lần hai lỗi unique (409), không upsert âm thầm.
  3. Update với filter `_id` + trạng thái, `matchedCount = 0`.
     → Mong đợi: use case phát hiện và xử lý (không báo thành công).
  4. Pagination lớn.
     → Mong đợi: có tie-breaker `_id` trong sort; không `skip` rất lớn cho event stream (dùng cursor).
  5. `insertMany`/`bulkWrite` có một phần tử lỗi.
     → Mong đợi: phát hiện partial failure, không bỏ qua lỗi lô.
  6. Driver trả `null`.
     → Mong đợi: adapter chuẩn hoá thành `undefined` cho `find`.
  7. Không có `ObjectId`, `Collection`, `Filter` ở domain/application; dùng `Filter<T>` có kiểu thay `Record<string, unknown>`.
     → Mong đợi: quét import (SDK-081).
  8. Tên field audit.
     → Mong đợi: `created_at`… như SDK-040.
- Tự động hoá: `AiTaskRunRepositoryImpl.test.ts` (Testcontainers).

### SDK-090 Cấu hình: chỉ đọc `process.env` ở config layer
- Ưu tiên: P1 · Loại: Neg · Loại chạy: unit/repo
- Spec: Rule Node 9.5 · Plan: Task 5
- Bước:
  1. Quét `process.env` ngoài `common/config` và `bootstrap`.
     → Mong đợi: không có (kể cả adapter CLI; adapter nhận env đã whitelist qua config).
  2. Biến riêng của service: `AI_SDK_TASK_MAX_ACTIVE=abc`, `=0`, `=-1`, `=5.5`; `AI_SDK_CALLBACK_HTTPS_ONLY=treu`.
     → Mong đợi: khởi động thất bại, thông báo nêu tên biến, không in giá trị secret. `parseInt('123abc')` không được dùng.
  3. File cấu hình tuỳ chọn (agent/provider từ TOML/JSON): không tồn tại.
     → Mong đợi: bỏ qua chỉ khi `ENOENT`.
  4. File cấu hình có quyền đọc bị từ chối (`EACCES`), hỏng nội dung, không đúng schema.
     → Mong đợi: lỗi rõ ràng, **không** bỏ qua.
  5. Dữ liệu cấu hình từ DB.
     → Mong đợi: validate bằng schema runtime.
  6. `.env.example`.
     → Mong đợi: chỉ placeholder an toàn; không URL/IP thật, không secret.
  7. Mỗi file `*Properties.ts` một nhóm cấu hình, ≤ 400 dòng; config core không bị copy lại.
     → Mong đợi: kiểm bằng quét.
- Tự động hoá: `AiTaskQueueProperties.test.ts`, `scripts/scan-forbidden.mjs`.

### SDK-091 Rate limit, giới hạn body, thời gian chờ
- Ưu tiên: P1 · Loại: Sec/Bnd · Loại chạy: http
- Spec: Rule Node 12.1 (cuối) · Plan: Task 5
- Bước:
  1. Gọi `POST /runs` vượt hạn mức theo client trong cửa sổ cấu hình.
     → Mong đợi: bị chặn có kiểm soát bằng mã riêng của service (core 1.0.0 chưa có mã 429 chung; `chờ chốt` mã); có header/cách báo thử lại.
  2. Áp dụng cho `execute`, callback, admin, streaming và lấy token.
     → Mong đợi: mỗi nhóm có giới hạn riêng.
  3. Giới hạn số kết nối stream đồng thời mỗi client.
     → Mong đợi: vượt thì từ chối.
  4. Giới hạn body và timeout request.
     → Mong đợi: theo cấu hình (SDK-088 bước 4).
- Tự động hoá: `RateLimit.test.ts`.

### SDK-092 Vận hành: probe, metric, log, triển khai
- Ưu tiên: P0 · Loại: Reg · Loại chạy: http/ops
- Spec: Rule Node 12.3, 12.4; Rule Deploy 5 · Plan: Task 6
- Bước:
  1. Liveness khi Mongo ngắt.
     → Mong đợi: vẫn `UP`; readiness `DOWN`. Probe không gọi API ngoài nặng.
  2. Readiness khi đang shutdown.
     → Mong đợi: `DOWN`.
  3. Manifest.
     → Mong đợi: `terminationGracePeriodSeconds: 45`, `preStop` ngủ 5 giây; drain 30 giây.
  4. Metric tối thiểu có mặt: request latency/error, queue depth, active jobs, timeout, DB failure, callback failure, dropped events/logs.
     → Mong đợi: có trên `:8081/actuator/prometheus`.
  5. Nhãn metric.
     → Mong đợi: không gắn `taskId`/`userId` vào label (cardinality cao).
  6. Log `AI_TASK_STARTED taskId=… provider=…`.
     → Mong đợi: tiếng Anh, `EVENT key=value`, có `traceId` và `taskId`; task nền mang `taskId`/`traceId` sau khi request kết thúc.
  7. Log lỗi.
     → Mong đợi: một lần, có cause đã redact; không `console.log` trong mã production.
  8. Log không chứa secret, token, raw prompt, stdout/stderr đầy đủ, header `Authorization`.
     → Mong đợi: quét log của một lần chạy đầy đủ.
  9. Lỗi ghi log (Elasticsearch ngắt).
     → Mong đợi: không biến thành lỗi nghiệp vụ, không treo request.
- Tự động hoá: `src/main.test.ts`, `scripts/verify-k8s.mjs`.

### SDK-093 OpenAPI khớp runtime, không drift
- Ưu tiên: P1 · Loại: Reg · Loại chạy: http/repo
- Spec: Rule Node 9.2, 14.2; Spec §4 (`openapi/*`) · Plan: Task 5
- Bước:
  1. `npm run openapi:generate` rồi `git diff --exit-code` file OpenAPI.
     → Mong đợi: không khác biệt (không chỉnh tay file generated).
  2. So từng route trong spec OpenAPI với route Express thật (đường dẫn, method, status, schema response, security).
     → Mong đợi: khớp; route mới `/v1/internal/ai/tasks/**` có trong spec; mô tả theo envelope.
  3. Model tsoa mô tả riêng với schema Zod.
     → Mong đợi: contract test phát hiện lệch.
- Tự động hoá: `OpenApiContract.test.ts`.

---

## Ma trận truy vết

| Nguồn | Case |
|---|---|
| Spec §2 (tên, client, role, Secret) | SDK-021, SDK-023, SDK-063, SDK-065 |
| Spec §3 (client chính, hợp đồng) | SDK-016, SDK-020, SDK-026, SDK-043, SDK-070 |
| Spec §4 (bảng từng file) | SDK-004, SDK-005, SDK-006, SDK-014, SDK-024, SDK-025, SDK-050–SDK-053, SDK-060–SDK-062 |
| Spec §5 P0 | SDK-001–SDK-012 |
| Spec §5 P1 | SDK-013, SDK-015, SDK-020–SDK-022, SDK-030, SDK-043 |
| Spec §5 P2 | SDK-025, SDK-053, SDK-060–SDK-066 |
| Spec §6 (DB dùng chung) | SDK-042 |
| Spec §7 (PR 6, PR 7) | SDK-031, SDK-032, SDK-041, SDK-070–SDK-073 |
| Spec §8 (quyết định) | SDK-020 (#1, #5), SDK-021 (#2), SDK-042 (#3), SDK-030/SDK-032 (#4) |
| Rule Node 9.2–9.6 (request, Mongo, config) | SDK-088–SDK-090 |
| Rule Node 11 (async, CLI, stream) | SDK-013, SDK-083–SDK-087 |
| Rule Node 12 (bảo mật, logging, vận hành) | SDK-007, SDK-008, SDK-015, SDK-021, SDK-091, SDK-092 |
| Rule Node 14 (test, CI, checklist) | SDK-080–SDK-082, SDK-093 |
| Plan Review Focus #1–#5 | SDK-001, SDK-007, SDK-009, SDK-016/SDK-026, SDK-012 |
| Plan Task 1–7 | Task 1: SDK-001–SDK-006, 014, 015; Task 2: SDK-007–SDK-011; Task 3: SDK-012–SDK-013; Task 4: SDK-016, 017, 020–026; Task 5: SDK-023, 030, 031, 040–053, 061–062, 066; Task 6: SDK-042, 060, 063–065, 070; Task 7: SDK-071–SDK-073 |

## Điểm còn mở ảnh hưởng test

| Điểm | Case bị ảnh hưởng | Hành động |
|---|---|---|
| 201/202 cho tạo mới (Parity 14) | SDK-020, SDK-016 | Đang giữ 200 ở đường mới; đường cũ giữ 202 |
| Mã `COMMON_*` cho 413/415/429/503/504 | SDK-013, NC-024 | Chưa có trong core 1.0.0 |
| Truy cập DB `ai-agent-mcrs` (A hay B) | SDK-042, SDK-043 | Chốt trước PR 6 |
| Cơ chế durable queue và recovery nhiều replica | SDK-013 | Test hiện chỉ khoá hành vi một replica |
| Thay đổi chưa commit ở `aiTaskCallbackService.ts` | SDK-030, SDK-031 | Chạy lại sau khi commit hoặc loại bỏ |
