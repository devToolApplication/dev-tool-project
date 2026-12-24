# Bước 3: Review testcase — setup-note

- Agent: flow-test-reviewer
- Công cụ / model: claude / sonnet
- Thay đổi: 20261225-setup-note-delete-envelope
- Vòng: 3
- Ngày: 2026-12-25
- Skill đã dùng: feature-flow (đọc file). `ui-ux-testing` dùng ở vòng 2 để soi thiếu case `ui-real`; vòng 3 không gọi lại vì case `ui-real` không đổi phạm vi.
- **Kết quả: PASS**
- Bước tiếp theo: phiên chính chạy `gate.py approve tests` rồi sang bước 4.

## Tóm tắt

Vòng 3: `testcases.md` có 10 testcase. Không còn lỗi chặn. TC-NOTE-009 đã đổi thành ADMIN xóa ghi chú do OPERATOR khác tạo, nên nhánh quyền ADMIN được kiểm (lỗi 1). Các sửa ở TC-NOTE-004, 005, 006 (chạy service thật) và TC-NOTE-010 (`api-real` cho 403 theo role) đóng lỗi 2, 12, 13. Còn lỗi 9 (nên sửa) và lỗi 11 (gợi ý), không chặn.

## Đã làm

| File | Thay đổi |
|---|---|
| `docs/system-design/flows/setup-note/reports/20261225-setup-note-delete-envelope/3-test-reviewer.md` | Vòng 1 tạo báo cáo, vòng 2 và 3 cập nhật |

## Bằng chứng

| Lệnh đã chạy | Kết quả thật |
|---|---|
| Vòng 1: đọc `design.md`, `testcases.md` | 2 AC, 5 testcase, tất cả `planned` |
| Vòng 2: đọc lại `design.md`, `testcases.md` | 2 AC, 9 testcase, tất cả `planned` |
| Vòng 3: đọc lại `design.md`, `testcases.md` | 2 AC, 10 testcase, tất cả `planned`, cột "File test" đều `—` |

Không chạy test (chưa có code test, đúng ở bước này). Không chạy `gate.py`. Mã `COMMON_401` / `COMMON_403`: phiên chính báo đã xác nhận trong core, vai này không tự kiểm.

## AC và testcase

| AC | Testcase | Trạng thái | Ghi chú |
|---|---|---|---|
| AC-NOTE-01 | TC-NOTE-001, 007, 009 (api-real), 002 (integration), 008 (ui-real) | planned | Đủ cả OPERATOR chủ ghi chú và ADMIN |
| AC-NOTE-02 | TC-NOTE-003, 004, 005, 006 (integration), 007, 010 (api-real) | planned | Đủ 401, 403 role, `NOTE_FORBIDDEN`, 404; `api-real` có 404 và 403 role |

## Đối chiếu plan

Không bắt buộc ở bước 3.

Kết quả `gate.py verify`: chưa chạy (không thuộc bước này).

## Lỗi phát hiện

Số dòng ở lỗi 1-13 là theo bản `testcases.md` tại vòng phát hiện.

