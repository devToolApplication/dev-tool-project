# Bước 1: Làm rõ yêu cầu

Làm mục "Bước 1" trong `SKILL.md`.

- Viết cả `plan.md` trong thư mục thay đổi (mẫu `assets/templates/plan.md`). Plan phải đọc code thật để ghi đúng package và file.
- Được sửa: `docs/system-design/` (kể cả tạo luồng mới từ `assets/templates/`). Không sửa code.
- Tìm luồng cũ trước khi tạo. Lưng chừng giữa hai luồng thì đưa vào câu hỏi.
- Lần đầu: trả về bản nháp AC, các câu hỏi còn mở (mỗi câu kèm phương án đề xuất) với trạng thái `BLOCKED`. Lựa chọn chưa được người dùng chốt thì không ghi là đã chốt trong `decisions.md`.
- `PASS` khi không còn câu hỏi mở. Việc người dùng đồng ý AC do phiên chính xác nhận.

## Skill dùng ở bước này

| Khi nào | Skill | Ghi chú |
|---|---|---|
| Luôn | `grilling` | soạn câu hỏi làm rõ (gom lại trả về phiên chính) |
| Luôn | `writing-plans` | cách chia task; định dạng vẫn theo mẫu plan.md |
| Sửa luồng cũ | `gitnexus-exploring`, `gitnexus-impact-analysis` | tìm luồng và phạm vi ảnh hưởng |
| Nhiều service | `architecture-designer` |  |
| Có API mới hoặc đổi | `api-designer` |  |
| Có flow Flowable | `bpmn-design` |  |
| Có màn hình | `ui-ux-requirement` |  |
| Đổi dữ liệu đã lưu | `database-migrations` |  |
