# Danh sách audio của truyện tải chậm: spec sửa

## Hiện trạng
- `GET /v1/novels/:novelId/audio` (novel-translate-service) mất 20,5–22 giây với truyện có 20 chương đã có audio (đo 3 lần trên hệ thống thật, 2026-12-25).
- `AudioService.list` (`modules/audio/application/audioService.ts`) đi **lần lượt** từng chương có `fileId`; mỗi chương đọc `approval` rồi `findForChapter` (tối đa 3 lần `findOne`), lấy nguyên bản dịch kèm toàn bộ `segments`. Tất cả chỉ để so `jobId` và đặt cờ `stale`.
- Suy đoán, chưa đo: mỗi lượt đọc chậm thêm vì code không tạo index nào cho `translations`. Chưa xem được index thật trên DB.

## Mục tiêu
- Cùng truyện đó trả về dưới 2 giây; số truy vấn không tăng theo số chương.
- Kết quả giữ nguyên: cùng các trường, cùng thứ tự, cùng nghĩa của `stale`.

Không làm: phân trang, đổi API hoặc web, lưu sẵn cờ `stale`.

## Các cách
| Cách | Được | Mất |
|---|---|---|
| A. Đọc song song (`Promise.all`) | Sửa vài dòng | Vẫn 2–4 truy vấn mỗi chương và tải toàn bộ nội dung dịch; truyện hàng trăm chương vẫn chậm |
| **B. Đọc một lượt (chọn)** | 3 truy vấn cho mọi số chương, không tải `segments` | Thêm một hàm repository; luật chọn bản dịch có ở hai chỗ |
| C. Lưu cờ `stale` khi duyệt/dịch lại | Đọc nhanh nhất | Phải sửa mọi chỗ làm đổi bản dịch, dễ sót |

## Thiết kế (cách B)
1. `TranslationRepository.publishedJobIds(novelId, chapterIds, approved)` trả `Map<chapterId, jobId>` theo đúng luật của `findForChapter`: bản được duyệt nếu còn tồn tại, không thì bản `PASSED` mới nhất, không thì bản mới nhất. Một aggregation, chỉ chiếu `chapterId, jobId, status, createdAt`.
2. `AudioService.list`: đọc `audioRepo.list`, `approvalRepo.listByNovel`, rồi `publishedJobIds` cho các chương có `fileId` (không có chương nào thì không truy vấn). `stale = có jobId và jobId khác translationJobId`.
3. Index `{ novelId: 1, chapterId: 1, createdAt: -1 }` cho `translations`, tạo khi khởi động như `genreRepository`. Tạo index chỉ thêm, không sửa dữ liệu.

## Kiểm thử
- Unit: bản duyệt thắng bản `PASSED` mới hơn; bản duyệt không còn thì về `PASSED`; không có `PASSED` thì bản mới nhất; chương không có bản dịch thì `stale=false`.
- `list` không gọi `findForChapter`, và không truy vấn bản dịch khi không chương nào có file.
- `npm test`, `npm run build` đạt 100%.
- Sau deploy: đo lại endpoint trên hệ thống thật, ghi thời gian trước và sau.

## Triển khai
Nhánh `feature/20261224_chapter_audio`, rồi `master` và build Jenkins `novel-translate-service`.
