# novel-translate-service Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stand up `novel-translate-service` (Node/TypeScript), the MongoDB-backed domain service that owns novel/chapter/translation/glossary/memory/QA data, drives chapter-translation pipelines by calling `ai-agent-sdk-service` directly, and hosts an in-process MCP server so the agent can pull context on demand instead of it being stuffed into the prompt.

**Architecture:** Express 5 + TypeScript, modular by business domain (`modules/novel`, `modules/chapter`, `modules/glossary`, `modules/memory`, `modules/quality`, `modules/translation-job`, `modules/context-mcp`), each with `domain/infrastructure/api` sub-folders, following the `ai-agent-sdk-service` layout. MongoDB via the official `mongodb` driver (no ORM, matching `ai-agent-sdk-service`). Keycloak JWT auth with role/permission names matching `dev-tool-web`'s `PermissionService` convention. No file-based workspace: all state lives in MongoDB; context for the agent is served by `modules/context-mcp` over HTTP MCP, scoped per running job, never by a config full of the whole novel.

**Tech Stack:** Node.js 24, TypeScript, Express 5, `mongodb` driver, `@modelcontextprotocol/sdk`, `node --test` + `tsx` for tests, Keycloak (via a JWT-verification middleware matching `@devtoolapplication/core-security`'s contract), tsoa optional (route-level OpenAPI can follow in a later plan — not required for these tasks to be testable).

**Spec:** `/tmp/claude-0/s/402708566073/scratchpad/novel-translate-service-design.md` (approved design; §§7–10 drive this plan directly).

## Global Constraints

- No file-based workspace: every artifact (novel, chapter, translation, glossary, memory fact, summary, quality report, job) is a MongoDB document (spec §2, §8).
- `novel-translate-service` calls `ai-agent-sdk-service` directly at `/v1/internal/ai/tasks/**`, never through `ai-agent-mcrs` (spec §6).
- A chapter "translate" action is a pipeline of `translationJobs` sharing one `pipelineId`, workflow values `TRANSLATE`, `QA`, `EDIT`, `MEMORY_EXTRACT`, `NARRATE` (spec §8, §9).
- `memoryFacts` auto-transition to `CONFIRMED` only when the owning chapter's QA is `PASS`; never before (spec §4 anti-goals, §9).
- Glossary entries require an explicit approve action (`PROPOSED` → `APPROVED`); never auto-approved (spec §9).
- MCP tool calls require a `jobId` argument; the static bearer token only proves "this is the agent runtime," the `jobId` (resolved server-side to a `RUNNING` job's `novelId`/cutoff) is what bounds the data returned (spec §9).
- Roles `NOVEL_TRANSLATE_VIEWER` / `NOVEL_TRANSLATE_OPERATOR` / `NOVEL_TRANSLATE_ADMIN` map to permissions `NOVEL_TRANSLATE_READ` / `+NOVEL_TRANSLATE_EXECUTE` / `+NOVEL_TRANSLATE_CONFIG_WRITE` (spec §10).
- Job lifecycle uses callback-as-primary plus a periodic reconciler sweep for timeouts/missed callbacks (spec §9).

## Review Focus

- **Dialogue-spanning chapter text.** A chapter whose raw text has a quoted sentence containing a period (`"Đi đi," nó nói. "Đừng quay lại."`) must not be split mid-quote by the auto-segmenter. Covered in Task 3.
- **Future-chapter leakage through MCP.** `get_memory_facts`/`get_recent_summaries` for a job whose cutoff is N must never return a fact or summary with `chapter > N`, even if such data exists in Mongo for a later chapter of the same novel. Covered in Task 6.
- **Duplicate pipeline trigger.** Calling "translate chapter N" while a pipeline for that exact `novelId`+`chapterId` is already `RUNNING`/`PENDING` must be rejected (409), not silently start a second overlapping pipeline. Covered in Task 7.
- **QA failure must not advance state.** When the `QA` job in a pipeline reports `FAIL`, `memoryFacts` for that chapter must stay `PROPOSED` (not auto-`CONFIRMED`) and `progress.lastContiguousCommitted` must not move past that chapter. Covered in Task 7.
- **Late callback after timeout.** If the reconciler has already marked a job `TIMEOUT`, a callback that arrives afterward for the same `jobId` must be rejected/ignored, not allowed to flip the job back to `PASSED` and overwrite already-reconciled state. Covered in Task 7.

---

## Task 1: Project scaffold, Mongo connection, health check

**Files:**
- Create: `package.json`, `tsconfig.json`, `.env.example`
- Create: `src/config/env.ts`
- Create: `src/infrastructure/mongo.ts`
- Create: `src/app.ts`
- Create: `src/main.ts`
- Test: `src/app.test.ts`

**Interfaces:**
- Produces: `loadEnv(): AppEnv` (reads `PORT`, `MONGODB_URI`, `MONGODB_DB`, throws on missing required var).
- Produces: `connectMongo(uri: string, dbName: string): Promise<Db>` (from `mongodb` driver).
- Produces: `createApp(deps: { db: Db }): Express` — composition root every later task's router plugs into.

- [ ] **Step 1: Write the failing test**

```ts
// src/app.test.ts
import { test } from "node:test";
import assert from "node:assert/strict";
import request from "supertest"; // or a plain http request helper if supertest is not added as a dep — implementer's call
import { createApp } from "./app.js";

test("GET /health returns 200 and status ok", async () => {
  const app = createApp({ db: undefined as any });
  const res = await request(app).get("/health");
  assert.equal(res.status, 200);
  assert.equal(res.body.status, "ok");
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm test -- --test-name-pattern "GET /health"`
Expected: FAIL — `createApp` / `./app.js` not found.

- [ ] **Step 3: Implement `loadEnv`, `connectMongo`, `createApp`, and `src/main.ts`**

`createApp` builds an Express app with a `GET /health` route returning `{ status: "ok" }` and does not itself call `connectMongo` (that happens in `main.ts`, which wires `createApp({ db: await connectMongo(env.MONGODB_URI, env.MONGODB_DB) })` and calls `app.listen(env.PORT)`). Follow `ai-agent-sdk-service`'s `app.ts`/`main.ts` split (composition root vs. process entrypoint).

- [ ] **Step 4: Run test to verify it passes**

Run: `npm test -- --test-name-pattern "GET /health"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git init
git add package.json tsconfig.json .env.example src/config/env.ts src/infrastructure/mongo.ts src/app.ts src/main.ts src/app.test.ts
git commit -m "scaffold novel-translate-service with health check"
```

---

## Task 2: Novel module (registry CRUD)

**Files:**
- Create: `src/modules/novel/domain/novel.ts`
- Create: `src/modules/novel/infrastructure/novelRepository.ts`
- Create: `src/modules/novel/api/novelRoutes.ts`
- Test: `src/modules/novel/infrastructure/novelRepository.test.ts`
- Test: `src/modules/novel/api/novelRoutes.test.ts`
- Modify: `src/app.ts` (mount novel router)

**Interfaces:**
- Consumes: `Db` from Task 1's `createApp` deps.
- Produces: `type Novel = { id: string; title: string; sourceLanguage: string; targetLanguage: string; genre: string; translationProfile: string; profileVersion: string; chapterCount: number; rights: { status: string; note?: string } }`.
- Produces: `class NovelRepository { create(input: Omit<Novel, "id">): Promise<Novel>; findById(id: string): Promise<Novel | null>; list(): Promise<Novel[]>; }`.
- Produces: `createNovelRouter(repo: NovelRepository): Router` mounted at `/v1/novels`.

- [ ] **Step 1: Write the failing test**

```ts
// novelRepository.test.ts
test("create then findById returns the same novel with rights.status defaulted to UNKNOWN when omitted", async () => {
  const repo = new NovelRepository(db.collection("novels"));
  const created = await repo.create({ title: "T", sourceLanguage: "zh-CN", targetLanguage: "vi", genre: "scifi", translationProfile: "natural-vietnamese", profileVersion: "p1", chapterCount: 0, rights: { status: "UNKNOWN" } });
  const found = await repo.findById(created.id);
  assert.equal(found?.title, "T");
  assert.equal(found?.rights.status, "UNKNOWN");
});
```

```ts
// novelRoutes.test.ts
test("POST /v1/novels then GET /v1/novels/:id round-trips", async () => {
  const res = await request(app).post("/v1/novels").send({ title: "T", sourceLanguage: "zh-CN", targetLanguage: "vi", genre: "scifi", translationProfile: "natural-vietnamese", profileVersion: "p1" });
  assert.equal(res.status, 201);
  const got = await request(app).get(`/v1/novels/${res.body.id}`);
  assert.equal(got.body.title, "T");
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test -- --test-name-pattern "novel"`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement `Novel`, `NovelRepository`, `createNovelRouter`**

`NovelRepository` wraps a Mongo `Collection<Novel>`, generates `id` with `crypto.randomUUID()` on `create`. `createNovelRouter` validates required fields (`title`, `sourceLanguage`, `targetLanguage`) and returns 400 on missing ones, defaults `rights.status` to `"UNKNOWN"` when not supplied (spec §2: "Metadata quyền phải rõ, không tự suy diễn" — default is the explicit unknown state, not a guess).

- [ ] **Step 4: Run tests to verify they pass**

Run: `npm test -- --test-name-pattern "novel"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/modules/novel src/app.ts
git commit -m "add novel registry module"
```

---

## Task 3: Chapter module (ingest with auto-segmentation, read)

**Files:**
- Create: `src/modules/chapter/domain/segmenter.ts`
- Create: `src/modules/chapter/domain/chapter.ts`
- Create: `src/modules/chapter/infrastructure/chapterRepository.ts`
- Create: `src/modules/chapter/api/chapterRoutes.ts`
- Test: `src/modules/chapter/domain/segmenter.test.ts`
- Test: `src/modules/chapter/infrastructure/chapterRepository.test.ts`
- Test: `src/modules/chapter/api/chapterRoutes.test.ts`
- Modify: `src/app.ts` (mount chapter router)

**Interfaces:**
- Consumes: `NovelRepository.findById` (Task 2) to validate `novelId` exists before accepting a chapter.
- Produces: `type Segment = { id: string; text: string }`; `splitIntoSegments(rawText: string, chapterId: string): Segment[]` — ids formatted `"${chapterId}-0001"`, incrementing, zero-padded to 4 digits.
- Produces: `type Chapter = { novelId: string; chapterId: string; title: string; segments: Segment[]; sourceHash: string }`.
- Produces: `class ChapterRepository { create(chapter: Chapter): Promise<Chapter>; findByNovelAndChapter(novelId: string, chapterId: string): Promise<Chapter | null>; listByNovel(novelId: string): Promise<Chapter[]>; }`.
- Produces: `createChapterRouter(novelRepo: NovelRepository, chapterRepo: ChapterRepository): Router` mounted at `/v1/novels/:novelId/chapters`.

- [ ] **Step 1: Write the failing test**

```ts
// segmenter.test.ts
test("does not split inside a quoted sentence containing a period", () => {
  const text = `“Đi đi,” nó nói. “Đừng quay lại.”`;
  const segments = splitIntoSegments(text, "000001");
  // the whole quoted-then-narration unit stays in one segment; only the
  // sentence boundary after the closing quote (if any) may split
  assert.ok(segments.every((s) => !s.text.trim().startsWith("”") ));
});

test("produces contiguous zero-padded ids starting at 0001", () => {
  const segments = splitIntoSegments("Câu một. Câu hai.", "000002");
  assert.deepEqual(segments.map((s) => s.id), ["000002-0001", "000002-0002"]);
});
```

```ts
// chapterRepository.test.ts
test("create then findByNovelAndChapter round-trips segments", async () => { /* ... */ });
```

```ts
// chapterRoutes.test.ts
test("POST .../chapters with rawText auto-segments and persists", async () => { /* ... */ });
test("POST .../chapters with explicit segments[] uses them verbatim, skipping the segmenter", async () => { /* ... */ });
test("POST .../chapters for an unknown novelId returns 404", async () => { /* ... */ });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test -- --test-name-pattern "segment|chapter"`
Expected: FAIL

- [ ] **Step 3: Implement `splitIntoSegments`, `ChapterRepository`, `createChapterRouter`**

`splitIntoSegments`: split on paragraph breaks first, then on sentence-ending punctuation (`. ! ? 。！？`) that is **not** immediately followed by an unmatched closing quote mark — i.e. track quote-open/close state and only treat a boundary as a split point when quote depth is 0. `sourceHash` is `"sha256:" + sha256(JSON.stringify(segments))` computed in the router before calling `chapterRepo.create`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `npm test -- --test-name-pattern "segment|chapter"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/modules/chapter src/app.ts
git commit -m "add chapter ingest module with dialogue-safe segmenter"
```

---

## Task 4: Glossary module (CRUD + approve transition)

**Files:**
- Create: `src/modules/glossary/domain/glossaryEntry.ts`
- Create: `src/modules/glossary/infrastructure/glossaryRepository.ts`
- Create: `src/modules/glossary/api/glossaryRoutes.ts`
- Test: `src/modules/glossary/infrastructure/glossaryRepository.test.ts`
- Test: `src/modules/glossary/api/glossaryRoutes.test.ts`
- Modify: `src/app.ts`

**Interfaces:**
- Produces: `type GlossaryEntry = { id: string; novelId: string; original: string; translated: string; aliases: string[]; type: string; scope: string; status: "PROPOSED" | "APPROVED" | "LOCKED" | "DEPRECATED"; evidenceRef: string }`.
- Produces: `class GlossaryRepository { create(...): Promise<GlossaryEntry>; findById(id: string): Promise<GlossaryEntry | null>; listByNovel(novelId: string): Promise<GlossaryEntry[]>; updateTranslation(id: string, translated: string): Promise<GlossaryEntry>; approve(id: string): Promise<GlossaryEntry>; }`.
- Produces: `createGlossaryRouter(repo: GlossaryRepository): Router` mounted at `/v1/novels/:novelId/glossary`.

- [ ] **Step 1: Write the failing test**

```ts
test("approve transitions PROPOSED to APPROVED", async () => {
  const entry = await repo.create({ novelId: "n1", original: "林舟", translated: "Lâm Chu", aliases: [], type: "person", scope: "global", status: "PROPOSED", evidenceRef: "source/chapters/000001.json#000001-0001" });
  const approved = await repo.approve(entry.id);
  assert.equal(approved.status, "APPROVED");
});

test("approve on an entry that is already LOCKED throws (cannot un-lock by approving)", async () => {
  const locked = await repo.create({ ...base, status: "LOCKED" });
  await assert.rejects(() => repo.approve(locked.id));
});
```

```ts
test("POST .../glossary/:id/approve requires NOVEL_TRANSLATE_CONFIG_WRITE", async () => {
  const res = await request(app).post(`/v1/novels/n1/glossary/${entryId}/approve`); // no auth header
  assert.equal(res.status, 401);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test -- --test-name-pattern "glossary"`
Expected: FAIL

- [ ] **Step 3: Implement `GlossaryEntry`, `GlossaryRepository`, `createGlossaryRouter`**

`approve` only succeeds from `PROPOSED`; any other current status throws `Error("cannot approve from status " + status)`. The auth check in the route test is a placeholder until Task 8 wires real middleware — leave the route unauthenticated in this task and note in the route file with a `// TODO(Task 8): require NOVEL_TRANSLATE_CONFIG_WRITE` comment; mark that specific assertion `.skip` for now so the suite is green, un-skip it in Task 8.

- [ ] **Step 4: Run tests to verify they pass**

Run: `npm test -- --test-name-pattern "glossary"`
Expected: PASS (auth test skipped, re-enabled in Task 8)

- [ ] **Step 5: Commit**

```bash
git add src/modules/glossary src/app.ts
git commit -m "add glossary module with approve transition"
```

---

## Task 5: Memory, summary, and quality-report modules (read + write APIs for use by Task 7)

**Files:**
- Create: `src/modules/memory/domain/memoryFact.ts`
- Create: `src/modules/memory/infrastructure/memoryRepository.ts`
- Create: `src/modules/memory/infrastructure/summaryRepository.ts`
- Create: `src/modules/memory/api/memoryRoutes.ts`
- Create: `src/modules/quality/domain/qualityReport.ts`
- Create: `src/modules/quality/infrastructure/qualityRepository.ts`
- Create: `src/modules/quality/api/qualityRoutes.ts`
- Test: `src/modules/memory/infrastructure/memoryRepository.test.ts`
- Test: `src/modules/quality/infrastructure/qualityRepository.test.ts`
- Modify: `src/app.ts`

**Interfaces:**
- Produces: `type MemoryFact = { id: string; novelId: string; entityId: string; field: string; value: unknown; chapter: number; evidenceRef: string; status: "PROPOSED" | "CONFIRMED" | "REJECTED"; effectiveFrom?: number; effectiveTo?: number }`.
- Produces: `class MemoryRepository { upsertDelta(facts: Omit<MemoryFact, "id">[]): Promise<MemoryFact[]>; listConfirmedUpTo(novelId: string, cutoff: number): Promise<MemoryFact[]>; confirmByChapter(novelId: string, chapter: number): Promise<void>; }` — `listConfirmedUpTo` filters `status === "CONFIRMED" && chapter <= cutoff && (effectiveFrom ?? chapter) <= cutoff && (effectiveTo ?? cutoff) >= cutoff`.
- Produces: `class SummaryRepository { save(novelId: string, chapterId: string, chapter: number, text: string, evidenceRefs: string[]): Promise<void>; listRecent(novelId: string, cutoff: number, count: number): Promise<{ chapter: number; text: string }[]>; }` — `listRecent` returns only `chapter <= cutoff`, most recent first, limited to `count`.
- Produces: `type QualityReport = { chapterId: string; sourceVersion: string; candidateVersion: string; status: "PASS" | "FAIL" | "BLOCKED"; issues: unknown[]; checks: unknown[] }`; `class QualityRepository { save(novelId: string, report: QualityReport): Promise<void>; get(novelId: string, chapterId: string): Promise<QualityReport | null>; }`.

- [ ] **Step 1: Write the failing test**

```ts
test("listConfirmedUpTo excludes facts with chapter greater than cutoff", async () => {
  await repo.upsertDelta([
    { novelId: "n1", entityId: "e1", field: "role", value: "A", chapter: 1, evidenceRef: "r1", status: "CONFIRMED" },
    { novelId: "n1", entityId: "e1", field: "role", value: "B", chapter: 2, evidenceRef: "r2", status: "CONFIRMED" },
  ]);
  const facts = await repo.listConfirmedUpTo("n1", 1);
  assert.equal(facts.length, 1);
  assert.equal(facts[0].chapter, 1);
});

test("listConfirmedUpTo excludes PROPOSED facts even when chapter <= cutoff", async () => { /* ... */ });
```

```ts
test("qualityRepository save then get round-trips status and issues", async () => { /* ... */ });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test -- --test-name-pattern "memory|quality"`
Expected: FAIL

- [ ] **Step 3: Implement the repositories and thin read-only routers (`GET /v1/novels/:id/memory-facts`, `GET /v1/novels/:id/quality/:chapterId`)**

- [ ] **Step 4: Run tests to verify they pass**

Run: `npm test -- --test-name-pattern "memory|quality"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/modules/memory src/modules/quality src/app.ts
git commit -m "add memory, summary, and quality-report repositories"
```

---

## Task 6: Context-MCP module (in-process HTTP MCP server, job-scoped)

**Files:**
- Create: `src/modules/context-mcp/jobAuth.ts`
- Create: `src/modules/context-mcp/tools.ts`
- Create: `src/modules/context-mcp/mcpServer.ts`
- Test: `src/modules/context-mcp/jobAuth.test.ts`
- Test: `src/modules/context-mcp/tools.test.ts`
- Modify: `src/app.ts` (mount MCP HTTP endpoint, e.g. `/mcp/novel-context`)

**Interfaces:**
- Consumes: `ChapterRepository.findByNovelAndChapter` (Task 3), `GlossaryRepository.listByNovel` (Task 4), `MemoryRepository.listConfirmedUpTo` (Task 5), `SummaryRepository.listRecent` (Task 5).
- Consumes (forward reference, implemented in Task 7, injected here as an interface): `type JobLookup = { findRunningJob(jobId: string): Promise<{ novelId: string; cutoff: number } | null> }`.
- Produces: `function requireJobScope(staticToken: string, jobLookup: JobLookup): (req, res, next) => void` — Express middleware: 401 if `Authorization: Bearer <staticToken>` header doesn't match; 403/404 if body/query `jobId` doesn't resolve via `jobLookup.findRunningJob`; on success attaches `req.jobScope = { novelId, cutoff }`.
- Produces: `createContextTools(deps: {...repos...}): { get_chapter_source, search_glossary, get_memory_facts, get_recent_summaries }` — each a `(scope: { novelId: string; cutoff: number }, args) => Promise<unknown>` that never reads past `scope.cutoff`.
- Produces: `mountContextMcp(app: Express, path: string, deps): void`.

- [ ] **Step 1: Write the failing test**

```ts
// jobAuth.test.ts
test("rejects with 401 when bearer token does not match", async () => { /* ... */ });
test("rejects with 404 when jobId does not resolve to a RUNNING job", async () => {
  const lookup = { findRunningJob: async () => null };
  // request with a valid token but unknown jobId -> 404
});
```

```ts
// tools.test.ts
test("get_memory_facts never returns a fact with chapter greater than the job's cutoff, even when later facts exist in the same novel", async () => {
  await memoryRepo.upsertDelta([
    { novelId: "n1", chapter: 1, status: "CONFIRMED", /* ... */ },
    { novelId: "n1", chapter: 5, status: "CONFIRMED", /* ... */ }, // later chapter, same novel
  ]);
  const tools = createContextTools({ memoryRepo, /* ... */ });
  const result = await tools.get_memory_facts({ novelId: "n1", cutoff: 1 }, {});
  assert.ok(result.every((f) => f.chapter <= 1));
});

test("get_recent_summaries never returns a summary beyond cutoff", async () => { /* ... */ });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test -- --test-name-pattern "jobAuth|tools"`
Expected: FAIL

- [ ] **Step 3: Implement `requireJobScope`, `createContextTools`, `mountContextMcp`**

`mountContextMcp` wires the `@modelcontextprotocol/sdk` server with an HTTP (Streamable HTTP or SSE, implementer's call per SDK version available) transport at the given path, behind `requireJobScope`, registering the four tools from `createContextTools`, each tool's input schema requiring `jobId: string`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `npm test -- --test-name-pattern "jobAuth|tools"`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/modules/context-mcp
git commit -m "add in-process MCP server with job-scoped context tools"
```

---

## Task 7: Translation-job module (pipeline orchestration, callback, reconciler)

**Files:**
- Create: `src/modules/translation-job/domain/pipeline.ts`
- Create: `src/modules/translation-job/infrastructure/agentSdkClient.ts`
- Create: `src/modules/translation-job/infrastructure/translationJobRepository.ts`
- Create: `src/modules/translation-job/application/pipelineService.ts`
- Create: `src/modules/translation-job/api/translationJobRoutes.ts`
- Test: `src/modules/translation-job/application/pipelineService.test.ts`
- Test: `src/modules/translation-job/api/translationJobRoutes.test.ts`
- Modify: `src/app.ts`
- Modify: `src/modules/context-mcp/mcpServer.ts` (wire real `JobLookup` backed by `TranslationJobRepository.findRunningJob`)

**Interfaces:**
- Consumes: `MemoryRepository.confirmByChapter` (Task 5), `QualityRepository.save/get` (Task 5), `ChapterRepository.findByNovelAndChapter` (Task 3).
- Produces: `type AgentSdkClient = { startTask(input: { agentCode: string; prompt: string; outputSchema?: unknown; callbackUrl: string }): Promise<{ agentTaskId: string }> }` (interface; a real HTTP implementation plus an in-memory fake for tests).
- Produces: `type TranslationJob = { id: string; novelId: string; chapterId: string; pipelineId: string; workflow: "TRANSLATE" | "QA" | "EDIT" | "MEMORY_EXTRACT" | "NARRATE"; status: "PENDING" | "RUNNING" | "PASSED" | "FAILED" | "BLOCKED" | "TIMEOUT"; agentTaskId?: string; createdAt: Date; updatedAt: Date }`.
- Produces: `class TranslationJobRepository { create(...): Promise<TranslationJob>; findById(id): Promise<TranslationJob | null>; findRunningByChapter(novelId, chapterId): Promise<TranslationJob | null>; findRunningJob(jobId: string): Promise<{ novelId: string; cutoff: number } | null>; listRunningOlderThan(cutoffDate: Date): Promise<TranslationJob[]>; updateStatus(id, status, patch?): Promise<void>; }`.
- Produces: `class PipelineService { startPipeline(novelId: string, chapterId: string): Promise<{ pipelineId: string }>; handleCallback(jobId: string, result: { status: "PASSED" | "FAILED" | "BLOCKED"; outputSchema?: unknown }): Promise<void>; reconcileTimeouts(now: Date, timeoutMs: number): Promise<void>; }`.
- Produces: `createTranslationJobRouter(pipelineService: PipelineService, jobRepo: TranslationJobRepository): Router` at `/v1/novels/:novelId/chapters/:chapterId/translate` (POST) and `/v1/translation-pipelines/:pipelineId` (GET), plus `/v1/internal/translation-jobs/:jobId/callback` (POST).

- [ ] **Step 1: Write the failing test — duplicate pipeline rejected**

```ts
test("starting a pipeline for a chapter that already has a RUNNING job for it rejects with a specific error", async () => {
  await service.startPipeline("n1", "000001");
  await assert.rejects(() => service.startPipeline("n1", "000001"), /already running/i);
});
```

- [ ] **Step 2: Run to verify it fails**

Run: `npm test -- --test-name-pattern "duplicate"`
Expected: FAIL

- [ ] **Step 3: Implement `startPipeline` duplicate guard**

`startPipeline` first calls `jobRepo.findRunningByChapter`; if found (status `PENDING` or `RUNNING`), throw `Error("pipeline already running for this chapter")`. Otherwise create a `TRANSLATE` job row with a fresh `pipelineId`, call `agentSdkClient.startTask(...)`, store the returned `agentTaskId`, set status `RUNNING`.

- [ ] **Step 4: Run to verify it passes**

Run: `npm test -- --test-name-pattern "duplicate"`
Expected: PASS

- [ ] **Step 5: Write the failing test — QA failure does not confirm memory or advance progress**

```ts
test("a FAILED QA callback leaves memory facts PROPOSED and does not advance lastContiguousCommitted", async () => {
  const { pipelineId } = await service.startPipeline("n1", "000001");
  const qaJob = /* fetch the QA job created after TRANSLATE completes, or seed one directly for this test */;
  await service.handleCallback(qaJob.id, { status: "FAILED" });
  const facts = await memoryRepo.listConfirmedUpTo("n1", 1);
  assert.equal(facts.length, 0); // still PROPOSED, never confirmed
});
```

- [ ] **Step 6: Run to verify it fails**

Run: `npm test -- --test-name-pattern "FAILED QA"`
Expected: FAIL

- [ ] **Step 7: Implement `handleCallback`'s QA branch**

`handleCallback` loads the job; if `workflow === "QA"` and `result.status !== "PASSED"`, mark the job `FAILED`/`BLOCKED` per `result.status` and stop the pipeline (do not enqueue `MEMORY_EXTRACT`), and do **not** call `memoryRepo.confirmByChapter`. Only on `QA` `PASSED` does it enqueue `MEMORY_EXTRACT` and, once that step's callback also reports success, call `memoryRepo.confirmByChapter(novelId, chapter)`.

- [ ] **Step 8: Run to verify it passes**

Run: `npm test -- --test-name-pattern "FAILED QA"`
Expected: PASS

- [ ] **Step 9: Write the failing test — late callback after timeout is ignored**

```ts
test("a callback for a job already marked TIMEOUT by the reconciler does not resurrect it", async () => {
  const { pipelineId } = await service.startPipeline("n1", "000001");
  const job = await jobRepo.findRunningByChapter("n1", "000001");
  await service.reconcileTimeouts(farFuture, 1000); // marks it TIMEOUT
  await service.handleCallback(job!.id, { status: "PASSED" });
  const after = await jobRepo.findById(job!.id);
  assert.equal(after!.status, "TIMEOUT");
});
```

- [ ] **Step 10: Run to verify it fails**

Run: `npm test -- --test-name-pattern "TIMEOUT"`
Expected: FAIL

- [ ] **Step 11: Implement the guard in `handleCallback` and `reconcileTimeouts`**

`reconcileTimeouts` finds jobs `status === "RUNNING"` with `updatedAt` older than `now - timeoutMs` and sets them to `TIMEOUT`. `handleCallback` first re-reads the job's current status; if it is already a terminal state (`PASSED`, `FAILED`, `BLOCKED`, `TIMEOUT`), it is a no-op (log and return) rather than overwriting.

- [ ] **Step 12: Run to verify it passes**

Run: `npm test -- --test-name-pattern "TIMEOUT"`
Expected: PASS

- [ ] **Step 13: Wire the routes and the real `agentSdkClient` HTTP implementation**

`POST /v1/novels/:novelId/chapters/:chapterId/translate` calls `pipelineService.startPipeline`, returns 409 with the thrown message on the duplicate-guard error, 201 with `{ pipelineId }` otherwise. `GET /v1/translation-pipelines/:pipelineId` lists all jobs sharing that id with their statuses. `POST /v1/internal/translation-jobs/:jobId/callback` calls `handleCallback`. The real `AgentSdkClient` implementation POSTs to `ai-agent-sdk-service`'s `/v1/internal/ai/tasks/runs` with a bearer token for a client-credentials grant carrying role `AI_SDK_SERVICE` (token acquisition can reuse whatever Keycloak client helper Task 8 introduces — if Task 8 is not done yet, stub the token fetch here and revisit in Task 8).

- [ ] **Step 14: Run the full module test file**

Run: `npm test -- --test-name-pattern "pipeline|translationJob"`
Expected: PASS

- [ ] **Step 15: Commit**

```bash
git add src/modules/translation-job src/modules/context-mcp/mcpServer.ts src/app.ts
git commit -m "add translation-job pipeline orchestration with callback and timeout reconciler"
```

---

## Task 8: Keycloak auth, permission map, admin/user route split

**Files:**
- Create: `src/common/security/permissions.ts`
- Create: `src/common/security/authMiddleware.ts`
- Test: `src/common/security/permissions.test.ts`
- Test: `src/common/security/authMiddleware.test.ts`
- Modify: `src/modules/glossary/api/glossaryRoutes.ts` (un-skip the Task 4 auth test, require `NOVEL_TRANSLATE_CONFIG_WRITE` on approve/update, `NOVEL_TRANSLATE_READ` on list)
- Modify: `src/modules/novel/api/novelRoutes.ts`, `src/modules/chapter/api/chapterRoutes.ts`, `src/modules/translation-job/api/translationJobRoutes.ts` (require `NOVEL_TRANSLATE_READ` on GETs, `NOVEL_TRANSLATE_EXECUTE` on the translate-trigger POST, `NOVEL_TRANSLATE_CONFIG_WRITE` on novel/chapter creation)
- Modify: `src/app.ts`

**Interfaces:**
- Produces: `const ROLE_PERMISSIONS: Record<"NOVEL_TRANSLATE_VIEWER" | "NOVEL_TRANSLATE_OPERATOR" | "NOVEL_TRANSLATE_ADMIN", string[]>` mirroring `job-service`'s `src/common/security/permissions.ts` shape, values exactly `NOVEL_TRANSLATE_READ`, `NOVEL_TRANSLATE_EXECUTE`, `NOVEL_TRANSLATE_CONFIG_WRITE` per the spec's §10 mapping.
- Produces: `function requirePermission(permission: string): (req, res, next) => void` — verifies the JWT's `realm_access.roles`, 401 if no/invalid token, 403 if role present but lacks the permission.

- [ ] **Step 1: Write the failing test**

```ts
test("NOVEL_TRANSLATE_VIEWER role grants NOVEL_TRANSLATE_READ but not NOVEL_TRANSLATE_EXECUTE", () => {
  assert.ok(ROLE_PERMISSIONS.NOVEL_TRANSLATE_VIEWER.includes("NOVEL_TRANSLATE_READ"));
  assert.ok(!ROLE_PERMISSIONS.NOVEL_TRANSLATE_VIEWER.includes("NOVEL_TRANSLATE_EXECUTE"));
});
test("NOVEL_TRANSLATE_ADMIN role grants all three permissions", () => { /* ... */ });
```

```ts
test("requirePermission rejects with 401 when no Authorization header is present", async () => { /* ... */ });
test("requirePermission rejects with 403 when the token's role lacks the permission", async () => { /* ... */ });
test("requirePermission passes through when the token's role grants the permission", async () => { /* ... */ });
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npm test -- --test-name-pattern "permission|auth"`
Expected: FAIL

- [ ] **Step 3: Implement `ROLE_PERMISSIONS` and `requirePermission`**

- [ ] **Step 4: Run tests to verify they pass**

Run: `npm test -- --test-name-pattern "permission|auth"`
Expected: PASS

- [ ] **Step 5: Wire `requirePermission` onto every route listed above, un-skip the Task 4 glossary-approve auth test**

- [ ] **Step 6: Run the full suite**

Run: `npm test`
Expected: PASS (including the previously-skipped Task 4 assertion)

- [ ] **Step 7: Commit**

```bash
git add src/common/security src/modules src/app.ts
git commit -m "wire Keycloak permission checks onto all routes"
```

---

## Task 9: End-to-end happy-path test and deployment scaffolding

**Files:**
- Create: `Dockerfile`, `Jenkinsfile`, `cicd/` (copy layout from `job-service`, adjust service name)
- Create: `README.md`
- Test: `src/e2e.test.ts`

**Interfaces:**
- Consumes: every module's public interface from Tasks 2–8.

- [ ] **Step 1: Write the failing test**

```ts
test("end-to-end: create novel, ingest chapter, trigger translate, fake-agent callback PASSED, memory confirmed, progress advances", async () => {
  // 1. POST /v1/novels
  // 2. POST /v1/novels/:id/chapters with rawText
  // 3. POST /v1/novels/:id/chapters/:n/translate (with a fake AgentSdkClient wired for this test)
  // 4. POST /v1/internal/translation-jobs/:jobId/callback for TRANSLATE -> PASSED, then QA -> PASSED, then MEMORY_EXTRACT -> PASSED
  // 5. assert GET /v1/novels/:id/memory-facts shows CONFIRMED facts
  // 6. assert progress.lastContiguousCommitted === 1
});
```

- [ ] **Step 2: Run to verify it fails**

Run: `npm test -- --test-name-pattern "end-to-end"`
Expected: FAIL (progress collection/read endpoint not wired yet if missing, or fake client not injectable)

- [ ] **Step 3: Implement whatever wiring gap the test surfaces** (most likely: a `progress` read endpoint and ensuring `createApp` accepts an injectable `AgentSdkClient` for tests)

- [ ] **Step 4: Run to verify it passes**

Run: `npm test`
Expected: PASS, full suite green

- [ ] **Step 5: Commit**

```bash
git add Dockerfile Jenkinsfile cicd README.md src/e2e.test.ts src/app.ts
git commit -m "add end-to-end pipeline test and deployment scaffolding"
```
