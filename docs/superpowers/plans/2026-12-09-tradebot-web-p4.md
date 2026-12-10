# Trade Bot Web — Đợt 1 (P4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Làm các màn đợt 1 của Trade Bot đúng mockup đã duyệt: Danh sách setup, Chi tiết setup, Báo cáo lần chạy (review AI, thảo luận, lệnh, ngăn chart lệnh), Hộp thảo luận, Nhật ký AI job, cùng các nút AI và bản mobile.

**Architecture:**
- Feature `src/app/features/trade-bot/` (đã có khung từ plan F), chia theo rule FE mục 2.2:
  - `api/` gọi HTTP bằng `toHttpParams` + `unwrapData`;
  - `models/` gồm DTO, model, mapper thuần;
  - `stores/` giữ state bằng Signals, cung cấp ở page;
  - `components/<nhóm>/` dùng ở ≥ 2 màn;
  - `pages/<màn>/` có `panels/`, `tabs/`, `cells/` và `*.vm.ts`.
- AI job đi qua một `AiJobsStore` gốc, cập nhật bằng `TRADE_BOT_REALTIME` (plan F7). Khi `fallback()` thì polling.
- Chạy được không cần backend: `TradeBotMockInterceptor` + `testing/mock-db.ts` trả đúng hợp đồng API, số liệu lấy từ mockup.

**Tech Stack:** Angular 21 (NgModule, Signals, OnPush), shared `app-*` (gồm `app-table`, `app-chip`, `app-price-chart`, `app-line-chart`, `app-split-layout` của plan F), CodeMirror 6 (`@codemirror/lang-json`, đã có), vitest, Storybook, Playwright.

