# Bản dịch bớt cứng Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xưng hô đi theo cảnh, văn phong là danh sách tự do đổi được theo chương, sau mỗi lần dịch có đề xuất chờ duyệt, ghi chú đã xong được gấp lại.

**Architecture:** Hướng dẫn agent nằm ở `ai-agent-sdk-service`; dữ liệu và API ở `novel-translate-service`; màn hình ở `dev-tool-web` (`features/novel-translate`). Đề xuất dùng lại kho và luồng duyệt của "Soát ngữ cảnh" (`context-review`). Bốn phần, mỗi phần deploy được riêng.

**Tech Stack:** Node 24, Express 5, TypeScript, MongoDB, Zod, `node:test`; Angular 21 (NgModule, Signals), vitest.

**Spec:** `docs/superpowers/specs/2026-12-25-natural-translation-design.md`

## Global Constraints

- Mục văn phong: `name` ≤ 80 ký tự, `content` ≤ 2000, `by` là `AI` hoặc `PERSON`; tên không trùng (không phân biệt hoa thường và khoảng trắng thừa); tối đa 15 mục đang dùng mỗi truyện, tính theo mục, không theo lần đổi.
- Mục AI lệch là `MINOR`, mục người lệch là `BLOCKER`.
- AI không đổi mục của người và thuật ngữ đã duyệt; chỉ đề xuất. Đề xuất chưa duyệt không chặn hàng đợi.
- Không đổi cách lưu bảng xưng hô. Không đưa ví dụ theo thể loại vào hướng dẫn chung. Không tự dịch lại chương cũ.
- FE: component dùng chung trong `shared`, không import `primeng/*`, chữ qua i18n, dùng được trên điện thoại.
- Nhánh: Task 1 `feature/20261225_relax_address_rules` (đã có); Task 2–3 `feature/20261225_fold_review_notes`; Task 4–9 `feature/20261225_free_style_items`; Task 10–13 `feature/20261225_translation_suggestions` (cắt từ nhánh phần 3). Không push `master`, không deploy khi chưa được duyệt.
- Máy cloud không có token GitHub Packages: build `@devtoolapplication/core-*` 1.1.0 từ source của `develop-tool-nodejs-core-lib` và cài bằng tarball trong một lockfile tạm, **không commit** lockfile đó.

## Review Focus

- Hai lượt ghi cùng lúc (bước ghi ngữ cảnh và người bấm lưu) không được làm mất mục nào → test ở Task 4.
- Truyện chỉ có sáu ô cũ, gồm ô rỗng, phải hiện đúng mục và không đẻ mục rỗng → Task 4.
- AI trả tên rỗng, quá dài, trùng nhau trong cùng một lượt: bỏ mục hỏng, bước vẫn xong → Task 6.
- Đề xuất trỏ vào thuật ngữ hay mục đã bị xoá trước khi duyệt: thành `STALE`, không hồi sinh → Task 10.
- Ghi chú cho câu không còn trong chương vẫn gấp và bỏ được → Task 3.

---

## Phần 1: Hướng dẫn xưng hô và dịch bám chữ

### Task 1: Nới hướng dẫn (`ai-agent-sdk-service`)

**Package:** `agent-home/agents/novel-translation-agent`, `.agents/skills/novel-translation`.

**Files:**
- Modify: `AGENTS.md`, `SKILL.md`, `references/translation.md`, `references/memory.md`
- Test: `src/modules/agent-catalog/novelTranslationSkill.test.ts`

- [ ] **Step 1: Viết test** `xưng hô follows the scene`: đọc bốn file (gộp khoảng trắng) rồi

```ts
assert.match(agent, /Xưng hô đi theo gốc và theo cảnh/);
assert.ok(!/chỉ dùng một cách xưng hô|Hai cách xưng "bạn" hoặc "tôi"/.test(agent));
assert.match(agent, /đổi vô cớ làm người đọc tưởng là người khác/);
assert.ok(!/translate literally/.test(translation));
assert.match(translation, /the reading that fits the passage best/);
assert.ok(!/preserve register, dialogue tags, and honorifics consistent/i.test(translation));
assert.ok(!/name the single word/.test(memory));
assert.match(memory, /the usual way and when it changes/);
assert.ok(!/State\s+choices, not options/.test(skill));
assert.match(skill, /how to choose by situation/);
```

