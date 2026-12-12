# MCP nhúng trong `trade-bot-mcrs` — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `trade-bot-mcrs` expose khoảng 40 tool MCP `tradebot_*` (Streamable HTTP, stateful, WebMVC) để AI gọi thay cho REST, với đúng quyền, guard AI job và nhật ký gọi như REST.

**Architecture:** Spring AI MCP server chỉ nằm ở `integrations/mcp` (adapter). Adapter nói chuyện với module qua port `ToolGateway` ở `common/port`. `modules/mcp/application` cài `ToolGateway`: tra tool, đổi tham số sang record, validate, chạy guard AI, gọi `ToolHandler`, đổi lỗi sang kết quả có cấu trúc. Mỗi tool là một bean `ToolHandler` mỏng gọi thẳng `…QueryService`/`…CommandService`, mang `@PreAuthorize` giống endpoint REST tương ứng.

**Tech Stack:** Java 21, Spring Boot (parent `develop-tool-core-parent:1.0.0`), `spring-ai-starter-mcp-server-webmvc:1.1.8` (đã kiểm tra tải được từ Maven Central; `ai-agent-mcrs` dùng cùng bản 1.1.8 bản webflux), JUnit 5, Mockito, ArchUnit 1.3.0 (đã có).

**Spec:** `docs/superpowers/specs/tradebot/tradebot-mcp.md` (đã duyệt 2026-12-12). Quy tắc: `docs/standards/rules/be-code-structure-rules.md`, `docs/standards/rules/be-keycloak-authorization-rules.md`, `services/trade-bot-mcrs/CLAUDE.md`.

**Nhánh:** `feature/20261212_tradebot_mcp` trong `services/trade-bot-mcrs` (tạo từ nhánh đang chứa các sửa mới nhất; không code trên `master`). Docs ở repo cha cùng tên nhánh.

## Global Constraints

- Tên tool có tiền tố `tradebot_`, duy nhất, chữ thường nối `_`.
- Không có tool cho duyệt/tắt setup, API admin instrument, `/v1/ai-jobs/**`, `/v1/internal/**`, `PATCH /v1/experiments/{id}/budget`.
- WebMVC + stateful (phiên có `Mcp-Session-Id`); endpoint `/mcp` dưới context path `/trade-bot-mcrs`.
- Danh tính không lưu theo phiên: mỗi request mang JWT và được xác thực lại.
- Service account gọi `/mcp` chỉ chấp nhận `azp = trade-bot-ai` (cấu hình `app.mcp.ai-client-id`, mặc định `trade-bot-ai`).
- Mỗi tool có `@PreAuthorize` **giống hệt** controller method tương ứng (cùng hằng `Permissions`).
- Người gọi role `TRADE_BOT_AI` phải qua `AiJobGuardService.check` + `AiJobCallContext` + `AiJobCallLogger` cho mỗi lời gọi tool, với (method, path, query) của endpoint REST tương đương.
- Đầu vào/ra tool là `record`; không `Map<String,Object>` cho dữ liệu có hình dạng biết trước; mapping viết tay.
- `domain` không import Spring/Mongo/HTTP; chỉ `integrations/` import Spring AI / `io.modelcontextprotocol`.
- Method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số, ≤ 7 dependency; comment tiếng Việt có dấu nói "tại sao"; log tiếng Anh `EVENT key=value`; không log token, `Authorization`, body.
- Không `ObjectMapper` trong `modules/`; JSON đi qua `JsonCodec` của core.
- `mvn test` 100% pass trước khi báo xong (hiện 806 test, 1 skipped).

## Rulings của người viết plan (kiểm lại khi duyệt)

