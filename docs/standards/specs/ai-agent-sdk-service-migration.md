# Chuyển `ai-agent-sdk-service` sang core lib Node.js 1.0.0

Ngày: 2026-12-03 · Trạng thái: đã chốt quyết định (2026-12-04), xem mục 8

Tài liệu này gom **mọi việc riêng của `ai-agent-sdk-service`**. Trước đây các việc này nằm ở Parity mục 12.2, rule Node.js mục 15.2–15.3 và Starter mục 9.2.

Tài liệu liên quan:
- `specs/nodejs-core-lib-java-parity-refactor.md` (**Parity**): thiết kế và hợp đồng của core Node.js.
- `rules/backend-nodejs-coding-rules.md` (**Rule Node**), `rules/be-keycloak-authorization-rules.md` (**Rule Keycloak**), `rules/deployment-k8s-rules.md` (**Rule Deploy**).
- `specs/2026-12-03-core-lib-starters-design.md` (**Spec core Java**): hợp đồng API gốc.
- `specs/decisions/ADR-001-ai-agent-integration.md`, `specs/reviews/2026-12-03-nodejs-core-docs-review.md` (thực trạng source chi tiết, mục 2.2 và 5).

---

## 1. Phạm vi và nguồn

Repo `devToolApplication/ai-agent-sdk-service`, `master`, commit `54d87be5`. Tên package hiện là `ai-agent-sdk-api`; đổi thành `ai-agent-sdk-service` cho khớp tên service, Deployment và client Keycloak.

