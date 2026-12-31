# Tách flow "Ghi nhớ ngữ cảnh"

**Vì sao:** lượt dịch và lượt ghi nhớ đang dùng chung `translation.chapter`, khó đọc lịch sử và khó sửa riêng.

## Hành vi
- `translation.chapter` ("Dịch một chương"): dịch → chấm sát nghĩa → chấm văn (kèm vòng sửa) → xong.
- `translation.memory` ("Ghi nhớ ngữ cảnh"): một bước "Thuật ngữ và tóm tắt", có chờ model.
- Bản dịch đạt hoặc được duyệt thì hàng đợi tạo job `MEMORY`; job đó gọi `translation.memory`. Thứ tự chương và thử lại giữ như hiện nay. Áp dụng cho cả dịch tay.
- Lượt đang chạy dở trên bản cũ chạy tiếp như cũ.

## Cách đã cân nhắc
| Cách | Được | Mất | Chọn |
|---|---|---|---|
| Giữ một flow, đặt tên lượt | Ít việc | Sơ đồ vẫn gộp hai việc | |
| Hai flow, job trong hàng đợi gọi | Dùng lại thứ tự, thử lại, huỷ sẵn có | Dịch tay hiện 2 lượt | ✔ (người dùng chọn) |
| Hai flow, bước "Gọi ghi nhớ" trong flow dịch | Thấy trên sơ đồ | Thêm loại bước; khó với bản chờ duyệt | |

## Không làm
Không đổi lịch sử cũ, không đổi số lượng gọi AI.
