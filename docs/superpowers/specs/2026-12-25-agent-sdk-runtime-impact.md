# Đánh giá ảnh hưởng: chuyển runtime agent sang SDK chính thức

- Ngày: 2026-12-25
- Phạm vi: `trade-bot-mcrs` và `novel-translate-service` ("translate service")
- Thay đổi được đánh giá: [spec](2026-12-25-agent-sdk-runtime-design.md) và [plan](../plans/2026-12-25-agent-sdk-runtime.md) (chưa code)
- Lưu ý: tài liệu chứa chi tiết nội bộ của service private, trong khi repo này đang public.

## Kết luận

| Service | Gọi `ai-agent-sdk-service` | Sửa code | Ảnh hưởng của migration |
|---|---|---|---|
| `novel-translate-service` | Trực tiếp, đang chạy thật | Không | **Có.** Hợp đồng giữ nguyên, rủi ro nằm ở cấu hình MCP và lúc deploy |
| `trade-bot-mcrs` | Gián tiếp qua `ai-agent-mcrs` | Không | **Không.** Nhưng luồng này đang đứt từ trước (mục 2.3) |

## Cơ sở đánh giá

- Code: `ai-agent-sdk-service` `acbd323`, `ai-agent-mcrs` `a49e647`, `trade-bot-mcrs` `78d57f9`, `novel-translate-service` `8b9e092`.
- Cluster: chỉ đọc ConfigMap, Service, danh sách pod của namespace `dev-tool-application`.
- Log: Elasticsearch. SDK service từ 22/12, trade bot từ 21/12, translate từ 22/12.
- Thử: `codex` 0.180.0 thật với model giả.

## 1. novel-translate-service

### 1.1 Cách đang dùng

- Gọi `POST /v1/internal/ai/tasks/runs` và `.../{id}/cancel`, agent `novel-translation-agent`, provider `codex`.
- Nhận kết quả qua callback. Một số bước resume `threadId` của bước dịch.
- Agent gọi ngược MCP `NovelTranslateMcp` (HTTP) do chính translate service phục vụ.
- Log từ 22/12 có 272 request tới nhóm `/v1/internal/ai/tasks/runs`.

### 1.2 Hợp đồng giữ nguyên

| Phần | Trường | Sau migration |
|---|---|---|
| Request | `agentCode`, `provider`, `model`, `prompt`, `outputSchema`, `callbackUrl`, `workingDirectory`, `threadId`, `callbackAuthSecretCode` | Không đổi |
| Response | `data.agentTaskId` | Không đổi |
| Callback | `taskId`, `status`, `threadId`, `result`, `errorMessage` | Cùng tên, cùng ý nghĩa |

`finalText` và `usage` chỉ thêm vào kết quả task của SDK service, không thêm vào callback.

### 1.3 Ảnh hưởng và rủi ro

| # | Mức | Nội dung | Cách xử lý |
|---|---|---|---|
| T1 | **Cao nếu làm sai** | Token MCP chuyển sang `bearer_token_env_var` (Task 5). Nếu `config.toml` đổi mà `McpConfigResolver` không đọc trường mới, preflight nhận 401, `NovelTranslateMcp` là `required` nên **mọi task dịch bị chặn** (`BLOCKED_MCP`) | Hai thay đổi đi cùng một commit. Test resolver đã có trong plan. Sau deploy chạy thử một chương |
| T2 | **Cao lúc deploy** | SDK service chạy một replica. Khi restart, nó chờ task 25 giây rồi đánh `FAILED` trong DB, **không gửi callback**. Translate giữ job `RUNNING` đến khi hết hạn (mặc định 30 phút) mới chuyển `TIMEOUT`, pipeline không tự chạy lại. Đây là hành vi có sẵn | Deploy khi không có pipeline đang chạy |
| T3 | Trung bình | `errorMessage` phải giữ nội dung cũ. Các callback lỗi gần nhất mang `TASK_ERROR`, `OUTPUT_SCHEMA_INVALID` và `Error running remote compact task: …` | Thêm test ghim ba giá trị này (mục 3) |
| T4 | Chưa rõ | Thread mới sẽ gửi `originator: codex_sdk_ts` thay vì `codex_exec` tới router model. Chưa kiểm router có phân biệt không | Chạy một job thật trên dev trước khi mở rộng |
| T5 | Thấp | Huỷ hoặc timeout chỉ còn SIGTERM. Nếu `codex` không chịu thoát, tiến trình có thể còn lại; slot được trả sau thêm 5 giây | Chấp nhận, đã ghi trong plan |

### 1.4 Đã kiểm, không bị ảnh hưởng

- **Resume thread:** thread tạo bằng lệnh CLI hiện tại resume được bằng SDK và giữ nguyên lịch sử.
- **Mất session:** agent home là `emptyDir` nên mọi lần redeploy đều mất session. Cơ chế "mở thread mới rồi chạy lại" vẫn cần, và thông báo của `codex` thật qua SDK khớp danh sách chuỗi đang dò.
- **MCP server của translate:** nằm ở repo riêng, không đổi.
- **Nâng MCP SDK:** `NovelTranslateMcp` là HTTP, phần kiểm tra HTTP dùng `fetch`, không dùng MCP SDK.
- **Audio:** `modules/audio` không import phần runtime hay MCP SDK. Job audio vẫn bị ngắt khi pod restart; mình chưa kiểm cơ chế phục hồi của nó.
- **Rollback:** template nằm trong image và được chép đè lúc khởi động, nên quay lại image cũ là quay lại cấu hình cũ.

