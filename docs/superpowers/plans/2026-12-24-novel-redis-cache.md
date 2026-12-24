# Novel Reader Redis Cache Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `novel-reader-service` trả các API đọc công khai từ Redis, và Redis chạy cùng node với reader.

**Architecture:** Controller bọc phần đọc bằng port `ResponseCache.remember`; adapter Redis ở `integrations/redis`. Đăng hoặc gỡ thành công thì tăng một số phiên bản nằm trong khóa, nên mọi bản cũ hết hiệu lực cùng lúc. Không có hoặc hỏng Redis thì đọc thẳng Mongo.

**Tech Stack:** Node 24, Express 5, TypeScript, `redis` (node-redis 5), `node:test`, Redis 8 (chart `bitnami/redis` 28.0.5).

**Spec:** `docs/superpowers/specs/2026-12-24-novel-speed-design.md` (mục "Làm trước: cache Redis")

## Global Constraints

- Nhánh `feature/20261224_redis_cache` trong `novel-reader-service` và `server-install`. Không push `main`/`master`, không đổi cụm khi chưa được duyệt.
- Không commit, không in mật khẩu Redis hay chuỗi kết nối.
- TTL: danh sách, xếp hạng, trang truyện, mục lục 60 s; thể loại, sitemap 300 s; nội dung chương 600 s.
- Lệnh Redis quá 50 ms tính là lỗi. Lỗi Redis không bao giờ thành lỗi của request, và Redis không nằm trong readiness.
- Không khai `REDIS_URL` thì tắt cache.
- Không cache `/v1/me`, `/v1/internal`, bình luận, đánh giá, lỗi, 404.
- Header `Cache-Control` trả trình duyệt giữ nguyên.
- `redis` chỉ được import trong `src/integrations/redis`.

## Review Focus

1. Đăng lại truyện đúng lúc một request đang đọc bản cũ: bản cũ không được sống dưới phiên bản mới (Task 1).
2. Redis treo (không trả lời, không từ chối): request vẫn xong sau khoảng 50 ms mỗi lệnh (Task 1).
3. Redis chưa chạy lúc service khởi động: service vẫn start, tự nối lại sau (Task 4).
4. Gỡ truyện xóa được truyện nhưng lỗi ở bước xóa chương: cache vẫn phải mất hiệu lực (Task 3).
5. Giá trị trong Redis hỏng hoặc không phải JSON: coi như trượt cache (Task 1).

---

### Task 1: Port `ResponseCache` và adapter Redis

**Package:** `common/port`, `common/cache`, `integrations/redis`.

**Files:**
- Create: `src/common/port/ResponseCache.ts`, `src/common/cache/CacheNames.ts`, `src/integrations/redis/RedisResponseCache.ts`
- Test: `src/integrations/redis/RedisResponseCache.test.ts`
- Modify: `package.json` (thêm `redis`)

**Interfaces — Produces:**

```ts
export interface ResponseCache {
  remember<T>(key: string, ttlSeconds: number, load: () => Promise<T>): Promise<T>;
  invalidate(): Promise<void>; // không bao giờ reject
}
export const noCache: ResponseCache;

// CacheNames.ts
export const CacheTtl = { LIST: 60, TAXONOMY: 300, CHAPTER: 600 } as const;
export const CATALOG_VERSION_KEY = "nr:catalog:version";
export function cacheKey(name: string, ...parts: unknown[]): string; // name + ":" + JSON.stringify(parts)

// RedisResponseCache.ts
export interface RedisCommands {
  get(key: string): Promise<string | null>;
  set(key: string, value: string, options: { EX: number }): Promise<unknown>;
  incr(key: string): Promise<number>;
}
export class RedisResponseCache implements ResponseCache {
  constructor(redis: RedisCommands, options?: { timeoutMs?: number; warnIntervalMs?: number });
}
export function connectRedisCache(url: string): { cache: ResponseCache; close(): Promise<void> };
```

- [ ] **Step 1: Viết test** với `RedisCommands` giả trong bộ nhớ:
  - `second read does not load again`: `load` chạy 1 lần, hai kết quả `deepEqual`.
  - `the key carries the version read before loading`: trong `load` gọi `invalidate()`; lần `remember` kế tiếp `load` chạy lại.
  - `load errors reach the caller and are not stored`: `assert.rejects`, rồi lần sau `load` chạy lại.
  - `a broken redis falls back to load`: `get`/`set`/`incr` đều reject; `remember` trả giá trị, `invalidate` resolve.
  - `a hanging redis is given up after the timeout`: mọi lệnh trả promise không bao giờ xong, `timeoutMs: 20`; `remember` xong trong dưới 200 ms.
  - `a corrupt value is a miss`: `get` trả `"{oops"` cho khóa dữ liệu; `load` chạy.
  - `real redis keeps and expires values` (bỏ qua khi không có `REDIS_TEST_URL`): qua `connectRedisCache`, đọc lần hai không `load`, sau `invalidate` thì `load`.
