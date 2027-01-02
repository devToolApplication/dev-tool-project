# Test case — tradebot-ai-flows

Ngày lập: 2026-12-31. Phạm vi: Phase 0–4. Đây là đặc tả test, không phải test code.

Quy ước: `TB` = `trade-bot-mcrs`; `AG` = `ai-agent-mcrs`; `WEB` = `dev-tool-web`. Thời điểm kiểm deadline dùng `t0 = 2026-12-31T12:00:00Z`. Mọi giá trị đặt tên, note, hypothesis, message hoặc description do E2E tạo đều bắt đầu bằng `e2e-tradebot-ai-flows-`; ID con do server sinh được ghi nhận trong teardown.

| Phase | UT | E2E |
|---|---:|---:|
| 0 | 5 | 1 |
| 1 | 25 | 5 |
| 2 | 4 | 2 |
| 3 | 9 | 5 |
| 4 | 9 | 4 |
| Tổng | 52 | 17 |

Cô lập E2E: service của nhánh feature chạy nối vào máy chủ hạ tầng thật (MongoDB, PostgreSQL, Keycloak, `ai-agent-sdk-service`) nhưng dùng **database riêng** (tên database Mongo riêng cho mỗi service, database Flowable riêng), để engine và job nền của nhánh không nhận việc của production. Teardown chạy trong `finally`, lặp lại an toàn, chỉ xoá bản ghi do chính lượt test tạo (theo ID đã ghi). Không tạm ngừng hay đổi cấu hình model account dùng chung với dịch truyện.

Mã lỗi: hai mã do spec quy định là `TRADE_BOT_FLOW_STEP_PENDING` (hằng `FLOW_STEP_PENDING`) và `TRADE_BOT_RUN_WAIT_TIMEOUT` (hằng `RUN_WAIT_TIMEOUT`); các mã mới khác theo lối đang dùng trong `TradeBotErrorCode`, chuỗi mã trùng tên hằng.

### Review Focus của plan

| Mục | Case phủ |
|---|---|
| Hai `prepare` đồng thời chỉ tạo một step và một backtest run | `UT-09`, `E2E-11` |
| Subject biến mất hoặc flow đóng trả `STOP`/bỏ qua, không retry vô hạn | `UT-11`, `E2E-08` |
| Backtest `FAILED`/`CANCELLED` trả ngay, không chờ hết hạn | `UT-01`, `UT-13`, `E2E-11` |
| `waiting.until=null` lùi hạn theo thời hạn, không `TIMED_OUT` ngay | `UT-16`, `E2E-06` |
| JSON string đọc được; JSON có Markdown fence là `unusable`, không 500 | `UT-15`, `E2E-05` (chỉ nhánh fence) |

## UT-xx — Unit / Integration

### Phase 0 — Backtest SYNC/ASYNC

#### UT-01 — Chờ run đến trạng thái cuối hoặc hết thời gian
- AC: AC-17. Repo/lớp test dự kiến: `TB` — `RunWaitQueryServiceTest`.
- Điều kiện đầu: clock giả ở `t0`, chu kỳ đọc DB 1 giây; repository trả chuỗi trạng thái theo từng lần đọc.
- Bước và dữ liệu: `RUNNING, RUNNING, DONE` với `maxWait=PT3S`; lần kế tiếp thử `FAILED` ngay ở lượt đọc 1; trường hợp biên luôn `RUNNING` tới limit 3 giây.
- Kết quả đo được: ca DONE trả `DONE`, ngủ đúng 2 lần; FAILED trả ngay và ngủ 0 lần; ca limit trả RUNNING sau đúng 3 lần ngủ, không tự huỷ run.

#### UT-02 — Submit đồng bộ và bất đồng bộ
- AC: AC-17. Repo/lớp test dự kiến: `TB` — `RunSubmitCommandServiceTest`.
- Điều kiện đầu: `AiBacktestRunService.create` sinh `run-e2e-01`, clock ở `t0`, `syncMaxWait=PT65M`.
- Bước và dữ liệu: submit cùng command lần lượt với `ASYNC`, `SYNC`, và `SYNC` khi run vẫn RUNNING ở hết limit.
- Kết quả đo được: ASYNC trả `finished=null` và không gọi `RunWaitQueryService`; SYNC gọi `awaitFinished(run-e2e-01, PT65M)`; hết limit ném lỗi mã `TRADE_BOT_RUN_WAIT_TIMEOUT`, message chứa `run-e2e-01`, không gọi cancel.

#### UT-03 — Endpoint tạo run đơn và phân quyền controller
- AC: AC-17. Repo/lớp test dự kiến: `TB` — `RunControllerTest`.
- Điều kiện đầu: experiment `e2e-tradebot-ai-flows-exp-sync` có setup hợp lệ; test security phát token thiếu quyền hoặc quyền được phép.
- Bước và dữ liệu: POST `/v1/experiments/{experimentId}/runs` không có `execution`, rồi gửi `execution=SYNC` cho run DONE và run còn RUNNING quá limit; lặp request không token, role chỉ đọc, và token có `DRAFT_WRITE`.
- Kết quả đo được: mặc định trả HTTP 200, có `data.runId` và không có `data.run`; SYNC DONE trả 200, `data.run.status=DONE`; timeout trả 504, `errorCode=TRADE_BOT_RUN_WAIT_TIMEOUT`; thiếu token 401, sai role 403; token có `DRAFT_WRITE` trả 200 (API của người dùng, không kiểm `azp`).
- Lỗi ngân sách: `RunSubmitCommandService.submit` ném `BUDGET_EXCEEDED` thì controller trả 429 với `errorCode=BUDGET_EXCEEDED` (test `runBudgetFailureUses429Envelope` stub ở `submit`, vì controller không còn gọi `AiBacktestRunService`).

#### UT-04 — Batch chỉ chấp nhận ASYNC
- AC: AC-17. Repo/lớp test dự kiến: `TB` — `RunControllerTest`.
- Điều kiện đầu: experiment riêng có ngân sách đủ 2 runs.
- Bước và dữ liệu: POST `/v1/experiments/{experimentId}/runs/batch` với 2 phần tử ASYNC; gửi lại body có `execution=SYNC`; lặp endpoint với không token, role chỉ đọc và token có `DRAFT_WRITE`.
- Kết quả đo được: batch ASYNC trả 200; batch SYNC trả 400 `PARAM_INVALID` và số run mới trong DB không đổi; thiếu token 401, sai role 403; token có `DRAFT_WRITE` trả 200.

#### UT-05 — MCP tạo run SYNC trả kết quả cuối
- AC: AC-17. Repo/lớp test dự kiến: `TB` — `RunSubmitCommandServiceTest` (case `mcpCreateRun_sync_returnsRun`, theo Task 1).
- Điều kiện đầu: `tradebot_create_run` đăng ký qua MCP, experiment có setup `e2e-tradebot-ai-flows-mcp` và run hoàn tất được.
- Bước và dữ liệu: gọi tool với `execution=SYNC`, setup version 1, mode WALK_FORWARD.
- Kết quả đo được: output có `runId` và `run.status` terminal; tool không trả output chỉ có runId khi execution là SYNC.

### Phase 1 — Nối thông và review

#### UT-06 — Danh mục khối, shape và quyền
- AC: AC-01. Repo/lớp test dự kiến: `TB` — `WorkflowBlockControllerTest`, `BlockCatalogueQueryServiceTest`, `ArchitectureRulesTest` (theo cổng kiểm tra của Task 2).
- Điều kiện đầu: danh mục có 9 key: `tradebot-review`, `tradebot-compare`, `tradebot-reply`, `tradebot-draft`, `tradebot-check`, `tradebot-backtest`, `tradebot-explore-report`, `tradebot-signal-grade`, `tradebot-setup-watch`.
- Bước và dữ liệu: gọi `GET /v1/internal/workflow-blocks` không token, bằng role không phải `TRADE_BOT_SERVICE`, bằng role service với `azp=other`, rồi bằng role service và `azp=ai-agent-mcrs`.
- Kết quả đo được: lần lượt 401; 403; 403 với mã `FLOW_CALLER_FORBIDDEN`; 200. Mỗi block có đủ 17 field theo `BlockDto`; mọi key ở `prepare.data` được khai trong `variables`; `service=trade-bot-mcrs`, `kind=service`, `live=true`, `maxPerFlow=null`, `revokes=[]`.

#### UT-07 — Từ chối key khối trùng
- AC: AC-01. Repo/lớp test dự kiến: `TB` — `BlockCatalogueQueryServiceTest`.
- Điều kiện đầu: hai bean `FlowBlock` trả cùng key `tradebot-review`.
- Bước và dữ liệu: dựng catalogue với hai bean trùng key.
- Kết quả đo được: khởi tạo catalogue thất bại với lỗi duplicate; không trả danh mục có hai entry cùng key.

#### UT-08 — Prepare lặp lại và claim hết hạn
- AC: AC-02. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`.
- Điều kiện đầu: run `e2e-tradebot-ai-flows-run-review-01`, node `review-1`, round 1, attempt 1; unique key `runId:nodeId:round:attempt`.
- Bước và dữ liệu: gọi cùng prepare hai lần; sau đó thử với claim đã quá hạn 2 phút.
- Kết quả đo được: hai lần đầu trả cùng action/jobId/data và chỉ có 1 `ai_flow_steps`; claim quá hạn được chiếm lại, vẫn chỉ 1 step theo unique key.

#### UT-09 — Prepare đồng thời chỉ tạo một run backtest
- AC: AC-02, AC-09. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`, `BacktestFlowBlockTest`.
- Điều kiện đầu: một `ai_flow_runs` đang active, chưa có step cho key `runId:backtest-1:1:1`; hai thread cùng vào prepare.
- Bước và dữ liệu: đồng thời gọi prepare cho block `tradebot-backtest` với node `backtest-1`, round 1, attempt 1.
- Kết quả đo được: một lời gọi claim thành công; lời gọi còn lại trả HTTP/service error 503 `TRADE_BOT_FLOW_STEP_PENDING`; có đúng 1 step và đúng 1 backtest run.

