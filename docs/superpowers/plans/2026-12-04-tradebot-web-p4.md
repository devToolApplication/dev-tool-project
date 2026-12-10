> **ĐÃ THAY THẾ (2026-12-09):** plan này viết trên nền code trước commit `86cba5c` (còn `app-table`, PrimeNG, `lightweight-charts`). Dùng `2026-12-09-tradebot-web-foundation.md` và `2026-12-09-tradebot-web-p4.md`.

# Trade Bot Web — Đợt 1 (P4) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Gỡ `quant-backtest` và dựng feature `trade-bot` trong `dev-tool-web`, **giống mockup**. Đợt này gồm:
- Danh sách setup, Chi tiết setup;
- Báo cáo lần chạy: review AI, thảo luận, lệnh, khung chi tiết lệnh;
- Hộp thảo luận;
- các nút AI (review, gửi cho AI, trả lời luồng chờ);
- chip trạng thái và Nhật ký AI job.

**Architecture:**
- Feature `src/app/features/trade-bot/` là NgModule `TradeBotModule` (dự án dùng `standalone: false` + `SharedModule`), được lazy-load qua `loadChildren` tại route `/trade-bot`.
- Các tầng:
  - `api/` gọi HTTP và trả model đã map;
  - `stores/` giữ state bằng Signals;
  - `pages/` chỉ điều phối;
  - `components/` là **component nhỏ**, được ghép lại trong component khung hoặc trên page (xem "Quy tắc chia component").
- Realtime dùng một `TradeBotStompService` chung. Khi STOMP mất kết nối thì chuyển sang polling.

**Tech Stack:** Angular 21 (Signals, NgModule), shared UI `app-*`, `lightweight-charts` 5, `@codemirror/*`, `@stomp/stompjs` 7, `luxon`. Test bằng vitest (`ng test`), Playwright (`npm run e2e`) và Storybook.

**Spec và mockup:**
- Spec: `docs/superpowers/specs/tradebot/dev-tool-web/README.md` (Phần B; đợt 1 ở mục "Thứ tự làm").
- Mockup: `docs/superpowers/specs/tradebot/dev-tool-web/mockups/png/{Main,SetupDetail,RunReport,TradeDrawer,Discussions,AiJobLog}.png`.
- Rule FE: `docs/standards/rules/fe-code-structure-rules.md`.
- Hợp đồng API nằm trong spec backend `docs/superpowers/specs/tradebot/trade-bot-mcrs/*.md`; frontend không tự đổi hợp đồng.

**Phụ thuộc:**
- Backend P2 (API-001, run, trades, loss-analysis, approve).
- Backend P3 (API-002/003/004, API-010/011, API-013–017), kể cả Task 13 "API đọc bổ sung cho giao diện" của plan P3, cùng các API bổ sung ở mục "API phải bổ sung để giống mockup".
- Trước khi backend xong, UI chạy trên mock (Task 3).

## Global Constraints

- Thư mục làm việc: `web/dev-tool-web` (submodule). Nhánh `feature/20261204_tradebot_web_p4`.
- Chỉ dùng component trong `src/app/shared/ui`:
  - `app-page-shell`, `app-page-header`, `app-action-toolbar`, `app-filter-panel`, `app-table` với `TableConfig<T>`;
  - `app-drawer`, `app-dialog`, `app-button`, `app-tabs`, `app-badge`, `app-card`, `app-section-panel`, `app-summary-metric-card`, `app-responsive-grid`;
  - `app-json-viewer`, `app-diff-viewer`, `app-key-value-list`, `app-data-timeline`, `app-status-list`, `app-alert`;
  - `app-realtime-progress-bar`, `app-error-state`, `app-empty-state`, `app-validation-summary`, `app-copyable-text`, `app-toggle-switch`, `app-check-box`, `app-select`, `app-select-button`;
  - các component shared mới của Task S2–S3: `app-chip`, `app-progress-meter`, `app-stacked-text`, `app-split-layout`, `app-selectable-list`.
- Quy ước trạng thái: dùng `app-badge` cho mọi nhãn trạng thái; không dùng `app-tag` trong feature.
- Không import `primeng/*`. Không dùng `::ng-deep`, `:host-context` hay style chọc vào component con. Muốn đổi giao diện con thì thêm input/variant/slot cho chính component con đó.
- Mọi chữ hiển thị qua i18n, tiền tố `tradeBot.*`, đủ `vi` và `en` trong `src/app/core/i18n/features/trade-bot.i18n.json`. Không hiện enum thô. Component shared dùng tiền tố `shared.*`.
- URL API:
  - `environment.apiUrl.tradeBotUrl` cho đọc, AI và thảo luận;
  - `environment.apiUrl.tradeBotAdminUrl` cho `/v1/admin/**`;
  - `environment.apiUrl.tradeBotWs` cho STOMP.
- Envelope core 1.0.0:
  - thành công `{traceId, path, status, data}`; trang `data: {data: [...], metadata: {totalPages, totalElements, size, currentPage}}`, với `currentPage` bắt đầu từ 0;
  - lỗi `{errorCode, errorMessage}`; toast hiện `errorMessage` của backend.
- Không gửi `createdBy`, `approvedBy` hay tác giả (SEC-001).
- Quyền chỉ dùng `TRADE_BOT_READ`, `TRADE_BOT_RUNTIME_OPERATE`, `TRADE_BOT_CONFIG_WRITE` có sẵn trong `permission.service.ts`; không sửa `APP_ROLE_PERMISSIONS` (SEC-002).
- Nội dung do AI viết render bằng `tb-md-text` (Task 6). Không dùng `innerHTML`; liên kết chỉ được trỏ tới `/trade-bot/...` (SEC-003).
- Mobile-first:
  - CSS gốc viết cho mobile, mở rộng bằng `@media (min-width: …)`;
  - bố cục hai cột từ 1280px;
  - mỗi trang có một trọng tâm trong màn hình đầu tiên.
- Thời gian hiển thị bằng `luxon` theo múi giờ trình duyệt. Thời gian tương đối ("2 giờ trước") dùng pipe `tbRelativeTime`.
- Mỗi task: viết `.spec.ts` trước, `npm run test` đạt 100%, `npm run lint` sạch. Luồng UI có Playwright E2E (Task 14).
- Trước khi làm UI: chạy skill UI/UX Pro Max và Taste (`taste-skill`), đối chiếu mockup png ở 1440px; tự kiểm 375px.

### Quy tắc chia component (bắt buộc)

Theo `docs/standards/rules/fe-code-structure-rules.md` (mục 2–3, 7, 9–10, ví dụ mục 14, checklist mục 16). Riêng plan này:

- Một vùng trên mockup = một component khung + nhiều component lá. Ví dụ header Báo cáo lần chạy = `tb-run-header-card` ghép từ `tb-run-title`, `tb-run-actions`, `tb-check-chip-row`, `tb-metric-strip`.
- Component lá được dùng pipe i18n và `tbRelativeTime`.
- Các component nêu trong NFR-002 phải có `.stories.ts`, kể cả khi ít hơn 3 trạng thái.

## Review Focus

1. **Store `aiJobs` gặp `409 AI_JOB_ALREADY_RUNNING` khi bấm nhanh hai lần, hoặc khi có hai tab.** Phải hiện chip của job đang có (lấy `data.jobId`), không có toast lỗi, không tạo job thứ hai. Test ở Task 5.
2. **STOMP mất rồi có lại.** Polling dừng, không đăng ký topic hai lần, cờ "đang dùng dự phòng" biến mất. Test ở Task 4.
3. **Bằng chứng có `params` lạ** (type không biết, thiếu `bucket`, `tradeNo` không có). Chip vẫn hiện nhưng bị vô hiệu kèm tooltip, không điều hướng và không lỗi console. Test ở Task 6.
4. **Run chuyển `RUNNING` → `FAILED` trong lúc đang xem.** Polling dừng, tab vẫn khoá, hiện `app-error-state` có `errorMessage`. Tab trình duyệt bị ẩn thì polling tạm dừng. Test ở Task 9.
5. **Markdown của AI chứa HTML, `javascript:` hoặc link ngoài.** Hiện ra như chữ thường; link ngoài `/trade-bot/` thành chữ không bấm được. Test ở Task 6.
6. **Mở rộng shared UI làm vỡ feature khác.** Mọi input mới có giá trị mặc định giữ nguyên hành vi cũ. Toàn bộ test và E2E hiện có của các feature khác vẫn PASS. Kiểm ở Task S1–S4.

---

## Quyết định trong plan (chủ dự án rà)

- **Giao diện theo mockup (chốt 2026-12-06).** Khi bố cục mockup khác spec, plan làm theo mockup. Task 0 cập nhật spec cho khớp trước khi code. Hành vi, quyền và hợp đồng API vẫn theo spec.
- **NgModule thay cho standalone.** Feature theo pattern hiện có (`standalone: false` + `SharedModule`) và được lazy-load bằng `loadChildren`, đúng REQ-000 "lazy-load".
- **Timeline.** Dự án có cả `app-timeline` (bọc PrimeNG theo template, `primitives/timeline-wrapper`) và `app-data-timeline` (`data-display/timeline`, có sẵn loading/error/empty). Plan dùng `app-data-timeline`. Lưu ý: nhật ký lời gọi AI job dùng **bảng**, đúng mockup.
- **Markdown.** Không thêm thư viện. `tb-md-text` tự parse tập con của markdown (đoạn, **đậm**, *nghiêng*, `code`, khối code, danh sách, link) thành cây node rồi render bằng template. Không có đường nào đi qua `innerHTML`.
- **`json-config-editor` (REQ-040) làm ở P4**, vì nút "Tạo phiên bản nháp mới" của Chi tiết setup cần nó. Đợt 2 (P5) dùng lại cho Thư viện rule.
- **`trade-chart` (REQ-050) làm phần lõi ở P4** cho khung chi tiết lệnh: nến, marker, đường giá, dải, đổi khung. Đợt 2 mở rộng thêm khung phụ, vạch dọc, nến realtime và chế độ toàn màn hình.
- **Khung chi tiết lệnh theo mockup `TradeDrawer.png`:**
  - ≥ 1280px: hai cột không modal. Bên trái là bảng lệnh gọn, dòng đang xem được tô; bên phải là chi tiết.
  - Hẹp hơn: cùng nội dung đó mở trong `app-drawer size="full"`.
  - Dùng chung một component khung `tb-trade-detail-panel` cho cả hai cách.
- **Nhật ký lời gọi AI job là bảng** (mockup `AiJobLog.png`), dòng bị từ chối tô đỏ. Cột phải gồm Kết quả, Bị chặn và Job gần đây.
- **Đường "Thật so với backtest"** ở tab Tổng quan dùng lại `tb-equity-chart` (nhiều series, có kiểu nét đứt). Không thêm chart shared mới.
- **Shared UI chỉ thêm móc nhỏ** (variant, slot, `rowClass`…) và 5 component nhỏ mới (Task S1–S4). Phần nghiệp vụ nằm trong feature.
- **Mock dùng chung.**
  - Dữ liệu mock theo hợp đồng nằm ở `src/app/features/trade-bot/testing/`.
  - Dùng cho cả `TradeBotMockInterceptor` (chỉ bật khi `environment.tradeBotMock === true`, mặc định `false`, không có trong `environment.prod.ts`) và fixture Playwright.
  - AI job mock tự chuyển trạng thái `QUEUED` → `RUNNING` (sau 1 s) → `SUCCEEDED` (sau 4 s).
- **Một số API spec backend chưa có**, đã bổ sung vào plan P3 Task 13:
  - `GET /v1/runs?setupCode=&version=&mode=&status=&pass=&page=&size=` (bảng Các lần chạy, dialog Duyệt);
  - `GET /v1/setups/{code}/versions` (chọn phiên bản, diff);
  - `GET /v1/admin/ops/overview` (Vận hành, P5).

### API phải bổ sung để giống mockup (thêm vào plan P3 Task 13 và spec backend)

| Màn hình | Cần thêm | Vì sao |
|---|---|---|
| Danh sách setup | API-001 trả thêm `metadata.counts: {approved, awaitingAiThreads}` | Header có tag "2 đang chạy thật · 3 luồng chờ AI" |
| Danh sách setup | `latestRun.progressPct` khi run `QUEUED`/`RUNNING` | Ô "Đang chạy run_93d · 41%" |
| Chi tiết setup, Tổng quan | `live-vs-backtest` trả thêm `series: {month, liveR, expectedR}[]` và `metrics[]` có `assessment: MATCH\|LOWER\|HIGHER\|WITHIN_LIMIT` | Biểu đồ và cột "Đánh giá" |
| Chi tiết setup, Tổng quan | Thẻ chỉ số trả `threshold` cho từng chỉ số (lấy từ verdict của run duyệt) | Dòng "ngưỡng ≥ 15%" |
| Nhật ký AI job | `GET /ai-jobs?limit=5` đã có (API-014); log (API-016) phải có `summary`, `status`, `durationMs`, `rejected{code,reason}` | Cột Tóm tắt / Mã / ms, khung Bị chặn |