| # | Mức | Vị trí (file:dòng) | Vấn đề | Cần sửa | Đã xử lý |
|---|---|---|---|---|---|
| 1 | chặn | `testcases.md:11-12` | AC-NOTE-01 nêu "OPERATOR là chủ, hoặc ADMIN" nhưng không case nào cho ADMIN. Code chặn ADMIN xóa ghi chú người khác vẫn qua hết 5 case. | Thêm case: ADMIN xóa ghi chú của người khác → 200, envelope như AC, GET sau đó không còn. Loại `integration` hoặc `api-real`. | Đã xử lý (vòng 3): TC-NOTE-009 |
| 2 | chặn | `testcases.md:13-15` | AC-NOTE-02 thấy được từ ngoài (status, `errorCode`) nhưng không có case `api-real`. Phân quyền theo role thật chưa được kiểm đầu-cuối. | Thêm ít nhất một case `api-real`: với token thật, lời gọi bị từ chối (401, 403 role, 403 `NOTE_FORBIDDEN`, 404) và GET sau đó vẫn còn ghi chú. | Đã xử lý: TC-NOTE-007 (vòng 2), TC-NOTE-010 (vòng 3) |
| 3 | chặn | `testcases.md:15` | TC-NOTE-005 loại `unit` nhưng Then đòi "response is 404" (unit service không kiểm được HTTP status). Then không kiểm ghi chú của setup khác còn nguyên, trong khi AC yêu cầu không bị xóa. "authorized caller" không nói role nào. | Đổi thành `integration` (hoặc giữ `unit` và Then là ném lỗi `NOTE_NOT_FOUND`, không gọi `deleteById`, kèm một case `integration` cho 404). Tách rõ hai tình huống: id không tồn tại; id thuộc setup B gọi qua setup A → 404 và ghi chú vẫn còn ở B. Ghi role của người gọi. | Đã xử lý (vòng 2): TC-NOTE-005, 006 |
| 4 | chặn | `testcases.md:13` | TC-NOTE-003 gộp 4 người gọi, "respectively 401 or 403" không ghép rõ cặp; không nêu Given có ghi chú đang tồn tại; "note remains" không nói kiểm bằng gì ở mức `integration`. | Ghi bảng cặp: chưa đăng nhập → 401; VIEWER → 403; AI → 403; SERVICE → 403. Given: ghi chú đang có. Then: không gọi xóa (`deleteById` / service delete không được gọi) hoặc đọc lại vẫn còn. | Đã xử lý (vòng 2): TC-NOTE-003 |
| 5 | nên sửa | `testcases.md` (thiếu case) | Thiếu case chạy lặp: xóa lần hai cùng ghi chú. | Thêm: lần đầu 200, lần hai 404 `NOTE_NOT_FOUND`. | Đã xử lý (vòng 2): TC-NOTE-007 |
| 6 | nên sửa | `design.md:33`, `testcases.md` | Bên nhận response là tab Ghi chú của dev-tool-web (bỏ ghi chú khỏi danh sách), mà status đổi từ 204 sang 200 kèm body. Không case nào kiểm web vẫn chạy đúng. Giao diện nằm ngoài phạm vi sửa nên không tính là chặn. | Thêm một case `ui-real`: xóa ghi chú trên tab Ghi chú → ghi chú biến mất khỏi danh sách, không hiện toast lỗi. | Đã xử lý (vòng 2): TC-NOTE-008 |
| 7 | nên sửa | `design.md:58`, `testcases.md:13` | AC nói "status và `errorCode` giữ như trước" nhưng không ghi `errorCode` của 401 và 403 theo role, nên case không có giá trị để assert (test không được lấy kỳ vọng từ code). | Ghi giá trị `errorCode` mong đợi vào `design.md` (bước 1), hoặc ghi rõ 401/403 theo role chỉ kiểm status. | Đã xử lý trong testcase (vòng 2): `COMMON_401` / `COMMON_403`. `design.md` chưa ghi hai mã này |
| 8 | nên sửa | `testcases.md:12` | TC-NOTE-002 gần trùng TC-NOTE-001, Then chỉ kiểm không có `data`, bỏ `errorCode`, `errorMessage`; không kiểm việc xóa được gọi. | Kiểm đủ 3 field vắng mặt và service delete được gọi đúng `code`, `id`, người gọi. | Đã xử lý (vòng 2): TC-NOTE-002 |
| 9 | nên sửa | `design.md:6` | `design.md` dẫn testcase cũ AGT-090..093 nhưng `testcases.md` không nhắc. Chưa kiểm được case cũ nào mong 204 và bị thay đổi này phá, vì vai này chỉ đọc `design.md` và `testcases.md`. | Đối chiếu AGT-090..093, ghi case nào bị thay thế hoặc cần sửa kỳ vọng sang 200. | Chưa (vòng 3) |
| 10 | gợi ý | `testcases.md:11` | TC-NOTE-001 kiểm "GET không còn ghi chú" trong khi GET có phân trang; có thể pass giả nếu ghi chú nằm trang khác. | Given: setup test chỉ có ít ghi chú, hoặc tạo mới rồi xác nhận GET thấy trước khi xóa. | Đã xử lý: TC-NOTE-001 (vòng 2), TC-NOTE-009 xác nhận GET thấy trước khi xóa (vòng 3) |
| 11 | gợi ý | `design.md:29-31` | Luồng có ghi `audit_log` khi ADMIN xóa ghi chú người khác; audit ngoài phạm vi thay đổi. | Có thể thêm kiểm audit vào TC-NOTE-009 để chống hồi quy. | Chưa (vòng 3), không bắt buộc |
| 12 | nên sửa | `testcases.md` (TC-NOTE-007) | Phân quyền bằng token thật (401, 403 role, `NOTE_FORBIDDEN`) chưa có `api-real`. | Thêm một case `api-real`: VIEWER hoặc OPERATOR không phải chủ gọi xóa → 403, GET sau đó vẫn còn ghi chú. | Đã xử lý (vòng 3): TC-NOTE-010 |
| 13 | nên sửa | `testcases.md:14` | TC-NOTE-004 cho phép kiểm bằng "delete service not called", nhưng theo `design.md:27` việc kiểm chủ nằm trong `SetupNoteCommandService.delete`, nên service vẫn được gọi. Nếu mock service thì case không kiểm được kiểm chủ. | Then: chạy service thật, `deleteById` không được gọi, hoặc GET vẫn còn ghi chú. TC-NOTE-005, 006 cũng cần service thật. | Đã xử lý (vòng 3): TC-NOTE-004, 005, 006 |

## Câu hỏi còn mở và rủi ro

- Tương thích với AGT-090..093 chưa được xác minh (lỗi 9). Nên đối chiếu khi test ở bước 6.

## Lịch sử các vòng

| Vòng | Ngày | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | 2026-12-25 | FAIL | 4 lỗi chặn, 5 nên sửa, 2 gợi ý |
| 2 | 2026-12-25 | FAIL | Còn 1 lỗi chặn (lỗi 1). Lỗi 3, 4 đã xử lý; lỗi 2 hạ mức; thêm lỗi 12, 13 (nên sửa) |
| 3 | 2026-12-25 | PASS | Lỗi 1, 2, 12, 13 đã xử lý; không thêm lỗi mới. Còn lỗi 9 (nên sửa), 11 (gợi ý) |
