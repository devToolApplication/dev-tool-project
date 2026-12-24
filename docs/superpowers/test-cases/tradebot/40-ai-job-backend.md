# T06 — AI job, thảo luận, chart và realtime (P3 backend)

## Quy ước chạy

- Base URL mặc định: `http://localhost:8080/trade-bot-mcrs`; ghi đè bằng `TRADEBOT_BASE_URL`. Mọi đường dẫn bên dưới tương đối với base này.
- Token chỉ lấy từ biến môi trường. Không ghi token, mật khẩu hay secret vào file hoặc run log.

  | Biến | Client / user | Role |
  |---|---|---|
  | `AGT_TOKEN_VIEWER` | user viewer | `TRADE_BOT_VIEWER` |
  | `AGT_TOKEN_OPERATOR` | user operator A | `TRADE_BOT_OPERATOR` |
  | `AGT_TOKEN_OPERATOR2` | user operator B (**cần tạo thêm**, xem 02 §40) | `TRADE_BOT_OPERATOR` |
  | `AGT_TOKEN_ADMIN` | user admin | `TRADE_BOT_ADMIN` |
  | `AGT_TOKEN_AI` | client `trade-bot-ai` | `TRADE_BOT_AI` |
  | `AGT_TOKEN_CALLBACK` | client `ai-agent-mcrs` | `TRADE_BOT_SERVICE`, `azp=ai-agent-mcrs` |
  | `AGT_TOKEN_JOB` | client job-service | `TRADE_BOT_SERVICE`, `azp` khác `ai-agent-mcrs` |

