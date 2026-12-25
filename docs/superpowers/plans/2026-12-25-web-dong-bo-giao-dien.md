# Đồng bộ giao diện dev-tool-web Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mọi màn mở từ menu theo một chuẩn lấy từ màn Trade Bot > Setup, và có test chặn lệch.

**Architecture:** Đưa phần còn thiếu vào khung chung (`app-table` có cột nút dòng, `app-list-toolbar` tách từ `app-list-page`, một hàm ngày giờ), rồi chuyển từng menu. Test quét mã giữ danh sách miễn, giảm dần về rỗng.

**Tech Stack:** Angular 21 (NgModule, signals), vitest qua `ng test`, Playwright (`e2e/`, API mock).

**Spec:** `docs/superpowers/specs/2026-12-25-web-dong-bo-giao-dien-design.md`

## Global Constraints

- Đường dẫn code tính từ gốc repo `dev-tool-web` (submodule `web/dev-tool-web`), nền `origin/master` `173fe62`. Rule bắt buộc đọc trước: `docs/standards/rules/fe-code-structure-rules.md`, `AGENTS.md` của web; chạy skill UI/UX Pro Max và Taste trước khi sửa giao diện.
- Component mới: `standalone: false`, OnPush, `input()`/`output()`. Chữ qua i18n đủ `vi` và `en`. Màu qua `var(--app-*)`. CSS mobile-first, không cuộn ngang ở 375px. Không `::ng-deep`.
- Ngày giờ: `dd/MM/yyyy HH:mm` theo giờ máy; riêng lịch sử chạy job `dd/MM/yyyy HH:mm:ss`. Ngoại lệ: thời gian tương đối, nhật ký gọi AI, trục biểu đồ.
- Màn mở từ menu không có breadcrumb; màn chi tiết giữ đường về màn cha, không "Home".
- Giữ nguyên mọi `data-testid`, mọi thao tác và thông tin đang có. Không đổi API.
- Commit kết thúc bằng 2 dòng `Co-Authored-By` và `Claude-Session` của phiên. Push, merge, deploy chỉ khi người dùng bảo.

## Review Focus

1. Bấm nút trên dòng của bảng bấm được dòng: chỉ chạy thao tác, không mở ngăn chi tiết (Task 1).
2. Đang chạy/đang xoá: nút bị khoá, bấm hai lần không gửi hai lần (Task 1).
3. Thẻ mobile 375px vẫn đủ nút thao tác (Task 1, E2E các task sau).
4. Người không có quyền sửa/xoá không thấy nút đó (Task 5, 6, 7).
5. Mở lại link có query lọc (`?enabled=false`): chip đang chọn khớp bộ lọc (Task 6).

---

### Task 0: Nhánh và mốc ban đầu

- [ ] Hỏi người dùng trước khi tạo nhánh ở `dev-tool-web`: đề xuất `feature/20261225_dong_bo_giao_dien` từ `origin/master`. Chờ đồng ý.
- [ ] `npm ci`; chạy `npm run test`, `npm run lint`, `npm run typecheck`, `npm run build`, `npm run e2e -- --project=chromium --trace off`. Ghi lại cái nào đã đỏ sẵn.
- [ ] Chụp các màn menu ở 1440 và 375, cả hai chủ đề, lưu ngoài repo làm ảnh "trước".

### Task 1: Cột nút dòng cho `app-table`

**Package:** `src/app/shared/ui/patterns/table`, `patterns/list-page`, `primitives/button`
**Files:** Modify `table-config.model.ts`, `table.component.{ts,html,css,spec.ts}`, `table.stories.ts`, `list-page.component.{ts,html,spec.ts}`, `button.css`, `core/i18n/common/common.i18n.json`

**Produces:**
```ts
export interface TableRowAction<T> {
  readonly id: string;
  readonly icon: string | ((row: T) => string);
  readonly label: string | ((row: T) => string);   // key i18n hoặc chữ đã dịch; dùng cho ariaLabel và tooltip
  readonly danger?: boolean;
  readonly visible?: (row: T) => boolean;
  readonly disabled?: (row: T) => boolean;
  readonly loading?: (row: T) => boolean;
  readonly testId?: (row: T) => string;            // gắn data-testid lên app-button
}
// TableConfig<T>: readonly rowActions?: readonly TableRowAction<T>[];
// TableComponent, ListPageComponent: rowAction = output<{ id: string; row: T }>();
```

