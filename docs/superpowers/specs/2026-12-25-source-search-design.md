# Tìm nguồn truyện: "Tải thêm" và API batch chi tiết sách

## Vì sao
- Màn hình chỉ cho xem 30 cuốn đầu; người dùng muốn tìm tiếp.
- Mỗi cuốn trong danh sách gọi một request chi tiết. Rule FE 8.10 yêu cầu gọi theo batch.

## Hiện trạng (đã kiểm 2026-12-25)
- Duyệt: nguồn có hơn 100 trang (30 cuốn/trang). BE nhận `page`, web không gửi.
- Tìm theo từ khoá: nguồn báo `1/3` nhưng xin trang 2, 3 (POST, GET, có cookie) đều trả trang 1. Chỉ lấy được 30 kết quả đầu.
- Chi tiết một cuốn (`GET /v1/source/piaotia/books/:category/:id`) mất khoảng 1–15 giây theo log: BE tải trang sách rồi dịch giới thiệu từng đoạn.
- Web gọi chi tiết cho từng cuốn, 3 cuốn một lúc (`source-search.store.ts`, `loadDetails`).

## Mục tiêu
- Duyệt được trang tiếp theo, nối vào danh sách đang có.
- Một trang danh sách chỉ cần **một** request chi tiết, và mô tả vẫn hiện dần như hiện nay.

Không làm: phân trang cho tìm theo từ khoá (nguồn không cho), sửa bộ lọc thể loại/sắp xếp, tìm bằng tiếng Việt, lưu chi tiết sách vào database.

## 1. Nút "Tải thêm" (chỉ web)
- Cuối danh sách khi đang duyệt, có đủ 30 cuốn ở trang vừa tải. Bấm thì gọi `browse` với `page + 1` cùng bộ lọc, nối cuốn mới, bỏ cuốn trùng `bookPath`.
- Đang tải: nút hiện vòng xoay. Lỗi: giữ danh sách, hiện thông báo, bấm lại được.
- Trang không có cuốn mới: ẩn nút. Đổi bộ lọc hoặc tìm mới: về trang 1, huỷ request đang dở.
- Tìm theo từ khoá và đủ 30 kết quả: hiện "Chỉ xem được 30 kết quả đầu, hãy gõ tên cụ thể hơn", không có nút.

## 2. API batch chi tiết
### Các cách
| Cách | Được | Mất |
|---|---|---|
| A. Một request, trả khi xong hết | Đơn giản nhất | 30 cuốn mất chừng vài chục giây (ước tính), trong lúc đó không cuốn nào có mô tả |
| B. Chia lô 6 cuốn | Đơn giản, hiện theo lô | Vẫn gọi lặp 5 lần |
| **C. Một request, BE trả từng dòng (đề xuất)** | Đúng rule, mô tả hiện dần | Code phức tạp hơn; phản hồi không bọc `BaseResponse`; phải tắt đệm ở proxy |

### Thiết kế theo cách C
- `POST /v1/source/piaotia/books/details`, quyền `NOVEL_TRANSLATE_READ`, body `{ "bookPaths": ["1/2", ...] }`: 1–30 phần tử, mỗi phần tử khớp `^\d+/\d+$`, sai thì 400.
- Phản hồi `application/x-ndjson`, header `X-Accel-Buffering: no`. Mỗi cuốn một dòng ngay khi xong: `{"bookPath":"1/2","detail":{...}}` hoặc `{"bookPath":"1/2","error":true}`.
- BE lấy 3 cuốn một lúc như web đang làm, để không dồn tải lên trang nguồn. Client ngắt thì dừng lấy cuốn chưa bắt đầu.
- Web đọc dần phần đã nhận, bỏ dòng chưa trọn. Cuốn lỗi thì bỏ qua như hiện nay.
- API một cuốn giữ nguyên.

Batch giảm số request, **không** làm tổng thời gian ngắn hơn.

## Kiểm thử
- BE: body sai trả 400; 401/403; một cuốn lỗi không làm hỏng các cuốn khác; không quá 3 cuốn cùng lúc.
- Web: `loadMore` nối và bỏ trùng; hết trang thì ẩn nút; lỗi giữ danh sách; tìm mới huỷ request cũ; một trang gọi chi tiết đúng một lần; dòng nhận nửa chừng không làm lỗi.
- `npm test`, build đạt ở cả hai repo. Sau deploy: bấm thử trên web thật, kiểm mô tả hiện dần qua proxy.
