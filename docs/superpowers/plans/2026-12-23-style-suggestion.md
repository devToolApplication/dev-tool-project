# AI gợi ý văn phong Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Một nút để AI gợi ý văn phong của truyện từ các chương đã dịch; người duyệt bấm Áp dụng thì các chương sau dùng.

**Architecture:** Gợi ý là một việc riêng (collection `styleDrafts`, callback riêng), không phải job dịch, nên không đụng trạng thái chương. Service tự chọn cặp câu gốc và bản dịch đưa vào prompt. Văn phong đã áp dụng nằm cùng document `styleGuides` và đi vào prompt `TRANSLATE`/`EDIT`/`QA`.

**Tech Stack:** Node 24, Express 5, Zod 4, MongoDB (service); Angular + shared UI (web); skill markdown (agent).

**Spec:** `docs/superpowers/specs/2026-12-23-novel-style-approval-design.md`

## Global Constraints

- Nhánh `feature/20261223_style_suggestion` ở cả ba repo. Không push `master` (translate-service tự deploy từ `master`).
- Dịch không bị chặn. Chương đã dịch không tự đổi.
- Gợi ý là nháp; chỉ `apply` mới đổi việc dịch. Ô `by: "PERSON"` được giữ trong nháp.
- Backend theo `docs/standards/rules/backend-nodejs-coding-rules.md`: module `api/application/domain/infrastructure`, `domain` không import Express/Mongo, lỗi dùng exception của core.
- Frontend theo `docs/standards/rules/fe-code-structure-rules.md`: chỉ shared UI, i18n `vi` và `en`, có `.spec.ts`.
- `guide` tối đa 4000 ký tự; mỗi ô văn phong tối đa 2000 (như hiện tại); tối đa 6 câu mẫu.
- Thứ tự deploy: agent, service, web.

## Review Focus

1. Truyện chưa dịch chương nào: gợi ý vẫn chạy bằng câu gốc chương đầu (test ở Task 2).
2. Agent không gọi lại: nháp `RUNNING` quá 30 phút hiện là lỗi và bấm lại được (Task 2).
3. Callback cũ tới sau khi đã bấm gợi ý lại: bị bỏ qua, không đè nháp mới (Task 2).
4. Kết quả thiếu `guide` hoặc sai dạng: nháp `FAILED`, văn phong đang dùng không đổi (Task 2).
5. Người đang sửa nháp thì web không được tải đè chữ đang gõ (Task 4).

---

## Task 1: Luật viết cứng và workflow STYLE (`ai-agent-sdk-service`)

**Files:**
- Modify: `.agents/skills/novel-translation/SKILL.md`, `references/translation.md`, `references/quality.md`
- Modify: `agent-home/agents/novel-translation-agent/AGENTS.md`
- Test: `src/modules/agent-catalog/novelTranslationSkill.test.ts`

**Produces:** workflow `STYLE`. Prompt có `segments` (`{segmentId, source, translation?}[]`), `styleGuide`, `genre`, `currentGuide`, `feedback`. Trả `{ guide, styleGuide: {hanViet, narratorAddress, innerVoice, systemMessage, units, tone}, samples: [{segmentId, source, translation}] }`.

- [ ] **Step 1: Test thất bại**

```ts
test("STYLE is documented and the shared rules carry no genre example", () => {
  const skill = readFileSync(".agents/skills/novel-translation/SKILL.md", "utf8");
  assert.match(skill, /## Workflow: STYLE/);
  for (const path of [".agents/skills/novel-translation/references/translation.md", "agent-home/agents/novel-translation-agent/AGENTS.md"]) {
    const text = readFileSync(path, "utf8");
    assert.ok(!/怪物|刷新|游戏|tiếng lóng trong game/.test(text), path);
    assert.match(text, /guide/);
  }
});
```

- [ ] **Step 2:** `node --test --import tsx src/modules/agent-catalog/novelTranslationSkill.test.ts` → FAIL.
- [ ] **Step 3: Sửa skill**
  - `SKILL.md`: thêm `## Workflow: STYLE`: không gọi tool nào, mọi thứ ở trong prompt; `guide` viết bằng tiếng Việt, nêu thể loại, giọng kể, mức Hán Việt, xưng hô, độ dài câu, điều nên tránh; `samples` 4–6 câu lấy từ `segments`, ưu tiên có lời thoại, `translation` viết theo `guide`; `feedback` là yêu cầu bắt buộc. Phần "Context in the task prompt" thêm `guide`, `samples` (ví dụ giọng văn đã được người duyệt).
  - `AGENTS.md` giữ luật chung: đủ ý, câu tự nhiên, không gộp/tách, một cách xưng trong một giọng, 7 dấu hiệu. Bỏ bảng ví dụ và "tiếng lóng trong game". Dấu hiệu 6 đổi thành "Mức Hán Việt trái với `guide` hoặc `styleGuide.hanViet`". Thêm: "Có `guide` thì theo giọng của `guide` và `samples`; trái `guide` rõ ràng là `MAJOR`". Liệt kê `STYLE` trong Mission.
  - `translation.md`, `quality.md`: thay bảng và danh sách trùng bằng một dòng trỏ về `AGENTS.md`, nhắc `guide`.
