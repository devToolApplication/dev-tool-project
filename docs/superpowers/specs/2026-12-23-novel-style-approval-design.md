# Phong cách dịch riêng từng truyện, người duyệt trước khi dịch

## Vì sao

Luật văn phong đang viết cứng trong skill và agent, ví dụ mẫu nghiêng về truyện hiện đại/game.
Bước dịch không biết thể loại. Chương 1 dịch theo mặc định đó, rồi bước ghi nhận ngữ cảnh chép chính giọng
ấy làm văn phong cả truyện.

## Mục tiêu

- Mỗi truyện có phong cách riêng, người duyệt xong mới dịch chương đầu.
- Phần viết cứng chỉ còn điều đúng với mọi thể loại.

**Không làm:** hướng dẫn theo thể loại, tự dịch lại chương đã dịch, đổi cách chấm QA ngoài phần văn phong.

**Coi là hỏng nếu:** truyện đang dịch dở bị chặn, hoặc người duyệt phải đoán phong cách từ vài ô chữ
mà không thấy câu dịch thử.

## Các hướng đã xét

| Hướng | Đánh đổi |
|---|---|
| 1. Hướng dẫn theo thể loại, sửa trên trang quản trị | Dùng lại được, không sát từng truyện |
| 2. File theo thể loại trong skill | Sửa phải deploy |
| **3. Phong cách riêng từng truyện, AI đề xuất, người duyệt (đã chọn)** | Sát truyện nhất, truyện nào cũng phải duyệt |

## Người dùng thấy gì

Tab **Văn phong** của truyện:

```
Trạng thái: Chưa duyệt
[ Đề xuất từ chương 1 ]

Hướng dẫn giọng văn   [ô nhiều dòng, sửa được]
6 ô hiện có (Hán Việt, người kể gọi nhân vật, tự xưng, thông báo, đơn vị, giọng)

Câu dịch thử
  他选择离开了。        → [sửa được]
  ...(4–6 câu lấy từ chương 1)

Góp ý cho lần đề xuất sau: [ví dụ: giọng cổ hơn]
[ Đề xuất lại ]   [ Duyệt ]
```

Bấm Dịch khi chưa duyệt thì báo: "Duyệt văn phong trước khi dịch", kèm đường tới tab.

## Cách hoạt động

- Bước mới `STYLE` của agent: đọc chương đầu tiên đã lấy về (`get_chapter_source`), trả
  `{ guide, styleGuide: {6 ô}, samples: [{ segmentId, source, translation }] }`.
  Prompt kèm thể loại của truyện nếu có, bản đang soạn và góp ý của người duyệt.
- `novel-translate-service` lưu thêm vào phong cách của truyện: `guide`, `samples`, `status`
  (`PROPOSED` | `APPROVED`). Đề xuất không ghi đè ô người đã nhập.
- Người sửa được mọi ô trước khi duyệt. Sửa sau khi duyệt vẫn giữ trạng thái đã duyệt.
- `TRANSLATE`, `EDIT`, `QA` nhận thêm `guide` và `samples` đã duyệt. Đây là ví dụ giọng văn thay cho
  bảng ví dụ viết cứng. Trái `guide` rõ ràng thì QA báo `MAJOR`.
- **Chặn:** không bắt đầu `TRANSLATE` khi chưa duyệt. Ngoại lệ: truyện đã có ít nhất một bản dịch thì
  chạy như cũ (không bị chặn), và vẫn đề xuất, duyệt được khi muốn.
- `STYLE` chạy nền như các bước khác. Lỗi thì tab báo lỗi và cho bấm lại. Job `STYLE` không được làm đổi
  trạng thái dịch của chương đầu.

## Phần viết cứng còn lại

Giữ đủ sự việc, con số, tên, phủ định; câu tự nhiên như người bản ngữ viết; không gộp/tách segment;
một cách xưng hô trong một giọng; danh sách dấu hiệu "nghe như dịch" áp dụng cho mọi thể loại.

Bỏ hoặc chuyển thành "theo `guide`": bảng ví dụ hiện đại/game, luật về tiếng lóng game, mức Hán Việt,
việc cắt câu dài. Luật chung chỉ ghi ở `AGENTS.md`; `translation.md` và `quality.md` trỏ về đó.

## Nơi sửa

| Repo | Việc |
|---|---|
| `novel-translate-service` | Bước `STYLE`, lưu và duyệt phong cách, chặn dịch, đưa vào prompt |
| `ai-agent-sdk-service` | Skill: thêm `STYLE`, dọn luật viết cứng |
| `dev-tool-web` | Tab Văn phong, thông báo khi chặn, i18n |

Thứ tự deploy: agent, service, web.

## Để người làm tự quyết

Tên endpoint, cấu trúc lưu, cách tab cập nhật khi job xong, theo mẫu code sẵn có.

## Quyết định mình tự đặt (xin bạn soát)

- Đề xuất chạy khi bấm nút, không tự chạy sau khi lấy chương (tránh tốn lượt model ngoài ý muốn).
- Truyện đang dịch dở không bị chặn.
- Có câu dịch thử, và câu đã duyệt được dùng làm ví dụ khi dịch.
