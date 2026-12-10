# ai-agent-mcrs: API nội bộ chạy và huỷ task cho tradebot — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Cho service khác (tradebot) chạy, xem và huỷ task agent qua `/v1/internal/sdk/tasks/**` với role `AI_AGENT_SERVICE`, chuyển tiếp sang API nội bộ của `ai-agent-sdk-service`.

**Architecture:** Controller mới `CodexSdkTaskInternalController` trong module `codexsdk`, dùng lại `CodexSdkService`. `CodexSdkFeignClient` đổi đường dẫn task sang `/v1/internal/ai/tasks/**` (sdk-service sau migration chỉ mở task ở đó cho service) và thêm `cancelTask`. `ai-agent-mcrs` không lưu trạng thái task: trạng thái nằm ở `ai-agent-sdk-service`, nên "cập nhật trạng thái" nghĩa là trả lại trạng thái mà sdk-service báo.

**Tech Stack:** Java 21, Spring Boot 3.5, OpenFeign, core `develop-tool-core-lib:0.0.44` (`BaseController`, `BaseResponse`, `UserRole`), JUnit 5, Mockito, spring-security-test.

**Spec:** `docs/superpowers/specs/tradebot/ai-agent-mcrs.md`. Rule: `docs/standards/rules/be-code-structure-rules.md`, `docs/standards/rules/be-keycloak-authorization-rules.md` mục 5, 8.

**Phụ thuộc:** `ai-agent-sdk-service` đã có router `/v1/internal/ai/tasks/**` (plan `2026-12-04-ai-agent-sdk-service-migration.md` Task 4) và API cancel (`2026-12-04-tradebot-ai-agent-sdk-service.md` Task 2). Client `ai-agent-mcrs` có role `AI_SDK_SERVICE`, client `trade-bot-mcrs` có `AI_AGENT_SERVICE` (`2026-12-04-tradebot-server-install-realm.md` Task 3).

**Nhánh:** `feature/20261204_tradebot_internal_tasks` trong `services/ai-agent-mcrs`.

## Global Constraints

- Service này vẫn ở core 0.0.44, không có plan migration: dùng `BaseController`/`BaseResponse`, không tự viết `GlobalExceptionHandler`. Code mới không `extends BaseService` (rule 2), dù `CodexSdkService` cũ có.
- Role kiểm bằng `hasRole('AI_AGENT_SERVICE')` (core map realm role sang `ROLE_<tên>` như `UserRole.HAS_AI_AGENT_ADMIN`).
- Feign gọi sdk-service bằng token service account (cơ chế `CodexSdkFeignConfig` hiện có, secret `codex-sdk-service-account`).
- `requestContext` (có `jobId`) chuyển nguyên vẹn sang sdk-service.
- Không tin `userId`/`username` trong header khi principal là service account.
- `mvn test` pass.

## Review Focus

1. Đổi đường dẫn Feign sang `/v1/internal/ai/tasks/**` làm hỏng API admin hiện có nếu token của `ai-agent-mcrs` chưa có `AI_SDK_SERVICE` → triển khai sau khi realm áp xong; test hợp đồng Feign. Task 1.
2. sdk-service trả 404 cho cancel → Feign ném `FeignException.NotFound`, phải thành 404 của service, không 500. Task 1 test.
3. sdk-service sập khi cancel → 503 (`DEPENDENCY_UNAVAILABLE`), tradebot sẽ thử lại; không nuốt lỗi. Task 1 test.
4. Token người dùng có `AI_AGENT_SERVICE` do gán nhầm vẫn gọi được: chấp nhận, quyền theo role (ghi chú review).
5. `taskId` chứa ký tự lạ (`../`) bị ghép vào URL Feign → kiểm `@Pattern("[A-Za-z0-9-]{1,64}")` ở controller. Task 2 test.

---

### Task 1: Feign và service: đường dẫn nội bộ, huỷ task

