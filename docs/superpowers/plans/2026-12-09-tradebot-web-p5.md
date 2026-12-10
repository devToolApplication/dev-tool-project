# Trade Bot Web — Đợt 2 (P5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Làm các màn đợt 2 đúng mockup đã duyệt: Chart, Xem rule trên chart, So sánh lần chạy (kèm AI so sánh), Tín hiệu, Thư viện rule (kèm AI soạn từ mô tả), Phiên thử nghiệm (kèm Tạo phiên từ ý tưởng), Coin và dữ liệu, Vận hành. Đồng thời bật các nút đợt 1 đang ẩn chờ đợt 2.

**Architecture:**
- Cùng feature `trade-bot` và cùng cách chia tầng như P4.
- Chart dùng `tb-trade-chart` của P4, mở rộng thêm khung phụ, vạch cửa sổ, nến realtime, lớp xem trước. Tất cả vẫn đi qua `app-price-chart` (plan F8).
- Realtime qua `TRADE_BOT_REALTIME`; khi `fallback()` thì polling 30 giây kèm băng "đang dùng dự phòng" (PERF-002).

**Tech Stack:** như P4.

**Spec:**
- Thiết kế giao diện: `docs/superpowers/specs/2026-12-09-tradebot-web-ui-redesign-design.md` (mục 5 "Đợt 2", mục 6).
- Spec chức năng: `docs/superpowers/specs/tradebot/dev-tool-web/README.md`:
  - REQ-014, REQ-016–019, REQ-025–027, REQ-050–051, REQ-065;
  - PERF-002, PERF-004.
- Hợp đồng API: `docs/superpowers/specs/tradebot/trade-bot-mcrs/{chart,rule,signal,marketdata,aijob}.md`.
- Mockup: canvas https://claude.ai/artifact/4W49eqbyGVvrPgDePrDwBJ, trang "Đợt 2". Bản xuất ở `mockups/v2/png/`, gồm:
  - `W2Chart`, `W2RulePreview`, `W2Compare`, `W2Signals`;
  - `W2Rules`, `W2Experiments`, `W2Instruments`, `W2Operations`.

**Phụ thuộc:** plan F và P4 xong.

## Global Constraints

- Mọi ràng buộc ở Global Constraints của plan F và P4 áp dụng nguyên.
- Chỉ báo trên chart lấy từ API engine (API-010), không tự tính ở trình duyệt.
- Chart tải tối đa 5000 nến mỗi lần. Cache trong bộ nhớ của `ChartStore`, tối đa 20 cặp `(instrumentId, tf)`, bỏ theo LRU. Không lưu `localStorage`.
- Màn có tự làm mới (Vận hành 10 s, polling dự phòng 30 s) chỉ chạy khi `document.visibilityState === 'visible'`.
- Mỗi task bật mục menu tương ứng (`enabled: true`) và thay `TbComingSoonPage` bằng page thật.

## Review Focus

1. **Kéo chart sang trái liên tục tới đầu dữ liệu.** Không gọi trùng đoạn đã tải; hết dữ liệu thì dừng gọi và hiện mốc "đầu dữ liệu". Test ở Task 1.
2. **Tín hiệu mới tới khi đang ở trang 3 hoặc đang lọc setup khác.** Không chèn vào bảng; hiện banner "Có N tín hiệu mới", bấm thì về trang 0. Test ở Task 4.
3. **JSON rule sai cú pháp giữa chừng khi đang xem trước.** Không gửi xem trước; giữ kết quả cũ và đánh dấu "đã cũ"; lỗi hiện đúng dòng. Test ở Task 2 và Task 5.
4. **Bật/tắt coin rồi API lỗi.** Công tắc trả về trạng thái cũ và hiện `errorMessage`, không để trạng thái sai trên màn hình. Test ở Task 7.
5. **Vận hành khi một khối API trả lỗi còn các khối khác ổn.** Khối lỗi hiện `app-error-state` riêng, các khối khác vẫn hiện và vẫn tự làm mới. Test ở Task 8.

---

## File Structure