1. **Đầu vào tool dùng lại các `…Request` record của module khác** (ví dụ `RunCreateRequest`, `ThreadCreateRequest`, `SetupCreateRequest`) thay vì viết record trùng, để schema tool không lệch REST. Hệ quả: `modules/mcp` phụ thuộc `api.request` của module khác. Chấp nhận, thêm vào ArchUnit một ngoại lệ có tên. Chi phí nếu sai: đổi sang record riêng cho mỗi tool.
2. **`tools/list` trả đủ tất cả tool**, không lọc theo role (spec §8 ghi `[Đề xuất]` lọc theo role). Spring AI đăng ký tool tĩnh lúc khởi động; lọc theo role cần tự viết lại lớp `tools/list`. Người thiếu quyền gọi tool nhận lỗi `COMMON_403` có cấu trúc. Chi phí nếu sai: VIEWER nhìn thấy tên tool ghi nhưng không dùng được.
3. **`jobId` của AI**: lấy từ header `X-AI-Job-Id` của request MCP; nếu không có thì từ tham số tùy chọn `jobId` mà adapter thêm vào schema mọi tool (rồi gỡ ra trước khi bind). Người dùng thường không cần `jobId`.
4. **Tool `tradebot_get_chart_indicators`** (spec §6) chỉ làm nếu `ChartController` có endpoint chỉ báo; nếu không có thì bỏ tool và ghi vào ledger (hiện thấy mỗi `GET /v1/charts/candles`).

## Review Focus

1. AI gọi tool không có `jobId`/job không chạy → tool error `AI_JOB_NOT_RUNNING`, service **không** bị gọi, không có bản ghi call log sai (Task 2, 3).
2. Service account khác (`ai-agent-mcrs`, role `SERVICE`) gọi `/mcp` → 403, kể cả khi token hợp lệ (Task 4).
3. Phiên còn sống nhưng token hết hạn hoặc đổi sang token ít quyền hơn → request sau bị 401/403, không mượn quyền cũ (Task 9).
4. Tham số sai kiểu, thiếu field bắt buộc, field thừa → tool error validation có `errors[]`, không phải 500 (Task 3).
5. Handler ném `RuntimeException` lạ → tool error chung `COMMON_500`, không lộ stack trace, `AiJobCallContext.clear()` vẫn chạy (Task 3).

---

## Cấu trúc file

```
src/main/java/com/lamld/tradebotmcrs/
├── common/port/        ToolHandler, ToolDescriptor, ToolEndpoint, ToolCallContext, ToolGateway, ToolResult   (T1)
├── common/security/    McpCallerFilter                                                                     (T4)
├── common/config/      McpCallerFilterConfiguration                                                        (T4)
├── integrations/mcp/   SpringAiMcpToolRegistrar, ToolSchemaBuilder, McpServerProperties                    (T5)
└── modules/mcp/
    ├── application/    McpToolGateway, McpAiJobGuard, McpErrorMapper                                       (T2, T3)
    ├── api/            tool handlers theo nhóm: catalog/, rule/, setup/, run/, signal/, thread/            (T6–T9)
    └── infrastructure/config/  McpProperties                                                              (T4)
src/test/java/... tương ứng; McpToolContractTest, McpEndToEndTest                                           (T9, T10)
```

Mỗi package trên thuộc đúng tầng ở bảng 2.2; `modules/mcp` không có `domain` riêng vì không có nghiệp vụ mới.

---

### Task 1: Dependency, port và ArchUnit

**Package:** `common/port` (port), test `ArchitectureRulesTest`.

**Files:**
- Modify: `pom.xml` (thêm `org.springframework.ai:spring-ai-starter-mcp-server-webmvc:1.1.8`)
- Create: `common/port/{ToolHandler,ToolDescriptor,ToolEndpoint,ToolCallContext,ToolGateway,ToolResult}.java`
- Modify: `src/test/.../ArchitectureRulesTest.java` (thêm `org.springframework.ai..`, `io.modelcontextprotocol..` vào `THIRD_PARTY_ONLY_IN_INTEGRATIONS`; thêm ngoại lệ có tên cho `modules.mcp` → `modules..api.request..`)
- Modify: `src/main/resources/application.yml` (`spring.ai.mcp.server`: `name: trade-bot-mcrs`, `protocol: STREAMABLE`, `type: SYNC`, `streamable-http.mcp-endpoint: /mcp`)

