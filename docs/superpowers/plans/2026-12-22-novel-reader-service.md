# novel-reader-service (bước 1: đọc và đăng) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Cập nhật 23/12:** xem mục 10 của spec. Dùng core lib 1.1.0 (không phải 1.0.0), đẩy lên các nhánh `feature/20261223_*` ghi ở đó (không phải `claude/stoic-ritchie-bxr9mt`). Phần `novel-translate-service` có plan riêng.

**Goal:** Service mới nhận truyện được đăng và trả cho web qua API công khai, chạy trên cluster.

**Architecture:** Express 5 trên `core-starter`; module `publishing` ghi, module `catalog` đọc; MongoDB chung server, database `novel_reader`, collection tiền tố `reader`. `publishing` sở hữu model và repository ghi; `catalog` sở hữu repository đọc trên cùng collection (chỉ đọc).

**Tech Stack:** Node.js 24, TypeScript 5 (ESM/NodeNext), Zod 4, MongoDB driver 7, `@devtoolapplication/core-{starter,common,mongo}` 1.0.0, `node:test`, `mongodb-memory-server`, `supertest`.

**Spec:** `docs/superpowers/specs/2026-12-22-novel-reader-service-design.md`
**Rule bắt buộc:** `docs/standards/rules/backend-nodejs-coding-rules.md`, `be-keycloak-authorization-rules.md`, `deployment-k8s-rules.md`

## Global Constraints

- Context path `/novel-reader-service`; công khai `/v1/public/**`, nội bộ `/v1/internal/**` role `NOVEL_READER_SERVICE`.
- Router nội bộ tạo bằng `secureRoutes`; router công khai nằm trong `api/anonymous` và đăng ký bằng `registerAnonymousRoutes`.
- Trả lời bằng `sendResponse(res, ApiResponse.ok(...))`; phân trang `PageResponse`, `page` từ 0, `size` tối đa 100.
- File PascalCase; mapping `XxxResponse.from` / `XxxRequest.toCommand` / `XxxEntity.toDomain`; audit `AuditFields`.
- Cổng 8080 (API), 8081 (management). File ≤ 400 dòng, function ≤ 40 dòng, ≤ 4 tham số.

## Cần có trước khi bắt đầu (việc của người dùng)

1. Repo `devToolApplication/novel-reader-service` (tạo qua form, private).
2. Quyền đọc GitHub Packages (`read:packages`) để `npm install` và sinh `package-lock.json`. Không có thì dừng ở Task 1.
3. Node 24 trong môi trường làm (cài được từ registry).

## Review Focus

1. Tên trùng hoặc chỉ toàn ký tự đặc biệt: slug vẫn duy nhất và không rỗng (Task 2, 3).
2. Đăng lại y nguyên: không đổi slug, không đẩy truyện lên đầu "mới cập nhật" (Task 4).
3. Gỡ chương cùng lúc đang đăng: số chương vẫn liền mạch (Task 4).
4. Ký tự regex trong ô tìm (`(`, `*`): trả kết quả rỗng, không 500 (Task 5).
5. Truyện chưa có chương nào: không lộ ra công khai (Task 5, 6).

## File Structure

```
src/main.ts, app.ts
src/common/{config/ServiceProperties.ts, security/Permissions.ts, util/VietnameseText.ts, error/NovelReaderErrorCode.ts}
src/modules/publishing/{api, api/request, api/response, application, application/command, domain/model, domain/type, domain/policy, infrastructure/persistence}
src/modules/catalog/{api/anonymous, api/request, api/response, application, application/command, domain/model, infrastructure/persistence}
test/support/TestApp.ts
cicd/k8s/{config.env, secret.example.env, deployment.yaml}, cicd/scripts/, Dockerfile, Jenkinsfile
```

---

### Task 1: Khung service khởi động được
**Package:** gốc repo, `common/config`, `test/support`

**Files:** `package.json`, `tsconfig.json`, `eslint.config.js`, `.dependency-cruiser.cjs`, `.env.example`, `src/main.ts`, `src/app.ts`, `src/common/config/ServiceProperties.ts`, `test/support/TestApp.ts`, `src/app.test.ts`

**Interfaces — Produces:**
- `buildApp(properties: CoreProperties, db: Db): Application` (không listen)
- `startTestApp(): Promise<{ baseUrl: string; db: Db; token(...roles: string[]): Promise<string>; close(): Promise<void> }>` dùng `createTestJwks`, `jwtWithRoles`, `createTestSecurityConfig` từ `core-security/testing` và `MongoMemoryServer`

- [ ] Viết test `src/app.test.ts`: `GET /novel-reader-service/v1/public/missing` → 404; `GET /novel-reader-service/v1/internal/missing` không token → 401 `errorCode: "COMMON_401"`.
- [ ] `npm test` → FAIL (chưa có `buildApp`).
- [ ] Viết `buildApp` (`createApplication`, readiness `mongo`), `main.ts` (`createCoreProperties`, `createMongoProperties`, `connectMongo`, `onShutdown`, `start`). Scripts: `lint`, `typecheck`, `test`, `build`, `arch:check`.
- [ ] `npm run lint && npm run typecheck && npm test && npm run build && npm run arch:check` → tất cả pass. Commit.