**Package:** `com.lamld.aiAgent.modules.codexsdk.infrastructure.client` (Feign), `com.lamld.aiAgent.modules.codexsdk.application` (service).

**Files:**
- Modify: `services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/codexsdk/infrastructure/client/CodexSdkFeignClient.java`
- Create: `services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/codexsdk/application/CodexSdkTaskService.java`
- Test: `services/ai-agent-mcrs/src/test/java/com/lamld/aiAgent/modules/codexsdk/application/CodexSdkTaskServiceTest.java`
- Test: `services/ai-agent-mcrs/src/test/java/com/lamld/aiAgent/modules/codexsdk/infrastructure/client/CodexSdkFeignClientContractTest.java`

**Interfaces:**
- Produces (Feign): `runTask` → `POST /v1/internal/ai/tasks/runs`; `getTaskRun` → `GET /v1/internal/ai/tasks/runs/{taskId}`; `listTaskRuns` → `GET /v1/internal/ai/tasks/runs`; mới `@PostMapping("/v1/internal/ai/tasks/runs/{taskId}/cancel") Map<String,Object> cancelTask(@PathVariable("taskId") String taskId)`.
- Produces (service): `CodexSdkTaskService` (constructor injection `CodexSdkFeignClient`), các phương thức `Map<String,Object> run(CodexSdkTaskRunRequest)`, `Map<String,Object> get(String taskId)`, `Map<String,Object> cancel(String taskId)`. `FeignException.NotFound` → `BusinessException(BusinessErrorCode.NOT_FOUND, "AI task not found: " + taskId)`; `RetryableException`/`FeignException` 5xx → `BusinessException(BusinessErrorCode.DEPENDENCY_UNAVAILABLE, …)`. Tên mã lỗi lấy theo `BusinessErrorCode` của core 0.0.44; nếu không có `NOT_FOUND` thì dùng mã 404 tương đương có sẵn.

Lý do tách `CodexSdkTaskService` thay vì thêm vào `CodexSdkService`: lớp cũ `extends BaseService` và đã lớn; code mới theo rule không kế thừa. `CodexSdkTaskAdminController` giữ nguyên dùng `CodexSdkService`.

- [ ] **Step 1: Test hợp đồng Feign** (đọc annotation như `CodexSdkTaskAdminControllerContractTest`):

```java
@Test
void taskEndpointsUseInternalSdkPaths() throws Exception {
  assertPost("runTask", "/v1/internal/ai/tasks/runs", CodexSdkTaskRunRequest.class);
  assertGet("getTaskRun", "/v1/internal/ai/tasks/runs/{taskId}", String.class);
  assertPost("cancelTask", "/v1/internal/ai/tasks/runs/{taskId}/cancel", String.class);
}
```

- [ ] **Step 2: Test service**

```java
@Test void cancelForwardsToSdkAndReturnsItsStatus() {
  when(feign.cancelTask("t-1")).thenReturn(Map.of("data", Map.of("taskId","t-1","status","CANCELLED","changed",true)));
  assertEquals("CANCELLED", ((Map<?,?>) service.cancel("t-1").get("data")).get("status"));
}
@Test void cancelUnknownTaskThrowsNotFound() {
  when(feign.cancelTask("x")).thenThrow(feignException(404));
  BusinessException ex = assertThrows(BusinessException.class, () -> service.cancel("x"));
  assertEquals(BusinessErrorCode.NOT_FOUND, ex.getErrorCode());
}
@Test void cancelWhenSdkDownThrowsDependencyUnavailable() { /* feignException(503) → DEPENDENCY_UNAVAILABLE */ }
@Test void runKeepsRequestContextJobId() {
  service.run(request(Map.of("jobId", "aij-1")));
  verify(feign).runTask(argThat(r -> "aij-1".equals(r.requestContext().get("jobId"))));
}
```

`feignException(status)`: `FeignException.errorStatus("cancelTask", Response.builder().status(status).request(dummyRequest).build())`. Tên accessor của `CodexSdkTaskRunRequest` (`requestContext()` hay `getRequestContext()`) lấy theo lớp thật.

