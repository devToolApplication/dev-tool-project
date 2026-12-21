# Novel Source Crawl (piaotia.com) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `novel-translate-service` tự động tìm/duyệt truyện trên piaotia.com, cho operator "theo dõi" một truyện qua `dev-tool-web`, rồi tự động tải chương mới theo cron và tạo `chapter` raw — không tự trigger dịch.

**Architecture:** Hai module BE mới trong `novel-translate-service`: `modules/source-piaotia` (scraper piaotia HTTP+GBK, client MyMemory, orchestration search/browse, logic cron) và một router mới gắn vào `modules/novel` cho endpoint theo dõi/ngừng theo dõi nguồn. `Novel` có thêm field `source?` optional; không có collection mới. FE thêm 1 trang `source-search` trong `features/novel-translate/` dùng `app-list-page` + `app-filter-panel` (pattern đã dùng ở `trade-bot/pages/instruments`) với nút "Theo dõi" gọi endpoint gắn nguồn.

**Tech Stack:** Node 24 / TypeScript / Express 5 / MongoDB driver (BE, `node:test` + `supertest` + `mongodb-memory-server`); Angular standalone-off module (`SharedModule`, `app-*` components), RxJS signals store pattern, Vitest + `HttpTestingController` (FE). Thêm 1 dependency BE mới: `iconv-lite` (Node không có encoder GBK dựng sẵn — `TextDecoder('gbk')` giải mã được nhưng không có hướng ngược lại để mã hoá từ khoá tìm kiếm thành GBK).

**Spec:** `/home/user/dev-tool-project/docs/superpowers/specs/2026-12-21-novel-source-crawl-design.md`

## Global Constraints

- `novel-translate-service` là Node/TS/Express/Mongo — module mới theo cấu trúc `modules/<domain>/{domain,infrastructure,api}`.
- `dev-tool-web` chỉ dùng shared UI `app-*`; không import `primeng/*` trực tiếp.
- Nguồn piaotia.com encoding **GBK** — mọi HTML tải từ piaotia phải convert sang UTF-8 trước khi parse; mọi `searchkey` gửi lên piaotia phải mã hoá GBK trước khi urlencode (xác nhận qua spike: gửi `searchkey` mã hoá UTF-8 làm piaotia trả 0 kết quả mà không báo lỗi).
- Dịch tên truyện dùng MyMemory Translation API (`https://api.mymemory.translated.net/get`, free, không cần key); quota ~5000 từ/ngày không đăng ký; chỉ dùng cho tên truyện khi hiển thị danh sách, không dùng cho nội dung chương.
- Không tự động dịch khi phát hiện chương mới — cron chỉ tạo `chapter` raw qua `splitIntoSegments` sẵn có.
- Không crawl fanqienovel.com hay 69shuba.com (ngoài phạm vi — xem spec §3).
- Phân quyền dùng lại đúng permission có sẵn: `NOVEL_TRANSLATE_READ` cho tìm/duyệt, `NOVEL_TRANSLATE_EXECUTE` cho gắn/ngừng theo dõi nguồn — không thêm permission mới.

## Review Focus

- **Lỗi khi crawl 1 novel (mất mạng, piaotia đổi cấu trúc, 404) không được làm dừng cron cho các novel còn lại, và phải ghi lại ở `source.lastCheckError`** — spec §4/§12 nói rõ "không giả lập dữ liệu khi lỗi" và "không làm crash cron, tiếp tục novel kế tiếp"; chưa task nào tự test riêng case 1-trong-nhiều-novel lỗi. → Task 8.
- **Hết quota hoặc lỗi MyMemory khi dịch tên truyện trong search/browse chỉ làm `translatedTitle` fallback về `originalTitle` cho đúng bản ghi đó, không làm hỏng cả response** — spec §10 ghi rõ là "Builder's call" nhưng không có test nào pin lại hành vi fallback per-record (khác với fail toàn bộ request). → Task 6.
- **Mã hoá GBK sai chiều cho `searchkey` khi tìm kiếm trả về 0 kết quả một cách im lặng (không lỗi HTTP)** — đây là bug nguy hiểm nhất (sai câm, không crash) đã xác nhận qua spike thực tế trong lúc viết plan; nếu encode nhầm UTF-8 thay vì GBK, tính năng tìm kiếm luôn "không tìm thấy" mà không ai biết tại sao. → Task 4.
- **Giải mã GBK sai khiến tên truyện/nội dung chương ra ký tự lỗi (mojibake)** thay vì tiếng Trung đọc được — ảnh hưởng trực tiếp tới việc đối chiếu `originalTitle` khi crawl và tới nội dung chapter tạo ra. → Task 4 (client decode) và Task 3 (parse trên text đã decode đúng).
- **Gắn nguồn cho 1 novel đã có sẵn chapter nhập tay (không phải novel mới) phải không làm cron tạo trùng các chapter đó** — spec §10 "Builder's call" chốt khởi tạo `lastSyncedChapterPosition` bằng số chapter hiện có, nhưng field `novel.chapterCount` trong code hiện tại luôn bằng 0 (không bao giờ được cập nhật ở `POST .../chapters`) nên không thể dùng trực tiếp field đó — phải đếm số chapter thật từ `chapterRepo.listByNovel`. Chưa có test nào cho trường hợp "gắn nguồn cho novel đã có chapter". → Task 2.

---

## Task 1: `Novel.source` field + repository methods

**Files:**
- Modify: `novel-translate-service/src/modules/novel/domain/novel.ts`
- Modify: `novel-translate-service/src/modules/novel/infrastructure/novelRepository.ts`
- Test: `novel-translate-service/src/modules/novel/infrastructure/novelRepository.test.ts`

**Interfaces:**
- Produces:
  - `export type NovelSourceProvider = "piaotia";`
  - `export type NovelSource = { provider: NovelSourceProvider; bookPath: string; originalTitle: string; lastSyncedChapterPosition?: number; lastCheckedAt?: Date; lastCheckError?: string };`
  - `Novel` gets `source?: NovelSource`.
  - `NovelRepository.setSource(id: string, source: NovelSource): Promise<Novel | null>`
  - `NovelRepository.removeSource(id: string): Promise<Novel | null>`
  - `NovelRepository.updateSourceSyncState(id: string, patch: { lastSyncedChapterPosition?: number; lastCheckedAt?: Date; lastCheckError?: string | null }): Promise<Novel | null>` — `lastCheckError: null` xoá field lỗi cũ khi lần check hiện tại thành công.
  - `NovelRepository.listTracked(): Promise<Novel[]>` — trả các novel có `source` set (dùng cho cron).

- [ ] **Step 1: Viết test thất bại cho `setSource`/`removeSource`/`updateSourceSyncState`/`listTracked`**

