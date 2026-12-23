# Tradebot – Tích hợp AI: API cho AI và AI job (aijob)

- Ngày: 2026-12-03 (phần của spec service [README.md](README.md))
- Trạng thái: **chờ duyệt**
- Phạm vi: Collection `ai_jobs`, `ai_job_logs`, `ai_playbooks`; API cho agent `tradebot-analyst`; luồng AI job; `AiJobGuardFilter`.
- Phụ thuộc: `ai-agent-mcrs` (gọi agent); API của `rule`, `setup`, `backtest`, `signal`, `analysis` qua role `TRADE_BOT_AI`.
- Quy ước: **[Đã chốt]** chủ dự án đã quyết; **[Đề xuất]** người thiết kế tự quyết.
- Số mục giữ nguyên để tham chiếu `§` không đổi.

---

### 7.11 `ai_jobs`
Mỗi document là một lần bấm nút gọi AI.
```json
{ "_id": "aij_91", "type": "REVIEW_RUN",
  "target": { "runId": "run_8f2" }, "targetKey": "RUN:run_8f2",
  "note": "tập trung vào lệnh thua năm 2024",
  "status": "RUNNING",
  "playbook": { "code": "REVIEW_RUN", "version": 3 },
  "limits": { "apiCalls": 60, "backtests": 0, "timeoutMinutes": 30 },
  "usage": { "apiCalls": 12, "backtests": 0 },
  "agentTaskId": "task_…", "lastStep": "GET /v1/runs/run_8f2/loss-analysis",
  "result": { }, "resultLinks": [ { "kind": "REVIEW", "ref": "rev_3" } ],
  "errorCode": null, "errorMessage": null,
  "createdBy": { "id": "…", "name": "lamld" },
  "createdAt": "…", "startedAt": "…", "finishedAt": null, "deadlineAt": "…" }
```
- `status`: `QUEUED` → `RUNNING` → `SUCCEEDED` / `FAILED` / `STOPPED` / `TIMED_OUT`.
- Index unique một phần trên `targetKey` với điều kiện `status ∈ {QUEUED, RUNNING}`: mỗi target chỉ một job đang chạy.
- Index `{ status: 1, deadlineAt: 1 }` cho job quét quá giờ.

### 7.12 `ai_job_logs`
Mỗi lời gọi API của agent một document: `{ jobId, seq, at, method, path, query, status, elapsedMs, summary, createdRefs[], rejected?: { code, reason } }`. Không lưu nguyên body request. Giữ 180 ngày **[Đề xuất]**.

### 7.13 `ai_playbooks`
Prompt cho từng loại job, có phiên bản bất biến: `{ code (= loại job), version, status: ACTIVE|DRAFT, prompt, defaultLimits, outputSchema, allowedEndpoints[], createdAt }`. Job ghi lại playbook@phiên bản đã dùng.

## 13. API cho AI (role `TRADE_BOT_AI`)

Tất cả nằm dưới `/trade-bot-mcrs/v1`, xác thực bằng `Authorization: Bearer <JWT Keycloak>` (mục 14). Tài liệu OpenAPI tại `/trade-bot-mcrs/v3/api-docs` và Swagger UI. Lỗi theo envelope của core 1.0.0 (xem 8.5). Phân trang theo quy ước core 1.0.0 (`page` bắt đầu từ 0).

### 13.1 Catalog (để AI biết hệ thống có những gì)
- `GET /catalog/rule-types`: danh sách evaluator, khái niệm, JSON Schema params (có khoảng hợp lệ và bước gợi ý), facts.
- `GET /catalog/concepts`: các khái niệm và evaluator, rule đang `ACTIVE` thuộc mỗi khái niệm. AI dùng endpoint này để ánh xạ "kháng cự" sang `resistance`.
- `GET /catalog/exit-types`: các loại SL/TP/thoát lệnh kèm tham số.
- `GET /catalog/criteria-defaults`: ngưỡng ổn định mặc định và cấu hình walk-forward mặc định.
- `GET /instruments?assetClass=&active=&tag=`

### 13.2 Rule và setup
- `GET /rules?concept=&status=&q=` và `GET /rules/{code}/versions/{v}`
- `POST /rules`: tạo rule nháp. Phiên bản tăng tự động. `status = DRAFT`.
- `POST /rules/validate`: chỉ kiểm tra, không lưu.
- `POST /rules/{code}/versions/{v}/activate`: đưa rule vào thư viện dùng chung. Chỉ cần role `TRADE_BOT_AI`, vì rule không tự phát tín hiệu.
- `GET /setups?status=` và `GET /setups/{code}/versions/{v}`
- `POST /setups`: tạo setup nháp. `POST /setups/validate`: chỉ kiểm tra.
- `GET /setups/{code}/live-vs-backtest`: so sánh kết quả của các tín hiệu thật (outcome) với kết quả ngoài mẫu của lần chạy đã dùng để duyệt.

