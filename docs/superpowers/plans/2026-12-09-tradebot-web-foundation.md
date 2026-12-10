# Trade Bot Web — Nền tảng giao diện (F) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dựng lại nền giao diện của `dev-tool-web` sau commit `86cba5c`: hai theme Sáng/Tối, khung app Menu 1 (thanh module + menu nhóm + Ctrl K), `app-table` mới, component shared còn thiếu, bọc thư viện chart và STOMP, và khung feature `trade-bot` rỗng chạy được.

**Architecture:**
- Theme: đổi giá trị token `--app-*` trong `tokens.css` (Sáng) và `dark.css` (Tối, dưới `[data-theme='dark']`), thêm token trạng thái. `ThemeService` giữ chế độ bằng signal.
- Khung app: viết lại `app-shell` gồm header, thanh module, menu nhóm, drawer mobile. Menu khai báo bằng cấu hình có kiểu, số đếm qua `MenuBadgeService`.
- Shared: thêm `app-table` (`TableConfig<T>`), `app-chip`, `app-progress-meter`, `app-kbd`, `app-split-layout`, `app-command-palette`, `app-price-chart`, `app-line-chart`; mở rộng `app-button`, `app-badge`, `app-tabs`, `app-drawer`, `app-filter-panel`, `app-summary-metric-card`. Mọi mở rộng có giá trị mặc định giữ hành vi cũ.
- Thư viện ngoài chỉ vào qua adapter (rule FE mục 12): `lightweight-charts` trong `shared/ui/patterns/price-chart` và `line-chart`, `@stomp/stompjs` trong `core/integrations/stomp`, `luxon` trong `shared/utils/date-time.ts`.

**Tech Stack:** Angular 21 (NgModule, `standalone: false`, Signals, OnPush), Tailwind 4, vitest (`ng test`), Storybook 10, Playwright. Thêm lại: `lightweight-charts@^5`, `@stomp/stompjs@^7`, `luxon@^3` + `@types/luxon`, `@fontsource-variable/inter`, `@fontsource/jetbrains-mono`.

**Spec:**
- Thiết kế giao diện: `docs/superpowers/specs/2026-12-09-tradebot-web-ui-redesign-design.md` (mục 3, 4).
- Spec chức năng: `docs/superpowers/specs/tradebot/dev-tool-web/README.md` (REQ-000, REQ-001, SEC-002, NFR-002).
- Rule FE: `docs/standards/rules/fe-code-structure-rules.md`.
- Mockup: canvas https://claude.ai/artifact/4W49eqbyGVvrPgDePrDwBJ, trang "Menu + 2 theme" (khung `Nav1`). Bản xuất: `docs/superpowers/specs/tradebot/dev-tool-web/mockups/v2/png/Nav1-{light,dark}.png`.

**Thứ tự plan:** F (plan này) → P4 `2026-12-09-tradebot-web-p4.md` (đợt 1) → P5 `2026-12-09-tradebot-web-p5.md` (đợt 2). Thay cho `2026-12-04-tradebot-web-p4.md` và `-p5.md`.

## Global Constraints

- Thư mục làm việc `web/dev-tool-web` (submodule). Nhánh của submodule: `feature/20261209_tradebot_web`. Không code trên `main`.
- Component mới: `standalone: false`, `ChangeDetectionStrategy.OnPush`, `input()`/`output()`/`model()`/`viewChild()`, `inject()`, `host: {}`; template và style ở file riêng khi template > 5 dòng. Component shared cũ viết bằng `@Input()` thì khi sửa giữ đúng kiểu đó.
- Shared không chứa chữ nghiệp vụ, không import `@features/**`, `@core/auth/**`.
- Màu, khoảng cách, bo góc, bóng qua `var(--app-*)`; không mã màu thô ngoài `tokens.css`/`dark.css`. Thiếu token thì thêm cả hai file.
- CSS mobile-first: style gốc cho màn hẹp, mở rộng bằng `@media (min-width: …)`. Mốc 768px, 1280px, 1440px. Không cuộn ngang ở 375px.
- Vùng bấm tối thiểu 44×44px trên mobile, 36px trên desktop; focus nhìn thấy được (`--app-focus-ring`); `prefers-reduced-motion` tắt chuyển động không cần thiết.
- Mọi chữ hiển thị (kể cả `aria-label`, `title`, placeholder) qua i18n key; shared dùng tiền tố `shared.*`, khung app dùng `layout.*`; đủ `vi` và `en`.
- Số liệu dùng `font-variant-numeric: tabular-nums` và font mono (`--app-font-mono`).
- Mỗi task: viết spec trước; `npm run test` 100% PASS; `npm run typecheck` sạch; `npm run lint` sạch (sau Task F1). Component có ≥ 3 trạng thái hiển thị có `*.stories.ts`.
- Trước khi làm giao diện: chạy skill UI/UX Pro Max (`ui-ux-pro-max:ui-ux-pro-max`) và Taste; đối chiếu ảnh mockup ở 1440px, tự kiểm ở 375px, cả hai theme.
- Commit nhỏ theo task, thông điệp dạng `feat(shared-ui): …`, `feat(app-shell): …`.

## Review Focus

1. **Đổi theme khi trang có chart đang mở.** Chart phải vẽ lại bằng màu token mới ngay, không cần tải lại. Test ở Task F8.
2. **Bảng 0 dòng, 1 dòng, 500 dòng, dòng có ô link.** Rỗng hiện `app-empty-state`; bấm link trong ô không kích hoạt `rowClick`; 375px không cuộn ngang khi dùng `mobileLayout: 'cards'`. Test ở Task F4.
3. **Người dùng thiếu quyền.** Mục menu ẩn, nhóm rỗng ẩn luôn tiêu đề nhóm; Ctrl K không gợi ý màn thiếu quyền. Test ở Task F5 và F6.
4. **STOMP rớt rồi nối lại nhiều lần.** Mỗi topic chỉ đăng ký một lần sau khi nối lại; `status()` về `connected`; token mới được gắn mỗi lần nối. Test ở Task F7.
5. **Theme đã lưu không hợp lệ trong `localStorage`, hoặc trình duyệt chặn `localStorage`.** Rơi về theo hệ thống, không ném lỗi. Test ở Task F2.