```ts
test("setSource attaches a source and removeSource clears it", async () => {
  const novel = await repo.create({ title: "T", sourceLanguage: "zh-CN", targetLanguage: "vi", genre: "", translationProfile: "", profileVersion: "", chapterCount: 0, rights: { status: "UNKNOWN" } });
  const withSource = await repo.setSource(novel.id, { provider: "piaotia", bookPath: "10/10527", originalTitle: "万古第一神", lastSyncedChapterPosition: 0 });
  assert.equal(withSource?.source?.bookPath, "10/10527");
  const cleared = await repo.removeSource(novel.id);
  assert.equal(cleared?.source, undefined);
});

test("updateSourceSyncState updates nested fields and listTracked only returns novels with a source", async () => {
  const tracked = await repo.create({ ...base, chapterCount: 0 });
  await repo.setSource(tracked.id, { provider: "piaotia", bookPath: "1/1", originalTitle: "X", lastSyncedChapterPosition: 0 });
  const untracked = await repo.create({ ...base, chapterCount: 0 });
  await repo.updateSourceSyncState(tracked.id, { lastSyncedChapterPosition: 3, lastCheckedAt: new Date("2026-12-21T00:00:00Z") });
  const list = await repo.listTracked();
  assert.deepEqual(list.map((n) => n.id), [tracked.id]);
  assert.equal(list[0].source?.lastSyncedChapterPosition, 3);
});
```

- [ ] **Step 2: Chạy test, xác nhận fail** — Run: `npm test -- --test-name-pattern "setSource|updateSourceSyncState"` (hoặc tương đương script hiện có). Expected: FAIL, `repo.setSource is not a function`.

- [ ] **Step 3: Thêm `NovelSource`/`NovelSourceProvider` vào `novel.ts`, thêm `source?: NovelSource` vào `Novel`.**

- [ ] **Step 4: Cài đặt 4 method trong `NovelRepository`.**

`setSource`/`removeSource`/`updateSourceSyncState` dùng `collection.findOneAndUpdate({id}, {$set:{source: ...}} | {$unset:{source: ""}} | {$set:{"source.lastSyncedChapterPosition":...,...}}, {returnDocument:"after", projection:{_id:0}})`; `updateSourceSyncState` chỉ `$set` các field có mặt trong `patch` (bỏ qua field `undefined`), và nếu `patch.lastCheckError === null` thì `$unset: {"source.lastCheckError": ""}` thay vì `$set`. `listTracked` dùng `collection.find({source: {$exists: true}}, {projection:{_id:0}}).toArray()`.

- [ ] **Step 5: Chạy lại test, xác nhận pass.** Run: `npm test`. Expected: PASS.

- [ ] **Step 6: Commit.**

```bash
git add src/modules/novel/domain/novel.ts src/modules/novel/infrastructure/novelRepository.ts src/modules/novel/infrastructure/novelRepository.test.ts
git commit -m "add Novel.source field and repository methods for tracking a piaotia source"
```

---

## Task 2: Attach / detach source endpoints

**Files:**
- Create: `novel-translate-service/src/modules/novel/api/novelSourceRoutes.ts`
- Modify: `novel-translate-service/src/app.ts` (mount router)
- Test: `novel-translate-service/src/modules/novel/api/novelSourceRoutes.test.ts`

**Interfaces:**
- Consumes: `NovelRepository.setSource/removeSource` (Task 1), `ChapterRepository.listByNovel(novelId): Promise<Chapter[]>` (đã có, `chapterRepository.ts`).
- Produces: `export function createNovelSourceRouter(novelRepo: NovelRepository, chapterRepo: ChapterRepository): Router` mounted tại `app.use("/v1/novels/:novelId/source", createNovelSourceRouter(novelRepo, chapterRepo))` (pattern `mergeParams: true` giống `chapterRoutes.ts`).
  - `POST /` body `{ bookPath: string; originalTitle: string }`, quyền `NOVEL_TRANSLATE_EXECUTE`. 400 nếu thiếu `bookPath`/`originalTitle`. 404 nếu novel không tồn tại. Khởi tạo `lastSyncedChapterPosition` = `(await chapterRepo.listByNovel(novelId)).length` (KHÔNG dùng `novel.chapterCount` — field này hiện không được cập nhật ở nơi khác nên luôn bằng 0, xem Review Focus). 200 trả novel đã cập nhật.
  - `DELETE /` quyền `NOVEL_TRANSLATE_EXECUTE`. 404 nếu novel không tồn tại. 200 trả novel đã bỏ `source`.

- [ ] **Step 1: Viết test thất bại**

```ts
test("POST .../source attaches a source and seeds lastSyncedChapterPosition from existing chapters", async () => {
  const novelRes = await request(app).post("/v1/novels").set("Authorization", `Bearer ${ADMIN_TOKEN}`).send({ title: "T", sourceLanguage: "zh-CN", targetLanguage: "vi" });
  const novelId = novelRes.body.id;
  await request(app).post(`/v1/novels/${novelId}/chapters`).set("Authorization", `Bearer ${ADMIN_TOKEN}`).send({ chapterId: "000001", title: "C1", rawText: "X." });
  const res = await request(app)
    .post(`/v1/novels/${novelId}/source`)
    .set("Authorization", `Bearer ${OPERATOR_TOKEN}`)
    .send({ bookPath: "10/10527", originalTitle: "万古第一神" });
  assert.equal(res.status, 200);
  assert.equal(res.body.source.lastSyncedChapterPosition, 1);
});

test("DELETE .../source clears tracking", async () => {
  // attach then delete, assert res.body.source === undefined, status 200
});

test("POST/DELETE .../source for unknown novelId returns 404", async () => { /* ... */ });

test("VIEWER_TOKEN gets 403 on POST .../source", async () => { /* ... */ });
```

- [ ] **Step 2: Chạy test, xác nhận fail.** Expected: 404 (route chưa mount) hoặc lỗi import.

- [ ] **Step 3: Cài đặt `novelSourceRoutes.ts` theo Interfaces ở trên**, dùng `requirePermission(NOVEL_TRANSLATE_EXECUTE)`.

- [ ] **Step 4: Mount router trong `app.ts`**, ngay sau dòng mount `createChapterRouter`:

```ts
app.use("/v1/novels/:novelId/source", createNovelSourceRouter(novelRepo, chapterRepo));
```

- [ ] **Step 5: Chạy lại test, xác nhận pass.**

- [ ] **Step 6: Commit.**

```bash
git add src/modules/novel/api/novelSourceRoutes.ts src/modules/novel/api/novelSourceRoutes.test.ts src/app.ts
git commit -m "add attach/detach piaotia source endpoints for a novel"
```

---