**Interfaces — Produces:**
```java
public interface ToolHandler<I, O> {
    ToolDescriptor descriptor();                              // name, description, inputType
    ToolEndpoint endpoint(I input);                           // endpoint REST tương đương, đã điền giá trị
    O call(I input);                                          // @PreAuthorize đặt trên method này ở mỗi implementation
}
public record ToolDescriptor(String name, String description, Class<?> inputType) {}
public record ToolEndpoint(String method, String path, String query) {}   // query có thể null
public record ToolCallContext(String jobId) {}               // jobId có thể null
public record ToolResult(boolean error, String json) {}
public interface ToolGateway {
    List<ToolDescriptor> list();
    ToolResult invoke(String toolName, Map<String, Object> arguments, ToolCallContext context);
}
```

- [ ] **Step 1:** Chạy `mvn -o test -Dtest=ArchitectureRulesTest` trước khi sửa, ghi baseline pass. Expected: PASS.
- [ ] **Step 2:** Viết test failing: thêm vào `ArchitectureRulesTest` rule `MCP_SDK_ONLY_IN_INTEGRATIONS` rồi thêm một class thử trong `modules/mcp/api` import `io.modelcontextprotocol..` (xoá ngay sau khi thấy fail). Expected: FAIL nêu đúng class thử.
- [ ] **Step 3:** Thêm dependency vào `pom.xml`, tạo 6 file port, thêm cấu hình `application.yml`.
- [ ] **Step 4:** Chạy `mvn -o test -Dtest='ArchitectureRulesTest,*ContextTest' ` và một test `@SpringBootTest` bất kỳ đã có (ví dụ `ControllerSecurityTest`). Expected: PASS. Nếu context lỗi vì xung đột với `core-starter` (WebMVC/security), ghi `Ruling:` vào ledger và sửa tối thiểu.
- [ ] **Step 5:** Spike xác minh trong test tạm (xoá sau): khởi động app, gọi `POST /trade-bot-mcrs/mcp` `initialize` bằng `curl` với token stub; ghi vào ledger (a) có `Mcp-Session-Id` không, (b) thư viện có giới hạn idle/tối đa phiên không và tên property. Kết quả quyết định cấu hình giới hạn phiên ở Task 10.
- [ ] **Step 6:** Commit `feat(mcp): thêm dependency Spring AI MCP WebMVC và port ToolGateway`.

---

### Task 2: `McpAiJobGuard` — guard, call context, call log cho người gọi AI

**Package:** `modules/mcp/application`.

**Files:** Create `McpAiJobGuard.java`; Test `McpAiJobGuardTest.java`.

**Interfaces — Consumes:** `AiJobGuardService.check(String jobId, String method, String path, String query): GuardDecision`; `AiJobCallContext.begin/createdRefs/clear`; `AiJobCallLogger.record(AiJob, String, String, String, int, long, TradeBotErrorCode, String, List<String>)`; `RequestContext.hasRole("TRADE_BOT_AI")`.
**Produces:**
```java
public class McpAiJobGuard {
    public <T> T guard(ToolEndpoint endpoint, ToolCallContext context, Supplier<T> body); // người gọi không phải AI: chạy body thẳng
}
```
Khi bị từ chối ném `ForbiddenException`/exception tương ứng kèm `TradeBotErrorCode` của decision (`AI_JOB_NOT_RUNNING`, `AI_JOB_FORBIDDEN_ENDPOINT`, `AI_JOB_TARGET_MISMATCH`, `AI_JOB_LIMIT_EXCEEDED`), và **vẫn ghi call log từ chối** như `AiJobGuardFilter.dispatchTracked`.

- [ ] **Step 1: Viết test failing** (Mockito cho 3 collaborator + `RequestContext`): `nonAiCallerRunsBodyWithoutGuard`; `aiCallerAllowedRunsBodyAndRecordsLogWithCreatedRefs`; `aiCallerWithoutJobIdIsRejectedAndBodyNotRun` (code `AI_JOB_NOT_RUNNING`); `aiCallerForbiddenEndpointRejectedAndLogged`; `limitExceededRejected`; `bodyThrowingStillClearsCallContext` (verify `clear()` và log có status lỗi).
- [ ] **Step 2:** Chạy `mvn -o test -Dtest=McpAiJobGuardTest`. Expected: FAIL (class chưa có).
- [ ] **Step 3:** Cài `guard(...)` theo đúng thứ tự trong `AiJobGuardFilter.checkAndDispatch/dispatchTracked` (check → `begin` nếu allowed → body → `createdRefs` → `clear` → `record` trong `finally`). Status ghi log: 200 khi thành công, status của `TradeBotErrorCode` khi từ chối, status của exception khi body lỗi. Tách helper để method ≤ 40 dòng.
- [ ] **Step 4:** Chạy lại test. Expected: PASS.
- [ ] **Step 5:** Commit `feat(mcp): McpAiJobGuard dùng lại guard và call log của AI job`.

