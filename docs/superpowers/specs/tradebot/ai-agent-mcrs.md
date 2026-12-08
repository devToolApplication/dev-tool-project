# Spec service `ai-agent-mcrs`: phần cho tradebot

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**
- Repo: `services/ai-agent-mcrs` (Java 21, Spring Boot 3.5, Mongo, Redis, Kafka).
- Toàn cảnh: [README.md](README.md). Quyết định gốc: [ADR-001](decisions/ADR-001-ai-agent-integration.md).
- Phase: 3 (lộ trình ở [README.md](README.md) mục 4).

## 0. Dành cho AI nhận service này

**Đọc bắt buộc:** file này; ADR-001; `docs/standards/rules/be-code-structure-rules.md`, `be-keycloak-authorization-rules.md`; [trade-bot-mcrs/aijob.md](trade-bot-mcrs/aijob.md) §13.8 (bên gọi); [ai-agent-sdk-service.md](ai-agent-sdk-service.md) (bên chạy task); `CLAUDE.md` của repo này.

**Phạm vi:** chỉ code và cấu hình của `ai-agent-mcrs`. Không sửa tradebot, `ai-agent-sdk-service` hay MCP server.

**Ràng buộc có sẵn của service:** frontend không gọi thẳng execute service; streaming dùng WebClient, CRUD dùng Feign; dữ liệu request lấy qua `requestFilter.get()`.

## 1. Vai trò trong luồng

Tradebot tạo AI job rồi nhờ `ai-agent-mcrs` chạy agent `tradebot-analyst`. `ai-agent-mcrs` chuyển task sang `ai-agent-sdk-service`. Agent gọi tradebot qua MCP server `tradebot-mcp`. Khi task xong, `ai-agent-sdk-service` gọi callback về tradebot.

```
trade-bot-mcrs ──POST /v1/internal/sdk/tasks/runs──► ai-agent-mcrs ──► ai-agent-sdk-service (chạy agent)
       ▲                                                                   │
       ├──── REST /v1/** + X-AI-Job-Id ◄── tradebot-mcp ◄── MCP tool call ─┤
       └──── POST /v1/internal/ai-jobs/{id}/callback (client ai-agent-mcrs) ◄┘
```

`ai-agent-mcrs` **không** giữ secret của client `trade-bot-ai` và không gọi tradebot. Secret này nằm ở `tradebot-mcp` ([tradebot-mcp.md](tradebot-mcp.md)).

## 2. Việc cần làm

### 2.1 API nội bộ cho service gọi **[Đã chốt 2026-12-04]**

Hiện chỉ có `POST /v1/admin/sdk/tasks/runs` (dành cho người quản trị). Thêm API nội bộ theo rule Keycloak mục 5:

| Endpoint | Quyền | Việc |
|---|---|---|
| `POST /v1/internal/sdk/tasks/runs` | `AI_AGENT_SERVICE` | Cùng body `CodexSdkTaskRunRequest` với API admin: `agentCode`, `prompt`, `outputSchema`, `requestContext`, `callbackUrl`, `callbackAuthSecretCode`… Trả `taskId` |
| `GET /v1/internal/sdk/tasks/runs/{taskId}` | `AI_AGENT_SERVICE` | Trạng thái task |
| `POST /v1/internal/sdk/tasks/runs/{taskId}/cancel` | `AI_AGENT_SERVICE` | Huỷ task: gọi `POST /v1/internal/ai/tasks/runs/{taskId}/cancel` của `ai-agent-sdk-service` bằng Feign (client `ai-agent-mcrs`, role `AI_SDK_SERVICE`), cập nhật trạng thái task bên mình. Task đã kết thúc: trả 200, không đổi gì. Task không tồn tại: 404 |

- Client `trade-bot-mcrs` có role `AI_AGENT_SERVICE` (tạo ở `server-install`).
- Service khác gọi bằng token service account, nên chỉ tin `userId`/`username` trong header khi principal là service account (core spec 5.4).
- Mỗi controller có test 401/403/2xx.

### 2.2 Khai báo agent `tradebot-analyst`

- Agent `tradebot-analyst` được khai báo trong thư mục home của agent bên `ai-agent-sdk-service` (provider, model, system prompt, MCP), không phải bản ghi trong `ai-agent-mcrs`. `ai-agent-mcrs` chỉ chuyển tiếp `agentCode`. System prompt nêu: luôn đọc ghi chú của setup trước; mọi kết luận kèm bằng chứng; mọi tool `tradebot_*` phải truyền `jobId` lấy từ prompt; không thử duyệt hay tắt setup.
- Prompt của từng loại job do tradebot gửi trong `prompt` (dựng từ playbook có phiên bản ở tradebot). `ai-agent-mcrs` không giữ playbook.
- Cấu hình MCP của agent (server `tradebot`, tool bắt buộc) nằm trong thư mục home của agent bên `ai-agent-sdk-service`, xem [ai-agent-sdk-service.md](ai-agent-sdk-service.md) §1.3.

### 2.3 Secret cho callback

Tạo secret callback chứa `tokenUrl`, `clientId = ai-agent-mcrs`, `clientSecret` theo định dạng mà `aiTaskCallbackService` của `ai-agent-sdk-service` đọc. Tradebot gửi mã secret này trong `callbackAuthSecretCode`.

## 3. Kiểm thử

- API nội bộ: 401 khi thiếu token, 403 khi thiếu `AI_AGENT_SERVICE`, 2xx khi đúng.
- Huỷ task: task đang chạy → gọi đúng API huỷ của `ai-agent-sdk-service`, trạng thái đổi; gọi lại lần hai không lỗi; task không tồn tại → 404.
- Chạy task `tradebot-analyst` qua API nội bộ: `requestContext.jobId` được giữ nguyên tới `ai-agent-sdk-service`.
