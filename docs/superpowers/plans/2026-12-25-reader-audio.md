# Audio chương truyện ở web đọc: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Người đọc nghe được chương truyện, hết chương tự sang chương sau với audio đã tải sẵn.

**Architecture:** Lúc đăng, `novel-translate-service` gửi kèm `audioUrl` công khai (của `file-mcrs`) trong chính request đăng chương. `novel-reader-service` lưu và trả lại. `novel-convert-web` phát, tải trước chương kế.

**Tech Stack:** Node 24, TypeScript, Express 5, zod 4, MongoDB, `node:test`; Angular 21, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-25-reader-audio-design.md`

## Global Constraints

- Audio chỉ gửi khi `ChapterAudio.translationJobId` đúng là bản đang đăng của chương.
- Link: `<FILE_PUBLIC_URL>/v1/public/files/view/<fileId>`; `FILE_PUBLIC_URL` trống thì đăng không kèm audio.
- Audio lỗi không được làm hỏng việc đọc hay việc đăng.
- Đọc `dev-tool-project/docs/standards/rules/backend-nodejs-coding-rules.md` trước khi sửa service.
- Nhánh ở mỗi repo: `claude/clever-thompson-sln441`. Không merge, không deploy khi chưa được duyệt.
- Thứ tự deploy: file-mcrs, novel-reader-service, novel-translate-service, novel-convert-web. Dịch vụ đọc từ chối
  trường lạ, nên deploy dịch vụ dịch trước nó sẽ làm **Đăng** lỗi 400.
- Chữ giao diện qua i18n (`vi.ts`, `en.ts`); dùng được ở 375px và 1440px.

## Review Focus

- Chương sau không có audio hoặc hết truyện: dừng và báo, không treo (Task 5).
- Tải trước thất bại (mạng, CORS): vẫn phát được từ link (Task 4).
- Người đọc đổi chương khi đang tải trước: bản tải cũ không được phát nhầm, được giải phóng (Task 4).
- Trình duyệt từ chối `play()`: hiện nút phát, không báo lỗi trang (Task 5).
- Đăng lại khi không có gì đổi: không gửi chương nào (Task 2).

---

### Task 0: Kiểm tra hai điều chưa biết (không viết code)

- [ ] **Step 1:** Lấy một `fileId` MP3 có thật (collection `chapterAudios`, DB của novel-translate, `status: "DONE"`), rồi chạy
  `curl -sS -D - -o /dev/null -H 'Range: bytes=0-1023' https://api.169.58.153.62.nip.io/file-mcrs/v1/public/files/view/<fileId>`.
  Expected: `206`, `content-type: audio/mpeg`, có `content-range`. Ghi lại cả `content-length` của file đầy đủ.
- [ ] **Step 2:** Xác định máy đang tạo giọng (biến `TOOL_MCRS_BASE_URL` và TTS profile đang bật; `vieneu-tts` trên cụm đang 0 bản chạy).
  Kết quả Step 1 (25/12/2026): đạt. `206`, `audio/mpeg`, `content-range: bytes 0-1023/4190637`; tải đủ
  4,2 MB mất khoảng 4 giây từ container làm việc. Step 2 chưa kiểm (không chặn việc viết code).
- [ ] **Step 3:** Ghi hai kết quả vào plan này. Step 1 không đạt thì dừng và báo người dùng.

### Task 1: novel-reader-service nhận và trả `audioUrl`

**Package:** `src/modules/publishing`, `src/modules/catalog`

**Files:**
- Modify: `publishing/domain/model/Chapter.ts`, `publishing/application/command/PublishChapterCommand.ts`,
  `publishing/api/request/PublishChapterRequest.ts`, `publishing/application/ChapterPublishingService.ts`,
  `publishing/infrastructure/persistence/{ChapterEntity,ChapterRepositoryImpl}.ts`,
  `catalog/domain/model/CatalogChapter.ts`, `catalog/infrastructure/persistence/CatalogChapterRepositoryImpl.ts`,
  `catalog/api/response/ChapterResponse.ts`, `README.md`