```
features/trade-bot/
├─ api/        charts-api (mở rộng), rules-api, signals-api, experiments-api, instruments-api, ops-api, catalog-api
├─ models/     chart/*, rule/*, signal/*, experiment/*, instrument/*, ops/*
├─ stores/     chart.store.ts, rule-preview.store.ts, compare.store.ts, signals.store.ts, rules.store.ts,
│              experiments.store.ts, instruments.store.ts, operations.store.ts
├─ components/
│   ├─ trade/   trade-chart (mở rộng: sub panes, verticals, live bar, preview overlays)
│   ├─ chart/   chart-layer-panel, live-candle-flag
│   ├─ rule/    rule-tree-view (P4), rule-branch-list
│   └─ ai-job/  ai-draft-dialog, explore-idea-dialog
└─ pages/      chart, rule-preview, run-compare, signals, rules, experiments-list, experiment-detail,
               instruments, operations
e2e/trade-bot-p5.spec.ts
```

---

### Task 1: Màn Chart và nến realtime (REQ-025, REQ-051, PERF-004; mockup `W2Chart`)

**Package:** `features/trade-bot/pages/chart`, `features/trade-bot/stores`, `features/trade-bot/components/{trade,chart}`

**Files:**
- Create:
  - `stores/chart.store.ts` (+ spec), `models/chart/*`;
  - `pages/chart/chart.page.*`, `chart.vm.ts` (+ spec);
  - `components/chart/{chart-layer-panel,live-candle-flag}/*`.
- Modify: `api/trade-charts-api.service.ts` (thêm `getIndicators`, `getRunOverlays`, `getSignalsOverlay`), `components/trade/trade-chart/*`, `trade-bot.routes.ts`, `menu.config.ts`.

**Interfaces:**
- Produces:
  - `ChartStore` (cung cấp ở page):
    - query đồng bộ URL: `instrumentId`, `tf`, `runId`, `setupCode`, `previewRef`, `layers`, `panes`, `outcome`, `window`, `from`, `to`;
    - `bars`, `markers`, `windows`, `indicators`, `isLoadingMore`, `reachedStart`;
    - `loadInitial()`, `loadMoreBefore(range)` (tải đoạn 5000 nến kế trước, bỏ qua nếu đoạn đã có hoặc `reachedStart`);
    - `toggleLayer(id)`, `setOutcome('all'|'win'|'loss')`.
    - Khoảng nhìn > 5000 nến → `suggestHigherTf: Signal<'H1'|'H4'|'D1'|null>`, không tự tải.
  - Nến realtime:
    - `ChartStore.watchLive(instrumentId)` đăng ký `/topic/candles.live.{instrumentId}`, cập nhật thanh cuối (`live: true`);
    - quá 15 s không có cập nhật → `isLiveStale` true;
    - huỷ khi đổi coin hoặc rời trang.
  - Thanh điều khiển:
    - coin, khung (`app-select-button` M15/H1/H4/D1);
    - Run, Setup (tín hiệu thật), "+ Rule/setup xem trước", Khung phụ (RSI, Volume);
    - bộ lọc lệnh dạng chip có số: Tất cả 38, Chỉ thắng 16, Chỉ thua 22; chọn cửa sổ.
  - Dòng trạng thái: khoảng, số nến, `tb-live-candle-flag` ("● nến đang chạy cập nhật" / "dữ liệu chậm").
  - Chart chính: marker lệnh (mũi tên vào; ✓ TP, ✕ SL, ⏱ hết giờ), vạch dọc "Huấn luyện · CS4 / Kiểm tra · CS4", tooltip lệnh. Bấm marker → mở `trade-detail-drawer` của P4 ngay trên màn này.
  - `chart-layer-panel` (cột phải 280px, drawer dưới 1280): bật/tắt lệnh backtest, tín hiệu thật, vùng S/R, MA, cửa sổ walk-forward, nến đang chạy. Kèm hai ghi chú "Chỉ báo lấy từ engine…" và "Mỗi lần tải tối đa 5 000 nến…".
  - Bật nút **Mở trên Chart** ở P4 (header run, ngăn lệnh) và chip bằng chứng `CHART_RANGE`.

- [ ] **Step 1: Test store:**
  - `loadMoreBefore` hai lần cùng khoảng → API gọi một lần;
  - API trả rỗng → `reachedStart` true, lần sau không gọi;
  - cache quá 20 cặp → cặp cũ nhất bị bỏ;
  - live: nhận cập nhật cùng `time` → thay thanh cuối; khác `time` → thêm thanh; 15 s không có (fake timer) → `isLiveStale`; đổi coin → huỷ đăng ký topic cũ.