#### UT-10 — Pending giữ resourceRef và nhả claim
- AC: AC-02, AC-09. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`, `BacktestFlowBlockTest`.
- Điều kiện đầu: backtest run `e2e-tradebot-ai-flows-backtest-pending-01` đã tạo nhưng còn RUNNING.
- Bước và dữ liệu: prepare lần đầu trả Pending; khởi động lại service/test context; prepare lại bằng resourceRef đã lưu.
- Kết quả đo được: lời gọi trả 503 `TRADE_BOT_FLOW_STEP_PENDING` (spec 4.4, không trả reply `RUN`); step lưu `resourceRef`/runId; claim được nhả; lần sau khối nhận đúng `resourceRef` đó trong `BlockContext`, không tạo run thứ hai.
- Bổ sung: sau khi giữ được claim phải đọc lại step; nếu lời gọi khác đã trả lời xong (đã có action với prepare, đã có outcome với result) thì trả đúng câu trả lời đã lưu, không chạy `block.prepare`/`block.apply` lần nữa. Với Mongo thật, gọi prepare lần hai phải trả `data` và `outputSchema` bằng đúng lần đầu (data chỉ gồm kiểu JSON: object, array, string, number, boolean; ngày giờ là chuỗi ISO-8601).

#### UT-11 — Subject không còn active thì STOP
- AC: AC-02, AC-03, AC-06. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`, `ReviewFlowBlockTest`, `CompareFlowBlockTest`.
- Điều kiện đầu: lần lượt subject job trỏ tới run đã xoá hoặc chưa DONE, và reply thread đã đóng.
- Bước và dữ liệu: prepare review/compare/reply với subject mất hiệu lực giữa lúc tạo job và prepare.
- Kết quả đo được: action STOP, reason không rỗng và nêu subject không còn hợp lệ; không mở AI task, không tạo review/thread mới, không retry vô hạn.

#### UT-12 — Truyền lỗi attempt trước vào context
- AC: AC-02, AC-04. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`.
- Điều kiện đầu: attempt 1 của node `review-1`, round 1 có lỗi `EVIDENCE_NOT_FOUND` được lưu.
- Bước và dữ liệu: prepare attempt 2 của cùng node/round.
- Kết quả đo được: `BlockContext.previousErrors` có đúng lỗi attempt 1; không lấy lỗi từ node hoặc round khác.

#### UT-13 — Result idempotent và subject inactive
- AC: AC-02, AC-10. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`.
- Điều kiện đầu: result hợp lệ cho `stepId=afs-e2e-01`; ca phụ có subject đã STOPPED.
- Bước và dữ liệu: gửi cùng result hai lần; sau đó gửi result cho subject inactive.
- Kết quả đo được: hai lần hợp lệ trả cùng outcome và apply đúng 1 lần; subject inactive trả `unusable`, không gọi apply, không ghi review/thread/run result.

#### UT-14 — Result lỗi không gây 500 và được lưu cho lần thử sau
- AC: AC-02, AC-04, AC-07. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`, `AiOutputReaderTest`.
- Điều kiện đầu: output sai outputSchema; trường hợp khác output đúng schema nhưng apply ném validation exception.
- Bước và dữ liệu: gửi output `{summary: 5}` khi summary cần string; rồi gửi output có evidence id `e2e-tradebot-ai-flows-evidence-missing`.
- Kết quả đo được: từng trường hợp trả outcome `unusable`, không HTTP 500, lưu một error message an toàn trong step; prepare attempt sau nhận lỗi trong `previousErrors`; số review ghi mới bằng 0.
- Bổ sung: ca sai outputSchema dùng `AiOutputReader` thật với port `ParamSchemaValidator`, không mock phần kiểm schema.

#### UT-15 — Đọc JSON string, từ chối JSON có fence
- AC: AC-02. Repo/lớp test dự kiến: `TB` — `AiOutputReaderTest`.
- Điều kiện đầu: payload raw có `structuredOutput` hoặc `output` dạng string.
- Bước và dữ liệu: truyền chuỗi JSON object hợp lệ; truyền chuỗi `````json {"summary":"x"} `````.
- Kết quả đo được: chuỗi JSON thuần parse thành object đúng field; chuỗi có Markdown fence thành `unusable` và error được ghi, không phát sinh 500.

#### UT-16 — End một lần, waiting cập nhật hạn
- AC: AC-02, AC-10, AC-11. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`, `AiJobFlowCommandServiceTest`.
- Điều kiện đầu: run đang active; handler nhận end/waiting từ callback.
- Bước và dữ liệu: gửi end DONE hai lần; gửi waiting với `until=t0+90m`, rồi `until=null` ở run riêng.
- Kết quả đo được: end chỉ gọi handler một lần; deadline waiting lần đầu là `until+60m`; `until=null` đặt deadline `t0+60m`; status job vẫn RUNNING. Thời hạn 60 phút chỉ được cộng một lần, ở `AiJobFlowCommandService`; `FlowRunEventCommandService` chuyển `until` (kể cả `null`) cho handler không đổi.
- Bổ sung: mỗi lượt có một bản ghi `ai_flow_runs` do `TB` tự lưu (test không được chèn sẵn). Với Mongo thật, lượt của job chưa từng được chèn tay: `prepare` → `result` → `end DONE` đưa job sang `SUCCEEDED`; `end` lần hai không gọi handler nữa; `end` đến mà chưa từng có `prepare` vẫn đóng job.

#### UT-17 — Callback controller bảo vệ đủ bốn endpoint
- AC: AC-01, AC-02, AC-10. Repo/lớp test dự kiến: `TB` — `WorkflowRunCallbackControllerTest`.
- Điều kiện đầu: có run active và request body hợp lệ cho prepare, result, waiting, end.
- Bước và dữ liệu: trên từng endpoint POST `/blocks/{blockKey}/prepare`, `/jobs/{jobId}/result`, `/waiting`, `/end`, gọi không token, sai role, role service với azp khác, rồi đúng role và azp `ai-agent-mcrs`.
- Kết quả đo được: mỗi endpoint trả 401/403/403/2xx theo thứ tự; positive response lần lượt 200/200/200/200 cho dữ liệu hợp lệ; endpoint không cho phép gọi ngoài `/v1/internal/**`.

#### UT-18 — Chọn flow job hay đường legacy
- AC: AC-03, AC-16. Repo/lớp test dự kiến: `TB` — `AiJobRunnerTest`, `AiJobFlowPolicyTest`.
- Điều kiện đầu: một job `REVIEW_RUN` và một job `CHAT_SESSION` ở QUEUED.
- Bước và dữ liệu: dispatch từng job.
- Kết quả đo được: REVIEW mở `tradebot.review`, `runId=jobId`, `businessKey=targetKey`, status RUNNING và deadline `t0+60m`; CHAT_SESSION vẫn theo đường agent/MCP cũ, không mở workflow run. Khi tạo job `REVIEW_RUN` (`AiJobCommandServiceTest`): không đọc playbook, `PlaybookRef("tradebot.review", 0)`, `AiJobLimits(0, 0, 60)`.

#### UT-19 — Adapter mở/huỷ flow dịch lỗi đúng
- AC: AC-03, AC-10. Repo/lớp test dự kiến: `TB` — `AiAgentWorkflowAdapterTest`.
- Điều kiện đầu: Feign client trả các response 202, 4xx, 5xx và cancel 404.
- Bước và dữ liệu: start `{workflowKey:"tradebot.review",runId:"job-e2e-01",businessKey:"run-e2e-01",startAt:null}`; sau đó cancel từng response.
- Kết quả đo được: start gửi đúng path/body; 5xx thành `AGENT_UNAVAILABLE`; 4xx giữ nguyên exception (runner đổi thành `AGENT_REJECTED`, xem UT-20); cancel 404 bị bỏ qua; không log hoặc trả credential.

#### UT-20 — Lỗi mở flow đóng job với mã xác định
- AC: AC-03. Repo/lớp test dự kiến: `TB` — `AiJobRunnerTest`.
- Điều kiện đầu: job REVIEW_RUN đã claim; cổng flow lần lượt ném lỗi unavailable và rejected.
- Bước và dữ liệu: dispatch qua từng lỗi.
- Kết quả đo được: job chuyển FAILED đúng một lần với `AGENT_UNAVAILABLE` hoặc `AGENT_REJECTED`; không tạo agent task, không để QUEUED bị claim lặp.
- Bổ sung: kiểm bằng `AiJobRunner` nối với `AiJobFlowCommandService` thật (chỉ mock `FlowRunPort` và repository): 4xx thì job `FAILED` với `AGENT_REJECTED`, 5xx thì `AGENT_UNAVAILABLE`.

#### UT-21 — Stop huỷ flow và backtest đang chờ
- AC: AC-10. Repo/lớp test dự kiến: `TB` — `AiJobStopCommandServiceTest`, `AiJobFlowCommandServiceTest`.
- Điều kiện đầu: job RUNNING, workflow active và một backtest queued thuộc job.
- Bước và dữ liệu: gọi stop; sau đó gửi result callback muộn.
- Kết quả đo được: workflow cancel đúng 1 lần, queued backtest bị huỷ, job STOPPED; result muộn trả `unusable` và số bản ghi result/review không tăng.

#### UT-22 — Ánh xạ end status và bỏ qua end muộn
- AC: AC-03, AC-10. Repo/lớp test dự kiến: `TB` — `AiJobFlowCommandServiceTest`, `JobFlowSubjectHandlerTest`.
- Điều kiện đầu: job RUNNING; có jobResult cuối `{reviewId:"rev-e2e-01"}`.
- Bước và dữ liệu: end DONE; end FAILED với `EVIDENCE_NOT_FOUND`; STOPPED/`USER_CANCELLED`; STOPPED/`ROUNDS_EXCEEDED`; gửi thêm end sau khi job đã STOPPED.
- Kết quả đo được: DONE→SUCCEEDED kèm result link; FAILED→FAILED và reason; USER_CANCELLED→STOPPED; ROUNDS_EXCEEDED→FAILED với errorCode cùng tên; end muộn không đổi job.

#### UT-23 — Chính sách deadline theo loại job và null until
- AC: AC-03, AC-11. Repo/lớp test dự kiến: `TB` — `AiJobFlowPolicyTest`, `AiJobFlowCommandServiceTest`.
- Điều kiện đầu: clock `t0`; workflow job có EXPLORE_IDEA và REVIEW_RUN.
- Bước và dữ liệu: kiểm policy timeout; gọi extend deadline với `until=t0+2h` và `null`.
- Kết quả đo được: EXPLORE_IDEA có timeout 360 phút, REVIEW_RUN 60 phút; deadline lần lượt `t0+3h` và `t0+60m`.
- Bổ sung: mỗi lần đọc job trả một entity mới để kiểm riêng từng deadline.
- Bổ sung: lùi hạn là một lệnh cập nhật có điều kiện `status = RUNNING` (không lưu đè cả document), job đã dừng không bị đưa về `RUNNING`.

