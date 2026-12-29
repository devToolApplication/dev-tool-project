# Điều kiện bằng biểu thức và giao diện sơ đồ mới

Ngày: 2026-12-29. Mockup đã được duyệt cùng ngày.

## Mục đích

Người dùng tự đổi luồng dịch trên web mà ít phải sửa code: kéo dây để quyết định đi đâu, viết biểu thức để quyết định khi nào đi theo dây đó.

Hai việc đi kèm vì tính năng này đụng vào đúng chỗ đã gây lỗi ngày 29/12: cách lưu trạng thái flow và chính sách thử lại.

## Mục tiêu

- Đường đi cấu hình bằng dây. Panel không còn ô "Đi tới".
- Mỗi dây ra khỏi khối rẽ nhánh có một biểu thức, riêng một dây là "Còn lại".
- Model, mốc thử lại, thời gian chờ chọn bằng `app-select`.
- Cột "Khối có sẵn" gọn, chia "Dùng AI" và "Điều khiển", mô tả hiện khi rê chuột, bỏ bảng công cụ bpmn-js.
- Trang sơ đồ đọc và ghi flow thật ở `ai-agent-mcrs`.
- Thêm biến vào trạng thái không làm hỏng lượt đang chạy.

## Không làm

- Không cho biểu thức gọi hàm, truy cập thuộc tính lồng nhau hay gọi bean.
- Không thêm khối chờ thứ hai trong một flow.
- Không đổi khối "Còn lượt sửa?": nó vẫn chỉ có số lượt tối đa, vì kiểm tra vòng lặp dựa vào nó.
- Không thêm loại khối mới.

Thiết kế sai nếu: phát hành được một flow mà lúc chạy không biết đi dây nào, hoặc một lần deploy làm chết lượt đang chạy.

## Các hướng đã cân nhắc

| Hướng | Được | Mất |
|---|---|---|
| Dùng thẳng biểu thức của Flowable (JUEL) | Không phải viết bộ tính | Biểu thức gọi được bean trong mcrs. Loại. |
| Bộ tính biểu thức nhỏ, riêng | Chỉ làm đúng những gì cho phép, lỗi báo rõ bằng tiếng Việt | Phải viết và test bộ phân tích |
| Ghép điều kiện bằng select (biến, phép so, giá trị) | Không gõ sai được | Người dùng đã chọn viết biểu thức |

Chọn hướng 2.

## Biểu thức

Cú pháp: `==`, `!=`, `<`, `<=`, `>`, `>=`, `&&`, `||`, `!`, ngoặc, chuỗi trong nháy kép, số nguyên, `true`, `false`.

Biến ở bản đầu:

| Biến | Ý nghĩa |
|---|---|
| `result` | Kết quả của khối ngay trước khối rẽ nhánh (`pass`, `fail`, `blocked`, `unusable`) |
| `round` | Số lượt sửa đã dùng |

Mockup có thêm `score` và `error`. Bản đầu chưa đưa vào: chưa xác nhận bước chấm trả về điểm, còn lỗi AI đã đi theo đường chờ riêng.

Cách xét: từ trên xuống, dây đầu tiên đúng thì đi. Không dây nào đúng thì đi dây "Còn lại". Thứ tự là thứ tự trong panel, đổi bằng nút lên và xuống.

Kiểm tra khi phát hành (mcrs là bên quyết định, web hiện cùng thông báo):

- Biểu thức phân tích được và trả về đúng/sai.
- Chỉ dùng biến trong danh sách, đúng kiểu.
- Chuỗi so với `result` phải là kết quả mà khối trước thật sự có.
- Mỗi khối rẽ nhánh có đúng một dây "Còn lại".

Mẫu có sẵn: chọn "Theo kết quả chấm" thì điền biểu thức cho từng kết quả của khối trước.

Flow cũ dùng `dt:when` được đọc như trước và đổi sang biểu thức khi mở ra sửa. Bản đã phát hành không bị biên dịch lại.

## Lưu trạng thái flow

Giữ cách lưu hiện tại (object Java tuần tự hoá). Sửa so với bản đã duyệt: khi viết kế hoạch thấy không cần đổi định dạng.

Lỗi ngày 29/12 là do lớp `FlowVariables` không có `serialVersionUID` cố định. Số này đã được ghim, nên thêm trường là tương thích.

Quy tắc từ nay: chỉ thêm trường; không đổi tên, đổi kiểu, xoá trường, hay đổi số đã ghim.

Test bắt buộc: nạp một trạng thái do bản đang chạy production tạo ra (lưu làm fixture).

## Chính sách thử lại

Hiện mọi lỗi trong một bước nền đều thử 30 lần, cách 1 phút.

- Lỗi vĩnh viễn (không đọc được trạng thái, biểu thức hoặc cấu hình sai): đánh lỗi lượt ngay và nhả chỗ.
- Lỗi tạm thời (mất kết nối, service đích 5xx, database bận): giữ cách thử lại hiện tại.
- Lỗi không phân loại được: coi là tạm thời.

## Giao diện

Ba cột theo mockup: khối có sẵn, sơ đồ, panel. Màn hẹp thì hai cột bên thành ngăn kéo. Dùng component chung, i18n vi và en.

- Panel rẽ nhánh: một ô biểu thức cho mỗi dây ra, tên đích là chữ, chip biến bấm để chèn, lỗi hiện ngay dưới ô sai.
- Panel khối AI: model, mốc thử lại, thời gian chờ tối đa.
- "Chờ model" trong cột khối mờ đi khi flow đã có.
- Tài khoản thiếu quyền ghi thì xem được, nút lưu và phát hành báo rõ lý do.

## Thứ tự làm

1. Nối trang sơ đồ với máy chủ thật, giữ được khối chờ (đang làm trên nhánh `feature/20261229_flow_designer_server`).
2. mcrs: test tương thích trạng thái và phân loại lỗi.
3. mcrs: biểu thức và kiểm tra khi phát hành.
4. Web: giao diện theo mockup.

Mỗi phần deploy riêng. Trước mỗi lần deploy mcrs phải xem lại số lượt đang chạy ngay lúc đó.

## Người làm tự quyết

Tên lớp, cách tổ chức bộ phân tích, chi tiết bố cục màn hẹp.
