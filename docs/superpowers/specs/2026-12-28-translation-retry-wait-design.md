# Thiết kế: lỗi AI thì tự thử lại, hết quota thì chờ rồi chạy tiếp

## Mục đích
Giao cả truyện rồi không phải canh: model hết quota thì việc dịch đứng chờ, quota mở lại thì chạy tiếp đúng bước đang dở, không ai phải bấm.

## Hiện trạng
- Lỗi gọi AI được báo về translate như kết quả hỏng, luồng thử lại ngay (không chờ) rồi kết thúc `AI_ERROR`.
- Hàng đợi dịch chạy lại cả chương một lần sau 30 giây, rồi đưa vào "cần xem" và đi tiếp chương sau.
- Phần lớn lỗi đã lưu là `503 ... (reset after 24m ...)`, SDK ghi thành `CLI_ERROR`.

## Cách đã cân nhắc
- A. Chờ ở hàng đợi dịch: ít sửa, nhưng chạy lại cả chương (khoảng 18 phút).
- **B. Chờ ngay trong luồng (đã chọn):** giữ phần đã làm, dùng được cho mọi luồng; phải thêm trạng thái chờ ở mcrs, translate, web.
- C. SDK giữ task đến khi có quota: task có hạn 30 phút, không chờ được vài giờ.

## Chờ là cấu hình của flow
Code chỉ làm **một lần** phần "biết chờ". Chờ bao lâu, thử mấy lần, bước nào chờ đều nằm trong flow, đổi thì phát hành flow mới, không sửa code.

Đặt mặc định cho cả flow, từng khối AI có thể ghi đè:

| Thiết lập | Giá trị | Mặc định |
|---|---|---|
| Model chưa dùng được | Chờ / Dừng lượt | Chờ |
| Không có giờ mở lại thì thử sau | số phút | 10 phút |
| Chờ tối đa | số giờ, để trống là không giới hạn | không giới hạn |
| Lỗi khác: các khoảng chờ thử lại | danh sách phút, để trống là không thử lại | 1, 5, 15 |

Trên sơ đồ, khối có chờ mang biểu tượng đồng hồ; bấm vào khối thấy các ô trên bằng tiếng Việt. Flow đang chạy giữ thiết lập của bản đã bắt đầu; flow mới phát hành áp dụng cho lượt sau.

Đã cân nhắc vẽ khối "Chờ" riêng cùng dây vòng về cho từng bước: nhìn thấy rõ hơn, nhưng flow dịch có 7 bước AI nên thêm 7 vòng lặp, rối và dễ nối sai.

Màn sửa flow thật trên web chưa làm; đến khi có, đổi thiết lập bằng cách sửa file flow và phát hành qua API.

## Ba loại lỗi
| Loại | Ví dụ | Xử lý |
|---|---|---|
| Model chưa dùng được | hết quota, 429, `reset after …`, không còn tài khoản khả dụng | Theo thiết lập của khối (mặc định: chờ đến khi chạy được hoặc bị huỷ) |
| Lỗi khác khi gọi AI | CLI lỗi, mất mạng, quá giờ | Thử lại theo danh sách khoảng chờ (mặc định 1, 5, 15 phút); hết thì lượt chạy lỗi, chương vào "cần xem" |
| AI trả kết quả không dùng được | sai schema, thiếu câu | Giữ như hiện tại (số lần thử lại đặt trên khối) |

## Từng service
**ai-agent-sdk-service.** Kết quả lỗi thuộc loại "chưa dùng được" mang mã `MODEL_UNAVAILABLE` và `retryAt` (nếu biết). Nguồn `retryAt`: `reset after 1h 24m 5s` trong thông báo, hoặc giờ mở sớm nhất của tài khoản trong pool. `ACCOUNT_UNAVAILABLE` hiện có cũng thuộc loại này.

**ai-agent-mcrs.**
- Gặp `MODEL_UNAVAILABLE`: **không** gọi `result` của translate (job của bước vẫn mở). Lưu giờ hẹn vào lượt chạy, bền qua restart.
- Đến giờ (không có `retryAt` thì theo thiết lập của khối): tạo task AI mới cho cùng bước, cùng `round` và `attempt`, khoá chống trùng khác. Model và prompt lấy theo cấu hình **lúc chạy lại**.
- Loại "lỗi khác" cũng chờ theo cách trên theo danh sách khoảng chờ của khối trước khi báo `result` lỗi.
- Thêm thao tác "thử ngay" và "huỷ" cho một lượt đang chờ.

**novel-translate-service.**
- mcrs báo `waiting {stepNodeId, reason, until, message}`; translate lưu trên lượt chạy, xoá khi bước chạy lại.
- Lượt đang chờ không bị coi là treo hay mất, và vẫn chiếm chỗ trong hàng đợi (tối đa 5), nên không mở thêm hàng loạt chương chỉ để cùng chờ.
- Lượt kết thúc vì `AI_ERROR`/`AI_TIMEOUT` không còn bị hàng đợi chạy lại cả chương. Restart, mất callback vẫn chạy lại như cũ.
- Đến bản deploy, chương đang chạy không bị ảnh hưởng.

**dev-tool-web.**
- Trạng thái chương: `Chờ model · thử lại lúc 14:30` kèm bước đang dở; hai nút **Thử ngay** và **Dừng chờ** (có xác nhận).
- Dừng chờ: chương vào "cần xem".
- Chữ qua i18n, dùng component `app-*`, chạy tốt trên mobile.

## Không làm
- Không tự đổi sang model khác.
- Không áp dụng cho review ngữ cảnh, gợi ý văn phong, phân vai giọng đọc (không chạy qua luồng), và luồng `legacy`.
- Không thêm thông báo đẩy.

## Kiểm thử chấp nhận
1. Model báo hết quota ở bước "Chấm" rồi mở lại: lượt chạy đi tiếp từ "Chấm", "Dịch" không chạy lại.
2. Restart mcrs khi đang chờ: đến giờ vẫn chạy tiếp.
3. Lỗi thường lặp lại: thử lại đúng số lần trong thiết lập rồi chương vào "cần xem".
4. Bấm "Dừng chờ": không còn task AI nào được tạo cho lượt đó.
5. Đổi khoảng chờ trong flow rồi phát hành: lượt mới theo giá trị mới, không build lại service nào.

## Để người làm quyết định
Cách dựng việc chờ trong Flowable, tên trường lưu trữ, đường dẫn API.