- Test: `publishing/api/StoryPublishingRoutes.test.ts`

**Interfaces:**
- Produces: `PUT /v1/internal/stories/:sourceId/chapters/:number` body `{title, paragraphs, audioUrl?}`;
  `GET /v1/public/stories/:slug/chapters/:number` trả `audioUrl?: string`.

- [ ] **Step 1: Viết test** `"a chapter keeps the audio link it was published with"`: đăng chương 1 với
  `audioUrl: "https://files.test/a.mp3"` → đọc công khai có đúng `audioUrl`; đăng lại cùng chữ với
  `…/b.mp3` → đọc ra `b` (cache đã xoá), `publishedAt` không đổi; đăng lại không có `audioUrl` →
  `"audioUrl" in data === false`; `audioUrl: "http://files.test/a.mp3"` → 400. Thêm khẳng định mục lục
  (`/chapters`) không có `audioUrl`.
- [ ] **Step 2:** `npm test` → FAIL (400 vì trường lạ).
- [ ] **Step 3: Implement.** `audioUrl?: string` ở `Chapter`, command, entity, `CatalogChapter`.
  Schema: `audioUrl: z.url({ protocol: /^https$/ }).max(500).optional()`. `upsert` dùng `$unset` khi không có.
  So "không đổi" gồm cả `audioUrl`. `CatalogChapterRef = Omit<CatalogChapter, "paragraphs" | "audioUrl">`.
- [ ] **Step 4:** `npm test && npm run typecheck && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat: keep a chapter's audio link`.

### Task 2: novel-translate-service gửi link khi đăng

**Package:** `src/modules/publishing`, `src/app.ts`

**Files:**
- Modify: `publishing/domain/publishPlan.ts`, `publishing/domain/readerCatalog.ts`,
  `publishing/application/publishingService.ts`, `publishing/infrastructure/publishedChapterRepository.ts`,
  `app.ts`, `.env.example`, `cicd/k8s/config.env`
- Test: `publishing/api/publicationRoutes.test.ts`

**Interfaces:**
- Consumes: body của Task 1.
- Produces:
  - `ReaderChapter = { title: string; paragraphs: string[]; audioUrl?: string }`
  - `PublishedChapter = { novelId: string; number: number; jobId: string; audioUrl?: string }`
  - `PlanInput.sent: Map<number, { jobId: string; audioUrl?: string }>` (thay `sentJobs`),
    `PlanInput.audio: Map<string, { jobId: string; url: string }>` (khoá `chapterId`)
  - `PlannedChapter.audioUrl?: string`
  - `PublishingDeps.audioRepo: ChapterAudioRepository`, `PublishingDeps.filePublicUrl: string`
  - `AppDeps.filePublicUrl?: string`, mặc định `process.env.FILE_PUBLIC_URL ?? ""`

- [ ] **Step 1: Viết test** (dùng `FakeReaderCatalog`; thêm helper `addAudio(novelId, position, {jobId, fileId})`
  chèn vào `chapterAudios`; app test với `filePublicUrl: "https://files.test/file-mcrs"`):
  - `"a chapter is sent with the public link of its audio"`: link đúng
    `https://files.test/file-mcrs/v1/public/files/view/f1`.
  - `"audio made after publishing is sent by the next publish, once"`: đăng (không audio) → thêm audio →
    đăng: `sent: 1` → đăng nữa: `sent: 0`.
  - `"audio read from another draft is not sent"`: `translationJobId` khác bản đã duyệt → chương không có `audioUrl`.
  - `"without a public file address chapters go without audio"`: app không có `filePublicUrl`.
