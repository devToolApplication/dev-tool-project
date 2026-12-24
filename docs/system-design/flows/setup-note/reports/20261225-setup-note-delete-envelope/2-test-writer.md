# Bước 2: Viết test — Ghi chú setup

- Agent: flow-test-writer (thực hiện bởi phiên Codex chính theo yêu cầu)
- Công cụ / model: Codex / model phiên chính
- Thay đổi: 20261225-setup-note-delete-envelope
- Vòng: 3
- Ngày: 2026-12-25
- **Kết quả: BLOCKED**
- Bước tiếp theo: khi dependency có trong cache Maven offline, chạy lại hai lớp test để xác nhận red/pass thực tế.

## Tóm tắt

Đã thêm testcase BE cho response envelope, quyền và note không tồn tại; tạo E2E API thật cho TC-NOTE-001. Không sửa code sản phẩm. Các trạng thái testcase giữ `planned`, vì Maven dừng trước khi biên dịch/chạy test và E2E chưa chạy do thiếu `.env` và service.

## Đã làm

- `SetupNoteControllerTest`: TC-NOTE-002 kiểm tra HTTP 200, `status: 200`, không có `data`/`errorCode`/`errorMessage`; TC-NOTE-003 kiểm tra 401/403; TC-NOTE-004 kiểm tra 403 `NOTE_FORBIDDEN`.
- `SetupNoteCommandServiceTest`: TC-NOTE-005 kiểm tra note không tồn tại trả `NotFoundException` và không gọi xóa.
- Tạo `web/dev-tool-web/e2e-real/setup-note.api.spec.ts`: TC-NOTE-001 gọi DELETE thật, kiểm tra envelope và GET danh sách sau xóa. Các thông tin runtime lấy từ biến môi trường; testcase chưa được chạy.

## Bằng chứng chạy

Working directory: `D:\Code\services\trade-bot-mcrs`.

Lệnh đã thử trước khi phát hiện wrapper: `mvn -o "-Dtest=SetupNoteControllerTest,SetupNoteCommandServiceTest" test`

Kết quả nguyên văn: `mvn : The term 'mvn' is not recognized as the name of a cmdlet, function, script file, or operable program.`

Lệnh wrapper (đúng yêu cầu offline và scope hai lớp): `.\mvnw.cmd -o "-Dtest=SetupNoteControllerTest,SetupNoteCommandServiceTest" test`

Kết quả thật:

```text
[INFO] Scanning for projects...
[ERROR] [ERROR] Some problems were encountered while processing the POMs:
[FATAL] Non-resolvable parent POM for com.lamld:trade-bot-mcrs:0.0.1-SNAPSHOT: The following artifacts could not be resolved: org.springframework.boot:spring-boot-starter-parent:pom:4.2.0 (absent): Cannot access github (https://maven.pkg.github.com/devToolApplication/develop-tool-core-lib) in offline mode and the artifact org.springframework.boot:spring-boot-starter-parent:pom:4.2.0 has not been downloaded from it before. and 'parent.relativePath' points at no local POM @ line 5, column 13
[ERROR] The build could not read 1 project -> [Help 1]
```

Không có testcase nào được Maven thực thi, vì vậy không ghi `red`, `pass` hay `fail`. Dự kiến TC-NOTE-002 sẽ fail do controller hiện trả 204, nhưng chưa xác nhận thực nghiệm. TC-NOTE-003/004/005 chưa có kết quả chạy thực.

E2E chưa chạy: chưa có `.env` và service chưa bật theo thông tin được giao. TC-NOTE-001 giữ `planned`.

## Skills đã dùng

- `test-driven-development`: test trước implementation và chỉ ghi red sau khi quan sát lỗi hành vi.
- `springboot-tdd`: JUnit/Mockito/MockMvc cho unit và web layer.
- `playwright-skill`: tham khảo; E2E dùng API request thật, không mock.

## Lịch sử các vòng

| Vòng | Ngày | Kết quả | Ghi chú |
|---|---|---|---|
| 1 | 2026-12-25 | BLOCKED | tưởng file test phải nằm trong plan; không ghi báo cáo |
| 2 | 2026-12-25 | BLOCKED | dừng sau testcases.md, không nêu lý do |
| 3 | 2026-12-25 | BLOCKED | đã tạo test BE và E2E; wrapper Maven offline không resolve được parent POM từ cache nên chưa thể chứng minh trạng thái test |

## Lỗi vòng trước đã xử lý

| Lỗi | Trạng thái |
|---|---|
| Testcase bị ghi `red` khi chưa có test code/chưa chạy | Đã xử lý: trạng thái giữ `planned` cho tới khi có kết quả thật |
| ID testcase sai quy ước | Đã xử lý trước vòng này: dùng `TC-NOTE-001..005` |
| Thiếu test BE và E2E | Đã tạo test BE và file E2E API |

## Còn chặn

Maven offline không tìm thấy parent POM `org.springframework.boot:spring-boot-starter-parent:4.2.0` trong cache và không thể truy cập GitHub Packages khi chạy offline. Cần cache dependency này rồi chạy lại đúng lệnh wrapper. Không sửa code sản phẩm hoặc cấu hình Maven.

## Phiên chính kiểm lại (sau vòng 3)

Chạy ngoài sandbox, có mạng: `./mvnw -B -q -Dtest=SetupNoteControllerTest,SetupNoteCommandServiceTest test` trong `services/trade-bot-mcrs`.

Kết quả: **lỗi biên dịch test**, không test nào được chạy.

`SetupNoteControllerTest.java:[113,83] incompatible types: java.lang.String cannot be converted to vn.devtool.core.common.ErrorCode`

Ngoài lỗi biên dịch, TC-NOTE-003 còn thiếu role AI, SERVICE mà AC-NOTE-02 yêu cầu. Bước 2 đã không đạt 3 vòng: dừng, hỏi người dùng.

## Đính chính theo người dùng (2026-12-25)

Bước 2 chỉ là viết danh sách testcase, không viết code test. Ba vòng BLOCKED ở trên là do flow mô tả sai bước này, không tính vào cổng.

- **Kết quả bước 2: PASS** — `testcases.md` có TC-NOTE-001..005, `check_flows.py` ra OK.
- Test BE viết sớm đã hoàn lại. `web/dev-tool-web/e2e-real/setup-note.api.spec.ts` chưa xóa được (file do sandbox Codex tạo); bước 6 viết lại.

## Vòng sửa sau review (phiên chính ghi)

Codex (gpt-6-luna, medium) đã sửa theo `3-test-reviewer.md`: cập nhật TC-NOTE-001..005, thêm TC-NOTE-006..009. Agent báo `check_flows.py` lỗi do truyền sai thư mục; phiên chính chạy lại từ gốc repo: OK. **Kết quả: PASS.**
