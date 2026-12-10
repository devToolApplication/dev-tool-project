> **ĐÃ THAY THẾ (2026-12-09):** plan này viết trên nền code trước commit `86cba5c` (còn `app-table`, PrimeNG, `lightweight-charts`). Dùng `2026-12-09-tradebot-web-p5.md`.

# Trade Bot Web — Đợt 2 (P5) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hoàn thành feature `trade-bot` **giống mockup** với các màn hình: Chart, Xem rule trên chart, So sánh lần chạy (kèm AI so sánh), Tín hiệu, Thư viện rule (kèm AI soạn từ mô tả), Phiên thử nghiệm (kèm Tạo phiên từ ý tưởng), Coin và dữ liệu, Vận hành.

**Architecture:**
- Xây tiếp trên P4:
  - hạ tầng: `TradeBotHttp`, `TradeBotStompService`, `AiJobsStore`;
  - shared UI của Task S1–S4: `app-chip`, `app-progress-meter`, `app-stacked-text`, `app-split-layout`, `app-selectable-list`, filter `auto`, `rowClass`…;
  - component feature: `tb-trade-chart`, `tb-trade-detail-panel`, `tb-json-config-editor`, `tb-rule-tree-view`, `tb-verdict-tag`, `tb-metric-strip`, `tb-metric-delta`, `tb-chart-legend`, `tb-timeframe-switch`.
- Chart có thêm cache nến theo `(instrumentId, tf)` và tải theo đoạn.

**Tech Stack:** Như P4.

**Spec và mockup:**
- Spec: `docs/superpowers/specs/tradebot/dev-tool-web/README.md`.
- Mockup: `mockups/png/{Chart,RulePreview,Compare,Signals,Rules,Experiments,Instruments,Operations}.png`.
- Rule FE: `docs/standards/rules/fe-code-structure-rules.md`.

**Phụ thuộc:**
- Toàn bộ P4, gồm Task 0 (spec đã khớp mockup) và Task S1–S4 (shared UI).
- Backend:
  - P0 (instruments, live, resync);
  - P1 (rules, catalog, preview API-012, signals);
  - P2 (experiments, leaderboard, compare);
  - P3 (API-010/011, Task 13 `ops/overview`), cùng các API ở mục "API phải bổ sung để giống mockup".

## Global Constraints

Giữ nguyên toàn bộ Global Constraints của plan P4 (gồm rule FE `docs/standards/rules/fe-code-structure-rules.md`), thêm:
- Nhánh `feature/20261204_tradebot_web_p5`.
- Bỏ cờ `hidden: true` của các mục menu P5 (Task 2 của P4).
- Chỉ báo trên chart PHẢI lấy từ API-010 (`/charts/indicators`). Frontend không tự tính.
- Chart tải tối đa 5000 nến mỗi lần (PERF-004).
- Mỗi màn hình: page chỉ ghép component khung; mỗi vùng trên mockup là một component `*-panel`/`*-card` ghép từ component lá.

## Review Focus

1. **Kéo chart sang trái liên tục.** Mỗi đoạn chỉ tải một lần; ghép không trùng, không hở (sắp theo `openTime`, bỏ trùng). Khi đang tải mà kéo tiếp thì không bắn thêm request. Test ở Task 1.
2. **Khoảng xem trước rule vượt 5000 nến của khung kích hoạt.** Không gọi API, hiện yêu cầu thu hẹp khoảng. Server trả 400 cùng lý do thì hiện `errorMessage`. Test ở Task 3.
3. **Nến realtime đến chậm hoặc không theo thứ tự** (cập nhật của nến cũ hơn nến cuối). Bỏ qua; quá 15 s không có tin thì hiện cờ "dữ liệu chậm"; đóng ngăn thì huỷ đăng ký. Test ở Task 2.
4. **Hai run được so sánh khác setup hoặc khác tập tham số.** Bảng tham số hiện "—" cho bên thiếu, không vỡ; `a == b` thì báo lỗi ngay, không gọi API. Test ở Task 4.
5. **Bật/tắt coin rồi bấm lại khi request trước chưa xong.** Ô bị khoá trong lúc chờ. Lỗi thì trả lại trạng thái cũ và toast `errorMessage`. Test ở Task 8.

---

## Quyết định trong plan (chủ dự án rà)

- **Giao diện theo mockup (chốt 2026-12-06)**, Task 0 của P4 đã sửa spec. Cụ thể:
  - **Thư viện rule** là master-detail: danh sách thẻ bên trái (`app-selectable-list`), chi tiết/editor bên phải; header có công tắc **Rule / Catalog evaluator**.
  - **Xem rule trên chart**: chart bên trái, khung **Các nhánh** bên phải.
  - **So sánh lần chạy**: bảng "Khác biệt tham số" tô vàng dòng khác nhau là chính; `app-diff-viewer` cho JSON đầy đủ nằm sau nút **Xem JSON**.
  - **Tín hiệu**: có hàng 4 thẻ thống kê và badge "Đang nhận realtime".
  - **Coin và dữ liệu**:
    - có hàng 4 thẻ thống kê;
    - chi tiết coin là khung cố định bên phải (≥ 1280px), hẹp hơn thì mở drawer;
    - cột Bật dùng `app-check-box` có nhãn Bật/Tắt như mockup.
  - **Phiên thử nghiệm**: thẻ Ngân sách nằm bên phải tiêu đề; không làm heatmap độ nhạy (không có trong spec lẫn mockup, chuyển sang "Ngoài phạm vi").
  - **Vận hành**: ba thẻ trạng thái trên cùng, rồi Hàng đợi backtest, rồi AI job.
- **Cache nến** giữ trong bộ nhớ của `ChartStore`, tối đa 20 cặp `(instrumentId, tf)`, bỏ theo LRU. Không lưu vào localStorage.
- **Vận hành** đọc một endpoint `GET /v1/admin/ops/overview` (plan P3 Task 13). Màn hình tự làm mới mỗi 10 giây khi `visibilityState === 'visible'`.
- **Tín hiệu mới** tới qua `/topic/signals` được chèn lên đầu trang 0 nếu khớp bộ lọc, có `rowClass` `is-new` trong 5 s. Ở trang khác thì chỉ hiện banner "Có N tín hiệu mới", bấm vào thì về trang 0.

### API phải bổ sung để giống mockup (thêm vào plan P3 Task 13 và spec backend)