### 13.3 Duyệt và tắt setup **[Đã chốt ADR-001: chỉ người duyệt, AI không có quyền]**

AI không duyệt và không tắt setup. Nút duyệt của người dùng `TRADE_BOT_ADMIN` áp các rào chắn dưới đây; AI chỉ đề xuất qua review và ghi chú.
`POST /setups/{code}/versions/{v}/approve` với body `{ "runId": "run_...", "reason": "Chủ dự án yêu cầu duyệt sau khi xem báo cáo" }`

Server từ chối nếu vi phạm bất kỳ điều kiện nào sau:
- `reason` trống.
- Run không phải `WALK_FORWARD` hoặc chưa `DONE`.
- Run không thuộc đúng `code@version` này.
- `verdict.pass = false`.
- Run không phủ toàn bộ `universe` của setup.
- Run cũ hơn 30 ngày. **[Đề xuất]**

Khi duyệt thành công, server **tạo phiên bản setup mới** với `liveParams` đã điền vào (overrides), đặt `status = APPROVED`, chuyển phiên bản `APPROVED` cũ (nếu có) sang `DISABLED`, và ghi `audit_log`.

**Vòng đời phiên bản [r2]:**
- Ví dụ duyệt `SELL_RES_REJECT@4` bằng `run_X` thì sinh ra `@5` (APPROVED) với `origin.fromVersion = 4` và `approval.runId = run_X`. Run `run_X` vẫn thuộc `@4`.
- `GET /setups/{code}/live-vs-backtest` lấy các signal của phiên bản đang/đã APPROVED và so với kết quả ngoài mẫu của `approval.runId`.
- Phiên bản đã tạo là **bất biến**. Muốn thử tiếp thì tạo phiên bản nháp mới (`@6`); việc này không ảnh hưởng `@5` đang chạy thật cho tới khi `@6` được duyệt.

`POST /setups/{code}/disable` với body `{ reason }`.

`TRADE_BOT_ADMIN` có `POST .../approve?force=true` để bỏ qua rào chắn. Lần duyệt kiểu này vẫn ghi `audit_log`.

### 13.4 Experiment và backtest
- `POST /experiments` với body `{ title, intent, criteria?, walkForward?, search?, budget? }`
- `GET /experiments/{id}` và `POST /experiments/{id}/notes`
- `GET /experiments` và `GET /experiments/{id}` trả thêm `runsSummary: { pass, running, total }` (`running` gồm cả `QUEUED`). Riêng chi tiết trả thêm `draftSetups: [{ code, version }]`: các phiên bản còn `DRAFT` có `origin.experimentId` là phiên này. Phản hồi của thao tác ghi để hai trường này `null`.
- `POST /experiments/{id}/runs` với body `{ setup: {code, version}, mode, searchSpace?, universe?, period?, seed? }`, trả `202 { runId }`
- `GET /runs/{id}`: trạng thái, tiến độ, kết quả tóm tắt.
- `DELETE /runs/{id}`: huỷ job.
- `GET /experiments/{id}/leaderboard?verdict=PASS|FAIL&sort=calmar|cagr|maxDd|profitablePct&limit=`: bảng xếp hạng các lần chạy. Mỗi dòng kèm danh sách check không đạt, để AI biết **vì sao chưa tốt**.
- `GET /runs/{a}/compare/{b}`: so sánh chỉ số và tham số của hai lần chạy, cạnh nhau.

### 13.5 Lịch sử lệnh và phân tích lệnh thua
- `GET /runs/{id}/trades?instrument=&exitReason=&window=&year=&minR=&maxR=&page=&size=` (size tối đa 500)
- `GET /runs/{id}/loss-analysis?dims=exitReason,htfTrend,volRegime,slAtrBucket,hourUtc,dow,instrument,year,mfeBeforeLoss,barsHeldBucket`

  Với mỗi giá trị của mỗi chiều, trả về: số lệnh, tỷ lệ thắng, trung bình R, tổng R, phần trăm trong tổng số lệnh thua. Kèm danh sách **"phát hiện nổi bật"** do server tính: những nhóm có trung bình R thấp hơn trung bình chung từ 0.3R trở lên và có ít nhất 20 lệnh.

  Các chiều bối cảnh luôn được tính, **kể cả khi setup không dùng chúng**: `htfTrend` (giá so với EMA200 trên D1), `volRegime` (phân vị ATR(14)/giá trong 1 năm: LOW < 33%, MID, HIGH > 66%), `slAtr`, `mfeBeforeLoss` (lệnh thua mà trước đó từng đạt ≥ 0.5R hoặc ≥ 1R).

