# Thông báo "Việc cần làm" và "Lịch sử" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mở chuông là thấy truyện nào còn chương cần xem; lịch sử thông báo đọc được nhanh.

**Architecture:** Store mới trong `core/notifications/action-items` đọc `GET {novelTranslateUrl}/novels` và suy ra việc cần làm từ trạng thái hiện tại. Chuông giữ vai trò khung (nút, ngăn, hai tab); mỗi tab là một component con. Chỉ sửa `dev-tool-web`.

**Tech Stack:** Angular 21 (NgModule, `standalone: false`, signals), shared `app-*`, vitest qua `ng test`, Playwright (API giả).

**Spec:** `docs/superpowers/specs/2026-12-30-thong-bao-viec-can-lam-design.md`

## Global Constraints
- Repo `dev-tool-web`, nhánh `feature/20261230_thong_bao_viec_can_lam` từ `origin/master`.
- Theo `docs/standards/rules/fe-code-structure-rules.md`: app-shell và core không import `@features/**`; chỉ shared `app-*`; token `var(--app-*)`; chữ qua i18n vi và en trong `notification.i18n.json`.
- Không sửa backend, không đổi toast, không làm trang thông báo riêng.
- Gọi API nền phải đặt `SKIP_UNAUTHORIZED_LOGOUT` (không làm người dùng bị đăng xuất).
- Mức độ không chỉ thể hiện bằng màu: có biểu tượng khác nhau và chữ cho trình đọc màn hình.
- Vùng chạm ≥ 44px; không cuộn ngang ở 375; đúng ở cả giao diện sáng và tối.
- Ngày giờ định dạng qua `shared/utils/date-time.ts`; `theme/ui-consistency.spec.ts` xanh, không thêm `ALLOW`.
- Commit kết thúc bằng hai dòng attribution của phiên.

## Review Focus
1. Đang ở trang truyện A, bấm việc của truyện B: phải ra dữ liệu truyện B (Angular mặc định dùng lại component). Test ở Task 2.
2. Đang lọc trạng thái khác trên đúng truyện đó, bấm lại việc: danh sách phải về "Cần xem". Test ở Task 2.
3. Vừa duyệt xong chương rồi rời trang truyện: số trên chuông phải giảm mà không cần tải lại trang. Test ở Task 1.
4. Tải lại thất bại sau khi đã có dữ liệu: giữ danh sách cũ, báo lỗi, không tụt số về 0. Test ở Task 1.
5. Thông báo có link không phải truyện, hoặc truyện đã bị xoá: không hiện dòng tên, vẫn bấm được. Test ở Task 4.

---

### Task 0: Nhánh và mốc
- [ ] `git checkout -b feature/20261230_thong_bao_viec_can_lam origin/master`
- [ ] Chạy `npm run test -- --watch=false`, `npm run typecheck`, `npm run lint`, `npm run build`; ghi lại số lỗi sẵn có.

### Task 1: Store việc cần làm
**Files:** Create `src/app/core/notifications/action-items/{action-item.model.ts,action-item.store.ts,action-item.store.spec.ts}`

**Interfaces — Produces:**
```ts
export interface ActionItem { readonly id: string; readonly title: string; readonly review: number; readonly done: number; readonly total: number; readonly link: string; }
@Injectable({ providedIn: 'root' }) export class ActionItemStore {
  readonly items: Signal<readonly ActionItem[]>;        // review > 0, review giảm dần
  readonly count: Signal<number>;                       // items().length
  readonly novelTitles: Signal<ReadonlyMap<string, string>>; // mọi truyện, theo id
  readonly isLoading: Signal<boolean>; readonly error: Signal<string | null>;
  readonly available: Signal<boolean>;                  // có NOVEL_TRANSLATE_READ
  start(): void; reload(): void;
}
```
- `total` = `chapterCount`; `done` = `statusCounts.QA_PASSED + statusCounts.APPROVED`; `review` = `statusCounts.NEEDS_REVIEW`; thiếu trường coi là 0.
- `link` = `/novel-translate/novels/{id}` (query `status` do component thêm: `?status=NEEDS_REVIEW`, ghi thẳng vào `link`).
- Tải lại khi: `start()`, `ResourceRefreshService.watch('translation.pipeline')` (đã gồm nối lại socket), và `NavigationEnd` mà URL **trước đó** bắt đầu bằng `/novel-translate/novels/`.

