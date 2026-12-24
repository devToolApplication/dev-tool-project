# Chuyển chương đã dịch thành audio trên máy GPU thuê: Design

Trạng thái: **chờ duyệt** (bản viết lại, thay bản trước cùng ngày)

## 1. Mục đích

Thỉnh thoảng chuyển vài chục chương đã dịch thành audio. Chỉ trả tiền máy GPU trong lúc đang đọc.

## 2. Mục tiêu, ngoài phạm vi, không được xảy ra

**Mục tiêu**
- Chọn một hoặc nhiều chương, bấm "Chuyển audio", xong thì nghe được tại màn hình dịch.
- Ba kiểu giọng: một giọng; kể chuyện và lời thoại; theo nhân vật.
- `tool-mcrs` tự thuê và huỷ máy theo cấu hình của từng `llmType`.
- Máy thuê không làm gì thì bị huỷ.

**Ngoài đợt này:** phát audio trên web đọc truyện; danh sách máy có thể thuê, lịch sử thuê, nút Thuê tay.

**Không được xảy ra**
- Máy chạy quên, tiếp tục tính tiền.
- Hai máy cùng `llmType`, hoặc thuê máy vượt giá trần.
- Huỷ máy người dùng tự thuê trên console Vast.
- Báo "xong" khi chưa có file nghe được.
- Người ngoài gọi được máy TTS; khoá Vast lộ ra log hoặc trình duyệt.

## 3. Cách đã cân nhắc

| Cách | Được | Mất | Chọn |
|---|---|---|---|
| Dùng chung một máy theo hàng đợi, hết hàng thì huỷ | Chờ cài một lần | sdk giữ hàng đợi | **Đã chọn** |
| Mỗi chương một máy | Đơn giản | Chương nào cũng chờ cài và trả tiền chờ | Bỏ |
| Tắt máy thay vì huỷ | Bật lại không cài | Vẫn phí ổ đĩa, có khi không bật lại được | Bỏ |

## 4. Luồng

```
web [Chuyển audio] (1..n chương)
 -> novel-translate-service   dựng danh sách {text, voice} cho từng chương
 -> ai-agent-sdk-service      xếp hàng theo llmType
      -> tool-mcrs            POST rentals {llmType}  (đã có máy thì trả máy đó)
      <- ip, port, chứng chỉ, khoá, khi READY
      -> máy Vast             gửi một chương một lần, chờ, tải MP3
      -> file-mcrs            lưu MP3
      -> callback             {fileId} về novel-translate-service
      hàng trống -> tool-mcrs  DELETE rental (huỷ máy)
```

## 5. Từng service

### 5.1 tool-mcrs

**Cấu hình máy** (mới, có màn hình thêm/sửa/xoá), mỗi `llmType` một bản:
`llmType` (duy nhất), tên, image Docker, script cài đặt chạy khi máy khởi động, biến môi trường không bí mật,
dung lượng đĩa, danh sách GPU cho phép, giá trần mỗi giờ, cổng dịch vụ, hạn cài đặt (mặc định 15 phút),
thời gian rảnh trước khi huỷ (2 phút), thời gian sống tối đa (4 giờ), danh sách giọng, số việc tối đa, bật/tắt.

**API nội bộ** (role `TOOL_SERVICE`):
- `GET /v1/internal/tts-profiles`: `llmType`, tên, giọng.
- `POST /v1/internal/rentals {llmType}`: trả lượt thuê đang sống nếu có, không thì thuê mới.
- `GET /v1/internal/rentals/{id}`: `RENTING | INSTALLING | READY | FAILED | RELEASED`; khi `READY` kèm ip, cổng,
  chứng chỉ, khoá API của lượt thuê.
- `DELETE /v1/internal/rentals/{id}`: huỷ máy. Gọi lại nhiều lần vẫn an toàn.

**Thuê:** ghi bản ghi trước, rồi tìm offer đã xác minh, rẻ nhất trong giá trần và đúng loại GPU, thuê với nhãn
`tm-<rentalId>`; offer bị người khác lấy thì thử offer kế (tối đa 3).
Mỗi lượt thuê sinh khoá API và chứng chỉ TLS tự ký riêng, đưa vào máy bằng biến môi trường; sdk ghim đúng
chứng chỉ đó. Khoá và private key lưu mã hoá.

**Kiểm mỗi phút** (chỉ máy có nhãn `tm-`; khoá trong Mongo để chỉ một pod chạy):

| Tình huống | Làm |
|---|---|
| Đang cài, chưa quá hạn cài | Để yên; worker trả lời thì chuyển `READY` |
| Quá hạn cài mà chưa trả lời | Huỷ, `FAILED` |
| Worker báo không có việc quá thời gian rảnh | Huỷ |
| Đã `READY` nhưng 3 lần liền không trả lời | Huỷ |
| Sống quá thời gian tối đa | Huỷ |
| Máy nhãn `tm-` không có bản ghi | Huỷ |

