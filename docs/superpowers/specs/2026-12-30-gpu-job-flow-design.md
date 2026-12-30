# Thiết kế: flow chạy job trên máy GPU thuê

Trạng thái: đã duyệt. Sơ đồ: `2026-12-30-gpu-job-flow.png` (nguồn `.bpmn20.xml`, bản nháp).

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
- **Một job = một lô chương**: mọi chương đang chờ cùng `llmType` tại lúc job quét (kể cả gửi ở nhiều lần) chạy chung một process.

## Hợp đồng với bên gọi (giữ nguyên như sdk đang chạy)
- `POST /v1/internal/audio/records` `{llmType, chapters[1..200]{novelId, chapterId}}` → `records[{id, novelId, chapterId}]`. Chỉ lưu bản ghi WAITING, chưa chạy gì. Chương đang chờ hoặc đang chạy thì trả bản ghi cũ.
- `GET /v1/internal/audio/records/{id}`; `POST .../{id}/cancel` (409 nếu đã chạy hoặc đã xong).
- Nguồn lấy theo `azp` của token; nội dung và callback theo cấu hình `AUDIO_SOURCES`. Chữ được lấy lúc gửi lên máy, không lưu.
- Callback `{recordId, novelId, chapterId, status DONE|FAILED, fileId?, translationJobId?, error?}`.
- Tên file và group trên Pinata lấy từ nguồn; không có thì `<novelId>-<chapterId>.mp3`.
- `POST /v1/internal/audio/dispatch` → `{started}`: `job-service` gọi theo lịch (job `audio-dispatch`, trỏ sang `ai-agent-mcrs`). Đây là chỗ duy nhất khởi động flow.

## Khi job gọi `dispatch`
- Mỗi `llmType` có chương chờ chưa thuộc lô nào: gán các chương đó vào một lô mới (gán nguyên tử, hai lần gọi chồng nhau không tạo hai lô cho một chương) rồi chạy process. Không có giới hạn số lô đang chạy.
- Lô đã gán chương nhưng không có process (lỗi lúc khởi động): trả chương về hàng chờ.
- Gửi lại callback còn nợ.
- Job không theo dõi process; việc đó do đồng hồ trong flow làm.

## Thành phần (`ai-agent-mcrs`, module mới `modules/gpujob`; API audio nằm ở `modules/gpujob/api`)
- `api`: bốn endpoint audio ở trên. Chỉ service account; test 401/403/2xx.
- `application`: nhận chương, gom lô và khởi động process, các bước của flow.
- `domain`: `GpuJob` (lô), `AudioRecord` (chương; WAITING, RUNNING, DONE, FAILED, CANCELLED), port `GpuRentalPort`, `GpuWorkerPort`, `FileStorePort`.
- `infrastructure`: Mongo `gpu_job`, `gpu_audio_record` (không dùng `audio_records` của sdk vì chung database); delegate mỏng; `processes/gpu-job.bpmn20.xml`.
- `integrations`: client `tool-mcrs` (`/v1/internal/rentals`), client worker (HTTPS, chứng chỉ và key của lượt thuê), `file-mcrs`, nguồn nội dung và callback.

## Quy tắc chạy
- Flow chỉ điều phối; một biến `flowData`, phần riêng ở `flowData.variableData` (`jobId`, `rentalState`, `workState`, `next`, `machines`). Danh sách chương và số lần thử nằm ở Mongo, không nằm trong biến. Không lưu API key hay chứng chỉ vào biến: mỗi bước đọc lại từ `tool-mcrs`.
- Business key = id job. Một lô chỉ có một process.
- **Flow chỉ huỷ máy hỏng** (cài lỗi, quá 30 phút chưa sẵn sàng, im lặng 3 lần, quá 60 phút một việc), vì `tool-mcrs` sẽ trả lại máy còn sống cho lần xin kế. Máy tốt không huỷ; `tool-mcrs` tự huỷ khi rảnh hoặc quá tuổi.
- Hết máy: thử lại mỗi 10 phút, quá 24 giờ thì thất bại.
- Kiểm tra máy mỗi 30 giây, tiến độ mỗi 15 giây.
- Máy lỗi, biến mất, hoặc im lặng 3 lần: xin máy khác, tối đa 2 máy cho một lô. Chương đã lưu không chạy lại; chương đang dở quay về chờ.
- Gom chương như đang chạy: mỗi lần gửi `batchSize` chương (tham số của flow) trong một việc trên worker, để máy đọc gộp giữa các chương. Gửi lô kế trước khi tải lên lô vừa xong.
- Máy đầy hàng chờ (429, tối đa 5 việc): chờ rồi gửi lại, không tính là lỗi.
- Chương trống, chỉ có dấu câu hoặc thiếu nội dung: chương đó thất bại ngay, lô chạy tiếp. Worker từ chối cả lô (422): gửi lẻ từng chương để tìm đúng chương hỏng.
- Đọc hoặc tải lên lỗi: chương đó quay về chờ và đi cùng lô sau, tổng tối đa 2 lần. Callback báo theo từng chương.
- Callback lỗi: gửi lại cho tới khi được, không làm chương thất bại.
- Huỷ theo từng chương: chỉ huỷ được chương chưa gửi lên máy (đang chạy thì 409); lô bỏ qua chương đã huỷ.
- Lỗi gọi mạng: Flowable chạy lại bước; hết lượt thì các chương chưa xong của lô FAILED.
- Lưu kết quả và callback phải gọi lại được mà không tạo file hay thông báo trùng.
- Bật bằng cờ `workflow.flowable.enabled`; dùng Flowable DB sẵn có.