Khi API chưa có thì mock trả đúng hình dạng trên, và component ẩn phần đó nếu thiếu dữ liệu (không vỡ).

## File Structure

```
src/app/shared/ui/                         (Task S1–S4: chỉ thêm, không đổi hành vi cũ)
 ├─ data-display/chip/                     app-chip
 ├─ data-display/stacked-text/             app-stacked-text
 ├─ data-display/selectable-list/          app-selectable-list
 ├─ feedback/progress-meter/               app-progress-meter
 └─ layout/split-layout/                   app-split-layout
src/app/features/trade-bot/
 ├─ trade-bot.module.ts, trade-bot.routes.ts
 ├─ api/        trade-bot-http.ts (unwrap envelope + page), setups-api, runs-api, reviews-api, threads-api,
 │              notes-api, charts-api, ai-jobs-api, stomp/trade-bot-stomp.service.ts
 ├─ models/     *.dto.ts, *.model.ts, *.mapper.ts, *.vm.ts (view-model thuần)
 ├─ stores/     setups.store, setup-detail.store, run-report.store, threads.store, ai-jobs.store
 ├─ pipes/      relative-time.pipe.ts (tbRelativeTime)
 ├─ components/
 │   ├─ common/      verdict-tag, check-chip, check-chip-row, failed-check-text, metric-strip, metric-delta,
 │   │               evidence-chip, md-text, chart-legend, timeframe-switch, active-filter-chips
 │   ├─ ai-job/      ai-job-button, ai-job-status-chip, ai-job-popover
 │   ├─ rule/        rule-tree-view, json-config-editor
 │   ├─ chart/       trade-chart, equity-chart
 │   ├─ setup/       setup-cell, latest-run-cell, live30-cell, approve-setup-dialog, note-item
 │   ├─ run/         run-title, run-actions, run-header-card, run-ref-cell
 │   ├─ review/      review-version-select, review-summary, review-section, review-item, comment-count-button
 │   ├─ trade/       trade-detail-header, trade-facts, trade-detail-panel
 │   └─ thread/      thread-status-filter, thread-anchor-link, thread-message, ai-assessment, thread-actions,
 │                   thread-card, thread-composer, resolve-thread-dialog, awaiting-footer, thread-panel
 ├─ pages/      setups-list, setup-detail (+ tabs/*, panels/*), run-report (+ tabs/*), discussions,
 │              ai-jobs-list, ai-job-detail (+ panels/*)
 └─ testing/    mock-data.ts, trade-bot-mock.interceptor.ts
src/app/core/i18n/features/trade-bot.i18n.json
e2e/fixtures/trade-bot.fixture.ts, e2e/trade-bot-p4.spec.ts, e2e/shared-ui-tradebot.spec.ts
```

---

### Task 0: Cập nhật spec cho khớp mockup

**Files:**
- Modify:
  - `docs/superpowers/specs/tradebot/dev-tool-web/README.md`: REQ-010, REQ-011, REQ-012, REQ-013, REQ-014, REQ-015, REQ-017, REQ-018, REQ-019, REQ-064 và mục REQ-052;
  - `docs/superpowers/specs/tradebot/dev-tool-web/mockups/README.md` (bỏ câu "khi mockup khác spec, spec thắng" cho phần bố cục);
  - `docs/superpowers/specs/tradebot/trade-bot-mcrs/{setup,aijob,signal,marketdata}.md` (các API ở bảng "API phải bổ sung", gồm cả của P5).

- [ ] **Step 1:** Ghi các quyết định "Giao diện theo mockup" (mục trên và mục tương ứng của plan P5) vào spec. Mỗi REQ sửa đúng câu bị lệch, không viết lại cả mục.
- [ ] **Step 2:** Thêm các API ở bảng "API phải bổ sung" của P4 và P5 vào spec backend và vào plan P3 Task 13.
- [ ] **Step 3: Commit** — `git commit -m "docs(tradebot): align web spec with mockup layout"`

### Task 1: Gỡ `quant-backtest`, chuyển `candle-chart` và `equity-chart` (NFR-001)

> **Cập nhật 2026-12-07:** thư mục `features/quant-backtest/`, i18n, menu, route, `quantServiceUrl` và 3 file e2e quant đã bị xoá khỏi working tree (chưa commit). Bước "Move" bên dưới đổi thành: lấy `candle-chart` và `equity-chart` (cùng `candle-data.model.ts`, `QuantEquityPointDto` và `buildEquityTableConfig` mà chúng cần) từ `git show HEAD:web/dev-tool-web/src/app/features/quant-backtest/...`, đổi tên theo Task này và bỏ tên `Quant*`. Nếu đã commit việc xoá thì lấy từ commit liền trước. Các bước xoá và sửa menu/i18n/environment coi như đã làm; Step 1 test gỡ sạch vẫn giữ.

**Files:**
- Move: `src/app/features/quant-backtest/candles/components/candle-chart/*` → `src/app/features/trade-bot/components/chart/trade-chart/` (đổi tên thành `TradeChartComponent`, selector `tb-trade-chart`)
- Move: `src/app/features/quant-backtest/components/equity-chart/*` → `src/app/features/trade-bot/components/chart/equity-chart/` (selector `tb-equity-chart`)
- Delete: toàn bộ `src/app/features/quant-backtest/`, `src/app/core/i18n/features/quant-backtest.i18n.json`, `e2e/quant-backtest.spec.ts`, `e2e/quant-candle-data.spec.ts`, `e2e/fixtures/quant-backtest.fixture.ts`
- Modify: `src/app/features/app-feature.module.ts` (bỏ import, route và module quant), `src/app/app-shell/navigation/config/menu.config.ts:74-90` (bỏ nhóm `quantBacktest.nav.*`), `menu.config.spec.ts`, `src/app/core/i18n/i18n.service.ts` (bỏ `quantBacktestTranslations`), `i18n.service.spec.ts`, `src/enviroment/environment.ts` và `environment.prod.ts` (bỏ `quantServiceUrl`)
- Create: `src/app/features/trade-bot/trade-bot.module.ts` (tạm chỉ declare hai chart)

**Interfaces:**
- Produces: `TradeChartComponent`, `EquityChartComponent` (input giữ nguyên như component cũ; Task 10 và 9 mở rộng).

- [ ] **Step 1: Test kiểm tra gỡ sạch** — `src/app/features/trade-bot/quant-removal.spec.ts`:
  ```ts
  it('không còn tham chiếu quant-backtest', () => {
    const files = import.meta.glob('/src/**/*.{ts,html,json}', { query: '?raw', import: 'default', eager: true });
    const hits = Object.entries(files).filter(([p, c]) => !p.endsWith('quant-removal.spec.ts')
      && /quant-backtest|quantBacktest|quantServiceUrl|jobSchedulerUrl}\/quant/.test(c as string));
    expect(hits.map(([p]) => p)).toEqual([]);
  });
  ```
- [ ] **Step 2:** `npm run test -- quant-removal` → FAIL (liệt kê các file).
- [ ] **Step 3:** Chuyển hai component bằng `git mv`, sửa import và spec của chúng. Xoá phần còn lại và sửa các file Modify.
- [ ] **Step 4:** `npm run test` → PASS toàn bộ; `npm run build` → không lỗi; `npm run lint` sạch. Chạy `grep -rn "quant" src e2e` thì không còn kết quả nào liên quan.
- [ ] **Step 5: Commit** — `git commit -m "refactor(web): remove quant-backtest and move chart components to trade-bot"`

### Task 2: Khung feature: route, menu, quyền, i18n, cấu hình

**Files:**
- Create: `trade-bot.routes.ts`, `trade-bot-routing.module.ts`, `src/app/core/i18n/features/trade-bot.i18n.json`, `pipes/relative-time.pipe.ts`
- Modify: `trade-bot.module.ts`, `app-feature.module.ts`, `menu.config.ts`, `i18n.service.ts`, `environment.ts`, `environment.prod.ts`
- Test: `trade-bot.routes.spec.ts`, `menu.config.spec.ts`, `trade-bot.i18n.spec.ts`, `pipes/relative-time.pipe.spec.ts`

**Interfaces:**
- Produces:
  - Thêm vào `FEATURE_ROUTES` (đặt trước `errorRoutes`):
    ```ts
    { path: 'trade-bot', loadChildren: () => import('./trade-bot/trade-bot.module').then(m => m.TradeBotModule) }
    ```
  - Route con:
    - `''` → `setups`;
    - `setups`, `setups/:code`, `runs/:runId`, `discussions`, `ai-jobs`, `ai-jobs/:id`;
    - P5 thêm `chart`, `runs/compare`, `signals`, `rules`, `rules/:code/preview`, `experiments`, `experiments/:id`, `instruments`, `operations`.
    - Mỗi route có `canActivate: [permissionGuard]` và `data.permissions`: `['TRADE_BOT_READ']`; riêng `operations` là `['TRADE_BOT_RUNTIME_OPERATE']`.
  - Menu `tradeBot.nav.title` (icon `pi pi-chart-line`) có 9 mục theo REQ-001, theo thứ tự: setups, discussions, chart, signals, experiments, rules, instruments, operations, aiJobs.
    - Mỗi mục có `permissions` giống route của nó.
    - Mục của P5 có ngay từ bây giờ nhưng `hidden: true` cho tới khi P5 bỏ cờ.
    - Mục `discussions` và `aiJobs` có số đếm động (`badgeSource` của Task S4): số luồng `AWAITING_AI` và số job `QUEUED`/`RUNNING`.
  - `environment.apiUrl.tradeBotWs`: dev `ws://localhost:31002/trade-bot-mcrs/ws`, prod `wss://api.169.58.153.62.nip.io/trade-bot-mcrs/ws`; `environment.tradeBotMock: false`.
  - i18n gồm nhóm key `tradeBot.nav.*`, `tradeBot.common.*` (trạng thái setup/run/thread/job, kết luận, hướng, chế độ, lý do thoát), `tradeBot.setups.*`, `tradeBot.run.*`, `tradeBot.threads.*`, `tradeBot.aiJob.*`. Nhãn trạng thái job đúng REQ-060: Đang chờ, AI đang làm, Xong, Lỗi, Đã dừng, Quá giờ.
  - Pipe `tbRelativeTime`: "2 giờ trước", "hôm qua", "14/11" (quá 7 ngày) theo locale.

- [ ] **Step 1: Test**
  - `trade-bot.routes.spec.ts`: mọi route con có `permissionGuard`; `operations` yêu cầu `TRADE_BOT_RUNTIME_OPERATE`; `''` chuyển sang `setups`.
  - `menu.config.spec.ts`: nhóm `tradeBot.nav.title` có 9 mục đúng thứ tự; VIEWER không thấy `operations`.
  - `trade-bot.i18n.spec.ts`: `vi` và `en` có cùng tập key; mọi giá trị `AiJobStatus` và `RunStatus` đều có nhãn.
  - `relative-time.pipe.spec.ts`: 2 giờ, 1 ngày, 10 ngày (dùng `Settings.now` giả).
- [ ] **Step 2:** FAIL → cài đặt → `npm run test` PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): feature skeleton with routes, menu, permissions and i18n"`

### Task S1: Shared UI — token và biến thể

Mỗi thay đổi chỉ thêm input/variant, giá trị mặc định giữ hành vi cũ.

**Files:**
- Modify:
  - `src/theme/tokens.css`, `src/theme/dark.css`;
  - `shared/ui/primitives/button/button.{ts,html,css}`;
  - `shared/ui/layout/action-toolbar/action-toolbar.component.{ts,html}`;
  - `shared/ui/data-display/badge/badge.component.{ts,html,css}`;
  - `shared/ui/feedback/alert/alert.component.{ts,html,css}`;
  - `shared/ui/layout/card/card.component.{ts,css}`;
  - `shared/ui/primitives/select-button/select-button.{ts,html}`.
- Test: các `*.spec.ts` tương ứng, `*.stories.ts` thêm story cho biến thể mới.

