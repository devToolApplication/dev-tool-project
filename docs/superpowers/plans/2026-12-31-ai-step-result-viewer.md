# AI Step Result Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (executor: Codex, reviewed by Claude) to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Từ dòng thời gian của một lượt chạy, xem được prompt đã gửi và AI trả gì ở bất kỳ bước AI nào.

**Architecture:** `ai-agent-mcrs` thêm một API đọc task AI của đúng lượt chạy và giữ câu trả lời thô khi task hỏng.
`dev-tool-web` thêm một ngăn xem chung, cộng hai kiểu hiển thị riêng cho bước dịch và bước chấm.

**Tech Stack:** Java 21 / Spring / Mongo; Angular, vitest.

**Spec:** docs/superpowers/specs/2026-12-31-ai-step-result-viewer-design.md

## Global Constraints

- API: `GET /v1/admin/workflow-runs/{runId}/tasks/{taskId}`, quyền `Permissions.CAN_READ`, test 401, 403, 200, 404.
- Chỉ trả task có `callerClient = "workflow"` và `correlationId = runId`; còn lại 404.
- `rawText` cắt ở 200000 ký tự. SDK đã trả `result.execution.finalText`; không sửa SDK.
- BE theo `docs/standards/rules/be-code-structure-rules.md`: module `{api, application, domain, infrastructure}`, DTO là `record`, mapping viết tay, lỗi dùng exception `core-common` + ErrorCode.
- FE theo `docs/standards/rules/fe-code-structure-rules.md`: chỉ dùng shared `app-*` (`app-drawer`, `app-button`, `app-json-viewer`, `app-key-value-list`), không import `primeng/*`, i18n vi + en, responsive.
- TDD; không xoá hay làm yếu test cũ.
- Nhánh `feature/20261231_xem_ket_qua_ai`; không merge, không deploy.

## Review Focus

- Prompt cũ không tách được câu gốc: ngăn xem vẫn mở, hiện kiểu chung, không lỗi.
- Kết quả rất lớn (hàng trăm câu): bảng không treo trình duyệt (phân trang hoặc giới hạn hiển thị 200 dòng, nút xem thêm).
- Mở nhanh hai bước liên tiếp: phản hồi đến muộn của bước trước không đè bước sau.
- `result` chứa HTML hay markdown: hiện dạng chữ, không diễn giải.
- Task do callback SDK đánh hỏng (không qua reconciler) cũng phải giữ `rawText`.

---

### Task 1: Giữ câu trả lời thô (ai-agent-mcrs)

**Package:** `modules/agenttask/{domain,application,infrastructure}`, `integrations/agentsdk`.

**Files:** Modify `AgentTask`, `SdkRunView`, `AgentSdkAdapter`, `AgentTaskReconciler`, `AgentTaskCommandService` (mọi đường đánh hỏng task), `AgentTaskEntity`, `AgentTaskMapper`; tests cạnh từng lớp.

**Produces:** `SdkRunView.rawText(): String` (nullable); `AgentTask.recordRawText(String)`, `AgentTask.rawText()`.

- [ ] Viết test hỏng: adapter đọc `result.execution.finalText` thành `rawText`; reconciler lưu `rawText` khi `FAILED` và khi `COMPLETED` nhưng sai `outputSchema`; chuỗi 200001 ký tự bị cắt còn 200000; mapper giữ trường qua lưu và đọc.
- [ ] `mvn test` thấy các test mới đỏ.
- [ ] Cài đặt; `mvn test` xanh.

### Task 2: API xem task của một lượt (ai-agent-mcrs)

**Package:** `modules/workflow/{api,application}`; đọc task qua `modules/agenttask/application/AgentTaskQueryService`.

**Files:** Modify `WorkflowRunAdminController`, `AgentTaskQueryService`; Create `workflow/api/response/WorkflowTaskResponse.java`, `agenttask/application/AgentTaskDetailView.java`; tests `WorkflowRunAdminControllerTest` và test service.

**Produces:** JSON `data`: `{taskId, status, errorCode, errorMessage, provider, model, createdAt, startedAt, finishedAt, prompt, outputSchema, result, rawText}`.

- [ ] Viết test hỏng: 200 đủ trường; 404 khi task của `correlationId` khác, khi `callerClient` khác `workflow`, khi không có task; 401; 403.
- [ ] `mvn test` thấy đỏ, cài đặt, `mvn test` xanh.

### Task 3: Nút, ngăn xem chung (dev-tool-web)

Làm sau khi nhánh `feature/20261231_loi_ai_ro_rang` của web xong, tạo nhánh mới từ nó (cùng sửa dòng thời gian).

**Files:** Modify `core/integrations/workflow-run-history/{workflow-run-history-api.service.ts,workflow-run-history.dto.ts}`, `features/workflow/pages/run-timeline/` (tab các bước, module), `core/i18n/features/workflow.i18n.json`; Create component `features/workflow/components/ai-result-drawer/` (+ spec).

**Consumes:** API Task 2. **Produces:** `getTask(runId: string, taskId: string)`; `AiResultDrawerComponent` với input `runId`, `taskId`, `title`.

- [ ] Viết test hỏng: nút "Xem kết quả" chỉ có khi note của dòng có `taskId`; bấm mở ngăn và gọi đúng URL; 3 tab "AI trả về", "Đã gửi" (nút sao chép), "JSON gốc"; giá trị đơn thành Trường/Giá trị, mảng object thành bảng, lồng sâu hiện JSON; `result` trống mà có `rawText` thì hiện nguyên văn; đang chạy hiện "AI đang chạy, chưa có kết quả"; 404 hiện "Kết quả đã quá hạn lưu"; phản hồi muộn của task cũ bị bỏ; quá 200 dòng có nút xem thêm.
- [ ] `npm run test` thấy đỏ, cài đặt, `npm run test` xanh, build production đạt.

### Task 4: Hiển thị riêng cho dịch và chấm (dev-tool-web)

**Files:** Create `features/workflow/components/ai-result-drawer/result-views.ts` (+ spec); Modify ngăn xem.

**Produces:** `toResultView(block: string, result: unknown, prompt: string): TranslationView | ReviewView | null` (`null` = dùng kiểu chung).

- [ ] Viết test hỏng: `translate`/`fix` ghép theo `id` với câu gốc lấy từ prompt; `meaning`/`style`/`qa` cho trạng thái đạt/chưa đạt, lỗi xếp `BLOCKER`, `MAJOR`, `MINOR` kèm câu dịch; prompt không tách được thì vẫn trả view không có câu gốc; `result` sai hình thì `null`; khối lạ thì `null`.
- [ ] Đỏ, cài đặt, xanh, build đạt.

## Đối chiếu checklist review

Trước khi báo xong: rà mục 12 của `be-code-structure-rules.md` và checklist của `fe-code-structure-rules.md` trên diff; ghi mục nào không đạt.