## Mốc và quy ước
- "Quá N" là lớn hơn N: đúng 30 phút, 60 phút, 24 giờ thì chưa tính là quá.
- Mỗi chương gửi đi tối đa 2 lần.
- Lô chốt danh sách chương lúc job quét; chương gửi sau đó vào lô sau.
- Callback bỏ hẳn trường không có giá trị; gửi lại ở mỗi lần `dispatch`, không backoff.
- Request sai định dạng: 400.
- Gửi hoặc tải không được vì máy mất liên lạc 3 lần: huỷ máy, sang nhánh đổi máy.
- `tool-mcrs` báo lỗi khi xin máy: coi như hết máy, thử lại.
- Trả địa chỉ về sdk khi chuyển hỏng: để `ai-agent-mcrs` chạy nốt chương đã nhận trước khi đổi.

## Kiểm tra tham số (bước đầu của flow, trước khi thuê máy)
Mọi kiểm tra để chạy audio nằm ở flow của `ai-agent-mcrs`; bên gọi chỉ gửi sự kiện.
| Kiểm tra | Sai thì |
|---|---|
| `llmType` có profile đang bật ở `tool-mcrs` | mọi chương của lô `PROFILE_UNAVAILABLE` |
| Lấy được nội dung | chương đó nhận lỗi của nguồn (`NOT_TRANSLATED`, `CONTENT_MISSING`) |
| Có chữ hoặc số | `EMPTY_CONTENT` |
| Không quá `maxChapterChars` | `CONTENT_TOO_LONG` |
| Giọng nào cũng có trong profile | `VOICE_NOT_AVAILABLE` |

Không còn chương hợp lệ thì kết thúc, không thuê máy. Lúc gửi lên máy kiểm tra lại vì chữ lấy lại từ nguồn.
API chỉ kiểm tra khuôn request (400). `translate` vẫn giữ kiểm tra lúc lưu cài đặt giọng để báo lỗi ngay trên web (đề xuất của Claude).

## Tham số ở cấu hình flow
Khai trên bước trong file BPMN (`flowable:field`), không viết cứng trong Java, không để ở biến môi trường. Đổi giá trị là sửa BPMN và deploy.
| Tham số | Bước | Giá trị |
|---|---|---|
| `batchSize` | Gửi, lưu | 8 (không quá 50, là trần của worker) |
| `maxChapterChars` | Kiểm tra tham số | 100000 |
| `machineWaitLimit` | Xin máy | PT24H |
| `installLimit` | Kiểm tra máy | PT30M |
| `workLimit` | Kiểm tra tiến độ | PT60M |
| `maxSilences` | Gửi, theo dõi, lưu | 3 |
| `maxAttempts` | Lưu | 2 |
| số máy mỗi lô | điều kiện "Còn đổi máy được?" | 2 |
| chu kỳ chờ | các timer | 30 giây, 15 giây, 10 phút |

Giới hạn số chương do `ai-agent-mcrs` quyết định: `batchSize` trong profile của `tool-mcrs` không dùng cho audio nữa, và `translate` bỏ trần 50 ở API lấy nội dung.

## Giả định về worker
Cùng kiểu HTTP với `tools/tts-worker`: `POST /v1/jobs`, `GET /v1/jobs/{id}`, tải file theo từng content.

## Kiểm thử
Unit cho domain và service; test process với worker và `tool-mcrs` giả cho từng nhánh: xong, hết máy, máy cài lỗi, mất máy hai lần, máy đầy, chương không có nội dung, chương lỗi hai lần, lô bị từ chối, huỷ, tạo trùng chương, gom hai lần gửi vào một lô, `dispatch` gọi chồng nhau.

## Người làm tự quyết
Tên lớp, khuôn request/response, chi tiết cấu hình client.

## Chuyển đổi
1. Đưa `ai-agent-mcrs` lên với API mới (chưa ai gọi).
2. Ngừng gửi chương mới, chờ hàng chờ của sdk hết (không chuyển bản ghi cũ; id cũ sẽ không tra được ở service mới).
3. Đổi địa chỉ trong `novel-translate-service` sang `ai-agent-mcrs`, trỏ job `audio-dispatch` ở `job-service` sang `ai-agent-mcrs`.
4. Chạy thử 1 chương thật (tốn tiền thuê máy: hỏi trước).
5. Gỡ module audio, client `tool-mcrs`, cấu hình `AUDIO_SOURCES` khỏi sdk.

Hỏng ở bước 3 hoặc 4: trả địa chỉ của `novel-translate-service` và của job về sdk.

## Lưu ý triển khai
- Service account của `ai-agent-mcrs` cần quyền gọi `tool-mcrs`, `file-mcrs`, hai endpoint audio của `novel-translate-service`; `novel-translate-service` cần quyền gọi `ai-agent-mcrs` (đổi Keycloak: hỏi trước).
- `job-service` cần quyền gọi `dispatch` của `ai-agent-mcrs`.
- `idleMinutes` của profile đủ dài để tải xong file.
- Nhánh mới tách từ `master` của `ai-agent-mcrs`.
