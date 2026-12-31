# Thiết kế: đưa các việc AI của trade-bot sang flow trên ai-agent-mcrs

- Ngày: 2026-12-31
- Trạng thái: **đã duyệt 2026-12-31**
- Repo bị sửa: `ai-agent-mcrs`, `trade-bot-mcrs`, `dev-tool-web` (nhỏ)
- Thay một phần [ADR-001](tradebot/decisions/ADR-001-ai-agent-integration.md): agent không còn tự gọi API trade-bot cho các việc bấm nút.

## 1. Mục đích

Quy trình và lời dặn AI của trade-bot đang nằm trong code. Sau thay đổi này:

- `ai-agent-mcrs` giữ quy trình (flow Flowable) và lời dặn (prompt), sửa được trên web.
- `trade-bot-mcrs` chỉ mở API cho từng khối: đưa dữ liệu, kiểm tra và lưu kết quả, chạy backtest.

Cách làm giống `novel-translate-service`.

**Hiện trạng (đọc ngày 2026-12-31):** `ai_jobs` chỉ có 19 job `CHAT_SESSION`, đều `TIMED_OUT`. Năm loại job bấm nút chưa chạy lượt nào, nên không có hành vi đang dùng phải giữ.

## 2. Phạm vi

**Trong phạm vi:** 7 flow.

| Flow (`workflowKey`) | Kích hoạt | Job type |
|---|---|---|
| `tradebot.review` | nút AI review | `REVIEW_RUN` |
| `tradebot.compare` | nút AI so sánh | `COMPARE_RUNS` |
| `tradebot.reply` | nút gửi cho AI | `REPLY_THREADS` |
| `tradebot.draft` | nút AI soạn từ mô tả | `DRAFT_RULE` |
| `tradebot.explore` | nút tạo phiên từ ý tưởng | `EXPLORE_IDEA` |
| `tradebot.signal-grade` | có tín hiệu mới | (không tạo job) |
| `tradebot.setup-watch` | job định kỳ mỗi ngày | (không tạo job) |

**Ngoài phạm vi:** `CHAT_SESSION` và MCP `/mcp` giữ nguyên; đặt lệnh thật; thêm loại bước mới vào engine; màn hình tạo flow mới trên web.

**Không được xảy ra:**
- AI duyệt, tắt hoặc sửa một setup đã duyệt. AI chỉ tạo bản nháp.
- Thông báo tín hiệu bị chậm hoặc mất vì phải chờ AI.
- Muốn đổi lời dặn AI mà phải deploy.

## 3. Các cách đã cân nhắc

| Cách | Được | Mất | Chọn |
|---|---|---|---|
| Flow chỉ bọc ngoài, mỗi bước là agent tự gọi công cụ MCP như hiện nay | Sửa ít | Quy tắc vẫn nằm trong đầu agent, khó kiểm, phải giữ guard theo job cho mọi bước | Không |
| Khối xử lý như translate: trade-bot đưa dữ liệu, AI trả JSON, trade-bot kiểm và lưu | Mỗi bước kiểm được, sửa flow không cần code, dùng lại engine đang chạy | Phải viết khối cho từng việc; AI không tự đi lấy thêm dữ liệu | **Có** (chủ dự án chốt) |
| Giữ điều phối trong trade-bot, chỉ dọn code | Không đụng ai-agent | Đúng thứ muốn bỏ | Không |

## 4. Kiến trúc

```
web ──POST /v1/ai-jobs──► trade-bot ──POST /v1/internal/workflow-runs──► ai-agent (flow)
                             ▲                                              │
                             ├──── blocks / prepare / result ◄──────────────┤
                             ├──── waiting / end ◄──────────────────────────┤
                             └────                        AI task ──► ai-agent-sdk-service
```

`POST /v1/ai-jobs` và bản ghi `ai_jobs` giữ nguyên, nên màn hình trade-bot trên web không phải đổi cách gọi. Chỉ phần giao việc đổi: thay vì tạo một agent task, trade-bot mở một lượt flow với `runId = jobId`, `businessKey = targetKey`.