### Task 2: Luật miền
**Package:** `common/util`, `modules/publishing/domain/{model,type,policy}`

**Interfaces — Produces:**
- `toSlug(text: string): string`, `normalizeVietnamese(text: string): string`
- `type Story = { id, sourceId, slug, title, author, summary, genres: Genre[], status: StoryStatus, coverColor, chapterCount, updatedAt: Date }`; `Genre = { slug, name }`; `STORY_STATUSES = ['ONGOING','COMPLETED']`
- `type Chapter = { storyId, number, title, paragraphs: string[], publishedAt: Date }`
- `canPublishChapter(chapterCount: number, number: number): boolean`
- `buildSlugCandidate(title: string, attempt: number): string`

- [ ] Test: `toSlug('Kiếm Khách Phố Sương') === 'kiem-khach-pho-suong'`; `toSlug('Đạo!!! Tổ') === 'dao-to'`; `buildSlugCandidate('***', 1) === 'truyen'`; `buildSlugCandidate('A', 2) === 'a-2'`; `canPublishChapter(3, 4)` và `(3, 1)` true, `(3, 5)` và `(3, 0)` false.
- [ ] Chạy → FAIL; viết hàm thuần; chạy → PASS. Commit.

### Task 3: Lưu trữ phía ghi
**Package:** `modules/publishing/infrastructure/persistence`

**Interfaces — Produces:**
- `StoryRepository`: `findBySourceId(sourceId): Promise<Story|undefined>`, `create(story): Promise<void>` (trùng slug → `ConflictException(NovelReaderErrorCode.SLUG_TAKEN)`), `update(story): Promise<void>`, `extendChapterCount(storyId, number, at: Date): Promise<boolean>` (compare-and-set: chỉ khi `chapterCount >= number - 1`), `shrinkChapterCount(storyId, keep): Promise<void>`, `delete(storyId): Promise<void>`
- `ChapterRepository`: `upsert(chapter): Promise<void>`, `delete(storyId, number)`, `deleteFrom(storyId, number)`
- `ensurePublishingIndexes(db): Promise<void>` (unique `slug`, `sourceId`, `(storyId, number)`; thêm `genres.slug + updatedAt`, `updatedAt`), gọi trước readiness

- [ ] Test (Mongo trong bộ nhớ): tạo hai truyện cùng slug → `ConflictException`; `extendChapterCount` với `number = 3` khi `chapterCount = 1` trả `false`; `upsert` cùng `(storyId, 1)` hai lần còn một bản ghi.
- [ ] FAIL → viết Entity + RepositoryImpl → PASS. Commit.

### Task 4: API đăng và gỡ
**Package:** `modules/publishing/{application,application/command,api,api/request,api/response}`, `common/security`

**Interfaces — Produces:**
- `Permissions.CAN_PUBLISH = anyRole('NOVEL_READER_SERVICE')`
- `StoryPublishingService`: `publishStory(command: PublishStoryCommand): Promise<Story>`, `getStory(sourceId): Promise<Story>`, `removeStory(sourceId): Promise<void>`
- `ChapterPublishingService`: `publishChapter(command: PublishChapterCommand): Promise<Story>`, `removeChaptersFrom(sourceId, number): Promise<Story>`
- Route: `PUT|GET|DELETE /v1/internal/stories/:sourceId`, `PUT /v1/internal/stories/:sourceId/chapters/:number`, `DELETE /v1/internal/stories/:sourceId/chapters?from=N`
- Request: story `{title 1..200, author 1..100, summary ≤5000, genres ≤10, status, coverColor #RRGGBB}`; chapter `{title ≤300, paragraphs 1..2000, mỗi đoạn ≤10000}`; `.strict()`. `HTTP_BODY_LIMIT=2mb`
- Response: `PublishedStoryResponse = { slug, chapterCount, updatedAt }`

- [ ] Test phân quyền cho từng route: không token 401, role `NOVEL_TRANSLATE_ADMIN` 403, `NOVEL_READER_SERVICE` 200.
- [ ] Test hành vi: đăng hai truyện cùng tên → slug `x`, `x-2`; đăng lại với tên mới → slug giữ nguyên; `PUT` chương 2 khi chưa có chương 1 → 409; đăng lại chương 1 y nguyên → `updatedAt` không đổi; chương mới → `updatedAt` đổi; `DELETE ...?from=2` → `chapterCount` 1; truyện không tồn tại → 404; `extendChapterCount` trả `false` (bị gỡ giữa chừng) → chương vừa lưu bị xoá và 409.
- [ ] FAIL → viết service, request, response, controller, routes → PASS. Commit.

### Task 5: API đọc truyện
**Package:** `modules/catalog/{domain/model,infrastructure/persistence,application,application/command,api/anonymous,api/request,api/response}`

