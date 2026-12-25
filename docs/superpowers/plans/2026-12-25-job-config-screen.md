# Màn "Cấu hình job" — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (hoặc giao Codex theo từng task). Steps use `- [ ]`.

**Goal:** Quản lý job trên web: xem, lọc, tạo, sửa, xoá, bật/tắt, chạy ngay, xem lịch sử.
**Architecture:** Thêm vào `features/job-scheduler` theo đúng khuôn "Danh mục service": api → models/mapper → store → page + drawer. Không sửa BE.
**Tech Stack:** Angular standalone:false, reactive forms, vitest.
**Spec:** `docs/superpowers/specs/2026-12-25-job-config-screen-design.md`

## Global Constraints
- Repo `dev-tool-web`, nhánh `feature/20261225_job_config_screen` từ `master`; không commit lên `master`.
- Chỉ dùng `app-*`, chữ qua i18n `vi` + `en` (`jobScheduler.jobs.*`), mapper viết tay, dùng được ở 375px.
- Quyền: xem `JOB_SCHEDULER_READ`; tạo/sửa/xoá `JOB_SCHEDULER_WRITE`; bật/tắt/chạy `JOB_SCHEDULER_RUN`.
- Job mới: `enabled=false`, `timezone="Asia/Ho_Chi_Minh"`. `auth` gửi lên chỉ `NONE` hoặc `SECRET_REF`; không bao giờ gửi `***`.
- Mọi đường dẫn dưới đây tính từ `src/app/features/job-scheduler/`.

## Review Focus
1. Sửa job cũ có auth viết thẳng: không được mất hoặc ghi đè bí mật bằng `***` (Task 1, 4).
2. Sửa job không làm rơi trường form không hiện (`retry.retryOnStatusCodes`, …) (Task 4).
3. JSON header/body sai: không cho lưu, chỉ rõ ô (Task 4).
4. Bấm "Chạy ngay" hai lần: chỉ một lần chạy (Task 3).
5. Đổi job khi lịch sử cũ đang tải: không hiện nhầm lịch sử (Task 5).

---

### Task 1: Model và mapper
**Files:** Create `models/job-config.model.ts`, `models/job-config.mapper.ts`, `models/job-config.mapper.spec.ts`.
**Produces:**
- `JobTarget = {kind:'SERVICE', serviceCode, path, method, headers, body, timeoutMs|null, injectJobContext} | {kind:'URL', method, url, headers, body, timeoutMs, injectJobContext}`
- `JobConfigRow {code, name, description, cron, timezone, enabled, target, authType, secretCode|null, lastStatus|null, lastRunAt|null, advanced: {retry, timeout, concurrencyPolicy, misfirePolicy, maxRunningInstances}}`
- `JobConfigInput` (như Row, không có `lastStatus/lastRunAt/authType`, `auth: ServiceTargetAuthInput | null`)
- `JobRunRow {id, triggerType, status, startedAt, durationMs|null, httpStatus|null, error|null}` (đọc tên trường thật từ `job-service` `jobScheduler.ts`)
- `toJobConfigRow`, `toJobConfigBody`, `toJobRunRow`
- [ ] Test: thiếu `kind` → `URL`; auth kiểu lạ → `authType` giữ nguyên, `secretCode=null`; `toJobConfigBody` với job `SERVICE` không gửi `auth` và `url`; `advanced` giữ nguyên qua row → body.
- [ ] FAIL → cài → PASS → commit.

### Task 2: API
**Files:** Create `api/job-configs-api.service.ts` + spec.
**Produces:** `search(c: {page,size,keyword?,enabled?,lastStatus?}): Observable<Page<JobConfigRow>>`; `get(code)`, `create(input)`, `update(code,input)`: `Observable<JobConfigRow>`; `remove(code)`, `setEnabled(code, on)`, `runNow(code)`: `Observable<unknown>`; `runs(code, {page,size,status?}): Observable<Page<JobRunRow>>`.
- [ ] Test (`HttpTestingController`): đúng method, URL `${jobSchedulerAdminUrl}/job-configs…`, params, bóc `data` như `service-targets-api.service.ts` (kiểm hình phản hồi thật của `job-configs`: `jobConfig` trong `data`).
- [ ] FAIL → cài → PASS → commit.

### Task 3: Store và trang danh sách
**Files:** Create `stores/job-configs.store.ts`, `pages/job-configs/job-configs.page.{ts,html,css}`, `job-configs.vm.ts` + spec; Modify `job-scheduler.routes.ts` (thêm `jobs`, redirect `''` → `jobs`), `job-scheduler.constants.ts`, `job-scheduler.module.ts`, `app-shell/navigation/config/app-modules.config.ts` (mục `jobScheduler.jobs` trên `services`), i18n của job-scheduler, spec route.
**Consumes:** Task 2. **Produces:** `JobConfigsStore` (`rows, page, loading, error, pending: ReadonlySet<string>`; `load(c?)`, `toggle(row)`, `run(code)`, `remove(code): Promise<boolean>`).
- [ ] Test store: response cũ bị bỏ qua; `run`/`toggle` khi code đang `pending` không gọi lần hai; lỗi giữ rows và toast `errorMessage`.
- [ ] Test page: ẩn nút theo quyền; chạy ngay và xoá phải xác nhận; bộ lọc đổi query param; không gọi thêm request cho từng dòng.
- [ ] FAIL → cài theo khuôn `service-targets.page` (`app-list-page`) → PASS → commit.

### Task 4: Form drawer
**Files:** Create `pages/job-configs/dialogs/job-config.form.ts`, `job-config-drawer.component.{ts,html,css}` + 2 spec.
**Consumes:** Task 1, 2, `ServiceTargetsApiService.options()`, `SecretsApiService.options()`.
**Produces:** `<js-job-config-drawer [open] [code] (saved) (closed)>`; `buildJobConfigForm()`, `toJobConfigInput(form, loaded: JobConfigRow | null): JobConfigInput`.
- [ ] Test form: mới → `enabled=false`; mã khoá khi sửa; JSON sai → invalid; `SERVICE` bắt buộc `serviceCode`+`path`, `URL` bắt buộc `url`; auth cũ → invalid cho đến khi chọn; `loaded.advanced.retry.retryOnStatusCodes` còn nguyên khi lưu.
- [ ] Test drawer: lỗi BE (cron sai) hiện nguyên `errorMessage`; đang lưu thì khoá nút.
- [ ] FAIL → cài theo `service-target-drawer` → PASS → gắn vào page → commit.

### Task 5: Lịch sử chạy
**Files:** Create `pages/job-configs/dialogs/job-runs-drawer.component.{ts,html,css}` + spec.
**Consumes:** `runs()`. **Produces:** `<js-job-runs-drawer [code] (closed)>`.
- [ ] Test: đổi `code` bỏ response cũ; lọc trạng thái về trang 0; rỗng và lỗi có trạng thái riêng, có thử lại.
- [ ] FAIL → cài (`app-drawer`, `app-table`) → PASS → gắn vào page. `npm test`, `npm run build`, chụp 375px và 1440px → commit.

## Sau khi xong
Đẩy nhánh feature; hỏi trước khi lên `master` và build Jenkins. Sau deploy: mở màn, kiểm job `audio-dispatch` hiện đúng (chỉ xem).

## Đối chiếu checklist
Đúng cấu trúc feature; api không toast; store giữ state; không gọi lặp (8.10); spec cho api, mapper, store, component; i18n đủ hai ngôn ngữ.