## Task 3: piaotia HTML parsing (pure functions)

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/domain/piaotiaGenres.ts`
- Create: `novel-translate-service/src/modules/source-piaotia/domain/piaotiaHtml.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/domain/piaotiaHtml.test.ts`

**Interfaces:**
- Produces (`piaotiaGenres.ts`):
  - `export type PiaotiaGenre = 1|2|3|4|5|6|7|8|9;`
  - `export const PIAOTIA_GENRES: { id: PiaotiaGenre; zh: string; vi: string }[]` — 9 dòng cố định, đúng thứ tự spec §7: `{1,"玄幻魔法","Huyền huyễn"} {2,"武侠修真","Võ hiệp tu chân"} {3,"都市言情","Đô thị tình cảm"} {4,"历史军事","Lịch sử quân sự"} {5,"网游竞技","Game online"} {6,"科幻小说","Khoa huyễn"} {7,"恐怖灵异","Kinh dị linh dị"} {8,"同人漫画","Đồng nhân"} {9,"其他类型","Khác"}`.
  - `export function mapPiaotiaStatus(raw: string): "ongoing" | "completed"` — `raw` chứa `"已完成"` → `"completed"`; chứa `"连载"` (có hoặc không có hậu tố `中`) → `"ongoing"`; giá trị khác → `"ongoing"` (mặc định an toàn, builder's call).
- Produces (`piaotiaHtml.ts`), tất cả nhận HTML đã là UTF-8 (không tự decode — decode là việc của Task 4):
  - `export type PiaotiaBookRow = { originalTitle: string; author: string; bookPath: string; latestChapterTitle: string; wordCount: string; updatedAt: string; status: "ongoing" | "completed" };`
  - `export function parseBookRows(html: string): PiaotiaBookRow[]` — mỗi `<tr>...</tr>` có `<td class="odd"><a href=".../bookinfo/{a}/{bookId}.html">{title}</a></td>` làm neo; trích `bookPath` từ regex `/\/html\/(\d+\/\d+)\//` trên href của `<td class="even">` (chấp nhận cả href tuyệt đối `https://www.piaotia.com/html/..` lẫn tương đối `/html/..`); bỏ qua các `<tr>` không khớp mẫu (hàng tiêu đề `<th>`).
  - `export type PiaotiaTocEntry = { position: number; chapterFileId: string; title: string };`
  - `export function parseToc(html: string): PiaotiaTocEntry[]` — mỗi `<li><a href="{chapterFileId}.html">{title}</a></li>`, `position` là thứ tự xuất hiện bắt đầu từ 1 (đúng thứ tự DOM, KHÔNG sắp xếp lại).
  - `export function parseChapterContent(html: string): string` — raw text của 1 chương.

- [ ] **Step 1: Viết test thất bại với fixture HTML trích nguyên văn từ cấu trúc thật đã xác nhận qua spike**

```ts
const BOOK_ROW_FIXTURE = `
<table class="grid"><tr align="center"><th>文章名称</th></tr>
<tr>
  <td class="odd"><a href="https://www.piaotia.com/bookinfo/10/10527.html">万古第一神</a></td>
  <td class="even"><a href="https://www.piaotia.com/html/10/10527/13159495.html" target="_blank"> 第7937章 动了胎气</a></td>
  <td class="odd">风青阳</td>
  <td class="even">46570K</td>
  <td class="odd" align="center">26-12-21</td>
  <td class="even" align="center">连载中</td>
</tr>
</table>`;

test("parseBookRows extracts rows and bookPath from the html link, skipping the header row", () => {
  const rows = parseBookRows(BOOK_ROW_FIXTURE);
  assert.equal(rows.length, 1);
  assert.deepEqual(rows[0], {
    originalTitle: "万古第一神", author: "风青阳", bookPath: "10/10527",
    latestChapterTitle: "第7937章 动了胎气", wordCount: "46570K", updatedAt: "26-12-21", status: "ongoing",
  });
});

test("parseBookRows accepts root-relative hrefs", () => {
  const html = BOOK_ROW_FIXTURE.replace(/https:\/\/www\.piaotia\.com/g, "");
  assert.equal(parseBookRows(html)[0].bookPath, "10/10527");
});

const TOC_FIXTURE = `<h1>九星霸体诀最新章节</h1><ul>
<li><a href="4678763.html">感谢大家的关心（是朋友就进来看一眼）</a></li>
<li><a href="6100130.html">第一章 田园惊变</a></li>
</ul>`;

test("parseToc returns entries in document order with 1-based position", () => {
  const entries = parseToc(TOC_FIXTURE);
  assert.deepEqual(entries, [
    { position: 1, chapterFileId: "4678763.html", title: "感谢大家的关心（是朋友就进来看一眼）" },
    { position: 2, chapterFileId: "6100130.html", title: "第一章 田园惊变" },
  ]);
});

const CHAPTER_FIXTURE = `
<H1><a href="x">九星霸体诀</a> 作品相关</H1>
<div class="toplink"><a href="index.html">上一章</a></div>
<table border='0'><tr><td>AD</td></tr></table>
<br>
&nbsp;&nbsp;&nbsp;&nbsp;第一段内容。<br />
<br />
&nbsp;&nbsp;&nbsp;&nbsp;第二段内容。<br />
<div class="bottomlink">下一章</div>`;

test("parseChapterContent strips ads/markup and keeps paragraph text between toplink and bottomlink", () => {
  const text = parseChapterContent(CHAPTER_FIXTURE);
  assert.equal(text, "第一段内容。\n\n第二段内容。");
});

test("mapPiaotiaStatus maps 连载/连载中 to ongoing and 已完成 to completed", () => {
  assert.equal(mapPiaotiaStatus("连载中"), "ongoing");
  assert.equal(mapPiaotiaStatus("连载"), "ongoing");
  assert.equal(mapPiaotiaStatus("已完成"), "completed");
});
```

- [ ] **Step 2: Chạy test, xác nhận fail** (module chưa tồn tại).

- [ ] **Step 3: Cài đặt `piaotiaGenres.ts` và `piaotiaHtml.ts`.**

Gợi ý thuật toán `parseChapterContent`: cắt chuỗi con giữa hết thẻ `<div class="toplink">...</div>` đầu tiên và `<div class="bottomlink"` tiếp theo; trong đoạn đó, xoá mọi `<script...>...</script>` và `<table...>...</table>`, thay `<br\s*\/?>` bằng `\n`, thay `&nbsp;` bằng chuỗi rỗng, xoá thẻ HTML còn lại, rồi với mỗi dòng: `trim()`; nối các dòng không rỗng bằng `\n\n`; cuối cùng `trim()` toàn bộ kết quả.

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Commit.**