| Màn hình | Cần thêm | Vì sao |
|---|---|---|
| Tín hiệu | `GET /v1/signals/stats?setup=&instrument=&from=&to=` → `{count, open, winRatePct, totalR}` | Hàng 4 thẻ thống kê |
| Coin và dữ liệu | `GET /v1/instruments/stats` (READ) → `{active, total, backfilling, websocket: {status, lagMs, staleCount}, syncErrors24h}` | Hàng 4 thẻ thống kê (VIEWER không đọc được `ops/overview`) |
| Coin và dữ liệu | Item trả `listedSince`, `lastClosedAt`, `lagMs` | Ô "từ 09/2019", "15:00 · trễ 0 phút" |
| Vận hành | `ops/overview` trả thêm `queue.workers {total, running, waiting}`, `warnings: number`, `websocket.nextProactiveReconnectAt`, `sync.gapFills` | "2 worker · 1 đang chạy · 2 đang chờ", tag "1 cảnh báo", "Nối lại chủ động", "Tải bù chỗ trống" |
| Phiên thử nghiệm | `GET /experiments/{id}` trả `notes[] {at, text}`, `runsSummary {pass, running, total}` | Khung Ghi chú của AI, dòng "3 run đạt · 1 đang chạy" |
| Xem rule trên chart | `branches[]` trả `alias`, `kind`, `tf`, `evaluator`, `description`, `depth`, `matches`, `truePct?` | Khung Các nhánh |

Khi API chưa có thì mock trả đúng hình dạng trên; component ẩn phần thiếu dữ liệu, không vỡ.

---

### Task 1: `ChartStore` và màn hình Chart (REQ-025, PERF-004)

**Mockup:** [Chart.png](../specs/tradebot/dev-tool-web/mockups/png/Chart.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Chart.dc.html))

**Files:**
- Create:
  - `stores/chart.store.ts`, `models/{candle-window,chart-layers.vm,marker-tooltip.vm}.ts`;
  - `components/chart/{layer-toggle-bar,marker-tooltip,chart-status-line}/*`;
  - `pages/chart/chart.component.*` (page ghép), `pages/chart/panels/{chart-controls-panel,chart-canvas-panel}/*`.
- Modify: `components/chart/trade-chart/*` (thêm `panes` (RSI/volume), `verticalLines: {time, label}[]`, `fullscreen`, `(markerHover)`; mỗi phần là file helper riêng `trade-chart-panes.ts`, `trade-chart-markers.ts` để class chính không phình)
- Test: spec cho store, các model, ba component lá, hai panel, page, `trade-chart`

**Interfaces:**
- Consumes: `ChartsApi` (`candles`, `indicators`, `overlays`, `signals`), `RunsApi.list`, `SetupsApi.summary`, `tb-trade-detail-panel`.
- Produces:
  - `mergeCandles(existing: Candle[], incoming: Candle[]): Candle[]` sắp theo `openTime` và bỏ trùng.
  - `CandleWindow.needsLoad(loaded: {from, to}, visible: {from, to}): {from, to} | null`.
  - `maxBarsExceeded(tf, from, to, limit = 5000): boolean`.
  - `ChartStore`:
    - `state` là signal `{instrumentId, tf, from, to, runId?, setupCode?, preview?, layers: {trades, signals, sr, ma, windows, rsi, preview, volume, live}, tradeFilter: 'ALL'|'WIN'|'LOSS'|{window: number}}`, đồng bộ hai chiều với query string;
    - `candles`, `indicators`, `overlays`, `loadingMore`, `barsShown`;
    - `onVisibleRange(range)`: tải đoạn trước khi kéo sang trái, mỗi lần tối đa 5000 nến, có cờ chống bắn trùng. Nếu `maxBarsExceeded` thì đặt `suggestHigherTf` thay vì tự tải.
  - Lớp phủ lệnh chỉ tải cho khoảng đang nhìn.
  - `chart-layers.vm.ts`: `LAYER_OPTIONS` (Lệnh backtest, Tín hiệu thật, Vùng S/R, EMA50, Ranh giới cửa sổ, RSI, Rule/setup xem trước, Volume, Nến đang chạy) và `legendForLayers(layers)` (chú giải "Tam giác tím: vào lệnh SELL · Vòng xanh: thoát ở TP …").
  - Component lá:
    - `<tb-layer-toggle-bar [options] [value] (valueChange)>`: hàng `app-check-box` tự xuống dòng; mobile thu vào `app-drawer side="bottom"` mở bằng nút "Lớp (n)".
    - `<tb-marker-tooltip [trade] [x] [y]>`: hộp tối "Lệnh #142 · SELL · thua −1.00R / Vào … SL … TP … / MFE … · giữ … · bấm để mở"; `role="tooltip"`.
    - `<tb-chart-status-line [barsShown] [loadingMore] [suggestHigherTf]>`: "Đang hiện 2.160 nến · kéo trái để tải thêm" hoặc gợi ý đổi khung.
  - Component khung:
    - `<tb-chart-controls-panel>`: `app-filter-panel mode="auto" layout="inline"` gồm Coin, Khung, Lớp phủ run (gợi ý run của `setupCode`), Tín hiệu thật của setup, Lệnh (Tất cả/Thắng/Thua/Cửa sổ n); kèm `tb-layer-toggle-bar` ở dưới.
    - `<tb-chart-canvas-panel>`: `app-card` ghép:
      - `tb-trade-chart` (marker ▼▲ vào lệnh, ✓ TP, ✕ SL, ⏱ hết giờ; vạch dọc cửa sổ có nhãn "Cửa sổ 5 · kiểm tra"; dải S/R; EMA50; khung RSI "RSI 14 (engine tính)");
      - `tb-marker-tooltip` khi rê;
      - `tb-chart-legend` + `tb-chart-status-line`.
  - Trang:
    - `app-page-shell layout="full"` title/subtitle theo mockup, `[page-actions]` nút **Sao chép đường dẫn** (`secondary`, copy URL kèm query);
    - `tb-chart-controls-panel`, `tb-chart-canvas-panel`;
    - bấm marker → `tb-trade-detail-panel` trong `app-drawer size="wide" [modal]="false"` (mobile `full`).
  - Chỉ báo gọi `indicators` với `specs` theo lớp đang bật: `ema:50,sma:20,rsi:14,sr:pivot(3,3,200,2,0.3)`.

- [ ] **Step 1: Test**
  - `mergeCandles` với hai đoạn chồng nhau 3 nến → không trùng, đúng thứ tự.
  - `maxBarsExceeded('M15', 2025-01-01, 2025-03-01)` → true (≈ 5664 nến); H1 cùng khoảng → false.
  - Store:
    - kéo trái hai lần khi đang tải → một request;
    - quay lại `(BTC, H1)` sau khi đổi sang ETH → không gọi `candles` lại (cache);
    - query `?instrumentId=BINANCE_UM:BTCUSDT&tf=H1&runId=run_1&layers=trades,windows` khôi phục đúng state.
  - `legendForLayers` chỉ chứa mục của lớp đang bật.
  - `layer-toggle-bar`: bỏ tick RSI → emit không có `rsi`; 375px → có nút "Lớp (n)".
  - Trang:
    - lọc "chỉ thua" → chỉ còn marker SL/TIME có R < 0;
    - rê marker → tooltip; bấm marker → drawer mở với đúng `tradeNo`, không có backdrop;
    - Sao chép đường dẫn → clipboard chứa query hiện tại.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): chart screen with chunked loading, layers and overlays"`

### Task 2: Nến đang chạy realtime (REQ-051)

