# Plan: 20261225-setup-note-delete-envelope — Ghi chú setup

- AC trong thay đổi: AC-NOTE-01, AC-NOTE-02
- Spec liên quan: [discussion.md API-004](../../../../../superpowers/specs/tradebot/trade-bot-mcrs/discussion.md), [rule BE mục 9 và 12](../../../../../standards/rules/be-code-structure-rules.md), [rule Keycloak](../../../../../standards/rules/be-keycloak-authorization-rules.md)
- Ngoài phạm vi: service, repository, quyền, audit, API đọc/sửa, code giao diện, `docs/mcp.md` đang sửa dở trong submodule, plan cũ `2026-12-04-tradebot-p3-ai.md` (bản ghi lịch sử)

## Trước khi duyệt plan

Tạo nhánh trong submodule (câu hỏi Q1 của báo cáo 1-clarify) **trước** `gate.py approve spec`. Đổi nhánh sau đó thì 8 commit của `origin/master` bị tính là "sửa ngoài plan".

## Task

| Task | AC | Việc cần làm | Package / module | File được sửa |
|---|---|---|---|---|
| T1 | AC-NOTE-01, AC-NOTE-02 | `public ApiResponse<Void> delete(String code, String id)`: gọi `commandService.delete` như cũ rồi `return ApiResponse.ok(null)`; bỏ `@ResponseStatus` và import `HttpStatus`, `ResponseStatus`; giữ `@PreAuthorize` | `com.lamld.tradebotmcrs.modules.discussion.api` | `services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/discussion/api/SetupNoteController.java` |
| T2 | AC-NOTE-01 | Trong bản chụp OpenAPI, đổi response của `delete /v1/setups/{code}/notes/{id}` từ `204` sang `200` với schema `ApiResponseVoid` (đã có sẵn), cùng dạng với `DELETE /v1/runs/{id}` | `web/dev-tool-web`, `features/trade-bot/testing/contract` | `web/dev-tool-web/src/app/features/trade-bot/testing/contract/trade-bot-mcrs.openapi.json` |
| T3 | AC-NOTE-01 | AGT-091 bước 4 và AGT-092 bước 2: "204" thành "200, envelope"; dòng "Tự động hoá" của AGT-091: "xoá trả 204" thành "xoá trả 200" | tài liệu test case | `docs/superpowers/test-cases/tradebot/40-ai-job-backend.md` |

## Kiểm thử theo task

- T1: `SetupNoteControllerTest` đổi `isNoContent()` sang 200 kèm kiểm envelope (đỏ trước khi sửa), thêm case lỗi của AC-NOTE-02 (hồi quy, xanh ngay); `SetupNoteCommandServiceTest` cho phần không bị xóa. Lệnh: `mvn test` trong `services/trade-bot-mcrs`.
- T1: E2E thật `web/dev-tool-web/e2e-real/setup-note.api.spec.ts` (xem Q4).
- T2: `npm run test` trong `web/dev-tool-web`.
- T3: không có test.

## Đối chiếu checklist review

Rule BE mục 12, các dòng liên quan:

- [x] Controller chỉ nhận request, gọi một method service, không try/catch (`hasRole` và `current` là lấy danh tính, giữ nguyên).
- [x] Trả `ApiResponse` của core; lỗi đi qua exception chuẩn và `GlobalExceptionHandler` của core.
- [x] Không class mới, không đổi package, domain, port, mapping, dữ liệu.
- [x] Phân quyền giữ nguyên; test controller có 401/403/2xx.
- [ ] `mvn test` pass 100% (bước 4 và 6).
- [ ] UTF-8 không BOM.
