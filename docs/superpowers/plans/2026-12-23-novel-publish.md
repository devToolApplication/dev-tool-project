# Đăng truyện từ novel-translate-service Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người vận hành đăng và gỡ truyện đã duyệt từ service dịch sang `novel-reader-service` bằng API.

**Architecture:** Module mới `modules/publishing` trong `novel-translate-service`: đọc trạng thái chương từ `AdminViewService`, gọi API nội bộ của service đọc qua port `ReaderCatalog` (adapter dùng `createApiClient`), nhớ bản nháp đã đăng ở collection `publishedChapters`.

**Tech Stack:** Node.js 24, Express 5, Zod 4, MongoDB driver, core lib 1.1.0, `node:test`, `supertest`.

**Spec:** `docs/superpowers/specs/2026-12-22-novel-reader-service-design.md` (mục 5, 6, 10)

## Global Constraints

- Quyền: ghi `NOVEL_TRANSLATE_CONFIG_WRITE`, đọc `NOVEL_TRANSLATE_READ`.
- Chỉ đăng khi `rights.status = CLEARED`. Chỉ gửi chương `APPROVED`, đúng bản nháp đã duyệt.
- Giới hạn khớp service đọc: title 1..200, author 1..100, summary ≤5000, coverColor `#RRGGBB`, genres ≤10, chapter title ≤300, mỗi đoạn ≤10000.
- Tối đa 200 chương mỗi lần đăng.
- `NOVEL_READER_BASE_URL` trống: `publish`/`unpublish` báo lỗi chưa cấu hình, service vẫn chạy.
- Gọi API chỉ qua `createApiClient`, không `fetch`.

## Review Focus

1. Chương đã đăng rồi bị dịch lại, chưa duyệt: bản cũ trên web giữ nguyên, các chương sau vẫn đăng tiếp.
2. Service đọc mất dữ liệu (chapterCount 0) trong khi `publishedChapters` còn: bấm Đăng gửi lại hết.
3. Gửi lỗi giữa chừng: chương đã gửi được ghi nhớ, bấm lại chạy tiếp.
4. Gỡ truyện chưa từng đăng: thành công, không 404.
5. Đoạn rỗng hoặc chương duyệt mà không còn đoạn nào: không gửi chương rỗng, dừng và báo lý do.

## File Structure

```
src/modules/publishing/domain/publication.ts          # kiểu Publication, ReaderCatalog (port), PublishedChapter
src/modules/publishing/application/publishingService.ts
src/modules/publishing/infrastructure/publishedChapterRepository.ts
src/modules/publishing/infrastructure/httpReaderCatalog.ts
src/modules/publishing/api/publicationRoutes.ts
sửa: modules/novel/domain/novel.ts, modules/novel/infrastructure/novelRepository.ts, app.ts, .env.example, cicd/k8s/.env.example, README.md
```

---

### Task 1: Thông tin công bố

**Interfaces — Produces:**
- `Publication = { title: string; author: string; summary: string; status: "ONGOING" | "COMPLETED"; coverColor: string }`; `Novel.publication?: Publication`
- `NovelRepository.setPublication(id: string, publication: Publication, rights?: NovelRights): Promise<Novel | null>`
- `PUT /v1/novels/:id/publication` body `Publication & { rightsStatus?: "UNKNOWN" | "CLEARED" }` (strict); `GET` cùng đường dẫn trả `{ publication: Publication | null, rightsStatus: string, published: PublishedStory | null }`

- [ ] Test: viewer PUT → 403; thiếu `author` → 400; `coverColor: "red"` → 400; field lạ → 400; hợp lệ → GET trả đúng giá trị và `published: null` khi chưa đăng; novel không tồn tại → 404.
- [ ] FAIL → viết → PASS. Commit.

### Task 2: Đăng và gỡ

**Interfaces — Produces:**
- `ReaderCatalog = { findStory(sourceId): Promise<PublishedStory | null>; putStory(sourceId, story: ReaderStory): Promise<PublishedStory>; putChapter(sourceId, number, chapter: { title: string; paragraphs: string[] }): Promise<PublishedStory>; deleteStory(sourceId): Promise<void>; deleteChaptersFrom(sourceId, number): Promise<void> }`
- `PublishedStory = { slug: string; chapterCount: number; updatedAt: string }`; `ReaderStory = Publication & { genres: { slug: string; name: string }[] }`
- `PublishedChapterRepository`: `listByNovel(novelId): Promise<PublishedChapter[]>`, `save(p: PublishedChapter)`, `deleteFrom(novelId, number)`; `PublishedChapter = { novelId: string; number: number; jobId: string }`
- `POST /v1/novels/:id/publish` → `{ slug, chapterCount, sent: number, remaining: number, stopped: { number: number, reason: "NOT_APPROVED" | "MISSING" | "EMPTY" } | null }`
- `DELETE /v1/novels/:id/publish?from=N` → `null`; không có `from` là gỡ cả truyện

Luật: duyệt `AdminViewService.chapterRows` theo `position` từ 1. Số `n` đã có trên web (`n ≤ chapterCount`): gửi lại chỉ khi đã `APPROVED` và `jobId` khác bản đã nhớ, còn không thì bỏ qua. Số `n` mới: phải `APPROVED`, không thì dừng. Chạm 200 chương thì các chương còn gửi được tính vào `remaining`.

- [ ] Test với `ReaderCatalog` giả trong bộ nhớ: đăng 3 chương duyệt 1, 2 → `sent` 2, `stopped {3, NOT_APPROVED}`; đăng lại → `sent` 0; duyệt lại chương 1 bản mới → `sent` 1; thiếu position 2 → `{2, MISSING}`; 201 chương duyệt → `sent` 200, `remaining` 1; năm mục Review Focus; `rights` khác `CLEARED` → 409; chưa có publication → 409; chưa cấu hình reader → 409; genres lấy từ `genreIds`; title chương lấy từ bản dịch, không lấy tên gốc.
- [ ] Test phân quyền: POST/DELETE không token 401, operator 403, admin 200.
- [ ] FAIL → viết → PASS. Commit.

### Task 3: Adapter HTTP và cấu hình

**Interfaces — Produces:** `createHttpReaderCatalog({ baseUrl, credentials, fetcher? }): ReaderCatalog | undefined` (`baseUrl` rỗng → `undefined`)

Đường dẫn: `/v1/internal/stories/:sourceId`, `.../chapters/:number`, `.../chapters?from=N`. Envelope lấy `data`, kiểm bằng Zod. `findStory` và `delete*` coi 404 là "không có".

- [ ] Test bằng `fetcher` giả: đúng method, đường dẫn, header `Authorization`; 404 của GET → `null`; 404 của DELETE → thành công; 500 → ném `ExternalServiceException`.
- [ ] FAIL → viết → PASS.
- [ ] `.env.example`, `cicd/k8s/.env.example`: `NOVEL_READER_BASE_URL=http://novel-reader-service/novel-reader-service`; README ghi 4 API.
- [ ] `npm run typecheck && npm test && npm run build`. Commit.

### Task 4: server-install

**Files:** `platform/110-keycloak/realm/clients/novel-reader-service.yaml` (mới), `clients/novel-translate-service.yaml` (audience `novel-reader-service`, role `NOVEL_READER_SERVICE`), `roles/novel-reader.yaml` (mới), `clients/README.md`, `k8s-deployment/charts/4.jenkins-agent/values.yaml` (`- {name: novel-reader-service}`)

- [ ] Viết, chạy `realm/merge.sh` và `node verify-all.mjs` (nếu chạy được không cần Keycloak thật). Commit.
