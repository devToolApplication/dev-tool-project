# Spec MCP server `tradebot-mcp`

- Ngày: 2026-12-04
- Trạng thái: **chờ duyệt**. Hướng "agent gọi tradebot qua MCP" đã chốt ngày 2026-12-04. Các chi tiết đánh **[Đề xuất]** chưa chốt.
- Repo: `services/mcp-platform/tradebotmcp` (Node.js 24, TypeScript, `@modelcontextprotocol/sdk`), cùng kiểu với `facebookmcp`.
- Toàn cảnh: [README.md](README.md). API được bọc lại: [trade-bot-mcrs/aijob.md](trade-bot-mcrs/aijob.md) §13, [discussion.md](trade-bot-mcrs/discussion.md), [chart.md](trade-bot-mcrs/chart.md).
- Phase: 3.

## 0. Dành cho AI nhận service này

**Đọc bắt buộc:** file này; `docs/standards/rules/backend-nodejs-coding-rules.md`; `docs/standards/rules/be-keycloak-authorization-rules.md` (mục 7); `docs/standards/rules/deployment-k8s-rules.md`; các file API của tradebot nêu trên; `services/mcp-platform/README.md`.

**Phạm vi:** chỉ `services/mcp-platform/tradebotmcp`, file catalog `services/mcp-platform/tradebot.yaml` và mục tương ứng trong `catalog.yaml`. Không sửa tradebot.

## 1. Vai trò

Agent `tradebot-analyst` chạy trong `ai-agent-sdk-service` (Codex hoặc Claude CLI) và gọi tradebot qua các tool MCP của server này. Server chỉ chuyển tiếp: mỗi tool tương ứng một API của tradebot, không có logic nghiệp vụ. Tradebot vẫn là nơi kiểm tra quyền, phạm vi job và giới hạn (`AiJobGuardFilter`).

```
agent (ai-agent-sdk-service) ──MCP Streamable HTTP /mcp──► tradebot-mcp ──REST /trade-bot-mcrs/v1/** ──► trade-bot-mcrs
                                                             Authorization: Bearer <token client trade-bot-ai>
                                                             X-AI-Job-Id: <jobId của tool call>
```

## 2. Gọi ra tradebot

- Lấy token bằng client credentials của client `trade-bot-ai` (role `TRADE_BOT_AI`). Cache tới 30 giây trước khi hết hạn; lấy token lỗi thì tool trả lỗi, không gọi tradebot khi chưa có token.
- Credentials nằm ở Secret K8s `tradebot-mcp-secret` (`KEYCLOAK_TOKEN_URL`, `TRADEBOT_AI_CLIENT_ID`, `TRADEBOT_AI_CLIENT_SECRET`). Không ai khác giữ secret của `trade-bot-ai`.
- Base URL trong ConfigMap: `TRADEBOT_BASE_URL=http://trade-bot-mcrs.<ns>.svc.cluster.local:8080/trade-bot-mcrs`.
- Mỗi tool có tham số bắt buộc `jobId` (chuỗi). Server gắn nó vào header `X-AI-Job-Id`. Playbook ghi rõ `jobId` trong prompt. Agent ghi sai `jobId` thì tradebot chặn bằng `AI_JOB_NOT_RUNNING` hoặc `AI_JOB_TARGET_MISMATCH`.
- Gắn thêm `X-Correlation-Id` (lấy từ tham số `correlationId` nếu có, không thì sinh mới) để ghép log.
- Timeout mỗi lời gọi 30 giây. Không tự retry lời gọi ghi (POST/PATCH/DELETE). Lời gọi đọc retry tối đa 2 lần khi lỗi mạng hoặc 503.

## 3. Nhận vào từ agent

- Transport Streamable HTTP ở `/mcp`, cổng 8080; health ở `/healthz`.
- **[Đề xuất]** Xác thực bằng header `Authorization: Bearer ${TRADEBOT_MCP_TOKEN}` cố định, vì CLI của agent chỉ gửi được header tĩnh, không tự làm mới token Keycloak. Giá trị nằm ở Secret của `tradebot-mcp` và của `ai-agent-sdk-service`. Thêm NetworkPolicy chỉ cho pod `ai-agent-sdk-service` gọi vào. Đây là chỗ lệch với rule Keycloak (service gọi service bằng token Keycloak), cần ghi lý do trong PR.
- Không expose ra ngoài cụm (không Ingress).