- [ ] **Step 2:** `node --env-file-if-exists=.env.test --test --import tsx src/modules/publishing/api/publicationRoutes.test.ts` → FAIL.
- [ ] **Step 3: Implement.** `planPublish` gửi lại chương đã có khi `jobId` **hoặc** `audioUrl` khác bản đã gửi;
  `audioUrl` của chương chỉ lấy khi `audio.jobId === jobId` đã duyệt. `publishingService.plan` dựng map từ
  `audioRepo.list(novelId)` (hàng có `fileId` và `translationJobId`; bỏ `/` cuối của `filePublicUrl`).
  `save` dùng `$unset` khi không có link. `FILE_PUBLIC_URL=https://api.169.58.153.62.nip.io/file-mcrs` trong
  `config.env`; để trống kèm chú thích trong `.env.example`.
- [ ] **Step 4:** `npm test && npm run typecheck` → PASS.
- [ ] **Step 5:** Commit `feat: publish a chapter with its audio link`.

### Task 3: file-mcrs cho web đọc tải file

**Package:** cấu hình deploy (`cicd/k8s`)

**Files:** Modify: `cicd/k8s/config.env`

- [ ] **Step 1:** `CORS_ALLOWED_ORIGINS=https://devtool.169.58.153.62.nip.io,https://novel.169.58.153.62.nip.io,https://truyenconvertfull.click`
- [ ] **Step 2:** `npm test && npm run typecheck` → PASS. Kiểm sau deploy:
  `curl -sS -D - -o /dev/null -H 'Origin: https://truyenconvertfull.click' <link ở Task 0>` → có
  `access-control-allow-origin: https://truyenconvertfull.click`.
- [ ] **Step 3:** Commit `chore: let the reader web fetch public files`.

### Task 4: novel-convert-web: dữ liệu, tải trước, ghi nhớ

**Package:** `src/app/core/data`, `src/app/core/storage`

**Files:**
- Modify: `core/data/models.ts` (`Chapter.audioUrl?: string`)
- Create: `core/data/audio-preload.ts`, `core/data/audio-preload.spec.ts`,
  `core/storage/listening.store.ts`, `core/storage/listening.store.spec.ts`

**Interfaces:**
- Produces:
  - `AudioPreload` (`providedIn: 'root'`): `preload(url: string): void` (chỉ giữ một link; link mới thì huỷ
    fetch cũ và `revokeObjectURL`), `source(url: string): string` (object URL nếu đã tải xong, không thì chính `url`),
    `clear(): void`
  - `ListeningStore` (khoá `nr.listening.v1`, qua `BrowserStorage`): `rate(): number` (mặc định 1, kẹp 0.75–2),
    `setRate(value: number): void`, `positionOf(slug: string, number: number, url: string): number`,
    `save(slug: string, number: number, url: string, seconds: number): void` (giữ 50 chương gần nhất)

- [ ] **Step 1: Viết test** (stub `fetch`, `URL.createObjectURL`, `URL.revokeObjectURL`):
  tải xong thì `source(url)` là object URL; đang tải hoặc fetch lỗi/`!ok` thì là `url`; `preload(b)` khi `a`
  đang tải thì `a` xong muộn không được dùng; `preload(b)` sau khi `a` xong thì `a` bị revoke.
  Store: `url` khác → `positionOf` trả 0; rate `5` → 2.
- [ ] **Step 2:** `npx ng test --watch=false` → FAIL.
- [ ] **Step 3: Implement** theo interface trên.
- [ ] **Step 4:** `npx ng test --watch=false && npm run typecheck && npm run lint` → PASS.
- [ ] **Step 5:** Commit `feat: preload chapter audio and remember the listening place`.

### Task 5: novel-convert-web: trình phát

**Package:** `src/app/features/reader`, `src/app/core/i18n`

**Files:**
- Create: `features/reader/audio-player.component.{ts,html,css,spec.ts}`
- Modify: `features/reader/reader.page.{ts,html}`, `features/reader/reader.spec.ts`, `core/i18n/{vi,en}.ts`

