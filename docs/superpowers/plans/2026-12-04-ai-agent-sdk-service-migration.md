# ai-agent-sdk-service Migration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Đưa `services/ai-agent-sdk-service` (Express 5 + TypeScript, package `ai-agent-sdk-api` `0.1.0`) lên core Node.js `1.0.0`: vá bảo mật trước, bỏ ECB, đổi lỗi sang envelope, thêm đường dẫn nội bộ song song đường dẫn cũ, rồi cắt đường dẫn cũ.

**Architecture:** Giữ Express 5. Thay `src/shared/errors.ts` (Problem Details) bằng envelope của `core-common`. Thay `src/shared/auth/authMiddleware.ts` bằng `core-security`. Thêm router `/v1/internal/ai/tasks/**` song song với `/v1/ai/tasks/**` hiện có. Giữ nguyên format đường dẫn cũ đến khi `ai-agent-mcrs` chuyển xong.

**Tech Stack:** Node.js 24, TypeScript strict, Express 5, Zod, `jose`, MongoDB driver, `@tsoa` (OpenAPI đang sinh từ `tsoa.json`), Vitest/`node --test` (xem `package.json`), Keycloak, Kubernetes.

**Spec:** `docs/standards/specs/ai-agent-sdk-service-migration.md`; phụ thuộc `docs/standards/specs/nodejs-core-lib-java-parity-refactor.md`, `docs/standards/rules/backend-nodejs-coding-rules.md`, `docs/standards/rules/be-keycloak-authorization-rules.md`, `docs/standards/rules/deployment-k8s-rules.md`.

## Hiện trạng (đã kiểm tra code)

- `package.json`: `name` `ai-agent-sdk-api`, `version` `0.1.0`. `src/` gồm 72 file.
- Entry: `src/main.ts` (`app.listen(config.http.port, config.http.host, …)`), `src/app.ts` đăng ký route:
  - `/v1/ai/tasks` → `createAiTaskRouter` (`src/modules/ai-task/aiTask.routes.ts`)
  - `/v1/admin/ai-agents` → `createAiAgentAdminRouter`
- Route thật (từ test): `POST /v1/ai/tasks/execute`, `POST /v1/ai/tasks/execute/stream`, `POST|GET /v1/ai/tasks/runs`, `GET /v1/ai/tasks/runs/:id`, `GET /v1/ai/tasks/runs/:id/live`. Callback sang `ai-agent-mcrs`: `http://mcrs/v1/internal/ai-tasks/callback` (dấu `-` giữa `ai` và `tasks`).
- **Auth fail-open (xác nhận):** `src/shared/auth/authMiddleware.ts`: nếu không có `keycloakVerifier` và không có `config.apiToken` → `request.authContext = { type: "none" }` rồi `next()`. Nghĩa là cấu hình thiếu thì mọi request đều qua.
- **Static API token tồn tại:** cùng file, `config.apiToken` cho phép `type: "static"`. Rule Keycloak yêu cầu không có static token; cần bỏ.
- **Lỗi:** `src/shared/errors.ts` dùng Problem Details (`PROBLEM_BASE = "https://api.devtool.local/problems"`, `toProblem`, `toErrorResponse`). Cần đổi sang envelope.
- **ECB (xác nhận):** `src/modules/ai-task/aiTaskCallbackService.ts`: `decryptGcm` là đường chính (`aes-${len}-gcm`), còn `decryptEcb` (`createDecipheriv("aes-128-ecb", …)`, khoảng dòng 289) và `legacyAesKey` là đường fallback.
- Secret store: `src/modules/ai-task/mongoAiTaskCallbackSecretStore.ts`.
- Config: `src/config/env.ts`, `src/config/env.test.ts`.
- Logging: `src/shared/logging/{logger.ts, elasticsearchLogTransport.ts, requestContextMiddleware.ts, time.ts}`; `src/shared/requestContext.ts`.
- DB: `src/shared/database/mongoClient.ts`.
- Không có `src/api/`, không có `src/middleware/`, không có `src/crypto/secret-cipher.ts`.

## Quyết định đã chốt (2026-12-04)

