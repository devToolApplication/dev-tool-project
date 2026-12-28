# Thiết kế: lỗi AI thì tự thử lại, hết quota thì chờ rồi chạy tiếp

## Mục đích
Giao cả truyện rồi không phải canh: model hết quota thì việc dịch đứng chờ, quota mở lại thì chạy tiếp đúng bước đang dở, không ai phải bấm.

## Hiện trạng
- Lỗi gọi AI được báo về translate như kết quả hỏng, luồng thử lại ngay (không chờ) rồi kết thúc `AI_ERROR`.
- Hàng đợi dịch chạy lại cả chương một lần sau 30 giây, rồi đưa vào "cần xem" và đi tiếp chương sau.
- Lỗi đã lưu phần lớn là `503 ... (reset after …)` từ thời còn đi qua 9router. Hiện SDK chạy bằng pool tài khoản và có sẵn mã `ACCOUNT_UNAVAILABLE`, nhưng mcrs chưa phân biệt mã này.

## Cách đã cân nhắc
- A. Chờ ở hàng đợi dịch: ít sửa, nhưng chạy lại cả chương (khoảng 18 phút).
- **B. Chờ ngay trong luồng (đã chọn):** giữ phần đã làm, dùng được cho mọi luồng; phải thêm trạng thái chờ ở mcrs, translate, web.
- C. SDK giữ task đến khi có quota: task có hạn 30 phút, không chờ được vài giờ.

## Khối "Chờ model" trên sơ đồ, đánh thức bằng event
```
[Dịch] ──> [Chấm] ──> [Sửa] ──> …
   ┆          ┆          ┆        dây đứt nét: "model chưa dùng được"
   └──────────┴──────────┘
              v
      (⚡ Chờ model)  ── có event "model đã mở" ──> quay lại đúng bước vừa lỗi
              │
              └── quá thời gian chờ tối đa (nếu đặt) ──> Dừng lượt
```
- Mỗi flow có một khối Chờ dùng chung; bước AI nào muốn chờ thì nối dây tới đó. Bước không nối thì lỗi là dừng lượt.
- Khối Chờ tự đưa về bước vừa lỗi, không phải vẽ dây quay về cho từng bước (quyết định của người thiết kế, để sơ đồ 7 bước AI không rối).
- Trong BPMN đây là event dạng **signal**: phát một lần thì mọi lượt đang chờ model đó cùng chạy tiếp.
- Thiết lập trên khối Chờ: thời gian chờ tối đa (mặc định không giới hạn), dây ra khi quá hạn.
- Thiết lập trên bước AI: các khoảng thử lại cho "lỗi khác" (mặc định 1, 5, 15 phút).
- Code chỉ làm một lần phần hiểu khối này; sau đó nối, bỏ, đổi hạn chờ đều bằng cách phát hành flow.
- Màn sửa flow thật trên web chưa làm; đến khi có, sửa file flow rồi phát hành qua API.

## Job quét tài khoản
Model chạy bằng tài khoản trong pool của ai-agent-sdk-service (Codex, Claude, AGY), không qua 9router. Hết tài khoản dùng được thì SDK trả `ACCOUNT_UNAVAILABLE` kèm giờ mở sớm nhất.

Job trong SDK chạy mỗi 1 phút, chỉ khi đang có lượt chờ:
- Đọc lại quota các tài khoản đang nghỉ (kể cả chưa tới giờ hẹn, để bắt được tài khoản được làm mới sớm hoặc vừa đăng nhập lại).
- Event tính **theo model**, vì mỗi bước có model riêng (ví dụ dịch `gpt-6-luna`, chấm `gpt-6.1-terra`):
- Lượt chạy chờ đúng model của bước vừa lỗi.
- Model nào có ít nhất một tài khoản chạy được nó thì SDK gọi mcrs, mcrs phát signal của model đó. Model khác vẫn chờ.
- Hiện quota Codex tính theo tài khoản, nên các model Codex thường mở cùng lúc; vẫn phát riêng từng signal để sau này có quota theo model thì chỉ sửa SDK.
- Vừa đánh thức mà lỗi lại ngay (tài khoản còn quota nhưng model đó vẫn chặn) thì model đó chỉ được đánh thức lại sau 30 phút (quyết định của người thiết kế).

Mất cuộc gọi không sao: lần quét sau gọi lại.

## Ba loại lỗi
| Loại | Ví dụ | Xử lý |
|---|---|---|
| Model chưa dùng được | `ACCOUNT_UNAVAILABLE`: mọi tài khoản hết quota, đang nghỉ hoặc cần đăng nhập lại | Sang khối Chờ, đến khi có event, quá hạn hoặc bị huỷ |
| Lỗi khác khi gọi AI | CLI lỗi, mất mạng, quá giờ | Thử lại theo khoảng chờ của bước (mặc định 1, 5, 15 phút); hết thì lượt chạy lỗi, chương vào "cần xem" |
| AI trả kết quả không dùng được | sai schema, thiếu câu | Giữ như hiện tại (số lần thử lại đặt trên khối) |

## Từng service
**ai-agent-sdk-service.** Kết quả `ACCOUNT_UNAVAILABLE` mang thêm tên model và `retryAt` dạng trường riêng (hiện chỉ nằm trong câu thông báo). Thêm job quét ở trên.

**ai-agent-mcrs.**
- Gặp `ACCOUNT_UNAVAILABLE` ở bước có nối khối Chờ: **không** gọi `result` của translate (job của bước vẫn mở); lượt chạy đứng ở khối Chờ, bền qua restart.
- Nhận "model đã mở": phát signal; mỗi lượt tạo task AI mới cho đúng bước đã lỗi, cùng `round` và `attempt`, khoá chống trùng khác. Model và prompt lấy theo cấu hình **lúc chạy lại**.
- "Lỗi khác": chờ theo khoảng thử lại của bước rồi mới báo `result` lỗi.
- Thêm thao tác "thử ngay" (đánh thức riêng một lượt) và "huỷ" lượt đang chờ.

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
5. Đổi hạn chờ hoặc dây nối tới khối Chờ rồi phát hành: lượt mới theo bản mới, không build lại service nào.
6. Ba lượt cùng chờ một model: model đó mở thì cả ba chạy tiếp; lượt chờ model khác vẫn đứng.

## Để người làm quyết định
Cách dựng việc chờ trong Flowable, tên trường lưu trữ, đường dẫn API.