### 4.1 API khối của trade-bot

Cùng hợp đồng với translate (`BlockProvider` trong ai-agent):

| Endpoint | Việc |
|---|---|
| `GET /v1/internal/workflow-blocks` | Danh sách khối |
| `POST /v1/internal/workflow-runs/{runId}/blocks/{blockKey}/prepare` | Trả `RUN` (dữ liệu + schema cho AI), `SKIP` (khối không cần AI đã làm xong) hoặc `STOP` |
| `POST /v1/internal/workflow-runs/{runId}/jobs/{jobId}/result` | Kiểm và lưu kết quả AI, trả outcome |
| `POST /v1/internal/workflow-runs/{runId}/waiting` | Lượt đang chờ model |
| `POST /v1/internal/workflow-runs/{runId}/end` | Lượt kết thúc |

- Quyền: `TRADE_BOT_SERVICE` **và** `azp = ai-agent-mcrs`.
- Mỗi lượt lưu một bản ghi `ai_flow_runs` (`runId`, `workflowKey`, và `jobId`, `signalId` hoặc `setupCode`) để `prepare` biết đang làm cho việc gì. Lượt không có job dùng `runId` dạng `grade-<signalId>`, `watch-<setupCode>-<yyyymmdd>`.
- Mỗi bước lưu một bản ghi `ai_flow_steps`, khoá duy nhất `runId:nodeId:round:attempt`. Gọi lại `prepare` trả đúng câu trả lời cũ; gọi lại `result` trả đúng outcome cũ; không ghi trùng.
- Lượt đã dừng: `prepare` trả `STOP`, `result` trả `unusable` và không ghi gì.
- Lỗi kiểm tra kết quả AI (sai schema, bằng chứng không tồn tại, rule không hợp lệ) được lưu vào bước và đưa vào dữ liệu của lần thử sau.

### 4.2 Khối

| Khối | AI | Outcome | `prepare` đưa | `result` làm |
|---|---|---|---|---|
| `review` | có | done | số liệu run, lệnh thua, ghi chú setup | kiểm bằng chứng, lưu review |
| `compare` | có | done | số liệu hai run | lưu nhận xét |
| `reply` | có | done | tối đa 20 luồng đang chờ và ghi chú | trả lời từng luồng, đề xuất ghi chú |
| `draft` | có | done | ý tưởng hoặc mô tả, catalog rule, lỗi và kết quả vòng trước | tạo rule và setup **nháp** (kích hoạt phiên bản rule mới nếu setup cần tham chiếu) |
| `check` | không | pass, fail | (tự validate; có setup thì đếm thử tín hiệu, 0 tín hiệu là `fail`) | — |
| `backtest` | không | pass, fail, exhausted | (tự chạy walk-forward cho bản nháp mới nhất; `pass` khi `verdict.pass`) | — |
| `explore-report` | có | done | các vòng đã thử và kết quả | lưu tóm tắt; `passCount`, `bestRunId` do code tính |
| `signal-grade` | có | done | tín hiệu, nến quanh đó, số liệu setup | gắn `grade` (`STRONG`/`NORMAL`/`WEAK`) và nhận xét vào tín hiệu |
| `setup-watch` | có | done | số liệu thực tế so với backtest, các lệnh gần đây | mở một luồng thảo luận trên run ổn định của setup |

Kết quả AI không dùng được thì khối trả `unusable`; flow thử lại theo số lần cài trên bước, hết lượt thì lượt chạy `FAILED`.

### 4.3 Flow

```
review / compare / reply / signal-grade / setup-watch:   bắt đầu → [1 khối AI] → xong

draft:    draft → check ─pass→ xong
            ▲       └fail→ còn lượt (3)? ─có─┐   hết → dừng
            └────────────────────────────────┘

explore:  draft → check ─pass→ backtest ─pass / exhausted→ explore-report → xong
            ▲       │              │
            │       └fail (3 lượt) └fail (10 lượt)
            └───────┴──────────────┘        hết lượt → explore-report
```

