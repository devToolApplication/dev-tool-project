# Quy tắc chung cho mọi prompt viết test case E2E Tradebot

Prompt nào trong thư mục này cũng bắt đọc file này trước. Ở mỗi lần giao việc, agent chỉ làm đúng phạm vi của prompt được giao rồi dừng lại.

## Vai trò và giới hạn
- Bạn là QA engineer. Bạn chỉ viết test case dạng Markdown.
- KHÔNG viết code test, KHÔNG sửa code, spec hay plan. KHÔNG commit.
- Sau này một agent khác sẽ đọc chính các file bạn viết để tự dựng môi trường local, chạy từng case và ghi kết quả. Vì vậy mỗi case phải tự đủ: người đọc không cần hỏi thêm vẫn chạy được.

## Tài liệu luôn phải đọc
- `D:\Code\CLAUDE.md`.
- `CLAUDE.md` của repo thuộc phạm vi prompt.
- `docs/superpowers/specs/tradebot/README.md` (mục 1–3: luồng và hợp đồng giữa các service).
- Spec và plan mà prompt liệt kê: đọc hết, gồm cả mục "Quyết định trong plan" và "Review Focus". Hai mục này là nguồn chính cho case biên và case lỗi.
- Code hiện có của repo trong phạm vi, để biết cách chạy local thật:
  - `pom.xml` / `package.json`, `application*.yml`, `.env.example`;
  - `cicd/k8s/*`, `playwright.config.ts`, `e2e/fixtures/*`.
- Thư mục output `docs/superpowers/test-cases/tradebot/`: đọc các file đã có để không trùng mã TC, và dùng lại tên dữ liệu trong `02-test-data.md`.
- Mẫu trình bày (chỉ học cách trình bày, nội dung đã cũ): `docs/superpowers/plans/2026-12-02-tradebot-p1-e2e-test-cases.md`.

## Định dạng bắt buộc cho MỖI test case
```
### <MÃ-TC> <Tên ngắn>
- Ưu tiên: P0 | P1 | P2 · Loại: Pos | Neg | Bnd | Sec | Int | Reg | UI | A11y | Perf · Chạy với: thật | giả (ghi rõ phần nào giả)
- Spec: <file> §<mục> / REQ-xxx / API-xxx · Plan: <file> Task <n>
- Vai trò: <token/user nào>
- Điều kiện trước: <trạng thái hệ thống + tên dữ liệu trong 02-test-data.md>
- Bước:
  1. <MỘT hành động. API: method + URL đầy đủ + header + body JSON chính xác + lệnh curl/PowerShell chạy được.
     UI: route + thao tác cụ thể (nút có nhãn gì, nhập gì, phím gì) + viewport>
     → Mong đợi: <HTTP status, errorCode, JSON path = giá trị; document Mongo (collection, filter, trường);
        chữ hiển thị theo i18n vi; URL/query; toast; sự kiện STOMP>
  2. ...
- Không được xảy ra: <ví dụ: không tạo job thứ hai, không gọi API lần hai, không có lỗi console>
- Dọn dẹp: <lệnh>
- Tự động hoá: Playwright | JUnit E2E | vitest | curl — tên test đề xuất `<…>`
```

## Quy tắc viết
- Viết tiếng Việt, câu ngắn, giá trị cụ thể.
- Cấm các câu như "kiểm tra hợp lệ", "xử lý phù hợp", "như trên", "tương tự TC-x".
- Mã TC dùng đúng tiền tố mà prompt chỉ định, số có 3 chữ số, không trùng giữa các file.
- Mọi giá trị (path, errorCode, role, tên trường, collection, nhãn UI) phải lấy đúng từ spec, plan hoặc code.
- Spec và plan mâu thuẫn nhau, hoặc spec chưa nói:
  - KHÔNG đoán. Ghi vào mục `## Câu hỏi mở` cuối file, kèm phương án đề xuất.
  - Case liên quan gắn nhãn `BLOCKED-BY-QUESTION`.