- [ ] **Step 2: Test vm:** `toChartMarkers(trades, 'loss')` chỉ giữ lệnh thua; `toWindowVerticals(windows)` sinh nhãn đúng.
- [ ] **Step 3:** FAIL → cài đặt → PASS. So ảnh `W2Chart`.
- [ ] **Step 4: Commit** — `git commit -m "feat(trade-bot): chart screen with chunked loading, layers, walk-forward verticals and live candle"`

### Task 2: Xem rule trên chart (REQ-027, API-012; mockup `W2RulePreview`)

**Package:** `features/trade-bot/pages/rule-preview`, `features/trade-bot/stores`, `features/trade-bot/components/rule`

**Files:**
- Create: `stores/rule-preview.store.ts` (+ spec), `pages/rule-preview/*`, `components/rule/rule-branch-list/*`, `api/rules-api.service.ts` (`previewRule`, `previewSetup`).
- Modify: `components/trade/trade-chart/*` (lớp điểm khớp, nền tô đoạn đúng, chấm pivot), `trade-bot.routes.ts` (`rules/:code/preview`).

**Interfaces:**
- Produces:
  - `RulePreviewStore`:
    - `run({spec | ref, instrumentId, tf, from, to})`;
    - `result: {matches, branches: Branch[], scannedBars, durationMs, strongestFilter}`, `isStale`, `error`.
    - Khoảng vượt 5000 nến của khung kích hoạt → không gửi, đặt `error` key `tradeBot.preview.rangeTooLarge`.
    - Spec không hợp lệ → không gửi, giữ kết quả cũ, `isStale = true`.
  - `Branch {alias, kind: 'event'|'condition', tf, evaluator, description, depth, matches, truePct?}`.
  - `<tb-rule-branch-list [branches] [visible] [strongest] (toggle)>`:
    - cây thụt lề theo `depth`, `role="tree"`;
    - mỗi nhánh có công tắc lớp phủ và số lần khớp (điều kiện kéo dài thì hiện %);
    - dòng gợi ý nhánh lọc mạnh nhất.
  - Hành động: **Mở trên màn hình Chart** (giữ coin, khung, khoảng, `previewRef`), **Chạy backtest nhanh** (chỉ khi đang sửa setup nháp).
  - Tab "Xem trên chart" trong `tb-json-config-editor` (P4) dùng lại store này, gửi spec đang sửa.

- [ ] **Step 1: Test:**
  - spec lỗi cú pháp → `previewRule` không được gọi, `isStale` true;
  - khoảng 6 tháng H4 (≈ 1100 nến) → gửi; khoảng M15 2 năm → lỗi `rangeTooLarge`;
  - branch-list tắt nhánh `rej.touch` → phát `toggle('rej.touch')`.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2RulePreview`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): rule preview on chart with branch tree, match counts and strongest filter hint"`

### Task 3: So sánh lần chạy và AI so sánh (REQ-014, REQ-065 `COMPARE_RUNS`; mockup `W2Compare`)

**Package:** `features/trade-bot/pages/run-compare`, `features/trade-bot/stores`

**Files:**
- Create: `stores/compare.store.ts` (+ spec), `pages/run-compare/*` (`panels/{run-column,param-diff,equity-overlay,ai-compare}`), `run-compare.vm.ts` (+ spec).
- Modify: `trade-bot.routes.ts` (`runs/compare?a=&b=`), `menu.config.ts` (`compare`), P4: bật nút **So sánh với…** (mở `app-select` run cùng setup) và nút **So sánh** ở tab Các lần chạy.

**Interfaces:**
- Produces:
  - Hai cột A/B: header, verdict, check, chỉ số. Chỉ số có `tb-metric-delta` theo hướng tốt/xấu của từng chỉ số.
  - `param-diff`: bảng tham số, dòng khác nhau tô `is-warning`; nút **Xem JSON** mở `app-diff-viewer`.
  - `equity-overlay`: `app-line-chart` hai đường A, B (B nét đứt).
  - `ai-compare`: `tb-ai-job-button COMPARE_RUNS {runA, runB}`. Có kết quả thì hiện khối "✦ Nhận xét so sánh của AI" (`tb-md-text`).
  - Tóm tắt review của hai run kèm link về báo cáo.
- [ ] **Step 1: Test:** `toParamDiffRows(a, b)` đánh dấu `changed` đúng; thiếu `a` hoặc `b` trên query → `app-error-state` có key `tradeBot.compare.missingRun`.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2Compare`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): run comparison with metric deltas, param diff, equity overlay and ai comparison"`

