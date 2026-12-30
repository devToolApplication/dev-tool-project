# Bộ test case: audio qua Flowable của `ai-agent-mcrs`

Phạm vi: kiểm thử theo spec, BPMN và kế hoạch ngày 30/12/2026. Các bài flow/API dùng fake hoặc stub cục bộ; không gọi Keycloak, worker, `tool-mcrs`, `file-mcrs` hay nguồn nội dung thật.

## API và phân quyền

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| API-001 | API audio đã bật; không có access token | Gọi `POST /v1/internal/audio/records` | HTTP `401`; không tạo bản ghi | API | Task 3 |
| API-002 | Có token service account không có `AI_AGENT_AUDIO` | Gọi `GET /v1/internal/audio/records/{id}` | HTTP `403`; không đọc dữ liệu | API | Task 3 |
| API-003 | Token `novel-translate-service` có `AI_AGENT_AUDIO`; nguồn của `azp` đã cấu hình | Gửi `llmType=vieneu-v3`, 1 chương | HTTP `200`; response có đúng `1` record, trạng thái `WAITING`; chưa tạo process và chưa gọi worker | API | Task 3 |
| API-004 | Token có `AI_AGENT_AUDIO`; `llmType` hợp lệ dài `2` ký tự và `40` ký tự | Gửi lần lượt hai request với `llmType` hợp lệ | Cả hai request HTTP `200`; không bị lỗi validation | unit / API | Task 3 |
| API-005 | Token có `AI_AGENT_AUDIO` | Gửi `llmType=vieneu-v3`, `chapters=[]` | HTTP `400`; không tạo bản ghi | API | Task 3 |
| API-006 | Token có `AI_AGENT_AUDIO` | Gửi `llmType=A B` | HTTP `400`; không tạo bản ghi | API | Task 3 |
| API-007 | Token có `AI_AGENT_AUDIO` | Gửi đúng `200` chương, mỗi `novelId` và `chapterId` dài `1` ký tự | HTTP `200`; trả đúng `200` record trạng thái `WAITING` | API | Task 3 |
| API-008 | Token có `AI_AGENT_AUDIO` | Gửi `201` chương | HTTP `400`; không có chương thứ `201` được lưu | API | Task 3 |
| API-009 | Token `job-service` có `AI_AGENT_AUDIO_DISPATCH`; Flowable bật | Gọi `POST /v1/internal/audio/dispatch` khi có chương chờ | HTTP `200`; body `{ "started": true }` nếu có process mới | API | Task 8 |
| API-010 | Token không có `AI_AGENT_AUDIO_DISPATCH` | Gọi `POST /v1/internal/audio/dispatch` | HTTP `403`; không tạo process | API | Task 8 |
| API-011 | `workflow.flowable.enabled=false` | Gọi `POST /v1/internal/audio/dispatch` với token đúng quyền | HTTP `503`; mã lỗi `AI_AGENT_GPU_ENGINE_DISABLED`; không claim chương | API | Task 8 |
| API-012 | Record thuộc `source=novel-translate-service`; caller có `azp` khác | Caller gọi `GET` hoặc `POST cancel` bằng cùng `id` | HTTP `404`; record của source khác không bị lộ | API | Task 3 |
| API-013 | Record `WAITING` thuộc caller; có `id` hợp lệ | Gọi `GET /v1/internal/audio/records/{id}` | HTTP `200`; trả đúng `id`, `novelId`, `chapterId`, trạng thái `WAITING` | API | Task 3 |
| API-014 | Record `WAITING` thuộc caller | Gọi `POST /v1/internal/audio/records/{id}/cancel` | HTTP `200`; trạng thái đổi thành `CANCELLED`; không còn được claim | API | Task 3 |
| API-015 | Record đã `CANCELLED` thuộc caller | Gọi cancel lần hai | HTTP `200`; vẫn là `CANCELLED`; không tạo callback mới | API | Task 3 |
| API-016 | Record đang `RUNNING` hoặc `DONE` | Gọi cancel | HTTP `409`; mã lỗi `AI_AGENT_AUDIO_RECORD_NOT_CANCELLABLE`; trạng thái không đổi | API | Task 3 |