Nguồn: [ai-agent-sdk-service, master](https://github.com/devToolApplication/ai-agent-sdk-service/tree/master). Chỉ dựa trên đọc source, chưa build hay chạy test, không phải audit mọi dòng. Kiểm tra lại HEAD trước khi sửa.

## 2. Đồng bộ tên theo các rule

- Client Keycloak `ai-agent-sdk-service` (confidential, service account), `OAUTH2_AUDIENCE=ai-agent-sdk-service`. Client `ai-agent-mcrs` thêm Audience mapper `ai-agent-sdk-service` (Rule Keycloak 2.3). Khai báo ở `server-install/platform/110-keycloak/realm/clients/`.
- Role tiền tố `AI_SDK` (Rule Keycloak 3.1); service account `ai-agent-mcrs` được gán `AI_SDK_SERVICE`, kèm lý do trong file realm (Rule Keycloak 7.2).
- Secret `ai-agent-sdk-secret` đổi thành `ai-agent-sdk-service-secret` (Rule Deploy 4.1), file `server-install/clusters/<cụm>/secrets/dev-tool-application/ai-agent-sdk-service-secret.env`. Bỏ `KEYCLOAK_ADMIN*` khỏi Secret.
- Mã lỗi riêng: `common/error/AiAgentSdkErrorCode.ts`, chuỗi `AI_TASK_NN` (rule Node.js 8.6).

## 3. Client chính và cách chuyển hợp đồng

**Client chính:** `ai-agent-mcrs` (Java) gọi service này (`KEYCLOAK_ALLOWED_CLIENTS`, ADR-001). Đổi envelope là breaking change với `ai-agent-mcrs`, mà `ErrorDecoder` của core-client Java lại cần envelope. `ai-agent-mcrs` chưa nằm trong phạm vi chuyển core Java `1.0.0` (Spec core Java mục 2), nên adapter gọi service này trong `ai-agent-mcrs` phải tự đọc envelope mới nếu lúc đó vẫn ở core `0.0.x`. Vì vậy chuyển hai bên **cùng một đợt**: đường dẫn mới (mục 8, đề xuất `/v1/internal/ai/tasks/**`) chạy song song đường dẫn cũ, `ai-agent-mcrs` chuyển sang đường dẫn mới, rồi mới bỏ đường dẫn cũ. Mỗi đường dẫn chỉ có một format.

Ưu tiên sửa auth fail-open, callback destination/secret/timeout, service-account isolation, tài khoản admin Keycloak và lỗi lưu task trước hoặc song song với xây core. Mỗi run được sở hữu bởi `clientId` từ `request.authContext` đã xác minh; không thêm `workspaceId`, không dùng `userId` từ header/body. Migration không tự đổi page 1-based, callback body, streaming event format hoặc API response của đường dẫn đang chạy. Mongo thêm trường owner nội bộ `ownerId`; không backfill run cũ, và run không có owner không hiển thị cho caller nào.

Không đổi âm thầm: endpoint cũ, cấu trúc NDJSON, callback payload, page index cũ, dữ liệu Mongo. Giữ test hành vi cũ và thêm test mới trước khi chuyển.

## 4. Bảng chuyển từng file

| File hiện tại | Thay đổi |
|---|---|
| `src/app.ts` | Bỏ `cors()` wildcard, `express.json`, context, auth, 404, error handler tự viết; chỉ còn đăng ký route qua starter |
| `src/main.ts` | Bootstrap qua `createApplication`; Mongo bắt buộc; readiness; bỏ `process.exit(0)` trong signal handler |
| `src/shared/errors.ts` | Xóa; dùng exception core. `toErrorResponse` trong stream thay bằng event lỗi chuẩn |
| `src/shared/asyncHandler.ts` | Xóa |
| `src/shared/sse.ts` | Xóa (không có chỗ dùng) |
| `src/shared/http/basePath.ts` | Xóa; starter mount theo `CONTEXT_PATH`, `path` giữ tiền tố |
| `src/shared/auth/authMiddleware.ts` | Thay bằng `AuthenticationFilter`; bỏ static API token; bỏ nhánh "không cấu hình Keycloak thì cho qua"; role chỉ từ `realm_access` |
| `src/shared/logging/requestContextMiddleware.ts`, `src/shared/requestContext.ts` | Thay bằng `RequestContextFilter`; bỏ decode JWT chưa verify và fallback header `userId`; mọi chỗ gọi logger bỏ tham số `request.logContext` |
| `src/shared/logging/logger.ts`, `elasticsearchLogTransport.ts`, `time.ts` | Thay bằng core-logging (`_bulk`, data stream); bỏ URL mặc định `elasticsearch.169.58.153.62.nip.io` |
| `src/shared/database/mongoClient.ts` | Dùng core-mongo; không fallback khi thiếu `MONGODB_URI` |
| `src/modules/runtime/health.routes.ts`, `runtimeSupervisor.ts` | `/health` public đang lộ `codexHome`, `homeRoot`, model, cấu hình auth: bỏ; chuyển trạng thái runtime vào readiness check; thông tin chi tiết chỉ qua endpoint admin có quyền |
| `src/modules/openapi/*` | Chỉ phục vụ khi `SWAGGER_ENABLED=true`; cập nhật model theo envelope |
| `src/modules/ai-task/aiTask.routes.ts`, `aiTask.controller.ts` | `secureRoutes` + `Permissions`; JSON qua `sendResponse`; stream giữ protocol riêng; `/runs/:taskId/live` chỉ nhận `taskId` (bỏ tìm theo `threadId`); `workingDirectory` không fallback `process.cwd()` |
| `src/modules/ai-task/aiTask.schemas.ts` | Tách về `api/request/*`; phân trang mới 0-based, `size` mặc định 10 trên đường dẫn mới; đường dẫn cũ giữ 1-based + `limit` |
| `src/modules/ai-task/aiTaskService.ts` (414 dòng) | Tách CommandService/QueryService/Runner; `BLOCKED_CONFIG` → mã riêng `AiAgentSdkErrorCode.AGENT_CONFIG_BLOCKED` (`AI_TASK_02`, status 424) |
| Mongo collection riêng của service (`ai_task_runs`, event) | Field audit hiện là `createdAt`. Đường dẫn mới đọc/ghi qua `AuditFields` (`created_at`…). Migrate một lần bằng script trong PR 6, dừng khi gặp bản ghi lỗi, đính kèm kết quả vào PR (cách làm giống `specs/trade-bot-mcrs-migration.md` mục 3.4). Không đổi âm thầm |
| `src/modules/ai-task/aiTaskCallbackService.ts`, `mongoAiTaskCallbackSecretStore.ts` | Callback URL theo từng run, chỉ HTTP; dùng `callbackAuthSecretCode` hiện có để lấy token Keycloak, và credential `clientId` phải khớp caller đã xác minh. Không có registry/config host tĩnh theo quyết định người dùng. Giữ timeout và chặn redirect. Bỏ nhánh ECB **cùng đợt** với Java |
| `src/modules/agent-catalog/*`, `agent-runtime/*`, `mcp/*` | Chuyển theo cấu trúc `api/application/domain/infrastructure`, adapter Codex/Claude về `integrations/`; bỏ spread `...process.env` (env whitelist qua config) |
| `src/modules/request-log/*` | Giữ trong service; không lưu body mặc định |
| Mongo task repositories, task queue, NDJSON replay | Vẫn ở service (không đưa vào core), refactor theo rule Node.js |
| `src/config/env.ts` (777 dòng) | Tách theo nhóm `*Properties.ts`; tên biến theo Rule Deploy 3.6; bỏ `KEYCLOAK_ADMIN`/`KEYCLOAK_ADMIN_PASSWORD` (Rule Keycloak 2.2 cấm) |
| `package.json` | Bỏ `cors`, `dotenv`; thêm core packages |
| `Dockerfile`, `Jenkinsfile`, `cicd/k8s/*` | Cổng 8080/8081, probe theo Rule Deploy 5.6; cài package private bằng token của bước CI, không qua build arg Kaniko; image không chứa token |

## 5. Thứ tự sửa theo mức ưu tiên

| Ưu tiên | Phạm vi | Việc cần làm |
|---|---|---|
| P0 | `shared/auth/authMiddleware.ts` | Fail-closed (bỏ nhánh cho qua khi thiếu Keycloak), bỏ static token, audience bắt buộc, role chỉ từ `realm_access` |
| P0 | `shared/logging/requestContextMiddleware.ts` | Bỏ decode JWT chưa verify và fallback header `userId` |
| P0 | `config/env.ts`, `.env.example`, `cicd/k8s/*` | Bỏ `KEYCLOAK_ADMIN`/`KEYCLOAK_ADMIN_PASSWORD`; bỏ URL Elasticsearch mặc định chứa IP |
| P0 | `modules/runtime/health.routes.ts` | Bỏ `/health` public lộ `codexHome`, `homeRoot`, model, cấu hình auth |
| P0 | `aiTask.schemas.ts`, `aiTaskCallbackService.ts` | HTTP-only callback URL theo run; secret credential gắn với Keycloak caller; timeout, redirect rejection |
| P0 | `aiTaskService.ts`, `aiTask.controller.ts`, CLI adapters | Cô lập run theo verified service-account `clientId`; giới hạn filesystem/working directory, bỏ fallback `process.cwd()`, chặn symlink escape, quyền process, env whitelist thay `...process.env` |
| P1 | `aiTaskService.ts`, `mongoAiTaskRunRepository.ts` | Không nuốt lỗi DB, bounded queue, event lifecycle, recovery |
| P1 | Core + `package.json`, `main.ts`, `app.ts`, `shared/` | Tích hợp core sau khi release, tránh duplicate |
| P1 | `aiTaskService.ts` | Tách command/query/runner/event publisher theo trách nhiệm |
| P1 | `agentCliRuntime.ts`, `aiTaskCallbackService.ts` | Tách Codex/Claude adapter, chuẩn hóa output một lần |
| P1 | `mongoAiTaskCallbackSecretStore.ts`, giải mã trong `aiTaskCallbackService.ts` | Bỏ nhánh ECB cùng đợt với `ai-agent-mcrs` (hợp đồng mã hoá chung) |
| P1 | Đường dẫn API + envelope | Đường dẫn mới (đề xuất `/v1/internal/ai/tasks/**`, role `AI_SDK_SERVICE` gán cho service account `ai-agent-mcrs`) với envelope/`PageResponse` Java, chạy song song đường dẫn cũ; chuyển cùng `ai-agent-mcrs` |
| P2 | `aiTask.controller.ts` | Tách streaming replay/writer, bỏ any, `/live` chỉ nhận `taskId`, test race/backpressure |
| P2 | `config/env.ts` (777 dòng) | Tách `*Properties.ts`, tên biến core theo Java, validate nghiêm ngặt |
| P2 | `shared/sse.ts`, `shared/asyncHandler.ts`, `shared/http/basePath.ts`, dependency `cors`, `dotenv` | Xóa |
| P2 | `Dockerfile`, `Jenkinsfile`, `cicd/k8s/*` | Cổng 8080/8081, probe theo Rule Deploy; token GitHub Packages không qua build arg; đổi tên package `ai-agent-sdk-api` → `ai-agent-sdk-service` |
| P2 | CI, OpenAPI, API contracts | Lint/architecture gates, contract test với `ai-agent-mcrs`; Swagger theo `SWAGGER_ENABLED` |

Đường dẫn trong bảng trên là **tên file hiện tại trước migration**, không phải tên chuẩn đích. Khi refactor, chuyển sang cấu trúc rule Node.js mục 2.2: `api/AiTaskController.ts`, `application/AiTaskCommandService.ts`, `application/AiTaskQueryService.ts`, `application/command/*`, `domain/model/*`, `domain/type/*`, `infrastructure/persistence/AiTaskRunRepository.ts` và `AiTaskRunRepositoryImpl.ts`; adapter về `integrations/<provider>`, config về `common/config` hoặc `infrastructure/config`. Cập nhật import ESM `.js`, test, tsoa entry và CI cùng PR. Đổi tên file không được làm thay đổi API hoặc dữ liệu.

Không chờ core mới để sửa P0/P1 liên quan bảo mật và mất dữ liệu. Không đổi đồng thời tất cả file chỉ để hợp cấu trúc; mỗi PR có mục tiêu, regression test, rollback/migration rõ. Các tính năng hiện có (sync execution, async task, NDJSON, callback, agent-home, MCP preflight) phải giữ semantics cho client đang dùng đến khi có kế hoạch thay đổi contract.

## 6. Dữ liệu dùng chung với `ai-agent-mcrs`

**Dữ liệu dùng chung với Java:** code hiện tại đọc DB `ai-agent-mcrs` (`ai_agents`, `ai_agent_secret`), nhưng quyết định chuẩn đã chọn đọc qua API internal của `ai-agent-mcrs`; SDK không cấp user Mongo dùng chung. Repo Java hiện chưa có API nội bộ phù hợp để SDK đọc agent secret. Cần chốt contract và thêm API phía Java trước khi tích hợp chạy end-to-end; Java vẫn nằm ngoài phạm vi code của migration này.

## 7. Thứ tự PR

PR 0–5 là core Node.js (Parity 12.3). Hai PR cuối thuộc service này:

| PR | Nội dung | Điều kiện hoàn thành |
|---|---|---|
| 6 | Migrate `ai-agent-sdk-service` cùng adapter trong `ai-agent-mcrs`. Trước khi deploy: tạo client, role, Secret qua `server-install` (mục 2), chạy script migrate field audit (mục 4) | Contract test giữa hai service pass |
| 7 | Xoá đường dẫn và code cũ | Không còn consumer đường dẫn cũ |

Bản vá bảo mật P0 (mục 5) phát hành độc lập, **không chờ** core.

## 8. Quyết định cần chốt

| # | Quyết định | Đề xuất |
|---|---|---|
| 1 | Đường dẫn mới | `/v1/internal/ai/tasks/**`, role `AI_SDK_SERVICE` cho service account `ai-agent-mcrs` |
| 2 | Tiền tố role | `AI_SDK` |
| 3 | Đọc dữ liệu `ai-agent-mcrs` | API internal của `ai-agent-mcrs`; SDK dùng service account với quyền tối thiểu. Endpoint/DTO đọc secret còn thiếu và cần bổ sung ở repo Java |
| 4 | Giải mã secret | Bỏ ECB cùng đợt với `ai-agent-mcrs` trong PR 6 |
| 5 | Status tạo mới của endpoint mới | 200 như Java; đường cũ giữ 202 |
| 6 | Mã lỗi 413/415/429/503/504 | 413/415 giữ HTTP status và dùng `COMMON_400`; 429/503/504 dùng mã riêng service, không thêm `COMMON_*` vào core. Queue đầy dùng `AI_TASK_03`/503 |

Ngoài ra trước khi lên production:

- Sinh fixture từ core Java 1.0.0 để kiểm tra envelope, `PageResponse` và mã lỗi đã chốt; fixture Java thật vẫn là điều kiện trước release.
- Giai đoạn này giữ một replica như cấu hình deployment hiện có, bounded queue trong process, task/event bền vững trong Mongo và recovery task dở dang sau restart. Không scale lên nhiều replica cho tới khi có cơ chế claim task và event replay liên replica đã kiểm chứng.
- Quyết định người dùng 2026-12-08: callback theo từng run, HTTP-only, không registry/config host tĩnh; Keycloak xác thực caller và callback secret phải khớp `clientId`. Đây là ngoại lệ tường minh với yêu cầu host/path allowlist của Node rule 12.2; tiếp tục chặn redirect và giới hạn timeout.
- Quyết định người dùng 2026-12-08: owner của run là verified Keycloak service-account `clientId`; không dùng `workspaceId` hoặc forwarded/body `userId`. Run lịch sử không có owner bị ẩn.
- Xác nhận npm package mới đã publish, API core thực tế, quyền GitHub Packages và CI consumer. Ví dụ trong rule là target contract, không phải bằng chứng package đã tồn tại.
