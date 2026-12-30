# Timeline của một lần chạy flow — thiết kế và kế hoạch

Duyệt: mockup timeline, thử lại, sơ đồ (30/12). Nguồn dữ liệu do người dùng chốt: lịch sử Flowable, mỗi
lần ghi chú là **một biến mới** trong flow, giữ mức lịch sử mặc định. Không thêm collection.

Nhánh: `feature/20261230_flow_timeline` ở `ai-agent-mcrs` và `dev-tool-web`, cắt từ `origin/master`.
`novel-translate-service` không đổi.

## 1. Ghi chú trong flow (mcrs)

- Sau mỗi lần delegate chạy, ghi biến tiến trình `log_<seq>` (`log_0001`, `log_0002`...), `seq` là trường
  đếm mới trong `FlowVariables` (giữ `serialVersionUID`; tiến trình đang chạy bắt đầu từ 0).
- Giá trị là chuỗi JSON: `{seq, at, nodeId, block, event, round, attempt, outcome, model, taskId,
  promptVersions, errorCode, message, waitReason, until, status, reason}`; bỏ trường null.
- `event`: `STARTED` (đã gửi AI), `SKIPPED`, `WAITING` (park: chờ model hoặc chờ thử lại), `FINISHED`
  (có kết quả), `ENDED` (cả flow kết thúc, kèm `status`, `reason`). Lần deliver trả về "vẫn đang chờ" không ghi.
- `message` cắt còn 500 ký tự. Không ghi nội dung chương, bản dịch, prompt, biến đầu vào.
- Ghi chú lỗi thì chỉ log cảnh báo, flow vẫn chạy.
- Lỗi kỹ thuật làm transaction rollback thì không có ghi chú; timeline vẫn hiện bước đó theo lịch sử hoạt động.

## 2. API đọc (mcrs, quyền `Permissions.CAN_READ`, trả `ApiResponse`)

`GET /v1/admin/workflow-runs?businessKey=<novelId>/<chapterId>` → mảng mới nhất trước, tối đa 50:

```json
{"runId":"...","flowKey":"translation.chapter","version":3,"status":"DONE","reason":"COMPLETED",
 "createdAt":"...","finishedAt":"...","waitingReason":null,"waitingUntil":null}
```

`GET /v1/admin/workflow-runs/{runId}/timeline` → 404 nếu không có:

```json
{"run":{ ...như trên... },
 "xml":"<BPMN của đúng version đã chạy>",
 "steps":[{"nodeId":"meaning","name":"Chấm sát nghĩa","kind":"TASK","block":"meaning",
   "state":"DONE|RUNNING|WAITING|FAILED|SKIPPED","startedAt":"...","endedAt":"...","round":1,
   "outcome":"fail","notes":[ {…ghi chú log_ của lần này…} ]}]}
```

- Một phần tử `steps` là một lần đi qua một khối trên sơ đồ, theo thời gian. `kind`: `TASK`, `BRANCH`,
  `ROUNDS`, `DONE`, `STOP`.
- Gộp các hoạt động nội bộ của một khối (`taskRunBlock_`, `gwPrepared_`, `evtWaitResult_`, `taskDeliver_`,
  `gwDelivered_`, `evtWaitModel_`, `gwWaitModel_`, `gwNext_`) về một lần: thử lại và chờ model nằm trong
  cùng phần tử, lần mới chỉ bắt đầu khi đi vào khối từ khối khác. Id sinh ra xem `FlowBpmnAssembler`.
- Lần chạy cũ không có biến `log_` vẫn trả đủ khối, giờ, trạng thái (`notes` rỗng).
- Đọc lịch sử qua port `FlowEngine` (thêm phương thức trả record của `domain`), chỉ lớp
  `infrastructure` import Flowable. Gộp nhóm ở lớp thuần Java trong `domain`, có test riêng.
- Thêm index `businessKey` cho `workflow_runs`.
- Controller mới có test 401/403/2xx theo `docs/standards`.

## 3. Web (dev-tool-web)

- Trang `workflow/runs/:runId`: đầu trang (flow, version, trạng thái, giờ, thời lượng), hai tab
  **Timeline** và **Sơ đồ**. Theo mockup `timeline-v2.html`, `retry.html`, `diagram.html`.
- Timeline: mỗi bước một dòng, bấm mở ghi chú (model, lỗi, chờ đến khi nào, lần thử).
- Sơ đồ: `bpmn-js` chế độ chỉ xem, tô khối đã đi qua / đang chạy / đang chờ / lỗi, ghi số lần trên khối
  đi hơn một lần. Không tải được sơ đồ thì tab Timeline vẫn dùng được.
- Danh sách chương: nút biểu tượng lịch sử cạnh "Đọc" / "Dịch lại", chỉ ở chương đã từng chạy (trạng thái
  khác chưa dịch), mở `app-drawer` "Lịch sử chạy" liệt kê các lần chạy, mỗi lần có "Xem timeline".
  Trống và lỗi có thông báo riêng.
- Dùng component dùng chung, i18n, mobile-first, có `.spec.ts`. Chỉ gọi API khi mở ngăn (không gọi theo
  từng dòng khi tải danh sách).

## 4. Việc

1. mcrs — ghi chú `log_<seq>` (mục 1), test trên Flowable thật (H2) rằng đọc lại đủ từ lịch sử.
2. mcrs — port lịch sử, gộp nhóm, hai API (mục 2). `mvn -o -q test` xanh.
3. web — API client, trang timeline và sơ đồ.
4. web — nút và ngăn "Lịch sử chạy". `npm run test`, `npm run build` xanh.

Không push, merge hay deploy khi người dùng chưa duyệt. Rollout: mcrs trước, web sau.

## Đối chiếu checklist

`domain` không import Spring/Mongo/Flowable; Flowable chỉ ở `infrastructure`; DTO là `record`; mapping tay;
lỗi qua exception của `core-common`; web không import `primeng/*` ngoài shared.