**Spec:**
- Thiết kế giao diện: `docs/superpowers/specs/2026-12-09-tradebot-web-ui-redesign-design.md` (mục 5 "Đợt 1", mục 6 API bổ sung).
- Spec chức năng: `docs/superpowers/specs/tradebot/dev-tool-web/README.md`: REQ-010–013, REQ-015, REQ-020–024, REQ-030, REQ-040, REQ-050 (phần lõi), REQ-060–064, SEC-001–003, PERF-001, PERF-003, PERF-005, NFR-002.
- Hợp đồng API: `docs/superpowers/specs/tradebot/trade-bot-mcrs/{setup,discussion,chart,aijob}.md`.
- Mockup (canvas https://claude.ai/artifact/4W49eqbyGVvrPgDePrDwBJ, trang "Đợt 1"; bản xuất ở `docs/superpowers/specs/tradebot/dev-tool-web/mockups/v2/png/`):
  - `W1Setups`, `W1SetupDetail`, `W1RunReport`, `W1Trades`, `W1Discussions`, `W1AiJob`, `W1States`;
  - `M1Setups`, `M1RunReport`, `M1Discussions`, `M1Thread`.
  - Mỗi bảng vẽ có `-light.png` và `-dark.png`.

**Phụ thuộc:** plan F xong. Backend P2/P3 và các API ở mục 6 của design; chưa có thì dùng mock.

## Global Constraints

- Mọi ràng buộc ở mục Global Constraints của plan F áp dụng nguyên.
- Selector feature `tb-`. i18n tiền tố `tradeBot.*` trong `core/i18n/features/trade-bot.i18n.json`, đủ `vi` và `en`. Không hiện enum thô.
- URL: `environment.apiUrl.tradeBotUrl` (đọc, AI, thảo luận), `environment.apiUrl.tradeBotAdminUrl` (`/v1/admin/**`), realtime `environment.ws.tradeBotWs` qua `TRADE_BOT_REALTIME`.
- Envelope core 1.0.0: thành công `{traceId, path, status, data}`; trang `data: {data: [...], metadata: {totalPages, totalElements, size, currentPage}}`, `currentPage` từ 0; lỗi `{errorCode, errorMessage}`. Hiện `errorMessage` của backend.
- Không gửi `createdBy`, `approvedBy` hay tác giả tin nhắn (SEC-001).
- Quyền chỉ dùng `TRADE_BOT_READ`, `TRADE_BOT_RUNTIME_OPERATE`, `TRADE_BOT_CONFIG_WRITE` của `permission.service.ts`; không sửa `APP_ROLE_PERMISSIONS` (SEC-002). Hành động thiếu quyền thì **ẩn**, chip AI vẫn hiện cho VIEWER.
- Nội dung AI viết render bằng `tb-md-text` (Task 3). Không `innerHTML`; link chỉ trỏ `/trade-bot/...` (SEC-003).
- Phân trang phía server cho mọi bảng (PERF-001). Báo cáo lần chạy chỉ tải header và tab Review AI trước; tab khác tải khi mở (PERF-005).
- Bố cục hai cột từ 1280px; dưới đó khung Thảo luận vào `app-drawer`. Ngăn chi tiết lệnh `size="wide"` trên desktop, toàn màn hình trên mobile.
- Mỗi màn có E2E ở 375px và 1440px, cả hai theme (Task 12).

## Review Focus

1. **Bấm nhanh hai lần "AI review" hoặc mở hai tab trình duyệt.** Gặp `409 AI_JOB_ALREADY_RUNNING`: hiện chip của job đang có (lấy `data.jobId`), không toast lỗi, không tạo job thứ hai. Test ở Task 2.
2. **Bằng chứng có `params` lạ** (type không biết, thiếu `bucket`, `tradeNo` không tồn tại). Chip vẫn hiện nhưng vô hiệu, kèm lý do; không điều hướng, không lỗi console. Test ở Task 3.
3. **Run chuyển `RUNNING` → `FAILED` khi đang xem, hoặc tab trình duyệt bị ẩn.** Polling dừng khi kết thúc và tạm dừng khi tab ẩn; tab nội dung vẫn khoá; hiện `app-error-state` có `errorMessage`. Test ở Task 6.
4. **Markdown của AI chứa HTML, `javascript:` hoặc link ngoài.** Hiện như chữ thường; link ngoài `/trade-bot/` không bấm được. Test ở Task 3.
5. **Phím J/K/C khi đang gõ trong ô comment.** Không được chuyển ý hay mở comment khi focus ở `textarea`/`input`; Esc trong ô comment chỉ bỏ focus ô, không xoá nháp. Test ở Task 7.

---

## File Structure

```
features/trade-bot/
├─ api/        setups-api, runs-api, reviews-api, threads-api, notes-api, trade-charts-api, ai-jobs-api (.service.ts + spec)
├─ models/
│   ├─ setup/  setup.dto.ts, setup.model.ts, setup.mapper.ts, setup-status.ts
│   ├─ run/    run.dto.ts, run.model.ts, run.mapper.ts, run-status.ts, check.ts, trade.*.ts, loss-analysis.*.ts
│   ├─ review/ review.dto.ts, review.model.ts, review.mapper.ts, evidence.ts, review-change.ts
│   ├─ thread/ thread.dto.ts, thread.model.ts, thread.mapper.ts, thread-status.ts, anchor.ts, note.*.ts
│   └─ ai-job/ ai-job.dto.ts, ai-job.model.ts, ai-job.mapper.ts, ai-job-status.ts, ai-job-target.ts
├─ stores/     ai-jobs.store.ts (root), setups.store.ts, setup-detail.store.ts, run-report.store.ts,
│              threads.store.ts, trades.store.ts, discussions.store.ts, ai-job-log.store.ts
├─ utils/      evidence-navigation.ts, markdown-lite.ts, review-keyboard.ts, comment-draft.ts
├─ components/
│   ├─ ai-job/   ai-job-button, ai-job-status-chip, ai-job-popover
│   ├─ verdict/  verdict-badge, check-chip-row, metric-strip, metric-delta
│   ├─ review/   evidence-chip, md-text, review-change-tag
│   ├─ thread/   thread-status-badge, thread-card, thread-composer, ai-assessment, resolve-thread-dialog
│   ├─ trade/    trade-detail-drawer, trade-chart (bọc app-price-chart cho lệnh)
│   └─ setup/    setup-status-badge
├─ pages/
│   ├─ setups-list/      (+ panels/setups-kpis, cells/{setup-code,latest-run,delta,live30,awaiting})
│   ├─ setup-detail/     (+ panels/{version-timeline,live-params,approved-run,live-vs-backtest,latest-note,recent-runs},
│   │                       tabs/{overview,runs,config,notes}, dialogs/{approve-setup,disable-setup}, json-config-editor)
│   ├─ run-report/       (+ panels/{run-header,run-compact-header,thread-panel},
│   │                       tabs/{review,metrics,instruments,trades,loss-analysis})
│   ├─ discussions/      (+ panels/{awaiting-banner,thread-group}, mobile/thread-fullscreen)
│   ├─ ai-jobs-list/
│   └─ ai-job-detail/    (+ panels/{job-header,call-log,job-result})
└─ testing/    mock-db.ts (+ handlers đợt 1), fixtures.ts
e2e/trade-bot-p4.spec.ts, e2e/fixtures/trade-bot.fixture.ts
```

---

### Task 1: Model, API service và mock đợt 1

**Package:** `features/trade-bot/{api,models,testing}`

**Files:**
- Create: các file `api/*` và `models/*` ở File Structure; `testing/fixtures.ts`
- Modify: `testing/mock-db.ts` (thêm handler đợt 1)
- Test: `api/*.spec.ts` (`HttpTestingController`), `models/**/*.mapper.spec.ts`, `testing/mock-db.spec.ts`

**Interfaces:**
- Produces (path tính từ `tradeBotUrl` hoặc `tradeBotAdminUrl`; mọi hàm trả `Observable`):
  - `SetupsApiService`:
    - `searchSetups(c: SetupSearchCriteria): Observable<Page<SetupRow, SetupCounts>>` → `GET /setups/summary` (API-001);
    - `getSetup(code)`, `listVersions(code): Observable<SetupVersion[]>` → `GET /setups/{code}/versions`;
    - `getVersion(code, v)`, `getLiveVsBacktest(code)`;
    - `validateSetup(spec)`, `createSetup(spec)`;
    - `approveVersion(code, v, {runId, reason})` (admin), `disableSetup(code, {reason})` (admin).
  - `RunsApiService`:
    - `getRun(runId)`, `searchRuns(c: RunSearchCriteria)` → `GET /runs`;
    - `searchTrades(runId, c: TradeSearchCriteria)` → `GET /runs/{id}/trades`, `size` tối đa 500;
    - `getTrade(runId, instrumentId, tradeNo)` (kèm `groups`);
    - `getLossAnalysis(runId, dims)`, `getMetrics(runId)`, `getInstrumentStats(runId, page)`;
    - `createReport(runId)` → `{reportId}`.
  - `ReviewsApiService`: `listReviews(runId): Observable<Review[]>` (mới nhất trước).
  - `ThreadsApiService`:
    - `searchThreads(c: ThreadSearchCriteria)` (kèm `counts` theo trạng thái), `getThread(id)`;
    - `createThread({runId, anchor, body})`, `replyThread(id, body)`;
    - `resolveThread(id, conclusion)`, `reopenThread(id)`.
  - `NotesApiService`: `listNotes(code)`, `updateNote(code, id, conclusion)`, `deleteNote(code, id)`.
  - `TradeChartsApiService`: `getCandles({instrumentId, tf, from, to})`, `getTradeOverlays(runId, instrumentId, tradeNo)` (API-010).
  - `AiJobsApiService`: `createJob({type, target, note?})`, `searchJobs(c)`, `getJob(id)`, `stopJob(id)`, `listCalls(id, page)` (API-013–016).
  - `Page<T, C = never> { items: readonly T[]; page: number; size: number; totalElements: number; totalPages: number; counts: C | null }`. Hàm `toPage(dto, mapItem)` đặt ở `core/http/base-response.model.ts` cạnh `normalizeBasePageResponse`.
  - Union (`as const` + type) và bảng nhãn `Record<Union, {labelKey, variant}>`:
    - `SetupStatus` (`DRAFT`, `APPROVED`, `DISABLED`);
    - `RunMode` (`QUICK`, `WALK_FORWARD`), `RunStatus` (`QUEUED`, `RUNNING`, `DONE`, `FAILED`, `CANCELLED`);
    - `ThreadStatus` (`AWAITING_AI`, `AI_REPLIED`, `RESOLVED`);
    - `AnchorType` (`RUN`, `REVIEW_ITEM`, `LOSS_GROUP`, `TRADE`, `WINDOW`, `INSTRUMENT`);
    - `EvidenceType` (6 loại REQ-022);
    - `ReviewChange` (`NEW`, `EDITED`, `UNCHANGED`);
    - `AiAssessment` (`SUPPORTED`, `PARTIAL`, `NOT_SUPPORTED`);
    - `AiJobType` (5 loại), `AiJobStatus` (6 trạng thái).
  - Model chính, có thêm các trường mới của design mục 6:
    - `SetupRow.latestRun.deltaVsPrevious: {cagrPct, maxDrawdownPct} | null`;
    - `SetupCounts {approved, total, latestPass, live30Signals, live30R, awaitingAiThreads}`;
    - `SetupVersion {version, status, changeSummary, createdAt, bestRun: {runId, cagrPct} | null, liveParams: Readonly<Record<string, number | string>> | null}`;
    - `Review {id, version, createdAt, summary, sections: Record<ReviewSectionKey, ReviewItem[]>, triggeredByThreadIds: string[]}`, `ReviewItem {id, text, evidence, change: ReviewChange, previousText: string | null}`;
    - `Thread {…, aiConclusion: {assessment, summary} | null}`;
    - `TradeDetail {…, groups: {dimension, bucket, label, count}[]}`.
  - Trường thiếu trong DTO giữ `null`, không đổi thành `0` hoặc `''`.
  - `mock-db.ts`: handler cho mọi endpoint trên, số liệu lấy đúng mockup đợt 1 (setup `SELL_RES_REJECT` v6, run `run_8f2`, 312 lệnh, 6 check, 4 mục review, 4 luồng…).
    - AI job mock tự chuyển `QUEUED` → `RUNNING` (1 s) → `SUCCEEDED` (4 s).
    - Tạo job lần hai cùng target khi job cũ còn chạy → 409 `AI_JOB_ALREADY_RUNNING` kèm `data.jobId`.

- [ ] **Step 1: Test API** (mỗi service ít nhất một test URL + method + query + bóc envelope; lỗi đi lên nguyên vẹn):
  - `searchTrades('run_1', {exitReason: 'SL', year: 2024, page: 0, size: 600})` → `GET {tradeBotUrl}/runs/run_1/trades?exitReason=SL&year=2024&page=0&size=500`;
  - `approveVersion('S', 6, {runId: 'r', reason: 'x'})` → `POST {tradeBotAdminUrl}/setups/S/versions/6/approve`, body không có `approvedBy`;
  - lỗi 400 `TRADE_BOT_RULE_VALIDATION_FAILED` → `ApiEnvelopeError` có `data.errors[0].field`.
- [ ] **Step 2: Test mapper:**
  - `toSetupRow` với `latestRun.deltaVsPrevious` thiếu → `null`;
  - `toReview` với item thiếu `change` → `'UNCHANGED'` (backend cũ chưa có trường); `previousText` thiếu → `null`;
  - `toThread` thiếu `aiConclusion` → `null`.
- [ ] **Step 3: Test mock** (`vi.useFakeTimers()`): job `QUEUED` → `RUNNING` sau 1 s → `SUCCEEDED` sau 4 s; tạo trùng → 409 có `data.jobId`.
- [ ] **Step 4:** FAIL → cài đặt → `npm run test` PASS.
- [ ] **Step 5: Commit** — `git commit -m "feat(trade-bot): wave-1 api services, models, mappers and contract mocks"`

### Task 2: `AiJobsStore` và component AI job (REQ-060, REQ-063)

**Package:** `features/trade-bot/stores`, `features/trade-bot/components/ai-job`

**Files:**
- Create: `stores/ai-jobs.store.ts` (+ spec), `models/ai-job/ai-job-target.ts` (+ spec), `models/ai-job/ai-job.vm.ts` (+ spec), `components/ai-job/{ai-job-button,ai-job-status-chip,ai-job-popover}/*` (+ spec; story cho chip đủ 6 trạng thái)

**Interfaces:**
- Consumes: `AiJobsApiService`, `TRADE_BOT_REALTIME`, `ToastService`, `PermissionService`, `MenuBadgeService`, `extractErrorCode`.
- Produces:
  - `targetKey(type, target): string` đúng như backend: `REVIEW_RUN:{runId}`, `REPLY_THREADS:{ids sắp xếp nối ','}` hoặc `REPLY_THREADS:ALL_AWAITING`, `COMPARE_RUNS:{a}:{b}`, `DRAFT_RULE:{kind}:{hash}`, `EXPLORE_IDEA:{hash}`. Đối chiếu `AiJobTargetKey` của backend; khác thì theo backend.
  - `AiJobsStore` (`providedIn: 'root'`, cache xuyên màn):
    - `jobFor(key: string): Signal<AiJob | null>`;
    - `startJob(type, target, note?): void` (409 → `getJob(data.jobId)` rồi gắn vào key, không toast lỗi);
    - `stopJob(id)`, `trackJob(id)`;
    - `isStarting(key): Signal<boolean>`;
    - `runningCount: Signal<number>`, đăng ký `MenuBadgeService` nguồn `tradeBot.runningJobs`;
    - `finished$: Observable<AiJob>`.
    - Cập nhật từ `/topic/ai-jobs` và `/topic/ai-jobs.{id}`. Khi `fallback()` thì polling `getJob` mỗi 5 s cho job chưa kết thúc; dừng khi kết thúc hoặc STOMP có lại.
  - `toJobChipVm(job): {labelKey, params, variant, usageText}`: ví dụ "AI đang trả lời · 9/80 lời gọi" hoặc "12/60 lời gọi · 3/20 backtest".
  - `<tb-ai-job-status-chip [job] (open)>`: `app-chip variant="ai" dot` kèm thời gian đã chạy (`formatDuration`).
  - `<tb-ai-job-popover [job] [canStop] (stop) (viewLog)>`: loại, người tạo, bắt đầu, bước gần nhất, nút **Dừng** (`destructive-outline`), link **Xem agent đã làm gì**.
  - `<tb-ai-job-button [type] [target] [labelKey] [count] [showStopInline]>`:
    - ẩn khi thiếu quyền: `REVIEW_RUN`, `REPLY_THREADS`, `COMPARE_RUNS` cần `TRADE_BOT_RUNTIME_OPERATE`; `DRAFT_RULE`, `EXPLORE_IDEA` cần `TRADE_BOT_CONFIG_WRITE`;
    - chưa có job → `app-button variant="ai"` (nhãn "(N)" khi có `count`);
    - có job chạy → chip; `showStopInline` thì thêm nút Dừng cạnh chip;
    - Dừng → `ConfirmDialogService` → `stopJob`.
  - Job xong:
    - `SUCCEEDED` → toast thành công kèm link `resultLinks[0]`;
    - `FAILED`/`TIMED_OUT` → toast lỗi với `errorMessage` và link `/trade-bot/ai-jobs/{id}`.

- [ ] **Step 1: Test store:**
  - một key chỉ một job;
  - 409 → `jobFor` trả job có sẵn, `ToastService.error` không được gọi;
  - STOMP báo `SUCCEEDED` → `finished$` phát, có toast kèm link;
  - `fallback=true` → `getJob` gọi mỗi 5 s, dừng khi job xong;
  - `runningCount` đúng khi có 2 job chạy, 1 job xong.
- [ ] **Step 2: Test component:**
  - VIEWER → button không render, chip vẫn render khi có job;
  - job RUNNING + `showStopInline` → có nút Dừng; xác nhận → `stopJob`; chip chỉ đổi `STOPPED` khi server trả.
  - `toJobChipVm({type: 'REPLY_THREADS', usage: {calls: 9}, limits: {calls: 80}})` → params `{calls: 9, limit: 80}`.
- [ ] **Step 3:** FAIL → cài đặt → PASS.
- [ ] **Step 4: Commit** — `git commit -m "feat(trade-bot): ai job store with 409 handling and polling fallback, job button, status chip and popover"`

### Task 3: Component lá dùng chung của feature

**Package:** `features/trade-bot/components/{verdict,review,thread,setup}`, `features/trade-bot/utils`

**Files:**
- Create:
  - `components/verdict/{verdict-badge,check-chip-row,metric-strip,metric-delta}/*`;
  - `components/review/{evidence-chip,md-text,review-change-tag}/*`;
  - `components/thread/{thread-status-badge,ai-assessment}/*`;
  - `components/setup/setup-status-badge/*`;
  - `utils/{evidence-navigation,markdown-lite}.ts`;
  - `models/run/check.ts`, `models/run/metric.vm.ts`.
- Test: spec cạnh từng file; story cho `verdict-badge`, `check-chip-row`, `evidence-chip`, `metric-strip`, `review-change-tag`, `thread-status-badge`.

**Interfaces:**
- Produces:
  - `toCheckVm(check): {labelKey, pass, valueText}`: hiện "Thụt vốn 24.3% > 20%" khi trượt, "Lệnh 312 ≥ 100" khi đạt.
  - `<tb-verdict-badge [pass] [running] [size]>`: `app-badge` ✓ ĐẠT (success) / ✕ KHÔNG ĐẠT (danger) / ◌ ĐANG CHẠY (neutral). Luôn có chữ.
  - `<tb-check-chip-row [checks]>`: chip ✓/✕; trên mobile hiện chip trượt trước, còn lại gộp "+n".
  - `MetricVm {key, labelKey, value: number | null, format: 'percent'|'number'|'r', hintKey?, hintParams?, tone}`; `<tb-metric-strip [metrics] [density]>`: lưới 2 cột (mobile), 3 cột (768), 6 cột (1280) gồm `app-summary-metric-card`.
  - `<tb-metric-delta [value] [betterWhen]="'higher'|'lower'" [format]>`: "+0.8" xanh khi tốt, đỏ khi xấu; giá trị `null` → "lần đầu" (key i18n).
  - `evidenceTarget(e, runId): EvidenceTarget | null` theo bảng REQ-022. Trả `null` khi type lạ hoặc thiếu param.
  - `<tb-evidence-chip [evidence] [runId] (navigate)>`: `app-chip variant="link" interactive`, nhãn `label · {count} lệnh`. Target `null` → `disabled`, `disabledReason` `tradeBot.evidence.unavailable`.
  - `parseMarkdownLite(src): MdBlock[]`: đoạn, **đậm**, *nghiêng*, `code`, khối code, danh sách, link. Link chỉ giữ khi `href` bắt đầu `/trade-bot/`.
  - `<tb-md-text [source]>`: render cây node bằng `@switch` + `routerLink`.
  - `<tb-review-change-tag [change]>`: Mới (success) / Đã sửa (warning) / Giữ nguyên (neutral).
  - `<tb-thread-status-badge [status]>`: Chờ AI (warning) / AI đã trả lời (ai) / Đã chốt (neutral).
  - `<tb-ai-assessment [supporting] [opposing]>`: hai khối "DỮ LIỆU ỦNG HỘ" / "DỮ LIỆU KHÔNG ỦNG HỘ", mỗi ý kèm `tb-evidence-chip`.
  - `<tb-setup-status-badge [status]>`.

- [ ] **Step 1: Test:**
  - `evidence-navigation.spec.ts`: mỗi hàng REQ-022 cho đúng target; `LOSS_GROUP` thiếu `bucket` → `null`; type `FOO` → `null`;
  - `markdown-lite.spec.ts`:
    - `'**a** *b* `c`'` → strong, em, code;
    - `'<img src=x onerror=alert(1)>'` → một node `text` giữ nguyên chuỗi;
    - `'[x](javascript:alert(1))'` và `'[x](https://evil.com)'` → `text`;
    - `'[r](/trade-bot/runs/run_1)'` → `link`;
  - `md-text.component.spec.ts`: DOM không có `<img>`, template không có `[innerHTML]`;
  - `toCheckVm({key: 'maxDrawdownPct', value: 24.3, threshold: 20, op: 'LTE'})` → `pass=false`, chữ chứa "24.3% > 20%";
  - `metric-delta`: `betterWhen='lower'`, value −1.2 → lớp tốt; `null` → "lần đầu";
  - `evidence-chip` với target `null` → `aria-disabled="true"`, bấm không phát `navigate`.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Thêm story.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): verdict, checks, metrics, evidence, safe markdown, review-change and thread-status components"`