**Interfaces:**
- Produces:
  - Token `--app-control-ai-bg|-bg-hover|-border|-text`, `--app-ai-accent` (sáng/tối), lấy gốc từ `--app-chart-violet` và `--app-chart-violet-fill`.
  - Token `--app-code-bg`, `--app-code-text`, cho editor JSON nền tối như mockup Rules.
  - Token màu tiêu đề mục review: `--app-text-success`, `--app-text-danger`, `--app-text-warning`, `--app-text-info` (nếu chưa có).
  - `ButtonVariant` thêm `'ai'` (icon mặc định `✦` nếu không truyền `icon`) và `'destructive-outline'`. `@Input() pressed?: boolean` → `aria-pressed`.
  - `ActionToolbarVariant` thêm `'ai' | 'destructive-outline'`. Mọi nhóm nút dùng `buttonVariant(action)` (hiện nhóm primary ép `variant="primary"`, ở `action-toolbar.component.html:5-13`). Thêm `ActionToolbarAction.count?: number`, hiện dạng "Nhãn (3)".
  - `BadgeVariant` thêm `'ai'`. Thêm `@Input() dot = false` (chấm ●). `pulse` tắt khi `prefers-reduced-motion`.
  - `app-alert`: `AlertVariant` thêm `'ai'`, slot `[alert-actions]`.
  - `app-card`: `CardSurface` thêm `'highlight' | 'quote'`, `@Input() selected = false` → lớp `is-selected` + `aria-current`.
  - `SelectOption` (của `app-select-button`) thêm `count?: number`, hiện "Nhãn · 3".

- [ ] **Step 1: Test:**
  - mỗi variant mới render đúng lớp CSS;
  - `pressed=true` → `aria-pressed="true"`;
  - action-toolbar có action `variant:'ai', placement:'primary'` → nút có lớp ai;
  - `count: 3` → nhãn chứa "(3)";
  - select-button có `count` → "Chờ AI · 3".
- [ ] **Step 2:** FAIL → cài đặt → PASS. Chạy toàn bộ `npm run test` để chắc không feature nào vỡ.
- [ ] **Step 3: Commit** — `git commit -m "feat(shared-ui): ai and outline variants, badge dot, alert actions slot, card highlight"`

### Task S2: Shared UI — component nhỏ mới

**Files:**
- Create:
  - `shared/ui/data-display/chip/*`;
  - `shared/ui/feedback/progress-meter/*`;
  - `shared/ui/data-display/stacked-text/*`;
  - `shared/ui/data-display/selectable-list/*`;
  - mỗi cái có `.spec.ts` và `.stories.ts`.
- Modify: `shared/shared.module.ts` (declare + export), `src/app/core/i18n/shared*.json` (key `shared.chip.remove`, `shared.progress.*`).

**Interfaces:**
- Produces:
  - `<app-chip [label] [icon] [count] [variant] [dot] [href|routerLink] [interactive] [removable] [disabled] [disabledReason] (chipClick) (remove)>`, với `variant`: `default|info|success|warning|danger|muted|ai|link`:
    - `interactive` → `<button>`; có `routerLink` → `<a>`; còn lại → `<span>`;
    - `removable` → nút × có `aria-label`;
    - `disabled` → `aria-disabled` + tooltip `disabledReason`;
    - icon ↗ khi `variant` là `link`.
  - `<app-progress-meter [value] [max] [label] [showValue] [tone] [size]="'xs'|'sm'" [indeterminate]>`:
    - `role="progressbar"`, `aria-valuenow/min/max`, `aria-valuetext` = label;
    - dùng cho ô bảng, thẻ chỉ số, khối tải lịch sử.
  - `<app-stacked-text [primary] [secondary] [link] [queryParams] [primaryTone] [secondaryTone] [mono]>`: dòng chính (link nếu có) và dòng phụ nhỏ. Dùng cho "SELL_RES_REJECT / SELL · v6", "run_8f2 / 2 giờ trước".
  - `<app-selectable-list [items] [selectedKey] [itemKey] [itemTemplate] [ariaLabel] (select)>`:
    - `role="listbox"`, phím ↑/↓/Enter;
    - mỗi item bọc trong `app-card [interactive] [selected]`.

- [ ] **Step 1: Test:**
  - chip `removable` bấm × → `remove` phát, `chipClick` không phát;
  - chip `disabled` → bấm không phát và có `aria-disabled`;
  - progress `value=40,max=87` → `aria-valuenow=40`, độ rộng 46%;
  - stacked-text có `link` → render `<a>`;
  - selectable-list ↓ rồi Enter → `select` với item thứ hai.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(shared-ui): chip, progress meter, stacked text, selectable list"`

### Task S3: Shared UI — bố cục: split layout, header, tabs, thẻ chỉ số

**Files:**
- Create: `shared/ui/layout/split-layout/*` (+ spec, story)
- Modify:
  - `shared/ui/layout/page-header/page-header.component.{ts,html,css}`;
  - `shared/ui/layout/page-shell/page-shell.component.{ts,html}`;
  - `shared/ui/primitives/tabs/tabs.component.{ts,html,css}`;
  - `shared/ui/data-display/summary-metric-card/summary-metric-card.component.{ts,html,css}`.
- Test: các spec tương ứng.

**Interfaces:**
- Produces:
  - `<app-split-layout [asideWidth]="'sm'|'md'|'lg'|'half'|'two-thirds'" [breakpoint]="'lg'|'xl'" [stickyAside] [asideFirst]>` với slot `[split-main]` và `[split-aside]`:
    - dưới `breakpoint` thì xếp chồng; trang tự quyết định đưa phần aside vào `app-drawer`;
    - lắng nghe `BreakpointObserver` và phát `(wideChange)` để page biết đang ở chế độ nào.
  - `app-page-header` / `app-page-shell`:
    - `@Input() statuses: PageHeaderStatus[] = []` (giữ `status` cũ);
    - slot `[page-meta]` (dòng meta dưới tiêu đề), `[page-header-extra]` (tag và badge cạnh nút);
    - `@Input() headerVariant: 'plain'|'card'` để bọc header, hàng check và thẻ chỉ số trong một khung;
    - slot `[page-header-below]` nằm trong khung đó;
    - CSS chuyển sang mobile-first (sửa `page-header.component.css:59`).
  - `app-tabs`:
    - `AppTabItem` thêm `count?`, `id?`;
    - `role="tab"` có `id`, `aria-controls`, `tabindex` roving, phím ←/→/Home/End, `aria-disabled`;
    - mobile: một hàng cuộn ngang thay cho `flex-wrap: wrap` (`tabs.component.css:8`).
  - `app-summary-metric-card`:
    - `@Input() hint?: string` (dòng "ngưỡng ≥ 15%");
    - `@Input() tone: 'default'|'success'|'danger'|'warning'` (màu giá trị);
    - `@Input() density: 'default'|'compact'`;
    - slot `[metric-footer]` (đặt `app-progress-meter`, chip, nút).

- [ ] **Step 1: Test:**
  - split-layout ở 1280px → hai cột, aside `position: sticky`; ở 1024px → xếp chồng và `wideChange(false)`;
  - header có 3 `statuses` → 3 badge;
  - tabs: phím → chuyển focus và phát `valueChange`; `count: 312` → "Lệnh (312)"; tab disabled có `aria-disabled="true"`;
  - metric card `tone='danger'` → lớp danger; `hint` hiện dưới giá trị.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Toàn bộ `npm run test` PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(shared-ui): split layout, multi-status header, accessible tabs with counts, metric hint and tone"`

### Task S4: Shared UI — bảng, bộ lọc, drawer, key-value, menu

**Files:**
- Modify:
  - `shared/ui/patterns/table/models/table-config.model.ts`;
  - `shared/ui/patterns/table/component/table/table.{ts,html,css}`;
  - `shared/ui/layout/filter-panel/filter-panel.component.{ts,html,css}`;
  - `shared/ui/overlay/drawer/drawer.component.{ts,html,css}`;
  - `shared/ui/data-display/key-value-list/key-value-list.component.{ts,html,css}`;
  - `app-shell/navigation/side-menu/side-menu.component.{ts,html}`.
- Create: `app-shell/navigation/menu-badge.service.ts`
- Test: spec tương ứng, `table.stories.ts`, `e2e/shared-ui-tradebot.spec.ts` (story hoặc trang demo ở 375px và 1440px).

**Interfaces:**
- Produces:
  - `app-table`. **Không** thêm kiểu cột nghiệp vụ. Ô phức tạp dùng `custom` + component lá.
    - `TableColumn.tone?: (row, value) => 'danger'|'warning'|'success'|'muted'|null`.
    - `TableColumn.stopRowClick?: boolean`: bọc ô trong vùng chặn lan sự kiện, cho ô có link hoặc nút riêng.
    - `TableColumn.hideBelow?: 'sm'|'md'|'lg'`.
    - `TableColumn.mono?: boolean`.
    - `TableConfig.rowClass?: (row) => 'is-highlight'|'is-danger'|'is-warning'|'is-new'|null`.
    - `TableConfig.selection.max?: number`: đủ thì vô hiệu các checkbox còn lại.
    - `TableConfig.rowAriaLabel?: (row) => string`.
    - `TableConfig.mobileLayout?: 'scroll'|'cards'`: `cards` dưới 768px biến mỗi dòng thành thẻ, chỉ gồm cột có `mobilePriority` 1–3.
    - `@Input() activeRowKey`: dòng có `aria-current="true"` + nền chọn.
    - Slot `[table-footer-start]`.
    - `track rowKey(row)` thay cho `track $index` (`table.html:253`).
    - Dòng có `keydown.space`.
    - CSS mobile-first (sửa `table.css:102`).
  - `app-filter-panel`:
    - `@Input() mode: 'manual'|'auto'`: `auto` ẩn Áp dụng/Đặt lại/Xoá và phát `apply` sau `searchDebounceMs`;
    - `@Input() layout: 'grid'|'inline'`; field có `width?: 'xs'|'sm'|'md'|'lg'`;
    - `FilterPanelType` thêm `'checkbox'` (`app-check-box`), `'toggle-group'` (`app-select-button multiple` có `count`) và `'checkbox-group'`;
    - `FilterPanelOption.count?`;
    - slot `[filter-actions]`;
    - CSS mobile-first (sửa `filter-panel.component.css:65`).
  - `app-drawer`:
    - `DrawerSize` thêm `'wide'` = `min(100vw, max(60vw, 56rem))`;
    - `DrawerSide` thêm `'bottom'`;
    - `@Input() modal = true` (`false` thì không backdrop, không trap focus);
    - slot `[drawer-actions]` cạnh nút đóng;
    - `aria-labelledby`;
    - CSS mobile-first (sửa `drawer.component.css:126`).
  - `app-key-value-list`:
    - `KeyValueItem` thêm `tone?`, `mono?`, `link?`;
    - `@Input() valueAlign: 'start'|'end'`, `@Input() density`;
    - `track $index`.
  - Menu:
    - `AppMenuItem.badgeSource?: string`;
    - `MenuBadgeService.register(source, Signal<number|null>)`; side-menu đọc signal, ẩn badge khi 0 hoặc null.

- [ ] **Step 1: Test:**
  - table:
    - `rowClass` trả `is-danger` → dòng có lớp;
    - `selection.max=2` → chọn dòng thứ ba bị chặn;
    - bấm link trong cột `stopRowClick` → `rowClick` không phát;
    - `activeRowKey` → `aria-current`;
    - `mobileLayout='cards'` ở 375px → có thẻ, không có `<table>` cuộn ngang;
  - filter `mode='auto'` → không có nút Áp dụng; đổi giá trị → `apply` sau debounce;
  - `toggle-group` → emit mảng giá trị;
  - drawer `modal=false` → không có backdrop, focus không bị khoá; `size='wide'` ở 1440px rộng ≥ 864px;
  - key-value `valueAlign='end'`;
  - menu badge signal 3 → "3", 0 → ẩn.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Toàn bộ `npm run test` + `npm run e2e` của các feature cũ PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(shared-ui): table row hooks and mobile cards, auto filter panel, non-modal drawer, kv tone, menu badges"`

### Task 3: Tầng API, model, mapper và mock

**Files:**
- Create: `api/trade-bot-http.ts`, `api/{setups,runs,reviews,threads,notes,charts,ai-jobs}-api.service.ts`, `models/*.{dto,model,mapper}.ts`, `testing/{mock-data.ts,trade-bot-mock.interceptor.ts}`
- Test: `api/*.spec.ts` (dùng `HttpTestingController`), `models/*.mapper.spec.ts`, `testing/trade-bot-mock.interceptor.spec.ts`