---

## File Structure

```
src/theme/tokens.css, dark.css, layout.css, fonts.css            (F2)
src/app/core/theme/theme.service.ts                               (F2)
src/app/core/http/http-params.ts, error-message.ts, base-response.model.ts (unwrapData)  (F3)
src/app/core/integrations/stomp/realtime-client.ts, stomp-realtime-client.ts             (F7)
src/app/shared/utils/date-time.ts, number-format.ts               (F3)
src/app/shared/ui/primitives/button, data-display/badge, primitives/tabs,
                  overlay/drawer, layout/filter-panel, data-display/summary-metric-card  (F3 mở rộng)
src/app/shared/ui/data-display/chip/, feedback/progress-meter/, primitives/kbd/,
                  layout/split-layout/                            (F3 mới)
src/app/shared/ui/patterns/table/                                 (F4)
src/app/shared/ui/patterns/command-palette/                       (F6)
src/app/shared/ui/patterns/price-chart/, patterns/line-chart/     (F8)
src/app/app-shell/navigation/{header,module-rail,side-menu,mobile-nav}/, config/, menu-badge.service.ts (F5)
src/app/features/trade-bot/{trade-bot.module.ts, trade-bot.routes.ts, trade-bot.constants.ts,
                  pages/placeholder/, testing/trade-bot-mock.interceptor.ts}               (F9)
src/app/core/i18n/features/trade-bot.i18n.json                    (F9)
eslint.config.mjs, .storybook/                                    (F1)
e2e/app-shell.spec.ts, e2e/shared-ui.spec.ts                      (F5, F9)
```

---

### Task F1: Công cụ: ESLint, Storybook, phụ thuộc

**Package:** gốc `web/dev-tool-web` (`package.json`, `eslint.config.mjs`, `.storybook/`)

**Files:**
- Create: `eslint.config.mjs`, `.storybook/main.ts`, `.storybook/preview.ts`
- Modify: `package.json`, `package-lock.json`, `angular.json` (thêm `src/theme/fonts.css` vào `styles`)

**Interfaces:**
- Produces: `npm run lint`, `npm run storybook`, `npm run typecheck` chạy được. Storybook có toolbar đổi theme (đặt `data-theme` trên `<html>`).

- [ ] **Step 1:** Cài phụ thuộc: `npm i lightweight-charts@^5 @stomp/stompjs@^7 luxon@^3 @fontsource-variable/inter @fontsource/jetbrains-mono` và `npm i -D @types/luxon`.
- [ ] **Step 2:** Viết `eslint.config.mjs` (flat config) dùng `@eslint/js`, `typescript-eslint`, `@angular-eslint`. Có rule `no-restricted-imports`:
  - cấm `primeng/*` ở mọi nơi;
  - cấm `lightweight-charts` ngoài `src/app/shared/ui/patterns/{price-chart,line-chart}/*.adapter.ts`;
  - cấm `@stomp/stompjs` ngoài `src/app/core/integrations/stomp/`;
  - cấm `luxon` ngoài `src/app/shared/utils/date-time.ts`;
  - cấm `@features/*` trong `src/app/shared/**`.
- [ ] **Step 3:** Viết `.storybook/main.ts` (framework `@storybook/angular`, stories `src/**/*.stories.ts`, addon a11y, docs) và `preview.ts` (nạp `tokens.css`, `dark.css`, `fonts.css`; global `theme` có hai giá trị `light`, `dark`).
- [ ] **Step 4:** Chạy `npm run lint` → 0 lỗi (sửa lỗi có sẵn nếu có, không tắt rule). `npm run build-storybook` → thành công. `npm run test` → PASS.
- [ ] **Step 5: Commit** — `git commit -m "chore(web): eslint flat config with import boundaries, storybook config, chart/stomp/luxon/font deps"`

### Task F2: Hai theme Sáng/Tối và `ThemeService`

**Package:** `src/theme/`, `src/app/core/theme/`

**Files:**
- Modify: `src/theme/tokens.css`, `src/theme/dark.css`, `src/theme/layout.css`, `src/app/core/theme/theme.service.ts`
- Create: `src/theme/fonts.css`, `src/theme/tokens.spec.ts`
- Test: `src/app/core/theme/theme.service.spec.ts`

**Interfaces:**
- Produces:
  - Token đổi giá trị theo bảng mục 3 của design: `--app-bg`, `--app-surface`, `--app-surface-alt` (= bề mặt 2), `--app-border`, `--app-border-strong`, `--app-text`, `--app-text-muted`, `--app-input-bg`, `--app-primary`, `--app-control-on-primary`, `--app-shadow-overlay`, `--app-overlay-bg`. Bỏ nền "sao/vệt" (`--app-layout-stars*`, `--app-layout-streaks*`) và nền trong suốt `rgba(255,255,255,.7x)`: bề mặt là màu đặc.
  - Token mới (cả hai theme): `--app-link`, `--app-active-bg`, `--app-active-text`, `--app-active-border`, `--app-ok-bg`, `--app-ok-text`, `--app-ok`, `--app-bad-bg`, `--app-bad-text`, `--app-bad`, `--app-bad-border`, `--app-warn-bg`, `--app-warn-text`, `--app-warn-border`, `--app-ai-bg`, `--app-ai-border`, `--app-ai-text`, `--app-neutral-bg`, `--app-neutral-text`, `--app-candle-up`, `--app-candle-down`, `--app-chart-bg`, `--app-chart-grid`, `--app-chart-zone`, `--app-chart-ma`, `--app-font-sans` (`'Inter Variable', system-ui, sans-serif`), `--app-font-mono` (`'JetBrains Mono', ui-monospace, monospace`).
  - Token `--app-control-ai-bg|-border|-text` trỏ tới `--app-ai-*` (cho variant `ai`).
  - `ThemeService`: `readonly mode: Signal<'light' | 'dark'>`, `setMode(mode)`, `toggle()`. Đặt `data-theme` trên `<html>`, lưu khoá `app.theme` trong `localStorage`; chưa lưu thì theo `prefers-color-scheme`. Giữ `isDarkMode`, `setDarkMode`, `themeMode` cũ (đọc từ signal) để không vỡ nơi đang dùng.
  - Class tiện ích `.num` trong `layout.css`: font mono + `tabular-nums`.

