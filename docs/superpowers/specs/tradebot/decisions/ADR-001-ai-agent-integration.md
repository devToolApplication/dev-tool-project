# ADR-001: AI chạy qua nút trên giao diện, agent của `ai-agent-mcrs` tự gọi API tradebot

- Ngày: 2026-12-03
- Trạng thái: **Đã chốt**
- Thay thế: §13.3 (AI duyệt setup) và phần xác thực AI ở §13, §14 của thiết kế tradebot cũ (nay là [aijob.md](../trade-bot-mcrs/aijob.md), [security.md](../trade-bot-mcrs/security.md)).
- **Sửa đổi 2026-12-04** (các điểm 2, 3, 4, 6, 8 và thêm điểm 10, xem mục cuối): API nội bộ thay API admin; agent gọi tradebot qua MCP server `tradebot-mcp`; hai client Keycloak tách cho AI; API huỷ task; callback do `ai-agent-sdk-service` gửi; quyền gọi job theo loại; tradebot dùng `/v1/internal/**`.

## Bối cảnh

Thiết kế ban đầu giả định chủ dự án chat thủ công với AI, AI dùng API key scope `ai` để gọi tradebot. Hệ thống đã có `ai-agent-mcrs` (Java 21 / Spring Boot 3.5) với API chạy task cho agent, và chủ dự án muốn bấm nút trên giao diện thay vì chat.

`ai-agent-mcrs` đã có:
- `POST /v1/admin/sdk/tasks/runs` nhận `CodexSdkTaskRunRequest` gồm `agentCode`, `provider` (codex/claude), `prompt`, `threadId`, `workingDirectory`, `model`, `reasoningEffort`, `outputSchema`, `requestContext`, `callbackUrl`, `callbackAuthSecretCode`.
- Service account, với key quản lý qua cấu hình trong DB (module account/secret).

## Quyết định

1. **Giao diện gọi tradebot, không gọi thẳng `ai-agent-mcrs`.** Nút trên UI gọi `POST /v1/ai-jobs { type, target }` của tradebot.
2. **Tradebot tạo job rồi giao cho agent.** Tradebot tạo bản ghi trong `ai_jobs` rồi gọi `POST /v1/admin/sdk/tasks/runs` với:
   - `agentCode: tradebot-analyst` và prompt dựng từ playbook có phiên bản của loại job;
   - `requestContext.jobId`;
   - `outputSchema` cho kết quả tóm tắt;
   - `callbackUrl` trỏ về tradebot.
3. **Agent tự gọi API tradebot** (không phải tradebot gom dữ liệu rồi đưa cho AI). Agent xác thực bằng **service account sẵn có của `ai-agent-mcrs`**, key lấy từ cấu hình DB; không cấp token riêng cho từng job.
4. **Quyền:** service account có role Keycloak `TRADE_BOT_AI`. Role này chỉ mở các API dành cho AI (đọc, catalog, tạo rule/setup nháp, experiment, run, review, thread, note) và **không có quyền duyệt setup**.
5. **Ràng buộc theo job:** mọi lời gọi của agent gửi header `X-AI-Job-Id`. Tradebot từ chối khi:
   - job không ở trạng thái đang chạy;
   - endpoint hoặc target nằm ngoài phạm vi của loại job;
   - đã hết giới hạn.
6. **Giới hạn cứng mỗi job:**
   - số lần gọi API;
   - số backtest (trừ vào ngân sách của experiment);
   - thời gian chạy theo loại job (10–30 phút, bảng ở §13.8);
   - mỗi target chỉ một job chạy cùng lúc;
   - có nút Dừng, huỷ cả task bên `ai-agent-mcrs` lẫn các backtest đang chờ.
7. **Nhật ký:** ghi mọi lời gọi theo `X-AI-Job-Id`. Màn hình "Xem agent đã làm gì" đọc nhật ký này.
8. **Kết thúc job:** agent trả JSON theo `outputSchema`. Callback đóng job, và trạng thái đẩy lên UI qua STOMP.
9. **Duyệt setup chỉ do người bấm** (quyền TRADE_BOT_ADMIN). Các rào chắn ở §13.3 vẫn áp dụng cho lần duyệt của người.

## Loại job và nút tương ứng