### Task 4: Tín hiệu (REQ-017, PERF-002; mockup `W2Signals`)

**Package:** `features/trade-bot/pages/signals`, `features/trade-bot/stores`

**Files:**
- Create: `api/signals-api.service.ts`, `models/signal/*`, `stores/signals.store.ts` (+ spec), `pages/signals/*` (`panels/{fallback-banner,live-vs-backtest,open-signals,signal-history}`), `signals.vm.ts` (+ spec).
- Modify: `trade-bot.routes.ts`, `menu.config.ts` (`signals`), P4 tab Tín hiệu trong Chi tiết setup (dùng `signal-history` lọc sẵn theo setup).

**Interfaces:**
- Produces:
  - `SignalsApiService`:
    - `searchSignals(c)`, `getSignal(id)`;
    - `getLiveSummary(days = 30)` → `GET /signals/live-summary?days=30` (design mục 6).
  - `SignalsStore`:
    - `history` (phân trang server, criteria trên query);
    - `open` (tín hiệu `PENDING_ENTRY` và `ENTERED` chưa đóng);
    - `liveSummary`, `newCount`.
    - Đăng ký `/topic/signals`:
      - tín hiệu khớp bộ lọc và đang ở trang 0 → chèn đầu bảng với `rowClass: 'is-new'` trong 5 s;
      - ngược lại → `newCount++`.
    - `fallback()` → polling 30 s.
  - `fallback-banner`: "Mất kết nối trực tiếp · đang dùng dự phòng, làm mới mỗi 30 giây" (`app-alert warning`, `role="status"`).
  - `live-vs-backtest`: mỗi setup một dòng: tỷ lệ thắng thật / ngoài mẫu, R trung bình thật / ngoài mẫu, số tín hiệu, tổng R. Chênh xấu thì tone danger, kèm chữ.
  - `open-signals`: tiêu đề "Đang mở N · Chờ vào lệnh M"; thẻ ngang cuộn được, mỗi thẻ có coin, hướng, setup, thanh giá với vị trí SL/TP/giá hiện tại. Bấm thẻ mở ngăn chart.
  - `signal-history`: `app-table`, cột Thời điểm, Setup@phiên bản, Coin, Hướng, Kế hoạch (custom: "vào · SL · TP" mono một ô), Trạng thái, Kết quả, R. Bấm dòng mở ngăn chart (dùng `trade-detail-drawer` ở chế độ tín hiệu, nến cuối realtime).
- [ ] **Step 1: Test store:**
  - tín hiệu mới khi ở trang 0 khớp lọc → đầu bảng có `is-new`, sau 5 s mất lớp;
  - ở trang 2 → `newCount` 1, bảng không đổi;
  - `fallback` true → `searchSignals` mỗi 30 s; false → dừng.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2Signals`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): signals with live-vs-backtest summary, open signal cards, realtime inserts and fallback banner"`

### Task 5: Thư viện rule, catalog, AI soạn từ mô tả (REQ-018, REQ-040, REQ-065 `DRAFT_RULE`; mockup `W2Rules`)

**Package:** `features/trade-bot/pages/rules`, `features/trade-bot/stores`, `features/trade-bot/components/ai-job`

**Files:**
- Create: `api/catalog-api.service.ts`, `stores/rules.store.ts` (+ spec), `pages/rules/*` (`panels/{rule-list,rule-detail,catalog}`), `components/ai-job/ai-draft-dialog/*`.
- Modify: `api/rules-api.service.ts` (`searchRules`, `getRule`, `listRuleVersions`, `validateRule`, `createRule`, `activateRule`), `trade-bot.routes.ts` (`rules`, `rules/:code`), `menu.config.ts` (`rules`), P4 `setup-detail` tab Cấu hình (thêm nút AI soạn từ mô tả).

