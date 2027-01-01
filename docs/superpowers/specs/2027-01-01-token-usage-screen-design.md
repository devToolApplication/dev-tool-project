# Màn "Token đã dùng"

Ngày: 2027-01-01. Trạng thái: đã duyệt, có plan ở `docs/superpowers/plans/2027-01-01-token-usage-screen.md`. Mockup đã duyệt: `docs/superpowers/mockups/token-usage.html` (kèm ảnh sáng, tối, điện thoại).

## 1. Mục đích

Xem lượng token AI đã dùng theo ngày, theo model, và bước nào của flow đang tốn nhất, để biết cần tối ưu ở đâu.

Flow nào chạy trên `ai-agent-mcrs` thì tự có mặt, kể cả flow thêm sau này. Việc không chạy theo sơ đồ (job AI của trade; gán giọng đọc, quét tên, gợi ý văn phong của `novel-translate-service`) chỉ nằm trong số tổng.

**Không làm:** quy ra tiền; đặt hạn mức hay cảnh báo; xem theo từng truyện, chương hoặc từng task; thống kê token đăng nhập (đã có trang "Kết nối").

## 2. Hiện trạng

- Token nằm ở `ai-agent-mcrs.ai_task_runs` (`result.execution.usage`), do `ai-agent-sdk-service` ghi. Chỉ có từ 25/12. Không tự xoá.
- Flow và bước chỉ suy ra được từ `agent_tasks.idempotencyKey` của `ai-agent-mcrs` (`wf:{runId}:{nodeId}:{round}:{attempt}`). `agent_tasks` tự xoá sau khoảng 30 ngày.
- Ngày 01/01, `ai-agent-mcrs` và web đã merge phần hiện token theo từng bước của **một lượt chạy** (`feature/20261231_hien_token`). Màn này là tổng hợp nhiều lượt, không thay phần đó. Dữ liệu cũ trong `agent_tasks.usage` vẫn trống và bản ghi vẫn tự xoá, nên không lấy làm nguồn.

## 3. Các cách đã cân nhắc

| Cách | Nội dung | Được và mất |
|---|---|---|
| **A. Tính lúc mở màn (chọn)** | Gộp trực tiếp từ `ai_task_runs`. Flow và bước được ghi thẳng vào run. | Ít code, số luôn mới. Chậm dần khi dữ liệu lớn. |
| B. Bảng tổng theo ngày | Job cộng dồn vào collection riêng. | Nhanh hơn, nhưng thêm job, phải nạp lại khi đổi cách nhóm. Chưa cần với khoảng 5.000 run. |
| A gốc (bỏ) | Ghép `agent_tasks` với `ai_task_runs` lúc đọc. | Thống kê theo bước mất dần sau 30 ngày, và sdk phải đọc collection của service khác. |

## 4. Thiết kế

### 4.1 Gắn flow và bước vào run

`ai-agent-sdk-service` nhận thêm trường tuỳ chọn `usageContext` trong request chạy task, lưu vào `ai_task_runs.usageContext`:

```json
{ "flowKey": "translation.chapter", "runId": "…", "stepKey": "qa", "stepName": "Kiểm tra", "round": 2 }
```

- Không dùng `requestContext`: trường đó được ghi ra file và chèn vào prompt.
- `usageContext` không đi vào prompt, không đổi cách chạy task.
- `ai-agent-mcrs`: `BlockAiRunner` điền từ `StepContext` và `FlowNode.name` (trống thì dùng `nodeId`), chuyển qua `AgentRunSpec` đến `AgentSdkAdapter`, và lưu cùng `agent_tasks`.
- `flowName` trên màn lấy từ i18n của web theo `flowKey`; không có thì hiện `flowKey`.

**Thứ tự deploy:** sdk trước (schema đang `strict`, trường lạ bị từ chối), mcrs sau.

**Nạp bù một lần:** script trong repo sdk ghép `agent_tasks.sdkTaskId = ai_task_runs.taskId` rồi điền `usageContext` cho run cũ, chạy lại được, có chế độ chỉ đếm. Phải chạy **trước 27/01**, là lúc bản ghi đầu tiên bị xoá. Chạy trên DB thật phải hỏi người dùng trước.

### 4.2 API (sdk, module `token-usage`)

`GET /v1/admin/token-usage?from=2026-12-25&to=2027-01-01&provider=&model=`

- `from`, `to`: ngày theo giờ Việt Nam, tính cả hai đầu. Mặc định 7 ngày gần nhất. Tối đa 90 ngày, quá thì 400.
- Quyền: `AI_SDK_ADMIN`, như màn tài khoản provider.
- Chỉ tính run có `usage`, kể cả run lỗi (vẫn tốn token).
- Một lần gọi trả đủ cho cả màn:

| Trường | Nội dung |
|---|---|
| `days[]` | `date, tasks, newInput, cachedInput, output`; ngày không có số liệu trả 0 |
| `models[]` | `model, provider, tasks, newInput, cachedInput, output` |
| `steps[]` | `flowKey, stepKey, stepName, calls, reruns, newInput, cachedInput, output`; chỉ run có `usageContext` |
| `providers[]`, `modelOptions[]` | giá trị cho bộ lọc, không bị bộ lọc đang chọn thu hẹp |
| `dataFrom` | ngày đầu tiên có số liệu |

