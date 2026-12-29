# Màn thiết kế flow: AI Task, bảng thuộc tính kiểu BPMN, prompt có biến

Ngày: 29/12/2026. Trạng thái: chờ duyệt. Nối tiếp `2026-12-29-flow-expressions-designer-design.md`.

## Mục tiêu

Người cấu hình flow dùng màn thiết kế theo đúng cách quen thuộc của BPMN, chỉ có thêm một khối riêng cho AI. Họ chọn model theo tên thật và sửa được prompt ngay tại khối, biết rõ dữ liệu được chèn vào đâu.

## Đã chốt với người dùng

1. "Khối có sẵn" chỉ còn **AI Task**. Các phần tử khác lấy ở thanh công cụ BPMN trên khung vẽ.
2. AI Task có nhóm cấu hình riêng. Service Task thường và phần tử khác giữ bảng thuộc tính gốc của BPMN.
3. Model chọn từ danh sách do SDK trả về, hiện tên thật. Bỏ các nhãn "rẻ", "nhanh", "model dịch".
4. Prompt sửa ngay trong AI Task và đặt được biến `{{...}}`.

## Không làm

- Không cho nhập class, biểu thức hay script tự do để chạy trên máy chủ.
- Không đổi cách máy chủ chờ model, thử lại, hay nội dung các lời gọi ngược về service (chỉ đổi cách chọn service nào được gọi, xem mục 7).
- Không tự đổi flow đang chạy (bản 2).

## Cách làm đã cân nhắc (bảng thuộc tính)

| Cách | Được | Mất |
|---|---|---|
| **A. Thư viện `bpmn-js-properties-panel` + nhóm riêng của mình (chọn)** | Đúng mẫu gốc, bpmn.io bảo trì | Ô nhập không dùng component `app-*`; phải viết nhóm riêng bằng API của thư viện |
| B. Tự dựng bảng giống mẫu gốc bằng `app-*` | Đúng quy chuẩn FE | Chỉ "giống", phải tự bảo trì |

Chọn A vì người dùng yêu cầu "mẫu gốc". Đây là ngoại lệ với quy tắc "chỉ dùng shared component", giới hạn trong bảng thuộc tính của màn thiết kế.

**Khác mockup:** bản gốc của thư viện chỉ có General và Documentation. Các nhóm Asynchronous continuations, Inputs, Outputs, Execution listeners trong mockup là của Camunda, engine của mình không đọc. Vì vậy **không hiện** các nhóm đó; chỉ hiện nhóm nào có tác dụng thật.

## 1. Khung vẽ và thanh công cụ

- Hiện lại thanh công cụ gốc của `bpmn-js` (đang bị ẩn).
- Phần tử dùng được: Start event, End event, Exclusive gateway, Task / Service task, User task, Signal intermediate catch event, Error boundary event, Text annotation.
- Phần tử khác kéo vào được nhưng kiểm tra báo "chưa hỗ trợ" và khoá Phát hành (như hiện nay).

| Trước đây là khối có sẵn | Bây giờ |
|---|---|
| Dịch, chấm, sửa, ngữ cảnh, tóm tắt, quan hệ, sự kiện | AI Task, chọn ở ô "Việc cần làm" |
| Duyệt tay | User task |
| Rẽ nhánh | Exclusive gateway |
| Còn lượt sửa? | Exclusive gateway với biểu thức `round < 5` |
| Chờ model | Signal intermediate catch event + Error boundary event trên AI Task |
| Xong, Dừng báo người | End event, chọn "Kết thúc: xong / dừng, báo người" |

## 2. AI Task

Trong XML vẫn là `bpmn:serviceTask` có `dt:block`, nên flow cũ mở được nguyên vẹn. Có biểu tượng "AI" để phân biệt.

Nhóm **AI**: Việc cần làm (từ danh sách khối của dịch vụ), Model, Lỗi khác hết quota thì thử lại sau, và dòng "Cần gì, cho ra gì". Thời gian chờ model tối đa cấu hình ở phần tử chờ.

Nhóm **Lời dặn (prompt)**: mỗi prompt của việc đã chọn, kèm số bản và nút Sửa.

## 3. Service Task thường

Bảng gốc: General, Documentation, và nhóm Implementation chọn **một hàm đã đăng ký sẵn** trên máy chủ.