**Interfaces:**
- Produces:
  - Bố cục master-detail:
    - trái: danh sách rule (`role="listbox"`, ↑/↓/Enter; mỗi mục có mã, tên, tag khái niệm, evaluator, phiên bản, trạng thái, số setup dùng);
    - phải: chi tiết hoặc `tb-json-config-editor` (P4) có 3 tab JSON / Cây / Xem trên chart (Task 2);
    - dưới 1280 phần phải thành trang riêng `rules/:code`.
  - Header có công tắc **Rule / Catalog evaluator**. Catalog đọc `GET /catalog/rule-types`, hiển thị evaluator, khái niệm, tham số (khoảng hợp lệ), facts sinh ra.
  - ADMIN: **Tạo rule nháp / phiên bản mới**, **Kích hoạt**.
  - `<tb-ai-draft-dialog [kind]="'RULE'|'SETUP'" [baseRef] (created)>`:
    - nhập mô tả (bắt buộc, ≥ 20 ký tự);
    - gọi `AiJobsStore.startJob('DRAFT_RULE', {kind, description, baseRef})`;
    - job `SUCCEEDED` → mở trình sửa với bản nháp từ `resultLinks[0]`.
    - Cần `TRADE_BOT_CONFIG_WRITE`.
- [ ] **Step 1: Test:**
  - store chọn rule bằng phím ↓ Enter → `selected` đổi, URL `rules/:code`;
  - dialog: mô tả 10 ký tự → nút tạo `disabled`; VIEWER/OPERATOR không thấy nút AI soạn;
  - `finished$` của job khớp → điều hướng tới bản nháp.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2Rules`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): rule library with json editor, evaluator catalog and ai draft from description"`

### Task 6: Phiên thử nghiệm và Tạo phiên từ ý tưởng (REQ-016, REQ-065 `EXPLORE_IDEA`; mockup `W2Experiments`)

**Package:** `features/trade-bot/pages/{experiments-list,experiment-detail}`, `features/trade-bot/stores`, `features/trade-bot/components/ai-job`

**Files:**
- Create: `api/experiments-api.service.ts`, `models/experiment/*`, `stores/experiments.store.ts` (+ spec), `pages/experiments-list/*`, `pages/experiment-detail/*` (`panels/{budget,leaderboard,ai-notes,draft-setups}`), `components/ai-job/explore-idea-dialog/*`.
- Modify: `trade-bot.routes.ts`, `menu.config.ts` (`experiments`), P4 trạng thái rỗng của Danh sách setup (nút mở `explore-idea-dialog`).

**Interfaces:**
- Produces:
  - Danh sách: tiêu đề, ý tưởng (cắt ngắn), trạng thái, ngân sách (`app-progress-meter`), "ĐẠT / tổng", thời gian tạo.
  - Chi tiết:
    - tiêu đề là ý tưởng; thẻ **Ngân sách** bên phải tiêu đề (run đã dùng / giới hạn, backtest, lời gọi);
    - chip job + Dừng + link nhật ký khi có job;
    - `leaderboard`: `app-table` có chip check trượt, top 1 tô `is-highlight`;
    - `ai-notes`: `app-data-timeline` theo thời gian (có sẵn trạng thái tải/rỗng/lỗi);
    - `draft-setups`: các setup nháp tạo trong phiên, link sang Chi tiết setup.
  - `<tb-explore-idea-dialog (created)>`: ý tưởng (bắt buộc), ngân sách (mặc định 50), universe và khung tuỳ chọn → `startJob('EXPLORE_IDEA', …)`; xong → mở chi tiết phiên. Cần `TRADE_BOT_CONFIG_WRITE`.
- [ ] **Step 1: Test:** ngân sách 0 hoặc > 200 → lỗi tại ô; job xong → điều hướng `experiment(id)` lấy từ `resultLinks`; `notes` thiếu → ẩn khối ghi chú.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2Experiments`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): experiments list and detail with budget, leaderboard, ai notes and explore-idea dialog"`

### Task 7: Coin và dữ liệu (REQ-019; mockup `W2Instruments`)

**Package:** `features/trade-bot/pages/instruments`, `features/trade-bot/stores`

**Files:**
- Create: `api/instruments-api.service.ts`, `models/instrument/*`, `stores/instruments.store.ts` (+ spec), `pages/instruments/*` (`panels/{instrument-stats,instrument-detail}`, `cells/{active-switch,sync-state,backfill,last-candle}`, `dialogs/{add-instrument,edit-fees,resync}`).
- Modify: `trade-bot.routes.ts`, `menu.config.ts` (`instruments`).