---

### Task 3: `McpToolGateway` và `McpErrorMapper`

**Package:** `modules/mcp/application`.

**Files:** Create `McpToolGateway.java` (implements `ToolGateway`), `McpErrorMapper.java`; Test `McpToolGatewayTest.java`, `McpErrorMapperTest.java`.

**Interfaces — Consumes:** `List<ToolHandler<?, ?>>` (Spring inject), `JsonCodec.convert(Object, Class)`/`toJson`, `jakarta.validation.Validator`, `McpAiJobGuard` (Task 2).
**Produces:** `ToolGateway` cho adapter. Hợp đồng `invoke`: tên lạ → `ToolResult(true, {"status":404,"errorCode":"MCP_TOOL_NOT_FOUND",…})`; đổi `arguments` sang `inputType` bằng `JsonCodec.convert`; validate; `guard.guard(handler.endpoint(input), context, () -> handler.call(input))`; kết quả `ToolResult(false, toJson(output))`. `McpErrorMapper.toResult(Throwable): ToolResult` với JSON `{status, errorCode, errorMessage, errors[{field,code,message}]}`.

- [ ] **Step 1: Viết test failing:** `listReturnsDescriptorsOfAllHandlers`; `unknownToolReturnsNotFoundError`; `invalidArgumentsReturnValidationErrorWithFieldErrors` (thiếu field `@NotBlank`); `wrongTypeArgumentReturnsBadRequestNotInternalError`; `unknownExtraFieldIsRejectedOrIgnoredConsistently` (chốt hành vi và test theo cấu hình `JsonCodec` hiện có); `handlerNotFoundExceptionMapsTo404WithErrorCode`; `unexpectedRuntimeExceptionMapsToGenericInternalErrorWithoutStackTrace`; `duplicateToolNamesFailAtStartup`.
- [ ] **Step 2:** `mvn -o test -Dtest='McpToolGatewayTest,McpErrorMapperTest'`. Expected: FAIL.
- [ ] **Step 3:** Cài hai class. `McpErrorMapper` đọc `AppException` của core (`status`, `errorCode`, `errors`) và `ConstraintViolationException`; lỗi lạ log `MCP_TOOL_FAILED tool=… ` kèm stack trace nhưng trả thông điệp chung. Thêm `MCP_TOOL_NOT_FOUND` vào `TradeBotErrorCode` (404).
- [ ] **Step 4:** Chạy lại. Expected: PASS.
- [ ] **Step 5:** Commit `feat(mcp): McpToolGateway tra tool, validate, guard và map lỗi`.

---

### Task 4: Kiểm tra service account gọi `/mcp`

**Package:** `common/security` (filter), `common/config` (đăng ký), `modules/mcp/infrastructure/config` (`McpProperties`).

**Files:** Create `McpCallerFilter.java`, `McpCallerFilterConfiguration.java`, `McpProperties.java` (`@ConfigurationProperties("app.mcp")`: `boolean enabled=true`, `String aiClientId="trade-bot-ai"`); Test `McpCallerFilterTest.java`; Modify `application.yml` (`app.mcp.*`, env `TRADEBOT_MCP_ENABLED`).

- [ ] **Step 1: Viết test failing** theo mẫu `AiJobGuardFilterTest`: `nonMcpPathIsIgnored`; `humanTokenPasses`; `serviceAccountWithAiClientPasses`; `serviceAccountWithOtherClientGets403WithCommon403Body` (azp `ai-agent-mcrs`); `serviceAccountWithoutAzpGets403`; `mcpDisabledReturns404`.
- [ ] **Step 2:** Chạy, Expected: FAIL.
- [ ] **Step 3:** Cài filter `OncePerRequestFilter` chỉ xử lý đường dẫn `/mcp` (và con); dùng `RequestContext.isServiceAccount()` và claim `azp` như `AiJobGuardFilter.authorizedClientId`; đăng ký sau lớp xác thực JWT, tương tự `AiJobGuardFilterConfiguration`. Ghi log `MCP_CALLER_REJECTED azp=… path=…`.
- [ ] **Step 4:** Chạy test. Expected: PASS.
- [ ] **Step 5:** Commit `feat(mcp): chỉ service account trade-bot-ai được gọi /mcp`.

