# Tách flow ghi nhớ — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Lượt ghi nhớ chạy flow riêng `translation.memory`, do job `MEMORY` trong hàng đợi gọi.

**Architecture:** ai-agent-mcrs seed thêm flow thứ hai; novel-translate chọn flow theo loại lượt và luôn xếp job ghi nhớ sau bản dịch được chấp nhận; phiên bản mới của `translation.chapter` được publish tay khi triển khai.

**Spec:** `docs/superpowers/specs/2026-12-31-split-memory-flow-design.md`

## Global Constraints
- Nhánh `feature/20261231_tach_flow_ghi_nho`; ai-agent-mcrs tách từ `feature/20261230_huy_luot_chay`, novel-translate-service từ `feature/20261231_ten_luot_chay`.
- Khoá flow: `translation.memory`, tên "Ghi nhớ ngữ cảnh". Biến môi trường `NOVEL_TRANSLATE_MEMORY_WORKFLOW_CODE`, mặc định `translation.memory`.
- TDD. Rule trong `docs/standards/rules/`.

## Review Focus
1. Bản dịch đạt trên flow mới (không có bước ghi nhớ) bị đánh dấu đã ghi nhớ mà không trích gì → phải xếp job.
2. Duyệt tay bản dịch như trên → phải xếp job.
3. Lượt cũ còn bước `terms` → ghi nhớ tại chỗ, không xếp job thừa.
4. Màn danh sách chương không được báo đã ghi nhớ khi job còn chờ.
5. Flow mcrs đã bị sửa tay (bản publish không phải seed) không bị seeder đè.

### Task 1: ai-agent-mcrs — `modules.workflow.application`
**Files:** `FlowSeeder.java`, `resources/flows/translation.memory.bpmn` (mới), `resources/flows/translation.chapter.bpmn`; test `FlowSeederTest`, `WorkflowEndToEndTest`.
**Produces:** flow `translation.memory` v1 được publish khi khởi động.
- [ ] Test fail: `seedsAndPublishesTheMemoryFlow`; `memoryFlowPublishesWithTheTranslationBlockCatalog` (bắt đầu `terms`, kết thúc `done`, boundary chờ model); `handPublishedChapterFlowIsLeftAlone`; `chapterSeedHasNoMemoryBlocks`.
- [ ] Cài đặt: seeder chạy cho danh sách (key, tên, resource, startGives, endNeeds); memory: startGives `["translation"]`, endNeeds `[]` nếu validator cho phép.
- [ ] `mvn -o test` PASS; commit.

### Task 2: novel-translate-service — `modules.{workflow-provider,translation-job,work-queue,admin-view}`
**Produces:** `RunLifecycleService` chọn `memoryWorkflowKey` cho `REMEMBER`, `startAt: []`.
- [ ] Test fail:
  - `remember_run_starts_the_memory_flow`
  - `done_run_without_memory_blocks_does_not_confirm_memory`
  - `done_run_with_terms_block_still_confirms` (lượt cũ)
  - `finished_translate_or_resend_item_queues_memory_once_when_not_remembered` (dịch tay và cả lô)
  - `approve_after_run_without_memory_blocks_queues_memory`
  - `chapter_status_waits_for_memory` (admin view)
- [ ] Cài đặt: chỉ xác nhận ghi nhớ khi `run.blocks` có khối ghi nhớ không bị bỏ qua; bỏ nhánh "không có khối ghi nhớ thì coi như xong" trong `approve` (flow ghi nhớ rỗng đã được xử lý bởi `NO_START_BLOCK`); thêm env vào `config/env.ts`, `app.ts`, `cicd/k8s/config.env`, README. Giữ `skipBlocks` của dịch cả lô để còn đúng khi bản 3 đang publish.
- [ ] `npm test`, `npm run build` PASS; commit.

## Triển khai (cần duyệt riêng), đúng thứ tự
1. ai-agent-mcrs (có `translation.memory`). Flow này publish lúc khởi động, cần novel-translate đang chạy để lấy danh mục khối; kiểm tra đã có phiên bản 1 rồi mới sang bước 2.
2. novel-translate-service (vẫn chạy đúng với bản 3).
3. Publish bản 4 của `translation.chapter`: bản 3 bỏ bước `terms`, `stylePass` nối thẳng `end`.
Đảo bước 2 và 3 sẽ đánh dấu chương đã ghi nhớ mà không trích gì.

## Đối chiếu checklist review
Đúng module; test cho domain và service; không thêm quyền hay API mới; cấu hình nằm trong `config.env`, không có secret.
