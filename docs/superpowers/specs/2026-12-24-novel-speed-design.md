# Tăng tốc web đọc truyện

## Mục đích

Người đọc mở trang và chuyển chương gần như tức thì, và vẫn nhanh khi số truyện tăng.

## Hiện trạng (đo ngày 2026-12-24)

| Điểm | Số đo | Nguyên nhân |
|---|---|---|
| Một truy vấn MongoDB từ reader | ~440 ms; thêm `directConnection=true` còn ~5 ms | Secret đang chạy thiếu tùy chọn này (manifest trong `server-install` đã có) |
| Đọc một chương ở server | ~1,3 s | 3 truy vấn nối tiếp |
| Một lượt tới Redis từ reader | ~215 ms | Redis ở node control-plane |
| Web gọi reader | thêm ~94 ms mỗi lượt | Web ở node 185579, reader ở 738444 |
| File JS lớn nhất | 343 KB (nén gzip còn 109 KB) | Không bật nén |

Đã có sẵn: tải trước chương kế (`ChapterCache`), service worker lưu 3 chương kế để đọc khi mất mạng.

## Phạm vi

**Làm:** sửa kết nối Mongo, bật nén, đặt web và Redis cạnh reader, cache Redis cho API đọc.

**Không làm:** thay đổi tải trước ở giao diện (người dùng đã bỏ phương án A); CDN; cache HTML trong Redis; cắt một chương thành nhiều đoạn; thư viện `core-redis`; sửa việc tra DNS trong cụm chậm (đo được 0,2–2,7 s, làm việc riêng).

**Không được để xảy ra:** Redis hỏng làm người đọc thấy lỗi; truyện đã gỡ vẫn đọc được lâu.

## Phương án đã chọn

**Cache backend**
- **A (chọn):** cache nguyên câu trả lời của API đọc theo địa chỉ. Ít code; lượt đọc, đề cử trễ tối đa 1 phút.
- B: cache từng loại dữ liệu, xóa đúng khóa. Tươi hơn, nhiều code, dễ sót.
- C: cache cả trang HTML ở web. Chỉ nhanh lần mở đầu.
- Cache trong bộ nhớ reader thay cho Redis: người dùng chọn Redis và dời cạnh reader.

**Giao diện:** giữ nguyên, không thêm tải trước theo link.

## Làm trước: cache Redis

**Hạ tầng**
- Chart Redis đổi `nodeSelector` sang `be-service: "true"`; đặt `maxmemory 128mb`, `maxmemory-policy allkeys-lru`; đổi mật khẩu (mật khẩu cũ đã bị commit), không commit mật khẩu mới.
- Trước khi nâng cấp: đối chiếu chart trong repo với release đang chạy (NodePort đang khác nhau: repo 32019, cụm 32002) và xác định client đang nối vào Redis.
- Redis hiện không có khóa nào, nên không cần chuyển dữ liệu.

**Trong `novel-reader-service`**
- Port `common/port/ResponseCache`; adapter `integrations/redis`; tên cache ở `common/cache/CacheNames.ts`.
- Chỉ cache GET công khai của truyện, chương, thể loại, sitemap. Không cache `/v1/me`, `/v1/internal`, bình luận, đánh giá, lỗi và 404.
- Khóa: `nr:<phiên bản>:<đường dẫn>?<tham số đã sắp xếp>`. Đăng hoặc gỡ truyện/chương thành công thì tăng phiên bản.
- TTL: danh sách, xếp hạng, trang truyện 60 giây; thể loại, sitemap 5 phút; nội dung chương 10 phút.
- Redis quá 50 ms hoặc lỗi thì đọc Mongo, ghi log cảnh báo có giãn cách. Không đưa Redis vào readiness. Không khai `REDIS_URL` thì tắt cache.
- Nếu tăng phiên bản thất bại lúc gỡ truyện, bản cũ còn sống tối đa bằng TTL (10 phút).

## Làm sau (chưa lên plan): việc nhỏ, hiệu quả lớn

1. Thêm `directConnection=true` vào `MONGODB_URI` của `mongodb-secret` trong namespace `dev-tool-application`, rồi khởi động lại các service dùng nó. Secret dùng chung, nên phải liệt kê service bị ảnh hưởng và xin duyệt trước khi đổi.
2. Bật gzip ở ingress-nginx (cấu hình chung trong `server-install`), áp cho cả web và API.
3. Thêm `nodeSelector: be-service: "true"` cho `novel-convert-web`.

Mục 1 quyết định tốc độ của mọi lượt trượt cache.

## Tiêu chí đạt

- Lượt trúng cache trả lời ở server dưới 20 ms (p50).
- Tắt Redis, web và API vẫn đọc được.
- Gỡ truyện: không còn đọc được ngay (Redis bình thường).

## Kiểm thử

- Reader: unit test cho khóa, TTL, đường dẫn được cache; integration test cho trúng/trượt, tăng phiên bản khi đăng/gỡ, Redis lỗi.
- Đo lại thời gian trả lời trên bản chạy thật.