### 13.6 Báo cáo
- `POST /runs/{id}/report` và `POST /experiments/{id}/report`: tạo báo cáo, trả `{ reportId }`.
- `GET /reports/{id}.json` và `GET /reports/{id}.html`

  Bản HTML là một file tự chứa, biểu đồ vẽ bằng SVG ngay trên server, gồm: tóm tắt và kết luận đạt hay không, đường vốn và thụt vốn, bảng theo từng mã, bảng theo từng năm, bảng theo từng cửa sổ (tham số được chọn và kết quả đoạn kiểm tra), độ ổn định tham số, phân tích lệnh thua. Báo cáo của experiment liệt kê ý tưởng gốc, các phương án đã thử, bảng xếp hạng và ghi chú của AI.
- Báo cáo được lưu trong collection `reports` và giữ vĩnh viễn.

### 13.7 Tín hiệu
- `GET /signals?setup=&instrument=&status=&from=&to=`
- `GET /signals/{id}`

### 13.8 AI job: gọi AI bằng nút trên giao diện **[Đã chốt ADR-001]**
Giao diện không chat với AI. Mỗi nút tạo một AI job; tradebot giao job cho agent `tradebot-analyst` của `ai-agent-mcrs`, agent tự gọi các API ở §13.1–13.7.

**Luồng**
1. UI gọi `POST /v1/ai-jobs { type, target, note? }`. Quyền theo loại job **[Đã chốt 2026-12-04]**: `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` cần `TRADE_BOT_OPERATOR`; `DRAFT_RULE` và `EXPLORE_IDEA` cần `TRADE_BOT_ADMIN` vì agent sẽ tạo rule/setup nháp. Server kiểm tra target, kiểm tra không có job khác đang chạy cho cùng `targetKey` (nếu có thì `409 AI_JOB_ALREADY_RUNNING`), với `EXPLORE_IDEA` thì kiểm tra ngân sách experiment. Lưu job `QUEUED`, trả `202`.
2. Worker lấy job, đọc playbook `ACTIVE` của loại job, gọi `ai-agent-mcrs` `POST /v1/internal/sdk/tasks/runs` qua Feign của core-client (mode `SERVICE`, client `trade-bot-mcrs`, role `AI_AGENT_SERVICE` bên ai-agent-mcrs) với:
   - `agentCode: "tradebot-analyst"`;
   - `prompt`: playbook dựng với target, note, giới hạn, base URL tradebot;
   - `requestContext: { jobId, targetKey }`;
   - `outputSchema` của playbook;
   - `callbackUrl: <tradebot>/v1/internal/ai-jobs/{id}/callback`, `callbackAuthSecretCode` trỏ tới secret chứa client credentials (`tokenUrl`, `clientId`, `clientSecret`) của client `ai-agent-mcrs`.
   Lưu `agentTaskId`, chuyển `RUNNING`, đặt `deadlineAt`.
3. Agent gọi API tradebot qua tool của MCP server `tradebot-mcp` ([../tradebot-mcp.md](../tradebot-mcp.md)) **[Đã chốt 2026-12-04]**. MCP server lấy token client `trade-bot-ai` (role `TRADE_BOT_AI`; secret chỉ MCP server giữ) và gắn `X-AI-Job-Id` từ tham số `jobId` của tool. Prompt của playbook phải ghi `jobId`.
4. Khi task xong, `ai-agent-sdk-service` (nơi chạy task) gọi callback với `Authorization: Bearer` lấy bằng client credentials trong secret `callbackAuthSecretCode` (client `ai-agent-mcrs`, role `TRADE_BOT_SERVICE`). Đây là cơ chế callback sẵn có của `aiTaskCallbackService`. Tradebot kiểm tra `result` theo `outputSchema`, lưu, chuyển `SUCCEEDED` hoặc `FAILED`, phát STOMP.

