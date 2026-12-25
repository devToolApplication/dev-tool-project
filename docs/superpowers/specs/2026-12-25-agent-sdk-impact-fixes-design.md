# Thiết kế: xử lý ảnh hưởng tới translate service và nối lại luồng AI của trade bot

- Ngày: 2026-12-25
- Trạng thái: chờ duyệt
- Đi cùng: [thiết kế chuyển sang SDK](2026-12-25-agent-sdk-runtime-design.md) và [plan](../plans/2026-12-25-agent-sdk-runtime.md)
- Căn cứ: `ai-agent-sdk-service` acbd323, `ai-agent-mcrs` a49e647, `trade-bot-mcrs` 78d57f9, `novel-translate-service` 8b9e092

## 1. Mục đích

Chuyển `ai-agent-sdk-service` sang SDK mà translate vẫn chạy, và nối lại luồng AI job của trade bot, hiện chưa chạy được lần nào:

```
UI → trade-bot-mcrs → ai-agent-mcrs → ai-agent-sdk-service → agent tradebot-analyst
           ↑                │                                        │
           └── callback ────┘                                        │
           └──────────────── MCP /trade-bot-mcrs/mcp ────────────────┘
```

**Xong khi:** một job `REVIEW_RUN` tạo bằng `POST /v1/ai-jobs` kết thúc `COMPLETED` và review xuất hiện trong trade bot; một chương dịch chạy trọn pipeline trên runtime mới.

## 2. Phạm vi

**Làm:** sáu chỗ đứt của luồng trade bot (mục 5) và các điểm giữ tương thích cho translate (mục 4).

**Không làm:**

- Xử lý task đang chạy bị mất khi deploy hoặc crash. Người dùng đã quyết: mất thì thôi.
- Dựng service `tradebot-mcp` riêng. Trade bot đã phục vụ MCP ngay trong service.
- Template Claude cho `tradebot-analyst`.
- Giao diện nút AI, STOMP.
- Sửa code `ai-agent-mcrs` (chỉ sửa cấu hình).
- Điều tra các request 401 tới `/mcp` của trade bot.

**Không được xảy ra:** translate phải đổi code; secret nằm trong repo; một lỗi cấu hình của trade bot làm task dịch bị chặn hoặc làm deploy SDK service thất bại.

## 3. Các cách đã cân nhắc

| Cách | Nội dung | Đánh đổi |
|---|---|---|
| A | Giữ đường đi theo ADR-001, sửa chỗ đứt, thêm cơ chế báo `FAILED` cho task dịch bị cắt | Job không bị treo, nhưng phải lưu thêm tên secret callback |
| **B (chọn)** | Như A, không xử lý task bị mất | Ít code nhất; job dịch bị cắt treo tới hết hạn (mặc định 30 phút) |
| C | Trade bot gọi thẳng SDK service | Bớt một chặng, nhưng viết lại client và quyền, đảo ADR-001 |

Người dùng chọn B ("không cần quan tâm lúc deploy, mất thì thôi") và không thêm cả quy định thời điểm deploy.

## 4. Translate service

Không sửa code `novel-translate-service`.

1. **Token MCP.** Đổi `config.toml` và `McpConfigResolver` trong cùng một lần phát hành (plan SDK, Task 5). Tách ra thì mọi task dịch bị `BLOCKED_MCP`.
2. **`errorMessage` trong callback** giữ đúng các giá trị `TASK_ERROR`, `OUTPUT_SCHEMA_INVALID`, `Error running remote compact task: …`. Thêm test callback cho ba giá trị này vào plan SDK, Task 6.
3. **`originator`** của thread mới đổi thành `codex_sdk_ts`. Sau khi lên, chạy một chương có bước resume để xác nhận model vẫn nhận.

## 5. Luồng trade bot

### 5.1 Ba địa chỉ sai (chỉ sửa `cicd/k8s/config.env`)

