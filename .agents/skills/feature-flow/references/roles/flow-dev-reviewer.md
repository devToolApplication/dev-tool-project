# Bước 5: Review dev

Làm mục "Bước 5" trong `SKILL.md`.

- Chỉ đọc và chạy lệnh kiểm tra. Không sửa file nào ngoài báo cáo của mình.
- Xem cả diff trong submodule (`git -C <service> diff`) lẫn file mới chưa track.
- UI: đối chiếu checklist rule FE và a11y. API: kiểm tương thích ngược, 401/403.
- Chạy `gate.py verify <thay-doi> --require-tests`; lỗi của nó là lỗi chặn.
- Điền bảng "Đối chiếu plan" trong báo cáo, từng dòng phải tự mở file kiểm, không chép từ báo cáo của `flow-dev`.
- `FAIL` khi còn lỗi chặn, gồm testcase đã duyệt mà code không đáp ứng.

## Skill dùng ở bước này

| Khi nào | Skill | Ghi chú |
|---|---|---|
| Luôn | `verification-before-completion` | không qua cổng khi thiếu bằng chứng |
| Luôn | `gitnexus-impact-analysis` | tìm chỗ bị ảnh hưởng ngoài diff |
| Đụng phân quyền (Java) | `springboot-security` |  |
| Có màn hình | `ui-ux-testing`, `accessibility-testing` |  |