- [ ] **Step 1: Test** `theme.service.spec.ts`:
  - chưa lưu, hệ thống tối → `mode() === 'dark'`, `<html data-theme="dark">`;
  - `toggle()` → `'light'`, `localStorage['app.theme'] === 'light'`;
  - `localStorage['app.theme'] = 'blue'` → bỏ qua, theo hệ thống;
  - `localStorage.getItem` ném lỗi → không ném ra ngoài, theo hệ thống.
- [ ] **Step 2: Test** `tokens.spec.ts`: đọc `tokens.css` và `dark.css` dạng raw, mọi token trong danh sách "Token mới" có mặt ở cả hai file; tỷ lệ tương phản (hàm tính luminance trong spec) của các cặp `--app-text`/`--app-bg`, `--app-text-muted`/`--app-surface`, `--app-ok-text`/`--app-ok-bg`, `--app-bad-text`/`--app-bad-bg`, `--app-warn-text`/`--app-warn-bg`, `--app-ai-text`/`--app-ai-bg`, `--app-control-on-primary`/`--app-primary` đều ≥ 4.5 ở cả hai theme.
- [ ] **Step 3:** Chạy `npm run test -- theme tokens` → FAIL.
- [ ] **Step 4:** Sửa token và `ThemeService` như Interfaces. `fonts.css` import `@fontsource-variable/inter` và `@fontsource/jetbrains-mono/400.css`, `600.css`.
- [ ] **Step 5:** `npm run test` → PASS. Mở app ở cả hai theme, chụp so với `Nav1-{light,dark}.png` (màu nền, chữ, primary).
- [ ] **Step 6: Commit** — `git commit -m "feat(theme): light indigo and dark terminal themes with status tokens and theme signal"`

### Task F3: Util chung và mở rộng shared nhỏ

**Package:** `src/app/core/http/`, `src/app/shared/utils/`, `src/app/shared/ui/{primitives,data-display,feedback,layout,overlay}/`

**Files:**
- Create: `core/http/http-params.ts`, `core/http/error-message.ts`, `shared/utils/date-time.ts`, `shared/utils/number-format.ts`, `shared/ui/data-display/chip/*`, `shared/ui/feedback/progress-meter/*`, `shared/ui/primitives/kbd/*`, `shared/ui/layout/split-layout/*`
- Modify: `core/http/base-response.model.ts`, `shared/ui/primitives/button/*`, `shared/ui/data-display/badge/*`, `shared/ui/primitives/tabs/*`, `shared/ui/overlay/drawer/*`, `shared/ui/layout/filter-panel/*`, `shared/ui/data-display/summary-metric-card/*`, `shared/ui/primitives/select-button/*`, `shared/shared.module.ts`, `core/i18n/common/common.i18n.json`
- Test: spec cạnh từng file; story cho chip, progress-meter, split-layout và variant mới của button/badge.

