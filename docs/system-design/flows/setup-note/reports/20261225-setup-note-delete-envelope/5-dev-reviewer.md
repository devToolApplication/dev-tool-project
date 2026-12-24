# Bước 5: Review dev — setup-note

- Agent: flow-dev-reviewer
- Công cụ / model: claude / sonnet
- Thay đổi: 20261225-setup-note-delete-envelope
- Vòng: 1
- Ngày: 2026-12-25
- Skill đã dùng: verification-before-completion, gitnexus-impact-analysis (không có index `.gitnexus` và không có MCP GitNexus, nên tìm chỗ bị ảnh hưởng bằng tìm văn bản). Không gọi springboot-security (annotation phân quyền không đổi), ui-ux-testing và accessibility-testing (không đổi code giao diện).
- **Kết quả: PASS**
- Bước tiếp theo: sang bước 6. Xử lý lỗi #1 khi viết code test.

## Tóm tắt

Diff đúng T1, T2, T3 và đáp ứng AC-NOTE-01, AC-NOTE-02 theo đọc code; không có lỗi chặn. Chưa chạy test nào, nên chưa testcase nào được coi là đạt.

## Đã làm

| File | Thay đổi |
|---|---|
| `docs/system-design/flows/setup-note/reports/20261225-setup-note-delete-envelope/5-dev-reviewer.md` | Báo cáo này. Không sửa file khác. |

## Bằng chứng

| Lệnh đã chạy | Kết quả thật |
|---|---|
| `gate.py verify <thay-doi> --require-tests` | `OK`, exit 0 |
| `check_flows.py` | `OK`, exit 0 |
| `javap -v -p` trên `SetupNoteController.class` (class 02:16, mới hơn source 02:09) | `delete` trả `ApiResponse<Void>`, gọi `ApiResponse.ok`, còn `@PreAuthorize("hasRole('TRADE_BOT_OPERATOR') or hasRole('TRADE_BOT_ADMIN')")`, không còn `ResponseStatus` |
| `git -C services/trade-bot-mcrs diff --check -- src` | exit 0 |
| Parse JSON bản chụp OpenAPI | hợp lệ |
| Kiểm byte đầu của 3 file trong diff | không BOM |
| `mvnw compile` | tôi không chạy lại; phiên chính báo exit 0, bytecode ở trên khớp |
| `mvn test`, `npm run test`, Playwright | chưa chạy (thuộc bước 6) |

## AC và testcase

"Code đáp ứng" là kết luận từ đọc code, chưa phải kết quả test.

| AC | Testcase | Trạng thái | Ghi chú |
|---|---|---|---|
| AC-NOTE-01 | TC-NOTE-001, 009 | code đáp ứng, chưa test | `SetupNoteController.java:62-65`; `ApiResponse` có `@JsonInclude(NON_NULL)` nên không có `data`, `errorCode`, `errorMessage`; xóa cứng ở `SetupNoteCommandService.java:75`. ADMIN xóa được ghi chú người khác (`:92`) và ghi audit (`:76`) |
| AC-NOTE-01 | TC-NOTE-002 | code đáp ứng, chưa test | Controller gọi `delete(code, id, actor, admin)` rồi trả `ok(null)` |
| AC-NOTE-01 | TC-NOTE-008 | code đáp ứng, chưa test | `notes-api.service.ts:25` bỏ qua body; `setup-detail.store.ts:135` bỏ ghi chú khỏi danh sách khi thành công |
| AC-NOTE-02 | TC-NOTE-003, 010 | code đáp ứng, chưa test | `@PreAuthorize` giữ nguyên; 401 ở `ApiAuthenticationEntryPoint` (`COMMON_401`), 403 ở `GlobalExceptionHandler.java:178` (`COMMON_403`) |
| AC-NOTE-02 | TC-NOTE-004 | code đáp ứng, chưa test | `requireOwnerOrAdmin` ném `NOTE_FORBIDDEN` trước `deleteById` |
| AC-NOTE-02 | TC-NOTE-005, 006 | code đáp ứng, chưa test | `find` theo `findByIdAndSetupCode` (`:79`) ném `NOTE_NOT_FOUND` |
| AC-NOTE-01, 02 | TC-NOTE-007 | code đáp ứng, chưa test | Lần hai không tìm thấy bản ghi, trả 404 |

## Đối chiếu plan