- [ ] Viết test (fail):
  - `lọc truyện không còn chương cần xem và xếp nhiều nhất trước`: trả 3 truyện review 1, 0, 7 → `items().map(i => i.review)` = `[7, 1]`, `novelTitles().size` = 3.
  - `không có quyền thì không gọi API`: `available()` false, `expectNone`.
  - `lỗi khi tải lại giữ danh sách cũ`: lần hai 500 → `items()` không đổi, `error()` khác null.
  - `rời trang truyện thì tải lại`: điều hướng `/novel-translate/novels/n1` → `/settings` → có request mới.
  - `request không làm đăng xuất`: `req.request.context.get(SKIP_UNAUTHORIZED_LOGOUT)` true.
- [ ] Chạy `npm run test -- --watch=false --include='**/action-item.store.spec.ts'` → FAIL.
- [ ] Cài đặt theo mẫu `notification.store.ts` / `notification-api.service.ts`; request mới huỷ request đang bay.
- [ ] Chạy lại → PASS. Commit `feat(core): store việc cần làm`.

### Task 2: Trang truyện nhận `?status=`
**Files:** Modify `features/novel-translate/pages/novel-detail/novel-detail.page.ts`, `novel-translate.routes.ts`, `app.module.ts`; Create `src/app/core/router/recreate-on-param-reuse.strategy.ts` + spec.

**Interfaces — Produces:** `class RecreateOnParamReuseStrategy extends BaseRouteReuseStrategy`: với route có `data.recreateOnParamChange === true`, `shouldReuseRoute` trả false khi `params` khác nhau.

- [ ] Test (fail):
  - strategy: cùng `routeConfig`, `novelId` `a` → `b`: false; cùng `a`: true; route không có cờ: true.
  - trang truyện: mở với `?status=NEEDS_REVIEW` → request chương đầu tiên lọc `NEEDS_REVIEW`; giá trị lạ (`?status=abc`) → không lọc.
  - trang truyện: chọn bộ lọc khác → URL đổi theo (`replaceUrl`); điều hướng lại `?status=NEEDS_REVIEW` cùng truyện → lọc lại `NEEDS_REVIEW`.
- [ ] Chạy hai spec → FAIL.
- [ ] Cài đặt: route `novels/:novelId` thêm cờ; đăng ký `{ provide: RouteReuseStrategy, useClass: RecreateOnParamReuseStrategy }`; trang đọc `route.queryParamMap`, chỉ nhận giá trị là `ChapterFilter`; `onFilter` ghi `status` vào URL, giữ tham số `tab`.
- [ ] Chạy → PASS. Commit `feat(novel-translate): mở trang truyện theo bộ lọc trạng thái`.

### Task 3: Chuông, hai tab, "Việc cần làm"
**Files:** Modify `app-shell/navigation/notification-bell/*`, `app-shell.module.ts`, `notification.i18n.json`, `shared/ui/overlay/drawer/drawer.component.css`; Create `app-shell/navigation/notification-bell/action-item-list.component.{ts,html,css,spec.ts}`

**Interfaces — Consumes:** `ActionItemStore` (Task 1). **Produces:** `<app-action-item-list [items] [loading] [error] (picked)="..." (retry)="...">`, `picked: ActionItem`.
- Tab dùng `app-tabs`, giá trị `'todo' | 'history'`; panel có `id` `app-tab-panel-todo|history`. Mở ngăn luôn về `todo`; `available()` false thì chỉ có `history` và không vẽ thanh tab.
- Không dùng `loading/error/empty` của `app-drawer` (mỗi tab tự có trạng thái).
- Số trên chuông = `ActionItemStore.count` (`99+`). Chấm `.bell__unread` khi `unreadCount() > 0`. Dấu mất kết nối giữ nguyên, đặt ở góc khác chấm.
- `aria-label` chuông: `notification.openWithCount` = vi "Mở thông báo, {count} việc cần làm" / en "Open notifications, {count} to do"; 0 việc giữ `notification.open`.
- Key mới (vi / en): `notification.tab.todo` "Việc cần làm"/"To do"; `notification.tab.history` "Lịch sử"/"History"; `notification.todo.review` "{count} chương cần xem"/"{count} chapters to check"; `notification.todo.done` "{done} / {total} đã xong"/"{done} / {total} done"; `notification.todo.empty` "Không có việc nào cần làm"/"Nothing to do"; `notification.todo.emptyHint` "Xem Lịch sử để biết việc đã chạy xong"/"See History for finished work"; `notification.todo.failed` "Không tải được việc cần làm"/"Could not load to-dos".
- Drawer: `.app-drawer__footer:empty { display: none; }` (bỏ dải xám trống ở chân).