- [ ] **Step 4:** `npm test` → PASS.
- [ ] **Step 5:** Commit `novel agent: STYLE workflow, genre-neutral shared rules`.

## Task 2: Gợi ý văn phong (`novel-translate-service`, `src/modules/style-guide/`)

**Files:**
- Create: `domain/styleSample.ts` (+ test), `domain/styleDraft.ts`, `infrastructure/styleDraftRepository.ts`, `application/styleSuggestionService.ts` (+ test), `api/styleSuggestionRoutes.ts` (+ test)
- Modify: `src/app.ts` (route theo truyện, callback vào `publicRoutes` cạnh `addAgentCallbackRoute`)

**Produces:**

```ts
// domain/styleSample.ts
export type SamplePair = { segmentId: string; source: string; translation?: string }; // segmentId = "<chapterId>#<id>"
export function spreadPick<T>(items: T[], count: number): T[];
export function samplePairs(chapters: { chapterId: string; source: Segment[]; translation?: Segment[] }[]): SamplePair[]; // ≤12 cặp mỗi chương, tổng source+translation ≤12000 ký tự

// domain/styleDraft.ts
export type StyleSample = { segmentId: string; source: string; current?: string; translation: string };
export type StyleDraft = {
  novelId: string; id: string; status: "RUNNING" | "READY" | "FAILED";
  guide: string; styleGuide: Partial<Record<StyleField, string>>; samples: StyleSample[];
  pairs: SamplePair[]; feedback?: string; error?: string; createdAt: Date;
};

// application/styleSuggestionService.ts
start(novelId: string, feedback?: string): Promise<StyleDraft>; // ConflictException khi đang RUNNING hoặc truyện chưa có chương
get(novelId: string): Promise<(StyleDraft & { translatedChapters: number }) | { translatedChapters: number }>;
handleCallback(draftId: string, callback: AgentCallback): Promise<void>;
```

API (dưới `/v1/novels/:novelId/style-guide`): `GET /suggestion` (`NOVEL_TRANSLATE_READ`), `POST /suggestion` body `{ feedback?: string ≤2000 }` → 201 (`NOVEL_TRANSLATE_CONFIG_WRITE`). Không trả `pairs`. Callback: `POST /v1/public/style-drafts/:draftId/callback`.

- [ ] **Step 1: Test `styleSample`**

```ts
assert.deepEqual(spreadPick([1,2,3,4,5,6,7,8,9], 5), [1,3,5,7,9]);
assert.deepEqual(spreadPick([1,2], 5), [1,2]);
// một chương 30 segment → 12 cặp, segmentId "000001#<id>", giữ translation theo id
// chương không có translation → cặp chỉ có source
// tổng ký tự không quá 12000
```

- [ ] **Step 2:** `npm test` → FAIL; viết `styleSample.ts`; → PASS.
- [ ] **Step 3: Test service** (Mongo test server, agent client giả ghi lại input):
  - chưa dịch chương nào → prompt `workflow:"STYLE"`, `segments` từ chương vị trí nhỏ nhất, không có `translation`, `translatedChapters === 0`;
  - 8 chương đã dịch → cặp đến từ 5 chương rải đều, `translation` là bản `findForChapter` (ưu tiên bản đã duyệt);
  - callback `COMPLETED` hợp lệ → `READY`, `samples[].current` lấy từ `pairs`, ô `PERSON` trong nháp giữ giá trị người nhập;
  - `result` thiếu `guide` → `FAILED`, `styleGuides` không đổi;
  - callback của nháp đã bị thay → bỏ qua;
  - `RUNNING` hơn 30 phút → `get` trả `FAILED`, `start` chạy lại được;
  - `startTask` ném lỗi → `FAILED` và ném lại.
- [ ] **Step 4:** Implement. Một truyện một nháp (upsert theo `novelId`, `id` mới mỗi lần). Kết quả kiểm bằng Zod: `guide` 1..4000, `styleGuide` `partialRecord(STYLE_FIELDS)`, `samples` tối đa 6 (cắt phần dư). Input cho agent giống `enqueueStage`: `agentCode`, `model: agentModel`, `outputSchema` đóng (mọi field required, khai ngay trong service), `callbackUrl`, `workingDirectory`, `callbackAuthSecretCode`. Prompt có thêm `replyInstruction`, `replyFormat`, `genre` (tên thể loại của truyện), `currentGuide`, `feedback`.
- [ ] **Step 5: Test route:** VIEWER đọc 200, gợi ý 403; thiếu token 401; ADMIN 201; đang chạy 409; `feedback` 2001 ký tự 400; callback ẩn danh 204, id lạ 404.
- [ ] **Step 6:** `npm test && npm run typecheck && npm run build` → PASS. Commit `feat: AI style suggestion for a novel`.

