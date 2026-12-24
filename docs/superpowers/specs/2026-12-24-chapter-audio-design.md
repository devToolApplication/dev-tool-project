# Chuyển chương đã dịch thành audio bằng máy GPU thuê: Design

Trạng thái: **chờ duyệt**

## 1. Mục đích

Sau khi có bản dịch, người vận hành bấm một nút ở màn hình dịch để chương đó thành audio, đọc bằng một
model chuyển văn bản thành giọng nói chạy trên máy GPU thuê ở Vast.ai.

## 2. Mục tiêu, ngoài phạm vi, không được xảy ra

**Mục tiêu**
- Một nút "Chuyển audio" cho từng chương; thấy trạng thái, nghe thử được tại chỗ.
- Máy đang tắt hoặc chưa có thì hệ thống tự bật hoặc tự thuê.
- `tool-mcrs` cho thấy đang thuê máy nào, máy nào đang bật, và có nút tắt.

**Ngoài đợt này:** phát audio trên web đọc truyện; chuyển cả loạt chương; tự tắt máy khi rảnh;
chọn nhiều giọng theo nhân vật.

**Không được xảy ra**
- Thuê máy vượt giá trần, hoặc thuê máy thứ hai khi máy TTS trước vẫn còn.
- Báo "xong" khi chưa có file audio nghe được.
- Audio cũ được hiểu là khớp với bản dịch mới.
- Người ngoài gọi được máy TTS; API key Vast xuất hiện trong log hoặc trả về trình duyệt.

## 3. Ràng buộc

- Tuân theo `docs/standards/rules/` (Node.js, FE, Keycloak, K8s).
- `novel-translate-service` gọi `ai-agent-sdk-service` bằng service account, kiểu "gửi việc rồi nhận callback".
- `ai-agent-sdk-service` chạy một replica; callback của nó chỉ đi tới địa chỉ `http` nội bộ được cho phép.
- Vast.ai: máy dừng **vẫn tính phí ổ đĩa**; bật lại có thể kẹt ở `SCHEDULING` vì GPU đã bị người khác thuê;
  cổng mở ra ngoài là IP công cộng với số cổng ngẫu nhiên, không có TLS sẵn.

## 4. Các cách đã cân nhắc

| Quyết định | Đã chọn | Cách bỏ và lý do |
|---|---|---|
| Ai điều khiển máy | `ai-agent-sdk-service` | Theo luồng người dùng nêu; `tool-mcrs` chỉ xem và tắt |
| Cách sdk làm việc này | API riêng, code thường, không LLM | Agent LLM: tốn token cho việc cố định, dễ sai bước, khó chờ máy khởi động |
| Khi nào bật máy | Khi bấm chuyển audio | Thuê và bật tay: dễ quên. Vast Serverless: khó kiểm soát giá và máy |

## 5. Luồng

```
dev-tool-web  [Chuyển audio]
  -> novel-translate-service   tạo việc audio, gửi văn bản đã dịch
  -> ai-agent-sdk-service      module audio: đảm bảo có máy -> gửi văn bản -> chờ
       -> máy Vast (TTS worker)  đọc từng đoạn, ghép thành một file MP3
  -> ai-agent-sdk-service      tải MP3 về, lưu vào file-mcrs
  -> callback                  trả fileId cho novel-translate-service
```

**Đảm bảo có máy** (chỉ xét máy gắn nhãn `novel-tts`):
1. Đang chạy và worker trả lời: dùng.
2. Đang dừng: bật. Kẹt `SCHEDULING` quá thời hạn hoặc bật lỗi: huỷ máy đó, thuê máy khác.
3. Không có: tìm máy đã xác minh, rẻ nhất trong giá trần và thuộc loại GPU cho phép, rồi thuê.

Huỷ máy `novel-tts` không mất gì cần giữ vì worker không lưu dữ liệu.

## 6. Từng phần

### dev-tool-web (màn hình dịch)
Nút "Chuyển audio" khi chương đã có bản dịch. Trạng thái: đang chờ, đang khởi động máy, đang đọc, xong, lỗi
(kèm lý do, bấm lại được). Xong thì có trình phát. Bản dịch đổi sau đó thì gắn nhãn "audio cũ".

### novel-translate-service
- Lấy bản dịch theo đúng quy tắc đăng truyện hiện có: bản đã duyệt, rồi bản qua QA, rồi bản mới nhất.
- Lưu cho mỗi chương: trạng thái, `fileId`, bản dịch đã dùng (`jobId`), lỗi, thời điểm.
- Một chương chỉ có một việc audio đang chạy. Việc quá hạn mà không có callback thì đánh dấu lỗi.

### ai-agent-sdk-service (module mới `audio`)
- API nội bộ (role `AI_SDK_SERVICE`): tạo việc, xem trạng thái, huỷ; xong thì callback.
- Việc lưu trong MongoDB, chạy lần lượt từng việc; pod khởi động lại thì chạy tiếp.
- Toàn bộ lời gọi Vast nằm trong một integration. Cấu hình: giá trần mỗi giờ, loại GPU, image worker.

### TTS worker (image chạy trên máy Vast)
HTTP server: nhận văn bản, tự chia đoạn theo giới hạn của model, trả một file MP3.
Kênh sdk ↔ worker phải mã hoá và xác thực, vì đi qua internet công cộng.

### tool-mcrs
- Danh sách mọi máy đang thuê: GPU, giá mỗi giờ, trạng thái, nhãn.
- **Tắt** (dừng, còn phí ổ đĩa) và **Huỷ** (hết phí, có bước xác nhận).
- Xem: `TOOL_VIEWER`, `TOOL_ADMIN`. Tắt và huỷ: `TOOL_ADMIN`, có audit log.

### Bí mật
`VAST_AI_API_KEY` thêm vào secret của `ai-agent-sdk-service` và `tool-mcrs`. Nên tạo key giới hạn quyền
(tìm máy, xem và điều khiển instance) thay vì key toàn quyền.

## 7. Đề xuất của người viết, cần người duyệt xem lại

1. Audio lưu ở `file-mcrs`. Hiện nó chỉ lưu lên **Pinata (IPFS công khai)**: ai có link đều tải được, và
   khó thu hồi hẳn.
2. Chưa có máy thì tự thuê trong giá trần.
3. Có cả nút Huỷ, không chỉ Tắt.
4. Chuyển khi đang có bản dịch, không bắt buộc đã duyệt.
5. Model thử đầu tiên là VieNeu-TTS v3 (bản mở); chốt sau khi nghe thử.

## 8. Để người làm quyết

- Kiểm tra trước khi code: quyền và giới hạn dung lượng upload của `file-mcrs`; giấy phép đúng checkpoint.
- Cách mã hoá kênh tới worker, thời hạn chờ, chất lượng MP3, tên biến cấu hình, chỗ để mã nguồn worker.

## 9. Kiểm thử

Test cho từng service theo chuẩn, Vast và worker được giả lập trong test. Nghiệm thu thật: chuyển một
chương khi chưa có máy, một chương khi máy đang dừng, rồi tắt và huỷ từ `tool-mcrs`.

## 10. Thứ tự

1. Thử giọng: thuê một máy, đọc một chương bằng model ứng viên, người duyệt nghe và chọn.
2. `tool-mcrs` xem, tắt, huỷ máy.
3. Module audio trong sdk và TTS worker.
4. Nút và trạng thái ở màn hình dịch.

Việc **chuyển `file-mcrs` sang Node.js** là một design riêng. Nó giữ nguyên API nên design này không đổi
theo; nên làm xong trước bước 3.
