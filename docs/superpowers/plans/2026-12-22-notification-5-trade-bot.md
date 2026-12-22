# Plan 5/5: `trade-bot-mcrs` gửi sự kiện, web bỏ polling 5 giây và 10 giây

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Báo cáo run và trang Operations cập nhật bằng sự kiện; run, AI job, tín hiệu mới lên chuông.

**Architecture:** Port `ToolEventPublisher`, cài đặt Feign trong `integrations/toolmcrs`. Một watcher `@Scheduled` so trạng thái run và ops với lần trước (cùng kiểu `AiJobRealtimePublisher`), nên không phải móc vào từng chỗ ghi. Tín hiệu và AI job móc ở chỗ đang publish STOMP.

**Spec:** `docs/superpowers/specs/2026-12-22-notification-center-design.md` (mục 7, 8). **Cần plan 3.**

**Repo:** `trade-bot-mcrs`, `dev-tool-web`. Trước khi code: đọc đủ tài liệu ở `trade-bot-mcrs/CLAUDE.md` mục 0; hỏi người dùng tên nhánh (đề xuất `feature/20261222_notification`).

## Global Constraints

- Gửi trên executor riêng, hàng đợi 200, đầy thì bỏ và log; tối đa 3 lần. Không làm lỗi hay chậm nghiệp vụ.
- Watcher chạy mỗi 2 giây (`trade-bot.tool-events.poll-interval:2s`), nên mỗi run tối đa 1 sự kiện / 2 giây.
- `TRADE_BOT_TOOL_MCRS_BASE_URL` rỗng thì tắt.
- Java theo `be-code-structure-rules.md`: DTO là `record`, trạng thái là `enum`, `from`/`to` viết tay. File UTF-8 không BOM.

## Review Focus

1. Service khởi động lại: không báo lại mọi run và job cũ (Task 2).
2. Run bị huỷ: làm mới màn hình, không lên chuông (Task 2).
3. Quét ra nhiều tín hiệu một lúc: hàng đợi không chặn luồng quét (Task 1).
4. `tool-mcrs` chết lâu: bộ nhớ không phình (Task 1).
5. Độ trễ websocket sàn dao động liên tục: không sinh sự kiện mỗi 2 giây (Task 2).

## Sự kiện

| `type` | `resource` | `notify` |
|---|---|---|
| `tradebot.run.changed` | `backtest.run`, runId | không |
| `tradebot.run.finished` | `backtest.run`, runId | `success`/`error`, `notification.tradebot.run.finished|failed` |
| `tradebot.ops.changed` | `ops`, `overview` | không |
| `tradebot.ai-job.finished` | `ai.job`, jobId | `success`/`error`, `notification.tradebot.aiJob.finished|failed` |
| `tradebot.signal.new` | `signal`, signalId | `info`, `notification.tradebot.signal.new` |

`link` lấy đúng path ở `dev-tool-web` `features/trade-bot/trade-bot.constants.ts` (`TRADE_BOT_ROUTES`).

---

### Task 1: port và tích hợp

**Files (package `com.lamld.tradebotmcrs`):**
- Create: `common/event/{ToolEvent,ToolEventNotify,ToolEventSeverity,ToolEventPublisher}.java`
- Create: `integrations/toolmcrs/{ToolMcrsEventFeignClient,ToolMcrsClientConfiguration,ToolMcrsEventAdapter}.java`
- Modify: `src/main/resources/application.yml` (`service-client.clients.tool-mcrs.mode: SERVICE`, `trade-bot.tool-mcrs.base-url`), `cicd/k8s` config
- Test: `integrations/toolmcrs/ToolMcrsEventAdapterTest.java`

**Interfaces (Produces):**

```java
public record ToolEvent(String eventId, String type, Resource resource, ToolEventNotify notify) {
    public record Resource(String kind, String id) {}
}
public record ToolEventNotify(ToolEventSeverity severity, String titleKey, Map<String, String> params, String link) {}
public interface ToolEventPublisher { void publish(ToolEvent event); }
// Feign: @PostMapping("/v1/internal/events")
```

- [ ] **Step 1: Test fail:** adapter gửi đúng body; client ném lỗi → 3 lần rồi thôi, `publish` không ném; client treo → `publish` trả về ngay; hàng đợi đầy → bỏ, không ném; base-url rỗng → không gọi; `notify == null` không serialize field.
- [ ] **Step 2:** `./mvnw test -Dtest=ToolMcrsEventAdapterTest` → FAIL. **Step 3:** Cài đặt theo mẫu `integrations/aiagent`. **Step 4:** PASS. **Step 5:** commit.

