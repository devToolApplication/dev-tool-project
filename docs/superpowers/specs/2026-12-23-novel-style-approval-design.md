# AI gợi ý văn phong riêng cho từng truyện

## Vì sao

Luật văn phong đang viết cứng trong skill và agent, ví dụ mẫu nghiêng về truyện hiện đại/game.
Bước dịch không biết thể loại. Chương 1 dịch theo mặc định đó, rồi bước ghi nhận ngữ cảnh chép chính giọng
ấy làm văn phong cả truyện.

## Mục tiêu

- Một nút để AI gợi ý văn phong của truyện từ những gì đã dịch, người duyệt rồi áp dụng cho các chương sau.
- Dịch không bị chặn: thường dịch trước vài chục chương rồi mới tạo văn phong.
- Phần viết cứng chỉ còn điều đúng với mọi thể loại.

**Không làm:** hướng dẫn theo thể loại, tự dịch lại chương đã dịch, đổi cách chấm QA ngoài phần văn phong.

**Coi là hỏng nếu:** người duyệt phải đoán văn phong từ vài ô chữ mà không thấy câu dịch thử, hoặc gợi ý
ghi đè điều người đã nhập.

## Các hướng đã xét

| Hướng | Đánh đổi |
|---|---|
| 1. Hướng dẫn theo thể loại, sửa trên trang quản trị | Dùng lại được, không sát từng truyện |
| 2. File theo thể loại trong skill | Sửa phải deploy |
| **3. Phong cách riêng từng truyện, AI đề xuất, người duyệt (đã chọn)** | Sát truyện nhất, truyện nào cũng phải tự tạo |

## Người dùng thấy gì

Tab **Văn phong** của truyện:

```
[ AI gợi ý văn phong ]        Đã dịch 32 chương · Chưa áp dụng

Hướng dẫn giọng văn   [ô nhiều dòng, sửa được]
6 ô hiện có (Hán Việt, người kể gọi nhân vật, tự xưng, thông báo, đơn vị, giọng)

Câu dịch thử
  <câu gốc>   đang dịch: <bản hiện có>   đề xuất: [sửa được]
  ...(4–6 câu)

Góp ý cho lần gợi ý sau: [ví dụ: giọng cổ hơn]
[ Gợi ý lại ]   [ Áp dụng ]
```

## Cách hoạt động

- Bước mới `STYLE` của agent, chạy khi bấm nút. Service chọn sẵn cặp câu gốc và bản dịch từ vài chương
  rải đều trong số đã dịch (có giới hạn độ dài) và đưa vào prompt, cùng thể loại, văn phong đang có và
  góp ý. Truyện chưa dịch chương nào thì dùng câu gốc chương đầu.
- Agent trả `{ guide, styleGuide: {6 ô}, samples: [{ segmentId, source, translation }] }`.
- Kết quả là **bản nháp**, chưa ảnh hưởng việc dịch. Ô người đã nhập thì giữ nguyên trong nháp.
- **Áp dụng:** lưu `guide`, 6 ô (thành `by: "PERSON"`) và `samples` vào văn phong của truyện. Gợi ý lại
  bao nhiêu lần cũng được, bản đang áp dụng chỉ đổi khi bấm Áp dụng.
- Từ đó `TRANSLATE`, `EDIT`, `QA` nhận thêm `guide` và `samples`. Trái `guide` rõ ràng thì QA báo `MAJOR`.
- Chương đã dịch không tự đổi.
- `STYLE` chạy nền. Lỗi thì tab báo lỗi và cho bấm lại. Job `STYLE` không làm đổi trạng thái dịch của
  chương nào.

## Phần viết cứng còn lại

Giữ đủ sự việc, con số, tên, phủ định; câu tự nhiên như người bản ngữ viết; không gộp/tách segment;
một cách xưng hô trong một giọng; danh sách dấu hiệu "nghe như dịch" áp dụng cho mọi thể loại.

Bỏ hoặc chuyển thành "theo `guide`": bảng ví dụ hiện đại/game, luật về tiếng lóng game, mức Hán Việt,
việc cắt câu dài. Luật chung chỉ ghi ở `AGENTS.md`; `translation.md` và `quality.md` trỏ về đó.

## Nơi sửa

| Repo | Việc |
|---|---|
| `novel-translate-service` | Bước `STYLE`, chọn câu mẫu, lưu nháp và áp dụng, đưa vào prompt |
| `ai-agent-sdk-service` | Skill: thêm `STYLE`, dọn luật viết cứng |
| `dev-tool-web` | Nút và phần nháp ở tab Văn phong, i18n |

Thứ tự deploy: agent, service, web.

## Để người làm tự quyết

Tên endpoint, cấu trúc lưu, cách tab cập nhật khi job xong, theo mẫu code sẵn có.

## Quyết định mình tự đặt (xin bạn soát)

- AI đọc các chương đã dịch chứ không chỉ chương 1.
- Gợi ý là nháp, bấm Áp dụng mới có hiệu lực.
- Câu dịch thử đã áp dụng được dùng làm ví dụ khi dịch.
