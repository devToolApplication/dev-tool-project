# Màn "Cấu hình job" (Job Scheduler)

## Vì sao
Menu Job Scheduler chỉ có "Danh mục service". Màn job cũ (`features/admin/job-scheduler`) bị xoá khi dựng lại frontend (commit `59164a29`, 2026-08-21) và chưa làm lại, nên muốn xem, bật, tắt job phải gọi API.

## Hiện trạng BE (job-service, không cần sửa)
`/v1/admin/job-configs`: danh sách (lọc `keyword`, `enabled`, `lastStatus`; phân trang), xem, tạo, sửa, xoá, `actions/enable|disable|run`, `/:code/runs`. Danh sách đã trả sẵn `lastStatus`, `lastRunAt`, nên không phải gọi thêm cho từng dòng (rule 8.10).

Ràng buộc từ BE:
- Tạo/sửa chỉ nhận `auth` là `NONE` hoặc `SECRET_REF`. Job cũ còn auth viết thẳng (`KEYCLOAK_CLIENT_CREDENTIALS`, giá trị trả về bị che `***`).
- Job kiểu `SERVICE` xác thực theo service trong danh mục, không có `auth` riêng.
- `enabled` mặc định là `true` khi tạo.

## Mục tiêu
Làm trên web được mọi việc API đang cho: xem, lọc, tạo, sửa, xoá, bật/tắt, chạy ngay, xem lịch sử chạy. Dùng được ở 375px.

Không làm: sửa BE, quản lý secret, lịch sử chạy toàn cục, trình dựng cron bằng hình.

## Cách làm
| Cách | Được | Mất |
|---|---|---|
| **A. Một trang danh sách, form và lịch sử trong drawer (chọn)** | Giống "Danh mục service", dùng lại khung `app-list-page` | Lịch sử dài xem hơi chật |
| B. Thêm trang chi tiết job | Rộng cho lịch sử, có link riêng | Thêm route, component, điều hướng |
| C. Chép lại màn cũ | Ít viết mới | Code theo kiến trúc cũ, trái rule FE hiện tại |

## Thiết kế
- Menu: thêm "Cấu hình job" (`/job-scheduler/jobs`) phía trên "Danh mục service"; `/job-scheduler` mở trang này. Quyền xem `JOB_SCHEDULER_READ`; tạo/sửa/xoá `JOB_SCHEDULER_WRITE`; bật/tắt/chạy `JOB_SCHEDULER_RUN`.
- Bảng: tên + mã, đích (service + đường dẫn, hoặc URL), cron + múi giờ, trạng thái bật, lần chạy cuối + kết quả. Lọc theo từ khoá, bật/tắt, kết quả cuối.
- Thao tác dòng: sửa, bật/tắt, chạy ngay, lịch sử, xoá. **Chạy ngay** và **xoá** phải xác nhận.
- Form (drawer):
  - Cơ bản: mã (không đổi khi sửa), tên, mô tả, cron, múi giờ, bật.
  - Đích: loại `SERVICE` (chọn service, đường dẫn, method) hoặc `URL` (URL, method, chọn secret); header và body dạng JSON.
  - Nâng cao (đóng sẵn): timeout, thử lại, chạy chồng, lỡ lịch.
- **Job mới mặc định tắt** (khác BE) để không chạy trước khi người tạo kiểm lại.
- Sửa job có auth viết thẳng: báo rõ phải chọn secret hoặc "không xác thực", không cho lưu khi chưa chọn; không gửi `***` lên BE.
- Sửa job giữ nguyên các trường form không hiện.
- Lịch sử (drawer): thời điểm, kiểu chạy, trạng thái, thời lượng, mã HTTP, lỗi; lọc theo trạng thái; phân trang.
- Lỗi hiện `errorMessage` của BE, kể cả lỗi cron sai.

## Kiểm thử
- Spec cho api service, mapper, store, page, form: lọc, bật/tắt, xác nhận chạy ngay, job mới gửi `enabled:false`, job auth cũ, JSON sai không cho lưu, ẩn nút theo quyền.
- `npm test`, `npm run build`; chụp 375px và 1440px.