#### UT-24 — Review prepare giới hạn dữ liệu và target mất hiệu lực
- AC: AC-03, AC-04. Repo/lớp test dự kiến: `TB` — `ReviewFlowBlockTest`.
- Điều kiện đầu: run DONE có 35 losing trades; có summary, metrics, verdict, loss groups, setup notes và note.
- Bước và dữ liệu: prepare run; sau đó thử missing run và run status RUNNING.
- Kết quả đo được: response có đúng 8 key `runSummary, metrics, verdict, lossGroups, losingTrades, setupNotes, note, previousErrors`; losingTrades tối đa 30 và sắp lỗ giảm dần; missing/not-DONE trả STOP có reason.
- Bổ sung: mỗi phần tử `losingTrades` có `instrumentId` (đúng chuỗi mà bằng chứng `TRADE` dùng), `tradeNo`, `side`, `r`, `exitReason`, `entryTime`, `exitTime`, `mfeR`, `maeR`, `barsHeld`; `note` bằng ghi chú của job, job không có ghi chú thì là chuỗi rỗng.

#### UT-25 — Review hợp lệ lưu và liên kết job
- AC: AC-03. Repo/lớp test dự kiến: `TB` — `ReviewFlowBlockTest`, `ReviewFlowIntegrationTest`.
- Điều kiện đầu: run DONE có evidence thật; Actor dự kiến `new Actor("ai-flow", true, jobId)`.
- Bước và dữ liệu: apply output có summary, 4 section, `verdictOpinion=AGREE`, headline `e2e-tradebot-ai-flows-review-headline`.
- Kết quả đo được: Mongo có đúng 1 review; `jobResult.reviewId` khác rỗng; result link loại REVIEW trỏ đúng id; tác giả là actor AI.

#### UT-26 — Evidence không tồn tại bị từ chối, không ghi review
- AC: AC-04. Repo/lớp test dự kiến: `TB` — `ReviewFlowBlockTest`, `ReviewFlowIntegrationTest`.
- Điều kiện đầu: chuẩn bị run hợp lệ nhưng evidence id không tồn tại; flow cấu hình 1 retry (tối đa 2 attempt tổng).
- Bước và dữ liệu: apply cùng output có evidence `e2e-tradebot-ai-flows-evidence-missing` cho hai attempt.
- Kết quả đo được: mỗi attempt outcome `unusable`; lỗi xuất hiện trong previousErrors lần 2; hết retry job FAILED; review count tăng 0.

#### UT-27 — Seeder lưu service theo flow
- AC: AC-03, AC-14. Repo/lớp test dự kiến: `AG` — `FlowSeederTest`.
- Điều kiện đầu: seed `tradebot.review` service `trade-bot-mcrs` và `translation.memory` service `novel-translate-service`.
- Bước và dữ liệu: seed hai định nghĩa và đọc Mongo.
- Kết quả đo được: review có service trade-bot-mcrs; translation vẫn novel-translate-service; publish version ban đầu là 1 khi seed bật publish.

#### UT-28 — Timeline phân biệt FINISHED và SKIPPED
- AC: AC-15. Repo/lớp test dự kiến: `AG` — `BlockStepServiceTest`.
- Điều kiện đầu: provider lần lượt trả SKIP cho block non-AI và AI block.
- Bước và dữ liệu: engine xử lý mỗi block một lần.
- Kết quả đo được: block non-AI phát timeline `FINISHED`; AI block SKIP phát `SKIPPED`; không ghi nhầm hai event.

#### UT-29 — Prompt variables hỏi mọi provider, provider lỗi không che block khác
- AC: AC-14. Repo/lớp test dự kiến: `AG` — `BlockPromptVariablesTest`.
- Điều kiện đầu: provider `trade-bot-mcrs` trả variables cho prompt `tradebot.review`; provider translate trả lỗi kết nối.
- Bước và dữ liệu: gọi `variablesFor("tradebot.review")` và lấy danh mục sau khi translate provider lỗi.
- Kết quả đo được: variables trade-bot trả đủ keys khai báo; trade-bot vẫn có trong danh mục; provider lỗi bị bỏ qua và có log `WORKFLOW_PROVIDER_SKIPPED` đúng 1 lần. Bắt log bằng appender gắn vào logger (service dùng Log4j2, không dựa vào việc bắt stdout).

#### UT-30 — Flow review hợp lệ và prompt đúng contract
- AC: AC-03, AC-14, AC-15. Repo/lớp test dự kiến: `AG` — `TradebotFlowDefinitionTest`.
- Điều kiện đầu: danh mục giả có block `tradebot-review` và prompt seed tiếng Việt.
- Bước và dữ liệu: validate BPMN `tradebot.review` có start→task→end, `dt:retry=1`, model role `review`, boundary `accountUnavailable`, wait `modelAvailable`, maxWait 11520 phút và BPMNDiagram.
- Kết quả đo được: validator trả 0 problem; `startGives` và `endNeeds` rỗng; prompt không nhắc tool, có yêu cầu evidence và cấm đề xuất duyệt/tắt setup.

### Phase 2 — Compare và reply

#### UT-31 — Compare chỉ lưu winner hợp lệ
- AC: AC-05. Repo/lớp test dự kiến: `TB` — `CompareFlowBlockTest`.
- Điều kiện đầu: run A/B tồn tại với summary, metrics, verdict.
- Bước và dữ liệu: lần lượt apply winner A, B, NONE; sau đó `winner=OTHER`; thử prepare với run B không tồn tại.
- Kết quả đo được: A/B/NONE được lưu đúng; OTHER trả `unusable`, không ghi comparison; missing run trả STOP có reason.
- Bổ sung: `runA`/`runB` lấy đúng hai run của job, có `paramDiff` và `note` của job. Đi qua luồng thật `prepare → result → end` với Mongo: job `SUCCEEDED`, `result` có `winner`, `summary`, `keyDifferences`.

#### UT-32 — Reply giới hạn 20 thread và xử lý danh sách rỗng
- AC: AC-06. Repo/lớp test dự kiến: `TB` — `ReplyFlowBlockTest`.
- Điều kiện đầu: có 21 thread AWAITING_AI và 1 thread AI_REPLIED.
- Bước và dữ liệu: prepare với `allAwaiting=true`; ca khác không có thread đang chờ.
- Kết quả đo được: data có tối đa 20 thread AWAITING_AI, không chứa AI_REPLIED; danh sách rỗng trả `Done(DONE,{replied:[],skipped:[]})`.
- Bổ sung: mỗi thread trong data có `threadId`, tiêu đề hoặc mốc neo và toàn bộ tin nhắn (người viết, nội dung), đủ để AI trả lời; `note` là ghi chú của job.

#### UT-33 — Reply từng thread, bỏ qua từng lỗi riêng
- AC: AC-06. Repo/lớp test dự kiến: `TB` — `ReplyFlowBlockTest`.
- Điều kiện đầu: prepared có thread t1/t2; t2 đóng giữa prepare/apply; t3 không nằm trong prepared; t4 không có reply; run phụ có replies=[] và skipped=[].
- Bước và dữ liệu: apply replies cho t1/t2/t3/t4 và output rỗng.
- Kết quả đo được: t1 được post đúng 1 lần; t2/t3/t4 nằm trong skipped với reason không rỗng; thread hợp lệ vẫn được trả lời; output hoàn toàn rỗng trả `unusable`.
- Bổ sung: trước khi post phải đọc lại thread, chỉ post khi còn `AWAITING_AI` (chạy lại `apply` sau lỗi giữa chừng không post trùng). Đi qua `ThreadCommandService` thật với Mongo: thread chuyển `AI_REPLIED`, job `SUCCEEDED`.

#### UT-34 — Seed compare/reply và prompt
- AC: AC-05, AC-06, AC-14. Repo/lớp test dự kiến: `AG` — `TradebotFlowDefinitionTest`, `FlowSeederTest`.
- Điều kiện đầu: provider trade-bot có compare/reply; model roles review/cheap tồn tại.
- Bước và dữ liệu: seed `tradebot.compare` và `tradebot.reply`, kiểm node/prompt.
- Kết quả đo được: hai flow published version 1; compare dùng role review, reply dùng cheap; prompt keys lần lượt `tradebot.compare`, `tradebot.reply`; validator 0 problem.

#### UT-53 — Callback `waiting: null` (hết chờ) không lỗi
- AC: AC-02, AC-10, AC-11. Repo/lớp test dự kiến: `TB` — `WorkflowRunCallbackControllerTest`, `FlowRunEventCommandServiceTest`.
- Điều kiện đầu: run đang active, job RUNNING có `deadlineAt`.
- Bước và dữ liệu: POST `/v1/internal/workflow-runs/{runId}/waiting` body `{"waiting": null}` đúng role và `azp`; gọi thêm một lần cho run đã đóng.
- Kết quả đo được: cả hai trả 200; không gọi handler; job giữ nguyên status và `deadlineAt`. Hiện trạng: 500 vì đọc `command.until()` trên null, `ai-agent-mcrs` gửi đúng dạng này khi hết chờ.

#### UT-54 — Schema đầu ra của mọi khối AI hợp lệ ở chế độ strict
- AC: AC-03, AC-05, AC-06. Repo/lớp test dự kiến: `TB` — `FlowBlockOutputSchemaTest`.
- Điều kiện đầu: dữ liệu đủ để mỗi khối AI (`review`, `compare`, `reply`) trả `PreparedBlock.Ai`.
- Bước và dữ liệu: lấy `outputSchema` của từng khối, duyệt đệ quy mọi nút object (cả `items`).
- Kết quả đo được: nút nào có kiểu `object` (kể cả `["object","null"]`) đều có `additionalProperties: false` và `required` liệt kê đúng toàn bộ key của `properties`; không còn object tự do không khai `properties`. Trường tuỳ chọn khai kiểu cho phép `null`. Hiện trạng: model trả 400 `invalid_json_schema` nên mọi lượt AI đều lỗi.
- Schema `params` của bằng chứng liệt kê đúng các khoá mà `EvidenceValidator` nhận: `instrument`, `exitReason`, `window`, `year`, `minR`, `maxR`, `dimension`, `bucket`, `instrumentId`, `tradeNo`, `windowIndex`, `tf`, `from`, `to`; khoá nào cũng cho phép `null`.