Mọi khối AI có nhánh "chờ model" như flow dịch: hết tài khoản thì lượt đỗ lại và tự chạy tiếp.

### 4.4 Bước chạy lâu (backtest)

Walk-forward mất trung bình khoảng 2 phút, lâu nhất đã đo 8 phút, không trả được trong một lời gọi. Engine chưa có bước "chờ dịch vụ". Cách làm, không sửa engine:

1. `prepare` lần đầu tạo run backtest và chờ tối đa 20 giây (mục 4.7). Chưa xong thì trả HTTP 503 `TRADE_BOT_FLOW_STEP_PENDING`.
2. Engine tự gọi lại mỗi phút (`R30/PT1M`, có sẵn).
3. Run xong thì trả `SKIP` kèm outcome.
4. Quá 25 phút: trade-bot huỷ run và trả `fail`, để engine không bao giờ cạn 30 lần thử.

Đổi lại: log có các dòng lỗi thử lại, và mỗi bước backtest trễ thêm tối đa 1 phút.

### 4.5 Vòng đời job

| Flow báo | Job |
|---|---|
| `end` = `DONE` | `SUCCEEDED`, kèm kết quả và link |
| `end` = `FAILED` | `FAILED`, kèm lý do |
| `end` = `STOPPED`, lý do `USER_CANCELLED` | `STOPPED` |
| `end` = `STOPPED`, lý do khác (`ROUNDS_EXCEEDED`, `FLOW_STOP`, …) | `FAILED`, mã là lý do đó |
| `waiting` | vẫn `RUNNING`; hạn job lùi tới `until` + thời hạn |

- Nút Dừng gọi `POST /v1/internal/workflow-runs/{runId}/cancel` và huỷ các backtest đang chờ của job.
- Không mở được lượt flow (ai-agent tắt, flow chưa phát hành): job `FAILED` với mã `AGENT_UNAVAILABLE` hoặc `AGENT_REJECTED` như hiện nay.
- Thời hạn mặc định: explore 6 giờ, các loại khác 1 giờ.

### 4.6 Hai flow mới

**Chấm tín hiệu.** Sau khi tín hiệu được lưu và thông báo đã gửi, trade-bot mở lượt `tradebot.signal-grade`. Lỗi ở bước này chỉ ghi log. Cờ `TRADE_BOT_AI_SIGNAL_GRADE_ENABLED`, mặc định tắt. Web hiện `grade` và nhận xét ở màn hình tín hiệu.

**Theo dõi setup đã duyệt.** job-service gọi `POST /v1/internal/ai-watch/tick` mỗi ngày. Trade-bot mở flow cho setup `APPROVED` thoả cả: ít nhất 10 tín hiệu đã đóng, `deltaExpectancyR` ≤ -0,2, chưa bị phân tích trong 7 ngày. Kết quả là một luồng thảo luận trong hộp thảo luận sẵn có. Cờ `TRADE_BOT_AI_SETUP_WATCH_ENABLED`, mặc định tắt.

### 4.7 Backtest đồng bộ và bất đồng bộ

`POST /v1/experiments/{experimentId}/runs` và công cụ MCP `tradebot_create_run` nhận thêm `execution`:

| `execution` | Trả về |
|---|---|
| `ASYNC` (mặc định) | trả 200 ngay với `runId`, run xử lý tiếp; xem kết quả bằng `GET /v1/runs/{id}` |
| `SYNC` | chờ tới khi run xong (`DONE`, `FAILED`, `CANCELLED`) rồi mới trả: 200, `runId`, `status`, `run` (giống `GET /v1/runs/{id}`) |

