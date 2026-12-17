# Spec service `ai-agent-sdk-service`: phần cho tradebot

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**
- Repo: `services/ai-agent-sdk-service` (Node.js 24, TypeScript, Express 5).
- Toàn cảnh: [README.md](README.md). Spec migration của service: `docs/standards/specs/ai-agent-sdk-service-migration.md` (đường dẫn nội bộ `/v1/internal/ai/tasks/**`, fail-closed, bỏ ECB).
- Phase: 3.

## 0. Dành cho AI nhận service này

**Đọc bắt buộc:** file này; `docs/standards/rules/backend-nodejs-coding-rules.md`; `docs/standards/specs/ai-agent-sdk-service-migration.md`; [ai-agent-mcrs.md](ai-agent-mcrs.md) (bên gọi); [tradebot-mcp.md](tradebot-mcp.md) (MCP server agent dùng).

**Phạm vi:** chỉ code và cấu hình trong `services/ai-agent-sdk-service`.

## 1. Việc cần làm

### 1.1 Huỷ task đang chạy **[Đã chốt 2026-12-04]**

Hiện chưa có API huỷ. Tradebot cần nút Dừng huỷ được agent đang chạy (ADR-001 mục 6).

- `POST /v1/internal/ai/tasks/runs/{taskId}/cancel`, chỉ `ai-agent-mcrs` gọi (role `AI_SDK_SERVICE`).
- Dừng tiến trình agent (abort Codex/Claude CLI, kèm tiến trình con MCP stdio nếu có), chuyển task sang trạng thái `CANCELLED`, lưu thời điểm huỷ và người huỷ (`azp`).
- Task đã kết thúc: trả 200, không đổi gì. Task không tồn tại: 404 theo envelope.
- Task bị huỷ **vẫn gửi callback** với trạng thái `CANCELLED`, để tradebot ghi nhận (tradebot chỉ lưu kết quả để tham khảo khi job đã `STOPPED`).

### 1.2 Callback (đã có, giữ nguyên)

`aiTaskCallbackService` lấy token bằng client credentials trong secret `callbackAuthSecretCode` rồi POST tới `callbackUrl`. Tradebot dùng đúng cơ chế này với client `ai-agent-mcrs`. Không cần sửa, trừ việc bỏ giải mã ECB theo spec migration.

### 1.3 Cấu hình MCP của agent `tradebot-analyst` **[Đã chốt 2026-12-04: agent gọi tradebot qua MCP]**

Dùng cơ chế sẵn có (`McpConfigResolver`, `RuntimeConfigLoader`, `AgentPreflightService`). Thêm vào thư mục home của agent:

- Codex `config.toml`:
  ```toml
  [mcp_servers.tradebot]
  url = "http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs/mcp"
  headers = { Authorization = "Bearer ${TRADEBOT_MCP_TOKEN}" }
  ```
  Claude `settings.json`: mục `mcpServers.tradebot` tương ứng.
- `agent-runtime.toml`:
  ```toml
  [mcp_requirements.tradebot]
  required = true
  required_tools = ["tradebot_list_rule_types", "tradebot_get_run", "tradebot_list_trades", "tradebot_get_loss_analysis", "tradebot_create_review", "tradebot_list_awaiting_threads", "tradebot_post_thread_message", "tradebot_create_rule", "tradebot_create_setup", "tradebot_preview_rule", "tradebot_create_run"]
  ```
  MCP không lên hoặc thiếu tool thì preflight trả `BLOCKED_MCP`, task thất bại ngay và callback báo lỗi về tradebot.
- MCP nằm trong `trade-bot-mcrs` (không còn server riêng `tradebot-mcp`); token là access token của service account `trade-bot-ai`, mỗi lời gọi kèm header `X-AI-Job-Id` của job đang chạy. Xem `services/trade-bot-mcrs/docs/mcp.md`.
- `TRADEBOT_MCP_TOKEN` lấy từ Secret của service (không ghi vào repo). Kiểm tra `expandEnv` có mở rộng biến trong `headers`; chưa có thì bổ sung, kèm test.
- `execution_timeout_ms` của agent không nhỏ hơn thời gian tối đa của job tradebot (30 phút).

## 2. Kiểm thử

- Huỷ task đang chạy: tiến trình agent dừng, trạng thái `CANCELLED`, callback gửi đi với trạng thái huỷ.
- Huỷ task đã xong: 200 không đổi gì; task không tồn tại: 404 đúng envelope.
- 401/403 cho API huỷ.
- Preflight của `tradebot-analyst`: MCP giả thiếu một tool trong `required_tools` → `BLOCKED_MCP`; đủ tool → `READY`.
- Header `Authorization` của MCP được mở rộng từ biến môi trường, không lộ giá trị trong log.