- [ ] Viết test (table.component.spec.ts), config có `clickableRows` và hai action `edit`, `delete`:
  - `bấm nút phát rowAction {id:'edit', row} và không phát rowClick`
  - `bấm vào ô chứa nút (ngoài nút) không phát rowClick`
  - `disabled(row) true thì nút disabled và không phát rowAction`
  - `visible(row) false thì không có nút đó`
  - `chế độ thẻ mobile vẫn hiện nút`
  - `không khai báo rowActions thì không có cột "Thao tác"`
  - list-page.component.spec.ts: `rowAction của bảng được chuyển tiếp`
- [ ] Chạy `npm run test`, các test mới FAIL.
- [ ] Cài đặt: cột cuối canh phải, tiêu đề `shared.table.actions` ("Thao tác" / "Actions"), rộng cố định `calc(<số action> * 2.75rem)` để đầu bảng và dòng thẳng cột. Nút: `variant="ghost" size="sm" [iconOnly]="true"`; `danger` thêm `styleClass="app-button--ghost-danger"` (chữ `--app-bad-text`, hover nền `--app-bad-bg`). `onRowClick` bỏ qua cả `.tbl__cell--actions`. Thẻ mobile: nút nằm hàng cuối, canh phải. `rowAriaLabel` giữ nguyên.
- [ ] Thêm story "có nút dòng". Test PASS. Commit `feat(shared): cột nút dòng cho app-table`.

### Task 2: Một hàm ngày giờ

**Package:** `src/app/shared/utils`
**Files:** Modify `date-time.ts`; Create `date-time.spec.ts`

**Produces:** `formatDateTime(value: string | Date | null | undefined, zone?: TimeZoneMode): string`, `formatDateTimeSeconds(...)` cùng tham số, `formatDate(...)` cùng kiểu vào.

- [ ] Test: với `new Date(2026, 11, 25, 17, 5, 9)`: `'25/12/2026 17:05'`, `'25/12/2026 17:05:09'`, `'25/12/2026'`; chuỗi ISO cho cùng kết quả như `Date`; `null`, `undefined`, `''`, `'abc'`, `new Date('abc')` đều ra `'—'`.
- [ ] FAIL, cài đặt, PASS. Commit `feat(shared): định dạng ngày giờ nhận Date và có giây`.

### Task 3: Đường dẫn không "Home" và thanh lọc dùng chung

**Package:** `shared/ui/primitives/breadcrumb`, `shared/ui/layout/page-header`, `shared/ui/layout/list-toolbar` (mới), `patterns/list-page`, `shared.module.ts`
**Files:** Modify `breadcrumb.html`, `page-header.component.html`, `list-page.component.{ts,html}`; Create `list-toolbar.component.{ts,spec.ts}`, `list-toolbar.stories.ts`

**Produces:** `<app-list-toolbar [quickFilters] [quickValue] (quickPicked) [filters] [filterValues] [initialFilterValues] (filterChange) (filterReset)>`, cùng kiểu với input/output của `app-list-page` hiện nay. Có chip thì filter panel ẩn sau nút "Lọc"; không có chip thì panel hiện luôn.

- [ ] Test breadcrumb/page-header: `page-header không hiện link Home`, `mục đầu không có dấu ›`. Test list-toolbar: `có chip: panel ẩn, bấm Lọc thì hiện`, `không chip: panel hiện`, `không chip không filter: không render gì`.
- [ ] FAIL. Cài đặt: page-header truyền `[home]="null"`; breadcrumb chỉ vẽ `›` khi có `home` hoặc không phải mục đầu. Chuyển nguyên khối toolbar của list-page (giữ `data-action="toggle-filters"`) sang component mới.
- [ ] PASS (spec list-page cũ không sửa vẫn xanh). Commit `feat(shared): app-list-toolbar, bỏ Home ở breadcrumb`.

### Task 4: Test chặn lệch và rule

**Package:** `src/theme` (web), `docs/standards/rules` (repo cha)
**Files:** Create `src/theme/ui-consistency.spec.ts`; Modify `docs/standards/rules/fe-code-structure-rules.md`

- [ ] Viết spec quét `src/app/features/**/*.{ts,html}` (bỏ `*.spec.ts`, `testing/`), ba luật, mỗi luật một mảng `ALLOW` đường dẫn:
  - ngày giờ: `/\|\s*date\b|toLocale(Date|Time)String|Intl\.DateTimeFormat|formatDate\b[^;]*from '@angular\/common'|function formatDate|At\??\.slice\(/`
  - breadcrumb: `[breadcrumb]` trong html của màn menu (`setups-list, discussions, signals, experiments-list, rules, chart, ai-jobs-list, instruments, operations, job-configs, service-targets, novel-list, source-search, files, storages, secrets, connection, machines, tts-profiles, credentials, settings`)
  - cột nút tự vẽ: `appTableCell="actions"`
  - Test `mọi file vi phạm đều nằm trong ALLOW` và `mọi file trong ALLOW vẫn còn vi phạm`.
  - `ALLOW` ngày giờ giữ vĩnh viễn: `ai-job-detail/panels/call-log.component.ts`.
