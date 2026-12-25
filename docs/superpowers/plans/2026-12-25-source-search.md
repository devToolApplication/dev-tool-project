# Tìm nguồn truyện: "Tải thêm" và batch chi tiết — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (hoặc giao Codex theo từng task). Steps use `- [ ]`.

**Goal:** Duyệt được trang tiếp theo; một trang danh sách chỉ cần một request chi tiết, mô tả vẫn hiện dần.

**Architecture:** BE thêm `POST /v1/source/piaotia/books/details` trả NDJSON từng cuốn. Web đọc dần `partialText` (app dùng `HttpClientModule`, backend XHR) và thêm nút "Tải thêm".

**Tech Stack:** Express + node:test (novel-translate-service); Angular + vitest (dev-tool-web).

**Spec:** `docs/superpowers/specs/2026-12-25-source-search-design.md`

## Global Constraints
- Nhánh `feature/20261225_source_search` tách từ `master` ở cả hai repo; không commit lên `master`.
- `bookPaths`: 1–30 phần tử khớp `^\d+/\d+$`; quyền `NOVEL_TRANSLATE_READ`; tối đa 3 cuốn cùng lúc.
- Một trang = 30 cuốn (`PAGE_SIZE = 30`).
- Web: chỉ dùng `app-*`, chữ qua i18n `vi` + `en`, mapper viết tay; theo `fe-code-structure-rules.md` (kể cả 8.10) và `backend-nodejs-coding-rules.md`.
- API một cuốn giữ nguyên.

## Review Focus
1. Dòng NDJSON bị cắt giữa chừng (kể cả giữa một ký tự tiếng Việt): web chỉ đọc dòng đã có `\n` (Task 3).
2. Người dùng đổi bộ lọc khi đang tải thêm: kết quả cũ không nối vào danh sách mới (Task 4).
3. Một cuốn lỗi ở trang nguồn: các cuốn khác vẫn có mô tả (Task 1, 3).
4. Đóng trang giữa chừng: BE không lấy tiếp cuốn chưa bắt đầu (Task 1, 2).
5. Bấm "Tải thêm" hai lần nhanh: chỉ một request (Task 4).

---

### Task 1: BE — lấy chi tiết nhiều cuốn (`modules/source-piaotia/application`)
**Files:** Modify `sourceDiscoveryService.ts`; Test `sourceDiscoveryService.test.ts`.
**Produces:** `type DetailLine = { bookPath: string; detail: BookDetail } | { bookPath: string; error: true }`; `detailsOf(bookPaths: readonly string[], emit: (line: DetailLine) => void, stopped: () => boolean): Promise<void>`.
- [ ] Test: `emits each book as it finishes`; `never fetches more than 3 at once`; `a failing book yields error:true and the rest still arrive`; `starts no new book once stopped`.
- [ ] Chạy `npm test`: FAIL. Cài `detailsOf` (3 worker đọc chung một chỉ số, gọi `detail`). Chạy lại: PASS. Commit.

### Task 2: BE — endpoint NDJSON (`modules/source-piaotia/api`)
**Files:** Modify `sourceDiscoveryRoutes.ts`; Test `sourceDiscoveryRoutes.test.ts`; tài liệu OpenAPI nếu repo đang liệt kê endpoint.
**Consumes:** `detailsOf`.
- [ ] Test: body thiếu/rỗng/31 phần tử/`"../1"` → 400; không token → 401; thiếu quyền → 403; hợp lệ → 200, `content-type` `application/x-ndjson`, `x-accel-buffering: no`, mỗi cuốn một dòng JSON.
- [ ] FAIL → cài `router.post("/books/details", …)`: `res.write(JSON.stringify(line) + "\n")`, `stopped = () => res.destroyed`, xong thì `res.end()` → PASS. `npm run build`. Commit.

### Task 3: Web — gọi một lần và đọc dần (`features/novel-translate/{api,models,stores}`)
**Files:** Modify `api/source-discovery-api.service.ts`, `models/source-book.mapper.ts`, `stores/source-search.store.ts`; Test các `.spec.ts` tương ứng (thêm spec cho api service nếu chưa có).
**Produces:** `details(bookPaths: readonly string[]): Observable<{ bookPath: string; detail: SourceBookDetail | null }>`.
- [ ] Test api (`HttpTestingController`): POST đúng URL và body, `observe: 'events'`, `responseType: 'text'`; `DownloadProgress` có 1 dòng rưỡi → phát đúng 1 mục; `Response` cuối → phát phần còn lại, không phát trùng.
- [ ] Test store: một trang gọi `details` đúng **một** lần với mọi `bookPath` chưa có; mục `detail: null` bỏ qua; `details` lỗi không làm mất danh sách.
- [ ] FAIL → thay `loadDetails` (bỏ `mergeMap`, bỏ `detail()` nếu không còn ai dùng) → PASS. Commit.

### Task 4: Web — trang tiếp theo trong store (`features/novel-translate/stores`)
**Files:** Modify `source-search.store.ts` + spec.
**Produces:** signals `hasMore`, `loadingMore`, `moreError`; `loadMore(): void`.
- [ ] Test: `browse` trả đủ 30 → `hasMore`; `loadMore` gọi `page: 2` cùng bộ lọc, nối và bỏ trùng; gọi hai lần khi đang tải → một request; trang không có cuốn mới hoặc < 30 → `hasMore=false`; lỗi → giữ danh sách, `moreError`, bấm lại được; `browse` mới huỷ `loadMore` cũ; `search` → `hasMore=false`.
- [ ] FAIL → cài → PASS. Commit. (Chi tiết chỉ gọi cho cuốn mới; request chi tiết của trang trước không bị huỷ.)

### Task 5: Web — nút và dòng nhắc (`features/novel-translate/pages/source-search`, `core/i18n`)
**Files:** Modify `source-search.page.{html,ts,css,spec.ts}`, `novel-translate.i18n.json`.
- [ ] Test: có `hasMore` thì hiện `data-testid="nt-load-more"`, bấm gọi `loadMore`; tìm theo từ khoá đủ 30 kết quả thì hiện `sourceSearch.searchLimit` ("Chỉ xem được 30 kết quả đầu, hãy gõ tên cụ thể hơn"), không có nút.
- [ ] FAIL → cài (`app-button` `[loading]`, `app-alert` cho `moreError`, key `sourceSearch.loadMore`) → PASS. `npm test`, `npm run build`. Chụp 375px và 1440px. Commit.

## Sau khi xong
- Đẩy nhánh feature; hỏi trước khi lên `master` và build Jenkins.
- Sau deploy: bấm thử trên web thật, kiểm mô tả hiện dần qua proxy.

## Đối chiếu checklist
Theo nghiệp vụ, đúng thư mục (mục 2.2); api không toast, store giữ state; không gọi lặp (8.10); spec cho service, store, component; i18n đủ hai ngôn ngữ.