- Máy chủ có danh sách cho phép và API trả danh sách đó.
- Hiện **chưa có hàm nào**. Service Task chưa chọn hàm thì không phát hành được, báo "chưa có việc để chạy".
- Thêm hàm mới là việc viết code, ngoài phạm vi đợt này.

*Đây là đề xuất của Claude, người dùng chưa trả lời rõ. Lý do: cho gõ tự do thì người sửa flow chạy được mã tuỳ ý trên máy chủ.*

## 4. Gateway và vòng lặp

Khối "Còn lượt sửa?" đang là chỗ duy nhất đếm lượt (`round`). Bỏ khối đó thì:

- `round` đếm **riêng cho từng gateway**: số lần luồng đã đi theo **dây quay lại** của gateway đó (dây trỏ về bước đã đi qua).
- Một vòng lặp hợp lệ khi có dây quay lại mà biểu thức không thể đúng khi `round >= 10`, ví dụ `round < 5`, và gateway có một đường thoát. Không thoả thì báo "vòng lặp không có giới hạn".
- Flow cũ dùng khối đếm lượt vẫn chạy và vẫn sửa được. Người dùng tự chuyển khi muốn.

## 5. Model

- SDK thêm API chỉ đọc trả danh sách `{provider, model}`: model cấu hình cho từng nhà cung cấp, chỉ tính nhà cung cấp đang có tài khoản hoạt động. Không trả thông tin tài khoản hay khoá.
- Danh sách trên khối được lọc theo nhà cung cấp mà agent của việc đó hỗ trợ.
- Flow lưu cả `provider` và `model`; mcrs gửi cả hai khi giao việc cho SDK.
- Flow cũ lưu vai (`translate`, `review`...) vẫn chạy theo cấu hình hiện tại. Ô chọn hiện tên model thật mà vai đó đang trỏ tới; chọn lại thì lưu theo kiểu mới.
- Chờ model và đánh thức: lượt đang chờ lưu thêm `provider` của khối; `waiting-models` và `wake` mang cả `provider` và `model`. SDK kiểm tra tài khoản theo `provider` này, không theo nhà cung cấp mặc định của agent.
- Giới hạn hiện có, giữ nguyên trong đợt này: SDK coi là "hồi" khi nhà cung cấp có lại **một tài khoản dùng được**, không kiểm quota riêng từng model. Model vẫn hết thì lượt quay lại chờ, và bị hoãn đánh thức 30 phút nếu hỏng lại trong 10 phút.

## 6. Prompt có biến

**Cú pháp:** `{{tên}}`. Mỗi việc khai báo danh sách biến của nó (`key`, nhãn) trong danh mục khối do translate service trả về. Ví dụ "Dịch chương": `segments`, `title`, `sourceLanguage`, `targetLanguage`, `relations`, `addressRules`, `styleItems`, `novelRules`, `notes`, và `schema` (mẫu trả lời, do mcrs thêm).

**Ghép prompt:**

1. Nối các prompt của việc theo thứ tự như hiện nay.
2. Thay biến trong **một lượt duy nhất**: nội dung chèn vào không bị quét lại, nên `{{...}}` nằm trong truyện giữ nguyên.
3. Giá trị là chuỗi thì chèn nguyên; là danh sách hay đối tượng thì chèn JSON.
4. Biến hợp lệ nhưng lượt này không có dữ liệu thì chèn `(không có)`.
5. `schema` chưa đặt thì nối mục "## Mẫu trả lời" như hiện nay.
6. Dữ liệu chưa được đặt biến nào thì nối vào mục "## Dữ liệu" cuối prompt.

Nhờ bước 5 và 6, 8 prompt đang có chạy y như cũ mà không phải sửa, và quên đặt `{{segments}}` cũng không mất đoạn cần dịch.

**Khi lưu:** biến lạ (không thuộc việc nào dùng prompt đó) bị từ chối, báo rõ tên. Prompt dùng chung ("Ngữ cảnh chung") được cảnh báo là áp cho nhiều việc.

**Ngăn sửa:** ô soạn, danh sách biến bấm để chèn (đánh dấu biến đã đặt), xem các bản trước, và "Xem toàn bộ": mcrs ghép thử với dữ liệu mẫu cố định do translate service khai báo, không lấy chương thật và không gọi AI. Lưu là dùng ngay, giữ kiểm tra `baseVersion` như API hiện có.