- [ ] **Step 2: Chạy** `npm test` — Expected: FAIL, chưa có module.
- [ ] **Step 3: Cài `redis` và viết code.** Khóa dữ liệu `nr:<version>:<key>` (version là giá trị của `CATALOG_VERSION_KEY`, chưa có thì `0`); giá trị `{"v": …}` được kiểm bằng zod. `connectRedisCache`: `createClient({ url, disableOfflineQueue: true })`, có listener `error`, gọi `connect()` mà không `await`. Cảnh báo log tiếng Anh, tối đa một lần mỗi `warnIntervalMs` (mặc định 60000), không kèm URL.
- [ ] **Step 4: Chạy** `redis-server --port 6390 --save '' --daemonize yes` rồi `REDIS_TEST_URL=redis://127.0.0.1:6390 npm test` — Expected: mọi test pass, không test nào bị bỏ qua.
- [ ] **Step 5: Commit** `feat: add redis response cache`.

### Task 2: Cache các API đọc công khai

**Package:** `modules/catalog/api/anonymous`, `app.ts`.

**Files:**
- Modify: `src/modules/catalog/api/anonymous/CatalogController.ts`, `ChapterController.ts`, `src/app.ts`, `test/support/TestApp.ts`
- Create: `test/support/MemoryCache.ts`
- Test: `src/modules/catalog/api/anonymous/CatalogCache.test.ts`

**Interfaces:**
- Consumes: `ResponseCache`, `noCache`, `cacheKey`, `CacheTtl` (Task 1).
- Produces: `buildApp(properties: CoreProperties, db: Db, cache: ResponseCache = noCache): Application`; `new CatalogController(catalog, cache)`; `new ChapterController(reading, catalog, cache)`; `startTestApp(cache?: ResponseCache)`; `class MemoryCache implements ResponseCache` có `ttls: Map<string, number>`.

- [ ] **Step 1: Viết test** (dùng `MemoryCache`, đăng 1 truyện 2 chương):
  - `public reads are served from the cache`: gọi mỗi đường dưới đây, sửa thẳng tiêu đề trong Mongo, gọi lại và `deepEqual` với lần đầu: `/v1/public/stories`, `/stories/:slug`, `/stories/by-slugs?slugs=`, `/stories/:slug/similar`, `/stories/:slug/chapters`, `/chapters/latest`, `/chapters/1`, `/genres`, `/sitemap`, `/recommended?slugs=`.
  - `each kind has its own lifetime`: `ttls` của chương là 600, thể loại và sitemap 300, còn lại 60.
  - `different queries do not share an entry`: `?page=0&size=1` khác `?page=1&size=1`.
  - `a missing story is not stored`: 404, sau khi đăng truyện đó thì 200.
  - `comments are not cached`: `ttls` không có khóa nào sau khi gọi API bình luận.
- [ ] **Step 2: Chạy** `npm test` — Expected: FAIL ở `CatalogCache.test.ts`.
- [ ] **Step 3: Bọc** từng handler: parse input trước, rồi `cache.remember(cacheKey(<tên handler>, <input đã parse>), <ttl>, async () => <DTO>)`, sau đó `sendCached` như cũ. Cache DTO, không cache envelope (envelope có `traceId`).
- [ ] **Step 4: Chạy** `npm test && npm run typecheck` — Expected: pass.
- [ ] **Step 5: Commit** `feat: cache public catalog reads`.

### Task 3: Mất hiệu lực khi đăng hoặc gỡ

**Package:** `modules/publishing/application`, `app.ts`.

**Files:**
- Modify: `StoryPublishingService.ts`, `ChapterPublishingService.ts`, `src/app.ts`
- Test: `src/modules/publishing/api/StoryPublishingCache.test.ts`

**Interfaces:**
- Consumes: `ResponseCache.invalidate`, `MemoryCache`, `startTestApp(cache)`.
- Produces: hai service nhận `cache: Pick<ResponseCache, "invalidate">` ngay sau `chapters`, trước `clock`.

- [ ] **Step 1: Viết test** qua API nội bộ:
  - `a republished title is visible at once`, `a new chapter is visible at once`, `removed chapters are gone at once`, `a removed story is gone at once`: đọc trước, ghi, đọc lại thấy trạng thái mới (hoặc 404).
  - `publishing the same content keeps the cache`: số lần `invalidate` không tăng.
  - `a removal that fails half way still invalidates`: `ChapterRepository.deleteFrom` giả reject; `removeStory` reject và `invalidate` vẫn được gọi 1 lần.
- [ ] **Step 2: Chạy** `npm test` — Expected: FAIL ở file mới.
- [ ] **Step 3: Gọi** `await this.cache.invalidate()` sau khi tạo, cập nhật, đăng chương; hai hàm gỡ gọi trong `finally` bao phần ghi.
- [ ] **Step 4: Chạy** `npm test && npm run typecheck` — Expected: pass.
- [ ] **Step 5: Commit** `feat: invalidate catalog cache on publishing`.