## Gom lô và dispatch

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| DIS-001 | Hai request cùng `source`, cùng `llmType`, mỗi request có `2` chương; tất cả `WAITING` | Gọi `dispatch` sau khi cả hai request đã ghi xong | Có đúng `1` `GpuJob`; job chứa đủ `4` chương; có đúng `1` process với business key bằng `jobId` | flow engine / API | Task 8 |
| DIS-002 | Hai request có cùng `llmType`, mỗi request có chương khác nhau | Chạy đồng thời hai lần `dispatch` | Mỗi chương có đúng một `jobId`; tổng số chương được assign bằng số chương đầu vào; không có hai job cùng claim một chương | unit / flow engine | Task 2, 8 |
| DIS-003 | Một record đã `WAITING`, một record `CANCELLED`, cùng `llmType` | Gọi `dispatch` | Job chỉ chứa record `WAITING`; record `CANCELLED` vẫn `CANCELLED`, không có process gửi nó | unit / flow engine | Task 2, 6, 8 |
| DIS-004 | `GpuJob` trạng thái `NEW`, đã quá `5 phút`, chưa có process | Chạy sweep `dispatch` | Job bị xoá; các record được `unassign`; lần sweep sau có thể gom lại | unit / flow engine | Task 8 |
| DIS-005 | Lỗi ngay khi start process sau khi assign | Chạy `dispatch`, rồi chạy lại sau hơn `5 phút` | Lượt sau trả record về `jobId=null`, vẫn `WAITING`; xoá job mồ côi và gom lại được | unit / flow engine | Task 8 |
| DIS-006 | Job `RUNNING` có dead-letter hoặc process không còn tồn tại | Chạy sweep `dispatch` | Các record chưa xong chuyển `FAILED` với lỗi `FLOW_FAILED`; process/job được dọn | unit / flow engine | Task 8 |
| DIS-007 | Có job đang chạy và có callback `callbackPending=true` | Gọi `dispatch` không có record mới | Callback pending được gửi lại; không tạo job hoặc process thứ hai | unit / flow engine | Task 3, 8 |
| DIS-008 | Có hai `llmType` khác nhau, mỗi loại có chương `WAITING` | Gọi `dispatch` một lần | Có đúng `2` job/process, mỗi job chỉ chứa một `llmType`; không trộn chương | flow engine / API | Task 8 |
| DIS-009 | Không có chương `WAITING`, không có callback pending | Gọi `dispatch` | HTTP `200`; body `{ "started": false }`; không tạo job/process | API | Task 8 |
| DIS-010 | Một job có `200` chương cùng `llmType` | Gọi `dispatch` | Đúng `200` chương được assign vào một job và một process; không bị cắt thành job thứ hai chỉ vì số lượng | flow engine / API | Task 2, 8 |

## Thuê máy

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| RENT-001 | Job mới; fake `acquire` trả rental `READY`, `batchSize=2` | Chạy bước `rent` | `rentalId` được lưu; `machines=1`; `rentalState=NONE`; không lưu `apiKey`/`certPem` vào `flowData` | unit / flow engine | Task 1, 6, 7 |
| RENT-002 | `acquire` trả `FAILED`; `waitingMachineSince` mới `9 phút` | Chạy `rent`, timer rồi `rent` lại sau mỗi `10 phút` | Mỗi lần retry cách `10 phút`; job chưa `FAILED` trước mốc `24 giờ` | flow engine | Task 6, 7 |
| RENT-003 | `acquire` trả `FAILED`; đã chờ `24 giờ 0 phút 1 giây` | Chạy `rent` | `GIVE_UP`; mọi chương chưa xong `FAILED`; flow kết thúc `endFail` | flow engine | Task 6, 7 |
| RENT-004 | `acquire` trả `FAILED`; đã chờ đúng `24 giờ` | Chạy `rent` | `WAITING_MACHINE`; chờ thêm `10 phút` rồi thử lại | flow engine | Task 6, 7 |
| RENT-005 | Rental `INSTALLING` đúng `30 phút` | Chạy `checkMachine` | `INSTALLING`; không gọi `release` | unit / flow engine | Task 6, 7 |
| RENT-006 | Rental `INSTALLING`, thời gian cài `30 phút 1 giây` | Chạy `checkMachine` | Gọi `release` đúng một lần; rental thành `LOST`; record `RUNNING` về `WAITING` | unit / flow engine | Task 6, 7 |
| RENT-007 | Rental `READY`, fake worker còn sức chứa | Chạy `checkMachine` | Trả `READY`; không gọi `release`; không tăng `lostMachines` | unit / flow engine | Task 6, 7 |
| RENT-008 | Rental `READY`, worker trả lỗi mất kết nối ba lần liên tiếp khi poll | Chạy `poll` ba lần, mỗi lần sau `15 giây` | Sau lần thứ ba: gọi `release` đúng một lần; rental `LOST`; chương đang dở quay về `WAITING` | unit / flow engine | Task 6, 7 |
| RENT-009 | Rental `READY`, một việc đang chạy `59 phút 59 giây` | Chạy `poll` | Chưa đánh dấu mất việc do timeout `60 phút` | unit / flow engine | Task 6 |
| RENT-010 | Một việc đang chạy đúng `60 phút`, rồi `60 phút 1 giây` | Chạy `poll` ở từng mốc | Đúng mốc: `RUNNING`; quá mốc: `LOST`, `release` một lần | unit / flow engine | Task 6 |
| RENT-011 | Lô đã mất máy thứ nhất; còn chương chưa xong | Chạy flow để xin máy tiếp | Gọi `release` máy thứ nhất trước khi `acquire` máy thứ hai; `machines=2`; chương đã lưu không gửi lại | flow engine | Task 6, 7 |
| RENT-012 | Lô đã mất hai máy; còn ít nhất một chương chưa xong | Chạy nhánh retry máy lần hai | Không gọi `acquire` máy thứ ba; chương còn lại `FAILED`; flow kết thúc `endFail` | flow engine | Task 6, 7 |