- [ ] **Step 2:** `node --experimental-strip-types --test src/modules/agent-catalog/novelTranslationSkill.test.ts` — Expected: FAIL ở test mới.
- [ ] **Step 3: Sửa bốn file** theo bảng ở mục 1 của spec (mỗi dòng bảng một chỗ). Giữ câu "lặp tên, đại từ, cặp xưng–gọi là lỗi". Với `addressRules` ở `memory.md`: "record the term used most; a one-scene change of mood is not a change".
- [ ] **Step 4:** Chạy lại — Expected: PASS.
- [ ] **Step 5: Commit** `feat(novel-translation): address follows the scene, no literal fallback`, push nhánh.

**Cổng dừng:** deploy phần 1, rồi dịch thử vài chương nhiều đối thoại (người dùng đọc) trước khi chạy hàng loạt.

---

## Phần 2: Ghi chú đã xong

### Task 2: Bỏ ghi chú (`novel-translate-service`)

**Package:** `modules/review`, `modules/admin-view`, `modules/translation-job/application`.

**Files:** `review/domain/reviewNote.ts`, `review/infrastructure/reviewNoteRepository.ts`, `review/api/reviewRoutes.ts`, `admin-view/application/adminViewService.ts`, `translation-job/application/pipelineService.ts`; test `review/api/reviewRoutes.test.ts`, `translation-job/application/pipelineService.test.ts`.

**Interfaces — Produces:** `ReviewNote.dismissedAt?: Date`; `ReviewNoteRepository.dismiss(id: string): Promise<void>`; `POST /v1/novels/:novelId/chapters/:chapterId/review-notes/:noteId/dismiss` (quyền như ghi chú) → `{ id }`; 404 khi không thuộc chương; 409 khi `noteStatus` là `SENDING`. Dữ liệu màn đọc có thêm `followed` như cũ và không còn ghi chú đã bỏ.

- [ ] **Step 1: Viết test**
  - `a followed note can be dismissed and leaves the reading screen`: đặt `followed: true` như test `a note that reached the translator cannot be changed`; POST dismiss → 200; GET màn đọc không còn id đó; document vẫn còn trong `reviewNotes`.
  - `dismiss is refused while the note is being sent` → 409; `dismiss from another chapter` → 404; viewer → 403.
  - `a dismissed note is not sent to the next run`: prompt của lượt dịch sau không chứa `noteId` đó, ghi chú đã làm theo nhưng chưa bỏ thì vẫn có.