**Files:**
- Create: `stores/live-candle.ts`, `components/common/live-indicator/*`
- Modify: `stores/chart.store.ts`, `components/trade/trade-detail-panel/*`
- Test: `stores/live-candle.spec.ts`, `components/common/live-indicator/*.spec.ts`

**Interfaces:**
- Consumes: `TradeBotStompService.watch('/topic/candles.live.{instrumentId}')`; khi STOMP ở chế độ dự phòng thì polling `GET /instruments/{id}/live` mỗi 30 s.
- Produces:
  - `liveCandle(instrumentId, tf, destroyRef): {candle: Signal<Candle|null>, stale: Signal<boolean>, lastAt: Signal<DateTime|null>}`.
    - Bỏ qua cập nhật có `openTime` nhỏ hơn nến cuối đang có.
    - `stale = true` khi quá 15 s không có tin.
    - Huỷ đăng ký theo `destroyRef`.
  - `<tb-live-indicator [state]="'live'|'stale'|'fallback'" [lastAt]>`: `app-badge dot`:
    - success "Live · 3 giây trước" / "Đang nhận realtime";
    - warning "Dữ liệu chậm";
    - warning "Đang dùng dự phòng".
    - Dùng ở Tín hiệu, Coin và dữ liệu, Chart.
  - Trang Chart (lớp `live`), ngăn tín hiệu (Task 5) và chi tiết coin (Task 8) gọi `trade-chart.updateLast(candle)`.

- [ ] **Step 1: Test** (fake timers + STOMP giả):
  - tin mới → `candle` cập nhật; tin cũ hơn → bỏ qua;
  - 15 s không có tin → `stale`; có tin lại → hết cờ;
  - destroy → `unsubscribe`;
  - `live-indicator` 3 trạng thái đúng variant và nhãn.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): realtime live candle with stale flag and live indicator"`

### Task 3: Xem rule trên chart (REQ-027, API-012)

**Mockup:** [RulePreview.png](../specs/tradebot/dev-tool-web/mockups/png/RulePreview.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/RulePreview.dc.html))

**Files:**
- Create:
  - `api/rules-api.service.ts` (Task này tạo với `preview` và `version`; Task 6 thêm các phương thức còn lại), `stores/rule-preview.store.ts`, `models/preview-to-chart.ts`;
  - `components/rule-preview/{preview-controls,preview-match-summary,branch-item,strongest-filter-hint,branch-panel,preview-chart-panel,rule-preview}/*`;
  - `pages/rule-preview/*`.
- Modify: `components/rule/json-config-editor/*` (thêm công tắc "JSON / Xem trên chart" ở header editor, nội dung tab thứ hai là `tb-rule-preview`), `stores/chart.store.ts` (lớp `preview`)
- Test: spec cho store, `preview-to-chart`, từng component, page

**Interfaces:**
- Consumes: `RulesApi.preview({kind: 'RULE'|'SETUP', spec | ref:{code, version}, instrumentId, tf, from, to})` → `POST /v1/rules/preview`, `tb-trade-chart`, `tb-chart-legend`.
- Produces:
  - `RulePreviewStore`:
    - mặc định `tf` là khung kích hoạt và khoảng là 6 tháng gần nhất;
    - `run()` kiểm `maxBarsExceeded` trước khi gọi;
    - `result` gồm `{matches[], branches: BranchStat[], scannedBars, elapsedMs, strongestFilter?, gaps[]}`;
    - `toggles: Record<alias, boolean>`.
  - `previewToChart(result, toggles): {markers, bands, series, backgrounds}`:
    - tam giác cho điểm cả cây khớp (setup thì kèm SL/TP gợi ý);
    - marker riêng theo alias, kiểu lấy từ hằng `ALIAS_MARKER_STYLES` (xoay vòng theo thứ tự alias);
    - nhánh điều kiện kéo dài thành `backgrounds`;
    - facts giá thành đường hoặc dải; pivot thành chấm;
    - `gaps` thành vùng tô "thiếu dữ liệu".
  - Component lá:
    - `<tb-preview-controls [value] [running] [scannedBars] [elapsedMs] (valueChange) (run)>`: `app-filter-panel mode="auto" layout="inline"` (Coin, Khung hiển thị "H1 (kích hoạt)", Khoảng), `[filter-actions]` có nút **Chạy xem trước** (`primary`) và chữ "4.320 nến · 0.8 giây".
    - `<tb-preview-match-summary [total] [months] [visible]>`: "Khớp toàn bộ: 37 lần trong 6 tháng · đang hiện 4 lần trong khung nhìn".
    - `<tb-branch-item [branch] [checked] (checkedChange)>`: `app-check-box` + mã alias/kind (`mono`) + `· tf` + dòng mô tả + số khớp hoặc % căn phải; thụt lề theo `depth` (CSS biến `--tb-depth`).
    - `<tb-strongest-filter-hint [hint]>`: `app-alert warning` "Nhánh **rev** đang lọc mạnh nhất…".
  - Component khung:
    - `<tb-preview-chart-panel>`: `app-card` gồm `tb-preview-match-summary`, `tb-trade-chart` (tooltip facts khi rê điểm khớp) và `tb-chart-legend`.
    - `<tb-branch-panel>`: `app-section-panel` "Các nhánh" gồm danh sách `tb-branch-item`, `tb-strongest-filter-hint`, nút **Mở trên màn hình Chart** và **Chạy backtest nhanh** (`secondary`, xếp dọc).
    - `<tb-rule-preview [kind] [spec|ref]>`: ghép `tb-preview-controls` + `app-split-layout asideWidth="sm"` (`tb-preview-chart-panel` | `tb-branch-panel`). Dùng cho cả trang và tab trong editor.
  - Trang:
    - breadcrumb "Thư viện rule / {code} v{n} (nháp, chưa lưu)";
    - title "Xem rule trên chart", subtitle theo mockup;
    - `[page-actions]` là `app-select-button` **JSON** / **Xem trên chart** (JSON quay về editor);
    - nội dung là `tb-rule-preview`.
  - Hành động:
    - **Mở trên màn hình Chart** giữ coin, khung, khoảng và spec qua `ChartStore` state `preview`; spec chưa lưu đi qua state của router, không đặt vào URL.
    - **Chạy backtest nhanh** (chỉ hiện khi đang sửa setup) tạo run QUICK qua `POST /experiments/{id}/runs` của phiên nháp. Phiên nháp lấy từ `POST /experiments {title:'Quick preview {code}', intent:'QUICK_PREVIEW'}`, tạo một lần và lưu id trong `sessionStorage`.
  - Lỗi:
    - spec sai → hiện `app-validation-summary` của editor, không chạy;
    - vượt 5000 nến → thông báo thu hẹp khoảng.