**Interfaces:**
- Produces:
  - `toHttpParams(criteria: object): HttpParams`: bỏ `null`/`undefined`/`''`; mảng thành nhiều giá trị cùng khoá; `Date` thành ISO.
  - `unwrapData<T>(response: BaseResponse<T>): T`: ném `ApiEnvelopeError` (có `errorCode`, `errorMessage`, `status`, `data`) khi có `errorCode` hoặc thiếu `data`.
  - `extractErrorMessage(error: unknown): string | null`: lấy `error.error.errorMessage` của `HttpErrorResponse` hoặc `ApiEnvelopeError.errorMessage`.
  - `extractErrorCode(error: unknown): string | null`.
  - `date-time.ts` (chỉ file này import `luxon`): `formatDateTime(iso, zone?: 'local' | 'utc'): string` (`dd/MM/yyyy HH:mm`), `formatDate(iso)`, `formatRelativeTime(iso, now?: Date, locale?: 'vi' | 'en'): string` ("5 phút trước", "hôm qua", "14/11" khi quá 7 ngày), `formatDuration(ms)` ("1:42", "2 giờ 05").
  - `number-format.ts`: `formatNumber(v, digits?)`, `formatPercent(v, digits = 1)` ("18.2%"), `formatSigned(v, digits = 2, suffix = '')` ("+1.40R", "−0.31R", dùng dấu trừ U+2212), `formatR(v)`; `null` → "—".
  - `app-button`: `ButtonVariant` thêm `'ai'` và `'destructive-outline'`; `@Input() pressed?: boolean` → `aria-pressed`; `@Input() shortcut?: string` hiện `app-kbd` trong nút.
  - `app-badge`: `BadgeVariant` thêm `'ai'`, `'neutral'`; `@Input() dot = false`. Map màu: `success` → `--app-ok-*`, `danger` → `--app-bad-*`, `warning` → `--app-warn-*`, `ai` → `--app-ai-*`, `neutral` → `--app-neutral-*`, `info` → `--app-active-*`.
  - `<app-chip [label] [variant] [count] [dot] [routerLink] [queryParams] [interactive] [removable] [selected] [disabled] [disabledReason] (chipClick) (remove)>`, `variant: 'default'|'link'|'success'|'danger'|'warning'|'ai'|'muted'`. Có `routerLink` → `<a>`; `interactive` → `<button>`; còn lại `<span>`. `link` có icon ↗ (SVG). `removable` → nút × có `aria-label` `shared.chip.remove`. Cao 28px (desktop), vùng bấm 44px trên mobile bằng padding ẩn.
  - `<app-progress-meter [value] [max] [label] [tone]="'default'|'success'|'warning'|'danger'|'ai'" [size]="'xs'|'sm'" [showValue] [indeterminate]>`: `role="progressbar"`, `aria-valuenow/min/max/valuetext`.
  - `<app-kbd [keys]="['Ctrl','K']">`: thẻ `<kbd>` font mono.
  - `<app-split-layout [asideWidth]="'sm'|'md'|'lg'" [breakpoint]="'lg'|'xl'" [stickyAside]>` slot `[split-main]`, `[split-aside]`; output `wideChange: boolean` (dùng `BreakpointObserver` của CDK). `xl` = 1280px.
  - `app-tabs`: `AppTabItem` thêm `count?`, `disabled?`, `id?`; `role="tablist"`/`tab`/`tabpanel`, `aria-selected`, `aria-controls`, roving `tabindex`, phím ←/→/Home/End; mobile một hàng cuộn ngang.
  - `app-drawer`: `DrawerSize` thêm `'wide'` (`min(100vw, max(62vw, 56rem))`); dưới 768px mọi size thành toàn màn hình; `@Input() modal = true` (`false` không backdrop, không giữ focus); slot `[drawer-actions]`; `aria-labelledby` trỏ tới tiêu đề.
  - `app-filter-panel`: `@Input() layout: 'drawer'|'inline' = 'drawer'`; `@Input() mode: 'manual'|'auto' = 'manual'` (`auto` ẩn nút Áp dụng/Đặt lại, phát `apply` sau `searchDebounceMs`); `FilterPanelType` thêm `'chip-toggle'` (nhóm `app-chip` chọn được, có `count`); slot `[filter-actions]`.
  - `app-summary-metric-card`: `@Input() hint?: string`, `@Input() tone: 'default'|'success'|'danger'|'warning' = 'default'` (viền và nền nhạt theo tone, giá trị đổi màu), `@Input() density: 'default'|'compact' = 'default'`.
  - `SelectOption` của `app-select-button` thêm `count?: number` → nhãn "Chờ AI · 3".

- [ ] **Step 1: Test util:**
  - `toHttpParams({a: 1, b: null, c: '', d: ['x','y']})` → `a=1&d=x&d=y`;
  - `unwrapData({status: 200, data: {x: 1}})` → `{x: 1}`; `unwrapData({status: 409, errorCode: 'AI_JOB_ALREADY_RUNNING', errorMessage: 'm', data: {jobId: 'j1'}})` → ném `ApiEnvelopeError` có `data.jobId === 'j1'`;
  - `extractErrorMessage(new HttpErrorResponse({error: {errorMessage: 'Không đủ quyền'}}))` → `'Không đủ quyền'`; `extractErrorMessage('x')` → `null`;
  - `formatRelativeTime('2026-12-09T10:00:00Z', new Date('2026-12-09T12:00:00Z'), 'vi')` → `'2 giờ trước'`; 1 ngày → `'hôm qua'`; 10 ngày → `'29/11'`;
  - `formatSigned(-0.31, 2, 'R')` → `'−0.31R'`; `formatPercent(null)` → `'—'`.
- [ ] **Step 2: Test component:**
  - button `variant='ai'` có lớp `app-button--ai`; `pressed=true` → `aria-pressed="true"`;
  - badge `dot` → có phần tử chấm `aria-hidden`;
  - chip: có `routerLink` → `<a>`; `removable` bấm × → `remove` phát, `chipClick` không phát; `disabled` → `aria-disabled="true"`, bấm không phát;
  - progress `value=40, max=87` → `aria-valuenow="40"`, thanh rộng 46%;
  - tabs: phím → chuyển focus sang tab kế, phát `valueChange`; `count: 312` hiện "312"; tab `disabled` có `aria-disabled`;
  - drawer `modal=false` → không có backdrop; viewport 375px → lớp toàn màn hình;
  - filter-panel `mode='auto'` → không có nút Áp dụng, đổi giá trị → `apply` sau debounce (fake timer);
  - split-layout viewport 1280 → hai cột, `wideChange(true)`; 1024 → xếp chồng, `wideChange(false)`;
  - metric card `tone='danger'`, `hint='ngưỡng ≤ 20%'` → có lớp danger, hiện hint.
- [ ] **Step 3:** `npm run test` → FAIL ở các spec mới.
- [ ] **Step 4:** Cài đặt như Interfaces; khai báo và export component mới trong `SharedModule`; thêm key `shared.chip.remove`, `shared.progress.*`.
- [ ] **Step 5:** `npm run test` → PASS. Thêm story; `npm run build-storybook` thành công.
- [ ] **Step 6: Commit** — `git commit -m "feat(shared-ui): http and format utils, chip, progress meter, kbd, split layout; ai variants, accessible tabs, wide drawer, inline filter"`

### Task F4: `app-table` mới với `TableConfig<T>`

**Package:** `src/app/shared/ui/patterns/table/`

**Files:**
- Create: `patterns/table/table-config.model.ts`, `patterns/table/table.component.{ts,html,css}`, `patterns/table/table-cell.directive.ts`, `patterns/table/table.component.spec.ts`, `patterns/table/table.stories.ts`
- Modify: `shared/shared.module.ts`

