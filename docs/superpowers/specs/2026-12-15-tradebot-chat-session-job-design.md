# Tradebot: job "phiên chat" cho luồng backtest qua MCP

- Ngày: 2026-12-15
- Trạng thái: **chờ duyệt**
- Phạm vi: `trade-bot-mcrs` (`aijob`, `mcp`). Không đổi FE ngoài nhãn loại job mới.
- Liên quan: [aijob.md](tradebot/trade-bot-mcrs/aijob.md), [ADR-001](tradebot/decisions/ADR-001-ai-agent-integration.md)

## 1. Vì sao

Hiện có một luồng backtest: người bấm nút trên giao diện, tradebot tạo AI job `QUEUED`, `AiJobRunner` giao cho `ai-agent-mcrs` / SDK chạy agent. Chủ dự án muốn thêm luồng thứ hai: chat với Claude, Claude gọi `tradebot-mcp` chạy backtest trực tiếp, không qua agent SDK.

BE chỉ cho AI tạo run khi có `jobId` đang `RUNNING` (`AiBacktestRunService.requireJobId`). Mọi lời gọi từ chat mang role `TRADE_BOT_AI` nên cũng bị bắt buộc có job. Chủ dự án quyết: việc chạy từ chat vẫn là **việc của AI**, phải có hạn mức và vết truy ngược như job.

## 2. Mục tiêu và không phải mục tiêu

Mục tiêu:
- Claude trong chat mở một "phiên" có hạn mức rồi dùng `jobId` đó cho các tool backtest.
- Dùng lại guard, bộ đếm, call log, `resultLinks`, job quá giờ của AI job; luồng giao diện không đổi hành vi.

Không phải mục tiêu / điều phải tránh:
- Không gọi `ai-agent-mcrs` / SDK khi mở phiên.
- Không để AI tự nâng hạn mức hay mở nhiều phiên cùng lúc.
- Không mở API này cho người dùng thường: phiên chỉ do role `TRADE_BOT_AI` mở.

## 3. Các cách đã cân nhắc (chủ dự án chọn A)

| | Cách | Đánh đổi |
|---|---|---|
| **A** | Loại job mới `CHAT_SESSION`, tạo thẳng `RUNNING`, playbook riêng | Thêm một loại job và một playbook; không đụng đường chạy agent |
| B | Cờ "không dispatch" trên `EXPLORE_IDEA` | Ít code nhưng một loại job có hai nghĩa, prompt thành thừa |
| C | MCP tự mở phiên ngầm khi thiếu `jobId` | Trạng thái ẩn, không đặt được ngân sách |

## 4. Thiết kế (cách A)

**Loại job.** `AiJobType.CHAT_SESSION`. Target: `{ "kind": "SESSION", "budget": <1..200> }`. Khoá đích `targetKey = "SESSION"` nên unique index hiện có ("mỗi đích một job đang chạy") đảm bảo chỉ một phiên đang chạy. Mở lần hai trả `AI_JOB_ALREADY_RUNNING` kèm `jobId` phiên cũ, giống REST.

**Playbook `CHAT_SESSION` v1.** `allowedEndpoints` bằng của `EXPLORE_IDEA` (đọc catalog, instrument, rule, setup, run, report; ghi experiment, note, run, report, rule, setup, validate; huỷ run). `defaultLimits`: 300 lời gọi, 30 phút; `backtests` lấy từ `target.budget` (đã có cho `EXPLORE_IDEA`). `prompt` rỗng, `outputSchema` rỗng vì không có agent.

**Tạo phiên.** `AiJobCommandService.createSession(...)` (lớp `application`): kiểm tra role `TRADE_BOT_AI`, dùng `AiJobTargetPolicy` kiểm `budget`, dựng job với `status = RUNNING`, `startedAt = now`, `deadlineAt = now + timeoutMinutes`, rồi lưu. Không đi qua đường `QUEUED` nên `AiJobRunner.dispatchNext` (chỉ nhặt `QUEUED`) bỏ qua. `AiJobTimeoutRunner` đóng phiên quá hạn như job thường.

**Tool MCP.** `tradebot_start_ai_session` (`budget`, `note`) ở `modules/mcp/api/aijob/`, quyền `Permissions.AI`, trả `{ jobId, limits, deadlineAt }` hoặc `jobId` phiên đang chạy khi trùng. Tool không có endpoint REST tương ứng; `McpToolContractTest` phải được sửa có chủ ý: bỏ `/v1/ai-jobs` khỏi danh sách cấm cho riêng tool này, tăng số tool lên 43, và nới quy tắc "mỗi tool có endpoint REST cùng biểu thức quyền" cho tool này (hoặc thêm `POST /v1/ai-jobs/sessions` quyền `AI` để giữ quy tắc, **ưu tiên cách này**).

**Dừng và theo dõi.** Phiên hiện trong màn AI job với nhãn "Phiên chat"; nút Dừng (`OPERATE`) dùng lại `AiJobStopCommandService`. Vì không có `agentTaskId`, bước huỷ task phải bỏ qua khi `agentTaskId` rỗng.

**Callback và kết quả.** Không có callback. Phiên kết thúc bằng Dừng, hết giờ hoặc hết hạn mức; trạng thái cuối `STOPPED` / `TIMED_OUT`. `resultLinks` ghi các run, experiment, rule, setup đã tạo như job thường.

## 5. Ràng buộc và điểm cần giữ

- Guard và đếm hạn mức giữ nguyên: mọi lời gọi tool của AI kèm `jobId` phiên vẫn qua `McpAiJobGuard`.
- Phiên không tạo được phiên khác: `POST /v1/ai-jobs/sessions` không có trong `allowedEndpoints` của chính playbook.
- Setup tạo trong phiên vẫn `DRAFT`, chỉ người duyệt (ADR-001); phiên không đổi điều đó.
- Chuẩn code: `domain` thuần (loại job, policy), `application` (service), `api` (tool, controller), test đơn vị cho từng lớp, `mvn test` 100%.

## 6. Việc để người xây quyết

- Tên endpoint REST của phiên và cách đặt `targetKey` nếu sau này cho phép nhiều phiên.
- Cách `AiJobStopCommandService` và nhãn FE xử lý job không có `agentTaskId`.
- Tên nhãn tiếng Việt / Anh cho loại job mới ở FE (`vi`/`en`).
