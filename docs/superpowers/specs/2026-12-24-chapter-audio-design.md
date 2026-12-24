# Chuyển chương đã dịch thành audio trên máy GPU thuê: Design

Trạng thái: **đã duyệt** (thêm nút huỷ theo yêu cầu khi duyệt)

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

| Quyết định | Đã chọn | Cách bỏ và lý do |
|---|---|---|
| Vòng đời máy | Một máy cho mỗi `llmType`, hết hàng thì huỷ | Mỗi chương một máy: chờ cài lại. Tắt máy: vẫn phí ổ đĩa |
| Lúc nào chạy | translate chỉ ghi bản ghi chờ; job-service gọi quét 5 phút một lần | Chạy ngay khi bấm: khó gom lô, thuê máy cho từng lần bấm |
| Lấy nội dung | sdk gọi lại translate lấy cả lô trong một lần | Gửi chữ kèm lúc tạo bản ghi: nội dung cũ đi nếu bản dịch đổi trong lúc chờ |

Đổi lại: chờ tối đa 5 phút trước khi bắt đầu, và sdk phải gọi ngược sang translate.

## 4. Luồng

```
web [Chuyển audio] (1..n chương)
 -> novel-translate-service
      -> ai-agent-sdk-service     tạo bản ghi WAITING {llmType, chương}; chưa có chữ

job-service (5 phút một lần)
 -> ai-agent-sdk-service  POST /v1/internal/audio/dispatch   (trả lời ngay, chạy nền)
      gom bản ghi WAITING theo llmType
      với từng llmType, lần lượt (mỗi loại đúng một máy):
        -> tool-mcrs              thuê máy, chờ READY
      mỗi máy, lặp đến khi hết bản ghi:
        -> novel-translate-service  lấy nội dung n chương trong một lần gọi
        -> máy Vast                 gửi một lô n chương, đọc song song
        -> file-mcrs                lưu từng MP3
        -> novel-translate-service  callback từng chương {fileId}
      hết bản ghi -> tool-mcrs      huỷ máy
```

## 5. Từng service

### 5.1 tool-mcrs

**Cấu hình máy** (mới, có màn hình thêm/sửa/xoá), mỗi `llmType` một bản:
`llmType` (duy nhất), tên, image Docker, script cài đặt chạy khi máy khởi động, biến môi trường không bí mật,
dung lượng đĩa, danh sách GPU cho phép, giá trần mỗi giờ, cổng dịch vụ, hạn cài đặt (mặc định 15 phút),
thời gian rảnh trước khi huỷ (2 phút), thời gian sống tối đa (4 giờ), danh sách giọng, **số chương mỗi lô `n`** (mặc định 8),
số đoạn GPU xử lý cùng lúc (mặc định 32), bật/tắt.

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

**Bản ghi chờ:** `{llmType, ref: {novelId, chapterId}, trạng thái, số lần thử, fileId, lỗi}`.
Trạng thái: `WAITING -> RUNNING -> DONE | FAILED | CANCELLED`. Một chương chỉ có một bản ghi đang mở.

**API** (role `AI_SDK_SERVICE`):
- `POST /v1/internal/audio/records` tạo một hoặc nhiều bản ghi; xem; huỷ bản ghi còn `WAITING`.
- `POST /v1/internal/audio/dispatch` quét và chạy. Trả lời ngay; đang chạy rồi thì không làm gì thêm
  (khoá trong Mongo).

**Một lượt quét**
1. Bản ghi `RUNNING` không còn nhịp sống (pod vừa khởi động lại) trả về `WAITING`.
2. Gom `WAITING` theo `llmType`. **Mỗi loại đúng một máy**, dù bao nhiêu chương; thuê lần lượt từng loại, máy nào `READY` thì xử lý ngay,
   các loại chạy **song song** với nhau.
3. Mỗi máy: lấy `n` bản ghi cũ nhất, gọi translate lấy nội dung cả lô một lần, gửi worker một lô.
   Nhận đủ MP3 thì gửi lô tiếp theo trước, rồi mới upload và callback, để máy không nằm không.
4. Bản ghi mới đến trong lúc đang chạy được lấy luôn. Hết bản ghi thì huỷ máy.

**Lỗi**
- Một chương lỗi không làm hỏng cả lô. Mỗi bản ghi thử tối đa 2 lần, sau đó `FAILED` và callback lỗi.
- Máy hỏng: bản ghi về `WAITING`, thuê lại một lần trong lượt đó.
- Thuê không được: để `WAITING`, lượt 5 phút sau thử lại; quá 24 giờ thì `FAILED`.

Địa chỉ lấy nội dung và địa chỉ callback của translate khai trong cấu hình sdk (theo tài khoản gọi), không nhận
từ request. Gọi `tool-mcrs`, `file-mcrs`, translate bằng service account.

### 5.3 Worker trên máy (`tools/tts-worker`)
- `POST /v1/jobs {contents: [{id, items: [{text, voice}]}]}`: một lô `n` chương.
- `GET /v1/jobs/{id}`: trạng thái từng chương. `GET /v1/jobs/{id}/contents/{contentId}/audio`: MP3 của chương đó.
- **Song song:** gộp đoạn của cả `n` chương, nhóm theo giọng, gọi `infer_batch` của VieNeu (mỗi lần gọi chỉ một
  giọng), rồi ghép lại đúng thứ tự từng chương. Song song thật chỉ có trên GPU; trên CPU vẫn chạy lần lượt.