- Đường dẫn callback nội bộ: `/v1/internal/ai/tasks/**` (đổi cả hai phía cùng đợt).
- Bỏ hẳn static API token (xoá nhánh `type: "static"` và `apiToken`).
- Thiếu cấu hình Keycloak: service **không khởi động** (không chỉ cảnh báo).
- Status tạo mới 200; bỏ ECB; truy cập DB `ai-agent-mcrs` qua API internal.

## Global Constraints

- Đường dẫn mới: `/v1/internal/ai/tasks/**` (theo quyết định 2026-12-04), role `AI_SDK_SERVICE` cho service account `ai-agent-mcrs`.
- Tiền tố role `AI_SDK`. Client `ai-agent-sdk-service`, audience `ai-agent-sdk-service`.
- Secret `ai-agent-sdk-service-secret`; không đưa `KEYCLOAK_ADMIN*` vào.
- Đường dẫn cũ giữ format cũ: page 1-based, alias `limit`, `{items, page, size, total}`, NDJSON, callback body. Không đổi âm thầm.
- Đường dẫn mới: page 0-based, size mặc định 10, `PageResponse` chuẩn.
- Status tạo mới: 200.
- Test: `npm test` pass 100%; test hành vi cũ phải có trước khi đổi.

## Review Focus

1. Thiếu cấu hình auth → request vẫn đi qua (fail-open, đã xác nhận). Task 1.
2. Callback có thể gửi token Keycloak sai đích; Task 2 chỉ nhận URL HTTP từ service account đã xác minh, ràng buộc credential với `clientId`, timeout và chặn redirect. Theo quyết định người dùng, không có hostname registry/allowlist.
3. Service account khác đọc được task → phải 404 theo `clientId` đã xác minh; không có `workspaceId`. Task 2.
4. Client cũ gọi đường dẫn cũ sau khi đổi → gãy (page 1-based, NDJSON). Task 4.
5. Lưu task thất bại → báo thành công giả. Task 3.

---

### Task 1: Vá auth (phát hành độc lập, không chờ core)

**Files:**
- Modify: `src/shared/auth/authMiddleware.ts` (thiếu cấu hình Keycloak → không khởi động, fail-closed; bỏ nhánh `type: "static"`; kiểm audience)
- Modify: `src/config/env.ts` (bỏ `apiToken`; thiếu cấu hình Keycloak bắt buộc → không khởi động)
- Test: `src/shared/auth/authMiddleware.test.ts` (đã có, mở rộng)

**Interfaces:**
- Consumes: không có.
- Produces: `createAuthMiddleware(config)` từ chối khi không có verifier; `KeycloakTokenVerifier.verify` kiểm audience.

- [ ] **Step 1: Test fail-closed**

Cấu hình không có `keycloak` và không có `apiToken` → request không qua, trả 401.

- [ ] **Step 2: Test audience**

Token đúng chữ ký, audience khác → 401.

- [ ] **Step 3: Chạy, xác nhận lỗi**

Run: `npm test -- src/shared/auth/authMiddleware.test.ts`
Expected: FAIL với test fail-closed.

- [ ] **Step 4: Implement**

- [ ] **Step 5: Chạy lại**

Expected: PASS.

- [ ] **Step 6: Commit** — `git commit -m "fix(ai-agent-sdk): fail closed on missing auth config and wrong audience"`

### Task 2: Callback và service-account ownership

**Files:**
- Modify: `src/modules/ai-task/aiTaskCallbackService.ts` (HTTP-only URL validation; timeout; no redirect; secret `clientId` binding)
- Modify: `src/modules/ai-task/aiTaskService.ts`, `src/modules/ai-task/aiTask.controller.ts`, `src/modules/ai-task/aiTaskRunRepository.ts`, `src/modules/ai-task/mongoAiTaskRunRepository.ts` (scope run bằng verified Keycloak service-account `clientId`)
- Test: `src/modules/ai-task/aiTaskCallbackService.test.ts`, `src/modules/ai-task/aiTaskRunRepository.test.ts`, `src/modules/ai-task/aiTask.routes.test.ts`

**Interfaces:**
- Consumes: `core-client` `HttpClient`, `core-security` `AuthContext`.
- Produces: callback URL theo từng run chỉ dùng HTTP, không có host registry; credential Keycloak phải khớp caller `clientId`. Run owner lấy từ `request.authContext.clientId`; caller khác nhận 404.