#### UT-55 — `apply` nhận đầu ra strict có `null`
- AC: AC-03, AC-04, AC-06. Repo/lớp test dự kiến: `TB` — `ReviewFlowBlockTest`, `ReplyFlowBlockTest`.
- Điều kiện đầu: đầu ra AI đúng schema ở UT-54: `params` có đủ mọi khoá, khoá không dùng là `null`; `count: null`; một câu trả lời có `assessment: null`.
- Bước và dữ liệu: `apply` review có bằng chứng `TRADE` (`instrumentId`, `tradeNo`) và `TRADES_FILTER` (`window`); `apply` reply có và không có `assessment`.
- Kết quả đo được: dữ liệu lưu xuống chỉ còn các khoá `params` khác `null`; review được lưu, không báo khoá lạ; reply không có `assessment` được đăng với `assessment = null`. Mọi đầu ra giả đi qua `FlowStepCommandService.applyResult` (kể cả integration test) phải đúng schema strict: đủ mọi key, trường không dùng là `null`.

#### UT-56 — Dữ liệu gửi AI ghi mã sàn đúng dạng `SOURCE:SYMBOL`
- AC: AC-04, AC-05. Repo/lớp test dự kiến: `TB` — `ReviewFlowBlockTest`, `CompareFlowBlockTest`.
- Điều kiện đầu: run có `universe = [BINANCE_UM:BTCUSDT]`.
- Bước và dữ liệu: `prepare` review và compare.
- Kết quả đo được: `runSummary.universe` (review) và `runA/runB.summary.universe` (compare) là `["BINANCE_UM:BTCUSDT"]`. Hiện trạng: là `InstrumentId[source=..., symbol=...]`, AI chép lại làm `instrumentId` nên bằng chứng bị từ chối.

#### UT-57 — Lượt thử lại nhận lỗi đủ chi tiết
- AC: AC-04. Repo/lớp test dự kiến: `TB` — `FlowStepCommandServiceTest`.
- Điều kiện đầu: khối ném `ValidationException` có hai `FieldError` (`sections.weaknesses[0].evidence`, `sections.strengths[0].evidence[0].params.instrumentId`).
- Bước và dữ liệu: `applyResult`, rồi `prepare` attempt 2.
- Kết quả đo được: lỗi lưu ở step và `previousErrors` của attempt 2 chứa cả đường dẫn field lẫn thông điệp của từng lỗi (tối đa 10 lỗi). Lỗi không có field giữ nguyên thông điệp. Hiện trạng: chỉ còn "Review content failed validation".

#### UT-58 — AI biết mỗi loại bằng chứng cần tham số gì
- AC: AC-04, AC-06. Repo/lớp test dự kiến: `TB` — `FlowBlockOutputSchemaTest`, `ReviewFlowBlockTest`.
- Điều kiện đầu: như UT-54; run review có 3 cửa sổ walk-forward.
- Bước và dữ liệu: đọc schema bằng chứng của review và reply; `prepare` review.
- Kết quả đo được: schema bằng chứng có `description` nêu đủ sáu loại và khoá `params` của từng loại (`TRADES_FILTER`: instrument/exitReason/window/year/minR/maxR; `LOSS_GROUP`: dimension, bucket, trong đó `bucket` là `value` của `lossGroups`; `TRADE`: instrumentId, tradeNo; `WINDOW`: windowIndex từ 0; `INSTRUMENT`: instrumentId dạng `SOURCE:SYMBOL`; `CHART_RANGE`: instrumentId, tf, from, to), và nói khoá không dùng để `null`, chỉ trích dẫn thứ có trong dữ liệu. `runSummary.windowCount` = 3.

### Phase 3 — Draft, check, backtest, explore

#### UT-35 — Draft chỉ tạo setup DRAFT, lỗi rule không ghi gì
- AC: AC-07. Repo/lớp test dự kiến: `TB` — `DraftFlowBlockTest`.
- Điều kiện đầu: catalog có rule kind hợp lệ; có setup APPROVED dùng rule code `e2e-tradebot-ai-flows-rule-shared`.
- Bước và dữ liệu: apply rule/setup hợp lệ; tiếp đó apply rule sai schema; sau đó tạo version mới của shared rule.
- Kết quả đo được: setup mới status DRAFT; rule invalid trả unusable và số rule/setup được tạo không tăng; setup APPROVED không đổi status và compiled rule reference giữ version cũ.

- Bổ sung: đầu ra AI dùng `specJson`, `setupJson`, `searchSpaceJson` (chuỗi JSON); JSON hỏng hoặc sai kiểu → `unusable`, `previousErrors` nêu tên trường; không ghi gì. Schema của `draft` và `explore-report` đạt UT-54 (thêm vào `FlowBlockOutputSchemaTest`), `description` của ba trường JSON nêu đủ khoá bắt buộc; khối không khai `outcomes` khi flow đi thẳng, khối rẽ nhánh khai đúng outcome mà BPMN dùng.

#### UT-36 — Draft nhận previous round và yêu cầu setup cho explore
- AC: AC-07, AC-08. Repo/lớp test dự kiến: `TB` — `DraftFlowBlockTest`.
- Điều kiện đầu: ai_flow_steps có round trước `failReason=ZERO_SIGNALS`.
- Bước và dữ liệu: prepare `DRAFT_RULE`; apply job EXPLORE_IDEA output có `setup=null`.
- Kết quả đo được: previousRounds chứa `ZERO_SIGNALS`; EXPLORE_IDEA thiếu setup trả `unusable`, không ghi rule hoặc setup.
- Bổ sung: vòng mà tạo backtest run bị từ chối (ví dụ search space sai) hoặc hết ngân sách cũng nằm trong `previousRounds` kèm lý do, dù chưa có run.
- Bổ sung: vòng bị `check` đánh `fail` cũng nằm trong `previousRounds` kèm `failReason` (không chỉ vòng đã backtest), kiểm qua đường thật `ai_flow_steps`.

#### UT-37 — Check validate rule/setup và biên 0 tín hiệu
- AC: AC-07. Repo/lớp test dự kiến: `TB` — `CheckFlowBlockTest`.
- Điều kiện đầu: có draft hợp lệ với setup có 1 signal; các ca biên setup có 0 signal và không có draft.
- Bước và dữ liệu: chạy check cho từng ca, gồm rule kind được hỗ trợ và rule kind sai.
- Kết quả đo được: setup hợp lệ + ≥1 signal → PASS; zero signal → FAIL với reason; no draft → FAIL; rule kind hợp lệ → PASS, kind không hỗ trợ không tạo thay đổi dữ liệu.

#### UT-38 — Backtest lần đầu, pending, khởi động lại không tạo run trùng
- AC: AC-08, AC-09. Repo/lớp test dự kiến: `TB` — `BacktestFlowBlockTest`.
- Điều kiện đầu: experiment budget còn ít nhất 1; `backtest-wait=20s`; run mới còn RUNNING.
- Bước và dữ liệu: prepare tạo WALK_FORWARD run từ hypothesis/searchSpace, sau 20 giây chưa xong; gọi lại sau restart.
- Kết quả đo được: lần đầu gọi wait đúng tối đa 20 giây và trả Pending(resourceRef=runId); lần sau dùng lại cùng runId; số experiment = 1, số run = 1.
- Dữ liệu test giống thật: job đã có link `SETUP` do bước draft ghi; khối nhận `Clock` (test dùng đồng hồ cố định, không phụ thuộc ngày chạy).

#### UT-39 — Backtest mọi outcome, ngân sách và timeout 25 phút
- AC: AC-08, AC-09, AC-10. Repo/lớp test dự kiến: `TB` — `BacktestFlowBlockTest`.
- Điều kiện đầu: các run giả lập DONE/pass, DONE/fail, FAILED, CANCELLED, budget hết, và RUNNING quá 25 phút.
- Bước và dữ liệu: prepare từng run; thử thêm job đã STOPPED.
- Kết quả đo được: pass→PASS; fail/FAILED/CANCELLED→FAIL có reason/errorCode; hết budget→EXHAUSTED; quá 25 phút gọi cancel đúng 1 lần rồi FAIL; job STOPPED trả STOP và tạo 0 run.
- Bổ sung: tạo run lỗi tạm (lỗi hạ tầng hoặc `AppException` 5xx) thì lỗi được ném ra để flow thử lại, không tính là một vòng `fail`; job không có link `SETUP` → FAIL có reason, không tạo experiment hay run.

#### UT-40 — Explore report tính passCount và bestRunId
- AC: AC-08. Repo/lớp test dự kiến: `TB` — `ExploreReportFlowBlockTest`.
- Điều kiện đầu: round 1 pass expectancyR 0.7, round 2 pass 1.2, round 3 fail; ca phụ mọi round fail.
- Bước và dữ liệu: prepare/apply report cho hai bộ rounds.
- Kết quả đo được: ca đầu `passCount=2`, `bestRunId` là run round 2, summary không rỗng; ca không pass `passCount=0`, `bestRunId=null`.

#### UT-41 — Explore tích hợp Mongo kết thúc job có summary
- AC: AC-08. Repo/lớp test dự kiến: `TB` — `ExploreFlowIT`.
- Điều kiện đầu: Mongo thật test, experiment budget 2, run đầu fail và run thứ hai pass.
- Bước và dữ liệu: draft→check→backtest(fail)→draft→check→backtest(pass)→report→end DONE.
- Kết quả đo được: job SUCCEEDED; `passCount=1`; `bestRunId` trỏ run pass; có một experiment và hai backtest runs.
- Các bước phải có `createdAt` khác nhau (đồng hồ tiến), giống production.
- Mock đường ghi link đúng như production: tạo experiment/run thì job có link `EXPERIMENT`/`RUN`.

#### UT-42 — BPMN draft/explore đi đúng nhánh và hiện bước non-AI xong
- AC: AC-07, AC-08, AC-15. Repo/lớp test dự kiến: `AG` — `TradebotExploreEngineTest`, `TradebotFlowDefinitionTest`.
- Điều kiện đầu: engine in-memory, provider giả trả outcome có kiểm soát.
- Bước và dữ liệu: test draft check fail hết `maxRounds=3` lượt làm lại; explore fail rồi pass; explore luôn fail hết `maxRounds=10` lượt làm lại rồi report; provider backtest trả 503 2 lần rồi SKIP.
- Kết quả đo được: BPMN 0 problem; draft dừng sau đúng 4 lần check (1 lượt đầu + 3 lượt làm lại); explore đi lại draft khi fail, report sau đúng 11 backtest (1 + 10); 503 được retry, SKIP tiếp tục; check/backtest timeline FINISHED, end status DONE ở các nhánh report.
- `FlowSeederTest` cũ giả định chỉ có năm flow: fixture khai thêm `tradebot.draft`, `tradebot.explore` là đã có, giữ nguyên các kiểm tra.

