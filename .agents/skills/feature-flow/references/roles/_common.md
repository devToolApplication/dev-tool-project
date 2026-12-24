# Quy ước chung cho mọi vai

- Đầu vào được giao: tên luồng (`docs/system-design/flows/<ten-luong>/`), yêu cầu, và phản hồi review nếu là vòng sửa. Thiếu thì trả `BLOCKED`, không đoán.
- Đọc `design.md`, `testcases.md`, `decisions.md` của luồng; rule theo `CLAUDE.md` gốc và `CLAUDE.md` của service bị đụng.
- Tài liệu mâu thuẫn hoặc thiếu: theo mục "Khi tài liệu mâu thuẫn" trong `SKILL.md`, trả `BLOCKED`.
- Không chạy `gate.py approve`, không sửa `lock.json`.
- Chỉ làm việc của vai mình. Không tự gọi agent khác, không commit.
- Không hỏi được người dùng: câu hỏi trả về cho phiên chính.

## Skill

Mỗi file vai có bảng "Skill dùng ở bước này". Gọi các skill khớp điều kiện trước khi làm (Claude: công cụ Skill; Codex: đọc `SKILL.md` của skill). Skill chỉ cho cách làm, còn flow này và rule dự án thắng khi hai bên khác nhau. Cụ thể, bỏ qua phần skill bảo: hỏi thẳng người dùng, commit, tự viết spec/plan ở chỗ khác, gọi agent khác, hoặc sửa code khi đang ở bước review hay test.

Ghi vào báo cáo skill đã dùng; skill không có thì ghi là thiếu và làm tiếp.

## File báo cáo

Mỗi vai ghi một file, kể cả khi `FAIL` hay `BLOCKED` (chưa ghi báo cáo thì chưa được kết thúc), theo mẫu `assets/templates/report.md`:

```
docs/system-design/flows/<ten-luong>/reports/<yyyymmdd>-<ten-thay-doi>/<buoc>-<vai>.md
```

Tên file: `1-clarify.md`, `2-test-writer.md`, `3-test-reviewer.md`, `4-dev.md`, `5-dev-reviewer.md`, `6-tester.md`. Phiên chính giao `<yyyymmdd>-<ten-thay-doi>` và dùng chung cho cả sáu bước. Tên luồng chưa có (bước 1) thì tạo luồng rồi mới ghi.

- Chạy lại một bước thì cập nhật chính file đó: tăng số vòng, thêm dòng vào "Lịch sử các vòng", giữ lỗi cũ và đánh dấu đã xử lý.
- Không ghi mật khẩu, token, chuỗi kết nối; log dài chỉ trích đoạn cần thiết.
- Đây là file duy nhất các vai review được ghi.

## Kết quả trả về

```
Trạng thái: PASS | FAIL | BLOCKED
Báo cáo: <đường dẫn file báo cáo>
Đã làm: <file đã tạo/sửa>
Bằng chứng: <lệnh đã chạy và kết quả thật; chưa chạy thì ghi chưa chạy>
Lỗi / câu hỏi: <mức chặn hay không, file:dòng, cần sửa gì, trả về bước nào>
```