- Database riêng `trade-bot-mcrs-e2e-aijob` (`AGT_MONGODB_DB`), Mongo thật. Service khởi động với `MONGODB_DB` bằng database này.
- `ai-agent-mcrs` được giả bằng WireMock (`AGT_WIREMOCK_URL`, mặc định `http://localhost:8089`). Service khởi động với base URL của ai-agent (thuộc tính trong `AiAgentProperties`, `aiAgent.baseUrl`) trỏ vào `$wm/ai-agent-mcrs`. Không gọi ai-agent-mcrs thật trừ AGT-150.
- Trước khi chạy: khởi tạo biến và hàm `Send-Agt`, `Send-AgtAi`, `Wait-AgtJob`, `Invoke-AgtMongo`, `New-AgtRunningJob`, chạy `$agtSeed` và nạp stub WireMock theo [02-test-data.md §40](02-test-data.md#40-ai-job-backend-agt-).
- "Agent" trong các case là người chạy test (hoặc test JUnit) gọi API bằng `AGT_TOKEN_AI` kèm `X-AI-Job-Id`, giống MCP server `tradebot-mcp` sẽ làm. Ở môi trường này agent không chạy thật.
- `Loại chạy`: `local` là black-box trên service local bằng `Send-Agt`, `mongosh` và WireMock; `repo` là test JUnit/Testcontainers cần điều khiển clock, chạy song song, hai instance hoặc client STOMP. Tên `AGTxxx_...` trong mục Tự động hoá là mã scenario đề xuất; test chưa có ghi **Agent phải viết trước** cùng assert.
- **Trạng thái hiện tại:** module `aijob`, `discussion`, `chart`, STOMP và các endpoint Task 13 chưa có trong `services/trade-bot-mcrs`. Mọi case ở file này ghi `BLOCKED` cho tới khi plan P3 Task 1–13 xong. Case dùng run backtest cũng cần P2 (run, `backtest_trades`, loss-analysis, experiment).
- Response thành công dùng envelope `{traceId,path,status,data}`; lỗi dùng `{traceId,path,status,errorCode,errorMessage}`, lỗi validate có `data.errors[] = {field, code, message, allowed?}`. Phân trang theo core 1.0.0, `page` bắt đầu từ 0.
- Thời gian chờ: runner giao job chạy mỗi 2 giây, nên "trong 6 giây" là giới hạn cho mọi bước chờ job từ `QUEUED` sang `RUNNING`. Runner quá giờ chạy mỗi phút; case quá giờ dùng `repo` với clock giả hoặc chờ tối đa 70 giây khi chạy `local`.
- Đường dẫn rút gọn: `aijob.md`, `discussion.md`, `chart.md`, `security.md`, `backtest.md` = `docs/superpowers/specs/tradebot/trade-bot-mcrs/<file>`; `P3` = `docs/superpowers/plans/2026-12-04-tradebot-p3-ai.md`; `P2` = `docs/superpowers/plans/2026-12-04-tradebot-p2-backtest.md`; `FE` = `docs/superpowers/specs/tradebot/dev-tool-web/README.md`.
- Thứ tự gợi ý: Playbook → Tạo job → Đọc/log → Guard → Callback/Dừng/Quá giờ → Review → Thread → Note → Chart → STOMP → Task 13 → Ma trận quyền → Luồng đầy đủ. Mỗi nhóm bắt đầu bằng `Reset-AgtJobs` (xoá `ai_jobs`, `ai_job_logs`, reset WireMock request log) để chỉ mục `targetKey` không giữ job cũ.

### Bộ dữ liệu cố định (chi tiết ở 02 §40)

- Instrument `BINANCE_UM:AGTAUSDT` (A), `BINANCE_UM:AGTBUSDT` (B): 192 nến M15 phẳng `100/101/99/100` từ `2026-11-01T00:00Z`.
- Setup `AGT_SELL@1` (`APPROVED`, universe A, B); experiment `exp_agt_1`.
- Run:
  - `run_agt_wf`: `DONE`, `WALK_FORWARD`, universe A và B, 3 cửa sổ chỉ số 0–2.
  - `run_agt_q`: `DONE`, `QUICK`, universe A.
  - `run_agt_running`: `RUNNING`.
  - `run_agt_queued`: `QUEUED`.
- 40 lệnh của `run_agt_wf`, đánh số `i = 1..40`:
  - `i ≤ 24` thuộc A với `tradeNo = i`; còn lại thuộc B với `tradeNo = i − 24` (B có `tradeNo` 1..16).
  - `window = (i − 1) % 3`.
  - `exitReason`: `i % 4 == 0` → `TP`, `r = +2`; `i % 4 ∈ {1, 2}` → `SL`, `r = −1`; `i % 4 == 3` → `TIME_EXIT`, `r = +0.3`.
  - `volRegime`: `i ≤ 16` → `HIGH`; `17..30` → `MID`; `31..40` → `LOW`.
  - `htfTrend`: `i` lẻ → `DOWN`, chẵn → `UP`. Năm vào lệnh: `i ≤ 20` → 2025, còn lại 2026. `hourUtc = i % 24`.
- Con số tính tay dùng trong case:

  | Đại lượng | Giá trị |
  |---|---|
  | Tổng lệnh / lệnh thua (`SL`) | 40 / 20 |
  | `volRegime=HIGH`: tổng / thua | 16 / 8 |
  | `volRegime=MID` thua / `LOW` thua | 8 / 4 |
  | `htfTrend=DOWN` thua / `UP` thua | 10 / 10 |
  | Lọc `instrumentId=A, exitReason=SL` | 12 |
  | Lệnh A tồn tại / không tồn tại | `tradeNo` 1..24 / 25 |
  | Lệnh B không tồn tại | `tradeNo` 17 |
  | `windowIndex` hợp lệ / không hợp lệ | 0..2 / 3 |
  | Tổng R | `−20 + 20 + 3 = +3` |

---

## 1. Playbook và tạo AI job

### AGT-001 Seeder tạo đủ 5 playbook phiên bản 1 và không nhân bản khi khởi động lại
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §7.13 · Plan: P3 Task 4 (`AiPlaybookSeeder`)
- Vai trò: không (đọc DB).
- Điều kiện trước: collection `ai_playbooks` rỗng; service vừa khởi động.
- Bước:
  1. Chạy `Invoke-AgtMongo "printjson(d.ai_playbooks.find({},{code:1,version:1,status:1}).sort({code:1}).toArray())"`.
     → Mong đợi: đúng 5 document `COMPARE_RUNS`, `DRAFT_RULE`, `EXPLORE_IDEA`, `REPLY_THREADS`, `REVIEW_RUN`, mỗi cái `version: 1`, `status: "ACTIVE"`.
  2. Đọc playbook `REVIEW_RUN`: `Invoke-AgtMongo "printjson(d.ai_playbooks.findOne({code:'REVIEW_RUN'}))"`.
     → Mong đợi: `defaultLimits = {apiCalls: 60, backtests: 0, timeoutMinutes: 15}`; `allowedEndpoints` chứa `POST /v1/runs/{target.runId}/reviews` và `GET /v1/runs/{target.runId}/loss-analysis`; `outputSchema` bắt buộc `reviewId`, `verdictOpinion` (enum `AGREE|DISAGREE|UNSURE`), `headline`; `prompt` chứa `{{jobId}}`.
  3. Khởi động lại service, lặp lại bước 1.
     → Mong đợi: vẫn 5 document; `_id` và `createdAt` không đổi.
  4. Chạy `Invoke-AgtMongo "printjson(d.ai_playbooks.getIndexes())"`.
     → Mong đợi: có index unique `{code: 1, version: -1}`.
- Không được xảy ra: bản ghi trùng `code`+`version`; seeder ghi đè playbook đã có (kể cả khi file resource đổi).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT001_playbookSeederIdempotent` | đã có trong plan: `AiPlaybookSeederTest` (seeder chạy hai lần chỉ tạo một bản).

### AGT-002 Giới hạn mặc định và schema đầu ra của từng loại playbook
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 (bảng giới hạn) · Plan: P3 Task 4 (bảng `allowedEndpoints`, `outputSchema v1`)
- Vai trò: không (đọc DB).
- Điều kiện trước: sau AGT-001.
- Bước:
  1. Đọc `defaultLimits` của 5 playbook.
     → Mong đợi:

     | Loại | `apiCalls` | `backtests` | `timeoutMinutes` |
     |---|---|---|---|
     | `REVIEW_RUN` | 60 | 0 | 15 |
     | `REPLY_THREADS` | 80 | 0 | 15 |
     | `EXPLORE_IDEA` | 300 | lấy từ `budget` | 30 |
     | `DRAFT_RULE` | 40 | 0 | 10 |
     | `COMPARE_RUNS` | 60 | 0 | 15 |
  2. Đọc `outputSchema.required` của từng loại.
     → Mong đợi: `REPLY_THREADS` = `replied`, `skipped` (phần tử `skipped` bắt buộc `threadId`, `reason`); `EXPLORE_IDEA` = `experimentId`, `summary`, `passCount` (không bắt buộc `bestRunId`); `DRAFT_RULE` = `ruleRefs`, `setupRefs`, `summary`; `COMPARE_RUNS` = `winner` (`A|B|NONE`), `summary`, `keyDifferences`.
  3. Tìm trong `allowedEndpoints` của cả 5 playbook các mẫu `approve`, `disable`, `/v1/admin`, `/v1/ai-jobs`, `/v1/internal`.
     → Mong đợi: không có mẫu nào.
  4. Đọc `prompt` của 5 playbook.
     → Mong đợi: mỗi prompt có đủ 4 câu bắt buộc: "Mọi tool `tradebot_*` phải truyền `jobId = {{jobId}}`", "Đọc ghi chú setup trước khi đề xuất", "Mọi nhận định kèm bằng chứng", "Không thử duyệt hay tắt setup".
- Không được xảy ra: playbook nào thiếu một trong bốn câu; `allowedEndpoints` chứa endpoint thuộc danh sách đen.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT002_playbookDefaults` | **Agent phải viết trước** `AiPlaybookSeederTest#everyPlaybookHasMandatorySentencesAndNoBlacklistedEndpoint`.

### AGT-003 OPERATOR tạo job `REVIEW_RUN`, runner giao cho agent và chuyển `RUNNING`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 1–2, API-013 · Plan: P3 Task 5, 6
- Vai trò: `TRADE_BOT_OPERATOR` (`AGT_TOKEN_OPERATOR`)
- Điều kiện trước: `Reset-AgtJobs`; stub `AGT-WM-START-OK` (trả `{data:{taskId:"task_agt_1"}}`).
- Bước:
  1. Chạy `Send-Agt POST /v1/ai-jobs $env:AGT_TOKEN_OPERATOR '{"type":"REVIEW_RUN","target":{"runId":"run_agt_wf"},"note":"tập trung lệnh thua khi biến động cao"}'`.
     → Mong đợi: HTTP 202; `data.id` có tiền tố `aij_`; `data.type = "REVIEW_RUN"`, `data.status = "QUEUED"`, `data.target = {runId: "run_agt_wf"}`, `data.limits = {apiCalls: 60, backtests: 0, timeoutMinutes: 15}`, `data.usage = {apiCalls: 0, backtests: 0}`, `data.createdBy` là user operator. Lưu `$job = data.id`.
  2. Chạy `Wait-AgtJob $job RUNNING 6`.
     → Mong đợi: trong 6 giây job sang `RUNNING`; `GET /v1/ai-jobs/$job` có `startedAt`, `playbook = {code: "REVIEW_RUN", version: 1}`.
  3. Đọc DB: `Invoke-AgtMongo "printjson(d.ai_jobs.findOne({_id:'$job'}))"`.
     → Mong đợi: `targetKey = "RUN:run_agt_wf"`, `agentTaskId = "task_agt_1"`, `deadlineAt = startedAt + 15 phút` (sai số 5 giây), `note` lưu đúng.
  4. Lấy request WireMock nhận được: `Get-AgtWmRequests 'POST' '/ai-agent-mcrs/v1/internal/sdk/tasks/runs'`.
     → Mong đợi: đúng 1 request; header `Authorization: Bearer …` có mặt (token service của trade-bot-mcrs qua core-client); body có `agentCode = "tradebot-analyst"`, `requestContext = {jobId: $job, targetKey: "RUN:run_agt_wf"}`, `callbackUrl` kết thúc bằng `/v1/internal/ai-jobs/$job/callback`, `callbackAuthSecretCode = "tradebot-callback-auth"`, `outputSchema` bằng `outputSchema` của playbook `REVIEW_RUN`.
  5. Đọc `prompt` trong body ở bước 4.
     → Mong đợi: chứa chuỗi `$job`, chứa `run_agt_wf`, chứa ghi chú ở bước 1 và đủ 4 câu bắt buộc (biến `{{jobId}}` đã được thay). Không chứa chuỗi `Bearer`, `client_secret` hay URL nội bộ `/v1/internal/` ngoài `callbackUrl` (callback không nằm trong prompt).
- Không được xảy ra: response 200/201 thay 202; job vẫn `QUEUED` sau 6 giây; WireMock nhận 2 request cho cùng job.
- Dọn dẹp: `Send-Agt POST /v1/ai-jobs/$job/stop $env:AGT_TOKEN_OPERATOR` hoặc giữ cho AGT-004.
- Tự động hoá: JUnit E2E — `AGT003_createReviewRunDispatches` | đã có trong plan: `AiJobControllerTest`, `PromptBuilderTest`, `AiAgentTaskAdapterTest`, `AiJobRunnerTest`.

### AGT-004 Job thứ hai cùng `targetKey` khi job đầu chưa xong bị `409` kèm `jobId`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 1, API-013 · Plan: P3 Task 4 (index unique partial), Task 5
- Vai trò: `TRADE_BOT_OPERATOR`, `TRADE_BOT_ADMIN`
- Điều kiện trước: sau AGT-003 (`$job` đang `RUNNING` cho `run_agt_wf`).
- Bước:
  1. Gửi lại đúng body AGT-003 bằng `AGT_TOKEN_OPERATOR`.
     → Mong đợi: HTTP 409; `errorCode = "AI_JOB_ALREADY_RUNNING"`; `data.jobId = $job`.
  2. Gửi cùng body bằng `AGT_TOKEN_ADMIN`.
     → Mong đợi: HTTP 409 như bước 1 (khoá theo target, không theo người tạo).
  3. `Invoke-AgtMongo "print(d.ai_jobs.countDocuments({targetKey:'RUN:run_agt_wf'}))"`.
     → Mong đợi: `1`.
  4. Dừng `$job` (`POST /v1/ai-jobs/$job/stop`), sau đó gửi lại body bước 1.
     → Mong đợi: HTTP 202, job mới; DB có 2 document cùng `targetKey`, một `STOPPED` một `QUEUED`/`RUNNING`.
- Không được xảy ra: tạo được job thứ hai khi job đầu còn `QUEUED`/`RUNNING`; HTTP 500 do `DuplicateKeyException` lọt ra.
- Dọn dẹp: dừng job mới.
- Tự động hoá: JUnit E2E — `AGT004_duplicateTargetConflict` | đã có trong plan: `AiJobControllerTest` (trùng target → 409 có `jobId`).

### AGT-005 Chuẩn hoá `targetKey` cho từng loại job
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.4 cột Target · Plan: P3 Task 4 (`AiJobTargetPolicy.targetKey`)
- Vai trò: `TRADE_BOT_ADMIN` (tạo được cả 5 loại)
- Điều kiện trước: `Reset-AgtJobs`; seed thread `thr_agt_a`, `thr_agt_b` ở `AWAITING_AI` (02 §40 `$agtThreads`); stub `AGT-WM-START-OK`.
- Bước:
  1. Tạo `REPLY_THREADS` với `{"threadIds":["thr_agt_b","thr_agt_a"]}`.
     → Mong đợi: 202; DB `targetKey = "THREADS:thr_agt_a,thr_agt_b"` (đã sắp; dấu phân cách theo code, ghi lại vào run log).
  2. Tạo `REPLY_THREADS` với `{"threadIds":["thr_agt_a","thr_agt_b"]}`.
     → Mong đợi: 409 `AI_JOB_ALREADY_RUNNING`, `data.jobId` là job ở bước 1.
  3. Tạo `REPLY_THREADS` với `{"scope":"ALL_AWAITING"}`.
     → Mong đợi: 202; `targetKey = "THREADS:ALL"`.
  4. Tạo `COMPARE_RUNS` với `{"runA":"run_agt_wf","runB":"run_agt_q"}`, rồi lần nữa với `{"runA":"run_agt_q","runB":"run_agt_wf"}`.
     → Mong đợi: lần đầu 202 với `targetKey = "COMPARE:run_agt_q|run_agt_wf"`; lần hai 409.
  5. Tạo `DRAFT_RULE` với `{"kind":"RULE","description":"Nến nhấn chìm giảm tại kháng cự"}` hai lần.
     → Mong đợi: lần đầu 202 với `targetKey = "DRAFT_RULE:" + sha1(description)`; lần hai 409. Tính sha1 đối chiếu bằng PowerShell (`Get-AgtSha1`).
  6. Tạo `EXPLORE_IDEA` với `{"idea":"Bán khi giá chạm kháng cự H1","budget":20}`.
     → Mong đợi: 202; `targetKey = "IDEA:" + sha1(idea)`; `limits = {apiCalls: 300, backtests: 20, timeoutMinutes: 30}`.
  7. Tạo `REVIEW_RUN` cho `run_agt_wf`.
     → Mong đợi: 202 (`RUN:run_agt_wf` không đụng `COMPARE:` có chứa cùng run).
- Không được xảy ra: hai thứ tự thread hoặc hai thứ tự run cho `targetKey` khác nhau; `targetKey` chứa nguyên văn `idea`/`description`.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT005_targetKeyNormalization` | đã có trong plan: `AiJobTargetPolicyTest` (hai thread khác thứ tự → giống nhau); **Agent phải viết trước** case `COMPARE` đảo thứ tự và `DRAFT_RULE`/`IDEA` dùng sha1.

### AGT-006 Quyền theo loại job: OPERATOR không tạo được `DRAFT_RULE`, `EXPLORE_IDEA`
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 1 (Đã chốt 2026-12-04) · Plan: P3 Task 5 (`AI_JOB_TYPE_FORBIDDEN`)
- Vai trò: VIEWER, OPERATOR, ADMIN, AI
- Điều kiện trước: `Reset-AgtJobs`.
- Bước:
  1. Với mỗi cặp vai trò × loại dưới đây, gửi `POST /v1/ai-jobs` với target hợp lệ (`REVIEW_RUN` → `run_agt_wf`; `REPLY_THREADS` → `{scope:"ALL_AWAITING"}`; `COMPARE_RUNS` → `run_agt_wf`/`run_agt_q`; `DRAFT_RULE` → description mới mỗi lần; `EXPLORE_IDEA` → idea mới mỗi lần, `budget: 5`). Dừng job sau mỗi lần 202 để lần sau không 409.
     → Mong đợi:

     | Vai trò | `REVIEW_RUN` | `REPLY_THREADS` | `COMPARE_RUNS` | `DRAFT_RULE` | `EXPLORE_IDEA` |
     |---|---|---|---|---|---|
     | không token | 401 | 401 | 401 | 401 | 401 |
     | VIEWER | 403 | 403 | 403 | 403 | 403 |
     | OPERATOR | 202 | 202 | 202 | 403 `AI_JOB_TYPE_FORBIDDEN` | 403 `AI_JOB_TYPE_FORBIDDEN` |
     | ADMIN | 202 | 202 | 202 | 202 | 202 |
     | AI (kèm `X-AI-Job-Id` của job `RUNNING`) | 403 | 403 | 403 | 403 | 403 |
  2. Sau mỗi lần 403 `AI_JOB_TYPE_FORBIDDEN`, đếm `ai_jobs`.
     → Mong đợi: không có document mới.
- Không được xảy ra: OPERATOR tạo được job tạo rule/setup nháp; token AI tự tạo job.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT006_jobTypeRoleMatrix` | đã có trong plan: `AiJobControllerTest` (OPERATOR tạo `DRAFT_RULE` → 403; ADMIN được).

### AGT-007 Target không hợp lệ trả `422 AI_JOB_TARGET_INVALID`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-013 lỗi · Plan: P3 Task 4 (`AiJobTargetPolicy.validate`)
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: `Reset-AgtJobs`; thread `thr_agt_resolved` ở `RESOLVED`.
- Bước:
  1. `REVIEW_RUN` với `runId` = `run_agt_running`, `run_agt_queued`, `run_khong_co`.
     → Mong đợi: cả ba 422 `AI_JOB_TARGET_INVALID` (run chưa `DONE` hoặc không tồn tại; AGT-Q3: run không tồn tại khi tạo job vẫn là 422, không phải 404).
  2. `REVIEW_RUN` với `target = {}` và với `target` thiếu hẳn.
     → Mong đợi: 400 `PARAM_INVALID` hoặc 422 `AI_JOB_TARGET_INVALID`, có `field = "target.runId"`.
  3. `REPLY_THREADS` với `threadIds = ["thr_agt_resolved"]`, với `threadIds = []`, và với cả `threadIds` lẫn `scope`.
     → Mong đợi: 422 `AI_JOB_TARGET_INVALID` cho cả ba.
  4. `COMPARE_RUNS` với `runB = run_agt_running`; với `runA = runB = run_agt_wf`.
     → Mong đợi: cả hai 422 `AI_JOB_TARGET_INVALID` (AGT-Q9: không cho so một run với chính nó).
  5. `DRAFT_RULE` với `description` rỗng; `kind = "FOO"`.
     → Mong đợi: 422 hoặc 400 có `field`.
  6. `type = "UNKNOWN_TYPE"`.
     → Mong đợi: 400 `PARAM_INVALID` với `allowed` liệt kê 5 loại.
- Không được xảy ra: job được tạo; HTTP 500.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT007_invalidTargets` | đã có trong plan: `AiJobControllerTest` (run chưa DONE → 422); **Agent phải viết trước** các ca thread `RESOLVED`, `COMPARE` cùng run, `type` lạ.

### AGT-008 Ngân sách `EXPLORE_IDEA`: tối đa 200 backtest
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4; `backtest.md` (ngân sách experiment) · Plan: P3 Task 5
- Vai trò: `TRADE_BOT_ADMIN`
- Điều kiện trước: `Reset-AgtJobs`.
- Bước:
  1. Tạo `EXPLORE_IDEA` với `budget = 200`.
     → Mong đợi: 202; `limits.backtests = 200`.
  2. Tạo `EXPLORE_IDEA` (idea khác) với `budget = 201`.
     → Mong đợi: 422 `EXPERIMENT_BUDGET_EXCEEDED`.
  3. Tạo với `budget = 0` và `budget = -1`.
     → Mong đợi: 422 hoặc 400 có `field = "target.budget"`.
  4. Tạo thiếu `budget`.
     → Mong đợi: 400 `PARAM_INVALID`, `field = "target.budget"` (AGT-Q13: không có budget mặc định vì `budget` quyết định `limits.backtests`); không job nào được tạo.
- Không được xảy ra: job có `limits.backtests > 200`.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT008_exploreBudgetBoundary` | **Agent phải viết trước** `AiJobCommandServiceTest#exploreBudgetAbove200Rejected`.

### AGT-009 ai-agent-mcrs trả 503 khi giao job → `FAILED AGENT_UNAVAILABLE`, nhả `targetKey`
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 2 · Plan: P3 Review Focus 2, Task 6
- Vai trò: `TRADE_BOT_OPERATOR`
- Điều kiện trước: `Reset-AgtJobs`; stub `AGT-WM-START-503`.
- Bước:
  1. Tạo `REVIEW_RUN` cho `run_agt_wf`.
     → Mong đợi: 202 `QUEUED`.
  2. `Wait-AgtJob $job FAILED 6`.
     → Mong đợi: `status = "FAILED"`, `errorCode = "AGENT_UNAVAILABLE"`, `finishedAt` có giá trị, `agentTaskId = null`.
  3. Đổi stub sang `AGT-WM-START-OK`, tạo lại `REVIEW_RUN` cho `run_agt_wf`.
     → Mong đợi: 202 ngay (không 409); job mới tới `RUNNING`.
  4. Chuyển WireMock sang trả lỗi kết nối (dừng WireMock), tạo `REVIEW_RUN` cho `run_agt_q`.
     → Mong đợi: job `FAILED AGENT_UNAVAILABLE` trong 6 giây; service không treo, log WARN `errorCode=AGENT_UNAVAILABLE`.
- Không được xảy ra: job kẹt `QUEUED` mãi; runner gửi lại liên tục mỗi 2 giây vô hạn; `targetKey` bị giữ.
- Dọn dẹp: bật lại WireMock; `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT009_agentUnavailableReleasesTarget` | đã có trong plan: `AiJobRunnerTest` (503 → FAILED, tạo job mới cùng target được ngay).

### AGT-010 Hai instance không giao trùng một job (`dispatchingUntil`)
- Ưu tiên: P1 · Loại: Int · Chạy với: Testcontainers Mongo, WireMock
- Loại chạy: repo
- Spec: `aijob.md` §13.3 bước 2 · Plan: P3 Task 6 (claim bằng `dispatchingUntil`)
- Vai trò: OPERATOR
- Điều kiện trước: hai `AiJobRunner` dùng chung một Mongo; stub start trả 200 sau 1500 ms.
- Bước:
  1. Insert 20 job `QUEUED` với `targetKey` khác nhau; cho hai runner chạy song song 3 vòng.
     → Mong đợi: WireMock nhận đúng 20 request start, mỗi `requestContext.jobId` đúng một lần; cả 20 job `RUNNING`.
  2. Insert 1 job `QUEUED` có `dispatchingUntil = now + 60s` (giả lập pod khác đang giao).
     → Mong đợi: runner không claim job đó trước khi hết hạn.
  3. Đặt `dispatchingUntil = now − 1s` cho job ở bước 2 (pod cũ chết giữa chừng).
     → Mong đợi: runner claim lại và giao job ở vòng kế tiếp.
- Không được xảy ra: một job được giao hai lần (hai `taskId`).
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT010_twoRunnersNoDoubleDispatch` | **Agent phải viết trước** `AiJobRepositoryImplTest#claimQueuedIsExclusiveAcrossRunners`.

## 2. Đọc job và nhật ký

### AGT-020 Danh sách và chi tiết AI job
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-014 · Plan: P3 Task 5
- Vai trò: `TRADE_BOT_VIEWER`
- Điều kiện trước: `Reset-AgtJobs`; seed 3 job bằng `New-AgtRunningJob` và DB: `aij_agt_l1` `REVIEW_RUN` `SUCCEEDED` (`targetKey RUN:run_agt_wf`), `aij_agt_l2` `COMPARE_RUNS` `RUNNING`, `aij_agt_l3` `REVIEW_RUN` `FAILED` (`targetKey RUN:run_agt_q`), `createdAt` cách nhau 1 phút.
- Bước:
  1. `Send-Agt GET '/v1/ai-jobs?page=0&size=10' $env:AGT_TOKEN_VIEWER`.
     → Mong đợi: 200; 3 phần tử; thứ tự `createdAt` giảm dần (AGT-Q7); có `page`, `size`, `totalElements = 3`.
  2. Lọc `?type=REVIEW_RUN`, `?status=RUNNING`, `?targetRef=run_agt_q`.
     → Mong đợi: lần lượt 2 (`l1`, `l3`), 1 (`l2`), 1 (`l3`).
  3. Lọc `?from=&to=` chỉ bao `createdAt` của `l2`.
     → Mong đợi: 1 phần tử `l2`.
  4. `GET /v1/ai-jobs/aij_agt_l1`.
     → Mong đợi: có `startedAt`, `finishedAt`, `lastStep`, `result`, `resultLinks`, `errorCode = null`, `playbook = {code, version}`.
  5. `GET /v1/ai-jobs/aij_khong_co`.
     → Mong đợi: 404 `AI_JOB_NOT_FOUND` (AGT-Q3).
  6. `?status=FOO`, `?size=501`.
     → Mong đợi: 400 `PARAM_INVALID`.
- Không được xảy ra: response lộ `prompt` hoặc nội dung token.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT020_listAndGetJobs` | **Agent phải viết trước** `AiJobControllerTest#listFiltersAndSort`.

### AGT-021 Nhật ký job theo `seq`, không lưu body request
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: API-016; `aijob.md` §7.12 · Plan: P3 Task 7 (`AiJobCallLogger`, `RequestSummaryBuilder`)
- Vai trò: AI (gọi), VIEWER (đọc log)
- Điều kiện trước: `Reset-AgtJobs`; `New-AgtRunningJob aij_agt_log REVIEW_RUN @{runId='run_agt_wf'} 60`.
- Bước:
  1. Agent gọi lần lượt:
     - `Send-AgtAi GET '/v1/runs/run_agt_wf/loss-analysis?dims=volRegime,htfTrend' aij_agt_log`;
     - `Send-AgtAi POST /v1/setups/AGT_SELL/versions/1/approve aij_agt_log '{}'`;
     - `Send-AgtAi GET /v1/runs/run_agt_wf aij_agt_log`.
     → Mong đợi: 200, 403 `AI_JOB_FORBIDDEN_ENDPOINT`, 200.
  2. `Send-Agt GET '/v1/ai-jobs/aij_agt_log/log?page=0&size=50' $env:AGT_TOKEN_VIEWER`.
     → Mong đợi: 200; `items` có 3 dòng `seq` 1, 2, 3 theo thời gian; dòng 1 `method = "GET"`, `path = "/v1/runs/run_agt_wf/loss-analysis"`, `query = "dims=volRegime,htfTrend"`, `status = 200`, `elapsedMs ≥ 0`, `summary` không rỗng, `rejected = null`; dòng 2 `status = 403`, `rejected.code = "AI_JOB_FORBIDDEN_ENDPOINT"`.
  3. Đọc DB: `Invoke-AgtMongo "printjson(d.ai_job_logs.find({jobId:'aij_agt_log'}).toArray())"`.
     → Mong đợi: không có trường chứa body request (không `body`, `requestBody`, `payload`); không có header `Authorization`.
  4. `GET /v1/ai-jobs/aij_agt_log`.
     → Mong đợi: `lastStep = "GET /v1/runs/run_agt_wf"`.
  5. `Invoke-AgtMongo "printjson(d.ai_job_logs.getIndexes())"`.
     → Mong đợi: unique `{jobId: 1, seq: 1}`; TTL trên `at` với `expireAfterSeconds = 15552000` (180 ngày).
- Không được xảy ra: `seq` nhảy cóc hoặc trùng; log lưu nguyên văn body review/tin nhắn.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT021_callLogSequenceNoBody` | đã có trong plan: `AiJobGuardFilterTest` (log đúng như ví dụ API-016); **Agent phải viết trước** assert không có trường body.

### AGT-022 `seq` liên tục khi 20 lời gọi song song
- Ưu tiên: P1 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `aijob.md` §7.12 · Plan: P3 Task 4 (`nextLogSeq`), Task 7
- Vai trò: AI
- Điều kiện trước: job `RUNNING` `limits.apiCalls = 60`.
- Bước:
  1. Gửi 20 `GET /v1/runs/run_agt_wf` song song với cùng `X-AI-Job-Id`.
     → Mong đợi: 20 response 200; `ai_job_logs` có đúng 20 dòng, `seq` là tập `{1..20}` không trùng; `usage.apiCalls = 20`.
- Không được xảy ra: `DuplicateKeyException` trên index `{jobId, seq}`; mất dòng log.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT022_parallelCallsSequentialSeq` | đã có trong plan: `AiJobGuardFilterTest` (log `seq` tăng liên tục khi 20 lời gọi song song).

## 3. `AiJobGuardFilter`

### AGT-030 Token AI thiếu `X-AI-Job-Id` hoặc job không `RUNNING` → `403 AI_JOB_NOT_RUNNING`
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 guard · Plan: P3 Task 7
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `Reset-AgtJobs`; seed job `aij_agt_q` `QUEUED`, `aij_agt_done` `SUCCEEDED`, `aij_agt_stop` `STOPPED`, `aij_agt_to` `TIMED_OUT`, `aij_agt_fail` `FAILED` (đều `REVIEW_RUN` của `run_agt_wf`, chỉ một job không kết thúc nên không vướng index).
- Bước:
  1. `Send-Agt GET /v1/runs/run_agt_wf $env:AGT_TOKEN_AI` (không header).
     → Mong đợi: 403 `AI_JOB_NOT_RUNNING`.
  2. Lặp với header `X-AI-Job-Id` = `aij_khong_co`, `aij_agt_q`, `aij_agt_done`, `aij_agt_stop`, `aij_agt_to`, `aij_agt_fail`, chuỗi rỗng.
     → Mong đợi: mỗi lần 403 `AI_JOB_NOT_RUNNING`.
  3. Đếm `ai_job_logs` theo `jobId` của từng job có thật ở bước 2.
     → Mong đợi: mỗi job 1 dòng `rejected.code = "AI_JOB_NOT_RUNNING"`. Lời gọi thiếu header hoặc job không tồn tại không ghi `ai_job_logs`; log ứng dụng có dòng WARN `AI_JOB_NOT_RUNNING` kèm `azp`, `path` (AGT-Q1).
  4. Đọc `usage.apiCalls` của các job ở bước 2.
     → Mong đợi: `usage.apiCalls` không đổi (AGT-Q2: chỉ lời gọi qua guard mới tính quota).
- Không được xảy ra: 200; dữ liệu run lọt ra cho token AI không có job chạy.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT030_aiWithoutRunningJobRejected` | đã có trong plan: `AiJobGuardFilterTest` (thiếu header → 403 + 1 dòng log; job STOPPED → 403).

### AGT-031 Endpoint ngoài `allowedEndpoints` → `403 AI_JOB_FORBIDDEN_ENDPOINT`
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 guard · Plan: P3 Task 4 bảng `allowedEndpoints`, Task 7
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `New-AgtRunningJob aij_agt_rv REVIEW_RUN @{runId='run_agt_wf'} 60`; `New-AgtRunningJob aij_agt_dr DRAFT_RULE @{kind='RULE';description='agt draft'} 40`.
- Bước:
  1. Với `aij_agt_rv` gọi các endpoint không có trong playbook `REVIEW_RUN`:
     - `POST /v1/rules` (body rule hợp lệ);
     - `POST /v1/experiments`;
     - `POST /v1/threads/thr_agt_a/messages`;
     - `DELETE /v1/runs/run_agt_wf`.
     → Mong đợi: mỗi lần 403 `AI_JOB_FORBIDDEN_ENDPOINT`; không đối tượng nào được tạo/xoá.
  2. Với `aij_agt_rv` gọi các GET đọc chung: `/v1/catalog/rule-types`, `/v1/instruments`, `/v1/rules`, `/v1/setups/AGT_SELL/versions`, `/v1/signals`, `/v1/charts/candles?instrumentId=BINANCE_UM:AGTAUSDT&tf=M15&from=2026-11-01T00:00:00Z&to=2026-11-01T02:00:00Z`.
     → Mong đợi: tất cả 200.
  3. Với `aij_agt_dr` gọi `GET /v1/runs/run_agt_wf/trades` và `POST /v1/rules/validate`.
     → Mong đợi: lần lượt 403 `AI_JOB_FORBIDDEN_ENDPOINT` (không có trong playbook `DRAFT_RULE`) và 200.
  4. Với `aij_agt_rv` gọi `POST /v1/setups` (ghi setup không thuộc playbook).
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT`.
- Không được xảy ra: playbook một loại mở endpoint của loại khác.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT031_endpointOutsidePlaybook` | đã có trong plan: `EndpointMatcherTest`; **Agent phải viết trước** bảng tham số hoá loại × endpoint.

### AGT-032 Danh sách đen cứng chặn kể cả khi playbook ghi cho phép
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 guard (danh sách đen) · Plan: P3 Task 4 (`**/approve`, `**/disable`, query `force`, `/v1/admin/**`, `/v1/ai-jobs/**`, `/v1/internal/**`)
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `New-AgtRunningJob aij_agt_ex EXPLORE_IDEA @{idea='agt bl';budget=5} 300`; sửa playbook trong DB của **riêng job này** không được, nên dùng một playbook thử `EXPLORE_IDEA` version 99 `ACTIVE` có `allowedEndpoints` chứa `POST /v1/setups/*/versions/*/approve`, `POST /v1/setups/*/disable`, `GET /v1/admin/**` (02 §40 `$agtBadPlaybook`) và trỏ `aij_agt_ex.playbook.version = 99`.
- Bước:
  1. Gọi `POST /v1/setups/AGT_SELL/versions/1/approve`, `POST /v1/setups/AGT_SELL/disable`.
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT` (không phải 403 của `@PreAuthorize`; đọc `errorCode`).
  2. Gọi `POST /v1/rules?force=true` với body rule hợp lệ.
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT`.
  3. Gọi `GET /v1/admin/ops/overview`, `GET /v1/ai-jobs`, `GET /v1/ai-jobs/aij_agt_ex/log`, `POST /v1/ai-jobs/aij_agt_ex/stop`.
     → Mong đợi: 403 (`AI_JOB_FORBIDDEN_ENDPOINT` hoặc 403 role). Không job nào đổi trạng thái.
  4. Đọc `setups` `AGT_SELL@1`.
     → Mong đợi: trạng thái không đổi.
- Không được xảy ra: AI duyệt hoặc tắt setup; AI tự dừng/đọc job khác qua `/v1/ai-jobs/**`.
- Dọn dẹp: xoá playbook version 99; `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT032_hardBlacklistOverridesPlaybook` | đã có trong plan: `EndpointMatcherTest` (`/approve` → FORBIDDEN dù playbook có ghi).

### AGT-033 Token AI không bao giờ tới được `/v1/internal/**`
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `security.md` (role `TRADE_BOT_AI`); `aijob.md` §13.3 · Plan: P3 Task 7, Task 8
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `New-AgtRunningJob aij_agt_int REVIEW_RUN @{runId='run_agt_wf'} 60`.
- Bước:
  1. Gọi kèm header hợp lệ: `POST /v1/internal/candles/sync`, `POST /v1/internal/pipeline/tick`, `POST /v1/internal/ai-jobs/aij_agt_int/callback` (body `{"taskId":"t","status":"COMPLETED","result":{}}`).
     → Mong đợi: tất cả 403. Callback trả 403 (`AI_JOB_CALLBACK_FORBIDDEN` hoặc 403 role); job vẫn `RUNNING`.
  2. Lặp bước 1 không header.
     → Mong đợi: 403.
- Không được xảy ra: AI tự đánh dấu job xong; AI kích hoạt sync/tick.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT033_aiTokenNeverReachesInternal` | đã có trong plan: `AiJobGuardFilterTest` (token AI gọi `/v1/internal/candles/sync` → 403), `AiJobCallbackInternalControllerTest` (token AI gọi callback → 403).

### AGT-034 Target ngoài phạm vi job → `403 AI_JOB_TARGET_MISMATCH`
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 guard · Plan: P3 Task 4 (`{target.*}` trong mẫu), Task 7
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `New-AgtRunningJob aij_agt_tm REVIEW_RUN @{runId='run_agt_wf'} 60`; `New-AgtRunningJob aij_agt_rt REPLY_THREADS @{threadIds=@('thr_agt_a')} 80`; `New-AgtRunningJob aij_agt_cmp COMPARE_RUNS @{runA='run_agt_q';runB='run_agt_wf'} 60` (đặt `targetKey` khác nhau).
- Bước:
  1. `aij_agt_tm`: `POST /v1/runs/run_agt_q/reviews` với body review hợp lệ cho `run_agt_q`.
     → Mong đợi: 403 `AI_JOB_TARGET_MISMATCH`; `run_reviews` không có bản mới cho `run_agt_q`.
  2. `aij_agt_tm`: `GET /v1/runs/run_agt_q/trades`.
     → Mong đợi: 403 `AI_JOB_TARGET_MISMATCH`.
  3. `aij_agt_rt`: `POST /v1/threads/thr_agt_b/messages` `{"body":"trả lời"}`.
     → Mong đợi: 403 `AI_JOB_TARGET_MISMATCH`; `thr_agt_b` không có tin mới.
  4. `aij_agt_rt`: `POST /v1/threads/thr_agt_a/messages` `{"body":"trả lời"}`.
     → Mong đợi: 201/200; thread `thr_agt_a` sang `AI_REPLIED`.
  5. `aij_agt_cmp`: `GET /v1/runs/run_agt_wf/trades`, `GET /v1/runs/run_agt_q/compare/run_agt_wf`, `GET /v1/runs/run_agt_running`.
     → Mong đợi: 200, 200 (nếu P2 đã có endpoint compare; thiếu thì 404 và ghi chú), 403 `AI_JOB_TARGET_MISMATCH`.
  6. `aij_agt_tm`: `GET /v1/runs/run_agt_wfX` (tiền tố trùng một phần).
     → Mong đợi: 403 `AI_JOB_TARGET_MISMATCH` (so khớp nguyên segment, không so tiền tố).
- Không được xảy ra: matcher so khớp theo tiền tố chuỗi làm lọt `run_agt_wfX`.
- Dọn dẹp: `Reset-AgtJobs`; trả `thr_agt_a` về `AWAITING_AI` bằng `$agtThreads`.
- Tự động hoá: JUnit E2E — `AGT034_targetMismatch` | đã có trong plan: `EndpointMatcherTest` (`run_x` → TARGET_MISMATCH); **Agent phải viết trước** ca `run_agt_wfX` và `REPLY_THREADS`.

### AGT-035 Lời gọi thứ `limits.apiCalls + 1` → `429 AI_JOB_LIMIT_EXCEEDED`
- Ưu tiên: P0 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 guard · Plan: P3 Task 7
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `New-AgtRunningJob aij_agt_lim REVIEW_RUN @{runId='run_agt_wf'} 5` (đặt `limits.apiCalls = 5` để chạy nhanh).
- Bước:
  1. Gọi 5 lần `GET /v1/runs/run_agt_wf`.
     → Mong đợi: 5 lần 200; `usage.apiCalls = 5`.
  2. Gọi lần thứ 6.
     → Mong đợi: 429 `AI_JOB_LIMIT_EXCEEDED`; có dòng log `rejected.code = "AI_JOB_LIMIT_EXCEEDED"`; `usage.apiCalls` vẫn 5.
  3. Đọc job.
     → Mong đợi: job vẫn `RUNNING` (vượt giới hạn không tự kết thúc job; agent sẽ callback).
- Không được xảy ra: `usage.apiCalls > limits.apiCalls`.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT035_apiCallLimit` | đã có trong plan: `AiJobGuardFilterTest` (lời gọi thứ 61 → 429).

### AGT-036 Đếm `usage.apiCalls` atomic khi gọi song song
- Ưu tiên: P0 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `aijob.md` §13.3 (atomic) · Plan: P3 Review Focus 3, Task 4 (`incrementApiCalls`)
- Vai trò: AI
- Điều kiện trước: job `RUNNING` `limits.apiCalls = 60`.
- Bước:
  1. Gửi 100 `GET /v1/runs/run_agt_wf` song song (pool 20 luồng).
     → Mong đợi: đúng 60 response 200 và 40 response 429; `usage.apiCalls = 60`.
- Không được xảy ra: 61 lời gọi qua; `usage.apiCalls` khác 60.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT036_parallelUsageAtomic` | đã có trong plan: `AiJobRepositoryImplTest` (`incrementApiCalls` 100 luồng, limit 60 → đúng 60 `true`); **Agent phải viết trước** bản qua HTTP filter.

### AGT-037 Giới hạn backtest của job và `hypothesis` bắt buộc với AI
- Ưu tiên: P0 · Loại: Bnd · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `aijob.md` §13.3 guard (backtests); P3 "Giả thuyết trước mỗi lần chạy" · Plan: P3 Task 7 (sửa `RunCommandService`)
- Vai trò: `TRADE_BOT_AI`, `TRADE_BOT_ADMIN` (ADMIN là vai trò người dùng có quyền tạo run theo P2; OPERATOR không có `DRAFT_WRITE`)
- Điều kiện trước: `New-AgtRunningJob aij_agt_bt EXPLORE_IDEA @{idea='agt bt';budget=2} 300` với `limits.backtests = 2`, `experimentId` `exp_agt_1` cho phép; body run nhanh `QUICK` của `AGT_SELL@1` (`Get-AgtFx 'run-quick.json'`).
- Bước:
  1. AI `POST /v1/experiments/exp_agt_1/runs` với body không có `hypothesis`.
     → Mong đợi: 400 `RUN_HYPOTHESIS_REQUIRED`; `usage.backtests` vẫn 0 (đề xuất: kiểm hypothesis trước khi tăng, ghi lại nếu khác).
  2. AI gửi `hypothesis` 9 ký tự, rồi 1001 ký tự.
     → Mong đợi: cả hai 400 `RUN_HYPOTHESIS_REQUIRED` (hoặc `PARAM_OUT_OF_RANGE` có `field = "hypothesis"`).
  3. AI gửi `hypothesis` 10 ký tự, hai lần.
     → Mong đợi: hai run được tạo (`202`/`201` theo P2); mỗi run có `aiJobId = "aij_agt_bt"`, `hypothesis` lưu đúng; experiment `exp_agt_1` có thêm note chứa hypothesis; `usage.backtests = 2`; `resultLinks` của job có 2 phần tử `kind = "RUN"`.
  4. AI tạo run lần thứ 3.
     → Mong đợi: 429 `AI_JOB_LIMIT_EXCEEDED`; không có run mới.
  5. ADMIN tạo run (không header, không `hypothesis`).
     → Mong đợi: tạo được; `aiJobId = null`.
- Không được xảy ra: AI tạo run không có giả thuyết; vượt `limits.backtests`.
- Dọn dẹp: huỷ các run vừa tạo; `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT037_backtestLimitAndHypothesis` | đã có trong plan: `AiBacktestRunServiceTest` (validation trước quota, quota 429, note/link); `RunCommandServiceTest` lưu `aiJobId` và hypothesis.

### AGT-038 Người dùng gửi `X-AI-Job-Id` giả bị bỏ qua
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003 (người gửi theo xác thực) · Plan: P3 Review Focus 5, Task 7
- Vai trò: `TRADE_BOT_OPERATOR`
- Điều kiện trước: `New-AgtRunningJob aij_agt_fake REPLY_THREADS @{threadIds=@('thr_agt_a')} 80`; `thr_agt_a` ở `AI_REPLIED` (02 §40).
- Bước:
  1. OPERATOR `POST /v1/threads/thr_agt_a/messages` `{"body":"vậy còn năm 2026?"}` kèm `X-AI-Job-Id: aij_agt_fake`.
     → Mong đợi: 201/200; tin nhắn có `author.type = "USER"`; thread về `AWAITING_AI`.
  2. Đọc log và usage của `aij_agt_fake`.
     → Mong đợi: không có dòng log mới; `usage.apiCalls` không đổi; `aiJobIds` của thread không chứa `aij_agt_fake`.
  3. OPERATOR gửi `X-AI-Job-Id: aij_khong_co` tới `GET /v1/runs/run_agt_wf`.
     → Mong đợi: 200 (không bị guard chặn).
- Không được xảy ra: tin của người bị gán `author.type = "AI"`; người dùng tiêu hao quota job.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT038_userFakeJobHeaderIgnored` | đã có trong plan: `AiJobGuardFilterTest` (USER có header giả → bỏ qua).

### AGT-039 Thứ tự kiểm tra của guard: job → endpoint → quota
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 · Plan: P3 Task 7 (`AiJobGuardService.check`)
- Vai trò: AI
- Điều kiện trước: `New-AgtRunningJob aij_agt_ord REVIEW_RUN @{runId='run_agt_wf'} 1`.
- Bước:
  1. Gọi `POST /v1/setups/AGT_SELL/versions/1/approve`.
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT`; `usage.apiCalls = 0` (AGT-Q2).
  2. Gọi `GET /v1/runs/run_agt_wf` hai lần.
     → Mong đợi: lần 1 200; lần 2 429.
  3. Gọi `POST /v1/setups/AGT_SELL/versions/1/approve` lần nữa (quota đã hết).
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT` (endpoint được kiểm trước quota).
  4. Dừng job, gọi lại `GET /v1/runs/run_agt_wf`.
     → Mong đợi: 403 `AI_JOB_NOT_RUNNING` (kiểm job trước).
- Không được xảy ra: 429 trả cho endpoint bị cấm (lộ thông tin quota thay vì chặn).
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT039_guardCheckOrder` | **Agent phải viết trước** `AiJobGuardServiceTest#checkOrderJobThenEndpointThenQuota`.

### AGT-040 Đối tượng AI tạo được ghi `aiJobId` và `resultLinks`
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 cuối (lưu `aiJobId` để truy ngược), API-014 `resultLinks` · Plan: P3 Task 5 (`AiJobLinkRecorder`), Task 7
- Vai trò: AI
- Điều kiện trước: `New-AgtRunningJob aij_agt_dr2 DRAFT_RULE @{kind='RULE';description='agt link'} 40`.
- Bước:
  1. AI `POST /v1/rules` với `Get-AgtFx 'rule-draft.json'` (code `AGT_AI_RULE`).
     → Mong đợi: 201; rule `AGT_AI_RULE@1` có `origin.by = "AI"`, `origin.aiJobId = "aij_agt_dr2"` (tên trường theo P1 `RuleOrigin`), `status = "DRAFT"`.
  2. AI `POST /v1/setups` tạo setup `AGT_AI_SETUP` dùng rule ở bước 1.
     → Mong đợi: 201; setup `DRAFT` có `aiJobId`.
  3. `GET /v1/ai-jobs/aij_agt_dr2` (ADMIN).
     → Mong đợi: `resultLinks` chứa `{kind:"RULE", ref:"AGT_AI_RULE@1"}` và `{kind:"SETUP", ref:"AGT_AI_SETUP@1"}`; log có `createdRefs` tương ứng.
  4. AI `POST /v1/rules/AGT_AI_RULE/versions/1/activate`.
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT` (playbook `DRAFT_RULE` không mở activate).
- Không được xảy ra: rule/setup do AI tạo ở trạng thái khác `DRAFT`.
- Dọn dẹp: xoá `AGT_AI_*`; `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT040_aiCreatedObjectsLinked` | **Agent phải viết trước** `AiJobLinkRecorderTest`.

### AGT-041 Job kết thúc giữa chừng: lời gọi sau đó bị chặn ngay
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.4 dừng; API-015 · Plan: P3 Task 8 (`moveStatus` trước rồi mới cancel)
- Vai trò: AI, OPERATOR
- Điều kiện trước: job `REVIEW_RUN` tạo qua API cho `run_agt_wf`, đã `RUNNING`; stub cancel `AGT-WM-CANCEL-DELAY` trả 200 sau 3 giây.
- Bước:
  1. AI gọi `GET /v1/runs/run_agt_wf` → 200.
  2. OPERATOR `POST /v1/ai-jobs/$job/stop` (chạy nền, không chờ).
  3. Ngay sau đó (trong lúc WireMock còn giữ request cancel), AI gọi `GET /v1/runs/run_agt_wf`.
     → Mong đợi: 403 `AI_JOB_NOT_RUNNING` (trạng thái đã chuyển `STOPPED` trước khi gọi cancel).
- Không được xảy ra: lời gọi AI còn qua trong khoảng chờ cancel.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT041_callsBlockedImmediatelyAfterStop` | **Agent phải viết trước** `AiJobStopCommandServiceTest#statusMovesBeforeCancel`.

### AGT-042 Lời gọi AI bị lỗi nghiệp vụ vẫn ghi log với status thật
- Ưu tiên: P2 · Loại: Reg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-016 · Plan: P3 Task 7
- Vai trò: AI
- Điều kiện trước: `New-AgtRunningJob aij_agt_err REVIEW_RUN @{runId='run_agt_wf'} 60`.
- Bước:
  1. AI `POST /v1/runs/run_agt_wf/reviews` với bằng chứng sai (`tradeNo = 25`).
     → Mong đợi: 400 `EVIDENCE_INVALID`.
  2. Đọc log.
     → Mong đợi: dòng mới có `status = 400`, `rejected = null` (guard cho qua, lỗi ở service), `createdRefs = []`; `usage.apiCalls` tăng 1.
- Không được xảy ra: log ghi `status = 200` cho lời gọi lỗi.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT042_logRecordsServiceErrorStatus`.

### AGT-043 Report do AI tạo được liên kết với job
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` API-014 (`resultLinks.REPORT`), P3 Task 7
- Vai trò: AI, ADMIN
- Điều kiện trước: run `run_agt_wf` ở trạng thái `DONE`; job `REVIEW_RUN` ở trạng thái `RUNNING`, target trỏ tới run đó.
- Bước:
  1. AI `POST /v1/runs/run_agt_wf/report` với `X-AI-Job-Id`.
     → Mong đợi: 200; report được lưu với `aiJobId` của job.
  2. ADMIN `GET /v1/ai-jobs/{id}`.
     → Mong đợi: `resultLinks` có `{kind:"REPORT", ref:<reportId>}`; call log có `createdRefs` là `REPORT:<reportId>`.
- Không được xảy ra: report được lưu nhưng thiếu result link.
- Tự động hoá: JUnit service test — `ReportCommandServiceTest.linksAiCreatedReportToItsJob`.

## 4. Callback, dừng và quá giờ

Body callback (định dạng `aiTaskCallbackService` của sdk-service; đối chiếu `toCallbackBody` khi code): `{ taskId, status: COMPLETED|FAILED|TIMEOUT|CANCELLED|BLOCKED_MCP|BLOCKED_CONFIG|FAILED_DEPENDENCY, result?, errorMessage? }`; kết quả JSON nằm ở `result.structuredOutput` (hoặc `result.output`). Fixture `cb-review-ok.json`, `cb-review-bad.json` ở 02 §40.

### AGT-050 Callback `COMPLETED` đúng schema → `SUCCEEDED`
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 4 · Plan: P3 Task 8
- Vai trò: `TRADE_BOT_SERVICE` client `ai-agent-mcrs` (`AGT_TOKEN_CALLBACK`)
- Điều kiện trước: job `REVIEW_RUN` của `run_agt_wf` tạo qua API, đang `RUNNING` (`$job`).
- Bước:
  1. `Send-Agt POST /v1/internal/ai-jobs/$job/callback $env:AGT_TOKEN_CALLBACK (Get-AgtFx 'cb-review-ok.json')`, trong đó `result.structuredOutput = {reviewId:"rev_x", verdictOpinion:"DISAGREE", headline:"Lỗ dồn vào biến động cao"}`.
     → Mong đợi: 200.
  2. `GET /v1/ai-jobs/$job` (VIEWER).
     → Mong đợi: `status = "SUCCEEDED"`, `result` bằng `structuredOutput` đã gửi, `finishedAt` có giá trị, `errorCode = null`.
  3. Tạo job `REVIEW_RUN` mới cho `run_agt_wf`.
     → Mong đợi: 202 (target đã được nhả).
- Không được xảy ra: job `SUCCEEDED` mà `result` rỗng.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT050_callbackCompletedSucceeds` | đã có trong plan: `AiJobCallbackCommandServiceTest`.

### AGT-051 Callback `COMPLETED` sai schema → `FAILED AI_RESULT_INVALID`, vẫn giữ kết quả thô
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 4 · Plan: P3 Task 8
- Vai trò: `AGT_TOKEN_CALLBACK`
- Điều kiện trước: `New-AgtRunningJob aij_agt_cb1 REVIEW_RUN @{runId='run_agt_wf'} 60`.
- Bước:
  1. Gửi callback `COMPLETED` với `structuredOutput = {reviewId:"rev_x", verdictOpinion:"MAYBE"}` (enum sai, thiếu `headline`; fixture `cb-review-bad.json`).
     → Mong đợi: 200.
  2. Đọc job.
     → Mong đợi: `status = "FAILED"`, `errorCode = "AI_RESULT_INVALID"`, `errorMessage` nêu trường sai (`verdictOpinion`, `headline`); DB còn lưu kết quả thô.
  3. Lặp với `result` không có cả `structuredOutput` lẫn `output`, và với `output` là chuỗi không phải JSON.
     → Mong đợi: `FAILED AI_RESULT_INVALID`.
- Không được xảy ra: job `SUCCEEDED` với kết quả sai schema; HTTP 500 khi `output` không phải JSON.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT051_callbackInvalidSchema` | đã có trong plan: `AiJobCallbackCommandServiceTest` (result sai schema → FAILED `AI_RESULT_INVALID`).

### AGT-052 Callback trạng thái lỗi của agent → `FAILED AGENT_<status>`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.3 bước 4 · Plan: P3 Task 8
- Vai trò: `AGT_TOKEN_CALLBACK`
- Điều kiện trước: 6 job `RUNNING` `aij_agt_s1..s6` (`targetKey` khác nhau).
- Bước:
  1. Gửi callback lần lượt `FAILED`, `TIMEOUT`, `CANCELLED`, `BLOCKED_MCP`, `BLOCKED_CONFIG`, `FAILED_DEPENDENCY` kèm `errorMessage = "agt lỗi"`.
     → Mong đợi: mỗi job `FAILED`, `errorCode` lần lượt `AGENT_FAILED`, `AGENT_TIMEOUT`, `AGENT_CANCELLED`, `AGENT_BLOCKED_MCP`, `AGENT_BLOCKED_CONFIG`, `AGENT_FAILED_DEPENDENCY`; `errorMessage` giữ nội dung agent gửi.
  2. Gửi `status = "FOO"`.
     → Mong đợi: 400 `PARAM_INVALID`; job không đổi.
- Không được xảy ra: `TIMEOUT` của agent làm job thành `TIMED_OUT` (trạng thái này chỉ do runner quá giờ của trade-bot đặt).
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT052_callbackAgentFailureCodes` | **Agent phải viết trước** bảng tham số hoá 6 trạng thái.

### AGT-053 Callback tới khi job còn `QUEUED` (agent nhanh hơn runner)
- Ưu tiên: P0 · Loại: Int · Chạy với: Testcontainers Mongo, WireMock
- Loại chạy: repo
- Spec: `aijob.md` §13.3 · Plan: P3 Review Focus 1, Task 6, Task 8
- Vai trò: SERVICE `ai-agent-mcrs`
- Điều kiện trước: stub start giữ response 2 giây; trong lúc đó test gửi callback.
- Bước:
  1. Tạo job, chờ WireMock nhận request start, gửi callback `COMPLETED` hợp lệ trước khi WireMock trả.
     → Mong đợi: callback 200; job `SUCCEEDED`.
  2. Cho WireMock trả `taskId`.
     → Mong đợi: runner không ghi đè sang `RUNNING`; `status`, `finishedAt` không đổi (`agentTaskId` có thể được ghi bổ sung).
  3. Insert trực tiếp một job `QUEUED` chưa được claim, gửi callback `COMPLETED`.
     → Mong đợi: job `SUCCEEDED`; runner vòng sau bỏ qua job này.
- Không được xảy ra: job quay lại `RUNNING` sau khi đã kết thúc; `deadlineAt` bị đặt cho job đã xong.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT053_callbackBeforeRunnerMarksRunning` | đã có trong plan: `AiJobRunnerTest` (callback trước khi runner ghi RUNNING → không ghi đè), `AiJobCallbackCommandServiceTest` (callback khi QUEUED → SUCCEEDED).

### AGT-054 Callback sau `STOPPED`/`TIMED_OUT` chỉ lưu `lateResult`; callback lặp không đổi gì
- Ưu tiên: P0 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 dừng và quá giờ · Plan: P3 Task 8
- Vai trò: `AGT_TOKEN_CALLBACK`
- Điều kiện trước: seed `aij_agt_late1` `STOPPED`, `aij_agt_late2` `TIMED_OUT`, `aij_agt_late3` `SUCCEEDED` (`finishedAt` cố định).
- Bước:
  1. Callback `COMPLETED` hợp lệ cho `aij_agt_late1` và `aij_agt_late2`.
     → Mong đợi: 200; trạng thái không đổi; `lateResult` chứa kết quả; `finishedAt`, `errorCode` không đổi.
  2. Callback `FAILED`, rồi `COMPLETED` với kết quả khác, cho `aij_agt_late3`.
     → Mong đợi: cả hai 200; `aij_agt_late3` vẫn `SUCCEEDED`, `result` giữ bản cũ.
  3. Callback cho `aij_khong_co`.
     → Mong đợi: 404 `AI_JOB_NOT_FOUND` (AGT-Q8).
- Không được xảy ra: callback muộn làm job `STOPPED` thành `SUCCEEDED`.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT054_lateAndRepeatedCallbacks` | đã có trong plan: `AiJobCallbackCommandServiceTest` (callback sau STOPPED → chỉ lưu `lateResult`).

### AGT-055 Chỉ client `ai-agent-mcrs` gọi được callback
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `aijob.md` §13.4 endpoint callback (kiểm `azp`, không nằm trong `public-routes`) · Plan: P3 Task 8
- Vai trò: không token, VIEWER, OPERATOR, ADMIN, AI, SERVICE job-service, SERVICE ai-agent-mcrs
- Điều kiện trước: `New-AgtRunningJob aij_agt_cbsec REVIEW_RUN @{runId='run_agt_wf'} 60`.
- Bước:
  1. Gửi callback `COMPLETED` hợp lệ lần lượt với từng vai trò.
     → Mong đợi: không token 401; VIEWER/OPERATOR/ADMIN/AI 403; `AGT_TOKEN_JOB` (role SERVICE, `azp` khác) 403 `AI_JOB_CALLBACK_FORBIDDEN`; `AGT_TOKEN_CALLBACK` 200.
  2. Sau mỗi lần không phải 200, đọc job.
     → Mong đợi: vẫn `RUNNING`.
- Không được xảy ra: service account khác có role SERVICE đóng được job.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT055_callbackAzpCheck` | đã có trong plan: `AiJobCallbackCommandServiceTest` (`azp=job-service` → 403), `AiJobCallbackInternalControllerTest`.

### AGT-056 Dừng job: chuyển `STOPPED`, gọi cancel, huỷ run `QUEUED` của job
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật, WireMock, P2
- Loại chạy: local
- Spec: `aijob.md` §13.4 dừng; API-015 · Plan: P3 Task 8
- Vai trò: `TRADE_BOT_OPERATOR`
- Điều kiện trước: job `EXPLORE_IDEA` do ADMIN tạo qua API, `RUNNING`, `agentTaskId = "task_agt_1"`; seed 2 run `QUEUED` có `aiJobId = $job`, 1 run `QUEUED` không có `aiJobId`, 1 run `RUNNING` có `aiJobId = $job`; stub `AGT-WM-CANCEL-OK`.
- Bước:
  1. `Send-Agt POST /v1/ai-jobs/$job/stop $env:AGT_TOKEN_OPERATOR`.
     → Mong đợi: 200; `data` là job đã `STOPPED` (AGT-Q6).
  2. Đọc job.
     → Mong đợi: `status = "STOPPED"`, `finishedAt` có giá trị.
  3. `Get-AgtWmRequests 'POST' '/ai-agent-mcrs/v1/internal/sdk/tasks/runs/task_agt_1/cancel'`.
     → Mong đợi: đúng 1 request.
  4. Đọc 4 run.
     → Mong đợi: 2 run `QUEUED` của job sang `CANCELLED`; run `QUEUED` không có `aiJobId` vẫn `QUEUED`; run `RUNNING` giữ nguyên (chỉ huỷ `QUEUED`).
  5. Dừng lại lần nữa.
     → Mong đợi: 409 `AI_JOB_ALREADY_FINISHED`.
  6. Dừng một job `QUEUED` chưa có `agentTaskId` (seed trực tiếp).
     → Mong đợi: 200; `STOPPED`; WireMock không nhận cancel.
- Không được xảy ra: huỷ run không thuộc job; gọi cancel với `taskId` null.
- Dọn dẹp: `Reset-AgtJobs`; xoá run seed.
- Tự động hoá: JUnit E2E — `AGT056_stopCancelsAgentAndQueuedRuns` | đã có trong plan: `AiJobStopCommandServiceTest` (stop gọi cancel + huỷ 2 run QUEUED; stop job đã xong → 409).

### AGT-057 Cancel bên agent lỗi không chặn việc dừng
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.4 · Plan: P3 Task 6 (cancel 404 → bỏ qua), Task 8 (lỗi chỉ log WARN)
- Vai trò: OPERATOR
- Điều kiện trước: hai job `RUNNING` có `agentTaskId`; stub cancel lần lượt `404` và `503`.
- Bước:
  1. Dừng job thứ nhất (cancel 404).
     → Mong đợi: 200; `STOPPED`; log service không có ERROR.
  2. Dừng job thứ hai (cancel 503).
     → Mong đợi: 200; `STOPPED`; log WARN có `jobId` và mã lỗi agent.
- Không được xảy ra: API dừng trả 5xx; job kẹt `RUNNING` vì agent lỗi.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT057_stopToleratesCancelFailure` | **Agent phải viết trước** `AiJobStopCommandServiceTest#cancelFailureOnlyWarns`.

### AGT-058 Quyền dừng job
- Ưu tiên: P1 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: API-015 (`TRADE_BOT_OPERATOR`) · Plan: P3 Task 8
- Vai trò: không token, VIEWER, OPERATOR2, AI
- Điều kiện trước: job `RUNNING` do OPERATOR A tạo.
- Bước:
  1. Dừng bằng không token, VIEWER, AI (kèm header của chính job).
     → Mong đợi: 401, 403, 403; job vẫn `RUNNING`.
  2. Dừng bằng `AGT_TOKEN_OPERATOR2` (không phải người tạo).
     → Mong đợi: 200 (spec không giới hạn theo người tạo; ghi lại nếu code chặn).
  3. `POST /v1/ai-jobs/aij_khong_co/stop` (OPERATOR).
     → Mong đợi: 404 `AI_JOB_NOT_FOUND` (AGT-Q3).
- Không được xảy ra: VIEWER hoặc AI dừng được job.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT058_stopPermissions`.

### AGT-059 Runner quá giờ chuyển job `RUNNING` quá `deadlineAt` sang `TIMED_OUT`
- Ưu tiên: P0 · Loại: Bnd · Chạy với: Testcontainers Mongo, WireMock, clock giả
- Loại chạy: repo (chạy `local` được bằng cách seed `deadlineAt` quá khứ và chờ tối đa 70 giây)
- Spec: `aijob.md` §13.4 · Plan: P3 Task 8 (`AiJobTimeoutRunner`)
- Vai trò: không (runner)
- Điều kiện trước: job A `RUNNING` `deadlineAt = now − 1s`; job B `RUNNING` `deadlineAt = now + 60s`; job C `QUEUED` (không có `deadlineAt`); job D `SUCCEEDED` `deadlineAt` quá khứ; job A có 1 run `QUEUED` mang `aiJobId`.
- Bước:
  1. Chạy một vòng runner.
     → Mong đợi: A `TIMED_OUT`, `finishedAt` có giá trị; WireMock nhận cancel cho task của A; run `QUEUED` của A `CANCELLED`. B, C, D không đổi.
  2. AI gọi API với `X-AI-Job-Id = A`.
     → Mong đợi: 403 `AI_JOB_NOT_RUNNING`.
  3. Tăng clock thêm 61 giây, chạy vòng nữa.
     → Mong đợi: B `TIMED_OUT`.
- Không được xảy ra: job `QUEUED` hoặc đã kết thúc bị chuyển `TIMED_OUT`.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT059_timeoutRunner` | đã có trong plan: `AiJobTimeoutRunnerTest`.

### AGT-060 Callback và dừng cùng lúc: trạng thái cuối nhất quán
- Ưu tiên: P1 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `aijob.md` §13.4 · Plan: P3 Task 4 (`moveStatus` có điều kiện `from`), Task 8
- Vai trò: SERVICE `ai-agent-mcrs`, OPERATOR
- Điều kiện trước: 50 job `RUNNING`.
- Bước:
  1. Với mỗi job, gửi đồng thời callback `COMPLETED` hợp lệ và `POST /stop`.
     → Mong đợi: mỗi job kết thúc đúng một trạng thái; nếu `STOPPED` thì kết quả nằm ở `lateResult`; nếu `SUCCEEDED` thì stop trả 409 `AI_JOB_ALREADY_FINISHED` và không gọi cancel.
- Không được xảy ra: job `SUCCEEDED` nhưng run của nó bị huỷ; `finishedAt` bị ghi hai lần khác nhau.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT060_callbackStopRace` | **Agent phải viết trước**.

### AGT-061 STOMP phản ánh việc dừng và quá giờ
- Ưu tiên: P2 · Loại: Int · Chạy với: Testcontainers Mongo, client STOMP
- Loại chạy: repo
- Spec: API-017 · Plan: P3 Task 8, Task 9
- Vai trò: VIEWER (subscribe)
- Điều kiện trước: client subscribe `/topic/ai-jobs` và `/topic/ai-jobs.{jobId}`.
- Bước:
  1. Dừng job.
     → Mong đợi: `/topic/ai-jobs.{jobId}` nhận `{kind:"STATUS", status:"STOPPED"}`; `/topic/ai-jobs` nhận `{id, type, status:"STOPPED", targetKey}`.
  2. Cho job khác quá giờ.
     → Mong đợi: hai topic nhận `TIMED_OUT`.
- Không được xảy ra: thiếu sự kiện kết thúc làm chip trên giao diện kẹt "đang chạy".
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT061_stompOnStopAndTimeout`.

## 5. Review AI có bằng chứng (API-002)

Body review chuẩn `Get-AgtFx 'review-ok.json'` (02 §40):
- `summary`;
- `sections.weaknesses[0] = {id:"w1", text, evidence:[{type:"LOSS_GROUP", label:"volRegime = HIGH", count:8, params:{dimension:"volRegime", bucket:"HIGH"}}]}`;
- `sections.strengths[0]` với `TRADES_FILTER {instrumentId: A, exitReason: "SL"}`, `count: 12`;
- `sections.lossCauses[0]` với `TRADE {instrumentId: A, tradeNo: 5}`;
- `sections.suggestions[0]` với `WINDOW {windowIndex: 2}`, `INSTRUMENT {instrumentId: B}`, `CHART_RANGE {instrumentId: A, tf: "H1", from: "2026-11-01T00:00:00Z", to: "2026-11-02T00:00:00Z"}`.

### AGT-070 AI tạo review hợp lệ, phiên bản tăng theo run
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `discussion.md` API-002; `FE` REQ-022 · Plan: P3 Task 1
- Vai trò: `TRADE_BOT_AI`
- Điều kiện trước: `New-AgtRunningJob aij_agt_rev REVIEW_RUN @{runId='run_agt_wf'} 60`; `run_reviews` rỗng.
- Bước:
  1. `Send-AgtAi POST /v1/runs/run_agt_wf/reviews aij_agt_rev (Get-AgtFx 'review-ok.json')`.
     → Mong đợi: 201; `data.id` tiền tố `rev_`; `data.version = 1`; `data.runId = "run_agt_wf"`; `data.author.type = "AI"`; `data.sections` giữ nguyên `id` `w1`, `s1`…; DB có `aiJobId = "aij_agt_rev"`.
  2. Gửi lại cùng body.
     → Mong đợi: 201; `version = 2`.
  3. Đọc job (ADMIN).
     → Mong đợi: `resultLinks` có 2 phần tử `kind = "REVIEW"`.
  4. `Invoke-AgtMongo "printjson(d.run_reviews.getIndexes())"`.
     → Mong đợi: unique `{runId: 1, version: -1}`.
- Không được xảy ra: `version` trùng; `author.type` khác `AI`.
- Dọn dẹp: giữ cho AGT-075.
- Tự động hoá: JUnit E2E — `AGT070_aiCreatesVersionedReview` | **Agent phải viết trước** `RunReviewControllerTest#createIncrementsVersion`.

### AGT-071 Bằng chứng sai → `400 EVIDENCE_INVALID` với đường dẫn trường, không lưu một phần
- Ưu tiên: P0 · Loại: Neg · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `discussion.md` API-002 (server PHẢI kiểm `params`) · Plan: P3 Review Focus 4, Task 1 (`EvidenceValidator`)
- Vai trò: AI
- Điều kiện trước: như AGT-070; ghi số document `run_reviews` trước bước 1 (`$n0`).
- Bước:
  1. Gửi review với từng bằng chứng sai sau, mỗi lần một ca, đặt ở `sections.weaknesses[0].evidence[1]`:

     | Ca | Bằng chứng | Lý do |
     |---|---|---|
     | a | `LOSS_GROUP {dimension:"volRegime", bucket:"EXTREME"}` | bucket không có |
     | b | `LOSS_GROUP {dimension:"moonPhase", bucket:"FULL"}` | dimension lạ |
     | c | `LOSS_GROUP {dimension:"volRegime", bucket:"HIGH"}`, `count: 9` | count lệch (thật 8) |
     | d | `TRADES_FILTER {instrumentId: A, exitReason:"SL"}`, `count: 11` | count lệch (thật 12) |
     | e | `TRADES_FILTER {instrumentId: A, foo:"bar"}` | khoá lọc lạ |
     | f | `TRADES_FILTER {instrumentId: A, volRegime:"LOW"}` | 0 lệnh khớp (lệnh `LOW` đều thuộc B) |
     | g | `TRADE {instrumentId: A, tradeNo: 25}` | lệnh không tồn tại |
     | h | `TRADE {instrumentId: B, tradeNo: 17}` | lệnh không tồn tại |
     | i | `WINDOW {windowIndex: 3}` | ngoài `perWindow` |
     | j | `INSTRUMENT {instrumentId: "BINANCE_UM:BTCUSDT"}` | ngoài universe |
     | k | `CHART_RANGE {instrumentId: A, tf:"H1", from: X, to: X}` | `from` không nhỏ hơn `to` |
     | l | `CHART_RANGE {instrumentId: A, tf:"M7", …}` | khung không hợp lệ |
     | m | `{type:"FOO", params:{}}` | loại lạ |

     → Mong đợi: mỗi ca 400 `EVIDENCE_INVALID`; `data.errors[0].field` bắt đầu bằng `sections.weaknesses[0].evidence[1].` (ca a: `….params.bucket`; ca c: `….count`; ca g: `….params.tradeNo`; ca i: `….params.windowIndex`; ca m: `….type`).
  2. Gửi một review có hai bằng chứng sai cùng lúc (ca a ở `weaknesses[0].evidence[0]`, ca g ở `lossCauses[0].evidence[0]`).
     → Mong đợi: 400; `data.errors` đủ 2 phần tử với 2 đường dẫn.
  3. Đếm `run_reviews`.
     → Mong đợi: vẫn `$n0`.
- Không được xảy ra: lưu review rồi mới báo lỗi; chỉ báo lỗi đầu tiên.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT071_evidenceValidation` | đã có trong plan: Task 1 Step 1 (mỗi type một ca sai, nhiều lỗi cùng lúc); **Agent phải viết trước** bản HTTP cho ca e, f, h, k, l.

### AGT-072 Review cho run chưa `DONE` → `422 RUN_NOT_DONE`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-002 · Plan: P3 Task 1
- Vai trò: AI
- Điều kiện trước: job `REVIEW_RUN` `RUNNING` seed trực tiếp với `target.runId = run_agt_running` (bỏ qua kiểm tra lúc tạo).
- Bước:
  1. AI `POST /v1/runs/run_agt_running/reviews` body tối thiểu không có bằng chứng.
     → Mong đợi: 422 `RUN_NOT_DONE`.
  2. AI `POST /v1/runs/run_khong_co/reviews` với job có target `run_khong_co`.
     → Mong đợi: 404 `RUN_NOT_FOUND`.
- Không được xảy ra: review cho run chưa có kết quả.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT072_reviewRequiresDoneRun`.

### AGT-073 Validate cấu trúc review
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-002 · Plan: P3 Task 1
- Vai trò: AI
- Điều kiện trước: như AGT-070.
- Bước:
  1. Gửi lần lượt: thiếu `summary`; thiếu hẳn `sections`; phần tử thiếu `text`; mục lạ `sections.foo`; hai phần tử trùng `id` `w1`.
     → Mong đợi: 400 (`PARAM_INVALID` hoặc `EVIDENCE_INVALID`) có `field` đúng chỗ.
  2. Gửi review có mục `weaknesses` không kèm bằng chứng nào.
     → Mong đợi: 400 `EVIDENCE_INVALID`, `field = "sections.weaknesses[0].evidence"` (AGT-Q10). Tương tự với `lossCauses`. Mục `strengths` hoặc `suggestions` không có bằng chứng vẫn được nhận (201).
- Không được xảy ra: HTTP 500.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT073_reviewStructureValidation`.

### AGT-074 Người dùng không tạo được review
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-002 (chỉ agent) · Plan: P3 Task 1
- Vai trò: không token, VIEWER, OPERATOR, ADMIN, SERVICE
- Điều kiện trước: không.
- Bước:
  1. Gửi `review-ok.json` tới `POST /v1/runs/run_agt_wf/reviews` với từng vai trò.
     → Mong đợi: 401 / 403 / 403 / 403 / 403.
  2. AI không header.
     → Mong đợi: 403 `AI_JOB_NOT_RUNNING`.
- Không được xảy ra: review được tạo qua API này bởi người dùng.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT074_reviewWriteAiOnly`.

### AGT-075 Đọc danh sách review và bản mới nhất
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-002 · Plan: P3 Task 1
- Vai trò: VIEWER, AI
- Điều kiện trước: sau AGT-070 (2 phiên bản cho `run_agt_wf`).
- Bước:
  1. `GET /v1/runs/run_agt_wf/reviews` (VIEWER).
     → Mong đợi: 200; 2 phần tử, `version` giảm dần.
  2. `GET /v1/runs/run_agt_wf/reviews/latest`.
     → Mong đợi: 200; `version = 2`.
  3. `GET /v1/runs/run_agt_q/reviews/latest`.
     → Mong đợi: 404 `REVIEW_NOT_FOUND`.
  4. `GET /v1/runs/run_agt_q/reviews`.
     → Mong đợi: 200, danh sách rỗng.
  5. AI với job `REVIEW_RUN` của `run_agt_wf` đọc `GET /v1/runs/run_agt_wf/reviews/latest`.
     → Mong đợi: 200 (mẫu `/v1/runs/{target.runId}/reviews**`).
- Không được xảy ra: `latest` trả bản cũ.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT075_readReviews`.

### AGT-076 Hai review song song cho cùng run không trùng `version`
- Ưu tiên: P2 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `discussion.md` API-002 · Plan: P3 Task 1 (index unique `{runId, version}`)
- Vai trò: AI
- Điều kiện trước: job `RUNNING`.
- Bước:
  1. Gửi 10 review song song.
     → Mong đợi: các lần thành công có `version` liên tục `{1..k}`, không trùng; lần nào đụng unique thì retry hoặc trả 409 rõ ràng; không có 500.
- Không được xảy ra: `DuplicateKeyException` lọt ra thành 500.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT076_parallelReviewVersions` | **Agent phải viết trước**.

### AGT-077 Số liệu bằng chứng khớp loss-analysis và trades của P2
- Ưu tiên: P1 · Loại: Reg · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `FE` REQ-022 (bằng chứng bấm được, mở đúng danh sách lệnh) · Plan: P3 Task 1; P2 Task 6–8
- Vai trò: VIEWER
- Điều kiện trước: sau AGT-070.
- Bước:
  1. `GET '/v1/runs/run_agt_wf/loss-analysis?dims=volRegime'`.
     → Mong đợi: bucket `HIGH` 8 lệnh thua, `MID` 8, `LOW` 4.
  2. `GET '/v1/runs/run_agt_wf/trades?instrumentId=BINANCE_UM:AGTAUSDT&exitReason=SL'`.
     → Mong đợi: tổng 12 lệnh.
  3. So với `count` trong review đã lưu.
     → Mong đợi: trùng (8 và 12).
- Không được xảy ra: validator đếm khác API mà giao diện dùng để mở bằng chứng.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT077_evidenceCountsMatchP2Apis`.

## 6. Luồng thảo luận (API-003)

### AGT-080 OPERATOR mở luồng gắn vào các loại anchor
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003; `FE` REQ-023 · Plan: P3 Task 2
- Vai trò: `TRADE_BOT_OPERATOR`
- Điều kiện trước: review của `run_agt_wf` có mục `w1` (AGT-070, `$revId`).
- Bước:
  1. Tạo 6 luồng `POST /v1/threads` với `runId = run_agt_wf`, `body = "Vì sao lỗ nhiều ở đây?"` và anchor lần lượt: `{type:"RUN", ref:"run_agt_wf"}`, `{type:"REVIEW_ITEM", ref:"$revId#w1"}`, `{type:"LOSS_GROUP", ref:"volRegime=HIGH"}`, `{type:"TRADE", ref:"BINANCE_UM:AGTAUSDT#5"}`, `{type:"WINDOW", ref:"2"}`, `{type:"INSTRUMENT", ref:"BINANCE_UM:AGTBUSDT"}` (định dạng `ref` đối chiếu Task 2 khi code).
     → Mong đợi: mỗi lần 201; `status = "AWAITING_AI"`; `setupCode = "AGT_SELL"` (lấy từ run); `messages[0].author.type = "USER"`, `author.id` là operator.
  2. Tạo luồng với: `TRADE` `tradeNo` 25; `WINDOW` 3; `LOSS_GROUP` bucket `EXTREME`; `type = "FOO"`; `runId = run_khong_co`; `body` rỗng.
     → Mong đợi: bốn ca anchor sai (`tradeNo` 25, `WINDOW` 3, bucket `EXTREME`, `type` lạ) trả 400 `EVIDENCE_INVALID` với `field` bắt đầu bằng `anchor.` (AGT-Q4); `runId` không tồn tại trả 404 `RUN_NOT_FOUND`; `body` rỗng trả 400 `PARAM_INVALID`. Không luồng nào được tạo.
  3. `Invoke-AgtMongo "printjson(d.discussion_threads.getIndexes())"`.
     → Mong đợi: `{runId:1, status:1}`, `{setupCode:1, status:1}`, `{status:1, updatedAt:1}`.
- Không được xảy ra: luồng gắn vào lệnh không tồn tại.
- Dọn dẹp: giữ cho các case sau.
- Tự động hoá: JUnit E2E — `AGT080_createThreadsWithAnchors` | **Agent phải viết trước** `DiscussionThreadControllerTest#anchorValidation`.

### AGT-081 Bảng chuyển trạng thái luồng
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003 · Plan: P3 Task 2
- Vai trò: OPERATOR, AI
- Điều kiện trước: luồng `RUN` từ AGT-080 (`$thr`, `AWAITING_AI`); `New-AgtRunningJob aij_agt_rep REPLY_THREADS @{threadIds=@($thr)} 80`.
- Bước:
  1. AI `POST /v1/threads/$thr/messages` với `body = "Lỗ dồn vào biến động cao"` và `assessment = {supported:[{text:"8/16 lệnh HIGH thua", evidence:[LOSS_GROUP HIGH count 8]}], notSupported:[]}`.
     → Mong đợi: 2xx; `status = "AI_REPLIED"`; tin cuối `author.type = "AI"`, có `assessment`; `aiJobIds` của luồng chứa `aij_agt_rep`.
  2. OPERATOR gửi `{"body":"Còn năm 2026?"}`.
     → Mong đợi: `AWAITING_AI`.
  3. OPERATOR `POST /v1/threads/$thr/resolve` `{"conclusion":"Thêm bộ lọc VOL_REGIME loại HIGH"}`.
     → Mong đợi: `RESOLVED`; `conclusion` lưu; tạo một note (AGT-085).
  4. OPERATOR gửi tin vào luồng `RESOLVED`.
     → Mong đợi: 409 `THREAD_INVALID_STATE`.
  5. AI gửi tin vào luồng `RESOLVED`.
     → Mong đợi: 409 `THREAD_INVALID_STATE`.
  6. Resolve lần nữa.
     → Mong đợi: 409 `THREAD_INVALID_STATE`.
  7. OPERATOR `POST /v1/threads/$thr/reopen`.
     → Mong đợi: `AWAITING_AI`; note đã tạo vẫn còn; ghi lại `conclusion` được giữ hay xoá.
  8. Reopen luồng đang `AWAITING_AI`.
     → Mong đợi: 409 `THREAD_INVALID_STATE`.
  9. Resolve một luồng `AWAITING_AI` chưa có tin AI.
     → Mong đợi: được phép (`RESOLVED`); người dùng có thể tự kết luận.
- Không được xảy ra: tin AI làm luồng về `AWAITING_AI`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT081_threadStateMachine` | đã có trong plan: Task 2 Step 1 (chuyển trạng thái đúng bảng; tin USER vào RESOLVED → 409).

### AGT-082 Chỉ AI được gửi `assessment`
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003 · Plan: P3 Task 2
- Vai trò: OPERATOR, AI
- Điều kiện trước: luồng `AWAITING_AI` `$thr2`; job `REPLY_THREADS` cho `$thr2`.
- Bước:
  1. OPERATOR gửi tin có `assessment`.
     → Mong đợi: 400 `ASSESSMENT_AI_ONLY`; luồng không có tin mới.
  2. AI gửi `assessment` có bằng chứng sai (`TRADE tradeNo 25`).
     → Mong đợi: 400 `EVIDENCE_INVALID`, `field` bắt đầu bằng `assessment.supported[0].evidence[0]`.
  3. AI gửi `assessment` hợp lệ.
     → Mong đợi: 2xx.
- Không được xảy ra: người dùng giả danh nhận định của AI.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT082_assessmentAiOnly` | đã có trong plan: Task 2 Step 1 (USER gửi `assessment` → 400).

### AGT-083 `GET /threads/awaiting-ai` trả đủ ngữ cảnh
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003 · Plan: P3 Task 2
- Vai trò: VIEWER, OPERATOR, AI
- Điều kiện trước: ít nhất 2 luồng `AWAITING_AI`, 1 `AI_REPLIED`, 1 `RESOLVED`; setup `AGT_SELL` có 12 note (`$agtNotes`).
- Bước:
  1. AI (job `REPLY_THREADS` `scope: ALL_AWAITING`) `GET /v1/threads/awaiting-ai`.
     → Mong đợi: 200; chỉ luồng `AWAITING_AI`; mỗi phần tử có tóm tắt run (`runId`, setup, `mode`, chỉ số chính), anchor đã giải nghĩa (ví dụ lệnh `#5` kèm `entryTime`, `r`, `exitReason`), toàn bộ `messages`, 10 note mới nhất của setup (không phải 12).
  2. VIEWER và OPERATOR gọi.
     → Mong đợi: 200, cùng dữ liệu.
  3. Không token.
     → Mong đợi: 401.
- Không được xảy ra: luồng `RESOLVED`/`AI_REPLIED` lẫn vào; thiếu ngữ cảnh buộc AI gọi thêm nhiều API.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT083_awaitingAiContext` | đã có trong plan: Task 2 Step 1 (awaiting-ai chỉ trả luồng chờ, kèm ngữ cảnh).

### AGT-084 Đọc, lọc luồng và quyền từng endpoint
- Ưu tiên: P1 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003 · Plan: P3 Task 2 (VIEWER đọc; OPERATOR tạo/resolve/reopen; tin nhắn OPERATOR hoặc AI)
- Vai trò: không token, VIEWER, OPERATOR, ADMIN, AI
- Điều kiện trước: luồng từ AGT-080.
- Bước:
  1. VIEWER `GET '/v1/threads?runId=run_agt_wf'`, `GET '/v1/threads?setupCode=AGT_SELL&status=AWAITING_AI'`, `GET /v1/threads/$thr`.
     → Mong đợi: 200; lọc đúng; `page` từ 0.
  2. Kiểm ma trận quyền:

     | Endpoint | không token | VIEWER | OPERATOR | ADMIN | AI (job hợp lệ) |
     |---|---|---|---|---|---|
     | `POST /v1/threads` | 401 | 403 | 201 | 201 | 403 |
     | `POST /v1/threads/{id}/messages` | 401 | 403 | 2xx | 2xx | 2xx |
     | `POST /v1/threads/{id}/resolve` | 401 | 403 | 200 | 200 | 403 |
     | `POST /v1/threads/{id}/reopen` | 401 | 403 | 200 | 200 | 403 |
     | `GET /v1/threads/awaiting-ai` | 401 | 200 | 200 | 200 | 200 |

     → Mong đợi: như bảng.
  3. `GET /v1/threads/thr_khong_co`.
     → Mong đợi: 404 (`THREAD_NOT_FOUND`).
- Không được xảy ra: AI tự resolve luồng.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT084_threadPermissions` | đã có trong plan: Task 2 Step 1 (401/403/2xx từng endpoint).

### AGT-085 Resolve tạo note cho setup
- Ưu tiên: P0 · Loại: Int · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003, API-004 · Plan: P3 Task 2, Task 3 (`createFromThread`)
- Vai trò: OPERATOR
- Điều kiện trước: luồng `AWAITING_AI` `$thr3` của `run_agt_wf`.
- Bước:
  1. Resolve `$thr3` với `conclusion = "Giữ setup, theo dõi thêm"`.
     → Mong đợi: 200.
  2. `GET /v1/setups/AGT_SELL/notes` (VIEWER).
     → Mong đợi: note mới nhất có `conclusion` đúng, `runId = "run_agt_wf"`, `threadId = $thr3`, `createdBy.id` là operator, `createdBy.type = "USER"`.
  3. Resolve luồng khác với `conclusion` rỗng.
     → Mong đợi: 400 `PARAM_INVALID` (`field = "conclusion"`); luồng giữ trạng thái cũ.
- Không được xảy ra: resolve thành công mà không có note; một lần resolve tạo 2 note.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT085_resolveCreatesNote` | đã có trong plan: Task 2 Step 1 (resolve tạo note).

### AGT-086 Bộ đếm luồng chờ AI theo setup
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `FE` REQ-023 (badge) · Plan: P3 Task 2 (`ThreadAwaitingCounter`)
- Vai trò: VIEWER
- Điều kiện trước: biết số luồng `AWAITING_AI` của `AGT_SELL` (`$k`).
- Bước:
  1. Đọc bộ đếm qua endpoint Task 2 công bố.
     → Mong đợi: bằng `$k`.
  2. Tạo 1 luồng mới, AI trả lời 1 luồng khác.
     → Mong đợi: bộ đếm vẫn `$k`.
- Không được xảy ra: bộ đếm tính cả luồng `AI_REPLIED`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT086_awaitingCounter`.

### AGT-087 Job `REPLY_THREADS` từ đầu tới cuối với 2 luồng
- Ưu tiên: P1 · Loại: Int · Chạy với: Mongo thật, WireMock
- Loại chạy: local
- Spec: `aijob.md` §13.4; `discussion.md` API-003 · Plan: P3 Task 2, 5, 6, 8
- Vai trò: OPERATOR, AI, SERVICE `ai-agent-mcrs`
- Điều kiện trước: 2 luồng `AWAITING_AI` `$ta`, `$tb`; stub start OK.
- Bước:
  1. OPERATOR tạo `REPLY_THREADS` `{threadIds:[$ta,$tb]}`.
     → Mong đợi: `RUNNING` trong 6 giây.
  2. AI `GET /v1/threads/awaiting-ai`, trả lời `$ta`, không trả lời `$tb`.
     → Mong đợi: `$ta` `AI_REPLIED`; `$tb` `AWAITING_AI`.
  3. Callback `COMPLETED` `{replied:[$ta], skipped:[{threadId:$tb, reason:"thiếu dữ liệu năm 2026"}]}`.
     → Mong đợi: job `SUCCEEDED`; `resultLinks` có `{kind:"THREAD", ref:$ta}`.
  4. Callback cho một job khác với `skipped:[{threadId:$tb}]` (thiếu `reason`).
     → Mong đợi: `FAILED AI_RESULT_INVALID`.
- Không được xảy ra: luồng ngoài target bị trả lời.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT087_replyThreadsJobFlow`.

### AGT-088 Nội dung tin nhắn: ký tự đặc biệt và giới hạn độ dài
- Ưu tiên: P2 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-003 · Plan: P3 Task 2
- Vai trò: OPERATOR
- Điều kiện trước: luồng `AWAITING_AI`.
- Bước:
  1. Gửi `body` chứa tiếng Việt có dấu, emoji, `<script>alert(1)</script>`, xuống dòng.
     → Mong đợi: 2xx; đọc lại nguyên văn (giao diện chịu trách nhiệm hiển thị an toàn).
  2. Gửi `body` 20 000 ký tự.
     → Mong đợi: 400 `PARAM_OUT_OF_RANGE`, `field = "body"`, `allowed` chứa 4000 (AGT-Q11). Gửi đúng 4000 ký tự → 2xx.
  3. Resolve với `conclusion` 2001 ký tự; tạo AI job với `note` 1001 ký tự.
     → Mong đợi: cả hai 400 `PARAM_OUT_OF_RANGE` (`field` lần lượt `conclusion`, `note`); đúng 2000 và 1000 ký tự → 2xx.
- Không được xảy ra: HTTP 500; mất dấu tiếng Việt.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT088_messageBodyBoundaries`.

### AGT-089 Hai tin gửi đồng thời không làm mất tin
- Ưu tiên: P2 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `discussion.md` API-003 · Plan: P3 Task 2
- Vai trò: OPERATOR, AI
- Điều kiện trước: luồng `AWAITING_AI`.
- Bước:
  1. Gửi song song 1 tin AI và 1 tin OPERATOR.
     → Mong đợi: luồng có đủ 2 tin mới; `status` khớp tin cuối theo `createdAt`.
- Không được xảy ra: ghi đè mảng `messages` làm mất một tin.
- Dọn dẹp: Testcontainers tự huỷ.
- Tự động hoá: JUnit E2E — `AGT089_concurrentMessages` | **Agent phải viết trước**.

## 7. Ghi chú setup (API-004)

### AGT-090 Đọc ghi chú; AI đọc được
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-004 · Plan: P3 Task 3
- Vai trò: VIEWER, AI
- Điều kiện trước: `AGT_SELL` có note từ AGT-085; job `REVIEW_RUN` `RUNNING`.
- Bước:
  1. VIEWER `GET /v1/setups/AGT_SELL/notes`.
     → Mong đợi: 200; `createdAt` giảm dần; có phân trang.
  2. AI `GET /v1/setups/AGT_SELL/notes` kèm header.
     → Mong đợi: 200.
  3. `GET /v1/setups/KHONG_CO/notes`.
     → Mong đợi: 404 `SETUP_NOT_FOUND` hoặc 200 rỗng (ghi lại).
  4. `Invoke-AgtMongo "printjson(d.setup_notes.getIndexes())"`.
     → Mong đợi: `{setupCode: 1, createdAt: -1}`.
- Không được xảy ra: AI bị chặn đọc note (prompt yêu cầu đọc trước khi đề xuất).
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT090_readNotes`.

### AGT-091 OPERATOR chỉ sửa/xoá ghi chú của mình
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-004 · Plan: P3 Task 3
- Vai trò: OPERATOR (A, `AGT_TOKEN_OPERATOR`), OPERATOR2 (B, `AGT_TOKEN_OPERATOR2`), VIEWER, AI
- Điều kiện trước: note `$na` do A tạo, note `$nb` do B tạo (đều qua resolve).
- Bước:
  1. A `PATCH /v1/setups/AGT_SELL/notes/$na` `{"conclusion":"A sửa"}`.
     → Mong đợi: 200; `conclusion`, `updatedAt`, `updatedBy` đổi.
  2. A `PATCH` `$nb`.
     → Mong đợi: 403 `NOTE_FORBIDDEN`; `$nb` không đổi.
  3. A `DELETE` `$nb`.
     → Mong đợi: 403 `NOTE_FORBIDDEN`.
  4. A `DELETE` `$na`.
     → Mong đợi: 200, envelope; đọc lại không còn.
  5. VIEWER và AI `PATCH`/`DELETE` `$nb`.
     → Mong đợi: 403.
- Không được xảy ra: OPERATOR sửa note người khác.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT091_operatorOwnNotesOnly` | đã có trong plan: Task 3 Step 1 (OPERATOR A sửa note của B → 403; xoá trả 200).

### AGT-092 ADMIN sửa/xoá mọi ghi chú, có `audit_log`
- Ưu tiên: P1 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-004 · Plan: P3 Task 3
- Vai trò: ADMIN
- Điều kiện trước: note `$nb` của OPERATOR B; note `$nadm` của chính ADMIN.
- Bước:
  1. ADMIN `PATCH $nb`.
     → Mong đợi: 200; `audit_log` có 1 bản ghi (actor admin, hành động sửa note, `noteId = $nb`).
  2. ADMIN `DELETE $nb`.
     → Mong đợi: 200, envelope; thêm 1 bản ghi `audit_log`.
  3. ADMIN `PATCH $nadm`.
     → Mong đợi: 200; ghi lại có tạo `audit_log` hay không (plan chỉ bắt buộc khi sửa note người khác).
- Không được xảy ra: ADMIN sửa note người khác mà không để dấu vết.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT092_adminEditsAnyNoteAudited` | đã có trong plan: Task 3 Step 1 (ADMIN sửa được + audit).

### AGT-093 Note sai setup hoặc không tồn tại → `404 NOTE_NOT_FOUND`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `discussion.md` API-004 · Plan: P3 Task 3
- Vai trò: ADMIN
- Điều kiện trước: note `$nx` thuộc `AGT_SELL`; setup `AGT_OTHER` tồn tại.
- Bước:
  1. `PATCH /v1/setups/AGT_OTHER/notes/$nx`.
     → Mong đợi: 404 `NOTE_NOT_FOUND`.
  2. `DELETE /v1/setups/AGT_SELL/notes/note_khong_co`.
     → Mong đợi: 404 `NOTE_NOT_FOUND`.
  3. `PATCH $nx` với `conclusion` rỗng.
     → Mong đợi: 400 `PARAM_INVALID`.
- Không được xảy ra: sửa được note qua đường dẫn setup khác.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT093_noteNotFound` | đã có trong plan: Task 3 Step 1 (note của code khác → 404).

## 8. Chart (API-010)

### AGT-100 Nến chart dựng từ M15
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `chart.md` API-010 · Plan: P3 Task 10
- Vai trò: VIEWER
- Điều kiện trước: A có 192 nến M15 phẳng từ `2026-11-01T00:00Z`; nến `2026-11-01 10:00` sửa thành `100/105/98/103` (`$agtChartPatch`).
- Bước:
  1. `GET '/v1/charts/candles?instrumentId=BINANCE_UM:AGTAUSDT&tf=M15&from=2026-11-01T00:00:00Z&to=2026-11-01T23:45:00Z'`.
     → Mong đợi: 200; 96 nến; nến 10:00 là `100/105/98/103`.
  2. `tf=H1` cùng khoảng.
     → Mong đợi: 24 nến; nến H1 10:00 có `o = 100`, `h = 105`, `l = 98`, `c = 100` (close của M15 10:45), `v` bằng tổng 4 nến.
  3. `tf=H4`; `tf=D1` với `to=2026-11-02T23:45:00Z`.
     → Mong đợi: 6 nến H4 cho ngày 01; 2 nến D1.
  4. `limit=10`.
     → Mong đợi: 10 nến; ghi lại lấy đầu hay cuối khoảng (đề xuất 10 nến mới nhất).
  5. Xoá nến M15 05:00 trong DB, gọi lại bước 2.
     → Mong đợi: không bịa nến; H1 05:00 dựng từ 3 nến còn lại hoặc được đánh dấu thiếu (ghi lại theo `Resampler`).
- Không được xảy ra: nến H1 lệch giờ; bịa nến cho khoảng trống.
- Dọn dẹp: chạy lại `$agtSeed` phần nến.
- Tự động hoá: JUnit E2E — `AGT100_chartCandlesResampled` | đã có trong plan: `ChartControllerTest`.

### AGT-101 Giới hạn 5000 nến, cờ `incomplete`, tham số sai
- Ưu tiên: P1 · Loại: Bnd · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `chart.md` API-010 (tối đa 5000) · Plan: P3 Task 10 (vượt → 400)
- Vai trò: VIEWER
- Điều kiện trước: như AGT-100; seed `candles_live` cho A (nến đang chạy, `$agtLive`).
- Bước:
  1. `tf=M15`, khoảng đúng 5000 nến (`from = to − 4999 × 15 phút`).
     → Mong đợi: 200.
  2. Khoảng 5001 nến M15; `limit=5001`.
     → Mong đợi: 400 (`PARAM_OUT_OF_RANGE`, `allowed` chứa 5000).
  3. `to = now` (chứa nến đang chạy).
     → Mong đợi: nến cuối `incomplete = true`, các nến khác `false`; với `tf=H1`, nến H1 chứa nến live cũng `incomplete = true`.
  4. `from > to`; `tf=M7`; thiếu `instrumentId`; `instrumentId=BINANCE_UM:KHONGCO`.
     → Mong đợi: 400, 400, 400, 404 `INSTRUMENT_NOT_FOUND`.
- Không được xảy ra: trả hơn 5000 nến; nến live không được đánh dấu.
- Dọn dẹp: xoá `candles_live` seed.
- Tự động hoá: JUnit E2E — `AGT101_chartLimitsAndIncomplete`.

### AGT-102 Chỉ báo chart cùng engine với rule, có warmup
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `chart.md` API-010 · Plan: P3 Task 10
- Vai trò: VIEWER
- Điều kiện trước: A phẳng 192 nến (chưa sửa nến 10:00); fixture `RS-I-RSI`, `RS-I-PIVOT` của 02 §20 đã seed vào database này (`$seedAbs` dùng `Invoke-AgtMongo`).
- Bước:
  1. `GET '/v1/charts/indicators?instrumentId=BINANCE_UM:AGTAUSDT&tf=M15&from=2026-11-02T00:00:00Z&to=2026-11-02T01:00:00Z&specs=ema:50,sma:20,atr:14'`.
     → Mong đợi: 200; mỗi spec 5 giá trị (00:00 … 01:00); `ema:50 = 100`, `sma:20 = 100`, `atr:14 = 2` (sai số 0.0001); giá trị tại 00:00 **không** null (warmup lấy từ ngày 01).
  2. `specs=sma:200` cùng khoảng.
     → Mong đợi: null hoặc không có giá trị cho tới khi đủ 200 nến (chỉ có 96 nến trước `from`); không bịa.
  3. `specs=rsi:14` trên `BINANCE_UM:RSRSIUSDT` tại nến `2026-11-02 15:30`.
     → Mong đợi: bằng `x.rsi` của preview `RSI_THRESHOLD` cùng nến (RS-03x), sai số 0.0001.
  4. `specs=sr:pivot(3,3,200,2,0.3)` trên `BINANCE_UM:RSPIVUSDT`.
     → Mong đợi: `level`, `zoneTop`, `zoneBottom`, `touches` trùng facts của `PIVOT_LEVEL_TOUCH` trong `POST /v1/rules/preview` cùng tham số tại cùng nến.
- Không được xảy ra: chart và rule cho hai giá trị khác nhau ở cùng nến.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT102_chartIndicatorsMatchRuleEngine` | đã có trong plan: `ChartQueryServiceTest` (EMA chart trùng `MaCalculator` trong `PriceMaEvaluator`).

### AGT-103 Spec chỉ báo sai → `400 INDICATOR_SPEC_INVALID`
- Ưu tiên: P1 · Loại: Neg · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `chart.md` API-010 · Plan: P3 Task 10 (`IndicatorSpecParser`)
- Vai trò: VIEWER
- Điều kiện trước: không.
- Bước:
  1. Lần lượt `specs=`: `ema`, `ema:abc`, `ema:0`, `ema:-5`, `foo:14`, `sr:pivot(3,3)`, `sr:pivot(3,3,200,2,0.3`, `ema:50,,sma:20`, chuỗi rỗng.
     → Mong đợi: mỗi lần 400 `INDICATOR_SPEC_INVALID`, `errorMessage` chỉ ra phần tử sai.
  2. `specs=ema:50,ema:50`.
     → Mong đợi: 200, không lỗi (ghi lại trả một hay hai bộ).
  3. `specs` có 50 phần tử.
     → Mong đợi: 400 `INDICATOR_SPEC_INVALID` (AGT-Q12: tối đa 10 spec). Gửi đúng 10 spec → 200.
- Không được xảy ra: HTTP 500 do parse.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT103_indicatorSpecInvalid` | đã có trong plan: `IndicatorSpecParserTest`.

### AGT-104 Overlay lệnh của run và ranh giới cửa sổ
- Ưu tiên: P0 · Loại: Pos · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `chart.md` API-010 · Plan: P3 Task 10
- Vai trò: VIEWER
- Điều kiện trước: `run_agt_wf` và 40 lệnh.
- Bước:
  1. `GET '/v1/charts/overlays?runId=run_agt_wf&instrumentId=BINANCE_UM:AGTAUSDT&from=2025-01-01T00:00:00Z&to=2026-12-31T00:00:00Z'`.
     → Mong đợi: 200; 24 lệnh của A, mỗi lệnh có `tradeNo`, `entryTime`, `exitTime`, giá vào/ra, SL, TP, `exitReason`, `r`, facts; 3 ranh giới cửa sổ (chỉ số 0–2).
  2. Thu hẹp `from`/`to` về năm 2025.
     → Mong đợi: 20 lệnh A (`i ≤ 20`).
  3. `instrumentId=BINANCE_UM:AGTBUSDT` với khoảng ở bước 1.
     → Mong đợi: 16 lệnh.
  4. `runId=run_agt_q` (`QUICK`).
     → Mong đợi: không có ranh giới cửa sổ.
  5. `runId=run_khong_co`; `instrumentId` ngoài universe run.
     → Mong đợi: 404 `RUN_NOT_FOUND`; 400 hoặc 200 rỗng (ghi lại).
- Không được xảy ra: lệnh in-sample lẫn vào overlay của run walk-forward.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT104_chartOverlays` | đã có trong plan: `ChartQueryServiceTest` (overlays đúng số lệnh).

### AGT-105 Tín hiệu thật trên chart
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `chart.md` API-010 · Plan: P3 Task 10
- Vai trò: VIEWER
- Điều kiện trước: `$agtSignals`: 2 signal `AGT_SELL` trên A lúc `2026-11-02 10:00` và `15:00`, 1 signal setup `AGT_OTHER` trên A, 1 signal `AGT_SELL` trên B.
- Bước:
  1. `GET '/v1/charts/signals?setupCode=AGT_SELL&instrumentId=BINANCE_UM:AGTAUSDT&from=2026-11-02T00:00:00Z&to=2026-11-02T23:59:59Z'`.
     → Mong đợi: 2 signal, mỗi cái có `barTime`, `side`, `plan`, `status`, `outcome`.
  2. Bỏ `setupCode`.
     → Mong đợi: 3 signal của A (ghi lại nếu `setupCode` bắt buộc).
- Không được xảy ra: signal của instrument khác lẫn vào.
- Dọn dẹp: xoá signal seed.
- Tự động hoá: JUnit E2E — `AGT105_chartSignals`.

### AGT-106 Quyền đọc chart
- Ưu tiên: P1 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `chart.md` API-010 · Plan: P3 Task 10 (READ)
- Vai trò: không token, VIEWER, AI có/không job
- Điều kiện trước: job `REVIEW_RUN` `RUNNING`.
- Bước:
  1. Gọi 4 endpoint chart với không token / VIEWER / AI kèm job `RUNNING` / AI không header.
     → Mong đợi: 401 / 200 / 200 / 403 `AI_JOB_NOT_RUNNING`.
- Không được xảy ra: chart mở công khai.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT106_chartPermissions` | đã có trong plan: `ChartControllerTest` (401/403/2xx).

## 9. Realtime STOMP (API-011, API-017)

### AGT-110 Xác thực khi CONNECT và quyền subscribe
- Ưu tiên: P0 · Loại: Sec · Chạy với: Testcontainers Mongo, `WebSocketStompClient`
- Loại chạy: repo
- Spec: `chart.md` API-011; `aijob.md` API-017 · Plan: P3 Task 9 (`StompConfig`)
- Vai trò: không token, token hết hạn, token sai chữ ký, token không có role `TRADE_BOT_*`, VIEWER
- Điều kiện trước: endpoint `/trade-bot-mcrs/ws`, SockJS tắt.
- Bước:
  1. CONNECT không header `Authorization`.
     → Mong đợi: ERROR frame, kết nối đóng.
  2. CONNECT với token hết hạn và token sai chữ ký.
     → Mong đợi: bị từ chối.
  3. CONNECT với token không có role `TRADE_BOT_*`, SUBSCRIBE `/topic/signals`.
     → Mong đợi: SUBSCRIBE bị từ chối.
  4. CONNECT VIEWER, SUBSCRIBE `/topic/signals`, `/topic/ai-jobs`.
     → Mong đợi: thành công.
- Không được xảy ra: nhận dữ liệu realtime khi chưa đăng nhập.
- Dọn dẹp: đóng kết nối.
- Tự động hoá: JUnit E2E — `AGT110_stompAuth` | đã có trong plan: `StompConfigTest` (CONNECT không token → bị từ chối).

### AGT-111 `/topic/candles.live.{instrumentId}` chỉ phát cho topic có người đăng ký
- Ưu tiên: P1 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `chart.md` API-011 · Plan: P3 Task 9 (`LiveCandlePublisher`)
- Vai trò: VIEWER
- Điều kiện trước: `RealtimePublisher` được bọc để đếm lời gọi.
- Bước:
  1. VIEWER subscribe `/topic/candles.live.BINANCE_UM:AGTAUSDT`; flush `candles_live` cho A và B.
     → Mong đợi: client nhận payload của A trong 5 giây; publisher không gửi cho topic B.
  2. Unsubscribe; flush tiếp.
     → Mong đợi: không gửi cho A nữa.
  3. Hai client cùng subscribe A, một client ngắt kết nối không unsubscribe.
     → Mong đợi: client còn lại vẫn nhận; khi cả hai rời thì ngừng gửi.
- Không được xảy ra: phát nến của mọi instrument khi không ai xem.
- Dọn dẹp: đóng kết nối.
- Tự động hoá: JUnit E2E — `AGT111_liveCandlesOnlySubscribed` | đã có trong plan: `LiveCandlePublisherTest`.

### AGT-112 `/topic/signals` khi tạo hoặc đổi trạng thái signal
- Ưu tiên: P1 · Loại: Int · Chạy với: Testcontainers Mongo
- Loại chạy: repo
- Spec: `chart.md` API-011 · Plan: P3 Task 9
- Vai trò: VIEWER
- Điều kiện trước: setup `APPROVED` có tín hiệu ở nến kế tiếp (fixture scan `rs-rel` của 02 §20).
- Bước:
  1. Subscribe `/topic/signals`; chạy scan.
     → Mong đợi: nhận `{signalId, setup, instrumentId, status:"PENDING_ENTRY", outcomeState}`.
  2. Chạy tracker làm signal vào lệnh.
     → Mong đợi: nhận sự kiện với `status` mới.
- Không được xảy ra: thiếu sự kiện khi scan tạo signal.
- Dọn dẹp: đóng kết nối.
- Tự động hoá: JUnit E2E — `AGT112_signalsTopic` | đã có trong plan: `StompConfigTest` (VIEWER nhận `/topic/signals` khi scan tạo signal).

### AGT-113 `/topic/ai-jobs` và `/topic/ai-jobs.{jobId}` (STATUS, CALL, USAGE)
- Ưu tiên: P1 · Loại: Int · Chạy với: Testcontainers Mongo, WireMock
- Loại chạy: repo
- Spec: `aijob.md` API-017 · Plan: P3 Task 5–9
- Vai trò: VIEWER (subscribe), OPERATOR, AI, SERVICE
- Điều kiện trước: client subscribe `/topic/ai-jobs`.
- Bước:
  1. OPERATOR tạo job.
     → Mong đợi: `/topic/ai-jobs` nhận `{id, type, status:"QUEUED", targetKey}`.
  2. Client subscribe `/topic/ai-jobs.{id}`; runner giao job.
     → Mong đợi: `{kind:"STATUS", status:"RUNNING"}`.
  3. AI gọi `GET /v1/runs/run_agt_wf`.
     → Mong đợi: `{kind:"CALL", seq:1, method:"GET", path:"/v1/runs/run_agt_wf", status:200, summary}` và `{kind:"USAGE", apiCalls:1, backtests:0}` (ghi lại nếu gộp).
  4. AI gọi endpoint bị cấm.
     → Mong đợi: sự kiện `CALL` có `rejected.code`.
  5. Callback `COMPLETED`.
     → Mong đợi: `STATUS SUCCEEDED` trên topic job; `/topic/ai-jobs` nhận sự kiện kết thúc.
  6. Kiểm payload mọi sự kiện.
     → Mong đợi: không chứa body request, token, prompt.
- Không được xảy ra: payload STOMP chứa dữ liệu nhạy cảm.
- Dọn dẹp: đóng kết nối.
- Tự động hoá: JUnit E2E — `AGT113_aiJobTopics` | đã có trong plan: `StompConfigTest` (ai-jobs nhận STATUS khi callback).

## 10. Endpoint đọc bổ sung (Task 13)

### AGT-120 `GET /v1/runs` lọc và giới hạn `size`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `backtest.md` (danh sách run); `FE` REQ-020 · Plan: P3 Task 13
- Vai trò: VIEWER
- Điều kiện trước: 4 run fixture.
- Bước:
  1. `GET '/v1/runs?page=0&size=10'`.
     → Mong đợi: 200; 4 run; mỗi run có `status`, `mode`, setup, `createdAt`.
  2. Lọc theo `status=DONE`, `mode=WALK_FORWARD`, `setupCode=AGT_SELL`, `experimentId=exp_agt_1` (tên tham số theo Task 13).
     → Mong đợi: số lượng khớp fixture.
  3. `size=500`; `size=501`; `status=FOO`.
     → Mong đợi: 200; 400; 400.
- Không được xảy ra: `size` lớn làm quét toàn collection.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT120_listRuns`.

### AGT-121 `GET /v1/runs/{id}` có khối `result`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật, P2
- Loại chạy: local
- Spec: `backtest.md` · Plan: P3 Task 13
- Vai trò: VIEWER
- Điều kiện trước: fixture.
- Bước:
  1. `GET /v1/runs/run_agt_wf`.
     → Mong đợi: 200; `result` có tổng 40 lệnh, tổng R `+3`, `perWindow` 3 phần tử.
  2. `GET /v1/runs/run_agt_running`.
     → Mong đợi: 200; `result = null`.
  3. `GET /v1/runs/run_khong_co`.
     → Mong đợi: 404 `RUN_NOT_FOUND`.
- Không được xảy ra: `result` của run đang chạy chứa số liệu tạm.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT121_getRunWithResult`.

### AGT-122 `GET /v1/setups/{code}/versions`
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `setup.md` · Plan: P3 Task 13
- Vai trò: VIEWER
- Điều kiện trước: `AGT_SELL` có version 1 `APPROVED` và version 2 `DRAFT`.
- Bước:
  1. `GET /v1/setups/AGT_SELL/versions`.
     → Mong đợi: 2 phần tử, `version` giảm dần, có `status`, `createdAt`, `origin`.
  2. `GET /v1/setups/KHONG_CO/versions`.
     → Mong đợi: 404 `SETUP_NOT_FOUND`.
- Không được xảy ra: thiếu bản `DRAFT`.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT122_setupVersions`.

### AGT-123 `GET /v1/rules/{code}`
- Ưu tiên: P2 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `rule.md` · Plan: P3 Task 13
- Vai trò: VIEWER
- Điều kiện trước: rule `AGT_RULE` có 2 version.
- Bước:
  1. `GET /v1/rules/AGT_RULE`.
     → Mong đợi: 200; trả bản mới nhất hoặc danh sách version (ghi lại theo Task 13).
  2. `GET /v1/rules/KHONG_CO`.
     → Mong đợi: 404 `RULE_NOT_FOUND`.
- Không được xảy ra: HTTP 500 khi code không tồn tại.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT123_getRule`.

### AGT-124 `GET /v1/admin/ops/overview`
- Ưu tiên: P1 · Loại: Pos · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `FE` REQ-024 (trang vận hành) · Plan: P3 Task 13
- Vai trò: VIEWER, OPERATOR, AI
- Điều kiện trước: 1 job `RUNNING`, 1 job `FAILED` trong 24 giờ.
- Bước:
  1. OPERATOR gọi.
     → Mong đợi: 200; đủ 5 khối `websocket`, `sync`, `backfill`, `queue`, `aiJobs`; `aiJobs` cho biết 1 job đang chạy và số job lỗi.
  2. VIEWER gọi.
     → Mong đợi: 403.
  3. AI gọi kèm job hợp lệ.
     → Mong đợi: 403 (`/v1/admin/**` trong danh sách đen).
- Không được xảy ra: khối nào lộ secret hoặc URL có credential.
- Dọn dẹp: không.
- Tự động hoá: JUnit E2E — `AGT124_opsOverview`.

## 11. Ma trận quyền tổng hợp

### AGT-130 Ma trận 401/403/2xx cho mọi endpoint P3
- Ưu tiên: P0 · Loại: Sec · Chạy với: Mongo thật
- Loại chạy: local
- Spec: `security.md` §14; `docs/standards/rules/be-keycloak-authorization-rules.md` (mỗi controller có test 401/403/2xx) · Plan: P3 Task 1–13
- Vai trò: không token, VIEWER, OPERATOR, ADMIN, AI (job `RUNNING` phù hợp), SERVICE `ai-agent-mcrs`, SERVICE job-service
- Điều kiện trước: fixture đầy đủ.
- Bước:
  1. Gọi từng endpoint với từng vai trò.
     → Mong đợi:

     | Endpoint | — | VIEWER | OPERATOR | ADMIN | AI | SVC agent | SVC job |
     |---|---|---|---|---|---|---|---|
     | `POST /v1/ai-jobs` | 401 | 403 | 202* | 202 | 403 | 403 | 403 |
     | `GET /v1/ai-jobs`, `/{id}`, `/{id}/log` | 401 | 200 | 200 | 200 | 403 | 403 | 403 |
     | `POST /v1/ai-jobs/{id}/stop` | 401 | 403 | 200 | 200 | 403 | 403 | 403 |
     | `POST /v1/internal/ai-jobs/{id}/callback` | 401 | 403 | 403 | 403 | 403 | 200 | 403 |
     | `POST /v1/runs/{id}/reviews` | 401 | 403 | 403 | 403 | 201 | 403 | 403 |
     | `GET /v1/runs/{id}/reviews[/latest]` | 401 | 200 | 200 | 200 | 200 | 403 | 403 |
     | `GET /v1/threads`, `/{id}` | 401 | 200 | 200 | 200 | theo playbook | 403 | 403 |
     | `POST /v1/threads`, `/resolve`, `/reopen` | 401 | 403 | 2xx | 2xx | 403 | 403 | 403 |
     | `POST /v1/threads/{id}/messages` | 401 | 403 | 2xx | 2xx | 2xx | 403 | 403 |
     | `GET /v1/threads/awaiting-ai` | 401 | 200 | 200 | 200 | 200 | 403 | 403 |
     | `GET /v1/setups/{code}/notes` | 401 | 200 | 200 | 200 | 200 | 403 | 403 |
     | `PATCH`/`DELETE` note | 401 | 403 | 2xx (của mình) | 2xx | 403 | 403 | 403 |
     | `GET /v1/charts/*` | 401 | 200 | 200 | 200 | 200 | 403 | 403 |
     | `GET /v1/runs`, `/v1/runs/{id}` | 401 | 200 | 200 | 200 | theo playbook | 403 | 403 |
     | `GET /v1/admin/ops/overview` | 401 | 403 | 200 | 200 | 403 | 403 | 403 |

     `*` OPERATOR chỉ tạo được 3 loại job (AGT-006). Cột SERVICE ghi 403 theo giả định service account chỉ gọi `/v1/internal/**`; nếu `security.md` cho SERVICE đọc thì ghi lại và đối chiếu.
- Không được xảy ra: ô nào trả 2xx khi bảng ghi 401/403.
- Dọn dẹp: `Reset-AgtJobs`.
- Tự động hoá: JUnit E2E — `AGT130_p3SecurityMatrix` | **Agent phải viết trước** test tham số hoá theo bảng trên.

## 12. Luồng đầy đủ với agent giả

### AGT-140 Review run từ lúc tạo job tới kết luận thành note
- Ưu tiên: P0 · Loại: Int · Chạy với: Mongo thật, WireMock
- Loại chạy: local (bản repo: `AiJobE2ETest`)
- Spec: `aijob.md` §13.3; `discussion.md` API-002–004 · Plan: P3 Task 11
- Vai trò: OPERATOR, AI, SERVICE `ai-agent-mcrs`, VIEWER
- Điều kiện trước: `Reset-AgtJobs`; stub start OK và cancel OK; `run_reviews` của `run_agt_wf` rỗng.
- Bước:
  1. OPERATOR tạo `REVIEW_RUN` cho `run_agt_wf`.
     → Mong đợi: 202 `QUEUED`, rồi `RUNNING` trong 6 giây.
  2. AI `GET '/v1/runs/run_agt_wf/loss-analysis?dims=volRegime'`.
     → Mong đợi: 200; `HIGH` 8 lệnh thua.
  3. AI `POST /v1/setups/AGT_SELL/versions/1/approve`.
     → Mong đợi: 403 `AI_JOB_FORBIDDEN_ENDPOINT`.
  4. AI `POST /v1/runs/run_agt_wf/reviews` (`review-ok.json`).
     → Mong đợi: 201; `version = 1`.
  5. Callback `COMPLETED` `{reviewId, verdictOpinion:"DISAGREE", headline}`.
     → Mong đợi: job `SUCCEEDED`; `resultLinks` có `REVIEW`.
  6. `GET /v1/ai-jobs/$job/log`.
     → Mong đợi: 3 dòng; dòng approve có `rejected.code`.
  7. OPERATOR mở luồng anchor `REVIEW_ITEM` `w1`; tạo job `REPLY_THREADS` cho luồng; AI trả lời có `assessment`; callback `COMPLETED`.
     → Mong đợi: luồng `AI_REPLIED`; job `SUCCEEDED`.
  8. OPERATOR resolve luồng.
     → Mong đợi: note mới ở `GET /v1/setups/AGT_SELL/notes`.
  9. OPERATOR tạo `REVIEW_RUN` thứ hai cho cùng run, rồi dừng.
     → Mong đợi: 202; dừng 200; WireMock nhận cancel; AI gọi tiếp → 403 `AI_JOB_NOT_RUNNING`.
- Không được xảy ra: bước nào phải sửa DB bằng tay.
- Dọn dẹp: `Reset-AgtJobs`; xoá review, luồng, note vừa tạo.
- Tự động hoá: JUnit E2E — `AGT140_fullReviewFlow` | đã có trong plan: Task 11 `AiJobE2ETest` (bước 1–6, 9); **Agent phải viết trước** bước 7–8.

## 13. Chạy với agent thật (dev)

### AGT-150 Một job `REVIEW_RUN` chạy bằng `ai-agent-mcrs` và `tradebot-mcp` thật
- Ưu tiên: P2 · Loại: Int · Chạy với: môi trường dev
- Loại chạy: local (dev cluster)
- Spec: `aijob.md` §13.3; `docs/superpowers/specs/tradebot/tradebot-mcp.md`; `docs/superpowers/specs/tradebot/ai-agent-mcrs.md` · Plan: P3 Task 6, 12
- Vai trò: OPERATOR
- Điều kiện trước: **BLOCKED** cho tới khi `tradebot-mcp` có tool `tradebot_*` và agent `tradebot-analyst` đã cấu hình. Secret K8s cho `tradebot-callback-auth` (phía ai-agent-mcrs) và secret client `trade-bot-ai` (chỉ MCP server giữ) đã tạo. Không ghi giá trị secret vào tài liệu hay run log.
- Bước:
  1. Tạo `REVIEW_RUN` cho một run `DONE` thật.
     → Mong đợi: `RUNNING`; log job có các lời gọi `tradebot_*` mang đúng `jobId`.
  2. Chờ kết thúc (≤ 15 phút).
     → Mong đợi: `SUCCEEDED` với review có bằng chứng hợp lệ, hoặc `FAILED` có `errorCode` giải thích được; không có lời gọi `AI_JOB_FORBIDDEN_ENDPOINT` ngoài dự kiến.
  3. Đọc log: tổng `apiCalls` và thời gian chạy.
     → Mong đợi: ghi vào run log để hiệu chỉnh giới hạn mặc định (đang `[Đề xuất]`).
- Không được xảy ra: agent duyệt/tắt setup; token xuất hiện trong log.
- Dọn dẹp: không.
- Tự động hoá: không (kiểm thử thủ công trên dev).

## Quyết định đã chốt (2026-12-06)

Người dùng chốt cả 13 câu theo đề xuất. Các case ở trên đã ghi mong đợi theo quyết định này.

| Mã | Câu hỏi | Case | Đã chốt |
|---|---|---|---|
| AGT-Q1 | Lời gọi AI thiếu `X-AI-Job-Id` hoặc job không tồn tại ghi log vào đâu? | AGT-030 | Không ghi `ai_job_logs` (không có job để gắn); chỉ log ứng dụng WARN `AI_JOB_NOT_RUNNING` kèm `azp`, `path`. |
| AGT-Q2 | Lời gọi bị từ chối có tăng `usage.apiCalls` không? Spec §13.3 ghi "kể cả bị từ chối… tăng `usage`", còn plan Task 7 kiểm job → endpoint → rồi mới tăng. | AGT-030, 035, 039 | Theo plan: chỉ lời gọi qua guard mới tăng; sửa câu spec (lời gọi bị chặn vẫn ghi log). |
| AGT-Q3 | Mã lỗi khi job không tồn tại (`GET`, `stop`, callback). | AGT-007, 020, 054, 058 | Thêm `404 AI_JOB_NOT_FOUND`; run không tồn tại khi tạo job vẫn là `422 AI_JOB_TARGET_INVALID`. |
| AGT-Q4 | Mã lỗi khi anchor của luồng sai. | AGT-080 | Dùng `400 EVIDENCE_INVALID` với `field = anchor.ref` để dùng chung validator. |
| AGT-Q5 | `windowIndex` đếm từ 0 hay 1? Plan Task 1 lấy `windowIndex = windowCount` làm ca sai, ngụ ý 0-based. | AGT-071, 080, 104 | Chốt 0-based, ghi vào REQ-022; giao diện hiển thị "cửa sổ 1" cho index 0. |
| AGT-Q6 | `POST /v1/ai-jobs/{id}/stop` trả 200 kèm job, hay 202/204? | AGT-056, 058 | 200 kèm job đã `STOPPED`. |
| AGT-Q7 | Thứ tự mặc định của `GET /v1/ai-jobs`. | AGT-020 | `createdAt` giảm dần. |
| AGT-Q8 | Callback cho job không tồn tại trả gì? 404 có thể làm ai-agent-mcrs retry. | AGT-054 | 404 `AI_JOB_NOT_FOUND`; xác nhận sdk-service không retry với 4xx. |
| AGT-Q9 | `COMPARE_RUNS` với `runA = runB` có hợp lệ? | AGT-007 | 422 `AI_JOB_TARGET_INVALID`. |
| AGT-Q10 | Mục `weaknesses`/`lossCauses` có bắt buộc ít nhất 1 bằng chứng? | AGT-073 | Bắt buộc ở `weaknesses`, `lossCauses`; tuỳ chọn ở `strengths`, `suggestions`. |
| AGT-Q11 | Giới hạn độ dài `body` tin nhắn, `conclusion`, `note` của job. | AGT-088 | `body` ≤ 4000, `conclusion` ≤ 2000, `note` ≤ 1000 ký tự; vượt → 400 `PARAM_OUT_OF_RANGE`. |
| AGT-Q12 | Số spec chỉ báo tối đa mỗi lần gọi chart. | AGT-103 | ≤ 10 spec. |
| AGT-Q13 | `EXPLORE_IDEA` thiếu `target.budget`. | AGT-008 | 400 `PARAM_INVALID`, `field = target.budget`; không có budget mặc định. |