---

### Task 5: Adapter Spring AI

**Package:** `integrations/mcp`.

**Files:** Create `SpringAiMcpToolRegistrar.java`, `ToolSchemaBuilder.java`; Test `ToolSchemaBuilderTest.java`, `SpringAiMcpToolRegistrarTest.java`.

**Interfaces — Consumes:** `ToolGateway` (Task 1). **Produces:** bean `List<McpServerFeatures.SyncToolSpecification>` (hoặc kiểu tương đương của 1.1.8) cho mỗi `ToolDescriptor`.

- [ ] **Step 1: Viết test failing:** `schemaContainsRecordFieldsAndRequiredFlags`; `schemaAddsOptionalJobIdProperty`; `registrarBuildsOneSpecPerDescriptor`; `callDelegatesToGatewayWithHeaderJobId` (`X-AI-Job-Id` thắng tham số `jobId`); `callFallsBackToJobIdArgumentAndStripsItBeforeInvoke`; `gatewayErrorResultBecomesIsErrorTrueWithJsonText`.
- [ ] **Step 2:** `mvn -o test -Dtest='ToolSchemaBuilderTest,SpringAiMcpToolRegistrarTest'`. Expected: FAIL.
- [ ] **Step 3:** Cài adapter: schema sinh từ `inputType` bằng tiện ích JSON schema của Spring AI trong 1.1.8 (builder xác minh tên lớp), thêm `jobId`; lấy header từ transport context của MCP WebMVC (builder xác minh cách đọc header trong 1.1.8, nếu không đọc được thì chỉ dùng tham số `jobId` và ghi `Ruling:`). Adapter không chứa nghiệp vụ, không import `modules`.
- [ ] **Step 4:** Chạy test; chạy `ArchitectureRulesTest`. Expected: PASS.
- [ ] **Step 5:** Commit `feat(mcp): adapter Spring AI đăng ký tool từ ToolGateway`.

---

## Nhóm tool (Task 6–9)

Mỗi tool là một class `<Tên>Tool implements ToolHandler<I, O>` trong `modules/mcp/api/<nhóm>/`, **thân method `call` = thân của controller method tương ứng** (cùng service, cùng `from`/`toCommand`, cùng cách lấy actor), không có HTTP annotation, kèm `@PreAuthorize(...)` giống controller. `endpoint(input)` trả `(method, path, query)` đúng như REST sẽ nhận, để guard AI khớp `allowedEndpoints` của playbook. Đầu vào: dùng lại `…Request`/`…Query` record của controller; tool chỉ có path variable thì tạo `record` nhỏ trong chính package tool. Đầu ra: DTO `…Response` của controller (bỏ `ApiResponse`).

Mỗi task kết thúc bằng test `McpToolContractTest` (Task 9 viết khung; các task 6–8 thêm tham số hóa) nên **Task 9 phải làm trước phần khung** — xem Step 1 của Task 9. Thứ tự thực hiện: T1 → T2 → T3 → T4 → T5 → **khung contract test (T9 step 1)** → T6 → T7 → T8 → T9 → T10 → T11.

Mỗi tool có test riêng: `<Tên>ToolTest` — (a) gọi đúng service với đúng tham số, (b) đầu ra khớp record, (c) `endpoint()` đúng.

### Task 6: Catalog, instrument, rule (`modules/mcp/api/catalog`, `api/rule`)

