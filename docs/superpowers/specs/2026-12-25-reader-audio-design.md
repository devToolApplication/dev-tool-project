# Nghe audio chương truyện ở web đọc: thiết kế

## Mục đích

Người đọc ở `novel-convert-web` bấm nghe được chương truyện bằng MP3 đã tạo sẵn ở web quản trị.
(Suy đoán, chưa được xác nhận: để nghe khi đang làm việc khác.)

## Trong phạm vi

- Gửi audio của chương đã đăng từ `novel-translate-service` sang `novel-reader-service`.
- Trình phát trên trang chương.

## Ngoài phạm vi

- Tự động tạo audio (vẫn bấm tay ở web quản trị).
- Nghe offline, tải MP3 về, biểu tượng audio ở mục lục, đồng bộ chỗ đang nghe giữa các máy.
- Hiển thị ở web quản trị là audio đã lên web hay chưa.
- Dọn file MP3 cũ.

## Điều không được xảy ra

- Người đọc nghe một bản audio lệch với chữ đang hiện.
- Audio lỗi làm hỏng việc đọc, việc đăng, hoặc việc nhận kết quả tạo audio.

## Các cách đã cân nhắc

Nguồn audio:

| Cách | Đổi lại |
|---|---|
| **MP3 tạo sẵn (đã chọn)** | giọng tốt, tận dụng phần đã có; chương chưa tạo thì không nghe được |
| Giọng đọc của trình duyệt | chương nào cũng nghe được; chất lượng tuỳ thiết bị |
| Tạo khi có người bấm | người đầu phải chờ; khách lạ có thể làm quá tải máy tạo giọng |

Đưa sang web đọc:

| Cách | Đổi lại |
|---|---|
| **Gửi khi đăng và khi tạo xong audio (đã chọn)** | đăng trước hay tạo audio trước đều được; thêm một API ở dịch vụ đọc |
| Chỉ gửi kèm lúc đăng | ít việc nhất; tạo audio sau phải đăng lại |
| Dịch vụ đọc hỏi dịch vụ dịch | không lưu thêm; hai dịch vụ dính nhau |

## Thiết kế

### Quy tắc khớp chữ

Audio chỉ được gửi khi bản dịch nó đọc (`ChapterAudio.translationJobId`) đúng là bản đã đăng của chương
(`PublishedChapter.jobId`). Dịch vụ đọc tự bỏ audio của chương khi tiêu đề hoặc đoạn văn thay đổi.
Nhờ vậy không cần API xoá audio.

### novel-reader-service

- `Chapter` có thêm `audioFileId` (tuỳ chọn).
- API nội bộ mới, cùng quyền đăng: `PUT /v1/internal/stories/:sourceId/chapters/:number/audio`,
  body `{ "fileId": "..." }`. Chạy lại cho cùng kết quả. Chương chưa đăng: 404.
- `PUT .../chapters/:number` với nội dung khác bản đang có: xoá `audioFileId`. Nội dung không đổi: giữ.
- API công khai đọc một chương trả thêm `audioFileId` khi có.
- Đổi audio thì xoá cache như đổi chương.

### novel-translate-service

- Một thao tác "đồng bộ audio một chương": chương đã đăng, có audio khớp quy tắc trên, và khác file đã gửi
  thì gọi API mới, rồi ghi `audioFileId` vào `PublishedChapter`.
- Gọi thao tác đó ở hai chỗ:
  1. Khi nhận kết quả audio `DONE`.
  2. Khi bấm **Đăng**: cho mọi chương đã đăng, kể cả chương không gửi lại (để bù audio tạo trước khi có
     tính năng này). Tối đa 200 file mỗi lần bấm.
- Gửi lại một chương thì bản ghi `audioFileId` của nó về trống, để audio khớp được gửi lại.
- Gửi audio lỗi: ghi log, không làm hỏng việc đang chạy; lần **Đăng** sau gửi lại.
- Gỡ chương hoặc gỡ truyện: không cần thêm gì, bản ghi và chương bị xoá cùng nhau.

### file-mcrs

- Thêm tên miền web đọc (`novel.169.58.153.62.nip.io`, `truyenconvertfull.click`) vào `CORS_ALLOWED_ORIGINS`
  (`cicd/k8s/config.env`). Thiếu thì web đọc phát được nhưng không tải trước được MP3.

### novel-convert-web

```
Chương 5: …
[⏮]  [-15s]  [▶]  [+15s]  [⏭]
──●────────────  03:12 / 14:40     1.0×
```

- Chỉ hiện khi chương có `audioFileId`. Không tự phát khi mở trang.
- Nguồn phát: `<FILE_PUBLIC_URL>/v1/public/files/view/<fileId>`. `FILE_PUBLIC_URL` là cấu hình mới của web;
  trống thì không hiện trình phát.
- Phát, tạm dừng, tua, lùi/tiến 15 giây, chương trước/sau, tốc độ 0.75–2×.
- Hết chương: tự chuyển sang chương sau (trang chữ đổi theo) và phát tiếp nếu chương đó có audio;
  không có audio hoặc hết truyện thì dừng và báo.
- **Tải sẵn chương sau:** khi đang nghe, tải trước nội dung và cả file MP3 của chương kế (một chương).
  Hết chương thì phát ngay từ bản đã tải, kể cả khi màn hình đang khoá. Chưa tải xong thì phát thẳng từ
  đường công khai. Bản đã tải chỉ giữ trong bộ nhớ, bỏ khi không còn dùng.
- Nhớ tốc độ và chỗ đang nghe của chương trong trình duyệt. Nếu `fileId` đổi thì nghe lại từ đầu.
- Điều khiển được từ màn hình khoá (Media Session).
- Phần tử audio phải còn nguyên khi chuyển chương, nếu không điện thoại sẽ chặn phát tiếp.
- Lỗi tải audio: hiện một dòng báo trong trình phát, phần đọc không đổi.
- Chữ giao diện qua i18n (vi, en). Dùng được ở 375px và 1440px.

## Ràng buộc và rủi ro

- Đường tải công khai của `file-mcrs` cho bất kỳ ai có `fileId` tải file đó. Tính năng này làm `fileId`
  của file audio lộ công khai.
- File nằm ở Pinata và đi qua `file-mcrs`: nhiều người nghe thì tốn băng thông của cả hai. Chưa đo.
- Chưa kiểm: phát thử một MP3 qua đường công khai trên cụm (có tua được không); audio hiện được tạo ở máy
  nào (`vieneu-tts` trên cụm đang 0 bản chạy). Kiểm hai việc này đầu tiên.
- Tải sẵn tốn thêm dữ liệu của người nghe: tối đa một chương không được nghe tới.
- Thứ tự deploy: file-mcrs, dịch vụ đọc, rồi dịch vụ dịch, rồi web.
- Mỗi phần có test; API mới có test 401/403/2xx.

## Để người làm tự quyết

Cách chia component, cách lưu chỗ đang nghe, giao diện chi tiết theo phong cách sẵn có của web đọc.