### Task 4: Danh sách setup (REQ-010, REQ-062; mockup `W1Setups`, `M1Setups`)

**Package:** `features/trade-bot/pages/setups-list`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/setups.store.ts` (+ spec);
  - `pages/setups-list/setups-list.page.{ts,html,css,spec.ts}`;
  - `pages/setups-list/setups-list.vm.ts` (+ spec);
  - `pages/setups-list/panels/setups-kpis/*`;
  - `pages/setups-list/cells/{setup-code,latest-run,delta,live30,awaiting}-cell/*`.
- Modify: `trade-bot.routes.ts` (`setups` → `SetupsListPage`), `app-shell/navigation/config/menu.config.ts` (`setups` `enabled: true`), i18n.

**Interfaces:**
- Consumes: `SetupsApiService.searchSetups`, `AiJobsStore`, `app-table`, `app-filter-panel` (`layout="inline"`, `mode="auto"`).
- Produces:
  - `SetupsStore`:
    - `rows`, `counts`, `page`, `isLoading`, `error`;
    - `loadPage(criteria: SetupSearchCriteria)`;
    - `criteria` đồng bộ query param `status`, `verdict`, `side`, `awaitingAi`, `q`, `sort`, `page`.
  - `buildSetupsTableConfig(): TableConfig<SetupRow>` trong `setups-list.vm.ts`, cột theo thứ tự mockup:
    1. Mã setup (custom `setupCode`: link `routerLink` tới chi tiết + dòng hướng BUY/SELL có màu và chữ);
    2. Bản (mono);
    3. Trạng thái (custom badge);
    4. Lần chạy mới nhất (custom `latestRun`: verdict + chip check trượt + **link riêng** tới báo cáo run; run đang chạy hiện "đang chạy 64%" với `app-progress-meter`);
    5. CAGR ↓ (number, sortable);
    6. Thụt vốn (tone `danger` khi > ngưỡng);
    7. Coin lãi;
    8. Δ lần trước (custom `delta`: hai dòng "CAGR +0.8", "DD +7.4"; thụt vốn tăng là xấu);
    9. Tín hiệu 30N (custom: số + R có dấu);
    10. Chờ AI (custom badge warning; 0 → "—").
    - `rowKey = code`; `mobileLayout: 'cards'` với `mobilePriority` cho cột 1, 4, 5.
  - Bấm vùng trống của dòng (`rowClick`) → page điều hướng `TRADE_BOT_ROUTES.setup(code)`. Bấm link trong ô thì đi đúng link của ô (bảng đã chặn `rowClick`).
  - `setups-kpis` gồm 4 `app-summary-metric-card`: Setup đang duyệt `4 / 12`, Lần chạy mới nhất ĐẠT `5 / 12`, Tín hiệu thật 30 ngày `47 · +6.8R`, Luồng chờ AI `3` (tone warning khi > 0). Lấy từ `counts`.
  - Đầu trang: `tb-ai-job-button type="REPLY_THREADS" target={scope:'ALL_AWAITING'}` có `count`, chỉ hiện khi `awaitingAiThreads > 0`.
  - Rỗng (không có setup nào, không lọc): `app-empty-state` kèm `tb-ai-job-button type="EXPLORE_IDEA"` (mở dialog ý tưởng ở P5; ở P4 nút điều hướng tới `experiments`, ẩn khi mục menu `experiments` chưa bật).
  - Đăng ký provider Ctrl K `tradeBot.setups`: tìm theo mã setup qua `searchSetups({q, size: 8})`.

- [ ] **Step 1: Test vm:**
  - `buildSetupsTableConfig` có 10 cột đúng thứ tự, `rowKey('X') === 'X'`;
  - `toDeltaVm({cagrPct: 0.8, maxDrawdownPct: 7.4})` → CAGR tone tốt, DD tone xấu;
  - `toDeltaVm(null)` → nhãn "lần đầu".
- [ ] **Step 2: Test store:**
  - `loadPage` thành công → `rows`, `counts`;
  - lỗi → `error` là `errorMessage` backend, `rows` giữ rỗng (không dữ liệu giả).
- [ ] **Step 3: Test page:**
  - query `?status=APPROVED&page=1` → store nhận đúng criteria;
  - bấm link mã setup → điều hướng chi tiết, không gọi `rowClick` handler hai lần;
  - bấm link run trong ô → điều hướng `TRADE_BOT_ROUTES.run`;
  - `counts.awaitingAiThreads=0` → không có nút AI trả lời;
  - ba trạng thái tải/rỗng/lỗi.
- [ ] **Step 4:** FAIL → cài đặt → PASS. So ảnh 1440 với `W1Setups-{light,dark}.png`, 375 với `M1Setups`.
- [ ] **Step 5: Commit** — `git commit -m "feat(trade-bot): setups list with kpis, delta vs previous run, separate setup and run links, mobile cards"`

### Task 5: Chi tiết setup, trình sửa JSON, duyệt và tắt (REQ-011, REQ-024, REQ-030, REQ-040; mockup `W1SetupDetail`)

**Package:** `features/trade-bot/pages/setup-detail`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/setup-detail.store.ts` (+ spec);
  - `pages/setup-detail/setup-detail.page.*`, `setup-detail.vm.ts` (+ spec);
  - `panels/{setup-header,version-timeline,live-params,approved-run,live-vs-backtest,latest-note,recent-runs}/*`;
  - `tabs/{overview,runs,config,notes}/*`;
  - `dialogs/{approve-setup,disable-setup}/*`;
  - `json-config-editor/json-config-editor.component.*` + `json-config-editor/codemirror-json.adapter.ts` (file duy nhất import `@codemirror/*`);
  - `components/rule/rule-tree-view/*` (dùng ở P5 nên đặt `components/`).
- Modify: `trade-bot.routes.ts` (`setups/:code`), i18n.

**Interfaces:**
- Consumes: `SetupsApiService`, `RunsApiService.searchRuns`, `NotesApiService`, `app-tabs` (query `?tab=`), `app-line-chart`.
- Produces:
  - `SetupDetailStore`:
    - state: `setup`, `versions`, `liveVsBacktest`, `notes`, `isLoading`, `error`, `isSaving`;
    - action: `load(code)`, `approve(v, runId, reason)`, `disable(reason)`, `createDraft(spec)`, `updateNote`, `deleteNote`.
  - Header: mã, `tb-setup-status-badge`, "đang duyệt **v5** · bản mới nhất v6 (DRAFT)"; nút **Tắt setup…** (`destructive-outline`) và **Duyệt phiên bản…** (primary), cả hai chỉ hiện với `TRADE_BOT_CONFIG_WRITE`.
  - Tab Tổng quan (theo thứ tự mockup):
    1. `version-timeline`: `<ol>` ngang 6 cột từ 1280, dọc trên mobile. Mỗi mốc gồm chấm, `vN` + badge trạng thái, `changeSummary`, ngày + CAGR. Phiên bản đang duyệt có `aria-current="true"`. Có link "So sánh 2 phiên bản →" mở tab Cấu hình ở chế độ diff.
    2. `live-params`: lưới 3 cột `key` (mono, chữ phụ) và giá trị, kèm nguồn "chọn từ cửa sổ walk-forward cuối của run_3ac". `liveParams` `null` → ẩn khối.
    3. `approved-run`: 4 `app-summary-metric-card` và link run.
    4. `live-vs-backtest`: bảng Chỉ số / Thật / Ngoài mẫu / Chênh, kèm dòng ghi chú "cần tối thiểu 30 tín hiệu" khi < 30.
    5. Cột phải: `latest-note` (blockquote + nguồn luồng) và `recent-runs` (4 dòng, mỗi dòng là một link).
  - Tab Các lần chạy: `app-table` server (`searchRuns({setupCode})`), chọn tối đa 2 dòng → nút **So sánh** (điều hướng `TRADE_BOT_ROUTES.compare(a, b)`, nút ẩn tới khi P5 bật mục `compare`).
  - Tab Cấu hình:
    - chọn phiên bản; `app-json-viewer` và `tb-rule-tree-view`;
    - **So sánh phiên bản** → `app-diff-viewer`;
    - **Tạo phiên bản nháp mới** → `tb-json-config-editor`.
  - Tab Ghi chú: danh sách ghi chú, mới nhất trước. Sửa và xoá theo SEC-002: OPERATOR với ghi chú của mình, ADMIN với mọi ghi chú.
  - `<tb-json-config-editor [value] [validate: (spec) => Observable<ValidationIssue[]>] (save) (dirtyChange)>`:
    - kiểm cú pháp ngay khi gõ;
    - kiểm nghiệp vụ debounce 800 ms, gạch chân đúng vị trí, liệt kê lỗi bên dưới;
    - **Lưu** luôn tạo phiên bản nháp mới, rồi chuyển tới phiên bản đó;
    - rời trang khi còn thay đổi chưa lưu thì hỏi xác nhận (`canDeactivate`).
  - Dialog Duyệt:
    - chỉ liệt kê run WALK_FORWARD, DONE, ĐẠT, đúng phiên bản, không cũ quá 30 ngày;
    - lý do bắt buộc;
    - hiện trước `liveParams` sẽ áp dụng;
    - lỗi rào chắn từ server liệt kê theo từng điều kiện.
  - Dialog Tắt: lý do bắt buộc, xác nhận.

- [ ] **Step 1: Test vm/store:**
  - `toVersionTimelineVm(versions, approved=5)` → 6 mốc, mốc v5 `current=true`, mốc cuối không có đường nối;
  - `liveParams` null → không có khối;
  - `approve` lỗi 422 có `data.violations` → state giữ danh sách, dialog không đóng.
- [ ] **Step 2: Test component:**
  - VIEWER → không có nút Duyệt/Tắt;
  - editor: JSON sai cú pháp → lỗi tại dòng; nhận `validate` trả lỗi `field='entry.rule'` → gạch chân và liệt kê; `save` phát spec đã parse;
  - rời trang khi `dirty` → hỏi xác nhận;
  - dialog Duyệt lọc run: run QUICK hoặc cũ 31 ngày không có trong danh sách.
- [ ] **Step 3:** FAIL → cài đặt → PASS. So ảnh với `W1SetupDetail`.
- [ ] **Step 4: Commit** — `git commit -m "feat(trade-bot): setup detail with version timeline, live params, json editor, approve and disable dialogs"`

### Task 6: Báo cáo lần chạy, khung và các tab số liệu (REQ-012, PERF-003, PERF-005; mockup `W1RunReport`, `W1States`, `M1RunReport`)

**Package:** `features/trade-bot/pages/run-report`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/run-report.store.ts` (+ spec);
  - `pages/run-report/run-report.page.*`, `run-report.vm.ts` (+ spec);
  - `panels/run-header/*`, `panels/run-compact-header/*`;
  - `tabs/{metrics,instruments,loss-analysis}/*`.
- Modify: `trade-bot.routes.ts` (`runs/:runId`), i18n.

**Interfaces:**
- Consumes: `RunsApiService`, `AiJobsStore`, `app-split-layout`, `app-tabs`, `app-line-chart`, `tb-metric-strip`, `tb-check-chip-row`, `tb-verdict-badge`.
- Produces:
  - `RunReportStore`:
    - state: `run`, `isLoading`, `error`;
    - từng tab có state riêng, chỉ tải khi mở lần đầu: `metrics`, `instrumentStats`, `lossAnalysis`;
    - `activeTab` đồng bộ `?tab=` (`review`, `metrics`, `instruments`, `trades`, `loss`).
    - Polling `getRun` mỗi 5 s khi run `QUEUED`/`RUNNING` và `document.visibilityState === 'visible'` (qua `fromEvent(document,'visibilitychange')` trong store, inject `DOCUMENT`); dừng khi kết thúc hoặc rời trang.
  - `run-header`:
    - breadcrumb Setup / mã / run;
    - tiêu đề "SETUP vN · run_x" + `tb-verdict-badge`;
    - dòng meta: chế độ, khoảng, số coin, số bộ tham số, thời điểm xong;
    - nút: **So sánh với…** (ẩn tới P5), **Mở trên Chart** (ẩn tới P5), **Báo cáo HTML ↗** (`createReport` rồi mở tab mới), `tb-ai-job-button REVIEW_RUN` ("✦ Review lại" khi đã có review, mở dialog ghi chú tuỳ chọn), **Duyệt…** (ADMIN; chỉ bật khi WALK_FORWARD + DONE + ĐẠT, nếu không thì `disabled` kèm tooltip lý do);
    - `tb-check-chip-row`; `tb-metric-strip` 6 thẻ (ổn định tham số < 0.6 thì tone warning).
  - `run-compact-header`:
    - dải 56px dính đỉnh vùng nội dung, hiện khi `run-header` ra khỏi khung nhìn (`IntersectionObserver` trên một phần tử mốc, bọc trong directive `tbStickySentinel` của page);
    - nội dung: tên, verdict, CAGR, thụt vốn (màu theo tone), coin lãi, số lệnh, Review lại, So sánh;
    - `aria-hidden` khi ẩn; không nhảy layout (dải nằm `position: sticky` trong vùng đã dành chỗ 0px, hiện bằng `transform`).
  - Run `QUEUED`/`RUNNING`: `app-realtime-progress-bar` + tab khoá (`disabled`). `FAILED`: `app-error-state` với `errorMessage`.
  - Tab Chỉ số: đường vốn và thụt vốn (`app-line-chart`); bảng theo năm; bảng theo cửa sổ walk-forward; bảng ổn định tham số; phân bố lý do thoát. Bằng chứng `WINDOW` tô dòng cửa sổ.
  - Tab Theo coin: `app-table` server, sắp theo tổng R. Bấm coin → tab Lệnh lọc theo coin. Bằng chứng `INSTRUMENT` tô dòng coin.
  - Tab Phân tích lệnh thua:
    - chọn chiều (mặc định 5 chiều REQ-012);
    - mỗi chiều một bảng nhóm, nhóm kém có `rowClass: 'is-danger'`;
    - "Phát hiện nổi bật" ở đầu tab;
    - mỗi nhóm có **Xem lệnh** và **Comment** (mở composer với chỗ gắn `LOSS_GROUP`).
    - Bằng chứng `LOSS_GROUP` cuộn tới nhóm và tô nhóm.
  - Bố cục: `app-split-layout asideWidth="md" breakpoint="xl" stickyAside`. Bên trái là tab; bên phải là `tb-thread-panel` (Task 8). Dưới 1280: nút "Thảo luận (N)" mở drawer.

- [ ] **Step 1: Test store:**
  - run RUNNING → `getRun` mỗi 5 s (fake timer); chuyển FAILED → polling dừng, `error` đặt;
  - `visibilitychange` sang `hidden` → tạm dừng, `visible` → chạy lại;
  - mở tab `metrics` hai lần → `getMetrics` gọi một lần.
- [ ] **Step 2: Test component:**
  - header: run QUICK → nút Duyệt `disabled` có tooltip; VIEWER → không có Duyệt, không có nút AI, chip job vẫn hiện;
  - compact header: giả lập sentinel ra khỏi khung → dải có lớp hiện và `aria-hidden="false"`;
  - viewport 1024 → có nút "Thảo luận (3)", không có cột phải.
- [ ] **Step 3:** FAIL → cài đặt → PASS. So ảnh với `W1RunReport` (gồm dải "Biến thể khi cuộn"), `W1States` (đang chạy, lỗi, VIEWER), `M1RunReport`.
- [ ] **Step 4: Commit** — `git commit -m "feat(trade-bot): run report shell with sticky compact header, run polling, metrics, instruments and loss analysis tabs"`

### Task 7: Tab Review AI: nhãn thay đổi, băng cập nhật, phím tắt (REQ-021, REQ-022, REQ-061)

**Package:** `features/trade-bot/pages/run-report/tabs/review`, `features/trade-bot/utils`

**Files:**
- Create:
  - `tabs/review/review-tab.component.*`, `tabs/review/review-tab.vm.ts` (+ spec);
  - `tabs/review/{review-version-select,review-update-banner,review-item,review-shortcuts-hint}/*`;
  - `utils/review-keyboard.ts` (+ spec).
- Modify: `stores/run-report.store.ts` (thêm `reviews`, `selectedReviewVersion`, `selectedItemId`).

**Interfaces:**
- Produces:
  - Store:
    - `selectReviewItem(id: string | null)`, `selectNextItem()`, `selectPrevItem()`;
    - `selectedItemId: Signal<string | null>` (đồng bộ query `?item=`).
  - `review-version-select`: "Bản 2 · 1 giờ trước · so với bản 1 ▾" (`app-select`).
  - `review-update-banner`:
    - hiện khi bản đang xem có `triggeredByThreadIds.length > 0`;
    - nội dung "✦ AI đã cập nhật review sau comment của bạn · 1 ý mới · 1 ý đã sửa · 4 giữ nguyên";
    - link "Xem comment đã dẫn tới thay đổi" chọn luồng đầu tiên trong khung Thảo luận;
    - `role="status"`.
  - `review-item`:
    - `tb-review-change-tag`, nội dung, dòng "Bản 1: ~~câu cũ~~" khi `EDITED`;
    - các `tb-evidence-chip`;
    - nút "Comment" kèm số luồng.
    - Đang chọn → viền 2px `--app-primary` + nền `--app-active-bg`, `aria-current="true"`, cuộn vào giữa.
    - Bấm vào item → chọn.
  - `review-keyboard.ts`: `reviewKeyAction(event: KeyboardEvent): 'next' | 'prev' | 'comment' | 'clear' | null`:
    - `j` → next, `k` → prev, `c` → comment, `Escape` → clear;
    - trả `null` khi `event.target` là `input`, `textarea`, `select`, `[contenteditable]` hoặc khi có Ctrl/Meta/Alt.
  - Tab gắn phím qua `host: {'(document:keydown)': 'onKey($event)'}`. `comment` → `ThreadsStore.openComposer({type:'REVIEW_ITEM', ref: id})`.
  - `review-shortcuts-hint`: dòng `app-kbd` J K / C / Esc kèm câu "Chọn một ý sẽ làm sáng luồng thảo luận gắn với nó, và ngược lại." Ẩn dưới 768px.
  - Chưa có review: `app-empty-state` "Chưa có review" + `tb-ai-job-button REVIEW_RUN`. Đang có job → chip + Dừng. Job `SUCCEEDED` (`finished$` cùng key) → tải lại reviews, chọn bản mới nhất.
  - Bằng chứng: `navigate(target)` → page đổi tab/query hoặc mở drawer lệnh (Task 9) hoặc route Chart (P5; chip vô hiệu tới khi P5 bật mục `chart`).

- [ ] **Step 1: Test:**
  - `reviewKeyAction`: `j` trên `body` → `'next'`; `j` trong `textarea` → `null`; `Ctrl+k` → `null`; `Escape` → `'clear'`;
  - vm: `toReviewSectionsVm(review)` đếm đúng 1 mới / 1 sửa / 4 giữ nguyên; item `EDITED` có `previousText`;
  - store: `selectNextItem` ở ý cuối giữ nguyên ý cuối; `?item=` được ghi;
  - tab: bản có `triggeredByThreadIds` → banner hiện; không có → không hiện.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): ai review tab with change tags, update banner, j/k/c shortcuts and evidence navigation"`

### Task 8: Khung thảo luận: ô comment, chọn qua lại hai chiều (REQ-020, REQ-023, REQ-024, REQ-062)

**Package:** `features/trade-bot/pages/run-report/panels/thread-panel`, `features/trade-bot/components/thread`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/threads.store.ts` (+ spec);
  - `utils/comment-draft.ts` (+ spec);
  - `components/thread/{thread-card,thread-composer,resolve-thread-dialog}/*`;
  - `pages/run-report/panels/thread-panel/*`.

**Interfaces:**
- Consumes: `ThreadsApiService`, `AiJobsStore`, `RunReportStore.selectedItemId`, `tb-md-text`, `tb-ai-assessment`.
- Produces:
  - `ThreadsStore` (cung cấp ở page run-report và discussions):
    - state: `threads`, `counts`, `statusFilter`, `selectedThreadId`, `composer: {open, anchor, body}`, `isSaving`;
    - `loadForRun(runId)`;
    - `openComposer(anchor)`, `changeComposerAnchor(anchor)`;
    - `submit(body)`, `reply(id, body)`, `resolve(id, conclusion)`, `reopen(id)`;
    - `selectThread(id)`;
    - `threadsForItem(itemId): Signal<Thread[]>`.
  - Chọn hai chiều:
    - `selectedItemId` đổi → `selectedThreadId` thành luồng đầu tiên gắn `REVIEW_ITEM` đó, nếu có;
    - chọn luồng có anchor `REVIEW_ITEM` → gọi `RunReportStore.selectReviewItem(ref)`;
    - dùng `linkedSignal` hoặc action, không dùng `effect` để set signal.
  - `comment-draft.ts`:
    - `saveDraft(runId, anchorKey, body)`, `loadDraft(runId, anchorKey)`, `clearDraft(...)`;
    - lưu `localStorage['tb.draft.{runId}.{anchorKey}']`;
    - hàm thuần nhận `Storage` qua tham số để test.
  - `<tb-thread-composer [anchorLabel] [anchorOptions] [saving] (changeAnchor) (saveDraft) (submit)>`:
    - dòng "Gắn vào [chip chỗ gắn] Đổi";
    - `textarea` có `label` ẩn, placeholder i18n;
    - nút Lưu nháp và Gửi (khoá khi rỗng hoặc đang lưu);
    - Esc trong textarea → blur, không xoá nháp.
  - `<tb-thread-card [thread] [selected] [canOperate] (select) (reply) (sendToAi) (resolve) (reopen) (anchorClick)>`:
    - chỗ gắn là link; `tb-thread-status-badge`;
    - tin nhắn phân biệt Bạn / ✦ AI; tin AI render `tb-md-text` + `tb-ai-assessment`;
    - hành động theo trạng thái: `AWAITING_AI` có `tb-ai-job-button REPLY_THREADS` (`showStopInline`); `AI_REPLIED` có Trả lời + Chốt thành ghi chú; `RESOLVED` có Mở lại;
    - `selected` → viền 2px primary + nền active, `aria-current="true"`, cuộn vào khung nhìn.
  - `thread-panel`:
    - tiêu đề; composer luôn hiện ở đầu (với `TRADE_BOT_RUNTIME_OPERATE`);
    - bộ lọc trạng thái `app-chip` có số;
    - danh sách thẻ nhóm theo chỗ gắn;
    - chân "N luồng chờ AI chưa gửi · ✦ Gửi tất cả cho AI".
  - `resolve-thread-dialog`: nhập kết luận (bắt buộc) → `resolve` → ghi chú setup (REQ-024).

- [ ] **Step 1: Test store:**
  - `openComposer({type:'REVIEW_ITEM', ref:'i2'})` → `composer.anchor` đúng;
  - `submit` → `createThread` body không có tác giả; thành công → luồng mới đầu danh sách, trạng thái `AWAITING_AI`, nháp bị xoá;
  - `reply` trên luồng `AI_REPLIED` → trạng thái `AWAITING_AI`;
  - chọn ý `i2` → `selectedThreadId` là luồng gắn `i2`; chọn luồng gắn `i3` → `RunReportStore.selectReviewItem('i3')` được gọi.
- [ ] **Step 2: Test component:**
  - composer: Gửi khi rỗng `disabled`; Esc không xoá nội dung;
  - card `AI_REPLIED` có Chốt; VIEWER không có composer và không có nút hành động;
  - nội dung AI có `<script>` → hiện như chữ.
  - `comment-draft`: lưu rồi đọc lại đúng; `Storage` ném lỗi → trả `null`, không ném.
- [ ] **Step 3:** FAIL → cài đặt → PASS. So ảnh cột phải `W1RunReport`.
- [ ] **Step 4: Commit** — `git commit -m "feat(trade-bot): thread panel with inline composer, drafts, two-way review highlight, send to ai and resolve"`

### Task 9: Tab Lệnh và ngăn chi tiết lệnh (REQ-013, REQ-050 lõi; mockup `W1Trades`)

**Package:** `features/trade-bot/pages/run-report/tabs/trades`, `features/trade-bot/components/trade`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/trades.store.ts` (+ spec);
  - `tabs/trades/trades-tab.component.*`, `tabs/trades/trades-tab.vm.ts` (+ spec);
  - `components/trade/trade-chart/*` (+ story);
  - `components/trade/trade-detail-drawer/*`.

**Interfaces:**
- Consumes: `RunsApiService.searchTrades/getTrade`, `TradeChartsApiService`, `ThreadsApiService.searchThreads({anchorType:'TRADE'})`, `app-price-chart`, `app-drawer size="wide"`.
- Produces:
  - `TradesStore`:
    - state: `filters` (đồng bộ query: `instrumentId`, `exitReason`, `window`, `year`, `rMin`, `rMax`, `groupDim`, `groupBucket`, `page`), `trades`, `page`;
    - `openTradeKey`, `tradeDetail`, `candles`, `tf`, `tradeThreads`;
    - `openTrade(key)`, `nextTrade()`, `prevTrade()` (sang trang kế khi hết trang), `setTimeframe(tf)` (giữ tâm thời gian).
  - Bảng lệnh: `buildTradesTableConfig()` gồm các cột REQ-013; dòng đang mở có `activeRowKey`.
  - Chip bộ lọc đang áp dụng: `app-chip removable` ("mfeBeforeLoss ≥ 0.5R ×") kèm "64 / 312".
  - `<tb-trade-chart [bars] [trade] [overlays] [tf]>`: đổi `trade` + facts sang `ChartMarker`/`PriceLine`/`PriceBand` của `app-price-chart`; khoảng `[signalTime − 100 nến, exitTime + 30 nến]`; chú giải bên trên chart (vùng kháng cự, MA, SL, TP, ▼ vào, ✕ thoát).
  - `trade-detail-drawer` (`app-drawer size="wide"`; mobile toàn màn hình):
    - header: "Lệnh #142 · SOLUSDT", hướng, badge "SL · −1.00R", meta, bộ khung M15/H1/H4/D1, nút ← → (phím ← →), Đóng;
    - chart;
    - hai `app-key-value-list`: giá/MFE/MAE/buffer; facts và context;
    - **"Lệnh này thuộc nhóm trong review"**: `app-chip variant="link"` theo `tradeDetail.groups`; bấm → đặt `groupDim/groupBucket`, đóng drawer;
    - **"Thảo luận gắn với lệnh này · N"**: mỗi luồng một dòng link (nội dung cắt ngắn, badge trạng thái, thời gian); bấm → chọn luồng trong khung Thảo luận;
    - chân: Mở trên Chart (ẩn tới P5), **Comment lệnh này** (mở composer với anchor `TRADE`).

- [ ] **Step 1: Test:**
  - store: `nextTrade` ở dòng cuối trang 0 → tải trang 1 và mở dòng đầu; `setTimeframe('H1')` giữ `centerTime`;
  - vm: `toTradeChartModel(trade)` → 2 marker (vào, thoát), 2 đường (SL nét đứt `down`, TP nét đứt `up`), 1 dải vùng từ `zoneTop`/`zoneBottom`;
  - drawer: `groups` rỗng → ẩn khối nhóm; bấm chip nhóm → `filters` có `groupDim`; phím → gọi `nextTrade`; Esc đóng và trả focus về dòng.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh với `W1Trades`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): trades tab and trade detail drawer with chart, review group chips and attached threads"`

### Task 10: Hộp thảo luận và luồng toàn màn hình trên mobile (REQ-015, REQ-062; mockup `W1Discussions`, `M1Discussions`, `M1Thread`)

**Package:** `features/trade-bot/pages/discussions`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/discussions.store.ts` (+ spec);
  - `pages/discussions/discussions.page.*`, `discussions.vm.ts` (+ spec);
  - `panels/{awaiting-banner,thread-group}/*`;
  - `mobile/thread-fullscreen/*`.
- Modify: `trade-bot.routes.ts` (`discussions`), `menu.config.ts` (`discussions` `enabled: true`, `badgeSource: 'tradeBot.awaitingThreads'`).

**Interfaces:**
- Produces:
  - `DiscussionsStore`:
    - `loadPage(criteria)`, criteria đồng bộ query (`status` mặc định `AWAITING_AI,AI_REPLIED`, `setupCode`, `runId`, `days`, `page`);
    - `groups: Signal<ThreadGroupVm[]>` (computed);
    - `awaitingCount` đăng ký `MenuBadgeService` nguồn `tradeBot.awaitingThreads`.
  - `toThreadGroups(threads): ThreadGroupVm[]` (`discussions.vm.ts`):
    - gom theo `setupCode`, giữ thứ tự xuất hiện;
    - mỗi nhóm có `summary` gồm số luồng, số chờ AI, số AI đã trả lời (key i18n + params).
  - Desktop: bảng nhóm (`role="rowgroup"`), mỗi nhóm có dòng tiêu đề (gập được) và các dòng luồng. Cột: Run · gắn vào | Comment đầu · kết luận AI | Trạng thái | Cập nhật | Hành động.
    - Kết luận AI (khi `aiConclusion`): nhãn ỦNG HỘ (ok) / MỘT PHẦN (warn) / KHÔNG ỦNG HỘ (bad) + câu tóm tắt.
    - Hành động: Gửi cho AI (`AWAITING_AI`), chip "AI đang trả lời", Chốt thành ghi chú (`AI_REPLIED`, mở `resolve-thread-dialog`).
    - Bấm dòng → `TRADE_BOT_ROUTES.run(runId, {thread: id})`.
    - Phân trang server; nhóm hoá trong trang hiện tại.
  - `awaiting-banner`: "Có N luồng chờ AI" + chip job đang chạy + `tb-ai-job-button REPLY_THREADS ALL_AWAITING`.
  - Bộ lọc: chip trạng thái có số, Setup, Run, khoảng ngày, "Nhóm theo: Setup".
  - Mobile (< 768):
    - danh sách thẻ (`M1Discussions`);
    - bấm thẻ mở `thread-fullscreen` (`M1Thread`): `role="dialog"` phủ toàn màn hình; header 56px có nút quay lại, tiêu đề chỗ gắn, setup · run, badge trạng thái;
    - nội dung luồng cuộn được; nút Chốt thành ghi chú;
    - ô trả lời ghim đáy (`font-size: 16px`, có `padding-bottom: env(safe-area-inset-bottom)`), hai nút "✦ Gửi cho AI" và "Gửi" cao 44px;
    - nút quay lại và Esc đóng, focus trả về thẻ;
    - query `?thread=` mở thẳng.

- [ ] **Step 1: Test:**
  - `toThreadGroups`: 7 luồng của 4 setup → 4 nhóm đúng thứ tự, nhóm `SELL_RES_REJECT` summary "3 luồng · 2 chờ AI · 1 AI đã trả lời";
  - store: mặc định lọc `AWAITING_AI,AI_REPLIED`; `awaitingCount` đúng;
  - page: luồng `AI_REPLIED` có kết luận → hiện nhãn MỘT PHẦN và câu tóm tắt; không có → không hiện khối;
  - mobile: viewport 375, bấm thẻ → dialog toàn màn hình mở, `?thread=` được ghi; Esc đóng và focus về thẻ.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W1Discussions`, `M1Discussions`, `M1Thread`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): discussions inbox grouped by setup with ai conclusions and full-screen mobile thread"`

### Task 11: Nhật ký AI job (REQ-064; mockup `W1AiJob`)

**Package:** `features/trade-bot/pages/{ai-jobs-list,ai-job-detail}`, `features/trade-bot/stores`

**Files:**
- Create:
  - `stores/ai-job-log.store.ts` (+ spec);
  - `pages/ai-jobs-list/*`;
  - `pages/ai-job-detail/ai-job-detail.page.*`, `panels/{job-header,call-log,job-result}/*`.
- Modify: `trade-bot.routes.ts` (`ai-jobs`, `ai-jobs/:id`), `menu.config.ts` (`aiJobs` `enabled: true`, `badgeSource: 'tradeBot.runningJobs'`).

**Interfaces:**
- Produces:
  - Danh sách: `app-table` server, cột loại, target (link), trạng thái (badge), người tạo, bắt đầu, thời lượng, lời gọi, backtest; lọc loại, trạng thái, khoảng ngày.
  - Chi tiết:
    - `job-header`: loại · target, trạng thái, playbook@phiên bản, thanh ngân sách (`app-progress-meter` lời gọi và backtest), nút Dừng khi đang chạy;
    - `call-log`: bảng lời gọi (thời điểm, method + path mono, tóm tắt, mã, ms); dòng bị từ chối `rowClass: 'is-danger'` kèm lý do; đang chạy thì thêm dòng mới qua `/topic/ai-jobs.{id}`, giữ vị trí cuộn nếu người dùng đã cuộn lên;
    - cột phải: `job-result` (`app-json-viewer` kết quả, link tới đối tượng agent đã tạo/sửa), khối Bị chặn, Job gần đây (5).
  - VIEWER xem được; không có nút Dừng.

- [ ] **Step 1: Test:**
  - store: trang log 2 nối tiếp trang 1, không trùng `seq`; STOMP đẩy lời gọi `seq` đã có → bỏ qua;
  - call-log: lời gọi `rejected` → dòng có lớp danger và chữ lý do;
  - VIEWER → không có nút Dừng.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W1AiJob`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): ai job list and detail with live call log, rejections and result"`

### Task 12: E2E đợt 1 và kiểm tra cuối (NFR-002, tiêu chí nghiệm thu đợt 1)

**Package:** `web/dev-tool-web/e2e`

**Files:**
- Create: `e2e/fixtures/trade-bot.fixture.ts` (route Playwright trả dữ liệu từ `testing/mock-db.ts`; STOMP giả), `e2e/trade-bot-p4.spec.ts`

**Interfaces:**
- Consumes: mọi màn đợt 1; `data-testid` dạng `tb-<vùng>-<phần tử>`.

- [ ] **Step 1: Viết E2E** (mỗi kịch bản chạy ở 1440 và 375, theme sáng và tối):
  1. Danh sách setup → bấm link run trong ô → Báo cáo lần chạy; quay lại, bấm mã setup → Chi tiết setup thấy dòng thời gian v1–v6 và Tham số đang chạy thật.
  2. Báo cáo lần chạy:
     - bấm bằng chứng "mfeBeforeLoss ≥ 0.5R" → tab Lệnh có chip lọc;
     - bấm dòng → ngăn lệnh có chart, chip nhóm và luồng gắn lệnh;
     - phím → sang lệnh kế.
  3. Chọn ý review bằng J/K → luồng tương ứng được tô; C → composer có chỗ gắn đúng; gửi comment → luồng `CHỜ AI`; Gửi cho AI → chip chạy → AI trả lời (STOMP giả) → Chốt thành ghi chú → tab Ghi chú của setup có ghi chú.
  4. Run chưa có review → AI review → chip → review mới hiện, có băng cập nhật khi review được sinh từ comment.
  5. Cuộn quá KPI → dải header thu gọn hiện.
  6. AI job đang chạy → Dừng → xác nhận → `STOPPED`; mở "Xem agent đã làm gì" thấy lời gọi bị chặn tô đỏ.
  7. Hộp thảo luận: nhóm theo setup, có kết luận AI; mobile mở luồng toàn màn hình, gửi trả lời.
  8. VIEWER: không thấy nút Duyệt, nút AI, composer; thấy chip job.
  9. 375px: không cuộn ngang ở mọi màn.
- [ ] **Step 2:** `npm run e2e -- trade-bot-p4` PASS. Tắt dev server.
- [ ] **Step 3:** `npm run test`, `npm run lint`, `npm run typecheck`, `npm run build` sạch. Chạy `/design-review` đối chiếu mockup đợt 1 ở 1440 và 375, cả hai theme; sửa lệch.
- [ ] **Step 4: Commit** — `git commit -m "test(trade-bot): wave-1 e2e across 375 and 1440 in both themes"`

---

## Đối chiếu checklist review (rule FE mục 16)

| Mục checklist | Nằm ở task |
|---|---|
| File đúng thư mục (`pages/<màn>/{panels,tabs,cells}`, `components/<nhóm>`) | File Structure; Task 4–11 |
| Không import ngược chiều; không import feature khác | Lint của plan F1; Task 1 (api không import store) |
| Mỗi vùng có tiêu đề trên mockup là một component | Task 4 (kpis, cells), 5 (7 panel), 6 (header, compact header), 7 (version select, banner, item, hint), 8 (composer, card), 9 (drawer), 10 (banner, group, fullscreen), 11 (header, log, result) |
| Lá không inject store/API/Router; chỉ page đọc route | Task 3 (lá thuần), 4–11 (page điều hướng, khung đọc store) |
| Không component chuyển tiếp | Task 3 (mỗi lá thêm quy tắc hiển thị nghiệp vụ) |
| `standalone: false`, OnPush, `input()`/`output()`, `inject()` | Global Constraints |
| Tên đúng mục 4–5; output không có `on` | Interfaces mọi task (`navigate`, `select`, `submit`, `resolve`…) |
| Union + `Record<Union, …>` cho nhãn/màu | Task 1, Task 3 |
| DTO rõ; mapper viết tay; trường thiếu là `null` | Task 1 Step 2 |
| Store state `private`, công khai qua `computed`; store màn cung cấp ở page | Task 4–11 (`AiJobsStore` là cache root, có lý do) |
| Không `effect` set signal | Task 8 (chọn hai chiều bằng action/`linkedSignal`) |
| `subscribe` có `takeUntilDestroyed`; polling dừng đúng lúc | Task 2, 6, 11 |
| API không `catchError`; lỗi hiện `errorMessage`; lỗi nghiệp vụ theo `errorCode` | Task 1, 2 (409), 5 (422 duyệt) |
| Chỉ `app-*`; thư viện ngoài qua adapter | Task 5 (CodeMirror adapter), Task 9 (`app-price-chart`) |
| Token; tím chỉ ở `ai`; mobile-first; không cuộn ngang 375 | Global Constraints; Task 12 kịch bản 9 |
| Đủ loading/empty/error; một trọng tâm màn đầu | Task 4, 6, 7, 11 |
| i18n `vi` + `en`; nút icon có `ariaLabel`; bàn phím | Task 7 (J/K/C/Esc), 9 (← →, Esc), 10 (Esc, focus) |
| Spec mục 13.1, story ≥ 3 trạng thái, E2E 375 và 1440 | Mọi task; Task 12 |
| `test`, `lint`, `typecheck` pass; tắt dev server | Task 12 Step 2–3 |