| Repo | Biến | Giá trị đúng |
|---|---|---|
| `trade-bot-mcrs` | `AI_AGENT_MCRS_BASE_URL` | `http://ai-agent-mcrs:31001/ai-agent-mcrs` |
| `ai-agent-mcrs` | `AGENT_SDK_BASE_URL` | `http://ai-agent-sdk-service:8080/ai-agent-sdk-service` |
| `ai-agent-mcrs` | `TRADE_BOT_MCRS_BASE_URL` (thêm mới) | `http://trade-bot-mcrs:80/trade-bot-mcrs` |

### 5.2 Thư mục làm việc (`ai-agent-sdk-service`)

`ai-agent-mcrs` không gửi `workingDirectory`, SDK service đang trả 400.

- Khi request không có `workingDirectory`: dùng `<workspaceRoot>/<agentCode>`, tạo nếu chưa có.
- Chỉ tạo sau khi tìm thấy agent trong danh mục (không thấy: 404). `agentCode` phải khớp `^[a-z0-9][a-z0-9_-]*$`, sai thì 400.
- Khi request có `workingDirectory`: kiểm tra như hiện tại.
- Áp dụng cho `/runs`, `/execute`, `/execute/stream`. API health của admin không đổi.
- Sửa trong `aiTaskServiceOperations.ts` (`aiTaskService.ts` đã đủ 400 dòng). Sửa các test đang chờ lỗi `Working directory is required`.

### 5.3 Agent `tradebot-analyst` (`ai-agent-sdk-service`)

Tạo `agent-home/agents/tradebot-analyst/`, theo cấu trúc của `novel-translation-agent`. Template được chép vào thư mục runtime lúc khởi động và được đọc từ đó, nên không cần thêm document MongoDB.

- `agent.json`, `agent.toml`: `code = tradebot-analyst`; provider mặc định và duy nhất là `codex`. Trong `agent.json`: `"mcp": ["tradebot"]`, `"skills": []`.
- `codex/config.toml`: cùng model, reasoning effort và model provider với `novel-translation-agent`, cộng:

  ```toml
  [mcp_servers.tradebot]
  url = "${TRADEBOT_MCP_URL}"
  bearer_token_env_var = "TRADEBOT_MCP_TOKEN"
  ```

- `codex/agent-runtime.toml`:

  ```toml
  [runtime]
  execution_timeout_ms = 1800000

  [mcp_requirements.tradebot]
  required = true
  required_tools = ["tradebot_list_rule_types", "tradebot_get_run", "tradebot_list_trades", "tradebot_get_loss_analysis", "tradebot_create_review", "tradebot_list_awaiting_threads", "tradebot_post_thread_message", "tradebot_create_rule", "tradebot_create_setup", "tradebot_preview_rule", "tradebot_create_run"]
  ```

- `AGENTS.md`: chỉ dùng tool `tradebot_*`; luôn truyền `jobId`; không duyệt hay tắt setup; trả JSON đúng schema; làm theo playbook trong prompt.

Cấu hình kèm theo:

- `TRADEBOT_MCP_URL=http://trade-bot-mcrs:80/trade-bot-mcrs/mcp` trong `config.env`.
- Thêm `TRADEBOT_MCP_URL` và `TRADEBOT_MCP_TOKEN` vào `MCP_AGENT_CLI_ENVIRONMENT_NAMES`, `secret.example.env`, `.env.example`.
- Trong `secret.keys`, để `TRADEBOT_MCP_TOKEN` ở dạng comment: thiếu secret thì chỉ agent trade bot bị chặn, deploy vẫn chạy.

Phần này cần `McpConfigResolver` hiểu `bearer_token_env_var` (plan SDK, Task 5).

### 5.4 Schema kết quả (`trade-bot-mcrs`)

Cả năm schema được gửi cho model (`REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS`, `DRAFT_RULE`, `EXPLORE_IDEA`) thiếu `additionalProperties: false`. Chế độ structured output chặt của OpenAI đòi trường này ở mọi object và đòi mọi property nằm trong `required`. Nhiều khả năng model sẽ từ chối; mình chưa gửi thử tới model thật.

