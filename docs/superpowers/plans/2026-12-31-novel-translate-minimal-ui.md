# Giao diện gọn Dịch truyện — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Chi tiết truyện còn 5 tab theo mockup.

**Architecture:** Hai tab mới là khung ghép, dùng lại component sẵn có; mỗi component con nhận thêm input để ẩn phần khung đã chuyển lên thẻ cha. Không đổi API.

**Spec:** `docs/superpowers/specs/2026-12-31-novel-translate-minimal-ui-design.md`

## Trạng thái phase

| Phase | Task | Test đỏ | Code xanh | Session Codex (test / code) |
|---|---|---|---|---|
| 1 | 1–5 | 0cbf6b1a | 5584771a | 01a2ccf3-8d59-7b72-8e1b-5b3891ea0291 / 01a2cd00-5b95-7741-9f01-9ba437fb0745 |

Kiểm tra 375px đạt (dữ liệu giả, `dae1a534`). Còn lại: E2E trên hạ tầng thật, merge và deploy (chờ duyệt).

## Global Constraints
- Repo `dev-tool-web`, nhánh `feature/20261231_giao_dien_dich_truyen` từ `origin/master`. Đường dẫn dưới đây tính từ `src/app/features/novel-translate/`.
- Đọc `docs/standards/rules/fe-code-structure-rules.md`. Chỉ dùng `app-*`, token màu, i18n (vi và en), mobile-first. Không import `primeng/*`.
- TDD. `npm run test` và `npm run build-prod` phải đạt.
- Nhánh `feature/20261231_ten_luot_chay` cũng sửa `novel-detail.page.html`; nhánh nào merge sau phải gộp tay.

## Review Focus
1. Link cũ `?tab=rules` hoặc `?tab=audio` mở đúng tab gộp, không ra trang trống.
2. Không có quyền đọc ngữ cảnh: chỉ thấy tab Chương, link cũ không lách được.
3. Một thẻ tải lỗi không che các thẻ còn lại.
4. Không có quyền ghi: không nút thêm, sửa, xoá, lưu ở bất kỳ thẻ nào.
5. Màn 375px không cuộn ngang.

### Task 1: Tab, link cũ và menu
**Files:** `pages/novel-detail/{novel-detail.vm.ts,novel-detail.page.ts,novel-detail.page.html}`, `src/app/app-shell/navigation/config/app-modules.config.ts`; test cạnh từng file.
**Produces:** `toDetailTabs(canRead, proposals)` trả `chapters, proposals, terms, style, publish`; `toDetailTab(query: string | null, canRead: boolean): string`.
- [ ] Test fail: danh sách 5 tab; chỉ `chapters` khi không có quyền; `toDetailTab('rules', true) === 'style'`, `('address', true) === 'style'`, `('audio', true) === 'publish'`, `('genres', true) === 'publish'`, `('rules', false) === 'chapters'`, giá trị lạ về `chapters`; menu không còn `novelTranslate.sourceSearch`.
- [ ] Cài đặt, chạy test, commit.

### Task 2: Tab Văn phong
**Files:** Create `pages/novel-detail/tabs/voice-tab/`; Modify `components/{address-tab,relation-list,rules-tab,style-tab}`, template trang chi tiết.
**Consumes:** `nt-style-tab`, `nt-rules-tab`, `nt-address-tab`, `nt-relation-list` (đều có input `novelId`).
**Produces:** `<nt-voice-tab [novelId]>`; `nt-address-tab` không còn tự nhúng `nt-relation-list`.
- [ ] Test fail: hiện đủ ba thẻ với tiêu đề; mặc định Xưng hô, bấm Quan hệ thì hiện danh sách quan hệ; xưng hô và quan hệ hiện dạng `app-table` (cột theo ảnh), bấm Sửa, Xoá vẫn mở hộp thoại cũ; người không có quyền ghi không thấy nút.
- [ ] Cài đặt: lưới hai cột từ 1024px; chuyển Xưng hô/Quan hệ bằng `app-select-button`.
- [ ] Test, commit.

### Task 3: Tab Đăng truyện
**Files:** Create `pages/novel-detail/tabs/story-tab/`; Modify `components/{publish-tab,publication-status,genres-tab,audio-settings-tab}`, template trang chi tiết.
**Consumes:** `nt-publish-tab [novelId] [defaultTitle] [defaultAuthor]`, `nt-genres-tab [novelId]`, `nt-audio-settings-tab [novelId]`.
**Produces:** `<nt-story-tab [novelId] [defaultTitle] [defaultAuthor]>`.
- [ ] Test fail: cột trái có form đăng và ô chọn thể loại; nút "Quản lý thể loại" mở hộp thoại có thêm, xoá; cột phải có Trang đọc và Audio; đăng và gỡ vẫn hỏi xác nhận như cũ; lỗi tải audio không ẩn form.
- [ ] Cài đặt: lưới 2:1 từ 1024px, một cột ở dưới.
- [ ] Test, commit.

### Task 4: Bộ lọc Đề xuất
**Files:** `components/proposals-tab/proposals-tab.component.ts` và test.
- [ ] Test fail: các lựa chọn loại đúng là `'', TERM, ADDRESS, RELATION, STYLE`; một đề xuất `FACT` vẫn hiện ở Tất cả.
- [ ] Cài đặt (giữ `PROPOSAL_TYPES`, chỉ lọc danh sách nút), test, commit.

### Task 5: Kiểm tra
- [ ] `npm run test`, `npm run build-prod`.
- [ ] Chụp 3 tab ở 1440px và 375px bằng dữ liệu giả (không gọi API thật), so với ảnh mockup.

## Đối chiếu checklist review
Component mới nằm trong `pages/novel-detail/tabs/`; component lá không gọi route; chỉ `app-*`; chữ qua i18n; có spec cho từng thay đổi.