#### UT-43 — Bỏ playbook dispatch nhưng giữ CHAT_SESSION qua MCP
- AC: AC-16. Repo/lớp test dự kiến: `TB` — `AiJobFlowPolicyTest` (case `policy_everyQueuedType_hasWorkflowKey`), `AiPlaybookSeederTest` (case `seeder_seedsOnlyChatSession`), test MCP phiên chat hiện có.
- Điều kiện đầu: tập job queued gồm REVIEW_RUN, COMPARE_RUNS, REPLY_THREADS, DRAFT_RULE, EXPLORE_IDEA và CHAT_SESSION.
- Bước và dữ liệu: kiểm policy, chạy `AiPlaybookSeeder`, gọi tool `tradebot_start_ai_session` với budget 1.
- Kết quả đo được: mọi queued job type đều có workflowKey; seeder chỉ còn playbook CHAT_SESSION; MCP mở đúng 1 CHAT_SESSION RUNNING và không tạo workflow run.
- Sau phase 3 không còn job mới đi agent task. Test e2e cho job cũ (`AiJobE2ETest`, `McpEndToEndTest`) nạp thẳng dữ liệu như đang có lúc deploy (playbook cũ version ≥ 1, job RUNNING có `agentTaskId`) rồi giữ nguyên các kiểm tra guard, log, callback, huỷ task.

#### UT-59 — Kết quả job DRAFT_RULE là kết quả bước soạn
- AC: AC-07. Repo/lớp test dự kiến: `TB` — test tích hợp Mongo cạnh `ExploreFlowIntegrationTest`.
- Điều kiện đầu: job DRAFT_RULE đang RUNNING.
- Bước và dữ liệu: draft (AI) → check PASS → end DONE.
- Kết quả đo được: job SUCCEEDED; `result` có `ruleRefs`, `setupRefs`, `summary` của bước soạn, không phải `{reason}` của `check`.

#### UT-60 — Kết quả AI có trường null vẫn hoàn tất
- AC: AC-07. Repo/lớp test dự kiến: `AG` — test cạnh `AgentTaskReconciler`, domain `AgentTask`.
- Điều kiện đầu: task đang RUNNING, SDK trả COMPLETED với output hợp schema, trong đó trường nullable là `null` (ở gốc và lồng trong object/list), ví dụ `{"rules":[],"hypothesis":null,"summary":"x"}`.
- Bước và dữ liệu: reconcile; lưu entity; đọc lại; gửi callback; flow nhận kết quả.
- Kết quả đo được: task COMPLETED, không có exception; giá trị `null` giữ nguyên hoặc bỏ key nhất quán; bước apply-result được gọi đúng một lần.

#### UT-61 — Bước soạn được cấp danh sách mã dùng được
- AC: AC-07. Repo/lớp test dự kiến: `TB` — test `DraftFlowBlock`; `AG` — test seed prompt `tradebot.draft`.
- Điều kiện đầu: có instrument active + sync READY, và instrument inactive hoặc chưa READY.
- Bước và dữ liệu: prepare bước draft cho DRAFT_RULE kind SETUP (không có universe) và cho EXPLORE_IDEA có universe.
- Kết quả đo được: `data.instruments` chỉ gồm mã active + READY dạng `SOURCE:SYMBOL`, sắp xếp ổn định; block khai báo biến `instruments`; prompt `tradebot.draft` có `{{instruments}}` và yêu cầu: setup phải lấy universe trong danh sách này, nếu yêu cầu không nêu mã thì tự chọn, nếu có universe của ý tưởng thì dùng đúng universe đó.

#### UT-62 — `outcome` trên dây là chữ thường, khớp khoá outcome của block
- AC: AC-07. Repo/lớp test dự kiến: `TB` — test controller nội bộ `workflow-runs` (serialize JSON thật).
- Điều kiện đầu: bước prepare trả SKIP/STOP có outcome; apply-result trả outcome.
- Bước và dữ liệu: gọi endpoint prepare và result, đọc JSON thô.
- Kết quả đo được: `outcome` là `pass`, `fail`, `exhausted`, `done`, `blocked`, `unusable` (chữ thường), hoặc `null` khi action RUN; trùng đúng `outcomes[].key` mà block khai báo. `action` giữ nguyên chữ hoa.

### Phase 4 — Signal grade và setup watch

#### UT-44 — Phát event sau thông báo, lỗi mở flow không đổi kết quả scan
- AC: AC-12. Repo/lớp test dự kiến: `TB` — `SignalScanCommandServiceTest`.
- Điều kiện đầu: scan tạo 1 signal, announcer và event publisher được ghi nhận thứ tự.
- Bước và dữ liệu: scan kết quả 1 signal; lần hai cho `FlowRunPort.start` ném lỗi.
- Kết quả đo được: `announcer.announce` xảy ra trước publish `NewSignalsAnnounced`; kể cả start lỗi signal vẫn được lưu và thông báo, scan result không đổi.

#### UT-45 — Starter tuân cờ và không start trùng signal
- AC: AC-12. Repo/lớp test dự kiến: `TB` — `SignalGradeFlowStarterTest`.
- Điều kiện đầu: một `NewSignalsAnnounced` có signal id `sig-e2e-01`; cờ lần lượt false/true.
- Bước và dữ liệu: phát event 2 lần với cờ off; bật cờ rồi phát 2 lần.
- Kết quả đo được: cờ off gọi start 0 lần; cờ on gọi đúng 1 lần với `tradebot.signal-grade`, runId `grade-sig-e2e-01`, businessKey `SIGNAL:sig-e2e-01`.

#### UT-46 — Grade hợp lệ lưu, grade lạ bị từ chối
- AC: AC-12. Repo/lớp test dự kiến: `TB` — `SignalGradeFlowBlockTest`, `SignalGradeCommandServiceTest`.
- Điều kiện đầu: signal tồn tại và có setup stats/candles; ca phụ signal bị xoá.
- Bước và dữ liệu: apply `STRONG`, comment `e2e-tradebot-ai-flows-grade`; apply level `UNKNOWN`; prepare missing signal.
- Kết quả đo được: grade hợp lệ lưu level/comment/gradedAt; UNKNOWN trả `unusable` và không đổi grade; signal missing trả STOP có reason.
- Bổ sung: output schema khai `comment` là `string` (không nhận `null`), vì web và prompt đều coi là chuỗi; `apply` vẫn nhận phải `comment` null/thiếu thì lưu chuỗi rỗng, không để `grade.comment` là `null`.
- Bổ sung: "không đổi grade" kiểm bằng `updateGrade` được gọi đúng 1 lần (lượt hợp lệ) sau cả hai lượt apply, không phải `never()`.
- Bổ sung (nến): `candles` là 50 nến đúng **khung trigger của tín hiệu** (tín hiệu H1 → nến H1), kết thúc ở chính nến tín hiệu (`barTime` là giờ mở), lấy qua `CandleQueryService.loadSeries`. Không dùng nến M15 cho tín hiệu khung khác. Test được đổi phần stub nến cho khớp.
- Bổ sung (trường nến): mỗi phần tử `candles` chỉ gồm `openTime, open, high, low, close, volume`. Series không có `quoteVolume`, nên không được gửi trường đó với giá trị 0 giả. Test đổi cách đọc phần tử cho khớp.

#### UT-47 — SetupWatchPolicy biên số tín hiệu, delta và 7 ngày
- AC: AC-13. Repo/lớp test dự kiến: `TB` — `SetupWatchPolicyTest`.
- Điều kiện đầu: `now=t0`.
- Bước và dữ liệu: đánh giá (10,-0.2,null), (9,-1.0,null), (10,-0.19,null), (10,null,null), `lastWatchedAt=t0-6d`, `t0-7d`.
- Kết quả đo được: lần lượt true, false, false, false, false, true; ngưỡng là closedSignals≥10, delta≤-0.2, đủ 7 ngày.

#### UT-48 — Tick theo cờ, idempotent trong ngày và phân quyền
- AC: AC-13. Repo/lớp test dự kiến: `TB` — `SetupWatchCommandServiceTest`, `AiWatchControllerTest`.
- Điều kiện đầu: 1 setup APPROVED đủ ngưỡng; test token thiếu, role sai, caller có `TRADE_BOT_SERVICE`.
- Bước và dữ liệu: gọi `POST /v1/internal/ai-watch/tick` hai lần cùng ngày; lặp với feature flag false.
- Kết quả đo được: thiếu token 401; role sai 403; caller có `TRADE_BOT_SERVICE` 200; lần đầu mở một setup, lần hai mở 0; cờ off trả `opened=[]`, không tạo run/thread.
- Bổ sung (cô lập lỗi): một setup lỗi (`compare` ném lỗi, hoặc `FlowRunPort.start` ném lỗi) không làm hỏng các setup khác trong cùng tick; start lỗi thì không tính là đã phân tích, tick sau được thử lại.

#### UT-49 — Mở thread chỉ bằng actor AI và thread chờ người
- AC: AC-13. Repo/lớp test dự kiến: `TB` — `ThreadCommandServiceTest`.
- Điều kiện đầu: setup APPROVED có approval run; thread create input có nội dung `e2e-tradebot-ai-flows-watch`.
- Bước và dữ liệu: gọi `openByAi` bằng actor người, rồi actor AI; thread AI gửi message theo state machine từ AWAITING_AI.
- Kết quả đo được: actor người ném 403; actor AI tạo 1 thread neo `AnchorType.RUN` đúng approval runId và status là trạng thái do `ThreadStateMachine.onAiMessage(AWAITING_AI)` trả về (`statusWaitingForUser`).
- Bổ sung (chữ ký): `openByAi(command, actor, flowRunId)`; id luồng suy ra từ `flowRunId` (cùng `flowRunId` → trả luồng đã có, kể cả khi hai lượt apply chạy đồng thời; `flowRunId` khác → luồng mới dù cùng run phê duyệt). Test cũ chỉ đổi lời gọi cho khớp chữ ký.