- [ ] **Step 1: Test**
  - Khoảng 6 tháng ở M15 → `run()` không gọi API và đặt lỗi `tradeBot.preview.rangeTooLarge`.
  - `previewToChart` với 2 alias, một alias `trend` kéo dài → 2 kiểu marker và 1 background; tắt alias `rej.touch` → marker của nó biến mất.
  - Có `gaps` → có vùng thiếu dữ liệu.
  - `branch-item` `truePct: 61` → hiện "61%"; `depth 2` → thụt lề 2 cấp.
  - Editor setup đang sửa → có nút backtest nhanh; editor rule → không có.
  - Trang 1024px → khung Các nhánh nằm dưới chart.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): rule preview on chart from small preview components"`

### Task 4: So sánh lần chạy và AI so sánh (REQ-014, REQ-065 `COMPARE_RUNS`)

**Mockup:** [Compare.png](../specs/tradebot/dev-tool-web/mockups/png/Compare.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Compare.dc.html))

**Files:**
- Create:
  - `models/run-compare.vm.ts`;
  - `components/compare/{run-compare-card,metric-compare-panel,equity-compare-panel,param-diff-panel,review-brief-card,ai-compare-panel}/*`;
  - `pages/run-compare/*` (page ghép).
- Modify:
  - `api/runs-api.service.ts`: `compare(a, b)` → `GET /runs/{a}/compare/{b}`;
  - `components/run/run-actions/*`: "So sánh với…" mở dialog chọn run cùng setup, rồi điều hướng tới `/trade-bot/runs/compare?a=&b=`;
  - `pages/setup-detail/*`: nút So sánh.
- Test: spec cho vm, từng component, page

**Interfaces:**
- Consumes: `RunsApi.compare`, `ReviewsApi.latest`, `tb-metric-delta`, `tb-equity-chart`, `tb-verdict-tag`, `tb-md-text`, `app-diff-viewer`, `AiJobsStore`.
- Produces:
  - `run-compare.vm.ts`:
    - `METRIC_DIRECTION = {cagrPct:'higher', maxDrawdownPct:'lower', profitableInstrumentsPct:'higher', totalTrades:'neutral', winRatePct:'higher', avgR:'higher', stability:'higher', calmar:'higher'}`;
    - `metricRows(a, b)` theo thứ tự mockup: CAGR, Thụt vốn tối đa, Coin có lãi, Số lệnh, Tỷ lệ thắng, R trung bình, Ổn định tham số;
    - `deltaText` → "−2.8 điểm", "+16", "+0.02R";
    - `paramRows(a, b)` → `{path, a, b, differs}` (thiếu → "—").
  - Component lá:
    - `<tb-run-compare-card [side]="'A'|'B'" [run]>`: `app-card` gồm nhãn A/B, "run_3ac · v5" (link), `tb-verdict-tag`, dòng meta "Walk-forward · 14/11 · đang chạy thật".
    - `<tb-metric-compare-panel [rows]>`: `app-section-panel` "Chỉ số" + `app-table` (Chỉ số, A, B, B so với A dùng `custom` → `tb-metric-delta`).
    - `<tb-equity-compare-panel [a] [b]>`: `app-section-panel` "Đường vốn (ngoài mẫu)" + `tb-equity-chart` hai series + `tb-chart-legend`.
    - `<tb-param-diff-panel [rows] [jsonA] [jsonB]>`: `app-section-panel` "Khác biệt tham số (liveParams)" + `app-table` (Tham số `mono`, A, B; `rowClass` `is-warning` khi `differs`); `[section-actions]` nút **Xem JSON** mở `app-diff-viewer` trong `app-drawer size="wide"`.
    - `<tb-review-brief-card [side] [review] [runId]>`: `app-card` "Review AI · A" + tóm tắt 2 dòng (`tb-md-text`) + liên kết "Xem đầy đủ".
    - `<tb-ai-compare-panel [job] [result]>`: `app-section-panel` "Nhận xét so sánh của AI", `[section-actions]` "AI job aij_88 · 10 phút trước · Xem agent đã làm gì", nội dung `tb-md-text` (chip bằng chứng trong nội dung dùng `tb-evidence-chip`). Chưa có kết quả thì ẩn.
  - Trang:
    - breadcrumb "{code} / So sánh", title "So sánh lần chạy";
    - `[page-actions]` có `tb-ai-job-button COMPARE_RUNS {runA, runB}`;
    - `app-responsive-grid columns=2` hai `tb-run-compare-card`;
    - grid 2: `tb-metric-compare-panel` | `tb-equity-compare-panel`;
    - `tb-param-diff-panel`;
    - grid 2: hai `tb-review-brief-card`;
    - `tb-ai-compare-panel`.
    - Mobile mọi grid về 1 cột.
  - `a == b` hoặc thiếu tham số → `app-error-state` và không gọi API.

- [ ] **Step 1: Test**
  - MaxDD 17.4 (A) so với 24.3 (B) → ô B so với A tô xấu, "+6.9 điểm".
  - Tham số chỉ có ở A → B hiện "—" và dòng `is-warning`.
  - `?a=run_1&b=run_1` → lỗi, không có request.
  - Job `COMPARE_RUNS` SUCCEEDED → `tb-ai-compare-panel` hiện nội dung.
  - 375px → mọi khối một cột.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): run compare page from small compare panels with ai comparison"`

### Task 5: Tín hiệu (REQ-017, PERF-002)

**Mockup:** [Signals.png](../specs/tradebot/dev-tool-web/mockups/png/Signals.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Signals.dc.html))

**Files:**
- Create:
  - `api/signals-api.service.ts`, `stores/signals.store.ts`, `models/signal.vm.ts`;
  - `components/signal/{signal-stats-strip,signals-table,signal-detail-panel}/*`;
  - `pages/signals/*`.
- Modify: `pages/setup-detail/tabs/signals-tab/*` (nhúng `tb-signals-table`, lọc sẵn theo setup)
- Test: spec cho store, vm, từng component, page