Lệnh huỷ lỗi thì phút sau làm lại, và báo qua thông báo của `tool-mcrs`.

Màn hình "Máy thuê" hiện thêm `llmType`, trạng thái lượt thuê, lý do bị huỷ.

### 5.2 ai-agent-sdk-service (module mới `audio`, không LLM)
- `POST /v1/internal/audio/jobs {llmType, items:[{text,voice}], callbackUrl, ref}`, xem, huỷ. Role `AI_SDK_SERVICE`.
- Việc lưu Mongo; mỗi `llmType` chạy lần lượt; pod khởi động lại thì chạy tiếp.
- Một chương gửi máy một lần: `n` là số đoạn của chương.
- Máy hỏng giữa chừng: thuê lại một lần cho chương đó. Thuê lỗi: đánh lỗi các việc đang chờ của `llmType` đó.
- Hàng trống thì huỷ máy. Gọi `tool-mcrs` bằng service account.

### 5.3 Worker trên máy (`tools/tts-worker`)
- `POST /v1/jobs {items:[{text,voice}]}`, `GET /v1/jobs/{id}`, `GET /v1/jobs/{id}/audio`: một MP3 cho cả lô.
- `GET /v1/status`: đang đọc hay không, số việc chờ, lúc hoạt động cuối.
- Nhận chứng chỉ và khoá từ biến môi trường.
- Cài bằng script: tải mã từ repo này (public) ở một commit cố định rồi chạy `start.sh`. Không cần registry.

### 5.4 novel-translate-service
- Lấy bản dịch theo quy tắc đăng truyện: đã duyệt, rồi qua QA, rồi mới nhất.
- Cài đặt audio mỗi truyện: `llmType`, kiểu giọng, giọng kể, giọng thoại, giọng từng nhân vật
  (nhân vật lấy từ bảng thuật ngữ loại `person`).
- Dựng `items`: kiểu một giọng giữ nguyên đoạn. Hai kiểu kia tách đoạn tại dấu ngoặc kép.
- Kiểu theo nhân vật: thêm một loại việc trong hàng đợi AI hiện có, hỏi LLM mỗi câu thoại do ai nói; lưu theo
  bản dịch để không hỏi lại. Không xác định được thì dùng giọng thoại.
- Lưu mỗi chương: trạng thái, `fileId`, bản dịch đã dùng, lỗi. Bản dịch đổi thì gắn "audio cũ".
- Một chương chỉ một việc đang chạy; quá hạn không có callback thì đánh lỗi.

### 5.5 dev-tool-web
- `tool-mcrs`: trang "Cấu hình máy"; bổ sung cột ở trang "Máy thuê".
- Dịch truyện: cài đặt giọng theo truyện; chọn nhiều chương và "Chuyển audio"; trạng thái; trình phát.

### 5.6 Cấu hình hệ thống
- Keycloak: service account của sdk được role `TOOL_SERVICE`; của translate được `TOOL_SERVICE`.
- sdk thêm địa chỉ `tool-mcrs`, `file-mcrs`; `VAST_AI_API_KEY` chỉ nằm ở secret `tool-mcrs`.

## 6. Người viết tự quyết, cần bạn xem

1. `llmType` là mã của một cấu hình máy, ví dụ `vieneu-v3`.
2. Một lần gửi là cả chương, không cắt nhỏ hơn.
3. Audio lưu ở `file-mcrs`, hiện đẩy lên **Pinata (IPFS công khai)**: ai có link đều tải được, khó thu hồi.
4. Cho chuyển cả bản dịch chưa duyệt.

## 7. Thứ tự

1. Worker nhận `items`, `status`; thử trên máy phát triển.
2. `tool-mcrs`: cấu hình máy, thuê/huỷ, kiểm mỗi phút. Thử thật với một máy rẻ (hỏi trước khi thuê).
3. sdk module `audio`.
4. translate-service và web, kiểu một giọng và kể/thoại.
5. Kiểu theo nhân vật.

## 8. Kiểm thử

Test theo chuẩn từng service; Vast, máy và file-mcrs được giả lập. Đồng hồ giả cho các luật huỷ máy.
Nghiệm thu thật: chuyển 2 chương khi chưa có máy, xong thì máy bị huỷ; tắt sdk giữa chừng thì
`tool-mcrs` vẫn huỷ máy.

## 9. Cần kiểm trước khi code

Cách Vast trả ip và cổng đã ánh xạ; script cài chạy đúng trên image đã chọn; tốc độ VieNeu trên GPU;
giới hạn upload của `file-mcrs`.
