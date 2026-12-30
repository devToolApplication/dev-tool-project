# Two-Stage Review Flow Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Người thực hiện đã chọn: Codex viết code, Claude soát.

**Goal:** Luồng dịch mới: dịch → chấm sát nghĩa (sửa ≤3) → chấm văn (sửa ≤3) → một bước thuật ngữ và tóm tắt; web bỏ mọi chỗ "Ghi nhớ".

**Architecture:** `novel-translate-service` thêm ba khối `meaning`, `style`, `terms` vào danh mục khối, `ai-agent-mcrs` chỉ thêm ba prompt và một file BPMN mẫu (engine đã đếm lượt theo từng gateway). Khối cũ giữ nguyên nên flow bản đang chạy không đổi.

**Tech Stack:** Node TS (translate), Java 21 + Flowable (mcrs), Angular (web).

**Spec:** `docs/superpowers/specs/2026-12-29-two-stage-review-flow-design.md`

## Global Constraints

- Đọc `docs/standards/` và `CLAUDE.md` của service trước khi sửa. FE chỉ dùng `app-*`, mọi chữ qua i18n (vi và en), có `.spec.ts`.
- Nhánh `feature/20261230_two_stage_review` ở cả ba repo, cắt từ `origin/master`. Không push, không merge, không deploy, không phát hành flow.
- Mỗi vòng sửa tối đa 3 lần (`dt:maxRounds="3"`); lần chấm thứ tư chưa đạt thì dừng.
- `BLOCKER`/`MAJOR` thì chưa đạt; chỉ `MINOR` thì đạt.
- Khối `qa`, `context`, `summary`, `relations`, `events` và prompt của chúng giữ nguyên hành vi.
- Tag dữ liệu: `meaning-ok` (cho bởi `meaning`, cần cho `style`); `passed` chỉ do `style`, `qa`, `approve` cho. `translate` thu hồi cả hai; `fix` chỉ thu hồi `passed`.
- Commit kết thúc bằng hai dòng ghi công của phiên; không ghi tên model ở nơi khác.

## Review Focus

1. Chấm nghĩa đạt nhưng chấm văn chưa chạy (lỗi, hết quota, dừng): chương không được coi là đã đạt. (Task 2)
2. Deploy khi một lô song song đang chạy với `skipBlocks` bốn khối cũ: tiến độ ghi nhớ không được nhảy. (Task 3)
3. Người duyệt gửi lại ghi chú: lượt FIX phải vào bước sửa nghĩa trước, và chấm văn không được đánh ghi chú là "chưa theo". (Task 2, Task 4)
4. Báo cáo chấm nghĩa bị đọc làm "lỗi lần trước" của chấm văn, làm lỗi thật bị hạ thành `MINOR`. (Task 2)
5. Chương đã đạt nhưng bước thuật ngữ hỏng: vẫn phải chạy lại được từ màn đọc. (Task 5)

## Review checklist

Cuối đợt đối chiếu mục 12 của `docs/standards/rules/fe-code-structure-rules.md` và checklist trong `backend-nodejs-coding-rules.md`, `be-code-structure-rules.md`.

---

### Task 1: translate — danh mục khối và loại bước mới

**Files:** (repo `novel-translate-service`, `src/modules/`)
- Modify: `workflow-provider/domain/blocks.ts`, `translation-job/domain/pipeline.ts`, `translation-job/domain/outputSchema.ts`, `translation-job/domain/agentResult.ts`
- Test: `workflow-provider/domain/blocks.test.ts`, `translation-job/domain/outputSchema.test.ts`, `agentResult.test.ts`

**Interfaces — Produces:**
- `Workflow` thêm `"MEANING" | "STYLE" | "TERMS"`.
- `pipeline.ts`: `JUDGE_WORKFLOWS = ["QA","MEANING","STYLE"] as const`, `isJudge(w: Workflow): boolean`; `ALL_MEMORY_STEPS = [...MEMORY_STEPS, "TERMS"]`; `MemoryStep` gồm cả `"TERMS"`; `isMemory("TERMS") === true`. `MEMORY_STEPS` giữ bốn bước cũ.
- `blocks.ts`: `MEMORY_BLOCKS = ["context","summary","relations","events","terms"]`; `workflowOf` cho ba khối mới.
- `agentResult.ts`: `termsResult = contextResult.pick({glossaryProposals, suggestions}).extend(summaryResult.shape)`.

Khối mới:

| key | needs | gives | outcomes | vai model | prompt |
|---|---|---|---|---|---|
| `meaning` "Chấm sát nghĩa" | source, translation | — | pass → `meaning-ok`; fail → `review-notes` | review | `translation.meaning` |
| `style` "Chấm văn" | source, translation, meaning-ok | — | pass → `passed`; fail → `review-notes` | review | `translation.style` |
| `terms` "Thuật ngữ và tóm tắt" | passed | `terms` | — | translate | `translation.terms` |

