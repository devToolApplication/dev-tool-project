# Test case: Nghe audio chương truyện

Ưu tiên: P0 = chặn phát hành; P1 = cao; P2 = thường.

## Đăng chương kèm audio

| Mã | Điều kiện | Các bước | Kết quả mong đợi | Mức ưu tiên |
|---|---|---|---|---|
| PUB-01 | Audio đã tạo từ đúng bản dịch đang đăng; `FILE_PUBLIC_URL` có giá trị | Bấm Đăng chương, rồi mở chương trên web đọc | Chương hiển thị đúng chữ và có `audioUrl` dạng `<FILE_PUBLIC_URL>/v1/public/files/view/<fileId>`; trình phát lấy đúng link này | P0 |
| PUB-02 | Audio thuộc `translationJobId` khác bản dịch đang đăng | Đăng chương rồi mở chương trên web đọc | Chương không nhận link audio cũ; chữ mới không đi cùng audio lệch bản | P0 |
| PUB-03 | Chương đã đăng khi chưa có audio; sau đó có audio khớp bản dịch hiện tại | Bấm Đăng lại, rồi bấm Đăng lần nữa khi không có thay đổi | Lần đầu gửi chương kèm audio; lần sau không gửi lại chương nào | P1 |
| PUB-04 | Có audio khớp bản dịch nhưng `FILE_PUBLIC_URL` để trống | Bấm Đăng rồi mở chương trên web đọc | Chương được đăng không kèm audio; trình phát không hiện | P1 |
| PUB-05 | Chương đã đăng có audio; nội dung không đổi nhưng link audio đổi | Bấm Đăng lại rồi mở chương trên web đọc | Chương nhận link mới thay cho link cũ | P1 |
| PUB-06 | Có hơn 200 chương đủ điều kiện gửi | Bấm Đăng một lần | Mỗi lần đăng gửi tối đa 200 chương | P2 |

## Trình phát

| Mã | Điều kiện | Các bước | Kết quả mong đợi | Mức ưu tiên |
|---|---|---|---|---|
| PLAY-01 | Chương có `audioUrl` | Mở trang chương | Trình phát hiện ra nhưng không tự phát; nguồn phát là `audioUrl` của chương | P0 |
| PLAY-02 | Chương không có `audioUrl` | Mở trang chương | Không hiện trình phát | P1 |
| PLAY-03 | Chương có audio phát được | Bấm phát, tạm dừng, tua thanh vị trí, bấm lùi 15 giây và tiến 15 giây | Phát/tạm dừng, vị trí tua và hai thao tác ±15 giây tác động lên audio đang mở | P1 |
| PLAY-04 | Chương có audio; tốc độ mặc định chưa đổi | Đổi tốc độ trong khoảng 0.75–2×, tải lại trang | Tốc độ đã chọn được ghi nhớ và nằm trong khoảng 0.75–2× | P1 |
| PLAY-05 | Đã nghe đến một vị trí của chương | Tải lại hoặc mở lại cùng chương với cùng `audioUrl` | Audio tiếp tục từ vị trí đã lưu trong trình duyệt | P1 |
| PLAY-06 | Đã lưu vị trí nghe; `audioUrl` của chương đổi | Mở lại chương sau khi link đổi | Audio bắt đầu từ đầu, không dùng vị trí của link cũ | P1 |
| PLAY-07 | Có chương audio; giao diện được mở ở màn rộng và điện thoại | Mở trang ở chiều rộng 1440px rồi 375px | Trình phát dùng được ở cả hai chiều rộng | P2 |

## Tự chuyển chương và tải sẵn

| Mã | Điều kiện | Các bước | Kết quả mong đợi | Mức ưu tiên |
|---|---|---|---|---|
| NEXT-01 | Chương hiện tại và chương kế có nội dung; chương hiện tại đang phát | Theo dõi tải mạng khi phát chương hiện tại | Nội dung và MP3 của đúng một chương kế được tải sẵn | P1 |
| NEXT-02 | Chương kế có audio và đã tải sẵn | Để audio chương hiện tại phát hết | Trang chữ chuyển sang chương kế và audio phát ngay từ bản đã tải; không phát lại audio cũ hoặc đặt lại nguồn khi đổi chương | P0 |
| NEXT-03 | Chương kế có audio nhưng tải sẵn chưa xong khi chương hiện tại hết | Để audio hiện tại phát hết | Chuyển chương và phát trực tiếp từ link công khai, không chờ tải sẵn hoàn tất | P1 |
| NEXT-04 | Chương hiện tại đang phát; chương kế không có audio | Để audio hiện tại phát hết | Dừng phát, không chuyển trang; hiện thông báo chương kế chưa có audio | P1 |
| NEXT-05 | Đang phát chương cuối truyện | Để audio phát hết | Dừng phát và báo; không chuyển sang chương khác | P1 |
| NEXT-06 | Đang phát và tải sẵn chương kế; người đọc tự mở chương khác | Mở chương khác trước khi tải sẵn hoàn tất | Không phát nhầm audio đã tải của chương cũ; audio chương mới chỉ tự phát tiếp nếu trước đó đang phát | P1 |

## Lỗi và trường hợp biên

| Mã | Điều kiện | Các bước | Kết quả mong đợi | Mức ưu tiên |
|---|---|---|---|---|
| ERR-01 | Link audio không tải hoặc audio phát lỗi | Mở chương rồi bấm phát | Trình phát hiện một dòng báo lỗi; nội dung và trang đọc không đổi; nút phát vẫn cho phép thử lại | P1 |
| ERR-02 | Trình duyệt từ chối lệnh `play()` | Bấm phát khi trình duyệt không cho phép phát | Không phát; nút vẫn ở trạng thái có thể bấm phát; trang không phát sinh lỗi làm gián đoạn đọc | P1 |
| ERR-03 | Tải sẵn MP3 thất bại do mạng hoặc CORS; link công khai vẫn phát được | Bấm phát và để chương hiện tại hết | Audio chương kế phát từ link công khai, không bị kẹt vì tải sẵn thất bại | P1 |

## Điện thoại và khoá màn hình

| Mã | Điều kiện | Các bước | Kết quả mong đợi | Mức ưu tiên |
|---|---|---|---|---|
| MOB-01 | Điện thoại mở chương có audio; audio đang phát | Khoá màn hình; dùng điều khiển Media Session để phát/tạm dừng, tua lùi/tiến và chuyển chương trước/sau | Các điều khiển Media Session khả dụng tác động lên audio/chương tương ứng | P1 |
| MOB-02 | Điện thoại đang khoá màn hình; chương kế có audio và đã tải sẵn | Để audio hiện tại phát hết | Chương kế bắt đầu phát từ bản tải sẵn khi màn hình vẫn khoá | P0 |
| MOB-03 | Điện thoại có viewport rộng 375px; chương có audio | Mở trình phát và thao tác các nút cùng thanh tua | Trình phát dùng được ở chiều rộng 375px, không tràn khỏi giao diện | P2 |

## Chưa rõ

- Hành vi của nút chương trước/sau khi đang ở đầu hoặc cuối truyện chưa được quy định.
- Cách chọn bước tốc độ và danh sách tốc độ cụ thể ngoài khoảng 0.75–2× chưa được quy định.
- Nội dung thông báo khi hết truyện và bản dịch tiếng Anh chính xác của các thông báo chưa được nêu.
- Nền tảng, trình duyệt và phiên bản điện thoại dùng để kiểm tra Media Session chưa được chỉ định.