- [ ] **Step 1: Test callback policy** — HTTPS/malformed/URL userinfo/fragment và thiếu secret code bị từ chối trước khi gửi; HTTP URL per-run được nhận; secret của `clientId` khác bị từ chối trước khi lấy/gửi token. Redirect không được theo; timeout 10 giây.
- [ ] **Step 2: Test owner scope** — run của caller A, request với service account B → 404 cho detail/live, không mở stream; list không chứa run A. Dữ liệu cũ không có owner bị ẩn.
- [ ] **Step 3: Chạy, xác nhận lỗi** — `npm test -- src/modules/ai-task` → FAIL.
- [ ] **Step 4: Implement**
- [ ] **Step 5: Chạy lại** — PASS.
- [ ] **Step 6: Commit** — `git commit -m "fix(ai-agent-sdk): validate callbacks and scope runs by service account"`

### Task 3: Lưu task và lỗi lưu trữ

**Files:**
- Modify: `src/modules/ai-task/mongoAiTaskRunRepository.ts`
- Modify: `src/modules/ai-task/aiTaskService.ts` (không trả trạng thái thành công khi ghi lỗi)
- Test: `src/modules/ai-task/mongoAiTaskRunRepository.test.ts` (đã có, mở rộng)

**Interfaces:**
- Consumes: `core-mongo` `connectMongo`, `AuditFields`.
- Produces: `saveRun(run): Promise<Run>` ném lỗi khi ghi thất bại.