```bash
git add src/modules/source-piaotia/domain/piaotiaGenres.ts src/modules/source-piaotia/domain/piaotiaHtml.ts src/modules/source-piaotia/domain/piaotiaHtml.test.ts
git commit -m "add pure piaotia HTML parsing functions"
```

---

## Task 4: piaotia HTTP client (GBK transcoding)

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/infrastructure/piaotiaClient.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/infrastructure/piaotiaClient.test.ts`
- Modify: `novel-translate-service/package.json` (thêm dependency `iconv-lite`)

**Interfaces:**
- Consumes: `parseBookRows`, `parseToc`, `parseChapterContent`, `PiaotiaGenre`, `mapPiaotiaStatus` (Task 3).
- Produces:
  - `export type PiaotiaFetchFn = (input: string, init?: { method?: string; headers?: Record<string,string>; body?: string }) => Promise<{ status: number; arrayBuffer(): Promise<ArrayBuffer> }>;` (chữ ký con của `fetch` toàn cục, để test inject bản giả — cùng pattern DI với `agentSdkClient.ts`).
  - `export type PiaotiaClientConfig = { baseUrl?: string; fetchFn?: PiaotiaFetchFn };` (`baseUrl` mặc định `"https://www.piaotia.com"`, `fetchFn` mặc định `fetch` toàn cục).
  - `export type PiaotiaBrowseQuery = { genre?: PiaotiaGenre; status?: "ongoing" | "completed"; sort?: "lastUpdate" | "authorUpdate" | "masterUpdate" | "wordCount"; page: number };`
  - `export function createPiaotiaClient(config?: PiaotiaClientConfig): { searchByTitle(keyword: string, page?: number): Promise<PiaotiaBookRow[]>; searchByAuthor(keyword: string, page?: number): Promise<PiaotiaBookRow[]>; browse(query: PiaotiaBrowseQuery): Promise<PiaotiaBookRow[]>; fetchToc(bookPath: string): Promise<PiaotiaTocEntry[]>; fetchChapter(bookPath: string, chapterFileId: string): Promise<string>; }`

  URL building (dùng đúng các mẫu đã xác nhận qua spike thực tế):
  - search: `POST {baseUrl}/modules/article/search.php`, header `content-type: application/x-www-form-urlencoded`, body `searchtype={articlename|author}&searchkey={keyword mã hoá GBK rồi percent-encode từng byte}`.
  - browse, `status !== "completed"`: `GET {baseUrl}/{segment}/0/{page}.html` với `segment` chọn theo thứ tự ưu tiên: có `genre` → `booksort{genre}`; không có `genre` nhưng có `sort` → `{lastUpdate:"booktoplastupdate", authorUpdate:"booktopauthorupdate", masterUpdate:"booktopmasterupdate", wordCount:"booktopsize"}[sort]`; không có cả hai → `"booksort"`.
  - browse, `status === "completed"`: `GET {baseUrl}/modules/article/index.php?fullflag=1&page={page}` (bỏ qua `genre`/`sort` — piaotia không hỗ trợ lọc truyện hoàn thành theo thể loại/sắp xếp; ghi chú 1 dòng trong code nói rõ lý do, không phải để hỏi lại operator).
  - TOC: `GET {baseUrl}/html/{bookPath}/`.
  - chapter: `GET {baseUrl}/html/{bookPath}/{chapterFileId}`.

  Mọi response GET/POST decode bằng `iconv.decode(Buffer.from(await res.arrayBuffer()), "gbk")` trước khi đưa vào các hàm parse của Task 3. `searchkey` mã hoá bằng `iconv.encode(keyword, "gbk")`, rồi mỗi byte thành `%XX` viết hoa trước khi nối vào body (không dùng `encodeURIComponent` trên chuỗi UTF-8 gốc — đó chính là bug đã xác nhận qua spike).

- [ ] **Step 1: Viết test thất bại dùng `fetchFn` giả (không gọi mạng thật), xác nhận cả 2 chiều GBK**

```ts
import iconv from "iconv-lite";

function fakeFetch(gbkHtml: string, capture?: { body?: string }): PiaotiaFetchFn {
  return async (_url, init) => {
    if (init?.body) capture!.body = init.body;
    return { status: 200, arrayBuffer: async () => iconv.encode(gbkHtml, "gbk").buffer };
  };
}

test("fetchToc decodes GBK bytes before parsing", async () => {
  const client = createPiaotiaClient({ fetchFn: fakeFetch(`<li><a href="1.html">第一章 引言（“你好”）</a></li>`) });
  const toc = await client.fetchToc("10/10527");
  assert.equal(toc[0].title, "第一章 引言（“你好”）");
});

test("searchByTitle GBK-encodes the keyword into the POST body, not UTF-8", async () => {
  const capture: { body?: string } = {};
  const client = createPiaotiaClient({ fetchFn: fakeFetch(`<table class="grid"></table>`, capture) });
  await client.searchByTitle("万古");
  const expectedGbkHex = Array.from(iconv.encode("万古", "gbk")).map((b) => "%" + b.toString(16).padStart(2, "0").toUpperCase()).join("");
  assert.ok(capture.body!.includes(`searchkey=${expectedGbkHex}`));
  assert.ok(!capture.body!.includes(encodeURIComponent("万古")));
});

test("browse with status=completed ignores genre/sort and hits the fullflag listing", async () => {
  let calledUrl = "";
  const client = createPiaotiaClient({ fetchFn: (async (url: string) => { calledUrl = url; return { status: 200, arrayBuffer: async () => iconv.encode(`<table class="grid"></table>`, "gbk").buffer }; }) as PiaotiaFetchFn });
  await client.browse({ status: "completed", genre: 1, page: 1 });
  assert.ok(calledUrl.includes("/modules/article/index.php?fullflag=1&page=1"));
});

test("browse with a genre builds the booksort{N} url", async () => {
  // analogous: assert url === `${baseUrl}/booksort3/0/2.html` for { genre: 3, page: 2 }
});
```

- [ ] **Step 2: Chạy test, xác nhận fail.**

- [ ] **Step 3: `npm install iconv-lite` rồi cài đặt `piaotiaClient.ts` theo Interfaces ở trên.**

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Commit.**

```bash
git add package.json package-lock.json src/modules/source-piaotia/infrastructure/piaotiaClient.ts src/modules/source-piaotia/infrastructure/piaotiaClient.test.ts
git commit -m "add piaotia HTTP client with GBK request/response transcoding"
```

---

## Task 5: MyMemory translation client (with cache)

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/infrastructure/myMemoryClient.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/infrastructure/myMemoryClient.test.ts`