## Gửi, theo dõi, lưu

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| WORK-001 | Rental `READY`, flow `batchSize=2`, profile trả `batchSize=8`, có `5` record `WAITING` | Chạy `submit` và các vòng poll/save đến hết | Worker nhận `2`, `2`, `1` (theo flow, bỏ qua profile); lô kế được submit trước khi tải lô hiện tại; cả `5` record `DONE` | flow engine / e2e cục bộ | Task 6, 7, 12 |
| WORK-002 | Có `2` chương; content source trả một chương có item chữ và một chương chỉ dấu câu | Chạy `submit` | Chương chỉ dấu câu `FAILED` với `EMPTY_CONTENT`; chương có chữ vẫn được gửi worker | unit / flow engine | Task 6 |
| WORK-003 | Worker nhận một batch `2` content và trả HTTP `422` | Chạy `submit` | Gửi lại từng chương; chương hợp lệ được gửi thành công; chương bị worker từ chối `FAILED` với lỗi cụ thể; không retry cả batch vô hạn | unit / flow engine | Task 5, 6 |
| WORK-004 | Worker đang có `5` việc pending, `POST /v1/jobs` trả HTTP `429` | Chạy `submit` | Trạng thái `BUSY`; các record vẫn `WAITING`; flow chờ rồi gọi lại `submit`, không đánh dấu máy hỏng | flow engine | Task 5, 6, 7 |
| WORK-005 | Worker trả `202` và `workerJobId=wj-1`; status lần đầu `running` | Chạy `poll` sau timer | Gọi status mỗi `15 giây`; record vẫn `RUNNING`; không tải file khi status chưa `done` | flow engine | Task 6, 7 |
| WORK-006 | Worker status `done` cho content `c-1`; file audio trả bytes `MP3-1`; source có `fileName=chapter-1.mp3`, `group=novel-1` | Chạy `saveAndSubmitNext` | Gọi file store đúng tên/group; nhận `fileId`; record `DONE`; callback có `fileId` và `translationJobId`; file store nhận đúng bytes `MP3-1` | unit / flow engine | Task 4, 6 |
| WORK-007 | Source không trả `fileName`, `group`; `novelId=n1`, `chapterId=c1` | Lưu kết quả | `fileName=n1-c1.mp3`; `metadata` không có trường `group` | unit / flow engine | Task 4, 6 |
| WORK-008 | Status worker `failed` cho một content trong batch | Chạy `poll` rồi `saveAndSubmitNext` lần đầu | Chương đó được requeue với `attempts=1`, chưa callback `DONE`; các content thành công không bị chạy lại | unit / flow engine | Task 6 |
| WORK-009 | Cùng lô hiện tại đã có `current`; bước lưu bị lỗi sau khi lô kế đã submit | Chạy lại đúng bước `saveAndSubmitNext` | Không submit lại lô kế; không lưu lại/chuyển lại `DONE` cho record đã complete; không tạo file trùng | unit / flow engine | Task 6 |
| WORK-010 | Lỗi đọc hoặc upload của một chương lần đầu; `attempts=0` | Chạy bước xử lý lỗi | Record về `WAITING`, `attempts=1`, đi cùng lô sau; không chuyển `FAILED` ngay | unit / flow engine | Task 6 |
| WORK-011 | Cùng chương tiếp tục lỗi đọc/upload khi `attempts=1` | Chạy retry lần hai | Record `FAILED`; không có lần thử thứ ba; callback báo `FAILED` với `error` khác rỗng | unit / flow engine | Task 6 |
| WORK-012 | `200` chương; flow `batchSize=50` | Chạy đến hết | Đúng `4` việc, mỗi việc `50` chương | flow engine / e2e cục bộ | Task 6, 12 |
| WORK-013 | Worker trả `404` khi lấy status hoặc audio | Chạy adapter | Lỗi được map thành `WorkerUnreachableException`/external unavailable; không coi là worker `FAILED` hợp lệ và không làm lộ header bí mật | unit | Task 5 |