`variables` của `meaning`/`style` giống `qa`; của `terms`: identity + `translation`, `memoryLanguage`, `recordedTerms`, `arcSources`, `schema`. `fix.maxPerFlow = 2`; `revokes` theo Global Constraints.

- [ ] Viết test đỏ: ba khối đúng bảng trên; `fix.maxPerFlow === 2`; `translate.revokes` là `["passed","meaning-ok"]`; `outputSchemaFor("MEANING")` và `("STYLE")` bằng của `QA`; `outputSchemaFor("TERMS")` bắt buộc đúng bốn trường `glossaryProposals, suggestions, summary, arcSummary`, `suggestions` chỉ nhận `type:"TERM"`, `action:"UPDATE"`; `termsResult` từ chối `summary` rỗng; `isMemory("TERMS")`, `isJudge("STYLE")`.
- [ ] `npm test` thấy đỏ, rồi sửa code cho xanh.
- [ ] Commit `feat: add meaning, style and terms blocks`.

### Task 2: translate — chuẩn bị dữ liệu và lưu kết quả

**Files:**
- Modify: `translation-job/application/stageContent.ts`, `workflow-provider/application/blockStepService.ts`, `quality/domain/qualityReport.ts`
- Test: `stageContent.test.ts`, `blockStepService.test.ts`

**Interfaces — Consumes:** Task 1. **Produces:** `QualityReport.stage?: "QA" | "MEANING" | "STYLE"` (thiếu nghĩa là `QA`).

- [ ] Viết test đỏ, mỗi ý một test:
  - `MEANING`/`STYLE` build có `translation`, `noteLanguage: "Vietnamese"`; `prepare` khi chưa có bản dịch trả `STOP`.
  - `MEANING` PASS: lưu report `stage:"MEANING"`, **không** `setStatus(PASSED)`; outcome `pass`. FAIL: `setStatus(REJECTED)`, outcome `fail`.
  - `STYLE` PASS: `setStatus(PASSED)`. FAIL: `REJECTED`.
  - Chỉ `MEANING` và `QA` gọi `noteRepo.judge`; `STYLE` tính verdict với `noteIds = []` (ghi chú không được báo vẫn `pass`).
  - `previousIssues`/`changedSegmentIds` và `settle` chỉ dùng khi `previous.stage` trùng loại bước đang chạy (report `MEANING` rồi chạy `STYLE`: không có `previousIssues`, `MAJOR` giữ nguyên).
  - `editableSegments` của lượt gửi lại: điều kiện "chưa chấm" là không có job nào `isJudge`.
  - `TERMS` build có `translation`, `memoryLanguage`, `recordedTerms` (như `CONTEXT`), `arcSources` ở chương chia hết 20.
  - `TERMS` save: `proposeMissing`; đề xuất `UPDATE` cho thuật ngữ **chưa duyệt lẫn đã duyệt** vào `proposalRepo.suggest`; lưu tóm tắt và tóm tắt hồi; không gọi `styleRepo.addByAi`, `addGenres`, `addressRepo`, `relationRepo`, `memoryRepo`. `CONTEXT` vẫn bỏ thuật ngữ chưa duyệt.
- [ ] `npm test` đỏ → sửa → xanh. Dùng `isJudge` ở mọi chỗ đang so `=== "QA"` trong hai file này.
- [ ] Commit `feat: build and save the meaning, style and terms steps`.

### Task 3: translate — trạng thái lượt, chương và hàng đợi

**Files:**
- Modify: `workflow-provider/application/runLifecycleService.ts`, `workflow-provider/domain/workflowRun.ts`, `admin-view/domain/chapterState.ts`, `admin-view/application/adminViewService.ts`, `review/domain/approval.ts`, `translation-job/application/pipelineService.ts`
- Test: các `.test.ts` cạnh từng file (tạo nếu chưa có)

**Interfaces — Consumes:** `isJudge`, `ALL_MEMORY_STEPS`, `MEMORY_BLOCKS`.

- [ ] Viết test đỏ:
  - `end`: `checked` đúng khi có job `MEANING` hoặc `STYLE` có kết quả.
  - `end`: lượt `TRANSLATE` có `skipBlocks` chứa `context` **hoặc** `terms` thì không `confirmByChapter`/`advanceTo` (gồm lượt cũ chỉ bỏ bốn khối).
  - `queueEnd` và `chapterState`: bước hiện tại `meaning`/`style` trả về `"QA"` (web và hàng đợi không đổi).
  - `memorySteps`: job ghi nhớ mới nhất là `TERMS` thì trả một bước `TERMS` theo trạng thái job; `memoryStatus` thành `DONE` khi job đó `PASSED`. Chuỗi `CONTEXT…EVENTS` cũ không đổi.
  - `flowMemorySteps` nhận khối `terms`.
  - `approve`: run có khối `terms` không bị coi là "flow không có ghi nhớ" (thay mảng viết tay bằng `MEMORY_BLOCKS`).
