# Soát lại ngữ cảnh — Implementation Plan (3/3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (or subagent-driven-development) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax.

**Goal:** AI soát cả danh sách chương đã chọn trong một lần, đề xuất sửa ngữ cảnh, người duyệt theo lô.

**Architecture:** Agent thêm workflow `REVIEW_CONTEXT`; module mới `context-review` tạo việc `REVIEW` trong hàng đợi, lưu đề xuất đã gộp, áp dụng qua các repository sẵn có như thao tác của người. Web thêm tab Đề xuất.

**Spec:** `docs/superpowers/specs/2026-12-23-batch-translate-review-design.md` (mục 3). **Cần plan 1 và 2 xong trước.**

## Global Constraints

- Nhánh `feature/20261223_batch_translate`; không push `master`.
- Không gì đổi ngữ cảnh trước khi người dùng Áp dụng; chương đã dịch không tự sửa.
- Áp dụng được ghi `by: PERSON` (ghi nhớ: `humanEdited`, `CONFIRMED`).
- Mọi phần và lần thử lại của một lần soát dùng **cùng một thread**: callback đầu trả `threadId`, lưu trên `WorkItem`, truyền lại cho các phần sau. Thread mất thì nhận mã mới và đi tiếp.
- Một lần soát là một việc `REVIEW`, tối đa 50 chương; `NOVEL_TRANSLATE_REVIEW_MAX_CHARS` mặc định 120000; các phần chạy lần lượt; đề xuất chỉ lưu khi phần cuối xong.
- Quyền: xem `READ`, soát `EXECUTE`, quyết định `CONFIG_WRITE`; endpoint mới test 401/403/2xx.
- Agent không dùng công cụ, giữ luật trung lập thể loại.

## Review Focus

- AI trả `targetId` không có hoặc của truyện khác: bỏ đề xuất đó, giữ phần còn lại.
- Đề xuất ADD cho thứ đã có y hệt: không tạo.
- Hai đề xuất cùng được tick mà đụng nhau (hai UPDATE một mục): cái đầu áp dụng, cái sau `STALE`.
- Callback đến muộn sau khi việc đã huỷ: không tạo đề xuất.
- Chương chưa có bản dịch: không soát được, tính là bỏ qua khi tạo loạt.
- Một chương dài hơn cả giới hạn: đi riêng một phần, không bị cắt cụt, không vòng lặp.

---

### Task 1: Workflow `REVIEW_CONTEXT` (`ai-agent-sdk-service`)

**Files:** Modify `.agents/skills/novel-translation/SKILL.md`, `agent-home/agents/novel-translation-agent/AGENTS.md`; Test `src/modules/agent-catalog/novelTranslationSkill.test.ts`

**Interfaces — Produces:** vào `{workflow:"REVIEW_CONTEXT", part, parts, chapters:[{chapter, segments, translation}], earlierProposals, terms, addressRules, relations, facts, genres, availableGenres, styleGuide, relationTypes, replyFormat}`; ra `{proposals:[{type, action, targetId?, fromChapter?, chapters, value, reason, evidence}]}` là danh sách **đầy đủ** tính đến phần đó (thay cho `earlierProposals`). `value` theo loại: TERM `{original,translated,type?,aliases?}`; ADDRESS `{speaker,listener,selfTerm,addressTerm}`; RELATION `{characterA,characterB,type,note}`; FACT `{entityId,field,value}`; GENRE `{genreId}`; STYLE `{field,value}`. `UPDATE` = dòng đang ghi sai; đổi theo diễn biến = `ADD` kèm `fromChapter`; không chắc thì không đề xuất.

- [ ] Test `documents the review workflow` (skill nêu đủ 6 loại, soát nhiều chương cùng lúc và nhất quán giữa các phần, quy tắc ADD/UPDATE, không công cụ) → FAIL → viết → `npm test` PASS → commit `novel agent: REVIEW_CONTEXT workflow`.

### Task 2: Đề xuất và soát (`novel-translate-service`, `modules/context-review/{domain,infrastructure,application,api/anonymous}`)

**Files:** Create `domain/proposal.ts`, `infrastructure/proposalRepository.ts`, `application/reviewService.ts`, `api/anonymous/reviewCallbackRoute.ts` (theo cách đăng ký callback hiện có); Modify `translation-job/domain/pipeline.ts` + `outputSchema.ts` nếu dùng chung kiểu schema, `work-queue/application/batchService.ts` (`kind:"REVIEW"`), `app.ts`; Test `domain/proposal.test.ts`, `application/reviewService.test.ts`

**Interfaces — Consumes:** `WorkDispatcher` starter `REVIEW` và `finish` (plan 2). **Produces:**
```ts
export type ProposalType = "TERM"|"ADDRESS"|"RELATION"|"FACT"|"GENRE"|"STYLE";
export type Proposal = { id; novelId; type; action: "ADD"|"UPDATE"|"DELETE"; targetId?; fromChapter?; value; before?;
  reason; evidence; chapters: number[]; status: "PENDING"|"APPLIED"|"REJECTED"|"STALE"; key: string; createdAt: Date };
export function splitParts(chapters: {position: number; chars: number}[], maxChars: number): number[][]; // phần liền nhau, theo thứ tự
export function proposalKey(p): string;                 // type, action, đích, value (chuẩn hoá); không gồm chapter
export function usable(raw, current): Proposal | null;  // lọc đích lạ, hành động sai loại, ADD trùng
// WorkItem giữ tiến độ: part, parts, earlierProposals, threadId; mỗi callback đúng phần thì gửi phần kế, phần cuối mới ghi repo
// repo: upsert(p)  → gộp theo key: thêm chapter, giữ fromChapter sớm nhất; key đã REJECTED/APPLIED thì bỏ qua
POST /v1/public/context-reviews/:workItemId/callback
```
Hành động hợp lệ: TERM/ADDRESS/RELATION/FACT: ADD, UPDATE, DELETE; GENRE: ADD, DELETE; STYLE: UPDATE.