## Lỗi và máy hỏng

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| ERR-001 | `content` endpoint timeout sau khi đã claim `2` chương | Chạy `submit`, engine chạy lại bước | Trước khi ném lỗi `2` chương về `WAITING`; lần chạy lại claim đúng `2` chương đó; không tăng `attempts`; hết retry thì `dispatch` đánh `FAILED` `FLOW_FAILED` | unit / flow engine | Task 4, 6, 8 |
| ERR-002 | Máy `INSTALLING` không chuyển `READY` sau `30 phút 1 giây` | Chạy `checkMachine` | Release máy; các record đang chạy về `WAITING`; flow thử máy thứ hai nếu còn lượt | flow engine | Task 6, 7 |
| ERR-003 | Poll status lỗi mạng lần 1 và lần 2, lần 3 thành công | Chạy ba vòng poll cách nhau `15 giây` | `silences` lần lượt `1`, `2`, `0`; máy không bị release; job tiếp tục `RUNNING` | unit / flow engine | Task 6 |
| ERR-004 | Poll status lỗi mạng lần thứ ba liên tiếp | Chạy poll lần thứ ba | `silences=3`; release máy; record dở về `WAITING`; không gửi lại record đã `DONE` | unit / flow engine | Task 6 |
| ERR-005 | Chương đã lưu `DONE`; máy biến mất trước khi callback hoàn tất | Chạy nhánh mất máy | Chương `DONE` không bị requeue; chỉ chương chưa xong được đưa về `WAITING`/xử lý tiếp | flow engine | Task 6, 7 |
| ERR-006 | Hai máy liên tiếp mất; còn một chương `RUNNING` | Chạy flow đến hết retry máy | Chương còn lại `FAILED`; callback đúng một trạng thái `FAILED`; không có `acquire` thứ ba | flow engine / e2e cục bộ | Task 6, 7, 12 |
| ERR-007 | Rental `toString()` chứa dữ liệu đối tượng có `apiKey=KEY-123`, `certPem=CERT-456` | Gọi `toString()` và kiểm log lỗi | Chuỗi kết quả không chứa `KEY-123` hoặc `CERT-456` | unit | Task 1 |
| ERR-008 | Pod chết sau khi claim, trước khi lưu `workerJobId`; `2` record kẹt `RUNNING` | Chạy lại `submit` | `2` record về `WAITING` rồi được claim lại; không chương nào kẹt | unit / flow engine | Task 6 |
| ERR-009 | Máy `READY` nhưng không nhận `POST /v1/jobs` | Chạy `submit` ba lần | Hai lần đầu `BUSY`; lần ba `release` một lần, `LOST`, sang nhánh đổi máy | unit / flow engine | Task 6, 7 |
| ERR-010 | Worker báo `done` nhưng tải audio lỗi `3` lần liền | Chạy `saveAndSubmitNext` | `release` một lần; chương chưa lưu về `WAITING`; `LOST`; chương đã lưu giữ `DONE` | unit / flow engine | Task 6, 7 |
| RENT-013 | `tool-mcrs` trả `409` (profile bị tắt) | Chạy `rent` | `WAITING_MACHINE`, không ném lỗi; quá `24 giờ` thì `GIVE_UP` | unit / flow engine | Task 4, 6 |
| DIS-011 | Hai `source` khác nhau, cùng `llmType` | `dispatch` rồi `submit` | Một lô; nội dung lấy đúng URL từng nguồn; callback về đúng nguồn | flow engine | Task 6, 8 |

