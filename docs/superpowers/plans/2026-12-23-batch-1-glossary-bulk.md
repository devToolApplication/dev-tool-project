# Lịch sử thuật ngữ và duyệt theo lô — Implementation Plan (1/3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (or subagent-driven-development) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Xem vì sao và khi nào một thuật ngữ đổi; chọn nhiều thuật ngữ rồi duyệt hoặc xoá một lần.

**Architecture:** Một endpoint bulk trong module glossary; bổ sung ô chọn cho bảng dùng chung (cả chế độ thẻ trên điện thoại); tab thuật ngữ thêm lọc trạng thái và thanh hành động.

**Tech Stack:** Node 24 / Express 5 / Zod 4 / MongoDB; Angular, shared UI.

**Spec:** `docs/superpowers/specs/2026-12-23-batch-translate-review-design.md` (mục 4, 5). Làm Task 0 trước để mọi thao tác sau đó được ghi lại.

## Global Constraints

- Nhánh `feature/20261223_batch_translate` ở mọi repo, tách từ `feature/20261223_style_suggestion`; không push `master`.
- Tối đa 500 id một lần. Quyền `NOVEL_TRANSLATE_CONFIG_WRITE`; endpoint mới có test 401/403/2xx.
- Web chỉ dùng `app-*`, không `primeng/*`; i18n vi và en; `.spec.ts` đi kèm; mobile-first.
- Sửa shared phải giữ hành vi cũ khi không bật tuỳ chọn mới, có spec và story.
- Commit kèm trailer của phiên.

## Review Focus

- Thuật ngữ đã bị xoá hoặc của truyện khác nằm trong `ids`: tính là bỏ qua, không đụng tới.
- Đổi ô tìm hoặc bộ lọc khi đang chọn: chỉ làm trên mục đang chọn **và** đang khớp lọc, số trên nút đúng bằng số sẽ làm.
- Hơn 500 mục được chọn: giao diện gửi theo từng đợt 500, không lỗi 400.
- Gọi lỗi: giữ nguyên lựa chọn để bấm lại.
- Màn hình điện thoại: vẫn chọn được từng dòng.

---

### Task 0: Ghi lịch sử (`novel-translate-service`, `modules/glossary/{domain,infrastructure,api}`, nơi gọi trong `translation-job`)

**Files:** Create `domain/glossaryChange.ts`, `infrastructure/glossaryHistoryRepository.ts`; Modify `glossaryRepository.ts`, `glossaryRoutes.ts`, `pipelineService.ts` (`saveContext` truyền số chương), `app.ts`; Test `modules/glossary/api/glossaryHistory.test.ts`

**Interfaces — Produces:**
```ts
export type ChangeSource = { kind: "EXTRACT"|"MANUAL"|"BULK"|"REVIEW"; chapters?: number[]; proposalId?: string };
export type ChangeBy = { actor: string; source: ChangeSource; reason?: string };
export type GlossaryChange = { id; novelId; entryId; at: Date; actor: string; action: "CREATE"|"UPDATE"|"APPROVE"|"DELETE"|"RESTORE";
  before: Partial<GlossaryEntry>; after: Partial<GlossaryEntry>; source: ChangeSource; reason: string };
// GlossaryRepository: proposeMissing, addByPerson, update, remove, approve nhận thêm tham số `by: ChangeBy`
GET /v1/novels/:novelId/glossary/:id/history → GlossaryChange[] (mới nhất trước)
```
Ghi trong `GlossaryRepository`, chỉ khi dữ liệu thật sự đổi. `POST`/`PUT` nhận thêm `reason?: string ≤500`. EXTRACT: `reason` là `evidenceRef`.

- [ ] **Step 1: Test:** `records create, edit, approve, delete and restore with who, when and why`; `records only the fields that changed`; `records nothing when nothing changes`; `extraction records its chapter and evidence`; `history of another novel's term is 404`; `401/403/2xx`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm test && npm run typecheck` PASS.
- [ ] **Step 5:** Commit `feat: keep the history of every glossary term`.

### Task 1: API bulk (`novel-translate-service`, package `modules/glossary/api`)

**Files:** Modify `src/modules/glossary/api/glossaryRoutes.ts`; Test `src/modules/glossary/api/glossaryBulk.test.ts`

**Interfaces — Produces:** `POST /v1/novels/:novelId/glossary/bulk` body `{ids: string[1..500], action: "APPROVE"|"DELETE"}` → `{done: number, skipped: number}`.

- [ ] **Step 1: Test (HTTP, app thật như các test route khác):** `approves only proposals of this novel` (2 PROPOSED, 1 APPROVED, 1 id của truyện khác → `{done:2, skipped:2}`, mục truyện khác vẫn PROPOSED); `deletes and does not bring them back` (DELETE rồi GET không còn); `rejects an empty or oversize list` (400 với `[]` và 501 id); `needs config write` (401, 403, 200).
- [ ] **Step 2:** `npm test` → các test mới FAIL (404).
- [ ] **Step 3:** Thêm route: đọc `repo.listByNovel(novelId)` một lần, lọc id thuộc truyện (APPROVE: thêm điều kiện `PROPOSED`), gọi `repo.approve` / `repo.remove` lần lượt với `source: {kind: "BULK"}`; `skipped = ids duy nhất − done`.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run build` → PASS.
- [ ] **Step 5:** Commit `feat: approve or delete glossary entries in bulk`.