## Task 3: Áp dụng và đưa vào prompt (`novel-translate-service`)

**Files:**
- Modify: `style-guide/domain/styleGuide.ts`, `style-guide/infrastructure/styleGuideRepository.ts`, `style-guide/api/styleGuideRoutes.ts`, `translation-job/application/pipelineService.ts` (`novelContext`)
- Test: `styleSuggestionRoutes.test.ts`, `pipelineService.test.ts`

**Produces:**

```ts
export type VoiceSample = { source: string; translation: string };
apply(novelId: string, input: { guide: string; styleGuide: Partial<Record<StyleField,string>>; samples: VoiceSample[] }): Promise<void>; // ô có chữ → by "PERSON"; ô trống giữ nguyên
voice(novelId: string): Promise<{ guide?: string; samples?: VoiceSample[] }>;
```

`POST /style-guide/suggestion/apply` (`NOVEL_TRANSLATE_CONFIG_WRITE`), body như `apply`. `GET /style-guide` trả `{ fields, guide, samples }`.

- [ ] **Step 1: Test:** apply rồi `GET` thấy `guide`, `samples`, ô `by: "PERSON"`; `guide` 4001 ký tự hoặc 7 samples → 400; ô trống không xoá giá trị cũ; prompt `TRANSLATE`, `QA`, `EDIT` có `guide` và `samples`; truyện chưa áp dụng thì không có hai field này; prompt `CONTEXT` không đổi.
- [ ] **Step 2:** → FAIL. **Step 3:** implement. **Step 4:** `npm test && npm run typecheck && npm run build` → PASS.
- [ ] **Step 5:** Commit `feat: apply a novel's style and translate with it`.

## Task 4: Tab Văn phong (`dev-tool-web`, `src/app/features/novel-translate/`)

**Files:**
- Create: `components/style-suggestion/style-suggestion.component.{ts,html,spec.ts}`
- Modify: `api/style-guide-api.service.ts` (+ spec), `components/style-tab/style-tab.component.{ts,html}` (nhúng `nt-style-suggestion`, hiện `guide` đang áp dụng, tải lại khi nháp được áp dụng), `novel-translate.module.ts`, `core/i18n/features/novel-translate.i18n.json`

**Consumes:** API của Task 2 và 3.

**Produces:** `StyleGuideApiService.suggestion(novelId)`, `suggest(novelId, feedback)`, `apply(novelId, input)`; component `<nt-style-suggestion [novelId] (applied)>`.

- [ ] **Step 1: Test component:**
  - nút "AI gợi ý văn phong" và số chương đã dịch; không có `CONFIG_WRITE` thì không có nút;
  - `RUNNING` → hiện đang chạy, nút khoá, hỏi lại sau 5 giây (`vi.useFakeTimers`), dừng khi `READY`/`FAILED` hoặc component bị huỷ;
  - `READY` → ô `guide` (`app-input-area`), 6 ô, từng câu mẫu có câu gốc, bản đang dịch, đề xuất sửa được; hỏi lại không đè chữ đang gõ;
  - "Áp dụng" gửi đúng giá trị đã sửa rồi phát `applied`; "Gợi ý lại" gửi `feedback`;
  - `FAILED` → báo lỗi, bấm lại được; lỗi API giữ nguyên chữ.
- [ ] **Step 2:** `npm run test` → FAIL. **Step 3:** implement theo `ContextTab` và `style-tab.component`. **Step 4:** `npm run test && npm run build` → PASS.
- [ ] **Step 5:** Commit `feat: AI style suggestion in the style tab`.

## Task 5: Deploy và thử

- [ ] Hỏi người dùng trước khi deploy.
- [ ] Deploy agent, service, web từ nhánh tính năng; kiểm tra pod mới xếp được lên node (node `dinhlamle-738444` gần hết RAM).
- [ ] Trên một truyện đã dịch: gợi ý, sửa, áp dụng, dịch thêm một chương và đọc lại.

## Đối chiếu checklist review

- [ ] `domain/` không import Express, Mongo, core-client.
- [ ] Route mới có kiểm quyền và test 401/403/2xx; callback ẩn danh giống callback dịch hiện có.
- [ ] Web không import `primeng/*`; chữ hiển thị qua i18n `vi` và `en`.
- [ ] Không commit bí mật; không push `master`.