- [ ] **Step 2:** `npm test` — Expected: FAIL (404 vì chưa có route).
- [ ] **Step 3: Cài đặt.** `bindingNotes` và `adminViewService` lọc `!dismissedAt`.
- [ ] **Step 4:** `npm test && npm run typecheck` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(review): dismiss a finished note`.

### Task 3: Gấp ghi chú đã xong (`dev-tool-web`)

**Package:** `features/novel-translate/{models,components/sentence-notes,pages/chapter-reading,api}`.

**Files:** `models/reading.model.ts`, `pages/chapter-reading/chapter-reading.vm.ts` (+ spec), `page.ts/html`, `components/sentence-notes/*`, `api/review-api.service.ts` (+ spec), `core/i18n/features/novel-translate.i18n.json`.

**Interfaces — Consumes:** Task 2. **Produces:** `isOpenNote(note: ReviewNote): boolean` = `note.followed !== true`; `ReviewApiService.dismissNote(novelId, chapterId, noteId): Observable<void>`.

- [ ] **Step 1: Viết test**
  - vm: câu chỉ có ghi chú đã xong không nằm trong `markedSegments` (trừ khi đang chọn) và không tính vào `issueCount`.
  - component: hai ghi chú xong và một chưa → thấy một ghi chú và nút `2 ghi chú đã xong`; bấm mở thấy đủ; bấm `Bỏ` gọi `dismissNote('n1','000001', id)` rồi phát `changed`; không có quyền sửa thì không có nút `Bỏ`.
  - ghi chú mồ côi (`orphanNotes`) cũng gấp và bỏ được.
- [ ] **Step 2:** `npx ng test --watch=false` — Expected: FAIL.
- [ ] **Step 3: Cài đặt**; lớp `nt-noted` chỉ khi còn `isOpenNote`. Key i18n mới ở cả `vi` và `en`: `novelTranslate.notes.done`, `.dismiss`.
- [ ] **Step 4:** `npx ng test --watch=false && npm run typecheck && npm run build-prod` — Expected: PASS.
- [ ] **Step 5: Commit** `feat(novel-translate): fold finished review notes`.

---

## Phần 3: Văn phong tự do

### Task 4: Mục văn phong và kho (`novel-translate-service`)

**Package:** `modules/style-guide/{domain,infrastructure}`.

**Files:** Modify `domain/styleGuide.ts`, `infrastructure/styleGuideRepository.ts`; Create `domain/styleItem.ts`; Test `domain/styleItem.test.ts`, `infrastructure/styleGuideRepository.test.ts`.

**Interfaces — Produces:**

```ts
export type StyleChange = { id: string; fromChapter: number; content: string; by: Author };
export type StyleItem = { id: string; name: string; changes: StyleChange[]; deleted?: boolean };
export type ShownItem = { id: string; name: string; content: string; by: Author };
export const MAX_ITEMS = 15, MAX_NAME = 80, MAX_CONTENT = 2000;
export function nameKey(name: string): string;
export function latest(item: StyleItem): StyleChange;            // fromChapter lớn nhất
export function itemsAt(items: StyleItem[], chapter: number): ShownItem[];
export function legacyItems(fields: StyleGuide): StyleItem[];    // id "legacy-<field>", fromChapter 1
// StyleGuideRepository
items(novelId): Promise<StyleItem[]>;                            // gồm cả mục đã xoá
add(novelId, input: { name: string; content: string }): Promise<StyleItem>;      // PERSON, fromChapter 1; hồi sinh tên đã xoá
edit(novelId, id, input: { name: string; content: string }): Promise<StyleItem>; // sửa latest, thành PERSON
change(novelId, id, input: { fromChapter: number; content: string }): Promise<StyleItem>;
removeChange(novelId, id, changeId): Promise<StyleItem>;         // không cho xoá lần cuối cùng
remove(novelId, id): Promise<void>;                              // xoá mềm
addByAi(novelId, chapter: number, found: { name: string; content: string }[]): Promise<void>;
apply(novelId, input: { guide: string; items: { name: string; content: string }[]; samples: VoiceSample[] }): Promise<void>;
```

Trùng tên hoặc quá 15: `ConflictException` nói rõ lý do; không tìm thấy: `NotFoundException`. Mục "của người" là mục có `latest(item).by === "PERSON"`.

- [ ] **Step 1: Viết test**
  - `itemsAt picks the change in force`: hai lần đổi (1, 500) → chương 499 ra bản 1, chương 500 ra bản 500; mục bắt đầu ở chương 30 không hiện ở chương 29; mục đã xoá không hiện.
  - `legacy fields become items`: `{ tone: { value: "hài", by: "AI" }, units: { value: "", by: "AI" } }` → đúng một mục tên `Giọng văn`; tên sáu ô lấy theo spec.
  - kho: `"Giọng  văn"` và `"giọng văn"` là trùng; mục thứ 16 bị từ chối, thêm lần đổi cho mục thứ 15 thì được; `addByAi` thêm lần đổi cho mục AI, bỏ qua mục người, mục đã xoá, và nội dung không đổi; sau lần ghi đầu, trường `fields` cũ còn nguyên.
  - `concurrent writes lose nothing`: `Promise.all([add(a), addByAi(1,[b]), add(c)])` → ba mục.
- [ ] **Step 2:** `npm test` — Expected: FAIL.
- [ ] **Step 3: Cài đặt.** Mọi lần ghi xếp hàng qua một promise tail (như `ApplyService.decide`); đọc `items`, chưa có thì `legacyItems(fields)`.
- [ ] **Step 4:** `npm test && npm run typecheck` — Expected: PASS cho test mới (route và pipeline còn dùng API cũ thì giữ tạm, bỏ ở Task 5–7).
- [ ] **Step 5: Commit** `feat(style): free-form style items with changes by chapter`.

### Task 5: API văn phong

**Package:** `modules/style-guide/api`.

**Files:** `api/styleGuideRoutes.ts` (+ test).

**Interfaces — Consumes:** Task 4. **Produces:** `GET /` → `{ items: StyleItem[] (không gồm đã xoá), guide?, samples? }`; `POST /items`, `PUT /items/:id`, `DELETE /items/:id`, `POST /items/:id/changes`, `DELETE /items/:id/changes/:changeId`; body `{name, content}` hoặc `{fromChapter: int ≥ 1, content}`. Bỏ `PUT /:field`.

- [ ] **Step 1: Viết test**: mỗi route một đường 2xx; viewer đọc 200, ghi 403; không token 401; tên rỗng, 81 ký tự, content 2001, `fromChapter: 0` → 400; trùng tên 409; id lạ 404.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `npm test` PASS. **Step 5: Commit** `feat(style): item endpoints`.

### Task 6: Prompt dịch và bước ghi ngữ cảnh

**Package:** `modules/translation-job/{application,domain}`.

**Files:** `application/pipelineService.ts`, `domain/agentResult.ts`, `domain/outputSchema.ts` (+ test của ba file).

**Interfaces — Produces:** prompt `TRANSLATE`/`EDIT`/`QA` có `styleItems: {name, content, by}[]` = `itemsAt(chapter)`, không còn `styleGuide`; prompt `CONTEXT` có `styleItems: {id, name, content, by}[]` và `removedStyleNames: string[]`, không còn `styleGuideMissing`; `outputSchema` của `CONTEXT` thay `styleGuide` bằng `styleItems: list({name, content})`; `contextResult.styleItems` mặc định `[]`.

- [ ] **Step 1: Viết test**: prompt chương 499 và 500 mang đúng lần đổi; `CONTEXT` trả `[{name:"", content:"x"}, {name:"a".repeat(81), content:"x"}, {name:"Mới", content:"y"}, {name:"mới", content:"z"}]` → bước COMPLETED, đúng một mục `Mới` với `y`; kết quả cũ không có `styleItems` vẫn COMPLETED.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt; `saveContext` gọi `styleRepo.addByAi(novelId, chapter, …)` sau khi lọc mục hỏng. **Step 4:** `npm test && npm run typecheck` PASS. **Step 5: Commit** `feat(pipeline): carry free-form style items`.

### Task 7: Gợi ý văn phong và Soát ngữ cảnh

**Package:** `modules/style-guide/{application,api,domain}`, `modules/context-review`.

**Files:** `styleSuggestionService.ts`, `styleSuggestionRoutes.ts`, `styleDraft.ts`, `context-review/domain/proposal.ts`, `application/{applyService,currentContext,reviewService}.ts` (+ test tương ứng).

**Interfaces — Produces:** `StyleDraft.items: {name, content}[]`; suggestion API và `apply` dùng `items` thay `styleGuide` (≤ 15); `Current.styleItems: StyleItem[]`; đề xuất `STYLE` có `value: {name, content}`, hành động `ADD|UPDATE|DELETE`, `targetId` là id mục, `fromChapter` được phép ở `UPDATE` (tạo lần đổi). Bản nháp và đề xuất cũ kiểu `{field, value}` đọc thành tên tương ứng. Xoá `STYLE_FIELDS` sau task này.

- [ ] **Step 1: Viết test**: apply gợi ý ghi đè mục trùng tên, giữ mục khác, mọi mục áp dụng là `PERSON`; `STYLE UPDATE` có `fromChapter: 500` tạo lần đổi khi nhận; đề xuất trỏ mục đã xoá → `STALE`; bản nháp và đề xuất kiểu cũ vẫn đọc và nhận được.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `npm test && npm run typecheck` PASS, `grep -r STYLE_FIELDS src` chỉ còn trong chỗ đổi dữ liệu cũ. **Step 5: Commit** `feat(style): suggestions and review use items`.

### Task 8: Agent dùng `styleItems` (`ai-agent-sdk-service`)

**Files:** `SKILL.md`, `AGENTS.md`, `references/{memory,quality,translation}.md`, `novelTranslationSkill.test.ts`.

- [ ] **Step 1: Viết test**: `SKILL.md` nhắc `styleItems` và `removedStyleNames`; mẫu JSON của `CONTEXT` và `STYLE` có `"styleItems": [{ "name"` / `"items": [{ "name"`; không còn `narratorAddress`; `quality.md` giữ mức `BLOCKER`/`MINOR` cho mục người/AI.
- [ ] **Step 2:** FAIL. **Step 3:** sửa hướng dẫn; nói rõ: nếu prompt còn `styleGuide` thì vẫn áp dụng như cũ (deploy agent trước service). **Step 4:** PASS. **Step 5: Commit** `feat(novel-translation): free-form style items`.

### Task 9: Màn Văn phong (`dev-tool-web`)

**Package:** `features/novel-translate/{api,components/style-tab,components/style-suggestion,components/proposals-tab,models}`.

**Interfaces — Consumes:** Task 5, 7. **Produces:** `StyleGuideApiService`: `get(novelId): Observable<StyleItem[]>`, `add`, `edit`, `remove`, `addChange`, `removeChange`; bỏ `STYLE_FIELDS`.

- [ ] **Step 1: Viết test** (thay test sáu ô): danh sách hiện tên, nội dung, chip `AI`/`Bạn`, "Từ chương 500", lịch sử gấp; `Thêm mục`, `Lưu`, `Xoá`, `Đổi từ chương…` gọi đúng API rồi tải lại; lỗi 409 hiện thông báo và giữ chữ đang gõ; chỉ xem thì không có nút; màn gợi ý sửa và áp dụng `items`; dòng đề xuất `STYLE` hiện tên mục.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt theo sơ đồ ở spec, i18n hai ngôn ngữ, bỏ key sáu ô. **Step 4:** `npx ng test --watch=false && npm run typecheck && npm run build-prod` PASS; chụp màn ở 390px không tràn ngang. **Step 5: Commit** `feat(novel-translate): free-form style list`.

---

## Phần 4: Đề xuất sau mỗi lần dịch

### Task 10: Bước ghi ngữ cảnh sinh đề xuất (`novel-translate-service`)

**Package:** `modules/translation-job`, `modules/context-review/{domain,infrastructure}`.

**Files:** `pipelineService.ts`, `agentResult.ts`, `outputSchema.ts`, `proposalRepository.ts`, `proposal.ts` (+ test).

**Interfaces — Produces:** prompt `CONTEXT` thêm `recordedTerms: {id, original, translated, status}[]` (thuật ngữ có mặt trong chương); kết quả thêm `suggestions: unknown[]` cùng hình `rawProposal`, chỉ nhận `TERM` `UPDATE` và `STYLE` `UPDATE|DELETE`; `ProposalRepository.suggest(novelId, draft): Promise<void>`: cùng `type`+`targetId` chỉ có một `PENDING` (mới thay cũ), giá trị đã `REJECTED` không tạo lại.

- [ ] **Step 1: Viết test**: đổi thuật ngữ `APPROVED` và mục của người thành đề xuất `PENDING`, dữ liệu chưa đổi; chạy lại chương với giá trị khác → vẫn một đề xuất, giá trị mới; đã `REJECT` rồi trả đúng giá trị đó → không có gì; đề xuất hỏng hoặc trỏ id lạ bị bỏ, bước vẫn COMPLETED; xoá đích rồi `APPLY` → `STALE`; `QA` trượt thì không có đề xuất.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt, dùng `usable()` với `loadCurrent`; `fromChapter` của đề xuất là chương đang chạy. **Step 4:** `npm test` PASS. **Step 5: Commit** `feat(pipeline): suggest term and style changes`.

### Task 11: Sửa rồi nhận

**Package:** `modules/context-review/{api,application}`.

**Interfaces — Produces:** `POST /proposals/decide` nhận thêm `values?: Record<string /*proposalId*/, Record<string, string>>`, chỉ áp cho `APPLY`; chỉ ghi đè `translated` (TERM) và `content` (STYLE).

- [ ] **Step 1: Viết test**: nhận với giá trị sửa ghi đúng chữ đã sửa; khoá khác bị bỏ qua; chữ rỗng → 400.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** PASS. **Step 5: Commit** `feat(review): accept a proposal with edits`.

### Task 12: Agent trả đề xuất (`ai-agent-sdk-service`)

- [ ] **Step 1: Viết test**: `SKILL.md` mục `CONTEXT` có `"suggestions"`, nhắc `recordedTerms`, và câu "only when the recorded value is wrong for this chapter".
- [ ] **Step 2:** FAIL. **Step 3:** viết hướng dẫn kèm mẫu JSON đúng `rawProposal`. **Step 4:** PASS. **Step 5: Commit** `feat(novel-translation): suggest changes to recorded terms and style`.

### Task 13: Danh sách "Đề xuất" (`dev-tool-web`)

**Package:** `features/novel-translate/{components/proposals-tab,pages/chapter-reading,api}`.

- [ ] **Step 1: Viết test**: tab hiện `Đề xuất (n)` theo số `PENDING`; dòng có giá trị cũ → mới, từ chương, lý do; `Sửa rồi nhận` gửi `values`; màn đọc có liên kết tới tab khi chương đang xem có đề xuất, không có thì ẩn.
- [ ] **Step 2:** FAIL. **Step 3:** cài đặt. **Step 4:** `npx ng test --watch=false && npm run typecheck && npm run build-prod` PASS. **Step 5: Commit** `feat(novel-translate): review suggestions after translation`.

---

## Đối chiếu quy tắc

| Quy tắc | Đáp ứng ở |
|---|---|
| Ranh giới module; SDK chỉ trong `integrations/` | Không thêm thư viện |
| Validate Zod ở biên; lỗi chuẩn của `core-common` | Task 2, 4, 5, 10, 11 |
| Route mới có test 401/403/2xx | Task 2, 5 |
| FE: shared component, i18n, responsive, spec cho service và component | Task 3, 9, 13 |
| Test cho domain và service | Task 1–13 |