### Task 2: Ô chọn ở bảng dùng chung (`dev-tool-web`, package `shared/ui/patterns/table`)

**Files:** Modify `table-config.model.ts`, `table.component.{ts,html,scss}`, story của bảng; Test `table.component.spec.ts`

**Interfaces — Produces:** `TableConfig.selection?: { max?: number; header?: boolean }`. `header: true` thêm ô chọn ở đầu cột chọn/bỏ mọi dòng của trang đang hiện, phát `selectionChange` và giữ khoá đã chọn ở trang khác. Chế độ thẻ hiện ô chọn từng dòng khi có `selection`.

- [ ] **Step 1: Test:** `selects and clears the rows on screen, keeping other keys`; `has no header checkbox unless asked`; `shows row checkboxes in card mode`.
- [ ] **Step 2:** `npm run test` → FAIL.
- [ ] **Step 3:** Cài đặt; tôn trọng `max`.
- [ ] **Step 4:** `npm run test` → PASS.
- [ ] **Step 5:** Commit `feat(shared): select-all header and card checkboxes in app-table`.

### Task 3: Tab thuật ngữ (`dev-tool-web`, package `features/novel-translate`)

**Files:** Modify `api/glossary-api.service.ts`, `stores/glossary.store.ts`, `components/glossary-tab/*`, `core/i18n/features/novel-translate.i18n.json`; Test `components/glossary-tab/glossary-tab.component.spec.ts`

**Interfaces — Consumes:** Task 1, Task 2. **Produces:** `GlossaryApiService.bulk(novelId, ids, action): Observable<{done:number; skipped:number}>`.

Giao diện: bộ lọc trạng thái (Tất cả / Chờ duyệt / Đã duyệt) cạnh ô tìm; `selection: {header: true}`; khi có chọn hiện `Duyệt N mục`, `Xoá N mục`, `Chọn cả M mục đang lọc`, `Bỏ chọn`. `N` của Duyệt chỉ đếm mục `PROPOSED`. Xoá hỏi lại bằng `app-dialog`. Xong thì tải lại, bỏ chọn, báo `đã làm / bỏ qua`.

- [ ] **Step 1: Test:** `approves the selected proposals and reloads`; `counts only what the filter shows`; `selects every filtered row across pages`; `asks before deleting`; `sends more than 500 in batches`; `keeps the selection when the call fails`; `no checkboxes without config write`.
- [ ] **Step 2:** `npm run test` → FAIL.
- [ ] **Step 3:** Cài đặt (gửi từng đợt bằng `concat`, cộng kết quả).
- [ ] **Step 4:** `npm run test && npm run build && npx eslint src/app/features/novel-translate src/app/shared/ui/patterns/table` → PASS, không lỗi lint mới.
- [ ] **Step 5:** Commit `feat: bulk approve and delete in the glossary tab`.

### Task 3b: Ngăn lịch sử (`dev-tool-web`, `features/novel-translate`)

**Files:** Create `components/term-history/*`; Modify `api/glossary-api.service.ts`, `models/glossary-entry.model.ts`, `components/glossary-tab/*`, module, i18n; Test `components/term-history/term-history.component.spec.ts`

**Interfaces — Consumes:** Task 0. **Produces:** `GlossaryApiService.history(novelId, id)`; `<nt-term-history [novelId] [entry]>` trong `app-drawer`. Hộp sửa thuật ngữ thêm ô **Lý do** không bắt buộc.

- [ ] **Step 1: Test:** `lists changes newest first with old and new`; `shows who, when and why`; `says there is no history for older terms`; `sends the reason with an edit`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm run test && npm run build`.
- [ ] **Step 5:** Commit `feat: glossary term history drawer`.

Thanh chọn dính dưới màn hình dùng ở ba chỗ (chương, thuật ngữ, đề xuất) nên làm một component `components/selection-bar` ngay ở Task 3: `<nt-selection-bar [title] [detail]>` + nút chiếu vào, nút **Bỏ chọn** phát `(cleared)`. Nút bộ lọc kèm số đếm; hộp xoá ghi "AI sẽ không tự đề xuất lại".

Giao diện Task 3 và 3b theo mockup đã duyệt ở `docs/superpowers/specs/mockups/2026-12-23-batch-translate-review/`, màn 5, 6, 7.

### Task 4: Deploy (hỏi người dùng trước)

- [ ] Deploy service rồi web từ nhánh tính năng qua Jenkins, trả job về nhánh cũ; thử duyệt một lô trên truyện thật.

## Đối chiếu checklist review

- [ ] BE (rule Node 14.3): route mới đúng module, validate bằng Zod, envelope core, test 401/403/2xx, không sửa test cũ để qua.
- [ ] FE (mục 16): đúng thư mục, không `!`, không `primeng`, `subscribe` có huỷ, lỗi giữ state, i18n đủ vi/en.