**Interfaces:**
- Produces:
  - `TradeBotHttp`:
    - `get<T>(base: 'read'|'admin', path, params?): Observable<T>` bỏ envelope và trả `data`; `post`, `patch`, `delete` tương tự;
    - `page<T, M>(…, map: (d: T) => M): Observable<Page<M>>`, với `Page<M> = {items: M[], page: number, size: number, totalElements: number, totalPages: number, counts?: Record<string, number>}`.
    - Lỗi: ném lại `HttpErrorResponse`; `TradeBotApiError.from(err)` trả `{status, errorCode, errorMessage, data}`.
  - API service (path tính từ `/v1`):
    - `SetupsApi`:
      - `summary(q: SetupSummaryQuery)` → `GET /setups/summary` (API-001, kèm `metadata.counts`);
      - `versions(code)` → `GET /setups/{code}/versions`;
      - `version(code, v)`;
      - `liveVsBacktest(code)` (kèm `series`, `metrics[].assessment`);
      - `create(spec)`, `validate(spec)`;
      - `approve(code, v, {runId, reason})` → `POST /setups/{code}/versions/{v}/approve`;
      - `disable(code, {reason})`.
    - `RunsApi`:
      - `get(id)`;
      - `list(q: RunListQuery)` → `GET /runs`;
      - `trades(id, q: TradeQuery)` → `GET /runs/{id}/trades`, với `size ≤ 500`;
      - `lossAnalysis(id, dims[])`;
      - `createReport(id)` → `{reportId}`; `reportHtmlUrl(reportId)`.
    - `ReviewsApi`: `list(runId)`, `latest(runId)`.
    - `ThreadsApi`:
      - `list(q)` (kèm `counts` theo trạng thái), `get(id)`, `create({runId, anchor, body})`;
      - `reply(id, body)`, `resolve(id, conclusion)`, `reopen(id)`;
      - `awaitingAi()`.
    - `NotesApi`: `list(code)`, `update(code, id, conclusion)`, `remove(code, id)`.
    - `ChartsApi`: `candles(q)`, `indicators(q)`, `overlays(q)`, `signals(q)` (API-010).
    - `AiJobsApi`: `create({type, target, note?})`, `list(q)`, `get(id)`, `stop(id)`, `log(id, page)`.
  - Model cho UI (camelCase, ngày là `DateTime` của luxon):
    - `SetupSummaryRow` (kèm `latestRun.progressPct?`), `RunDetail`, `Trade`, `Review` (`sections: {strengths, weaknesses, lossCauses, suggestions}: ReviewItem[]`), `ReviewItem {id, text, evidence: Evidence[]}`;
    - `Evidence {type, label, count?, params}`;
    - `Thread {id, runId, setupCode, setupVersion, anchor: Anchor, status: ThreadStatus, messages: ThreadMessage[], updatedAt}`;
    - `ThreadMessage {author: 'USER'|'AI', body, createdAt, assessment?: {supporting: EvidencePoint[], opposing: EvidencePoint[]}}`;
    - `Anchor {type: AnchorType, ref}`;
    - `AiJob {id, type, status, targetKey, target, usage: {calls, backtests, elapsedMs}, limits: {calls, backtests, timeoutMs}, startedAt?, finishedAt?, lastStep?, createdBy, playbook?, note?, resultLinks, errorMessage?}`;
    - `AiJobCall {seq, at, method, path, summary, status, durationMs, rejected?: {code, reason}}`;
    - `LiveVsBacktest {approvedRunId, approvedVersion, since, metrics: {key, backtest, live, assessment}[], series: {month, liveR, expectedR}[]}`.
  - Enum dạng `as const` + union: `SetupStatus`, `RunMode`, `RunStatus`, `ThreadStatus` (`AWAITING_AI`, `AI_REPLIED`, `RESOLVED`), `AiJobType`, `AiJobStatus`, `EvidenceType`, `AnchorType`, `LiveAssessment`.
  - `mockData` (theo đúng hợp đồng API-001…017 và các API bổ sung) và `TradeBotMockInterceptor` (đăng ký trong `TradeBotModule` khi `environment.tradeBotMock`). Dữ liệu mock dùng **đúng số liệu trên mockup png** để `/design-review` so được.

- [ ] **Step 1: Test**
  - `trade-bot-http.spec.ts`: envelope thành công → trả `data`. Trang có `currentPage: 0` → `page: 0`. Lỗi 400 → `TradeBotApiError` có `errorCode = 'TRADE_BOT_RULE_VALIDATION_FAILED'` và `data.errors[0].field`.
  - Mỗi API service có ít nhất một test kiểm URL, method và query, ví dụ `trades('run_1', {exitReason: 'SL', year: 2024, page: 0, size: 50})` gọi `GET {tradeBotUrl}/runs/run_1/trades?exitReason=SL&year=2024&page=0&size=50`, còn `size: 600` thì bị giới hạn về 500.
  - Mapper: DTO → model và ngược lại, kể cả trường thiếu (`count`, `assessment`, `series`, `counts`).
  - Mock: `POST /ai-jobs` → 202 `QUEUED`, sau 1 s `GET` trả `RUNNING`, sau 4 s trả `SUCCEEDED` (dùng `vi.useFakeTimers()`); tạo lần hai cùng target khi còn chạy → 409 có `data.jobId`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): api layer, models, mappers and contract mocks"`

### Task 4: STOMP realtime và dự phòng polling (API-011, API-017, PERF-002)

**Files:**
- Create: `api/stomp/trade-bot-stomp.service.ts`
- Test: `api/stomp/trade-bot-stomp.service.spec.ts`

**Interfaces:**
- Consumes: `KeycloakService` (lấy token mới cho header `Authorization` trong `connectHeaders` mỗi lần `beforeConnect`).
- Produces:
  - `TradeBotStompService` (providedIn root):
    - `connected: Signal<boolean>`;
    - `fallback: Signal<boolean>` (true khi mất kết nối quá 5 s);
    - `watch<T>(topic: string): Observable<T>`: dùng chung một subscription cho mỗi topic, tự đăng ký lại khi nối lại, huỷ khi không còn subscriber.
  - Topic: `/topic/candles.live.{instrumentId}`, `/topic/signals`, `/topic/ai-jobs`, `/topic/ai-jobs.{jobId}`.
  - Client có `reconnectDelay` 5000 và heartbeat 10000/10000.

- [ ] **Step 1: Test** (giả lập `Client` của `@stomp/stompjs` bằng lớp fake qua injection token `STOMP_CLIENT_FACTORY`):
  - hai lần `watch('/topic/signals')` → chỉ một `subscribe`;
  - huỷ cả hai → `unsubscribe`;
  - mất kết nối 5 s → `fallback() === true`;
  - nối lại → `fallback() === false` và topic được đăng ký lại đúng một lần;
  - `beforeConnect` gắn token mới.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): shared stomp client with resubscribe and fallback flag"`

### Task 5: Store `aiJobs` và nhóm component AI job (REQ-060, REQ-063)

**Mockup:** [RunReport.png](../specs/tradebot/dev-tool-web/mockups/png/RunReport.png) (nút "✦ Review lại", chip "● AI đang trả lời · 9/80 lời gọi" + "Dừng") · [Discussions.png](../specs/tradebot/dev-tool-web/mockups/png/Discussions.png) · [AiJobLog.png](../specs/tradebot/dev-tool-web/mockups/png/AiJobLog.png)

**Files:**
- Create: `stores/ai-jobs.store.ts`, `models/ai-job.vm.ts`, `components/ai-job/{ai-job-button,ai-job-status-chip,ai-job-popover}/*` (+ `.stories.ts` cho chip)
- Test: `stores/ai-jobs.store.spec.ts`, `models/ai-job.vm.spec.ts`, các `*.spec.ts` của component

**Interfaces:**
- Consumes: `AiJobsApi`, `TradeBotStompService`, `ToastService`, `ConfirmDialogService`, `PermissionService`, `MenuBadgeService`.
- Produces:
  - `AiJobsStore`:
    - `jobFor(targetKey: string): Signal<AiJob | null>`;
    - `start(type, target, note?): Promise<AiJob>` (409 → `get(data.jobId)`, rồi gắn vào target, không hiện toast lỗi);
    - `stop(jobId)`;
    - `track(jobId)`;
    - `runningCount: Signal<number>` (đăng ký với `MenuBadgeService` nguồn `tradeBot.aiJobs`);
    - `onFinished: Observable<AiJob>`.
  - Cập nhật qua `/topic/ai-jobs` và `/topic/ai-jobs.{id}`. Khi `stomp.fallback()` thì polling `GET /ai-jobs/{id}` mỗi 5 s cho mọi job chưa kết thúc.
  - `targetKey(type, target)` dựng giống backend: `REVIEW_RUN:{runId}`, `REPLY_THREADS:{threadIds sorted joined ','}` hoặc `REPLY_THREADS:ALL_AWAITING`, `COMPARE_RUNS:{runA}:{runB}`, `DRAFT_RULE:{kind}:{hash(description)}`, `EXPLORE_IDEA:{hash(idea)}`. Phải đối chiếu với `AiJobTargetKey` của backend P3 Task 4; khác thì sửa theo backend.
  - `ai-job.vm.ts`:
    - `jobChipVm(job): {label, variant, dot, usageText}` → ví dụ "AI đang trả lời · 9/80 lời gọi" hoặc "12/60 lời gọi · 3/20 backtest";
    - `jobStatusVariant(status)`.
  - Khi job xong:
    - `SUCCEEDED` → toast thành công kèm liên kết lấy từ `resultLinks[0]`;
    - `FAILED`/`TIMED_OUT` → toast lỗi với `errorMessage` và liên kết `/trade-bot/ai-jobs/{id}`.
  - Component lá:
    - `<tb-ai-job-status-chip [job] [compact] (open)>`: bọc `app-chip variant="ai" dot`, nhãn từ `jobChipVm`; bấm phát `open`.
    - `<tb-ai-job-popover [job] [canStop] (stop) (viewLog)>`: nội dung popover (`app-base-popup`): loại, người tạo, bắt đầu, `lastStep`, nút **Dừng** (`destructive-outline`) và liên kết **Xem agent đã làm gì**.
  - Component khung:
    - `<tb-ai-job-button [type] [target] [labelKey] [count] [note] [showStopInline]>`:
      - nối `AiJobsStore`; ẩn nếu thiếu quyền (`REVIEW_RUN`/`REPLY_THREADS`/`COMPARE_RUNS` cần `TRADE_BOT_RUNTIME_OPERATE`; `DRAFT_RULE`/`EXPLORE_IDEA` cần `TRADE_BOT_CONFIG_WRITE`);
      - chưa có job → `app-button variant="ai"` (có `count` thì nhãn "(3)");
      - có job `QUEUED`/`RUNNING` → `tb-ai-job-status-chip`; với `showStopInline` thì thêm nút **Dừng** cạnh chip (như thẻ luồng trên mockup);
      - bấm chip → mở `tb-ai-job-popover`; Dừng → `ConfirmDialogService` → `store.stop`.

- [ ] **Step 1: Test**
  - Store:
    - một target chỉ có một job;
    - 409 → `jobFor` trả job có sẵn và không gọi `ToastService.error`;
    - STOMP STATUS `SUCCEEDED` → `onFinished` phát và có toast kèm liên kết;
    - `fallback` true → `get` được gọi mỗi 5 s, job kết thúc thì dừng;
    - `runningCount` đúng.
  - `jobChipVm`: `{calls: 9, limits.calls: 80, type: REPLY_THREADS}` → "AI đang trả lời · 9/80 lời gọi".
  - Button: VIEWER → không render; có job RUNNING → render chip; `showStopInline` → có nút Dừng; nút có lớp `ai`.
  - Chip: dừng → xác nhận → `stop` được gọi; chip chỉ đổi sang `STOPPED` khi server trả về.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Story cho chip ở cả 6 trạng thái.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): ai job store, button, status chip and popover"`

### Task 6: Component lá dùng chung của feature

**Mockup:** tag check ✓/✕ và thẻ chỉ số ([RunReport.png](../specs/tradebot/dev-tool-web/mockups/png/RunReport.png)), chip bằng chứng ↗, chip lọc "Lọc: … ×" ([TradeDrawer.png](../specs/tradebot/dev-tool-web/mockups/png/TradeDrawer.png)), nút khung M15/H1/H4/D1, chú giải chart.

**Files:**
- Create:
  - `components/common/{verdict-tag,check-chip,check-chip-row,failed-check-text,metric-strip,metric-delta,evidence-chip,md-text,chart-legend,timeframe-switch,active-filter-chips}/*`;
  - `components/rule/rule-tree-view/*`;
  - `models/{evidence-navigation,markdown-lite,verdict.vm,metric.vm}.ts`;
  - `.stories.ts` cho `verdict-tag`, `check-chip-row`, `evidence-chip`, `rule-tree-view`, `metric-strip`.
- Test: các `*.spec.ts` tương ứng.