- [ ] **Step 3: Chạy** `mvn -q test -Dtest='CodexSdkTaskServiceTest,CodexSdkFeignClientContractTest'` → FAIL.
- [ ] **Step 4: Cài đặt** như Interfaces. Không bắt lỗi rồi trả null.
- [ ] **Step 5: Chạy** `mvn -q test` → PASS (kể cả `CodexSdkServiceTest`, `CodexSdkIntegrationTest` cũ: sửa đường dẫn mong đợi nếu test kiểm URL).
- [ ] **Step 6: Commit** — `git commit -m "feat(codexsdk): call sdk internal task api and add cancel"`

### Task 2: Controller nội bộ

**Package:** `com.lamld.aiAgent.modules.codexsdk.api`.

**Files:**
- Create: `services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/codexsdk/api/CodexSdkTaskInternalController.java`
- Create: `services/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/common/security/ServiceRoles.java` (nếu `common/security` chưa có lớp hằng role thì tạo; không sửa core)
- Test: `services/ai-agent-mcrs/src/test/java/com/lamld/aiAgent/modules/codexsdk/api/CodexSdkTaskInternalControllerTest.java`

**Interfaces:**
- Consumes: `CodexSdkTaskService` (Task 1).
- Produces: `ServiceRoles.HAS_AI_AGENT_SERVICE = "hasRole('AI_AGENT_SERVICE')"`.
  `@PreAuthorize(ServiceRoles.HAS_AI_AGENT_SERVICE) @RestController @RequestMapping("v1/internal/sdk/tasks")`:
  - `POST /runs` body `@Valid CodexSdkTaskRunRequest` → `BaseResponse<Map<String,Object>>`
  - `GET /runs/{taskId}` → `BaseResponse<Map<String,Object>>`
  - `POST /runs/{taskId}/cancel` → `BaseResponse<Map<String,Object>>`
  - `taskId` có `@Pattern(regexp = "[A-Za-z0-9-]{1,64}")`, lớp có `@Validated`.

- [ ] **Step 1: Test với security thật**

Dùng `@WebMvcTest(CodexSdkTaskInternalController.class)` + `@Import` cấu hình security của core (lớp cấu hình `SecurityFilterChain` mà service đang dùng; tìm bằng `grep -rn "SecurityFilterChain" ~/.m2` hoặc trong `libs/develop-tool-core-lib`) + `@MockitoBean CodexSdkTaskService`. Token giả bằng `SecurityMockMvcRequestPostProcessors.jwt().authorities(new SimpleGrantedAuthority("ROLE_AI_AGENT_SERVICE"))`.

```java
@Test void runWithoutTokenReturns401() throws Exception {
  mvc.perform(post("/v1/internal/sdk/tasks/runs").contentType(JSON).content(body)).andExpect(status().isUnauthorized());
}
@Test void runWithoutRoleReturns403() throws Exception {
  mvc.perform(post(...).with(jwt().authorities(new SimpleGrantedAuthority("ROLE_ai_agent_admin")))...).andExpect(status().isForbidden());
}
@Test void runWithRoleReturnsTaskId() throws Exception {
  when(service.run(any())).thenReturn(Map.of("taskId", "t-1"));
  mvc.perform(post(...).with(serviceJwt())...).andExpect(status().isOk()).andExpect(jsonPath("$.data.taskId").value("t-1"));
}
@Test void getWithRoleReturnsStatus() ...
@Test void cancelWithRoleReturns200() ...
@Test void cancelUnknownReturns404() ...        // service ném BusinessException NOT_FOUND → status 404 qua handler của core
@Test void cancelSecondTimeReturns200() ...    // service trả changed=false
@Test void cancelRejectsInvalidTaskId() ...    // "../x" → 400
@Test void getAndCancelWithoutTokenReturn401() ...
```

