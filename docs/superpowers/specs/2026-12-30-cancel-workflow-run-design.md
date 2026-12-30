# Huỷ lượt dịch đang chạy — Thiết kế

Trạng thái: đã duyệt trong hội thoại ngày 30/12/2026.

## Ý định
Dừng được lượt dịch đang chạy, từng chương hoặc cả truyện, mà không phải tắt service.

## Mục tiêu / không làm
- Nút "Huỷ" cho một lượt còn đang chạy hoặc đang chờ (ngăn lịch sử chương, màn dòng thời gian).
- Nút "Dừng tất cả" trên màn truyện: bỏ hàng đợi rồi huỷ mọi lượt đang chạy. Cả hai nút đều hỏi xác nhận.
- Không xoá bản nháp, không tự chạy lại, không hoàn tác.

## Hành vi khi huỷ
- Flow dừng ngay, tác vụ AI đang chạy bị huỷ.
- Lượt ghi "đã dừng"; bản nháp đã có được giữ.
- Kết quả AI về muộn bị bỏ qua.
- Ai có quyền dịch thì có quyền huỷ.

## Cách làm đã xét
| Cách | Đánh đổi |
|---|---|
| Chỉ huỷ từng chương | Ít code; dừng hàng trăm chương phải bấm từng cái |
| **Huỷ từng chương và dừng cả truyện** (đã chọn) | Thêm một nút và một API gộp |

## Phạm vi
ai-agent-mcrs (máy chạy flow), novel-translate-service, dev-tool-web.