## Huỷ

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| CAN-001 | Record `WAITING`, chưa thuộc job | Gọi cancel rồi gọi `dispatch` | Record `CANCELLED`; `dispatch` không assign và không gửi record lên worker | unit / API / flow engine | Task 3, 6 |
| CAN-002 | Record `WAITING` đã thuộc job nhưng chưa claim | Gọi cancel trước bước `submit` | Cancel trả HTTP `200`; bước `submit` bỏ qua record; không callback `DONE` | unit / flow engine | Task 3, 6 |
| CAN-003 | Record đã `RUNNING` do worker job đã submit | Gọi cancel | HTTP `409`; record vẫn `RUNNING`; worker job không bị huỷ theo hợp đồng hiện có | API / flow engine | Task 3, 6 |
| CAN-004 | Record đã `DONE` | Gọi cancel | HTTP `409`; `fileId` và callback DONE giữ nguyên | API | Task 3 |
| CAN-005 | Record `CANCELLED` nằm cạnh một record hợp lệ trong cùng batch | Chạy `submit` | Worker request không chứa record `CANCELLED`; record hợp lệ vẫn được gửi | unit / flow engine | Task 6 |
| CAN-006 | Hai request cancel đồng thời trên cùng record `WAITING` | Chạy đồng thời hai thao tác cancel | Cả hai không tạo trạng thái mâu thuẫn; record cuối cùng `CANCELLED`; tối đa một chuyển đổi lưu thành công | unit | Task 2, 3 |

## Callback

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| CB-001 | Record hoàn tất; file store trả `fileId=f-1`; `translationJobId=t-1` | Gửi callback DONE | Body có `recordId`, `novelId`, `chapterId`, `status=DONE`, `fileId=f-1`, `translationJobId=t-1`; callback thành công và `callbackPending=false` | unit / API | Task 3, 4, 6 |
| CB-002 | Record thất bại vì `EMPTY_CONTENT` | Gửi callback FAILED | Body có `status=FAILED`, `error=EMPTY_CONTENT`; không có `fileId` hoặc `translationJobId` nếu giá trị null | unit / API | Task 3, 4, 6 |
| CB-003 | Callback endpoint trả lỗi mạng lần đầu | Chạy notifier | Record vẫn `callbackPending=true`; không chuyển record DONE/FAILED ngược lại; không làm fail flow | unit / flow engine | Task 3 |
| CB-004 | Callback còn pending; endpoint lần sau trả HTTP `204` | Chạy `dispatch` resend | Callback được gửi lại đúng một lần cho pending record; đánh dấu `callbackPending=false` | unit / flow engine | Task 3, 8 |
| CB-005 | Retry notifier chạy lại sau timeout ở giữa request | Chạy lại notifier với cùng record đã gửi thành công | Không tạo thông báo trùng theo trạng thái lưu; record vẫn chỉ có một kết quả callback logic | unit / flow engine | Task 3, 6 |
| CB-006 | Callback body có `fileId=null`, `translationJobId=null`, `error=null` | Kiểm tra request adapter | JSON không chứa các trường null; vẫn có `recordId`, `novelId`, `chapterId`, `status` | unit | Task 4 |
| CB-007 | Có `201` record hoàn tất trong một job | Chạy callback theo từng record | Có đúng `201` callback logic, mỗi callback gắn đúng record; không gộp thành một callback không định danh chương | flow engine / e2e cục bộ | Task 3, 6, 12 |