### Task 4: Cấu hình và triển khai của service

**Package:** `common/config`, `main.ts`.

**Files:**
- Create: `src/common/config/CacheProperties.ts`, `CacheProperties.test.ts`
- Modify: `src/main.ts`, `cicd/k8s/deployment.yaml`, `.dependency-cruiser.cjs`, `.env.example`, `README.md`

**Interfaces — Produces:** `redisUrlFrom(env: NodeJS.ProcessEnv): string | undefined`.

- [ ] **Step 1: Viết test**: không có hoặc rỗng → `undefined`; `redis://h:6379` giữ nguyên; `http://h` → `assert.throws` với thông báo không chứa giá trị.
- [ ] **Step 2: Chạy** `npm test` — Expected: FAIL.
- [ ] **Step 3: Viết code**: zod; `main.ts` có URL thì `connectRedisCache`, truyền vào `buildApp`, đóng ở `onShutdown`. `deployment.yaml` thêm env `REDIS_URL` từ `secretKeyRef` `redis-secret`/`REDIS_URL` với `optional: true`. Thêm rule dependency-cruiser: chỉ `^src/integrations/redis/` được import `node_modules/(redis|@redis)/`.
- [ ] **Step 4: Chạy** `npm test && npm run typecheck && npm run lint && npm run arch:check && npm run build` — Expected: exit 0.
- [ ] **Step 5: Chạy thử**: start bản build với `REDIS_URL=redis://127.0.0.1:1` và Mongo cục bộ — Expected: `SERVICE_STARTED`, readiness UP, API đọc trả 200.
- [ ] **Step 6: Commit** `feat: configure redis cache`.

### Task 5: Dời Redis về node của reader (`server-install`)

**Package:** không (hạ tầng).

**Files:**
- Modify: `k8s-deployment/charts/8.redis/redis-values.yaml`, `install-redis.sh`, `k8s-deployment/NODE-PLACEMENT.md`

- [ ] **Step 1: Đối chiếu** release đang chạy với file values (NodePort: repo 32019, cụm 32002) bằng cách đọc Service và StatefulSet; tìm pod đang nối vào Redis (đọc `client list`, đối chiếu IP). Ghi khác biệt vào báo cáo.
- [ ] **Step 2: Sửa** values: `master.nodeSelector` thành `be-service: "true"`; NodePort đúng như cụm; `commonConfiguration` giữ `appendonly yes`, `save ""`, thêm `maxmemory 128mb`, `maxmemory-policy allkeys-lru`; `install-redis.sh` ghim `--version 28.0.5`. Cập nhật bảng node.
- [ ] **Step 3: Kiểm** `helm template` với file values (nếu có `helm`) — Expected: StatefulSet có nodeSelector mới và hai dòng maxmemory. Không có `helm` thì ghi rõ là chưa kiểm.
- [ ] **Step 4: Commit** `chore: run redis next to the reader service`.

### Task 6: Áp dụng lên cụm (cần người dùng duyệt từng việc)

- [ ] **Step 1: Người dùng đổi mật khẩu Redis** (mật khẩu cũ đã bị commit) và cập nhật `redis-secret` ở namespace `dev-tool-application`. Không đưa mật khẩu vào chat.
- [ ] **Step 2: Người dùng chạy** `install-redis.sh` (phiên này không có `helm` hay quyền vào master). Volume Longhorn cũ ở node khác; Redis không có dữ liệu nên có thể xóa PVC để tạo lại cạnh pod.
- [ ] **Step 3: Kiểm**: pod Redis ở `dinhlamle-738444`; từ pod reader, `PING` mất dưới 10 ms — Expected: nếu không đạt thì dừng, chưa deploy reader.
- [ ] **Step 4: Merge reader vào `main`, build job `main`** — Expected: SUCCESS, `ROLLOUT_SUCCEEDED`; hỏng thì `rollout undo` về `9ae9450-10`.
- [ ] **Step 5: Đo**: gọi mỗi API đọc 2 lần rồi xem `durationMs` trong log — Expected: lần trúng cache p50 dưới 20 ms; đăng lại một truyện thấy thay đổi ngay.

## Đối chiếu checklist (mục 12 rule Node.js)

| Mục | Đáp ứng ở |
|---|---|
| Ranh giới module, SDK chỉ trong `integrations/` | Task 1, 4 |
| Cache chỉ cho hot read; TTL và invalidation | Task 2, 3 |
| Config Zod fail-fast, không URL thật làm default | Task 4 |
| Không bí mật trong repo hay log | Task 1, 4, 6 |
| Lỗi giữ cause, không nuốt lỗi bắt buộc | Task 1 (cache là tùy chọn, có log cảnh báo) |
| Test cho service và API | Task 1–4 |

Không thêm endpoint nên không thêm test 401/403; các test phân quyền hiện có vẫn phải pass.
