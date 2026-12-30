# Thiết kế: flow chạy job trên máy GPU thuê

Trạng thái: chờ duyệt. Sơ đồ: `2026-12-30-gpu-job-flow.png` (nguồn `.bpmn20.xml`, bản nháp).

## Mục đích
`ai-agent-mcrs` nhận job (audio trước, video sau), tự xin máy, chạy, lưu kết quả, báo lại. Phần audio ở `ai-agent-sdk-service` được chuyển sang đây và **xoá khỏi sdk** (người dùng quyết định).

## Cách đã cân nhắc
| Cách | Đánh đổi |
|---|---|
| Ghép khối trong trình dựng flow | Linh hoạt, dễ ghép thiếu bước |
| **Flow cố định, mỗi job một process (đã chọn)** | Đơn giản, hỏng job nào chạy lại job đó; không ưu tiên giữa các job |
| Flow cố định, mỗi loại máy một process | Điều khiển được hàng đợi; process điều phối hỏng thì kẹt mọi job |

## Phạm vi
- Làm: flow, API, chuyển audio từ sdk sang, đổi `novel-translate-service` sang gọi service mới, gỡ audio khỏi sdk.
- Không làm: chạy nhiều máy cùng loại, giao diện web, worker video (spec riêng), đổi worker TTS.
- Một job audio = một chương.

## Hợp đồng với bên gọi (giữ nguyên như sdk đang chạy)
- `POST /v1/internal/audio/records` `{llmType, chapters[1..200]{novelId, chapterId}}` → `records[{id, novelId, chapterId}]`. Chương đang chờ hoặc đang chạy thì trả bản ghi cũ, không tạo process thứ hai.
- `GET /v1/internal/audio/records/{id}`; `POST .../{id}/cancel` (409 nếu đã chạy hoặc đã xong).
- Nguồn lấy theo `azp` của token; nội dung và callback theo cấu hình `AUDIO_SOURCES`. Chữ được lấy lúc gửi lên máy, không lưu.
- Callback `{recordId, novelId, chapterId, status DONE|FAILED, fileId?, translationJobId?, error?}`.
- Tên file và group trên Pinata lấy từ nguồn; không có thì `<novelId>-<chapterId>.mp3`.
- Không còn `/dispatch`: tạo bản ghi là process chạy luôn.

## Thành phần (`ai-agent-mcrs`, module mới `modules/gpujob`; API audio nằm ở `modules/gpujob/api`)
- `api`: ba endpoint audio ở trên. Chỉ service account; test 401/403/2xx.
- `application`: tạo job, khởi động process, các bước của flow.
- `domain`: `GpuJob`, `GpuJobStatus` (WAITING, RUNNING, DONE, FAILED, CANCELLED), port `GpuRentalPort`, `GpuWorkerPort`, `FileStorePort`.
- `infrastructure`: Mongo `gpu_job`; delegate mỏng; `processes/gpu-job.bpmn20.xml`.
- `integrations`: client `tool-mcrs` (`/v1/internal/rentals`), client worker (HTTPS, chứng chỉ và key của lượt thuê), `file-mcrs`, nguồn nội dung và callback.

## Quy tắc chạy
- Flow chỉ điều phối; một biến `flowData` (`jobId`, `rentalId`, `rentalStatus`, `jobStatus`, `machines`, `attempts`, `waitedHours`). Không lưu API key hay chứng chỉ vào biến: mỗi bước đọc lại từ `tool-mcrs`.
- Business key = id job. Một job chỉ có một process.
- **Không huỷ máy trong flow.** `tool-mcrs` tự huỷ khi rảnh hoặc quá tuổi.
- Hết máy: thử lại mỗi 10 phút, quá 24 giờ thì thất bại.
- Kiểm tra máy mỗi 30 giây, tiến độ mỗi 15 giây.
- Máy lỗi, biến mất, hoặc im lặng 3 lần: xin máy khác, tối đa 2 máy cho một job.
- Máy đầy hàng chờ (429, tối đa 5 job): chờ rồi gửi lại, không tính là lỗi.
- Chương trống, chỉ có dấu câu, thiếu nội dung, hoặc worker từ chối (422): thất bại ngay, không thử lại.
- Đọc hoặc tải lên lỗi: thử lại một lần (tổng 2 lần).
- Callback lỗi: gửi lại cho tới khi được, không làm job thất bại.
- Mỗi chương gửi riêng nên máy gộp đoạn trong một chương, không gộp giữa các chương như hiện nay; chậm hơn một chút, chưa đo.
- Huỷ: đánh dấu CANCELLED và dừng theo dõi. Worker chưa có API huỷ nên việc đang chạy trên máy vẫn chạy nốt.
- Lỗi gọi mạng: Flowable chạy lại bước; hết lượt thì job FAILED.
- Lưu kết quả và callback phải gọi lại được mà không tạo file hay thông báo trùng.
- Bật bằng cờ `workflow.flowable.enabled`; dùng Flowable DB sẵn có.

## Giả định về worker
Cùng kiểu HTTP với `tools/tts-worker`: `POST /v1/jobs`, `GET /v1/jobs/{id}`, tải file theo từng content.

## Kiểm thử
Unit cho domain và service; test process với worker và `tool-mcrs` giả cho từng nhánh: xong, hết máy, máy cài lỗi, mất máy hai lần, máy đầy, chương không có nội dung, job lỗi hai lần, huỷ, tạo trùng chương.

## Người làm tự quyết
Tên lớp, khuôn request/response, chi tiết cấu hình client.

## Chuyển đổi
1. Đưa `ai-agent-mcrs` lên với API mới (chưa ai gọi).
2. Ngừng gửi chương mới, chờ hàng chờ của sdk hết (không chuyển bản ghi cũ; id cũ sẽ không tra được ở service mới).
3. Đổi địa chỉ trong `novel-translate-service` sang `ai-agent-mcrs`, tắt job `audio-dispatch` ở `job-service`.
4. Chạy thử 1 chương thật (tốn tiền thuê máy: hỏi trước).
5. Gỡ module audio, client `tool-mcrs`, cấu hình `AUDIO_SOURCES` khỏi sdk.

Hỏng ở bước 3 hoặc 4: trả địa chỉ về sdk và bật lại job.

## Lưu ý triển khai
- Service account của `ai-agent-mcrs` cần quyền gọi `tool-mcrs`, `file-mcrs`, hai endpoint audio của `novel-translate-service`; `novel-translate-service` cần quyền gọi `ai-agent-mcrs` (đổi Keycloak: hỏi trước).
- `idleMinutes` của profile đủ dài để tải xong file.
- Nhánh mới tách từ `master` của `ai-agent-mcrs`.