- [ ] Điền `ALLOW` bằng đúng danh sách file test báo ra. PASS.
- [ ] Thêm vào rule FE mục 11.4 sáu điểm trong phần "Chuẩn" của spec, mục 10.4 `rowActions` và `app-list-toolbar`, mục 16 một dòng `[ ] Đúng chuẩn màn danh sách; ui-consistency.spec xanh, không thêm vào ALLOW`.
- [ ] Commit ở mỗi repo (`test: chặn lệch chuẩn giao diện`, `docs: chuẩn giao diện màn danh sách`). Rule sửa trên nhánh repo cha do người dùng chọn (`main` hay `master`).

Từ Task 5 trở đi: mỗi task xoá file đã chuyển khỏi `ALLOW`, chạy `npm run test`, E2E của menu đó ở 375 và 1440, chụp ảnh "sau" hai chủ đề, rồi commit.

### Task 5: Kho file

**Package:** `features/file/pages/{files,storages,secrets}`
**Files:** Modify ba `*.page.{html,ts,css}`, `*.vm.ts`, `files.vm.spec.ts`, ba `*.page.spec.ts`, `e2e/file.spec.ts`

- [ ] Test trang: `không có quyền FILE_WRITE thì chỉ còn copy, download`; `xoá kho và xoá secret gọi confirm trước`; `ngày hiện dạng dd/MM/yyyy HH:mm`.
- [ ] Chuyển nút dòng sang `rowActions` (id `copy`, `download`, `delete`; delete `danger`) trong hàm `build…TableConfig(canWrite)`, xử lý ở `onRowAction`. Bỏ template `actions` và `stopPropagation`.
- [ ] Bỏ `formatDate` trong `files.vm.ts`, dùng `formatDateTime`. Bỏ `[breadcrumb]`.
- [ ] Xanh, commit `refactor(file): theo chuẩn màn danh sách`.

### Task 6: Job Scheduler

**Package:** `features/job-scheduler/pages/{job-configs,service-targets}`
**Files:** Modify hai `*.page.{html,ts,css,spec.ts}`, `*.vm.ts`, `dialogs/job-runs-drawer.component.ts`, `job-scheduler.module.ts`; Delete `service-targets-kpis.component.ts` và spec

- [ ] Test: `chip chọn theo ?enabled=false khi mở màn`; `chọn chip Đang bật thì gọi store.load với enabled true và page 0`; `không có quyền WRITE/RUN thì không có nút sửa, xoá, chạy`; `dải số liệu: lỗi > 0 tone danger`.
- [ ] Chip `ALL|ON|OFF` cho `enabled` (bỏ trường `enabled` khỏi filter panel; `keyword`, `lastStatus` ở sau "Lọc").
- [ ] `rowActions` job: `run` (`pi pi-play`), `toggle` (`pi pi-pause` hoặc `pi pi-check-circle` theo `row.enabled`), `history` (`pi pi-history`), `edit` (`pi pi-pencil`), `delete` (`pi pi-trash`, danger). Service: `check` (`pi pi-bolt`, `loading` theo `store.checks()`), `edit`, `delete`. Nhãn dùng key đang có.
- [ ] KPI → `<app-stat-strip>` với 3 key `jobScheduler.services.kpi.*`.
- [ ] `lastRunAt` dùng `formatDateTime`; drawer lịch sử dùng `formatDateTimeSeconds`. Bỏ `[breadcrumb]`. Commit `refactor(job-scheduler): theo chuẩn màn danh sách`.

### Task 7: Tool MCRS

**Package:** `features/tool-mcrs/pages/{machines,tts-profiles,credentials,connection}`
**Files:** Modify `*.page.{html,ts,css,spec.ts}`, `*.vm.ts`, `connection.vm.spec.ts`, `e2e/tool-mcrs-*.spec.ts`

- [ ] Test: `máy STOPPED không có nút dừng`; `đang busy thì mọi nút dòng disabled`; `không có TOOL_MACHINE_WRITE thì không có nút dòng`; `lastSuccessAt null vẫn ra key notReported`.
- [ ] `rowActions`: máy `stop` (`pi pi-stop`), `destroy` (`pi pi-trash`, danger); TTS `edit`, `delete`; `testId` trả đúng `tm-machine-stop-<id>`, `tm-machine-destroy-<id>`, `tm-tts-edit-<llmType>`, `tm-tts-delete-<llmType>`.
- [ ] Tổng tiền → `app-stat-strip` một mục, giữ `data-testid="tm-machine-total"` ở thẻ bọc.
- [ ] `connection.vm.ts` và `credentials.page.ts` dùng `formatDateTime`. Bỏ `[breadcrumb]` ba màn. Commit `refactor(tool-mcrs): theo chuẩn màn danh sách`.