**Interfaces:**
- Consumes: `SignalsApi.list(q)` → `GET /signals?setup=&instrument=&status=&outcome=&from=&to=&page=&size=`, `SignalsApi.get(id)`, `SignalsApi.stats(q)` → `GET /signals/stats`, `TradeBotStompService.watch('/topic/signals')`, `liveCandle`, `tb-live-indicator`.
- Produces:
  - `SignalsStore`: `query` (đồng bộ query string), `rows`, `stats`, `newCount`, `freshIds`, `applyRealtime(evt)`.
    - Ở trang 0 và khớp bộ lọc → chèn lên đầu (bỏ dòng cuối để giữ `size`), thêm vào `freshIds` 5 s.
    - Ngược lại → tăng `newCount`.
    - Cùng `signalId` → cập nhật tại chỗ.
  - Khi STOMP ở chế độ dự phòng thì polling trang hiện tại mỗi 30 s và `tb-live-indicator` chuyển "đang dùng dự phòng".
  - `signal.vm.ts`: `SIGNAL_STATUS_VARIANT` (Chờ vào lệnh: ai, Hết hạn: muted, Bị huỷ: warning, Đã vào: info), `OUTCOME_VARIANT` (Đang mở: ai, Thắng: success, Thua: danger), `statsMetrics(stats): MetricVm[]` (Tổng R `tone` theo dấu).
  - Component:
    - `<tb-signal-stats-strip [stats]>`: `tb-metric-strip` 4 thẻ (Tín hiệu 30 ngày, Đang mở, Tỷ lệ thắng, Tổng R).
    - `<tb-signals-table [rows] [total] [page] [freshIds] [hideSetup] (rowClick) (pageChange)>`:
      - `app-table` cột Thời điểm (link), Setup@v, Coin (đậm), Hướng, Giá tham chiếu, SL, TP (số, căn phải), Trạng thái, Kết quả (`badge`), R (`tone` theo dấu);
      - `rowClass` `is-new` cho `freshIds`;
      - `mobileLayout: 'cards'`.
    - `<tb-signal-detail-panel [signal]>`: tiêu đề + `tb-timeframe-switch` + `tb-trade-chart` (facts, plan: giá tham chiếu, SL, TP; `liveCandle` khi `PENDING_ENTRY`/`ENTERED`) + `tb-chart-legend` + `app-key-value-list` facts.
  - Trang:
    - `app-page-shell` title/subtitle, `[page-header-extra]` `tb-live-indicator`;
    - `[page-toolbar]` `app-filter-panel mode="auto" layout="inline"` (Setup, Coin, Trạng thái, Kết quả, Khoảng);
    - `tb-signal-stats-strip`;
    - banner `app-alert info` "Có N tín hiệu mới" khi `newCount > 0`;
    - `tb-signals-table`;
    - bấm dòng → `tb-signal-detail-panel` trong `app-drawer size="wide" [modal]="false"` (mobile `full`).

- [ ] **Step 1: Test**
  - Tin cho tín hiệu mới khớp bộ lọc ở trang 0 → dòng đầu là nó, có `is-new`, độ dài vẫn = size.
  - Đang ở trang 2 → `newCount = 1` và banner hiện.
  - Tin cập nhật `outcomeState = WIN` cho dòng có sẵn → dòng đổi tại chỗ.
  - Dự phòng → polling 30 s và indicator "Đang dùng dự phòng".
  - `statsMetrics` totalR −1.2 → `tone='danger'`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): signals page with stats strip and realtime rows"`

### Task 6: Thư viện rule, catalog, AI soạn từ mô tả (REQ-018, REQ-040, REQ-065 `DRAFT_RULE`)

**Mockup:** [Rules.png](../specs/tradebot/dev-tool-web/mockups/png/Rules.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Rules.dc.html))

**Files:**
- Create:
  - `api/catalog-api.service.ts`, `stores/rules.store.ts`, `models/{rule-list.vm,evaluator-at-cursor}.ts`;
  - `components/rule/{rule-list-item,rule-list-panel,rule-detail-header,rule-view-panel,rule-edit-panel,param-hint,catalog-table}/*`;
  - `components/draft-from-description-dialog/*`;
  - `pages/rules/*` (page ghép).
- Modify:
  - `api/rules-api.service.ts`: thêm `list`, `detail`, `create`, `validate`, `activate`;
  - `components/rule/json-config-editor/*`: `tb-json-editor-side` thêm `tb-param-hint`; editor nền tối theo token `--app-code-bg`;
  - `pages/setup-detail/*`: nút AI soạn từ mô tả trong trình sửa setup.
- Test: spec cho store, hai model, từng component, dialog, page

**Interfaces:**
- Consumes:
  - `RulesApi`: `list(q)`, `detail(code)` → `GET /rules/{code}` (P3 Task 13: `versions[]`, `usedBySetups[]`), `version(code, v)`, `create(spec)`, `validate(spec)`, `activate(code, v)`.
  - `CatalogApi`: `ruleTypes()`, `concepts()`, `exitTypes()`.
- Produces:
  - `RulesStore`: `query`, `items`, `selectedCode`, `detail`, `mode: 'view'|'edit'`, `draft`, `dirty`. Đồng bộ `?code=&version=&edit=1&view=rules|catalog`.
  - `rule-list.vm.ts`: `ruleMeta(rule)` → "PIVOT_LEVEL_TOUCH · v1 · dùng trong 3 setup"; `RULE_STATUS_VARIANT` (Đang dùng: success, Nháp: default).
  - `evaluatorAtCursor(doc, pos): string | null` tìm `type`/`evaluator` của object gần nhất chứa con trỏ; `paramAtCursor(doc, pos)` trả tên tham số.
  - Component lá:
    - `<tb-rule-list-item [rule]>`: mã (đậm), `app-badge` trạng thái, dòng meta, các `app-chip` khái niệm.
    - `<tb-rule-detail-header [code] [subtitle]>`: "TOUCH_RES_PIVOT" + "Đang sửa từ v1 → sẽ lưu thành v2 (nháp)" hoặc "v1 · Đang dùng".
    - `<tb-param-hint [param]>`: khung "THAM SỐ TẠI CON TRỎ": tên (đậm) · kiểu · khoảng · bước gợi ý + mô tả.
    - `<tb-catalog-table [types]>`: `app-table` (evaluator, khái niệm, tham số và khoảng, facts).
  - Component khung:
    - `<tb-rule-list-panel>`: `app-card` gồm `app-input-text` tìm theo mã hoặc khái niệm + `app-selectable-list` với `tb-rule-list-item`.
    - `<tb-rule-view-panel [detail]>`:
      - `tb-rule-detail-header`;
      - `app-action-toolbar`: **Tạo phiên bản mới** (CONFIG_WRITE), **Kích hoạt** (chỉ DRAFT + CONFIG_WRITE, có xác nhận), **Xem trên chart** (→ `/trade-bot/rules/{code}/preview?version=`), **So sánh phiên bản**;
      - `app-select` phiên bản + `app-json-viewer` + mô tả;
      - dòng "Dùng trong: SELL_RES_REJECT v5, v6 · …" (liên kết).
    - `<tb-rule-edit-panel [base]>`:
      - `tb-rule-detail-header`;
      - `app-action-toolbar`: **Huỷ**, **✦ AI soạn từ mô tả** (`ai`, mở dialog), **Xem trên chart**, **So sánh phiên bản**, **Lưu phiên bản nháp** (`primary`, bị vô hiệu khi lỗi);
      - `tb-json-config-editor kind="RULE"` (bên phải là khung lỗi, cây rule, `tb-param-hint`);
      - dòng "Dùng trong: …".
  - Trang:
    - title/subtitle;
    - `[page-actions]` là `app-select-button` **Rule** / **Catalog evaluator**;
    - Rule: `app-split-layout asideFirst asideWidth="sm" breakpoint="lg"` (`tb-rule-list-panel` | `tb-rule-view-panel` hoặc `tb-rule-edit-panel`); mobile chỉ hiện danh sách, chọn rule thì chuyển sang chi tiết có nút quay lại;
    - Catalog: `tb-catalog-table`.
  - `<tb-draft-from-description-dialog [kind]="'RULE'|'SETUP'" [baseRef]>`:
    - textarea mô tả (bắt buộc, tối đa 2000 ký tự);
    - tạo job `DRAFT_RULE {kind, description, baseRef?}` (chỉ hiện với CONFIG_WRITE);
    - job SUCCEEDED → lấy `resultLinks` loại `RULE`/`SETUP` rồi mở trình sửa của bản nháp đó.

