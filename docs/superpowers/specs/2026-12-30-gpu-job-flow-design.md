# Thiết kế: flow chạy job trên máy GPU thuê

Trạng thái: chờ duyệt. Sơ đồ: `2026-12-30-gpu-job-flow.png` (nguồn `.bpmn20.xml`, bản nháp).

## Mục đích
Bên gọi gửi một job (trước mắt là video), `ai-agent-mcrs` tự xin máy, chạy, lưu kết quả, báo lại. Không phải trông máy.

## Cách đã cân nhắc
| Cách | Đánh đổi |
|---|---|
| Ghép khối trong trình dựng flow | Linh hoạt, dễ ghép thiếu bước |
| **Flow cố định, mỗi job một process (đã chọn)** | Đơn giản, hỏng job nào chạy lại job đó; không ưu tiên giữa các job |
| Flow cố định, mỗi loại máy một process | Điều khiển được hàng đợi; process điều phối hỏng thì kẹt mọi job |

## Phạm vi
- Làm: flow, API job, gọi `tool-mcrs`, gọi worker, lưu file, callback.
- Không làm: chạy nhiều máy cùng loại, giao diện web, worker video (spec riêng), chuyển audio sang flow này (đề xuất của Claude: audio giữ nguyên ở `ai-agent-sdk-service`).
- Ràng buộc: audio và flow này **không dùng chung `llmType`**, vì `ai-agent-sdk-service` tự huỷ máy sau khi đọc hết hàng chờ.

## Thành phần (`ai-agent-mcrs`, module mới `modules/gpujob`)
- `api`: `POST /v1/internal/gpu-jobs`, `GET /{id}`, `POST /{id}/cancel`. Chỉ service account; test 401/403/2xx.
- `application`: tạo job, khởi động process, các bước của flow.
- `domain`: `GpuJob`, `GpuJobStatus` (WAITING, RUNNING, DONE, FAILED, CANCELLED), port `GpuRentalPort`, `GpuWorkerPort`, `FileStorePort`.
- `infrastructure`: Mongo `gpu_job`; delegate mỏng; `processes/gpu-job.bpmn20.xml`.
- `integrations`: client `tool-mcrs` (`/v1/internal/rentals`), client worker (HTTPS, chứng chỉ và key của lượt thuê), `file-mcrs`.

## Quy tắc chạy
- Flow chỉ điều phối; một biến `flowData` (`jobId`, `rentalId`, `rentalStatus`, `jobStatus`, `machines`, `waitedHours`). Không lưu API key hay chứng chỉ vào biến: mỗi bước đọc lại từ `tool-mcrs`.
- Business key = id job. Một job chỉ có một process.
- **Không huỷ máy trong flow.** `tool-mcrs` tự huỷ khi rảnh hoặc quá tuổi.
- Hết máy: thử lại mỗi 10 phút, quá 24 giờ thì thất bại.
- Kiểm tra máy mỗi 30 giây, tiến độ mỗi 15 giây.
- Máy lỗi, biến mất, hoặc im lặng 3 lần: xin máy khác, tối đa 2 máy cho một job.
- Máy đầy hàng chờ: chờ rồi gửi lại, không tính là lỗi.
- Huỷ: đánh dấu CANCELLED và dừng theo dõi. Worker chưa có API huỷ nên việc đang chạy trên máy vẫn chạy nốt.
- Lỗi gọi mạng: Flowable chạy lại bước; hết lượt thì job FAILED.
- Lưu kết quả và callback phải gọi lại được mà không tạo file hay thông báo trùng.
- Bật bằng cờ `workflow.flowable.enabled`; dùng Flowable DB sẵn có.

## Giả định về worker
Cùng kiểu HTTP với `tools/tts-worker`: `POST /v1/jobs`, `GET /v1/jobs/{id}`, tải file theo từng content.

## Kiểm thử
Unit cho domain và service; test process với worker và `tool-mcrs` giả cho từng nhánh: xong, hết máy, máy cài lỗi, mất máy hai lần, job lỗi, huỷ.

## Người làm tự quyết
Tên lớp, khuôn request/response, chi tiết cấu hình client.

## Lưu ý triển khai
- Cần role trên `tool-mcrs` và `file-mcrs` cho service account của `ai-agent-mcrs` (đổi Keycloak: hỏi trước).
- `idleMinutes` của profile video nên đủ dài để tải xong file (đề xuất 10).
- Nhánh mới tách từ `master` của `ai-agent-mcrs`.