**Interfaces — Produces:**
- `CatalogRepository`: `search(criteria: StorySearchCriteria, page: PageRequest)`, `findBySlug`, `findBySlugs`, `findByGenres(genreSlugs, excludeSlugs, limit)`, `listGenres`
- `StorySearchCriteria = { q?, genre?, status?, minChapters?, sort: 'moi-cap-nhat'|'so-chuong'|'luot-doc' }`
- Route: `GET /v1/public/genres`, `/stories`, `/stories/by-slugs?slugs` (≤50), `/stories/:slug`, `/stories/:slug/similar`, `/recommended?slugs` (≤50)
- `StoryResponse` đúng field interface `Story` của web (`web/novel-convert-web/src/app/core/data/models.ts`); `views`, `votes` = `{ngay:0,tuan:0,thang:0}`, `rating`, `ratingCount` = 0 tới bước 4
- `luot-doc` tạm xếp như `moi-cap-nhat` tới bước 4

- [ ] Test: tìm `kiem khach` ra "Kiếm Khách"; tìm theo tác giả; `q=(*` → 200 rỗng; lọc `genre`, `status`, `minChapters`; `size=101` → 400; truyện 0 chương không có trong list, detail 404; `by-slugs` giữ thứ tự, bỏ slug lạ; `similar` không chứa chính nó; gọi không token → 200; `metadata.currentPage` = 0.
- [ ] FAIL → viết → PASS. Commit.

### Task 6: API đọc chương và sitemap
**Package:** `modules/catalog/…`

**Interfaces — Produces:**
- Route: `GET /v1/public/stories/:slug/chapters`, `/chapters/latest?limit` (≤20), `/chapters/:number`, `/sitemap`
- `ChapterRefResponse = { number, title, publishedAt }`; `ChapterResponse` thêm `paragraphs`; `SitemapResponse = { slug, chapterCount, updatedAt }[]`
- `title` rỗng → `Chương {number}`
- `Cache-Control: public, max-age=60` cho danh sách, `max-age=600` cho một chương

- [ ] Test: danh sách tăng dần theo `number`; `latest` giảm dần; chương không tồn tại → 404; `number=abc` → 400; tiêu đề rỗng ra `Chương 1`; header cache đúng; sitemap bỏ truyện 0 chương.
- [ ] FAIL → viết → PASS. Commit.

### Task 7: Đóng gói và pipeline
**Package:** `cicd/`, gốc repo; `server-install`

**Files:** `Dockerfile` (`node:24-alpine`, `USER node`, `EXPOSE 8080 8081`), `Jenkinsfile` (theo `novel-translate-service`: cài, typecheck, lint, test, build, Kaniko, deploy, `rollout status`), `cicd/k8s/{config.env,secret.example.env,deployment.yaml}`, `README.md`; `server-install/.../4.jenkins-agent/values.yaml` thêm `- {name: novel-reader-service, secret: true}`

- [ ] `config.env`: `APP_NAME, CONTEXT_PATH, CORS_ALLOWED_ORIGINS=https://novel.169.58.153.62.nip.io, OAUTH2_ISSUER_URI, OAUTH2_AUDIENCE=novel-reader-service, PUBLIC_ROUTES=/v1/public/**, OPENAPI_*, HTTP_BODY_LIMIT=2mb, MONGODB_DB=novel_reader`; `MONGODB_URI` đọc từ `mongodb-secret` dùng chung.
- [ ] Ingress `novel-reader-service-ingress`: host `novel.169.58.153.62.nip.io`, path `/novel-reader-service/v1/public`, TLS dùng secret `novel-convert-web-ingress-tls`, annotation `limit-rps`.
- [ ] `docker build` không có ở đây thì ghi rõ "chưa kiểm"; `helm template` role có tên mới. Commit cả hai repo (nhánh `claude/stoic-ritchie-bxr9mt`).

### Task 8: Deploy và kiểm tra thật
**Package:** vận hành. Mỗi việc đổi hạ tầng phải được người dùng đồng ý trước.

- [ ] Keycloak: client `novel-reader-service`, realm role `NOVEL_READER_SERVICE` (khai trong `server-install/platform/110-keycloak/realm/`), gán cho service account của `novel-translate-service`.
- [ ] Kiểm tra `mongodb-secret` có sẵn trong namespace.
- [ ] Apply Role Jenkins, tạo job, merge `main`, build.
- [ ] Kiểm tra: pod Ready; `GET https://novel.169.58.153.62.nip.io/novel-reader-service/v1/public/genres` → 200; `.../v1/internal/stories/x` từ ngoài → 404; trong cluster không token → 401.
- [ ] Thêm submodule `services/novel-reader-service` vào `dev-tool-project`.

## Đối chiếu checklist review (mục 14.3)

| Nhóm | Task đảm bảo |
|---|---|
| Core lib và dependency | 1 |
| Cấu trúc, đặt tên, kích thước | 1 (lint, arch:check), 2–6 |
| Type, lỗi, mapping | 2, 4, 5, 6 |
| Express, Mongo, config | 1, 3, 4–6 |
| Job nền, streaming | không có trong bước này |
| Bảo mật, vận hành | 4 (401/403/2xx), 7, 8 |
| Test và CI | mọi task, 7 |