**Interfaces:**
- Produces:
  - `verdict.vm.ts`:
    - `checkVm(check): {label, pass, text}` → "Thụt vốn 24.3% ≤ 20%", với nhãn i18n `tradeBot.check.{name}`;
    - `failedChecksText(checks)` → "Thụt vốn 24.3% > 20%".
  - `<tb-verdict-tag [pass] [running]>`: `app-badge` ĐẠT (success) / KHÔNG ĐẠT (danger) / Đang chạy (info), kèm icon ✓/✕.
  - `<tb-check-chip [check]>`: `app-chip` có ✓ (success) hoặc ✕ (danger).
  - `<tb-check-chip-row [checks]>`: hàng `tb-check-chip` tự xuống dòng; mobile hiện 3 chip đầu kèm chip "+n".
  - `<tb-failed-check-text [checks]>`: dòng chữ đỏ gồm các check trượt nối bằng " · ".
  - `metric.vm.ts`: `MetricVm {key, labelKey, value, format, suffix?, hint?, tone?}`, `metricTone(key, value, threshold)`.
  - `<tb-metric-strip [metrics: MetricVm[]] [density]>`: `app-responsive-grid` (2 cột mobile, 3 cột md, 6 cột xl) gồm các `app-summary-metric-card` có `hint`, `tone`.
  - `<tb-metric-delta [value] [baseline] [betterWhen]="'higher'|'lower'" [format] [unit]>`.
  - `evidenceTarget(e: Evidence, runId: string): EvidenceTarget | null` trả về:
    - `{kind:'tab', tab:'trades', query}`;
    - `{kind:'tab', tab:'loss', highlight:{dimension,bucket}}`;
    - `{kind:'trade', instrumentId, tradeNo}`;
    - `{kind:'tab', tab:'metrics', highlight:{windowIndex}}`;
    - `{kind:'tab', tab:'instruments', highlight:{instrumentId}}`;
    - `{kind:'route', commands:['/trade-bot/chart'], query:{instrumentId, tf, from, to, runId}}`.
    - Trả `null` nếu type lạ hoặc thiếu param bắt buộc.
  - `<tb-evidence-chip [evidence] [runId] (navigate)>`:
    - `app-chip variant="link" interactive`, nhãn `label` (kèm `· {count} lệnh` nếu có);
    - target `null` → `disabled` + `disabledReason` `tradeBot.evidence.unavailable`.
  - `parseMarkdownLite(src: string): MdBlock[]`, với `MdBlock = {kind:'p'|'ul'|'ol'|'code', …}` và inline `{kind:'text'|'strong'|'em'|'code'|'link', text, href?}`. Link chỉ giữ khi `href` bắt đầu bằng `/trade-bot/`; còn lại thành `text`.
  - `<tb-md-text [source]>` render cây bằng `@switch` và `routerLink`.
  - `<tb-rule-tree-view [spec]>`: cây node, alias, khung, tham số, chỉ đọc, dùng `role="tree"` và `aria-level`; chữ monospace như mockup Rules.
  - `<tb-chart-legend [items: {swatch: 'band'|'line'|'dashed'|'marker', tone, labelKey}[]]>`: hàng chú giải dưới chart ("Vùng vàng: kháng cự · Vùng xanh: MFE…").
  - `<tb-timeframe-switch [value] [options]="['M15','H1','H4','D1']" (valueChange)>`: `app-select-button` cỡ nhỏ.
  - `<tb-active-filter-chips [filters: {key, labelKey, value}[]] [total] (remove)>`: các `app-chip removable` "Lọc: mfeBeforeLoss ≥ 0.5R ×" và một `app-badge` "64 lệnh".

- [ ] **Step 1: Test**
  - `evidence-navigation.spec.ts`: mỗi hàng của bảng REQ-022 cho đúng target; `LOSS_GROUP` thiếu `bucket` → `null`; type `FOO` → `null`.
  - `markdown-lite.spec.ts`:
    - `'**a** _b_ `c`'` → strong, em, code;
    - `'<img src=x onerror=alert(1)>'` → một `text` giữ nguyên chuỗi;
    - `'[x](javascript:alert(1))'` và `'[x](https://evil.com)'` → `text`;
    - `'[r](/trade-bot/runs/run_1)'` → `link`.
  - `md-text.component.spec.ts`: DOM không có `<img>`; template không chứa `[innerHTML]`.
  - `verdict.vm.spec.ts`: check `maxDrawdownPct` 24.3 > 20 → `pass=false`, text "Thụt vốn 24.3% ≤ 20%" (dấu là điều kiện đạt, theo mockup).
  - `check-chip-row`: 6 check, 1 trượt → 6 chip, 1 danger.
  - `metric-delta`: `betterWhen='lower'`, value 18, baseline 24 → lớp tốt.
  - `metric-strip` ở 375px → 2 cột.
  - `active-filter-chips`: bấm × → `remove(key)`.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Thêm story.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): small shared feature components for verdict, checks, metrics, evidence, markdown and chart legend"`

### Task 7: Danh sách setup (REQ-010, REQ-062, PERF-001, PERF-005)

**Mockup:** [Main.png](../specs/tradebot/dev-tool-web/mockups/png/Main.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Main.dc.html))

**Files:**
- Create: `stores/setups.store.ts`, `models/setup-row.vm.ts`, `components/setup/{setup-cell,latest-run-cell,live30-cell}/*`, `pages/setups-list/*`
- Test: `stores/setups.store.spec.ts`, `models/setup-row.vm.spec.ts`, spec của 3 cell, `pages/setups-list/setups-list.component.spec.ts`

**Interfaces:**
- Consumes: `SetupsApi.summary`, `ThreadsApi.awaitingAi`, `AiJobsStore`.
- Produces:
  - `SetupsStore`:
    - `query: WritableSignal<SetupSummaryQuery>` (`status, verdict, side, awaitingAi, q, page, size=20`);
    - `rows`, `total`, `counts` (`approved`, `awaitingAiThreads`), `loading`, `error`, `load()`.
    - Query đồng bộ với query string (`?status=&verdict=&side=&awaitingAi=&q=&page=`).
  - Component lá (ô bảng):
    - `<tb-setup-cell [row]>`: `app-stacked-text` gồm mã (link `/trade-bot/setups/{code}`) và dòng phụ "SELL · v6".
    - `<tb-latest-run-cell [run] (openRun)>`:
      - dòng 1: `tb-verdict-tag` (Đạt / Không đạt / Đang chạy), `runId`, `tbRelativeTime` hoặc "41%" khi đang chạy;
      - dòng 2: `tb-failed-check-text`.
    - `<tb-live30-cell [live]>`: "14 · +3.2R", hoặc "—" khi không có.
  - Trang (page ghép):
    - `app-page-shell`:
      - `title`, `subtitle` theo mockup;
      - `[page-header-extra]` có `app-badge` success "{approved} đang chạy thật" và `app-badge` warning "{n} luồng chờ AI";
      - `[page-actions]` có `tb-ai-job-button` `REPLY_THREADS {scope:'ALL_AWAITING'}` kèm `count`, chỉ hiện khi N > 0.
    - `[page-toolbar]`: `app-filter-panel mode="auto" layout="inline"` gồm:
      - Tìm mã (`text`, `md`);
      - Trạng thái, Kết luận, Hướng (`select`, `sm`);
      - "Có luồng chờ AI" (`checkbox`).
    - `app-table`:
      - cột Setup (`custom` → `tb-setup-cell`, `stopRowClick`), Trạng thái (`badge`), Lần chạy mới nhất (`custom` → `tb-latest-run-cell`, `stopRowClick`);
      - cột CAGR, Thụt vốn, Coin có lãi (`percent`, phải), Lệnh (`number`), Tín hiệu 30 ngày (`custom` → `tb-live30-cell`), Chờ AI (`formatter` → "2 chờ" / "—");
      - `mobileLayout: 'cards'` với `mobilePriority`: Setup 1, Lần chạy 2, Chờ AI 3;
      - chân bảng "6 setup" ở trái, "Trang 1 / 1" ở phải.
    - Bấm dòng → `/trade-bot/setups/{code}`; bấm ô lần chạy → `/trade-bot/runs/{runId}`.
    - Trạng thái rỗng: `app-empty-state` có nút `EXPLORE_IDEA` (P5 cung cấp dialog; P4 dẫn sang `/trade-bot/experiments`).

- [ ] **Step 1: Test**
  - Store: đổi bộ lọc → `page` về 0 và gọi API đúng query; `counts` được map.
  - VM / cell:
    - run RUNNING 41% → tag "Đang chạy" + "41%";
    - 2 check trượt → dòng đỏ nối " · ".
  - Trang:
    - N=0 → không có nút AI; N=3 → nhãn chứa "(3)";
    - bấm ô lần chạy → điều hướng tới report, không tới chi tiết;
    - dữ liệu rỗng → empty state;
    - lỗi API → `app-error-state` có nút thử lại;
    - 375px → bảng dạng thẻ.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): setups list page"`

### Task 8: Chi tiết setup, trình sửa JSON, duyệt và tắt (REQ-011, REQ-024, REQ-030, REQ-040)

**Mockup:** [SetupDetail.png](../specs/tradebot/dev-tool-web/mockups/png/SetupDetail.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/SetupDetail.dc.html))

**Files:**
- Create:
  - `stores/setup-detail.store.ts`, `models/{run-row,live-vs-backtest}.vm.ts`;
  - `pages/setup-detail/setup-detail.component.*` (page ghép);
  - `pages/setup-detail/tabs/{overview-tab,runs-tab,config-tab,signals-tab,notes-tab}/*`;
  - `pages/setup-detail/panels/{live-vs-backtest-panel,notes-preview-panel,recent-runs-panel}/*`;
  - `components/setup/{note-item,approve-setup-dialog}/*`, `components/run/run-ref-cell/*`;
  - `components/rule/json-config-editor/*` (tách nhỏ: `json-editor-core`, `json-editor-side`, `models/json-path-locate.ts`).
- Test: spec cho store, vm, từng panel, `note-item`, `run-ref-cell`, `approve-setup-dialog`, `json-config-editor`, `json-path-locate`, page.

**Interfaces:**
- Consumes: `SetupsApi`, `RunsApi.list`, `NotesApi`, `tb-rule-tree-view`, `tb-verdict-tag`, `tb-metric-strip`, `tb-equity-chart`.
- Produces:
  - `SetupDetailStore`:
    - `code`, `versions`, `selectedVersion`, `approvedRun`, `liveVsBacktest`, `runs: Page<RunRow>`, `notes`;
    - `approve(v, runId, reason)`, `disable(reason)`, `createDraft(spec): Promise<{code, version}>`.
  - Header (page):
    - `app-page-shell` có breadcrumb "Setup / {code}";
    - `statuses`: "Đã duyệt v5" (success), "Mới nhất v6 · nháp" (default), "SELL" (danger) hoặc "BUY" (success);
    - `subtitle` là mô tả setup;
    - `[page-actions]`: **Tắt setup** (`secondary`) và **Duyệt phiên bản…** (`primary`), chỉ hiện với `TRADE_BOT_CONFIG_WRITE`.
  - `app-tabs` có `count`: Tổng quan, Các lần chạy (14), Cấu hình, Tín hiệu, Ghi chú (4). Tab giữ trên `?tab=overview|runs|config|signals|notes`.
  - **Tab Tổng quan** (`overview-tab` ghép ba panel, đúng mockup):
    - `tb-metric-strip` 6 thẻ: CAGR ngoài mẫu, Thụt vốn, Coin có lãi (kèm `hint` "ngưỡng ≥ 15%"), Lệnh ngoài mẫu (hint "3.5 năm"), Calmar (hint "v5 · run_3ac"), Ổn định tham số (hint "tốt"/"thấp").
    - `app-split-layout asideWidth="md" breakpoint="lg"`:
      - main: `<tb-live-vs-backtest-panel [data]>`, là `app-section-panel` (title "Thật so với backtest (v5 · run_3ac)", `[section-actions]` "từ ngày duyệt 14/11") gồm:
        - `app-table` (Chỉ số, Backtest ngoài mẫu, Tín hiệu thật, Đánh giá `badge`);
        - `tb-equity-chart` hai series (thật: liền, kỳ vọng: nét đứt);
        - `tb-chart-legend`.
      - aside: `<tb-notes-preview-panel [notes] [limit]=3>`, là `app-section-panel` "Ghi chú của bạn" (`[section-actions]` có liên kết "Tất cả" sang `?tab=notes`) gồm các `tb-note-item`.
    - `<tb-recent-runs-panel [runs] (compare)>`, là `app-section-panel` "Các lần chạy gần đây":
      - `[section-actions]` có nút **So sánh 2 lần chạy đã chọn** (bật khi đủ 2);
      - `app-table` dùng `RUN_TABLE_COLUMNS` với `selection: {mode:'multiple', max: 2}`.
  - `RUN_TABLE_COLUMNS` (dùng chung tab Tổng quan, tab Các lần chạy và dialog Duyệt):
    - Run (`custom` → `tb-run-ref-cell`: `app-stacked-text` runId + `tbRelativeTime`);
    - Phiên bản, Chế độ, Kết luận (`custom` → `tb-verdict-tag`);
    - CAGR, Thụt vốn, Coin có lãi, Ổn định TS, Thảo luận ("2 chờ AI", "3 đã chốt", "—").
  - `<tb-note-item [note] [canEdit] (edit) (remove)>`: kết luận + dòng phụ "Chốt 01/12 · từ run_8f2 · nhóm volRegime = HIGH" (liên kết về luồng gốc).
  - **Tab Các lần chạy**: `app-table` phân trang server, cùng cột, chọn hai dòng thì bật **So sánh**, dẫn tới `/trade-bot/runs/compare?a=&b=` (trang thuộc P5).
  - **Tab Tín hiệu** ở P4 là liên kết sang `/trade-bot/signals?setup={code}`; P5 nhúng bảng.
  - **Tab Cấu hình**: `app-select` chọn phiên bản, `app-split-layout` (`app-json-viewer` | `tb-rule-tree-view`), nút **Tạo phiên bản nháp mới** và **So sánh phiên bản** (`app-diff-viewer` trong `app-drawer size="wide"`).
  - **Tab Ghi chú**: danh sách `tb-note-item`, mới nhất trước.
  - `<tb-json-config-editor [value] [kind]="'RULE'|'SETUP'" (valid) (dirtyChange) (save)>`, component khung ghép:
    - `tb-json-editor-core` (CodeMirror `lang-json`, kiểm cú pháp ngay, gạch chân lỗi);
    - `tb-json-editor-side` (`app-validation-summary` + `tb-rule-tree-view` của JSON hợp lệ gần nhất; P5 thêm khối tham số tại con trỏ);
    - bố cục `app-split-layout asideWidth="sm"` (theo mockup Rules: editor nền tối bên trái, khung lỗi/cây bên phải).
    - Kiểm nghiệp vụ bằng `validate`, debounce 800 ms.
    - Lỗi 400 `TRADE_BOT_RULE_VALIDATION_FAILED` có `data.errors[]` → gạch chân theo `field` (`json-path-locate.ts`) và hiện trong summary.
    - **Lưu** luôn gọi `create` (không ghi đè), rồi chuyển sang phiên bản mới.
  - Rời trang khi còn thay đổi: `CanDeactivateFn` `unsavedChangesGuard` hỏi qua `ConfirmDialogService`.
  - `<tb-approve-setup-dialog [code] [version]>`:
    - chỉ liệt kê run theo `RunsApi.list({setupCode, version, mode:'WALK_FORWARD', status:'DONE', pass:true})` và lọc thêm `finishedAt ≥ now-30d`;
    - lý do bắt buộc; hiện trước `liveParams` của run được chọn (`app-key-value-list`);
    - lỗi rào chắn (409/422 có `data.errors[]`) hiện bằng `app-validation-summary` theo từng điều kiện;
    - thành công → toast.
  - **Tắt setup**: dialog nhập lý do (bắt buộc), xác nhận rồi gọi `disable`.
  - Ghi chú: OPERATE sửa/xoá ghi chú của mình (`createdBy === currentUser`), CONFIG_WRITE sửa/xoá mọi ghi chú.