**Interfaces:**
- Consumes: `AudioPreload`, `ListeningStore`, `ChapterCache.get`.
- Produces: `<nr-audio-player [slug] [number] [total] [url] (advance)="openChapter($event)">`
  (`url: string | null` là `audioUrl` của chương đang hiện; `advance: number` là số chương cần mở).

Cách làm mà test không tự quyết được:

- Thẻ `<nr-audio-player>` đặt **ngoài** khối `@if (load.status === 'ready')`, nhận dữ liệu của lần `ready`
  gần nhất, để không bị huỷ khi trang đang tải chương mới. `url` null thì không hiện điều khiển.
- Khi đang phát chương `n`, lấy `ChapterCache.get(slug, n + 1)` và `AudioPreload.preload(next.audioUrl)`.
- Trong handler `ended` (đồng bộ): đặt `audio.src = preload.source(nextUrl)`, gọi `play()`, rồi `advance.emit(n + 1)`.
  Khi input đổi sang đúng chương đó thì không đặt lại `src`.
- Người đọc tự đổi chương: nạp audio chương mới; chỉ phát tiếp nếu trước đó đang phát.
- Media Session: `play`, `pause`, `seekbackward`, `seekforward`, `previoustrack`, `nexttrack`.
- `sw.js` không được giữ lại file audio khác tên miền.

- [ ] **Step 1: Viết test** (spy `HTMLMediaElement.prototype.play/pause`, stub `repository.chapter` trả `audioUrl`):
  - không có `audioUrl` → không có nút phát; có → có, và không tự phát.
  - bấm phát → `play` được gọi, link chương sau được tải trước.
  - `ended` → `src` là bản đã tải của chương sau, `play` gọi lại, URL trang thành `chuong-2`, không đặt lại `src`.
  - `ended` khi chương sau không có audio hoặc là chương cuối → hiện `audio.noNext`, không chuyển trang.
  - `play()` reject → nút vẫn ở trạng thái phát được, không ném lỗi.
  - sự kiện `error` → hiện `audio.error`, chữ chương vẫn còn.
  - `-15s`/`+15s`, đổi tốc độ, mở lại chương thì về đúng giây đã nghe.
- [ ] **Step 2:** `npx ng test --watch=false` → FAIL.
- [ ] **Step 3: Implement.** Khoá i18n: `audio.play`, `audio.pause`, `audio.back15`, `audio.forward15`,
  `audio.prevChapter`, `audio.nextChapter`, `audio.speed`, `audio.position`, `audio.error`, `audio.noNext`.
  Phím mũi tên trên thanh tua không được đổi chương (`onKeydown` đã bỏ qua `input`; giữ thanh tua là `input`).
- [ ] **Step 4:** `npx ng test --watch=false && npm run typecheck && npm run lint && npm run build && npm run e2e -- --trace off` → PASS.
- [ ] **Step 5:** Chụp màn hình 375px và 1440px; kiểm tay trên Chrome: nghe hết chương với tab ẩn thì sang chương sau.
- [ ] **Step 6:** Commit `feat: listen to a chapter and go on to the next`.

---

## Đối chiếu checklist review (mục 14.3 của quy tắc Node)

Áp cho Task 1–3:

- [ ] Đúng tầng: `domain` thuần; không thêm repository cho module khác ngoài cách `publishing` đang làm.
- [ ] Input qua zod; mapping tường minh; không trả document Mongo.
- [ ] Endpoint đã sửa vẫn có test 401/403/2xx (`every internal route needs the reader service role`).
- [ ] Biến môi trường mới có trong `.env.example` và `config.env`; không URL thật làm mặc định trong code.
- [ ] `lint`, `typecheck`, `test`, `build` đạt; `arch:check` nếu repo có.

Chưa kiểm được trong container này: nghe khi khoá màn hình trên iPhone/Android. Người dùng thử sau deploy.