- [ ] **Step 1: Test:** `a list that fits is one AI run with every chapter`; `a long list runs in parts, each seeing earlier proposals`; `every part and retry resumes the thread of the first`; `stores nothing until the last part`; `a part that fails twice stores nothing`; `ignores a callback of an earlier part`; `the same change in two reviews is one proposal`; `keeps the earliest fromChapter`; `a rejected change is not proposed again`; `drops unknown targets and impossible actions, keeps the rest`; `stores a snapshot of what it would change`; `an unreadable answer marks the item and stores nothing`; `a cancelled item ignores its callback`; `a batch skips untranslated chapters`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm test && npm run typecheck` PASS. **Step 5:** commit `feat: AI context review produces proposals`.

### Task 3: Áp dụng và từ chối (`modules/context-review/{application,api}`)

**Files:** Create `application/applyService.ts`, `api/proposalRoutes.ts`; Modify `app.ts`; Test `api/proposalRoutes.test.ts`

**Interfaces — Produces:** `GET /v1/novels/:novelId/proposals?type=&status=` (mặc định `PENDING`); `POST .../proposals/decide {ids: ≤500, decision:"APPLY"|"REJECT"}` → `{done, skipped: [{id, reason}]}`.
Áp dụng: TERM `addByPerson`/`update`/`remove` với `by: {actor: người bấm, source: {kind: "REVIEW", chapters, proposalId}, reason: lý do AI nêu}` (để lịch sử hiện lý do); ADDRESS và RELATION `addByPerson({fromChapter})`/`update`/`remove`; FACT `upsertDelta` (CONFIRMED, humanEdited)/`correct`/`remove`; GENRE `addGenres`/`setGenres`; STYLE `styleRepo.set`. Mục đích đã đổi khác `before` hoặc không còn → `STALE`.

- [ ] **Step 1: Test:** mỗi loại một `applies an accepted <type> as a person's work`; `an edited target makes the proposal stale`; `two updates of one row: first wins`; `rejecting changes nothing`; `skips ids of another novel`; `401/403/2xx`.
- [ ] **Step 2–4:** FAIL → cài đặt (áp lần lượt, theo thứ tự chương) → PASS. **Step 5:** commit `feat: apply or reject context proposals`.

### Task 4: Web (`features/novel-translate`)

**Files:** Create `api/proposal-api.service.ts`, `models/proposal.model.ts` + mapper, `components/proposals-tab/*`; Modify `novel-detail.vm.ts`, `novel-detail.page.html`, `batch-bar` (nút **Soát ngữ cảnh**), module, i18n; Test `.spec.ts` cho service, mapper, tab, batch-bar

**Interfaces — Consumes:** Task 3, bảng có `selection.header` (plan 1). Tab `proposals`: lọc theo loại; cột loại, "đang có → đề xuất" (ghi rõ "sửa lỗi" hay "đổi từ chương N"), lý do, chương; nút `Áp dụng N mục`, `Bỏ N mục`; sau đó báo số bỏ qua kèm lý do.

- [ ] **Step 1: Test:** `shows before and after`; `applies the selected ones and reloads`; `reports skipped ones`; `keeps the selection when the call fails`; `no actions without config write`; `review button sends a REVIEW batch`.
- [ ] **Step 2–4:** FAIL → cài đặt → `npm run test && npm run build`. **Step 5:** commit `feat: context proposals tab`.

- [ ] `batch-bar`: chọn tối đa 50 chương cho **Soát ngữ cảnh**; khung tiến độ hiện "phần x/y".

API thêm cho mockup: loạt `REVIEW` trong `GET batches` trả `chapterIds`, `positions` (để ghi "chương 1–40"), `part`, `parts`, `pending` (số đề xuất chờ duyệt của truyện); `GET proposals?status=` nhận `PENDING` (mặc định) hoặc `HANDLED` (= APPLIED, REJECTED, STALE) và mỗi đề xuất trả đủ `value`, `before` để hiện tên và "cũ → mới". Lọc theo loại và đếm số làm ở web.

Giao diện theo mockup đã duyệt ở `docs/superpowers/specs/mockups/2026-12-23-batch-translate-review/`, màn 1, 3, 4. Thêm so với Task 4: khung soát ba trạng thái (đang soát phần x/y, xong kèm nút xem đề xuất, lỗi kèm **Soát lại** đúng danh sách cũ); `GET batches` trả thêm `chapterIds` cho loạt `REVIEW`; tab Đề xuất đứng sau tab Chương, có số đang chờ. Test thêm: `review again sends the same chapters`, `blocks review above 50 chapters`.

### Task 5: Deploy (hỏi người dùng trước)

- [ ] Deploy SDK → service → web; soát 3 chương của một truyện thật, xem đề xuất có đúng không.

## Đối chiếu checklist review

- [ ] BE: `context-review` đúng tầng, gọi repository của module khác qua phần public như `app.ts` đang nối; domain thuần; callback ẩn danh như callback hiện có; 401/403/2xx.
- [ ] FE: chỉ `app-*`; store/page theo mục 16; i18n vi/en.
