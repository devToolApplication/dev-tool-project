# Giữ chân người đọc, đợt không cần backend

Người dùng đã duyệt danh sách 5 mục dưới đây ngày 22/12/2026. Code ở `web/novel-convert-web`, dữ liệu vẫn chỉ nằm trên máy người đọc, HTML server giống nhau cho mọi người.

| # | Tính năng | Quy tắc | Nơi đặt |
|---|---|---|---|
| 1 | Gợi ý cuối chương cuối | Ở chương cuối: báo đã đọc hết (hoàn thành) hoặc đã tới chương mới nhất (đang ra), nút lưu vào tủ, truyện tương tự | `features/reader` |
| 2 | Tải trước chương kế | Đọc chương n thì tải sẵn dữ liệu chương n+1, không tải lại khi chuyển | `core/data` |
| 3 | Báo có chương mới | Nhớ số chương đã thấy của truyện trong tủ; tủ truyện và trang chủ hiện "N chương mới"; mở truyện thì tính là đã thấy | `core/storage`, `features/{home,shelf}` |
| 4 | Gợi ý theo lịch sử | Trang chủ: truyện cùng thể loại với lịch sử và tủ, bỏ truyện đã đọc/đã lưu; chưa có lịch sử thì ẩn; chỉ render ở trình duyệt | `core/data`, `features/home` |
| 5 | Cài như app, đọc offline | Manifest, icon, service worker tự viết: trang HTML network-first, file băm cache-first; chương đang đọc và 3 chương kế được lưu sẵn; mất mạng mà chưa lưu thì hiện trang báo | `public/`, `core/offline` |

Cách làm đã chọn cho mục 5: tự viết service worker thay vì `@angular/service-worker`, vì bản của Angular trả `index.csr.html` cho điều hướng và làm mất SSR.

Ngoài phạm vi: đăng nhập, đồng bộ, push/email, bình luận, sự kiện đo lường mới.