**Bộ lọc `AiJobGuardFilter`** áp cho mọi request có role `TRADE_BOT_AI`:
- Thiếu `X-AI-Job-Id`, job không tồn tại hoặc không ở `RUNNING` → `403 AI_JOB_NOT_RUNNING`.
- Endpoint không nằm trong `allowedEndpoints` của playbook → `403 AI_JOB_FORBIDDEN_ENDPOINT`. Danh sách đen cứng, không playbook nào mở được: approve, disable, `force`, mọi API admin của instrument, `/v1/ai-jobs/**`.
- Target ngoài phạm vi job (ví dụ `REVIEW_RUN` của `run_8f2` mà ghi review cho run khác) → `403 AI_JOB_TARGET_MISMATCH`.
- `usage.apiCalls ≥ limits.apiCalls` → `429 AI_JOB_LIMIT_EXCEEDED`; tạo run backtest khi `usage.backtests ≥ limits.backtests` hoặc hết ngân sách experiment → `429`.
- Thứ tự kiểm tra: job → endpoint/target → quota. Chỉ lời gọi qua được hai bước đầu mới tăng `usage.apiCalls`, bằng thao tác atomic có điều kiện `usage.apiCalls < limits.apiCalls`. Lời gọi bị từ chối ở bước nào cũng không tăng `usage` **[Đã chốt 2026-12-06, AGT-Q2]**.
- Mọi lời gọi gắn được với một job (kể cả bị từ chối) ghi một dòng `ai_job_logs`; lời gọi bị từ chối có `rejected.code`. Lời gọi thiếu `X-AI-Job-Id` hoặc mang job không tồn tại không ghi `ai_job_logs`, chỉ ghi log ứng dụng mức WARN `AI_JOB_NOT_RUNNING` kèm `azp` và `path` **[Đã chốt 2026-12-06, AGT-Q1]**.

**Giới hạn mặc định** **[Đề xuất]**
| Loại | `apiCalls` | `backtests` | `timeoutMinutes` | Target |
|---|---|---|---|---|
| `REVIEW_RUN` | 60 | 0 | 15 | `{ runId }` |
| `REPLY_THREADS` | 80 | 0 | 15 | `{ threadIds[] }` hoặc `{ scope: ALL_AWAITING }` |
| `EXPLORE_IDEA` | 300 | theo `budget` (tối đa 200) | 30 (tính cả thời gian chờ backtest) | `{ idea, budget, universe?, timeframe? }` |
| `DRAFT_RULE` | 40 | 0 | 10 | `{ kind, description, baseRef? }` |
| `COMPARE_RUNS` | 60 | 0 | 15 | `{ runA, runB }` |
| `CHAT_SESSION` | 300 | theo `budget` (1..200) | 30 | `{ budget }`, `targetKey = "SESSION"` |

**Phiên chat `CHAT_SESSION`** **[Đã chốt 2026-12-15]**: luồng chạy backtest trực tiếp qua MCP trong chat. Job được tạo thẳng `RUNNING` (`startedAt = now`, `deadlineAt = now + timeoutMinutes`), **không gọi `ai-agent-mcrs`/SDK** (`AiJobRunner` chỉ nhặt `QUEUED` nên bỏ qua). Mỗi lần một phiên đang chạy: mở lần hai trả lại `jobId` cũ (`AI_JOB_ALREADY_RUNNING`). Chỉ role `TRADE_BOT_AI` mở được, qua `POST /v1/ai-jobs/sessions { budget, note? }`; tạo `CHAT_SESSION` qua `POST /v1/ai-jobs` bị từ chối `AI_JOB_TYPE_FORBIDDEN`. `allowedEndpoints` = của `EXPLORE_IDEA`; guard, bộ đếm, call log, dừng và quá giờ dùng lại nguyên. Endpoint mở phiên được miễn guard job (nó là bước tạo ra job id); mọi `/v1/ai-jobs/**` khác vẫn bị chặn với AI.

**Dừng và quá giờ**
- `POST /v1/ai-jobs/{id}/stop`: gọi huỷ task bên `ai-agent-mcrs` (`POST /v1/internal/sdk/tasks/runs/{taskId}/cancel`, xem spec ai-agent-mcrs), huỷ các run backtest `QUEUED` có `aiJobId` này, chuyển `STOPPED`. Lời gọi tới sau đó bị `AiJobGuardFilter` chặn ngay.
- Job định kỳ mỗi phút chuyển các job `RUNNING` quá `deadlineAt` sang `TIMED_OUT` và làm như dừng.
- Callback tới khi job đã `STOPPED`/`TIMED_OUT` thì chỉ lưu `result` để tham khảo, không đổi trạng thái.