- [ ] **Step 1: Test**
  - `evaluatorAtCursor` khi con trỏ trong `params` của node `{"evaluator":"PIVOT_LEVEL_TOUCH",...}` → `'PIVOT_LEVEL_TOUCH'`; `paramAtCursor` trên `lookbackBars` → `'lookbackBars'`.
  - `rule-list-item` hiện đủ meta và chip khái niệm.
  - Danh sách: ↓ + Enter chọn rule kế, URL có `?code=`.
  - Kích hoạt chỉ hiện với DRAFT và CONFIG_WRITE.
  - Edit panel: có lỗi `PARAM_OUT_OF_RANGE` → nút Lưu vô hiệu, khung lỗi hiện "1 lỗi".
  - Dialog: mô tả rỗng → nút bị vô hiệu; job xong → điều hướng tới `/trade-bot/rules?code=X&version=3&edit=1`.
  - Editor rule lưu → `POST /rules` (không bao giờ ghi đè).
  - 375px → chỉ thấy danh sách; chọn → thấy chi tiết + nút quay lại.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): rule library master-detail, catalog and ai drafting"`

### Task 7: Phiên thử nghiệm và Tạo phiên từ ý tưởng (REQ-016, REQ-065 `EXPLORE_IDEA`)

**Mockup:** [Experiments.png](../specs/tradebot/dev-tool-web/mockups/png/Experiments.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Experiments.dc.html))

**Files:**
- Create:
  - `api/experiments-api.service.ts`, `stores/experiments.store.ts`, `models/experiment.vm.ts`;
  - `components/experiment/{idea-quote,thresholds-line,budget-card,leaderboard-panel,ai-notes-panel,draft-setups-panel}/*`;
  - `components/explore-idea-dialog/*`;
  - `pages/experiments/*` (danh sách), `pages/experiment-detail/*` (page ghép).
- Modify: `pages/setups-list/*` (nút ở trạng thái rỗng mở dialog thay vì điều hướng)
- Test: spec cho store, vm, từng component, dialog, hai page

**Interfaces:**
- Consumes: `ExperimentsApi.list(q)` → `GET /experiments?status=&page=&size=`, `get(id)` (kèm `notes[]`, `runsSummary`), `leaderboard(id, {verdict, sort, limit})`; `AiJobsStore`.
- Produces:
  - `experiment.vm.ts`:
    - `thresholdsText(exp)` → "Ngưỡng: ≥3 năm · ≥100 lệnh · ≥70% coin có lãi · … · Walk-forward 24/6/6 lần · 200 bộ tham số/cửa sổ";
    - `budgetVm(exp)` → `{used, total, pct}`;
    - `failedChecksShort(row)` → "Coin có lãi · CAGR".
  - Danh sách:
    - `app-page-shell`, `[page-actions]` `tb-ai-job-button EXPLORE_IDEA` (mở dialog);
    - `app-table` cột tiêu đề, ý tưởng (cắt 120 ký tự), trạng thái (`badge`), ngân sách (`custom` → `app-progress-meter` + "37/200"), ĐẠT/tổng, thời gian tạo;
    - `mobileLayout: 'cards'`.
  - Component lá:
    - `<tb-idea-quote [text]>`: `app-card surface="quote"` chứa ý tưởng gốc.
    - `<tb-thresholds-line [text]>`: dòng chữ phụ.
    - `<tb-budget-card [budget] [job] [runsSummary] (stop) (viewLog)>`: `app-summary-metric-card` "Ngân sách" với giá trị "37 / 200 lần chạy", `[metric-footer]` gồm `app-progress-meter`, `tb-ai-job-status-chip` ("AI đang dò · 18 phút"), nút **Dừng** (`destructive-outline`), liên kết "Xem agent đã làm gì", dòng "3 run đạt · 1 đang chạy".
  - Component khung:
    - `<tb-leaderboard-panel [rows] [sort] (sortChange)>`: `app-section-panel` "Bảng xếp hạng" + `app-table` (#, Run · setup (`app-stacked-text`), Kết luận (`tb-verdict-tag`), Calmar, CAGR, Thụt vốn, Check trượt (`tone: danger`, "—" khi không có)), sắp theo `calmar|cagr|maxDd|profitablePct`.
    - `<tb-ai-notes-panel [notes]>`: `app-section-panel` "Ghi chú của AI" + `app-data-timeline` (thời gian tương đối ở trên, nội dung ở dưới).
    - `<tb-draft-setups-panel [setups]>`: `app-section-panel collapsible collapsed` "Setup nháp trong phiên" (spec yêu cầu, mockup không vẽ nên để thu gọn ở cuối trang).
  - Trang chi tiết:
    - breadcrumb "Phiên thử nghiệm / {id}", `[page-actions]` **✦ Tạo phiên từ ý tưởng**;
    - `app-split-layout asideWidth="sm" breakpoint="lg"`:
      - main: tiêu đề + `app-badge` trạng thái + `tb-idea-quote`;
      - aside: `tb-budget-card`.
    - `tb-thresholds-line`;
    - `app-split-layout asideWidth="md"`: `tb-leaderboard-panel` | `tb-ai-notes-panel`;
    - `tb-draft-setups-panel`.
  - `<tb-explore-idea-dialog>`:
    - ý tưởng (bắt buộc);
    - ngân sách (mặc định 50, 1–200, ngoài khoảng thì báo lỗi ngay);
    - universe và khung tuỳ chọn;
    - tạo job `EXPLORE_IDEA {idea, budget, universe?, timeframe?}` (CONFIG_WRITE);
    - job SUCCEEDED có `resultLinks.EXPERIMENT` → mở chi tiết phiên.

- [ ] **Step 1: Test**
  - Ngân sách 201 → lỗi, nút bị vô hiệu.
  - Server trả 422 `EXPERIMENT_BUDGET_EXCEEDED` → toast `errorMessage`.
  - `budget-card` 37/200 → progress 18.5%; có job RUNNING → chip + Dừng; không có job → không có chip.
  - Đổi `sort` → gọi lại leaderboard.
  - `thresholdsText` đúng chuỗi mockup.
  - 1024px → thẻ Ngân sách nằm dưới tiêu đề.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): experiments pages with budget card, leaderboard, ai notes and explore-idea job"`

### Task 8: Coin và dữ liệu (REQ-019)

**Mockup:** [Instruments.png](../specs/tradebot/dev-tool-web/mockups/png/Instruments.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Instruments.dc.html))

**Files:**
- Create:
  - `api/instruments-api.service.ts`, `stores/instruments.store.ts`, `models/instrument.vm.ts`;
  - `components/instrument/{instrument-stats-strip,active-cell,sync-cell,last-candle-cell,instrument-detail-panel,add-instrument-dialog,edit-instrument-dialog,resync-dialog}/*`;
  - `pages/instruments/*` (page ghép).