**Interfaces:**
- Produces:
  - `export type MyMemoryFetchFn = (url: string) => Promise<{ status: number; json(): Promise<unknown> }>;`
  - `export function createMyMemoryClient(config?: { fetchFn?: MyMemoryFetchFn }): { translate(text: string, langpair?: string): Promise<string> }` — `langpair` mặc định `"zh|vi"`.
  - Request: `GET https://api.mymemory.translated.net/get?q={encodeURIComponent(text)}&langpair={langpair}`.
  - Thành công khi response JSON có `responseStatus === 200` và `quotaFinished !== true` (hình dạng thật đã xác nhận qua spike: `{responseData:{translatedText}, quotaFinished, responseStatus}`) → trả `responseData.translatedText`. Mọi trường hợp khác (status HTTP != 200, `responseStatus !== 200`, `quotaFinished === true`, lỗi mạng) → `throw new Error(...)`, để caller (Task 6) tự fallback.
  - Cache trong bộ nhớ: `Map<string, string>` khoá bằng `` `${langpair}:${text}` ``; lần dịch thành công lưu vào cache; nếu `text` đã có trong cache, trả thẳng từ cache, không gọi lại API.

- [ ] **Step 1: Viết test thất bại**

```ts
test("translate returns translatedText on a 200 response", async () => {
  const client = createMyMemoryClient({ fetchFn: async () => ({ status: 200, json: async () => ({ responseStatus: 200, quotaFinished: false, responseData: { translatedText: "Thần số một vạn cổ" } }) }) });
  assert.equal(await client.translate("万古第一神"), "Thần số một vạn cổ");
});

test("translate throws when quotaFinished is true, even with HTTP 200", async () => {
  const client = createMyMemoryClient({ fetchFn: async () => ({ status: 200, json: async () => ({ responseStatus: 200, quotaFinished: true, responseData: { translatedText: "" } }) }) });
  await assert.rejects(() => client.translate("x"));
});

test("translate caches a successful result and does not call fetchFn again for the same text", async () => {
  let calls = 0;
  const client = createMyMemoryClient({ fetchFn: async () => { calls++; return { status: 200, json: async () => ({ responseStatus: 200, quotaFinished: false, responseData: { translatedText: "T" } }) }; } });
  await client.translate("x");
  await client.translate("x");
  assert.equal(calls, 1);
});
```

- [ ] **Step 2: Chạy test, xác nhận fail.**

- [ ] **Step 3: Cài đặt `myMemoryClient.ts`.**

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Commit.**

```bash
git add src/modules/source-piaotia/infrastructure/myMemoryClient.ts src/modules/source-piaotia/infrastructure/myMemoryClient.test.ts
git commit -m "add MyMemory translation client with in-memory cache"
```

---

## Task 6: Source discovery service (search/browse + translate với fallback)

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/application/sourceDiscoveryService.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/application/sourceDiscoveryService.test.ts`

**Interfaces:**
- Consumes: piaotia client's `searchByTitle/searchByAuthor/browse` (Task 4), MyMemory client's `translate` (Task 5), `PiaotiaBookRow` (Task 3).
- Produces:
  - `export type DiscoveredBook = PiaotiaBookRow & { translatedTitle: string };`
  - `export function createSourceDiscoveryService(deps: { piaotiaClient: ReturnType<typeof createPiaotiaClient>; myMemoryClient: ReturnType<typeof createMyMemoryClient> }): { search(type: "title" | "author", keyword: string, page?: number): Promise<DiscoveredBook[]>; browse(query: PiaotiaBrowseQuery): Promise<DiscoveredBook[]>; }`
  - Với mỗi `PiaotiaBookRow`, gọi `myMemoryClient.translate(row.originalTitle)`; nếu reject, `translatedTitle = row.originalTitle` cho đúng bản ghi đó (các bản ghi khác không bị ảnh hưởng — dùng `Promise.allSettled`, không dùng `Promise.all`).

- [ ] **Step 1: Viết test thất bại**

```ts
test("search translates each title and keeps results independent on translation failure", async () => {
  const rows: PiaotiaBookRow[] = [
    { originalTitle: "万古第一神", author: "A", bookPath: "1/1", latestChapterTitle: "c1", wordCount: "1K", updatedAt: "26-01-01", status: "ongoing" },
    { originalTitle: "独断万古", author: "B", bookPath: "1/2", latestChapterTitle: "c2", wordCount: "2K", updatedAt: "26-01-02", status: "ongoing" },
  ];
  const piaotiaClient = { searchByTitle: async () => rows } as any;
  const myMemoryClient = { translate: async (t: string) => { if (t === "独断万古") throw new Error("quota"); return "TRANSLATED"; } } as any;
  const service = createSourceDiscoveryService({ piaotiaClient, myMemoryClient });
  const results = await service.search("title", "万古");
  assert.equal(results[0].translatedTitle, "TRANSLATED");
  assert.equal(results[1].translatedTitle, "独断万古"); // fallback to originalTitle
});
```

- [ ] **Step 2: Chạy test, xác nhận fail.**

- [ ] **Step 3: Cài đặt `sourceDiscoveryService.ts`.**

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Commit.**

```bash
git add src/modules/source-piaotia/application/sourceDiscoveryService.ts src/modules/source-piaotia/application/sourceDiscoveryService.test.ts
git commit -m "add source discovery service with per-record translation fallback"
```

---

## Task 7: Discovery API routes + wiring

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/api/sourceDiscoveryRoutes.ts`
- Modify: `novel-translate-service/src/app.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/api/sourceDiscoveryRoutes.test.ts`

**Interfaces:**
- Consumes: `createSourceDiscoveryService` (Task 6).
- Produces: `export function createSourceDiscoveryRouter(service: ReturnType<typeof createSourceDiscoveryService>): Router`, mounted tại `app.use("/v1/source/piaotia", createSourceDiscoveryRouter(discoveryService))`, quyền `NOVEL_TRANSLATE_READ` trên cả hai route.
  - `GET /search?type=title|author&keyword=...&page=` — 400 nếu thiếu `keyword` hoặc `type` không phải `title`/`author`.
  - `GET /browse?genre=1..9&status=ongoing|completed&sort=lastUpdate|authorUpdate|masterUpdate|wordCount&page=` — tất cả query tuỳ chọn; `genre` ngoài 1..9 → 400.

- [ ] **Step 1: Viết test thất bại**

```ts
test("GET /v1/source/piaotia/search requires keyword", async () => {
  const res = await request(app).get("/v1/source/piaotia/search?type=title").set("Authorization", `Bearer ${VIEWER_TOKEN}`);
  assert.equal(res.status, 400);
});

test("GET /v1/source/piaotia/browse rejects an out-of-range genre", async () => {
  const res = await request(app).get("/v1/source/piaotia/browse?genre=10").set("Authorization", `Bearer ${VIEWER_TOKEN}`);
  assert.equal(res.status, 400);
});
```

