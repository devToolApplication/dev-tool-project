# Spec MCP trong `trade-bot-mcrs` (module `modules/mcp`)

- Ngày: 2026-12-12 (thay bản 2026-12-04 "server Node riêng `tradebotmcp`").
- Trạng thái: **thiết kế đã chốt hướng, chờ duyệt bản viết**. Hướng chốt bởi chủ dự án ngày 2026-12-12: MCP nằm **trong** `trade-bot-mcrs`, tool gọi thẳng service ứng dụng (phương án A). Mục đánh **[Đề xuất]** chưa chốt.
- Repo: `services/trade-bot-mcrs` (Java 21, Spring Boot, Spring AI MCP server). Không còn `services/mcp-platform/tradebotmcp`.
- Toàn cảnh: [README.md](README.md). API tương ứng: [trade-bot-mcrs/aijob.md](trade-bot-mcrs/aijob.md), [discussion.md](trade-bot-mcrs/discussion.md), [chart.md](trade-bot-mcrs/chart.md), [security.md](trade-bot-mcrs/security.md).

## 0. Dành cho AI nhận việc này

Đọc trước khi viết plan hoặc code: file này; `docs/standards/rules/be-code-structure-rules.md`; `docs/standards/rules/be-keycloak-authorization-rules.md`; `services/trade-bot-mcrs/CLAUDE.md`. Phạm vi: chỉ `services/trade-bot-mcrs` và tài liệu liên quan. Nhánh theo CLAUDE.md, ví dụ `feature/20261212_tradebot_mcp`.

## 1. Mục đích

AI (agent `tradebot-analyst` trong `ai-agent-sdk-service`, và AI client như Claude Code của người dùng) gọi **tool MCP có schema** thay vì tự ghép REST: ít sai tham số, lỗi trả có cấu trúc, mô tả tool dẫn đường cho AI.

## 2. Mục tiêu, ngoài phạm vi, điều phải tránh

- Mục tiêu: một endpoint MCP trong cùng tiến trình; tool mỏng gọi thẳng `…QueryService`/`…CommandService`; mỗi lời gọi chạy với quyền của người gọi.
- Ngoài phạm vi: logic nghiệp vụ mới; tool duyệt/tắt setup, API admin instrument, `/v1/ai-jobs/**`, `/v1/internal/**` (không có tool; REST vẫn chặn như cũ); MCP cho service khác.
- Phải tránh: tool gọi lại REST của chính mình (loopback); sinh tool tự động từ OpenAPI; vượt qua `AiJobGuard` hoặc `@PreAuthorize`; trả dữ liệu thô `Map<String,Object>`.

## 3. Các phương án đã cân nhắc

| | Mô tả | Kết luận |
|---|---|---|
| **A (chọn)** | Package `modules/mcp`, tool gọi thẳng service, cùng JWT và `@PreAuthorize` với REST | Ít hạ tầng, không lấy token hai lần, không lệch hợp đồng |
| B | Tool gọi REST của chính service qua HTTP | Bỏ: lớp chuyển tiếp thừa, filter chạy hai lần |
| C | Sinh tool từ OpenAPI | Bỏ: lộ cả admin/internal, schema thô, khó kiểm soát |
| (cũ) | Server Node riêng trong `mcp-platform` | Bỏ theo quyết định 2026-12-12 |

## 4. Kiến trúc

```
AI client ──MCP Streamable HTTP /trade-bot-mcrs/mcp──► [JWT Keycloak] ──► McpToolXxx (modules/mcp/api)
                                                                         ├─ @PreAuthorize(Permissions.…)   (quyền theo role người gọi)
                                                                         ├─ AiJobGuard (khi role AI)       (playbook allowedEndpoints, giới hạn gọi)
                                                                         └─ …QueryService / …CommandService (đã có)
```

- Package theo bảng 2.2 của `be-code-structure-rules.md`: `modules/mcp/api` (class tool, record đầu vào/ra), `modules/mcp/application` (`McpToolGuard`, ánh xạ lỗi), `common/config` (cấu hình MCP server, bảo mật). `domain` không import Spring AI. Thư viện Spring AI chỉ được import ở lớp cấu hình/tool theo quy tắc `integrations` của rule; nếu rule yêu cầu bọc, đặt ở `integrations/mcp/`. **[Đề xuất]** để builder đối chiếu rule rồi quyết.
- Endpoint `/mcp` cùng cổng và context path với REST; không Ingress riêng, theo cấu hình hiện có của service.