| Task | AC | Thực hiện ở (file:dòng) | Test chứng minh | Đạt? |
|---|---|---|---|---|
| T1 | AC-NOTE-01, AC-NOTE-02 | `services/trade-bot-mcrs/src/main/java/com/lamld/tradebotmcrs/modules/discussion/api/SetupNoteController.java:60-66` | TC-NOTE-001..007, 009, 010 (chưa viết, trừ bản nháp 001) | Đạt (code) |
| T2 | AC-NOTE-01 | `web/dev-tool-web/src/app/features/trade-bot/testing/contract/trade-bot-mcrs.openapi.json:9758` (response `delete` là 200 `ApiResponseVoid`, cùng dạng `DELETE /v1/runs/{id}`) | `trade-bot-contract.spec.ts` chỉ kiểm method và đường dẫn, không kiểm mã trạng thái | Đạt (đối chiếu bằng mắt) |
| T3 | AC-NOTE-01 | `docs/superpowers/test-cases/tradebot/40-ai-job-backend.md:1171`, `:1176`, `:1188` | Không có test theo plan | Đạt |

Kết quả `gate.py verify`: `OK`.

Checklist rule BE mục 12 (phần liên quan): controller chỉ gọi một method service, không try/catch; trả `ApiResponse` của core; không thêm class, không đổi domain, port, dữ liệu; phân quyền giữ nguyên. Đạt. `mvn test` pass 100% còn chờ bước 6.

Tương thích ngược: đổi 204 thành 200. Bên dùng tìm thấy trong repo chỉ có `NotesApiService.deleteNote`, bỏ qua body nên chạy được với cả BE cũ và mới; thứ tự deploy không ảnh hưởng. MCP không có tool xóa ghi chú. Mock của web (`mock-db.ts`) đã trả 200 sẵn. Không tìm được bên dùng ngoài repo.

Phạm vi: diff BE và test case đúng plan; trong web chỉ bản chụp OpenAPI thuộc thay đổi. `docs/mcp.md` và các file web dở từ trước không đổi so với mốc duyệt.

## Lỗi phát hiện

| # | Mức (chặn / nên sửa / gợi ý) | Vị trí (file:dòng) | Vấn đề | Cần sửa | Đã xử lý |
|---|---|---|---|---|---|
| 1 | nên sửa | `web/dev-tool-web/e2e-real/setup-note.api.spec.ts` | Bản nháp còn lại từ bước 2: có BOM (trái `CLAUDE.md`); thiếu biến môi trường thì `test.skip`, dễ bị đọc nhầm là đạt; không GET xác nhận ghi chú tồn tại trước khi DELETE (Given của TC-NOTE-001) | Bước 6 viết lại; case bị skip không được đánh `pass`; điền cột "File test" để `gate.py verify` không báo sửa ngoài plan | Chưa |
| 2 | gợi ý | `services/trade-bot-mcrs`, commit `a137b41` trên nhánh `feature/20261202_tradebot_service`: `src/test/resources/openapi/trade-bot-mcrs.json:9777` | Bản chụp phía BE (chưa có trên nhánh của thay đổi này) còn ghi 204 cho API xóa. Khi hai nhánh gộp lại, `OpenApiSnapshotTest` nhiều khả năng đỏ | Người gộp nhánh sinh lại bản chụp; không sửa trong thay đổi này | Chưa |
| 3 | gợi ý | `services/trade-bot-mcrs/src/test/java/com/lamld/tradebotmcrs/modules/discussion/api/SetupNoteControllerTest.java:77,94` | Test cũ còn assert 204 và tên có `DeleteReturnsNoContent` | Bước 6 sửa cả assert và tên | Chưa |
| 4 | gợi ý | `web/dev-tool-web` | Submodule đang ở nhánh `feature/20261211_tradebot_review_fixes`, có nhiều file dở không thuộc thay đổi | Khi commit chỉ lấy bản chụp OpenAPI và file test của thay đổi này | Chưa |
| 5 | gợi ý | `docs/system-design/flows/setup-note/reports/20261225-setup-note-delete-envelope/4-dev.md:9` | Đầu báo cáo còn ghi `BLOCKED` trong khi cuối file ghi `PASS`; file có BOM | Phiên chính cập nhật nếu muốn hồ sơ khớp | Chưa |

## Câu hỏi còn mở và rủi ro

- TC-NOTE-001 và 009 cần GET bằng OPERATOR/ADMIN. Theo `roles/trade-bot.yaml`, ADMIN gồm OPERATOR, OPERATOR gồm VIEWER; môi trường E2E cần đúng cấu hình này.
- GET danh sách phân trang mặc định 20: E2E cần setup có ít ghi chú, như Given của TC-NOTE-001, nếu không phép kiểm "không còn" chưa đủ.

## Lịch sử các vòng

| Vòng | Ngày | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | 2026-12-25 | PASS | Không có lỗi chặn; 1 nên sửa, 4 gợi ý. |