| Tool | Endpoint REST tương đương | Quyền (như controller) |
|---|---|---|
| `tradebot_list_rule_types` | `GET /v1/catalog/rule-types` | `READ` |
| `tradebot_list_concepts` | `GET /v1/catalog/concepts` | `READ` |
| `tradebot_list_exit_types` | `GET /v1/catalog/exit-types` | `READ` |
| `tradebot_get_criteria_defaults` | `GET /v1/catalog/criteria-defaults` | `READ` |
| `tradebot_list_instruments` | `GET /v1/instruments` | `READ` |
| `tradebot_list_rules` | `GET /v1/rules` | `READ` |
| `tradebot_get_rule` | `GET /v1/rules/{code}` | `READ` |
| `tradebot_list_rule_versions` | `GET /v1/rules/{code}/versions` | `READ` |
| `tradebot_get_rule_version` | `GET /v1/rules/{code}/versions/{version}` | `READ` |
| `tradebot_create_rule` | `POST /v1/rules` | `DRAFT_WRITE` |
| `tradebot_validate_rule` | `POST /v1/rules/validate` | `DRAFT_WRITE` |
| `tradebot_activate_rule` | `POST /v1/rules/{code}/versions/{version}/activate` | `DRAFT_WRITE` |
| `tradebot_preview_rule` | `POST /v1/rules/preview` | `READ` |

- [ ] **Step 1:** Viết `<Tên>ToolTest` cho tool đầu tiên của mỗi controller, chạy thấy FAIL; **Step 2:** cài 13 class; **Step 3:** chạy `mvn -o test -Dtest='*ToolTest,McpToolContractTest'` PASS; **Step 4:** commit `feat(mcp): tool catalog, instrument và rule`.

### Task 7: Setup (`modules/mcp/api/setup`)

| Tool | Endpoint REST tương đương | Quyền |
|---|---|---|
| `tradebot_list_setups` | `GET /v1/setups` | `READ` |
| `tradebot_get_setup` | `GET /v1/setups/{code}` | `READ` |
| `tradebot_get_setup_version` | `GET /v1/setups/{code}/versions/{version}` | `READ` |
| `tradebot_create_setup` | `POST /v1/setups` | `DRAFT_WRITE` |
| `tradebot_validate_setup` | `POST /v1/setups/validate` | `DRAFT_WRITE` |
| `tradebot_get_live_vs_backtest` | `GET /v1/setups/{code}/live-vs-backtest` | như `SetupApprovalController.liveVsBacktest` (đọc file, đúng hằng) |
| `tradebot_list_setup_notes` | `GET /v1/setups/{code}/notes` | `READ` |

Không có tool cho `approve`/`disable` (cùng controller `SetupApprovalController`: chỉ lấy method `live-vs-backtest`).
- [ ] Làm đủ chu trình test-fail → cài → pass → commit `feat(mcp): tool setup`.

### Task 8: Experiment, run, phân tích, báo cáo (`modules/mcp/api/run`)

| Tool | Endpoint REST tương đương | Quyền |
|---|---|---|
| `tradebot_create_experiment` | `POST /v1/experiments` | `DRAFT_WRITE` |
| `tradebot_get_experiment` | `GET /v1/experiments/{id}` | `READ` |
| `tradebot_add_experiment_note` | `POST /v1/experiments/{id}/notes` | `DRAFT_WRITE` |
| `tradebot_create_run` | `POST /v1/experiments/{experimentId}/runs` | `DRAFT_WRITE` |
| `tradebot_get_run` | `GET /v1/runs/{id}` | `READ` |
| `tradebot_cancel_run` | `DELETE /v1/runs/{id}` | `OPERATE or DRAFT_WRITE` |
| `tradebot_get_leaderboard` | `GET /v1/experiments/{experimentId}/leaderboard` | `READ` |
| `tradebot_compare_runs` | `GET /v1/runs/{runA}/compare/{runB}` | `READ` |
| `tradebot_list_trades` | `GET /v1/runs/{id}/trades` | `READ` |
| `tradebot_get_loss_analysis` | `GET /v1/runs/{runId}/loss-analysis` | `READ` |
| `tradebot_create_run_report` | `POST /v1/runs/{id}/report` | `DRAFT_WRITE` |
| `tradebot_create_experiment_report` | `POST /v1/experiments/{id}/report` | `DRAFT_WRITE` |
| `tradebot_get_report` | `GET /v1/reports/{id}.json` | `READ` |