*Phần chờ model và đánh thức được thay bằng mục "AI Quota Refresh" trong `2026-12-29-two-stage-review-flow-design.md`.*

## 7. Nhiều service dùng chung workflow

**Vì sao:** sau này service khác (ví dụ `trade-bot-mcrs`) có thể cần AI workflow. Hiện flow engine chỉ có một bộ gọi, viết riêng cho `novel-translate-service`, và flow không ghi nó thuộc service nào.

**Cách đã cân nhắc:**

| Cách | Được | Mất |
|---|---|---|
| **A. Một bộ gọi chung, chọn địa chỉ theo tên service (đề xuất)** | Thêm service chỉ cần cấu hình ở mcrs | Phải thay bộ gọi Feign hiện tại |
| B. Mỗi service một lớp gọi riêng trong `integrations/` | Sửa ít code cũ | Service mới nào cũng phải sửa mcrs |
| C. Trao đổi bằng sự kiện qua hàng đợi | Không cần biết địa chỉ service | Thêm hạ tầng và cách xử lý lỗi mới |

**Thiết kế (cách A):**

- Mỗi flow thuộc **đúng một service**, đặt khi tạo flow. Lượt chạy lấy service từ flow của nó. Flow và lượt đang có được hiểu là `novel-translate-service`.
- `prepare`, `result`, `waiting`, `end` gọi về service của flow. Địa chỉ, agent và thư mục làm việc lấy từ `ai-agent.workflow.providers.<tên service>`.
- Màn thiết kế chỉ hiện việc (khối) của service đó. Phát hành bị từ chối nếu flow dùng khối của service khác.
- API khởi chạy và xem lượt chỉ nhận lời gọi từ service sở hữu flow.
- Một service không trả được danh sách khối thì chỉ flow của service đó bị ảnh hưởng.

**Service muốn tham gia phải làm:**

1. Viết 5 API: `workflow-blocks`, `prepare`, `result`, `waiting`, `end` (mẫu: `novel-translate-service/src/modules/workflow-provider`).
2. Được thêm vào `providers` của mcrs.
3. Được cấp quyền Keycloak cho hai chiều gọi.
4. Thêm prompt của mình và dựng flow trên màn thiết kế.

**Đợt này không làm:** không viết gì trong `trade-bot-mcrs`. Kiểm chứng bằng test có một service giả thứ hai.

Service chỉ cần gọi AI một lần thì dùng API AI task có callback đã có sẵn, không cần workflow.

## Phạm vi theo service

| Service | Việc |
|---|---|
| `ai-agent-mcrs` | Ghép prompt có biến, kiểm tra biến, API xem trước, danh sách hàm, đếm `round`, kiểm tra vòng lặp mới, đọc phần tử chờ / kết thúc kiểu chuẩn, lưu và gửi `provider` + `model`, bộ gọi chung cho nhiều service |
| `novel-translate-service` | Khai báo biến và dữ liệu mẫu cho từng khối |
| `ai-agent-sdk-service` | API danh sách model, nhận `provider` |
| `dev-tool-web` | Thanh công cụ gốc, bảng thuộc tính, AI Task, ngăn prompt, i18n, test |

Thứ tự triển khai: SDK và translate service, rồi mcrs, rồi web. Mỗi bước tương thích với bước sau chưa lên.

## Ràng buộc

- Không đổi `FlowVariables.serialVersionUID`; chỉ thêm trường.
- Lượt đang chạy trên flow bản 1 và 2 phải chạy tiếp được.
- Test bắt buộc theo `CLAUDE.md`.

## Rủi ro cần kiểm sớm khi làm

- `bpmn-js-properties-panel` phải hợp phiên bản `bpmn-js` 18.33.1 và build của Angular. Làm thử trước; không được thì quay lại cách B và báo người dùng.
- Agent của luồng dịch có thể chỉ hỗ trợ một nhà cung cấp; khi đó danh sách model chỉ có model của nhà đó.

## Để người làm quyết

Tên API và DTO, cách vẽ biểu tượng AI, bố cục ngăn prompt trên màn hẹp.
