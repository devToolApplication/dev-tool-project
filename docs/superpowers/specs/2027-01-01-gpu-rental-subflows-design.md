# Tách thuê máy và huỷ máy thành sub process, chuyển luồng audio sang dùng

## Mục đích

Sắp có luồng làm video từ truyện đã dịch, cũng phải thuê máy GPU. Phần thuê máy và huỷ máy tách thành hai
sub process BPMN riêng, luồng nào cần thì gọi. Luồng audio chuyển sang dùng trước.

## Phạm vi

- Hai sub process mới trong `ai-agent-mcrs`: thuê máy, huỷ máy.
- `gpu-audio` gọi hai sub process đó bằng `callActivity`.
- Xong job thì huỷ máy ngay nếu không job nào khác cần.

## Ngoài phạm vi

- Luồng video (đợt 2, chờ biết hai cơ chế render nằm ở đâu).
- Đổi cách gom lô, gửi chương, lưu audio, gọi lại `novel-translate-service`.
- Đổi API, màn hình web, `tool-mcrs`.
- Đổi tên các bước cũ theo rule đặt tên, thêm `boundaryEvent` cho các bước cũ.

## Điều không được xảy ra

- Huỷ máy đang được job khác dùng.
- Chương kẹt ở trạng thái đang chạy vì luồng con chết mà không ai biết.
- Job đang chạy dở lúc deploy bị đổi hành vi giữa chừng.
- Một job thuê quá 2 máy.

## Các cách đã cân nhắc

| Cách | Đổi lại |
|---|---|
| **Sub process gọi bằng `callActivity` (đã chọn)** | thuê và huỷ nằm một chỗ, audio và video dùng chung; phải truyền biến giữa luồng cha và con, và kiểm tra job chết ở cả luồng con |
| Chép các bước thuê máy sang từng file BPMN, dùng chung delegate | ít rủi ro với audio đang chạy; sửa một bước phải sửa nhiều file |
| Sub process nhúng trong từng file | gọn hình vẽ; vẫn chép lặp, không dùng chung được |

## Thiết kế

### Luồng thuê máy: `aiAgent.gpu.rent.sub` (`processes/gpu-rent.bpmn20.xml`)

![Thuê máy](assets/2027-01-01-gpu-rent-flow.png)

- Xin máy. Hết máy thì 10 phút xin lại, quá 24 giờ thì trả `GIVE_UP`.
- Có máy thì 30 giây kiểm tra một lần tới khi cài xong (giới hạn cài như hiện tại).
- Cài lỗi: gọi luồng huỷ máy (máy hỏng), bỏ mã máy khỏi job. Còn được đổi (dưới 2 máy) thì xin máy khác, hết thì trả `LOST`.
- Kết quả trả về luồng cha trong `rentalState`: `READY`, `GIVE_UP` hoặc `LOST`.

### Luồng huỷ máy: `aiAgent.gpu.release.sub` (`processes/gpu-release.bpmn20.xml`)

![Huỷ máy](assets/2027-01-01-gpu-release-flow.png)

- Máy hỏng: huỷ ngay.
- Máy còn tốt: chỉ huỷ khi **không còn job nào khác cùng loại model** ở trạng thái `NEW` hoặc `RUNNING`.
  Xét theo loại model (`llmType`) vì `tool-mcrs` đưa lại cùng một máy cho mọi job cùng loại, kể cả job chưa
  kịp ghi mã máy.
- Huỷ lỗi: 30 giây thử lại, tối đa 3 lần. Vẫn lỗi thì ghi log `GPU_RELEASE_FAILED` và kết thúc bình
  thường; `tool-mcrs` tự huỷ máy rảnh. Huỷ lỗi không bao giờ làm job thất bại.

### Luồng audio

![Audio](assets/2027-01-01-gpu-audio-flow.png)

Khác với hiện tại:

- "Xin máy", "chờ", "kiểm tra máy" thay bằng một ô gọi luồng thuê máy.
- Mất máy khi gửi, hỏi tiến độ hoặc lưu: gọi luồng huỷ máy, rồi bước mới **bỏ máy và trả chương đang chạy về
  hàng đợi** (cách tính số lần thử giữ như hiện tại), rồi xin máy khác nếu còn được đổi. Huỷ phải đi trước vì
  bước bỏ máy xoá mã máy khỏi job.