- [ ] `npm test` đỏ → sửa → xanh; `npm run build`.
- [ ] Commit `feat: track the two review stages and the terms step`.

### Task 4: mcrs — ba prompt và flow mẫu

**Files:** (repo `ai-agent-mcrs`)
- Create: `src/main/resources/prompts/translation.{meaning,style,terms}.md`, `src/test/resources/flows/translation.chapter.two-stage.bpmn`
- Modify: `modules/prompt/application/PromptSeeder.java` (thêm ba key; `Map.of` quá 10 cặp thì dùng `Map.ofEntries`), `prompts/translation.fix.md`
- Test: `PromptSeederTest`, `FlowValidatorTest`, `StartNodeResolverTest`, `FlowEngineTest`
- **Không** sửa `src/main/resources/flows/translation.chapter.bpmn` (tránh tự phát hành lúc deploy).

Nội dung prompt lấy đúng các gạch đầu dòng trong spec: `meaning` = mục "Bước chấm sát nghĩa" + thang mức lỗi của `translation.qa.md`, ghi rõ không bắt lỗi văn, trả JSON của `qa`; `style` = mục "Bước chấm văn" (gồm soát nghĩa của `changedSegmentIds`, không ép `addressRules`), chuyển phần "Xưng hô" và dấu hiệu "nghe như dịch" từ `qa.md`; `terms` = mục "Thuật ngữ và tóm tắt", dùng phần thuật ngữ của `context.md` và toàn bộ `summary.md`, không đề nghị văn phong/thể loại. `fix.md` thêm: sửa văn không được đổi nghĩa.

Flow mẫu: `translate → meaning → gw(pass|blocked|fail)`; `fail → rounds(maxRounds 3) → fix_meaning → meaning`; `pass → style → gw`; `fail → rounds(3) → fix_style → style`; `pass → terms → end`; `over`/`blocked` → end `stop`. Năm loại AI task đều có boundary `ACCOUNT_UNAVAILABLE` nối về một sự kiện `wait` chung như bản đang chạy (bảy boundary). Vẽ đủ `bpmndi` để mở được trên màn thiết kế.

- [ ] Test đỏ: seeder có ba key mới; flow mẫu qua `FlowValidator` không lỗi với danh mục khối giả đúng bảng Task 1; `StartNodeResolver` với `["fix"]` ra `fix_meaning`; với `["context","summary","relations","events","terms"]` ra `terms`; engine chạy flow mẫu: hai vòng đếm riêng (chấm nghĩa fail 3 lần rồi pass, chấm văn vẫn còn đủ 3 lượt), lần fail thứ tư dừng.
- [ ] `mvn test` đỏ → thêm file → xanh.
- [ ] Commit `feat: add two-stage review prompts and sample flow`.

### Task 5: web — bỏ "Ghi nhớ", nhận bước mới

**Files:** (repo `dev-tool-web`, `src/app/features/novel-translate/`)
- Delete: `components/facts-tab/`, `api/memory-api.service.ts` và spec của chúng
- Modify: `novel-translate.module.ts`, `pages/novel-detail/novel-detail.{vm.ts,page.html}`, `panels/chapter-table/*`, `panels/batch-progress/batch-progress.component.ts`, `pages/chapter-reading/panels/reading-toolbar/*`, `models/{pipeline,reading,novel}.model.ts`, `models/chapter-status.mapper.ts`, `src/app/core/i18n/features/novel-translate.i18n.json`

- [ ] Test đỏ:
  - `toDetailTabs` không còn `facts`; `?tab=facts` rơi về tab chương.
  - Bảng chương không còn cột và chấm "Ghi nhớ"; lưới cột còn lại thẳng hàng ở 375px và desktop.
  - Màn đọc không còn menu ghi nhớ; có một nút `novelTranslate.reading.rerunTerms` ("Chạy lại thuật ngữ và tóm tắt" / "Re-run terms and summary") chỉ khi có quyền, chương không đang chạy/chờ và còn bước khác `DONE`; bấm phát `resumeMemory`.
  - `batch-progress`: `MEANING`, `STYLE` hiện như `QA`; `TERMS` như nhóm bước cuối, nhãn "Thuật ngữ và tóm tắt".
- [ ] Sửa, xoá khoá i18n không còn dùng (cả vi, en).
- [ ] `npm run test` và `npm run build` xanh.
- [ ] Commit `feat: remove the memory screens and show the new review steps`.

## Đưa lên (làm sau khi soát, cần người duyệt)

1. Merge và deploy theo thứ tự: mcrs → translate → web.
2. Lưu bản mới của prompt `translation.fix` qua màn sửa prompt (seeder không ghi đè prompt đã có).
3. Trên màn thiết kế, nạp flow mẫu thành nháp, kiểm tra không lỗi, phát hành bản mới.
4. Dịch thử một chương; xem đủ bốn bước và đề xuất thuật ngữ. Hỏng thì phát hành lại bản flow trước.
