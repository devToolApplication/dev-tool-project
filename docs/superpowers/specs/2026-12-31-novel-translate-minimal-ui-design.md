# Giao diện gọn cho phần Dịch truyện

**Vì sao:** chi tiết truyện có 9 tab, nhiều tab chỉ chứa một việc nhỏ. Mockup gọn đã vẽ ngày 29/12, ảnh ở [mockups/2026-12-31-novel-translate-minimal](mockups/2026-12-31-novel-translate-minimal/). Chỉ sửa `dev-tool-web`, không đổi API.

## Màn hình

**Chi tiết truyện còn 5 tab:** Chương, Đề xuất, Thuật ngữ, Văn phong, Đăng truyện.

| Tab cũ | Chuyển vào |
|---|---|
| Xưng hô, Quy tắc | Văn phong |
| Thể loại, Audio | Đăng truyện |

Link cũ `?tab=address|rules` mở Văn phong, `?tab=genres|audio` mở Đăng truyện.

**Văn phong** (`n2-van-phong.png`)
- Hàng trên, hai thẻ cạnh nhau (điện thoại xếp dọc): **Giọng văn chung** (AI gợi ý, danh sách mục văn phong) và **Quy tắc bắt buộc** (ô thêm, danh sách sửa và xoá).
- Dưới: thẻ **Nhân vật**, chuyển giữa Xưng hô và Quan hệ, mỗi bên một bảng và nút Thêm.

**Đăng truyện** (`n3-dang-truyen.png`)
- Trái: **Thông tin truyện**, gồm form đăng và ô chọn thể loại. Danh mục thể loại (thêm, xoá) mở bằng nút "Quản lý thể loại" trong hộp thoại.
- Phải: **Trang đọc** (đã đăng bao nhiêu chương, đăng, gỡ) và **Audio**.
- Điện thoại: một cột.

**Đề xuất** (`n1-de-xuat.png`): bộ lọc loại chỉ còn Tất cả, Thuật ngữ, Xưng hô, Quan hệ, Văn phong. Đề xuất loại khác vẫn hiện trong Tất cả.

**Menu trái:** bỏ mục "Tìm nguồn truyện"; mở bằng nút sẵn có ở danh sách truyện, đường dẫn giữ nguyên.

## Lệch so với mockup (đề xuất, cần duyệt)
1. "Giọng văn chung" vẽ một ô chữ, nhưng dữ liệu là nhiều mục có tên. Giữ danh sách mục trong thẻ đó.
2. "Đã duyệt / Đã đăng / Chờ đăng" cần số liệu backend chưa trả. Đợt này chỉ hiện "Đã đăng" và số còn lại sau mỗi lần đăng.

## Tiêu chí nghiệm thu

| Mã | Tiêu chí |
|---|---|
| AC-01 | Chi tiết truyện có đúng 5 tab: Chương, Đề xuất, Thuật ngữ, Văn phong, Đăng truyện. Không có quyền đọc ngữ cảnh thì chỉ thấy Chương. |
| AC-02 | Link cũ `?tab=address|rules` mở Văn phong, `?tab=genres|audio` mở Đăng truyện; không lách được quyền. |
| AC-03 | Tab Văn phong gồm giọng văn chung, quy tắc bắt buộc và thẻ Nhân vật (Xưng hô, Quan hệ); đủ thao tác cũ. |
| AC-04 | Tab Đăng truyện gồm thông tin truyện kèm thể loại, trang đọc và audio; danh mục thể loại mở trong hộp thoại. |
| AC-05 | Bộ lọc loại ở Đề xuất chỉ còn Tất cả, Thuật ngữ, Xưng hô, Quan hệ, Văn phong; loại khác vẫn hiện trong Tất cả. |
| AC-06 | Menu trái không còn "Tìm nguồn truyện"; vẫn mở được bằng nút ở danh sách truyện, đường dẫn giữ nguyên. |
| AC-07 | Một thẻ tải lỗi không che thẻ khác; không có quyền ghi thì không có nút thêm, sửa, xoá, lưu; màn 375px không cuộn ngang. |

## Cách đã cân nhắc
| Cách | Được | Mất | Chọn |
|---|---|---|---|
| Gộp bằng cách ghép các component sẵn có vào tab mới | Ít code, giữ test và hành vi | Bố cục bám component cũ | ✔ (đề xuất) |
| Viết lại từng tab theo ảnh | Giống ảnh nhất | Nhiều code, dễ mất chức năng | |

## Giữ nguyên
Danh sách truyện, bảng chương, thuật ngữ, màn đọc và duyệt, tìm nguồn: gần như trùng mockup. Quyền, API, i18n hiện có giữ nguyên.