**Interfaces:**
- Produces:
  - `InstrumentsApiService`:
    - `searchInstruments(c)`, `getStats()` → `GET /instruments/stats`;
    - admin: `addInstrument(symbol)`, `setActive(id, active)`, `updateFees(id, {feePct, slippagePct, tags})`;
    - operator: `resync(id, from)`.
  - `instrument-stats`: 4 thẻ: Coin đang bật `100 / 112`, Đang tải lịch sử, Dữ liệu chậm, Lỗi đồng bộ (tone theo số).
  - Bảng:
    - cột Symbol, Sàn, Bật (`app-toggle-switch` có nhãn "Bật {symbol}"), Đồng bộ (badge), Tải lịch sử (`app-progress-meter` `monthsDone/monthsTotal`), Nến đóng gần nhất ("15:00 · trễ 0 phút"), Phí, Trượt giá, Hành động (Tải lại từ…);
    - bấm dòng → `instrument-detail`: khung phải từ 1280px, drawer khi hẹp hơn; gồm chart nến realtime, cờ `stale`, lỗi gần nhất, ngày `gapsConfirmed`.
  - Bật/tắt: `app-confirm-dialog`, rồi cập nhật lạc quan. API lỗi → trả công tắc về trạng thái cũ và toast `errorMessage`.
  - Thêm coin: lỗi `SYMBOL_NOT_FOUND` hiện ngay dưới ô nhập.
  - Quyền: ADMIN thêm, bật/tắt, sửa phí; OPERATOR được **Tải lại từ…**; VIEWER chỉ xem.
- [ ] **Step 1: Test:** `setActive` lỗi → công tắc về cũ, có toast; `SYMBOL_NOT_FOUND` → lỗi tại ô, dialog không đóng; OPERATOR thấy Tải lại nhưng không thấy công tắc bật được (công tắc `disabled` kèm lý do).
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2Instruments`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): instruments with stats, optimistic toggle with rollback, backfill progress and detail panel"`

### Task 8: Vận hành (REQ-026; mockup `W2Operations`)

**Package:** `features/trade-bot/pages/operations`, `features/trade-bot/stores`

**Files:**
- Create: `api/ops-api.service.ts`, `models/ops/*`, `stores/operations.store.ts` (+ spec), `pages/operations/*` (`panels/{ops-summary,websocket,sync,backfill,backtest-queue,running-ai-jobs}`).
- Modify: `trade-bot.routes.ts` (`operations`, quyền `TRADE_BOT_RUNTIME_OPERATE`), `menu.config.ts` (`operations`).

**Interfaces:**
- Produces:
  - `OpsApiService`:
    - `getOverview()` → `GET /admin/ops/overview` (gồm `issues`, `wsLatencySeries`, `weightSeries`, `rateLimitEvents`, design mục 6);
    - `cancelRun(runId)`.
  - `OperationsStore`:
    - tự làm mới 10 s khi trang hiển thị; `updatedAt`;
    - mỗi khối có `error` riêng (overview trả lỗi từng phần qua `data.sectionErrors`, hoặc lỗi toàn bộ).
  - `ops-summary`: băng "Cần xử lý N việc · x lỗi, y cảnh báo"; bấm mở danh sách `issues`. Giờ cập nhật "Tự làm mới mỗi 10 giây · cập nhật 18:40:12".
  - `websocket`: trạng thái (Ổn/Chậm/Mất), kết nối · stream, số lần nối lại 24 giờ, độ trễ p95, `app-line-chart compact` độ trễ 24 giờ, danh sách coin `stale`.
  - `sync`: lần sync gần nhất, coin lỗi kèm lỗi, weight Binance đã dùng / giới hạn, 429/418 trong 24 giờ, `app-line-chart compact` weight có marker lần bị 429.
  - `backfill`: coin đang tải lịch sử, mỗi coin một `app-progress-meter`.
  - `backtest-queue`:
    - lọc Tất cả / Của AI / Của tôi (chip có số);
    - `app-table`: #, Run, Setup, Trạng thái, Người tạo, Dự kiến;
    - nút **Huỷ** có xác nhận (`TRADE_BOT_RUNTIME_OPERATE`);
    - danh sách FAILED gần đây.
  - `running-ai-jobs`: mỗi job một dòng có thanh ngân sách và nút Dừng (dùng `AiJobsStore`); link "Lịch sử AI job →".
- [ ] **Step 1: Test:**
  - tự làm mới mỗi 10 s, tạm dừng khi tab ẩn;
  - `sectionErrors.sync` có lỗi → khối Đồng bộ hiện `app-error-state`, khối Websocket vẫn có dữ liệu;
  - Huỷ run → xác nhận → `cancelRun`, dòng chuyển `CANCELLED` sau lần làm mới kế.