`create_run`, `cancel_run`, `create_*_report`: thân controller có `X-AI-Job-Id` → truyền `ToolCallContext.jobId()` vào chỗ `aiJobId` (qua `ToolHandler` cần context: thêm tham số `ToolCallContext` vào `call` nếu controller cần; cập nhật interface ở Task 1 trước khi làm task này và ghi `Ruling:`).
- [ ] Làm đủ chu trình, commit `feat(mcp): tool experiment, run, phân tích và báo cáo`.

### Task 9: Signal, chart, review, thảo luận (`modules/mcp/api/signal`, `api/thread`) và hợp đồng chung

| Tool | Endpoint REST tương đương | Quyền |
|---|---|---|
| `tradebot_list_signals` | `GET /v1/signals` | `READ` |
| `tradebot_get_signal` | `GET /v1/signals/{id}` | `READ` |
| `tradebot_get_chart_candles` | `GET /v1/charts/candles` | `READ` |
| `tradebot_get_chart_indicators` | (xem Ruling 4) | `READ` |
| `tradebot_create_review` | `POST /v1/runs/{runId}/reviews` | `AI` |
| `tradebot_get_latest_review` | `GET /v1/runs/{runId}/reviews/latest` | `READ` |
| `tradebot_list_awaiting_threads` | `GET /v1/threads/awaiting-ai` | `READ` |
| `tradebot_get_thread` | `GET /v1/threads/{id}` | `READ` |
| `tradebot_post_thread_message` | `POST /v1/threads/{id}/messages` | `hasAnyRole('TRADE_BOT_OPERATOR','TRADE_BOT_ADMIN','TRADE_BOT_AI')` |

- [ ] **Step 1 (làm trước Task 6): khung `McpToolContractTest`** tham số hóa trên mọi bean `ToolHandler`: tên bắt đầu `tradebot_` và duy nhất; **không** có tool nào có endpoint khớp `/v1/admin/**`, `/v1/ai-jobs/**`, `/v1/internal/**`, `approve`, `disable`, `budget`; (method, path mẫu) tồn tại trong `RequestMappingHandlerMapping`; biểu thức `@PreAuthorize` của `call` bằng biểu thức của controller method tìm được. Ban đầu chạy với 0 tool nên pass rỗng; mỗi task nhóm làm test này chặt hơn khi thêm tool.
- [ ] **Step 2:** Làm nhóm này theo chu trình test-fail → cài → pass. **Step 3:** commit `feat(mcp): tool signal, chart, review và thảo luận`.

---

### Task 10: Kiểm thử end-to-end qua MCP client

**Package:** test `e2e` hoặc `common/security` (theo thư mục test hiện có).

**Files:** Create `McpEndToEndTest.java` (`@SpringBootTest(webEnvironment = RANDOM_PORT)`, JWT stub như `StompConfigTest`, Mongo qua `testsupport`).

- [ ] **Step 1: Viết test failing:** `withoutTokenGets401`; `viewerListsToolsAndReadsSetups`; `viewerCreatingSetupGetsForbiddenToolError`; `adminCreatesDraftSetupThroughTool`; `aiServiceAccountWithRunningJobCallsAllowedTool` (tạo job RUNNING và playbook có endpoint tương ứng, kiểm `apiCalls` tăng, có log); `aiServiceAccountOutsidePlaybookGetsForbiddenEndpointAndServiceNotCalled`; `otherServiceAccountGets403`; `sessionLifecycleInitializeCallClose`; `expiredSessionIdReturnsErrorTellingClientToReinitialize`; `tokenChangedMidSessionUsesNewTokenAuthorities` (Review Focus 3).
- [ ] **Step 2:** Chạy, Expected: FAIL.
- [ ] **Step 3:** Sửa cấu hình/glue đến khi pass; cấu hình giới hạn phiên theo kết quả Task 1 Step 5 (property của thư viện, hoặc filter đếm phiên nếu thư viện không có, ghi `Ruling:`).
- [ ] **Step 4:** Chạy `mvn -o test` toàn bộ. Expected: PASS, không giảm số test, ArchUnit pass.
- [ ] **Step 5:** Commit `test(mcp): kiểm thử end-to-end qua MCP client`.

### Task 11: Cấu hình, triển khai, tài liệu

**Package:** cấu hình và tài liệu, không có class Java mới.