- `SYNC` không bao giờ trả 200 khi chưa có kết quả. Chặn trên là `TRADE_BOT_BACKTEST_SYNC_MAX_WAIT` (mặc định 65 phút, dài hơn thời hạn một run là 60 phút); quá mức đó thì trả lỗi 504 `TRADE_BOT_RUN_WAIT_TIMEOUT` kèm `runId`, run không bị huỷ.
- Mã trả về của tạo run (đơn và theo lô) đổi từ 202 sang 200.

- Chạy theo lô (`/runs/batch`) chỉ có `ASYNC`; gửi `SYNC` bị từ chối.
- Ingress của trade-bot đang cắt lời gọi sau 60 giây, nên nâng `proxy-read-timeout` lên 3930 giây (áp dụng cho mọi đường của trade-bot). Phía gọi cũng phải đặt thời hạn chờ đủ dài.
- Khối `backtest` của flow dùng chung cách chờ này nhưng chỉ chờ 20 giây mỗi lần (mục 4.4), để không giữ luồng của engine đang chạy dịch truyện.

## 5. Thay đổi theo service

**`ai-agent-mcrs`**
- Thêm provider `trade-bot-mcrs` (`base-url`, `agent-code: trade-bot-flow-agent`, `working-directory: trade-bot`).
- `FlowSeeder` nhận service theo từng seed (hiện cố định là translate); thêm 7 file BPMN và seed prompt `tradebot.*`.
- Khối không dùng AI ghi "xong" trên dòng thời gian, không ghi "bỏ qua".
- Danh sách biến của prompt phải hỏi mọi provider. Hiện chỉ hỏi translate, nên sửa prompt `tradebot.*` trên web sẽ bị từ chối.

**`trade-bot-mcrs`**
- Module mới `modules/aiflow`: API khối, `ai_flow_steps`, client mở và huỷ lượt.
- `modules/aijob`: giao việc qua flow; bỏ `AiJobRunner` cũ, `PromptBuilder` và 5 playbook khi flow tương ứng đã chạy. Giữ phần dùng cho `CHAT_SESSION`.
- `modules/signal`: trường `grade`; gọi flow sau khi thông báo.

**`dev-tool-web`:** hiện `grade` ở màn hình tín hiệu. Trình sửa flow đã đọc `service` theo từng flow.

**Hạ tầng (làm lúc deploy, hỏi trước từng việc):** khai agent `trade-bot-flow-agent` (không MCP) trong `ai-agent-sdk-service`; thêm job `ai-watch` ở job-service; kiểm role: client `trade-bot-mcrs` có `AI_AGENT_SERVICE`, service account `ai-agent-mcrs` có `TRADE_BOT_SERVICE`.

## 6. Đợt giao

Mỗi đợt deploy được riêng. Deploy `trade-bot-mcrs` trước `ai-agent-mcrs`, vì phát hành flow cần danh sách khối.

0. Backtest `SYNC`/`ASYNC` (mục 4.7), chỉ sửa `trade-bot-mcrs`.
1. **Nối thông:** API khối, mở/dừng/chờ/kết thúc lượt, `tradebot.review`.
2. `tradebot.compare`, `tradebot.reply`.
3. `tradebot.draft`, `tradebot.explore` (khối `check`, `backtest`). Bỏ đường giao việc cũ.
4. `tradebot.signal-grade`, `tradebot.setup-watch`.

## 7. Tiêu chí nghiệm thu

