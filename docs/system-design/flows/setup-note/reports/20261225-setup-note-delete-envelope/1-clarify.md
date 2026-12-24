# Bước 1: Làm rõ yêu cầu — Ghi chú setup

- Agent: flow-clarify
- Công cụ / model: claude / claude-sonnet-5-6
- Thay đổi: 20261225-setup-note-delete-envelope
- Vòng: 1
- Ngày: 2026-12-25
- Skill đã dùng: grilling (soạn câu hỏi), writing-plans (cách chia task; định dạng và chỗ lưu theo flow), api-designer (rà hợp đồng; phần RFC 7807/OpenAPI 3.1 không áp dụng vì dự án dùng envelope core). Không dùng gitnexus: phạm vi một method, tìm nơi gọi bằng grep.
- **Kết quả: BLOCKED**
- Bước tiếp theo: chờ người dùng trả lời Q1–Q4 và duyệt AC + plan.

## Tóm tắt

Chưa có luồng nào nên đã tạo mới `flows/setup-note` (mã NOTE) với 2 AC, 1 quyết định đã chốt và plan 3 task. Web hiện tại không phụ thuộc vào 204, nên đổi BE không làm hỏng giao diện và không cần thứ tự deploy.

## Đã làm

| File | Thay đổi |
|---|---|
| `docs/system-design/README.md` | thêm dòng luồng |
| `docs/system-design/flows/setup-note/design.md` | tạo mới |
| `docs/system-design/flows/setup-note/decisions.md` | tạo mới, D-NOTE-001 |
| `docs/system-design/flows/setup-note/testcases.md` | khung rỗng cho bước 2 |
| `.../reports/20261225-setup-note-delete-envelope/plan.md` | tạo mới |

## Bằng chứng

| Lệnh đã chạy | Kết quả thật |
|---|---|
| grep `setup-?note`, `SetupNote` toàn repo | nơi gọi DELETE: chỉ web (`notes-api.service.ts`) và test |
| đọc `web/.../api/notes-api.service.ts:25-27` | `.pipe(map(() => undefined))`: bỏ qua body, 200 hay 204 đều chạy |
| đọc `stores/setup-detail.store.ts:135-140` | chỉ dùng `next`/`error` |
| đọc `testing/mock-db.ts` (DELETE notes), `api-services.spec.ts` | mock và test đã trả/flush envelope, không phụ thuộc 204 |
| đọc `trade-bot-contract.spec.ts` | chỉ so method + path, không so status |
| đọc bản chụp OpenAPI dòng 9776-9779 | còn ghi `204 No Content` (T2) |
| đọc `modules/mcp/api/setup/ListSetupNotesTool.java` | MCP chỉ có GET ghi chú, không có tool xóa |
| đọc `SetupNoteControllerTest.java:92-94` | đang assert `isNoContent()`, sẽ phải đổi ở bước 2 |
| `git diff --stat HEAD origin/master` (submodule BE) | 8 commit không đụng module discussion, không đụng `docs/mcp.md` |

Chưa chạy test nào. `check_flows.py` đã chạy: chỉ báo AC-NOTE-01 và AC-NOTE-02 chưa có testcase (đúng như dự kiến trước bước 2).

## Đối chiếu spec

- `discussion.md` API-004 chỉ liệt kê đường dẫn, **không quy định mã trả về**.
- `specs/tradebot/README.md` mục 2: thành công theo envelope `{traceId, path, status, data}`. Khớp yêu cầu.
- Lệch: test case `40-ai-job-backend.md` AGT-091, AGT-092 và plan P3 `2026-12-04-tradebot-p3-ai.md:137` ghi xóa trả 204 (Q2).

## AC và testcase

| AC | Testcase | Trạng thái | Ghi chú |
|---|---|---|---|
| AC-NOTE-01 | chưa viết | planned | bước 2 |
| AC-NOTE-02 | chưa viết | planned | hồi quy |

## Câu hỏi còn mở và rủi ro

- **Q1 (chặn) Nhánh.** Submodule `services/trade-bot-mcrs` đang ở `master` (chậm 8 commit); rule cấm code trên `master`. Đề xuất: tạo `feature/20261225_setup_note_delete_envelope` từ `origin/master` trong submodule (file `docs/mcp.md` đang sửa dở đi theo, không xung đột) và giữ nguyên nhánh của `web/dev-tool-web` (`feature/20261211_tradebot_review_fixes`, đang có file sửa dở; chỉ sửa bản chụp OpenAPI, vốn không có trên `origin/master`). Repo cha giữ `feature/20261202_tradebot_service`. Cần người dùng đồng ý trước khi tạo, và tạo trước `gate.py approve spec`.
- **Q2 Tài liệu cũ còn ghi 204.** Đề xuất: sửa AGT-091/092 (T3), để nguyên plan P3 vì là bản ghi lịch sử. Spec `discussion.md` không cần sửa.
- **Q3 Bản chụp OpenAPI của web.** Đề xuất: sửa tay đúng một mục (T2). Phương án khác: để lần chụp lại sau (bỏ T2; test vẫn xanh vì không so status).
- **Q4 E2E thật.** `e2e.md` yêu cầu `api-real` khi đổi endpoint. Ghi chú chỉ tạo được bằng cách resolve một thread gắn với run có sẵn; thread tiền tố `e2e-` không xóa được nên sẽ còn lại trong DB local. Đề xuất: chạy trên local, chấp nhận thread sót lại, cần BE + Keycloak + Mongo đang chạy, một run có sẵn và tài khoản OPERATOR. Phương án khác: người dùng cho bỏ E2E, chỉ dùng test MockMvc. Không đề xuất `ui-real` vì không đổi giao diện.
- Rủi ro: client ngoài repo (script gọi tay) kiểm đúng `204` sẽ thấy đổi; trong repo không có.

## Lịch sử các vòng

| Vòng | Ngày | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | 2026-12-25 | BLOCKED | bản nháp AC, plan và 4 câu hỏi |