**Interfaces:**
- Produces:
  ```ts
  export interface TableColumn<T> {
    readonly key: string;                       // id cột, cũng là khoá sort gửi BE
    readonly header: string;                    // key i18n
    readonly type: 'text' | 'number' | 'custom';
    readonly value?: (row: T) => string | number | null; // text/number
    readonly customTemplateKey?: string;        // type 'custom'
    readonly align?: 'start' | 'end';
    readonly width?: string;                    // giá trị grid, ví dụ '1.9fr'
    readonly mono?: boolean;
    readonly sortable?: boolean;
    readonly hideBelow?: 'md' | 'lg' | 'xl';
    readonly mobilePriority?: 1 | 2 | 3;        // hiện trong thẻ mobile
    readonly tone?: (row: T) => 'danger' | 'success' | 'warning' | 'muted' | null;
    readonly headerTooltip?: string;            // key i18n
  }
  export interface TableConfig<T> {
    readonly columns: readonly TableColumn<T>[];
    readonly rowKey: (row: T) => string;
    readonly rowAriaLabel?: (row: T) => string; // chữ đã dịch hoặc key
    readonly rowClass?: (row: T) => 'is-highlight' | 'is-danger' | 'is-warning' | 'is-new' | null;
    readonly selection?: { readonly max?: number };
    readonly mobileLayout?: 'scroll' | 'cards';
    readonly emptyTitle?: string;
    readonly emptyDescription?: string;
  }
  export interface TableSort { readonly key: string; readonly direction: 'asc' | 'desc'; }
  export interface TablePage { readonly page: number; readonly size: number; readonly totalElements: number; }
  ```
  - `<app-table [config] [rows] [loading] [error] [page] [sort] [activeRowKey] [selectedKeys] [clickableRows]
     (rowClick) (pageChange) (sortChange) (selectionChange) (retry)>` với ô custom: `<ng-template appTableCell="latestRun" let-row>`.
  - Dựng bằng `role="table"`/`row`/`columnheader`/`cell` trên lưới CSS (`grid-template-columns` từ `width`), không dùng thẻ `<table>` để làm được chế độ thẻ.
  - Dòng **không** bọc trong `<a>`. Khi `clickableRows`: dòng có `tabindex="0"`, Enter/Space phát `rowClick`; bấm chuột vào phần tử tương tác bên trong (`a, button, input, [role=switch]`) thì không phát `rowClick` (kiểm `event.target.closest(...)`).
  - `activeRowKey` → `aria-current="true"` + nền `--app-active-bg`.
  - `loading` → `app-skeleton-table` đúng số cột; `error` → `app-error-state` có nút thử lại; 0 dòng → `app-empty-state`.
  - Phân trang phía server bằng `app-paginator` (`page` 0-based).
  - Header dính khi cuộn trong vùng nội dung (`position: sticky`).
  - `mobileLayout: 'cards'` dưới 768px: mỗi dòng thành thẻ, chỉ hiện cột có `mobilePriority` theo thứ tự 1, 2, 3; ô custom vẫn render.
  - `@for` track theo `rowKey`.

- [ ] **Step 1: Test** `table.component.spec.ts`:
  - 3 cột, 2 dòng → 2 phần tử `role="row"` trong thân, giá trị đúng; cột `mono` có lớp `num`;
  - bấm dòng → `rowClick` với dòng đó; bấm `<a>` trong ô custom → `rowClick` không phát;
  - Enter trên dòng có focus → `rowClick`;
  - `rowClass` trả `is-danger` → dòng có lớp;
  - `selection.max = 2`, đã chọn 2 → checkbox dòng thứ ba `disabled`;
  - `activeRowKey='b'` → dòng b có `aria-current="true"`;
  - `loading` → có skeleton, không có dòng; `error='Lỗi X'` → `app-error-state` hiện "Lỗi X", bấm thử lại → `retry`; `rows=[]` → `app-empty-state`;
  - bấm tiêu đề cột `sortable` → `sortChange({key, direction:'desc'})`, bấm lần nữa → `'asc'`;
  - viewport 375 với `mobileLayout:'cards'` → không có `role="columnheader"` hiện, mỗi dòng là thẻ chứa đúng các cột `mobilePriority`.
- [ ] **Step 2:** `npm run test -- table` → FAIL.
- [ ] **Step 3:** Cài đặt như Interfaces.
- [ ] **Step 4:** `npm run test` → PASS. Story: có dữ liệu, rỗng, đang tải, lỗi, chế độ thẻ, theme tối.
- [ ] **Step 5: Commit** — `git commit -m "feat(shared-ui): app-table with typed TableConfig, custom cells, row click without nested links, mobile cards"`

### Task F5: Khung app Menu 1

**Package:** `src/app/app-shell/`, `src/app/shared/ui/primitives/icon/`

**Files:**
- Create: `shared/ui/primitives/icon/app-icon.component.{ts,html,spec.ts}` (+ `app-icon.icons.ts`), `navigation/module-rail/module-rail.component.{ts,html,css,spec.ts}`, `navigation/nav-groups/nav-groups.component.{ts,html,css,spec.ts}`, `navigation/mobile-nav/mobile-nav.component.{ts,html,css,spec.ts}`, `navigation/theme-switch/theme-switch.component.{ts,html,css,spec.ts}`, `navigation/menu-badge.service.ts` (+ spec), `navigation/config/app-modules.config.ts`
- Modify: `navigation/header/header.component.*`, `navigation/side-menu/*` (thay bằng `nav-groups`, xoá file cũ nếu không còn chỗ dùng), `navigation/config/menu.config.ts` (+ spec), `layouts/base/base.layout.*`, `core/i18n/features/layout.i18n.json`
- Test: `e2e/app-shell.spec.ts`