- [ ] **Step 2:** FAIL → cài đặt → PASS. So ảnh `W2Operations`.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): operations overview with issues banner, sparklines, backfill, backtest queue and running ai jobs"`

### Task 9: E2E đợt 2 và kiểm tra cuối (NFR-002, tiêu chí nghiệm thu)

**Package:** `web/dev-tool-web/e2e`

**Files:**
- Create: `e2e/trade-bot-p5.spec.ts`
- Modify: `e2e/fixtures/trade-bot.fixture.ts` (handler đợt 2, STOMP giả cho nến và tín hiệu)

- [ ] **Step 1: Viết E2E** (1440 và 375, hai theme):
  1. Từ Báo cáo lần chạy bấm **Mở trên Chart** → chart có lệnh của run; lọc Chỉ thua; bấm marker → ngăn lệnh mở; kéo trái → tải thêm.
  2. Sửa rule nháp → tab Xem trên chart → Chạy xem trước → thấy số lần khớp từng nhánh; JSON lỗi → không chạy, hiện lỗi đúng dòng.
  3. So sánh hai run từ tab Các lần chạy → bấm AI so sánh → khối nhận xét hiện.
  4. Tín hiệu: STOMP giả đẩy tín hiệu → dòng mới đầu bảng; ngắt STOMP → băng dự phòng.
  5. AI soạn từ mô tả → mở trình sửa với bản nháp; Tạo phiên từ ý tưởng → mở chi tiết phiên.
  6. Coin: bật/tắt có xác nhận; API lỗi → công tắc trả về; thêm coin sai → lỗi tại ô.
  7. Vận hành (OPERATOR): thấy 4 khối, Huỷ run; VIEWER không thấy mục Vận hành trong menu và Ctrl K.
  8. 375px không cuộn ngang ở mọi màn.
- [ ] **Step 2:** `npm run e2e -- trade-bot-p5` PASS. Tắt dev server.
- [ ] **Step 3:** `npm run test`, `npm run lint`, `npm run typecheck`, `npm run build` sạch. Chạy `/design-review` đối chiếu mockup đợt 2, hai theme, 1440 và 375.
- [ ] **Step 4:** Xác nhận không còn mục menu `enabled: false` và không còn `TbComingSoonPage`; xoá `TbComingSoonPage`.
- [ ] **Step 5: Commit** — `git commit -m "test(trade-bot): wave-2 e2e and acceptance checks"`

---

## Đối chiếu checklist review (rule FE mục 16)

| Mục checklist | Nằm ở task |
|---|---|
| File đúng thư mục; không import ngược; không import feature khác | File Structure; lint plan F1 |
| Mỗi vùng mockup một component | Task 1 (layer panel, live flag), 3 (4 panel), 4 (4 panel), 5 (list, detail, catalog), 6 (4 panel), 7 (stats, detail, cells, dialogs), 8 (6 panel) |
| Lá không inject store/API/Router | Task 2 (`rule-branch-list` thuần), 4, 7 (cells) |
| `standalone: false`, OnPush, `input()`/`output()`, `inject()` | Global Constraints |
| Tên đúng; union + `Record` | Task 2 (`Branch.kind`), 4, 7, 8 |
| Mapper viết tay; trường thiếu là `null`, khối ẩn | Task 6 (`notes`), 8 (`sectionErrors`) |
| Store `private`; cung cấp ở page; không `effect` set signal | Task 1–8 |
| `subscribe` có `takeUntilDestroyed`; polling dừng khi ẩn tab hoặc rời trang | Task 1 (live), 4 (fallback), 8 (10 s) |
| Lỗi hiện `errorMessage`; lỗi nghiệp vụ theo `errorCode` | Task 7 (`SYMBOL_NOT_FOUND`), 2 (`rangeTooLarge`) |
| Chỉ `app-*`; thư viện qua adapter | Task 1, 2 (qua `app-price-chart`), 3, 8 (`app-line-chart`) |
| Token; tím chỉ ở `ai`; mobile-first; không cuộn ngang 375 | Global Constraints; Task 9 kịch bản 8 |
| Đủ loading/empty/error | Task 3 (`missingRun`), 8 (lỗi từng khối) |
| i18n; `ariaLabel`; bàn phím | Task 2 (`role="tree"`), 5 (listbox), 7 (nhãn công tắc) |
| Spec, story, E2E 375/1440; `test`/`lint`/`typecheck` pass | Mọi task; Task 9 |