- [ ] **Step 1: Test ghi thất bại** — Mongo ngắt → `saveRun` ném lỗi; không có trạng thái `ACCEPTED` giả.
- [ ] **Step 2: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 3: Implement**
- [ ] **Step 4: Chạy lại** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "fix(ai-agent-sdk): surface task persistence failures"`

### Task 4: Đường dẫn nội bộ mới song song đường dẫn cũ

**Files:**
- Modify: `src/modules/ai-task/aiTask.routes.ts` (giữ nguyên đường dẫn cũ `/v1/ai/tasks/**`)
- Create: `src/modules/ai-task/internalAiTask.routes.ts` (`/v1/internal/ai/tasks/**`)
- Modify: `src/modules/ai-task/aiTask.schemas.ts` (tách schema cho đường dẫn mới: page 0-based)
- Modify: `src/app.ts` (đăng ký router mới)
- Test: `src/modules/ai-task/aiTask.routes.test.ts` (đã có, giữ nguyên hành vi cũ), `src/modules/ai-task/internalAiTask.routes.test.ts` (mới)

**Interfaces:**
- Consumes: `core-web` `parsePageRequest`, `core-starter` `createApplication`.
- Produces: `GET /v1/internal/ai/tasks?page=0&size=10` → `ApiResponse<PageResponse<AiTaskResponse>>`; đường dẫn cũ không đổi.

- [ ] **Step 1: Test contract đường dẫn cũ** — snapshot response cũ (`items`, `page`, `size`, `total`, NDJSON) không đổi.
- [ ] **Step 2: Test đường dẫn mới** — envelope chuẩn; thiếu role `AI_SDK_SERVICE` → 403.
- [ ] **Step 3: Chạy, xác nhận lỗi** — FAIL với route mới.
- [ ] **Step 4: Implement**
- [ ] **Step 5: Chạy lại** — PASS.
- [ ] **Step 6: Commit** — `git commit -m "feat(ai-agent-sdk): internal task routes alongside legacy contract"`

### Task 5: Bỏ ECB và lỗi sang envelope

**Files:**
- Modify: `src/modules/ai-task/aiTaskCallbackService.ts` (xoá `decryptEcb` và `legacyAesKey` sau khi migrate dữ liệu; chỉ còn GCM)
- Create: `scripts/migrate-callback-secrets.ts` (đọc bản ghi ECB, ghi lại GCM; dừng khi lỗi)
- Modify: `src/shared/errors.ts` (thay Problem Details bằng envelope từ `core-common`; đường dẫn cũ giữ format lỗi cũ đến khi cắt)
- Modify: `src/main.ts`, `src/app.ts` (dùng `createApplication` của `core-starter`, bỏ `cors()` wildcard và middleware tự viết)
- Modify: `package.json` (`name` `ai-agent-sdk-service`; dependency `@devtoolapplication/*` `1.0.0`)
- Test: `src/modules/ai-task/aiTaskCallbackService.test.ts` (đã có, thêm test không còn ECB), `src/shared/problem.test.ts` (đổi thành test envelope)

**Interfaces:**
- Consumes: `@devtoolapplication/core-starter`, `core-security`, `core-mongo`, `core-client` `1.0.0`.
- Produces: `decryptSecret(cipher)` chỉ dùng AES-GCM.

- [ ] **Step 1: Test không còn ECB** — `decryptSecret` của bản ghi ECB trả lỗi có chủ đích; bản ghi GCM đọc được.
- [ ] **Step 2: Test migration** — bản ghi ECB sau migration đọc được bằng GCM; script dừng khi có bản ghi lỗi.
- [ ] **Step 3: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 4: Implement**
- [ ] **Step 5: Chạy lại** — PASS.
- [ ] **Step 6: Commit** — `git commit -m "refactor(ai-agent-sdk): drop ECB fallback and move errors to envelope"`

### Task 6: Keycloak, Secret và deploy

**Files:**
- Modify (repo `server-install`): `platform/110-keycloak/realm/clients/ai-agent-sdk-service.yaml`, `clients/ai-agent-mcrs.yaml` (thêm audience mapper `ai-agent-sdk-service`)
- Create: `cicd/k8s/secret.keys`, `cicd/k8s/secret.example.env`
- Create (repo `server-install`): `clusters/<cụm>/secrets/dev-tool-application/ai-agent-sdk-service-secret.env`
- Modify: `k8s-configmap.yaml` (đã có ở gốc service; chuyển theo rule K8s)

**Interfaces:**
- Consumes: Rule Keycloak 2.3, 3.1, 7.2; Rule Deploy 4.1.
- Produces: client và role `AI_SDK_SERVICE` cho `ai-agent-mcrs`.

- [ ] **Step 1: Verify script** — đọc realm, báo lỗi nếu thiếu client hoặc role không có tiền tố `AI_SDK`.
- [ ] **Step 2: Chạy, xác nhận lỗi** — FAIL.
- [ ] **Step 3: Implement** — gán role cho service account có comment lý do.
- [ ] **Step 4: Chạy lại** — PASS.
- [ ] **Step 5: Commit** — `git commit -m "ops(ai-agent-sdk): align keycloak client, roles and secret manifest"`

### Task 7: Cắt đường dẫn cũ

**Files:**
- Delete: đăng ký `/v1/ai/tasks` trong `src/app.ts`; `src/modules/ai-task/aiTask.routes.ts` (sau khi không còn caller)
- Modify: `src/modules/ai-task/aiTask.routes.test.ts` (đổi thành test đường dẫn cũ trả 404)

**Interfaces:**
- Consumes: `ai-agent-mcrs` đã chuyển sang đường dẫn mới (xác nhận bằng log truy cập đường dẫn cũ bằng 0 trong 7 ngày).
- Produces: service chỉ còn một format.

- [ ] **Step 1: Test đường dẫn cũ trả 404** — `GET /v1/ai/tasks/runs` → 404.
- [ ] **Step 2: Chạy, xác nhận lỗi** — FAIL trước khi xoá.
- [ ] **Step 3: Xoá route cũ và test contract cũ**
- [ ] **Step 4: Chạy lại** — `npm test` PASS.
- [ ] **Step 5: Commit** — `git commit -m "refactor(ai-agent-sdk): remove legacy task contract after cutover"`

---

## Self-Review

**Spec coverage:** Spec mục 1–2 → Task 5, 6; mục 3 → Task 4; mục 4 → Task 1, 2, 3, 5; mục 5 → thứ tự task; mục 7 → Task 1–7; mục 8 → Global Constraints và Quyết định đã chốt.

**Type consistency:** `createAuthMiddleware`, `saveRun`, `decryptSecret` dùng cùng tên. Đường dẫn callback đã chốt theo quyết định 2026-12-04.

**Review Focus:** mỗi dòng có task và test.

**Proportion:** Plan ghi file và hành động, không chép code.