**Interfaces:**
- Produces:
  ```ts
  export interface AppNavItem {
    readonly id: string;                         // 'tradeBot.setups'
    readonly label: string;                      // key i18n
    readonly icon: AppIconName;                  // tên SVG nội bộ
    readonly route: string;                      // '/trade-bot/setups'
    readonly permissions: readonly AppPermission[];
    readonly badgeSource?: string;               // 'tradeBot.awaitingThreads'
    readonly badgeTone?: 'warning' | 'ai';
    readonly enabled?: boolean;                  // false: ẩn tới khi màn xong
  }
  export interface AppNavGroup { readonly id: string; readonly label: string; readonly items: readonly AppNavItem[]; readonly collapsible: boolean; }
  export interface AppModule { readonly id: string; readonly label: string; readonly icon: AppIconName; readonly rootRoute: string; readonly groups: readonly AppNavGroup[]; }
  export const APP_MODULES: readonly AppModule[];
  ```
  - `APP_MODULES` có module `tradeBot` với 4 nhóm và 10 mục đúng thứ tự mục 4 của design: GHIM (`setups`, `discussions`), PHÂN TÍCH (`chart`, `signals`, `compare`), NGHIÊN CỨU (`experiments`, `rules`), HỆ THỐNG (`instruments`, `operations`, `aiJobs`). `operations` cần `TRADE_BOT_RUNTIME_OPERATE`, còn lại `TRADE_BOT_READ`. Mọi mục `enabled: false` trừ khi plan của màn đó bật.
  - `MenuBadgeService`: `register(source: string, count: Signal<number | null>): void`, `count(source): Signal<number | null>`.
  - `AppIconName` và bộ SVG nội bộ (`shared/ui/primitives/icon/app-icon.component`, nét 1.8, `aria-hidden`): `trend`, `flow`, `bot`, `file`, `clock`, `gear`, `search`, `panel`, `chevron-down`, `chevron-right`, `menu`, `chart`, `signal`, `compare`, `flask`, `book`, `coin`, `pulse`, `sparkle`, `close`. Tạo component này trong `shared/ui/primitives/icon/` ở task này.
  - Header 52px: logo + tên app; nút tìm hiển thị "Tìm… Ctrl K" (mở palette ở F6); `<app-theme-switch>` (hai nút Sáng/Tối, `aria-pressed`); avatar có menu Đăng xuất.
  - Bố cục theo design mục 4: ≥ 1280 rail 64 + nhóm 224; 768–1279 rail + flyout; < 768 header mobile 56 + `mobile-nav` (drawer trái toàn chiều cao, Esc đóng, focus trả về nút menu).
  - Nhóm gập lưu `localStorage['app.nav.collapsed']` (mảng id); nhóm có mục đang mở luôn mở; nhóm không còn mục nào sau lọc quyền và `enabled` thì ẩn.
  - Mục đang mở có `aria-current="page"`, nền `--app-active-bg`, viền trái 3px `--app-primary`.

- [ ] **Step 1: Test unit:**
  - `menu.config.spec.ts`: 4 nhóm, 10 mục đúng thứ tự; `operations` yêu cầu `TRADE_BOT_RUNTIME_OPERATE`;
  - `nav-groups.component.spec.ts`: quyền VIEWER → không có mục `operations`; nhóm HỆ THỐNG còn `instruments` và `aiJobs`; mọi mục `enabled:false` của nhóm → tiêu đề nhóm không render; gập nhóm → lưu id; route hiện tại `/trade-bot/discussions` → mục có `aria-current="page"`; badge signal 3 → "3", 0 → không render;
  - `theme-switch.component.spec.ts`: bấm Tối → `ThemeService.setMode('dark')`, nút Tối `aria-pressed="true"`;
  - `menu-badge.service.spec.ts`: `count('x')` trước `register` → `null`, sau → giá trị signal.
- [ ] **Step 2:** FAIL → cài đặt → `npm run test` PASS.
- [ ] **Step 3: E2E** `e2e/app-shell.spec.ts` (dùng route mock, không cần Keycloak thật khi `dangerouslySkipPermissions`): ở 1440 thấy rail, nhóm và header; đổi theme → `html[data-theme=dark]`; ở 375 bấm nút menu → drawer mở, Esc đóng, focus về nút menu; không cuộn ngang ở 375. `npm run e2e -- app-shell` PASS, tắt dev server sau khi chạy.
- [ ] **Step 4: Commit** — `git commit -m "feat(app-shell): module rail, grouped collapsible nav with badges, theme switch, mobile nav drawer"`

### Task F6: Bảng lệnh Ctrl K

**Package:** `src/app/shared/ui/patterns/command-palette/`, `src/app/app-shell/navigation/`

**Files:**
- Create: `shared/ui/patterns/command-palette/command-palette.component.{ts,html,css,spec.ts,stories.ts}`, `shared/ui/patterns/command-palette/command-palette.models.ts`, `app-shell/navigation/command-search.service.ts` (+ spec)
- Modify: `app-shell/navigation/header/*`, `layouts/base/base.layout.*`

**Interfaces:**
- Produces:
  - `CommandItem { id: string; label: string; group: string; hint?: string; route: string; queryParams?: Record<string, string> }` (label, group là chữ đã dịch hoặc mã thô như mã setup).
  - `<app-command-palette [open] [items] [loading] [placeholder] (query) (pick) (closed)>`: dialog modal, ô tìm tự focus, danh sách `role="listbox"`, ↑/↓/Enter/Esc, nhóm theo `group`, giữ focus trong dialog, trả focus khi đóng.
  - `CommandSearchService` (root): `registerProvider(id: string, provider: (q: string) => Observable<CommandItem[]>)`; mặc định có provider `nav` lấy các mục menu đã lọc quyền và `enabled`. Kết quả gộp, debounce 150 ms, `switchMap` huỷ request cũ.
  - Phím tắt toàn cục Ctrl K / ⌘K mở palette (đăng ký qua `host: {'(document:keydown)': …}` ở `BaseLayout`), không bắt khi đang gõ trong `textarea`/`input` khác ngoài ô tìm.

- [ ] **Step 1: Test:**
  - palette: gõ "thảo" → phát `query('thảo')`; ↓ rồi Enter → `pick` với mục thứ hai; Esc → `closed`;
  - service: provider `nav` với VIEWER không trả `operations`; hai provider → gộp theo nhóm; gõ nhanh hai lần → chỉ kết quả lần sau.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(app-shell): ctrl+k command palette with pluggable search providers"`