- `reruns` là số lần gọi có `round > 1`.
- Chuẩn hoá đầu vào theo provider: codex và agy có `inputTokens` đã gồm cache (`newInput = input − cached`); claude thì chưa gồm (`newInput = input`). Tổng = `newInput + cachedInput + output`.
- `model` giữ nguyên tên trong request (`translate-model` là tên cấu hình).

### 4.3 Màn hình (`dev-tool-web`)

Route `/ai-agent/token-usage`, menu AI Agent, quyền `AI_SDK_ACCOUNT_MANAGE`. Theo mockup, từ trên xuống:

1. Thanh lọc: 7 ngày, 30 ngày, tuỳ chọn; provider; model; làm mới.
2. Tổng token kèm thanh chia cache / vào mới / ra; không tính cache; hôm nay (ẩn nếu khoảng không chứa hôm nay); số task.
3. Biểu đồ cột chồng theo ngày, nút Tất cả / Bỏ cache; cạnh đó là danh sách theo model.
4. **Token theo sơ đồ flow**: chọn flow (lấy danh sách flow đã publish, không viết cứng), hiện đúng sơ đồ BPMN đang publish; mỗi ô AI task gắn số token và % trong flow, ô tốn nhất tô khác màu, ô chưa chạy ghi "chưa có". Dưới sơ đồ là bảng cùng số liệu, sắp giảm dần (lần gọi, chạy lại, trung bình một lần, token, tỷ trọng), để đọc được khi không nhìn sơ đồ.
   - Node chạy trong khoảng xem nhưng không còn trong sơ đồ (bản cũ) gom vào một dòng mở ra được, không tính vào % của sơ đồ.
   - Danh sách flow lấy từ API quản trị workflow sẵn có của `ai-agent-mcrs`; sơ đồ cần thêm `GET /v1/admin/workflows/{key}/published-diagram` vì API chi tiết hiện trả bản nháp khi có. Chỉ đọc, dùng lại thư viện BPMN web đang có.
   - API sơ đồ cần quyền `AI_AGENT_VIEWER`, khác quyền của API token (`AI_SDK_ADMIN`). Thiếu quyền sơ đồ thì phần này chỉ hiện bảng theo `stepName` kèm một dòng giải thích; các phần khác vẫn dùng được.
5. Bảng từng ngày, mới nhất trước; Tải CSV tạo ngay trên trình duyệt từ `days[]`.

Điện thoại: một cột, bảng ngày chỉ còn Ngày và Tổng. Sáng và tối theo theme hiện có.

Dùng shared component và i18n theo rule FE. Web chưa có biểu đồ cột và gắn số lên sơ đồ chỉ đọc: thêm vào `shared/ui/patterns` bằng HTML và CSS, không thêm thư viện. Nút và phần dữ liệu biểu đồ đọc được bằng bàn phím và trình đọc màn hình.

**Trạng thái:** đang tải (khung chờ); lỗi (thông báo và nút thử lại); không có số liệu (nói rõ số liệu có từ `dataFrom`); không có bước nào (chỉ phần 4 hiện trống).

## 5. Kiểm thử

- sdk: gộp theo ngày đúng múi giờ (run lúc 23:30 và 00:30 giờ Việt Nam); chuẩn hoá ba provider; lọc; khoảng sai; 401/403/200; `usageContext` được lưu và không làm đổi prompt; script nạp bù chạy hai lần cho cùng kết quả.
- mcrs: `usageContext` đúng cho lần đầu, vòng lặp và resume.
- web: service, trang (bốn trạng thái, đổi bộ lọc, đổi flow, node của bản cũ, CSV), biểu đồ cột, sơ đồ gắn số.

## 6. Nghiệm thu

| Mã | Tiêu chí |
|---|---|
| AC-01 | Task mới của flow có `ai_task_runs.usageContext` đúng flow, run, bước, vòng; prompt của task không đổi. |
| AC-02 | Số theo ngày (giờ Việt Nam, đủ mọi ngày trong khoảng) khớp truy vấn trực tiếp Mongo, cache được chuẩn hoá theo provider. |
| AC-03 | Số theo model đúng; lọc provider, model áp cho ngày, model, bước mà không làm mất lựa chọn trong bộ lọc. |
| AC-04 | Số theo flow và bước đúng, đếm đúng số lần chạy lại. |
| AC-05 | API token: 401, 403, 200; khoảng sai hoặc quá 90 ngày trả 400. |
| AC-06 | Nạp bù mặc định chỉ đếm; chạy `--apply` hai lần cho cùng kết quả. |
| AC-07 | Sơ đồ trả về là bản đang publish, kể cả khi có bản nháp. |
| AC-08 | Màn có đủ bốn trạng thái, số tổng, biểu đồ, model, bảng ngày, CSV; dùng được trên điện thoại, sáng và tối. |
| AC-09 | Token hiện đúng ô AI task; bước của bản sơ đồ cũ tách riêng; thiếu quyền hoặc lỗi sơ đồ vẫn xem được bảng. |

## 7. Để người làm quyết

Tên lớp và file; chia component con; index nào cần thêm cho truy vấn gộp.