Nếu `@WebMvcTest` không nạp được security của core 0.0.44, dùng `@SpringBootTest(webEnvironment = MOCK) @AutoConfigureMockMvc` với profile test có sẵn của service.

- [ ] **Step 2: Chạy** `mvn -q test -Dtest=CodexSdkTaskInternalControllerTest` → FAIL.
- [ ] **Step 3: Cài đặt controller** (không try/catch; mỗi method một dòng gọi service).
- [ ] **Step 4: Chạy** `mvn -q test` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(codexsdk): add internal task api for service callers"`

### Task 3: Secret callback cho tradebot

Không có code. Làm bằng API admin có sẵn `POST /ai-agent-mcrs/v1/admin/ai-agent-secrets` (collection `ai_agent_secret` dùng chung với `ai-agent-sdk-service`, sdk-service đọc theo `code`).

- [ ] **Step 1:** Tạo secret `code = tradebot-callback-auth`, giá trị JSON (dạng `parseCallbackSecret` đọc):

```json
{ "tokenUrl": "https://<keycloak>/realms/develop_tool_realm/protocol/openid-connect/token", "clientId": "ai-agent-mcrs", "clientSecret": "<client secret ai-agent-mcrs>" }
```

Trường mã hoá/không mã hoá theo cách API admin đang lưu (sau migration sdk-service: không còn ECB). Không ghi giá trị vào repo.

- [ ] **Step 2:** Ghi vào `services/ai-agent-mcrs/README.md` mục "Callback cho tradebot": tên secret, client dùng, tradebot gửi `callbackAuthSecretCode: "tradebot-callback-auth"`.
- [ ] **Step 3:** Commit README — `git commit -m "docs: document tradebot callback secret"`

### Task 4: Kiểm tra trên dev

- [ ] Token client `trade-bot-mcrs` → `POST /ai-agent-mcrs/v1/internal/sdk/tasks/runs` với `agentCode: tradebot-analyst`, `requestContext.jobId = "aij-test"` → nhận `taskId`; `GET` trên sdk-service thấy `requestContext.jobId` giữ nguyên.
- [ ] `POST …/runs/{taskId}/cancel` → `CANCELLED`; gọi lại → 200 `changed=false`; taskId lạ → 404.
- [ ] API admin `v1/admin/sdk/tasks/runs` vẫn chạy (Feign đã đổi sang đường nội bộ).

## Checklist review (mục 12 `be-code-structure-rules.md`)

| Mục | Kết quả trong plan |
|---|---|
| Core lib | Service còn ở 0.0.44: dùng `BaseResponse`, `BusinessException` của core; không tự viết handler. `ApiResponse`/`ProblemDetail` chờ plan migration riêng (chưa có) |
| Cấu trúc | Controller ở `codexsdk/api`, service ở `codexsdk/application`, Feign ở `codexsdk/infrastructure/client`; không import ngược |
| Đặt tên | `…InternalController`, `…TaskService`; `get` ném lỗi khi không có (404) |
| Kích thước | Mỗi method ≤ 10 dòng; service 1 dependency |
| Dễ đọc | Không catch → null; comment giải thích vì sao tách `CodexSdkTaskService` |
| Thư viện thứ ba | Feign nằm trong `infrastructure/client` như hiện trạng; service chưa có `integrations/` (giữ cấu trúc cũ, ghi nợ kỹ thuật) |
| Spring | Constructor injection; không `extends BaseService` ở lớp mới; test 401/403/2xx cho controller |

## Self-Review

- Spec 2.1 → Task 1, 2. Spec 2.2: agent khai báo bên `ai-agent-sdk-service` (`2026-12-04-tradebot-ai-agent-sdk-service.md` Task 3), `ai-agent-mcrs` không có việc. Spec 2.3 → Task 3. Spec 3 → test Task 1, 2 và Task 4.
- Quyết định trong plan: `ai-agent-mcrs` không lưu trạng thái task riêng; "cập nhật trạng thái" là trả trạng thái của sdk-service. Mã secret callback chốt là `tradebot-callback-auth`.