### Task 8: Trade Bot, màn menu

**Package:** `features/trade-bot/pages/{instruments,signals,rules,experiments-list}`
**Files:** Modify `instruments.page.{html,ts}` + vm, `signals.page.{html,ts,css}`, `panels/open-signals.component.ts`, `rules.page.{html,ts}`, `experiments-list.vm.ts`, các spec tương ứng, `e2e/trade-bot-*.spec.ts`

- [ ] Test: `coin: chip đồng bộ gọi load với syncState, page 0`; `coin: nút dòng mở chi tiết với ariaLabel "Mở <symbol>"`; `tín hiệu: dải số Đang mở / Chờ vào lệnh đúng số`; `tín hiệu: chọn status vẫn ghi query param`; `phiên: ngày tạo dd/MM/yyyy HH:mm`.
- [ ] Coin: thay filter panel bằng `app-list-toolbar` (chip theo `INSTRUMENT_SYNC`, ô tìm sau "Lọc"); "⋯" → `rowActions` id `open`, `pi pi-chevron-right`. Công tắc Bật giữ nguyên.
- [ ] Tín hiệu: `app-list-toolbar` (chip mua/bán; status sau "Lọc"); tiêu đề đếm → `app-stat-strip`, giữ `aria-label` của section.
- [ ] Rule: `app-list-toolbar` (chip `RULE_STATUS`; ô tìm sau "Lọc"), bỏ `[breadcrumb]`.
- [ ] Phiên: cột ngày tạo dùng `formatDateTime`. Commit `refactor(trade-bot): màn menu theo chuẩn`.

### Task 9: Trade Bot, màn chi tiết

**Package:** `features/trade-bot/pages/setup-detail`
**Files:** Modify `tabs/overview-tab.component.{html,ts,spec.ts}`, `tabs/notes-tab.component.html`

- [ ] Test: `4 chỉ số hiện trong một app-stat-strip`; `ghi chú hiện dd/MM/yyyy HH:mm`.
- [ ] Thay 4 `app-summary-metric-card` bằng `app-stat-strip`; `n.createdAt | date: 'short'` → `formatDateTime`.
- [ ] Mở experiment-detail, setup-detail, setup-create, run-report, run-compare, ai-job-detail: đường dẫn về màn cha còn bấm được, không "Home". Commit `refactor(trade-bot): màn chi tiết theo chuẩn`.

### Task 10: Dịch truyện và Cài đặt

**Package:** `features/novel-translate/pages/{novel-list,source-search}`, `features/settings/pages/settings`
**Files:** Modify `*.page.{html,ts,css,spec.ts}`, `novel-translate.i18n.json`, `e2e/novel-translate-audio.spec.ts`, `e2e/settings.spec.ts`

- [ ] Test: `danh sách: chip "Cần duyệt" lọc đúng và có số đếm`; `tìm nguồn: đang tìm theo từ khoá thì chip thể loại và ô lọc không đổi được` (giữ hành vi `searching()`).
- [ ] Thêm `subtitle` cho hai màn (key `…novels.subtitle`, `…sourceSearch.subtitle`).
- [ ] `app-select-button` lọc và nút thể loại → `app-quick-filters`; `searching()` thì bỏ qua `picked` và làm mờ hàng chip. Status, sắp xếp nằm sau nút "Lọc" ở mọi bề rộng.
- [ ] Cài đặt bỏ `[breadcrumb]`. Commit `refactor: dịch truyện và cài đặt theo chuẩn`.

### Task 11: Kiểm cuối

- [ ] `ALLOW` chỉ còn `call-log.component.ts`. `npm run test`, `lint`, `typecheck`, `build`, `e2e` không đỏ thêm so với Task 0.
- [ ] So ảnh trước/sau từng màn: không mất thao tác hay thông tin, không cuộn ngang ở 375, chủ đề tối đọc được. Gửi ảnh cho người dùng.
- [ ] Đối chiếu checklist rule FE mục 16 (cấu trúc, component, tên, dữ liệu và state, lỗi, shared, giao diện, test); ghi mục nào không đạt và lý do.
- [ ] Tắt dev server. Hỏi người dùng về push, merge, cập nhật con trỏ submodule, deploy.