### Task F7: Realtime STOMP

**Package:** `src/app/core/integrations/stomp/`

**Files:**
- Create: `realtime-client.ts`, `stomp-realtime-client.ts`, `stomp-realtime-client.spec.ts`, `realtime.providers.ts`
- Modify: `src/enviroment/environment.ts`, `environment.prod.ts` (giữ `ws.tradeBotWs`; thêm `tradeBotMock: false`)

**Interfaces:**
- Produces:
  ```ts
  export type RealtimeStatus = 'connected' | 'connecting' | 'disconnected';
  export interface RealtimeClient {
    readonly status: Signal<RealtimeStatus>;
    readonly fallback: Signal<boolean>;          // true khi mất kết nối quá 5 s
    watch<T>(topic: string): Observable<T>;
  }
  export const TRADE_BOT_REALTIME = new InjectionToken<RealtimeClient>('TRADE_BOT_REALTIME');
  export const STOMP_CLIENT_FACTORY = new InjectionToken<(url: string) => StompLikeClient>('STOMP_CLIENT_FACTORY');
  ```
  - `StompRealtimeClient` (file duy nhất import `@stomp/stompjs`): nối lười khi có `watch` đầu tiên; `reconnectDelay` 5000; heartbeat 10000/10000; `beforeConnect` gắn `Authorization: Bearer <token mới>` lấy từ `KeycloakService`; mỗi topic một subscription dùng chung (`share` + đếm subscriber); tự đăng ký lại sau khi nối lại; ngắt kết nối khi không còn topic nào.
  - `provideTradeBotRealtime()` trong `realtime.providers.ts` gắn `TRADE_BOT_REALTIME` với URL `environment.ws.tradeBotWs`.

- [ ] **Step 1: Test** (client giả qua `STOMP_CLIENT_FACTORY`):
  - hai `watch('/topic/signals')` → `subscribe` một lần; huỷ cả hai → `unsubscribe` và `deactivate`;
  - mất kết nối, sau 5 s (fake timer) → `fallback() === true`; nối lại → `fallback() === false`, topic đăng ký lại đúng một lần;
  - nối lại ba lần liên tiếp → vẫn một subscription mỗi topic;
  - `beforeConnect` lần hai dùng token mới.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: Commit** — `git commit -m "feat(core): stomp realtime client with shared subscriptions, resubscribe and fallback flag"`

### Task F8: Chart dùng chung

**Package:** `src/app/shared/ui/patterns/price-chart/`, `src/app/shared/ui/patterns/line-chart/`

**Files:**
- Create: `price-chart/price-chart.component.{ts,html,css,spec.ts,stories.ts}`, `price-chart/price-chart.models.ts`, `price-chart/lightweight-price-chart.adapter.ts` (+ spec), `line-chart/line-chart.component.{ts,html,css,spec.ts,stories.ts}`, `line-chart/line-chart.models.ts`, `line-chart/lightweight-line-chart.adapter.ts` (+ spec)
- Modify: `shared/utils/theme-colors.ts` (thêm `readChartPalette(): ChartPalette`), `shared/shared.module.ts`

**Interfaces:**
- Produces:
  ```ts
  // price-chart.models.ts — kiểu của dự án, không lộ kiểu thư viện
  export interface PriceBar { time: number; open: number; high: number; low: number; close: number; volume?: number; live?: boolean; }
  export interface ChartMarker { id: string; time: number; position: 'above' | 'below'; shape: 'arrowUp' | 'arrowDown' | 'circle' | 'square'; tone: 'up' | 'down' | 'ok' | 'bad' | 'ai' | 'muted'; text?: string; }
  export interface PriceLine { id: string; price: number; tone: 'up' | 'down' | 'ma' | 'zone' | 'muted'; dashed?: boolean; label?: string; }
  export interface PriceBand { id: string; from: number; to: number; top: number; bottom: number; tone: 'zone' | 'up' | 'down' | 'ai'; label?: string; }
  export interface LineOverlay { id: string; points: { time: number; value: number }[]; tone: 'ma' | 'zone' | 'ai' | 'muted'; label?: string; }
  export interface VerticalMarker { id: string; time: number; label: string; tone: 'muted' | 'active'; }
  export interface SubPane { id: 'rsi' | 'volume'; points: { time: number; value: number }[]; }
  export interface VisibleRange { from: number; to: number; }
  ```
  - `<app-price-chart [bars] [markers] [lines] [bands] [overlays] [verticals] [subPanes] [utc] [height] [ariaLabel]
     (markerClick) (visibleRangeChange) (crosshairMove)>`.
  - `<app-line-chart [series: {id, label, tone: 'primary'|'muted'|'ok'|'bad'|'ai', dashed?, points}[]] [height] [ariaLabel] [compact]>` cho đường vốn, sparkline độ trễ, weight.
  - Adapter là class thường, tạo trong `afterNextRender`, huỷ trong `DestroyRef.onDestroy`; màu lấy từ `readChartPalette()` (đọc `--app-chart-*`, `--app-candle-*`, `--app-ai-text`…); `effect` theo `ThemeService.mode()` gọi `adapter.applyPalette(readChartPalette())`.
  - Chart có `role="img"` + `aria-label`; kèm bảng dữ liệu ẩn cho trình đọc màn hình không cần ở chart nến (tooltip và bảng facts của màn thay thế).

- [ ] **Step 1: Test adapter** (mock `lightweight-charts` bằng `vi.mock`): `setBars` đổi `PriceBar` sang dữ liệu nến của thư viện đúng trường; `setMarkers` map `tone` sang màu palette; `applyPalette` gọi `applyOptions` của chart và series; `destroy` gỡ listener và `remove()`.
- [ ] **Step 2: Test component:** đổi `ThemeService` sang tối → adapter nhận `applyPalette` với `--app-chart-bg` tối; bấm marker (giả lập sự kiện adapter) → `markerClick` phát id; component không import `lightweight-charts`.
- [ ] **Step 3:** FAIL → cài đặt → PASS. Story: nến + marker + dải vùng, rỗng, theme tối; line-chart hai đường (một nét đứt).
- [ ] **Step 4: Commit** — `git commit -m "feat(shared-ui): price and line chart wrappers over lightweight-charts with theme-aware palette"`