- Xong việc: "Kết thúc lô" rồi gọi luồng huỷ máy.
- Các bước gửi, hỏi tiến độ, lưu chỉ **báo** mất máy, không tự huỷ máy nữa.

Giữ nguyên: mọi thời gian chờ, ngưỡng, lý do lỗi của chương, giới hạn 2 máy, nội dung gọi lại.

### Nối luồng cha và con

- `callActivity` dùng chung `flowData` (`inheritVariables`), trả `flowData` về cha, giữ business key.
- Số máy đã thuê nằm trong `flowData` nên giới hạn 2 máy tính chung cho cả cha và con.
- Trạng thái máy của job (mã máy, giờ thuê, giờ bắt đầu chờ) vẫn ở `GpuJob`. Job video sau này cũng là một
  `GpuJob`, nên đợt này không thêm lớp trừu tượng.
- **Phát hiện job chết:** hiện chỉ tìm job hết retry trong luồng cha (`FlowableGpuFlowEngine.isDead`). Phải
  tìm cả trong luồng con, nếu không chương kẹt mãi. Bỏ một job thì luồng con bị xoá theo.

### Code

Trong `modules/gpujob`:

- `application`: bước huỷ máy trả về `KEPT`, `RELEASED` hoặc `FAILED`; `GpuMachines` tách làm hai việc
  (trả chương về hàng đợi, huỷ máy).
- `infrastructure/engine`: thêm delegate huỷ máy và trả chương; `isDead` xét cả luồng con.
- `domain` và `integrations` không đổi, trừ `enum` kết quả huỷ.

### Khi deploy

Job đang chạy dở vẫn theo bản BPMN cũ nhưng gọi **delegate mới**, mà delegate mới không còn tự huỷ máy.
Vì vậy chỉ deploy khi không còn job audio nào ở trạng thái `RUNNING`, kiểm tra ngay trước khi deploy.
Rollback cũng theo điều kiện đó. (Quyết định của Claude; cách khác là chạy song song hai process key theo
mục 13 của rule Flowable, tốn thêm một bộ delegate cũ.)

## Rủi ro còn lại

- Huỷ máy khi xong thì job đến ngay sau phải chờ thuê và cài lại.
- Job mới được tạo đúng lúc đang huỷ có thể nhận máy sắp mất; nó sẽ thấy mất máy và xin máy khác, tính vào
  giới hạn 2 máy.

## Tiêu chí nghiệm thu

| Mã | Tiêu chí |
|---|---|
| AC-01 | Audio chạy đường chính với hai sub process: chương `DONE`, job `DONE`, máy được huỷ đúng một lần |
| AC-02 | Còn job khác cùng loại đang `NEW`/`RUNNING` thì xong job không huỷ máy |
| AC-03 | Hết máy thì chờ và xin lại; quá 24 giờ thì chương lỗi với lý do như hiện tại |
| AC-04 | Máy lỗi lúc cài: huỷ, xin máy khác; lỗi máy thứ hai thì job `FAILED` |
| AC-05 | Mất máy lúc gửi, hỏi tiến độ, lưu: chương dở về hàng đợi, đổi máy, chạy tiếp; không quá 2 máy |
| AC-06 | Huỷ máy lỗi 3 lần: job vẫn `DONE`, có log `GPU_RELEASE_FAILED` |
| AC-07 | Job hết retry trong luồng con được phát hiện: chương báo `FLOW_FAILED`, cả cha và con bị xoá |
| AC-08 | Biến `flowData` ghi bởi bản cũ vẫn đọc được |

Kiểm bằng test engine in-memory nạp cả ba file BPMN (mở rộng `GpuAudioFlowTest`), test cho từng delegate
mới, `mvn test` xanh 100%.

## Để cho người làm

Tên bước, tên delegate và cách tổ chức fixture test, theo rule Flowable và rule code backend.