#### UT-50 — Setup-watch chỉ tạo một thread và giữ APPROVED
- AC: AC-13. Repo/lớp test dự kiến: `TB` — `SetupWatchFlowBlockTest`.
- Điều kiện đầu: setup APPROVED, comparison deltaExpectancyR=-0.25, 20 closed signals; lần đầu chưa có watch trong 7 ngày.
- Bước và dữ liệu: apply summary/suggestion, gọi lại cùng run.
- Kết quả đo được: có đúng 1 discussion thread, thread neo approval run; setup status vẫn APPROVED; lần lặp không tạo thread thứ hai.
- Bổ sung (khoá chống trùng): chống trùng theo **lượt flow** (`runId`), không theo run backtest. Run phê duyệt đã có sẵn luồng của người thì setup-watch vẫn mở luồng riêng; lượt watch khác (tuần sau, `runId` khác) mở luồng mới; apply lại cùng lượt không tạo thêm.

#### UT-51 — Seed đủ bảy flow tradebot
- AC: AC-03, AC-05, AC-06, AC-07, AC-08, AC-12, AC-13, AC-14, AC-15. Repo/lớp test dự kiến: `AG` — `TradebotFlowDefinitionTest`, `FlowSeederTest`.
- Điều kiện đầu: provider block catalogue có 9 block; model roles review và cheap tồn tại.
- Bước và dữ liệu: seed 7 workflow keys theo spec.
- Kết quả đo được: `seeder_hasSevenTradebotFlows` pass; có đúng bảy key `tradebot.review/compare/reply/draft/explore/signal-grade/setup-watch`; mỗi flow có BPMN, prompt key tương ứng, service `trade-bot-mcrs` và validator 0 problem.
- Bổ sung: seed prompt tăng từ 16 lên 18 key; các test cũ đếm số flow/prompt được cập nhật đúng con số mới.

#### UT-52 — Mapper và hai panel render grade đúng hoặc không render
- AC: AC-12. Repo/lớp test dự kiến: `WEB` — `be-contract.spec.ts` (mapper), `open-signals.component.spec.ts`, `signal-history.component.spec.ts` và `trade-bot.i18n.spec.ts` (i18n).
- Điều kiện đầu: DTO signal có `grade={level:"STRONG",comment:"e2e-tradebot-ai-flows-grade"}`; ca phụ không có grade.
- Bước và dữ liệu: map DTO; render open signals và signal history với cả hai fixtures.
- Kết quả đo được: model grade giữ nguyên level/comment; cả hai panel hiển thị nhãn STRONG và comment; signal không grade không có nhãn/comment grade; key i18n vi/en khớp.
- Bổ sung: hiện nhãn đã dịch, không hiện mã enum: vi `Mạnh` / `Trung bình` / `Yếu`, en `Strong` / `Normal` / `Weak` cho STRONG / NORMAL / WEAK.

## E2E-xx — Môi trường thật

E2E chạy Chromium thật và service từ nhánh feature, không mock API/SDK, không bypass Keycloak. Các ca callback có thể gửi payload kiểm thử trực tiếp tới service thật để ép nhánh lỗi; không thay service bằng fake. Test không gọi mạng công khai ngoài các service hạ tầng được khai báo.

#### UT-63 — API tín hiệu trả `grade` đúng hợp đồng web đọc
- AC: AC-12. Repo/lớp test dự kiến: `TB` — test serialize JSON của API tín hiệu; lưu/đọc `SignalEntity`.
- Điều kiện đầu: một signal đã chấm và một signal chưa chấm.
- Bước và dữ liệu: đọc danh sách và chi tiết, xem JSON thô; lưu rồi đọc lại entity.
- Kết quả đo được: `grade` = `{"level":"STRONG|NORMAL|WEAK","comment":string,"gradedAt":chuỗi ISO}`; chưa chấm thì `grade` là `null`; document cũ không có trường grade vẫn đọc được; lưu lại signal (đổi trạng thái) không làm mất grade đã chấm.

#### UT-64 — `data` của mọi khối mã hoá được bằng codec thật
- AC: AC-12, AC-13. Repo/lớp test dự kiến: `TB` — `SignalGradeFlowBlockTest`, `SetupWatchFlowBlockTest`.
- Điều kiện đầu: dữ liệu đủ trường như thật (tín hiệu có `facts`, `plan`, `context`, `outcome`, thời điểm; so sánh live/backtest có `backtest` và `null`).
- Bước và dữ liệu: gọi `prepare` rồi đưa `data` qua `FlowStepJsonCodec` thật (không mock); chạy cả hai khối qua `FlowStepCommandService.prepare` nếu được.
- Kết quả đo được: không ném lỗi "JSON-compatible"; giải mã lại giữ nguyên `signal.id`, mã setup, `barTime` dạng chuỗi ISO, nến và danh sách `recentSignals`.

#### UT-65 — `AG` lưu được dữ liệu khối có khoá chứa dấu chấm
- AC: AC-12. Repo/lớp test dự kiến: `AG` — test mapping Mongo của `AgentTaskEntity` bằng converter đúng cấu hình ứng dụng.
- Điều kiện đầu: `inputData`/`requestContext` có khoá `trend.maSlow` ở nhiều tầng (map lồng, map trong list), giống `signal.facts` của trade-bot.
- Bước và dữ liệu: ghi entity qua converter rồi đọc lại; chạy cả đường lưu thật nếu có Mongo.
- Kết quả đo được: không ném `MappingException`; đọc lại giữ nguyên tên khoá có dấu chấm và giá trị; dữ liệu cũ không có dấu chấm đọc như trước; prompt ghép từ dữ liệu vẫn thấy khoá gốc.

### Điều kiện môi trường

| Thành phần | URL/biến môi trường cần có | Điều kiện cụ thể |
|---|---|---|
| Web / Chromium | `E2E_APP_BASE_URL` (đã có trong `.env.example`) | Web build từ nhánh feature; Playwright project Chromium; chạy viewport 375px và 1440px cho luồng UI. |
| Trade-bot API | `E2E_TRADE_BOT_BASE_URL` | `trade-bot-mcrs` từ nhánh feature, Mongo thật của namespace E2E, health/readiness UP. |
| AI Agent API | `E2E_AI_AGENT_BASE_URL` | `ai-agent-mcrs` từ nhánh feature; Mongo và PostgreSQL Flowable thật riêng; `WORKFLOW_FLOWABLE_ENABLED=true`; bảy workflow đã publish. |
| Keycloak | `E2E_KEYCLOAK_BASE_URL`, `E2E_KEYCLOAK_USERNAME`, `E2E_KEYCLOAK_PASSWORD` | Realm thật của namespace test. Tài khoản người dùng chỉ có role được nêu ở từng ca; không lưu giá trị bí mật trong file. |
| Role user | `E2E_TRADE_BOT_VIEWER_USERNAME`, `E2E_TRADE_BOT_VIEWER_PASSWORD`, `E2E_TRADE_BOT_ADMIN_USERNAME`, `E2E_TRADE_BOT_ADMIN_PASSWORD` | Viewer để tạo 403; admin/operator để thao tác web/CRUD. Chỉ tên biến, giá trị ở `.env` local/secret. |
| Service account đúng `azp` | `E2E_AI_AGENT_CLIENT_ID`, `E2E_AI_AGENT_CLIENT_SECRET` | Client ID tương ứng `ai-agent-mcrs`; service account có `TRADE_BOT_SERVICE`; audience gồm `trade-bot-mcrs`. |
| Caller scheduler | `E2E_JOB_SERVICE_CLIENT_ID`, `E2E_JOB_SERVICE_CLIENT_SECRET` | Service account của job-service có `TRADE_BOT_SERVICE`; dùng gọi `/v1/internal/ai-watch/tick`. |
| Caller sai `azp` | `E2E_WRONG_AZP_CLIENT_ID`, `E2E_WRONG_AZP_CLIENT_SECRET` | Token có `TRADE_BOT_SERVICE` nhưng không phải client `ai-agent-mcrs`; API khối và callback phải trả 403. |
| AI SDK | `E2E_AI_AGENT_SDK_BASE_URL` | `ai-agent-sdk-service` thật; agent code `trade-bot-flow-agent` được khai báo, không bật MCP; dùng model account sẵn có, không tạm ngừng. |
| Cờ và cấu hình | `WORKFLOW_FLOWABLE_ENABLED`, `TRADE_BOT_AI_SIGNAL_GRADE_ENABLED`, `TRADE_BOT_AI_SETUP_WATCH_ENABLED`, `TRADE_BOT_BACKTEST_SYNC_MAX_WAIT`, `TRADE_BOT_AI_FLOW_BACKTEST_LIMIT` | Bật Flowable; hai cờ đặt theo từng case. Hai giá trị thời gian chỉ hạ xuống ở bước timeout (khởi động lại instance của nhánh), sau đó trả về mặc định. |
| Dữ liệu thật | Không cần ghi connection string | Database riêng cho E2E trên máy chủ Mongo và PostgreSQL thật; Keycloak thật; cần sẵn dữ liệu nến cho setup/run fixture (đồng bộ vào database E2E trước khi chạy). |

Các biến `E2E_*` mới chỉ là tên cấu hình cần cấp; chỉ `E2E_APP_BASE_URL`, `E2E_KEYCLOAK_USERNAME`, `E2E_KEYCLOAK_PASSWORD` đang có trong `.env.example`. Agent account, role, URL và giá trị bí mật không được ghi vào file này.

### Phase 0

#### E2E-01 — Tạo run SYNC/ASYNC, batch và quyền RunController
- AC: AC-17. Repo kiểm: `TB`, `WEB`; file dự kiến `TB/e2e/tradebot-ai-flows/` dùng Playwright APIRequestContext/Chromium.
- Điều kiện đầu: experiment `e2e-tradebot-ai-flows-exp-sync` có setup DRAFT version 1; có đủ dữ liệu nến cho run kết thúc; test role viewer và role cho phép.
- Bước và dữ liệu: POST run đơn `execution=ASYNC` rồi hỏi `GET /v1/runs/{id}` tới khi xong (tối đa 65 phút); POST run đơn `SYNC` với cấu hình mặc định; khởi động lại instance của nhánh với `TRADE_BOT_BACKTEST_SYNC_MAX_WAIT=1s`, POST `SYNC` một run dài hơn 1 giây, rồi trả cấu hình về mặc định; batch 2 run `ASYNC`; trên POST run và batch gửi không token, token viewer, token có `DRAFT_WRITE`.
- Kết quả đo được: ASYNC trả 200 có `runId`, không có `run`, sau đó run đạt trạng thái cuối; SYNC trả 200 với `run.status=DONE`; bước hạ max wait trả 504 `TRADE_BOT_RUN_WAIT_TIMEOUT` kèm `runId`, run không bị huỷ và vẫn chạy tới trạng thái cuối; batch 2 phần tử tạo đúng 2 run; thiếu token 401, viewer 403, `DRAFT_WRITE` 200.