### Task F9: Khung feature `trade-bot`

**Package:** `src/app/features/trade-bot/`, `src/app/core/i18n/features/`

**Files:**
- Create: `features/trade-bot/trade-bot.module.ts`, `trade-bot.routes.ts`, `trade-bot.constants.ts`, `trade-bot.routes.spec.ts`, `trade-bot.i18n.spec.ts`, `testing/trade-bot-mock.interceptor.ts` (+ spec), `testing/mock-db.ts`, `core/i18n/features/trade-bot.i18n.json`
- Modify: `features/app-feature.module.ts` (route `trade-bot` dùng `loadChildren`, đặt trước `errorRoutes`), `core/i18n/i18n.service.ts` (thêm `tradeBotTranslations`), `app-routing/app-routing.module.ts` (route gốc `''` chuyển `trade-bot`)

**Interfaces:**
- Produces:
  - `TRADE_BOT_ROUTES` trong `trade-bot.constants.ts`: `setups`, `setup(code)`, `run(runId, query?)`, `discussions`, `aiJobs`, `aiJob(id)`, `chart(query?)`, `compare(a, b)`, `signals`, `rules`, `rule(code)`, `rulePreview(code)`, `experiments`, `experiment(id)`, `instruments`, `operations`.
  - `tradeBotRoutes`: `''` → `setups`; mỗi route con có `canActivate: [permissionGuard]`, `data.permissions` theo menu. Ở plan F chỉ có route `''` (chuyển hướng) và các route trỏ tới `TbComingSoonPage` (trang trống có `app-empty-state`, chỉ để khung chạy); P4 và P5 thay bằng page thật.
  - Tiền tố selector `tb-` ghi ở đầu `trade-bot.module.ts`.
  - `TradeBotMockInterceptor`: chỉ đăng ký khi `environment.tradeBotMock === true` (mặc định `false`, không bật ở prod). Định tuyến theo `method + path` tới hàm trong `mock-db.ts`; trả envelope `{traceId, path, status, data}`; độ trễ 150 ms. P4/P5 thêm handler.
  - i18n `tradeBot.nav.*` (10 mục, 4 nhóm), `tradeBot.common.*` rỗng để các plan sau thêm.

- [ ] **Step 1: Test:**
  - `trade-bot.routes.spec.ts`: `''` chuyển `setups`; mọi route con có `permissionGuard`; `operations` cần `TRADE_BOT_RUNTIME_OPERATE`;
  - `trade-bot.i18n.spec.ts`: `vi` và `en` cùng tập key;
  - mock interceptor: `environment.tradeBotMock=false` → không chặn request; `true` + path chưa có handler → 404 envelope `errorCode: 'MOCK_NOT_FOUND'`.
- [ ] **Step 2:** FAIL → cài đặt → PASS.
- [ ] **Step 3: E2E** `e2e/shared-ui.spec.ts`: mở `/trade-bot` → chuyển `/trade-bot/setups`; ở 375 và 1440, theme sáng và tối, chụp ảnh khung so với mockup `Nav1`. Tắt dev server.
- [ ] **Step 4:** `npm run test`, `npm run lint`, `npm run typecheck`, `npm run build` → sạch.
- [ ] **Step 5: Commit** — `git commit -m "feat(trade-bot): lazy feature skeleton, route constants, i18n and contract mock interceptor"`

---

## Đối chiếu checklist review (rule FE mục 16)

| Mục checklist | Nằm ở task |
|---|---|
| File đúng thư mục; shared không import feature; feature đăng ký đủ module, route, i18n, spec | F1 (lint chặn import), F9 |
| Mỗi vùng mockup một component; không vượt giới hạn kích thước | F5 (rail, nhóm, theme switch, mobile nav tách riêng), F4, F6 |
| Lá không inject store/API/Router | F3, F4, F8 (component shared chỉ nhận input) |
| `standalone: false`, OnPush, `input()`/`output()`, `inject()` | Global Constraints, mọi task |
| Tên file/selector/output đúng mục 4–5 | F3–F9 (`app-*` cho shared, `tb-*` cho feature) |
| Union literal + `Record<Union, …>` | F4 (`TableColumn.type`, `tone`), F5 (`AppIconName`) |
| Không `any`, không `!`, mapper viết tay | Mọi task; lint F1 |
| Store `private`, công khai qua `computed` | (P4, P5) |
| `subscribe` có `takeUntilDestroyed`; không lồng | F6, F7 |
| API không `catchError`; lỗi hiện `errorMessage` BE | F3 (`unwrapData`, `extractErrorMessage`), F4 (`error` của bảng) |
| Chỉ `app-*`; không `primeng`, không `::ng-deep` | F1 (lint), F3–F8 |
| Mở rộng shared có mặc định giữ hành vi cũ, có spec và story | F3, F4, F8 |
| Thư viện ngoài chỉ trong adapter, kiểu không lọt ra | F1 (lint), F7, F8 |
| Token, tím chỉ ở `ai`, mobile-first, không cuộn ngang 375 | F2, F3, F5 (E2E 375) |
| Đủ loading/empty/error | F4, F8 |
| i18n `vi` + `en`; nút icon có `ariaLabel`; bàn phím | F3 (tabs), F5, F6, F9 |
| Spec cho mọi file mục 13.1; story; E2E 375 và 1440 | Mọi task; F5, F9 |
| `npm run test`, `lint`, `typecheck` pass; tắt dev server | F9 Step 4 |
