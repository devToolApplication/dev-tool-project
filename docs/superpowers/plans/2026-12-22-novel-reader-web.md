# Novel Reader Web Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Giao diện web đọc truyện công khai (toàn bộ P0) chạy bằng dữ liệu mẫu, render từ server.

**Architecture:** App Angular SSR riêng tại `web/novel-convert-web` (submodule, repo `devToolApplication/novel-convert-web`). Trang đọc dữ liệu qua `StoryRepository` (bản mẫu trong bộ nhớ, sau này thay bằng HTTP). Dữ liệu cá nhân chỉ nằm ở trình duyệt, nên HTML server giống nhau cho mọi người và cache được.

**Tech Stack:** Node 22, Angular 21.2 + `@angular/ssr` (Express), signals, Vitest, Playwright, CSS thuần với token, `@fontsource/be-vietnam-pro`, `@fontsource/noto-serif`.

**Spec:** `docs/superpowers/specs/2026-12-22-novel-reader-web-design.md`. Mockup đã duyệt: https://claude.ai/artifact/Q6jfL6qUhvEqMUtWiPy8L1

## Global Constraints

- Nhánh: `claude/stoic-ritchie-bxr9mt`. File UTF-8 không BOM.
- Component standalone, `OnPush`, `input()`/`output()`, `inject()`. Tiền tố selector `nr-`. Page điều phối, component lá không inject store/Router.
- Không thư viện UI, không `primeng`, không `::ng-deep`. CSS mobile-first; không cuộn ngang ở 375px; vùng bấm ≥ 44px; tương phản AA.
- Mọi chữ giao diện qua key i18n, đủ `vi` và `en` (trang render `vi`).
- Truy cập `window`/`document`/`localStorage` chỉ trong service của `core/`, an toàn khi chạy trên server.
- Token: bg `#F7F5F1`, surface `#FFFFFF`, ink `#1C1B19`, muted `#5C574F`, line `#E2DDD3`, accent `#A8341F`; sepia `#F4ECD8`/`#3A2F1F`/`#DDD0B0`; tối `#161514`/`#D6D1C7`/`#34312D`. Đặt tên `--nr-*`.
- Tên web tạm "Trang Truyện", chỉ khai ở `SiteConfig`. Truyện mẫu là tên tự đặt, không chép truyện thật.
- Mỗi mapper/hàm thuần/store/component/route có `.spec.ts`.
- Mỗi task xong: `npm run test -- --watch=false`, `npm run lint`, `npm run typecheck`, `npm run build` đều pass, rồi commit và push.

## Review Focus

- `localStorage` bị chặn, đầy hoặc chứa JSON hỏng → trang vẫn đọc được, dữ liệu coi như rỗng. (Task 4)
- `chuong-0`, `chuong-abc`, chương vượt số cuối, slug lạ, `?trang=999` → HTTP 404 thật, không phải 200. (Task 3, 6, 7)
- Từ khoá tìm hoặc tên truyện chứa `</script>`/HTML → hiện đúng chữ, JSON-LD không bị thoát ra. (Task 3, 8)
- HTML từ server không chứa lịch sử/tủ truyện của ai; hydrate không báo lệch. (Task 5, 10)
- Người chọn nền tối tải lại trang không bị chớp nền sáng. (Task 7)

## File Structure

```
web/novel-convert-web/src/
  server.ts, server/{sitemap,redirects}.ts
  app/app.routes.ts, app.routes.server.ts
  app/core/{config,i18n,seo,storage,data}/
  app/shared/{layout,story-cover,story-row,cover-grid,rank-list,pager,section,state-view}/
  app/features/{home,story,reader,search,ranking,shelf,not-found}/
web/novel-convert-web/e2e/
```

---

### Task 1: Khung app, token, layout, i18n

**Files:** Create `web/novel-convert-web/` (`ng new novel-convert-web --ssr --style=css --routing`), `src/styles/tokens.css`, `app/core/config/site-config.ts`, `app/core/i18n/{i18n.service,t.pipe,vi,en}.ts`, `app/shared/layout/app-header.component.*`; spec cạnh mỗi file.