## Chuyển đổi từ SDK và rollback

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| MIG-001 | `ai-agent-mcrs` đã chạy; SDK còn nhận audio; chưa đổi địa chỉ | Gửi request audio từ `novel-translate-service` | Queue gọi base URL cũ của SDK; không có request sang mcrs | API / e2e cục bộ | Task 11, 13 |
| MIG-002 | Đã đặt `AUDIO_QUEUE_BASE_URL` trỏ `ai-agent-mcrs`; `AI_AGENT_SDK_BASE_URL` vẫn dùng cho agent client | Gửi request audio | Queue gọi `POST /v1/internal/audio/records` của mcrs; agent client vẫn gọi URL SDK cũ; không lẫn hai cấu hình | unit / e2e cục bộ | Task 11, 13 |
| MIG-003 | Hai request audio đã tạo ở mcrs; fake source/worker/file đều sẵn sàng | Gọi `dispatch`, chạy flow cục bộ đến xong | Có một job; callback DONE đủ hai chương; mỗi chương có fileId riêng; không gọi hệ thống thật | e2e cục bộ | Task 12 |
| MIG-004 | Flow đang chạy; stub worker bị tắt sau khi submit | Chạy các timer poll/check tiếp theo | Flow release rental hỏng, xin rental mới nếu còn lượt; chương chưa lưu được xử lý lại; chương đã lưu không chạy lại | e2e cục bộ | Task 12 |
| MIG-005 | SDK không còn record `WAITING`/`RUNNING`; mcrs đã sẵn sàng; chưa đổi job scheduler | Kiểm tra trạng thái rồi đổi `audio-dispatch` sang mcrs | Không còn record SDK đang xử lý; scheduler gọi đúng endpoint dispatch của mcrs | thủ công / e2e cục bộ | Task 13 |
| MIG-006 | Đã chuyển queue và scheduler sang mcrs; có một chương test cục bộ | Gửi một chương, theo dõi callback và file | Một record mcrs đi `WAITING → RUNNING → DONE`; callback có file; không phát sinh record mới ở SDK | e2e cục bộ | Task 13 |
| MIG-007 | Deploy mcrs hoặc bước test chương thất bại; chưa gỡ audio khỏi SDK | Đổi `AUDIO_QUEUE_BASE_URL` và địa chỉ scheduler về SDK | Request audio lại đi SDK; không mất record đang có; mcrs không nhận request mới | thủ công / e2e cục bộ | Task 13 |
| MIG-008 | Đã chuyển thành công; chuẩn bị gỡ module audio SDK | Chạy test SDK sau khi xoá module/client/cấu hình theo kế hoạch | `npm test` PASS; không còn import/module audio cũ; realm gỡ role cũ chỉ sau khi xác nhận không rollback | thủ công | Task 13 |
| MIG-009 | Có request chuyển đổi chứa `200` chương | Đổi queue sang mcrs và chạy dispatch cục bộ | Mcrs nhận đủ `200` record và một job; không có request thứ `201` ngầm sinh ra | e2e cục bộ | Task 11, 12, 13 |

## Kiểm tra tham số và cấu hình flow

| ID | Điều kiện ban đầu | Bước | Kết quả mong đợi (giá trị cụ thể) | Mức | Task trong kế hoạch |
|---|---|---|---|---|---|
| VAL-001 | Profile `vieneu-v3` bị tắt, lô `2` chương | Chạy flow | Cả `2` chương `FAILED` `PROFILE_UNAVAILABLE`; không gọi `acquire` | flow engine | Task 6, 7 |
| VAL-002 | Một chương dùng giọng không có trong profile, một chương hợp lệ | Bước kiểm tra | Chương đầu `VOICE_NOT_AVAILABLE`; chương sau `WAITING`; thuê máy | unit / flow engine | Task 6 |
| VAL-003 | Chương dài `100000` và `100001` ký tự | Bước kiểm tra | `100000` hợp lệ; `100001` `CONTENT_TOO_LONG` | unit | Task 6 |
| VAL-004 | Mọi chương đều trống | Chạy flow | Tất cả `EMPTY_CONTENT`; kết thúc "Xong lô"; không thuê máy | flow engine | Task 7 |
| VAL-005 | BPMN test đặt `maxChapterChars=10` | Chương `11` ký tự | `CONTENT_TOO_LONG` mà không đổi code Java | flow engine | Task 7 |
| VAL-006 | Chương hợp lệ lúc kiểm tra, sửa thành trống trước khi gửi | Chạy `submit` | `EMPTY_CONTENT`; không gửi lên máy | unit | Task 6 |

## Review

- Codex (`gpt-6-luna`) viết 80 case; Claude review, sửa 10 case và thêm 5 (ERR-008..010, RENT-013, DIS-011).
- Các chỗ Codex nêu còn hở đã chốt ở mục "Mốc và quy ước" của spec; sơ đồ đã đồng bộ id process, `async`, đường điều kiện và bước `finish`.
- Ba lỗ hổng tìm thêm khi review: record kẹt `RUNNING` khi bước gửi chết giữa chừng; không có đường đổi máy khi máy mất lúc gửi hoặc tải; lỗi `tool-mcrs` lúc xin máy.
- Sau đó thêm 6 case VAL cho bước kiểm tra tham số (tổng 91).
- Chưa case nào được chạy: chưa có code.