(App dựng cho test này cần một `discoveryService` giả inject qua `createApp` — xem Step 3.)

- [ ] **Step 2: Chạy test, xác nhận fail.**

- [ ] **Step 3: Cài đặt router; thêm vào `AppDeps` của `app.ts` field tuỳ chọn** `sourcePiaotia?: { discoveryService?: ReturnType<typeof createSourceDiscoveryService>; piaotiaClient?: ReturnType<typeof createPiaotiaClient>; myMemoryClient?: ReturnType<typeof createMyMemoryClient> }` để test có thể inject bản giả; khi không truyền, `app.ts` tự tạo bằng `createPiaotiaClient()`/`createMyMemoryClient()` thật (giống cách `agentSdkClient` đã làm ở dòng 62-67 hiện tại).

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Commit.**

```bash
git add src/modules/source-piaotia/api/sourceDiscoveryRoutes.ts src/modules/source-piaotia/api/sourceDiscoveryRoutes.test.ts src/app.ts
git commit -m "add piaotia search/browse discovery endpoints"
```

---

## Task 8: Source crawl cron logic (`runOnce`)

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/application/sourceCrawlService.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/application/sourceCrawlService.test.ts`

**Interfaces:**
- Consumes: `NovelRepository.listTracked/updateSourceSyncState` (Task 1), piaotia client's `fetchToc/fetchChapter` (Task 4), `ChapterRepository.create` (đã có), `splitIntoSegments` (`chapter/domain/segmenter.ts`, đã có).
- Produces: `export function createSourceCrawlService(deps: { novelRepo: NovelRepository; chapterRepo: ChapterRepository; piaotiaClient: ReturnType<typeof createPiaotiaClient> }): { runOnce(): Promise<void> }`.

  Logic cho mỗi novel trong `novelRepo.listTracked()` (tuần tự, không song song — tránh dồn request vào piaotia cùng lúc):
  1. `toc = await piaotiaClient.fetchToc(novel.source.bookPath)`.
  2. `already = novel.source.lastSyncedChapterPosition ?? 0`.
  3. Nếu `toc.length > already`: với mỗi `entry` trong `toc.slice(already)` (theo đúng thứ tự), `rawText = await piaotiaClient.fetchChapter(novel.source.bookPath, entry.chapterFileId)`, `segments = splitIntoSegments(rawText, entry.chapterFileId)`, `chapterRepo.create({ novelId: novel.id, chapterId: entry.chapterFileId, title: entry.title, segments, sourceHash: sha256 giống `chapterRoutes.ts` (tái dùng cùng công thức `sha256:${createHash("sha256").update(JSON.stringify(segments)).digest("hex")}`) })`; sau khi tạo xong **tất cả** entry mới cho novel đó, `novelRepo.updateSourceSyncState(novel.id, { lastSyncedChapterPosition: toc.length, lastCheckedAt: new Date(), lastCheckError: null })`.
  4. Nếu bước 1-3 ném lỗi (bất kỳ đâu trong vòng lặp của 1 novel): bắt lỗi tại novel đó, `novelRepo.updateSourceSyncState(novel.id, { lastCheckedAt: new Date(), lastCheckError: String(error) })`, rồi tiếp tục sang novel kế tiếp — **không** rethrow ra ngoài `runOnce()`.

- [ ] **Step 1: Viết test thất bại**

```ts
test("runOnce creates only the new chapters past lastSyncedChapterPosition, in order", async () => {
  const created: any[] = [];
  const novelRepo = {
    listTracked: async () => [{ id: "n1", source: { bookPath: "1/1", lastSyncedChapterPosition: 1 } }],
    updateSourceSyncState: async () => {},
  } as any;
  const chapterRepo = { create: async (c: any) => created.push(c) } as any;
  const piaotiaClient = {
    fetchToc: async () => [{ position: 1, chapterFileId: "a.html", title: "Ch1" }, { position: 2, chapterFileId: "b.html", title: "Ch2" }],
    fetchChapter: async (_bp: string, fileId: string) => (fileId === "b.html" ? "Nội dung Ch2." : "x"),
  } as any;
  const service = createSourceCrawlService({ novelRepo, chapterRepo, piaotiaClient });
  await service.runOnce();
  assert.equal(created.length, 1);
  assert.equal(created[0].chapterId, "b.html");
});

