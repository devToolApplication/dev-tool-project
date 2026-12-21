# novel-translate FE Feature Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `features/novel-translate/` module to `dev-tool-web` so operators can list novels, ingest/view chapters, trigger translation pipelines and watch their progress, and manage glossary entries — calling `novel-translate-service`'s API from Plan 1 — gated by new `NOVEL_TRANSLATE_*` roles/permissions following the existing `PermissionService` convention.

**Architecture:** Angular feature module mirroring `features/job-scheduler/` (`api/` services, `models/` + mappers, `stores/` signal-based state, `pages/`, routes guarded with `permissionGuard`), registered in `AppFeatureModule`.

**Tech Stack:** Angular 21, RxJS, Vitest + Angular `TestBed` for unit tests, existing `@core/http` helpers (`BaseResponse`, `toPage`, `unwrapData`, `toHttpParams`).

**Spec:** `/tmp/claude-0/s/402708566073/scratchpad/novel-translate-service-design.md` §§9–10 (API and permissions this FE consumes).

## Global Constraints

- New permissions follow the existing naming: `NOVEL_TRANSLATE_READ`, `NOVEL_TRANSLATE_EXECUTE`, `NOVEL_TRANSLATE_CONFIG_WRITE`; new roles `NOVEL_TRANSLATE_VIEWER`/`OPERATOR`/`ADMIN` map to them exactly as VIEWER→READ, OPERATOR→+EXECUTE, ADMIN→+CONFIG_WRITE (spec §10, matching the existing `AI_AGENT_*`/`TRADE_BOT_*` pattern in `permission.service.ts`).
- All API responses from `novel-translate-service` are assumed to arrive already in `BaseResponse<T>` shape (same assumption `job-service`'s API layer makes) — if Plan 1's routes don't actually wrap responses that way, the API service's response-unwrapping call is the one line to change, not the store or page logic.
- No new component library code: build pages from existing `shared/ui` `app-*` components only (per `fe-code-structure-rules.md`, read live by the implementer before writing any page markup — this plan does not duplicate that rulebook).

## Review Focus

- **Triggering translate twice from the UI before the first request resolves.** The translate button must disable itself (or the store must ignore a second call) while a pipeline-start request is in flight for the same chapter, since the backend (Plan 1, Task 7) will reject the second with 409 — the UI should not surface that as an unhandled error toast on a double-click. Covered in Task 2.
- **A user with only `NOVEL_TRANSLATE_VIEWER` must not see the translate button or glossary-approve action, even if they reach the page directly.** Route-level guard stops navigation, but an operator sharing a session/role could still see an action button rendered client-side if the page doesn't also check the permission before showing it. Covered in Task 4.
- **Polling a pipeline that reaches a terminal state must stop polling.** An interval-based poll that never clears on `PASSED`/`FAILED`/`BLOCKED`/`TIMEOUT` leaks requests indefinitely. Covered in Task 2.

---

## Task 1: Novel and chapter API + models

**Files:**
- Create: `src/app/features/novel-translate/models/novel.model.ts`
- Create: `src/app/features/novel-translate/models/novel.mapper.ts`
- Create: `src/app/features/novel-translate/api/novels-api.service.ts`
- Test: `src/app/features/novel-translate/api/novels-api.service.spec.ts`

**Interfaces:**
- Produces: `interface NovelRow { id: string; title: string; sourceLanguage: string; targetLanguage: string; genre: string; chapterCount: number; rightsStatus: string }`.
- Produces: `interface ChapterRow { novelId: string; chapterId: string; title: string; segmentCount: number }`.
- Produces: `class NovelsApiService { list(): Observable<NovelRow[]>; get(id: string): Observable<NovelRow>; create(input: Partial<NovelRow>): Observable<NovelRow>; listChapters(novelId: string): Observable<ChapterRow[]>; createChapter(novelId: string, input: { title: string; rawText?: string; segments?: { id: string; text: string }[] }): Observable<ChapterRow>; }`.

- [ ] **Step 1: Write the failing test**

```ts
import { TestBed } from '@angular/core/testing';
import { HttpClientTestingModule, HttpTestingController } from '@angular/common/http/testing';
import { describe, expect, it } from 'vitest';
import { NovelsApiService } from './novels-api.service';

describe('NovelsApiService', () => {
  it('list() GETs the novels base url and maps rows', () => {
    TestBed.configureTestingModule({ imports: [HttpClientTestingModule], providers: [NovelsApiService] });
    const service = TestBed.inject(NovelsApiService);
    const http = TestBed.inject(HttpTestingController);
    let result: unknown;
    service.list().subscribe((r) => (result = r));
    const req = http.expectOne((r) => r.url.endsWith('/novels'));
    req.flush({ data: [{ id: 'n1', title: 'T', sourceLanguage: 'zh-CN', targetLanguage: 'vi', genre: 'scifi', chapterCount: 2, rights: { status: 'UNKNOWN' } }] });
    expect((result as NovelRow[])[0].id).toBe('n1');
    expect((result as NovelRow[])[0].rightsStatus).toBe('UNKNOWN');
    http.verify();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npm run test -- novels-api.service.spec.ts`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement `novel.model.ts`, `novel.mapper.ts`, `novels-api.service.ts`**

Base URL `${environment.apiUrl.novelTranslateUrl}/novels` (add `novelTranslateUrl` to `src/enviroment/environment.ts` and its prod/other variants, pointing at `novel-translate-service`'s deployed base path). Follow `ServiceTargetsApiService`'s pattern exactly: `BaseResponse<T>` + `unwrapData`.

- [ ] **Step 4: Run test to verify it passes**

Run: `npm run test -- novels-api.service.spec.ts`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/app/features/novel-translate/models src/app/features/novel-translate/api/novels-api.service.ts src/app/features/novel-translate/api/novels-api.service.spec.ts src/enviroment
git commit -m "add novel-translate API service for novels and chapters"
```

---

## Task 2: Translation pipeline API + store (trigger, poll, stop-on-terminal)

**Files:**
- Create: `src/app/features/novel-translate/models/pipeline.model.ts`
- Create: `src/app/features/novel-translate/api/translation-pipeline-api.service.ts`
- Create: `src/app/features/novel-translate/stores/translation-pipeline.store.ts`
- Test: `src/app/features/novel-translate/api/translation-pipeline-api.service.spec.ts`
- Test: `src/app/features/novel-translate/stores/translation-pipeline.store.spec.ts`

**Interfaces:**
- Produces: `interface PipelineJob { workflow: 'TRANSLATE' | 'QA' | 'EDIT' | 'MEMORY_EXTRACT' | 'NARRATE'; status: 'PENDING' | 'RUNNING' | 'PASSED' | 'FAILED' | 'BLOCKED' | 'TIMEOUT' }`; `interface PipelineStatus { pipelineId: string; jobs: PipelineJob[] }`.
- Produces: `class TranslationPipelineApiService { translate(novelId: string, chapterId: string): Observable<{ pipelineId: string }>; getStatus(pipelineId: string): Observable<PipelineStatus>; }`.
- Produces: `class TranslationPipelineStore { readonly pipeline: Signal<PipelineStatus | null>; readonly isTriggering: Signal<boolean>; readonly error: Signal<string | null>; trigger(novelId: string, chapterId: string): void; stopPolling(): void; }` — `trigger` ignores a second call while `isTriggering()` is true; internally polls `getStatus` every N ms and stops (clears the interval) once the latest status's every job is in a terminal state (`PASSED`/`FAILED`/`BLOCKED`/`TIMEOUT`).

- [ ] **Step 1: Write the failing test — API service**

```ts
it('translate() POSTs to the chapter translate endpoint and returns pipelineId', () => { /* same TestBed pattern as Task 1 */ });
```

- [ ] **Step 2: Run to verify it fails**

Run: `npm run test -- translation-pipeline-api.service.spec.ts`
Expected: FAIL

- [ ] **Step 3: Implement `translation-pipeline-api.service.ts`**

- [ ] **Step 4: Run to verify it passes**

Run: `npm run test -- translation-pipeline-api.service.spec.ts`
Expected: PASS

- [ ] **Step 5: Write the failing test — store ignores a second trigger while one is in flight**

```ts
it('trigger() called twice before the first resolves only issues one HTTP call', () => {
  const translate = vi.fn().mockReturnValue(of({ pipelineId: 'p1' }).pipe(delay(10)));
  const { store } = setup({ translate, getStatus: vi.fn().mockReturnValue(of({ pipelineId: 'p1', jobs: [] })) });
  store.trigger('n1', '000001');
  store.trigger('n1', '000001');
  expect(translate).toHaveBeenCalledTimes(1);
});
```

- [ ] **Step 6: Run to verify it fails**

Run: `npm run test -- translation-pipeline.store.spec.ts`
Expected: FAIL

- [ ] **Step 7: Write the failing test — polling stops on terminal state**

```ts
it('stops polling once every job in the pipeline is terminal', fakeAsync(() => {
  const getStatus = vi.fn()
    .mockReturnValueOnce(of({ pipelineId: 'p1', jobs: [{ workflow: 'TRANSLATE', status: 'RUNNING' }] }))
    .mockReturnValueOnce(of({ pipelineId: 'p1', jobs: [{ workflow: 'TRANSLATE', status: 'PASSED' }] }));
  const { store } = setup({ translate: vi.fn().mockReturnValue(of({ pipelineId: 'p1' })), getStatus });
  store.trigger('n1', '000001');
  tick(POLL_INTERVAL_MS * 3);
  expect(getStatus).toHaveBeenCalledTimes(2); // did not keep polling past the terminal state
  discardPeriodicTasks();
}));
```

- [ ] **Step 8: Run to verify both store tests fail**

Run: `npm run test -- translation-pipeline.store.spec.ts`
Expected: FAIL

- [ ] **Step 9: Implement `TranslationPipelineStore`**

`trigger` short-circuits if `isTriggering()` is already `true`. On success it starts an `interval(POLL_INTERVAL_MS)` subscription calling `getStatus`, writing into the `pipeline` signal, and unsubscribing itself the moment every `PipelineJob.status` is in the terminal set.

- [ ] **Step 10: Run to verify both pass**

Run: `npm run test -- translation-pipeline.store.spec.ts`
Expected: PASS

- [ ] **Step 11: Commit**

```bash
git add src/app/features/novel-translate/models/pipeline.model.ts src/app/features/novel-translate/api/translation-pipeline-api.service.ts src/app/features/novel-translate/api/translation-pipeline-api.service.spec.ts src/app/features/novel-translate/stores/translation-pipeline.store.ts src/app/features/novel-translate/stores/translation-pipeline.store.spec.ts
git commit -m "add translation pipeline trigger-and-poll store"
```

---

## Task 3: Glossary API + store (list, update, approve)

**Files:**
- Create: `src/app/features/novel-translate/models/glossary-entry.model.ts`
- Create: `src/app/features/novel-translate/api/glossary-api.service.ts`
- Create: `src/app/features/novel-translate/stores/glossary.store.ts`
- Test: `src/app/features/novel-translate/api/glossary-api.service.spec.ts`
- Test: `src/app/features/novel-translate/stores/glossary.store.spec.ts`

**Interfaces:**
- Produces: `interface GlossaryEntryRow { id: string; original: string; translated: string; status: 'PROPOSED' | 'APPROVED' | 'LOCKED' | 'DEPRECATED' }`.
- Produces: `class GlossaryApiService { list(novelId: string): Observable<GlossaryEntryRow[]>; update(novelId: string, id: string, translated: string): Observable<GlossaryEntryRow>; approve(novelId: string, id: string): Observable<GlossaryEntryRow>; }`.
- Produces: `class GlossaryStore { readonly rows: Signal<GlossaryEntryRow[]>; readonly error: Signal<string | null>; load(novelId: string): void; approve(novelId: string, id: string): void; }` — on `approve` success, updates just that row's `status` in place (no full reload), matching `ServiceTargetsStore.check`'s "keep rows reference stable except the one touched" behavior.

- [ ] **Step 1: Write the failing test**

```ts
it('approve() updates only the matching row\'s status, leaving the rows array reference otherwise unchanged in content', () => {
  const { store } = setup({ list: vi.fn().mockReturnValue(of([row('g1', 'PROPOSED'), row('g2', 'PROPOSED')])), approve: vi.fn().mockReturnValue(of(row('g1', 'APPROVED'))) });
  store.load('n1');
  store.approve('n1', 'g1');
  expect(store.rows().find((r) => r.id === 'g1')?.status).toBe('APPROVED');
  expect(store.rows().find((r) => r.id === 'g2')?.status).toBe('PROPOSED');
});
```

- [ ] **Step 2: Run to verify it fails**

Run: `npm run test -- glossary.store.spec.ts`
Expected: FAIL

- [ ] **Step 3: Implement `glossary-api.service.ts` and `GlossaryStore`**

- [ ] **Step 4: Run to verify it passes**

Run: `npm run test -- glossary-api.service.spec.ts glossary.store.spec.ts`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/app/features/novel-translate/models/glossary-entry.model.ts src/app/features/novel-translate/api/glossary-api.service.ts src/app/features/novel-translate/api/glossary-api.service.spec.ts src/app/features/novel-translate/stores/glossary.store.ts src/app/features/novel-translate/stores/glossary.store.spec.ts
git commit -m "add glossary list/update/approve store"
```

---

## Task 4: Permissions, routes, pages, and app wiring

**Files:**
- Modify: `src/app/core/auth/permission.service.ts` (add `NOVEL_TRANSLATE_VIEWER`/`OPERATOR`/`ADMIN` to `AppRole`; `NOVEL_TRANSLATE_READ`/`EXECUTE`/`CONFIG_WRITE` to `AppPermission`; three entries in `APP_ROLE_PERMISSIONS`; three entries appended to `DEVELOPER_GROUP_ROLES`)
- Create: `src/app/features/novel-translate/novel-translate.constants.ts`
- Create: `src/app/features/novel-translate/novel-translate.routes.ts`
- Create: `src/app/features/novel-translate/novel-translate.module.ts`
- Create: `src/app/features/novel-translate/pages/novel-list/novel-list.page.ts` (+ `.html`)
- Create: `src/app/features/novel-translate/pages/novel-detail/novel-detail.page.ts` (+ `.html`) — chapter list, translate-trigger button (visible only when `permissionService.has('NOVEL_TRANSLATE_EXECUTE')`), pipeline status
- Create: `src/app/features/novel-translate/pages/glossary/glossary.page.ts` (+ `.html`) — approve action visible only when `permissionService.has('NOVEL_TRANSLATE_CONFIG_WRITE')`
- Modify: `src/app/features/app-feature.module.ts` (register `novel-translate` route, `loadChildren`)
- Test: `src/app/features/novel-translate/novel-translate.routes.spec.ts`
- Test: `src/app/features/novel-translate/pages/novel-detail/novel-detail.page.spec.ts`

**Interfaces:**
- Consumes: `NovelsApiService`/`NovelRow`/`ChapterRow` (Task 1), `TranslationPipelineStore` (Task 2), `GlossaryStore` (Task 3), `PermissionService.has` (existing).

- [ ] **Step 1: Write the failing test — permission map**

```ts
it('NOVEL_TRANSLATE_VIEWER grants only NOVEL_TRANSLATE_READ', () => {
  expect(APP_ROLE_PERMISSIONS.NOVEL_TRANSLATE_VIEWER).toEqual(['ADMIN_OVERVIEW_READ', 'NOVEL_TRANSLATE_READ']);
});
it('NOVEL_TRANSLATE_ADMIN grants read, execute, and config-write', () => {
  expect(APP_ROLE_PERMISSIONS.NOVEL_TRANSLATE_ADMIN).toEqual(
    expect.arrayContaining(['NOVEL_TRANSLATE_READ', 'NOVEL_TRANSLATE_EXECUTE', 'NOVEL_TRANSLATE_CONFIG_WRITE'])
  );
});
```

- [ ] **Step 2: Run to verify it fails**

Run: `npm run test -- permission.service.spec.ts`
Expected: FAIL

- [ ] **Step 3: Add the three roles/permissions to `permission.service.ts`**

- [ ] **Step 4: Run to verify it passes**

Run: `npm run test -- permission.service.spec.ts`
Expected: PASS

- [ ] **Step 5: Write the failing test — route guard**

```ts
// novel-translate.routes.spec.ts, same shape as job-scheduler.routes.spec.ts
it('the chapter-translate action route requires NOVEL_TRANSLATE_EXECUTE', () => {
  const route = novelTranslateRoutes.find((r) => r.path === 'novels/:novelId');
  expect(route?.data?.['permissions']).toContain('NOVEL_TRANSLATE_EXECUTE'); // or split into a separate guarded sub-action per the implementer's routing choice — the permission must be enforced somewhere on this path
});
```

- [ ] **Step 6: Run to verify it fails**

Run: `npm run test -- novel-translate.routes.spec.ts`
Expected: FAIL

- [ ] **Step 7: Write the failing test — translate button hidden for viewer-only permission**

```ts
it('does not render the translate button when the user lacks NOVEL_TRANSLATE_EXECUTE', () => {
  const permissionService = { has: (p: string) => p === 'NOVEL_TRANSLATE_READ' };
  // TestBed setup for NovelDetailPage with permissionService stubbed
  // assert the translate button element is absent from the rendered DOM
});
```

- [ ] **Step 8: Run to verify it fails**

Run: `npm run test -- novel-detail.page.spec.ts`
Expected: FAIL

- [ ] **Step 9: Implement routes, pages, module, and app wiring**

`novel-translate.routes.ts` follows `job-scheduler.routes.ts`'s `guarded(path, permissions, title, component)` helper pattern exactly, with a `NOVEL_TRANSLATE_READ` guard on list/detail routes and `NOVEL_TRANSLATE_EXECUTE`/`NOVEL_TRANSLATE_CONFIG_WRITE` enforced both at the route-data level for the actions that deserve their own route and, for inline buttons within a shared page (translate-trigger, approve), via `*ngIf="permissionService.has('NOVEL_TRANSLATE_EXECUTE')"` in the template — this is what Step 7's test pins. Register the feature in `app-feature.module.ts`'s `FEATURE_ROUTES` the same way `job-scheduler` is registered.

- [ ] **Step 10: Run all new tests to verify they pass**

Run: `npm run test -- novel-translate`
Expected: PASS

- [ ] **Step 11: Run lint and typecheck**

Run: `npm run lint && npm run typecheck`
Expected: PASS

- [ ] **Step 12: Commit**

```bash
git add src/app/core/auth/permission.service.ts src/app/core/auth/permission.service.spec.ts src/app/features/novel-translate src/app/features/app-feature.module.ts
git commit -m "add novel-translate feature routes, pages, and permissions"
```