### Phase 1

#### E2E-02 — Danh mục block và auth matrix
- AC: AC-01. Repo kiểm: `TB`, `AG`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: provider `trade-bot-mcrs` được cấu hình trong AG; block seed 9 keys.
- Bước và dữ liệu: GET `/v1/internal/workflow-blocks` bằng không token, viewer, service token sai azp, và AI-agent service token đúng azp.
- Kết quả đo được: 401, 403, 403, 200; response 200 có đúng 9 keys, mỗi descriptor có 17 keys JSON, service/kind/live đúng contract; sai azp có `FLOW_CALLER_FORBIDDEN`.
- Bổ sung: hợp đồng outcome giữa `TB` và `AG` — khối đi thẳng tới `end` (`tradebot-review`, `-compare`, `-reply`) phải trả `outcomes: []`; `AG` bắt buộc có khối rẽ nhánh sau mọi khối có khai outcome (unit test ở `TB`: descriptor của 3 khối này có `outcomes` rỗng).
- Bổ sung: sau khi `AG` khởi động, cả flow `tradebot.review`, `tradebot.compare`, `tradebot.reply` phải ở trạng thái đã publish (có `publishedVersion`) và có process definition trong Flowable; `POST /v1/admin/workflows/{key}/publish` không trả `WORKFLOW_INVALID`.

#### E2E-03 — Callback auth matrix và idempotency trên DB thật
- AC: AC-02. Repo kiểm: `TB`, `AG`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: workflow/run `e2e-tradebot-ai-flows-run-idempotent-01` active; test tạo được node review và step result hợp schema.
- Bước và dữ liệu: trên từng callback prepare/result/waiting/end gọi thiếu token, token viewer, service token sai azp, rồi token ai-agent đúng; gọi prepare và result hợp lệ hai lần cùng `(runId,nodeId,round=1,attempt=1)`.
- Kết quả đo được: mỗi endpoint 401/403/403/2xx; result và prepare trả lại response/outcome cũ; DB chỉ có một `ai_flow_steps` cho stepKey; end handler ghi một lần; waiting không tạo step phụ.

#### E2E-04 — REVIEW_RUN thành công và link review
- AC: AC-03. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: run DONE có ít nhất 1 losing trade và evidence hợp lệ; agent/model account available.
- Bước và dữ liệu: dùng run `e2e-tradebot-ai-flows-run-review-success` có losing trade/evidence; tạo REVIEW_RUN với note `e2e-tradebot-ai-flows-review-success`; để flow chạy thật tới end.
- Kết quả đo được: workflow runId bằng jobId và businessKey bằng targetKey; job chuyển RUNNING rồi SUCCEEDED; đúng 1 review được lưu, `resultLinks` có REVIEW trỏ id review; job deadline ban đầu xấp xỉ now+60m.

#### E2E-05 — Review evidence sai hết retry
- AC: AC-04. Repo kiểm: `TB`, `AG`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: run `e2e-tradebot-ai-flows-run-review-bad-evidence` DONE; admin sửa được prompt `tradebot.review` trên instance `ai-agent-mcrs` của nhánh; block retry 1 lần.
- Bước và dữ liệu: ghi version prompt hiện tại; thêm chỉ thị bắt mọi bằng chứng trỏ tới id `e2e-tradebot-ai-flows-evidence-missing`; tạo REVIEW_RUN với note `e2e-tradebot-ai-flows-review-bad-evidence`; chờ flow kết thúc; khôi phục nội dung prompt trong `finally`. Riêng nhánh fence: trên một run khác, tự gọi `prepare` với `nodeId=e2e-direct` rồi gửi `result` có `structuredOutput` là JSON bọc trong rào ```` ```json ````.
- Kết quả đo được: có 2 attempt, attempt 2 nhận lỗi của attempt 1; job cuối FAILED, số review tăng 0, không có link REVIEW. Nhánh fence trả `unusable`, không HTTP 500, số review tăng 0. Nếu AI không chèn id giả thì case ghi là chưa kiểm được, không tính pass.

#### E2E-06 — Model account unavailable không làm timeout job
- AC: AC-11. Repo kiểm: `TB`, `AG`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: hai job REVIEW_RUN đang RUNNING (note `e2e-tradebot-ai-flows-wait-review` và `e2e-tradebot-ai-flows-wait-null`). Không tạm ngừng model account thật vì dùng chung với dịch truyện; nhánh chờ model của flow kiểm ở UT-30 và test engine của `AG`.
- Bước và dữ liệu: bằng service account `ai-agent-mcrs`, gửi callback `waiting` cho job thứ nhất với `until` = thời điểm gửi + 90 phút, cho job thứ hai với `until=null`; đọc lại job.
- Kết quả đo được: cả hai callback trả 200, job vẫn RUNNING; deadline job thứ nhất = `until`+60 phút; job thứ hai = thời điểm nhận callback +60 phút (sai số tối đa 5 giây); không job nào TIMED_OUT và không có job trùng.

### Phase 2

#### E2E-07 — Compare lưu winner thuộc enum
- AC: AC-05. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: hai run DONE độc lập có label `e2e-tradebot-ai-flows-compare-A` và `e2e-tradebot-ai-flows-compare-B`, metrics khác nhau.
- Bước và dữ liệu: tạo COMPARE_RUNS target hai run và chờ flow kết thúc.
- Kết quả đo được: job SUCCEEDED; có đúng 1 comparison; `winner` thuộc `{A,B,NONE}`; summary không rỗng và keyDifferences là mảng.

#### E2E-08 — Reply thread chờ và thread đóng đồng thời
- AC: AC-06. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: tạo thread `e2e-tradebot-ai-flows-reply-open` và `e2e-tradebot-ai-flows-reply-closing` với body prefix; cả hai AWAITING_AI trước prepare; thread thứ hai được resolve giữa prepare và result.
- Bước và dữ liệu: tạo REPLY_THREADS, gồm reply `e2e-tradebot-ai-flows-reply-opened` cho thread còn mở và một item cho thread vừa đóng.
- Kết quả đo được: thread còn mở nhận đúng một AI message và status chuyển theo state machine; thread đóng nằm trong `skipped` với reason không rỗng; jobResult phản ánh đúng số replied/skipped; không tạo thread mới.

### Phase 3

#### E2E-09 — Draft validation tối đa ba lượt và chỉ tạo DRAFT
- AC: AC-07. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: catalog rule thật có ít nhất một kind hợp lệ; setup APPROVED độc lập `e2e-tradebot-ai-flows-approved-guard`.
- Bước và dữ liệu: tạo DRAFT_RULE với descriptions `e2e-tradebot-ai-flows-draft-valid` và `e2e-tradebot-ai-flows-draft-invalid`; chạy nhánh output hợp lệ và nhánh validation fail lặp tới giới hạn.
- Kết quả đo được: output hợp lệ tạo setup status DRAFT; mọi setup tạo từ job vẫn DRAFT; nhánh lỗi chạy đúng 1 lượt đầu + 3 lượt làm lại (4 lần check) rồi job FAILED; setup APPROVED ban đầu giữ status và compiled rule reference nguyên vẹn.

#### E2E-10 — Explore summary cho pass, budget exhausted và rounds exhausted
- AC: AC-08, AC-15. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: dữ liệu nến thật và setup hợp lệ; mỗi job có experiment budget độc lập; `dt:maxRounds` theo flow (3 draft/check, 10 backtest) là số lượt làm lại, không tính lượt đầu.
- Bước và dữ liệu: chạy ba EXPLORE_IDEA `e2e-tradebot-ai-flows-explore-pass`, `e2e-tradebot-ai-flows-explore-budget`, `e2e-tradebot-ai-flows-explore-rounds`: pass ở vòng 2; budget=1 nhưng backtest chưa pass; budget đủ nhưng backtest fail hết 10 lượt làm lại.
- Kết quả đo được: cả ba kết thúc qua report; pass case `passCount=1` và bestRunId trỏ run pass; budget case status/output exhausted với summary; rounds case dừng sau 11 backtest (1 + 10 lượt làm lại), report có `bestRunId=null` nếu không pass; timeline check/backtest có FINISHED hiển thị “xong”.

#### E2E-11 — Backtest qua nhiều prepare và timeout 25 phút
- AC: AC-09. Repo kiểm: `TB`, `AG`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: walk-forward run `e2e-tradebot-ai-flows-backtest-pending` chạy lâu hơn 20 giây.
- Bước và dữ liệu: gửi đồng thời hai POST `prepare` cho cùng `(runId,nodeId,round=1,attempt=1)`, gọi lại theo chu kỳ một phút tới khi xong; với run thứ hai, huỷ run bằng API rồi gọi lại `prepare`; với run thứ ba, khởi động lại instance với `TRADE_BOT_AI_FLOW_BACKTEST_LIMIT=5s` rồi gọi `prepare` tới khi quá hạn, sau đó trả cấu hình về mặc định.
- Kết quả đo được: hai request đồng thời tạo đúng 1 step và 1 backtest run; khi chưa xong trả 503 `TRADE_BOT_FLOW_STEP_PENDING`, lần gọi sau trả SKIP với outcome của cùng runId; run bị huỷ trả outcome fail ngay ở lần gọi kế; run quá hạn bị cancel đúng 1 lần và trả fail. Run `FAILED` kiểm ở UT-01/UT-39.

#### E2E-12 — Stop huỷ flow, backtest và chặn result muộn
- AC: AC-10. Repo kiểm: `TB`, `AG`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: job `e2e-tradebot-ai-flows-explore-stop` đang có workflow RUNNING và backtest resourceRef RUNNING.
- Bước và dữ liệu: POST stop cho job; sau khi cancel ack, gửi result callback trễ cho step cũ bằng output `e2e-tradebot-ai-flows-late-result`.
- Kết quả đo được: job STOPPED; ai-agent workflow status STOPPED với reason USER_CANCELLED (ai-agent không có trạng thái CANCELLED); backtest CANCELLED; callback muộn trả `unusable`; số setup/review/result records không tăng sau stop.

#### E2E-13 — Timeline check/backtest hiển thị “xong”
- AC: AC-15. Repo kiểm: `TB`, `AG`, `WEB`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: flow explore có check trả PASS và backtest trả PASS.
- Bước và dữ liệu: mở timeline run `e2e-tradebot-ai-flows-explore-timeline` bằng tài khoản admin/viewer có quyền đọc.
- Kết quả đo được: timeline có step `tradebot-check` và `tradebot-backtest`; mỗi step event FINISHED và UI hiển thị nhãn i18n tương ứng “xong”, không hiện “bỏ qua”.

### Phase 4

#### E2E-14 — Signal được thông báo trước, grade chạy sau theo cờ
- AC: AC-12. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`, `WEB`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: signal fixture `e2e-tradebot-ai-flows-signal-01` và `e2e-tradebot-ai-flows-signal-02`; lần một đặt cờ grade false và trỏ địa chỉ ai-agent của instance trade-bot nhánh tới cổng không ai nghe (không dừng service dùng chung), lần hai bật cờ và trỏ đúng.
- Bước và dữ liệu: scan signal `e2e-tradebot-ai-flows-signal-01`; quan sát event/thông báo; lặp trên `e2e-tradebot-ai-flows-signal-02` với cờ true.
- Kết quả đo được: lần một vẫn có 1 signal và 1 notification, không có workflow run/grade; lần hai notification được phát trước flow start, sau đó grade level thuộc `{STRONG,NORMAL,WEAK}` và comment khác rỗng; Web hiển thị label/comment trong open-signals và signal-history cho signal fixture tương ứng.