## 5. Xác thực và phân quyền

- `/mcp` yêu cầu JWT Keycloak hợp lệ (cùng issuer/audience với REST). Không dùng bearer tĩnh như spec cũ. Agent nội bộ dùng token client `trade-bot-ai` (role `TRADE_BOT_AI`); người dùng dùng token của họ (`VIEWER`/`OPERATOR`/`ADMIN`).
- Mỗi tool khai `@PreAuthorize` **giống hệt** endpoint REST tương ứng. Thiếu quyền → tool error `COMMON_403`, không phải HTTP 500.
- **Bẫy đã thấy trong code:** `AiJobGuardFilter` chỉ bọc các request REST có `X-AI-Job-Id`; lời gọi `/mcp` không đi qua filter đó. Vì vậy tool phải gọi `AiJobGuardService.check(jobId, method, path, query)` tường minh khi người gọi là `TRADE_BOT_AI`, với (method, path) là endpoint REST tương đương của tool, để `allowedEndpoints` của playbook vẫn là nguồn sự thật duy nhất và `apiCalls` vẫn được đếm.
- `jobId`: tham số bắt buộc của tool **chỉ khi** người gọi là AI. **[Đề xuất]** lấy từ header `X-AI-Job-Id` của kết nối MCP nếu client gửi được, nếu không thì tham số `jobId` trong tool; người dùng thường không cần `jobId`.
- **Tài khoản service cho MCP (chủ dự án chốt 2026-12-12):** agent gọi MCP bằng service account (client credentials) của client `trade-bot-ai`, role `TRADE_BOT_AI`, đúng `be-keycloak-authorization-rules.md` §7.2–7.3. BE đã nhận diện sẵn qua `RequestContext.isServiceAccount()`/`hasRole`, và `AuditActorResolver` ghi `createdBy` = `azp` (tức `trade-bot-ai`) cho service account. Bổ sung cho `/mcp`:
  - Với token service account, BE chỉ chấp nhận `azp = trade-bot-ai` (role AI) cho tool của agent. Service account khác (ví dụ `ai-agent-mcrs` role SERVICE, chỉ dành cho callback) gọi `/mcp` bị 403. Tên client nằm trong cấu hình, không hard-code rải rác.
  - Tool ghi (tạo/kích hoạt…) bởi service account không được mang danh người dùng: không tin header `userId`/`username` trừ khi principal là service account Keycloak được phép lan truyền (mục 7.4 của rule).
  - Cấu hình Keycloak dạng code ở `infra/server-install` (client `trade-bot-ai`, role AI, bảng "service account nào gán role gì, vì sao") cần được đối chiếu; phía MCP không còn Secret riêng, secret `trade-bot-ai` nằm ở nơi chạy agent.
- **Việc filter làm thay cho REST mà tool phải làm lại:** `AiJobGuardFilter` ngoài kiểm tra guard còn mở `callContext` (gom `createdRefs`) và ghi `callLogger` (job, method, path, status, thời gian, mã từ chối, ref tạo ra). Tool MCP cho AI phải làm đủ ba việc (check, call context, call log) trong một lớp dùng chung `McpToolGuard`, nếu không nhật ký gọi AI sẽ thiếu các lời gọi qua MCP.
- Danh tính ghi audit (`createdBy`, `actor`) lấy từ SecurityContext như REST, qua `AuditActorResolver`/`actorResolver` hiện có.

## 6. Danh sách tool

Tiền tố `tradebot_`. Nhóm và tên giữ như bản 2026-12-04 §4 (catalog, rule, setup, experiment/run, lệnh/phân tích, báo cáo, tín hiệu/chart, review/thảo luận), thêm cột "quyền" và "endpoint REST tương đương" trong plan. Điểm khác bản cũ:

- Tool **đọc** mở cho `VIEWER` và `AI`; tool **ghi nháp** (tạo rule/setup/experiment/run, báo cáo, review) theo `DRAFT_WRITE`; không tool nào cho duyệt/tắt/admin.
- Đầu vào/ra là `record`; đầu ra là DTO `Response` đã có (`RunResponse`, `SetupResponse`…), không phải envelope.
- Lỗi: `ValidationException`, `NotFoundException`… của service được đổi sang MCP tool error gồm `status`, `errorCode`, `errorMessage`, `errors[]` để AI tự sửa (ví dụ `RULE_VALIDATION_FAILED`, `AI_JOB_FORBIDDEN_ENDPOINT`).
- **Phiên chat [Đã chốt 2026-12-15]:** tool thứ 43 `tradebot_start_ai_session { budget 1..200, note? }` ↔ `POST /v1/ai-jobs/sessions` (quyền `AI`) mở job `CHAT_SESSION` đã `RUNNING`, không gọi SDK, trả `{ jobId, alreadyRunning, limits, deadlineAt }`. Dùng `jobId` đó làm `X-AI-Job-Id` (hoặc đối số `jobId`) cho các tool sau để có hạn mức và vết như mọi AI job; hết hạn/bị dừng thì mở phiên mới. Đây là ngoại lệ duy nhất với quy tắc "không tool nào chạm `/v1/ai-jobs`".
- Thêm API mới cho AI ở service thì thêm tool tương ứng và cập nhật `required_tools`/`allowedEndpoints` của playbook.

## 7. Cấu hình và triển khai

- Cấu hình bật/tắt MCP bằng một biến ConfigMap (`TRADEBOT_MCP_ENABLED`, mặc định bật); không có Secret mới.
- Agent `tradebot-analyst`: trỏ cấu hình MCP của `ai-agent-sdk-service` sang `…/trade-bot-mcrs/mcp`. Bỏ mục `tradebot` trong `services/mcp-platform` (chưa từng được tạo, kiểm lại khi làm plan) và manifest K8s riêng của spec cũ.
- Không đổi manifest deploy ngoài biến cấu hình; tuân `deployment-k8s-rules.md`.

## 8. Kiểm thử

- Mỗi tool: đúng quyền (401 không token, 403 sai role, 2xx đúng role); gọi đúng service với đúng tham số; đầu ra khớp record.
- AI: `jobId` sai/không chạy/ngoài playbook/quá giới hạn → tool error đúng `errorCode` và **không** gọi service; `apiCalls` tăng khi thành công.
- `tools/list` trả đúng danh sách theo role người gọi **[Đề xuất]** (VIEWER không thấy tool ghi).
- Lỗi service → tool error có cấu trúc, không rò stack trace.
- `ThirdPartyIsolationTest` (ArchUnit) vẫn pass: Spring AI không lọt vào `domain`.
- `mvn test` 100% pass trước khi báo xong.

## 9. Quyết định đã chốt (2026-12-12, chủ dự án)

- **WebMVC**: dùng Spring AI MCP server dạng WebMVC (starter `spring-ai-starter-mcp-server-webmvc`), khớp việc trade-bot-mcrs chạy servlet; không kéo WebFlux vào service.
- **Stateful**: phiên MCP có trạng thái (Streamable HTTP có `Mcp-Session-Id`). Hệ quả cần xử lý:
  - Phiên giữ trong bộ nhớ của từng pod, nên khi chạy nhiều replica phải có sticky session (theo `Mcp-Session-Id`) ở Service/Ingress nội bộ; chưa có thì chạy một replica như spec cũ. Pod restart làm mất phiên, client phải khởi tạo lại.
  - Đặt thời gian sống và số phiên tối đa của phiên (cấu hình ConfigMap) để không rò bộ nhớ; phiên hết hạn trả lỗi rõ để client khởi tạo lại.
  - Danh tính người gọi **không** lưu theo phiên: mỗi request vẫn mang JWT và được kiểm tra lại, để token hết hạn hoặc bị thu hồi có hiệu lực ngay. Phiên chỉ giữ trạng thái giao thức (và `jobId` nếu lấy từ lúc khởi tạo, khi đó phải kiểm lại bằng `AiJobGuard` ở mỗi lời gọi tool).
  - Test thêm: khởi tạo phiên → gọi tool → đóng phiên; phiên hết hạn; token đổi giữa phiên không mượn quyền của token cũ.

## 10. Việc để builder quyết

- Kiểm tra bản Spring AI MCP server (WebMVC) tương thích Spring Boot/`core-starter` của service.
- Cách lấy `jobId` và danh tính người gọi trong ngữ cảnh tool.
- Vị trí đặt Spring AI theo quy tắc `integrations/`.