**Interfaces — Produces:**
- `interface SiteConfig { siteName: string; origin: string; reportEmail: string | null; gaId: string | null; gscToken: string | null }`, `SITE_CONFIG: InjectionToken<SiteConfig>`; server đọc env `SITE_NAME`, `SITE_ORIGIN` (mặc định `http://localhost:4000`), `REPORT_EMAIL`, `GA_ID`, `GSC_TOKEN` và chuyển sang client bằng `TransferState`.
- `I18nService.t(key: I18nKey, params?: Record<string, string | number>): string`; pipe `t`. `I18nKey = keyof typeof vi`.

- [ ] Scaffold; thêm script `typecheck` (`tsc --noEmit -p tsconfig.app.json && tsc --noEmit -p tsconfig.spec.json`), `lint` (`ng add @angular-eslint/schematics`), giữ `test` là Vitest.
- [ ] Viết test đỏ: `en has exactly the keys of vi` (`expect(Object.keys(en).sort()).toEqual(Object.keys(vi).sort())`); `t replaces {n}`; header có link `href="/"`, và hai link `aria-label` "Tìm truyện" → `/tim-kiem`, "Tủ truyện" → `/tu-truyen`.
- [ ] Chạy test thấy đỏ, implement, chạy lại xanh. `<html lang="vi">`.
- [ ] Commit `feat(novel-convert-web): scaffold SSR app`.

### Task 2: Model, dữ liệu mẫu, StoryRepository

**Files:** Create `app/core/data/{models,story-repository,mock-story-repository,mock-data,story-query}.ts` + spec.

**Interfaces — Produces:**
```ts
type StoryStatus = 'ONGOING' | 'COMPLETED';
type RankKind = 'luot-doc' | 'de-cu' | 'danh-gia';
type RankPeriod = 'ngay' | 'tuan' | 'thang';
interface Genre { slug: string; name: string }
interface Story { slug: string; title: string; author: string; genres: Genre[]; status: StoryStatus; summary: string; chapterCount: number; rating: number; ratingCount: number; views: Record<RankPeriod, number>; votes: Record<RankPeriod, number>; updatedAt: string; coverColor: string }
interface ChapterRef { number: number; title: string; publishedAt: string }
interface Chapter extends ChapterRef { paragraphs: string[] }
interface Page<T> { items: T[]; page: number; totalPages: number; total: number }
interface SearchQuery { q: string; genre: string | null; status: StoryStatus | null; minChapters: number | null; sort: 'moi-cap-nhat' | 'luot-doc' | 'danh-gia' | 'so-chuong'; page: number }
abstract class StoryRepository {
  hot(limit: number): Observable<Story[]>;
  latest(limit: number): Observable<Story[]>;
  completed(limit: number): Observable<Story[]>;
  genres(): Observable<Genre[]>;
  story(slug: string): Observable<Story | null>;
  chapters(slug: string, page: number): Observable<Page<ChapterRef> | null>; // 50/trang
  latestChapters(slug: string, limit: number): Observable<ChapterRef[]>;
  chapter(slug: string, n: number): Observable<Chapter | null>;
  similar(slug: string, limit: number): Observable<Story[]>;
  search(query: SearchQuery): Observable<Page<Story>>; // 24/trang
  ranking(kind: RankKind, period: RankPeriod, limit: number): Observable<Story[]>;
  allStories(): Observable<Story[]>;
}
```
`story-query.ts`: `normalizeVi(s: string): string` (bỏ dấu, thường, `đ`→`d`), `paginate<T>(items: T[], page: number, size: number): Page<T> | null` (ngoài khoảng → `null`; danh sách rỗng trang 1 → trang rỗng).