#### E2E-15 — Setup watch một lần/7 ngày và role/azp
- AC: AC-13. Repo kiểm: `TB`, `AG`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: setup `e2e-tradebot-ai-flows-watch-eligible` APPROVED có 10 closed signals, deltaExpectancyR=-0.20, chưa watched 7 ngày; `e2e-tradebot-ai-flows-watch-nine` có 9 signals; `e2e-tradebot-ai-flows-watch-delta` có delta=-0.19; feature flag bật.
- Bước và dữ liệu: gọi tick không token, token viewer, rồi service account job-service; gọi tick hai lần cùng ngày.
- Kết quả đo được: 401, 403, 200; chỉ setup ở ngưỡng được mở, `opened` có đúng một setup; lần gọi hai không mở thêm run/thread; số thread của setup +1; status setup vẫn APPROVED. Khi cờ false: 200 với `opened=[]`, không mở workflow.

#### E2E-16 — Prompt sửa trên web dùng ngay ở lần gọi kế tiếp
- AC: AC-14. Repo kiểm: `WEB`, `AG`, `TB`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/`.
- Điều kiện đầu: prompt `tradebot.review` hiện version N; admin đăng nhập Web; agent/model account available.
- Bước và dữ liệu: sửa prompt bằng cách thêm chỉ thị nhận diện `e2e-tradebot-ai-flows-prompt-revision`, lưu baseVersion N; sau đó tạo REVIEW_RUN mới.
- Kết quả đo được: save trả version N+1; run mới dùng prompt version N+1 trong timeline/task record; SDK nhận request mới sau save có revision mới; không deploy/restart service; run trước save vẫn ghi version N.

#### E2E-17 — CHAT_SESSION và MCP không đổi hành vi
- AC: AC-16. Repo kiểm: `TB`, `ai-agent-sdk-service`; file dự kiến `TB/e2e/tradebot-ai-flows/` dùng MCP client thật.
- Điều kiện đầu: MCP `/mcp` bật, Keycloak AI role/token hợp lệ, service thật có model account.
- Bước và dữ liệu: gọi tool `tradebot_start_ai_session` với budget 1 và note `e2e-tradebot-ai-flows-chat`; gọi một tool MCP backtest hiện có trong session rồi dừng job.
- Kết quả đo được: session trả jobId, `alreadyRunning=false`, `AiJob.type=CHAT_SESSION`; MCP tool tiếp theo được guard chấp nhận theo jobId; không có `ai_flow_runs` cho session; stop chuyển job STOPPED và MCP `/mcp` vẫn reachable.

## Bảng phủ AC → UT / E2E

| AC | UT | E2E | Trạng thái |
|---|---|---|---|
| AC-01 | UT-06, UT-07, UT-17 | E2E-02, E2E-03 | Đủ |
| AC-02 | UT-08–UT-17, UT-53 | E2E-03 | Đủ |
| AC-03 | UT-18–UT-20, UT-22, UT-24–UT-25, UT-27, UT-30, UT-51, UT-54, UT-55 | E2E-04 | Đủ |
| AC-04 | UT-12, UT-14, UT-24, UT-26, UT-55, UT-56, UT-57, UT-58 | E2E-05 | Đủ |
| AC-05 | UT-31, UT-34, UT-51, UT-54, UT-56 | E2E-07 | Đủ |
| AC-06 | UT-11, UT-32–UT-34, UT-51, UT-54, UT-55, UT-58 | E2E-08 | Đủ |
| AC-07 | UT-14, UT-35–UT-37, UT-42, UT-51 | E2E-09 | Đủ |
| AC-08 | UT-36, UT-38–UT-42, UT-51 | E2E-10 | Đủ |
| AC-09 | UT-09–UT-10, UT-38–UT-39 | E2E-11 | Đủ |
| AC-10 | UT-09, UT-13, UT-16–UT-17, UT-21–UT-22, UT-39, UT-51, UT-53 | E2E-03, E2E-12 | Đủ |
| AC-11 | UT-16, UT-23, UT-53 | E2E-06 | Đủ |
| AC-12 | UT-44–UT-46, UT-52 | E2E-14 | Đủ |
| AC-13 | UT-47–UT-50, UT-51 | E2E-15 | Đủ |
| AC-14 | UT-27, UT-29–UT-30, UT-34, UT-51 | E2E-16 | Đủ |
| AC-15 | UT-28, UT-30, UT-42, UT-51 | E2E-10, E2E-13 | Đủ |
| AC-16 | UT-18, UT-43 | E2E-17 | Đủ |
| AC-17 | UT-01–UT-05 | E2E-01 | Đủ |

## Chỗ spec/plan lệch với mã nguồn

1. `FlowSeeder` hiện chỉ seed translation, `FlowSeed` chưa có `service` và `seedDefinition` gán cứng `DEFAULT_SERVICE`; Task 6 yêu cầu thêm service per seed. Bằng chứng: `/home/user/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/workflow/application/FlowSeeder.java:23-27`, `:120-139`.
2. `FlowQueryService.blocks()` chỉ truy vấn một provider theo service; chưa có `allBlocks()`. `BlockPromptVariables` gọi `flows.blocks()` mặc định nên prompt variables hiện chỉ dựa provider mặc định. Plan Task 6 yêu cầu gom mọi provider và không để provider lỗi che provider khác. Bằng chứng: `/home/user/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/workflow/application/FlowQueryService.java:53-60`, `/home/user/ai-agent-mcrs/src/main/java/com/lamld/aiAgent/modules/workflow/application/BlockPromptVariables.java:17-28`.
3. Backtest hiện chưa nhận `execution`; response chỉ có `runId`; endpoint create và batch còn trả 202. AC-17/Task 1 cần SYNC/ASYNC và status 200. Bằng chứng: `/home/user/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/backtest/api/RunController.java:59-77`, `/home/user/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/backtest/api/request/RunCreateRequest.java:19-27`, `/home/user/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/backtest/api/response/RunCreatedResponse.java:3-4`.
4. AI job runner hiện đọc playbook rồi gọi `AgentTaskPort.startTask`; Stop hiện huỷ agent task chứ chưa huỷ workflow. Đây là phần cần chuyển theo Task 4/12, không phải hành vi đã có. Bằng chứng: `/home/user/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/aijob/application/AiJobRunner.java:52-85`, `/home/user/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/aijob/application/AiJobStopCommandService.java:43-65`.
5. Signal API/domain hiện chưa có `grade`, mapper FE cũng chưa map trường này; hai panel hiện không render grade. Task 13/16 cần thêm contract và UI. Bằng chứng: `/home/user/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/signal/api/response/SignalResponse.java:12-22`, `/home/user/dev-tool-web/src/app/features/trade-bot/models/signal/signal.model.ts:5-18`, `/home/user/dev-tool-web/src/app/features/trade-bot/models/signal/signal.mapper.ts:17-35`, `/home/user/dev-tool-web/src/app/features/trade-bot/pages/signals/panels/open-signals.component.ts:33-59`, `/home/user/dev-tool-web/src/app/features/trade-bot/pages/signals/panels/signal-history.component.ts:17-24`.
6. (Đã chốt khi review) `azp=ai-agent-mcrs` chỉ áp cho API khối và callback (spec 4.1). `ai-watch/tick` do job-service gọi, chỉ cần `TRADE_BOT_SERVICE`.
7. (Đã chốt khi review) `RunController` là API của người dùng, giữ phân quyền theo `DRAFT_WRITE`, không kiểm `azp`.
8. `trade-bot.i18n.spec.ts` chỉ kiểm các key nav và tính đối xứng vi/en hiện tại, chưa kiểm key mới cho signal grade. UT-52 cần thêm assertion đó theo yêu cầu test i18n; tên file được xác minh tại `/home/user/dev-tool-web/src/app/features/trade-bot/trade-bot.i18n.spec.ts:1-15`.
9. (Không phải lệch) `FLOW_STEP_PENDING` là tên hằng enum, `TRADE_BOT_FLOW_STEP_PENDING` là chuỗi mã trả về.
10. Repo web khai `playwright.real.config.ts` trỏ `e2e-real`, nhưng thư mục đó hiện chưa tồn tại; `.env.example` mới có user/password chung và URL Web, chưa khai URL backend hay client credentials để test sai azp. Các E2E trong file này cần hạ tầng/cấu hình bổ sung, không thể chạy từ trạng thái hiện tại. Bằng chứng: `/home/user/dev-tool-web/playwright.real.config.ts:9-20`, `/home/user/dev-tool-web/.env.example:1-5`; `/home/user/dev-tool-web/AGENTS.md:31-33` phân biệt E2E thật với `e2e/` mock.

### Chưa thể xác nhận

- Chưa xác nhận được live URL, role assignment, service-account token, agent/model account và dữ liệu nến của namespace E2E; vì vậy các expected E2E chưa được chạy thực tế.