test("runOnce records lastCheckError for a failing novel and still processes the next one", async () => {
  const updates: any[] = [];
  const created: string[] = [];
  const novelRepo = {
    listTracked: async () => [
      { id: "broken", source: { bookPath: "x/x", lastSyncedChapterPosition: 0 } },
      { id: "ok", source: { bookPath: "1/1", lastSyncedChapterPosition: 0 } },
    ],
    updateSourceSyncState: async (id: string, patch: any) => updates.push({ id, patch }),
  } as any;
  const chapterRepo = { create: async (c: any) => created.push(c.novelId) } as any;
  const piaotiaClient = {
    fetchToc: async (bp: string) => { if (bp === "x/x") throw new Error("network down"); return [{ position: 1, chapterFileId: "a.html", title: "Ch1" }]; },
    fetchChapter: async () => "text",
  } as any;
  const service = createSourceCrawlService({ novelRepo, chapterRepo, piaotiaClient });
  await service.runOnce(); // must not throw
  assert.equal(created.length, 1);
  assert.equal(created[0], "ok");
  assert.ok(updates.find((u) => u.id === "broken")?.patch.lastCheckError.includes("network down"));
  assert.equal(updates.find((u) => u.id === "ok")?.patch.lastCheckError, null);
});
```

- [ ] **Step 2: Chạy test, xác nhận fail.**

- [ ] **Step 3: Cài đặt `sourceCrawlService.ts` theo logic trên.**

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Commit.**

```bash
git add src/modules/source-piaotia/application/sourceCrawlService.ts src/modules/source-piaotia/application/sourceCrawlService.test.ts
git commit -m "add source crawl runOnce logic with per-novel error isolation"
```

---

## Task 9: Cron scheduler + wiring vào `app.ts`

**Files:**
- Create: `novel-translate-service/src/modules/source-piaotia/infrastructure/cronScheduler.ts`
- Modify: `novel-translate-service/src/app.ts`
- Test: `novel-translate-service/src/modules/source-piaotia/infrastructure/cronScheduler.test.ts`

**Interfaces:**
- Consumes: `createSourceCrawlService` (Task 8).
- Produces: `export function startSourceCrawlCron(intervalMs: number, run: () => Promise<void>, timers?: { setIntervalFn?: typeof setInterval; clearIntervalFn?: typeof clearInterval }): { stop(): void }` — gọi `timers.setIntervalFn(run, intervalMs)` (mặc định `setInterval`/`clearInterval` toàn cục); không gọi `run` ngay lập tức lúc khởi động (chỉ theo chu kỳ, đơn giản và khớp đúng spec §12 "mỗi lượt chạy" mà không cần đặc tả thêm hành vi "chạy ngay khi khởi động").

- [ ] **Step 1: Viết test thất bại**

```ts
test("startSourceCrawlCron invokes run on each tick of the injected interval and stop() clears it", () => {
  let tickFn: () => void = () => {};
  let cleared = false;
  const timers = {
    setIntervalFn: ((fn: any) => { tickFn = fn; return 1 as any; }) as any,
    clearIntervalFn: (() => { cleared = true; }) as any,
  };
  let runs = 0;
  const handle = startSourceCrawlCron(1000, async () => { runs++; }, timers);
  tickFn();
  assert.equal(runs, 1);
  handle.stop();
  assert.ok(cleared);
});
```

- [ ] **Step 2: Chạy test, xác nhận fail.**

- [ ] **Step 3: Cài đặt `cronScheduler.ts`.**

- [ ] **Step 4: Wiring vào `app.ts`** — sau khối `if (deps.db) { ... }` hiện có (bên trong, sau khi `novelRepo`/`chapterRepo` và `piaotiaClient` đã được tạo — tái dùng chính các instance dùng cho Task 2/7, không tạo thêm bản khác): tạo `crawlService = createSourceCrawlService({ novelRepo, chapterRepo, piaotiaClient })`, rồi `const cronHandle = startSourceCrawlCron(Number(process.env.SOURCE_CRAWL_INTERVAL_MS ?? 2_700_000), () => crawlService.runOnce()); if (typeof (cronHandle as any).unref === "function") {} ` — thực tế cần `unref` chính interval id, không phải `cronHandle`: trong `cronScheduler.ts`, `const id = timers.setIntervalFn(...); if (typeof (id as any)?.unref === "function") (id as any).unref();` trước khi trả `{ stop: () => timers.clearIntervalFn(id) }`, để test chạy bằng `node:test` không bị treo tiến trình vì 1 interval 45 phút còn sống. Mặc định 2_700_000 ms (45 phút) nằm trong khoảng 30-60 phút spec đề xuất.

- [ ] **Step 5: Chạy lại test, xác nhận pass; chạy toàn bộ `npm test` của service để chắc chắn không có test nào bị treo vì cron mới.**

- [ ] **Step 6: Commit.**

```bash
git add src/modules/source-piaotia/infrastructure/cronScheduler.ts src/app.ts
git commit -m "start the source crawl cron from createApp, unref'd so tests don't hang"
```

---

## Task 10: FE — trang `source-search`

**Files:**
- Create: `dev-tool-web/src/app/features/novel-translate/api/source-discovery-api.service.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/api/source-discovery-api.service.spec.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/models/source-book.model.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/models/source-book.mapper.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/stores/source-search.store.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/stores/source-search.store.spec.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/pages/source-search/source-search.page.ts`
- Create: `dev-tool-web/src/app/features/novel-translate/pages/source-search/source-search.page.html`
- Modify: `dev-tool-web/src/app/features/novel-translate/novel-translate.routes.ts`
- Modify: `dev-tool-web/src/app/features/novel-translate/novel-translate.module.ts`
- Modify: `dev-tool-web/src/app/features/novel-translate/novel-translate.constants.ts`
- Modify: `dev-tool-web/src/app/features/novel-translate/pages/novel-list/novel-list.page.html` (nút điều hướng sang trang mới)
- Modify: `dev-tool-web/src/app/core/i18n/features/novel-translate.i18n.json`

**Interfaces:**
- Consumes: `NOVEL_TRANSLATE_ROUTES` (constants file, Task hiện tại tự mở rộng), `PermissionService.has('NOVEL_TRANSLATE_EXECUTE' | 'NOVEL_TRANSLATE_READ')`, `FilterPanelField`/`app-list-page` (shared UI, đã xác nhận shape).
- Produces:
  - `models/source-book.model.ts`: `export interface SourceBookRow { readonly originalTitle: string; readonly translatedTitle: string; readonly author: string; readonly bookPath: string; readonly latestChapterTitle: string; readonly wordCount: string; readonly updatedAt: string; readonly status: 'ongoing' | 'completed'; }`
  - `models/source-book.mapper.ts`: `export function toSourceBookRow(raw: unknown): SourceBookRow` (cùng kiểu `dto`/`str` helper như `novel.mapper.ts`).
  - `api/source-discovery-api.service.ts`, `@Injectable({providedIn:'root'})` `SourceDiscoveryApiService`:
    - `search(type: 'title' | 'author', keyword: string, page = 1): Observable<SourceBookRow[]>` — `GET {novelTranslateUrl}/source/piaotia/search?type=...&keyword=...&page=...`.
    - `browse(params: { genre?: number; status?: 'ongoing' | 'completed'; sort?: string; page?: number }): Observable<SourceBookRow[]>` — `GET {novelTranslateUrl}/source/piaotia/browse?...` (bỏ qua param `undefined`).
    - `attach(novelId: string | null, input: { bookPath: string; originalTitle: string; translatedTitle: string }): Observable<{ novelId: string }>` — nếu `novelId` đã có: `POST {novelTranslateUrl}/novels/{novelId}/source`; nếu `novelId` là `null` (chưa có novel tương ứng): trước tiên `POST {novelTranslateUrl}/novels` với `{ title: input.translatedTitle, sourceLanguage: 'zh-CN', targetLanguage: 'vi', genre: '' }` (tái dùng `NovelsApiService.create` đã có — inject nó), rồi `POST .../source` cho novel vừa tạo; trả `novelId` cuối cùng.
  - `stores/source-search.store.ts`, `@Injectable()` `SourceSearchStore` theo đúng pattern `GlossaryStore`: `rows: Signal<readonly SourceBookRow[]>`, `loading`, `error`, `tracking: Signal<string | null>` (bookPath đang xử lý nút "Theo dõi"), method `search(type, keyword)`, `browse(params)`, `track(row: SourceBookRow): void` (gọi `api.attach(null, {...row})`, khi xong hiện thông báo thành công qua `error.set(null)` + tín hiệu `tracked: Signal<Set<string>>` thêm `row.bookPath` để FE disable nút đã theo dõi, không cần điều hướng sang trang khác ở MVP — builder's call, giữ đơn giản).
  - `pages/source-search/source-search.page.ts`, selector `nt-source-search-page`: `filters: FilterPanelField[]` gồm `{key:'searchType', type:'select', options:[title,author]}`, `{key:'keyword', type:'text'}`, `{key:'genre', type:'select', options: 9 thể loại + 'Tất cả'}`, `{key:'status', type:'select', options:[ongoing, completed, Tất cả]}`, `{key:'sort', type:'select', options:[lastUpdate, authorUpdate, masterUpdate, wordCount]}`; `onFilter(values)` quyết định gọi `store.search` (khi `keyword` khác rỗng) hay `store.browse` (khi `keyword` rỗng); `canExecute = computed(() => permissions.has('NOVEL_TRANSLATE_EXECUTE'))`.
  - `novel-translate.constants.ts`: thêm `sourceSearch: `${ROOT}/source-search`` vào `NOVEL_TRANSLATE_ROUTES`.
  - `novel-translate.routes.ts`: thêm `guarded('source-search', NOVEL_TRANSLATE_READ, 'novelTranslate.sourceSearch.title', SourceSearchPage)`.
  - i18n: thêm namespace `novelTranslate.sourceSearch.*` (title, cột bảng, nhãn filter, nút "Theo dõi"/"Đang theo dõi", thông báo lỗi) ở cả `vi` và `en` trong `novel-translate.i18n.json`.

- [ ] **Step 1: Viết spec thất bại cho `SourceDiscoveryApiService`**

```ts
it('search() GETs with type/keyword/page and maps rows', async () => {
  const http = setupHttp();
  const api = TestBed.inject(SourceDiscoveryApiService);
  const result = firstValueFrom(api.search('title', '万古', 1));
  const req = http.expectOne((r) => r.url === `${base}/source/piaotia/search` && r.urlWithParams.includes('type=title') && r.urlWithParams.includes('keyword=%E4%B8%87%E5%8F%A4'));
  req.flush(envelope([{ originalTitle: '万古第一神', translatedTitle: 'T', author: 'A', bookPath: '10/10527', latestChapterTitle: 'c', wordCount: '1K', updatedAt: '26-01-01', status: 'ongoing' }]));
  const rows = await result;
  expect(rows[0].bookPath).toBe('10/10527');
  http.verify();
});