- `GET /v1/status`: đang đọc hay không, số việc chờ, lúc hoạt động cuối.
- Nhận chứng chỉ và khoá từ biến môi trường.
- Cài bằng script: tải mã từ repo này (public) ở một commit cố định rồi chạy `start.sh`. Không cần registry.
  Bản cài cho GPU cần thêm gói PyTorch của VieNeu.

### 5.4 novel-translate-service
- Lấy bản dịch theo quy tắc đăng truyện: đã duyệt, rồi qua QA, rồi mới nhất.
- Cài đặt audio mỗi truyện: `llmType`, kiểu giọng, giọng kể, giọng thoại, giọng từng nhân vật
  (nhân vật lấy từ bảng thuật ngữ loại `person`).
- Dựng `items`: kiểu một giọng giữ nguyên đoạn. Hai kiểu kia tách đoạn tại dấu ngoặc kép.
- Kiểu theo nhân vật: thêm một loại việc trong hàng đợi AI hiện có, hỏi LLM mỗi câu thoại do ai nói; lưu theo
  bản dịch để không hỏi lại. Không xác định được thì dùng giọng thoại.
- Lưu mỗi chương: trạng thái, `fileId`, bản dịch đã dùng, lỗi. Bản dịch đổi thì gắn "audio cũ".
- Bấm "Chuyển audio" chỉ tạo bản ghi chờ trong sdk; không gửi chữ.
- **API lấy nội dung theo lô** cho sdk: `POST /v1/internal/audio/contents {chapters: [{novelId, chapterId}]}` trả
  `[{chapterId, translationJobId, items: [{text, voice}], lỗi}]`. Giới hạn 50 chương một lần. Role `NOVEL_TRANSLATE`
  cho service account của sdk (tên role chốt theo chuẩn phân quyền khi lập kế hoạch).
- Bản dịch được lấy **tại lúc đọc**, nên chương sửa trong lúc chờ sẽ đọc bản mới.
- Nhận callback theo chương; quá 24 giờ không có thì đánh lỗi.
- **Huỷ:** người dùng huỷ được chương còn đang chờ (kể cả đang gán giọng). translate gọi sdk huỷ bản ghi `WAITING`;
  chương đang đọc thì không huỷ được và báo lại. File audio cũ (nếu có) giữ nguyên.

### 5.5 dev-tool-web
- `tool-mcrs`: trang "Cấu hình máy"; bổ sung cột ở trang "Máy thuê".
- Dịch truyện: cài đặt giọng theo truyện; chọn nhiều chương và "Chuyển audio" hoặc "Huỷ audio"; trạng thái; trình phát.

### 5.6 job-service (chỉ cấu hình, không sửa code)
- Thêm `ai-agent-sdk-service` vào danh mục service đích.
- Một job: cron 5 phút, `POST /v1/internal/audio/dispatch`, xác thực Keycloak client credentials.

### 5.7 Cấu hình hệ thống
- Keycloak: sdk được role ở `tool-mcrs`, translate, `file-mcrs`; translate và job-service được role ở sdk.
- sdk thêm địa chỉ `tool-mcrs`, `file-mcrs`, translate. `VAST_AI_API_KEY` chỉ nằm ở secret `tool-mcrs`.

## 6. Người viết tự quyết, cần bạn xem

1. `llmType` là mã của một cấu hình máy, ví dụ `vieneu-v3`.
2. `n` là **số chương** trong một lô, đặt ở cấu hình máy vì phụ thuộc GPU.
3. Giọng được gán ở translate khi trả nội dung.
4. Audio lưu ở `file-mcrs`, hiện đẩy lên **Pinata (IPFS công khai)**: ai có link đều tải được, khó thu hồi.
5. Cho chuyển cả bản dịch chưa duyệt.

## 7. Thứ tự

1. Worker nhận lô nhiều chương, `status`; thử trên máy phát triển.
2. `tool-mcrs`: cấu hình máy, thuê/huỷ, kiểm mỗi phút. Thử thật với một máy rẻ (hỏi trước khi thuê).
3. sdk module `audio`: bản ghi chờ, quét, lô.
4. translate (bản ghi chờ, API theo lô) và web, kiểu một giọng và kể/thoại; cấu hình job 5 phút.
5. Kiểu theo nhân vật.

## 8. Kiểm thử

Test theo chuẩn từng service; Vast, máy, translate và file-mcrs được giả lập. Đồng hồ giả cho các luật huỷ máy
và hạn 24 giờ. Nghiệm thu thật: tạo 2 bản ghi khi chưa có máy, chờ job quét, xong thì máy bị huỷ; gọi quét hai
lần liền không thuê hai máy; tắt sdk giữa chừng thì `tool-mcrs` vẫn huỷ máy và lượt sau chạy tiếp.

## 9. Cần kiểm trước khi code

Cách Vast trả ip và cổng đã ánh xạ; script cài chạy đúng trên image đã chọn; tốc độ VieNeu trên GPU;
giới hạn upload của `file-mcrs`; `infer_batch` trên GPU nhanh hơn bao nhiêu và `n` bao nhiêu thì vừa VRAM.