- Mỗi file nhóm phải phủ đủ các loại sau, mục nào không áp dụng thì ghi rõ lý do:
  - luồng đúng của mọi endpoint hoặc màn hình trong phạm vi;
  - lỗi validate (400 kèm `data.errors[]` đúng `field`/`code`), 404, 409, 422, 429, lỗi 5xx của dịch vụ phụ thuộc;
  - biên (phân trang bắt đầu từ 0, size tối đa, giới hạn số lượng, timeout);
  - bảo mật: 401 / 403 / 2xx theo từng role;
  - đồng thời (bấm hai lần, hai pod, huỷ giữa chừng);
  - hồi quy.
- Không ghi secret, token hay mật khẩu thật. Chỉ ghi tên biến môi trường hoặc tên Secret K8s.
- Dữ liệu mới cần cho phạm vi của mình: thêm vào cuối `02-test-data.md`, trong mục mang tên nhóm của mình.
  - Không sửa dữ liệu nhóm khác đã định nghĩa.
- Cuối mỗi file nhóm có bảng `## Đối chiếu`, mỗi dòng gồm: mục spec / REQ / dòng Review Focus → các TC.

## Quy tắc bổ sung (rút ra từ review 2026-12-04)
1. **Mỗi case ghi rõ loại chạy.** Thêm dòng `Loại chạy:` ngay dưới dòng Ưu tiên, một trong hai giá trị:
   - `local` — chạy được hoàn toàn trên stack dựng theo `01-local-environment.md` (curl, Mongo, UI);
   - `repo` — chỉ chạy bằng test trong repo (JUnit, Testcontainers, vitest) vì cần đồng hồ giả, nhiều pod hoặc tiêm lỗi vào tiến trình.
   Case `repo` ghi lệnh chạy chính xác và kết quả mong đợi của từng test. Không trộn `curl` và `mvn` trong cùng một case, trừ khi `mvn` chỉ để đối chiếu.
2. **Thời gian trong fixture dùng giá trị tương đối** (ví dụ `now - 3s`, `now - 16s`, `đầu hôm nay UTC`), sinh bằng script seed trong `02-test-data.md`. Chỉ dùng ngày cố định khi dữ liệu nằm trong quá khứ và không phụ thuộc đồng hồ của service.
3. **Lệnh `mvn -Dtest=...` / `npm test -- ...` chỉ trỏ tới test đã tồn tại trong plan hoặc trong repo.** Test chưa có thì ghi mục `Agent phải viết trước:` kèm tên đề xuất và các assert; không viết như thể nó đã có.
4. **Ưu tiên phải phân biệt.** P0 chỉ dành cho luồng chính, quyền và mất dữ liệu; biên và cấu hình chi tiết là P1; còn lại P2. Một nhóm có toàn bộ case P0 là sai.
5. **Chỉ gắn `BLOCKED-BY-QUESTION` khi thiếu thông tin không thể assert được.** Spec ghi "2xx" thì assert `2xx` và ghi mã thực tế vào run log.
6. **Mỗi đối chiếu chỉ nằm ở `99-traceability.md`.** Không lặp bảng đối chiếu trong file nhóm.
7. **Sửa spec, plan hoặc prompt thì phải ghi nhật ký.** Mỗi lần sửa tài liệu nguồn, thêm một dòng vào cuối bảng "Nhật ký sửa tài liệu" trong `docs/superpowers/test-cases/tradebot/REVIEW-test-cases-2026-12-04.md`. Dòng gồm: số thứ tự, ngày, file và mục đã sửa, giá trị trước, giá trị sau, test case phải sửa theo. Không sửa dòng cũ.
   - Agent sửa test case đọc bảng này trước khi sửa, và chỉ coi một test case là đã cập nhật khi giá trị trong case khớp cột "Sau".

## Khi xong một prompt
Báo cáo ngắn gồm:
- file đã tạo hoặc sửa;
- số case theo ưu tiên;
- mục spec chưa có case và lý do;
- câu hỏi mở.

Sau đó dừng lại, không tự làm sang prompt khác.