- Test: spec cho store, vm, từng component, page

**Interfaces:**
- Consumes:
  - Đọc: `GET /instruments?source=&active=&status=&tag=&page=&size=`, `GET /instruments/{id}`, `GET /instruments/live?ids=`, `GET /instruments/stats`.
  - Ghi (admin): `POST /admin/instruments {symbol}`, `PATCH /admin/instruments/{id} {active?, feeBps?, slippageBps?, tags?}`, `POST /admin/instruments/{id}/resync?from=YYYY-MM-DD`.
  - `liveCandle`, `tb-live-indicator`.
- Produces:
  - `instrument.vm.ts`:
    - `SYNC_STATUS_VARIANT` (Sẵn sàng: success, Đang tải: ai, Lỗi: danger, Đã gỡ khỏi sàn / Tắt: muted);
    - `syncProgress(row)` → `{value: monthsDone, max: monthsTotal, label}`;
    - `lagText(row)` → "trễ 0 phút" / "đã dừng" / "chưa có";
    - `statsMetrics(stats)` (Websocket `tone` success/danger kèm `hint` "độ trễ 0.4 giây · 1 coin chậm"; lỗi > 0 → `danger`).
  - `InstrumentsStore.toggleActive(id, next)`:
    - xác nhận bằng `ConfirmDialogService`;
    - khoá ô trong lúc chờ;
    - lỗi → trả lại giá trị cũ và toast `errorMessage`.
  - Component lá (ô bảng):
    - `<tb-active-cell [active] [busy] [disabled] (toggle)>`: `app-check-box` nhãn "Bật"/"Tắt".
    - `<tb-sync-cell [status] [progress]>`: `app-badge` (có "Đang tải 40/87") + `app-progress-meter size="xs"`.
    - `<tb-last-candle-cell [at] [lag]>`: `app-stacked-text` "15:00 / trễ 0 phút".
  - `<tb-instrument-stats-strip [stats]>`: `tb-metric-strip` 4 thẻ (Đang bật 98/104, Đang tải lịch sử, Websocket, Lỗi đồng bộ 24 giờ).
  - `<tb-instrument-detail-panel [instrument]>`: `app-card` gồm:
    - "BTCUSDT · M15" + `tb-live-indicator`;
    - `tb-trade-chart` cỡ nhỏ (`height` 160, đường giá + nến đang chạy tô viền);
    - `app-key-value-list` (Nến đang chạy, Phí / trượt giá, Lịch sử, Ngày thiếu đã xác nhận);
    - `app-alert danger` lỗi đồng bộ gần nhất;
    - danh sách ngày `gapsConfirmed` (thu gọn).
  - Dialog: `tb-add-instrument-dialog` (lỗi `SYMBOL_NOT_FOUND` hiện ngay dưới ô nhập), `tb-edit-instrument-dialog` (phí, trượt giá, tag), `tb-resync-dialog` (`app-date-picker`).
  - Trang:
    - title/subtitle theo mockup, `[page-actions]` **+ Thêm coin** (CONFIG_WRITE);
    - `tb-instrument-stats-strip`;
    - `app-split-layout breakpoint="xl" asideWidth="md"`:
      - main: `app-table` cột Coin (`app-stacked-text` symbol + "từ 09/2019"), Bật (`tb-active-cell`, `stopRowClick`), Đồng bộ (`tb-sync-cell`), Nến đóng gần nhất (`tb-last-candle-cell`), Phí, Trạng thái sàn, Thao tác ("Tải lại…" OPERATE; menu "…" có Sửa phí / tag cho CONFIG_WRITE); `activeRowKey` = coin đang xem; `mobileLayout: 'cards'`;
      - aside: `tb-instrument-detail-panel` của coin đang chọn (mặc định coin đầu).
    - < 1280px: chi tiết mở trong `app-drawer size="md"` (mobile `full`).
  - Quyền:
    - thêm, bật/tắt, sửa cần CONFIG_WRITE (thiếu quyền thì `tb-active-cell` `disabled`);
    - resync cần RUNTIME_OPERATE (plan P0 đã chốt OPERATOR).

- [ ] **Step 1: Test**
  - Bật/tắt: bấm hai lần khi request chưa xong → một request; lỗi 409 → ô trở lại giá trị cũ.
  - Thêm `FOOUSDT` → 404 `SYMBOL_NOT_FOUND` → lỗi hiện dưới ô.
  - OPERATOR thấy "Tải lại…" nhưng ô Bật bị vô hiệu.
  - Resync gửi `from=2024-01-01`.
  - `sync-cell` 40/87 → badge "Đang tải 40/87" + progress 46%.
  - Trang 1440px: bấm dòng ETHUSDT → panel bên phải đổi sang ETHUSDT, dòng có `aria-current`; 1024px → drawer.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): instruments page with stats, table cells and detail panel"`

### Task 9: Vận hành (REQ-026)

**Mockup:** [Operations.png](../specs/tradebot/dev-tool-web/mockups/png/Operations.png) ([html](../specs/tradebot/dev-tool-web/mockups/html/Operations.dc.html))

**Files:**
- Create:
  - `api/ops-api.service.ts`, `models/ops.vm.ts`;
  - `components/ops/{ws-status-card,sync-status-card,backfill-card,run-progress-cell,backtest-queue-panel,ai-jobs-recent-panel}/*`;
  - `pages/operations/*` (page ghép).
- Test: spec cho vm, từng component, page

**Interfaces:**
- Consumes:
  - `OpsApi.overview()` → `GET /v1/admin/ops/overview` (plan P3 Task 13) trả về:
    - `websocket {connections, streams, reconnects24h, lagMs, staleInstruments[], nextProactiveReconnectAt}`;
    - `sync {lastRunAt, okCount, total, gapFills, failing[{instrumentId, errorCode, at}], weightUsed, weightLimit, http429_24h, http418_24h}`;
    - `backfill[{instrumentId, monthsDone, monthsTotal}]`;
    - `queue {workers {total, running, waiting}, active[{runId, setup, version, mode, status, progress, windowDone, windowTotal, startedAt}], failedRecent[{…, errorMessage}]}`;
    - `aiJobs {running[…], recent[…50]}`;
    - `warnings`.
  - `RunsApi.cancel(id)` → `DELETE /runs/{id}`.
  - `AI_JOB_TABLE_COLUMNS` (P4 Task 13).