### 1.5 Điểm được lợi

Hiện câu trả lời cuối được lấy từ stdout đã cắt ở 1 MB, nên chương có nhiều event có thể mất kết quả. Sau migration câu trả lời lấy trực tiếp từ event. Mình chưa thấy bằng chứng translate đã gặp lỗi này.

## 2. trade-bot-mcrs

### 2.1 Luồng theo thiết kế

```
trade-bot-mcrs ──> ai-agent-mcrs ──> ai-agent-sdk-service ──> agent
      ^                  │                                      │
      └──── callback ────┘                                      │
      └──────────────────── MCP /trade-bot-mcrs/mcp ────────────┘
```

### 2.2 Ảnh hưởng của migration

Không có. `trade-bot-mcrs` không gọi SDK service. `ai-agent-mcrs` chỉ đọc `status`, `error`, `execution.structuredOutput` và `execution.errorCode`, cả bốn giữ nguyên. Callback về trade bot do `ai-agent-mcrs` tự dựng.

### 2.3 Luồng này đang đứt từ trước

| # | Chỗ đứt | Bằng chứng | Độ chắc |
|---|---|---|---|
| B1 | trade bot → `ai-agent-mcrs` gọi cổng 8080 | ConfigMap `trade-bot-mcrs-config`; Service `ai-agent-mcrs` chỉ mở 31001 và 8081 | Theo cấu hình, chưa thử kết nối |
| B2 | `ai-agent-mcrs` → SDK trỏ tới Service `ai-agent-sdk` (cổng 31030, path `/ai-agent-sdk`) | ConfigMap `ai-agent-mcrs-config`; không có pod nào khớp selector. Service đang chạy là `ai-agent-sdk-service:8080` | Cao |
| B3 | `ai-agent-mcrs` không gửi `workingDirectory` | SDK service trả 400 khi thiếu trường này (`validateTaskWorkingDirectory`) | Theo code, chắc chắn |
| B4 | Không có template cho agent `tradebot-analyst` | `agent-home/agents` chỉ có facebook, novel-translation, playwright | Agent có thể được khai trong MongoDB; mình chưa kiểm |
| B5 | `ai-agent-mcrs` → callback trade bot mặc định cổng 8080 | `application.yml`; Service `trade-bot-mcrs` chỉ mở 80 và 8081 | Theo cấu hình; chưa thấy biến ghi đè |

Log khớp với các điểm trên: không có lần dispatch AI job nào, và SDK service không nhận request nào ở `/v1/ai/tasks/runs` (đường `ai-agent-mcrs` dùng).

AI của trade bot vẫn được dùng theo đường khác: client AI bên ngoài gọi thẳng MCP và tạo job `CHAT_SESSION` (job mới nhất thấy trong log là ngày 19/12). Đường này không qua SDK service nên không bị ảnh hưởng.

### 2.4 Khi nối lại luồng sau migration

- Cấu hình MCP trong [spec tradebot](tradebot/ai-agent-sdk-service.md) §1.3 dùng header chứa `${TRADEBOT_MCP_TOKEN}`. Runtime mới sẽ từ chối (`BLOCKED_CONFIG`). Phải dùng:
  ```toml
  [mcp_servers.tradebot]
  url = "http://trade-bot-mcrs/trade-bot-mcrs/mcp"
  bearer_token_env_var = "TRADEBOT_MCP_TOKEN"
  ```
- Thêm `TRADEBOT_MCP_TOKEN` vào danh sách biến được truyền cho agent và vào secret. Hiện biến này chưa có, nên cấu hình theo spec cũ cũng không chạy được với runtime hiện tại.
- Spec đó còn trỏ tới service `tradebot-mcp` riêng, trong khi trade bot giờ phục vụ MCP ngay trong service.

### 2.5 Quan sát ngoài phạm vi

Từ 21/12, `/trade-bot-mcrs/mcp` có 511 trên 524 request trả 401. Không liên quan migration; mình chưa điều tra ai gọi.

## 3. Đề xuất bổ sung plan

1. Task 6: thêm test callback cho ba `errorMessage` ở T3.
2. Task 7: deploy khi translate không có pipeline chạy; sau deploy chạy thử một chương qua đủ các bước, gồm một bước có resume.
3. Không sửa trade bot trong đợt này. Mở việc riêng cho B1–B5.

## 4. Chưa kiểm chứng

- Chưa chạy runtime mới (chưa có code), nên T1, T3 mới là đánh giá trên thiết kế.
- Chưa so image đang chạy với các commit đã đọc.
- Chưa đọc MongoDB (danh mục agent, job đang treo).
- Chưa thử kết nối mạng giữa các pod.
