# Mockup: dịch hàng loạt, soát gộp, duyệt theo lô

Đã duyệt ngày 2026-12-23. Đi cùng tài liệu `../../2026-12-23-batch-translate-review-design.md`.

Ảnh là HTML vẽ đè lên trang truyện thật với dữ liệu giả. Dùng để biết bố cục, nội dung và trạng thái; khi code thì dùng component dùng chung (`app-*`) và chuỗi i18n, không chép CSS.

| Màn | Máy tính | Điện thoại | Phần |
|---|---|---|---|
| Chọn chương | [may-tinh-1](may-tinh-1-chon-chuong.png) | [dien-thoai-1](dien-thoai-1-chon-chuong.png) | 2, 3 |
| Đang dịch loạt | [may-tinh-2](may-tinh-2-dang-dich.png) | [dien-thoai-2](dien-thoai-2-dang-dich.png) | 2 |
| Soát gộp: đang soát, xong, lỗi | [may-tinh-3](may-tinh-3-soat.png) | [dien-thoai-3](dien-thoai-3-soat.png) | 3 |
| Tab Đề xuất | [may-tinh-4](may-tinh-4-de-xuat.png) | [dien-thoai-4](dien-thoai-4-de-xuat.png) | 3 |
| Thuật ngữ theo lô | [may-tinh-5](may-tinh-5-thuat-ngu.png) | [dien-thoai-5](dien-thoai-5-thuat-ngu.png) | 1 |
| Lịch sử thuật ngữ | [may-tinh-6](may-tinh-6-lich-su.png) | [dien-thoai-6](dien-thoai-6-lich-su.png) | 1 |
| Sửa (có ô Lý do) và hỏi lại khi xoá | [may-tinh-7](may-tinh-7-hop-thoai.png) | [dien-thoai-7](dien-thoai-7-hop-thoai.png) | 1 |

## Đọc ảnh

- Màn 3 xếp ba trạng thái cạnh nhau cho dễ so; các dòng "Khi đang soát", "Khi soát xong", "Khi soát lỗi" là chú thích, không phải chữ trên giao diện. Thực tế mỗi lần soát hiện một khung.
- Màn 7 xếp hai hộp thoại cạnh nhau; thực tế mở riêng từng cái.
- Số liệu, tên chương, "admin", "phần 2/5" là dữ liệu giả.

## Còn để ngỏ

- Thuật ngữ đã xoá không còn trên bảng nên chưa có chỗ mở lịch sử của nó.