- [ ] Test (fail): số chuông theo việc chứ không theo chưa đọc; chấm hiện khi chưa đọc > 0; mở ngăn ở tab `todo`; dòng hiện tên, "7 chương cần xem", "25 / 1622 đã xong"; bấm → đóng ngăn và `navigateByUrl(item.link)`; rỗng hiện `todo.empty`; lỗi hiện nút thử lại gọi `reload()`; không quyền thì không có `[role=tablist]`; `openDrawer()` gọi `reload()`.
- [ ] Chạy spec chuông và danh sách → FAIL, cài đặt, chạy → PASS. Commit `feat(shell): tab Việc cần làm trong thông báo`.

### Task 4: Lịch sử
**Files:** Create `app-shell/navigation/notification-bell/notification-history.component.{ts,html,css,spec.ts}`; Modify `notification-bell.component.*`, `shared/utils/date-time.ts` + spec, `notification.i18n.json`

**Interfaces — Consumes:** `NotificationStore`, `ActionItemStore.novelTitles`. **Produces:** `formatTime(value: string | Date | null | undefined): string` (`HH:mm`, rỗng → `—`); `<app-notification-history [rows] [hasMore] [loading] [error] (picked) (loadMore) (retry)>`.
- Nhóm theo ngày địa phương: `notification.day.today` "Hôm nay"/"Today", `notification.day.yesterday` "Hôm qua"/"Yesterday", còn lại `formatDate`; không có `createdAt` thì vào nhóm cuối, không có tiêu đề.
- Biểu tượng: success `pi-check`, info `pi-info-circle`, warning `pi-exclamation-triangle`, error `pi-times`; chữ ẩn `notification.severity.{success,info,warning,error}` = "Thành công/Thông tin/Cảnh báo/Lỗi" · "Success/Info/Warning/Error".
- Tên truyện: lấy id từ `link` khớp `^/novel-translate/novels/([^/?#]+)`, tra `novelTitles`; một dòng, cắt bằng ellipsis.
- "Đọc tất cả" chỉ hiện ở tab này. Chưa đọc: chữ đậm + chấm; chữ ẩn dùng key `notification.unread` sẵn có.

- [ ] Test (fail): `formatTime`; hai thông báo khác ngày ra hai tiêu đề đúng thứ tự; bốn severity ra bốn icon và chữ ẩn; link truyện hiện tên; link `/trade-bot/runs/1`, `link: null`, id không có trong map → không có dòng tên; bấm dòng phát `picked`; `hasMore` hiện "Xem thêm"; lỗi khi đã có dòng vẫn giữ danh sách.
- [ ] FAIL → cài đặt (thay `.bell__list` cũ) → PASS. Commit `feat(shell): lịch sử thông báo theo ngày, mức độ, tên truyện`.

### Task 5: E2E, kiểm tra cuối
**Files:** Modify `e2e/notification.spec.ts`
- [ ] Mock thêm `**/novel-translate-service/v1/novels`; kịch bản ở 375 và 1440, sáng và tối: chuông hiện số việc; bấm việc → URL có `status=NEEDS_REVIEW`; tab Lịch sử có "Hôm nay" hoặc ngày, bấm dòng gọi `POST /n1/read`; không cuộn ngang; chụp ảnh vào `E2E_SHOT_DIR`.
- [ ] `npm run test -- --watch=false`, `npm run typecheck`, `npm run lint`, `npm run build`, `npm run e2e -- --trace off`: không thêm lỗi so với Task 0.
- [ ] Xem ảnh so với mockup; đối chiếu checklist review của rule FE (mục 16).
- [ ] Commit; hỏi người dùng trước khi push, gộp `master`, deploy.