## 4. Danh sách tool

Tên tool có tiền tố `tradebot_`. Đầu vào của tool khớp với query/body của API tradebot, dùng JSON Schema. Kết quả trả về là `data` của envelope. Lỗi trả về dạng MCP tool error, nội dung gồm `status`, `errorCode`, `errorMessage` và `data.errors` nếu có, để agent đọc được lý do (ví dụ `AI_JOB_FORBIDDEN_ENDPOINT`, `RULE_VALIDATION_FAILED`).

| Nhóm | Tool → API |
|---|---|
| Catalog | `tradebot_list_rule_types` → `GET /v1/catalog/rule-types`; `tradebot_list_concepts` → `GET /v1/catalog/concepts`; `tradebot_list_exit_types` → `GET /v1/catalog/exit-types`; `tradebot_get_criteria_defaults` → `GET /v1/catalog/criteria-defaults`; `tradebot_list_instruments` → `GET /v1/instruments` |
| Rule | `tradebot_list_rules`, `tradebot_get_rule_version`, `tradebot_create_rule`, `tradebot_validate_rule`, `tradebot_activate_rule`, `tradebot_preview_rule` (`POST /v1/rules/preview`) |
| Setup | `tradebot_list_setups`, `tradebot_get_setup_version`, `tradebot_create_setup`, `tradebot_validate_setup`, `tradebot_get_live_vs_backtest`, `tradebot_list_setup_notes` |
| Experiment, run | `tradebot_create_experiment`, `tradebot_get_experiment`, `tradebot_add_experiment_note`, `tradebot_create_run`, `tradebot_get_run`, `tradebot_cancel_run`, `tradebot_get_leaderboard`, `tradebot_compare_runs` |
| Lệnh, phân tích | `tradebot_list_trades`, `tradebot_get_loss_analysis` |
| Báo cáo | `tradebot_create_run_report`, `tradebot_create_experiment_report`, `tradebot_get_report` (chỉ bản JSON) |
| Tín hiệu, chart | `tradebot_list_signals`, `tradebot_get_signal`, `tradebot_get_chart_candles`, `tradebot_get_chart_indicators` |
| Review, thảo luận | `tradebot_create_review`, `tradebot_get_latest_review`, `tradebot_list_awaiting_threads` (`GET /v1/threads/awaiting-ai`), `tradebot_get_thread`, `tradebot_post_thread_message` |

**Không có tool** cho duyệt hoặc tắt setup, API admin của instrument, `/v1/ai-jobs/**` và `/v1/internal/**`. Tradebot vẫn chặn các API này; việc không có tool chỉ để agent không thử.

Khi thêm API mới cho AI ở tradebot, thêm tool tương ứng ở đây và vào `required_tools` của agent nếu playbook cần.

## 5. Đăng ký và triển khai

- `services/mcp-platform/tradebot.yaml` và mục `tradebot` trong `catalog.yaml` (theo mẫu `kubernetes.yaml`): khai báo URL trong cụm, không khai báo secret.
- Manifest K8s theo `deployment-k8s-rules.md`: Deployment một replica, Service cổng 8080, ConfigMap, Secret `tradebot-mcp-secret`, NetworkPolicy, image non-root, tag theo commit, `rollout status`/`rollout undo`.
- Agent `tradebot-analyst` dùng server này qua cấu hình MCP trong thư mục home của agent (xem [ai-agent-sdk-service.md](ai-agent-sdk-service.md) §1.3).

## 6. Kiểm thử

- Unit: mỗi tool dựng đúng method, đường dẫn, query, body; luôn gắn `Authorization` và `X-AI-Job-Id`; thiếu `jobId` thì tool bị từ chối ở bước kiểm schema và không gọi tradebot.
- Lỗi envelope 4xx/5xx của tradebot đổi đúng thành tool error có `errorCode`.
- Token: cache và làm mới đúng hạn; lấy token lỗi thì tool lỗi, không gọi tradebot.
- Inbound: thiếu hoặc sai `TRADEBOT_MCP_TOKEN` → 401.
- Integration với tradebot giả (WireMock hoặc server giả): `tools/list` trả đủ danh sách ở mục 4.