- [ ] **Step 1: Test**
  - `live-vs-backtest.vm`: `assessment LOWER` → badge warning "Thấp hơn"; thiếu `series` → panel ẩn chart, không vỡ.
  - Editor:
    - JSON sai cú pháp → không gọi validate;
    - gõ liên tục 700 ms → chưa gọi; tới 800 ms → gọi một lần;
    - lỗi `{field:'/root/children/1/params/lookback'}` → có gạch chân tại đúng `from/to` và một dòng trong summary;
    - Lưu → `create` (không bao giờ là PUT/PATCH).
  - Dialog duyệt: run 31 ngày tuổi bị loại; thiếu lý do → nút bị vô hiệu; lỗi rào chắn có 2 điều kiện → summary 2 dòng.
  - Recent runs panel: chọn 2 → nút So sánh bật và phát `compare([a,b])`; dòng thứ ba bị chặn.
  - Trang:
    - `?tab=runs` mở đúng tab;
    - VIEWER không thấy Duyệt/Tắt;
    - OPERATOR thấy nút sửa ghi chú của mình nhưng không thấy ở ghi chú của người khác;
    - guard: có thay đổi → hỏi; không thay đổi → đi luôn;
    - 1024px → khung ghi chú nằm dưới bảng.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): setup detail with overview panels, json editor, approval and disable"`

### Task 9: Báo cáo lần chạy — khung, header, polling, tab Chỉ số, Theo coin, Phân tích lệnh thua (REQ-012, PERF-003, PERF-005)

**Mockup:** [RunReport.png](../specs/tradebot/dev-tool-web/mockups/png/RunReport.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/RunReport.dc.html))

**Files:**
- Create:
  - `stores/run-report.store.ts`, `models/run-header.vm.ts`;
  - `components/run/{run-title,run-actions,run-header-card}/*`;
  - `pages/run-report/run-report.component.*`;
  - `pages/run-report/tabs/{metrics-tab,instruments-tab,loss-tab}/*`;
  - `pages/run-report/tabs/loss-tab/loss-group-table/*`, `pages/run-report/tabs/metrics-tab/{yearly-table,window-table,stability-table,exit-reason-table}/*`.
- Modify: `components/chart/equity-chart/*` (nhận nhiều series `{id, label, points, style:'solid'|'dashed', tone}[]` và đường thụt vốn)
- Test: spec cho store, vm, `run-title`, `run-actions`, `run-header-card`, các bảng con, page, `equity-chart`

**Interfaces:**
- Consumes: `RunsApi`, `ReviewsApi`, `ThreadsApi`, `AiJobsStore`, `tb-verdict-tag`, `tb-check-chip-row`, `tb-metric-strip`.
- Produces:
  - `RunReportStore`:
    - `run`, `activeTab`, `highlight`, `lossDims`, `loss`, `instruments`;
    - `startPolling()` / `stopPolling()`: 5 s khi `document.visibilityState === 'visible'`, dừng khi `DONE`/`FAILED`/`CANCELLED` hoặc khi trang bị huỷ;
    - `loadTab(tab)`: chỉ tải khi tab được mở lần đầu, header và Review AI tải trước.
  - Tab giữ trên query `?tab=review|metrics|instruments|trades|loss` cùng `&thread=`, `&highlight=`, `&trade=` và bộ lọc lệnh.
  - `run-header.vm.ts`: `runMetaText(run)` → "Walk-forward 24/6/6 · 01/2020 → 11/2026 · 100 coin · seed 42 · 200 bộ tham số/cửa sổ · xong 2 giờ trước"; `runMetrics(run): MetricVm[]` (ổn định < 0.6 → `tone='warning'`; check trượt → `tone='danger'`).
  - Component lá:
    - `<tb-run-title [run]>`: "SELL_RES_REJECT v6 · run_8f2" + `tb-verdict-tag` + dòng meta + `app-copyable-text` cho runId (chỉ icon copy).
    - `<tb-run-actions [run] [hasReview] [canApprove] (compare) (openChart) (report) (approve) (rereview)>`: `app-action-toolbar` gồm:
      - So sánh với…, Mở trên Chart, Báo cáo HTML (`secondary`);
      - nút AI (`tb-ai-job-button` `REVIEW_RUN`, nhãn **AI review** hoặc **Review lại**);
      - **Duyệt** (`primary`, chỉ hiện khi đủ điều kiện).
      - Dưới 1024px: So sánh / Chart / HTML chuyển vào `placement: 'more'`.
  - Component khung `<tb-run-header-card [run]>`: `app-card` ghép `tb-run-title`, `tb-run-actions`, `tb-check-chip-row`, `tb-metric-strip density="compact"`. `QUEUED`/`RUNNING` → thêm `app-realtime-progress-bar`; `FAILED` → `app-error-state`.
  - Trang:
    - breadcrumb "Setup / {code} / {runId}";
    - `tb-run-header-card`;
    - `app-split-layout breakpoint="xl" asideWidth="md" stickyAside`:
      - main: `app-tabs` (Review AI, Chỉ số, Theo coin, Lệnh (`count` = totalTrades), Phân tích lệnh thua; tab bị khoá khi chưa `DONE`) và nội dung tab;
      - aside: chỗ đặt `tb-thread-panel` (Task 12).
    - < 1280px: nút "Thảo luận (N)" trong `[page-actions]`, mở `app-drawer size="md"` (mobile `full`) chứa cùng `tb-thread-panel`.
  - Tab Chỉ số: ghép `tb-equity-chart` (vốn + thụt vốn), `tb-yearly-table`, `tb-window-table` (`rowClass` → `is-highlight` cho `highlight.windowIndex`), `tb-stability-table` (CV), `tb-exit-reason-table`. Mỗi bảng con là một component lá bọc `app-table`.
  - Tab Theo coin: `app-table` sắp theo tổng R, `rowClass` highlight theo `highlight.instrumentId`; action "Xem lệnh" (sang tab Lệnh với bộ lọc `instrument`) và "Mở trên Chart".
  - Tab Phân tích lệnh thua:
    - `app-filter-panel mode="auto"` chọn chiều (`multi-select`), mặc định `exitReason,htfTrend,volRegime,slAtrBucket,mfeBeforeLoss`;
    - `app-alert` liệt kê "phát hiện nổi bật";
    - mỗi chiều là một `<tb-loss-group-table [dimension] [groups] [highlight] (viewTrades) (comment)>` (`app-section-panel` + `app-table`, `rowClass` `is-warning` cho nhóm kém và `is-highlight` cho nhóm được chỉ tới);
    - action **Xem lệnh** và **Comment** (`RunReportStore.requestComment({type:'LOSS_GROUP', ref:{dimension, bucket}})`).
  - `RunReportStore.pendingComment: Signal<Anchor | null>` và `requestComment(anchor)`: mọi nút Comment ở Task 9, 10 và 11 chỉ đặt signal này. Task 12 cho `tb-thread-panel` đọc nó để mở ô soạn với chỗ gắn sẵn, và mở drawer thảo luận nếu màn hình hẹp.

- [ ] **Step 1: Test**
  - Store (`vi.useFakeTimers()`):
    - RUNNING → gọi lại mỗi 5 s; ẩn tab → dừng; hiện lại → chạy tiếp;
    - chuyển FAILED → dừng polling, `error` có `errorMessage`;
    - `loadTab('loss')` gọi API một lần dù mở tab hai lần.
  - VM: `runMetaText` đúng chuỗi mockup; ổn định 0.55 → warning.
  - `run-actions`:
    - Duyệt chỉ hiện khi đủ 4 điều kiện;
    - nút AI có lớp `ai`;
    - 768px → các nút phụ nằm trong menu "…".
  - Trang:
    - QUEUED → tab có `aria-disabled="true"`;
    - 1280px → panel thảo luận nằm cạnh; 1024px → có nút mở drawer.
  - `loss-group-table`: highlight `volRegime:HIGH` → dòng có `is-highlight` và nhận focus.
  - `equity-chart`: hai series → hai đường, series `dashed` → `lineStyle` nét đứt.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): run report header card, split layout and metrics, instruments, loss tabs"`

### Task 10: Tab Lệnh và khung chi tiết lệnh, phần lõi `trade-chart` (REQ-013, REQ-050)

**Mockup:** [TradeDrawer.png](../specs/tradebot/dev-tool-web/mockups/png/TradeDrawer.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/TradeDrawer.dc.html))

**Files:**
- Create:
  - `pages/run-report/tabs/trades-tab/*`;
  - `components/trade/{trade-detail-header,trade-facts,trade-detail-panel}/*`;
  - `models/{facts-overlay,trade-window,trade-detail.vm}.ts`.
- Modify: `components/chart/trade-chart/*`
- Test: spec cho `trades-tab`, ba component trade, ba file model, `trade-chart`; `trade-chart.stories.ts`, `trade-detail-panel.stories.ts`