**Endpoint**
- `POST /v1/ai-jobs/sessions` (`TRADE_BOT_AI`): mở phiên chat `CHAT_SESSION`, trả `202 { jobId, ... }` hoặc `409 AI_JOB_ALREADY_RUNNING` kèm `jobId` đang chạy.
- `POST /v1/ai-jobs`, `GET /v1/ai-jobs`, `GET /v1/ai-jobs/{id}`, `POST /v1/ai-jobs/{id}/stop`, `GET /v1/ai-jobs/{id}/log`: hợp đồng ở API-013 đến API-016 cuối file này.
- `POST /v1/internal/ai-jobs/{id}/callback`: chỉ nhận token client `ai-agent-mcrs` (role `TRADE_BOT_SERVICE`, kiểm `azp`); client khác trả `403 AI_JOB_CALLBACK_FORBIDDEN`. Không có chữ ký riêng. Không nằm trong `public-routes`.
- STOMP `/topic/ai-jobs` và `/topic/ai-jobs.{jobId}` (API-017).
- Run backtest và setup/rule nháp do agent tạo lưu `aiJobId` để truy ngược.

## Hợp đồng API của AI job (giao diện gọi)

Hợp đồng dưới đây chuyển từ spec giao diện (mã API giữ nguyên để giao diện tham chiếu). Đường dẫn tương đối với `/trade-bot-mcrs`. Response theo envelope của core 1.0.0. Quyền ghi theo role Keycloak (bảng role ↔ permission FE ở [security.md](security.md) §14).

### API-013 Tạo AI job
`POST /v1/ai-jobs` (`TRADE_BOT_OPERATOR`; `DRAFT_RULE` và `EXPLORE_IDEA` cần `TRADE_BOT_ADMIN`)
```json
{ "type": "REVIEW_RUN", "target": { "runId": "run_8f2" }, "note": "tập trung vào lệnh thua năm 2024" }
```
Trả `202`:
```json
{ "id": "aij_91", "type": "REVIEW_RUN", "target": { "runId": "run_8f2" }, "status": "QUEUED",
  "limits": { "apiCalls": 60, "backtests": 0, "timeoutMinutes": 15 },
  "usage": { "apiCalls": 0, "backtests": 0 }, "createdBy": "lamld", "createdAt": "..." }
```
Lỗi: `409 AI_JOB_ALREADY_RUNNING` (kèm `jobId` đang chạy), `422 AI_JOB_TARGET_INVALID` (ví dụ run chưa `DONE`), `422 EXPERIMENT_BUDGET_EXCEEDED`.

### API-014 Xem AI job
- `GET /v1/ai-jobs?type=&status=&targetRef=&from=&to=&page=&size=`
- `GET /v1/ai-jobs/{id}`: như API-013, thêm `startedAt`, `finishedAt`, `lastStep`, `result` (theo `outputSchema` của loại job), `resultLinks` (`[{ kind: REVIEW|THREAD|EXPERIMENT|RULE|SETUP|RUN|REPORT, ref }]`), `errorCode`, `errorMessage`, `playbook: { code, version }`.

### API-015 Dừng AI job
`POST /v1/ai-jobs/{id}/stop` (`TRADE_BOT_OPERATOR`). Server huỷ task bên `ai-agent-mcrs`, huỷ các backtest `QUEUED` do job tạo, chặn mọi lời gọi tiếp theo mang `X-AI-Job-Id` này, rồi chuyển job sang `STOPPED`. Gọi trên job đã kết thúc thì trả `409 AI_JOB_ALREADY_FINISHED`.

### API-016 Nhật ký AI job
`GET /v1/ai-jobs/{id}/log?page=&size=` trả theo thứ tự thời gian:
```json
{ "items": [ { "seq": 7, "at": "...", "method": "GET", "path": "/v1/runs/run_8f2/loss-analysis",
               "query": "dims=volRegime,htfTrend", "status": 200, "elapsedMs": 140,
               "summary": "loss-analysis 2 chiều", "rejected": null },
             { "seq": 8, "at": "...", "method": "POST", "path": "/v1/setups/SELL_RES_REJECT/versions/6/approve",
               "status": 403, "rejected": { "code": "AI_JOB_FORBIDDEN_ENDPOINT" } } ] }
```
Body request không lưu nguyên văn; chỉ lưu `summary` do server sinh và các id đối tượng bị tạo/sửa.

### API-017 Realtime AI job
STOMP topic `/topic/ai-jobs.{jobId}`: phát khi đổi trạng thái, mỗi lời gọi mới (bản rút gọn của dòng log) và khi `usage` thay đổi.
STOMP topic `/topic/ai-jobs`: phát khi có job mới hoặc job kết thúc, để cập nhật chip ở mọi màn hình.