- [ ] Test đỏ: `normalizeVi('Đèn Biển')==='den bien'`; `search q='kiem khach'` ra "Kiếm Khách Phố Sương"; lọc `status`, `genre`, `minChapters` cùng lúc; `chapters(slug, 0)` và trang vượt → `null`; `chapter(slug, chapterCount+1)` → `null`.
- [ ] Implement. Mẫu: ≥ 30 truyện, 7 thể loại như mockup, một truyện 412 chương (nội dung chương sinh tất định từ số chương).
- [ ] Xanh, commit.

### Task 3: SEO và mã trạng thái

**Files:** Create `app/core/seo/{seo.service,json-ld}.ts`, `app/features/not-found/not-found.page.ts`; Modify `app.routes.ts`, `app.routes.server.ts` (mọi route `RenderMode.Server`).

**Interfaces — Produces:**
- `interface PageSeo { title: string; description: string; path: string; type?: 'website' | 'book' | 'article'; noindex?: boolean; breadcrumbs?: { name: string; path: string }[]; jsonLd?: object[] }`
- `SeoService.apply(seo: PageSeo): void` — title `"{title} | {siteName}"`, description, canonical `origin + path`, `og:title|description|url|type`, robots `noindex,follow` khi `noindex`; thay (không cộng dồn) thẻ cũ khi điều hướng.
- `SeoService.notFound(): void` — đặt `RESPONSE_INIT.status = 404` (nếu có) và `noindex`.
- `serializeJsonLd(data: object): string` thay mọi `<` bằng `\u003c`; `breadcrumbJsonLd(origin, crumbs)`, `bookJsonLd(origin, story)` (không xuất `aggregateRating` khi dữ liệu còn là mẫu).

- [ ] Test đỏ: gọi `apply` hai lần chỉ còn một canonical; `serializeJsonLd({name:'</script>'})` không chứa `</script>`; `notFound` đặt status 404.
- [ ] Implement, route `**` → `NotFoundPage`; xanh, commit.

### Task 4: Lưu trên máy (lịch sử, tủ truyện, tuỳ chỉnh đọc)

**Files:** Create `app/core/storage/{browser-storage,reading-history.store,shelf.store,reader-prefs.store}.ts` + spec.

**Interfaces — Produces:**
- `BrowserStorage.read<T>(key: string, isValid: (v: unknown) => v is T, fallback: T): T`; `write(key: string, value: unknown): void` (không bao giờ ném lỗi).
- `ReadingHistoryStore { entries: Signal<HistoryEntry[]>; latest: Signal<HistoryEntry | null>; record(e: Omit<HistoryEntry,'readAt'>): void; positionOf(slug: string, chapter: number): number }` với `HistoryEntry { slug; title; chapter; chapterCount; position: number /*0..1*/; readAt: string }`; một mục mỗi truyện, tối đa 50, mới nhất đứng đầu; key `nr.history.v1`.
- `ShelfStore { slugs: Signal<string[]>; has(slug): boolean; toggle(slug): void }`; key `nr.shelf.v1`.
- `ReaderPrefsStore { prefs: Signal<ReaderPrefs>; patch(p: Partial<ReaderPrefs>): void }`, `ReaderPrefs { theme: 'light'|'sepia'|'dark'; size: number; font: 'serif'|'sans'; lineHeight: 1.6|1.8|2.0 }`; mặc định `sepia, 18, serif, 1.8`; `size` kẹp 15..26; key `nr.reader-prefs.v1`.

- [ ] Test đỏ: JSON hỏng → fallback; `setItem` ném lỗi → `write` không ném; server platform → rỗng; ghi 51 truyện còn 50; đọc lại cùng truyện không nhân đôi; `patch({size:99})` → 26.
- [ ] Implement, xanh, commit.

### Task 5: Component chung và trang chủ

**Files:** Create `app/shared/{story-cover,story-row,cover-grid,rank-list,pager,section,state-view}/`, `app/features/home/{home.page,continue-reading.component}.*`.