**Interfaces:**
- Consumes: `RunsApi.trades`, `ChartsApi.candles`, `ChartsApi.overlays`, `tb-timeframe-switch`, `tb-chart-legend`, `tb-active-filter-chips`.
- Produces:
  - `TradeChartComponent` (selector `tb-trade-chart`, component lá):
    - Input: `candles: Candle[]`, `markers: ChartMarker[]` (`{time, kind:'SIGNAL'|'ENTRY'|'EXIT_TP'|'EXIT_SL'|'EXIT_TIME', side?, text?, ref?}`), `priceLines: PriceLine[]` (`{price, label, kind:'SL'|'TP'|'ENTRY'}`), `bands: PriceBand[]` (`{from, to, top, bottom, label, tone}`), `series: LineOverlay[]` (`{label, points, tone}`), `utc: boolean`, `height`.
    - Output: `markerClick: ChartMarker`, `visibleRangeChange: {from, to}`.
    - Màu lấy từ token CSS `--app-chart-*` đọc bằng `getComputedStyle` và đổi theo theme.
  - `factsToOverlays(facts: Record<string, unknown>): {series, bands}`:
    - key kết thúc bằng `zoneTop` có `zoneBottom` cùng tiền tố → dải;
    - mọi fact là số dạng giá còn lại → đường, nhãn là alias.
    - Danh sách hậu tố giá nằm trong một hằng (`PRICE_FACT_SUFFIXES = ['zoneTop','zoneBottom','ma','level','price','high','low']`).
  - `tradeWindow(trade, tf): {from, to}` = `[signalTime − 100 nến, exitTime + 30 nến]`; `recenter(range, tf)` giữ tâm khi đổi khung.
  - `trade-detail.vm.ts`:
    - `tradeTitle(trade)` → "Lệnh #142 · SOLUSDT · SELL";
    - `tradeMeta(trade)` → "Cửa sổ 5 · tín hiệu 14/03/2025 09:00 · thua −1.00R · giữ 14 nến H1";
    - `factsItems(trade)` / `contextItems(trade): KeyValueItem[]`;
    - `legendItems(overlays)`.
  - Component lá:
    - `<tb-trade-detail-header [title] [meta] [hasPrev] [hasNext] [canComment] (prev) (next) (comment) (close)>`: nút ← Trước, Sau →, **Comment lệnh này** (`primary`), ✕.
    - `<tb-trade-facts [facts] [context]>`: `app-responsive-grid columns=2` gồm hai `app-section-panel density="compact"` ("Facts lúc vào lệnh", "Bối cảnh và kết quả"), mỗi khung một `app-key-value-list valueAlign="end"` (facts `mono`).
  - Component khung `<tb-trade-detail-panel [trade] [tf] [hasPrev] [hasNext] (tfChange) (prev) (next) (comment) (close)>`: ghép `tb-trade-detail-header`, `tb-timeframe-switch`, `tb-trade-chart`, `tb-chart-legend`, `tb-trade-facts`. Tự tải nến và overlay theo `trade` + `tf`.
  - Tab Lệnh (page ghép, đúng mockup):
    - `app-split-layout breakpoint="xl" asideWidth="two-thirds"`:
      - main: khung "run_8f2 / Lệnh" gồm:
        - `tb-active-filter-chips` (bộ lọc từ bằng chứng, nhóm phân tích, `?exitReason=` …) và tổng số lệnh;
        - `app-filter-panel mode="auto"` thu gọn (coin, lý do thoát, cửa sổ, năm, `minR`/`maxR`) để trong `advanced`;
        - `app-table` phân trang server, `density: 'compact'`, `activeRowKey` = lệnh đang mở, cột R `tone` theo dấu;
        - khi chưa mở lệnh: bảng hiện đủ cột REQ-013; khi đã mở lệnh: chỉ giữ #, Coin, Tín hiệu, R, MFE (`hideBelow`/`visible`).
      - aside: `tb-trade-detail-panel` (chỉ hiện khi có `?trade=`).
    - < 1280px: `tb-trade-detail-panel` nằm trong `app-drawer size="full"`.
    - Trước/Sau đi theo bộ lọc hiện tại, có phím ← → (sang trang khi tới biên).
    - **Comment lệnh này** gọi `requestComment({type:'TRADE', ref:{instrumentId, tradeNo}})`.
  - Mở từ bằng chứng `TRADE`: `?trade={instrumentId}:{tradeNo}`.

- [ ] **Step 1: Test**
  - `factsToOverlays({'rej.touch.zoneTop':10,'rej.touch.zoneBottom':9,'trend.ma':9.5,'rsi':40})` → 1 dải `rej.touch`, 1 đường `trend.ma`, không có `rsi`.
  - `tradeWindow` tính đúng 100/30 nến cho H1; `recenter` sang H4 giữ tâm.
  - `trade-detail.vm`: tiêu đề và meta đúng chuỗi mockup.
  - Header: bấm Sau → `next`; `hasPrev=false` → Trước bị vô hiệu.
  - Tab:
    - `?exitReason=SL&year=2024` → gọi API đúng query; chip lọc hiện và bấm × thì bỏ query;
    - 1440px có `?trade=` → hai cột, dòng đang xem có `aria-current`, không có backdrop;
    - 1024px → drawer full;
    - phím → ở dòng cuối trang 0 → tải trang 1 và mở dòng đầu.
  - Chart: `markerClick` phát `ref`; đổi theme → `applyOptions` được gọi với màu mới.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Story cho trade-chart (marker, dải, đường) và trade-detail-panel.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): trades tab with master-detail trade panel and trade chart"`

### Task 11: Tab Review AI, điều hướng bằng chứng, AI review (REQ-021, REQ-022, REQ-061)

**Mockup:** [RunReport.png](../specs/tradebot/dev-tool-web/mockups/png/RunReport.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/RunReport.dc.html))

**Files:**
- Create:
  - `components/review/{review-version-select,review-summary,review-section,review-item,comment-count-button}/*`;
  - `pages/run-report/tabs/review-tab/*` (khung ghép).
- Modify: `stores/run-report.store.ts` (`navigateEvidence(target)`), `components/run/run-actions/*` (nút AI review/Review lại + dialog ghi chú)
- Test: spec cho 5 component lá, `review-tab`, `run-report.store`

**Interfaces:**
- Consumes: `ReviewsApi`, `evidenceTarget`, `tb-evidence-chip`, `tb-md-text`, `AiJobsStore`, `RunReportStore.requestComment`. Ô đếm số luồng của từng ý nhận input `threadCounts: Record<string, number>`, mặc định `{}`; Task 12 nối input này với `ThreadsStore.countByReviewItem`.
- Produces:
  - Component lá:
    - `<tb-review-version-select [versions] [value] (valueChange)>`: `app-select` "Bản 2 · 1 giờ trước".
    - `<tb-review-summary [source]>`: đoạn tóm tắt qua `tb-md-text`.
    - `<tb-review-section [kind]="'strengths'|'weaknesses'|'lossCauses'|'suggestions'">` + `ng-content`: tiêu đề in hoa có màu theo loại (xanh lá, đỏ, cam, xanh dương; màu lấy từ token).
    - `<tb-review-item [item] [runId] [threadCount] [highlighted] [canComment] (evidence) (comment)>`: `app-card surface="highlight"` khi `highlighted`; gồm `tb-md-text`, hàng `tb-evidence-chip` và `tb-comment-count-button`.
    - `<tb-comment-count-button [count] (pressed)>`: `app-button secondary` "Comment (1)"; count = 0 → nhãn "Comment" (không có "( 0 )"), `aria-label` vẫn đủ.
  - Khung `review-tab`:
    - `app-section-panel` "Review của AI", `[section-actions]` = `tb-review-version-select`;
    - bên trong: `tb-review-summary` rồi bốn `tb-review-section` chứa `tb-review-item`.
    - Ý được chỉ tới qua `?highlight=review:{id}` hoặc từ thread anchor → `highlighted`.
  - Chưa có review → `app-empty-state` + `tb-ai-job-button` `REVIEW_RUN {runId}`. Đang có job → chip + Dừng.
  - Header (`tb-run-actions`):
    - **AI review** khi chưa có review; **Review lại** khi đã có (mở `app-dialog` nhập ghi chú tuỳ chọn rồi gửi `note`);
    - chỉ bật khi run `DONE`.
  - Khi `onFinished` của job `REVIEW_RUN` của run này phát `SUCCEEDED` → tải lại reviews và chọn bản mới nhất.
  - `navigateEvidence`: tab target → đổi `?tab=` + `highlight`, cuộn tới phần tử (`id="hl-…"`) và đặt focus; `trade` → đặt `?trade=`; `route` → `router.navigate`.

- [ ] **Step 1: Test**
  - Bấm chip `LOSS_GROUP {dimension:'volRegime', bucket:'HIGH'}` → URL có `tab=loss&highlight=volRegime:HIGH`, phần tử nhóm có lớp tô nhấn và được focus.
  - `review-item` `highlighted` → card `surface=highlight`; `comment-count-button` count 0 → không có "( 0 )".
  - `review-section` kind `weaknesses` → lớp màu đỏ.
  - Run `RUNNING` → nút AI bị vô hiệu.
  - Mock job `SUCCEEDED` → reviews được tải lại và phiên bản mới được chọn.
  - "Review lại" có ghi chú → `create` nhận `note`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): ai review tab from small review components and evidence navigation"`

### Task 12: Khung thảo luận và Hộp thảo luận (REQ-020, REQ-023, REQ-015, REQ-062, REQ-024)

**Mockup:** [RunReport.png](../specs/tradebot/dev-tool-web/mockups/png/RunReport.png) (cột phải) · [Discussions.png](../specs/tradebot/dev-tool-web/mockups/png/Discussions.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Discussions.dc.html))

**Files:**
- Create:
  - `stores/threads.store.ts`, `models/thread.vm.ts`;
  - `components/thread/{thread-status-filter,thread-anchor-link,thread-message,ai-assessment,thread-actions,thread-card,thread-composer,resolve-thread-dialog,awaiting-footer,thread-panel}/*` (+ `thread-card.stories.ts`, `thread-panel.stories.ts`);
  - `pages/discussions/*`, `pages/discussions/cells/{thread-ai-cell,setup-run-cell}/*`.
- Modify: `pages/run-report/run-report.component.*` (đặt `tb-thread-panel` vào aside/drawer, nối `pendingComment` và `?thread=`), `pages/run-report/tabs/review-tab/*` (nối `threadCounts`)
- Test: spec cho store, vm, từng component, page

**Interfaces:**
- Consumes: `ThreadsApi`, `AiJobsStore`, `MenuBadgeService`, `tb-md-text`, `tb-evidence-chip`, `tb-ai-job-button`.
- Produces:
  - `ThreadsStore`:
    - `forRun(runId)`, `selectedId`, `countByReviewItem: Signal<Record<string, number>>`, `countsByStatus`;
    - `create(anchor, body)`, `reply`, `resolve(id, conclusion)`, `reopen`;
    - `awaitingCount` (đăng ký với `MenuBadgeService` nguồn `tradeBot.discussions`).
  - Sau `reply` thì trạng thái cục bộ về `AWAITING_AI`; luôn lấy lại luồng từ server sau mỗi thao tác.
  - `thread.vm.ts`:
    - `anchorLabel(anchor): {key, params}` cho i18n, ví dụ `LOSS_GROUP` → "Nhóm lệnh: volRegime = HIGH", `TRADE` → "Lệnh #142 · SOLUSDT";
    - `anchorTarget(anchor)` dùng lại `evidenceTarget`;
    - `threadStatusVariant(status)`: `AWAITING_AI` → warning, `AI_REPLIED` → ai, `RESOLVED` → muted;
    - `lastMessagePreview(thread)` → "Bạn: (chưa có trả lời)" / "AI: ủng hộ một phần…".
  - Component lá:
    - `<tb-thread-status-filter [counts] [value] (valueChange)>`: `app-select-button multiple` "Chờ AI · 2 / AI đã trả lời · 1 / Đã chốt · 1".
    - `<tb-thread-anchor-link [anchor] (navigate)>`: "Gắn vào: …", là liên kết bấm được.
    - `<tb-thread-message [message]>`: tác giả (Bạn / AI) + `tbRelativeTime` + `tb-md-text`; tin AI có nền khác (token).
    - `<tb-ai-assessment [assessment] [runId] (evidence)>`: hai khối **Dữ liệu ủng hộ** (xanh) và **Dữ liệu không ủng hộ** (đỏ), mỗi ý kèm `tb-evidence-chip`.
    - `<tb-thread-actions [status] [canOperate] [threadId]>`: `outputs` reply/resolve/reopen; luồng `AWAITING_AI` có `tb-ai-job-button REPLY_THREADS {threadIds:[id]} showStopInline` (thành chip "● AI đang trả lời · 9/80 lời gọi" + Dừng + liên kết "Xem agent đã làm gì").
    - `<tb-thread-composer [anchorOptions] [anchor] (submit) (cancel)>`: chọn chỗ gắn (mặc định `RUN`) + `app-input-area`.
    - `<tb-resolve-thread-dialog [open] (confirm) (cancel)>`: nhập kết luận (bắt buộc).
    - `<tb-awaiting-footer [count]>`: khung tím "1 luồng chờ AI chưa gửi" + `tb-ai-job-button REPLY_THREADS {scope:'ALL_AWAITING'}` nhãn "Gửi tất cả cho AI".
  - Component khung:
    - `<tb-thread-card [thread] [selected] [canOperate] (…)>`: `app-card` (`selected`) ghép `tb-thread-anchor-link`, `app-badge` trạng thái, các `tb-thread-message` (tin AI có `assessment` thì thêm `tb-ai-assessment` bên trong), `tb-thread-actions`.
    - `<tb-thread-panel [runId] [selectedThreadId] (anchorNavigate)>`: nối `ThreadsStore`; ghép:
      - header "Thảo luận" + nút **+ Comment** (`primary`, OPERATE);
      - `tb-thread-status-filter`;
      - `tb-thread-composer` (khi mở);
      - danh sách `tb-thread-card` nhóm theo chỗ gắn;
      - `tb-awaiting-footer`.
      - Dùng y nguyên trong aside (≥1280) và trong drawer.
  - Trang Hộp thảo luận (page ghép):
    - `app-page-shell` title/subtitle theo mockup.
    - `[page-summary]`: `app-alert variant="ai"` "3 luồng đang chờ AI…", `[alert-actions]` = `tb-ai-job-status-chip` của job đang chạy + liên kết "Xem agent đã làm gì" + `tb-ai-job-button ALL_AWAITING` có `count`; N = 0 thì ẩn alert.
    - `[page-toolbar]`: `app-filter-panel mode="auto" layout="inline"` gồm trạng thái (`toggle-group` có `count`, mặc định `AWAITING_AI,AI_REPLIED`), Setup (`select`), Thời gian (`select`: 24 giờ / 7 ngày / 30 ngày).
    - `app-table` phân trang server:
      - Trạng thái (`badge`);
      - Setup · run (`custom` → `tb-setup-run-cell`: `app-stacked-text`, `stopRowClick`);
      - Gắn vào (`anchorLabel`);
      - Comment đầu (cắt 2 dòng);
      - Tin mới nhất (`lastMessagePreview`, `tone: muted`);
      - Cập nhật (`tbRelativeTime`);
      - AI (`custom` → `tb-thread-ai-cell`: nút Gửi cho AI hoặc chip, `stopRowClick`).
      - `mobileLayout: 'cards'`.
    - Bấm dòng → `/trade-bot/runs/{runId}?thread={id}`.