- [ ] **Step 1:** `cicd/k8s/` của `trade-bot-mcrs`: thêm vào ConfigMap `config.env` các biến `TRADEBOT_MCP_ENABLED`, giới hạn phiên (tên theo Task 1/10), `app.mcp.ai-client-id`; ghi chú trong manifest: nhiều replica cần sticky session theo `Mcp-Session-Id`, hiện chạy một replica. Không thêm Secret.
- [ ] **Step 2:** Đối chiếu `infra/server-install/platform/110-keycloak/realm/{roles,clients}`: client `trade-bot-ai` (service account, role `TRADE_BOT_AI`) có và có dòng lý do trong bảng service account; thiếu thì ghi vào tài liệu và báo người dùng, không tự sửa realm.
- [ ] **Step 3:** Cập nhật `docs/superpowers/specs/tradebot/ai-agent-sdk-service.md` §1.3 (URL MCP: `http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs/mcp`, header `Authorization` của `trade-bot-ai`, `X-AI-Job-Id`); đánh dấu `docs/superpowers/plans/2026-12-04-tradebot-mcp.md` là **superseded** bởi plan này; cập nhật `README.md` của service (một đoạn "MCP").
- [ ] **Step 4:** Chạy `mvn -o test` lần cuối, ghi số test. Commit `docs(mcp): cấu hình triển khai và tài liệu`.

---

## Đối chiếu checklist review (mục 12 của `be-code-structure-rules.md`)

**Core lib**
- [x] Không thêm dependency core mới; chỉ thêm Spring AI. Không `@ComponentScan` core.
- [x] Lỗi đi qua exception chuẩn của `core-common` + `TradeBotErrorCode` (`MCP_TOOL_NOT_FOUND`); không tự viết `GlobalExceptionHandler`. Lưu ý: kết quả tool không phải `ApiResponse`, đây là hợp đồng MCP, ghi rõ ở Task 3.
- [x] Không cache mới.

**Cấu trúc**
- [x] Mỗi task ghi package theo bảng 2.2; `modules/mcp` có `api`, `application`, `infrastructure/config`, không `domain` vì không nghiệp vụ mới.
- [ ] Lệch có lý do: `modules/mcp` import `api.request` của module khác (Ruling 1), ngoại lệ có tên trong ArchUnit.
- [x] Không trả Entity; không dùng repository module khác.
- [ ] Lệch có lý do: các package tool theo nhóm để không quá 10 class cùng cấp.
- [x] Không lớp chỉ chuyển tiếp mới: `ToolHandler` mỏng nhưng là chỗ đặt quyền và endpoint.

**Đặt tên / kích thước**
- [x] Hậu tố `…Tool`, `…Gateway`, `…Guard`, `…Registrar`, `…Properties`, `…Filter`; động từ theo bảng 5.1.
- [x] Method ≤ 40 dòng, class ≤ 400 dòng, ≤ 4 tham số, ≤ 7 dependency (xem Task 2, 3 tách helper).

**Dễ đọc & an toàn**
- [x] `record` cho đầu vào/ra; mapping viết tay; không `ObjectMapper` trong `modules/` (dùng `JsonCodec`).
- [x] Không log secret/token/body; log `EVENT key=value`.
- [x] `finally` luôn `clear()` call context.

**Thư viện bên thứ ba**
- [x] Spring AI chỉ ở `integrations/mcp`; ArchUnit cập nhật Task 1; port `ToolGateway`/`ToolHandler` dùng kiểu của mình; adapter có test riêng (Task 5).

**Spring**
- [x] Constructor injection; `@ConfigurationProperties` (`McpProperties`); thời điểm dùng `Instant` qua `Clock` có sẵn.
- [x] Có unit test cho mọi class mới; `ControllerSecurity`: mỗi tool có test 2xx/403 qua contract test và end-to-end (401/403/2xx).

**Keycloak (be-keycloak-authorization-rules.md)**
- [x] Quyền tool = quyền controller (contract test); service account bị giới hạn theo `azp`; danh tính từ token đã xác minh; không tin header danh tính; mỗi request kiểm lại JWT.
- [ ] Việc cần người dùng xác nhận ngoài code: client `trade-bot-ai` có trong realm config (Task 11 step 2).