**Interfaces — Produces:**
- `nr-story-cover [story] [size]="'sm'|'md'|'lg'"` (khung tỉ lệ cố định để không nhảy layout); `nr-story-row [story]`; `nr-cover-grid [stories]`; `nr-rank-list [stories]`; `nr-section [titleKey] [moreLink]`; `nr-state-view [state]="'loading'|'empty'|'error'"`.
- `nr-pager [page] [totalPages] [basePath] [queryParams]` — link `<a href>` thật, tham số `trang`, trang 1 không có `?trang=1`, rút gọn `1 2 3 … n`.

- [ ] Test đỏ: trang chủ có đúng một `h1` (ẩn trực quan) và các vùng theo mockup; `continue-reading` không hiện khi lịch sử rỗng, hiện "Chương 120 / 412" và link `/truyen/{slug}/chuong-120` khi có; khối này chỉ vẽ sau khi chạy ở trình duyệt (`afterNextRender`), render server không có; pager như mô tả; lỗi repository → `nr-state-view` lỗi.
- [ ] Implement theo mockup; từ 1024px thêm cột phải (xếp hạng, thể loại). `SeoService.apply` cho `/`.
- [ ] Xanh, commit.

### Task 6: Trang truyện

**Files:** Create `app/features/story/{story.page,story-header,chapter-list}.*`; route `truyen/:slug`.

**Interfaces — Consumes:** `repository.story/chapters/latestChapters/similar`, `SeoService`, `ShelfStore`, `ReadingHistoryStore`, shared.

- [ ] Test đỏ: slug lạ → `notFound()`; `?trang=999` và `?trang=abc` → `notFound()`; nút chính "Đọc từ đầu" khi chưa đọc, "Đọc tiếp ch.N" khi có lịch sử; nút tủ truyện đổi `aria-pressed`; canonical trang 2 là `/truyen/{slug}?trang=2`; JSON-LD có `Book` và `BreadcrumbList`; tóm tắt đầy đủ nằm trong HTML dù đang thu gọn.
- [ ] Implement theo mockup; `description` cắt 160 ký tự theo ranh giới từ. Xanh, commit.

### Task 7: Trang đọc

**Files:** Create `app/features/reader/{reader.page,reader-toolbar,reader-settings,chapter-drawer,reader-nav}.*`, `chapter-segment.ts`, `app/core/storage/scroll-position.service.ts`; Modify `index.html`, `app.routes.ts`.

**Interfaces — Produces:** `parseChapterSegment(segment: string): number | null` (chỉ nhận `^chuong-[1-9]\d*$`). Route `truyen/:slug/:segment`.

- [ ] Test đỏ: `parseChapterSegment` với `chuong-1`, `chuong-0`, `chuong-abc`, `chuong-01`; chương không tồn tại → `notFound()`; chương đầu/cuối ẩn "Trước"/"Sau"; "Trước"/"Sau" là `<a href>` và `link rel=prev/next`; phím ←/→ chuyển chương nhưng không khi đang focus ô nhập hoặc bảng cài đặt; vuốt ngang ≥ 60px và lớn hơn 2 lần độ lệch dọc mới chuyển; vào chương thì `record`, cuộn thì cập nhật `position`, mở lại cuộn đến đúng chỗ; bảng `Aa` đổi cỡ, font, giãn dòng, nền; ngăn mục lục giữ focus và đóng bằng `Esc`; "Báo lỗi chương" là `mailto:{reportEmail}` kèm URL chương, ẩn khi `reportEmail` là `null`.
- [ ] Implement. Trong `<head>` thêm script nội tuyến đọc `nr.reader-prefs.v1` (bọc `try`) và đặt `data-reader-theme` lên `<html>` trước khi vẽ. Thanh trên ẩn khi cuộn xuống, hiện khi cuộn lên; tôn trọng `prefers-reduced-motion`.
- [ ] Xanh, commit.

### Task 8: Tìm kiếm, thể loại, xếp hạng, tủ truyện

**Files:** Create `app/features/search/{search.page,search-filters,search-suggest}.*`, `search-params.ts`, `app/features/ranking/ranking.page.*`, `app/features/shelf/shelf.page.*`.