- [ ] **Step 1: Test**
  - Store:
    - trả lời một luồng `AI_REPLIED` → `AWAITING_AI`;
    - chốt → gọi `resolve` với kết luận và luồng thành `RESOLVED`;
    - `countByReviewItem` và `countsByStatus` đếm đúng.
  - VM: `anchorLabel` cho đủ 6 loại anchor.
  - Lá:
    - `ai-assessment` có hai khối khi có cả supporting và opposing;
    - `thread-message` nội dung `<script>` hiện ra như chữ;
    - `thread-status-filter` bấm "Đã chốt" → emit mảng có `RESOLVED`.
  - Panel:
    - VIEWER không thấy nút Comment, ô soạn và nút hành động;
    - Gửi cho AI khi đã có job → hiện chip + Dừng;
    - `pendingComment` được đặt → composer mở với chỗ gắn sẵn.
  - Trang:
    - bấm dòng → điều hướng có `thread=`;
    - N=0 → không có alert;
    - dòng `AWAITING_AI` có nút, dòng khác không;
    - 375px → thẻ.
- [ ] **Step 2:** FAIL → cài đặt → PASS. Story cho `thread-card` (bốn trạng thái) và `thread-panel`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): thread panel from small thread components and discussions inbox"`

### Task 13: Nhật ký AI job (REQ-064)

**Mockup:** [AiJobLog.png](../specs/tradebot/dev-tool-web/mockups/png/AiJobLog.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/AiJobLog.dc.html))

**Files:**
- Create:
  - `models/ai-job-log.vm.ts`, `components/ai-job/ai-job-table-columns.ts` (`AI_JOB_TABLE_COLUMNS`, dùng lại ở P5 Vận hành);
  - `pages/ai-jobs-list/*`;
  - `pages/ai-job-detail/ai-job-detail.component.*` (page ghép);
  - `pages/ai-job-detail/panels/{ai-job-header-card,ai-job-usage-strip,ai-job-calls-panel,ai-job-result-panel,ai-job-blocked-panel,recent-jobs-panel}/*`.
- Test: spec cho vm, từng panel, hai page

**Interfaces:**
- Consumes: `AiJobsApi`, `AiJobsStore`, `TradeBotStompService` (`/topic/ai-jobs.{id}` kind `CALL`).
- Produces:
  - `ai-job-log.vm.ts`:
    - `usageMetrics(job): MetricVm[]` gồm Lời gọi API `12 / 60`, Backtest `0 / 0`, Thời gian `2:14 / 15:00`, Bước gần nhất (kèm `progress` cho 3 thẻ đầu);
    - `callRowClass(call)`: `rejected` hoặc `status ≥ 400` → `is-danger`;
    - `mergeCalls(existing, incoming)` bỏ trùng theo `seq`.
  - Danh sách (`ai-jobs-list`):
    - `app-filter-panel mode="auto"` (loại, trạng thái, khoảng thời gian);
    - `app-table` dùng `AI_JOB_TABLE_COLUMNS`: Job (link), Loại, Target (link), Trạng thái (`custom` → `tb-ai-job-status-chip compact`), Người tạo, Bắt đầu, Thời lượng, Lời gọi `12 / 60`, Backtest `0 / 0`.
  - Chi tiết (page ghép, đúng mockup):
    - breadcrumb "AI job / {id}".
    - `<tb-ai-job-header-card [job] (stop) (openTarget)>`: `app-card` gồm:
      - tiêu đề "Xem agent đã làm gì · {id}" + `tb-ai-job-status-chip`;
      - dòng meta "REVIEW_RUN · target run_8f2 (…) · bấm bởi … lúc … · playbook … · agent …";
      - ghi chú gửi kèm;
      - nút **Mở lần chạy** (`secondary`) và **Dừng job** (`destructive-outline`, chỉ khi đang chạy và có quyền);
      - bên dưới là `<tb-ai-job-usage-strip [job]>` = `tb-metric-strip`, mỗi thẻ có `app-progress-meter` trong `[metric-footer]`.
    - `app-split-layout breakpoint="xl" asideWidth="sm"`:
      - main: `<tb-ai-job-calls-panel [calls] [live]>`, là `app-section-panel` "Các lời gọi API của agent" (`[section-actions]` "Cập nhật realtime · body không lưu nguyên văn") + `app-table`:
        - cột #, Lúc, Lời gọi (method in đậm + path, `mono`), Tóm tắt, Mã, ms;
        - `rowClass` = `callRowClass`, dòng bị từ chối hiện lý do ở cột Tóm tắt (`tone: danger`);
        - `mobileLayout: 'cards'`.
      - aside, xếp dọc:
        - `<tb-ai-job-result-panel [job]>`: `app-section-panel` "Kết quả"; chưa có thì là chữ chờ; có thì `app-json-viewer` cho `result` + danh sách "Đã tạo / sửa" từ `resultLinks` (`REVIEW` → `/trade-bot/runs/{runId}?tab=review`, `THREAD` → `?thread=`, `EXPERIMENT` → `/trade-bot/experiments/{id}`, `RULE` → `/trade-bot/rules?code=`, `SETUP` → `/trade-bot/setups/{code}?tab=config`, `RUN` → `/trade-bot/runs/{id}`);
        - `<tb-ai-job-blocked-panel [calls]>`: `app-section-panel` "Bị chặn" gồm một `app-alert danger` cho mỗi lời gọi bị từ chối ("#9 · 403 AI_JOB_FORBIDDEN_ENDPOINT" + lý do); không có thì ẩn panel;
        - `<tb-recent-jobs-panel [jobs]>`: `app-section-panel` "Job gần đây" + `app-status-list` (id + loại, badge trạng thái), lấy `AiJobsApi.list({size:5})`.
  - Job đang chạy: thêm dòng realtime theo `seq` (`mergeCalls`). Khi STOMP ở chế độ dự phòng thì polling `log` mỗi 5 s.

- [ ] **Step 1: Test**
  - Log có dòng `status=403, rejected.code='AI_JOB_FORBIDDEN_ENDPOINT'` → dòng có `is-danger` và `tb-ai-job-blocked-panel` có một alert.
  - Hai tin STOMP cùng `seq` → một dòng.
  - `resultLinks` REVIEW → đúng URL.
  - `usageMetrics`: 12/60 → progress 20%.
  - VIEWER không thấy Dừng job.
  - 1024px → aside nằm dưới bảng.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): ai job list and agent activity log"`

### Task 14: E2E Playwright và kiểm tra cuối (NFR-002, tiêu chí nghiệm thu đợt 1)

**Files:**
- Create: `e2e/fixtures/trade-bot.fixture.ts` (dùng `mockData` của Task 3 qua `page.route('**/trade-bot-mcrs/v1/**')`, có STOMP giả bằng `page.routeWebSocket('**/trade-bot-mcrs/ws')` trả frame STOMP), `e2e/trade-bot-p4.spec.ts`

- [ ] **Step 1: Viết các kịch bản**
  1. Từ danh sách setup bấm ô lần chạy → báo cáo → tab Review AI → bấm chip `TRADES_FILTER` → tab Lệnh có chip lọc và bộ lọc trên URL → bấm dòng → khung chi tiết hiện **cạnh** bảng ở 1440px (canvas hiện, dòng có `aria-current`) → phím → sang lệnh kế.
  2. Comment ý review → luồng `CHỜ AI` → **Gửi cho AI** → chip → STOMP giả đẩy `SUCCEEDED` → tin AI có hai khối → **Chốt** với kết luận → tab Ghi chú của setup có ghi chú đó.
  3. Run chưa có review → **AI review** → chip lần lượt Đang chờ → AI đang làm → Xong → review hiện ra mà không phải tải lại trang.
  4. Job đang chạy → **Dừng** → xác nhận → chip "Đã dừng" → **Xem agent đã làm gì** → bảng lời gọi có dòng bị từ chối tô đỏ và khung Bị chặn.
  5. Bấm **AI review** hai lần nhanh (mock trả 409 lần hai) → chỉ có một chip, không có toast lỗi.
  6. Cắt WebSocket → cờ "đang dùng dự phòng" → job vẫn đổi trạng thái nhờ polling.
  7. Quyền: VIEWER (đặt role qua localStorage giống fixture cũ) không thấy Duyệt, Tắt, nút AI và ô comment; vào `/trade-bot/operations` → `/403`.
  8. Mobile 375×812:
     - danh sách setup và hộp thảo luận hiện dạng thẻ;
     - báo cáo có nút "Thảo luận (N)" mở drawer;
     - chi tiết lệnh chiếm toàn màn hình;
     - tab cuộn ngang được.
  9. Chi tiết setup: chọn 2 run → nút So sánh bật; chọn run thứ ba bị chặn.
  10. Menu: badge Thảo luận và AI job khớp số luồng chờ và số job đang chạy.
- [ ] **Step 2:** `npm run e2e -- trade-bot-p4` → PASS. `npm run e2e` của các feature cũ → PASS (kiểm tra shared UI). `npm run test` → 100% PASS. `npm run lint` và `npm run build` → sạch.
- [ ] **Step 3:**
  - Chụp 6 màn hình ở 1440×900 với dữ liệu mock giống mockup, đặt cạnh `mockups/png/*` và chạy `/design-review`.
  - Sửa mọi lệch về bố cục, thứ tự, nhãn và màu trạng thái.
  - Kiểm thêm 375px.
  - Dừng dev server sau khi kiểm.
- [ ] **Step 4: Commit** — `git commit -m "test(trade-bot): e2e for phase 4 screens"`

---

## Self-Review

- Spec khớp mockup → Task 0.
- REQ-000 → Task 2, Global Constraints.
- REQ-001 → Task 2 (badge động: S4, 5, 12).
- REQ-010 → Task 7.
- REQ-011, REQ-024, REQ-030, REQ-040 → Task 8.
- REQ-012 → Task 9, 11.
- REQ-013, REQ-050 (lõi) → Task 10.
- REQ-015, REQ-020, REQ-023 → Task 12.
- REQ-021, REQ-022 → Task 6, 11.
- REQ-060, REQ-063 → Task 5.
- REQ-061 → Task 9, 11.
- REQ-062 → Task 7, 12.
- REQ-064 → Task 13.
- REQ-052 (đợt 1) → Task 5, 6, 9, 10, 11, 12.
- Shared UI theo mockup → Task S1–S4.
- Quy tắc chia component → rule FE + Global Constraints; mỗi task màn hình liệt kê lá và khung.
- SEC-001 → Task 3 (không có trường tác giả trong request).
- SEC-002 → Task 2, 5, 8, 12, 13.
- SEC-003 → Task 6.
- PERF-001 → Task 7, 10, 12.
- PERF-002 → Task 4.
- PERF-003 → Task 9.
- PERF-005 → Task 7, 9.
- NFR-001 → Task 1.
- NFR-002 → Task 3, 5, 6, 14 (story ở Task S1–S4, 5, 6, 10, 12).
- NFR-003 → File Structure.
- Đẩy sang P5: REQ-014, 016, 017, 018, 019, 025, 026, 027, 051, 065 (`COMPARE_RUNS`, `DRAFT_RULE`, `EXPLORE_IDEA`), PERF-004.