- **AC-01** API khối trả đủ khối; mỗi endpoint: 401 thiếu token, 403 sai role hoặc sai `azp`, 2xx khi đúng.
- **AC-02** Gọi lại `prepare` hoặc `result` cùng một bước không tạo thêm dữ liệu.
- **AC-03** Tạo job `REVIEW_RUN` mở lượt flow có `runId = jobId`; flow xong thì job `SUCCEEDED` và review được lưu, có link.
- **AC-04** Review có bằng chứng không tồn tại: thử lại kèm lỗi; hết lượt thì job `FAILED`, không lưu review.
- **AC-05** `COMPARE_RUNS` lưu nhận xét với `winner` thuộc `A`, `B`, `NONE`.
- **AC-06** `REPLY_THREADS` trả lời từng luồng đang chờ; luồng không trả lời được được liệt kê kèm lý do.
- **AC-07** `DRAFT_RULE` tạo bản nháp hợp lệ; validate lỗi thì sửa tối đa 3 lượt; không có setup nào đổi sang trạng thái khác `DRAFT`.
- **AC-08** `EXPLORE_IDEA`: chưa đạt thì sửa và thử lại; đạt, hết ngân sách hoặc hết lượt đều kết thúc bằng tóm tắt, `passCount` và `bestRunId` đúng.
- **AC-09** Backtest dài hơn một lời gọi vẫn hoàn tất; quá 25 phút thì run bị huỷ và bước trả `fail`.
- **AC-10** Bấm Dừng: lượt flow huỷ, backtest đang chờ huỷ, kết quả về muộn không ghi gì.
- **AC-11** Hết tài khoản model: job không bị tính quá giờ và chạy tiếp khi có tài khoản.
- **AC-12** Tín hiệu mới: thông báo gửi như cũ kể cả khi ai-agent tắt; cờ bật thì tín hiệu có `grade` sau đó; cờ tắt thì không mở lượt.
- **AC-13** Setup đã duyệt chạy kém: đúng một luồng thảo luận trong 7 ngày; trạng thái setup không đổi.
- **AC-14** Sửa prompt trên web có hiệu lực ở lần gọi kế tiếp, không deploy.
- **AC-15** Khối `check` và `backtest` hiện "xong" trên dòng thời gian.
- **AC-16** `CHAT_SESSION` qua MCP chạy như trước.
- **AC-17** `SYNC` chỉ trả 200 khi run đã xong, kèm kết quả; `ASYNC` hoặc không gửi `execution` trả 200 ngay với `runId` và run xử lý tiếp.

## 8. Những chỗ mình tự quyết (bạn xem và sửa)

| Quyết định | Lý do |
|---|---|
| Mỗi vòng explore chạy một walk-forward. Số vòng đặt trên flow (`maxRounds`, mặc định 10, sửa trên web); trade-bot không ghi cứng. Ngân sách người dùng nhập vẫn là trần: hết thì `exhausted` | Chủ dự án chốt số vòng nằm ở cấu hình flow. Engine cho tối đa 10 |
| Chờ backtest bằng 503 và thử lại, không thêm loại bước vào engine | Không sửa engine đang chạy translate |
| Ngưỡng theo dõi: 10 tín hiệu, -0,2R, 7 ngày | Chưa có dữ liệu thực tế để chỉnh |
| Chấm tín hiệu không chặn thông báo | Tín hiệu H1 cần tới sớm |
| Dùng lại vai model sẵn có (`review`, `cheap`); đổi model từng bước trên web | Chưa cần vai riêng |
| Dùng lại role `TRADE_BOT_SERVICE` kèm kiểm `azp` | Không phải thêm role Keycloak |

## 9. Rủi ro, và kết quả kiểm khi viết plan

- Quota AI dùng chung với dịch truyện (đang chạy 20 chương một lúc), nên flow trade-bot có thể phải chờ.
- Cạn `R30`: engine đóng lượt với lý do `PROVIDER_UNREACHABLE` (đọc `RunSweeper`).
- Hai nút đếm lượt cùng quay về `draft`: validator chấp nhận, vì cạnh `retry` không tính là vòng lặp vô hạn (đọc `FlowLoopValidator`).
- `ThreadCommandService.create` chỉ cho người mở luồng: `setup-watch` cần một đường riêng cho AI.
- Danh sách flow trên web không lọc theo service.
- **Codex:** theo `codex-orchestrator`, test và code do Codex CLI trên máy của bạn viết. Chưa có máy nào nối vào phiên này.