- Thêm `additionalProperties: false` vào mọi object, kể cả phần tử `skipped` của `REPLY_THREADS`.
- `EXPLORE_IDEA.bestRunId`: đưa vào `required`, kiểu `["string", "null"]`.
- Tăng `version` của năm playbook lên `2`. Seeder chỉ chèn khi chưa có cặp code và version, nên sửa file mà giữ version `1` thì database không đổi.
- `AiPlaybookSeeder` đang bắt `version == 1`: đổi thành `version >= 1`. Job mới tự lấy bản `ACTIVE` cao nhất; bản `1` giữ nguyên cho job cũ.
- `CHAT_SESSION` không đổi.

## 6. Secret

1. `trade-bot-mcrs-secret` đã có `TRADEBOT_MCP_CLIENT_SECRET` (kiểm ngày 2026-12-25, chỉ kiểm có hay không). Giữ nguyên giá trị; bỏ comment khoá này trong `secret.keys`.
2. `ai-agent-sdk-service-secret` đã có `TRADEBOT_MCP_TOKEN` cùng giá trị (ghi ngày 2026-12-25). Pod nhận khoá ở lần khởi động sau.

Đã thử: khoá này gọi `initialize` vào `/mcp` của trade bot trả 200; pod SDK service tới được trade bot (401 khi không kèm khoá).

Quyền trên Keycloak đã đủ (kiểm ngày 2026-12-25, realm `develop_tool_realm`): service account của `trade-bot-mcrs`, `ai-agent-mcrs`, `trade-bot-ai` có các role cần thiết. Mình chưa kiểm audience mapper trên realm thật.

## 7. Ràng buộc và giới hạn đã biết

- Nhánh `feature/yyyymmdd_<tên>` ở từng repo; không code trên `main`. `trade-bot-mcrs` yêu cầu hỏi trước khi tạo nhánh.
- Job trade bot dùng chung hàng đợi với translate (mặc định 2 task cùng lúc). Thời gian chờ vẫn tính vào hạn của job (10–30 phút).
- K8s đặt `TRADEBOT_MCP_REQUIRE_JOB_ID=false`: agent quên truyền `jobId` thì lời gọi đó không bị tính hạn mức.
- `docs/mcp.md` yêu cầu secret tĩnh đi qua HTTPS. URL ở mục 5.3 là HTTP trong cluster. **Mình tự chọn, cần bạn xác nhận**; phương án khác là dùng URL HTTPS qua gateway.
- Spec ngày 2026-12-04 (`tradebot/ai-agent-sdk-service.md` §1.3) hết hiệu lực ở hai điểm: URL `tradebot-mcp` và header chứa `${TRADEBOT_MCP_TOKEN}`.

## 8. Kiểm thử

| Chặng | Kiểm | Kết quả mong đợi |
|---|---|---|
| Unit SDK | request không có `workingDirectory` | chạy trong `<workspaceRoot>/<agentCode>` |
| Unit SDK | template `tradebot-analyst` | không chứa token; resolve được URL và header từ env |
| Unit trade bot | seeder với playbook version 2 | chèn bản 2, giữ bản 1 |
| Unit trade bot | schema năm playbook | mọi object có `additionalProperties: false` và đủ `required` |
| Thật | health của `tradebot-analyst` | MCP `UP`, không thiếu tool |
| Thật | `REVIEW_RUN` | `COMPLETED`, có review |
| Thật | bấm dừng một job đang chạy | task bên SDK bị huỷ |
| Thật | một chương dịch, có bước resume | hoàn tất |

Chưa thử: kết nối trade bot → `ai-agent-mcrs` → SDK service và chiều callback, schema với model thật. Lần chạy thật đầu tiên có thể lộ thêm lỗi.

## 9. Để người làm quyết

Tên test, nội dung câu chữ của `AGENTS.md`, cách chia commit.