### Task 2: watcher run và ops

**Files:**
- Create: `modules/operations/application/OpsEventWatcher.java`
- Test: `modules/operations/application/OpsEventWatcherTest.java`

**Interfaces (Consumes):** `OpsOverviewQueryService.get()`, `RunQueryService` (lấy trạng thái run vừa rời danh sách active), `ToolEventPublisher`.

Dấu vân tay ops gồm: (runId, status, phase, pct) của run active; id run lỗi gần đây; (instrumentId, monthsDone) của backfill; `sync.lastRunAt` và danh sách lỗi sync; số kết nối websocket và danh sách stale. **Không** gồm độ trễ, weight, số lần reconnect.

- [ ] **Step 1: Test fail** (mock query service): lần chạy đầu không phát gì; không đổi → không phát; `pct` đổi → `run.changed` + `ops.changed`; run rời active sang `DONE` → `run.finished` success một lần; sang `FAILED` → error; `CANCELLED` → chỉ `run.changed` + `ops.changed`; chỉ độ trễ đổi → không phát; query ném lỗi → không ném ra ngoài, giữ snapshot cũ.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt `@Scheduled(fixedDelayString = "${trade-bot.tool-events.poll-interval:2s}")`. **Step 4:** PASS. **Step 5:** commit.

### Task 3: AI job và tín hiệu

**Files:**
- Modify: `modules/aijob/application/AiJobRealtimePublisher.java` (nhánh terminal đang publish `summary(job)`, và `publishFirstSeen` khi job tạo trong tiến trình này đã terminal)
- Modify: `modules/signal/application/SignalScanCommandService.java` (`publishNewSignals`)
- Test: test hiện có của hai class

- [ ] **Step 1: Test fail:** job chuyển active → `SUCCEEDED` phát một `ai-job.finished`; job cũ đã xong lúc khởi động không phát; mỗi `NEW_SIGNAL` phát một `signal.new`; trạng thái khác không phát.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt. **Step 4:** `./mvnw test` → PASS. **Step 5:** commit.

### Task 4: web bỏ polling

**Files (`dev-tool-web`):**
- Modify: `features/trade-bot/stores/{run-report.store.ts,operations.store.ts}` + spec; hai page tương ứng (nút làm mới khi socket không `connected`)

**Interfaces (Consumes):** `ResourceRefreshService.watch('backtest.run', () => runId)`, `watch('ops')`.

**Chuyển từ plan 3:** trong `ai-jobs.store.ts`, khi `NOTIFICATION_SOCKET.status() === 'connected'` thì không toast lúc AI job xong (chuông đã toast); `finished$` vẫn phát. Có spec cho cả hai trạng thái. Làm cùng đợt trade-bot bắt đầu gửi `tradebot.ai-job.finished`.

- [ ] **Step 1: Spec fail:** `RUN_POLL_INTERVAL_MS`, `OPS_REFRESH_MS` không còn; đồng hồ giả 60 giây không có lời gọi nào ngoài lần đầu; một lô sự kiện → một lần `getRun`/`getOverview`; lô `[]` cũng tải lại; run không active thì sự kiện không tải lại; `load` run khác thì bỏ theo dõi run cũ; phản hồi cũ đến sau không ghi đè run mới; `stop()` bỏ theo dõi.
- [ ] **Step 2:** FAIL. **Step 3:** Cài đặt; giữ `seq` chống phản hồi cũ.
- [ ] **Step 4:** `npm run test && npm run lint && npm run typecheck` → PASS. **Step 5:** commit.
- [ ] **Step 6 (cần người dùng):** deploy service trước, web sau.

## Đối chiếu checklist review (mục 12 `be-code-structure-rules.md`)

- [ ] `domain` không import Spring/Mongo/HTTP; thư viện ngoài chỉ trong `integrations/`; module gọi qua port.
- [ ] DTO `record`, trạng thái `enum`, không copy bằng reflection, không `extends BaseService`, không lớp `…Storage`.
- [ ] Unit test cho watcher, adapter, điểm phát; `mvn test` 100% pass.
- [ ] Gọi service khác bằng service account; không thêm endpoint mới ở `trade-bot-mcrs`.
