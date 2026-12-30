# Thiết kế lại thông báo: "Việc cần làm" và "Lịch sử"

## Mục đích
Người dùng mở thông báo để **thấy việc cần xử lý**. Hiện tại ngăn thông báo là một danh sách phẳng:
không có tên truyện, lỗi và thành công trông như nhau, việc đã xử lý vẫn nằm đó.

## Mục tiêu / không làm
- Mở chuông là thấy ngay truyện nào còn chương cần xem; xử lý xong thì dòng tự biến mất.
- Lịch sử đọc được nhanh: phân biệt lỗi/xong, chưa đọc/đã đọc, biết của truyện nào.
- Không sửa backend. Không đổi toast. Không làm màn thông báo riêng.
- Chưa gồm: đề xuất ngữ cảnh chờ duyệt, backtest, AI job, job, máy thuê (thêm nguồn sau).

## Các cách đã cân nhắc
1. Chỉ làm lại danh sách (màu, lọc, nhóm ngày): nhanh nhất, nhưng việc đã xong vẫn hiện.
2. **Đã chọn:** tách "Việc cần làm" (trạng thái hiện tại) khỏi "Lịch sử". Chỉ sửa web; ban đầu chỉ có Dịch truyện.
3. Hộp việc trên server, mọi service báo việc mở/đóng: đầy đủ nhất, phải sửa nhiều repo.

## Giao diện
Vẫn là chuông + ngăn bên phải (mobile: phủ màn hình), hai tab, mở ra ở "Việc cần làm".

```
Thông báo                                        [X]
[ Việc cần làm 2 ]  [ Lịch sử ]
----------------------------------------------------
(!) Toàn cầu băng phong    7 chương cần xem       >
(!) Đấu phá thương khung   1 chương cần xem       >
```
```
[ Việc cần làm 2 ]  [ Lịch sử ]        Đọc tất cả
Hôm nay
(x) Loạt dịch xong: 57 đạt, 7 cần xem          06:40 •
    Toàn cầu băng phong
26/12
(v) Đã dịch xong chương 12                     20:14
    Đấu phá thương khung
                   [ Xem thêm ]
```

### Việc cần làm
- Mỗi truyện có `statusCounts.NEEDS_REVIEW > 0` là một dòng, nhiều chương nhất đứng trước.
- Bấm dòng: đóng ngăn, mở trang truyện đã lọc "Cần xem" (`?status=NEEDS_REVIEW`, trang truyện đọc tham số này).
- Trống: "Không có việc nào cần làm". Lỗi tải: báo lỗi + Thử lại, không ảnh hưởng tab Lịch sử.
- Không có quyền `NOVEL_TRANSLATE_READ`: không gọi API, mở thẳng Lịch sử, ẩn tab này.

### Lịch sử
- Biểu tượng theo `severity` (success, info, warning, error), kèm chữ cho trình đọc màn hình; không chỉ dựa vào màu.
- Chưa đọc: chữ đậm + chấm. Nhóm theo ngày ("Hôm nay", "Hôm qua", `dd/MM/yyyy`), dòng chỉ hiện giờ.
- Thông báo có link tới truyện thì hiện tên truyện (tra theo id trong link từ danh sách truyện); không tra được thì bỏ dòng tên.
- Bấm, "Đọc tất cả", "Xem thêm", báo mất kết nối: giữ như cũ.

### Chuông
- Số = số dòng "Việc cần làm" (99+).
- Chấm nhỏ khi còn thông báo chưa đọc (để lỗi không thuộc Dịch truyện, ví dụ huỷ máy thuê, không bị chìm).
- Dấu mất kết nối giữ như cũ.

## Cách làm
- `core/notifications/action-items`: kiểu `ActionItem`, store, và nguồn "truyện cần xem" gọi `GET {novelTranslateUrl}/novels`
  (app-shell không import feature). Thêm nguồn mới sau này không đổi component.
- Tải lại khi: mở app, mở ngăn, có sự kiện socket của dịch truyện, nối lại socket. Lỗi nền không làm đăng xuất.
- Chuông giữ ở `app-shell/navigation/notification-bell`, tách phần thân hai tab thành component con; dùng shared `app-*`, token, i18n vi/en.

## Test
Đơn vị: store (lọc, sắp xếp, lỗi, không quyền), số trên chuông và chấm, nhóm ngày, tra tên truyện, `?status=` ở trang truyện.
E2E (API giả): hai tab, bấm việc cần làm tới đúng trang, rộng 1440 và 375, sáng và tối.