it('attach() creates a novel first when novelId is null, then attaches the source to it', async () => {
  // mock NovelsApiService.create via a stub provider returning {id:'n1'}, then expect POST {base}/n1/source, assert result.novelId === 'n1'
});
```

- [ ] **Step 2: Chạy test (`npx vitest run source-discovery-api`), xác nhận fail.**

- [ ] **Step 3: Cài đặt `source-book.model.ts`, `source-book.mapper.ts`, `source-discovery-api.service.ts`.**

- [ ] **Step 4: Chạy lại test, xác nhận pass.**

- [ ] **Step 5: Viết spec thất bại cho `SourceSearchStore`** (theo pattern `glossary.store.spec.ts`: `load`/`search` cập nhật `rows`, `error` khi API lỗi, `track` thêm bookPath vào tập đã theo dõi khi `attach` thành công).

- [ ] **Step 6: Chạy test, xác nhận fail; cài đặt `source-search.store.ts`; chạy lại, xác nhận pass.**

- [ ] **Step 7: Viết `source-search.page.ts` và `source-search.page.html`** theo mẫu `instruments.page.html`/`novel-detail.page.html` đã khảo sát: `<app-list-page [filters]="filters" [filterValues]="filterValues()" [initialFilterValues]="initial" (filterChange)="onFilter($event)" [config]="config" [rows]="store.rows()" [loading]="store.loading()" [error]="store.error()">`, cột `actions` dùng `ng-template appTableCell="actions"` với `@if (canExecute())` bọc nút "Theo dõi" (`[disabled]`/label đổi thành "Đang theo dõi" khi `store.tracked().has(row.bookPath)`).

- [ ] **Step 8: Đăng ký route/module/constants/i18n** theo Interfaces ở trên; thêm 1 nút `app-button` trong `page-actions` của `novel-list.page.html` điều hướng sang `NOVEL_TRANSLATE_ROUTES.sourceSearch` (chỉ hiện khi `permissions.has('NOVEL_TRANSLATE_READ')`, giống cách trang hiện tại điều hướng sang glossary).

- [ ] **Step 9: Chạy toàn bộ `npm run test` của `dev-tool-web` và `npm run lint`, xác nhận pass.**

- [ ] **Step 10: Commit.**

```bash
git add src/app/features/novel-translate src/app/core/i18n/features/novel-translate.i18n.json
git commit -m "add source-search page to find and track piaotia novels"
```

---

## Self-Review

1. **Spec coverage:** §2 Goals (tìm/duyệt có filter → Task 10; "Theo dõi" tạo/gắn novel → Task 2 + Task 10; cron tự tải chương mới, không trigger dịch → Task 8/9); §7 chi tiết piaotia → Task 3/4; §9 data model → Task 1; §10 API → Task 2/7; §11 phân quyền → Task 2/7 (dùng đúng `requirePermission`); §12 cron → Task 8/9; §13 danh sách việc → khớp 1:1 với Task 1-10. Không có mục spec nào thiếu task.
2. **Step scan:** mỗi step hoặc là test cụ thể, hoặc 1 câu chữ ký + giá trị spec pin (URL mẫu, tên field, mã genre), không có step kiểu "xử lý edge case phù hợp" chung chung; thuật toán duy nhất có mô tả văn xuôi thay vì chữ ký thuần (Task 3 `parseChapterContent`, Task 9 wiring `unref`) là vì chính giá trị/mốc đó (`toplink`/`bottomlink`, `unref`) là điều chữ ký không thể hiện được, không phải code thừa.
3. **Type consistency:** `PiaotiaBookRow` (Task 3) được Task 4 trả về, Task 6 mở rộng thành `DiscoveredBook`, Task 7 serialize y nguyên field, Task 10 FE map lại đúng 7 field đó + `translatedTitle` — tên field giữ nguyên xuyên suốt (`originalTitle`, `author`, `bookPath`, `latestChapterTitle`, `wordCount`, `updatedAt`, `status`). `NovelSource.lastSyncedChapterPosition` dùng đúng tên này từ Task 1 đến Task 8 (không đổi thành `lastSyncedPosition` hay tương tự ở task nào).
4. **Review Focus:** cả 5 mục đều đã gắn vào đúng 1 task ở trên kèm test cụ thể (xem ngay dưới mỗi mục trong phần Review Focus).
5. **Proportion:** spec dài ~134 dòng; plan dài hơn vì phải chốt chữ ký/URL/field cụ thể cho 2 module BE mới + 1 trang FE mới (việc design doc cố ý để ngỏ cho builder), nhưng mỗi task vẫn ở dạng chữ ký + test, không viết sẵn toàn bộ thân hàm (ngoại trừ 2 đoạn thuật toán có lý do nêu ở mục 2).