- Produces:
  - `ops.vm.ts`:
    - `wsItems(ws): KeyValueItem[]` (coin chậm `tone: warning`);
    - `syncItems(sync)` (429 > 0 → `warning`);
    - `queueMetaText(workers)` → "2 worker · 1 đang chạy · 2 đang chờ";
    - `queueRows(queue)` gộp active và failedRecent;
    - `updatedAtText(at)`.
  - Component lá:
    - `<tb-run-progress-cell [row]>`: `app-progress-meter size="xs"` + chữ phụ "Cửa sổ 3/9" / "chờ worker" / lỗi `DATA_GAP: …` (`tone: danger`).
  - Component khung (mỗi khung là `app-section-panel`):
    - `<tb-ws-status-card [ws]>`: tiêu đề "Websocket Binance", trạng thái lớn "Đang kết nối" (`tone`), `app-key-value-list`.
    - `<tb-sync-status-card [sync]>`: "Đồng bộ REST", giờ lần chạy gần nhất (lớn), `app-key-value-list`, `app-progress-meter` weight/phút.
    - `<tb-backfill-card [items]>`: "Tải lịch sử", mỗi coin một nhãn "NEWUSDT · tháng 40/87" + `app-progress-meter`; rỗng thì `app-empty-state compact`.
    - `<tb-backtest-queue-panel [rows] [workers] (cancel) (viewError)>`:
      - "Hàng đợi backtest", `[section-actions]` `queueMetaText`;
      - `app-table`: Run (link), Setup, Chế độ, Trạng thái (`badge`), Tiến độ (`tb-run-progress-cell`), Thời gian, Thao tác (**Huỷ** cho QUEUED/RUNNING có xác nhận; **Xem lỗi** cho FAILED mở `app-dialog`).
    - `<tb-ai-jobs-recent-panel [jobs]>`: "AI job", `[section-actions]` liên kết "Xem tất cả" → `/trade-bot/ai-jobs`, `app-table` dùng `AI_JOB_TABLE_COLUMNS`.
  - Trang:
    - `app-page-shell`: subtitle "Tự làm mới mỗi 10 giây · cập nhật lúc {time}", `[page-header-extra]` `app-badge warning` "{n} cảnh báo" (ẩn khi 0);
    - `app-responsive-grid columns=3` (mobile 1 cột) gồm `tb-ws-status-card`, `tb-sync-status-card`, `tb-backfill-card`;
    - `tb-backtest-queue-panel`;
    - `tb-ai-jobs-recent-panel`.
    - Tự làm mới mỗi 10 s khi trang hiển thị; ẩn thì dừng; rời trang thì huỷ.

- [ ] **Step 1: Test**
  - Fake timers: 10 s → gọi lại; ẩn → không gọi.
  - Huỷ → xác nhận → `DELETE` → làm mới.
  - `run-progress-cell` FAILED → chữ lỗi `tone: danger`.
  - `warnings: 0` → không có badge cảnh báo.
  - VIEWER vào route → `/403` (guard của P4 Task 2).
  - 375px → ba thẻ xếp dọc; bảng dạng thẻ.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(trade-bot): operations dashboard from small status cards and queue panel"`

### Task 10: E2E Playwright và kiểm tra cuối (NFR-002, tiêu chí nghiệm thu đợt 2)

**Files:**
- Modify: `e2e/fixtures/trade-bot.fixture.ts`
- Create: `e2e/trade-bot-p5.spec.ts`

- [ ] **Step 1: Viết các kịch bản**
  1. Báo cáo → **Mở trên Chart** → chart có marker của run trên coin, có vạch cửa sổ có nhãn → lọc "chỉ thua" → rê marker có tooltip → bấm marker → khung chi tiết lệnh mở, không có backdrop.
  2. Thư viện rule → chọn rule ở danh sách trái → **Tạo phiên bản mới** → công tắc **Xem trên chart** → **Chạy xem trước** → có tam giác, khung Các nhánh có số lần khớp và hộp gợi ý → **Mở trên màn hình Chart** giữ coin, khung, khoảng.
  3. Nhập JSON sai tham số → gạch chân + khung "1 lỗi" + nút Lưu bị vô hiệu → sửa → **Lưu phiên bản nháp** → URL sang phiên bản mới.
  4. So sánh hai run → bảng tham số có dòng tô vàng → **AI so sánh** → khối nhận xét hiện.
  5. Tín hiệu: STOMP giả đẩy tín hiệu mới → dòng hiện ở đầu và được tô, không cần tải lại; 4 thẻ thống kê hiện.
  6. **Tạo phiên từ ý tưởng** → job xong → mở chi tiết phiên có thẻ Ngân sách và bảng xếp hạng.
  7. Coin:
     - bật/tắt có xác nhận;
     - thêm symbol sai → lỗi `SYMBOL_NOT_FOUND`;
     - bấm dòng → panel bên phải đổi coin;
     - panel có cờ "dữ liệu chậm" sau 15 s không có tin (đồng hồ giả của Playwright `page.clock`).
  8. Vận hành: OPERATOR thấy 3 thẻ trạng thái, Hàng đợi backtest và AI job; huỷ một run QUEUED.
  9. Mobile 375×812:
     - Thư viện rule đi từ danh sách sang chi tiết rồi quay lại;
     - Chart có nút "Lớp (n)";
     - Coin mở chi tiết toàn màn hình;
     - mọi bảng dạng thẻ.
- [ ] **Step 2:** `npm run e2e` → toàn bộ (P4 + P5 + feature cũ) PASS. `npm run test` → 100% PASS. `npm run lint` và `npm run build` → sạch.
- [ ] **Step 3:**
  - Chụp 8 màn hình ở 1440×900 với dữ liệu mock giống mockup, đặt cạnh `mockups/png/*` và chạy `/design-review`.
  - Sửa mọi lệch về bố cục, thứ tự, nhãn và màu trạng thái.
  - Kiểm 375px.
  - Dừng dev server sau khi kiểm.
- [ ] **Step 4: Commit** — `git commit -m "test(trade-bot): e2e for phase 5 screens"`

---

## Ngoài phạm vi đợt này

- Heatmap độ nhạy tham số của phiên thử nghiệm: không có trong spec REQ-016 lẫn mockup. Muốn làm thì thêm vào spec trước.

## Self-Review

- REQ-014 → Task 4.
- REQ-016 → Task 7.
- REQ-017 → Task 5.
- REQ-018 → Task 6.
- REQ-019 → Task 8.
- REQ-025 → Task 1.
- REQ-026 → Task 9.
- REQ-027 → Task 3.
- REQ-040 (catalog theo con trỏ) → Task 6.
- REQ-050 (khung phụ, vạch dọc, toàn màn hình) → Task 1.
- REQ-051 → Task 2.
- REQ-065 → Task 4 (`COMPARE_RUNS`), Task 6 (`DRAFT_RULE`), Task 7 (`EXPLORE_IDEA`).
- PERF-002 → Task 5.
- PERF-004 → Task 1, 3.
- SEC-002 → Task 6, 7, 8, 9.
- Giống mockup → mỗi task có mục "Mockup", page ghép từ khung + lá, Task 10 Step 3 so ảnh.
- Quy tắc chia component (P4 Global Constraints) → mỗi task liệt kê component lá, component khung và page.
- Tiêu chí nghiệm thu "xem toàn bộ lệnh trên Chart", "xem rule trên chart 6 tháng", "bật/tắt coin" → Task 10.