| Loại job | Nút trên UI | Màn hình | Agent được làm |
|---|---|---|---|
| `REVIEW_RUN` | `AI review` / `Review lại` | Báo cáo lần chạy | Đọc run, lệnh, phân tích lệnh thua; ghi review có bằng chứng |
| `REPLY_THREADS` | `Gửi cho AI`, `AI trả lời các luồng chờ` | Báo cáo lần chạy, Hộp thảo luận | Đọc luồng chờ AI và ghi chú; trả lời; đề xuất ghi chú |
| `EXPLORE_IDEA` | `Tạo phiên từ ý tưởng` | Phiên thử nghiệm | Tạo experiment, rule/setup nháp, xem trước, chạy backtest trong ngân sách |
| `DRAFT_RULE` | `AI soạn từ mô tả` | Thư viện rule, trình sửa setup | Tạo rule/setup nháp, validate, xem trước; không chạy backtest |
| `COMPARE_RUNS` | `AI so sánh` | So sánh lần chạy | Đọc hai run, ghi nhận xét so sánh |

## Luồng

```
UI ──POST /v1/ai-jobs──► tradebot ──POST /v1/admin/sdk/tasks/runs──► ai-agent-mcrs
                           ▲   │                                          │
                           │   └── STOMP: trạng thái job ──► UI           │ agent tradebot-analyst
                           │                                              │ (service account, role TRADE_BOT_AI,
                           ├──── REST API tradebot + X-AI-Job-Id ◄────────┘  header X-AI-Job-Id)
                           └──── callbackUrl (kết quả theo outputSchema) ◄─ ai-agent-mcrs
```

## Hệ quả

- Backend: §7.11–7.13 (`ai_jobs`, `ai_job_logs`, `ai_playbooks`), §13.8 (luồng, `AiJobGuardFilter`, giới hạn, dừng, callback), §14 (quyền).
- Giao diện: REQ-060 đến REQ-065, API-013 đến API-017, SEC-002 trong spec giao diện; mockup có các nút AI và màn hình `AiJobLog`.
- Tradebot cần cấu hình client Keycloak riêng để gọi `ai-agent-mcrs` (xem [ADR-002](ADR-002-service-auth-corelib.md)).
- Ràng buộc của `ai-agent-mcrs` vẫn giữ: không lộ API nội bộ của execute service ra FE; streaming dùng WebClient, không dùng FeignClient; dữ liệu request truy cập qua `requestFilter.get()`.

## Sửa đổi 2026-12-04

Thay các điểm tương ứng ở trên; phần không nhắc tới giữ nguyên.

- **Điểm 2:** tradebot gọi `POST /v1/internal/sdk/tasks/runs` (API nội bộ mới của `ai-agent-mcrs`, role `AI_AGENT_SERVICE` cho client `trade-bot-mcrs`) qua `core-client` 1.0.0, không gọi API `/v1/admin/**`. Nút Dừng gọi `POST /v1/internal/sdk/tasks/runs/{taskId}/cancel`. Xem [ai-agent-mcrs.md](../ai-agent-mcrs.md).
- **Điểm 3–4:** hai client tách biệt.
  - `trade-bot-ai` (role `TRADE_BOT_AI`): agent gọi API tradebot qua tool của MCP server `tradebot-mcp` (`services/mcp-platform/tradebotmcp`). Chỉ MCP server giữ secret của client này; mỗi tool nhận `jobId` và gắn thành `X-AI-Job-Id`. Xem [tradebot-mcp.md](../tradebot-mcp.md).
  - `ai-agent-mcrs` (role `TRADE_BOT_SERVICE`): chỉ dùng cho callback.
  - Token `trade-bot-ai` không có `TRADE_BOT_SERVICE` và không gọi được `/v1/internal/**`.
- **Điểm 6 (nút Dừng):** `ai-agent-mcrs` gọi API huỷ mới `POST /v1/internal/ai/tasks/runs/{taskId}/cancel` của `ai-agent-sdk-service`; task bị huỷ vẫn gửi callback với trạng thái `CANCELLED`.
- **Đường dẫn nội bộ:** tradebot dùng `/v1/internal/**` theo rule Keycloak, như mọi service khác.
- **Điểm 8:** callback `POST /v1/internal/ai-jobs/{id}/callback` do `ai-agent-sdk-service` gửi, lấy token bằng client credentials trong secret `callbackAuthSecretCode` (client `ai-agent-mcrs`). Không có chữ ký riêng.
- **Điểm 9:** quyền duyệt setup là `TRADE_BOT_ADMIN` (giao diện: `TRADE_BOT_CONFIG_WRITE`).
- **Điểm 10 (mới): quyền tạo job theo loại.** `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` cần `TRADE_BOT_OPERATOR` (giao diện: `TRADE_BOT_RUNTIME_OPERATE`). `DRAFT_RULE`, `EXPLORE_IDEA` tạo rule/setup nháp nên cần `TRADE_BOT_ADMIN` (giao diện: `TRADE_BOT_CONFIG_WRITE`), giống người tạo nháp bằng tay.
- **Hệ quả cho ADR-002:** việc cấu hình client Keycloak để gọi `ai-agent-mcrs` làm bằng `core-client` 1.0.0, không qua corelib `0.0.45`.