**Interfaces — Produces:** `parseSearchQuery(params: ParamMap): SearchQuery`, `toSearchParams(q: SearchQuery): Params`; query `q, the-loai, trang-thai=dang-ra|hoan-thanh, so-chuong=100|500|1000, sap-xep, trang`; giá trị lạ về mặc định. Route: `tim-kiem`, `the-loai/:slug`, `xep-hang/:kind` (`?ky=ngay|tuan|thang`), `tu-truyen`.

- [ ] Test đỏ: parse/serialize khứ hồi; form lọc là `<form method="get" action="/tim-kiem">` chạy được khi chưa có JS; gợi ý sau 250ms, từ 2 ký tự, tối đa 8, dùng được bằng phím mũi tên; `q=<img onerror=…>` hiện thành chữ; `/tim-kiem` và `/tu-truyen` có `noindex`; `/the-loai/:slug` index được, lạ → 404; `xep-hang/abc` → 404; tủ truyện có hai tab Đã lưu / Lịch sử, đủ trạng thái rỗng.
- [ ] Implement, xanh, commit.

### Task 9: Sitemap, robots, chuyển hướng, cache, đo lường

**Files:** Create `src/server/{sitemap,redirects}.ts` + spec, `app/core/seo/analytics.service.ts`; Modify `src/server.ts`.

**Interfaces — Produces:** `buildSitemapIndex(origin, files: string[]): string`, `buildUrlSet(entries: { loc: string; lastmod?: string }[]): string` (escape XML, tối đa 50.000 URL mỗi file), `canonicalPath(originalUrl: string): string | null` (bỏ `/` cuối, hạ chữ thường phần path, bỏ `trang=1`; giữ query; `null` nếu đã chuẩn).

- [ ] Test đỏ: các ca của `canonicalPath`; `//evil.com/` không tạo chuyển hướng ra ngoài; sitemap chia file khi > 50.000; `&` được escape.
- [ ] Implement: 301 theo `canonicalPath`; `/robots.txt` (không chặn `/tim-kiem`, để Google đọc được `noindex`; có dòng `Sitemap:`); `/sitemap.xml`, `/sitemap-stories.xml`, `/sitemap-chapters-{n}.xml`; HTML 200 `Cache-Control: public, max-age=0, s-maxage=300, stale-while-revalidate=600`, 404 `no-store`, asset băm tên `immutable`. Thẻ GSC khi có `gscToken`; GA4 chỉ nạp ở trình duyệt khi có `gaId`, gửi `page_view` mỗi lần điều hướng.
- [ ] Xanh, commit.

### Task 10: E2E, kiểm SEO/hiệu năng, README

**Files:** Create `e2e/{seo,reading,layout}.spec.ts`, `playwright.config.ts`, `README.md`.

- [ ] E2E chạy trên bản build SSR, ở 375px và 1440px: request thô (không JS) của trang truyện và chương chứa tiêu đề, nội dung, canonical; chương lạ trả 404; HTML không chứa chữ "Đọc tiếp"; luồng đọc → về trang chủ thấy "Đọc tiếp"; lưu tủ truyện còn sau tải lại; chọn nền tối, tải lại, `data-reader-theme="dark"` ngay từ đầu; không lỗi console/hydration; không cuộn ngang ở mọi route, kể cả truyện tên 120 ký tự.
- [ ] Chạy Lighthouse (mobile) cho `/`, trang truyện, trang chương với Chromium ở `/opt/pw-browsers/chromium`: SEO ≥ 95, Accessibility ≥ 95, Performance ≥ 90, CLS < 0.1, LCP < 2.5s. Ghi số thật vào README; không đạt thì sửa hoặc báo rõ.
- [ ] README: cách chạy, biến env, chỗ thay `StoryRepository` bằng API thật.
- [ ] Đối chiếu checklist mục 16 `docs/standards/rules/fe-code-structure-rules.md` (bỏ dòng riêng của `app-*`), tắt dev server, commit, push.

## Ngoài phạm vi

API thật, đăng nhập, bình luận, PWA, quảng cáo, Docker/K8s.
