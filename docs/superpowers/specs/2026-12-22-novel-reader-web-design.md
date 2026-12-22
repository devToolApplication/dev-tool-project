# Web đọc truyện (giao diện công khai): Design

## Mục đích
Dựng giao diện trước cho web đọc truyện chữ tiếng Việt: SEO tốt, giữ được người đọc, đọc công khai không cần đăng nhập, ưu tiên mobile. Về sau có thể lấy truyện từ `novel-translate-service`.

## Mục tiêu
Toàn bộ P0 chạy bằng dữ liệu mẫu; P1/P2 chỉ chừa chỗ.

## Không làm / tránh
- Chưa làm API công khai, đăng nhập, bình luận, thanh toán.
- Không đưa trang đọc công khai vào `dev-tool-web`.
- Không public truyện chưa có quyền (rủi ro bị gỡ khỏi Google vì khiếu nại bản quyền).

## Danh sách tính năng

### P0: bắt buộc ở bản đầu
| Nhóm | Tính năng |
|---|---|
| Trang chủ | Truyện hot, mới cập nhật, đã hoàn thành, "Đọc tiếp" của chính người đó |
| Khám phá | Tìm theo tên/tác giả (gợi ý khi gõ); lọc theo thể loại, trạng thái, số chương; sắp xếp |
| Bảng xếp hạng | Lượt đọc theo ngày/tuần/tháng, đề cử, đánh giá |
| Trang truyện | Bìa, tác giả, thể loại, tóm tắt, điểm, mục lục phân trang, Đọc từ đầu / Đọc tiếp / chương mới nhất, truyện tương tự |
| Trang đọc | Cỡ chữ, font, giãn dòng, nền sáng/sepia/tối; chương trước/sau (nút, phím, vuốt); mục lục trượt; nhớ vị trí đang đọc; báo lỗi chương |
| Giữ chân (không cần đăng nhập) | Lịch sử đọc, tủ truyện lưu trên máy |
| SEO | Trang render sẵn từ server; URL `/truyen/{slug}` và `/truyen/{slug}/chuong-{n}`; title, description, canonical, Open Graph riêng từng trang; breadcrumb + structured data; sitemap tách theo truyện/chương, robots.txt; mục lục phân trang bằng link thật; 404/301 đúng; Core Web Vitals đạt |
| Nền | Responsive, trợ năng cơ bản, i18n, đo lường (analytics, Search Console) |

### P1: giữ người dùng
- Đăng nhập, đồng bộ tủ truyện và vị trí đọc giữa các máy
- Theo dõi truyện, thông báo chương mới (web push, email)
- Bình luận theo truyện và theo chương, chấm điểm, review
- Cài như app (PWA), tải trước chương kế, đọc offline
- Gợi ý truyện theo lịch sử đọc; gợi ý ở cuối chương/cuối truyện

### P2: khi đã có người đọc
- Điểm danh, chuỗi ngày đọc, huy hiệu, cấp độ
- Đề cử bằng phiếu, tặng thưởng
- Nghe truyện (TTS)
- Quảng cáo, VIP, mở khoá chương

## Tham khảo được tới đâu
- Không vào được truyenfull, sstruyen, xtruyen, tangthuvien, Royal Road, Webnovel (bị chặn hoặc lỗi server); wikicv chuyển domain, chưa theo. Vì vậy **danh sách trên chủ yếu dựa trên hiểu biết chung về thể loại web này**, chưa phải khảo sát tận trang. Cũng không có số lượt đọc đáng tin để xếp hạng các web.
- [metruyencv](https://metruyencv.com/): trang báo đã đóng ngày 10/02/2026. Menu còn sót có xếp hạng theo lượt đọc, đề cử, tặng thưởng, bình luận, và nền Ngày/Đêm/Tự động.
- [Wattpad](https://www.wattpad.com/) (chưa đăng nhập): truyện thịnh hành, duyệt theo thể loại, danh sách biên tập chọn.

## Cách dựng đã cân nhắc
| Cách | Được | Mất |
|---|---|---|
| **A. Angular SSR, app riêng `web/novel-convert-web` (đã chọn)** | Cùng ngôn ngữ với đội, đủ cho SEO | Tự làm phần cache trang |
| B. Next.js | SSR/cache trang mạnh sẵn | Thêm một stack React phải nuôi |
| C. Astro | Trang rất nhẹ | Phần tương tác (tủ truyện, tài khoản) phải ghép thêm |

## Quy ước FE
Rule `app-*`/`TableConfig` trong `CLAUDE.md` viết cho `dev-tool-web`. App này giữ tinh thần (chia feature, i18n, mobile-first, unit/integration test) và có bộ UI riêng.

## Để người dựng quyết
Thư viện UI/CSS, cách cache SSR, cấu trúc thư mục chi tiết, dữ liệu mẫu.

## Giao diện
Giao diện đã duyệt ngày 2026-12-22: https://claude.ai/artifact/Q6jfL6qUhvEqMUtWiPy8L1
